"""Circuit file -> circuit IR (+ SPICE text): the generic builder (device builder, B1).

`build(spec, overrides)` resolves the parameters (varimu.circuit.spec), adds
the derived values, makes the device model instances (`devices`, with their
per-instance draws), expands every part of every section with the parts
library (varimu.circuit.parts), applies the tolerance draws and returns a
Circuit: the IR (both engines' input) and, for linear cores, its SPICE text.

A part is `NAME: {<macro>: <connection>, param: value, ...}`. NAME is its
element name (or the stem of its elements' names) and its tolerance
designator. A param is a parameter key (a string), `{value, source}` inline,
or a bare number; bare numbers only where a param is structural (turns ratios
of windings, phases, positions, counts), never for a physical value. Every
part may also carry `tolerance: none` (no draw: not a physical part of the
unit, e.g. a source impedance or a numerical leak) and `source` / `notes`.

Macro parts (connection; params, * = required):

    R           [a, b]; r*, parallel (n equal resistors: r / n)
    C           [a, b]; c*
    L           [a, b]; l*            (current a -> b; a is the dotted end)
    K           [L_a, L_b] (inductor names); k*
    V           [pos, neg]; v*
    sine        [pos, neg]; amplitude_v*, freq_hz*, offset_v, phase_deg
    mains       [pos, neg]; v_rms* (at the rated mains), phase_deg  (the file's `mains`)
    device      [pins...] (the model's pin order); model* (a `devices` key)
    pot         [end_a, wiper, end_b]; r*, at* (0 = wiper at end_a), taper_mid (an
                audio taper: the track's fraction at half rotation; default linear)
    noise_source [a, b]; psd_a2_hz* (a white current, always on: see Noise below)
    rheostat    [a, b]; r*, at* (0 = no resistance), taper_mid, reverse (1: a reverse-taper
                pot's wiper-to-end track, full resistance at 0, none at 1)
    tapped_pot  [end_a, tap, wiper, end_b]; r*, at*, tap* (fractions from end_a)
    t_pad       [a, b, common]; z*, atten_db*
    switch      <control key>; parts* (sub-parts, each with `in: [positions]` or always)
    transformer {label: {nodes: [dot, other], ratio, r, c, leak}} (each winding has ratio
                x turns; ratio 1 = the reference winding; leak its own series leakage);
                core* {material, area_m2, path_m, gap_m}, turns*, leakage_h (the total,
                referred to the reference winding, when windings have no leak),
                leak_couplings [{between: [a, b], k}] (couplings between two windings'
                leakages), interwinding {ends: [a, b], to, c}; or component (a transformer
                component version, NAME@N, or a parameter naming one: its compiled core,
                turns, per winding ratio / r / c / leak and leak_couplings, the circuit
                naming every one of its windings; anything the circuit gives overrides,
                e.g. a winding's r or the core's gap_m; the component's facing capacitances
                (its `capacitors`) are placed between the windings' ends, and shields at
                the nodes `shields: {name: node}` gives)
    bridge      [ac_a, ac_b, plus, minus]; model*, arm_c_f_per_area, area
    vr_tube     [anode, mid, cathode]; model*, operating_v*, ref_current_a*
    bjt         [c, b, e]; model* (a `devices` key whose device is a BJT component, NAME@N):
                a transistor, NAME starting with Q, with its model's RB / RC / RE and CJE /
                CJC as linear elements around it (varimu.devices.bjt, varimu.circuit.parts
                .bjt); a `device` part refuses a BJT (it would drop them)
    jfet        [d, g, s]; model* (a `devices` key whose device is a JFET component, NAME@N):
                a JFET, NAME starting with J, with its model's RD / RS and CGS / CGD as linear
                elements around it (varimu.devices.jfet, varimu.circuit.parts.jfet); a
                `device` part refuses a JFET
    capsule     [front, backplate, out]; component* (a capsule component version, NAME@N, or a
                parameter naming one), polarization_v*: the front pressure on `front`
                (pascals as volts), the electrodes backplate and out (varimu.devices.capsule)
    capsule_dual [front, rear, backplate, out_front, out_rear]; component* (a dual-diaphragm
                capsule version), polarization_front_v*, polarization_rear_v (0: the rear
                diaphragm unpolarized): the outside pressures on front and rear
    moving_coil [front, rear, plus, minus]; component* (a moving-coil cartridge version,
                NAME@N, or a parameter naming one): the pressures at its front and rear
                entries on front and rear (pascals as volts), the coil between plus and
                minus (varimu.devices.moving_coil, varimu.circuit.parts.moving_coil)
    ribbon_motor [front, rear, plus, minus]; component* (a ribbon motor version, NAME@N,
                or a parameter naming one): as moving_coil, the ribbon's ends between plus
                and minus (varimu.devices.ribbon: compiled to moving_coil's format and
                expanded by varimu.circuit.parts.moving_coil; the step-up transformer is a
                part of its own); stop (a motor with shutter stops, the RCA 77-DX's: the
                stop picked, 0, 1, ..., or a parameter naming one; varimu.devices.ribbon
                .at_stop; required for such a motor, refused for one without)
    speaker     [plus, minus, out]; component* (a speaker component version, NAME@N, or
                a parameter naming one), distance_m* (the listening point, on axis), the
                cabinet: width_m*, height_m*, depth_m* (0: a flat baffle), offset_x_m,
                offset_y_m (the driver's centre from the baffle's): the driver between
                plus and minus, the sound pressure at the listening point on `out`
                (pascals as volts; varimu.devices.speaker)
    plate       [plus, minus, out, out_r?]; component* (a plate component version, NAME@N,
                or a parameter naming one), decay_500hz_s* (the damper, as the decay at
                500 Hz): the exciter between plus and minus, the pickup (its capacitance in
                series) from out to ground; out_r: the component's second pickup, the
                stereo pair (stereo, 1: a control's switch; 0 builds mono, out_r left
                alone) (varimu.devices.plate, varimu.circuit.parts.plate)
    spring_tank [plus, minus, out, out_r?]; component* (a spring tank component version,
                NAME@N): the input coil between plus and minus, the output coil from the
                springs' EMF to out, its cold end grounded; out_r: a split tank, every
                second spring on an output coil of its own to out_r (stereo, 1: as the
                plate's) (varimu.devices.spring, varimu.circuit.parts.spring_tank)
    harp        [out]; component* (a harp component version, NAME@N, or a parameter naming
                one: kind ep_harp, varimu.rhodes.compile), rate_hz* and contact_rate_hz*
                (numerics: the voices' and the hammer's contact's rate floors): the harp's
                EMF behind its coils' resistance and inductance into out, its keys played
                by note events (docs/RHODES_PLAN.md RH3; varimu.circuit.parts.harp).
                Optional: imp_seed and imp_amount (an imperfect instrument:
                varimu.rhodes.imperfection), with the parts' shares imp_tuning,
                imp_voicing, imp_tips, imp_decay, imp_dampers, imp_hammer, imp_release
                (each 1 when absent); sym_on (> 0.5: the keys ring in sympathy through
                the tone bar rail, varimu.rhodes.sympathetic) and sym_amount (its
                coupling, 1 when absent)
    wurli_reeds [plate]; component* (a reeds component version, NAME@N, or a parameter
                naming one: kind ep_reeds, varimu.wurlitzer.compile), rate_hz* and
                contact_rate_hz* (numerics: the voices' and the hammer's contact's rate
                floors): the Wurlitzer 200A's reeds as circuitsim's medium, sensing the comb
                plate and pushing the reeds' current into it through their standing
                capacitance, its keys played by note events (docs/WURLITZER_PLAN.md WZ4;
                varimu.circuit.parts.wurli_reeds)
    barkhausen  [core]; material* and path_m* (the transformer's core: the same values),
                stress* (the pinning: 0 off, 1 realistic, larger: fewer, bigger jumps; a
                control), seed* (the landscape's draws, a whole number): Barkhausen
                avalanches in that core, a medium replaying the core node's B through the
                core's model and feeding the jumps back into it (docs/PART_NOISE_PLAN.md;
                varimu.devices.barkhausen, varimu.circuit.parts.barkhausen)
    clav_strings [centre, bridge, bridge_neg]; component* (a Clavinet strings component
                version, NAME@N, or a parameter naming one: kind clav_strings,
                varimu.clavinet.compile), rate_hz* and contact_rate_hz* (numerics: the
                voices' and the contacts' rate floors): the pickups' EMFs on centre and
                bridge, the bridge's negated on bridge_neg, each to ground; its keys played
                by note events (docs/CLAVINET_PLAN.md CL3; varimu.circuit.parts.clav_strings).
                Optional, all or none: wear_seed, wear_age, wear_tuning, wear_strings,
                wear_tangents, wear_yarn, wear_pickups (the instrument's wear:
                varimu.clavinet.wear)
    nova_keys   [the 12 oscillators' vibrato grids (F to E), bus A, bus C, the + rail, the 3 cut-off
                taps, then a plate lead per four keys and an output per lead]; component* (a
                Novachord keys component version, NAME@N: kind nova_keys,
                varimu.novachord.compile), first_key*, last_key* (whole plate leads),
                mellow*, normal_vibrato*, small_vibrato* (0 / 1: the switches),
                v_per_a* (each output's volts per ampere of
                its lead's plate current): the keys as circuitsim's medium, played by note
                events (docs/NOVACHORD_PLAN.md NV4; varimu.circuit.parts.nova_keys)
    nickel_keys [out]; component* (a Nickel Organ component version, NAME@N, or a
                parameter naming one: kind nickel_keys, varimu.nickel.compile),
                rate_hz* and step_hz* (numerics: the line outs' and the physics' rate
                floors), sustain*, polarize* (0-1: the panel), max_keys* (keys sounding
                at once): the keys' summed line outs on out (to ground), played by
                note events (docs/NICKEL_ORGAN_DEVICE_PLAN.md;
                varimu.circuit.parts.nickel_keys)
    invented_keys [out]; component* (an invented keyboard component version, NAME@N, or a
                parameter naming one: kind invented_keys, varimu.invented.keys.compile),
                rate_hz* (numerics: the keys' rate floor), max_keys* (keys sounding at
                once), k0-k3 (0-1: the panel, the instrument says what each is; absent,
                0): the keys' summed output on out (to ground), played by note events
                (docs/INVENTED_LIVE_PLAN.md; varimu.circuit.parts.invented_keys)
    reed_keys   [loc, line, out_loc, out_line]; component* (a reed keyboard component version,
                NAME@N, or a parameter naming one: kind reed_keys,
                varimu.victorian.compile), step_hz* (numerics: the keys' internal
                rate's floor), v_per_a* (the outputs' volts per ampere): the Victorian
                synth's reeds as circuitsim's medium, sensing the local battery loc and the
                line, driving the keys' summed local and line currents (to ground), played
                by note events (docs/VICTORIAN_SYNTH_PLAN.md; varimu.circuit.parts.reed_keys)
    tape        [rec_plus, rec_minus, out]; component* (a tape component version, NAME@N, or
                a parameter naming one), and the machine's physical values (all *):
                speed_m_s, f_bias_hz, bias_a_m (the bias's deep-gap field), rec_gap_m,
                rep_gap_m, pole_m, relax_m, spacing_m, track_m, head_distance_m, rec_l_h,
                rec_r_ohm, rec_h_per_a, rep_l_h, rep_r_ohm, rep_h_per_a: the record coil
                between rec_plus and rec_minus, the repro coil from out to ground
                (varimu.devices.tape_machine.TapeStream, varimu.circuit.parts.tape);
                optional, all or none, the transport's wow and flutter
                (parts.TAPE_TRANSPORT: capstan_d_m, capstan_rms, roller_d_m, ...);
                bias_substeps (the literal bias), supply and supply_nominal_hz
                (varispeed), reduction (config/tape_reductions/<name>.json: the medium
                an events build plays) and reduction_bias (a control: the reduced tape's
                bias is that control's setting through the reduction's measured bias map,
                e.g. BIAS ADJUST's capacitance to the head's bias; without it the
                reduction's own bias), cell_m (the medium's cells' length; absent, 7.62
                per wavelength of the nominal f_bias_hz: with the literal bias the cells
                alias the field peaks' pattern to |8 f_b - v / cell_m| at the
                oscillator's actual f_b, so a machine whose oscillator runs off nominal
                may need shorter cells; a reduction keeps its own)

R, C, pot, rheostat, tapped_pot and t_pad parts take their tolerance draw (by NAME, in
the file's tolerance classes); a switch's sub-parts take their own.

A `devices` entry: {device* (a device file, or a parameter naming one),
name (default <device>_<key>), instance (false: the device file's model as
is), tolerance (tube: emission / mu draws by the key as designator), parallel,
emission, mu, grid_contact_v, area, events}. `events` (a triode thyratron's): the name of
its technique-K tables, config/events/<name>.json (HYBRID_PHYSICS_PLAN.md H3; generated
from the unit's reference by scripts/thyratron_kernels.py --write), for the K build.
Models are in `devices` order, then the transformer cores in order of appearance.

Circuit-specific macros: `register()` adds one (a module that a circuit file
names under `derived` can register its macros on import).

Noise (device builder B5; the file's `noise` block, or `build(..., noise=)`): each part's
noise elements follow its own. Every Resistor of an R, pot, rheostat, tapped_pot or t_pad
part and a transformer's winding resistances get a NoiseCurrent `IN_<name>` (4kT/R at the
block's temperature_k), except parts whose value's source is `numerical:` (a leak for the
solver, not a part) and resistors on a core node (a gap or core loss: magnetic, not
electrical); a capsule's acoustic resistances get theirs (its readout resistor none), a
moving coil's coil, eddy-current and acoustic resistances theirs (its diaphragm's
numerical leak, `_leak`, none); other
macros' internals (mains, bridge, vr_tube, speaker) get none. A `noise_source` part
([a, b], psd_a2_hz: a white current's one-sided density, from a through the source to b: an
avalanche junction's noise, the Minimoog's noise generator) is a signal source: its NoiseCurrent
is in every build, the circuit's noise on or off (its stream keyed by the file's `noise` seed,
else 0). Every
triode or pentode instance of a `device` part gets a TubeNoise `BN_<name>` (shot_k from
varimu.devices.noise, a pentode's partition factor, flicker_v2 over its `parallel` count:
independent cathodes average). A `bjt` or `jfet` part (CHAINS_PLAN.md NH2) gets its
parasitic resistors' Johnson noise (RB, RC, RE; RD, RS) and a TransistorNoise `BN_<name>` (the
block's temperature_k for a JFET's channel; KF and AF from config/device_noise.yaml by the
component's name, none listed: no flicker). An `opamp` part with the datasheet's noise
(`en_v_rthz`, `in_a_rthz`, each with an optional 1/f corner `en_corner_hz` / `in_corner_hz`)
gets `IN_<NAME>_en` (a NoiseCurrent of (OPAMP_GM_S en)^2 into its integrator node: en referred
to the input through the first stage), `IN_<NAME>_ip` / `IN_<NAME>_im` (in from each input to
ground) and, with a corner, FlickerCurrents `IF_<NAME>_en` / `_ip` / `_im` of density
white x corner / f; an op-amp without them is noiseless (the circuit's own resistors aside).

Event kernels (HYBRID_PHYSICS_PLAN.md H3; `build(..., events=True)`, off by default): every
`device` part of a thyratron becomes its ThyratronEvents (its `devices` entry's `events`
tables, which must be for the same component version), and the thyratron's model leaves the
IR. A thyratron without tables is an error in that build. A section with event kernels in
it runs at the sample rate (its `substeps`, `decimate` and `owns` dropped): K replaces the
multi-rate island (technique M1) the file renders the tube in. A section with
`substeps_in: events` is the other way round: K's kernels run in its island (finer than the
sample), and a build without kernels (`literal=True`, their reference) runs it at the sample
rate.

Heated cathodes (device builder B6; the file's `heaters` block, or `build(..., heaters=)`):
every triode, pentode and vacuum diode instance of a `device` part gets a HeatedCathode
`BH_<name>` after its noise (its emission from config/cathodes.yaml's heater ratings, times
its `parallel` count); the IR's `heaters` block has the oxide constants and the heater
ratio (the mains setting over the rated mains; 1 without a `mains` block).
"""

