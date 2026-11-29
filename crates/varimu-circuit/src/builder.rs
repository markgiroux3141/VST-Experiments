//! Circuit file -> circuit IR: the generic builder (the port of
//! `varimu/circuit/builder.py`; its docstring lists the macro parts and their params).
//!
//! `build_ir(lib, spec, params, cores)` resolves the derived values, makes the device
//! model instances, expands every part of every section and applies the tolerance draws.
//! The SPICE text Python can also emit isn't needed here: the app runs circuitsim.
//!
//! Tolerance: nominal units only. A nonzero `spread` is refused, because the draws are
//! numpy's (PCG64) and porting them is a separate decision (docs/NATIVE_APP_PLAN.md); at
//! spread 0 every factor is exactly 1, as in Python.
//!
//! Noise (device builder B5): the file's `noise` block, or [`build_ir_noise`]'s setting;
//! each part's noise elements follow its own, as Python's builder places them (its
//! docstring says which parts get which).

use std::collections::{BTreeSet, HashMap, HashSet};

use circuitsim::ir::{
    Capacitor, CircuitIr, Coupling, Device, DeviceModel, Element, FlickerCurrent, HeatedCathode,
    HeaterSpec, Inductor, MagneticCore, NoiseCurrent, NoiseSpec, Probe, Resistor, Section,
    SineSource, TransistorNoise, TubeNoise, Vccs, VoltageSource,
};
use circuitsim::noise as nz;

use crate::devices::Library;
use crate::parts::{self, CoreSpec, Instance, WindingSpec};
use crate::speaker::{self, Cabinet};
use crate::spec::{CircuitSpec, Params};
use crate::yaml::{Map, Value};
use crate::{Error, derived, versions};

/// IR version Python writes (`IR_VERSION` in varimu/circuit/ir.py).
pub const IR_VERSION: u32 = 3;

/// Transformer cores: Jiles-Atherton devices, or each core's linear limit.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Cores {
    Ja,
    Linear,
}

impl Cores {
    pub fn parse(s: &str) -> Result<Cores, Error> {
        match s {
            "ja" => Ok(Cores::Ja),
            "linear" => Ok(Cores::Linear),
            _ => Err(Error(format!("unknown core model '{s}' (ja | linear)"))),
        }
    }
}

const PART_KEYS: [&str; 3] = ["tolerance", "source", "notes"];
const DEVICE_KEYS: [&str; 17] = [
    "device",
    "name",
    "instance",
    "tolerance",
    "parallel",
    "emission",
    "mu",
    "grid_contact_v",
    "area",
    "temp_c",
    "events",
    "source",
    "notes",
    "tol_scale",
    "lux",
    "emit",
    "gap_mm",
];

// --- Tolerance -------------------------------------------------------------------------

struct Tolerance {
    classes: HashMap<String, String>,
    combined: Vec<(String, Vec<String>)>,
}

impl Tolerance {
    fn parts_of(&self, designator: &str) -> Vec<String> {
        self.combined
            .iter()
            .find(|(d, _)| d == designator)
            .map_or_else(|| vec![designator.to_string()], |(_, ps)| ps.clone())
    }

    /// The factor of an element standing for part `designator`: 1 at spread 0. Err: the
    /// parts without a class.
    fn factor(&self, designator: &str) -> Result<f64, Vec<String>> {
        let missing: Vec<String> = self
            .parts_of(designator)
            .into_iter()
            .filter(|x| !self.classes.contains_key(x))
            .collect();
        if missing.is_empty() {
            Ok(1.0)
        } else {
            Err(missing)
        }
    }

    fn apply(&self, els: Vec<Element>, designator: &str) -> Result<Vec<Element>, Vec<String>> {
        let f = self.factor(designator)?;
        Ok(els
            .into_iter()
            .map(|el| match el {
                Element::Resistor(mut r) => {
                    r.r_ohm *= f;
                    Element::Resistor(r)
                }
                Element::Capacitor(mut c) => {
                    c.c_f *= f;
                    Element::Capacitor(c)
                }
                other => other,
            })
            .collect())
    }
}

// --- Context ---------------------------------------------------------------------------

struct Context<'a> {
    lib: &'a Library,
    spec: &'a CircuitSpec,
    q: Params,
    cores: Cores,
    tolerance: Option<Tolerance>,
    models: Vec<(String, DeviceModel)>,
    core_models: Vec<MagneticCore>,
    /// A speaker's field gyrator (the speaker part's).
    macro_models: Vec<DeviceModel>,
    used_devices: HashSet<String>,
    designators: HashSet<String>,
    missing_class: BTreeSet<String>,
    section_tolerance: Option<Value>,
    /// Noise sources on (B5): the seed, the resistors' temperature, K_f, the mains
    /// wander's rms.
    noise: Option<(u64, f64, f64, f64)>,
    /// The `mains` parts' sources, in order of expansion (then the hum's).
    mains_sines: Vec<String>,
    /// The stray field's hum on (Python's `Hum`).
    hum: Option<HumSetting>,
    /// Transformer part -> its windings (name, turns): the hum's pickups find them here.
    winding_parts: HashMap<String, Vec<(String, f64)>>,
    /// Model name -> its `devices` entry's `parallel` (1 for `instance: false`).
    parallel: HashMap<String, i64>,
    /// Model name -> its device file's model name (the tube type).
    types: HashMap<String, String>,
    /// Heated cathodes (B6): "warm" | "cold" start, None: off.
    heaters: Option<String>,
    /// Thyratrons as their event kernels (HYBRID_PHYSICS_PLAN.md H3), and the models
    /// they replaced (out of the IR).
    events: bool,
    replaced_models: HashSet<String>,
    /// The literal bias's substeps of every tape an events build reduced: the sections at
    /// them run at the sample rate.
    tape_islands: HashSet<usize>,
    /// False: a speaker part's terminal voltage on its `out`, no readout (a live build).
    speaker_readout: bool,
}

/// A build's heated cathodes, as Python's `build_ir(..., heaters=)`.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Heaters {
    /// The file's `heaters` block (none without one).
    File,
    Off,
    /// On, with the block's start (warm without a block).
    On,
    Warm,
    Cold,
}

fn heaters_setting(spec: &CircuitSpec, h: Heaters) -> Option<String> {
    let start = || {
        spec.heaters
            .as_ref()
            .and_then(|b| b.get("start"))
            .and_then(Value::as_str)
            .unwrap_or("warm")
            .to_string()
    };
    match h {
        Heaters::File => spec.heaters.as_ref().map(|_| start()),
        Heaters::Off => None,
        Heaters::On => Some(start()),
        Heaters::Warm => Some("warm".into()),
        Heaters::Cold => Some("cold".into()),
    }
}

/// config/cathodes.yaml: the oxide constants (values) and the tube types' heaters.
fn load_cathodes(lib: &Library) -> Result<(Map, Map), Error> {
    let path = lib.config_dir().join("cathodes.yaml");
    let d = crate::yaml::load(&path)?;
    let m = d
        .as_map()
        .ok_or_else(|| Error(format!("{}: not a mapping", path.display())))?;
    let get = |k: &str| {
        m.get(k)
            .and_then(Value::as_map)
            .cloned()
            .ok_or_else(|| Error(format!("{}: no `{k}`", path.display())))
    };
    Ok((get("oxide")?, get("tubes")?))
}

fn oxide_value(ox: &Map, k: &str) -> Result<f64, Error> {
    ox.get(k)
        .and_then(Value::as_map)
        .and_then(|e| e.get("value"))
        .and_then(Value::as_f64)
        .ok_or_else(|| Error(format!("config/cathodes.yaml: oxide.{k}")))
}

/// A `device` part's heated cathodes (Python's `_heated`).
fn heated_elements(ctx: &Context, els: &[Element]) -> Result<Vec<Element>, Error> {
    let (ox, tubes) = load_cathodes(ctx.lib)?;
    let per_w = oxide_value(&ox, "emission_a_per_w")?;
    let mut out = Vec::new();
    for e in els {
        let Element::Device(d) = e else { continue };
        let Some((_, m)) = ctx.models.iter().find(|(_, m)| m.name() == d.model) else {
            continue;
        };
        if !matches!(
            m,
            DeviceModel::Triode(_) | DeviceModel::Pentode(_) | DeviceModel::VacuumDiode(_)
        ) {
            continue;
        }
        let kind = ctx
            .types
            .get(m.name())
            .cloned()
            .unwrap_or_else(|| m.name().to_string());
        let Some(t) = tubes.get(&kind).and_then(Value::as_map) else {
            return Err(ctx.fail(
                &d.name,
                format!("no heater rating for {kind} in config/cathodes.yaml"),
            ));
        };
        let num = |k: &str| t.get(k).and_then(Value::as_f64).unwrap_or(f64::NAN);
        let w = num("heater_v") * num("heater_a") / num("cathodes");
        let parallel = ctx.parallel.get(m.name()).copied().unwrap_or(1) as f64;
        out.push(Element::HeatedCathode(HeatedCathode {
            name: format!("BH_{}", d.name),
            device: d.name.clone(),
            is0_a: per_w * w * parallel,
        }));
    }
    Ok(out)
}

/// The IR's heaters block (Python's `_heater_spec`).
fn heater_spec(ctx: &Context, start: &str) -> Result<HeaterSpec, Error> {
    let (ox, _) = load_cathodes(ctx.lib)?;
    let mut ratio = 1.0;
    if let Some(m) = &ctx.spec.mains {
        let get = |k: &str| m.get(k).cloned().unwrap_or(Value::Null);
        let mains_v = ctx.reference("mains", &get("v_rms").py_str())?;
        let rated = ctx.physical("mains.rated_v_rms", &get("rated_v_rms"))?;
        ratio = ctx.float("mains", &mains_v)? / ctx.float("mains.rated_v_rms", &rated)?;
    }
    // A heater tap on the panel (the block's `tap` parameter) scales it.
    if let Some(tap) = ctx.spec.heaters.as_ref().and_then(|h| h.get("tap")) {
        let v = ctx.reference("heaters.tap", &tap.py_str())?;
        ratio *= ctx.float("heaters.tap", &v)?;
    }
    Ok(HeaterSpec {
        t0_k: oxide_value(&ox, "t0_k")?,
        t_amb_k: oxide_value(&ox, "t_amb_k")?,
        alpha: oxide_value(&ox, "alpha")?,
        tau_s: oxide_value(&ox, "tau_s")?,
        phi_ev: oxide_value(&ox, "phi_ev")?,
        n: oxide_value(&ox, "n")?,
        reserve: oxide_value(&ox, "reserve")?,
        heater_ratio: ratio,
        start: start.to_string(),
    })
}

/// A build's hum from a stray mains field ([`build_ir_hum`]), as Python's
/// `build_ir(..., hum=)` (varimu/devices/hum.py): nothing without the file's `hum` block.
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Hum {
    Off,
    /// On, at the block's `field_t`.
    On,
    /// On, at this field (T rms).
    Field(f64),
}

/// The field's harmonics (harmonic, amplitude re the fundamental): varimu.devices.hum's.
pub const HUM_HARMONICS: [(u32, f64); 3] = [(1, 1.0), (3, 0.1), (5, 0.02)];

/// A build's hum: the field (T rms), its frequency, and the pickups (part, element it acts
/// on, area per turn or turn-area).
#[derive(Debug, Clone)]
struct HumSetting {
    field_t: f64,
    hz: f64,
    pickups: Vec<(String, String, Option<f64>, Option<f64>)>,
    /// AC heaters (NH4): (device element, v_rms, imbalance, c_hk_f, r_hk_ohm).
    heaters: Vec<(String, [f64; 4])>,
}

/// A `hum` block's heater entry's keys (Python's `varimu.devices.hum.HEATER_KEYS`).
const HEATER_KEYS: [&str; 4] = ["v_rms", "imbalance", "c_hk_f", "r_hk_ohm"];

/// The build's hum (Python's `_hum`).
fn hum_setting(ctx: &Context, hum: Hum) -> Result<Option<HumSetting>, Error> {
    let field = match hum {
        Hum::Off => return Ok(None),
        Hum::On => None,
        Hum::Field(f) if f >= 0.0 => Some(f),
        Hum::Field(f) => return Err(Error(format!("hum: {f} (a field in T rms, >= 0)"))),
    };
    let Some(block) = ctx.spec.hum.as_ref() else {
        return Ok(None);
    };
    let num = |w: &str, x: &Value| -> Result<f64, Error> {
        let v = ctx.physical(w, x)?;
        ctx.float(w, &v)
    };
    let field_t = match field {
        Some(f) => f,
        None => num(
            "hum.field_t",
            block.get("field_t").expect("checked in load_circuit"),
        )?,
    };
    let hz = match (block.get("hz"), ctx.spec.mains.as_ref()) {
        (Some(x), _) => num("hum.hz", x)?,
        (None, Some(m)) => {
            let k = m.get("hz").and_then(Value::as_str).unwrap_or_default();
            let v = ctx.reference("hum", k)?;
            ctx.float("hum", &v)?
        }
        (None, None) => {
            return Err(ctx.fail("hum", "needs `hz` (the circuit has no `mains` block)"));
        }
    };
    let mut pickups = Vec::new();
    let map = block
        .get("pickups")
        .and_then(Value::as_map)
        .expect("checked in load_circuit");
    for (name, pk) in map.iter() {
        let w = format!("hum.pickups.{name}");
        let pk = pk.as_map().expect("checked in load_circuit");
        if let Some(a) = pk.get("area_m2") {
            pickups.push((name.to_string(), name.to_string(), Some(num(&w, a)?), None));
        } else {
            let ta = num(&w, pk.get("turn_area_m2").expect("checked in load_circuit"))?;
            pickups.push((
                name.to_string(),
                format!("L{}_le", name.to_uppercase()),
                None,
                Some(ta),
            ));
        }
    }
    let mut heaters = Vec::new();
    if let Some(hs) = block.get("heaters").and_then(Value::as_map) {
        for (name, ht) in hs.iter() {
            let ht = ht.as_map().expect("checked in load_circuit");
            let mut v = [0.0; 4];
            for (slot, k) in v.iter_mut().zip(HEATER_KEYS) {
                let w = format!("hum.heaters.{name}.{k}");
                *slot = num(&w, ht.get(k).expect("checked in load_circuit"))?;
            }
            heaters.push((name.to_string(), v));
        }
    }
    Ok(Some(HumSetting {
        field_t,
        hz,
        pickups,
        heaters,
    }))
}

/// The hum's EMFs (Python's `_apply_hum`): after each pickup's winding (or coil) a chain of
/// sine sources, one per harmonic, its `a` end moved onto the chain's last node.
fn apply_hum(ctx: &mut Context, sections: Vec<Section>) -> Result<Vec<Section>, Error> {
    let h = ctx.hum.clone().expect("hum on");
    let mut emf: HashMap<String, f64> = HashMap::new();
    for (name, target, area, ta) in &h.pickups {
        match (area, ta) {
            (Some(area), _) => {
                let Some(ws) = ctx.winding_parts.get(target) else {
                    return Err(ctx.fail(
                        &format!("hum.pickups.{name}"),
                        "not a transformer part of the build",
                    ));
                };
                for (w, turns) in ws {
                    emf.insert(w.clone(), turns * area);
                }
            }
            (None, Some(ta)) => {
                emf.insert(target.clone(), *ta);
            }
            (None, None) => unreachable!(),
        }
    }
    let mut found: HashSet<String> = HashSet::new();
    let mut out = Vec::with_capacity(sections.len());
    for mut sec in sections {
        let mut els = Vec::with_capacity(sec.elements.len());
        for e in sec.elements {
            let Some(&ta) = emf.get(e.name()) else {
                els.push(e);
                continue;
            };
            let name = e.name().to_string();
            let a = match &e {
                Element::Winding(w) => w.a.clone(),
                Element::Inductor(l) => l.a.clone(),
                Element::Resistor(r) => r.a.clone(),
                _ => {
                    return Err(ctx.fail(
                        "hum.pickups",
                        format!("{name}: not a winding, inductor or resistor"),
                    ));
                }
            };
            found.insert(name.clone());
            let mut prev = a;
            let mut srcs = Vec::new();
            for (k, &(n, weight)) in HUM_HARMONICS.iter().enumerate() {
                let nxt = if k == HUM_HARMONICS.len() - 1 {
                    format!("{name}_hum")
                } else {
                    format!("{name}_hum{}", k + 1)
                };
                let n = f64::from(n);
                let amp = std::f64::consts::SQRT_2
                    * ta
                    * (2.0 * std::f64::consts::PI * n * h.hz)
                    * h.field_t
                    * weight;
                srcs.push(SineSource {
                    name: format!("VHUM_{name}_{}", n as u32),
                    pos: prev.clone(),
                    neg: nxt.clone(),
                    offset_v: 0.0,
                    amplitude_v: amp,
                    freq_hz: n * h.hz,
                    phase_deg: 0.0,
                });
                prev = nxt;
            }
            els.push(match e {
                Element::Winding(mut w) => {
                    w.a = prev;
                    Element::Winding(w)
                }
                Element::Inductor(mut l) => {
                    l.a = prev;
                    Element::Inductor(l)
                }
                Element::Resistor(mut r) => {
                    r.a = prev;
                    Element::Resistor(r)
                }
                _ => unreachable!(),
            });
            for src in srcs {
                ctx.mains_sines.push(src.name.clone());
                els.push(Element::SineSource(src));
            }
        }
        sec.elements = els;
        out.push(sec);
    }
    let mut missing: Vec<&String> = emf.keys().filter(|k| !found.contains(*k)).collect();
    if !missing.is_empty() {
        missing.sort_unstable();
        return Err(ctx.fail(
            "hum.pickups",
            format!("elements not in the build: {missing:?}"),
        ));
    }
    if h.heaters.is_empty() {
        return Ok(out);
    }
    apply_heater_hum(ctx, &h, out)
}

