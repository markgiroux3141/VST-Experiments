//! The devices the app plays and their front panels (`varimu/listen/play.py`'s
//! `DEVICES` and knobs): the 670's four front-panel controls; for other circuits, the
//! circuit file's controls in file order, selectors as choices, the mains settings left
//! off.

use varimu_circuit::spec::CircuitSpec;
use varimu_circuit::yaml::Value;

use crate::live::Values;
use crate::player::AHEAD_S;
use crate::settings::{Quality, Settings};

/// A device: a circuit file and what its panel shows.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Device {
    /// What sessions, takes, prints and `--device` name it by (never renamed).
    pub id: &'static str,
    /// Its name in the menus: the make and model, then what it is.
    pub label: &'static str,
    /// Its name on a Session view's insert chip.
    pub short: &'static str,
    /// What it is, in a sentence: the menus' hover text.
    pub about: &'static str,
    /// Its section in the menus ([`Group::Retired`]: in none).
    pub group: Group,
    /// Its circuit file (`config/circuits/<circuit>.yaml`).
    pub circuit: &'static str,
    /// The controls on its panel (None: every control but the mains settings).
    pub panel: Option<&'static [&'static str]>,
    /// Audio kept ahead of playback for a file's loop (s; see [`AHEAD_S`]).
    pub ahead_s: f64,
    /// The quality it plays at (draft-1x; draft-2x for a device whose clipping aliases).
    pub quality: Quality,
    /// The cores it plays with, over its quality's (None: the quality's; "ja" for a
    /// device whose sound is its cores' hysteresis: the draft's linear cores would
    /// leave a saturable reactor a fixed inductor).
    pub cores: Option<&'static str>,
    /// The control a MIDI keyboard's mod wheel turns (None: none).
    pub mod_wheel: Option<&'static str>,
    /// The circuit's control input a keyboard's keys gate (its key-up and key-down volts
    /// are the circuit file's `<name>_off_v` and `<name>_on_v` values; None: none).
    pub gate: Option<&'static str>,
    /// How the gate's key-down volts follow a key's velocity: (dB, volts) points rising
    /// in dB, the device's output level at each key-down voltage against its level at the
    /// circuit file's `<gate>_on_v` (0 dB), measured (`scripts/velocity_study.py`). A key
    /// at velocity v aims at -range x (127 - v) / 126 dB, the range the Play view's (None:
    /// every key at `<gate>_on_v`).
    pub velocity: Option<&'static [(f64, f64)]>,
    /// The circuit's control input a keyboard's keys set the pitch on, for a device with
    /// an oscillator of its own (its audio input then stays silent; None: none).
    pub pitch: Option<Pitch>,
    /// A second oscillator's pitch input, on a keyboard string of its own: its own measured
    /// tuning, no range switch (tube_synth's gas-tube saw, whose law isn't the first's; None:
    /// none).
    pub pitch2: Option<Pitch>,
    /// Its circuit makes its own sound without a pitch input (a drum's oscillator): the
    /// keys only gate it, its audio input stays silent (as with a `pitch` input).
    pub own_oscillator: bool,
    /// The circuit's control input a key (sidechain) signal drives: another track's audio
    /// in the session, in circuit volts on the input's full scale (None: no key input;
    /// SIDECHAIN_PLAN.md).
    pub key: Option<&'static str>,
    /// The sections its draft puts on the second thread, over its quality's
    /// `partition` (None: the quality's).
    pub partition: Option<&'static [&'static str]>,
    /// How its partitions see each other's nodes, over its quality's `partition_coupling`
    /// (None: the quality's): "hold" where a waveform's edge crosses a cut (extrapolated, a
    /// one-sample edge doubled for a sample).
    pub coupling: Option<&'static str>,
    /// Played live without its speakers' sound pressure readouts: `out` their terminal
    /// voltage, this many volts at full scale (the readout's states cost Play more than the
    /// amp: COMPONENT_EDITOR_PLAN.md C3; the pressure at production). None: as the file is.
    pub live_speaker_v: Option<f64>,
    /// Newton's tolerances (reltol, vntol V) over its quality's (None: the quality's): a
    /// log-domain gain cell's gain is exp(V / 2 Vt), so the draft's 1 mV is a 2 % gain
    /// error (distortion near -50 dB); 1e-5 holds it at production's (DEVICE_BUILDER_PLAN.md
    /// B11).
    pub newton: Option<(f64, f64)>,
    /// The integration method over its quality's (None: the quality's): "trap" where the
    /// quality's two implicit stages a step cost more than they buy (the Novachord's
    /// twelve LC oscillators: one solve a sample, its frequency warping compensated in the
    /// circuit's coils, docs/NOVACHORD_PLAN.md NV5).
    pub method: Option<&'static str>,
    /// The circuit file its drafts run in `circuit`'s place (Play, auditions, draft prints;
    /// production renders `circuit`): the same panel, cheaper parts (the API 550A's 2520s
    /// and followers as op-amp macros, docs/EQ_PLAN.md EQ3 "Live"). Its controls are
    /// `circuit`'s. None: `circuit` at every quality.
    pub live_circuit: Option<&'static str>,
}

/// Devices whose mod wheel turns its knob from the top of its range down: the
/// Novachord's swell pedal, whose condenser is louder with less capacitance (SM2 p.10).
pub const WHEEL_REVERSED: &[&str] = &["novachord"];

/// Devices whose keyboard is single-trigger: a legato key changes the pitch and the
/// envelope carries on. The Model D's trigger bus stays on the +10 V bar while any key is
/// down, so its contours start only from no key held. Play's Retrigger starts off for them
/// (it can still be turned on).
pub const SINGLE_TRIGGER: &[&str] = &["minimoog_voice", "minimoog_vco"];

/// Devices whose keyboard sounds the lowest key held, not the last one pressed: the Model
/// D's resistor string, where the lowest closed key takes the current source's volts.
/// Holding a high key and tapping a lower one drops the pitch and returns it, with no new
/// trigger (single trigger).
pub const LOW_NOTE_PRIORITY: &[&str] = &["minimoog_voice", "minimoog_vco"];

/// The Novachord's full scale live, its voice coils' volts (`live_speaker_v`): measured
/// by `examples/play.rs` (docs/NOVACHORD_PLAN.md, NV5).
pub const NOVACHORD_SPEAKER_V: f64 = 10.0;

/// A section of the device menus, in their order.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Group {
    Instruments,
    Drums,
    Dynamics,
    Eq,
    Amps,
    Tape,
    Modulation,
    Reverb,
    Delay,
    /// In no menu: the prototypes the tube synth grew out of, kept so the sessions, takes
    /// and `--device` that name them still play.
    Retired,
}

impl Group {
    /// The menus' sections, in order.
    pub const MENU: [Group; 9] = [
        Group::Instruments,
        Group::Drums,
        Group::Dynamics,
        Group::Eq,
        Group::Amps,
        Group::Tape,
        Group::Modulation,
        Group::Reverb,
        Group::Delay,
    ];

    /// The section's heading.
    pub fn title(self) -> &'static str {
        match self {
            Group::Instruments => "INSTRUMENTS",
            Group::Drums => "DRUMS",
            Group::Dynamics => "DYNAMICS",
            Group::Eq => "EQ",
            Group::Amps => "PREAMPS & AMPS",
            Group::Tape => "TAPE",
            Group::Modulation => "MODULATION",
            Group::Reverb => "REVERB",
            Group::Delay => "DELAY",
            Group::Retired => "RETIRED",
        }
    }
}

/// The Play view's device menu: each section with its devices (indices into
/// [`DEVICES`], in its order), empty sections left out.
pub fn play_menu() -> Vec<(Group, Vec<usize>)> {
    menu(Device::in_play)
}

/// The Session view's insert menu, as [`play_menu`].
pub fn insert_menu() -> Vec<(Group, Vec<usize>)> {
    menu(Device::as_insert)
}

fn menu(offered: fn(&Device) -> bool) -> Vec<(Group, Vec<usize>)> {
    Group::MENU
        .iter()
        .map(|&g| {
            let ids = (0..DEVICES.len())
                .filter(|&i| DEVICES[i].group == g && offered(&DEVICES[i]))
                .collect();
            (g, ids)
        })
        .filter(|(_, ids): &(Group, Vec<usize>)| !ids.is_empty())
        .collect()
}

/// A keyboard's pitch into a circuit's control input: the control and the keyboard's
/// tuning, (Hz, volts) points rising in Hz, measured on the circuit at the quality it
/// plays at (`scripts/vco_study.py --tuning`). A key's frequency goes on the control by
/// interpolating linearly in log2(Hz) between the points, held at the ends: a period
/// keyboard's divider string set to its oscillator's curve. Nothing corrects the
/// oscillator's drift (TUBE_SYNTH_PLAN.md decision 2).
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Pitch {
    pub control: &'static str,
    /// The tuning (with a range switch: at HIGH, position 1).
    pub tuning: &'static [(f64, f64)],
    /// The oscillator's range switch, if it has one.
    pub range: Option<RangeSwitch>,
}

/// An oscillator's range switch: the circuit's selector `control` (0 LOW, 1 HIGH), the
/// LOW position's tuning, and where AUTO changes range: keys below `split_hz` play on
/// LOW, the rest on HIGH (each note on the gentler stretch of a pitch law; see
/// docs/SYNTH_LOW_END.md). On the panel it is a LOW / HIGH / AUTO selector
/// ([`RANGE_MODES`]); the circuit only ever sees 0 or 1.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct RangeSwitch {
    pub control: &'static str,
    pub low: &'static [(f64, f64)],
    pub split_hz: f64,
}

/// A range switch's positions on the panel.
pub const RANGE_MODES: [&str; 3] = ["LOW", "HIGH", "AUTO"];

/// Where a range switch is set.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum RangeMode {
    Low,
    High,
    /// The keys choose: LOW below the split, HIGH above.
    Auto,
}

impl RangeMode {
    pub fn from_value(v: &Value) -> Option<RangeMode> {
        match v.as_str()? {
            "LOW" => Some(RangeMode::Low),
            "HIGH" => Some(RangeMode::High),
            "AUTO" => Some(RangeMode::Auto),
            _ => None,
        }
    }

    pub fn index(self) -> u8 {
        self as u8
    }

    pub fn from_index(i: u8) -> RangeMode {
        match i {
            0 => RangeMode::Low,
            1 => RangeMode::High,
            _ => RangeMode::Auto,
        }
    }
}

impl RangeSwitch {
    /// Whether a key of `hz` plays on LOW at `mode` (`current` when AUTO has no key).
    pub fn low_for(&self, mode: RangeMode, hz: Option<f64>, current: bool) -> bool {
        match mode {
            RangeMode::Low => true,
            RangeMode::High => false,
            RangeMode::Auto => hz.map_or(current, |hz| hz < self.split_hz),
        }
    }

    /// `values` with the switch at LOW (`low`) or HIGH: the circuit's position.
    pub fn with_position(&self, values: &Values, low: bool) -> Values {
        let pos = Value::Int(if low { 0 } else { 1 });
        let mut v: Values = values
            .iter()
            .filter(|(k, _)| k != self.control)
            .cloned()
            .collect();
        v.push((self.control.to_string(), pos));
        v
    }

    /// Whether `values` put the switch at LOW.
    pub fn is_low(&self, values: &Values) -> bool {
        values
            .iter()
            .find(|(k, _)| k == self.control)
            .and_then(|(_, v)| v.as_f64())
            .is_some_and(|p| p == 0.0)
    }
}

impl Pitch {
    /// The control's volts for `hz` (at HIGH, with a range switch).
    pub fn volts(&self, hz: f64) -> f64 {
        Self::interpolate(self.tuning, hz)
    }

    /// The control's volts for `hz` with the range switch at LOW (`low`) or HIGH.
    pub fn volts_in(&self, hz: f64, low: bool) -> f64 {
        match self.range {
            Some(r) if low => Self::interpolate(r.low, hz),
            _ => self.volts(hz),
        }
    }

    fn interpolate(t: &[(f64, f64)], hz: f64) -> f64 {
        let (first, last) = (t[0], t[t.len() - 1]);
        if hz <= first.0 {
            return first.1;
        }
        if hz >= last.0 {
            return last.1;
        }
        let i = t.partition_point(|&(f, _)| f <= hz);
        let ((f0, v0), (f1, v1)) = (t[i - 1], t[i]);
        v0 + (v1 - v0) * (hz / f0).log2() / (f1 / f0).log2()
    }
}

/// A keyboard's linear contact string (tube_synth's KEY TRACK, SYNTH_IDEAS.md #2): the
/// same volts a key wherever it is, 0 V at `ref_note`, held at the string's ends. Unlike a
/// pitch input's, it isn't tuned to anything: the circuit file's `<name>_v_per_semitone`,
/// `<name>_ref_note`, `<name>_min_v` and `<name>_max_v`.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct KeyString {
    pub v_per_semitone: f64,
    pub ref_note: f64,
    pub min_v: f64,
    pub max_v: f64,
}

impl KeyString {
    /// The string's volts at MIDI `note`.
    pub fn volts(&self, note: u8) -> f64 {
        ((note as f64 - self.ref_note) * self.v_per_semitone).clamp(self.min_v, self.max_v)
    }

    /// The control input `name`'s string, if the circuit file has one.
    pub fn of(spec: &CircuitSpec, name: &str) -> Option<KeyString> {
        let get = |k: &str| {
            spec.values
                .get(&format!("{name}_{k}"))
                .and_then(Value::as_map)
                .and_then(|m| m.get("value"))
                .and_then(Value::as_f64)
        };
        Some(KeyString {
            v_per_semitone: get("v_per_semitone")?,
            ref_note: get("ref_note")?,
            min_v: get("min_v")?,
            max_v: get("max_v")?,
        })
    }
}

/// A circuit value a keyboard's keys set, one per key, riding on the keys' gate: the Arc
/// Organ's condenser (docs/INVENTED_LIVE_PLAN.md IL7: the key's contact closes the tank, its
/// condenser is the key's). A key asks for its value, which lands in place at a block (a
/// value change, built in the background: [`crate::live::Live::set`]); from silence the key
/// waits, its gate up, until it has landed; legato, the sounding key keeps the gate down and
/// the new value takes over when it lands (Duddell switched condensers on a singing arc).
/// Keys outside the table don't sound. Event takes replay it bit for bit (the knob log has
/// where each value landed).
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct KeyedValue {
    /// The circuit's value (a key of its `values`).
    pub value: &'static str,
    /// The lowest key (MIDI) with a value.
    pub first_note: u8,
    /// Each key's value from `first_note` up.
    pub table: &'static [f64],
}

impl KeyedValue {
    /// Key `note`'s value (None outside the table).
    pub fn of(&self, note: u8) -> Option<f64> {
        let i = note.checked_sub(self.first_note)? as usize;
        self.table.get(i).copied()
    }

    /// `values` with key `note`'s value (`values` as they are outside the table).
    pub fn with_note(&self, values: &Values, note: Option<u8>) -> Values {
        let Some(x) = note.and_then(|n| self.of(n)) else {
            return values.clone();
        };
        let mut v: Values = values
            .iter()
            .filter(|(k, _)| k != self.value)
            .cloned()
            .collect();
        v.push((self.value.to_string(), Value::Float(x)));
        v
    }

    /// The key whose value `values` hold (None: no key's).
    pub fn note_in(&self, values: &Values) -> Option<u8> {
        let x = values
            .iter()
            .find(|(k, _)| k == self.value)
            .and_then(|(_, v)| v.as_f64())?;
        let i = self.table.iter().position(|&t| t == x)?;
        Some(self.first_note + i as u8)
    }
}

/// The devices whose keys set a value ([`KeyedValue`]), by id.
pub const KEYED_VALUES: &[(&str, KeyedValue)] = &[(
    "arc_organ",
    KeyedValue {
        value: "key_f",
        first_note: crate::arc_organ_trims::ARC_ORGAN_FIRST_NOTE,
        table: crate::arc_organ_trims::ARC_ORGAN_CONDENSERS,
    },
)];