from __future__ import annotations

import dataclasses
import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from varimu.circuit import parts, spice
from varimu.circuit.ir import (
    GROUND,
    Capacitor,
    CircuitIR,
    Control,
    Coupling,
    Device,
    DeviceModel,
    EdgeEvents,
    Element,
    FlickerCurrent,
    HeatedCathode,
    HeaterSpec,
    Inductor,
    NoiseCurrent,
    NoiseSpec,
    ResetEvents,
    Resistor,
    Section,
    SineSource,
    Tape,
    TapeCrosstalk,
    TapeMedium,
    TapeReduction,
    TapeReductionPoint,
    ThyratronEvents,
    TransistorNoise,
    TubeNoise,
    Vccs,
    VoltageProbe,
    VoltageSource,
    Winding,
    pins_of,
)
from varimu.circuit.spec import CircuitSpec, resolve
from varimu.config import ConfigError, load_sim_settings
from varimu.devices import cathode as cathode_mod
from varimu.devices import hum as hum_mod
from varimu.devices import noise as noise_mod
from varimu.devices import ribbon as ribbon_mod
from varimu.devices import versions
from varimu.devices.arc import Arc
from varimu.devices.bjt import Bjt
from varimu.devices.core import MagneticCore, core_model
from varimu.devices.diode import JunctionDiode, VacuumDiode
from varimu.devices.jfet import Jfet
from varimu.devices.library import (
    component_data,
    load_capsule,
    load_device,
    load_dual_capsule,
    load_moving_coil,
    load_plate,
    load_ribbon_motor,
    load_speaker,
    load_spring_tank,
    load_tape,
)
from varimu.devices.pentode import Pentode
from varimu.devices.photocell import Photocell
from varimu.devices.speaker import Cabinet
from varimu.devices.table import GRIDS
from varimu.devices.thyratron import Thyratron
from varimu.devices.triode import Triode

CORE_MODES = ("ja", "linear")
_REQUIRED = object()
_PART_KEYS = {"tolerance", "source", "notes"}  # any part may carry these


# --- Parameters ----------------------------------------------------------------------------


@dataclass
class Context:
    """One build: the spec, the resolved parameters plus derived values, the device
    models, and what the parts used."""

    spec: CircuitSpec
    q: dict[str, Any]
    cores: str
    tolerance: parts.Tolerance | None
    models: dict[str, DeviceModel] = field(default_factory=dict)  # devices key -> model
    core_models: list[MagneticCore] = field(default_factory=list)
    macro_models: list[DeviceModel] = field(default_factory=list)  # a speaker's field
    used_devices: set[str] = field(default_factory=set)
    designators: set[str] = field(default_factory=set)
    missing_class: set[str] = field(default_factory=set)
    section_tolerance: str | None = None  # the current section's `tolerance`
    mains_sines: list[str] = field(default_factory=list)  # the mains macro's sources
    noise: Noise | None = None  # noise sources on (B5)
    hum: Hum | None = None  # the stray field's hum on (varimu.devices.hum)
    # transformer part -> its windings (the hum's pickups find them here)
    winding_parts: dict[str, list[Winding]] = field(default_factory=dict)
    parallel: dict[str, int] = field(default_factory=dict)  # model name -> `parallel`
    types: dict[str, str] = field(default_factory=dict)  # model name -> its device's name
    heaters: str | None = None  # heated cathodes (B6): "warm" | "cold" start, None: off
    events: bool = False  # thyratrons as their event kernels (H3)
    speaker_readout: bool = True  # False: a speaker's terminal voltage on its `out` (live)
    replaced_models: set[str] = field(default_factory=set)  # model names K replaced
    # The literal bias's substeps of every tape an events build reduced: the sections at
    # them run at the sample rate.
    tape_islands: set[int] = field(default_factory=set)

    def fail(self, where: str, msg: str) -> ConfigError:
        return ConfigError(f"{self.spec.path}: {where}: {msg}")

    def ref(self, where: str, key: str) -> Any:
        if key in self.q:
            return self.q[key]
        if key in self.spec.device_params:  # null: the device file's value
            return None
        raise self.fail(where, f"unknown parameter {key!r}")

    def physical(self, where: str, x: Any) -> Any:
        """A physical value: a parameter key or {value, source}; never a bare number."""
        if isinstance(x, str):
            return self.ref(where, x)
        if isinstance(x, Mapping) and "value" in x:
            if not str(x.get("source", "")).strip():
                raise self.fail(where, "an inline value needs a `source`")
            return x["value"]
        raise self.fail(where, f"{x!r}: give a parameter key or {{value, source}}")

    def number(self, where: str, x: Any) -> Any:
        """A structural number (a ratio, phase, position, count) or a physical value."""
        if isinstance(x, int | float) and not isinstance(x, bool):
            return x
        return self.physical(where, x)

    def count(self, where: str, x: Any) -> int:
        v = self.number(where, x)
        if int(v) != v or v < 1:
            raise self.fail(where, f"{v} is not a count")
        return int(v)

    def text(self, where: str, x: Any) -> str:
        """A name (a device file, a material): a parameter holding it, or the name."""
        if not isinstance(x, str):
            raise self.fail(where, f"{x!r} is not a name")
        return self.q[x] if x in self.q else x

    def model(self, where: str, key: Any) -> DeviceModel:
        if key not in self.models:
            raise self.fail(where, f"unknown device {key!r} (not in `devices`)")
        self.used_devices.add(key)
        return self.models[key]


@dataclass(frozen=True)
class Noise:
    """A build's noise (B5): the seed, the resistors' temperature, K_f, the mains wander's
    rms."""

    seed: int
    temperature_k: float
    flicker_v2: float
    mains_rms: float


# Parts whose resistors are resistors (their noise), and the param holding their value.
_NOISY = {
    "R": "r", "pot": "r", "rheostat": "r", "tapped_pot": "r", "t_pad": "z", "transformer": None,
    "capsule": None, "capsule_dual": None, "harp": None, "clav_strings": None, "moving_coil": None,
    "ribbon_motor": None, "bjt": None, "jfet": None,
}  # fmt: skip

DEVICE_NOISE_FILE = Path(__file__).resolve().parents[2] / "config" / "device_noise.yaml"


def device_noise_table() -> dict[str, dict]:
    """config/device_noise.yaml's `flicker` block: component name -> {kf, af, source}."""
    import yaml

    d = yaml.safe_load(DEVICE_NOISE_FILE.read_text(encoding="utf-8")) or {}
    return dict(d.get("flicker") or {})


def _flicker_of(component: str) -> tuple[float, float]:
    """(kf, af) of a transistor component (its name, any version); (0, 1): none listed."""
    e = device_noise_table().get(component.split("@", 1)[0])
    if e is None:
        return 0.0, 1.0
    return float(e["kf"]), float(e["af"])


def _numerical(ctx: Context, x: Any) -> bool:
    """Whether a part's value `x` (a key or {value, source}) is sourced `numerical:`."""
    if isinstance(x, str):
        for table in (ctx.spec.values, ctx.spec.controls, ctx.spec.device_params):
            if x in table:
                return str(table[x].get("source", "")).strip().startswith("numerical")
        return False
    if isinstance(x, Mapping):
        return str(x.get("source", "")).strip().startswith("numerical")
    return False


def _noise_elements(
    ctx: Context, kind: str, name: str, entry: Mapping, els: list[Element]
) -> list[Element]:
    """A part's noise elements (the module docstring says which)."""
    nz = ctx.noise
    out: list[Element] = []
    if kind == "opamp":
        return _opamp_noise(ctx, name, entry, els)
    if kind in _NOISY:
        key = _NOISY[kind]
        if key is not None and _numerical(ctx, entry.get(key)):
            return out
        cores = {e.core for e in els if isinstance(e, Winding)}
        for e in els:
            if kind.startswith("capsule") and e.name.rsplit("_", 1)[-1].startswith("x"):
                continue  # the capsule's readout resistor: a numerical element
            if kind in ("moving_coil", "ribbon_motor") and e.name.endswith("_leak"):
                continue  # the diaphragm's (a ribbon mode's) DC leak: a numerical element
            if isinstance(e, Resistor) and e.a not in cores and e.b not in cores:
                psd = 4.0 * noise_mod.K_B * nz.temperature_k / e.r_ohm
                out.append(NoiseCurrent(f"IN_{e.name}", e.a, e.b, psd))
        if kind in ("bjt", "jfet"):
            for e in els:
                if isinstance(e, Device):
                    kf, af = _flicker_of(ctx.types.get(e.model, e.model))
                    out.append(
                        TransistorNoise(f"BN_{e.name}", e.name, kind, nz.temperature_k, kf, af)
                    )
    elif kind == "device":
        by_name = {m.name: m for m in ctx.models.values()}
        for e in els:
            m = by_name.get(e.model) if isinstance(e, Device) else None
            if isinstance(m, Triode | Pentode):
                out.append(
                    TubeNoise(
                        f"BN_{e.name}",
                        e.name,
                        noise_mod.shot_k(),
                        noise_mod.PARTITION if isinstance(m, Pentode) else 0.0,
                        nz.flicker_v2 / ctx.parallel.get(m.name, 1),
                    )
                )
    return out


OPAMP_NOISE_KEYS = ("en_v_rthz", "in_a_rthz", "en_corner_hz", "in_corner_hz")