/// AC heaters' hum (Python's `_apply_heater_hum`): after each listed tube's device element, a
/// sine source on its own node and the heater-cathode leakage and capacitance to its cathode.
fn apply_heater_hum(
    ctx: &mut Context,
    h: &HumSetting,
    sections: Vec<Section>,
) -> Result<Vec<Section>, Error> {
    let heat: HashMap<&str, [f64; 4]> = h.heaters.iter().map(|(n, v)| (n.as_str(), *v)).collect();
    let mut found: HashSet<String> = HashSet::new();
    let mut out = Vec::with_capacity(sections.len());
    for mut sec in sections {
        let mut els = Vec::with_capacity(sec.elements.len());
        for e in sec.elements {
            let hit = match &e {
                Element::Device(d) => heat.get(d.name.as_str()).map(|v| (d.clone(), *v)),
                _ => None,
            };
            els.push(e);
            let Some((d, [v_rms, imbalance, c_hk, r_hk])) = hit else {
                continue;
            };
            found.insert(d.name.clone());
            let node = format!("{}_hh", d.name.to_lowercase());
            let k = d.nodes.last().expect("a device has pins").clone();
            let amp = std::f64::consts::SQRT_2 * imbalance * v_rms / 2.0;
            let name = format!("VHH_{}", d.name);
            ctx.mains_sines.push(name.clone());
            els.push(Element::SineSource(SineSource {
                name,
                pos: node.clone(),
                neg: "0".into(),
                offset_v: 0.0,
                amplitude_v: amp,
                freq_hz: h.hz,
                phase_deg: 0.0,
            }));
            els.push(Element::Resistor(Resistor {
                name: format!("RHH_{}", d.name),
                a: node.clone(),
                b: k.clone(),
                r_ohm: r_hk,
            }));
            els.push(Element::Capacitor(Capacitor {
                name: format!("CHH_{}", d.name),
                a: node,
                b: k,
                c_f: c_hk,
                v0_v: None,
            }));
        }
        sec.elements = els;
        out.push(sec);
    }
    let mut missing: Vec<&&str> = heat.keys().filter(|k| !found.contains(**k)).collect();
    if !missing.is_empty() {
        missing.sort_unstable();
        return Err(ctx.fail(
            "hum.heaters",
            format!("device elements not in the build: {missing:?}"),
        ));
    }
    Ok(out)
}

/// A build's noise ([`build_ir_noise`]), as Python's `build_ir(..., noise=)`.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Noise {
    /// The file's `noise` block (none without one).
    File,
    Off,
    /// On, with the block's seed (0 without a block).
    On,
    /// On, with this seed.
    Seed(u64),
}

/// Parts whose resistors are resistors (their noise), and the param holding their value.
const NOISY: [(&str, Option<&str>); 14] = [
    ("R", Some("r")),
    ("pot", Some("r")),
    ("rheostat", Some("r")),
    ("tapped_pot", Some("r")),
    ("t_pad", Some("z")),
    ("transformer", None),
    ("capsule", None),
    ("capsule_dual", None),
    ("harp", None),
    ("clav_strings", None),
    ("moving_coil", None),
    ("ribbon_motor", None),
    ("bjt", None),
    ("jfet", None),
];

/// config/device_noise.yaml's flicker entry for a transistor component (its name, any
/// version): (kf, af); (0, 1) when it isn't listed (Python's `_flicker_of`).
fn flicker_of(ctx: &Context, component: &str) -> Result<(f64, f64), Error> {
    let path = ctx.lib.config_dir().join("device_noise.yaml");
    let d = crate::yaml::load(&path)?;
    let base = component.split('@').next().unwrap_or(component);
    let Some(e) = d
        .as_map()
        .and_then(|m| m.get("flicker"))
        .and_then(|f| f.as_map())
        .and_then(|f| f.get(base))
    else {
        return Ok((0.0, 1.0));
    };
    let num = |k: &str| {
        e.as_map()
            .and_then(|m| m.get(k))
            .and_then(|v| v.as_f64())
            .ok_or_else(|| Error(format!("{}: flicker.{base}.{k}", path.display())))
    };
    Ok((num("kf")?, num("af")?))
}

/// The op-amp's noise parameters (Python's `OPAMP_NOISE_KEYS`).
const OPAMP_NOISE_KEYS: [&str; 4] = ["en_v_rthz", "in_a_rthz", "en_corner_hz", "in_corner_hz"];

/// An op-amp part's noise (Python's `_opamp_noise`): en into its integrator node, in at its
/// inputs, each with its 1/f corner.
fn opamp_noise(
    ctx: &Context,
    name: &str,
    entry: &Map,
    els: &[Element],
) -> Result<Vec<Element>, Error> {
    let mut v = [None; 4];
    for (slot, k) in v.iter_mut().zip(OPAMP_NOISE_KEYS) {
        if let Some(x) = entry.get(k).filter(|x| !x.is_null()) {
            let w = format!("{name}.{k}");
            let val = ctx.physical(&w, x)?;
            *slot = Some(ctx.float(&w, &val)?);
        }
    }
    let [en, inn, en_c, in_c] = v;
    let upper = name.to_uppercase();
    let r_in = els
        .iter()
        .find_map(|e| match e {
            Element::Resistor(r) if r.name == format!("R{upper}_i") => Some(r),
            _ => None,
        })
        .ok_or_else(|| ctx.fail(name, "an op-amp without its input resistor"))?;
    let n1 = format!("{}_1", name.to_lowercase());
    let mut terms: Vec<(&str, String, String, f64, Option<f64>)> = Vec::new();
    if let Some(en) = en {
        let gm_en = parts::OPAMP_GM_S * en;
        terms.push(("en", "0".into(), n1.clone(), gm_en * gm_en, en_c));
    }
    if let Some(i) = inn {
        let a2 = i * i;
        terms.push(("ip", r_in.a.clone(), "0".into(), a2, in_c));
        terms.push(("im", r_in.b.clone(), "0".into(), a2, in_c));
    }
    let mut out = Vec::new();
    for (tag, a, b, psd, corner) in terms {
        if a == b {
            continue; // an input on ground: its current noise flows nowhere
        }
        out.push(Element::NoiseCurrent(NoiseCurrent {
            name: format!("IN_{upper}_{tag}"),
            a: a.clone(),
            b: b.clone(),
            psd_a2_hz: psd,
        }));
        if let Some(c) = corner.filter(|c| *c > 0.0) {
            out.push(Element::FlickerCurrent(FlickerCurrent {
                name: format!("IF_{upper}_{tag}"),
                a,
                b,
                kf_a2: psd * c,
            }));
        }
    }
    Ok(out)
}

/// Whether a part's value (a key or {value, source}) is sourced `numerical:`.
fn numerical(ctx: &Context, x: Option<&Value>) -> bool {
    let starts =
        |src: Option<&Value>| src.is_some_and(|s| s.py_str().trim().starts_with("numerical"));
    match x {
        Some(Value::Str(k)) => {
            for table in [
                &ctx.spec.values,
                &ctx.spec.controls,
                &ctx.spec.device_params,
            ] {
                if let Some(e) = table.get(k) {
                    return starts(e.as_map().and_then(|m| m.get("source")));
                }
            }
            false
        }
        Some(Value::Map(m)) => starts(m.get("source")),
        _ => false,
    }
}

/// A part's noise elements (Python's `_noise_elements`).
fn noise_elements(
    ctx: &Context,
    kind: &str,
    name: &str,
    entry: &Map,
    els: &[Element],
) -> Result<Vec<Element>, Error> {
    let Some((_, temperature, kf, _)) = ctx.noise else {
        return Ok(Vec::new());
    };
    if kind == "opamp" {
        return opamp_noise(ctx, name, entry, els);
    }
    let mut out = Vec::new();
    if let Some((_, key)) = NOISY.iter().find(|(k, _)| *k == kind) {
        if key.is_some_and(|k| numerical(ctx, entry.get(k))) {
            return Ok(out);
        }
        let cores: HashSet<&str> = els
            .iter()
            .filter_map(|e| match e {
                Element::Winding(w) => Some(w.core.as_str()),
                _ => None,
            })
            .collect();
        for e in els {
            if let Element::Resistor(r) = e
                && !(kind.starts_with("capsule")
                    && r.name
                        .rsplit('_')
                        .next()
                        .is_some_and(|t| t.starts_with('x')))
                && !((kind == "moving_coil" || kind == "ribbon_motor") && r.name.ends_with("_leak"))
                && !cores.contains(r.a.as_str())
                && !cores.contains(r.b.as_str())
            {
                out.push(Element::NoiseCurrent(NoiseCurrent {
                    name: format!("IN_{}", r.name),
                    a: r.a.clone(),
                    b: r.b.clone(),
                    psd_a2_hz: 4.0 * nz::K_B * temperature / r.r_ohm,
                }));
            }
        }
        if kind == "bjt" || kind == "jfet" {
            for e in els {
                let Element::Device(d) = e else { continue };
                let component = ctx.types.get(&d.model).unwrap_or(&d.model);
                let (kf, af) = flicker_of(ctx, component)?;
                out.push(Element::TransistorNoise(TransistorNoise {
                    name: format!("BN_{}", d.name),
                    device: d.name.clone(),
                    family: kind.to_string(),
                    temperature_k: temperature,
                    kf,
                    af,
                }));
            }
        }
    } else if kind == "device" {
        for e in els {
            let Element::Device(d) = e else { continue };
            let Some((_, m)) = ctx.models.iter().find(|(_, m)| m.name() == d.model) else {
                continue;
            };
            let pentode = match m {
                DeviceModel::Triode(_) => false,
                DeviceModel::Pentode(_) => true,
                _ => continue,
            };
            let n = ctx.parallel.get(m.name()).copied().unwrap_or(1);
            out.push(Element::TubeNoise(TubeNoise {
                name: format!("BN_{}", d.name),
                device: d.name.clone(),
                shot_k: nz::shot_k(),
                partition: if pentode { nz::PARTITION } else { 0.0 },
                flicker_v2: kf / n as f64,
            }));
        }
    }
    Ok(out)
}

/// The build's noise (Python's `_noise`).
fn noise_setting(ctx: &Context, noise: Noise) -> Result<Option<(u64, f64, f64, f64)>, Error> {
    let block = ctx.spec.noise.as_ref();
    let seed = match noise {
        Noise::Off => return Ok(None),
        Noise::File if block.is_none() => return Ok(None),
        Noise::File | Noise::On => match block.and_then(|b| b.get("seed")) {
            Some(Value::Int(i)) => *i as u64,
            _ => 0,
        },
        Noise::Seed(s) => s,
    };
    let get = |k: &str, default: f64| -> Result<f64, Error> {
        match block.and_then(|b| b.get(k)) {
            None => Ok(default),
            Some(x) => {
                let w = format!("noise.{k}");
                let v = ctx.physical(&w, x)?;
                ctx.float(&w, &v)
            }
        }
    };
    Ok(Some((
        seed,
        get("temperature_k", nz::RESISTOR_T_K)?,
        get("flicker_v2", nz::FLICKER_V2)?,
        get("mains_rms", nz::MAINS_RMS)?,
    )))
}

impl Context<'_> {
    fn fail(&self, where_: &str, msg: impl std::fmt::Display) -> Error {
        Error(format!("{}: {where_}: {msg}", self.spec.path.display()))
    }

    fn reference(&self, where_: &str, key: &str) -> Result<Value, Error> {
        if let Some(v) = self.q.get(key) {
            return Ok(v.clone());
        }
        if self.spec.device_params.contains(key) {
            return Ok(Value::Null); // null: the device file's value
        }
        Err(self.fail(where_, format!("unknown parameter '{key}'")))
    }

    /// A physical value: a parameter key or {value, source}; never a bare number.
    fn physical(&self, where_: &str, x: &Value) -> Result<Value, Error> {
        match x {
            Value::Str(k) => self.reference(where_, k),
            Value::Map(m) if m.contains("value") => {
                let ok = m
                    .get("source")
                    .is_some_and(|s| !s.py_str().trim().is_empty());
                if !ok {
                    return Err(self.fail(where_, "an inline value needs a `source`"));
                }
                Ok(m.get("value").unwrap().clone())
            }
            _ => Err(self.fail(
                where_,
                format!("{x}: give a parameter key or {{value, source}}"),
            )),
        }
    }

    /// A structural number (a ratio, phase, position, count) or a physical value.
    fn number(&self, where_: &str, x: &Value) -> Result<Value, Error> {
        match x {
            Value::Int(_) | Value::Float(_) => Ok(x.clone()),
            _ => self.physical(where_, x),
        }
    }

    fn count(&self, where_: &str, x: &Value) -> Result<i64, Error> {
        let v = self.number(where_, x)?;
        match v.as_f64() {
            Some(f) if f.trunc() == f && f >= 1.0 => Ok(f as i64),
            _ => Err(self.fail(where_, format!("{} is not a count", v.py_str()))),
        }
    }

    /// A name (a device file, a material): a parameter holding it, or the name.
    fn text(&self, where_: &str, x: &Value) -> Result<String, Error> {
        let Value::Str(s) = x else {
            return Err(self.fail(where_, format!("{x} is not a name")));
        };
        Ok(match self.q.get(s) {
            Some(v) => v.py_str(),
            None => s.clone(),
        })
    }

    fn model(&mut self, where_: &str, key: &Value) -> Result<String, Error> {
        let k = key.py_str();
        if !matches!(key, Value::Str(_)) || !self.models.iter().any(|(m, _)| *m == k) {
            return Err(self.fail(where_, format!("unknown device {key} (not in `devices`)")));
        }
        self.used_devices.insert(k.clone());
        Ok(k)
    }

    fn model_of(&self, key: &str) -> &DeviceModel {
        &self.models.iter().find(|(k, _)| k == key).unwrap().1
    }

    fn float(&self, where_: &str, v: &Value) -> Result<f64, Error> {
        v.as_f64()
            .ok_or_else(|| self.fail(where_, format!("{v} is not a number")))
    }
}

// --- Macro parts -------------------------------------------------------------------------

#[derive(Clone, Copy, PartialEq)]
enum Kind {
    Physical,
    Number,
    Count,
    Device,
    Raw,
}

