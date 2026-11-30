"""An oboe played by its fingers and keys (sketched 2026-11-29; docs/WOODWIND_PLAN.md, "The
oboe").

The physics is ``double_reed.py``'s (``air.py``'s bore and holes, a double reed). The
instrument:

- **The bore and the 20 tone holes are measured**: a Strasser oboe with its reed's staple,
  Plitnik & Strong, "Numerical method for calculating input impedances of the oboe" (JASA
  65, 1979, 816-825), Table III (the joints: lengths and end diameters, "measurements made
  with a vernier caliper, a micrometer, and a meter stick") and Table IV (each hole's
  distance from the bell's end, diameter, length, its pad's diameter and lift, the two
  perforated plates' 1 mm holes). Read off the scan by eye, row by row. Each joint is a
  cone between its ends, as the paper models it; the bell's flare is the paper's two cones.
  The staple's 4.7 mm end meets the upper joint's 4.0 mm top, the step the paper notes.
  Kept fixed.
- **The keywork** (which finger or key moves which hole): the fingerings are the
  conservatory oboe's basic chart from the Woodwind Fingering Guide (T. Reichard,
  web: http://www.wfg.woodwind.org/oboe/ob_bas_1.html, _2, _3; the key names from its
  ob_fing.html). Which hole each control moves is my inference, provisional, checked on the
  measured holes' input impedance (every first-open hole a semitone up the scale, the
  fingers on holes 6, 8, 10, 12, 14, 16):
  - the pinky keys close holes 1-4 (Bb: 1, 2; B: 2; C: 3, 4; C#: 4), Eb lifts 5, F lifts 7,
    G# lifts 11, the octave keys lift 19 (the thumb's) and 20 (the side key);
  - R1's ring also closes hole 9 (Plitnik & Strong: hole 9 open below C5, closed for C5);
  - the conservatoire interlocks: R1 lifts the Bb vent (13) unless L3 is down and the C
    vent (15) unless L2 is down, which is what makes 12-|1-- a Bb and 1--|1-- a C;
  - L1's plate (16) has the 1 mm perforation: the half-hole holds the plate down and
    uncovers it (C#5-Eb5); holes 17 and 18 (trill keys) stay shut.
- **The breath**: player Ob1 of Fuks & Sundberg, "Blowing pressures in reed woodwind
  instruments" (KTH TMH-QPSR 3/1996, 41-57; Acustica 1999), Table A5: mouth pressures per
  note at pp / mp / mf / ff on a Marigaux conservatoire oboe (Strasser's maker), the
  ascending and descending arpeggios averaged. Velocity 0 / 0.33 / 0.67 / 1 are those four,
  interpolated in log frequency between their notes.
- **The reed** with the lips on it: Almeida et al.'s measured reed (``double_reed.py``),
  its beating pressure with the lips P_M_PA chosen for playability (the low register
  starting tongued at Ob1's mf), the reed's resonance the player's per note (``find_slots``:
  the middle of each note's slot, as the trumpet's lips). The reed's volume is the one
  value tuned on played pitch (``tune``).

Keys are concert pitch (MIDI); the oboe is in C. Range Bb3-C6 (the WFG chart's first two
octaves).
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from . import double_reed as dr
from .air import FINGER_UP_M, Bore, Event, hz, pitch_hz
from .chalumeau import source_key

CACHE = Path(__file__).resolve().parents[2] / "cache" / "woodwind"
SOURCE = (
    "Plitnik & Strong, JASA 65 (1979) 816-825, Tables III-IV (a Strasser oboe); fingerings: "
    "web: http://www.wfg.woodwind.org/oboe/ob_bas_1.html; breath: Fuks & Sundberg, KTH "
    "TMH-QPSR 3/1996, Table A5 (player Ob1, Marigaux conservatoire)"
)

# Table III: (joint, length cm, diameter large end cm, small end cm, bell-to-small-end cm).
JOINTS = (
    ("bell", 7.32, 3.64, 1.90, 7.32),
    ("bell", 7.53, 1.90, 1.50, 10.85),
    ("lower", 23.83, 1.50, 1.02, 34.68),
    ("upper", 23.17, 1.02, 0.40, 57.85),
    ("staple", 4.68, 0.47, 0.23, 62.53),
)
# Table IV: (no., type, joint, bell-to-hole-centre cm, hole diameter cm, hole length cm,
# cap diameter cm, flange length cm, cap's open height cm, hole in cap diameter cm).
P_S_HOLES = (
    (1, "cap", "bell", 9.72, 1.1, 0.6, 1.30, None, 0.3, None),
    (2, "cap", "lower", 13.72, 1.0, 0.6, 1.30, None, 0.3, None),
    (3, "cap", "lower", 17.11, 0.70, 0.6, 1.00, None, 0.3, None),
    (4, "cap", "lower", 20.57, 0.90, 0.6, 1.20, None, 0.3, None),
    (5, "cap", "lower", 23.60, 0.72, 0.6, 1.00, None, 0.3, None),
    (6, "hole", "lower", 27.59, 0.60, 0.85, None, 0.36, None, None),
    (7, "cap", "lower", 29.24, 0.66, 0.6, 0.95, None, 0.3, None),
    (8, "cap-hole", "lower", 30.49, 0.82, 0.6, 1.20, None, 0.3, 0.10),
    (9, "cap", "lower", 32.06, 0.52, 0.60, 0.80, None, 0.3, None),
    (10, "hole", "lower", 34.03, 0.60, 0.85, None, 0.35, None, None),
    (11, "cap", "upper", 36.97, 0.45, 0.65, 0.75, None, 0.3, None),
    (12, "hole", "upper", 40.04, 0.42, 0.95, None, 0.44, None, None),
    (13, "cap", "upper", 41.60, 0.50, 0.6, 0.75, None, 0.3, None),
    (14, "hole", "upper", 43.35, 0.39, 0.95, None, 0.42, None, None),
    (15, "cap", "upper", 44.42, 0.32, 0.6, 0.75, None, 0.3, None),
    (16, "cap-hole", "upper", 46.23, 0.22, 0.6, 0.95, None, 0.3, 0.10),
    (17, "cap", "upper", 47.42, 0.36, 0.6, 0.75, None, 0.3, None),
    (18, "cap", "upper", 48.45, 0.36, 0.65, 0.75, None, 0.3, None),
    (19, "cap", "upper", 51.41, 0.26, 0.70, 0.70, None, 0.3, None),
    (20, "cap", "upper", 57.02, 0.26, 0.70, 0.70, None, 0.3, None),
)
TOP_CM = 62.53  # the staple's top (where the reed sits), from the bell's end
# The reed's cane channel, from its tip to the staple: Almeida, Vergez & Causse 2007 (JASA
# 121; arXiv:physics/0607011), Fig. 14, the cross-section area of an oboe reed measured on
# a mold of its channel, read off the figure by eye (mm from the tip, mm^2). It ends at the
# constriction (28 mm), 6.6 mm^2 dropping to the staple's 4.2 mm^2 (Plitnik & Strong's
# staple: 4.15 mm^2 at its top). Without it (the reed a volume lump at the staple's top)
# the bore's passive resonances were stretched: the second register 70-240 c sharp, the
# first register's next resonance 2.01-2.08 x its own (2026-11-29, docs/WOODWIND_PLAN.md
# "The oboe").
CHANNEL_MM = (0, 2, 3, 5, 8, 10, 15, 17, 20, 23, 25, 27, 28)
CHANNEL_MM2 = (2.6, 2.8, 2.5, 3.2, 3.7, 4.4, 4.6, 4.8, 5.5, 6.1, 5.8, 6.3, 6.6)
STAPLE_AT_M = CHANNEL_MM[-1] * 1e-3 + 1e-4  # the staple's top from the reed's tip
# The half-hole's perforation (16p) as its own branch at hole 16: a 1 mm hole in the plate
# (Table IV) over the 2.2 mm tone hole. Its length is the plate's thickness (1 mm,
# provisional) plus the tone hole's 6 mm chimney scaled to the perforation's area (the
# same acoustic mass): 1.0 + 6.0 x (0.5 / 1.1)^2 = 2.24 mm.
PERF_T_M = 1.0e-3 + 6.0e-3 * (0.05 / 0.11) ** 2

CONTROLS = (
    "L1", "HH", "L2", "L3",  # left hand: L1's plate, the half-hole (plate down, perforation open)
    "R1", "R2", "R3",
    "Bb", "B", "C", "C#",  # the low pinky keys
    "Eb", "F", "G#",
    "Oct1", "Oct2",  # the thumb's octave key, the side octave key
)  # fmt: skip
CI = {c: i for i, c in enumerate(CONTROLS)}
# Per hole (Table IV's number, "16p" the perforation): standing, links, blockers.
LINKS = {
    1: ("O", ("Bb",), ()),
    2: ("O", ("Bb", "B"), ()),
    3: ("O", ("C",), ()),
    4: ("O", ("C", "C#"), ()),
    5: ("C", ("Eb",), ()),
    6: ("O", ("R3",), ()),
    7: ("C", ("F",), ()),
    8: ("O", ("R2",), ()),  # R2's perforated plate: the finger covers both
    9: ("O", ("R1",), ()),
    10: ("O", ("R1",), ()),
    11: ("C", ("G#",), ()),
    12: ("O", ("L3",), ()),
    13: ("C", ("R1",), ("L3",)),  # the Bb vent
    14: ("O", ("L2",), ()),
    15: ("C", ("R1",), ("L2",)),  # the C vent
    16: ("O", ("L1", "HH"), ()),
    "16p": ("P", ("L1", "HH"), ("L1",)),
    17: ("C", (), ()),
    18: ("C", (), ()),
    19: ("C", ("Oct1",), ()),
    20: ("C", ("Oct2",), ()),
}

L123, R123 = ("L1", "L2", "L3"), ("R1", "R2", "R3")
HALF = ("HH", "L2", "L3")
CHART = {  # concert note -> controls pressed (WFG basic chart, conservatory oboe)
    "A#3": L123 + R123 + ("Bb", "C"),
    "B3": L123 + R123 + ("B", "C"),
    "C4": L123 + R123 + ("C",),
    "C#4": L123 + R123 + ("C#",),
    "D4": L123 + R123,
    "D#4": L123 + R123 + ("Eb",),
    "E4": L123 + ("R1", "R2"),
    "F4": L123 + ("R1", "R2", "F"),
    "F#4": L123 + ("R1",),
    "G4": L123,
    "G#4": L123 + ("G#",),
    "A4": ("L1", "L2"),
    "A#4": ("L1", "L2", "R1"),
    "B4": ("L1",),
    "C5": ("L1", "R1"),
    "C#5": HALF + R123 + ("C#",),
    "D5": HALF + R123,
    "D#5": HALF + R123 + ("Eb",),
    "E5": ("Oct1",) + L123 + ("R1", "R2"),
    "F5": ("Oct1",) + L123 + ("R1", "R2", "F"),
    "F#5": ("Oct1",) + L123 + ("R1",),
    "G5": ("Oct1",) + L123,
    "G#5": ("Oct1",) + L123 + ("G#",),
    "A5": ("Oct2", "L1", "L2"),
    "A#5": ("Oct2", "L1", "L2", "R1"),
    "B5": ("Oct2", "L1"),
    # C6: the chart's alternate -23|12- (web: http://www.wfg.woodwind.org/oboe/ob_alt_2.html).
    # The basic II 1--|1-- speaks cleanly at no embouchure here (0 of 40 cells; the
    # alternate 10, 2026-11-29). G#5 has no clean embouchure on any of the chart's fingerings
    # (an open problem: the octave keys' holes are inferred) and plays a wrong regime.
    "C6": ("L2", "L3", "R1", "R2"),
}
NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


def midi_of(name: str) -> int:
    return 12 * (int(name[-1]) + 1) + NAMES.index(name[:-1])


def name_of(midi: int) -> str:
    return f"{NAMES[midi % 12]}{midi // 12 - 1}"


CHART_MIDI = {midi_of(k): v for k, v in CHART.items()}
NOTES = tuple(sorted(CHART_MIDI))
LOWEST, HIGHEST = NOTES[0], NOTES[-1]


def fingering(midi: int) -> np.ndarray | None:
    controls = CHART_MIDI.get(midi)
    if controls is None:
        return None
    out = np.zeros(len(CONTROLS))
    out[[CI[c] for c in controls]] = 1.0
    return out


HOLE_KEYS = [r[0] for r in P_S_HOLES[:16]] + ["16p"] + [r[0] for r in P_S_HOLES[16:]]
_ROW = {r[0]: r for r in P_S_HOLES}


def _hole(no) -> tuple[float, float, float, float]:
    """(x from the reed's tip m, radius b m, chimney t m, open lift m)."""
    r = _ROW[16 if no == "16p" else no]
    x = STAPLE_AT_M + (TOP_CM - r[3]) / 100
    if no == "16p":
        b = r[9] / 200
        return x, b, PERF_T_M, b / 2
    lift = FINGER_UP_M if r[1] == "hole" else r[8] / 100
    return x, r[4] / 200, r[5] / 100, lift


HOLE_X = tuple(_hole(k)[0] for k in HOLE_KEYS)
HOLE_B = tuple(_hole(k)[1] for k in HOLE_KEYS)
HOLE_T = tuple(_hole(k)[2] for k in HOLE_KEYS)
KEYS = dr.Keys(
    n_controls=len(CONTROLS),
    fingering=fingering,
    standing=tuple(LINKS[k][0] for k in HOLE_KEYS),
    links=tuple(tuple(CI[c] for c in LINKS[k][1]) for k in HOLE_KEYS),
    blockers=tuple(tuple(CI[c] for c in LINKS[k][2]) for k in HOLE_KEYS),
    lift_m=tuple(_hole(k)[3] for k in HOLE_KEYS),
    rng_name="oboe keys",
)


def open_holes(midi: int) -> list:
    """Table IV's holes (and '16p') open for a note's fingering (for checks)."""
    h = dr.hole_heights(KEYS, fingering(midi)[None, :])[0]
    return [k for k, v in zip(HOLE_KEYS, h, strict=True) if v > 0]


def bore_profile() -> tuple[tuple[float, ...], tuple[float, ...]]:
    """(x from the reed's tip m, radius m): the reed's channel (CHANNEL_MM, its area as a
    circle's), then each joint a cone from its small end's distance to the next joint's
    (the bell's mouth for the last). Table III's second bell row lists a length of 7.53
    cm, but its distances put it at 3.53 (10.85 - 7.32); the distances agree with every
    other row's length and the 62.53 cm total, so they are taken. Steps (the channel to
    the staple, the staple to the bore) are two points 0.1 mm apart."""
    xs = [x * 1e-3 for x in CHANNEL_MM]
    rs = [math.sqrt(a * 1e-6 / math.pi) for a in CHANNEL_MM2]
    rows = list(reversed(JOINTS))
    for k, (_name, _length, d_large, d_small, small_cm) in enumerate(rows):
        large_cm = rows[k + 1][4] if k + 1 < len(rows) else 0.0
        x_small = STAPLE_AT_M + (TOP_CM - small_cm) / 100
        x_large = STAPLE_AT_M + (TOP_CM - large_cm) / 100
        if xs and x_small <= xs[-1] + 1e-9:
            x_small = xs[-1] + 1e-4
        xs += [x_small, x_large]
        rs += [d_small / 200, d_large / 200]
    return tuple(xs), tuple(rs)


# --- the breath -------------------------------------------------------------------------

# Fuks & Sundberg 1996, Table A5, player Ob1 (cm H2O), the arpeggio Bb3 D4 F4 Bb4 D5 F5 Bb5
# D6 up and back down, averaged per note (D6 once).
OB1_NOTES = ("A#3", "D4", "F4", "A#4", "D5", "F5", "A#5", "D6")
_OB1 = {  # ascending, then descending from Bb5 to Bb3
    "ff": (41, 46, 52, 56, 62, 68, 69, 80, 70, 62, 56, 46, 45, 41, 42),
    "mf": (40, 43, 47, 48, 52, 57, 57, 62, 59, 54, 48, 43, 39, 38, 38),
    "mp": (37, 39, 41, 42, 45, 50, 51, 53, 52, 49, 44, 40, 38, 37, 35),
    "pp": (39, 40, 41, 41, 45, 48, 46, 50, 46, 45, 43, 41, 41, 39, 39),
}
CM_H2O_PA = 98.0665
DYNAMICS = ("pp", "mp", "mf", "ff")
DYN_VEL = (0.0, 1 / 3, 2 / 3, 1.0)


def ob1_pa(dyn: str) -> np.ndarray:
    """Ob1's pressure per OB1_NOTES at one dynamic, up and down averaged (Pa)."""
    v = _OB1[dyn]
    up, down = np.array(v[:8], float), np.array(v[7:][::-1], float)
    return 0.5 * (up + down) * CM_H2O_PA


def breath_pa(midi: int, vel: float) -> float:
    """Ob1's mouth pressure for a note at a velocity (log frequency, then dynamic,
    interpolated linearly; held beyond the measured notes)."""
    lf = math.log2(hz(midi))
    xs = [math.log2(hz(midi_of(n))) for n in OB1_NOTES]
    per_dyn = [float(np.interp(lf, xs, ob1_pa(d))) for d in DYNAMICS]
    return float(np.interp(min(max(vel, 0.0), 1.0), DYN_VEL, per_dyn))


# --- the instrument ---------------------------------------------------------------------

# The embouchure's beating pressure: provisional, chosen for playability (2026-11-29). The
# threshold of oscillation can't be fitted to Ob1's pp (the first fit's target): with
# Almeida et al.'s stiffness the low register's threshold is 0.3-0.6 of Ob1's pp at every
# p_M (players hold low notes well over threshold) and the fit is ill-posed. A grid over
# p_M, the reed's resonance and damping (docs/WOODWIND_PLAN.md "The oboe") found the low
# notes starting tongued at Ob1's mf around 11-13 kPa: about a third of the reed's 35 kPa
# without lips (S0 1.25 mm^2; Almeida et al.: "around 2 mm^2" is typical).
P_M_PA = 13e3
VOLUME_GUESS_M3 = 0.1e-6  # the blades' give as a lump (the channel is in the bore)
# The embouchure per note, two-dimensional: where the lips sit on the reed (its resonance,
# SLOT_HZ) and how hard they press (its beating pressure, SLOT_PM; Fuks & Sundberg: players
# change the embouchure's tightness with the note and the dynamic). With one beating
# pressure for every note (13 kPa) no reed setting kept both ends clean on the corrected bore
# (2026-11-29: the low notes and A5 want ~0.14 cm^3 and 10 kPa, C6 0.07 and 13 kPa).
SLOT_HZ = tuple(float(round(f)) for f in np.geomspace(1000.0, 4500.0, 10))
SLOT_PM = (9e3, 11e3, 13e3, 16e3)


@dataclass(frozen=True)
class Geometry:
    p_m_pa: float = P_M_PA
    reed_volume_m3: float = VOLUME_GUESS_M3
    reed_hz: float = 1250.0  # the embouchure for a note without a slot
    # (MIDI, the reed's resonance Hz, its beating pressure Pa) per note
    slots: tuple[tuple[int, float, float], ...] = ()

    def bore(self) -> Bore:
        xs, rs = bore_profile()
        return Bore(xs[-1], xs, rs, HOLE_X, HOLE_B, HOLE_T)

    def reed(self) -> dr.Reed:
        return dr.Reed(p_m_pa=self.p_m_pa, volume_m3=self.reed_volume_m3)

    def embouchure(self, midi: int) -> float:
        """Where the lips sit for a note: the reed's resonance, Hz."""
        return next((f for m, f, _ in self.slots if m == midi), self.reed_hz)

    def lip_pressure(self, midi: int) -> float:
        """How hard the lips press for a note: the reed's beating pressure, Pa."""
        return next((pm for m, _, pm in self.slots if m == midi), self.p_m_pa)


def simulate(geo: Geometry, ctl) -> dict[str, np.ndarray]:
    return dr.simulate(geo.bore(), ctl, geo.reed())


def perform(
    geo: Geometry,
    events: list[Event],
    seconds: float,
    seed: int = 1,
    ideal: bool = False,
    start_midi: int | None = None,
    breath=breath_pa,
):
    return dr.perform(
        KEYS,
        HOLE_B,
        events,
        seconds,
        breath,
        seed,
        ideal,
        start_midi,
        geo.embouchure,
        geo.lip_pressure,
    )


def blow(
    geo: Geometry,
    midi: int,
    seconds: float = 0.5,
    vel: float = 2 / 3,
    mouth_pa: float | None = None,
) -> dict:
    """One fingering blown steadily (tongued at 0.02 s); ``mouth_pa`` overrides the breath."""
    ev = [Event(0.02, midi, True, vel), Event(seconds, midi, False)]
    br = breath_pa if mouth_pa is None else (lambda _m, _v: mouth_pa)
    return simulate(geo, perform(geo, ev, seconds + 0.01, ideal=True, breath=br))


def sounding(
    out: dict, midi: int, t0: float = 0.3, t1: float | None = None, tol_c: float = 150.0
) -> float:
    """The played frequency if the note speaks (the staple's AC over 500 Pa rms: below,
    the bore only answers the breath's noise; and its pitch within tol_c of the note),
    else nan."""
    mp = out["mouthpiece"]
    seg = mp[int(t0 * dr.FS_SIM) : (None if t1 is None else int(t1 * dr.FS_SIM))]
    ac = seg - seg.mean()
    if np.sqrt(np.mean(ac**2)) < 500.0:
        return float("nan")
    f = pitch_hz(seg, dr.FS_SIM, hz(midi))
    if not np.isfinite(f) or abs(1200 * math.log2(f / hz(midi))) > tol_c:
        return float("nan")
    if off_harmonic_db(seg, f) > PERIODIC_DB:
        return float("nan")
    return f


# A note "speaks" only if it is periodic: the energy off its harmonic series (under 12 f0)
# at least this far under the energy on it. Bb3 and B3 warbled with +3-4 dB (heard by the
# user): quasi-periodic, a second series ~12 Hz off the harmonics; notes in a wrong regime
# read +26 to +44. Periodic notes read -12 to -50 dB, the breath's noise shaped by the bore
# setting the floor (~-20 at pp and ff, where -20 had rejected notes in tune and steady).
PERIODIC_DB = -10.0


def off_harmonic_db(seg: np.ndarray, f0: float) -> float:
    """The energy off the harmonics of f0 (more than 4 Hz away) re on them, below 12 f0,
    from a Welch spectrum at ~3 Hz resolution."""
    from scipy import signal

    n = min(1 << 15, 1 << int(np.log2(seg.size)))
    f, p = signal.welch(seg - seg.mean(), dr.FS_SIM, nperseg=n)
    harm = np.zeros(f.size, dtype=bool)
    for h in range(1, 13):
        harm |= np.abs(f - h * f0) < max(4.0, 1.5 * dr.FS_SIM / n)
    band = (f > 0.4 * f0) & (f < 12 * f0)
    return float(10 * np.log10(p[band & ~harm].sum() / max(p[band & harm].sum(), 1e-30)))


def played_hz(geo: Geometry, midi: int, vel: float = 2 / 3) -> float:
    """The note held 0.9 s (tongued), measured over 0.45-0.9 s: nan unless it speaks
    periodically within 150 c."""
    return sounding(blow(geo, midi, seconds=0.9, vel=vel), midi, 0.45)


def cents(geo: Geometry, midi: int, vel: float = 2 / 3) -> float:
    f = played_hz(geo, midi, vel)
    return 1200 * math.log2(f / hz(midi)) if np.isfinite(f) else float("nan")


def pmap(fn, items, workers: int):
    if workers <= 1:
        return [fn(x) for x in items]
    from concurrent.futures import ProcessPoolExecutor

    with ProcessPoolExecutor(workers) as ex:
        return list(ex.map(fn, items))


def _cache(name: str) -> Path:
    return CACHE / f"oboe_{name}_{source_key('air.py', 'double_reed.py', 'oboe.py')}.json"


def _slot_row(args) -> list[list[float]]:
    geo, m = args
    return [
        [played_hz(replace(geo, reed_hz=f, p_m_pa=pm, slots=()), m) for f in SLOT_HZ]
        for pm in SLOT_PM
    ]


def most_secure(ok: np.ndarray) -> tuple[int, int] | None:
    """The cell (lip pressure, resonance) a player settles on: among those where the note
    speaks, the one with the most speaking neighbours (8-connected), ties to the nearest
    the speaking cells' centroid. None if none speaks."""
    cells = np.argwhere(ok)
    if cells.size == 0:
        return None
    pad = np.pad(ok.astype(int), 1)
    nb = sum(
        pad[1 + di : 1 + di + ok.shape[0], 1 + dj : 1 + dj + ok.shape[1]]
        for di in (-1, 0, 1)
        for dj in (-1, 0, 1)
        if (di, dj) != (0, 0)
    )
    centroid = cells.mean(axis=0)
    score = [(nb[i, j], -float(np.hypot(i - centroid[0], j - centroid[1]))) for i, j in cells]
    i, j = cells[max(range(len(cells)), key=lambda k: score[k])]
    return int(i), int(j)


def find_slots(
    geo: Geometry | None = None, workers: int = 7, verbose: bool = True, name: str = "slots"
):
    """The player's embouchure per note: the reed's resonance over SLOT_HZ and its
    beating pressure over SLOT_PM, each note tongued at mf; the player settles where the
    note speaks (periodic, within 150 c) most securely (``most_secure``), not where it is
    most in tune (its pitch is a prediction). Cached by the sources (as ``name``);
    ``slot_table`` has the sweep."""
    geo = geo or Geometry()
    path = _cache(name)
    if path.exists():
        d = json.loads(path.read_text())
        return replace(geo, slots=tuple((int(k), f, pm) for k, (f, pm) in d["centre"].items()))
    rows = pmap(_slot_row, [(geo, m) for m in NOTES], workers)
    centre, table = {}, {}
    for m, grid in zip(NOTES, rows, strict=True):
        ok = np.isfinite(np.asarray(grid, dtype=float))
        cell = most_secure(ok)
        if cell is not None:
            centre[m] = (SLOT_HZ[cell[1]], SLOT_PM[cell[0]])
        table[m] = [[None if not np.isfinite(f) else round(f, 2) for f in r] for r in grid]
        if verbose:
            print(f"  {name_of(m)}: {int(ok.sum())} cells speak, slot {centre.get(m)}", flush=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {"reed_hz": SLOT_HZ, "p_m_pa": SLOT_PM, "centre": centre, "played_hz": table},
            indent=1,
        )
    )
    return replace(geo, slots=tuple((m, f, pm) for m, (f, pm) in centre.items()))