def _opamp_noise(ctx: Context, name: str, entry: Mapping, els: list[Element]) -> list[Element]:
    """An op-amp part's noise (the module docstring): en into its integrator node, in at its
    inputs, each with its 1/f corner."""
    v = {
        k: None if entry.get(k) is None else float(ctx.physical(f"{name}.{k}", entry[k]))
        for k in OPAMP_NOISE_KEYS
    }
    upper = name.upper()
    r_in = next(e for e in els if isinstance(e, Resistor) and e.name == f"R{upper}_i")
    n1 = f"{name.lower()}_1"
    out: list[Element] = []
    terms = []
    if v["en_v_rthz"] is not None:
        gm_en = parts.OPAMP_GM_S * v["en_v_rthz"]
        terms.append(("en", GROUND, n1, gm_en * gm_en, v["en_corner_hz"]))
    if v["in_a_rthz"] is not None:
        a2 = v["in_a_rthz"] * v["in_a_rthz"]
        terms += [("ip", r_in.a, GROUND, a2, v["in_corner_hz"]),
                  ("im", r_in.b, GROUND, a2, v["in_corner_hz"])]  # fmt: skip
    for tag, a, b, psd, corner in terms:
        if a == b:
            continue  # an input on ground: its current noise flows nowhere
        out.append(NoiseCurrent(f"IN_{upper}_{tag}", a, b, psd))
        if corner is not None and corner > 0:
            out.append(FlickerCurrent(f"IF_{upper}_{tag}", a, b, psd * corner))
    return out


# --- Macro parts --------------------------------------------------------------------------------


@dataclass(frozen=True)
class Param:
    kind: str  # "physical" | "number" | "count" | "device" | "raw"
    default: Any = _REQUIRED


@dataclass(frozen=True)
class Macro:
    """How a macro part reads: its connection (n_nodes nodes, or None: the macro reads
    the connection itself; up to `optional_nodes` more may follow), its params, and the
    expansion into elements."""

    expand: Callable[[Context, str, Any, dict[str, Any]], list[Element]]
    n_nodes: int | None
    params: dict[str, Param]
    toleranced: bool = False
    optional_nodes: int = 0


MACROS: dict[str, Macro] = {}


def register(name: str, macro: Macro) -> None:
    if name in MACROS:
        raise ValueError(f"macro {name!r} already registered")
    MACROS[name] = macro


def _resolve_params(ctx: Context, where: str, macro: Macro, entry: Mapping) -> dict[str, Any]:
    out = {}
    for k, prm in macro.params.items():
        if k not in entry:
            if prm.default is _REQUIRED:
                raise ctx.fail(where, f"needs `{k}`")
            out[k] = prm.default
            continue
        x, w = entry[k], f"{where}.{k}"
        if prm.kind == "physical":
            out[k] = ctx.physical(w, x)
        elif prm.kind == "number":
            out[k] = ctx.number(w, x)
        elif prm.kind == "count":
            out[k] = ctx.count(w, x)
        elif prm.kind == "device":
            out[k] = ctx.model(w, x)
        else:
            out[k] = x
    return out


def expand_part(ctx: Context, name: str, entry: Mapping, *, extra=()) -> list[Element]:
    """The elements of part `name`, tolerance draw applied."""
    if not isinstance(entry, Mapping):
        raise ctx.fail(name, "a part is a mapping {<macro>: <connection>, ...}")
    kinds = [k for k in entry if k in MACROS]
    if len(kinds) != 1:
        raise ctx.fail(name, f"needs exactly one macro of {sorted(MACROS)}, has {kinds}")
    kind = kinds[0]
    macro = MACROS[kind]
    unknown = set(entry) - {kind} - set(macro.params) - _PART_KEYS - set(extra)
    if unknown:
        raise ctx.fail(name, f"{kind}: unknown keys {sorted(unknown)}")
    conn = entry[kind]
    if macro.n_nodes is not None:
        top = macro.n_nodes + macro.optional_nodes
        if not isinstance(conn, list) or not macro.n_nodes <= len(conn) <= top:
            count = f"{macro.n_nodes}" if top == macro.n_nodes else f"{macro.n_nodes}-{top}"
            raise ctx.fail(name, f"{kind} takes {count} nodes, got {conn!r}")
        conn = [str(n) for n in conn]
    els = macro.expand(ctx, name, conn, _resolve_params(ctx, name, macro, entry))
    tol = entry.get("tolerance", ctx.section_tolerance)
    if tol not in (None, "none"):
        raise ctx.fail(name, f"tolerance: {tol!r} (a part's class is in the tolerance block)")
    if macro.toleranced and ctx.tolerance is not None and tol != "none":
        ctx.designators.add(name)
        try:
            els = ctx.tolerance.apply(els, name)
        except KeyError as e:
            ctx.missing_class.update(e.args[0])
    if ctx.events and kind == "device":
        els = [_events_element(ctx, e) if isinstance(e, Device) else e for e in els]
    if ctx.noise is not None:
        els = els + _noise_elements(ctx, kind, name, entry, els)
    if ctx.heaters is not None and kind == "device":
        els = els + _heated(ctx, els)
    return els


EVENTS_DIR = Path(__file__).resolve().parents[2] / "config" / "events"


def _events_element(ctx: Context, el: Device) -> Element:
    """A thyratron's device element as its event kernels (the module docstring)."""
    from varimu.devices import thyratron_events as te

    key = next(k for k, m in ctx.models.items() if m.name == el.model)
    model = ctx.models[key]
    if not isinstance(model, Thyratron):
        return el
    where = f"devices.{key}"
    entry = ctx.spec.devices[key]
    if "events" not in entry:
        raise ctx.fail(where, "a thyratron in an events build needs its `events` tables")
    if model.mu_g2 is not None:
        raise ctx.fail(where, "event kernels are for triode thyratrons")
    name = ctx.text(where, entry["events"])
    path = EVENTS_DIR / f"{name}.json"
    if not path.exists():
        raise ctx.fail(where, f"no tables {path} (scripts/thyratron_kernels.py --write)")
    t = te.Tables.load(path)
    device = str(versions.require_pinned(ctx.text(where, entry["device"])))
    if t.unit.device != device:
        raise ctx.fail(where, f"tables {name} are for {t.unit.device}, not {device}")
    ctx.replaced_models.add(model.name)
    return te.element(t, el.name, *el.nodes, model=model, source=te.source_label(name, t))


def _heated(ctx: Context, els: list[Element]) -> list[Element]:
    """A `device` part's heated cathodes (B6)."""
    ox, tubes = cathode_mod.load_cathodes()
    by_name = {m.name: m for m in ctx.models.values()}
    out: list[Element] = []
    for e in els:
        m = by_name.get(e.model) if isinstance(e, Device) else None
        if not isinstance(m, Triode | Pentode | VacuumDiode):
            continue
        kind = ctx.types.get(m.name, m.name)
        if kind not in tubes:
            raise ctx.fail(e.name, f"no heater rating for {kind} in config/cathodes.yaml")
        is0 = cathode_mod.instance_is0_a(ox, tubes[kind], ctx.parallel.get(m.name, 1))
        out.append(HeatedCathode(f"BH_{e.name}", e.name, is0))
    return out


def _nodes_device(ctx: Context, name: str, conn: Any, a: dict) -> list[Element]:
    model = a["model"]
    if isinstance(model, Bjt):
        raise ctx.fail(name, "a BJT is placed with a `bjt` part (its series R and junction C)")
    if isinstance(model, Jfet):
        raise ctx.fail(name, "a JFET is placed with a `jfet` part (its series R and gate C)")
    pins = pins_of(model)
    if not isinstance(conn, list) or len(conn) != len(pins):
        raise ctx.fail(name, f"device {model.name} has pins {pins}, got {conn!r}")
    return [Device(name, model.name, tuple(str(n) for n in conn))]


def _opamp(ctx: Context, name: str, conn: list[str], a: dict) -> list[Element]:
    """The op-amp macro (parts.opamp): nodes plus, minus, out and, with an open
    collector, its emitter's rail v_minus."""
    oc = a["open_collector"]
    if oc is not None and not isinstance(oc, Bjt):
        raise ctx.fail(name, f"opamp: open_collector {oc.name} is not a BJT")
    try:
        return parts.opamp(
            name,
            *conn[:3],
            a["a0"],
            a["gbw_hz"],
            a["r_out_ohm"],
            a["r_in_ohm"],
            None if a["clamp"] is None else a["clamp"].name,
            a["swing_v"],
            a["slew_v_per_s"],
            oc,
            conn[3] if len(conn) > 3 else None,
        )
    except ValueError as e:
        raise ctx.fail(name, str(e)) from None


def _exception(ctx: Context, name: str, x: Mapping) -> list[Element]:
    """A physics exception's element (spec.exceptions; varimu.devices.reset_events) from its
    tables, config/events/<tables>.json, and its `parts` expanded beside it."""
    where = f"exceptions.{name}"
    tname = ctx.text(where, x["tables"])
    path = EVENTS_DIR / f"{tname}.json"
    if not path.exists():
        raise ctx.fail(where, f"no tables {path.name} in config/events/")
    d = json.loads(path.read_text(encoding="utf-8"))
    if d.get("kind") != x["kind"]:
        raise ctx.fail(where, f"{path.name} holds {d.get('kind')!r} tables, not {x['kind']!r}")
    source = f"config/events/{tname}.json"
    if x["kind"] == "reset":
        el: Element = ResetEvents(
            name=name, sense=str(x["sense"]), src=str(x["src"]), dst=str(x["dst"]),
            c_f=float(d["c_f"]), ref_rate_hz=float(d["ref_rate_hz"]),
            log_slope=tuple(float(v) for v in d["log_slope"]),
            v_t_v=tuple(float(v) for v in d["v_t_v"]),
            dead_s=tuple(float(v) for v in d["dead_s"]),
            pulses_a=tuple(tuple(float(v) for v in pl) for pl in d["pulses_a"]),
            g_s=tuple(float(v) for v in d["g_s"]),
            source=source,
        )  # fmt: skip
    else:
        el = EdgeEvents(
            name=name, plus=str(x["plus"]), minus=str(x["minus"]), src=str(x["src"]),
            dst=str(x["dst"]), ref_rate_hz=float(d["ref_rate_hz"]),
            log_slope=tuple(float(v) for v in d["log_slope"]),
            waves_a=tuple(tuple(tuple(float(v) for v in w) for w in r) for r in d["waves_a"]),
            source=source,
            follows=None if x.get("follows") is None else str(x["follows"]),
            follow_gain=(None if x.get("follow_gain") is None
                         else float(ctx.physical(f"{where}.follow_gain", x["follow_gain"]))),
        )  # fmt: skip
    els = [el]
    for pname, entry in (x.get("parts") or {}).items():
        els += expand_part(ctx, str(pname), entry)
    return els


def _bjt(ctx: Context, name: str, conn: list[str], a: dict) -> list[Element]:
    model = a["model"]
    if not isinstance(model, Bjt):
        raise ctx.fail(name, f"bjt: {model.name} is not a BJT")
    if not name.upper().startswith("Q"):
        raise ctx.fail(name, "a bjt part's name starts with Q (its SPICE element)")
    return parts.bjt(name, *conn, model)


def _jfet(ctx: Context, name: str, conn: list[str], a: dict) -> list[Element]:
    model = a["model"]
    if not isinstance(model, Jfet):
        raise ctx.fail(name, f"jfet: {model.name} is not a JFET")
    if not name.upper().startswith("J"):
        raise ctx.fail(name, "a jfet part's name starts with J (its SPICE element)")
    return parts.jfet(name, *conn, model)


def _mains(ctx: Context, name: str, conn: list[str], a: dict) -> list[Element]:
    m = ctx.spec.mains
    if not m:
        raise ctx.fail(name, "a mains part needs the file's `mains` block")
    w = "mains"
    ctx.mains_sines.append(name)
    return [
        parts.mains_sine(
            name,
            *conn,
            v_rms=a["v_rms"],
            mains_v_rms=ctx.ref(w, m["v_rms"]),
            rated_mains_v_rms=ctx.physical(f"{w}.rated_v_rms", m["rated_v_rms"]),
            mains_hz=ctx.ref(w, m["hz"]),
            phase_deg=a["phase_deg"],
        )
    ]


def _switch(ctx: Context, name: str, conn: Any, a: dict) -> list[Element]:
    if not isinstance(conn, str) or conn not in ctx.spec.controls:
        raise ctx.fail(name, f"switch: {conn!r} is not a control")
    position = int(ctx.ref(name, conn))
    els: list[Element] = []
    for sub, entry in (a["parts"] or {}).items():
        where = f"{name}.{sub}"
        positions = entry.get("in") if isinstance(entry, Mapping) else None
        if positions is not None and not isinstance(positions, list):
            raise ctx.fail(where, "`in` is a list of positions")
        part = expand_part(ctx, sub, entry, extra=("in",))
        if positions is None or position in positions:
            els += part
    return els