/// A param: its kind and default (None: required; Some(Null): defaults to None).
struct Param(&'static str, Kind, Option<Value>);

struct Macro {
    n_nodes: Option<usize>,
    params: Vec<Param>,
    toleranced: bool,
}

const MACROS: [&str; 37] = [
    "R",
    "C",
    "L",
    "K",
    "G",
    "V",
    "sine",
    "mains",
    "device",
    "pot",
    "rheostat",
    "tapped_pot",
    "t_pad",
    "switch",
    "transformer",
    "bridge",
    "vr_tube",
    "bjt",
    "jfet",
    "noise_source",
    "capsule",
    "capsule_dual",
    "moving_coil",
    "ribbon_motor",
    "speaker",
    "plate",
    "spring_tank",
    "tape",
    "harp",
    "wurli_reeds",
    "barkhausen",
    "clav_strings",
    "nova_keys",
    "nickel_keys",
    "invented_keys",
    "reed_keys",
    "opamp",
];

/// The macros that take one more, optional node (builder.py's `optional_nodes`): a stereo
/// medium's `out_r`, an open-collector op-amp's `v_minus`.
const ONE_MORE_NODE: &[&str] = &["plate", "spring_tank", "opamp", "tape", "speaker"];

fn macro_of(kind: &str) -> Macro {
    use Kind::*;
    let p = |n, k| Param(n, k, None);
    let opt = |n, k| Param(n, k, Some(Value::Null));
    let num = |n, v: f64| Param(n, Number, Some(Value::Float(v)));
    let (n_nodes, params, toleranced) = match kind {
        "R" => (
            Some(2),
            vec![
                p("r", Physical),
                Param("parallel", Count, Some(Value::Int(1))),
            ],
            true,
        ),
        "C" => (Some(2), vec![p("c", Physical), opt("v0", Physical)], true),
        "L" => (Some(2), vec![p("l", Physical)], false),
        "K" => (Some(2), vec![p("k", Physical)], false),
        "G" => (Some(4), vec![p("gm", Physical)], false),
        "V" => (Some(2), vec![p("v", Physical)], false),
        "sine" => (
            Some(2),
            vec![
                p("amplitude_v", Physical),
                p("freq_hz", Physical),
                num("offset_v", 0.0),
                num("phase_deg", 0.0),
            ],
            false,
        ),
        "mains" => (
            Some(2),
            vec![p("v_rms", Physical), num("phase_deg", 0.0)],
            false,
        ),
        "device" => (None, vec![p("model", Device)], false),
        "bjt" => (Some(3), vec![p("model", Device)], false),
        "noise_source" => (Some(2), vec![p("psd_a2_hz", Physical)], false),
        "jfet" => (Some(3), vec![p("model", Device)], false),
        "pot" => (
            Some(3),
            vec![
                p("r", Physical),
                p("at", Number),
                opt("taper_mid", Physical),
                num("reverse", 0.0),
            ],
            true,
        ),
        "rheostat" => (
            Some(2),
            vec![
                p("r", Physical),
                p("at", Number),
                opt("taper_mid", Physical),
                num("reverse", 0.0),
            ],
            true,
        ),
        "tapped_pot" => (
            Some(4),
            vec![p("r", Physical), p("at", Number), p("tap", Number)],
            true,
        ),
        "t_pad" => (Some(3), vec![p("z", Physical), p("atten_db", Number)], true),
        "switch" => (None, vec![p("parts", Raw)], false),
        "transformer" => (
            None,
            vec![
                opt("core", Raw),
                opt("turns", Physical),
                opt("leakage_h", Physical),
                opt("leak_couplings", Raw),
                opt("interwinding", Raw),
                opt("component", Raw),
                opt("shields", Raw),
            ],
            false,
        ),
        "bridge" => (
            Some(4),
            vec![
                p("model", Device),
                opt("arm_c_f_per_area", Physical),
                opt("area", Physical),
            ],
            false,
        ),
        "vr_tube" => (
            Some(3),
            vec![
                p("model", Device),
                p("operating_v", Physical),
                p("ref_current_a", Physical),
            ],
            false,
        ),
        "plate" => (
            Some(3),
            vec![
                p("component", Raw),
                p("decay_500hz_s", Physical),
                num("stereo", 1.0),
            ],
            false,
        ),
        "spring_tank" => (
            Some(3),
            vec![p("component", Raw), num("stereo", 1.0)],
            false,
        ),
        "harp" => (
            Some(1),
            {
                let mut v = vec![
                    p("component", Raw),
                    p("rate_hz", Physical),
                    p("contact_rate_hz", Physical),
                ];
                v.extend(HARP_IMPERFECTION.iter().map(|k| opt(k, Physical)));
                v.push(opt("sym_on", Physical));
                v.push(opt("sym_amount", Physical));
                v
            },
            false,
        ),
        "barkhausen" => (
            Some(1),
            vec![
                p("material", Raw),
                p("path_m", Physical),
                p("stress", Physical),
                p("seed", Number),
            ],
            false,
        ),
        "wurli_reeds" => (
            Some(1),
            vec![
                p("component", Raw),
                p("rate_hz", Physical),
                p("contact_rate_hz", Physical),
            ],
            false,
        ),
        "clav_strings" => (
            Some(3),
            [
                p("component", Raw),
                p("rate_hz", Physical),
                p("contact_rate_hz", Physical),
            ]
            .into_iter()
            .chain(CLAV_WEAR.iter().map(|k| opt(k, Physical)))
            .collect(),
            false,
        ),
        "nickel_keys" => (
            Some(1),
            vec![
                p("component", Raw),
                p("rate_hz", Physical),
                p("step_hz", Physical),
                p("sustain", Number),
                p("polarize", Number),
                p("max_keys", Count),
            ],
            false,
        ),
        "invented_keys" => (
            Some(1),
            [
                p("component", Raw),
                p("rate_hz", Physical),
                p("max_keys", Count),
            ]
            .into_iter()
            .chain(INVENTED_KEYS_PANEL.iter().map(|k| num(k, 0.0)))
            .collect(),
            false,
        ),
        "reed_keys" => (
            Some(4),
            vec![
                p("component", Raw),
                p("step_hz", Physical),
                p("v_per_a", Physical),
            ],
            false,
        ),
        "nova_keys" => (
            None,
            [
                p("component", Raw),
                p("first_key", Count),
                p("last_key", Count),
                p("mellow", Number),
                p("normal_vibrato", Number),
                p("small_vibrato", Number),
                p("v_per_a", Physical),
            ]
            .into_iter()
            .chain(NOVA_WEAR.iter().map(|k| opt(k, Physical)))
            .collect(),
            false,
        ),
        "tape" => (
            Some(3),
            std::iter::once(p("component", Raw))
                .chain(crate::tape::VALUES.iter().map(|k| {
                    if crate::tape::OWN_BIAS.contains(k) {
                        opt(k, Physical)
                    } else {
                        p(k, Physical)
                    }
                }))
                .chain(std::iter::once(opt("bias_substeps", Count)))
                .chain(crate::tape::TRANSPORT.iter().map(|k| opt(k, Physical)))
                .chain(std::iter::once(opt("reduction", Raw)))
                .chain(std::iter::once(opt("reduction_bias", Raw)))
                .chain(std::iter::once(opt("supply", Raw)))
                .chain(std::iter::once(opt("supply_nominal_hz", Physical)))
                .chain(std::iter::once(opt("crosstalk_group", Raw)))
                .chain(std::iter::once(opt("crosstalk_track", Count)))
                .chain(crate::tape::CROSSTALK.iter().map(|k| opt(k, Physical)))
                .chain(std::iter::once(opt("sync_l_h", Physical)))
                .chain(std::iter::once(opt("cell_m", Physical)))
                .collect(),
            false,
        ),
        "capsule" => (
            Some(3),
            vec![p("component", Raw), p("polarization_v", Physical)],
            false,
        ),
        "opamp" => (
            Some(3),
            vec![
                p("a0", Physical),
                p("gbw_hz", Physical),
                p("r_out_ohm", Physical),
                p("r_in_ohm", Physical),
                opt("clamp", Device),
                opt("swing_v", Physical),
                opt("slew_v_per_s", Physical),
                opt("open_collector", Device),
                // Noise (CHAINS_PLAN.md NH2): read only under the circuit's noise.
                opt("en_v_rthz", Physical),
                opt("in_a_rthz", Physical),
                opt("en_corner_hz", Physical),
                opt("in_corner_hz", Physical),
            ],
            false,
        ),
        "moving_coil" => (Some(4), vec![p("component", Raw)], false),
        "ribbon_motor" => (
            Some(4),
            vec![p("component", Raw), opt("stop", Number)],
            false,
        ),
        "capsule_dual" => (
            Some(5),
            vec![
                p("component", Raw),
                p("polarization_front_v", Physical),
                Param("polarization_rear_v", Physical, Some(Value::Float(0.0))),
            ],
            false,
        ),
        "speaker" => (
            Some(3),
            vec![
                p("component", Raw),
                p("distance_m", Physical),
                p("width_m", Physical),
                p("height_m", Physical),
                p("depth_m", Physical),
                Param("offset_x_m", Physical, Some(Value::Float(0.0))),
                Param("offset_y_m", Physical, Some(Value::Float(0.0))),
                Param("readout", Number, Some(Value::Float(1.0))),
                Param("series", Number, Some(Value::Float(1.0))),
                Param("box_m3", Physical, Some(Value::Float(0.0))),
            ],
            false,
        ),
        _ => unreachable!("{kind}"),
    };
    Macro {
        n_nodes,
        params,
        toleranced,
    }
}

type Args = HashMap<&'static str, Value>;

fn resolve_params(ctx: &mut Context, name: &str, m: &Macro, entry: &Map) -> Result<Args, Error> {
    let mut out = Args::new();
    for Param(k, kind, default) in &m.params {
        let Some(x) = entry.get(k) else {
            match default {
                None => return Err(ctx.fail(name, format!("needs `{k}`"))),
                Some(d) => {
                    out.insert(k, d.clone());
                    continue;
                }
            }
        };
        let w = format!("{name}.{k}");
        let v = match kind {
            Kind::Physical => ctx.physical(&w, x)?,
            Kind::Number => ctx.number(&w, x)?,
            Kind::Count => Value::Int(ctx.count(&w, x)?),
            Kind::Device => Value::Str(ctx.model(&w, x)?),
            Kind::Raw => x.clone(),
        };
        out.insert(k, v);
    }
    Ok(out)
}

fn expand_part(
    ctx: &mut Context,
    name: &str,
    entry: &Value,
    extra: &[&str],
) -> Result<Vec<Element>, Error> {
    let Some(entry) = entry.as_map() else {
        return Err(ctx.fail(name, "a part is a mapping {<macro>: <connection>, ...}"));
    };
    let kinds: Vec<&str> = entry.keys().filter(|k| MACROS.contains(k)).collect();
    if kinds.len() != 1 {
        let mut all = MACROS.to_vec();
        all.sort_unstable();
        return Err(ctx.fail(
            name,
            format!("needs exactly one macro of {all:?}, has {kinds:?}"),
        ));
    }
    let kind = kinds[0];
    let m = macro_of(kind);
    let mut unknown: Vec<&str> = entry
        .keys()
        .filter(|k| {
            *k != kind
                && !m.params.iter().any(|p| p.0 == *k)
                && !PART_KEYS.contains(k)
                && !extra.contains(k)
        })
        .collect();
    unknown.sort_unstable();
    if !unknown.is_empty() {
        return Err(ctx.fail(name, format!("{kind}: unknown keys {unknown:?}")));
    }
    let conn = entry.get(kind).unwrap();
    let nodes: Vec<String> = match m.n_nodes {
        Some(n) => {
            // A stereo medium's optional last node (`out_r`): builder.py's optional_nodes.
            let top = n + usize::from(ONE_MORE_NODE.contains(&kind));
            match conn.as_list() {
                Some(l) if (n..=top).contains(&l.len()) => l.iter().map(Value::py_str).collect(),
                _ => {
                    let count = if top == n {
                        format!("{n}")
                    } else {
                        format!("{n}-{top}")
                    };
                    return Err(ctx.fail(name, format!("{kind} takes {count} nodes, got {conn}")));
                }
            }
        }
        None => Vec::new(),
    };
    let a = resolve_params(ctx, name, &m, entry)?;
    let els = expand(ctx, kind, name, conn, &nodes, &a)?;
    if kind == "transformer" {
        let ws = els
            .iter()
            .filter_map(|e| match e {
                Element::Winding(w) => Some((w.name.clone(), w.turns)),
                _ => None,
            })
            .collect();
        ctx.winding_parts.insert(name.to_string(), ws);
    }
    if kind == "mains" {
        ctx.mains_sines.push(name.to_string());
    }
    let tol = entry
        .get("tolerance")
        .cloned()
        .or_else(|| ctx.section_tolerance.clone())
        .unwrap_or(Value::Null);
    let none = Value::Str("none".into());
    if !tol.is_null() && tol != none {
        return Err(ctx.fail(
            name,
            format!("tolerance: {tol} (a part's class is in the tolerance block)"),
        ));
    }
    let mut els = els;
    if m.toleranced
        && tol != none
        && let Some(t) = &ctx.tolerance
    {
        ctx.designators.insert(name.to_string());
        match t.apply(els.clone(), name) {
            Ok(applied) => els = applied,
            Err(missing) => ctx.missing_class.extend(missing),
        }
    }
    if ctx.noise.is_some() {
        let extra = noise_elements(ctx, kind, name, entry, &els)?;
        els.extend(extra);
    }
    if ctx.heaters.is_some() && kind == "device" {
        let extra = heated_elements(ctx, &els)?;
        els.extend(extra);
    }
    Ok(els)
}

fn n2(nodes: &[String]) -> (&str, &str) {
    (&nodes[0], &nodes[1])
}

fn expand(
    ctx: &mut Context,
    kind: &str,
    name: &str,
    conn: &Value,
    nodes: &[String],
    a: &Args,
) -> Result<Vec<Element>, Error> {
    let f = |k: &str| -> Result<f64, Error> { ctx.float(&format!("{name}.{k}"), &a[k]) };
    let opt = |k: &str| -> Result<Option<f64>, Error> {
        match &a[k] {
            Value::Null => Ok(None),
            v => Ok(Some(ctx.float(&format!("{name}.{k}"), v)?)),
        }
    };
    let s = String::from;
    Ok(match kind {
        "R" => {
            let r = f("r")?;
            let parallel = a["parallel"].as_f64().unwrap();
            let r = if parallel == 1.0 { r } else { r / parallel };
            let (x, y) = n2(nodes);
            vec![parts::resistor(name, x, y, r)]
        }
        "C" => {
            let (x, y) = n2(nodes);
            let mut el = parts::capacitor(name, x, y, f("c")?);
            if let (Some(v0), Element::Capacitor(c)) = (opt("v0")?, &mut el) {
                c.v0_v = Some(v0);
            }
            vec![el]
        }
        "L" => vec![Element::Inductor(Inductor {
            name: s(name),
            a: nodes[0].clone(),
            b: nodes[1].clone(),
            l_h: f("l")?,
        })],
        "K" => vec![Element::Coupling(Coupling {
            name: s(name),
            l_a: nodes[0].clone(),
            l_b: nodes[1].clone(),
            k: f("k")?,
        })],
        "G" => vec![Element::Vccs(Vccs {
            name: s(name),
            pos: nodes[0].clone(),
            neg: nodes[1].clone(),
            ctrl_pos: nodes[2].clone(),
            ctrl_neg: nodes[3].clone(),
            gm_s: f("gm")?,
        })],
        "V" => vec![Element::VoltageSource(VoltageSource {
            name: s(name),
            pos: nodes[0].clone(),
            neg: nodes[1].clone(),
            dc_v: f("v")?,
        })],
        "sine" => vec![Element::SineSource(SineSource {
            name: s(name),
            pos: nodes[0].clone(),
            neg: nodes[1].clone(),
            offset_v: f("offset_v")?,
            amplitude_v: f("amplitude_v")?,
            freq_hz: f("freq_hz")?,
            phase_deg: f("phase_deg")?,
        })],
        "mains" => {
            let Some(m) = ctx.spec.mains.clone() else {
                return Err(ctx.fail(name, "a mains part needs the file's `mains` block"));
            };
            let get = |k: &str| m.get(k).cloned().unwrap_or(Value::Null);
            let mains_v = ctx.reference("mains", &get("v_rms").py_str())?;
            let rated = ctx.physical("mains.rated_v_rms", &get("rated_v_rms"))?;
            let hz = ctx.reference("mains", &get("hz").py_str())?;
            vec![parts::mains_sine(
                name,
                &nodes[0],
                &nodes[1],
                f("v_rms")?,
                ctx.float("mains", &mains_v)?,
                ctx.float("mains.rated_v_rms", &rated)?,
                ctx.float("mains", &hz)?,
                f("phase_deg")?,
            )]
        }
        "device" => {
            let key = a["model"].as_str().unwrap();
            let model = ctx.model_of(key).clone();
            if matches!(model, DeviceModel::Bjt(_)) {
                return Err(ctx.fail(
                    name,
                    "a BJT is placed with a `bjt` part (its series R and junction C)",
                ));
            }
            if matches!(model, DeviceModel::Jfet(_)) {
                return Err(ctx.fail(
                    name,
                    "a JFET is placed with a `jfet` part (its series R and gate C)",
                ));
            }
            let pins = model.pins();
            match conn.as_list() {
                Some(l) if l.len() == pins.len() => {
                    let nodes: Vec<String> = l.iter().map(Value::py_str).collect();
                    match &model {
                        DeviceModel::Thyratron(t) if ctx.events => {
                            vec![events_element(ctx, key, t, name, &nodes)?]
                        }
                        _ => vec![Element::Device(Device {
                            name: s(name),
                            model: model.name().to_string(),
                            nodes,
                        })],
                    }
                }
                _ => {
                    return Err(ctx.fail(
                        name,
                        format!("device {} has pins {pins:?}, got {conn}", model.name()),
                    ));
                }
            }
        }
        "pot" => parts::pot(
            name,
            &nodes[0],
            &nodes[1],
            &nodes[2],
            f("r")?,
            f("at")?,
            opt("taper_mid")?,
            f("reverse")? != 0.0,
        )
        .map_err(|e| ctx.fail(name, e.0))?,
        // A signal source, always on (Python's `noise_source` macro).
        "noise_source" => vec![Element::NoiseCurrent(NoiseCurrent {
            name: name.to_string(),
            a: nodes[0].clone(),
            b: nodes[1].clone(),
            psd_a2_hz: f("psd_a2_hz")?,
        })],
        "rheostat" => vec![
            parts::rheostat(
                name,
                &nodes[0],
                &nodes[1],
                f("r")?,
                f("at")?,
                opt("taper_mid")?,
                f("reverse")? != 0.0,
            )
            .map_err(|e| ctx.fail(name, e.0))?,
        ],
        "tapped_pot" => parts::tapped_pot(
            name,
            &nodes[0],
            &nodes[1],
            &nodes[2],
            &nodes[3],
            f("r")?,
            f("at")?,
            f("tap")?,
        ),
        "t_pad" => parts::t_pad(
            name,
            &nodes[0],
            &nodes[1],
            &nodes[2],
            f("z")?,
            f("atten_db")?,
        ),
        "switch" => return switch(ctx, name, conn, &a["parts"]),
        "transformer" => return transformer(ctx, name, conn, a),
        "bridge" => {
            let mut c = 0.0;
            if let Some(per_area) = opt("arm_c_f_per_area")? {
                let Some(area) = opt("area")? else {
                    return Err(ctx.fail(name, "arm_c_f_per_area needs `area`"));
                };
                c = per_area * area;
            }
            let model = ctx.model_of(a["model"].as_str().unwrap());
            parts::bridge(name, [&nodes[0], &nodes[1], &nodes[2], &nodes[3]], model, c)
        }
        "bjt" => {
            let DeviceModel::Bjt(model) = ctx.model_of(a["model"].as_str().unwrap()).clone() else {
                let m = ctx
                    .model_of(a["model"].as_str().unwrap())
                    .name()
                    .to_string();
                return Err(ctx.fail(name, format!("bjt: {m} is not a BJT")));
            };
            if !name.to_uppercase().starts_with('Q') {
                return Err(ctx.fail(name, "a bjt part's name starts with Q (its SPICE element)"));
            }
            parts::bjt(name, &nodes[0], &nodes[1], &nodes[2], &model)
        }
        "jfet" => {
            let DeviceModel::Jfet(model) = ctx.model_of(a["model"].as_str().unwrap()).clone()
            else {
                let m = ctx
                    .model_of(a["model"].as_str().unwrap())
                    .name()
                    .to_string();
                return Err(ctx.fail(name, format!("jfet: {m} is not a JFET")));
            };
            if !name.to_uppercase().starts_with('J') {
                return Err(ctx.fail(name, "a jfet part's name starts with J (its SPICE element)"));
            }
            parts::jfet(name, &nodes[0], &nodes[1], &nodes[2], &model)
        }
        "vr_tube" => {
            let DeviceModel::JunctionDiode(model) = ctx.model_of(a["model"].as_str().unwrap())
            else {
                return Err(ctx.fail(
                    name,
                    "vr_tube: the model is a junction diode (the tube's slope)",
                ));
            };
            parts::vr_tube(
                name,
                [&nodes[0], &nodes[1], &nodes[2]],
                model,
                f("operating_v")?,
                f("ref_current_a")?,
            )
        }
        "opamp" => {
            let (p, m, o) = (nodes[0].as_str(), nodes[1].as_str(), nodes[2].as_str());
            let clamp = match a["clamp"].as_str() {
                Some(key) => {
                    let Some(swing) = opt("swing_v")? else {
                        return Err(ctx.fail(name, "a clamp needs swing_v"));
                    };
                    Some((ctx.model_of(key).name().to_string(), swing))
                }
                None => None,
            };
            let slew = opt("slew_v_per_s")?;
            let oc = match a["open_collector"].as_str() {
                Some(key) => match ctx.model_of(key).clone() {
                    DeviceModel::Bjt(model) => Some(model),
                    other => {
                        let m = other.name().to_string();
                        return Err(
                            ctx.fail(name, format!("opamp: open_collector {m} is not a BJT"))
                        );
                    }
                },
                None => None,
            };
            if (slew.is_some() || oc.is_some()) && clamp.is_none() {
                return Err(ctx.fail(
                    name,
                    format!("op-amp {name}: slew_v_per_s and open_collector need a clamp"),
                ));
            }
            let v_minus = nodes.get(3).map(|s| s.as_str());
            match (&oc, v_minus) {
                (Some(_), None) => {
                    return Err(ctx.fail(
                        name,
                        format!("op-amp {name}: an open collector needs the v_minus node"),
                    ));
                }
                (None, Some(_)) => {
                    return Err(ctx.fail(
                        name,
                        format!("op-amp {name}: a v_minus node is only for an open collector"),
                    ));
                }
                _ => {}
            }
            parts::opamp(
                name,
                p,
                m,
                o,
                f("a0")?,
                f("gbw_hz")?,
                f("r_out_ohm")?,
                f("r_in_ohm")?,
                clamp.as_ref().map(|(k, v)| (k.as_str(), *v)),
                slew,
                oc.as_ref().zip(v_minus),
            )
        }
        "capsule" => return capsule_part(ctx, name, nodes, a),
        "capsule_dual" => return capsule_dual_part(ctx, name, nodes, a),
        "moving_coil" => return moving_coil_part(ctx, name, nodes, a, false),
        "ribbon_motor" => return moving_coil_part(ctx, name, nodes, a, true),
        "speaker" => return speaker_part(ctx, name, nodes, a),
        "plate" => return plate_part(ctx, name, nodes, a),
        "spring_tank" => return spring_tank_part(ctx, name, nodes, a),
        "tape" => return tape_part(ctx, name, nodes, a),
        "harp" => return harp_part(ctx, name, nodes, a),
        "wurli_reeds" => return wurli_reeds_part(ctx, name, nodes, a),
        "barkhausen" => return barkhausen_part(ctx, name, nodes, a),
        "clav_strings" => return clav_strings_part(ctx, name, nodes, a),
        "nova_keys" => return nova_keys_part(ctx, name, conn, a),
        "nickel_keys" => return nickel_keys_part(ctx, name, nodes, a),
        "invented_keys" => return invented_keys_part(ctx, name, nodes, a),
        "reed_keys" => return reed_keys_part(ctx, name, nodes, a),
        _ => unreachable!("{kind}"),
    })
}

fn capsule_part(
    ctx: &mut Context,
    name: &str,
    nodes: &[String],
    a: &Args,
) -> Result<Vec<Element>, Error> {
    let where_ = format!("{name}.component");
    let reference = ctx.text(&where_, &a["component"])?;
    let model = versions::require_pinned(&ctx.lib.components_dir(), &reference)
        .and_then(|r| ctx.lib.capsule(&r.to_string()))
        .map_err(|e| ctx.fail(&where_, e.0))?;
    let e0 = ctx.float(&format!("{name}.polarization_v"), &a["polarization_v"])?;
    Ok(crate::capsule::capsule(
        name, &nodes[0], &nodes[1], &nodes[2], &model, e0,
    ))
}

fn capsule_dual_part(
    ctx: &mut Context,
    name: &str,
    nodes: &[String],
    a: &Args,
) -> Result<Vec<Element>, Error> {
    let where_ = format!("{name}.component");
    let reference = ctx.text(&where_, &a["component"])?;
    let model = versions::require_pinned(&ctx.lib.components_dir(), &reference)
        .and_then(|r| ctx.lib.dual_capsule(&r.to_string()))
        .map_err(|e| ctx.fail(&where_, e.0))?;
    let ef = ctx.float(
        &format!("{name}.polarization_front_v"),
        &a["polarization_front_v"],
    )?;
    let er = ctx.float(
        &format!("{name}.polarization_rear_v"),
        &a["polarization_rear_v"],
    )?;
    Ok(crate::capsule::capsule_dual(
        name, &nodes[0], &nodes[1], &nodes[2], &nodes[3], &nodes[4], &model, ef, er,
    ))
}

fn moving_coil_part(
    ctx: &mut Context,
    name: &str,
    nodes: &[String],
    a: &Args,
    ribbon: bool,
) -> Result<Vec<Element>, Error> {
    let where_ = format!("{name}.component");
    let reference = ctx.text(&where_, &a["component"])?;
    let model = versions::require_pinned(&ctx.lib.components_dir(), &reference)
        .and_then(|r| {
            if ribbon {
                ctx.lib.ribbon_motor(&r.to_string())
            } else {
                ctx.lib.moving_coil(&r.to_string())
            }
        })
        .map_err(|e| ctx.fail(&where_, e.0))?;
    let model = if ribbon {
        let w = format!("{name}.stop");
        let stop = match &a["stop"] {
            Value::Null => None,
            v => match v.as_f64() {
                Some(f) if f.trunc() == f && f >= 0.0 && !matches!(v, Value::Bool(_)) => {
                    Some(f as i64)
                }
                _ => return Err(ctx.fail(&w, format!("{} is not a stop (0, 1, ...)", v.py_str()))),
            },
        };
        match stop {
            Some(_) => crate::moving_coil::at_stop(&model, stop).map_err(|e| ctx.fail(&w, e.0))?,
            None => model,
        }
    } else {
        model
    };
    crate::moving_coil::moving_coil(name, &nodes[0], &nodes[1], &nodes[2], &nodes[3], &model)
}

fn speaker_part(
    ctx: &mut Context,
    name: &str,
    nodes: &[String],
    a: &Args,
) -> Result<Vec<Element>, Error> {
    let where_ = format!("{name}.component");
    let reference = ctx.text(&where_, &a["component"])?;
    let model = versions::require_pinned(&ctx.lib.components_dir(), &reference)
        .and_then(|r| ctx.lib.speaker(&r.to_string()))
        .map_err(|e| ctx.fail(&where_, e.0))?;
    let f = |k: &str| ctx.float(&format!("{name}.{k}"), &a[k]);
    let cab = Cabinet {
        width_m: f("width_m")?,
        height_m: f("height_m")?,
        depth_m: f("depth_m")?,
        offset_x_m: f("offset_x_m")?,
        offset_y_m: f("offset_y_m")?,
    };
    let distance = f("distance_m")?;
    let series = f("series")?;
    if series < 1.0 || series.fract() != 0.0 {
        return Err(ctx.fail(
            &format!("{name}.series"),
            format!("{series}: a whole number of drivers, 1 or more"),
        ));
    }
    let box_m3 = f("box_m3")?;
    if box_m3 < 0.0 {
        return Err(ctx.fail(
            &format!("{name}.box_m3"),
            format!("{box_m3}: a closed box's volume, or 0 for none"),
        ));
    }
    let readout = f("readout")?;
    let field = nodes.get(3).map(String::as_str);
    if field.is_some() != model.field.is_some() {
        return Err(ctx.fail(
            name,
            "a field winding needs the fourth node (field), and only then",
        ));
    }
    if field.is_some() {
        if series != 1.0 {
            return Err(ctx.fail(
                name,
                format!("speaker {name}: a field winding drives one driver (series 1)"),
            ));
        }
        ctx.macro_models.extend(speaker::field_model(name, &model));
    }
    // `readout: 0`: this speaker is only a load (its terminal voltage on `out`), whatever the build.
    if !ctx.speaker_readout || readout == 0.0 {
        return Ok(speaker::terminal(
            name, &nodes[0], &nodes[1], &nodes[2], &model, series, field, box_m3,
        ));
    }
    Ok(speaker::speaker(
        name, &nodes[0], &nodes[1], &nodes[2], &model, &cab, distance, series, field, box_m3,
    ))
}

fn tape_part(
    ctx: &mut Context,
    name: &str,
    nodes: &[String],
    a: &Args,
) -> Result<Vec<Element>, Error> {
    let where_ = format!("{name}.component");
    let reference = ctx.text(&where_, &a["component"])?;
    let model = versions::require_pinned(&ctx.lib.components_dir(), &reference)
        .and_then(|r| ctx.lib.tape(&r.to_string()))
        .map_err(|e| ctx.fail(&where_, e.0))?;
    let m = match &a["bias_substeps"] {
        Value::Null => None,
        x => Some(ctx.count(&format!("{name}.bias_substeps"), x)? as usize),
    };
    let mut v = [0.0; 16];
    for (x, k) in v.iter_mut().zip(crate::tape::VALUES) {
        let null = a[k].is_null();
        if crate::tape::OWN_BIAS.contains(&k) {
            if m.is_none() && null {
                return Err(ctx.fail(
                    &format!("{name}.{k}"),
                    "required (or bias_substeps: the literal bias)",
                ));
            }
            if m.is_some() {
                if !null {
                    return Err(ctx.fail(
                        &format!("{name}.{k}"),
                        "not read with bias_substeps (the literal bias)",
                    ));
                }
                continue;
            }
        }
        *x = ctx.float(&format!("{name}.{k}"), &a[k])?;
    }
    let given = crate::tape::TRANSPORT
        .iter()
        .filter(|k| !a[**k].is_null())
        .count();
    let mut tr = [0.0; 13];
    if given > 0 {
        for (x, k) in tr.iter_mut().zip(crate::tape::TRANSPORT) {
            if a[k].is_null() {
                return Err(ctx.fail(
                    &format!("{name}.{k}"),
                    "the transport's values go all or none",
                ));
            }
            *x = ctx.float(&format!("{name}.{k}"), &a[k])?;
        }
    }
    let supply = match (&a["supply"], &a["supply_nominal_hz"]) {
        (Value::Null, Value::Null) => None,
        (Value::Null, _) => {
            return Err(ctx.fail(
                &format!("{name}.supply_nominal_hz"),
                "only with a supply node",
            ));
        }
        (_, Value::Null) => {
            return Err(ctx.fail(
                &format!("{name}.supply_nominal_hz"),
                "required with a supply",
            ));
        }
        (node, hz) => {
            if given == 0 {
                return Err(ctx.fail(
                    &format!("{name}.supply"),
                    "varispeed needs the transport's values",
                ));
            }
            Some((
                ctx.text(&format!("{name}.supply"), node)?,
                ctx.float(&format!("{name}.supply_nominal_hz"), hz)?,
            ))
        }
    };
    let mut els = crate::tape::tape(
        name,
        &nodes[0],
        &nodes[1],
        &nodes[2],
        &model,
        &v,
        m,
        (given > 0).then_some(&tr),
        supply.as_ref().map(|(n, hz)| (n.as_str(), *hz)),
    );
    // The cells' length (`builder.py`'s cell_m): absent, 7.62 per nominal bias wavelength.
    if !a["cell_m"].is_null() {
        let ds = ctx.float(&format!("{name}.cell_m"), &a["cell_m"])?;
        if ds.is_nan() || ds <= 0.0 {
            return Err(ctx.fail(&format!("{name}.cell_m"), "a length > 0"));
        }
        for e in &mut els {
            if let Element::Tape(t) = e {
                t.medium.ds_m = ds;
            }
        }
    }
    // Sel-Sync: the record head as a playback head, its EMF behind its coil to the 4th node.
    if nodes.len() == 4 {
        if a["sync_l_h"].is_null() {
            return Err(ctx.fail(
                &format!("{name}.sync_l_h"),
                "required with a sync node (Sel-Sync)",
            ));
        }
        if ctx.events && !a["reduction"].is_null() {
            return Err(ctx.fail(
                &format!("{name}.reduction"),
                "Sel-Sync is the full medium's (not a reduced one's)",
            ));
        }
        let l = ctx.float(&format!("{name}.sync_l_h"), &a["sync_l_h"])?;
        let (y, coil) = crate::tape::sync_coil(name, &nodes[3], l, v[11]);
        for e in &mut els {
            if let Element::Tape(t) = e {
                t.medium.sync = Some(circuitsim::tape_stream::TapeSync { h_per_a: v[12] });
                t.sync_out = Some(y.clone());
            }
        }
        els.extend(coil);
    } else if !a["sync_l_h"].is_null() {
        return Err(ctx.fail(
            &format!("{name}.sync_l_h"),
            "only with a sync node (the part's 4th)",
        ));
    }
    // The track's crosstalk on a tape of several: all or none.
    let keys = ["crosstalk_group", "crosstalk_track"]
        .into_iter()
        .chain(crate::tape::CROSSTALK);
    let given_x = keys.clone().filter(|k| !a[*k].is_null()).count();
    if given_x > 0 {
        if let Some(k) = keys.clone().find(|k| a[*k].is_null()) {
            return Err(ctx.fail(
                &format!("{name}.{k}"),
                "the crosstalk's values go all or none",
            ));
        }
        let mut xv = [0.0; 4];
        for (x, k) in xv.iter_mut().zip(crate::tape::CROSSTALK) {
            *x = ctx.float(&format!("{name}.{k}"), &a[k])?;
        }
        let x = circuitsim::tape_stream::TapeCrosstalk {
            group: ctx.text(&format!("{name}.crosstalk_group"), &a["crosstalk_group"])?,
            track: ctx.count(&format!("{name}.crosstalk_track"), &a["crosstalk_track"])? as usize,
            pitch_m: xv[0],
            unshielded: xv[1],
            contour_width_m: xv[2],
            core: xv[3],
        };
        if !a["reduction"].is_null() && ctx.events {
            return Err(ctx.fail(
                &format!("{name}.reduction"),
                "crosstalk is the full medium's (not a reduced one's)",
            ));
        }
        for e in &mut els {
            if let Element::Tape(t) = e {
                t.medium.crosstalk = Some(x.clone());
            }
        }
    }
    if !a["reduction_bias"].is_null() && a["reduction"].is_null() {
        return Err(ctx.fail(&format!("{name}.reduction_bias"), "only with a reduction"));
    }
    if !ctx.events || a["reduction"].is_null() {
        return Ok(els);
    }
    let where_ = format!("{name}.reduction");
    let table = ctx.text(&where_, &a["reduction"])?;
    let bias_control = if a["reduction_bias"].is_null() {
        None
    } else {
        let w = format!("{name}.reduction_bias");
        // A control's name, not its setting.
        let c = match &a["reduction_bias"] {
            Value::Str(s) => s.clone(),
            v => return Err(ctx.fail(&w, format!("{v} is not a control"))),
        };
        if !ctx.spec.controls.contains(&c) {
            return Err(ctx.fail(&w, format!("'{c}' is not a control")));
        }
        Some(c)
    };
    for e in els.iter_mut() {
        if let Element::Tape(t) = e {
            tape_reduction(
                ctx,
                &where_,
                &table,
                &reference,
                bias_control.as_deref(),
                &mut t.medium,
            )?;
        }
    }
    if let Some(m) = m {
        ctx.tape_islands.insert(m);
    }
    Ok(els)
}

/// numpy's `interp` (xp rising, fp held beyond its ends): Python's `builder._interp`.
fn interp(x: f64, xp: &[f64], fp: &[f64]) -> f64 {
    let n = xp.len();
    if x <= xp[0] {
        return fp[0];
    }
    if x >= xp[n - 1] {
        return fp[n - 1];
    }
    let j = (0..n - 1).find(|&i| xp[i + 1] > x).unwrap_or(n - 2);
    let slope = (fp[j + 1] - fp[j]) / (xp[j + 1] - xp[j]);
    slope * (x - xp[j]) + fp[j]
}

/// The tape part's medium reduced by config/tape_reductions/<name>.json (written by
/// scripts/tape_reduction.py for this medium; refused for any other), at its own bias or,
/// with bias_control, at that control's setting through the file's measured bias map:
/// Python's `builder._tape_reduction`.
fn tape_reduction(
    ctx: &Context,
    where_: &str,
    table: &str,
    component: &str,
    bias_control: Option<&str>,
    medium: &mut circuitsim::tape_stream::TapeParams,
) -> Result<(), Error> {
    let path = ctx
        .lib
        .config_dir()
        .join("tape_reductions")
        .join(format!("{table}.json"));
    let text = std::fs::read_to_string(&path).map_err(|e| {
        ctx.fail(
            where_,
            format!(
                "no {} ({e}; scripts/tape_reduction.py writes it)",
                path.display()
            ),
        )
    })?;
    let bad = |e: String| ctx.fail(where_, format!("{table}: {e}"));
    let d: serde_json::Value = serde_json::from_str(&text).map_err(|e| bad(e.to_string()))?;
    let tape: String = field(&d, "tape").map_err(bad)?;
    if tape != component {
        return Err(ctx.fail(
            where_,
            format!("{table}.json is for {tape}, not {component}"),
        ));
    }
    let full = serde_json::to_value(&*medium).map_err(|e| bad(e.to_string()))?;
    let made: serde_json::Map<String, serde_json::Value> = field(&d, "medium").map_err(bad)?;
    for (k, v) in &made {
        // Not the cells' length (builder.py's): the reduced tape plays on its own ds_m, and
        // the literal medium's (a tape part's cell_m) refines the reference, not the tape.
        if k == "ds_m" {
            continue;
        }
        let same = match (full.get(k), v) {
            (Some(serde_json::Value::Bool(a)), serde_json::Value::Bool(b)) => a == b,
            (Some(a), b) => a.as_f64().is_some() && a.as_f64() == b.as_f64(),
            (None, _) => false,
        };
        if !same {
            return Err(ctx.fail(
                where_,
                format!("{table}.json was made for another medium ({k}): rerun its script"),
            ));
        }
    }
    let mut bias: f64 = field(&d, "bias_a_m").map_err(bad)?;
    if let Some(control) = bias_control {
        let map = d
            .get("bias_map")
            .filter(|m| m.get("control").and_then(|c| c.as_str()) == Some(control))
            .ok_or_else(|| {
                ctx.fail(
                    where_,
                    format!("{table}.json has no bias map for {control}"),
                )
            })?;
        let xs: Vec<f64> = field(map, "x").map_err(bad)?;
        let bs: Vec<f64> = field(map, "bias_a_m").map_err(bad)?;
        let at = ctx.reference(where_, control)?;
        bias = interp(ctx.float(where_, &at)?, &xs, &bs);
    }
    let points: Vec<serde_json::Value> = field(&d, "points").map_err(bad)?;
    let points = points
        .iter()
        .map(|q| {
            Ok(circuitsim::tape_stream::ReductionPoint {
                bias_a_m: field(q, "bias_a_m")?,
                mx: field(q, "mx")?,
                slope: field(q, "slope")?,
                ax: field(q, "ax")?,
                ky: field(q, "ky")?,
                demag_d: field(q, "demag_d")?,
            })
        })
        .collect::<Result<Vec<_>, String>>()
        .map_err(bad)?;
    medium.ds_m = field(&d, "ds_m").map_err(bad)?;
    medium.hg_bias_a_m = bias;
    medium.bias_substeps = None;
    medium.reduced = Some(circuitsim::tape_stream::TapeReduction {
        h_a_m: field(&d, "h_a_m").map_err(bad)?,
        tau0_s: field(&d, "tau0_s").map_err(bad)?,
        dt_s: field(&d, "dt_s").map_err(bad)?,
        points,
        demag_k: field(&d, "demag_k").map_err(bad)?,
    });
    Ok(())
}

/// A Clavinet's strings (docs/CLAVINET_PLAN.md, CL3; `varimu.circuit.parts.clav_strings`):
/// the pickups' EMFs V<NAME> on centre and bridge, the bridge's negated on bridge_neg.
fn clav_strings_part(
    ctx: &mut Context,
    name: &str,
    nodes: &[String],
    a: &Args,
) -> Result<Vec<Element>, Error> {
    let where_ = format!("{name}.component");
    let reference = ctx.text(&where_, &a["component"])?;
    let (data, sha256) = versions::require_pinned(&ctx.lib.components_dir(), &reference)
        .and_then(|r| ctx.lib.clav_strings(&r.to_string()))
        .map_err(|e| ctx.fail(&where_, e.0))?;
    let rate_hz = ctx.float(&format!("{name}.rate_hz"), &a["rate_hz"])?;
    let contact_rate_hz = ctx.float(&format!("{name}.contact_rate_hz"), &a["contact_rate_hz"])?;
    let given = CLAV_WEAR.iter().filter(|k| !a[**k].is_null()).count();
    let wear = if given == 0 {
        None
    } else {
        let mut w = [0.0; 7];
        for (x, k) in w.iter_mut().zip(CLAV_WEAR) {
            if a[k].is_null() {
                return Err(ctx.fail(&format!("{name}.{k}"), "the wear's values go all or none"));
            }
            *x = ctx.float(&format!("{name}.{k}"), &a[k])?;
        }
        let [seed, age, tuning, strings, tangents, yarn, pickups] = w;
        Some(circuitsim::ir::ClavWear {
            seed,
            age,
            tuning,
            strings,
            tangents,
            yarn,
            pickups,
        })
    };
    Ok(vec![Element::ClavStrings(circuitsim::ir::ClavStrings {
        name: format!("V{}", name.to_uppercase()),
        centre: nodes[0].clone(),
        bridge: nodes[1].clone(),
        bridge_neg: nodes[2].clone(),
        rate_hz,
        contact_rate_hz,
        data,
        sha256,
        wear,
    })])
}

/// The Nickel Organ's keys (docs/NICKEL_ORGAN_DEVICE_PLAN.md;
/// `varimu.circuit.parts.nickel_keys`): the keys' summed line outs on the one node.
fn nickel_keys_part(
    ctx: &mut Context,
    name: &str,
    nodes: &[String],
    a: &Args,
) -> Result<Vec<Element>, Error> {
    let where_ = format!("{name}.component");
    let reference = ctx.text(&where_, &a["component"])?;
    let (data, sha256) = versions::require_pinned(&ctx.lib.components_dir(), &reference)
        .and_then(|r| ctx.lib.nickel_keys(&r.to_string()))
        .map_err(|e| ctx.fail(&where_, e.0))?;
    let rate_hz = ctx.float(&format!("{name}.rate_hz"), &a["rate_hz"])?;
    let step_hz = ctx.float(&format!("{name}.step_hz"), &a["step_hz"])?;
    let sustain = ctx.float(&format!("{name}.sustain"), &a["sustain"])?;
    let polarize = ctx.float(&format!("{name}.polarize"), &a["polarize"])?;
    for (what, x) in [("sustain", sustain), ("polarize", polarize)] {
        if !(0.0..=1.0).contains(&x) {
            return Err(ctx.fail(
                &format!("{name}.{what}"),
                format!("{} (0-1)", crate::yaml::py_float_repr(x)),
            ));
        }
    }
    let max_keys = a["max_keys"].as_f64().unwrap_or(0.0);
    if !(1.0..=128.0).contains(&max_keys) {
        return Err(ctx.fail(
            &format!("{name}.max_keys"),
            format!("{} (1-128)", max_keys as i64),
        ));
    }
    Ok(vec![Element::NickelKeys(circuitsim::ir::NickelKeys {
        name: format!("V{}", name.to_uppercase()),
        out: nodes[0].clone(),
        data,
        sha256,
        rate_hz,
        step_hz,
        sustain,
        polarize,
        max_keys,
    })])
}

/// An invented keyboard's panel (builder.py's `INVENTED_KEYS_PANEL`): optional, 0 when absent.
const INVENTED_KEYS_PANEL: [&str; 4] = ["k0", "k1", "k2", "k3"];

/// An invented instrument's keys (docs/INVENTED_LIVE_PLAN.md;
/// `varimu.circuit.parts.invented_keys`): the keys' summed output on the one node.
fn invented_keys_part(
    ctx: &mut Context,
    name: &str,
    nodes: &[String],
    a: &Args,
) -> Result<Vec<Element>, Error> {
    let where_ = format!("{name}.component");
    let reference = ctx.text(&where_, &a["component"])?;
    let (instrument, data, sha256) =
        versions::require_pinned(&ctx.lib.components_dir(), &reference)
            .and_then(|r| ctx.lib.invented_keys(&r.to_string()))
            .map_err(|e| ctx.fail(&where_, e.0))?;
    let rate_hz = ctx.float(&format!("{name}.rate_hz"), &a["rate_hz"])?;
    let mut k = [0.0; 4];
    for (x, what) in k.iter_mut().zip(INVENTED_KEYS_PANEL) {
        *x = ctx.float(&format!("{name}.{what}"), &a[what])?;
        if !(0.0..=1.0).contains(x) {
            return Err(ctx.fail(
                &format!("{name}.{what}"),
                format!("{} (0-1)", crate::yaml::py_float_repr(*x)),
            ));
        }
    }
    let max_keys = a["max_keys"].as_f64().unwrap_or(0.0);
    if !(1.0..=128.0).contains(&max_keys) {
        return Err(ctx.fail(
            &format!("{name}.max_keys"),
            format!("{} (1-128)", max_keys as i64),
        ));
    }
    let [k0, k1, k2, k3] = k;
    Ok(vec![Element::InventedKeys(circuitsim::ir::InventedKeys {
        name: format!("V{}", name.to_uppercase()),
        out: nodes[0].clone(),
        instrument,
        data,
        sha256,
        rate_hz,
        max_keys,
        k0,
        k1,
        k2,
        k3,
    })])
}

/// The Victorian synth's reeds (docs/VICTORIAN_SYNTH_PLAN.md;
/// `varimu.circuit.parts.reed_keys`): nodes loc, line, out_loc, out_line.
fn reed_keys_part(
    ctx: &mut Context,
    name: &str,
    nodes: &[String],
    a: &Args,
) -> Result<Vec<Element>, Error> {
    let where_ = format!("{name}.component");
    let reference = ctx.text(&where_, &a["component"])?;
    let (data, sha256) = versions::require_pinned(&ctx.lib.components_dir(), &reference)
        .and_then(|r| ctx.lib.reed_keys(&r.to_string()))
        .map_err(|e| ctx.fail(&where_, e.0))?;
    let step_hz = ctx.float(&format!("{name}.step_hz"), &a["step_hz"])?;
    let v_per_a = ctx.float(&format!("{name}.v_per_a"), &a["v_per_a"])?;
    Ok(vec![Element::ReedKeys(circuitsim::ir::ReedKeys {
        name: format!("V{}", name.to_uppercase()),
        data,
        sha256,
        step_hz,
        v_per_a,
        loc: nodes[0].clone(),
        line: nodes[1].clone(),
        out_loc: nodes[2].clone(),
        out_line: nodes[3].clone(),
    })])
}

/// The Novachord's keys (docs/NOVACHORD_PLAN.md, NV4; `varimu.circuit.parts.nova_keys`):
/// the connection is the twelve vibrato grids, bus A, bus C, the + rail, the three cut-off taps, then
/// a plate lead per four keys and an output per lead.
fn nova_keys_part(
    ctx: &mut Context,
    name: &str,
    conn: &Value,
    a: &Args,
) -> Result<Vec<Element>, Error> {
    let where_ = format!("{name}.component");
    let reference = ctx.text(&where_, &a["component"])?;
    let (data, sha256) = versions::require_pinned(&ctx.lib.components_dir(), &reference)
        .and_then(|r| ctx.lib.nova_keys(&r.to_string()))
        .map_err(|e| ctx.fail(&where_, e.0))?;
    let lo = a["first_key"].as_f64().unwrap_or(0.0);
    let hi = a["last_key"].as_f64().unwrap_or(0.0);
    let (lo, hi) = (lo as i64, hi as i64);
    if !(1 <= lo && lo <= hi && hi <= 72) || (lo - 1) % 4 != 0 || hi % 4 != 0 {
        return Err(ctx.fail(
            &format!("{name}.first_key"),
            format!("keys {lo}-{hi}: whole plate leads of four in 1-72"),
        ));
    }
    let leads = ((hi - lo + 1) / 4) as usize;
    let n = 18 + 2 * leads;
    let nodes: Vec<String> = match conn.as_list() {
        Some(l) if l.len() == n => l.iter().map(Value::py_str).collect(),
        _ => {
            return Err(ctx.fail(
                name,
                format!("nova_keys takes {n} nodes for keys {lo}-{hi}, got {conn}"),
            ));
        }
    };
    let mellow = ctx.float(&format!("{name}.mellow"), &a["mellow"])?;
    let normal_vibrato = ctx.float(&format!("{name}.normal_vibrato"), &a["normal_vibrato"])?;
    let small_vibrato = ctx.float(&format!("{name}.small_vibrato"), &a["small_vibrato"])?;
    let v_per_a = ctx.float(&format!("{name}.v_per_a"), &a["v_per_a"])?;
    let given = NOVA_WEAR.iter().filter(|k| !a[**k].is_null()).count();
    let mut w = [0.0; 7];
    if given > 0 {
        for (x, k) in w.iter_mut().zip(NOVA_WEAR) {
            if a[k].is_null() {
                return Err(ctx.fail(&format!("{name}.{k}"), "the wear's values go all or none"));
            }
            *x = ctx.float(&format!("{name}.{k}"), &a[k])?;
        }
    }
    let [
        seed,
        tuning_cents,
        parts,
        emission,
        grid_v,
        drift_cents,
        drift_tau_s,
    ] = w;
    // No spread: the compiled keys exactly, and no wear in the IR.
    let wear = (tuning_cents != 0.0
        || parts != 0.0
        || emission != 0.0
        || grid_v != 0.0
        || drift_cents != 0.0)
        .then_some(circuitsim::ir::NovaWear {
            seed,
            tuning_cents,
            parts,
            emission,
            grid_v,
            drift_cents,
            drift_tau_s,
        });
    Ok(vec![Element::NovaKeys(circuitsim::ir::NovaKeys {
        name: format!("V{}", name.to_uppercase()),
        data,
        sha256,
        keys: vec![lo as f64, hi as f64],
        mellow,
        normal_vibrato,
        small_vibrato,
        v_per_a,
        grids: nodes[..12].to_vec(),
        abus: nodes[12].clone(),
        cbus: nodes[13].clone(),
        keyp: nodes[14].clone(),
        cuts: nodes[15..18].to_vec(),
        plates: nodes[18..18 + leads].to_vec(),
        outs: nodes[18 + leads..].to_vec(),
        wear,
    })])
}

/// A Novachord keys part's wear (`parts.NOVA_WEAR`): optional, all or none, in
/// `circuitsim::ir::NovaWear`'s order; every spread 0 is no wear.
const NOVA_WEAR: [&str; 7] = [
    "wear_seed",
    "wear_tuning_cents",
    "wear_parts",
    "wear_emission",
    "wear_grid_v",
    "wear_drift_cents",
    "wear_drift_tau_s",
];

/// A harp part's imperfection (`parts.HARP_IMPERFECTION`): optional (the seed and the amount
/// together, the shares 1 when absent), in
/// `circuitsim::ir::HarpImperfection`'s order.
const HARP_IMPERFECTION: [&str; 9] = [
    "imp_seed",
    "imp_amount",
    "imp_tuning",
    "imp_voicing",
    "imp_tips",
    "imp_decay",
    "imp_dampers",
    "imp_hammer",
    "imp_release",
];

/// A Clavinet strings part's wear (`parts.CLAV_WEAR`): optional, all or none, in
/// `circuitsim::ir::ClavWear`'s order.
const CLAV_WEAR: [&str; 7] = [
    "wear_seed",
    "wear_age",
    "wear_tuning",
    "wear_strings",
    "wear_tangents",
    "wear_yarn",
    "wear_pickups",
];

/// Barkhausen avalanches in a core (docs/PART_NOISE_PLAN.md; `varimu.circuit.parts.barkhausen`):
/// the medium V<NAME> sensing the core node and driving <name>_bk, a Vccs G<NAME> from
/// <name>_bk into the core node, and <name>_bk's load R<NAME>.
fn barkhausen_part(
    ctx: &mut Context,
    name: &str,
    nodes: &[String],
    a: &Args,
) -> Result<Vec<Element>, Error> {
    use circuitsim::barkhausen as bk;
    let material = ctx.text(&format!("{name}.material"), &a["material"])?;
    let mat = ctx
        .lib
        .material(&material)
        .map_err(|e| ctx.fail(name, e.0))?;
    let path_m = ctx.float(&format!("{name}.path_m"), &a["path_m"])?;
    let stress = ctx.float(&format!("{name}.stress"), &a["stress"])?;
    if stress < 0.0 {
        return Err(ctx.fail(
            &format!("{name}.stress"),
            format!("{stress} must be >= 0 (0 is off)"),
        ));
    }
    let seed = ctx.float(&format!("{name}.seed"), &a["seed"])?;
    if seed.fract() != 0.0 || !(0.0..9_007_199_254_740_992.0).contains(&seed) {
        return Err(ctx.fail(
            &format!("{name}.seed"),
            format!("{seed} must be a whole number in [0, 2^53)"),
        ));
    }
    let (n, upper) = (name.to_lowercase(), name.to_uppercase());
    let out = format!("{n}_bk");
    let core = &nodes[0];
    Ok(vec![
        Element::Barkhausen(circuitsim::ir::Barkhausen {
            name: format!("V{upper}"),
            sense: core.clone(),
            out: out.clone(),
            ms_a_per_m: mat.ms_a_per_m,
            a_a_per_m: mat.a_a_per_m,
            k_a_per_m: mat.k_a_per_m,
            c: mat.c,
            alpha: mat.alpha,
            path_m,
            stress,
            seed,
            out_v_per_a: 1.0 / bk::GM_S,
            s_min: bk::S_MIN,
            s_unit: bk::S_UNIT,
            tau: bk::TAU,
            bin_factor: bk::BIN_FACTOR,
            avalanche_hz: bk::AVALANCHE_HZ,
            highpass_hz: bk::HIGHPASS_HZ,
        }),
        Element::Vccs(circuitsim::ir::Vccs {
            name: format!("G{upper}"),
            pos: circuitsim::ir::GROUND.into(),
            neg: core.clone(),
            ctrl_pos: out.clone(),
            ctrl_neg: circuitsim::ir::GROUND.into(),
            gm_s: bk::GM_S,
        }),
        Element::Resistor(circuitsim::ir::Resistor {
            name: format!("R{upper}"),
            a: out,
            b: circuitsim::ir::GROUND.into(),
            r_ohm: bk::LOAD_OHM,
        }),
    ])
}

/// The Wurlitzer 200A's reeds (docs/WURLITZER_PLAN.md, WZ4; `varimu.circuit.parts.wurli_reeds`):
/// the medium V<NAME> sensing the plate and driving <name>_d, and the reeds' standing
/// capacitance C<NAME> from <name>_d to the plate.
fn wurli_reeds_part(
    ctx: &mut Context,
    name: &str,
    nodes: &[String],
    a: &Args,
) -> Result<Vec<Element>, Error> {
    let where_ = format!("{name}.component");
    let reference = ctx.text(&where_, &a["component"])?;
    let model = versions::require_pinned(&ctx.lib.components_dir(), &reference)
        .and_then(|r| ctx.lib.wurli_reeds(&r.to_string()))
        .map_err(|e| ctx.fail(&where_, e.0))?;
    let rate_hz = ctx.float(&format!("{name}.rate_hz"), &a["rate_hz"])?;
    let contact_rate_hz = ctx.float(&format!("{name}.contact_rate_hz"), &a["contact_rate_hz"])?;
    let (n, upper) = (name.to_lowercase(), name.to_uppercase());
    let c_f = model.standing_f;
    Ok(vec![
        Element::WurliReeds(circuitsim::ir::WurliReeds {
            name: format!("V{upper}"),
            out: format!("{n}_d"),
            plate: nodes[0].clone(),
            rate_hz,
            contact_rate_hz,
            model: Box::new((*model).clone()),
        }),
        Element::Capacitor(circuitsim::ir::Capacitor {
            name: format!("C{upper}"),
            a: format!("{n}_d"),
            b: nodes[0].clone(),
            c_f,
            v0_v: None,
        }),
    ])
}

/// A Rhodes harp (docs/RHODES_PLAN.md, RH3; `varimu.circuit.parts.harp`): its EMF V<NAME>
/// on <name>_e behind its coils' resistance R<NAME>_coils and inductance L<NAME>_coils
/// into `out`.
fn harp_part(
    ctx: &mut Context,
    name: &str,
    nodes: &[String],
    a: &Args,
) -> Result<Vec<Element>, Error> {
    let where_ = format!("{name}.component");
    let reference = ctx.text(&where_, &a["component"])?;
    let model = versions::require_pinned(&ctx.lib.components_dir(), &reference)
        .and_then(|r| ctx.lib.harp(&r.to_string()))
        .map_err(|e| ctx.fail(&where_, e.0))?;
    let rate_hz = ctx.float(&format!("{name}.rate_hz"), &a["rate_hz"])?;
    let contact_rate_hz = ctx.float(&format!("{name}.contact_rate_hz"), &a["contact_rate_hz"])?;
    let given = HARP_IMPERFECTION
        .iter()
        .filter(|k| !a[**k].is_null())
        .count();
    let imperfection = if given == 0 {
        None
    } else {
        let mut w = [1.0; 9];
        for (i, (x, k)) in w.iter_mut().zip(HARP_IMPERFECTION).enumerate() {
            if a[k].is_null() {
                if i < 2 {
                    return Err(ctx.fail(
                        &format!("{name}.{k}"),
                        "an imperfection needs imp_seed and imp_amount",
                    ));
                }
                continue;
            }
            *x = ctx.float(&format!("{name}.{k}"), &a[k])?;
        }
        let [
            seed,
            amount,
            tuning,
            voicing,
            tips,
            decay,
            dampers,
            hammer,
            release,
        ] = w;
        Some(circuitsim::ir::HarpImperfection {
            seed,
            amount,
            tuning,
            voicing,
            tips,
            decay,
            dampers,
            hammer,
            release,
        })
    };
    let sym_on = if a["sym_on"].is_null() {
        0.0
    } else {
        ctx.float(&format!("{name}.sym_on"), &a["sym_on"])?
    };
    let sympathetic = if sym_on > 0.5 {
        Some(if a["sym_amount"].is_null() {
            1.0
        } else {
            ctx.float(&format!("{name}.sym_amount"), &a["sym_amount"])?
        })
    } else {
        None
    };
    let (n, upper) = (name.to_lowercase(), name.to_uppercase());
    let (r_ohm, l_h) = (model.coils.r_ohm, model.coils.l_h);
    Ok(vec![
        Element::Harp(circuitsim::ir::Harp {
            name: format!("V{upper}"),
            out: format!("{n}_e"),
            rate_hz,
            contact_rate_hz,
            model: Box::new((*model).clone()),
            imperfection,
            sympathetic,
        }),
        Element::Resistor(circuitsim::ir::Resistor {
            name: format!("R{upper}_coils"),
            a: format!("{n}_e"),
            b: format!("{n}_r"),
            r_ohm,
        }),
        Element::Inductor(circuitsim::ir::Inductor {
            name: format!("L{upper}_coils"),
            a: format!("{n}_r"),
            b: nodes[0].clone(),
            l_h,
        }),
    ])
}

/// A stereo medium's out_r (builder.py's `_stereo_out`): its fourth node, unless `stereo`
/// is 0 (a STEREO switch off: the part builds mono and leaves out_r alone).
fn stereo_out<'a>(
    ctx: &mut Context,
    name: &str,
    nodes: &'a [String],
    a: &Args,
) -> Result<Option<&'a str>, Error> {
    let on = ctx.float(&format!("{name}.stereo"), &a["stereo"])? != 0.0;
    Ok(nodes.get(3).filter(|_| on).map(String::as_str))
}