/// What feeds one of a circuit's control inputs while a keyboard plays it.
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Feed {
    /// The keys' gate: (key up, key down) volts.
    Gate(f64, f64),
    /// The keys' gate with the key-down volts by velocity: key up, the device's
    /// velocity table ([`Device::velocity`]).
    VelocityGate(f64, &'static [(f64, f64)]),
    /// The last key's pitch.
    Pitch(Pitch),
    /// The last key on a linear contact string.
    Key(KeyString),
    /// The keyboard's aftertouch (channel or key pressure): 0 V at rest, the circuit
    /// file's `<name>_full_v` pressed fully.
    Pressure(f64),
    /// The keys' gate, (key up, key down) volts, with the value each key sets
    /// ([`KeyedValue`]: the Arc Organ's condenser).
    KeyedGate(f64, f64, KeyedValue),
}

impl Feed {
    /// Whether it is the keys' gate.
    pub fn is_gate(&self) -> bool {
        matches!(
            self,
            Feed::Gate(..) | Feed::VelocityGate(..) | Feed::KeyedGate(..)
        )
    }

    /// A gate's key-up volts (None for other feeds).
    pub fn gate_up(&self) -> Option<f64> {
        match self {
            Feed::Gate(up, _) | Feed::VelocityGate(up, _) | Feed::KeyedGate(up, ..) => Some(*up),
            _ => None,
        }
    }
}

impl Device {
    /// The value its keys set, if any ([`KEYED_VALUES`]).
    pub fn keyed_value(&self) -> Option<KeyedValue> {
        KEYED_VALUES
            .iter()
            .find(|(id, _)| *id == self.id)
            .map(|(_, k)| *k)
    }
}

/// The volts for velocity `vel` (1-127) over `range_db` on a velocity table.
pub fn velocity_volts(table: &[(f64, f64)], vel: u8, range_db: f64) -> f64 {
    let db = -range_db.max(0.0) * (127.0 - vel.clamp(1, 127) as f64) / 126.0;
    let (first, last) = (table[0], table[table.len() - 1]);
    if db <= first.0 {
        return first.1;
    }
    if db >= last.0 {
        return last.1;
    }
    let i = table.partition_point(|&(d, _)| d <= db);
    let ((d0, v0), (d1, v1)) = (table[i - 1], table[i]);
    v0 + (v1 - v0) * (db - d0) / (d1 - d0)
}

/// The Play view's velocity range at first (dB between velocity 127 and 1).
pub const VELOCITY_RANGE_DB: f64 = 18.0;
/// Its largest: the velocity table's measured span.
pub const VELOCITY_RANGE_MAX_DB: f64 = 30.0;

/// tube_synth's velocity table: `scripts/velocity_study.py` (reports/tube_synth/velocity.json,
/// 2026-11-01; a key held at -15 V, the panel's defaults, draft): the output's level
/// against the keyboard bus's key-down volts, re -1 V's (`gate_on_v`). The 6386's remote
/// cutoff makes it gentle down to ~-60 V (-19 dB), then the VCA closes fast (-35.5 dB at
/// -90 V); the harmonics stay ~7% throughout (the waveform's own, not the VCA's).
const TUBE_SYNTH_VELOCITY: &[(f64, f64)] = &[
    (-35.51, -90.0),
    (-27.17, -80.0),
    (-24.43, -75.0),
    (-22.15, -70.0),
    (-20.47, -65.0),
    (-19.06, -60.0),
    (-17.92, -55.0),
    (-16.96, -50.0),
    (-16.05, -45.0),
    (-15.25, -40.0),
    (-14.41, -35.0),
    (-13.54, -30.0),
    (-12.77, -26.0),
    (-12.08, -23.0),
    (-11.28, -20.0),
    (-10.73, -18.0),
    (-10.07, -16.0),
    (-9.21, -14.0),
    (-8.45, -12.0),
    (-7.36, -10.0),
    (-5.98, -8.0),
    (-4.53, -6.0),
    (-3.6, -5.0),
    (-2.76, -4.0),
    (-1.2, -3.0),
    (-0.45, -2.0),
    (0.0, -1.0),
];

/// The feeds of `spec`'s control inputs in its order, for `device` played from keys
/// (every control input needs one: the device's gate or pitch, or a key string the
/// circuit file describes).
pub fn key_feeds(device: &Device, spec: &CircuitSpec) -> Result<Vec<Feed>, String> {
    spec.cv_inputs
        .iter()
        .map(|(name, _)| {
            if device.gate == Some(name.as_str()) {
                let (up, down) = gate_levels(spec, name)?;
                Ok(match (device.velocity, device.keyed_value()) {
                    (_, Some(k)) => Feed::KeyedGate(up, down, k),
                    (Some(t), None) => Feed::VelocityGate(up, t),
                    (None, None) => Feed::Gate(up, down),
                })
            } else if let Some(p) = [device.pitch, device.pitch2]
                .into_iter()
                .flatten()
                .find(|p| p.control == name)
            {
                Ok(Feed::Pitch(p))
            } else if let Some(k) = KeyString::of(spec, name) {
                Ok(Feed::Key(k))
            } else if let Some(full) = spec
                .values
                .get(&format!("{name}_full_v"))
                .and_then(Value::as_map)
                .and_then(|m| m.get("value"))
                .and_then(Value::as_f64)
            {
                Ok(Feed::Pressure(full))
            } else {
                Err(format!(
                    "nothing plays the control input {name} from the keys"
                ))
            }
        })
        .collect()
}

/// A gate control input's (key up, key down) volts: the circuit file's `<name>_off_v`
/// and `<name>_on_v` values.
pub fn gate_levels(spec: &CircuitSpec, name: &str) -> Result<(f64, f64), String> {
    let get = |key: String| {
        spec.values
            .get(&key)
            .and_then(Value::as_map)
            .and_then(|m| m.get("value"))
            .and_then(Value::as_f64)
            .ok_or(format!("the circuit has no value {key} for its gate"))
    };
    Ok((get(format!("{name}_off_v"))?, get(format!("{name}_on_v"))?))
}

impl Device {
    /// Whether its circuit makes its own sound (a pitch input or `own_oscillator`): the
    /// keys don't play the test oscillator into it.
    pub fn plays_own_oscillator(&self) -> bool {
        self.own_oscillator || self.pitch.is_some()
    }

    /// Whether its keyboard is single-trigger ([`SINGLE_TRIGGER`]).
    pub fn single_trigger(&self) -> bool {
        SINGLE_TRIGGER.contains(&self.id)
    }

    /// Whether its keyboard sounds the lowest key held ([`LOW_NOTE_PRIORITY`]).
    pub fn low_note_priority(&self) -> bool {
        LOW_NOTE_PRIORITY.contains(&self.id)
    }

    /// Whether the Play view offers it: not retired, and no key input (Play has nothing
    /// to feed one: the keyed 670 is a session insert).
    pub fn in_play(&self) -> bool {
        self.group != Group::Retired && self.key.is_none()
    }

    /// Whether the Session view offers it as an insert: not retired, not an instrument (the
    /// Minimoog's filter board is played from keys though it has no oscillator), and a
    /// processor (it doesn't make its own sound).
    pub fn as_insert(&self) -> bool {
        !matches!(self.group, Group::Retired | Group::Instruments) && !self.plays_own_oscillator()
    }

    /// `c` as it plays live (its speakers without their readouts: `live_speaker_v`; or
    /// with their readouts and mechanics apart where its partition names them, `<PART>
    /// readout`, `<PART> mechanics`).
    pub fn live(&self, c: crate::live::Circuit) -> crate::live::Circuit {
        c.with_live_speaker(self.live_speaker_v)
            .with_apart_from(self.partition.unwrap_or(&[]))
            .with_speaker_filter(self.offers_speaker_filter() && speakers_heard(self.id))
    }

    /// Whether it can be heard through its speakers' filter instead of their terminal
    /// voltage (played without its readouts, a filter measured for its circuit:
    /// `crate::speaker_filter::DEVICES`).
    pub fn offers_speaker_filter(&self) -> bool {
        self.live_speaker_v.is_some() && crate::speaker_filter::circuit_of(self.id).is_some()
    }

    /// The settings it plays at: `s` (its quality's) with its cores.
    /// The circuit file it runs at `quality`: [`Device::live_circuit`] at the drafts,
    /// [`Device::circuit`] at production.
    pub fn circuit_at(&self, quality: Quality) -> &'static str {
        match self.live_circuit {
            Some(c) if quality != Quality::Production => c,
            _ => self.circuit,
        }
    }

    pub fn play_settings(&self, s: &Settings) -> Settings {
        let mut s = s.clone();
        if let Some(c) = self.cores {
            s.cores = c.to_string();
        }
        if let Some(p) = self.partition {
            s.partition = p.iter().map(|t| t.to_string()).collect();
        }
        if let Some(c) = self.coupling {
            s.partition_coupling = c.to_string();
        }
        if let Some((rel, vn)) = self.newton {
            s.newton_reltol = rel;
            s.newton_vntol = vn;
        }
        if let Some(m) = self.method {
            s.method = m.to_string();
        }
        if let Some(n) = self.numerics() {
            if let Some((rel, vn)) = n.fast_newton
                && !precise(self.id)
            {
                s.newton_reltol = rel;
                s.newton_vntol = vn;
            }
            s.hard_step_iterations = n.hard_step_iterations;
        }
        s
    }

    /// Its live numerics beyond `newton` ([`LIVE_NUMERICS`]), if it has any.
    pub fn numerics(&self) -> Option<&'static LiveNumerics> {
        LIVE_NUMERICS.iter().find(|n| n.id == self.id)
    }

    /// Whether the user can pick between its precise (`newton`) and fast Newton tolerance.
    pub fn offers_fast_solver(&self) -> bool {
        self.numerics().is_some_and(|n| n.fast_newton.is_some())
    }
}

/// A device's live numerics beyond its `newton` (for its play qualities, [`Device::play_settings`]).
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct LiveNumerics {
    pub id: &'static str,
    /// A looser Newton tolerance (reltol, vntol) played unless the user asks for the precise
    /// one (the device's `newton`: Play's "Precise solver", [`set_precise`], saved in
    /// `app.json`).
    pub fast_newton: Option<(f64, f64)>,
    /// `Settings::hard_step_iterations` (circuitsim's: a full step whose Newton needed this
    /// many iterations is redone as halves; 0: off).
    pub hard_step_iterations: usize,
}

pub const LIVE_NUMERICS: [LiveNumerics; 1] = [
    // The Minimoog voice (docs/MINIMOOG_PLAN.md "Real time"): 1e-4 by default (the user's OK,
    // 2026-11-09: ~15-20 % faster; the ladder's resonance ~1 cent flat, harmonics within
    // 0.12 dB, the noise's colour unchanged below 15 kHz, the solver's floor ~90 dB under
    // the signal above), 1e-5 on asking. Hard steps at 12 iterations: a contour flip-flop's
    // flip inside a 20.8 us step has two end points, and halved down to h / 16 it follows
    // the one the 192 kHz reference does (the loudness attack ending with the filter's was
    // that: MINIMOOG_BACKLOG.md 2b).
    LiveNumerics {
        id: "minimoog_voice",
        fast_newton: Some((1e-4, 1e-4)),
        hard_step_iterations: 12,
    },
];

/// The devices the user asked to play with their precise solver (`app.json`'s
/// `precise_solver`; the Play view loads and sets them).
static PRECISE: std::sync::RwLock<std::collections::BTreeSet<String>> =
    std::sync::RwLock::new(std::collections::BTreeSet::new());

/// Whether device `id` plays with its precise solver ([`LiveNumerics::fast_newton`] not used).
pub fn precise(id: &str) -> bool {
    PRECISE.read().map(|p| p.contains(id)).unwrap_or(false)
}

/// The devices the user hears through their speakers' filter (`app.json`'s `speakers_heard`;
/// the Play view loads and sets them: [`Device::live`] reads them).
static SPEAKERS_HEARD: std::sync::RwLock<std::collections::BTreeSet<String>> =
    std::sync::RwLock::new(std::collections::BTreeSet::new());

/// Whether device `id` is heard through its speakers' filter (`crate::speaker_filter`).
pub fn speakers_heard(id: &str) -> bool {
    SPEAKERS_HEARD
        .read()
        .map(|p| p.contains(id))
        .unwrap_or(false)
}

/// Hear device `id` through its speakers' filter, or as their terminal voltage: from the
/// next stream built.
pub fn set_speakers_heard(id: &str, on: bool) {
    if let Ok(mut p) = SPEAKERS_HEARD.write() {
        if on {
            p.insert(id.to_string());
        } else {
            p.remove(id);
        }
    }
}

/// Play device `id` with its precise solver, or its fast one: from the next stream built.
pub fn set_precise(id: &str, on: bool) {
    if let Ok(mut p) = PRECISE.write() {
        if on {
            p.insert(id.to_string());
        } else {
            p.remove(id);
        }
    }
}