def _transformer(ctx: Context, name: str, conn: Any, a: dict) -> list[Element]:
    spec = transformer_spec(ctx, name, conn, a)
    iw, c_iw = None, 0.0
    if a["interwinding"] is not None:
        d = a["interwinding"]
        iw = ((str(d["ends"][0]), str(d["ends"][1])), str(d["to"]))
        c_iw = ctx.physical(f"{name}.interwinding.c", d["c"])
    try:
        els, model = parts.transformer(
            name,
            spec.windings,
            spec.core,
            turns=spec.turns,
            leakage_h=spec.leakage_h,
            interwinding=iw,
            c_interwinding_f=c_iw,
            couplings=spec.couplings,
            cores=ctx.cores,
        )
    except ValueError as err:
        raise ctx.fail(name, str(err)) from err
    if ctx.cores != "linear":
        ctx.core_models.append(model)
    ctx.winding_parts[name] = [e for e in els if isinstance(e, Winding)]
    return els + _component_capacitors(ctx, name, spec, a["shields"])


def _component_capacitors(
    ctx: Context, name: str, spec: TransformerSpec, shields: Any
) -> list[Element]:
    """The component's facing capacitances (its `capacitors`: between winding terminals,
    `<label>.dot` / `<label>.other`, and shields, `shield.<name>`, whose nodes the part
    names in `shields: {<name>: node}`); one with both ends on one node is left out."""
    nodes = {}
    for w in spec.windings:
        nodes[f"{w.label}.dot"] = w.dot
        nodes[f"{w.label}.other"] = w.other
    wanted = {t.split(".", 1)[1] for c in spec.capacitors for t in c[:2] if t.startswith("shield.")}
    if shields is not None:
        if not isinstance(shields, Mapping):
            raise ctx.fail(f"{name}.shields", "a mapping {shield: node}")
        for s, node in shields.items():
            if str(s) not in wanted:
                raise ctx.fail(f"{name}.shields", f"the component has no shield {s}")
            nodes[f"shield.{s}"] = str(node)
    upper = name.upper()
    els: list[Element] = []
    for t1, t2, c in spec.capacitors:
        for term in (t1, t2):
            if term not in nodes:
                what = term.split(".", 1)[1]
                raise ctx.fail(
                    name, f"the component's capacitor to {term}: shields: {{{what}: node}}"
                )
        if nodes[t1] == nodes[t2] or c <= 0:
            continue
        n1, n2 = t1.replace(".", "_"), t2.replace(".", "_")
        els.append(Capacitor(f"C{upper}_{n1}_{n2}", nodes[t1], nodes[t2], c))
    return els


@dataclass(frozen=True)
class TransformerSpec:
    windings: list[parts.WindingSpec]
    core: parts.CoreSpec
    turns: float
    leakage_h: float | None
    couplings: list[tuple[str, str, float]]
    capacitors: list[tuple[str, str, float]]  # the component's: terminal, terminal, F


def _transformer_component(ctx: Context, name: str, a: dict) -> dict[str, Any] | None:
    """The compiled block of the part's transformer component, if it names one."""
    if a["component"] is None:
        return None
    where = f"{name}.component"
    try:
        ref = str(versions.require_pinned(ctx.text(where, a["component"])))
        data = component_data(ref)
    except (versions.VersionError, ValueError) as err:
        raise ctx.fail(where, str(err)) from err
    if data.get("kind") != "transformer" or not isinstance(data.get("compiled"), Mapping):
        raise ctx.fail(where, f"{ref} is not a compiled transformer component")
    return data["compiled"]


def transformer_spec(ctx: Context, name: str, conn: Any, a: dict) -> TransformerSpec:
    if not isinstance(conn, Mapping) or not conn:
        raise ctx.fail(name, "transformer: a mapping of windings {label: {nodes, ...}}")
    comp = _transformer_component(ctx, name, a)
    cw = comp["windings"] if comp is not None else {}
    if comp is not None:
        if set(conn) != set(cw):
            raise ctx.fail(
                name,
                f"the component's windings are {sorted(cw)}; the part names {sorted(conn)}",
            )
        if a["leakage_h"] is not None:
            raise ctx.fail(name, "leakage_h: a component gives every winding its leak")
    windings = []
    for label, w in conn.items():
        where = f"{name}.{label}"
        unknown = set(w) - {"nodes", "ratio", "r", "c", "leak"}
        if unknown or len(w.get("nodes", ())) != 2:
            raise ctx.fail(where, "a winding is {nodes: [dot, other], ratio, r, c, leak}")
        own = cw.get(label, {})

        def value(k: str, default: Any, w=w, own=own, where=where) -> Any:
            if k in w:
                if k == "ratio":
                    return ctx.number(f"{where}.ratio", w[k])
                return ctx.physical(f"{where}.{k}", w[k])
            return float(own[k]) if k in own else default

        windings.append(
            parts.WindingSpec(
                str(label),
                str(w["nodes"][0]),
                str(w["nodes"][1]),
                value("ratio", 1.0),
                value("r", 0.0),
                value("c", 0.0),
                value("leak", None),
            )
        )
    if a.get("leakage_h", 0.0) is None and any(w.leak_h is None for w in windings):
        raise ctx.fail(name, "leakage: every winding's `leak`, or the total `leakage_h`")
    c = a["core"]
    if c is None:
        if comp is None:
            raise ctx.fail(name, "needs `core` (or a `component`)")
        cc = comp["core"]
        core = parts.CoreSpec(
            material=str(cc["material"]),
            area_m2=float(cc["area_m2"]),
            path_m=float(cc["path_m"]),
            gap_m=float(cc["gap_m"]),
        )
    else:
        if not isinstance(c, Mapping) or set(c) != {"material", "area_m2", "path_m", "gap_m"}:
            raise ctx.fail(name, "core: {material, area_m2, path_m, gap_m}")
        core = parts.CoreSpec(
            material=ctx.text(f"{name}.core.material", c["material"]),
            area_m2=ctx.physical(f"{name}.core.area_m2", c["area_m2"]),
            path_m=ctx.physical(f"{name}.core.path_m", c["path_m"]),
            gap_m=ctx.physical(f"{name}.core.gap_m", c["gap_m"]),
        )
    if a["turns"] is not None:
        turns = a["turns"]
    elif comp is not None:
        turns = float(comp["turns"])
    else:
        raise ctx.fail(name, "needs `turns` (or a `component`)")
    labels = [w.label for w in windings]
    couplings = []
    if a["leak_couplings"] is not None:
        given, own_k = a["leak_couplings"], True
    else:
        given, own_k = (comp or {}).get("leak_couplings") or [], False
    if not isinstance(given, list):
        raise ctx.fail(f"{name}.leak_couplings", "a list of {between: [a, b], k}")
    seen = set()
    for i, d in enumerate(given):
        where = f"{name}.leak_couplings[{i}]"
        if not isinstance(d, Mapping) or set(d) != {"between", "k"} or len(d["between"]) != 2:
            raise ctx.fail(where, "{between: [a, b], k}")
        x, y = (str(v) for v in d["between"])
        if x not in labels or y not in labels or x == y:
            raise ctx.fail(where, f"between two of the windings {labels}")
        if frozenset((x, y)) in seen:
            raise ctx.fail(where, f"{x}-{y} twice")
        seen.add(frozenset((x, y)))
        k = ctx.physical(f"{where}.k", d["k"]) if own_k else float(d["k"])
        if not -1.0 < k < 1.0:
            raise ctx.fail(where, f"k = {k}: a coupling is between -1 and 1")
        couplings.append((x, y, k))
    capacitors = [
        (str(d["between"][0]), str(d["between"][1]), float(d["c"]))
        for d in ((comp or {}).get("capacitors") or [])
    ]
    return TransformerSpec(windings, core, turns, a["leakage_h"], couplings, capacitors)


def _bridge(ctx: Context, name: str, conn: list[str], a: dict) -> list[Element]:
    c = 0.0
    if a["arm_c_f_per_area"] is not None:
        if a["area"] is None:
            raise ctx.fail(name, "arm_c_f_per_area needs `area`")
        c = a["arm_c_f_per_area"] * a["area"]
    return parts.bridge(name, *conn, a["model"], c)


def _vr_tube(ctx: Context, name: str, conn: list[str], a: dict) -> list[Element]:
    if not isinstance(a["model"], JunctionDiode):
        raise ctx.fail(name, "vr_tube: the model is a junction diode (the tube's slope)")
    return parts.vr_tube(name, *conn, a["model"], a["operating_v"], a["ref_current_a"])


def _speaker(ctx: Context, name: str, conn: list[str], a: dict) -> list[Element]:
    where = f"{name}.component"
    try:
        model = load_speaker(str(versions.require_pinned(ctx.text(where, a["component"]))))
    except (versions.VersionError, ValueError) as err:
        raise ctx.fail(where, str(err)) from err
    series = a["series"]
    if series < 1 or series != int(series):
        raise ctx.fail(f"{name}.series", f"{series}: a whole number of drivers, 1 or more")
    series = int(series)
    box = a["box_m3"]
    if box < 0:
        raise ctx.fail(f"{name}.box_m3", f"{box}: a closed box's volume, or 0 for none")
    field = conn[3] if len(conn) > 3 else None
    if (field is None) != (model.field is None):
        raise ctx.fail(name, "a field winding needs the fourth node (field), and only then")
    if field is not None:
        ctx.macro_models.append(parts.speaker_field_model(name, model))
    try:
        # `readout: 0`: only a load (its terminal voltage on `out`), whatever the build.
        if not ctx.speaker_readout or a["readout"] == 0:
            return parts.speaker_terminal(name, *conn[:3], model, series, field, box)
        cab = Cabinet(a["width_m"], a["height_m"], a["depth_m"], a["offset_x_m"], a["offset_y_m"])
        return parts.speaker(name, *conn[:3], model, cab, a["distance_m"], series, field, box)
    except ValueError as err:
        raise ctx.fail(name, str(err)) from err


def _capsule(ctx: Context, name: str, conn: list[str], a: dict) -> list[Element]:
    where = f"{name}.component"
    try:
        model = load_capsule(str(versions.require_pinned(ctx.text(where, a["component"]))))
    except (versions.VersionError, ValueError) as err:
        raise ctx.fail(where, str(err)) from err
    return parts.capsule(name, *conn, model, a["polarization_v"])


def _capsule_dual(ctx: Context, name: str, conn: list[str], a: dict) -> list[Element]:
    where = f"{name}.component"
    try:
        ref = str(versions.require_pinned(ctx.text(where, a["component"])))
        model = load_dual_capsule(ref)
    except (versions.VersionError, ValueError) as err:
        raise ctx.fail(where, str(err)) from err
    e0 = (a["polarization_front_v"], a["polarization_rear_v"])
    return parts.capsule_dual(name, *conn, model, *e0)


def _moving_coil(ctx: Context, name: str, conn: list[str], a: dict) -> list[Element]:
    where = f"{name}.component"
    try:
        model = load_moving_coil(str(versions.require_pinned(ctx.text(where, a["component"]))))
    except (versions.VersionError, ValueError) as err:
        raise ctx.fail(where, str(err)) from err
    return parts.moving_coil(name, *conn, model)


def _ribbon_motor(ctx: Context, name: str, conn: list[str], a: dict) -> list[Element]:
    where = f"{name}.component"
    try:
        model = load_ribbon_motor(str(versions.require_pinned(ctx.text(where, a["component"]))))
    except (versions.VersionError, ValueError) as err:
        raise ctx.fail(where, str(err)) from err
    stop = a["stop"]
    if stop is not None:
        if isinstance(stop, bool) or int(stop) != stop or stop < 0:
            raise ctx.fail(f"{name}.stop", f"{stop} is not a stop (0, 1, ...)")
        try:
            model = ribbon_mod.at_stop(model, int(stop))
        except ValueError as err:
            raise ctx.fail(f"{name}.stop", str(err)) from err
    return parts.moving_coil(name, *conn, model)


def _stereo_out(conn: list[str], a: dict) -> str | None:
    """A stereo medium's out_r: its fourth node, unless `stereo` is 0 (a STEREO switch off:
    the part then builds mono and leaves out_r alone)."""
    return conn[3] if len(conn) > 3 and a["stereo"] != 0 else None


def _plate(ctx: Context, name: str, conn: list[str], a: dict) -> list[Element]:
    where = f"{name}.component"
    try:
        model = load_plate(str(versions.require_pinned(ctx.text(where, a["component"]))))
    except (versions.VersionError, ValueError) as err:
        raise ctx.fail(where, str(err)) from err
    try:
        return parts.plate(name, *conn[:3], model, a["decay_500hz_s"], _stereo_out(conn, a))
    except ValueError as err:
        raise ctx.fail(name, str(err)) from err


def _spring_tank(ctx: Context, name: str, conn: list[str], a: dict) -> list[Element]:
    where = f"{name}.component"
    try:
        ref = str(versions.require_pinned(ctx.text(where, a["component"])))
        model = load_spring_tank(ref)
    except (versions.VersionError, ValueError) as err:
        raise ctx.fail(where, str(err)) from err
    try:
        return parts.spring_tank(name, *conn[:3], model, _stereo_out(conn, a))
    except ValueError as err:
        raise ctx.fail(name, str(err)) from err