fn plate_part(
    ctx: &mut Context,
    name: &str,
    nodes: &[String],
    a: &Args,
) -> Result<Vec<Element>, Error> {
    let where_ = format!("{name}.component");
    let reference = ctx.text(&where_, &a["component"])?;
    let model = versions::require_pinned(&ctx.lib.components_dir(), &reference)
        .and_then(|r| ctx.lib.plate(&r.to_string()))
        .map_err(|e| ctx.fail(&where_, e.0))?;
    let decay = ctx.float(&format!("{name}.decay_500hz_s"), &a["decay_500hz_s"])?;
    let out_r = stereo_out(ctx, name, nodes, a)?;
    crate::plate::plate(name, &nodes[0], &nodes[1], &nodes[2], &model, decay, out_r)
        .map_err(|e| ctx.fail(name, e.0))
}

fn spring_tank_part(
    ctx: &mut Context,
    name: &str,
    nodes: &[String],
    a: &Args,
) -> Result<Vec<Element>, Error> {
    let where_ = format!("{name}.component");
    let reference = ctx.text(&where_, &a["component"])?;
    let model = versions::require_pinned(&ctx.lib.components_dir(), &reference)
        .and_then(|r| ctx.lib.spring_tank(&r.to_string()))
        .map_err(|e| ctx.fail(&where_, e.0))?;
    let out_r = stereo_out(ctx, name, nodes, a)?;
    crate::spring::spring_tank(name, &nodes[0], &nodes[1], &nodes[2], &model, out_r)
        .map_err(|e| ctx.fail(name, e.0))
}