pub const DEVICES: [Device; 52] = [
    Device {
        id: "fairchild_670",
        label: "Fairchild 670 Compressor",
        short: "670",
        about: "Fairchild 670 variable-mu tube compressor, one channel",
        group: Group::Dynamics,
        circuit: "fairchild_670",
        panel: Some(&[
            "input_atten_db",
            "ac_threshold",
            "time_constant",
            "dc_threshold",
        ]),
        // HF-rich input (a drum stem's hi-hat at -11.5 dBFS) runs the draft 670's
        // sidechain bridge at 3-4x real time for up to ~170 ms at a time
        // (`examples/load_profile.rs`, 2026-10-28): 0.1 s ran dry.
        ahead_s: 0.25,
        quality: Quality::Draft1x,
        cores: None,
        mod_wheel: None,
        gate: None,
        velocity: None,
        pitch: None,
        own_oscillator: false,
        key: None,
        pitch2: None,
        coupling: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
        partition: None,
    },
    Device {
        id: "pultec_eqp1a",
        label: "Pultec EQP-1A Program EQ",
        short: "EQP-1A",
        about: "Pultec EQP-1A passive program equalizer and its tube make-up amplifier",
        group: Group::Eq,
        circuit: "pultec_eqp1a",
        panel: None,
        ahead_s: AHEAD_S,
        quality: Quality::Draft1x,
        cores: None,
        mod_wheel: None,
        gate: None,
        velocity: None,
        pitch: None,
        own_oscillator: false,
        key: None,
        pitch2: None,
        coupling: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
        partition: None,
    },
    Device {
        id: "fender_5e3",
        label: "Fender Deluxe 5E3 Guitar Amp",
        short: "5E3",
        about: "Fender 5E3 tweed Deluxe guitar amplifier into its Jensen P12R speaker",
        group: Group::Amps,
        circuit: "fender_5e3",
        panel: None,
        // At full volume a guitar take (data/clips' dry guitar) clips hard enough to run
        // blocks at up to 2.3x real time, a backlog of 170 ms at worst (draft-2x,
        // `examples/load_profile.rs`, 2026-10-29); at volume 0.6, 8 ms.
        ahead_s: 0.25,
        // Draft-1x since 2026-11-12 (the user's choice: to play it live; production renders
        // compare). Through the speaker, aliasing is -29.8 dB re the harmonics at draft-1x,
        // -34.5 at draft-2x (`tests/live.rs`; on the terminal voltage -7.2 / -24.1, why it
        // was draft-2x from 2026-10-29). With its back wave apart: 0.44x real time at
        // draft-1x, 0.78x at draft-2x (COMPONENT_EDITOR_PLAN.md, C3's Play speed).
        quality: Quality::Draft1x,
        cores: None,
        mod_wheel: None,
        gate: None,
        velocity: None,
        pitch: None,
        own_oscillator: false,
        key: None,
        pitch2: None,
        coupling: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
        // The P12R's pressure readout (its back wave's delay line and the cone's modes,
        // ~60 states) on a thread of its own: it only senses the driver, a sample late
        // (`Device::live`; COMPONENT_EDITOR_PLAN.md C3's speed). In one solve it took the
        // amp from 0.48x to 1.61x real time (DK's state update, square in the states).
        // The power supply on a third (the rails behind the reservoir and filter
        // capacitors): the amp's thread 23% less busy cranked, -38.9 dB from the one solve
        // against -39.1 without it (`tests/speaker_readout.rs`).
        partition: Some(&["SPK readout", "|", "power supply"]),
    },
    Device {
        id: "reactor_filter",
        label: "Saturable-Reactor Low-Pass",
        short: "Reactor LP",
        about: "A tube synth prototype: the passive saturable-reactor low-pass",
        group: Group::Retired,
        circuit: "reactor_filter",
        panel: None,
        ahead_s: AHEAD_S,
        // Its two hysteretic cores run 0.16-0.21x real time at draft-1x (Python's
        // circuitsim on a 110 Hz saw, 2026-10-29).
        quality: Quality::Draft1x,
        cores: Some("ja"),
        mod_wheel: Some("cutoff_v"),
        gate: None,
        velocity: None,
        pitch: None,
        own_oscillator: false,
        key: None,
        pitch2: None,
        coupling: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
        partition: None,
    },
    Device {
        id: "tube_filter",
        label: "Tube Reactor Filter",
        short: "Reactor filter",
        about: "A tube synth prototype: tube stages around the saturable reactor, and a VCA",
        group: Group::Retired,
        circuit: "tube_filter",
        panel: None,
        ahead_s: AHEAD_S,
        // 0.30-0.45x real time at draft-1x with its JA cores (Python's circuitsim on a
        // 110 Hz saw, 2026-10-29).
        quality: Quality::Draft1x,
        cores: Some("ja"),
        mod_wheel: Some("cutoff"),
        gate: None,
        velocity: None,
        pitch: None,
        own_oscillator: false,
        key: None,
        pitch2: None,
        coupling: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
        partition: None,
    },
    Device {
        id: "tube_voice",
        label: "Tube Synth Voice",
        short: "Voice",
        about: "A tube synth prototype: a keyed envelope into a push-pull VCA",
        group: Group::Retired,
        circuit: "tube_voice",
        panel: None,
        ahead_s: AHEAD_S,
        // 0.55-0.62x real time at draft-1x with its JA cores (Python's circuitsim on a
        // 110 Hz saw with a gate, 2026-10-29).
        quality: Quality::Draft1x,
        cores: Some("ja"),
        mod_wheel: Some("cutoff"),
        gate: Some("gate"),
        velocity: None,
        pitch: None,
        own_oscillator: false,
        key: None,
        pitch2: None,
        coupling: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
        partition: None,
    },
    Device {
        id: "vco_lc",
        label: "Tube Synth Oscillator",
        short: "VCO",
        about: "A tube synth prototype: the reactor-tuned LC oscillator alone",
        group: Group::Retired,
        circuit: "vco_lc",
        panel: None,
        ahead_s: AHEAD_S,
        // Draft (96 kHz internal) runs it at 0.56x real time, draft-1x at 3.5x: its 48 kHz
        // step fights the square's edges (Python's circuitsim, 2026-10-30).
        quality: Quality::Draft2x,
        cores: Some("ja"),
        mod_wheel: Some("wave"),
        gate: None,
        velocity: None,
        pitch: Some(Pitch {
            control: "pitch",
            tuning: VCO_LC_TUNING,
            range: None,
        }),
        own_oscillator: false,
        key: None,
        pitch2: None,
        coupling: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
        partition: None,
    },
    Device {
        id: "tube_synth",
        label: "Tube Synth",
        short: "Synth",
        about: "The tube synth: reactor-tuned LC and gas-tube oscillators, saturable-reactor \
            filter, ADSR, push-pull VCA, LFO and ring modulator",
        group: Group::Instruments,
        circuit: "tube_synth",
        panel: None,
        ahead_s: AHEAD_S,
        quality: Quality::Draft2x,
        cores: Some("ja"),
        mod_wheel: Some("cutoff"),
        gate: Some("gate"),
        velocity: Some(TUBE_SYNTH_VELOCITY),
        pitch: Some(Pitch {
            control: "pitch",
            tuning: TUBE_SYNTH_TUNING,
            range: Some(RangeSwitch {
                control: "range",
                low: TUBE_SYNTH_TUNING_LOW,
                split_hz: TUBE_SYNTH_SPLIT_HZ,
            }),
        }),
        // Four threads: the VCA and envelope (with the keys), the input stage and the
        // filter, the oscillator, the supplies (each partition owns the nodes it
        // drives stiffly: the filter's follower, the oscillator's buffer, the rails).
        // On two (the oscillator and the supplies on the second) it ran ~96% load;
        // bench, 3 s at -15 V: 1.38x real time on two, 0.89x on four, within 0.1 cent
        // and 0.01 dB of the one solve. The LFO (SYNTH_IDEAS.md #7) on a thread of its
        // own: it owns its pots' wipers, where the pitch and the cutoff hear it. The ring
        // modulator (#14) on one of its own, ahead of the oscillator and the LFO (they own
        // its inputs, the buffer and the LFO's output; it owns its output into the mixer):
        // on the filter's thread it cost +46%, alone nothing but a core. Empty (RING OFF,
        // or the LFO off), it gets no thread. The gas-tube saw (SAW ON) on one of its own with
        // its supply and its grid's side of the pitch (it owns the follower's cathode, where
        // the mixer hears it); OSC OFF empties the LC oscillator's.
        own_oscillator: false,
        key: None,
        pitch2: Some(Pitch {
            control: "pitch2",
            tuning: SYNTH_SAW_TUNING,
            range: None,
        }),
        coupling: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
        partition: Some(&[
            "resonance",
            "|",
            "input",
            "filter",
            "cutoff",
            "|",
            "envelope",
            "|",
            "ring",
            "|",
            "oscillator",
            "pitch",
            "|",
            "saw pitch",
            "saw",
            "|",
            "lfo",
            "|",
            "power supply",
            "bias supply",
            "saw supply",
        ]),
    },
    Device {
        id: "tube_kick",
        label: "Tube Kick",
        short: "Kick",
        about: "A tube kick drum: the synth's reactor oscillator, a pitch sweep and a decaying \
            tube VCA",
        group: Group::Drums,
        circuit: "tube_kick",
        panel: None,
        ahead_s: AHEAD_S,
        quality: Quality::Draft2x,
        cores: Some("ja"),
        mod_wheel: Some("depth"),
        gate: Some("gate"),
        velocity: None,
        pitch: None,
        own_oscillator: true,
        key: None,
        pitch2: None,
        coupling: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
        // Three threads: the trigger, the envelopes and the VCA (with the keys) | the
        // oscillator and its pitch driver | the supplies.
        partition: Some(&["oscillator", "pitch", "|", "power supply", "bias supply"]),
    },
    Device {
        id: "saw_884",
        label: "Gas-Tube Sawtooth",
        short: "884 saw",
        about: "A tube synth prototype: the 884 thyratron sawtooth alone (now the synth's SAW)",
        group: Group::Retired,
        circuit: "saw_884",
        panel: None,
        ahead_s: AHEAD_S,
        // The 884 as its event kernels (technique K: the draft's `events`), whose tables
        // step at 3.072 MHz: a whole 32 per step at the draft's 96 kHz (HYBRID_PHYSICS_PLAN.md
        // H4).
        quality: Quality::Draft2x,
        cores: None,
        mod_wheel: None,
        gate: Some("gate"),
        velocity: None,
        pitch: Some(Pitch {
            control: "pitch",
            tuning: SAW_884_TUNING,
            range: None,
        }),
        own_oscillator: false,
        key: None,
        pitch2: None,
        coupling: Some("hold"),
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
        // Two threads: the VCA | the rest (the oscillator, the keys and the envelope: control
        // inputs stay in the first part). The cuts are the VCA's grids (`ga`, `gt`), and the
        // saw's edge crosses at `ga`: extrapolated it was doubled for a sample (peaks 49 V
        // against 34), held it is the one solve's.
        partition: Some(&["vca"]),
    },
    Device {
        id: "plate_reverb",
        label: "EMT 140 Plate Reverb",
        short: "EMT 140",
        about: "An EMT 140-sized steel plate with tube drive and pickup amplifiers",
        group: Group::Reverb,
        circuit: "plate_reverb",
        panel: Some(&["drive", "decay_500hz_s", "return_level", "stereo"]),
        ahead_s: AHEAD_S,
        quality: Quality::Draft1x,
        cores: None,
        mod_wheel: None,
        gate: None,
        velocity: None,
        pitch: None,
        own_oscillator: false,
        key: None,
        pitch2: None,
        coupling: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
        partition: None,
    },
    Device {
        id: "ampex_351_echo",
        label: "Ampex 351 Tape Echo",
        short: "351 echo",
        about: "Slapback from an Ampex 351 tape machine through a console's send and repeat",
        group: Group::Delay,
        circuit: "ampex_351_echo",
        panel: Some(&[
            "drive",
            "send",
            "repeat",
            "capstan_hz",
            "speed",
            "equalization",
            "bias_adjust_f",
        ]),
        ahead_s: AHEAD_S,
        // Live, the tape plays its reduction (an events build: DELAY_PLAN.md, "The reduced
        // medium"); production prints the literal machine.
        quality: Quality::Draft1x,
        cores: None,
        mod_wheel: None,
        gate: None,
        velocity: None,
        pitch: None,
        own_oscillator: false,
        key: None,
        pitch2: None,
        // Cut at the medium (the tape senses its record head a sample late), held across
        // the cut: at full DRIVE the saturating record side's Newton work splits from the
        // repro side's (0.55x real time, p95 1.25; one thread 0.85x, p95 1.95; at the
        // default DRIVE 0.50x, p95 1.35 against 0.55x, 0.80: DELAY_PLAN.md, DRIVE).
        coupling: Some("hold"),
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
        partition: Some(&[
            "heads and tape",
            "reproduce amplifier",
            "output",
            "|",
            "power supply",
        ]),
    },
    Device {
        id: "ampex_351_2_echo",
        label: "Ampex 351-2 Ping-Pong Echo",
        short: "351-2 echo",
        about: "Stereo ping-pong echo: an Ampex 351-2's two tracks on one tape, the console \
            crossed",
        group: Group::Delay,
        circuit: "ampex_351_2_echo",
        panel: Some(&[
            "drive",
            "send",
            "repeat",
            "capstan_hz",
            "speed",
            "equalization",
            "bias_adjust_f",
        ]),
        ahead_s: AHEAD_S,
        // Live, its tapes play their reduction (an events build), as the 351 echo's.
        quality: Quality::Draft1x,
        cores: None,
        mod_wheel: None,
        gate: None,
        velocity: None,
        pitch: None,
        own_oscillator: false,
        key: None,
        pitch2: None,
        // Held across the cuts: extrapolated, the crossed slap through each part's input
        // bus kept the record side's Newton from contracting (13.6 iterations a sample
        // against 3.4; 1.8x real time against 0.55x; DELAY_PLAN.md, "PING-PONG").
        coupling: Some("hold"),
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
        // Cut at the media: both record sides with the input, each channel's tape, repro
        // and output on a thread of its own (a tape senses its record head a sample late:
        // partition.rs), the supplies and the capstan's last.
        partition: Some(&[
            "heads and tape",
            "reproduce amplifier",
            "output",
            "|",
            "heads and tape (right)",
            "reproduce amplifier (right)",
            "output (right)",
            "|",
            "power supply",
            "power supply (right)",
            "capstan",
        ]),
    },
    Device {
        id: "telefunken_v76",
        label: "Telefunken V76 Mic Preamp",
        short: "V76",
        about: "Telefunken V76 tube microphone preamplifier with its bass and treble cuts",
        group: Group::Amps,
        circuit: "telefunken_v76",
        panel: Some(&["gain_db", "bass_cut", "treble_cut"]),
        ahead_s: AHEAD_S,
        // Four pentodes, three JA cores and a selenium supply (B10).
        quality: Quality::Draft1x,
        cores: None,
        mod_wheel: None,
        gate: None,
        velocity: None,
        pitch: None,
        own_oscillator: false,
        key: None,
        // The supply on a thread of its own, coupled through its rails (as the 670's).
        partition: Some(&["power supply"]),
        coupling: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
        pitch2: None,
    },
    Device {
        id: "fairchild_670_keyed",
        label: "Fairchild 670 Compressor (sidechain)",
        short: "670",
        about: "The Fairchild 670 with a key input: another track's audio drives its gain \
            reduction",
        group: Group::Dynamics,
        circuit: "fairchild_670_keyed",
        panel: Some(&[
            "key_mode",
            "key_depth",
            "input_atten_db",
            "ac_threshold",
            "time_constant",
            "dc_threshold",
        ]),
        // The 670's (above).
        ahead_s: 0.25,
        quality: Quality::Draft1x,
        cores: None,
        mod_wheel: None,
        gate: None,
        velocity: None,
        pitch: None,
        own_oscillator: false,
        key: Some("key"),
        pitch2: None,
        coupling: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
        partition: None,
    },
    Device {
        id: "sideman_bd",
        label: "Wurlitzer Side Man Kick",
        short: "Side Man",
        about: "The Wurlitzer Side Man drum machine's bass drum (1960): a ringing 12AX7 \
            oscillator struck by its key line",
        group: Group::Drums,
        circuit: "sideman_bd",
        panel: None,
        ahead_s: AHEAD_S,
        // One 12AX7 section ringing and the 6AV6 preamp: production runs about real time.
        quality: Quality::Draft2x,
        cores: None,
        // The mod wheel turns R106, the ring (DRUM_PLAN.md D2a).
        mod_wheel: Some("ring"),
        gate: Some("gate"),
        velocity: None,
        pitch: None,
        // The keys ground its key line (K1), as the commutator does: it makes its own sound.
        own_oscillator: true,
        key: None,
        pitch2: None,
        coupling: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
        partition: None,
    },
    Device {
        id: "rhodes_stage_5e3",
        label: "Rhodes Stage Piano",
        short: "Rhodes",
        about: "A Rhodes Mark I Stage 73 electric piano played into a Fender 5E3 Deluxe",
        group: Group::Instruments,
        circuit: "rhodes_stage_5e3",
        panel: None,
        ahead_s: 0.25,
        // The 5E3's (hard clipped, it aliases at draft-1x).
        quality: Quality::Draft2x,
        cores: None,
        mod_wheel: None,
        gate: None,
        velocity: None,
        pitch: None,
        // The keys strike the harp (note events, `Live::process_notes`): no test oscillator.
        own_oscillator: true,
        key: None,
        pitch2: None,
        coupling: None,
        partition: None,
        // The user's choice (2026-11-04, RHODES_PLAN.md RH3): live without the P12R's
        // readout. Full scale: the 5E3's largest swing at the speaker, 18.5-19.3 V peak
        // clipping hard (all 73 keys at velocity 127, volume 1, draft), rounded up (60 V,
        // its full scale before C3, left it 10 dB down at its loudest).
        live_speaker_v: Some(20.0),
        newton: None,
        method: None,
        live_circuit: None,
    },
    Device {
        id: "rhodes_suitcase",
        label: "Rhodes Suitcase Piano",
        short: "Suitcase",
        about: "A Rhodes Mark I Suitcase 73 (1978): the harp into the 100 W preamp, its \
            LED / photocell vibrato panning left and right, and the dual 50 W power amp on \
            its mains supply driving the 12-inch speakers",
        group: Group::Instruments,
        circuit: "rhodes_suitcase_100w",
        // The preamp's front panel (ACCESSORY IN stays empty: the harp plays), then the
        // instrument's imperfection and the keys' sympathy through the tone bar rail
        // (docs/RHODES_IMPERFECTION_PLAN.md: a change is another instrument, so the stream
        // restarts).
        panel: Some(&[
            "volume",
            "bass",
            "treble",
            "vibrato",
            "speed",
            "intensity",
            "imp_amount",
            "imp_unit",
            "sympathy",
            "sympathy_amount",
        ]),
        ahead_s: 0.25,
        // The harp's voices step at 96 kHz (its rate_hz), as the Stage's.
        quality: Quality::Draft2x,
        cores: None,
        mod_wheel: None,
        gate: None,
        velocity: None,
        pitch: None,
        // The keys strike the harp (note events): no test oscillator.
        own_oscillator: true,
        key: None,
        pitch2: None,
        coupling: None,
        // The preamp (the first partition: the harp, the pan network, the oscillator), then
        // the speakers, each channel's output amp with its power amp, and the mains supply,
        // each on a thread: the cuts are at the output op-amps' inverting inputs (a virtual
        // ground: stable at a sample's lag), at the amps' outputs (a stiff driver into 16
        // ohm) and across the rails (docs/RHODES_PLAN.md "The Suitcase").
        partition: Some(&[
            "speakers A",
            "speakers B",
            "|",
            "output amp A",
            "power amp A",
            "|",
            "output amp B",
            "power amp B",
            "|",
            "mains supply",
        ]),
        // Live without the speakers' readout (as the Stage's): each channel's front
        // speaker's terminal voltage, about half the amp's swing (24.5 V peak at clipping
        // over two drivers in series), full scale 14 V.
        live_speaker_v: Some(14.0),
        newton: Some((4e-3, 4e-2)),
        method: None,
        live_circuit: None,
    },
    Device {
        id: "wurlitzer_200a",
        label: "Wurlitzer 200A",
        short: "Wurlitzer",
        about: "A Wurlitzer 200A electric piano: 64 steel reeds struck by felt hammers, read \
            by the electrostatic comb pickup at +150 V, its transistor preamp with the LED / \
            photocell vibrato, the AUX OUTPUT jack and the power amplifier",
        group: Group::Instruments,
        // The reeds are circuitsim's medium (docs/WURLITZER_PLAN.md WZ4), pushing their
        // current into the plate; the rest is the 200A's own circuit.
        circuit: "wurlitzer_200a_live",
        // The 200A's two knobs, then OUTPUT (AUX OUT or the speaker terminals, a readout of
        // each: WZ5's speakers later).
        panel: Some(&["volume", "vibrato", "speakers"]),
        ahead_s: 0.25,
        // The reeds' voices at 2 x 96 kHz, as the reference's (their rate_hz).
        quality: Quality::Draft2x,
        cores: None,
        mod_wheel: None,
        gate: None,
        velocity: None,
        pitch: None,
        // The keys strike the reeds (note events, `Live::process_notes`): no test
        // oscillator.
        own_oscillator: true,
        key: None,
        pitch2: None,
        coupling: None,
        partition: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
    },
    Device {
        id: "clavinet_d6",
        label: "Hohner Clavinet D6",
        short: "Clavinet",
        about: "A Hohner Clavinet D6: its strings struck and held by the tangents, its two \
            bar pickups, the pickup and tone rockers and its transistor amp",
        group: Group::Instruments,
        circuit: "clavinet_d6_live",
        // The rockers (pickups A/B x C/D as one selector; SOFT, MEDIUM, TREBLE, BRILLIANT)
        // and the volume; then the instrument's wear (docs/CLAVINET_PLAN.md, "Variation and
        // wear": a change is another instrument, so the stream restarts and its strikes are
        // recorded again in the background).
        panel: Some(&[
            "pickup_select",
            "soft",
            "medium",
            "treble",
            "brilliant",
            "volume",
            "wear_unit",
            "wear_age",
            "wear_tuning",
            "wear_strings",
            "wear_tangents",
            "wear_yarn",
            "wear_pickups",
        ]),
        ahead_s: 0.25,
        // As the Rhodes (docs/CLAVINET_PLAN.md CL3): the strings at the 96 kHz step.
        quality: Quality::Draft2x,
        cores: None,
        mod_wheel: None,
        gate: None,
        velocity: None,
        pitch: None,
        // The keys strike the strings (note events, `Live::process_notes`; channel pressure
        // presses the held keys harder: their pitch bends up): no test oscillator.
        own_oscillator: true,
        key: None,
        pitch2: None,
        coupling: None,
        partition: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
    },
    Device {
        id: "novachord",
        label: "Hammond Novachord",
        short: "Novachord",
        about: "A Hammond Novachord (1939): twelve tube oscillators with their vibrato reeds, \
            sixty dividers and seventy-two keyed control tubes, the tone controls, the \
            preamplifier with its expression condenser and the 2A3 power amplifier",
        group: Group::Instruments,
        // The live tier (docs/NOVACHORD_PLAN.md NV4): the dividers and keys as circuitsim's
        // keys medium.
        circuit: "novachord_live",
        // The front panel: ATTACK, the six tone tabs, BRIGHT-MELLOW, BALANCER, the vibrato,
        // VOLUME; the swell pedal (the mod wheel, reversed: WHEEL_REVERSED); the amplifier
        // or the line.
        panel: Some(&[
            "attack",
            "deep",
            "res1",
            "res2",
            "res3",
            "brilliant",
            "full",
            "mellow",
            "balancer",
            "normal_vibrato",
            "small_vibrato",
            "volume",
            "expression_c_f",
            "amp",
            // The unit's wear (NOVACHORD_PLAN.md "Less perfect"): 0 the compiled keys.
            "wear_unit",
            "wear_tuning_cents",
            "wear_parts",
            "wear_emission",
            "wear_grid_v",
            "wear_drift_cents",
            "wear_drift_tau_s",
            // The line into the amplifier's power transformer (AMP on: Fig. 22's supply).
            "mains_v_rms",
        ]),
        ahead_s: 0.25,
        // Draft at 96 kHz, as the reference's renders and the keys' tables.
        quality: Quality::Draft2x,
        cores: None,
        mod_wheel: Some("expression_c_f"),
        gate: None,
        velocity: None,
        pitch: None,
        // The keys play the medium (note events, `Live::process_notes`; the sustain pedal
        // lifts every key's spring 1): no test oscillator.
        own_oscillator: true,
        key: None,
        pitch2: None,
        coupling: None,
        // scripts/make_novachord.py's live_partition(): the keys' medium (its oscillators,
        // dividers and keys) and the vibrato grids it senses in the first part; the control
        // box, amplifiers and keying network; the rails and reeds. AMP is off by default live
        // (the amplifier doesn't fit; a take renders with it on).
        partition: Some(&[
            "control box",
            "preamplifier",
            "power amplifier",
            "keying",
            "|",
            "supply",
            "vibrato bias",
            "vibrato reed 0",
            "vibrato reed 1",
            "vibrato reed 2",
            "vibrato reed 3",
            "vibrato reed 4",
            "vibrato reed 5",
        ]),
        // Live without the two speakers' readout (as the Rhodes): `out` their voice coils'
        // voltage.
        live_speaker_v: Some(NOVACHORD_SPEAKER_V),
        newton: None,
        method: Some("trap"),
        live_circuit: None,
    },
    Device {
        id: "nickel_organ",
        label: "Nickel Organ",
        short: "Nickel",
        about: "An invented magnetostrictive bar organ: 61 brass bars, each with a nickel \
            strip at its root in a coil, driven and heard by that coil through its own tube \
            loop with a lamp as its AGC",
        group: Group::Instruments,
        // The keys are circuitsim's medium (docs/NICKEL_ORGAN_DEVICE_PLAN.md): each key one
        // coupled system at 192 kHz, on worker threads; the circuit is the line.
        circuit: "nickel_organ",
        panel: Some(&["sustain", "polarize"]),
        ahead_s: 0.25,
        // At 96 kHz the keys' line out is the reference's own sample (voice.py), no
        // decimation filter.
        quality: Quality::Draft2x,
        cores: None,
        mod_wheel: None,
        gate: None,
        velocity: None,
        pitch: None,
        // The keys strike the bars (note events, `Live::process_notes`): no test oscillator.
        own_oscillator: true,
        key: None,
        pitch2: None,
        coupling: None,
        partition: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
    },
    Device {
        id: "rosin_wheel",
        label: "Rosin Wheel Organ",
        short: "Rosin",
        about: "An invented bowed-bar organ: tuned steel bars that each key presses onto a \
            rosined wheel (velocity and aftertouch are the press, the mod wheel the wheel's \
            speed), read by magnetic pickups through tuned tubes",
        group: Group::Instruments,
        // The keys are circuitsim's invented-keys medium (docs/INVENTED_LIVE_PLAN.md IL1):
        // each bar a handful of modes and one friction contact at 96 kHz.
        circuit: "rosin_wheel",
        panel: Some(&["wheel", "resonator", "touch", "limit"]),
        ahead_s: 0.25,
        quality: Quality::Draft2x,
        cores: None,
        mod_wheel: Some("wheel"),
        gate: None,
        velocity: None,
        pitch: None,
        // The keys press the bars (note events, `Live::process_notes`): no test oscillator.
        own_oscillator: true,
        key: None,
        pitch2: None,
        coupling: None,
        partition: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
    },
    Device {
        id: "buzz_zither",
        label: "Buzz Zither",
        short: "Zither",
        about: "An invented keyed zither: steel strings plucked over curved jawari bridges             (the tanpura's buzz; velocity is the pluck, the mod wheel the bridge's curve), and             under the sustain pedal a cam plucking a tanpura's four drone strings",
        group: Group::Instruments,
        // The keys are circuitsim's invented-keys medium (docs/INVENTED_LIVE_PLAN.md IL2):
        // each string a finite-difference grid with the bridge's contact at 96 kHz.
        circuit: "buzz_zither",
        panel: Some(&["jawari", "pluck", "drone", "drone_tonic"]),
        ahead_s: 0.25,
        quality: Quality::Draft2x,
        cores: None,
        mod_wheel: Some("jawari"),
        gate: None,
        velocity: None,
        pitch: None,
        // The keys pluck the strings (note events, `Live::process_notes`): no test oscillator.
        own_oscillator: true,
        key: None,
        pitch2: None,
        coupling: None,
        partition: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
    },
    Device {
        id: "rijke_organ",
        label: "Rijke Organ",
        short: "Rijke",
        about: "An invented organ of pipes sung by heat: each key heats a gauze a quarter of \
            the way up its pipe (velocity and aftertouch are the heater's power, the mod wheel \
            HEAT); the gauze's thermal lag blooms the attack, and a pipe starts suddenly and \
            holds below its start",
        group: Group::Instruments,
        // The keys are circuitsim's invented-keys medium (docs/INVENTED_LIVE_PLAN.md IL3):
        // each pipe eight Galerkin modes and King's law with a lag at 96 kHz.
        circuit: "rijke_organ",
        panel: Some(&["heat", "gauze", "breath"]),
        ahead_s: 0.25,
        quality: Quality::Draft2x,
        cores: None,
        mod_wheel: Some("heat"),
        gate: None,
        velocity: None,
        pitch: None,
        // The keys heat the gauzes (note events, `Live::process_notes`): no test oscillator.
        own_oscillator: true,
        key: None,
        pitch2: None,
        coupling: None,
        partition: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
    },
    Device {
        id: "aeolian_keyboard",
        label: "Aeolian Keyboard",
        short: "Aeolian",
        about: "An invented keyboard of gut strings sung by the wind: each key opens a slot under \
            its string over a wind chest (velocity is the opening, the mod wheel the wind's speed, \
            which picks the harmonic the strings lock to)",
        group: Group::Instruments,
        // The keys are circuitsim's invented-keys medium (docs/INVENTED_LIVE_PLAN.md IL4):
        // each string's modes and six wake oscillators along its slot at 96 kHz.
        circuit: "aeolian_keyboard",
        panel: Some(&["wind", "gust"]),
        ahead_s: 0.25,
        quality: Quality::Draft2x,
        cores: None,
        mod_wheel: Some("wind"),
        gate: None,
        velocity: None,
        pitch: None,
        // The keys open the slots (note events, `Live::process_notes`): no test oscillator.
        own_oscillator: true,
        key: None,
        pitch2: None,
        coupling: None,
        partition: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
    },
    Device {
        id: "bubble_organ",
        label: "Bubble Organ",
        short: "Bubbles",
        about: "An invented organ of air bubbles in water: each key opens air to its own nozzle \
            in a tank, read by a hydrophone (struck, one bubble; held, a stream; velocity and \
            aftertouch are the air flow, which bends the notes flat; the mod wheel FLOW)",
        group: Group::Instruments,
        // The keys are circuitsim's invented-keys medium (docs/INVENTED_LIVE_PLAN.md IL5):
        // each nozzle's bubbles in closed form at 96 kHz.
        circuit: "bubble_organ",
        panel: Some(&["held", "flow", "rate", "depth"]),
        ahead_s: 0.25,
        quality: Quality::Draft2x,
        cores: None,
        mod_wheel: Some("flow"),
        gate: None,
        velocity: None,
        pitch: None,
        // The keys open the nozzles (note events, `Live::process_notes`): no test oscillator.
        own_oscillator: true,
        key: None,
        pitch2: None,
        coupling: None,
        partition: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
    },
    Device {
        id: "siren_organ",
        label: "Siren Organ",
        short: "Siren",
        about: "An invented organ of sirens: one motor turns a ring of holes per key, chopping             one bellows' wind, so the keyboard is the harmonic series and every chord is just;             each open ring drags the shaft (every pitch sags together) and draws on the wind             (velocity opens the valve; the mod wheel the shaft's SPEED, the siren's glide)",
        group: Group::Instruments,
        // The keys are circuitsim's invented-keys medium (docs/INVENTED_LIVE_PLAN.md IL6):
        // the shaft and the bellows stepped per chunk, then each ring at 96 kHz.
        circuit: "siren_organ",
        panel: Some(&["speed", "stop", "wind", "motor"]),
        ahead_s: 0.25,
        quality: Quality::Draft2x,
        cores: None,
        mod_wheel: Some("speed"),
        gate: None,
        velocity: None,
        pitch: None,
        // The keys open the valves (note events, `Live::process_notes`): no test oscillator.
        own_oscillator: true,
        key: None,
        pitch2: None,
        coupling: None,
        partition: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
    },
    Device {
        id: "arc_organ",
        label: "Arc Organ",
        short: "Arc",
        about: "An invented organ on Duddell's singing arc: a carbon arc on 110 V DC whose \
            negative resistance sustains a tank across it, a condenser per key; the arc is its \
            own loudspeaker (its heat swings the air). Monophonic, raw and whistling; CURRENT \
            and ARC GAP pull its pitch, SPEAK (the mod wheel) from a slow pure sine to bright",
        group: Group::Instruments,
        // A circuit (docs/INVENTED_LIVE_PLAN.md IL7): the arc device kind, its tank closed by
        // the key's contact, the key's condenser a value updated in place
        // (panel::KEYED_VALUES).
        circuit: "arc_organ",
        panel: Some(&["current", "speak", "arc_gap_mm", "tune", "hiss"]),
        ahead_s: AHEAD_S,
        quality: Quality::Draft2x,
        cores: None,
        mod_wheel: Some("speak"),
        gate: Some("gate"),
        velocity: None,
        pitch: None,
        own_oscillator: true,
        key: None,
        pitch2: None,
        coupling: None,
        partition: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
    },
    Device {
        id: "victorian_voice",
        label: "Victorian Synth (1881)",
        short: "Victorian",
        about: "An invented synthesizer from parts made by 1881: Gray's self-interrupting             reeds chopping a line of Leclanche cells through carbon under the keys, an             induction coil on an iron ring, a saturable reactor on Ewing's soft iron, a carbon relay and             Siemens' moving coil on a parchment cone in an oak cabinet",
        group: Group::Instruments,
        // The reeds are circuitsim's medium (docs/VICTORIAN_SYNTH_PLAN.md): each key's reed,
        // magnet, contacts and carbon at 768 kHz; the cells, iron and relay are the circuit.
        circuit: "victorian_voice",
        panel: Some(&["cutoff"]),
        ahead_s: 0.25,
        quality: Quality::Draft2x,
        // The reactor's sound is its iron (CUTOFF saturates it): JA cores live.
        cores: Some("ja"),
        mod_wheel: Some("cutoff"),
        gate: None,
        velocity: None,
        pitch: None,
        // The keys press the carbon and set the reeds going (note events,
        // `Live::process_notes`): no test oscillator.
        own_oscillator: true,
        key: None,
        pitch2: None,
        coupling: None,
        // Two threads: the keys, batteries, induction coil and reactor | the relay, the
        // loud-speaking end and its field battery, cut at the filter's condenser (f1, held in
        // the relay's part).
        partition: Some(&["relay", "relay battery", "field battery"]),
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
    },
    Device {
        id: "foil_reverb",
        label: "EMT 240 Gold Foil Reverb",
        short: "EMT 240",
        about: "An EMT 240's gold foil with tube drive and pickup amplifiers",
        group: Group::Reverb,
        circuit: "foil_reverb",
        panel: Some(&["drive", "decay_500hz_s", "return_level", "stereo"]),
        ahead_s: AHEAD_S,
        quality: Quality::Draft1x,
        cores: None,
        mod_wheel: None,
        gate: None,
        velocity: None,
        pitch: None,
        own_oscillator: false,
        key: None,
        pitch2: None,
        coupling: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
        partition: None,
    },
    Device {
        id: "fender_6g15",
        label: "Fender 6G15 Spring Reverb",
        short: "6G15",
        about: "Fender's 6G15 outboard tube spring reverb with an Accutronics tank",
        group: Group::Reverb,
        circuit: "fender_6g15",
        panel: Some(&["dwell", "tone", "mixer", "stereo"]),
        ahead_s: AHEAD_S,
        quality: Quality::Draft1x,
        cores: None,
        mod_wheel: None,
        gate: None,
        velocity: None,
        pitch: None,
        own_oscillator: false,
        key: None,
        pitch2: None,
        coupling: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
        partition: None,
    },
    Device {
        id: "univibe",
        label: "Shin-ei Uni-Vibe",
        short: "Uni-Vibe",
        about: "The lamp-and-photocell phase shifter: a tungsten bulb swept by its LFO             lights four CdS cells, one per phase-splitter stage (CHORUS / VIBRATO)",
        group: Group::Modulation,
        circuit: "univibe",
        panel: Some(&["speed", "intensity", "mode", "cancel", "volume"]),
        ahead_s: AHEAD_S,
        quality: Quality::Draft1x,
        cores: None,
        mod_wheel: None,
        gate: None,
        velocity: None,
        pitch: None,
        own_oscillator: false,
        key: None,
        pitch2: None,
        coupling: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
        // The LFO, the lamp and the rails on a thread of their own: the cells sense the
        // lamp's thermal node (a 1 F capacitor's) and the rail a sample late.
        partition: Some(&["lfo", "lamp", "rails"]),
    },
    Device {
        id: "ssl_bus_comp",
        label: "SSL Bus Compressor (sidechain)",
        short: "SSL",
        about: "The SSL 4000 E / G mix-bus compressor (cards 82E26 / 82E27): dbx 202C VCAs \
            from discrete Blackmer cells, a KEY input that keeps its ratio",
        group: Group::Dynamics,
        circuit: "ssl_bus_comp",
        panel: Some(&[
            "key_mode",
            "threshold",
            "ratio",
            "attack",
            "release",
            "makeup",
            "comp_in",
        ]),
        ahead_s: AHEAD_S,
        quality: Quality::Draft1x,
        cores: None,
        mod_wheel: None,
        gate: None,
        velocity: None,
        pitch: None,
        own_oscillator: false,
        key: Some("key"),
        pitch2: None,
        coupling: None,
        live_speaker_v: None,
        partition: None,
        newton: Some((1e-5, 1e-5)),
        method: None,
        live_circuit: None,
    },
    Device {
        id: "urei_1176",
        label: "UREI 1176LN (FET limiter)",
        short: "1176",
        about: "The UREI 1176LN of the D / E era: a FET as the voltage-variable resistor, \
            the LN circuit, the class-A output, four ratios; a feedback limiter",
        group: Group::Dynamics,
        circuit: "urei_1176",
        panel: Some(&[
            "input_atten_db",
            "output",
            "attack",
            "release",
            "ratio",
            "attack_off",
        ]),
        ahead_s: AHEAD_S,
        quality: Quality::Draft1x,
        cores: None,
        mod_wheel: None,
        gate: None,
        velocity: None,
        pitch: None,
        own_oscillator: false,
        key: None,
        pitch2: None,
        coupling: None,
        live_speaker_v: None,
        partition: None,
        // The LN circuit nulls the FET's distortion: the draft's 1 mV Newton reads ten
        // times the THD at 10 dB of gain reduction (DEVICE_BUILDER_PLAN.md B12).
        newton: Some((1e-5, 1e-5)),
        method: None,
        live_circuit: None,
    },
    Device {
        id: "minimoog_filter_board",
        label: "Minimoog Filter + VCA",
        short: "Moog VCF+VCA",
        about: "The Minimoog Model D's filter board No. 4: the transistor ladder filter into \
            the VCA, the test oscillator into it, the keys on its keyboard input and their \
            gate on the contour input (docs/MINIMOOG_PLAN.md)",
        group: Group::Instruments,
        circuit: "minimoog_filter_board",
        panel: Some(&["cutoff", "emphasis", "kb1", "kb2"]),
        ahead_s: AHEAD_S,
        quality: Quality::Draft1x,
        cores: None,
        mod_wheel: Some("cutoff"),
        gate: Some("contour"),
        velocity: None,
        pitch: None,
        own_oscillator: false,
        key: None,
        pitch2: None,
        // A key's gate steps Q18's current (the contour, 0 -> 5 V) across the cut in one
        // sample: extrapolated, it overshoots and Newton fails in the VCA; held, it is
        // -52..-57 dB from the one solve (with the cut's one sample of lag removed).
        coupling: Some("hold"),
        live_speaker_v: None,
        // The VCA on a thread of its own, joined to the filter at Q18's collector and Q16's
        // base (one sample late through R2 82K / C6): 1.22x real time as one solve.
        partition: Some(&["vca"]),
        // The expo converter's current is exp(V / Vt): the draft's 1 mV Newton would be a
        // 4 % cutoff error, as in the SSL's log-domain cells.
        newton: Some((1e-5, 1e-5)),
        method: None,
        live_circuit: None,
    },
    Device {
        id: "minimoog_vco",
        label: "Minimoog Oscillator 1 (board No. 1)",
        short: "Moog osc 1",
        about: "The Model D's oscillator 1 from its schematic: the primary summer and its own \
            summer, the uA726 expo converter, the sawtooth core with its reset and the \
            rectangle's comparator as event kernels generated from a 12.288 MHz reference, the \
            triangle and rectangle shapers, the RANGE ladder; the keys on the keyboard \
            circuit's output; out the sawtooth (docs/MINIMOOG_PLAN.md, MM3)",
        group: Group::Instruments,
        circuit: "minimoog_vco",
        panel: Some(&["osc_range", "tune", "bend", "pw_v"]),
        ahead_s: AHEAD_S,
        // The reset's event tables are for whole numbers of 12.288 MHz samples a step: the
        // draft's 96 kHz (reports/minimoog/vco/README.md: within 0.6 cents of the reference).
        quality: Quality::Draft2x,
        cores: None,
        mod_wheel: None,
        gate: None,
        velocity: None,
        pitch: None,
        // it drones: the keys set its pitch (the `key` string), the test oscillator stays off
        own_oscillator: true,
        key: None,
        pitch2: None,
        coupling: None,
        live_speaker_v: None,
        partition: None,
        // The kernels predict the reset from the sensed ramp (23 mV a sample at 440 Hz): the
        // draft's 10 mV put tens of cents of error on it and broke the triangle's fold.
        newton: Some((1e-3, 1e-3)),
        method: None,
        live_circuit: None,
    },
    Device {
        id: "minimoog_voice",
        label: "Minimoog Voice (three oscillators, mixer, VCF, VCA, contours)",
        short: "Moog voice",
        about: "The Model D from its schematics: board No. 1's three oscillators (the uA726 \
            expo converters, the sawtooth cores' resets and rectangles as event kernels, OSC 3 \
            CONTROL, the -5 V RANGE ladder and board 6's buffers), the mixer (three \
            oscillators, NOISE white / pink from board 3's avalanche junction, EXTERNAL INPUT \
            through board 4's pre-amp), the ladder filter and VCA, the two contour generators \
            and the keyboard circuit (docs/MINIMOOG_PLAN.md, MM5). A source with its ON or \
            LEVEL down isn't simulated (nothing of it is heard): turning one up from 0, or a \
            mixer switch, OSC MOD or FILTER MOD flipped, restarts the sound",
        group: Group::Instruments,
        circuit: "minimoog_voice",
        panel: Some(&[
            "tune",
            "osc1_range",
            "osc1_wave",
            "osc2_range",
            "osc2_freq",
            "osc2_wave",
            "osc3_range",
            "osc3_freq",
            "osc3_wave",
            "osc3_control",
            "osc1_level",
            "osc1_on",
            "osc2_level",
            "osc2_on",
            "osc3_level",
            "osc3_on",
            "noise_level",
            "noise_color",
            "noise_on",
            "ext_level",
            "ext_on",
            "mod_mix",
            "osc_mod",
            "filter_mod",
            "cutoff",
            "emphasis",
            "kb1",
            "kb2",
            "amount",
            "lattack",
            "ldecay",
            "lsustain",
            "attack",
            "decay",
            "sustain",
            "decay_on",
            "glide",
            "glide_on",
        ]),
        ahead_s: AHEAD_S,
        // Draft-1x (48 kHz), oscillator 1 an island at 96 kHz behind an anti-alias FIR (its
        // sections' `substeps: 2`): the reset's and the rectangle's event kernels need 96 kHz
        // (at 48 kHz the top C ran at 6.26 kHz), and the whole voice at draft-2x ran ~1.6x real
        // time (the filter's part alone 1.55x).
        quality: Quality::Draft1x,
        cores: None,
        // the MODULATION wheel (the left-hand controller's: the modulation mix's amount)
        mod_wheel: Some("mod_amount"),
        gate: Some("gate"),
        velocity: None,
        pitch: None,
        // the Model D's own oscillator plays: the keys set its pitch through the keyboard
        // circuit, the test oscillator stays off
        own_oscillator: true,
        key: None,
        pitch2: None,
        // The gate reaches the VCA through the loudness contour now (rounded by the
        // generator, not one sample), but the cut at Q18's collector still sees fast edges at
        // minimum ATTACK: held, as the filter board's (extrapolated, the contour's own cut
        // diverged at the loudness peak detector).
        coupling: Some("hold"),
        live_speaker_v: None,
        // Eight threads: the panel (the mixer, the filter's control current, the trigger's
        // CR10 / R60, the keyboard's contacts, the external pre-amp, the oscillator board's
        // primary summer, -5 V reference and RANGE ladder, OSC 3 CONTROL: the control inputs'
        // and the audio input's nodes stay in the first part) | the ladder and its output amplifier on rails of their own (cut at Q28's
        // collector, a current, and at the mixer's bus through its 33K resistors) | the noise
        // generator and the modulation mix on rails of their own (met at the mixer's
        // resistors, at MOD MIX's pin 3, at R52 and at the primary
        // summer's R5 through OSC MOD's contacts) | the VCA
        // with the keyboard's S&H and glide and the oscillator board's primary summer (cut at
        // the pitch bar's tap resistance into C9, at R65 into C13 and at the keyboard's output
        // into KEYBOARD CONTROL's 300K / 150K and KBD PITCH's 102K) | the contour board, cut at
        // R60 into C7, at the contour outputs (p9 into R59, the filter contour into AMOUNT) and
        // at Q18's collector | each oscillator an island at 96 kHz (its sections' substeps; it
        // owns its waveforms), three threads. Eight in all with everything heard; a source
        // nobody hears isn't built (the circuit's `when`: an oscillator with its ON or LEVEL
        // down, the noise, the modulation mix with OSC MOD and FILTER MOD off), so its group
        // gets no thread: five at the default panel (one oscillator; docs/MINIMOOG_PLAN.md
        // "Real time"). Against the rest as one solve: scripts/minimoog_gate_check.py --voice
        // (docs/MINIMOOG_PLAN.md MM5). With the keyboard on a thread of its own the loudness
        // contour's attack ended early (MM4); beside the VCA it matches one solve. A contour
        // flip-flop's flip inside one step has two end points (which made the loudness attack
        // end with the filter's at some settings): LIVE_NUMERICS' hard steps halve it.
        partition: Some(&[
            "ladder",
            "output amplifier",
            "filter: rails",
            "|",
            "noise: rails",
            "noise: source",
            "noise: white",
            "noise: pink",
            "modulation mix",
            "panel: rails",
            "|",
            "vca",
            "keyboard: rails",
            "keyboard: sample and hold",
            "keyboard: glide",
            "|",
            "contour: rails",
            "contour: flip-flop",
            "contour: envelope",
            "contour: output",
            "contour: trigger switches",
            "contour: loudness flip-flop",
            "contour: loudness envelope",
            "contour: loudness output",
            "|",
            "osc 1: range",
            "osc 1: summer",
            "osc 1: expo",
            "osc 1: core",
            "osc 1: shapers",
            "osc 1: pulse width",
            "|",
            "osc 2: panel",
            "osc 2: range",
            "osc 2: summer",
            "osc 2: expo",
            "osc 2: core",
            "osc 2: shapers",
            "osc 2: pulse width",
            "|",
            "osc 3: panel",
            "osc 3: range",
            "osc 3: summer",
            "osc 3: expo",
            "osc 3: core",
            "osc 3: shapers",
            "osc 3: pulse width",
        ]),
        newton: Some((1e-5, 1e-5)),
        method: None,
        live_circuit: None,
    },
    Device {
        id: "ampex_351_insert",
        label: "Ampex 351 Tape Machine",
        short: "351 tape",
        about: "An Ampex 351 recording and playing back, line in to line out: tape \
            saturation, hiss, wow and flutter",
        group: Group::Tape,
        circuit: "ampex_351_insert",
        panel: Some(&[
            "record_level",
            "playback_level",
            "speed",
            "equalization",
            "bias_adjust_f",
        ]),
        ahead_s: AHEAD_S,
        // Live, the tape plays its reduction (an events build, the echo's live tier:
        // TAPE_SPEED_PLAN.md F2); production prints the literal machine. Heard live it
        // plays a head distance late (133 ms at 15 ips), as off a real machine's repro head;
        // a print is shifted back by it (`print::latency_s`). Draft-2x: draft-1x's 48 kHz
        // engine droops the top octave (-1.1 / -2.3 / -3.6 dB re the print at 10 / 12.5 /
        // 15 kHz, `scripts/tape_tier_study.py`; at 96 kHz within 0.3 dB) and spikes more
        // (`examples/load_profile.rs`, the drums, noise off: draft-2x 0.56x mean, 260 of
        // 3637 blocks over 1; draft-1x 0.49x, 863).
        quality: Quality::Draft2x,
        cores: None,
        mod_wheel: None,
        gate: None,
        velocity: None,
        pitch: None,
        own_oscillator: false,
        key: None,
        pitch2: None,
        // Cut at the medium, as the echo.
        coupling: Some("hold"),
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
        partition: Some(&[
            "heads and tape",
            "reproduce amplifier",
            "output",
            "|",
            "power supply",
        ]),
    },
    Device {
        id: "ampex_351_2_insert",
        label: "Ampex 351-2 Tape Machine (two-track)",
        short: "351-2 tape",
        about: "An Ampex 351-2 two-track for stereo tracks: each channel on its own track of \
            one tape, the flutter shared, the hiss each track's own",
        group: Group::Tape,
        circuit: "ampex_351_2_insert",
        panel: Some(&[
            "record_level",
            "playback_level",
            "speed",
            "equalization",
            "bias_adjust_f",
        ]),
        ahead_s: AHEAD_S,
        // As the 351 insert (its live tier, latency and load), on two-track heads; a stereo
        // track's right channel prints as the tape's second track (`Circuit::with_track`).
        quality: Quality::Draft2x,
        cores: None,
        mod_wheel: None,
        gate: None,
        velocity: None,
        pitch: None,
        own_oscillator: false,
        key: None,
        pitch2: None,
        coupling: Some("hold"),
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
        partition: Some(&[
            "heads and tape",
            "reproduce amplifier",
            "output",
            "|",
            "power supply",
        ]),
    },
    Device {
        id: "fairchild_670_stereo",
        label: "Fairchild 670 Stereo Compressor",
        short: "670 st",
        about: "The Fairchild 670 as built: both channels on one supply, LEFT-RIGHT or             LATERAL-VERTICAL (the sum and difference limited, as for cutting stereo discs)",
        group: Group::Dynamics,
        circuit: "fairchild_670_stereo",
        panel: Some(&[
            "mode",
            "input_atten_db",
            "ac_threshold",
            "time_constant",
            "dc_threshold",
            "input_atten_db_2",
            "ac_threshold_2",
            "time_constant_2",
            "dc_threshold_2",
        ]),
        // The 670's (above), for two channels' sidechains.
        ahead_s: 0.25,
        quality: Quality::Draft1x,
        cores: None,
        mod_wheel: None,
        gate: None,
        velocity: None,
        pitch: None,
        own_oscillator: false,
        key: None,
        pitch2: None,
        coupling: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
        partition: None,
    },
    Device {
        id: "fender_5e3_mods",
        label: "Fender Deluxe 5E3 with Mods",
        short: "5E3 mods",
        about: "The 5E3 with a bench's mods: VARIAC, RECTIFIER, V1 tube, BIAS, RESERVOIR and             jumpered inputs (scripts/make_fender_5e3_mods.py)",
        group: Group::Amps,
        circuit: "fender_5e3_mods",
        panel: None,
        ahead_s: 0.25,
        // As the stock 5E3 (its quality, its split).
        quality: Quality::Draft1x,
        cores: None,
        mod_wheel: None,
        gate: None,
        velocity: None,
        pitch: None,
        own_oscillator: false,
        key: None,
        pitch2: None,
        coupling: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
        partition: Some(&["SPK readout", "|", "power supply"]),
    },
    Device {
        id: "marshall_1987",
        label: "Marshall 1987 Lead 50 W (Plexi)",
        short: "Plexi",
        about: "A 1968-70 Marshall 1987 Lead 50 W: two EL34s into a closed 4 x 12 of Celestion             G12Ms (config/circuits/marshall_1987.yaml)",
        group: Group::Amps,
        circuit: "marshall_1987",
        panel: Some(&[
            "input_jack",
            "presence",
            "bass",
            "middle",
            "treble",
            "volume_bright",
            "volume_normal",
            "bias_adjust",
            "mains_v_rms",
        ]),
        ahead_s: 0.25,
        // As the 5E3: draft-1x for live play at a short buffer; prints at production.
        quality: Quality::Draft1x,
        cores: None,
        mod_wheel: None,
        gate: None,
        velocity: None,
        pitch: None,
        own_oscillator: false,
        key: None,
        pitch2: None,
        coupling: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
        // The supply (with the bias supply) on a thread of its own: its rails sit behind the
        // reservoir and filter capacitors; the closed box's readout is small (no delay line).
        partition: Some(&["power supply"]),
    },
    Device {
        id: "fender_5f1",
        label: "Fender 5F1 Champ",
        short: "Champ",
        about: "A late-1950s tweed Champ: one 12AX7, a single-ended 6V6GT, an 8 in speaker             (config/circuits/fender_5f1.yaml)",
        group: Group::Amps,
        circuit: "fender_5f1",
        panel: None,
        ahead_s: 0.25,
        // As the 5E3: draft-1x for live play, its speaker's back wave and its supply on
        // threads of their own (an open back: the readout's delay line).
        quality: Quality::Draft1x,
        cores: None,
        mod_wheel: None,
        gate: None,
        velocity: None,
        pitch: None,
        own_oscillator: false,
        key: None,
        pitch2: None,
        coupling: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
        partition: Some(&["SPK readout", "|", "power supply"]),
    },
    Device {
        id: "vox_ac30",
        label: "Vox AC30/6 Top Boost",
        short: "AC30",
        about: "A 1963-64 Vox AC30/6 with Top Boost: four EL84s, no feedback, into two Celestion             Alnico Blues (config/circuits/vox_ac30.yaml)",
        group: Group::Amps,
        circuit: "vox_ac30",
        panel: None,
        ahead_s: 0.25,
        // As the 5E3: draft-1x for live play, its speaker's back wave and its supply on
        // threads of their own (an open back: the readout's delay line).
        quality: Quality::Draft1x,
        cores: None,
        mod_wheel: None,
        gate: None,
        velocity: None,
        pitch: None,
        own_oscillator: false,
        key: None,
        pitch2: None,
        coupling: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
        partition: Some(&["SPK readout", "|", "power supply"]),
    },
    Device {
        id: "ibanez_ts808_fender_5e3",
        label: "Tube Screamer into the 5E3",
        short: "TS808 > 5E3",
        about: "An Ibanez TS808 Tube Screamer into the Fender 5E3 Deluxe, one netlist (scripts/make_pedal_rig.py)",
        group: Group::Amps,
        circuit: "ibanez_ts808_fender_5e3",
        panel: None,
        ahead_s: 0.25,
        // As its amp (its quality and split); the pedal in the amp's solve.
        quality: Quality::Draft1x,
        cores: None,
        mod_wheel: None,
        gate: None,
        velocity: None,
        pitch: None,
        own_oscillator: false,
        key: None,
        pitch2: None,
        coupling: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
        partition: Some(&["SPK readout", "|", "power supply"]),
    },
    Device {
        id: "ibanez_ts808_marshall_1987",
        label: "Tube Screamer into the Plexi",
        short: "TS808 > Plexi",
        about: "An Ibanez TS808 Tube Screamer into the Marshall 1987 Lead 50 W, one netlist",
        group: Group::Amps,
        circuit: "ibanez_ts808_marshall_1987",
        panel: None,
        ahead_s: 0.25,
        // As its amp (its quality and split); the pedal in the amp's solve.
        quality: Quality::Draft1x,
        cores: None,
        mod_wheel: None,
        gate: None,
        velocity: None,
        pitch: None,
        own_oscillator: false,
        key: None,
        pitch2: None,
        coupling: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
        partition: Some(&["power supply"]),
    },
    Device {
        id: "fuzz_face_marshall_1987",
        label: "Fuzz Face into the Plexi",
        short: "Fuzz > Plexi",
        about: "A germanium Fuzz Face (and the guitar's pickup and volume) into the Marshall 1987, one netlist",
        group: Group::Amps,
        circuit: "fuzz_face_marshall_1987",
        panel: None,
        ahead_s: 0.25,
        // As its amp (its quality and split); the pedal in the amp's solve.
        quality: Quality::Draft1x,
        cores: None,
        mod_wheel: None,
        gate: None,
        velocity: None,
        pitch: None,
        own_oscillator: false,
        key: None,
        pitch2: None,
        coupling: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
        partition: Some(&["power supply"]),
    },
    Device {
        id: "fuzz_face_fender_5e3",
        label: "Fuzz Face into the 5E3",
        short: "Fuzz > 5E3",
        about: "A germanium Fuzz Face (and the guitar's pickup and volume) into the Fender 5E3, one netlist",
        group: Group::Amps,
        circuit: "fuzz_face_fender_5e3",
        panel: None,
        ahead_s: 0.25,
        // As its amp (its quality and split); the pedal in the amp's solve.
        quality: Quality::Draft1x,
        cores: None,
        mod_wheel: None,
        gate: None,
        velocity: None,
        pitch: None,
        own_oscillator: false,
        key: None,
        pitch2: None,
        coupling: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
        partition: Some(&["SPK readout", "|", "power supply"]),
    },
    Device {
        id: "pultec_hlf3c",
        label: "Pultec HLF-3C Program Filter",
        short: "HLF-3C",
        about: "Pultec HLF-3C passive high-pass and low-pass filter: constant-K LC sections in a 600 ohm line",
        group: Group::Eq,
        circuit: "pultec_hlf3c",
        panel: None,
        ahead_s: AHEAD_S,
        // A passive LC network, linear: a few states, no Newton (docs/EQ_PLAN.md EQ1).
        quality: Quality::Draft1x,
        cores: None,
        mod_wheel: None,
        gate: None,
        velocity: None,
        pitch: None,
        own_oscillator: false,
        key: None,
        pitch2: None,
        coupling: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
        partition: None,
    },
    Device {
        id: "pultec_meq5",
        label: "Pultec MEQ-5 Midrange EQ",
        short: "MEQ-5",
        about: "Pultec MEQ-5 passive midrange equalizer (low-mid peak, mid dip, high-mid peak) and the EQP-1A's tube make-up amplifier",
        group: Group::Eq,
        circuit: "pultec_meq5",
        panel: None,
        ahead_s: AHEAD_S,
        quality: Quality::Draft1x,
        cores: None,
        mod_wheel: None,
        gate: None,
        velocity: None,
        pitch: None,
        own_oscillator: false,
        key: None,
        pitch2: None,
        coupling: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: None,
        partition: None,
    },
    Device {
        id: "api_550a",
        label: "API 550A Equalizer",
        short: "550A",
        about: "API 550A three-band proportional-Q console equalizer (2520 op-amps, discrete followers, reciprocal stepped bands, band-pass filter)",
        group: Group::Eq,
        circuit: "api_550a",
        panel: None,
        ahead_s: AHEAD_S,
        quality: Quality::Draft1x,
        cores: None,
        mod_wheel: None,
        gate: None,
        velocity: None,
        pitch: None,
        own_oscillator: false,
        key: None,
        pitch2: None,
        coupling: None,
        live_speaker_v: None,
        newton: None,
        method: None,
        live_circuit: Some("api_550a_live"),
        // The discrete circuit plays 2.1x real time at draft-1x (30 transistors): the drafts
        // run its op-amp-macro twin (EQ_PLAN.md EQ3 "Live"), production the discrete one.
        partition: None,
    },
];