def slot_table(name: str = "slots_tuned") -> dict:
    return json.loads(_cache(name).read_text())


def _note_cents(args) -> float:
    geo, m = args
    return cents(geo, m)


def tune(geo: Geometry | None = None, workers: int = 7, verbose: bool = True) -> Geometry:
    """The reed's volume, the one value tuned on played pitch (an oboist chooses and
    places a reed): the slotted notes' mean in tune at mf (secant, steps clipped to
    +-40 %). Cached."""
    geo = geo or find_slots(verbose=verbose)
    path = _cache("reed_volume")
    if path.exists():
        return replace(geo, reed_volume_m3=json.loads(path.read_text())["reed_volume_m3"])
    notes = [m for m, *_ in geo.slots]

    def err(v: float) -> float:
        c = pmap(_note_cents, [(replace(geo, reed_volume_m3=v), m) for m in notes], workers)
        if verbose:
            print(f"  reed volume {v * 1e6:.3f} cm3: {np.round(c, 0)} c", flush=True)
        return float(np.nanmean(c))

    xa, xb = geo.reed_volume_m3, geo.reed_volume_m3 * 1.3
    fa = err(xa)
    fb = fa
    for _ in range(8):
        fb = err(xb)
        if abs(fb) < 0.5 or fb == fa:
            break
        step = max(-0.4 * xb, min(0.4 * xb, -fb * (xb - xa) / (fb - fa)))
        xa, xb, fa = xb, xb + step, fb
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"reed_volume_m3": xb, "mean_cents": fb}))
    return replace(geo, reed_volume_m3=xb)


def instrument(verbose: bool = True) -> Geometry:
    """The slots found, the reed's volume tuned on them, then the slots found again at
    that volume (a note's slot moves with the reed's volume). Each cached."""
    geo = tune(find_slots(verbose=verbose), verbose=verbose)
    return find_slots(geo, verbose=verbose, name="slots_tuned")


def survey(geo: Geometry, vel: float = 2 / 3, workers: int = 7) -> dict[str, dict]:
    """Every note blown: its pitch in cents from equal temperament (A4 = 440)."""
    cs = pmap(_note_cents_vel, [(geo, m, vel) for m in NOTES], workers)
    out = {}
    for m, c in zip(NOTES, cs, strict=True):
        out[name_of(m)] = {
            "cents": None if not np.isfinite(c) else round(c, 1),
            "reed_hz": geo.embouchure(m),
            "lip_pressure_pa": geo.lip_pressure(m),
            "open": [str(h) for h in open_holes(m)],
            "breath_pa": round(breath_pa(m, vel)),
        }
    return out


def _note_cents_vel(args) -> float:
    geo, m, vel = args
    return cents(geo, m, vel)