def _harp(ctx: Context, name: str, conn: list[str], a: dict) -> list[Element]:
    from varimu.rhodes import compile as harp_compile

    where = f"{name}.component"
    try:
        data = harp_compile.load_data(str(versions.require_pinned(ctx.text(where, a["component"]))))
    except (versions.VersionError, ValueError) as err:
        raise ctx.fail(where, str(err)) from err
    required = parts.HARP_IMPERFECTION[:2]
    given = [k for k in parts.HARP_IMPERFECTION if a[k] is not None]
    if given and any(a[k] is None for k in required):
        missing = next(k for k in required if a[k] is None)
        raise ctx.fail(f"{name}.{missing}", "an imperfection needs imp_seed and imp_amount")
    imp = None
    if given:
        imp = {k: (1.0 if a[k] is None else a[k]) for k in parts.HARP_IMPERFECTION}
    sym = None
    if a["sym_on"] is not None and a["sym_on"] > 0.5:
        sym = 1.0 if a["sym_amount"] is None else a["sym_amount"]
    return parts.harp(name, *conn, data, a["rate_hz"], a["contact_rate_hz"], imp, sym)


def _wurli_reeds(ctx: Context, name: str, conn: list[str], a: dict) -> list[Element]:
    from varimu.wurlitzer import compile as wurli_compile

    where = f"{name}.component"
    try:
        ref = str(versions.require_pinned(ctx.text(where, a["component"])))
        data = wurli_compile.load_data(ref)
    except (versions.VersionError, ValueError) as err:
        raise ctx.fail(where, str(err)) from err
    return parts.wurli_reeds(name, *conn, data, a["rate_hz"], a["contact_rate_hz"])


def _barkhausen(ctx: Context, name: str, conn: list[str], a: dict) -> list[Element]:
    core = core_model(
        f"CORE_{name.upper()}", ctx.text(f"{name}.material", a["material"]), a["path_m"]
    )
    seed = a["seed"]
    if seed != int(seed) or not 0 <= seed < 2**53:
        raise ctx.fail(f"{name}.seed", f"{seed} must be a whole number in [0, 2^53)")
    if a["stress"] < 0:
        raise ctx.fail(f"{name}.stress", f"{a['stress']} must be >= 0 (0 is off)")
    return parts.barkhausen(name, conn[0], core, a["stress"], int(seed))


def _clav_strings(ctx: Context, name: str, conn: list[str], a: dict) -> list[Element]:
    from varimu.clavinet import compile as clav_compile

    where = f"{name}.component"
    try:
        ref = str(versions.require_pinned(ctx.text(where, a["component"])))
        data, sha = clav_compile.ir_data(ref)
    except (versions.VersionError, ValueError) as err:
        raise ctx.fail(where, str(err)) from err
    given = [k for k in parts.CLAV_WEAR if a[k] is not None]
    if given and len(given) < len(parts.CLAV_WEAR):
        missing = sorted(set(parts.CLAV_WEAR) - set(given))
        raise ctx.fail(f"{name}.{missing[0]}", "the wear's values go all or none")
    wear = {k: a[k] for k in parts.CLAV_WEAR} if given else None
    return parts.clav_strings(name, *conn, data, sha, a["rate_hz"], a["contact_rate_hz"], wear)


def _nickel_keys(ctx: Context, name: str, conn: list[str], a: dict) -> list[Element]:
    from varimu.nickel import compile as nickel_compile

    where = f"{name}.component"
    try:
        ref = str(versions.require_pinned(ctx.text(where, a["component"])))
        data, sha = nickel_compile.ir_data(ref)
    except (versions.VersionError, ValueError) as err:
        raise ctx.fail(where, str(err)) from err
    for what in ("sustain", "polarize"):
        if not 0.0 <= a[what] <= 1.0:
            raise ctx.fail(f"{name}.{what}", f"{a[what]} (0-1)")
    if not 1 <= a["max_keys"] <= 128:
        raise ctx.fail(f"{name}.max_keys", f"{a['max_keys']} (1-128)")
    return parts.nickel_keys(
        name,
        *conn,
        data,
        sha,
        a["rate_hz"],
        a["step_hz"],
        float(a["sustain"]),
        float(a["polarize"]),
        a["max_keys"],
    )


INVENTED_KEYS_PANEL = ("k0", "k1", "k2", "k3")


def _invented_keys(ctx: Context, name: str, conn: list[str], a: dict) -> list[Element]:
    from varimu.invented.keys import compile as keys_compile

    where = f"{name}.component"
    try:
        ref = str(versions.require_pinned(ctx.text(where, a["component"])))
        instrument, data, sha = keys_compile.ir_data(ref)
    except (versions.VersionError, ValueError) as err:
        raise ctx.fail(where, str(err)) from err
    for what in INVENTED_KEYS_PANEL:
        if not 0.0 <= a[what] <= 1.0:
            raise ctx.fail(f"{name}.{what}", f"{a[what]} (0-1)")
    if not 1 <= a["max_keys"] <= 128:
        raise ctx.fail(f"{name}.max_keys", f"{a['max_keys']} (1-128)")
    k0, k1, k2, k3 = (float(a[k]) for k in INVENTED_KEYS_PANEL)
    return parts.invented_keys(
        name, *conn, instrument, data, sha, a["rate_hz"], a["max_keys"], (k0, k1, k2, k3)
    )


def _reed_keys(ctx: Context, name: str, conn: list[str], a: dict) -> list[Element]:
    from varimu.victorian import compile as reeds_compile

    where = f"{name}.component"
    try:
        ref = str(versions.require_pinned(ctx.text(where, a["component"])))
        data, sha = reeds_compile.ir_data(ref)
    except (versions.VersionError, ValueError) as err:
        raise ctx.fail(where, str(err)) from err
    return parts.reed_keys(name, *conn, data, sha, a["step_hz"], a["v_per_a"])