/// The devices that can go at a chain's end (`player::EndDevice`: after the device played,
/// on a thread of its own). The 670 and the EQP-1A would fit too; the reverb first.
pub const CHAIN_ENDS: [&str; 6] = [
    "univibe",
    "plate_reverb",
    "foil_reverb",
    "fender_6g15",
    "ampex_351_echo",
    "ampex_351_2_echo",
];

/// Where AUTO changes range: keys below it play on LOW (`range` 0, the tank's 224 nF),
/// the rest on HIGH. At 330 Hz (E4) the two sound most alike (measured at draft, the same
/// pitch on each: LOW 1.4 dB louder, the harmonics within 2 dB; at 440-660 Hz LOW has 7-9 dB
/// more 2nd harmonic); crossing it adds no pop or glide beyond the supply ripple's FM (the
/// key waits a block or two for the switch). LOW's pitch is steadier up to its top (17
/// against 27 cents cycle to cycle at 330 Hz), so the split trades that for the tone.
const TUBE_SYNTH_SPLIT_HZ: f64 = 330.0;

/// tube_synth's keyboard tuning at HIGH (`range` 1, the tank's 56 nF): `scripts/vco_study.py
/// --only synth --tuning draft --step 0.25 --set range=1 --floor -25.0 --suffix _high`
/// (reports/tube_synth/vco/synth_tuning_high.json, 2026-11-01, with the LFO and VIBRATO's
/// summing ahead of GLIDE: the key string scaled by 0.979): 26.1 Hz to 1.73 kHz. Below
/// -25 V a plateau (the cores saturated, another regime).
const TUBE_SYNTH_TUNING: &[(f64, f64)] = &[
    (26.1, -25.0),
    (30.48, -24.75),
    (35.19, -24.5),
    (40.15, -24.25),
    (45.4, -24.0),
    (51.06, -23.75),
    (57.1, -23.5),
    (63.34, -23.25),
    (70.2, -23.0),
    (77.65, -22.75),
    (85.53, -22.5),
    (94.14, -22.25),
    (103.33, -22.0),
    (113.11, -21.75),
    (123.27, -21.5),
    (134.04, -21.25),
    (145.09, -21.0),
    (156.42, -20.75),
    (168.04, -20.5),
    (179.87, -20.25),
    (192.04, -20.0),
    (204.42, -19.75),
    (217.07, -19.5),
    (230.02, -19.25),
    (243.27, -19.0),
    (256.81, -18.75),
    (270.64, -18.5),
    (284.8, -18.25),
    (299.25, -18.0),
    (314.03, -17.75),
    (329.14, -17.5),
    (344.57, -17.25),
    (360.33, -17.0),
    (376.38, -16.75),
    (392.77, -16.5),
    (409.47, -16.25),
    (426.49, -16.0),
    (443.8, -15.75),
    (461.44, -15.5),
    (479.37, -15.25),
    (497.45, -15.0),
    (515.47, -14.75),
    (533.62, -14.5),
    (551.9, -14.25),
    (570.34, -14.0),
    (588.92, -13.75),
    (607.67, -13.5),
    (626.58, -13.25),
    (645.64, -13.0),
    (664.87, -12.75),
    (684.23, -12.5),
    (703.76, -12.25),
    (723.44, -12.0),
    (743.24, -11.75),
    (763.18, -11.5),
    (783.26, -11.25),
    (803.46, -11.0),
    (823.79, -10.75),
    (844.21, -10.5),
    (864.75, -10.25),
    (885.39, -10.0),
    (906.14, -9.75),
    (926.96, -9.5),
    (947.87, -9.25),
    (968.87, -9.0),
    (989.92, -8.75),
    (1011.05, -8.5),
    (1032.24, -8.25),
    (1053.49, -8.0),
    (1074.79, -7.75),
    (1096.13, -7.5),
    (1117.51, -7.25),
    (1138.93, -7.0),
    (1160.38, -6.75),
    (1181.84, -6.5),
    (1203.33, -6.25),
    (1224.83, -6.0),
    (1246.35, -5.75),
    (1267.87, -5.5),
    (1289.39, -5.25),
    (1310.91, -5.0),
    (1332.42, -4.75),
    (1353.93, -4.5),
    (1375.4, -4.25),
    (1396.86, -4.0),
    (1418.3, -3.75),
    (1439.71, -3.5),
    (1461.09, -3.25),
    (1482.43, -3.0),
    (1503.73, -2.75),
    (1524.99, -2.5),
    (1546.2, -2.25),
    (1567.37, -2.0),
    (1588.47, -1.75),
    (1609.52, -1.5),
    (1630.52, -1.25),
    (1651.46, -1.0),
    (1672.32, -0.75),
    (1693.12, -0.5),
    (1713.85, -0.25),
    (1734.5, 0.0),
];