fn switch(
    ctx: &mut Context,
    name: &str,
    conn: &Value,
    sub_parts: &Value,
) -> Result<Vec<Element>, Error> {
    let control = match conn {
        Value::Str(c) if ctx.spec.controls.contains(c) => c.clone(),
        _ => return Err(ctx.fail(name, format!("switch: {conn} is not a control"))),
    };
    let pos = ctx.reference(name, &control)?;
    let position = ctx.float(name, &pos)?.trunc();
    let mut els = Vec::new();
    let empty = Map::default();
    let sub_parts = match sub_parts {
        Value::Null => &empty,
        Value::Map(m) => m,
        _ => return Err(ctx.fail(name, "switch: `parts` is a mapping")),
    };
    for (sub, entry) in sub_parts.iter() {
        let where_ = format!("{name}.{sub}");
        let positions = entry.as_map().and_then(|m| m.get("in"));
        let positions = match positions {
            None => None,
            Some(Value::List(l)) => Some(l.clone()),
            Some(_) => return Err(ctx.fail(&where_, "`in` is a list of positions")),
        };
        let part = expand_part(ctx, sub, entry, &["in"])?;
        let on = positions.is_none_or(|ps| ps.iter().any(|p| p.as_f64() == Some(position)));
        if on {
            els.extend(part);
        }
    }
    Ok(els)
}