def _nova_keys(ctx: Context, name: str, conn: Any, a: dict) -> list[Element]:
    from varimu.novachord import compile as nova_compile

    where = f"{name}.component"
    try:
        ref = str(versions.require_pinned(ctx.text(where, a["component"])))
        data, sha = nova_compile.ir_data(ref)
    except (versions.VersionError, ValueError) as err:
        raise ctx.fail(where, str(err)) from err
    lo, hi = a["first_key"], a["last_key"]
    if not 1 <= lo <= hi <= 72 or (lo - 1) % 4 or hi % 4:
        raise ctx.fail(f"{name}.first_key", f"keys {lo}-{hi}: whole plate leads of four in 1-72")
    n = parts.NOVA_KEYS_SENSES + 2 * ((hi - lo + 1) // 4)
    if not isinstance(conn, list) or len(conn) != n:
        raise ctx.fail(name, f"nova_keys takes {n} nodes for keys {lo}-{hi}, got {conn!r}")
    sw = [float(a[k]) for k in ("mellow", "normal_vibrato", "small_vibrato")]
    given = [k for k in parts.NOVA_WEAR if a[k] is not None]
    if given and len(given) < len(parts.NOVA_WEAR):
        missing = sorted(set(parts.NOVA_WEAR) - set(given))
        raise ctx.fail(f"{name}.{missing[0]}", "the wear's values go all or none")
    wear = {k: a[k] for k in parts.NOVA_WEAR} if given else None
    return parts.nova_keys(name, [str(c) for c in conn], data, sha, lo, hi, *sw, a["v_per_a"], wear)


def _tape(ctx: Context, name: str, conn: list[str], a: dict) -> list[Element]:
    where = f"{name}.component"
    try:
        model = load_tape(str(versions.require_pinned(ctx.text(where, a["component"]))))
    except (versions.VersionError, ValueError) as err:
        raise ctx.fail(where, str(err)) from err
    m = a["bias_substeps"]
    for k in parts.TAPE_OWN_BIAS:
        if m is None and a[k] is None:
            raise ctx.fail(f"{name}.{k}", "required (or bias_substeps: the literal bias)")
        if m is not None and a[k] is not None:
            raise ctx.fail(f"{name}.{k}", "not read with bias_substeps (the literal bias)")
    given = [k for k in parts.TAPE_TRANSPORT if a[k] is not None]
    if given and len(given) < len(parts.TAPE_TRANSPORT):
        missing = sorted(set(parts.TAPE_TRANSPORT) - set(given))
        raise ctx.fail(f"{name}.{missing[0]}", "the transport's values go all or none")
    tr = {k: a[k] for k in parts.TAPE_TRANSPORT} if given else None
    supply = None
    if a["supply"] is not None:
        if tr is None:
            raise ctx.fail(f"{name}.supply", "varispeed needs the transport's values")
        if a["supply_nominal_hz"] is None:
            raise ctx.fail(f"{name}.supply_nominal_hz", "required with a supply")
        supply = (ctx.text(f"{name}.supply", a["supply"]), a["supply_nominal_hz"])
    elif a["supply_nominal_hz"] is not None:
        raise ctx.fail(f"{name}.supply_nominal_hz", "only with a supply node")
    els = parts.tape(name, *conn[:3], model, {k: a[k] for k in parts.TAPE_VALUES}, m, tr, supply)
    # The cells' length: absent, 7.62 per nominal bias wavelength (parts.tape). Given, it
    # replaces that (docs/TAPE_PLAN.md "Gaps"): with the literal bias the cells point-sample
    # the recorded pattern of the field's peaks, ~2 um apart, and alias it to
    # |8 f_b - v / ds| for the oscillator's actual f_b; 0.25 um puts it out of the band.
    if a["cell_m"] is not None:
        if not a["cell_m"] > 0:
            raise ctx.fail(f"{name}.cell_m", "a length > 0")
        els = [
            dataclasses.replace(e, medium=dataclasses.replace(e.medium, ds_m=float(a["cell_m"])))
            if isinstance(e, Tape)
            else e
            for e in els
        ]
    # Sel-Sync: the record head as a playback head, its EMF behind its coil to the 4th node.
    if len(conn) == 4:
        if a["sync_l_h"] is None:
            raise ctx.fail(f"{name}.sync_l_h", "required with a sync node (Sel-Sync)")
        if ctx.events and a["reduction"] is not None:
            raise ctx.fail(
                f"{name}.reduction", "Sel-Sync is the full medium's (not a reduced one's)"
            )
        sy, y, coil = parts.tape_sync(
            name, conn[3], a["rec_h_per_a"], a["sync_l_h"], a["rec_r_ohm"]
        )
        els = [
            dataclasses.replace(e, medium=dataclasses.replace(e.medium, sync=sy), sync_out=y)
            if isinstance(e, Tape)
            else e
            for e in els
        ] + coil
    elif a["sync_l_h"] is not None:
        raise ctx.fail(f"{name}.sync_l_h", "only with a sync node (the part's 4th)")
    # The track's crosstalk on a tape of several: all or none.
    keys = ("crosstalk_group", "crosstalk_track", *parts.TAPE_CROSSTALK)
    if any(a[k] is not None for k in keys):
        missing = [k for k in keys if a[k] is None]
        if missing:
            raise ctx.fail(f"{name}.{missing[0]}", "the crosstalk's values go all or none")
        x = TapeCrosstalk(
            ctx.text(f"{name}.crosstalk_group", a["crosstalk_group"]),
            a["crosstalk_track"],
            *(a[k] for k in parts.TAPE_CROSSTALK),
        )
        if ctx.events and a["reduction"] is not None:
            raise ctx.fail(
                f"{name}.reduction", "crosstalk is the full medium's (not a reduced one's)"
            )
        els = [
            dataclasses.replace(e, medium=dataclasses.replace(e.medium, crosstalk=x))
            if isinstance(e, Tape)
            else e
            for e in els
        ]
    if a["reduction_bias"] is not None and a["reduction"] is None:
        raise ctx.fail(f"{name}.reduction_bias", "only with a reduction")
    if not (ctx.events and a["reduction"] is not None):
        return els
    where = f"{name}.reduction"
    component = ctx.text(f"{name}.component", a["component"])
    bias_control = None
    if a["reduction_bias"] is not None:
        bias_control = a["reduction_bias"]  # a control's name, not its setting
        if not isinstance(bias_control, str) or bias_control not in ctx.spec.controls:
            raise ctx.fail(f"{name}.reduction_bias", f"{bias_control!r} is not a control")
    red = _tape_reduction(ctx, where, ctx.text(where, a["reduction"]), component, els, bias_control)
    if m is not None:
        ctx.tape_islands.add(m)
    return [dataclasses.replace(e, medium=red) if isinstance(e, Tape) else e for e in els]


TAPE_REDUCTIONS_DIR = Path(__file__).resolve().parents[2] / "config" / "tape_reductions"


def _interp(x: float, xp, fp) -> float:
    """numpy's `interp` (xp rising, fp held beyond its ends), in the order of operations
    varimu-circuit's port uses."""
    if x <= xp[0]:
        return float(fp[0])
    if x >= xp[-1]:
        return float(fp[-1])
    j = next(i for i in range(len(xp) - 1) if xp[i + 1] > x)
    slope = (fp[j + 1] - fp[j]) / (xp[j + 1] - xp[j])
    return float(slope * (x - xp[j]) + fp[j])


def _tape_reduction(
    ctx: Context, where: str, name: str, component, els, bias_control: str | None = None
) -> TapeMedium:
    """The tape part's medium reduced by config/tape_reductions/<name>.json (written by
    scripts/tape_reduction.py for this medium; refused for any other), at its own bias or,
    with bias_control, at that control's setting through the file's measured bias map."""
    import json

    path = TAPE_REDUCTIONS_DIR / f"{name}.json"
    if not path.exists():
        raise ctx.fail(where, f"no {path.name} (scripts/tape_reduction.py writes it)")
    d = json.loads(path.read_text(encoding="utf-8"))
    full = next(e for e in els if isinstance(e, Tape)).medium
    if d["tape"] != str(component):
        raise ctx.fail(where, f"{path.name} is for {d['tape']}, not {component}")
    # Not the cells' length: the reduced tape plays on its own (ds_m below), and the literal
    # medium's (a tape part's cell_m: numerics against the literal bias's alias) refines the
    # reference the tables were taken from, not the tape (docs/TAPE_PLAN.md "Gaps" 8).
    stale = [k for k, v in d["medium"].items() if k != "ds_m" and getattr(full, k) != v]
    if stale:
        raise ctx.fail(
            where, f"{path.name} was made for another medium ({stale[0]}): rerun its script"
        )
    rows = lambda v: tuple(tuple(x) for x in v)  # noqa: E731
    bias = d["bias_a_m"]
    if bias_control is not None:
        bm = d.get("bias_map")
        if bm is None or bm["control"] != bias_control:
            raise ctx.fail(where, f"{path.name} has no bias map for {bias_control}")
        bias = _interp(float(ctx.ref(where, bias_control)), bm["x"], bm["bias_a_m"])
    return dataclasses.replace(
        full,
        ds_m=d["ds_m"],
        hg_bias_a_m=bias,
        bias_substeps=None,
        reduced=TapeReduction(
            h_a_m=tuple(d["h_a_m"]),
            tau0_s=d["tau0_s"],
            dt_s=d["dt_s"],
            points=tuple(
                TapeReductionPoint(
                    bias_a_m=q["bias_a_m"],
                    mx=rows(q["mx"]),
                    slope=tuple(q["slope"]),
                    ax=rows(q["ax"]),
                    ky=rows(q["ky"]),
                    demag_d=tuple(q["demag_d"]),
                )
                for q in d["points"]
            ),
            demag_k=tuple(d["demag_k"]),
        ),
    )


def _r(ctx, name, c, a):
    r = a["r"] if a["parallel"] == 1 else a["r"] / a["parallel"]
    return [parts.resistor(name, *c, r)]


_P, _N = Param("physical"), Param("number")
for _name, _macro in {
    "R": Macro(_r, 2, {"r": _P, "parallel": Param("count", 1)}, toleranced=True),
    "C": Macro(
        lambda ctx, n, c, a: [Capacitor(n, *c, a["c"], a["v0"])],
        2,
        {"c": _P, "v0": Param("physical", None)},
        toleranced=True,
    ),
    "L": Macro(lambda ctx, n, c, a: [Inductor(n, *c, a["l"])], 2, {"l": _P}),
    "K": Macro(lambda ctx, n, c, a: [Coupling(n, *c, a["k"])], 2, {"k": _P}),
    # A voltage-controlled current source (SPICE G), nodes (pos, neg, ctrl_pos, ctrl_neg):
    # gm (v(ctrl_pos) - v(ctrl_neg)) from pos through the source to neg (a transducer's
    # coupling, a mechanical analogue's force)
    "G": Macro(lambda ctx, n, c, a: [Vccs(n, *c, a["gm"])], 4, {"gm": _P}),
    "V": Macro(lambda ctx, n, c, a: [VoltageSource(n, *c, a["v"])], 2, {"v": _P}),
    "sine": Macro(
        lambda ctx, n, c, a: [
            SineSource(n, *c, a["offset_v"], a["amplitude_v"], a["freq_hz"], a["phase_deg"])
        ],
        2,
        {
            "amplitude_v": _P,
            "freq_hz": _P,
            "offset_v": Param("number", 0.0),
            "phase_deg": Param("number", 0.0),
        },
    ),
    "mains": Macro(_mains, 2, {"v_rms": _P, "phase_deg": Param("number", 0.0)}),
    "device": Macro(_nodes_device, None, {"model": Param("device")}),
    "bjt": Macro(_bjt, 3, {"model": Param("device")}),
    "noise_source": Macro(
        lambda ctx, n, c, a: [NoiseCurrent(n, c[0], c[1], a["psd_a2_hz"])],
        2,
        {"psd_a2_hz": _P},
    ),
    "jfet": Macro(_jfet, 3, {"model": Param("device")}),
    "pot": Macro(
        lambda ctx, n, c, a: parts.pot(n, *c, a["r"], a["at"], a["taper_mid"], bool(a["reverse"])),
        3,
        {
            "r": _P,
            "at": _N,
            "taper_mid": Param("physical", None),
            "reverse": Param("number", 0.0),
        },
        toleranced=True,
    ),
    "rheostat": Macro(
        lambda ctx, n, c, a: [
            parts.rheostat(n, *c, a["r"], a["at"], a["taper_mid"], bool(a["reverse"]))
        ],
        2,
        {
            "r": _P,
            "at": _N,
            "taper_mid": Param("physical", None),
            "reverse": Param("number", 0.0),
        },
        toleranced=True,
    ),
    "tapped_pot": Macro(
        lambda ctx, n, c, a: parts.tapped_pot(n, *c, a["r"], a["at"], a["tap"]),
        4,
        {"r": _P, "at": _N, "tap": _N},
        toleranced=True,
    ),
    "t_pad": Macro(
        lambda ctx, n, c, a: parts.t_pad(n, *c, a["z"], a["atten_db"]),
        3,
        {"z": _P, "atten_db": _N},
        toleranced=True,
    ),
    "switch": Macro(_switch, None, {"parts": Param("raw")}),
    "transformer": Macro(
        _transformer,
        None,
        {
            "core": Param("raw", None),
            "turns": Param("physical", None),
            "leakage_h": Param("physical", None),
            "leak_couplings": Param("raw", None),
            "interwinding": Param("raw", None),
            "component": Param("raw", None),
            "shields": Param("raw", None),
        },
    ),
    "bridge": Macro(
        _bridge,
        4,
        {
            "model": Param("device"),
            "arm_c_f_per_area": Param("physical", None),
            "area": Param("physical", None),
        },
    ),
    "vr_tube": Macro(
        _vr_tube,
        3,
        {"model": Param("device"), "operating_v": _P, "ref_current_a": _P},
    ),
    "plate": Macro(
        _plate,
        3,
        {"component": Param("raw"), "decay_500hz_s": _P, "stereo": Param("number", 1.0)},
        optional_nodes=1,
    ),
    "spring_tank": Macro(
        _spring_tank,
        3,
        {"component": Param("raw"), "stereo": Param("number", 1.0)},
        optional_nodes=1,
    ),
    "harp": Macro(
        _harp,
        1,
        {
            "component": Param("raw"),
            "rate_hz": _P,
            "contact_rate_hz": _P,
            **{k: Param("physical", None) for k in parts.HARP_IMPERFECTION},
            "sym_on": Param("physical", None),
            "sym_amount": Param("physical", None),
        },
    ),
    "wurli_reeds": Macro(
        _wurli_reeds, 1, {"component": Param("raw"), "rate_hz": _P, "contact_rate_hz": _P}
    ),
    "barkhausen": Macro(
        _barkhausen, 1, {"material": Param("raw"), "path_m": _P, "stress": _P, "seed": _N}
    ),
    "nova_keys": Macro(
        _nova_keys,
        None,
        {
            "component": Param("raw"),
            "first_key": Param("count"),
            "last_key": Param("count"),
            "mellow": Param("number"),
            "normal_vibrato": Param("number"),
            "small_vibrato": Param("number"),
            "v_per_a": _P,
            **{k: Param("physical", None) for k in parts.NOVA_WEAR},
        },
    ),
    "reed_keys": Macro(
        _reed_keys,
        4,
        {"component": Param("raw"), "step_hz": _P, "v_per_a": _P},
    ),
    "nickel_keys": Macro(
        _nickel_keys,
        1,
        {
            "component": Param("raw"),
            "rate_hz": _P,
            "step_hz": _P,
            "sustain": Param("number"),
            "polarize": Param("number"),
            "max_keys": Param("count"),
        },
    ),
    "invented_keys": Macro(
        _invented_keys,
        1,
        {
            "component": Param("raw"),
            "rate_hz": _P,
            "max_keys": Param("count"),
            **{k: Param("number", 0.0) for k in INVENTED_KEYS_PANEL},
        },
    ),
    "clav_strings": Macro(
        _clav_strings,
        3,
        {
            "component": Param("raw"),
            "rate_hz": _P,
            "contact_rate_hz": _P,
            **{k: Param("physical", None) for k in parts.CLAV_WEAR},
        },
    ),
    "tape": Macro(
        _tape,
        3,
        {
            "component": Param("raw"),
            **{
                k: Param("physical", None) if k in parts.TAPE_OWN_BIAS else _P
                for k in parts.TAPE_VALUES
            },
            "bias_substeps": Param("count", None),
            **{k: Param("physical", None) for k in parts.TAPE_TRANSPORT},
            "reduction": Param("raw", None),
            "reduction_bias": Param("raw", None),
            "supply": Param("raw", None),
            "supply_nominal_hz": Param("physical", None),
            "crosstalk_group": Param("raw", None),
            "crosstalk_track": Param("count", None),
            **{k: Param("physical", None) for k in parts.TAPE_CROSSTALK},
            "sync_l_h": Param("physical", None),
            "cell_m": Param("physical", None),
        },
        optional_nodes=1,
    ),
    "opamp": Macro(
        _opamp,
        3,
        {
            "a0": _P,
            "gbw_hz": _P,
            "r_out_ohm": _P,
            "r_in_ohm": _P,
            "clamp": Param("device", None),
            "swing_v": Param("physical", None),
            "slew_v_per_s": Param("physical", None),
            "open_collector": Param("device", None),
            # Noise (CHAINS_PLAN.md NH2): read only under the circuit's noise.
            "en_v_rthz": Param("physical", None),
            "in_a_rthz": Param("physical", None),
            "en_corner_hz": Param("physical", None),
            "in_corner_hz": Param("physical", None),
        },
        optional_nodes=1,
    ),
    "capsule": Macro(_capsule, 3, {"component": Param("raw"), "polarization_v": _P}),
    "moving_coil": Macro(_moving_coil, 4, {"component": Param("raw")}),
    "ribbon_motor": Macro(
        _ribbon_motor, 4, {"component": Param("raw"), "stop": Param("number", None)}
    ),
    "capsule_dual": Macro(
        _capsule_dual,
        5,
        {
            "component": Param("raw"),
            "polarization_front_v": _P,
            "polarization_rear_v": Param("physical", 0.0),
        },
    ),
    "speaker": Macro(
        _speaker,
        3,
        {
            "component": Param("raw"),
            "distance_m": _P,
            "width_m": _P,
            "height_m": _P,
            "depth_m": _P,
            "offset_x_m": Param("physical", 0.0),
            "offset_y_m": Param("physical", 0.0),
            "readout": Param("number", 1.0),
            "series": Param("number", 1.0),
            "box_m3": Param("physical", 0.0),
        },
        optional_nodes=1,
    ),
}.items():
    register(_name, _macro)


# --- Devices -----------------------------------------------------------------------------------

_DEVICE_KEYS = {
    "device", "name", "instance", "tolerance", "parallel", "emission", "mu", "grid_contact_v",
    "area", "temp_c", "events", "source", "notes", "tol_scale", "lux", "emit", "gap_mm",
}  # fmt: skip

# A `devices` entry's `emit: used` (CHAINS_PLAN.md NH3): its model is in the IR only when an
# element of the build uses it (a switch's other position may: a tube mic's real supply behind
# its SUPPLY switch), so a build without it is the circuit without the entry. Absent: the model
# is in the IR whether used or not, as every circuit before it.
EMIT_VALUES = ("used",)


def make_models(ctx: Context) -> dict[str, str]:
    """Every `devices` entry's model into ctx.models; returns model name -> device type
    (the device file's name, which picks a triode's SPICE table grid)."""
    types = {}
    for key, e in ctx.spec.devices.items():
        where = f"devices.{key}"
        if e.get("emit") is not None and e["emit"] not in EMIT_VALUES:
            raise ctx.fail(where, f"emit: {e['emit']!r} (one of {EMIT_VALUES})")
        unknown = set(e) - _DEVICE_KEYS
        if unknown:
            raise ctx.fail(where, f"unknown keys {sorted(unknown)}")
        try:  # a circuit names the component version it uses (versions.require_pinned)
            base = load_device(str(versions.require_pinned(ctx.text(where, e["device"]))))
        except versions.VersionError as err:
            raise ctx.fail(where, str(err)) from err
        if "events" in e and not isinstance(base, Thyratron):
            raise ctx.fail(where, "events: a thyratron's tables")
        if e.get("instance", True) is False:
            if set(e) - {"device", "instance", "events", "source", "notes", "emit"}:
                raise ctx.fail(where, "instance: false takes the device file's model as is")
            if isinstance(base, Photocell):
                raise ctx.fail(where, "a photocell is an instance (its lux)")
            model = base
        else:
            emission = ctx.number(f"{where}.emission", e.get("emission", 1.0))
            mu = ctx.number(f"{where}.mu", e.get("mu", 1.0))
            tol = e.get("tolerance")
            if tol is not None:
                if tol != "tube" or ctx.tolerance is None:
                    raise ctx.fail(where, f"tolerance: {tol!r} (tube, with a tolerance block)")
                ef, mf = ctx.tolerance.tube_deviation(key)
                emission = emission * ef
                if isinstance(base, Triode | Pentode):  # a rectifier's draw is emission only
                    mu = mu * mf
            contact = e.get("grid_contact_v")
            try:
                model = parts.device_instance(
                    base,
                    e.get("name") or f"{base.name}_{key}",
                    n_parallel=ctx.count(f"{where}.parallel", e.get("parallel", 1)),
                    emission_scale=emission,
                    mu_spread=mu,
                    grid_contact_v=None if contact is None else ctx.physical(where, contact),
                    area=ctx.physical(f"{where}.area", e["area"]) if "area" in e else 1.0,
                    temp_c=ctx.physical(f"{where}.temp_c", e["temp_c"]) if "temp_c" in e else None,
                )
            except (TypeError, ValueError) as err:
                raise ctx.fail(where, str(err)) from err
            if "tol_scale" in e:
                # Numerics: Newton's tolerance at these ports, as a factor (Device::tol_scale).
                if not isinstance(model, Bjt | JunctionDiode):
                    raise ctx.fail(f"{where}.tol_scale", "for BJTs and junction diodes")
                k = ctx.number(f"{where}.tol_scale", e["tol_scale"])
                if not 0.0 < k <= 1.0:
                    raise ctx.fail(f"{where}.tol_scale", f"{k}: a factor in (0, 1]")
                model = dataclasses.replace(model, tol_scale=float(k))
            # A photocell's illuminance from its lamp at 2856 K (varimu.devices.photocell):
            # the cell's place in the lamp's box, so per instance and required.
            if isinstance(model, Photocell):
                if "lux" not in e:
                    raise ctx.fail(f"{where}.lux", "a photocell needs its lux at 2856 K")
                lux = ctx.physical(f"{where}.lux", e["lux"])
                if not lux >= 0.0:
                    raise ctx.fail(f"{where}.lux", f"{lux}: an illuminance, >= 0")
                model = dataclasses.replace(model, lux=float(lux))
            elif "lux" in e:
                raise ctx.fail(f"{where}.lux", "for photocells")
            # An arc's gap (varimu.devices.arc): the carbons' feed, so per instance (the
            # component's default 2 mm when absent).
            if "gap_mm" in e:
                if not isinstance(model, Arc):
                    raise ctx.fail(f"{where}.gap_mm", "for arcs")
                gap = ctx.physical(f"{where}.gap_mm", e["gap_mm"])
                if not gap > 0.0:
                    raise ctx.fail(f"{where}.gap_mm", f"{gap}: a gap, > 0")
                model = dataclasses.replace(model, gap_mm=float(gap))
        ctx.models[key] = model
        ctx.parallel[model.name] = (
            1 if e.get("instance", True) is False else ctx.count(where, e.get("parallel", 1))
        )
        types[model.name] = base.name
        ctx.types[model.name] = base.name
    return types


# --- The circuit --------------------------------------------------------------------------------


@dataclass(frozen=True)
class Circuit:
    text: str | None  # SPICE; None when the cores are Jiles-Atherton (circuitsim only)
    input_node: str
    save: tuple[str, ...]
    params: dict[str, Any]
    files: dict[str, Path]  # extra files the netlist reads (job-dir name -> source), e.g. tables
    ir: CircuitIR  # what `text` was emitted from; the Rust engine's input
    cores: str = "ja"  # "ja" (then text is None: no SPICE core) or "linear"
    # The file's (input, output) volts peak at full scale; None: sim_settings' (spec.py).
    full_scale: tuple[float, float] | None = None


def tolerance(spec: CircuitSpec, q: Mapping[str, Any]) -> parts.Tolerance | None:
    """The unit's draws from the file's tolerance block (None: the file has none)."""
    t = spec.parts
    if not t:
        return None
    ctx = Context(spec, dict(q), "ja", None)
    bands = {}
    for cls, b in (t.get("bands") or {}).items():
        where = f"tolerance.bands.{cls}"
        if isinstance(b, list):
            bands[cls] = (ctx.number(where, b[0]), ctx.number(where, b[1]))
        else:
            v = ctx.number(where, b)
            bands[cls] = (v, v)
    tube = t.get("tube") or {}
    return parts.Tolerance(
        seed=int(ctx.ref("tolerance.seed", t["seed"])),
        spread=float(ctx.ref("tolerance.spread", t["spread"])),
        bands=bands,
        classes=spec.part_classes(),
        combined=t.get("combined") or {},
        tube_pct=(
            ctx.ref("tolerance.tube", tube["emission_pct"]) if tube else 0.0,
            ctx.ref("tolerance.tube", tube["mu_pct"]) if tube else 0.0,
        ),
    )


def context(
    spec: CircuitSpec,
    p: Mapping[str, Any],
    cores: str = "ja",
    noise: bool | int | None = None,
    heaters: bool | str | None = None,
    events: bool = False,
    speaker_readout: bool = True,
    hum: bool | float | None = None,
) -> Context:
    """A build's context for resolved parameters `p` (see spec.resolve); `noise`,
    `heaters`, `events`, `speaker_readout` and `hum` as build_ir's."""
    if cores not in CORE_MODES:
        raise ValueError(f"unknown core model {cores!r} ({' | '.join(CORE_MODES)})")
    q = dict(p)
    if events:
        # A control's `events` value is its setting in an events build (the 351's oscillator
        # out of its socket while its tape plays a reduction).
        q.update(
            {
                k: e["events"]
                for k, e in spec.controls.items()
                if isinstance(e, Mapping) and "events" in e
            }
        )
    q.update(spec.derive(q))
    ctx = Context(spec, q, cores, tolerance(spec, q))
    ctx.noise = _noise(ctx, noise)
    ctx.hum = _hum(ctx, hum)
    ctx.heaters = _heaters(spec, heaters)
    ctx.events = bool(events)
    ctx.speaker_readout = bool(speaker_readout)
    return ctx


def _heaters(spec: CircuitSpec, heaters: bool | str | None) -> str | None:
    """The build's heated cathodes: None, the file's `heaters` block; False, off; True, on
    (the block's start, else warm); "warm" / "cold", on with that start."""
    block = spec.heaters
    if heaters is None:
        return None if block is None else block.get("start", "warm")
    if heaters is False:
        return None
    if heaters is True:
        return (block or {}).get("start", "warm")
    if heaters in ("warm", "cold"):
        return heaters
    raise ValueError(f"heaters: {heaters!r} (None, a bool, warm or cold)")


def _heater_spec(ctx: Context) -> HeaterSpec:
    """The IR's heaters block: the oxide constants and the heater's ratio (the mains setting
    over the rated mains, times the block's `tap` parameter if it has one)."""
    ox, _ = cathode_mod.load_cathodes()
    ratio = 1.0
    m = ctx.spec.mains
    if m:
        rated = ctx.physical("mains.rated_v_rms", m["rated_v_rms"])
        ratio = float(ctx.ref("mains", m["v_rms"])) / float(rated)
    tap = (ctx.spec.heaters or {}).get("tap")
    if tap is not None:
        ratio = ratio * float(ctx.ref("heaters.tap", tap))
    return HeaterSpec(
        ox.t0_k, ox.t_amb_k, ox.alpha, ox.tau_s, ox.phi_ev, ox.n, ox.reserve, ratio, ctx.heaters
    )


def _noise(ctx: Context, noise: bool | int | None) -> Noise | None:
    """The build's noise: None, the file's block; False, off; True, on (the block's seed,
    else 0); an integer, on with that seed (the block's values or the defaults)."""
    block = ctx.spec.noise
    if noise is None:
        noise = block is not None
    if noise is False:
        return None
    block = block or {}
    if noise is True:
        seed = int(block.get("seed", 0))
    elif isinstance(noise, int) and 0 <= noise < 2**64:
        seed = noise
    else:
        raise ValueError(f"noise: {noise!r} (None, a bool, or a seed)")
    t, kf = noise_mod.RESISTOR_T_K, noise_mod.FLICKER_V2
    if "temperature_k" in block:
        t = ctx.physical("noise.temperature_k", block["temperature_k"])
    if "flicker_v2" in block:
        kf = ctx.physical("noise.flicker_v2", block["flicker_v2"])
    mains = noise_mod.MAINS_RMS
    if "mains_rms" in block:
        mains = ctx.physical("noise.mains_rms", block["mains_rms"])
    return Noise(seed, float(t), float(kf), float(mains))


@dataclass(frozen=True)
class Hum:
    """A build's hum: the field (T rms at the fundamental), its frequency, and the pickups:
    (part, the element it acts on, area_m2 per turn or None, turn_area_m2 or None)."""

    field_t: float
    hz: float
    pickups: tuple[tuple[str, str, float | None, float | None], ...]
    # AC heaters (NH4): (device element, v_rms, imbalance, c_hk_f, r_hk_ohm)
    heaters: tuple[tuple[str, float, float, float, float], ...] = ()


def _hum(ctx: Context, hum: bool | float | None) -> Hum | None:
    """The build's hum: None or False, off (whatever the file says); True, on at the block's
    `field_t`; a number, on at that field (T rms). A circuit without a `hum` block has none."""
    if hum is None or hum is False:
        return None
    if not (hum is True or (isinstance(hum, int | float) and hum >= 0)):
        raise ValueError(f"hum: {hum!r} (None, a bool, or a field in T rms)")
    block = ctx.spec.hum
    if block is None:
        return None
    w = "hum"
    field_t = float(ctx.physical(f"{w}.field_t", block["field_t"])) if hum is True else float(hum)
    if "hz" in block:
        hz = float(ctx.physical(f"{w}.hz", block["hz"]))
    elif ctx.spec.mains:
        hz = float(ctx.ref(w, ctx.spec.mains["hz"]))
    else:
        raise ctx.fail(w, "needs `hz` (the circuit has no `mains` block)")
    pickups = []
    for name, pk in block["pickups"].items():
        where = f"hum.pickups.{name}"
        if "area_m2" in pk:
            pickups.append((str(name), str(name), float(ctx.physical(where, pk["area_m2"])), None))
        else:
            ta = float(ctx.physical(where, pk["turn_area_m2"]))
            pickups.append((str(name), f"L{str(name).upper()}_le", None, ta))  # its coil
    heaters = []
    for name, ht in (block.get("heaters") or {}).items():
        where = f"hum.heaters.{name}"
        vals = [float(ctx.physical(f"{where}.{k}", ht[k])) for k in hum_mod.HEATER_KEYS]
        heaters.append((str(name), *vals))
    return Hum(field_t, hz, tuple(pickups), tuple(heaters))


def _apply_hum(ctx: Context, sections: list[Section]) -> list[Section]:
    """The hum's EMFs: after each pickup's winding (or element) a chain of sine sources, one per
    harmonic, its `a` end moved onto the chain's last node (varimu.devices.hum)."""
    h = ctx.hum
    emf: dict[str, float] = {}  # element -> turn-area (m^2)
    for name, target, area, ta in h.pickups:
        if area is not None:
            if target not in ctx.winding_parts:
                raise ctx.fail(f"hum.pickups.{name}", "not a transformer part of the build")
            for wnd in ctx.winding_parts[target]:
                emf[wnd.name] = wnd.turns * area
        else:
            emf[target] = ta
    found: set[str] = set()
    out = []
    for sec in sections:
        els: list[Element] = []
        for e in sec.elements:
            if e.name not in emf:
                els.append(e)
                continue
            if not isinstance(e, Winding | Inductor | Resistor):
                raise ctx.fail("hum.pickups", f"{e.name}: not a winding, inductor or resistor")
            found.add(e.name)
            ta = emf[e.name]
            prev, srcs = e.a, []
            for k, (n, weight) in enumerate(hum_mod.HARMONICS):
                last = k == len(hum_mod.HARMONICS) - 1
                nxt = f"{e.name}_hum" if last else f"{e.name}_hum{k + 1}"
                amp = SQRT2 * ta * (2.0 * PI * n * h.hz) * h.field_t * weight
                srcs.append(SineSource(f"VHUM_{e.name}_{n}", prev, nxt, 0.0, amp, n * h.hz, 0.0))
                prev = nxt
            els.append(dataclasses.replace(e, a=prev))
            els += srcs
            ctx.mains_sines += [x.name for x in srcs]
        out.append(dataclasses.replace(sec, elements=tuple(els)))
    if missing := sorted(set(emf) - found):
        raise ctx.fail("hum.pickups", f"elements not in the build: {missing}")
    return _apply_heater_hum(ctx, out) if h.heaters else out


def _apply_heater_hum(ctx: Context, sections: list[Section]) -> list[Section]:
    """AC heaters' hum (NH4): after each listed tube's device element, a sine source on its own
    node and the heater-cathode leakage and capacitance from there to the cathode (its last
    pin)."""
    h = ctx.hum
    heat = {name: rest for name, *rest in h.heaters}
    found: set[str] = set()
    out = []
    for sec in sections:
        els: list[Element] = []
        for e in sec.elements:
            els.append(e)
            if not (isinstance(e, Device) and e.name in heat):
                continue
            found.add(e.name)
            v_rms, imbalance, c_hk, r_hk = heat[e.name]
            node, k = f"{e.name.lower()}_hh", e.nodes[-1]
            amp = SQRT2 * imbalance * v_rms / 2.0
            src = SineSource(f"VHH_{e.name}", node, GROUND, 0.0, amp, h.hz, 0.0)
            els += [src, Resistor(f"RHH_{e.name}", node, k, r_hk),
                    Capacitor(f"CHH_{e.name}", node, k, c_hk)]  # fmt: skip
            ctx.mains_sines.append(src.name)
        out.append(dataclasses.replace(sec, elements=tuple(els)))
    if missing := sorted(set(heat) - found):
        raise ctx.fail("hum.heaters", f"device elements not in the build: {missing}")
    return out


SQRT2 = 2.0**0.5
PI = 3.141592653589793


def build_ir(
    spec: CircuitSpec,
    p: Mapping[str, Any],
    cores: str = "ja",
    noise: bool | int | None = None,
    heaters: bool | str | None = None,
    events: bool = False,
    speaker_readout: bool = True,
    literal: bool = False,
    hum: bool | float | None = None,
) -> CircuitIR:
    """The circuit IR for resolved parameters `p`; `hum`: the stray field's hum (`_hum`:
    None or False off, True at the file block's field, a number that field in T rms; nothing
    without a `hum` block); `cores`: "ja" or "linear" (each core
    in its linear limit); `noise`: None, the file's `noise` block; False, none; True, on
    (the block's seed or 0); an integer, on with that seed; `heaters`: None, the file's
    `heaters` block; False, none; True, on; "warm" / "cold", on with that start; `events`:
    thyratrons as their event kernels (the module docstring); `speaker_readout` False: each
    speaker part without its sound pressure readout, its terminal voltage on its `out` (a
    live build: the readout's states cost Play more than the amp, COMPONENT_EDITOR_PLAN.md
    C3; docs/RHODES_PLAN.md RH3); `literal`: the circuit's physics exceptions never stand in
    (an exception with `renders: true` otherwise does in every build: the reference runs
    behind its tables use this)."""
    return _build(spec, p, cores, noise, heaters, events, speaker_readout, literal, hum)[0]


def _build(
    spec: CircuitSpec,
    p: Mapping[str, Any],
    cores: str,
    noise: bool | int | None = None,
    heaters: bool | str | None = None,
    events: bool = False,
    speaker_readout: bool = True,
    literal: bool = False,
    hum: bool | float | None = None,
) -> tuple[CircuitIR, dict]:
    ctx = context(spec, p, cores, noise, heaters, events, speaker_readout, hum)
    types = make_models(ctx)
    # Physics exceptions (spec.exceptions; an events build, or every build for one with
    # `renders: true`, never a literal one): each one's replaced parts are expanded as usual
    # (their devices count as used) and dropped; its element and its `parts` go where its
    # first replaced part was.
    exc_at: dict[str, list[str]] = {}
    dropped: set[str] = set()
    if not literal:
        for xname, x in spec.exceptions.items():
            if not (ctx.events or x.get("renders") is True):
                continue
            rep = [str(n) for n in x["replaces"]]
            exc_at.setdefault(rep[0], []).append(xname)
            dropped |= set(rep)
    dropped_models: set[str] = set()
    sections = []
    k_island_of: list[bool] = []
    for s in spec.sections:
        ctx.section_tolerance = s.get("tolerance")

        # `when`: built only while one of its controls is on (else expanded, as a switched-off
        # part: its devices count as used, nothing of it, nor its exceptions, in the IR)
        def nonzero(c: str, s=s) -> bool:
            v = float(ctx.ref(f"sections.{s['title']}.when", c.removeprefix("!"))) != 0
            return v != c.startswith("!")  # `!control`: at 0

        # an entry: a control, or a list of controls all nonzero
        on = "when" not in s or any(
            nonzero(c) if isinstance(c, str) else all(nonzero(x) for x in c) for c in s["when"]
        )
        els: list[Element] = []
        for name, entry in s["parts"].items():
            part = expand_part(ctx, str(name), entry)
            if str(name) in dropped:
                dropped_models |= {e.model for e in part if isinstance(e, Device)}
            elif on:
                els += part
            if on:
                for xname in exc_at.get(str(name), []):
                    els += _exception(ctx, xname, spec.exceptions[xname])
        owns = tuple(s["owns"]) if "owns" in s else None
        substeps, decimate = s.get("substeps"), s.get("decimate")
        lag = s.get("lag_samples")
        method, tables = s.get("method"), s.get("tube_tables")
        k_island = s.get("substeps_in") == "events"
        k_island_of.append(k_island)
        if not els or (
            not k_island
            and any(isinstance(e, ThyratronEvents | ResetEvents | EdgeEvents) for e in els)
        ):
            # K replaces the island it plays in (technique M1 renders it, K plays it live); a
            # section its switches leave empty is no island (it owns nothing it doesn't have)
            substeps = decimate = owns = lag = method = tables = None
        sections.append(
            Section(s["title"], tuple(els), substeps, decimate, owns, lag, method, tables)
        )
    if not any(
        isinstance(e, ThyratronEvents | ResetEvents | EdgeEvents)
        for x in sections
        for e in x.elements
    ):
        # `substeps_in: events`: K's island; a build without kernels (the literal reference)
        # runs those sections at the sample rate
        sections = [
            Section(x.title, x.elements, None, None, None, None, None, None) if k else x
            for x, k in zip(sections, k_island_of, strict=True)
        ]
    if ctx.tape_islands:
        # A reduced tape replaces the literal bias's island: those sections at the sample rate.
        sections = [
            Section(x.title, x.elements, None, None, None, None, None, None)
            if x.substeps in ctx.tape_islands
            else x
            for x in sections
        ]
    if ctx.hum is not None:
        sections = _apply_hum(ctx, sections)
    kept_models = {e.model for x in sections for e in x.elements if isinstance(e, Device)}
    ctx.replaced_models |= dropped_models - kept_models
    if ctx.missing_class:
        raise ConfigError(f"parts without a tolerance class: {sorted(ctx.missing_class)}")
    if ctx.tolerance is not None:
        named = set(ctx.tolerance.classes) | {
            d for ds in ctx.tolerance.combined.values() for d in ds
        }
        listed = ctx.designators | {d for x in ctx.designators for d in ctx.tolerance.parts_of(x)}
        stray = named - listed
        if stray:
            raise ConfigError(f"{spec.path}: tolerance classes name no part: {sorted(stray)}")
    unused = set(ctx.models) - ctx.used_devices
    if unused:
        raise ConfigError(f"{spec.path}: devices no part uses: {sorted(unused)}")
    ir = CircuitIR(
        title=spec.title,
        input_node=spec.input_node,
        probes=tuple(VoltageProbe(n) for n in spec.probes),
        models=(
            *(
                m
                for k, m in ctx.models.items()
                if m.name not in ctx.replaced_models
                and (ctx.spec.devices[k].get("emit") is None or m.name in _referenced(sections))
            ),
            *ctx.core_models,
            *ctx.macro_models,
        ),
        sections=tuple(sections),
        controls=(
            *(Control(n, node) for n, node in spec.cv_inputs),
            *(Control(n, node, audio=True) for n, node in spec.audio_inputs),
        ),
        noise=_noise_spec(ctx, sections) if ctx.noise is not None else _source_noise(ctx, sections),
        heaters=None if ctx.heaters is None else _heater_spec(ctx),
    )
    return ir, types


def _referenced(sections: list[Section]) -> set[str]:
    """The models the sections' device elements use."""
    return {e.model for s in sections for e in s.elements if isinstance(e, Device)}


def _source_noise(ctx: Context, sections: list[Section]) -> NoiseSpec | None:
    """With the circuit's noise off, the noise block its `noise_source` parts still need (they
    are signal sources, always on): the file's `noise` seed (else 0), no mains wander."""
    if not any(isinstance(e, NoiseCurrent) for sec in sections for e in sec.elements):
        return None
    seed = int((ctx.spec.noise or {}).get("seed", 0))
    return NoiseSpec(seed, float(load_sim_settings().data["sample_rate"]), 0.0, ())


def _noise_spec(ctx: Context, sections: list[Section]) -> NoiseSpec:
    """The IR's noise block: the mains wander on the mains parts the build kept (a switch
    may leave one out)."""
    nz = ctx.noise
    rate = float(load_sim_settings().data["sample_rate"])
    kept = {e.name for sec in sections for e in sec.elements if isinstance(e, SineSource)}
    mains = tuple(n for n in ctx.mains_sines if n in kept) if nz.mains_rms > 0 else ()
    return NoiseSpec(nz.seed, rate, nz.mains_rms if mains else 0.0, mains)


def build(
    spec: CircuitSpec,
    overrides: Mapping[str, Any] | None = None,
    *,
    triode_formulation: str | None = None,
    cores: str | None = None,
    noise: bool | int | None = None,
    heaters: bool | str | None = None,
    events: bool = False,
    literal: bool = False,
    hum: bool | float | None = None,
) -> Circuit:
    """The circuit for `spec` with `overrides`. `triode_formulation` is "table" or
    "exact" (default from sim_settings.yaml, devices.triode_formulation); `cores` is
    "ja" or "linear" (default devices.cores). A "ja" build has no SPICE text, nor
    does one with control inputs (ngspice runs none). `noise`, `heaters`, `events` as
    build_ir's, and `literal`, `hum`."""
    p = resolve(spec, overrides)
    devices = load_sim_settings().data["devices"]
    form = triode_formulation or devices["triode_formulation"]
    if form not in spice.FORMULATIONS:
        raise ValueError(f"unknown triode formulation {form!r}")
    cores = cores or devices.get("cores", "ja")
    if cores not in CORE_MODES:
        raise ValueError(f"unknown core model {cores!r} ({' | '.join(CORE_MODES)})")
    ir, types = _build(spec, p, cores, noise, heaters, events, literal=literal, hum=hum)
    # Each triode instance's table grid is its tube type's.
    grids = {m.name: GRIDS[types[m.name]] for m in ir.models if isinstance(m, Triode)}
    text, files = None, {}
    # ngspice runs no circuit with control inputs (no SPICE text, as a "ja" build).
    if cores == "linear" and not ir.controls:
        text, files = spice.emit(ir, triode_formulation=form, table_grids=grids)
    save = tuple(pr.spice for pr in ir.probes)
    return Circuit(text, ir.input_node, save, p, files, ir, cores, spec.full_scale)


def find_part(spec: CircuitSpec, name: str) -> Mapping:
    for s in spec.sections:
        if name in s["parts"]:
            return s["parts"][name]
    raise KeyError(name)


def part_elements(
    spec: CircuitSpec, name: str, p: Mapping[str, Any], cores: str = "ja"
) -> list[Element]:
    """Part `name`'s elements alone, for resolved parameters `p` (no tolerance draw)."""
    ctx = context(spec, p, cores)
    make_models(ctx)
    ctx.tolerance = None
    return expand_part(ctx, name, find_part(spec, name))


def transformer_core(spec: CircuitSpec, name: str, p: Mapping[str, Any]) -> MagneticCore:
    """The Jiles-Atherton core of transformer part `name`."""
    ctx = context(spec, p)
    entry = find_part(spec, name)
    a = _resolve_params(ctx, name, MACROS["transformer"], entry)
    return parts.transformer_core(name, transformer_spec(ctx, name, entry["transformer"], a).core)