/// tube_synth's keyboard tuning at LOW (`range` 0, 224 nF): as the HIGH table with
/// `--set range=0 --floor -25.25 --suffix _low` (synth_tuning_low.json): 18.7 Hz to 788 Hz;
/// a gentler law, so less of the supply's ripple FM in cents (9 cents cycle to cycle at
/// 110 Hz against ~30 at HIGH).
const TUBE_SYNTH_TUNING_LOW: &[(f64, f64)] = &[
    (18.73, -25.25),
    (21.29, -25.0),
    (24.08, -24.75),
    (26.68, -24.5),
    (29.73, -24.25),
    (32.57, -24.0),
    (35.67, -23.75),
    (38.86, -23.5),
    (42.09, -23.25),
    (45.49, -23.0),
    (48.99, -22.75),
    (52.61, -22.5),
    (56.38, -22.25),
    (60.06, -22.0),
    (64.18, -21.75),
    (68.39, -21.5),
    (72.72, -21.25),
    (77.21, -21.0),
    (81.88, -20.75),
    (86.71, -20.5),
    (91.74, -20.25),
    (96.96, -20.0),
    (102.36, -19.75),
    (107.98, -19.5),
    (113.8, -19.25),
    (120.09, -19.0),
    (126.07, -18.75),
    (132.52, -18.5),
    (139.19, -18.25),
    (146.1, -18.0),
    (153.21, -17.75),
    (160.55, -17.5),
    (168.1, -17.25),
    (175.88, -17.0),
    (183.86, -16.75),
    (192.03, -16.5),
    (200.43, -16.25),
    (208.99, -16.0),
    (217.78, -15.75),
    (226.72, -15.5),
    (235.82, -15.25),
    (245.01, -15.0),
    (254.2, -14.75),
    (263.42, -14.5),
    (272.71, -14.25),
    (282.06, -14.0),
    (291.47, -13.75),
    (300.94, -13.5),
    (310.45, -13.25),
    (320.03, -13.0),
    (329.62, -12.75),
    (339.27, -12.5),
    (348.96, -12.25),
    (358.66, -12.0),
    (368.39, -11.75),
    (378.13, -11.5),
    (387.88, -11.25),
    (397.65, -11.0),
    (407.43, -10.75),
    (417.21, -10.5),
    (426.98, -10.25),
    (436.74, -10.0),
    (446.5, -9.75),
    (456.24, -9.5),
    (465.98, -9.25),
    (475.69, -9.0),
    (485.38, -8.75),
    (495.05, -8.5),
    (504.7, -8.25),
    (514.31, -8.0),
    (523.9, -7.75),
    (533.45, -7.5),
    (542.94, -7.25),
    (552.42, -7.0),
    (561.83, -6.75),
    (571.2, -6.5),
    (580.51, -6.25),
    (589.77, -6.0),
    (598.96, -5.75),
    (608.1, -5.5),
    (617.18, -5.25),
    (626.18, -5.0),
    (635.12, -4.75),
    (643.99, -4.5),
    (652.78, -4.25),
    (661.48, -4.0),
    (670.12, -3.75),
    (678.66, -3.5),
    (687.12, -3.25),
    (695.49, -3.0),
    (703.77, -2.75),
    (711.96, -2.5),
    (720.04, -2.25),
    (728.03, -2.0),
    (735.92, -1.75),
    (743.71, -1.5),
    (751.39, -1.25),
    (758.96, -1.0),
    (766.43, -0.75),
    (773.78, -0.5),
    (781.02, -0.25),
    (788.14, 0.0),
];