/// Python's repr of a sorted list of labels (an error message both builders write alike).
fn py_labels<'a>(labels: impl Iterator<Item = &'a str>) -> String {
    let mut v: Vec<&str> = labels.collect();
    v.sort_unstable();
    let quoted: Vec<String> = v.iter().map(|s| format!("'{s}'")).collect();
    format!("[{}]", quoted.join(", "))
}

/// The compiled block of the part's transformer component, if it names one.
fn transformer_component(ctx: &Context, name: &str, a: &Args) -> Result<Option<Map>, Error> {
    if a["component"].is_null() {
        return Ok(None);
    }
    let where_ = format!("{name}.component");
    let reference = ctx.text(&where_, &a["component"])?;
    let r = versions::require_pinned(&ctx.lib.components_dir(), &reference)
        .map_err(|e| ctx.fail(&where_, e.0))?;
    let data = ctx
        .lib
        .component_data(&r.to_string())
        .map_err(|e| ctx.fail(&where_, e.0))?;
    let m = data.as_map();
    let compiled = m.and_then(|m| m.get("compiled")).and_then(Value::as_map);
    match (m.and_then(|m| m.get("kind")), compiled) {
        (Some(Value::Str(k)), Some(c)) if k == "transformer" => Ok(Some(c.clone())),
        _ => Err(ctx.fail(
            &where_,
            format!("{r} is not a compiled transformer component"),
        )),
    }
}

fn transformer(
    ctx: &mut Context,
    name: &str,
    conn: &Value,
    a: &Args,
) -> Result<Vec<Element>, Error> {
    let Some(windings_map) = conn.as_map().filter(|m| !m.is_empty()) else {
        return Err(ctx.fail(
            name,
            "transformer: a mapping of windings {label: {nodes, ...}}",
        ));
    };
    let comp = transformer_component(ctx, name, a)?;
    let empty = Map::default();
    let cw = comp
        .as_ref()
        .and_then(|c| c.get("windings"))
        .and_then(Value::as_map)
        .unwrap_or(&empty);
    if comp.is_some() {
        let mut have: Vec<&str> = windings_map.keys().collect();
        let mut want: Vec<&str> = cw.keys().collect();
        have.sort_unstable();
        want.sort_unstable();
        if have != want {
            return Err(ctx.fail(
                name,
                format!(
                    "the component's windings are {}; the part names {}",
                    py_labels(cw.keys()),
                    py_labels(windings_map.keys())
                ),
            ));
        }
        if !a["leakage_h"].is_null() {
            return Err(ctx.fail(name, "leakage_h: a component gives every winding its leak"));
        }
    }
    let mut windings = Vec::new();
    for (label, w) in windings_map.iter() {
        let where_ = format!("{name}.{label}");
        let bad = || {
            ctx.fail(
                &where_,
                "a winding is {nodes: [dot, other], ratio, r, c, leak}",
            )
        };
        let w = w.as_map().ok_or_else(bad)?;
        let nodes = w.get("nodes").and_then(Value::as_list);
        let unknown = w
            .keys()
            .any(|k| !["nodes", "ratio", "r", "c", "leak"].contains(&k));
        let Some(nodes) = nodes.filter(|n| n.len() == 2 && !unknown) else {
            return Err(bad());
        };
        let own = cw.get(label).and_then(Value::as_map).unwrap_or(&empty);
        // The circuit's value, else the component's, else the default.
        let value = |k: &str| -> Result<Option<f64>, Error> {
            let w2 = format!("{where_}.{k}");
            match w.get(k) {
                Some(x) => {
                    let v = if k == "ratio" {
                        ctx.number(&w2, x)?
                    } else {
                        ctx.physical(&w2, x)?
                    };
                    Ok(Some(ctx.float(&w2, &v)?))
                }
                None => match own.get(k) {
                    Some(x) => Ok(Some(ctx.float(&w2, x)?)),
                    None => Ok(None),
                },
            }
        };
        windings.push(WindingSpec {
            label: label.to_string(),
            dot: nodes[0].py_str(),
            other: nodes[1].py_str(),
            ratio: value("ratio")?.unwrap_or(1.0),
            r_ohm: value("r")?.unwrap_or(0.0),
            c_f: value("c")?.unwrap_or(0.0),
            leak_h: value("leak")?,
        });
    }
    let total = match &a["leakage_h"] {
        Value::Null => None,
        v => Some(ctx.float(&format!("{name}.leakage_h"), v)?),
    };
    if total.is_none() && windings.iter().any(|w| w.leak_h.is_none()) {
        return Err(ctx.fail(
            name,
            "leakage: every winding's `leak`, or the total `leakage_h`",
        ));
    }
    let core = match (&a["core"], &comp) {
        (Value::Null, None) => return Err(ctx.fail(name, "needs `core` (or a `component`)")),
        (Value::Null, Some(c)) => {
            let cc = c.get("core").and_then(Value::as_map).unwrap_or(&empty);
            let f = |k: &str| -> Result<f64, Error> {
                ctx.float(
                    &format!("{name}.component.core.{k}"),
                    cc.get(k).unwrap_or(&Value::Null),
                )
            };
            CoreSpec {
                material: cc.get("material").map(Value::py_str).unwrap_or_default(),
                area_m2: f("area_m2")?,
                path_m: f("path_m")?,
                gap_m: f("gap_m")?,
            }
        }
        (c, _) => core_spec(ctx, name, c)?,
    };
    let turns = match (&a["turns"], &comp) {
        (Value::Null, None) => return Err(ctx.fail(name, "needs `turns` (or a `component`)")),
        (Value::Null, Some(c)) => ctx.float(
            &format!("{name}.component.turns"),
            c.get("turns").unwrap_or(&Value::Null),
        )?,
        (v, _) => ctx.float(&format!("{name}.turns"), v)?,
    };
    let labels: Vec<&str> = windings.iter().map(|w| w.label.as_str()).collect();
    let (given, own_k) = match &a["leak_couplings"] {
        Value::Null => (
            comp.as_ref()
                .and_then(|c| c.get("leak_couplings"))
                .cloned()
                .filter(|v| !v.is_null())
                .unwrap_or(Value::List(vec![])),
            false,
        ),
        v => (v.clone(), true),
    };
    let Some(given) = given.as_list() else {
        return Err(ctx.fail(
            &format!("{name}.leak_couplings"),
            "a list of {between: [a, b], k}",
        ));
    };
    let mut couplings: Vec<(String, String, f64)> = Vec::new();
    for (i, d) in given.iter().enumerate() {
        let where_ = format!("{name}.leak_couplings[{i}]");
        let between = d
            .as_map()
            .filter(|m| m.len() == 2 && m.contains("between") && m.contains("k"))
            .and_then(|m| m.get("between"))
            .and_then(Value::as_list)
            .filter(|b| b.len() == 2);
        let Some(between) = between else {
            return Err(ctx.fail(&where_, "{between: [a, b], k}"));
        };
        let (x, y) = (between[0].py_str(), between[1].py_str());
        if !labels.contains(&x.as_str()) || !labels.contains(&y.as_str()) || x == y {
            return Err(ctx.fail(
                &where_,
                format!(
                    "between two of the windings [{}]",
                    labels
                        .iter()
                        .map(|l| format!("'{l}'"))
                        .collect::<Vec<_>>()
                        .join(", ")
                ),
            ));
        }
        if couplings
            .iter()
            .any(|(a, b, _)| (*a == x && *b == y) || (*a == y && *b == x))
        {
            return Err(ctx.fail(&where_, format!("{x}-{y} twice")));
        }
        let kv = d.as_map().unwrap().get("k").unwrap();
        let w2 = format!("{where_}.k");
        let k = if own_k {
            let v = ctx.physical(&w2, kv)?;
            ctx.float(&w2, &v)?
        } else {
            ctx.float(&w2, kv)?
        };
        if !(-1.0 < k && k < 1.0) {
            return Err(ctx.fail(
                &where_,
                format!(
                    "k = {}: a coupling is between -1 and 1",
                    crate::yaml::py_float_repr(k)
                ),
            ));
        }
        couplings.push((x, y, k));
    }
    let (mut iw, mut c_iw) = (None, 0.0);
    if let Value::Map(d) = &a["interwinding"] {
        let ends = d.get("ends").and_then(Value::as_list).unwrap_or_default();
        let (Some(e0), Some(e1), Some(to)) = (ends.first(), ends.get(1), d.get("to")) else {
            return Err(ctx.fail(name, "interwinding: {ends: [a, b], to, c}"));
        };
        iw = Some(((e0.py_str(), e1.py_str()), to.py_str()));
        let w2 = format!("{name}.interwinding.c");
        let c = ctx.physical(&w2, d.get("c").unwrap_or(&Value::Null))?;
        c_iw = ctx.float(&w2, &c)?;
    }
    let mat = ctx
        .lib
        .material(&core.material)
        .map_err(|e| ctx.fail(name, e.0))?;
    let (els, model) = parts::transformer(
        name,
        &windings,
        &core,
        &mat,
        turns,
        total,
        iw,
        c_iw,
        &couplings,
        ctx.cores == Cores::Linear,
    )
    .map_err(|e| ctx.fail(name, e.0))?;
    if ctx.cores != Cores::Linear {
        ctx.core_models.push(model);
    }
    let mut els = els;
    els.extend(component_capacitors(
        ctx,
        name,
        &windings,
        comp.as_ref(),
        &a["shields"],
    )?);
    Ok(els)
}

/// The component's facing capacitances (Python's `_component_capacitors`).
fn component_capacitors(
    ctx: &Context,
    name: &str,
    windings: &[WindingSpec],
    comp: Option<&Map>,
    shields: &Value,
) -> Result<Vec<Element>, Error> {
    let caps: Vec<(String, String, f64)> = comp
        .and_then(|c| c.get("capacitors"))
        .and_then(Value::as_list)
        .unwrap_or_default()
        .iter()
        .map(|d| {
            let b = d
                .as_map()
                .and_then(|m| m.get("between"))
                .and_then(Value::as_list)
                .unwrap_or_default();
            let c = d
                .as_map()
                .and_then(|m| m.get("c"))
                .and_then(Value::as_f64)
                .unwrap_or(0.0);
            (
                b.first().map(Value::py_str).unwrap_or_default(),
                b.get(1).map(Value::py_str).unwrap_or_default(),
                c,
            )
        })
        .collect();
    let mut nodes: Vec<(String, String)> = Vec::new();
    for w in windings {
        nodes.push((format!("{}.dot", w.label), w.dot.clone()));
        nodes.push((format!("{}.other", w.label), w.other.clone()));
    }
    let wanted: Vec<&str> = caps
        .iter()
        .flat_map(|(a, b, _)| [a.as_str(), b.as_str()])
        .filter_map(|t| t.strip_prefix("shield."))
        .collect();
    match shields {
        Value::Null => {}
        Value::Map(m) => {
            for (s, node) in m.iter() {
                if !wanted.contains(&s) {
                    return Err(ctx.fail(
                        &format!("{name}.shields"),
                        format!("the component has no shield {s}"),
                    ));
                }
                nodes.push((format!("shield.{s}"), node.py_str()));
            }
        }
        _ => {
            return Err(ctx.fail(&format!("{name}.shields"), "a mapping {shield: node}"));
        }
    }
    let node = |t: &str| nodes.iter().find(|(k, _)| k == t).map(|(_, n)| n.clone());
    let upper = name.to_uppercase();
    let mut els = Vec::new();
    for (t1, t2, c) in &caps {
        let (Some(a), Some(b)) = (node(t1), node(t2)) else {
            let missing = if node(t1).is_none() { t1 } else { t2 };
            let what = missing.split_once('.').map_or("", |x| x.1);
            return Err(ctx.fail(
                name,
                format!("the component's capacitor to {missing}: shields: {{{what}: node}}"),
            ));
        };
        if a == b || *c <= 0.0 {
            continue;
        }
        els.push(parts::capacitor(
            &format!("C{upper}_{}_{}", t1.replace('.', "_"), t2.replace('.', "_")),
            &a,
            &b,
            *c,
        ));
    }
    Ok(els)
}

fn core_spec(ctx: &Context, name: &str, c: &Value) -> Result<CoreSpec, Error> {
    let keys = ["material", "area_m2", "path_m", "gap_m"];
    let ok = c
        .as_map()
        .filter(|m| m.len() == 4 && keys.iter().all(|k| m.contains(k)));
    let Some(c) = ok else {
        return Err(ctx.fail(name, "core: {material, area_m2, path_m, gap_m}"));
    };
    let phys = |k: &str| -> Result<f64, Error> {
        let w = format!("{name}.core.{k}");
        let v = ctx.physical(&w, c.get(k).unwrap())?;
        ctx.float(&w, &v)
    };
    Ok(CoreSpec {
        material: ctx.text(&format!("{name}.core.material"), c.get("material").unwrap())?,
        area_m2: phys("area_m2")?,
        path_m: phys("path_m")?,
        gap_m: phys("gap_m")?,
    })
}

// --- Event kernels (HYBRID_PHYSICS_PLAN.md H3) ----------------------------------------

/// A tables file's field (`thyratron_events.Tables.to_dict`), as `T`.
fn field<T: serde::de::DeserializeOwned>(v: &serde_json::Value, key: &str) -> Result<T, String> {
    let x = v.get(key).ok_or_else(|| format!("no field {key}"))?;
    serde_json::from_value(x.clone()).map_err(|e| format!("{key}: {e}"))
}

/// A thyratron's device part as its event kernels: its `devices` entry's `events` tables,
/// for the same component version (Python's `builder._events_element`).
fn events_element(
    ctx: &mut Context,
    key: &str,
    t: &circuitsim::ir::Thyratron,
    name: &str,
    nodes: &[String],
) -> Result<Element, Error> {
    let where_ = format!("devices.{key}");
    let entry = ctx
        .spec
        .devices
        .get(key)
        .and_then(Value::as_map)
        .expect("checked in load_circuit");
    let Some(events) = entry.get("events") else {
        return Err(ctx.fail(
            &where_,
            "a thyratron in an events build needs its `events` tables",
        ));
    };
    if t.mu_g2.is_some() {
        return Err(ctx.fail(&where_, "event kernels are for triode thyratrons"));
    }
    let table = ctx.text(&where_, events)?;
    let path = ctx
        .lib
        .config_dir()
        .join("events")
        .join(format!("{table}.json"));
    let text = std::fs::read_to_string(&path).map_err(|e| {
        ctx.fail(
            &where_,
            format!(
                "no tables {} ({e}; scripts/thyratron_kernels.py --write)",
                path.display()
            ),
        )
    })?;
    let bad = |e: String| ctx.fail(&where_, format!("tables {table}: {e}"));
    let f: serde_json::Value = serde_json::from_str(&text).map_err(|e| bad(e.to_string()))?;
    let unit = f.get("unit").cloned().unwrap_or_default();
    let unit_device: String = field(&unit, "device").map_err(bad)?;
    let file = ctx.text(&where_, entry.get("device").unwrap())?;
    let device = versions::require_pinned(&ctx.lib.components_dir(), &file)
        .map_err(|err| ctx.fail(&where_, err.0))?
        .to_string();
    if unit_device != device {
        return Err(ctx.fail(
            &where_,
            format!("tables {table} are for {unit_device}, not {device}"),
        ));
    }
    let reference = f
        .get("source")
        .and_then(|s| s.get("key"))
        .and_then(|k| k.as_str())
        .unwrap_or("?")
        .to_string();
    let el = circuitsim::ir::ThyratronEvents {
        name: name.to_string(),
        a: nodes[0].clone(),
        g: nodes[1].clone(),
        w: nodes[2].clone(),
        k: nodes[3].clone(),
        c_gk_f: t.c_gk,
        c_ga_f: t.c_ga,
        c_ak_f: t.c_ak,
        g_leak_s: t.g_leak_s,
        c_f: field(&unit, "c_f").map_err(bad)?,
        r_s_ohm: field(&unit, "r_s_ohm").map_err(bad)?,
        r_g_ohm: field(&unit, "r_g_ohm").map_err(bad)?,
        ref_rate_hz: field(&f, "ref_rate_hz").map_err(bad)?,
        v_g_v: field(&f, "v_g_v").map_err(bad)?,
        log_slope: field(&f, "log_slope").map_err(bad)?,
        v_s_v: field(&f, "v_s_v").map_err(bad)?,
        dead_s: field(&f, "dead_s").map_err(bad)?,
        latched: field(&f, "latched").map_err(bad)?,
        pulses_a: field(&f, "pulses_a").map_err(bad)?,
        grid_pulses_a: field(&f, "grid_pulses_a").map_err(bad)?,
        source: format!("config/events/{table}.json, reference {reference}"),
    };
    ctx.replaced_models.insert(t.name.clone());
    Ok(Element::ThyratronEvents(el))
}

/// A physics exception's element (spec.exceptions; Python's `builder._exception`) from its
/// tables, config/events/<tables>.json, and its `parts` expanded beside it.
fn exception(ctx: &mut Context, name: &str) -> Result<Vec<Element>, Error> {
    let x = ctx
        .spec
        .exceptions
        .get(name)
        .and_then(Value::as_map)
        .expect("checked in load_circuit")
        .clone();
    let where_ = format!("exceptions.{name}");
    let kind = x
        .get("kind")
        .and_then(Value::as_str)
        .expect("checked in load_circuit")
        .to_string();
    let table = ctx.text(&where_, x.get("tables").expect("checked in load_circuit"))?;
    let path = ctx
        .lib
        .config_dir()
        .join("events")
        .join(format!("{table}.json"));
    let Ok(text) = std::fs::read_to_string(&path) else {
        return Err(ctx.fail(&where_, format!("no tables {table}.json in config/events/")));
    };
    let bad = |e: String| ctx.fail(&where_, format!("tables {table}: {e}"));
    let f: serde_json::Value = serde_json::from_str(&text).map_err(|e| bad(e.to_string()))?;
    let held = f
        .get("kind")
        .and_then(|k| k.as_str())
        .unwrap_or("?")
        .to_string();
    if held != kind {
        return Err(ctx.fail(
            &where_,
            format!("{table}.json holds {held:?} tables, not {kind:?}"),
        ));
    }
    let node = |k: &str| x.get(k).expect("checked in load_circuit").py_str();
    let source = format!("config/events/{table}.json");
    let el = if kind == "reset" {
        Element::ResetEvents(circuitsim::ir::ResetEvents {
            name: name.to_string(),
            sense: node("sense"),
            src: node("src"),
            dst: node("dst"),
            c_f: field(&f, "c_f").map_err(bad)?,
            ref_rate_hz: field(&f, "ref_rate_hz").map_err(bad)?,
            log_slope: field(&f, "log_slope").map_err(bad)?,
            v_t_v: field(&f, "v_t_v").map_err(bad)?,
            dead_s: field(&f, "dead_s").map_err(bad)?,
            pulses_a: field(&f, "pulses_a").map_err(bad)?,
            g_s: field(&f, "g_s").map_err(bad)?,
            source,
        })
    } else {
        Element::EdgeEvents(circuitsim::ir::EdgeEvents {
            name: name.to_string(),
            plus: node("plus"),
            minus: node("minus"),
            src: node("src"),
            dst: node("dst"),
            ref_rate_hz: field(&f, "ref_rate_hz").map_err(bad)?,
            log_slope: field(&f, "log_slope").map_err(bad)?,
            waves_a: field(&f, "waves_a").map_err(bad)?,
            source,
            follows: x.get("follows").filter(|v| !v.is_null()).map(Value::py_str),
            follow_gain: match x.get("follow_gain").filter(|v| !v.is_null()) {
                Some(g) => Some(
                    ctx.physical(&format!("{where_}.follow_gain"), g)?
                        .as_f64()
                        .ok_or_else(|| ctx.fail(&where_, "follow_gain: a number"))?,
                ),
                None => None,
            },
        })
    };
    let mut els = vec![el];
    if let Some(parts) = x.get("parts").and_then(Value::as_map) {
        for (pname, entry) in parts.iter() {
            els.extend(expand_part(ctx, pname, entry, &[])?);
        }
    }
    Ok(els)
}

// --- Devices ---------------------------------------------------------------------------

fn make_models(ctx: &mut Context) -> Result<(), Error> {
    let devices = ctx.spec.devices.clone();
    for (key, e) in devices.iter() {
        let where_ = format!("devices.{key}");
        let e = e.as_map().expect("checked in load_circuit");
        let mut unknown: Vec<&str> = e.keys().filter(|k| !DEVICE_KEYS.contains(k)).collect();
        unknown.sort_unstable();
        if !unknown.is_empty() {
            return Err(ctx.fail(&where_, format!("unknown keys {unknown:?}")));
        }
        if let Some(v) = e.get("emit").filter(|v| !v.is_null())
            && v.as_str() != Some("used")
        {
            return Err(ctx.fail(&where_, format!("emit: {v} (one of [\"used\"])")));
        }
        let file = ctx.text(&where_, e.get("device").unwrap())?;
        // A circuit names the component version it uses (versions::require_pinned).
        let base = versions::require_pinned(&ctx.lib.components_dir(), &file)
            .and_then(|r| ctx.lib.device(&r.to_string()))
            .map_err(|err| ctx.fail(&where_, err.0))?;
        let base_name = base.name().to_string();
        if e.get("events").is_some() && !matches!(base, DeviceModel::Thyratron(_)) {
            return Err(ctx.fail(&where_, "events: a thyratron's tables"));
        }
        let model = if e.get("instance") == Some(&Value::Bool(false)) {
            if e.keys()
                .any(|k| !["device", "instance", "events", "source", "notes", "emit"].contains(&k))
            {
                return Err(ctx.fail(
                    &where_,
                    "instance: false takes the device file's model as is",
                ));
            }
            if matches!(base, DeviceModel::Photocell(_)) {
                return Err(ctx.fail(&where_, "a photocell is an instance (its lux)"));
            }
            base
        } else {
            let one = Value::Float(1.0);
            let emission = ctx.number(
                &format!("{where_}.emission"),
                e.get("emission").unwrap_or(&one),
            )?;
            let mut emission = ctx.float(&format!("{where_}.emission"), &emission)?;
            let mu = ctx.number(&format!("{where_}.mu"), e.get("mu").unwrap_or(&one))?;
            let mut mu = ctx.float(&format!("{where_}.mu"), &mu)?;
            if let Some(tol) = e.get("tolerance").filter(|t| !t.is_null()) {
                if tol.as_str() != Some("tube") || ctx.tolerance.is_none() {
                    return Err(ctx.fail(
                        &where_,
                        format!("tolerance: {tol} (tube, with a tolerance block)"),
                    ));
                }
                // The tube's draws at spread 0: both factors exactly 1.
                let (ef, mf) = (1.0, 1.0);
                emission *= ef;
                if matches!(base, DeviceModel::Triode(_) | DeviceModel::Pentode(_)) {
                    mu *= mf;
                }
            }
            let contact = match e.get("grid_contact_v") {
                None | Some(Value::Null) => None,
                Some(c) => match ctx.physical(&where_, c)? {
                    Value::Null => None,
                    v => Some(ctx.float(&where_, &v)?),
                },
            };
            let area = match e.get("area") {
                Some(x) => {
                    let w = format!("{where_}.area");
                    let v = ctx.physical(&w, x)?;
                    ctx.float(&w, &v)?
                }
                None => 1.0,
            };
            let temp_c = match e.get("temp_c") {
                Some(x) => {
                    let w = format!("{where_}.temp_c");
                    let v = ctx.physical(&w, x)?;
                    Some(ctx.float(&w, &v)?)
                }
                None => None,
            };
            let n_parallel = ctx.count(
                &format!("{where_}.parallel"),
                e.get("parallel").unwrap_or(&Value::Int(1)),
            )?;
            ctx.parallel.insert(
                match e.get("name").map(Value::py_str).filter(|n| !n.is_empty()) {
                    Some(n) => n,
                    None => format!("{}_{key}", base.name()),
                },
                n_parallel,
            );
            let name = match e.get("name").map(Value::py_str).filter(|n| !n.is_empty()) {
                Some(n) => n,
                None => format!("{}_{key}", base.name()),
            };
            parts::device_instance(
                &base,
                &name,
                Instance {
                    n_parallel,
                    emission_scale: emission,
                    mu_spread: mu,
                    grid_contact_v: contact,
                    area,
                    temp_c,
                },
            )
            .map_err(|err| ctx.fail(&where_, err.0))?
        };
        // Numerics: Newton's tolerance at these ports, as a factor (builder.py's).
        let model = match e.get("tol_scale") {
            None => model,
            Some(x) => {
                let w = format!("{where_}.tol_scale");
                let v = ctx.number(&w, x)?;
                let k = ctx.float(&w, &v)?;
                if !(k > 0.0 && k <= 1.0) {
                    return Err(ctx.fail(&w, format!("{k}: a factor in (0, 1]")));
                }
                match model {
                    DeviceModel::Bjt(mut q) => {
                        q.tol_scale = Some(k);
                        DeviceModel::Bjt(q)
                    }
                    DeviceModel::JunctionDiode(mut d) => {
                        d.tol_scale = Some(k);
                        DeviceModel::JunctionDiode(d)
                    }
                    _ => return Err(ctx.fail(&w, "for BJTs and junction diodes")),
                }
            }
        };
        // A photocell's illuminance from its lamp at 2856 K (builder.py's): per instance,
        // required.
        let model = match model {
            DeviceModel::Photocell(mut p) if e.get("instance") != Some(&Value::Bool(false)) => {
                let w = format!("{where_}.lux");
                let Some(x) = e.get("lux") else {
                    return Err(ctx.fail(&w, "a photocell needs its lux at 2856 K"));
                };
                let v = ctx.physical(&w, x)?;
                let lux = ctx.float(&w, &v)?;
                if lux.is_nan() || lux < 0.0 {
                    return Err(ctx.fail(&w, format!("{lux}: an illuminance, >= 0")));
                }
                p.lux = lux;
                DeviceModel::Photocell(p)
            }
            m => {
                if e.get("lux").is_some() {
                    return Err(ctx.fail(&format!("{where_}.lux"), "for photocells"));
                }
                m
            }
        };
        // An arc's gap (builder.py's): the carbons' feed, per instance (the component's
        // 2 mm when absent).
        let model = match (model, e.get("gap_mm")) {
            (m, None) => m,
            (DeviceModel::Arc(mut a), Some(x))
                if e.get("instance") != Some(&Value::Bool(false)) =>
            {
                let w = format!("{where_}.gap_mm");
                let v = ctx.physical(&w, x)?;
                let gap = ctx.float(&w, &v)?;
                if gap.is_nan() || gap <= 0.0 {
                    return Err(ctx.fail(&w, format!("{gap}: a gap, > 0")));
                }
                a.gap_mm = gap;
                DeviceModel::Arc(a)
            }
            (_, Some(_)) => {
                return Err(ctx.fail(&format!("{where_}.gap_mm"), "for arcs"));
            }
        };
        ctx.types.insert(model.name().to_string(), base_name);
        ctx.models.push((key.to_string(), model));
    }
    Ok(())
}