/// vco_lc's keyboard tuning: `scripts/vco_study.py --only lc --tuning draft`
/// (reports/tube_synth/vco/lc_tuning.json, 2026-10-30): 68 Hz to 1.8 kHz, smooth and
/// monotonic (below -42 V the tank's swing saturates the cores and the pitch turns
/// chaotic, so the table stops there and lower keys hold at its bottom).
const VCO_LC_TUNING: &[(f64, f64)] = &[
    (68.09, -42.0),
    (93.64, -41.0),
    (120.47, -40.0),
    (147.61, -39.0),
    (174.89, -38.0),
    (202.62, -37.0),
    (231.04, -36.0),
    (260.34, -35.0),
    (290.7, -34.0),
    (322.23, -33.0),
    (355.05, -32.0),
    (389.2, -31.0),
    (424.76, -30.0),
    (461.82, -29.0),
    (500.28, -28.0),
    (540.17, -27.0),
    (581.6, -26.0),
    (624.47, -25.0),
    (668.72, -24.0),
    (714.32, -23.0),
    (761.17, -22.0),
    (809.18, -21.0),
    (858.24, -20.0),
    (908.09, -19.0),
    (956.96, -18.0),
    (1005.44, -17.0),
    (1053.79, -16.0),
    (1102.07, -15.0),
    (1150.24, -14.0),
    (1198.33, -13.0),
    (1246.23, -12.0),
    (1293.99, -11.0),
    (1341.48, -10.0),
    (1388.77, -9.0),
    (1435.77, -8.0),
    (1482.48, -7.0),
    (1528.88, -6.0),
    (1574.68, -5.0),
    (1620.72, -4.0),
    (1666.05, -3.0),
    (1711.06, -2.0),
    (1755.6, -1.0),
    (1799.85, 0.0),
];

/// saw_884's keyboard tuning: `scripts/saw_884_tuning.py` (reports/hybrid/saw_884_tuning.json,
/// 2026-11-03): the 884 as its event kernels at the draft, the pitch read on CT's lower plate
/// `n`, 5 V apart and bisected wherever the interpolation missed the law by more than 1 cent:
/// 13.2 Hz to 4.52 kHz. Below ~17 Hz (the two lowest points) the ramp is slower than K's
/// tables reach (0.002 V/us), so K holds their end there. A render (M1) can sit flat of it
/// in the bass (HYBRID_PHYSICS_PLAN.md H4: up to ~7 cents at 180 Hz, ~23 at 47 Hz, open).
const SAW_884_TUNING: &[(f64, f64)] = &[
    (13.15, -250.0),
    (15.58, -248.75),
    (18.42, -247.5),
    (21.71, -246.25),
    (25.5, -245.0),
    (29.84, -243.75),
    (34.77, -242.5),
    (40.34, -241.25),
    (46.6, -240.0),
    (49.99, -239.375),
    (53.56, -238.75),
    (57.32, -238.125),
    (61.27, -237.5),
    (65.4, -236.875),
    (69.73, -236.25),
    (74.25, -235.625),
    (78.97, -235.0),
    (83.88, -234.375),
    (88.97, -233.75),
    (94.26, -233.125),
    (99.73, -232.5),
    (105.4, -231.875),
    (111.25, -231.25),
    (117.29, -230.625),
    (123.51, -230.0),
    (136.49, -228.75),
    (150.13, -227.5),
    (164.43, -226.25),
    (179.36, -225.0),
    (194.9, -223.75),
    (211.01, -222.5),
    (227.65, -221.25),
    (244.75, -220.0),
    (262.34, -218.75),
    (280.38, -217.5),
    (298.84, -216.25),
    (317.7, -215.0),
    (336.94, -213.75),
    (356.54, -212.5),
    (376.43, -211.25),
    (396.58, -210.0),
    (417.02, -208.75),
    (437.73, -207.5),
    (458.7, -206.25),
    (479.91, -205.0),
    (501.36, -203.75),
    (523.02, -202.5),
    (544.89, -201.25),
    (566.96, -200.0),
    (589.22, -198.75),
    (611.61, -197.5),
    (656.76, -195.0),
    (702.49, -192.5),
    (748.76, -190.0),
    (795.52, -187.5),
    (842.72, -185.0),
    (890.33, -182.5),
    (938.31, -180.0),
    (986.63, -177.5),
    (1034.79, -175.0),
    (1083.22, -172.5),
    (1131.9, -170.0),
    (1180.81, -167.5),
    (1229.93, -165.0),
    (1279.25, -162.5),
    (1328.76, -160.0),
    (1378.45, -157.5),
    (1428.29, -155.0),
    (1528.43, -150.0),
    (1578.71, -147.5),
    (1628.75, -145.0),
    (1728.47, -140.0),
    (1828.54, -135.0),
    (1928.92, -130.0),
    (2029.58, -125.0),
    (2130.48, -120.0),
    (2231.61, -115.0),
    (2332.94, -110.0),
    (2434.46, -105.0),
    (2536.14, -100.0),
    (2636.9, -95.0),
    (2736.62, -90.0),
    (2836.4, -85.0),
    (2936.22, -80.0),
    (3036.08, -75.0),
    (3135.98, -70.0),
    (3235.91, -65.0),
    (3335.87, -60.0),
    (3435.86, -55.0),
    (3535.86, -50.0),
    (3635.87, -45.0),
    (3735.9, -40.0),
    (3835.95, -35.0),
    (3936.0, -30.0),
    (4036.06, -25.0),
    (4136.13, -20.0),
    (4232.87, -15.0),
    (4329.43, -10.0),
    (4425.93, -5.0),
    (4522.37, 0.0),
];

/// tube_synth's gas-tube saw's keyboard tuning (`pitch2`): `scripts/saw_884_tuning.py
/// --target synth` (reports/hybrid/synth_saw_tuning.json, 2026-11-03): K at the draft, the
/// saw alone on (its own supply, the LFO off: the vibrato follower's grid at 0 V either
/// way), the pitch read on its CT plate `s_ct`, 5 V apart and bisected wherever the
/// interpolation missed the law by more than 1 cent: 10.8 Hz to 3.99 kHz. Below ~15 Hz (the
/// lowest 3 points) the ramp is slower than K's tables reach (0.002 V/us), so K holds their
/// end there. A render (M1) sits flat of it in the bass (+33 cents K over M1 at 39 Hz, under
/// 1 cent from 1.9 kHz up: HYBRID_PHYSICS_PLAN.md H4, open).
const SYNTH_SAW_TUNING: &[(f64, f64)] = &[
    (10.81, -310.0),
    (12.89, -308.75),
    (15.31, -307.5),
    (18.1, -306.25),
    (21.32, -305.0),
    (23.09, -304.375),
    (24.98, -303.75),
    (26.99, -303.125),
    (29.13, -302.5),
    (31.39, -301.875),
    (33.78, -301.25),
    (36.3, -300.625),
    (38.95, -300.0),
    (41.74, -299.375),
    (44.67, -298.75),
    (47.73, -298.125),
    (50.94, -297.5),
    (54.27, -296.875),
    (57.75, -296.25),
    (61.36, -295.625),
    (65.1, -295.0),
    (68.98, -294.375),
    (72.99, -293.75),
    (77.14, -293.125),
    (81.41, -292.5),
    (85.8, -291.875),
    (90.32, -291.25),
    (94.95, -290.625),
    (99.7, -290.0),
    (109.55, -288.75),
    (119.85, -287.5),
    (130.55, -286.25),
    (141.65, -285.0),
    (153.09, -283.75),
    (164.89, -282.5),
    (177.01, -281.25),
    (189.44, -280.0),
    (202.16, -278.75),
    (215.15, -277.5),
    (228.38, -276.25),
    (241.82, -275.0),
    (255.48, -273.75),
    (269.35, -272.5),
    (283.42, -271.25),
    (297.68, -270.0),
    (312.1, -268.75),
    (326.69, -267.5),
    (341.44, -266.25),
    (356.33, -265.0),
    (371.35, -263.75),
    (386.44, -262.5),
    (401.65, -261.25),
    (416.97, -260.0),
    (447.94, -257.5),
    (479.29, -255.0),
    (511.01, -252.5),
    (543.05, -250.0),
    (575.38, -247.5),
    (607.97, -245.0),
    (640.67, -242.5),
    (673.59, -240.0),
    (706.71, -237.5),
    (740.02, -235.0),
    (773.5, -232.5),
    (807.15, -230.0),
    (840.95, -227.5),
    (874.88, -225.0),
    (908.95, -222.5),
    (943.14, -220.0),
    (977.45, -217.5),
    (1011.61, -215.0),
    (1080.06, -210.0),
    (1148.78, -205.0),
    (1217.82, -200.0),
    (1287.12, -195.0),
    (1356.65, -190.0),
    (1426.39, -185.0),
    (1496.32, -180.0),
    (1566.42, -175.0),
    (1636.21, -170.0),
    (1705.63, -165.0),
    (1775.14, -160.0),
    (1844.75, -155.0),
    (1914.44, -150.0),
    (1984.2, -145.0),
    (2054.04, -140.0),
    (2123.94, -135.0),
    (2193.91, -130.0),
    (2263.93, -125.0),
    (2334.0, -120.0),
    (2404.13, -115.0),
    (2474.3, -110.0),
    (2544.52, -105.0),
    (2614.19, -100.0),
    (2682.96, -95.0),
    (2751.73, -90.0),
    (2820.51, -85.0),
    (2889.29, -80.0),
    (2958.07, -75.0),
    (3026.85, -70.0),
    (3095.64, -65.0),
    (3164.42, -60.0),
    (3233.21, -55.0),
    (3302.01, -50.0),
    (3370.8, -45.0),
    (3439.59, -40.0),
    (3508.4, -35.0),
    (3577.2, -30.0),
    (3646.01, -25.0),
    (3714.81, -20.0),
    (3783.63, -15.0),
    (3852.45, -10.0),
    (3921.28, -5.0),
    (3990.1, 0.0),
];

/// Controls never on a panel (operating conditions).
const OFF_PANEL: [&str; 2] = ["mains_v_rms", "mains_hz"];

/// Labels for control keys (keys otherwise).
const LABELS: [(&str, &str); 68] = [
    ("range", "Range (AUTO: by key)"),
    // The Rosin Wheel's k3 (its key stays `limit`: takes saved with it still load).
    ("limit", "EVEN (0: the free swell)"),
    ("speakers", "Output: SPEAKERS (off: AUX OUT)"),
    ("osc_range", "Range (0 LO, 1 32', 2 16', 3 8', 4 4', 5 2')"),
    ("drive", "Drive (console line amp)"),
    ("send", "Send"),
    ("repeat", "Repeat"),
    ("capstan_hz", "Varispeed (capstan supply, Hz)"),
    ("speed", "Tape speed 15 ips (off: 7-1/2)"),
    ("equalization", "Record EQ HI, 15 ips (off: LOW, 7-1/2)"),
    ("bias_adjust_f", "Bias (BIAS ADJUST; aligned 31 pF)"),
    ("input_atten_db", "Input attenuator (dB)"),
    ("ac_threshold", "Threshold (AC)"),
    ("time_constant", "Time constant"),
    ("dc_threshold", "DC threshold trim"),
    ("lf_freq_hz", "Low frequency (Hz)"),
    ("lf_boost", "Low boost"),
    ("lf_atten", "Low atten"),
    ("hf_boost_freq_khz", "High boost frequency (kHz)"),
    ("hf_boost", "High boost"),
    ("bandwidth", "Bandwidth (sharp to broad)"),
    ("hf_atten_freq_khz", "High atten frequency (kHz)"),
    ("hf_atten", "High atten"),
    ("input_jack", "Input (1-2 bright, 3-4 normal)"),
    ("volume_bright", "Volume, bright"),
    ("volume_normal", "Volume, normal"),
    ("tone", "Tone"),
    ("cutoff_v", "Cutoff (control V)"),
    ("r_load_ohm", "Load (damping to resonance, ohm)"),
    ("cutoff", "Cutoff"),
    ("resonance", "Resonance"),
    ("level", "Level (VCA)"),
    ("attack", "Attack"),
    ("decay", "Decay"),
    ("sustain", "Sustain"),
    ("release", "Release"),
    ("wave", "Wave (tank to square)"),
    ("glide", "Glide"),
    ("key_track", "Key track"),
    ("pressure", "Pressure (aftertouch)"),
    ("heater", "Heater (x rated; under 0.9 out of rating)"),
    (
        "stress",
        "Iron stress (Barkhausen crackle in the filter's cores; 0 off)",
    ),
    ("reservoir", "Reservoir (hum; under 6 \u{b5}F detunes)"),
    ("lfo_on", "LFO on (off saves a core)"),
    ("lfo_audio", "LFO audio range (8 Hz-1.9 kHz)"),
    ("lfo_rate", "LFO rate"),
    ("vibrato", "Vibrato (LFO to pitch)"),
    ("wobble", "Wobble (LFO to cutoff)"),
    ("ring_on", "Ring mod on (needs the LFO; off saves a core)"),
    ("ring", "Ring level (oscillator x LFO)"),
    ("osc_level", "Oscillator level"),
    ("osc_on", "Oscillator on (LC; off saves a core)"),
    ("saw_on", "Saw on (gas-tube 884; off saves a core)"),
    ("saw_level", "Saw level"),
    ("drive", "Drive (send level)"),
    ("decay_500hz_s", "Decay at 500 Hz (s)"),
    ("return_level", "Return"),
    // The Clavinet's wear (varimu/clavinet/wear.py): a part's amount is AGE x its share.
    ("wear_unit", "Unit # (which instrument)"),
    ("wear_age", "Age (0 serviced, 1 worn, 2 neglected)"),
    ("wear_tuning", "  Tuning drift (share of age)"),
    ("wear_strings", "  Old strings (share of age)"),
    ("wear_tangents", "  Hard tangents (share of age)"),
    ("wear_yarn", "  Worn yarn (share of age)"),
    ("wear_pickups", "  Pickup heights (share of age)"),
    // The Rhodes' imperfection (varimu/rhodes/imperfection.py) and sympathy
    // (varimu/rhodes/sympathetic.py).
    (
        "imp_amount",
        "Imperfection (0 as built, 1 real, 2 neglected, 10 wrecked)",
    ),
    ("imp_unit", "  Unit # (which instrument)"),
    ("sympathy", "Sympathetic resonance"),
    ("sympathy_amount", "  Sympathy (1 the rail, up to 30)"),
];

/// How a knob moves.
#[derive(Debug, Clone, PartialEq)]
pub enum Kind {
    /// A continuous range.
    Range { min: f64, max: f64 },
    /// Whole steps from `min` to `max` (a switch or a stepped attenuator); `int` says
    /// whether the circuit takes an integer (a switch position).
    Steps { min: f64, max: f64, int: bool },
    /// A selector's positions.
    Choices(Vec<Value>),
    /// An on / off switch (`unit: switch`, choices [0, 1]): a checkbox, the circuit
    /// getting 0 or 1.
    Toggle,
}

/// One knob: its control key, label, kind and value.
#[derive(Debug, Clone, PartialEq)]
pub struct Knob {
    pub key: String,
    pub label: String,
    pub kind: Kind,
    pub default: Value,
    pub value: Value,
    /// The control's unit in the circuit file (`unit`), if it has one.
    pub unit: Option<String>,
}

impl Knob {
    /// How a choice reads on the panel: a capacitance (unit F) in uF, else as written.
    pub fn choice_text(&self, v: &Value) -> String {
        match (self.unit.as_deref(), v.as_f64()) {
            (Some("F"), Some(f)) => format!("{} \u{b5}F", (f * 1e7).round() / 10.0),
            _ => v.py_str(),
        }
    }

    /// A range's display scale: an SI prefix on its unit when its values are tiny (a
    /// capacitance in farads shows in pF: a slider's decimals would round 31 pF to 0), as
    /// (factor, suffix); (1, "") otherwise.
    pub fn display_scale(&self) -> (f64, String) {
        let Kind::Range { min, max } = self.kind else {
            return (1.0, String::new());
        };
        let top = min.abs().max(max.abs());
        let Some(unit) = self.unit.as_deref().filter(|_| top > 0.0 && top < 1e-2) else {
            return (1.0, String::new());
        };
        for (f, p) in [(1e3, "m"), (1e6, "u"), (1e9, "n"), (1e12, "p"), (1e15, "f")] {
            if top * f >= 1.0 {
                return (f, format!(" {p}{unit}"));
            }
        }
        (1e15, format!(" f{unit}"))
    }

    /// The value as a number (a choice's index for selectors).
    pub fn number(&self) -> f64 {
        match &self.kind {
            Kind::Choices(c) => c.iter().position(|v| v.py_eq(&self.value)).unwrap_or(0) as f64,
            _ => self.value.as_f64().unwrap_or(0.0),
        }
    }
}

/// The knobs of `device`'s panel, at the circuit's defaults.
pub fn knobs(device: &Device, spec: &CircuitSpec) -> Vec<Knob> {
    let mut out = Vec::new();
    for (key, e) in spec.controls.iter() {
        if OFF_PANEL.contains(&key) || device.panel.is_some_and(|p| !p.contains(&key)) {
            continue;
        }
        let Some(e) = e.as_map() else { continue };
        let mut default = e.get("value").cloned().unwrap_or(Value::Null);
        let num = |k: &str| e.get(k).and_then(Value::as_f64);
        let range = device
            .pitch
            .and_then(|p| p.range)
            .filter(|r| r.control == key);
        let kind = if range.is_some() {
            // LOW / HIGH / AUTO; the circuit gets 0 or 1 (`values`, the player).
            default = Value::Str("AUTO".into());
            Kind::Choices(
                RANGE_MODES
                    .iter()
                    .map(|m| Value::Str(m.to_string()))
                    .collect(),
            )
        } else if e.get("unit").and_then(Value::as_str) == Some("switch") {
            Kind::Toggle
        } else if let Some(c) = e.get("choices").and_then(Value::as_list) {
            // A two-position switch (0 / 1) is a checkbox, as `unit: switch`.
            if matches!(c, [Value::Int(0), Value::Int(1)]) {
                Kind::Toggle
            } else {
                Kind::Choices(c.to_vec())
            }
        } else {
            let (min, max) = (num("min").unwrap_or(0.0), num("max").unwrap_or(1.0));
            let position = e.get("unit").and_then(Value::as_str) == Some("position");
            // The attenuator is 1 dB per step ([MAN] p.5; the web page's slider step).
            if position || key == "input_atten_db" {
                Kind::Steps {
                    min,
                    max,
                    int: position,
                }
            } else {
                Kind::Range { min, max }
            }
        };
        let label = LABELS
            .iter()
            .find(|(k, _)| *k == key)
            .map_or(key.to_string(), |(_, l)| l.to_string());
        out.push(Knob {
            key: key.to_string(),
            label,
            kind,
            value: default.clone(),
            default,
            unit: e.get("unit").and_then(Value::as_str).map(str::to_string),
        });
    }
    // The 670's panel in the order the device lists it.
    if let Some(order) = device.panel {
        out.sort_by_key(|k| order.iter().position(|o| *o == k.key));
    }
    out
}

/// The knobs' values as overrides. A range switch goes to the circuit as its position:
/// LOW 0, HIGH 1, and AUTO 1 until the keys choose (the player, [`range_mode`]).
pub fn values(knobs: &[Knob]) -> Values {
    knobs
        .iter()
        .map(|k| {
            let v = match RangeMode::from_value(&k.value) {
                Some(RangeMode::Low) => Value::Int(0),
                Some(_) => Value::Int(1),
                None => k.value.clone(),
            };
            (k.key.clone(), v)
        })
        .collect()
}