// --- The circuit -------------------------------------------------------------------------

/// The project's sample rate (sim_settings.yaml `sample_rate`): the noise grid.
fn sample_rate(lib: &Library) -> Result<f64, Error> {
    let path = lib.config_dir().join("sim_settings.yaml");
    crate::yaml::load(&path)?
        .as_map()
        .and_then(|m| m.get("sample_rate"))
        .and_then(Value::as_f64)
        .ok_or_else(|| Error(format!("{}: no sample_rate", path.display())))
}

fn tolerance(ctx: &Context) -> Result<Option<Tolerance>, Error> {
    let t = &ctx.spec.tolerance;
    if t.is_empty() {
        return Ok(None);
    }
    // Every band and tube percentage must resolve, as in Python.
    if let Some(bands) = t.get("bands").and_then(Value::as_map) {
        for (cls, b) in bands.iter() {
            let w = format!("tolerance.bands.{cls}");
            match b {
                Value::List(l) => {
                    for x in l.iter().take(2) {
                        ctx.number(&w, x)?;
                    }
                }
                _ => {
                    ctx.number(&w, b)?;
                }
            }
        }
    }
    let key = |k: &str| t.get(k).map(Value::py_str).unwrap_or_default();
    let seed = ctx.reference("tolerance.seed", &key("seed"))?;
    let spread = ctx.reference("tolerance.spread", &key("spread"))?;
    ctx.float("tolerance.seed", &seed)?;
    let spread = ctx.float("tolerance.spread", &spread)?;
    if spread != 0.0 {
        return Err(ctx.fail(
            "tolerance.spread",
            format!(
                "{spread}: the Rust builder builds nominal units only (spread 0); \
                 matching numpy's draws is open (docs/NATIVE_APP_PLAN.md)"
            ),
        ));
    }
    if let Some(tube) = t.get("tube").and_then(Value::as_map) {
        for k in ["emission_pct", "mu_pct"] {
            let v = tube.get(k).map(Value::py_str).unwrap_or_default();
            ctx.reference("tolerance.tube", &v)?;
        }
    }
    let mut combined = Vec::new();
    if let Some(c) = t.get("combined").and_then(Value::as_map) {
        for (d, ps) in c.iter() {
            let ps = ps
                .as_list()
                .unwrap_or_default()
                .iter()
                .map(Value::py_str)
                .collect();
            combined.push((d.to_string(), ps));
        }
    }
    Ok(Some(Tolerance {
        classes: ctx.spec.part_classes(),
        combined,
    }))
}

/// The circuit IR for resolved parameters `p` (see `spec::resolve`), with the file's
/// noise.
pub fn build_ir(
    lib: &Library,
    spec: &CircuitSpec,
    p: &Params,
    cores: Cores,
) -> Result<CircuitIr, Error> {
    build_ir_noise(lib, spec, p, cores, Noise::File)
}

/// [`build_ir`] with the noise set: Python's `build_ir(..., noise=)`.
pub fn build_ir_noise(
    lib: &Library,
    spec: &CircuitSpec,
    p: &Params,
    cores: Cores,
    noise: Noise,
) -> Result<CircuitIr, Error> {
    build_ir_with(lib, spec, p, cores, noise, Heaters::File)
}

/// [`build_ir`] with the noise and the heaters set: Python's
/// `build_ir(..., noise=, heaters=)`.
pub fn build_ir_with(
    lib: &Library,
    spec: &CircuitSpec,
    p: &Params,
    cores: Cores,
    noise: Noise,
    heaters: Heaters,
) -> Result<CircuitIr, Error> {
    build_ir_events(lib, spec, p, cores, noise, heaters, false)
}

/// [`build_ir_with`], with thyratrons as their event kernels when `events` (technique K,
/// HYBRID_PHYSICS_PLAN.md H3): Python's `build_ir(..., events=)`.
pub fn build_ir_events(
    lib: &Library,
    spec: &CircuitSpec,
    p: &Params,
    cores: Cores,
    noise: Noise,
    heaters: Heaters,
    events: bool,
) -> Result<CircuitIr, Error> {
    build_ir_live(lib, spec, p, cores, noise, heaters, events, true)
}

/// [`build_ir_events`], each speaker part without its readout when `speaker_readout` is
/// false (its terminal voltage on its `out`: a live build): Python's
/// `build_ir(..., speaker_readout=)`.
#[allow(clippy::too_many_arguments)]
pub fn build_ir_live(
    lib: &Library,
    spec: &CircuitSpec,
    p: &Params,
    cores: Cores,
    noise: Noise,
    heaters: Heaters,
    events: bool,
    speaker_readout: bool,
) -> Result<CircuitIr, Error> {
    build_ir_hum(
        lib,
        spec,
        p,
        cores,
        noise,
        heaters,
        events,
        speaker_readout,
        Hum::Off,
    )
}

/// [`build_ir_live`] with the stray field's hum set: Python's `build_ir(..., hum=)`.
#[allow(clippy::too_many_arguments)]
pub fn build_ir_hum(
    lib: &Library,
    spec: &CircuitSpec,
    p: &Params,
    cores: Cores,
    noise: Noise,
    heaters: Heaters,
    events: bool,
    speaker_readout: bool,
    hum: Hum,
) -> Result<CircuitIr, Error> {
    let mut q = p.clone();
    if events {
        // A control's `events` value is its setting in an events build (the 351's
        // oscillator out of its socket while its tape plays a reduction).
        for (k, e) in spec.controls.iter() {
            if let Some(v) = e.as_map().and_then(|m| m.get("events")) {
                q.insert(k.to_string(), v.clone());
            }
        }
    }
    let base = q.clone();
    if let Some(module) = &spec.derived_module {
        for k in &spec.derived {
            q.insert(k.clone(), derived::derive(module, k, &base)?);
        }
    }
    let mut ctx = Context {
        lib,
        spec,
        q,
        cores,
        tolerance: None,
        models: Vec::new(),
        core_models: Vec::new(),
        macro_models: Vec::new(),
        used_devices: HashSet::new(),
        designators: HashSet::new(),
        missing_class: BTreeSet::new(),
        section_tolerance: None,
        noise: None,
        mains_sines: Vec::new(),
        hum: None,
        winding_parts: HashMap::new(),
        parallel: HashMap::new(),
        types: HashMap::new(),
        heaters: heaters_setting(spec, heaters),
        events,
        replaced_models: HashSet::new(),
        tape_islands: HashSet::new(),
        speaker_readout,
    };
    ctx.noise = noise_setting(&ctx, noise)?;
    ctx.hum = hum_setting(&ctx, hum)?;
    ctx.tolerance = tolerance(&ctx)?;
    make_models(&mut ctx)?;
    // Physics exceptions (spec.exceptions; an events build, or every build for one with
    // `renders: true`): each one's replaced parts are expanded as usual (their devices count
    // as used) and dropped; its element and its `parts` go where its first replaced part was
    // (Python's `_build`; its `literal` builds, the references behind the tables, aren't the
    // app's).
    let mut exc_at: HashMap<String, Vec<String>> = HashMap::new();
    let mut dropped: HashSet<String> = HashSet::new();
    {
        for (xname, x) in spec.exceptions.iter() {
            let renders = x.as_map().and_then(|m| m.get("renders")) == Some(&Value::Bool(true));
            if !(ctx.events || renders) {
                continue;
            }
            let rep: Vec<String> = x
                .as_map()
                .and_then(|m| m.get("replaces"))
                .and_then(Value::as_list)
                .expect("checked in load_circuit")
                .iter()
                .map(Value::py_str)
                .collect();
            exc_at
                .entry(rep[0].clone())
                .or_default()
                .push(xname.to_string());
            dropped.extend(rep);
        }
    }
    let mut dropped_models: HashSet<String> = HashSet::new();
    let mut sections = Vec::new();
    let mut k_island_of: Vec<bool> = Vec::new();
    for s in &spec.sections {
        ctx.section_tolerance = s.tolerance.clone();
        // `when`: built only while one of its controls is on (else expanded, as a
        // switched-off part: its devices count as used, nothing of it, nor its exceptions,
        // in the IR)
        let mut on = s.when.is_none();
        let where_ = format!("sections.{}.when", s.title);
        for entry in s.when.iter().flatten() {
            // an entry: its controls all nonzero (`!control`: at 0)
            let mut all = true;
            for c in entry {
                let (name, negated) = match c.strip_prefix('!') {
                    Some(n) => (n, true),
                    None => (c.as_str(), false),
                };
                let v = ctx.reference(&where_, name)?;
                all &= (ctx.float(&where_, &v)? != 0.0) != negated;
            }
            on |= all;
        }
        let mut elements = Vec::new();
        for (name, entry) in s.parts.iter() {
            let part = expand_part(&mut ctx, name, entry, &[])?;
            if dropped.contains(name) {
                for e in &part {
                    if let Element::Device(d) = e {
                        dropped_models.insert(d.model.clone());
                    }
                }
            } else if on {
                elements.extend(part);
            }
            if !on {
                continue;
            }
            if let Some(xs) = exc_at.get(name) {
                for x in xs.clone() {
                    elements.extend(exception(&mut ctx, &x)?);
                }
            }
        }
        // K replaces the island it plays in (technique M1 renders it, K plays it live); a
        // section its switches leave empty is no island (it owns nothing it doesn't have).
        // A `substeps_in: events` section is K's own island: kept with its kernels in it.
        let k =
            elements.is_empty() || (!s.substeps_in_events && elements.iter().any(is_event_kernel));
        k_island_of.push(s.substeps_in_events);
        sections.push(Section {
            title: s.title.clone(),
            substeps: if k { None } else { s.substeps },
            decimate: if k { None } else { s.decimate },
            owns: if k { None } else { s.owns.clone() },
            lag_samples: if k { None } else { s.lag_samples },
            method: if k { None } else { s.method.clone() },
            tube_tables: if k { None } else { s.tube_tables },
            elements,
        });
    }
    if !sections
        .iter()
        .any(|s| s.elements.iter().any(is_event_kernel))
    {
        // `substeps_in: events`: K's island; a build without kernels runs those sections at
        // the sample rate.
        for (s, &k) in sections.iter_mut().zip(&k_island_of) {
            if k {
                s.substeps = None;
                s.decimate = None;
                s.owns = None;
                s.lag_samples = None;
                s.method = None;
                s.tube_tables = None;
            }
        }
    }
    if !ctx.tape_islands.is_empty() {
        // A reduced tape replaces the literal bias's island: those sections at the sample
        // rate.
        for s in &mut sections {
            if s.substeps.is_some_and(|m| ctx.tape_islands.contains(&m)) {
                s.substeps = None;
                s.decimate = None;
                s.owns = None;
                s.lag_samples = None;
                s.method = None;
                s.tube_tables = None;
            }
        }
    }
    if ctx.hum.is_some() {
        sections = apply_hum(&mut ctx, sections)?;
    }
    let kept_models: HashSet<&str> = sections
        .iter()
        .flat_map(|s| s.elements.iter())
        .filter_map(|e| match e {
            Element::Device(d) => Some(d.model.as_str()),
            _ => None,
        })
        .collect();
    for m in dropped_models {
        if !kept_models.contains(m.as_str()) {
            ctx.replaced_models.insert(m);
        }
    }
    if !ctx.missing_class.is_empty() {
        return Err(Error(format!(
            "parts without a tolerance class: {:?}",
            ctx.missing_class
        )));
    }
    if let Some(t) = &ctx.tolerance {
        let mut named: BTreeSet<String> = t.classes.keys().cloned().collect();
        named.extend(t.combined.iter().flat_map(|(_, ps)| ps.iter().cloned()));
        let mut listed: HashSet<String> = ctx.designators.clone();
        for d in &ctx.designators {
            listed.extend(t.parts_of(d));
        }
        let stray: Vec<&String> = named.iter().filter(|d| !listed.contains(*d)).collect();
        if !stray.is_empty() {
            return Err(Error(format!(
                "{}: tolerance classes name no part: {stray:?}",
                spec.path.display()
            )));
        }
    }
    let mut unused: Vec<&str> = ctx
        .models
        .iter()
        .map(|(k, _)| k.as_str())
        .filter(|k| !ctx.used_devices.contains(*k))
        .collect();
    unused.sort_unstable();
    if !unused.is_empty() {
        return Err(Error(format!(
            "{}: devices no part uses: {unused:?}",
            spec.path.display()
        )));
    }
    // The mains wander on the mains parts the build kept (a switch may leave one out).
    let noise = match ctx.noise {
        // With the circuit's noise off, its `noise_source` parts still need the block (Python's
        // `_source_noise`): the file's seed (else 0), no mains wander.
        None if sections
            .iter()
            .flat_map(|s| s.elements.iter())
            .any(|e| matches!(e, Element::NoiseCurrent(_))) =>
        {
            let seed = match ctx.spec.noise.as_ref().and_then(|b| b.get("seed")) {
                Some(Value::Int(i)) => *i as u64,
                _ => 0,
            };
            Some(NoiseSpec {
                seed,
                rate_hz: sample_rate(lib)?,
                mains_rms: 0.0,
                mains_sources: Vec::new(),
            })
        }
        None => None,
        Some((seed, _, _, mains_rms)) => {
            let kept: HashSet<&str> = sections
                .iter()
                .flat_map(|s| s.elements.iter())
                .filter_map(|e| match e {
                    Element::SineSource(s) => Some(s.name.as_str()),
                    _ => None,
                })
                .collect();
            let mains: Vec<String> = if mains_rms > 0.0 {
                ctx.mains_sines
                    .iter()
                    .filter(|n| kept.contains(n.as_str()))
                    .cloned()
                    .collect()
            } else {
                Vec::new()
            };
            Some(NoiseSpec {
                seed,
                rate_hz: sample_rate(lib)?,
                mains_rms: if mains.is_empty() { 0.0 } else { mains_rms },
                mains_sources: mains,
            })
        }
    };
    let heaters = match &ctx.heaters {
        Some(start) => Some(heater_spec(&ctx, start)?),
        None => None,
    };
    // A devices entry's `emit: used` (Python's): its model only when an element uses it.
    let referenced: HashSet<&str> = sections
        .iter()
        .flat_map(|s| s.elements.iter())
        .filter_map(|e| match e {
            Element::Device(d) => Some(d.model.as_str()),
            _ => None,
        })
        .collect();
    let emit_used: HashSet<String> = ctx
        .models
        .iter()
        .filter(|(k, _)| {
            spec.devices
                .get(k)
                .and_then(|e| e.as_map())
                .is_some_and(|m| m.get("emit").is_some())
        })
        .map(|(_, m)| m.name().to_string())
        .collect();
    let mut models: Vec<DeviceModel> = ctx
        .models
        .into_iter()
        .map(|(_, m)| m)
        .filter(|m| !ctx.replaced_models.contains(m.name()))
        .filter(|m| !emit_used.contains(m.name()) || referenced.contains(m.name()))
        .collect();
    models.extend(ctx.core_models.into_iter().map(DeviceModel::MagneticCore));
    models.extend(ctx.macro_models);
    let ir = CircuitIr {
        version: IR_VERSION,
        title: spec.title.clone(),
        input_node: spec.input_node.clone(),
        controls: spec
            .cv_inputs
            .iter()
            .map(|(name, node)| (name, node, false))
            .chain(
                spec.audio_inputs
                    .iter()
                    .map(|(name, node)| (name, node, true)),
            )
            .map(|(name, node, audio)| circuitsim::ir::Control {
                name: name.clone(),
                node: node.clone(),
                audio,
            })
            .collect(),
        heaters,
        noise,
        probes: spec
            .probes
            .iter()
            .map(|n| Probe::Voltage { node: n.clone() })
            .collect(),
        models,
        sections,
    };
    ir.validate()
        .map_err(|e| Error(format!("{}: {}", spec.path.display(), e.0)))?;
    Ok(ir)
}

/// An event kernel (technique K: HYBRID_PHYSICS_PLAN.md H3, H5).
fn is_event_kernel(e: &Element) -> bool {
    matches!(
        e,
        Element::ThyratronEvents(_) | Element::ResetEvents(_) | Element::EdgeEvents(_)
    )
}