/// Where the panel's range switch is set, if it has one.
pub fn range_mode(knobs: &[Knob]) -> Option<RangeMode> {
    knobs.iter().find_map(|k| RangeMode::from_value(&k.value))
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::path::Path;
    use varimu_circuit::spec;

    fn spec_of(name: &str) -> CircuitSpec {
        let config = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../config");
        spec::load_circuit(&spec::circuit_path(&config, name).unwrap()).unwrap()
    }

    #[test]
    fn a_live_circuit_has_its_circuits_controls() {
        let mut seen = 0;
        for d in DEVICES.iter() {
            let Some(live) = d.live_circuit else { continue };
            seen += 1;
            assert_eq!(
                spec_of(live).controls,
                spec_of(d.circuit).controls,
                "{}",
                d.id
            );
            assert_eq!(d.circuit_at(Quality::Production), d.circuit);
            for q in [Quality::Draft, Quality::Draft1x, Quality::Draft2x] {
                assert_eq!(d.circuit_at(q), live);
            }
        }
        assert!(seen > 0);
    }

    #[test]
    fn menus_offer_the_kept_devices_in_sections() {
        let ids = |m: Vec<(Group, Vec<usize>)>| -> Vec<(Group, Vec<&str>)> {
            m.into_iter()
                .map(|(g, is)| (g, is.into_iter().map(|i| DEVICES[i].id).collect()))
                .collect()
        };
        assert_eq!(
            ids(play_menu()),
            vec![
                (
                    Group::Instruments,
                    vec![
                        "tube_synth",
                        "rhodes_stage_5e3",
                        "rhodes_suitcase",
                        "wurlitzer_200a",
                        "clavinet_d6",
                        "novachord",
                        "nickel_organ",
                        "rosin_wheel",
                        "buzz_zither",
                        "rijke_organ",
                        "aeolian_keyboard",
                        "bubble_organ",
                        "siren_organ",
                        "arc_organ",
                        "victorian_voice",
                        "minimoog_filter_board",
                        "minimoog_vco",
                        "minimoog_voice"
                    ]
                ),
                (Group::Drums, vec!["tube_kick", "sideman_bd"]),
                (
                    Group::Dynamics,
                    vec!["fairchild_670", "urei_1176", "fairchild_670_stereo"]
                ),
                (
                    Group::Eq,
                    vec!["pultec_eqp1a", "pultec_hlf3c", "pultec_meq5", "api_550a"]
                ),
                (
                    Group::Amps,
                    vec![
                        "fender_5e3",
                        "telefunken_v76",
                        "fender_5e3_mods",
                        "marshall_1987",
                        "fender_5f1",
                        "vox_ac30",
                        "ibanez_ts808_fender_5e3",
                        "ibanez_ts808_marshall_1987",
                        "fuzz_face_marshall_1987",
                        "fuzz_face_fender_5e3"
                    ]
                ),
                (Group::Tape, vec!["ampex_351_insert", "ampex_351_2_insert"]),
                (Group::Modulation, vec!["univibe"]),
                (
                    Group::Reverb,
                    vec!["plate_reverb", "foil_reverb", "fender_6g15"]
                ),
                (Group::Delay, vec!["ampex_351_echo", "ampex_351_2_echo"]),
            ]
        );
        // Inserts: the processors, with the keyed 670 Play can't feed.
        let inserts = ids(insert_menu());
        assert_eq!(inserts[0].0, Group::Dynamics);
        assert_eq!(
            inserts[0].1,
            vec![
                "fairchild_670",
                "fairchild_670_keyed",
                "ssl_bus_comp",
                "urei_1176",
                "fairchild_670_stereo"
            ]
        );
        assert!(inserts.iter().all(|(g, _)| *g != Group::Instruments));
        // The retired prototypes are in no menu but still load by id.
        let retired: Vec<&str> = DEVICES
            .iter()
            .filter(|d| d.group == Group::Retired)
            .map(|d| d.id)
            .collect();
        assert_eq!(
            retired,
            vec![
                "reactor_filter",
                "tube_filter",
                "tube_voice",
                "vco_lc",
                "saw_884"
            ]
        );
        // Every chain end is offered by Play, as a modulation, a reverb or a delay.
        for id in CHAIN_ENDS {
            let d = DEVICES.iter().find(|d| d.id == id).unwrap();
            assert!(
                d.in_play() && matches!(d.group, Group::Modulation | Group::Reverb | Group::Delay)
            );
        }
        // Names are unique, and each has a short name and a description.
        for (i, d) in DEVICES.iter().enumerate() {
            assert!(!d.short.is_empty() && !d.about.is_empty(), "{}", d.id);
            assert!(DEVICES[..i].iter().all(|e| e.label != d.label), "{}", d.id);
        }
    }

    #[test]
    fn v76_panel_is_its_switches() {
        let d = DEVICES.iter().find(|d| d.id == "telefunken_v76").unwrap();
        let k = knobs(d, &spec_of("telefunken_v76"));
        let keys: Vec<&str> = k.iter().map(|k| k.key.as_str()).collect();
        assert_eq!(keys, d.panel.unwrap());
        // A two-position switch (choices [0, 1]) is a checkbox.
        let treble = k.iter().find(|k| k.key == "treble_cut").unwrap();
        assert_eq!(treble.kind, Kind::Toggle);
    }

    #[test]
    fn echo_panel_switches_and_bias() {
        let d = DEVICES.iter().find(|d| d.id == "ampex_351_echo").unwrap();
        let k = knobs(d, &spec_of("ampex_351_echo"));
        for key in ["speed", "equalization"] {
            let s = k.iter().find(|k| k.key == key).unwrap();
            assert_eq!(s.kind, Kind::Toggle);
            assert_eq!(s.number(), 1.0); // 15 ips, HI
        }
        // BIAS ADJUST in farads shows in pF (a slider's 3 decimals would round it to 0).
        let bias = k.iter().find(|k| k.key == "bias_adjust_f").unwrap();
        let (f, suffix) = bias.display_scale();
        assert_eq!((f, suffix.as_str()), (1e12, " pF"));
        assert!((bias.number() * f - 31.08).abs() < 0.01);
        let drive = k.iter().find(|k| k.key == "drive").unwrap();
        assert_eq!(drive.display_scale().0, 1.0);
    }

    #[test]
    fn panels() {
        let k = knobs(&DEVICES[0], &spec_of("fairchild_670"));
        let keys: Vec<&str> = k.iter().map(|k| k.key.as_str()).collect();
        assert_eq!(keys, DEVICES[0].panel.unwrap());
        assert_eq!(
            k[2].kind,
            Kind::Steps {
                min: 1.0,
                max: 6.0,
                int: true
            }
        );
        let k = knobs(&DEVICES[1], &spec_of("pultec_eqp1a"));
        assert!(k.iter().all(|k| !OFF_PANEL.contains(&k.key.as_str())));
        let lf = k.iter().find(|k| k.key == "lf_freq_hz").unwrap();
        assert!(matches!(&lf.kind, Kind::Choices(c) if c.len() == 4));
        assert_eq!(lf.number(), 2.0); // 60 Hz
        let k = knobs(&DEVICES[2], &spec_of("fender_5e3"));
        let keys: Vec<&str> = k.iter().map(|k| k.key.as_str()).collect();
        assert_eq!(
            keys,
            ["input_jack", "volume_bright", "volume_normal", "tone"]
        );
        assert!(matches!(&k[0].kind, Kind::Choices(c) if c.len() == 4));
        let k = knobs(&DEVICES[3], &spec_of("reactor_filter"));
        let keys: Vec<&str> = k.iter().map(|k| k.key.as_str()).collect();
        assert_eq!(keys, ["cutoff_v", "r_load_ohm"]);
        assert!(keys.contains(&DEVICES[3].mod_wheel.unwrap()));
        let k = knobs(&DEVICES[4], &spec_of("tube_filter"));
        let keys: Vec<&str> = k.iter().map(|k| k.key.as_str()).collect();
        assert_eq!(keys, ["cutoff", "resonance", "level"]);
        assert!(keys.contains(&DEVICES[4].mod_wheel.unwrap()));
        let voice = spec_of("tube_voice");
        let k = knobs(&DEVICES[5], &voice);
        let keys: Vec<&str> = k.iter().map(|k| k.key.as_str()).collect();
        assert_eq!(keys, ["cutoff", "resonance", "attack", "release"]);
        assert_eq!(
            gate_levels(&voice, DEVICES[5].gate.unwrap()),
            Ok((-110.0, -1.0))
        );
        assert_eq!(
            key_feeds(&DEVICES[5], &voice),
            Ok(vec![Feed::Gate(-110.0, -1.0)])
        );
        let vco = spec_of("vco_lc");
        let k = knobs(&DEVICES[6], &vco);
        let keys: Vec<&str> = k.iter().map(|k| k.key.as_str()).collect();
        assert_eq!(keys, ["wave"]);
        let pitch = DEVICES[6].pitch.unwrap();
        assert_eq!(key_feeds(&DEVICES[6], &vco), Ok(vec![Feed::Pitch(pitch)]));
        let synth = spec_of("tube_synth");
        let k = knobs(&DEVICES[7], &synth);
        let keys: Vec<&str> = k.iter().map(|k| k.key.as_str()).collect();
        assert_eq!(
            keys,
            [
                "cutoff",
                "resonance",
                "attack",
                "decay",
                "sustain",
                "release",
                "env_amount",
                "key_track",
                "pressure",
                "glide",
                "wave",
                "range",
                "reservoir",
                "lfo_on",
                "lfo_audio",
                "lfo_rate",
                "vibrato",
                "wobble",
                "ring_on",
                "ring",
                "osc_on",
                "osc_level",
                "saw_on",
                "saw_level",
                "heater",
                "stress"
            ]
        );
        // The LFO's ON / OFF switch (`unit: switch`) is a checkbox, as are its AUDIO range
        // and the ring's ON / OFF (off at first: the panel's sound as before).
        let lfo = k.iter().find(|k| k.key == "lfo_on").unwrap();
        assert_eq!(lfo.kind, Kind::Toggle);
        assert_eq!(lfo.number(), 1.0);
        for key in ["lfo_audio", "ring_on"] {
            let s = k.iter().find(|k| k.key == key).unwrap();
            assert_eq!(s.kind, Kind::Toggle);
            assert_eq!(s.number(), 0.0);
        }
        // The kick: the keys only gate it, its own oscillator sounds.
        let kick = spec_of("tube_kick");
        let kick_keys: Vec<String> = knobs(&DEVICES[8], &kick)
            .into_iter()
            .map(|k| k.key)
            .collect();
        assert_eq!(
            kick_keys,
            ["tune", "depth", "sweep_time", "tone", "decay", "wave"]
        );
        assert!(kick_keys.iter().any(|k| k == DEVICES[8].mod_wheel.unwrap()));
        assert_eq!(
            key_feeds(&DEVICES[8], &kick),
            Ok(vec![Feed::Gate(-110.0, -1.0)])
        );
        // The gas-tube sawtooth: the keys set its pitch and gate its VCA.
        let saw = spec_of("saw_884");
        let saw_keys: Vec<String> = knobs(&DEVICES[9], &saw)
            .into_iter()
            .map(|k| k.key)
            .collect();
        assert_eq!(saw_keys, ["attack", "release"]);
        let pitch = DEVICES[9].pitch.unwrap();
        assert_eq!(
            key_feeds(&DEVICES[9], &saw),
            Ok(vec![Feed::Pitch(pitch), Feed::Gate(-110.0, -1.0)])
        );
        assert!(DEVICES[9].plays_own_oscillator());
        assert!(DEVICES[8].plays_own_oscillator() && DEVICES[7].plays_own_oscillator());
        assert!(!DEVICES[5].plays_own_oscillator());
        // The Side Man's bass drum: the keys ground its key line, the wheel turns its ring.
        let bd = spec_of("sideman_bd");
        let bd_keys: Vec<String> = knobs(&DEVICES[15], &bd)
            .into_iter()
            .map(|k| k.key)
            .collect();
        assert_eq!(bd_keys, ["ring", "volume"]);
        assert_eq!(DEVICES[15].mod_wheel, Some("ring"));
        assert_eq!(
            key_feeds(&DEVICES[15], &bd),
            Ok(vec![Feed::Gate(-40.0, 0.0)])
        );
        assert!(DEVICES[15].plays_own_oscillator());
        // The range switch: LOW / HIGH / AUTO on the panel, 0 or 1 to the circuit.
        let mut k = k;
        let r = k.iter().position(|k| k.key == "range").unwrap();
        assert!(matches!(&k[r].kind, Kind::Choices(c) if c.len() == 3));
        assert_eq!(range_mode(&k), Some(RangeMode::Auto));
        let at = |k: &[Knob]| {
            values(k)
                .into_iter()
                .find(|(key, _)| key == "range")
                .unwrap()
                .1
        };
        assert_eq!(at(&k), Value::Int(1));
        k[r].value = Value::Str("LOW".into());
        assert_eq!(
            (at(&k), range_mode(&k)),
            (Value::Int(0), Some(RangeMode::Low))
        );
        assert_eq!(
            key_feeds(&DEVICES[7], &synth),
            Ok(vec![
                Feed::VelocityGate(-110.0, TUBE_SYNTH_VELOCITY),
                Feed::Pitch(DEVICES[7].pitch.unwrap()),
                Feed::Key(KeyString {
                    v_per_semitone: 0.75,
                    ref_note: 60.0,
                    min_v: -27.0,
                    max_v: 27.0
                }),
                Feed::Pressure(15.0),
                Feed::Pitch(DEVICES[7].pitch2.unwrap())
            ])
        );
        // Velocity: 127 at the circuit's gate_on_v, softer keys down the table.
        let t = TUBE_SYNTH_VELOCITY;
        assert_eq!(t[t.len() - 1], (0.0, -1.0));
        assert_eq!(velocity_volts(t, 127, 18.0), -1.0);
        assert_eq!(velocity_volts(t, 1, 0.0), -1.0);
        assert!((velocity_volts(t, 1, 18.0) - -55.0).abs() < 2.0);
        assert!(t.windows(2).all(|w| w[0].0 < w[1].0 && w[0].1 < w[1].1));
        let Ok(feeds) = key_feeds(&DEVICES[7], &synth) else {
            unreachable!()
        };
        let Feed::Key(k) = feeds[2] else {
            unreachable!()
        };
        assert_eq!((k.volts(60), k.volts(72), k.volts(59)), (0.0, 9.0, -0.75));
        assert_eq!((k.volts(0), k.volts(127)), (-27.0, 27.0));
        // A device without a feed for a control input can't be played from keys.
        assert!(key_feeds(&DEVICES[4], &voice).is_err());
    }

    #[test]
    fn a_tuning_interpolates_in_octaves_and_holds_at_its_ends() {
        let p = Pitch {
            control: "pitch",
            tuning: &[(100.0, -10.0), (400.0, 0.0)],
            range: None,
        };
        assert_eq!(p.volts(50.0), -10.0);
        assert_eq!(p.volts(1000.0), 0.0);
        assert!((p.volts(200.0) + 5.0).abs() < 1e-12);
        let t = DEVICES[6].pitch.unwrap().tuning;
        assert!(t.windows(2).all(|w| w[1].0 > w[0].0));
        let t = DEVICES[7].pitch.unwrap().tuning;
        assert!(t.windows(2).all(|w| w[1].0 > w[0].0));
        let t = DEVICES[7].pitch.unwrap().range.unwrap().low;
        assert!(t.windows(2).all(|w| w[1].0 > w[0].0));
        let t = DEVICES[7].pitch2.unwrap().tuning;
        assert!(t.windows(2).all(|w| w[1].0 > w[0].0 && w[1].1 > w[0].1));
        let t = DEVICES[9].pitch.unwrap().tuning;
        assert!(t.windows(2).all(|w| w[1].0 > w[0].0 && w[1].1 > w[0].1));
    }

    /// The range switch: AUTO plays keys below the split on LOW and the rest on HIGH
    /// (holding where it was with no key); a key's volts come from its range's table.
    #[test]
    fn the_range_switch_follows_the_keys_in_auto() {
        let p = DEVICES[7].pitch.unwrap();
        let r = p.range.unwrap();
        let below = r.split_hz * 0.9;
        let above = r.split_hz * 1.1;
        assert!(r.low_for(RangeMode::Auto, Some(below), false));
        assert!(!r.low_for(RangeMode::Auto, Some(above), true));
        assert!(r.low_for(RangeMode::Auto, None, true));
        assert!(!r.low_for(RangeMode::Auto, None, false));
        assert!(r.low_for(RangeMode::Low, Some(above), false));
        assert!(!r.low_for(RangeMode::High, Some(below), true));
        // The same key needs a higher control on LOW (the bigger capacitor).
        assert!(p.volts_in(220.0, true) > p.volts_in(220.0, false));
        assert_eq!(p.volts_in(220.0, false), p.volts(220.0));
        let v: Values = vec![
            ("range".into(), Value::Int(1)),
            ("wave".into(), Value::Float(0.5)),
        ];
        let low = r.with_position(&v, true);
        assert!(r.is_low(&low) && !r.is_low(&v));
        assert_eq!(low.len(), 2);
    }
}
