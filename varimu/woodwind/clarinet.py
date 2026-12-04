"""A Bb clarinet played by its fingers and keys (sketched 2026-11-29; docs/WOODWIND_PLAN.md).

The clarinet (since 2026-11-30, the user's call, as the designed oboe became the oboe) is the
measured Y250 below with designed register vents (``DESIGN_VENTS``, four switched by the
fingering) and its throat notes fingered right hand down (``THROAT``): docs/WOODWIND_PLAN.md,
"Designing the register vent" and "Crossing the break". The measured instrument stays the
foundation and the reference (``use_vents("y250", "open")``: its holes, keys and chart as
measured, for checks against measured clarinets).

The chalumeau's physics and player (``air.py``) on a real instrument's geometry: the 24
tone holes of a Yamaha Y250 as measured by Moers & Kergomard ("On the cutoff frequency of
clarinet-like instruments. Geometrical versus acoustical regularity", arXiv:1101.4742,
2011, Appendix A, Table 1: each hole's distance from the reed tip, radius, chimney and the
bore's radius there, +-0.02 / 0.04 / 0.005 mm). Hole numbers here are the paper's (1
nearest the bell, 24 the register hole).

What the paper doesn't give is provisional, model knowledge, each marked:
- the mouthpiece: a real one narrows toward the tip (its window and baffle), so it holds
  less air than the bore's cylinder over the same length. Held at the bore's radius from
  the tip, the whole clarinet played 100-190 cents flat, the most where the tube is
  shortest. At low frequencies a mouthpiece acts by its volume, so its deficit is a length
  of bore taken off the top: the reed sits ``mp_short_m`` down a full-width bore (a 50 mm
  chamber of a narrower radius was tried first: it pulled the notes up but made the throat
  notes and the clarion squeak, its added mass detuning the resonances). That length is
  the one tuned value: the paper's Table 2 fingerings in tune on average;
- the bell: a catenoid r = 7.47 mm cosh((x - x0) / 85 mm) from hole 1's measured radius
  (the expansion length 85 mm is the paper's, p. 21, from its ref. [23]) to a 30 mm mouth
  (a Bb clarinet's bell is ~60 mm across). It was tuned for written E3 first, but past a
  ~0.66 m total length the bell hardly moves E3 (it radiates before its end), so it is
  left at its real size;
- the keywork (which finger or key moves which hole) and the chromatic fingerings: the
  Boehm system as I know it, written so that every fingering of the paper's Table 2 opens
  the holes the table lists first; the chromatic notes the table leaves out open one
  closed-standing pad each (F#3: 2, G#3: 4, B3: 7, C#4: 10, D#4: 12, F#4: 17, A#4: the
  throat A key with the register key);
- pads' lift (0.6 b, at least 1.5 mm) and the fingers' (8 mm).

So with one value tuned (the mouthpiece, for the notes' mean), every note's own pitch is
a prediction of the measured instrument: ``survey`` plays them all and compares them with
equal temperament.

Keys are concert pitch (MIDI); the clarinet sounds a tone below written: written E3 (MIDI
52) sounds D3 (50). Range written E3-C6, concert D3-A#5 (the measured Y250's E3-B5: its B5
speaks only softly and its C6 not at all; docs/WOODWIND_PLAN.md).
"""

from __future__ import annotations

import json
import math
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import loudness
from .air import (  # noqa: F401  (re-exported)
    FINGER_UP_M,
    FS_SIM,
    REED_CLOSING_PA,
    Bore,
    Controls,
    Event,
    Keywork,
    hz,
    legato_phrase,
    pitch_hz,
    yin_track,
)
from .air import perform as _perform
from .air import simulate as _simulate
from .chalumeau import source_key

CACHE = Path(__file__).resolve().parents[2] / "cache" / "woodwind"
SOURCE = "web: https://arxiv.org/abs/1101.4742 (Moers & Kergomard 2011, Appendix A, Table 1)"

# Table 1: (no., x mm from the reed tip, hole radius b mm, bore radius a mm, chimney h mm).
Y250_HOLES = (
    (24, 156.50, 1.50, 7.53, 12.50),
    (23, 167.33, 2.46, 7.50, 6.90),
    (22, 193.98, 2.88, 7.46, 6.87),
    (21, 203.51, 2.70, 7.46, 6.66),
    (20, 213.74, 2.47, 7.46, 6.81),
    (19, 231.14, 2.47, 7.46, 6.68),
    (18, 239.66, 3.58, 7.47, 10.23),
    (17, 241.78, 2.48, 7.47, 6.89),
    (16, 252.90, 2.69, 7.47, 8.95),
    (15, 271.38, 2.36, 7.47, 6.91),
    (14, 285.12, 3.44, 7.47, 9.20),
    (13, 287.43, 2.75, 7.47, 6.60),
    (12, 289.95, 2.83, 7.47, 6.67),
    (11, 308.62, 3.94, 7.47, 7.19),
    (10, 318.88, 2.61, 7.47, 6.66),
    (9, 349.86, 3.65, 7.49, 6.08),
    (8, 365.19, 4.13, 7.51, 8.72),
    (7, 370.36, 3.80, 7.52, 6.99),
    (6, 391.39, 4.02, 7.54, 8.66),
    (5, 414.34, 4.91, 7.55, 8.66),
    (4, 446.63, 5.25, 7.53, 5.13),
    (3, 473.60, 6.22, 7.52, 5.27),
    (2, 505.78, 5.70, 7.67, 4.63),
    (1, 544.10, 5.71, 8.40, 4.46),
)
# The bell (provisional, see the module docstring): a catenoid from hole 1's radius.
BELL_R0_M = 7.47e-3  # the upper joint's bore, the catenoid's waist
BELL_M_M = 0.085  # the paper's expansion length
BELL_MOUTH_R_M = 0.030  # the bell's mouth (provisional: a Bb clarinet's ~60 mm)
MP_GUESS_M = 0.030  # the mouthpiece's volume deficit as bore length (tuned)

# The controls, fingers and keys (provisional: the Boehm system).
CONTROLS = (
    "T",  # thumb on its hole (ring)
    "L1", "L2", "L3",  # left hand fingers (rings)
    "R1", "R2", "R3",  # right hand fingers (rings)
    "E",  # E/B key (right little finger)
    "F",  # F/C key
    "F#",  # F#/C# key
    "G#",  # G#/D# key
    "B",  # the key opening hole 7 (B3 / F#5)
    "C#",  # C#/G# key (left little finger)
    "Eb",  # the Eb/Bb (sliver) key
    "F#4",  # the key opening hole 17 (F#4)
    "G#4",  # the throat G# key
    "A",  # the throat A key (also lifts the G# pad)
    "Reg",  # the register key (thumb)
)  # fmt: skip
CI = {c: i for i, c in enumerate(CONTROLS)}
# Per hole (the paper's number): standing ('O' open until pressed shut, 'C' a closed
# pad until lifted), the controls that move it, finger hole (True) or pad.
LINKS = {
    1: ("O", ("E",), False),
    2: ("C", ("F#",), False),
    3: ("O", ("E", "F", "F#"), False),
    4: ("C", ("G#",), False),
    5: ("O", ("R3",), True),
    6: ("O", ("R2",), True),
    7: ("C", ("B",), False),
    8: ("O", ("R1",), True),
    9: ("O", ("R1", "R2", "R3"), False),  # the right hand rings' vent
    10: ("C", ("C#",), False),
    11: ("O", ("L3",), True),
    12: ("C", ("Eb",), False),
    13: ("C", (), False),  # a trill key: never in these fingerings
    14: ("O", ("L2",), True),
    15: ("O", ("L2",), False),  # its ring's vent
    16: ("O", ("L1",), True),
    17: ("C", ("F#4",), False),
    18: ("O", ("T",), True),
    19: ("O", ("T",), False),  # the thumb ring's vent
    20: ("C", ("G#4", "A"), False),
    21: ("C", ("A",), False),
    22: ("C", (), False),
    23: ("C", (), False),
    24: ("C", ("Reg",), False),
}
# The designed register vents (2026-11-30; docs/WOODWIND_PLAN.md, "Designing the register vent";
# the user's rule, as for the oboe: the clarinet needn't copy the Y250, any physical change is
# allowed if it sounds like a clarinet). The clarinet's since the same day (VENTS "designed";
# "y250" the measured instrument). Values "design: optimized" on the engine's clarion attacks
# (scripts/clarinet_register_design.py): the measured vent (r 1.5 mm, chimney 12.5 mm) lets the
# vented first resonance stand as tall as the playing one, which the reed can't tell apart early in
# a note (the growl). Three vents instead, switched by the fingering as a saxophone's octave key
# switches its two vents: the register key opens
# - the lower vent (hole 24 narrowed and shortened) while R1 is down: the clarion B4-F#5 (the
#   chalumeau E3-B3 + the key);
# - a second lower vent, 35 mm lower, too while R3 is down without the G# key: B4-D5, the
#   longest clarion fingerings, which the lower vent alone starts slowly (B4 ~100 ms) and in fast
#   staccato and slurs leaves in the vented first resonance's regime or on the chalumeau note
#   (K. 622 bars 60-61 and 138-140; sized on those passages and the attacks by
#   scripts/clarinet_break_sweep.py --grid split2; "Crossing the break" in the plan);
# - the upper vent, 50 mm higher, while R1 and the A key are up: G5-C6;
# - the throat vent while the A key is down: the throat A#4, whose vent is its own tone hole (a
#   pinhole sends it ~1800 c up). It is the Y250's register vent itself, 10 mm lower, on the back
#   of the tube (hole 23, a side trill key, is at the same height).
# Rows as Y250_HOLES: (no., x mm from the reed tip, b mm, a mm, chimney mm).
VENTS = "designed"
DESIGN_VENTS = {
    25: (25, 106.50, 0.90, 7.53, 2.00),  # the upper vent
    24: (24, 156.50, 1.05, 7.53, 2.50),  # the lower vent
    26: (26, 166.50, 1.50, 7.53, 12.50),  # the throat vent
    27: (27, 191.50, 1.20, 7.53, 2.50),  # the second lower vent
}
DESIGN_REQUIRES = {24: ("R1",), 26: ("A",), 27: ("R3",)}
DESIGN_BLOCKED = {24: ("A",), 25: ("R1", "A"), 27: ("G#", "A")}
# The throat notes' fingering: "rh_down" (the clarinet's: the right hand's rings stay down on
# written G4-A#4, as players cross the break: fewer fingers move, and with the designed vents R1
# keeps the upper vent shut when the register key lifts late), or "open" (the measured Y250's
# chart).
THROAT = "rh_down"
THROAT_NOTES = ("G4", "G#4", "A4", "A#4")
RH_DOWN = ("R1", "R2", "R3")
LINKS[25] = ("C", ("Reg",), False)
LINKS[26] = ("C", ("Reg",), False)
LINKS[27] = ("C", ("Reg",), False)
PAD_LIFT_B = 0.6  # a pad's lift over its hole, x b
PAD_LIFT_MIN_M = 1.5e-3

# The clarinet's reed with the lip on it (2026-12-03, docs/fable/REEDS_FINDINGS.md R3b and
# HANDOFF_REEDS_ADOPT.md step 1), set for its runs in place of ``air.REED_F_HZ`` /
# ``air.REED_DAMPING_S`` (the chalumeau's, unchanged). The lip damps a clarinet reed from q_r 0.05
# bare to 1.54 at high lip pressure (Gazengel et al. as cited by Karkar, Vergez & Cochelin 2012,
# web: https://arxiv.org/abs/1202.2562, Sec. 4.2), and a strongly damped reed always gives the
# first register (Silva et al. 2008, web: https://arxiv.org/abs/0810.2870): with q_r 0.38 (2500 Hz,
# 6000 1/s, chosen by ear) the twelfth's mode grew as fast as the fundamental on written E4-G4, and
# slurs down across the break stayed on it. The place: design, chosen on the phrase bench
# (scripts/clarinet_reed_attack_tune.py), q_r 0.95 inside Gazengel's lipped range.
# The attack: every tongued note (from silence) is blown ATTACK_OVER over its breath from the key
# until ATTACK_HOLD_S after the tongue leaves, back over ATTACK_FALL_S (a raised cosine). Sources:
# the oboe's pre-tone overshoot, 3-7 cm H2O over the steady pressure (Fuks & Sundberg 1996, KTH
# TMH-QPSR 37(3), Fig. 7; 15 % of 2 kPa is 3 cm H2O); clarinettists' accents ~3.0 kPa against ~2.6
# (Li, Almeida, Smith & Wolfe 2016, JASA 139, 825). The amounts: design, tuned with the reed on
# the phrase bench. The tongue's own release is the engine's 4 ms (the user's by ear: a 0.5 ms
# release popped, docs/fable/REEDS_FINDINGS.md "After the user's listening").
# The clarinet's since 2026-12-03 (the user, by ear: "damped sounds good, let's go with it"); it
# replaced 2500 Hz, 6000 1/s and no overshoot (the bench 440 ok / 11 wrong; this reed 447 / 0).
# Fable's first point was (1800, 11300, 0.15): 15 late notes, B5 / C6 at p 30-40 c flat; the
# bench's best (docs/WOODWIND_PLAN.md "The reeds' fixes"): (f Hz, g 1/s, over, hold s, fall s).
REED = (1600.0, 9550.0, 0.20, 0.030, 0.060)  # q_r = g / w_r = 0.95
REED_F_HZ, REED_DAMPING_S, ATTACK_OVER, ATTACK_HOLD_S, ATTACK_FALL_S = REED
# The reed rolls onto the lay instead of shutting at p_M (``air.REED_ROLL``, fitted to Dalmont,
# Gilbert & Ollivier 2003's measured opening; docs/CLARINET_DEPTH_PLAN.md step 3). The clarinet's
# since 2026-12-03, the user by ear: "much better although darker"; the chalumeau and the rest of
# air.py keep it off. False: the clarinet before (its tuning and loudness table kept apart,
# ``reed_tag``).
REED_ROLL = True
# The embouchure (since 2026-12-03, the user's call with the players' breath,
# docs/CLARINET_DEPTH_PLAN.md "Folding the roll in"): Dalmont, Gilbert & Ollivier 2003's middle
# (JASA 114, Table 1 / Sec. 4.5, Figs. 7-9): H0 0.6 mm, k 100 mbar/mm so p_M 6.0 kPa, w 0.95 x 14
# mm; the reed's dynamics above kept (k unchanged, so its mass per area too). It replaced air.py's
# H0 0.4 mm / p_M 4 kPa / w 12 mm (still the chalumeau's), whose threshold sat under real players'
# softest pressures: with the roll, the players' pp came out loud and written B4 broke at their mf
# (reports/woodwind/depth/pa_levels/). The clarinet sets these, its f / g and the roll on ``air``
# for its runs and its player (``air_reed``).
EMBOUCHURE = (6000.0, 0.6e-3, 13.3e-3)  # (p_M Pa, H0 m, w m)
REED_P_M_PA, REED_H0_M, REED_W_M = EMBOUCHURE
# The flow the reed's own motion pumps into the mouthpiece (``air.REED_SWEPT_M2``, both engines),
# given as Nederveen's length correction: the reed's induced flow lengthens a clarinet by Delta l
# = rho c^2 S_r / (K_a S) (the flow S_r dy/dt with y = p / K_a below the reed's resonance: the
# low-frequency limit of Silva, Kergomard, Vergez & Gilbert 2008's Eqs. 27-28, web:
# https://arxiv.org/abs/0810.2870), and Sec. III.B there: "Nederveen linked Delta l to reed
# strength (or hardness): Delta l may approximately vary from 6 mm (strong reeds) to 9 mm (softer
# reeds)"; "Dalmont et al. reported typical values of 10 mm for a clarinet". So S_r from the
# embouchure's stiffness per area K_a = p_M / H0 and the mouthpiece's bore (``swept_m2``; 7.5 mm,
# Nederveen's middle: 0.95 cm^2 on Dalmont's embouchure, a 7.53 mm bore).
# 0: off (the clarinet since the tone fit of 2026-11-29, which took it
# out when the reed struck a rigid lay; docs/CLARINET_DEPTH_PLAN.md "The squeak"). Its tuning and
# loudness table are kept apart (``reed_tag``). Candidate, not the default: the user's ear first.
REED_SWEPT_DL_M = 0.0
SWEPT_NEDERVEEN_DL_M = 7.5e-3


def swept_m2(dl_m: float | None = None) -> float:
    """The reed's swept area (m^2) for a length correction (``REED_SWEPT_DL_M`` unless given):
    S_r = Delta l K_a S / (rho c^2), K_a = p_M / H0, S the bore's area at the reed."""
    from . import air

    dl = REED_SWEPT_DL_M if dl_m is None else dl_m
    k_a = REED_P_M_PA / REED_H0_M
    s = math.pi * (HOLES[0][3] * 1e-3) ** 2
    return dl * k_a * s / (air.RHO * air.C**2)


@contextmanager
def air_reed():
    """``air``'s reed constants set to the clarinet's (f, g, the roll, the embouchure) for the
    block: the engine and the breath law (gamma x p_M) read them at call time."""
    from . import air

    names = (
        "REED_F_HZ", "REED_DAMPING_S", "REED_ROLL", "REED_CLOSING_PA", "REED_OPENING_M",
        "REED_WIDTH_M", "REED_SWEPT_M2",
    )  # fmt: skip
    vals = (
        REED_F_HZ, REED_DAMPING_S, REED_ROLL, REED_P_M_PA, REED_H0_M, REED_W_M, swept_m2(),
    )  # fmt: skip
    keep = [getattr(air, k) for k in names]
    try:
        for k, v in zip(names, vals, strict=True):
            setattr(air, k, v)
        yield
    finally:
        for k, v in zip(names, keep, strict=True):
            setattr(air, k, v)


def use_embouchure(
    p_m_pa: float = EMBOUCHURE[0],
    opening_m: float = EMBOUCHURE[1],
    width_m: float = EMBOUCHURE[2],
    roll: bool = True,
) -> None:
    """Sets the clarinet's embouchure and roll for an experiment (default: the clarinet's); its
    tuning and loudness table are kept per reed (``reed_tag``). Pool workers must call it too."""
    global REED_P_M_PA, REED_H0_M, REED_W_M, REED_ROLL
    REED_P_M_PA, REED_H0_M, REED_W_M, REED_ROLL = (
        float(p_m_pa),
        float(opening_m),
        float(width_m),
        roll,
    )
    loudness.CLARINET_TABLE = loudness_table_name()


def use_reed(reed: tuple[float, float, float, float, float] = REED) -> None:
    """Sets the clarinet's reed and attack for an experiment (any (f Hz, g 1/s, over, hold s,
    fall s); default ``REED``, the clarinet's); ``tune`` and the loudness table are kept per
    reed. Pool workers must call it too (module state)."""
    global REED_F_HZ, REED_DAMPING_S, ATTACK_OVER, ATTACK_HOLD_S, ATTACK_FALL_S
    REED_F_HZ, REED_DAMPING_S, ATTACK_OVER, ATTACK_HOLD_S, ATTACK_FALL_S = map(float, reed)
    loudness.CLARINET_TABLE = loudness_table_name()


def reed_tag() -> str:
    """'' for the clarinet's reed; else what differs (the tuning and loudness caches' tag)."""
    tag = (
        ""
        if (REED_F_HZ, REED_DAMPING_S) == REED[:2]
        else f"_reed{REED_F_HZ:.0f}_{REED_DAMPING_S:.0f}"
    )
    if not REED_ROLL:
        tag += "_noroll"
    if (REED_P_M_PA, REED_H0_M, REED_W_M) != EMBOUCHURE:
        tag += f"_pm{REED_P_M_PA:.0f}_h{REED_H0_M * 1e6:.0f}_w{REED_W_M * 1e5:.0f}"
    if REED_SWEPT_DL_M:
        tag += f"_swept{REED_SWEPT_DL_M * 1e4:.0f}"
    return tag


def use_swept(dl_m: float = 0.0) -> None:
    """Sets the reed's induced flow as Nederveen's length correction (m; 0 = off, the clarinet's;
    ``SWEPT_NEDERVEEN_DL_M`` the candidate). Pool workers must call it too (module state)."""
    global REED_SWEPT_DL_M
    REED_SWEPT_DL_M = float(dl_m)
    loudness.CLARINET_TABLE = loudness_table_name()


def loudness_table_name() -> str:
    vent = f"_lower{LOWER_VENT}" if LOWER_VENT != "designed" else ""
    return f"clarinet_loudness{vent}{reed_tag()}.json"


ALL = ("T", "L1", "L2", "L3", "R1", "R2", "R3")
CHALUMEAU = {  # written note -> controls pressed (without the register key)
    "E3": ALL + ("E",),
    "F3": ALL + ("F",),
    "F#3": ALL + ("F#",),
    "G3": ALL,
    "G#3": ALL + ("G#",),
    "A3": ("T", "L1", "L2", "L3", "R1", "R2"),
    "A#3": ("T", "L1", "L2", "L3", "R1"),
    "B3": ("T", "L1", "L2", "L3", "R1", "B"),
    "C4": ("T", "L1", "L2", "L3"),
    "C#4": ("T", "L1", "L2", "L3", "C#"),
    "D4": ("T", "L1", "L2"),
    "D#4": ("T", "L1", "L2", "Eb"),
    "E4": ("T", "L1"),
    "F4": ("T",),
    "F#4": ("T", "F#4"),
    "G4": (),
    "G#4": ("G#4",),
    "A4": ("A",),
    "A#4": ("A", "Reg"),
}
NAMES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def midi_of(name: str) -> int:
    n = NAMES[name[0]] + (1 if "#" in name else 0)
    return 12 * (int(name[-1]) + 1) + n


def name_of(midi: int) -> str:
    names = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
    return f"{names[midi % 12]}{midi // 12 - 1}"


def _chart() -> dict[int, tuple[str, ...]]:
    """Written MIDI -> controls: the chalumeau and throat as listed, the clarion (written B4
    to B5) as the chalumeau a twelfth down plus the register key, the throat notes as
    ``THROAT`` says. Written C6 (F4 + the register key) speaks with the designed vents; on
    the measured Y250's it doesn't: the reed stays in the vented first resonance's regime at
    any blowing pressure (docs/WOODWIND_PLAN.md, "The clarion's attacks")."""
    chart = {midi_of(k): v for k, v in CHALUMEAU.items()}
    if THROAT == "rh_down":
        for w in THROAT_NOTES:
            chart[midi_of(w)] = CHALUMEAU[w] + RH_DOWN
    elif THROAT != "open":
        raise ValueError(f"unknown throat fingering {THROAT!r}")
    for w in range(midi_of("B4"), midi_of("B5") + 1):
        chart[w] = chart[w - 19] + ("Reg",)
    if VENTS == "designed":  # written C6 speaks with the designed vents
        chart[midi_of("C6")] = chart[midi_of("F4")] + ("Reg",)
    return chart


CHART = _chart()
WRITTEN_SHIFT = 2  # a Bb clarinet sounds a major second below written


def fingering(concert_midi: int) -> np.ndarray | None:
    controls = CHART.get(concert_midi + WRITTEN_SHIFT)
    if controls is None:
        return None
    out = np.zeros(len(CONTROLS))
    out[[CI[c] for c in controls]] = 1.0
    return out


def open_holes(concert_midi: int) -> list[int]:
    """The hole numbers open for a note's fingering (for checks)."""
    pressed = fingering(concert_midi)
    req = DESIGN_REQUIRES if VENTS == "designed" else {}
    blk = DESIGN_BLOCKED if VENTS == "designed" else {}
    out = []
    for no in (r[0] for r in HOLES):
        st, links, _ = LINKS[no]
        down = any(pressed[CI[c]] for c in links)
        if no in req:
            down = down and any(pressed[CI[c]] for c in req[no])
        if no in blk:
            down = down and not any(pressed[CI[c]] for c in blk[no])
        if (st == "O" and not down) or (st == "C" and down):
            out.append(no)
    return out


# The designed lower vent's size (2026-12-03, docs/CLARINET_DEPTH_PLAN.md "Written B4"): "designed"
# (``DESIGN_VENTS[24]``, the clarinet's: b 1.05 mm, chimney 2.5 mm, sized on the attacks under the
# 4 kPa reed) or "y250" (hole 24 as measured, Moers & Kergomard's Table 1: b 1.5 mm, chimney
# 12.5 mm). Under Dalmont's embouchure with the roll the narrowed vent leaves written B4 weak (it
# speaks from 2.6 kPa, 8 dB under its neighbours at mf, falling above 4 kPa); the measured one
# doesn't, but brings back the growl on tongued E5 / F5 (the phrase bench: 31 late). "redesigned"
# (b 1.05 mm, chimney 6.0 mm; design: optimized under today's reed by
# scripts/clarinet_lower_vent.py: B4 speaks from 2.5 kPa, 78 dB at mf, rising to ff; the tongued
# B4-F5 attacks 1 of 70 over 50 ms). Candidates, not the default: the user's ear first.
LOWER_VENT = "designed"
LOWER_VENTS = {"redesigned": (24, 156.50, 1.05, 7.53, 6.00)}


def _holes(vents: str) -> list[tuple]:
    """The hole table top to bottom (as the paper lists it) for a vent design."""
    if vents == "y250":
        return list(Y250_HOLES)
    if vents != "designed":
        raise ValueError(f"unknown vents {vents!r}")
    design = dict(DESIGN_VENTS)
    if LOWER_VENT == "y250":
        design.pop(24)
    elif LOWER_VENT in LOWER_VENTS:
        design[24] = LOWER_VENTS[LOWER_VENT]
    elif LOWER_VENT != "designed":
        raise ValueError(f"unknown lower vent {LOWER_VENT!r}")
    rows = [design.get(r[0], r) for r in Y250_HOLES]
    added = [v for no, v in design.items() if no > 24]
    return sorted(rows + added, key=lambda r: r[1])


def _keywork(holes: list[tuple], vents: str) -> Keywork:
    req = DESIGN_REQUIRES if vents == "designed" else {}
    blk = DESIGN_BLOCKED if vents == "designed" else {}
    extra = {}
    if req or blk:
        extra = {
            "requires": tuple(tuple(CI[c] for c in req.get(r[0], ())) for r in holes),
            "blocked_by": tuple(tuple(CI[c] for c in blk.get(r[0], ())) for r in holes),
        }
    return Keywork(
        n_controls=len(CONTROLS),
        fingering=fingering,
        standing=tuple(LINKS[r[0]][0] for r in holes),
        links=tuple(tuple(CI[c] for c in LINKS[r[0]][1]) for r in holes),
        lift_m=tuple(
            FINGER_UP_M if LINKS[r[0]][2] else max(PAD_LIFT_B * r[2] * 1e-3, PAD_LIFT_MIN_M)
            for r in holes
        ),
        rng_name="clarinet keys",
        **extra,
    )


HOLES = _holes(VENTS)
HOLE_B = tuple(r[2] * 1e-3 for r in HOLES)
KEYWORK = _keywork(HOLES, VENTS)


def use_vents(vents: str, throat: str | None = None) -> None:
    """Switches the instrument's register vents: "designed" (``DESIGN_VENTS``, the clarinet's;
    written C6 joins the chart) or "y250" (the measured clarinet), and the throat notes' fingering
    (``THROAT``; None keeps it). Rebuilds the hole table, the keywork, the chart and the note
    list; ``tune`` caches each apart. Pool workers must
    call it too (module state)."""
    global VENTS, HOLES, HOLE_B, KEYWORK, CHART, NOTES, THROAT
    VENTS = vents
    if throat is not None:
        THROAT = throat
    HOLES = _holes(vents)
    HOLE_B = tuple(r[2] * 1e-3 for r in HOLES)
    KEYWORK = _keywork(HOLES, vents)
    CHART = _chart()
    NOTES = tuple(sorted(w - WRITTEN_SHIFT for w in CHART))


def use_lower_vent(name: str = "designed") -> None:
    """Sets ``LOWER_VENT`` ("designed", the clarinet's, or "y250") and rebuilds the instrument
    (``use_vents``); ``tune`` caches each apart. Pool workers must call it too."""
    global LOWER_VENT
    LOWER_VENT = name
    use_vents(VENTS)
    loudness.CLARINET_TABLE = loudness_table_name()


@dataclass(frozen=True)
class Geometry:
    mp_short_m: float = MP_GUESS_M  # the mouthpiece's volume deficit as bore length
    mouth_r_m: float = BELL_MOUTH_R_M

    @property
    def length_m(self) -> float:
        """Reed tip to the bell's mouth, in the measured coordinates."""
        x1, r1 = HOLES[-1][1] * 1e-3, HOLES[-1][3] * 1e-3
        x0 = x1 - BELL_M_M * math.acosh(r1 / BELL_R0_M)
        return x0 + BELL_M_M * math.acosh(self.mouth_r_m / BELL_R0_M)

    def bore(self) -> Bore:
        """In the bore's own coordinates: the measured positions less mp_short_m."""
        d = self.mp_short_m
        length = self.length_m - d
        x_top = HOLES[0][1] * 1e-3 - d
        x_holes = [r[1] * 1e-3 - d for r in HOLES]
        r_holes = [r[3] * 1e-3 for r in HOLES]
        x1, r1 = x_holes[-1], r_holes[-1]
        x0 = x1 - BELL_M_M * math.acosh(r1 / BELL_R0_M)
        xb = np.linspace(x1, length, 40)[1:]
        rb = BELL_R0_M * np.cosh((xb - x0) / BELL_M_M)
        return Bore(
            length,
            (0.0, x_top, *x_holes[1:], *xb),
            (r_holes[0], r_holes[0], *r_holes[1:], *rb),
            tuple(x_holes),
            HOLE_B,
            tuple(r[4] * 1e-3 for r in HOLES),
        )

    def mouth_radius_m(self) -> float:
        bore = self.bore()
        return float(bore.radius(np.array([bore.length_m]))[0])


def simulate(
    geo: Geometry, ctl: Controls, tract=None, engine: str | None = None
) -> dict[str, np.ndarray]:
    """``tract``: the player's airway (``varimu.woodwind.tract``; None, the default: the mouth
    an ideal pressure source. The neutral tract, ``tract.from_story`` with the schwa, matches
    Fritz & Wolfe's clarinettists but changes little: a few cents, under 1 dB;
    docs/WOODWIND_PLAN.md). ``engine``: "rust" (the default, ``reed_rust.ENGINE``: circuitsim's
    loop, ~within 1e-9 of the reference) or "python" (``air.simulate``, the reference)."""
    from . import reed_rust

    with air_reed():
        if reed_rust.check_engine(engine) == "python":
            return _simulate(geo.bore(), ctl, tract)
        return reed_rust.simulate_single(geo.bore(), ctl, tract)


def tongued_onsets(events: list[Event]) -> list[float]:
    """The key times of the notes ``air.perform`` tongues (a note from silence: no key held)."""
    out: list[float] = []
    held: list[int] = []
    playable = [e for e in events if KEYWORK.fingering(e.midi) is not None]
    for e in sorted(playable, key=lambda e: (e.t_s, e.on)):
        if e.on:
            if not held:
                out.append(e.t_s)
            held = [h for h in held if h != e.midi] + [e.midi]
        else:  # air.perform's "sounding" is "a key held"
            held = [h for h in held if h != e.midi]
    return out


def attack_overshoot(ctl: Controls, onsets: list[float], over: float | None = None) -> Controls:
    """The breath ``ATTACK_OVER`` over the note's from each tongued key until ``ATTACK_HOLD_S``
    after the tongue leaves (``air.TONGUE_DELAY_S`` after the key), back over ``ATTACK_FALL_S``."""
    from dataclasses import replace

    from . import air

    over = ATTACK_OVER if over is None else over
    if not onsets or over == 0:
        return ctl
    t = np.arange(ctl.mouth_pa.size) / FS_SIM
    gain = np.ones_like(t)
    for t0 in onsets:
        x = (t - (t0 + air.TONGUE_DELAY_S + ATTACK_HOLD_S)) / ATTACK_FALL_S
        bump = np.where(
            t < t0, 0.0, np.where(x < 0, 1.0, 0.5 + 0.5 * np.cos(np.pi * np.clip(x, 0, 1)))
        )
        gain *= 1 + over * bump
    return replace(ctl, mouth_pa=ctl.mouth_pa * gain)


# The breath between tongued notes (docs/CLARINET_DEPTH_PLAN.md, the order's step 4 / D7): "smooth"
# (the clarinet's: ``air.perform``'s ramps, held ``air.BREATH_HOLD_S`` then off, and the attack's
# overshoot on every note tongued after a release) or "measured", Pàmies-Vilà, Hofmann &
# Chatziioannou 2018 (Front. Psychol. 9:617, Table 1 and Sec. 3.1-3.3; eleven players): between two
# notes the tongue stops (a key released, the next pressed within ``GESTURE_MAX_GAP_S``), the
# blowing pressure doesn't stop or bump: in portato it is constant ("no significant pressure
# variation" between notes; their T_c 37 ms), in staccato it dips by P_d, a share of the condition's
# mean blowing pressure p̂_m: slow (T_c 347 ms) 1.2 / 2.7 kPa at piano, 2.2 / 3.8 at forte; fast
# (T_c 115 ms) 1.1 / 2.7 and 0.8 / 4.2. Here the share is interpolated linearly in the tongue's
# contact time T_c (the release to the next key plus ``air.TONGUE_DELAY_S``) between those three
# classes (portato's 0; flat beyond) and in the note's breath between their piano (2.7 kPa) and
# forte (4.0, between 3.8 and 4.2): that interpolation is an assumption. The dip falls as a raised
# cosine from the release to the gap's middle and rises back to the next note's pressure by the
# tongue's release. The overshoot only on notes after a longer silence (a phrase's start).
# Candidate, not the default: the user's ear first.
GESTURES = "smooth"
GESTURE_MAX_GAP_S = 0.40  # their slow staccato's T_c 347 ms + 2 sd (27 ms), rounded
GESTURE_TC_S = (0.037, 0.115, 0.347)  # Table 1: portato; staccato fast, slow (technique I)
GESTURE_DIP = ((0.0, 0.0), (1.1 / 2.7, 0.8 / 4.2), (1.2 / 2.7, 2.2 / 3.8))  # P_d / p̂_m (p, f)
GESTURE_P_KPA = (2.7, 4.0)  # their piano and forte blowing pressures


def gesture_breath(
    ctl: Controls, events: list[Event], seconds: float, gamma
) -> tuple[Controls, list[float]]:
    """``ctl`` with the breath between tongued notes as ``GESTURES`` "measured" says (above), and
    the key times of the notes still to get the attack's overshoot (those after a silence longer
    than ``GESTURE_MAX_GAP_S``, or the first). ``gamma(midi, vel)``: the breath law in use (x
    p_M)."""
    from dataclasses import replace

    from . import air

    old = loudness.breath_track(KEYWORK, events, seconds, gamma)
    new = old.copy()
    playable = sorted(
        (e for e in events if KEYWORK.fingering(e.midi) is not None), key=lambda e: (e.t_s, e.on)
    )
    pm = air.REED_CLOSING_PA
    held: list[int] = []
    last_off: tuple[float, float] | None = None  # (time, breath Pa) of the last release to silence
    onsets: list[float] = []
    for e in playable:
        if e.on:
            if not held:
                gap = None if last_off is None else e.t_s - last_off[0]
                if gap is None or gap > GESTURE_MAX_GAP_S:
                    onsets.append(e.t_s)
                else:
                    p0, p1 = last_off[1], gamma(e.midi, e.vel) * pm
                    tc = gap + air.TONGUE_DELAY_S
                    p_kpa = 0.5 * (p0 + p1) / 1e3
                    w = float(np.clip((p_kpa - GESTURE_P_KPA[0]) / np.diff(GESTURE_P_KPA)[0], 0, 1))
                    by_tc = [(1 - w) * lo + w * hi for lo, hi in GESTURE_DIP]
                    dip = float(np.interp(tc, GESTURE_TC_S, by_tc))
                    i0 = int(round(last_off[0] * FS_SIM))
                    i2 = min(int(round((e.t_s + air.TONGUE_DELAY_S) * FS_SIM)), new.size)
                    i1 = (i0 + i2) // 2
                    x = np.arange(i0, i2)
                    down = 0.5 - 0.5 * np.cos(np.pi * (x - i0) / max(i1 - i0, 1))
                    up = 0.5 - 0.5 * np.cos(np.pi * (x - i1) / max(i2 - i1, 1))
                    low = p0 * (1 - dip)
                    seg = np.where(x < i1, p0 + (low - p0) * down, low + (p1 - low) * up)
                    new[i0:i2] = seg
                    # the note's own level from the tongue's release on (no BREATH_ON ramp: the
                    # breath is there already)
                    j = int(round((e.t_s + air.BREATH_ON_S) * FS_SIM))
                    new[i2 : max(j, i2)] = p1
            held = [h for h in held if h != e.midi] + [e.midi]
        else:
            was = held[-1] if held else None
            held = [h for h in held if h != e.midi]
            if e.midi == was and not held:
                i = min(int(round(e.t_s * FS_SIM)), old.size - 1)
                last_off = (e.t_s, float(old[i]))
    if np.array_equal(old, new):
        return ctl, onsets
    ratio = np.divide(ctl.mouth_pa, old, out=np.ones_like(old), where=old > 0)
    return replace(ctl, mouth_pa=new * ratio), onsets


# How a note before a silence ends (2026-12-03, third session; docs/CLARINET_DEPTH_PLAN.md "Ending a
# note"): "tongue" (the clarinet's: the tongue stops the reed at the key's release, Pàmies-Vilà et
# al. 2018's technique I) or "breath" (their technique II, Table 1, slow staccato: the player lowers
# the mouth pressure until the reed stops, p̂_m at the sound's end 1.7 (0.3) kPa, and the tongue
# touches the reed only after the sound has ended, T_ce -137 (64) ms; the release, the mouthpiece's
# envelope 95 % -> 5 %, 152 (47) ms against technique I's 110 (21)). Here the mouth pressure falls
# as a raised cosine over the note's last ``BREATH_RELEASE_S`` (at most half the note) to nothing at
# the key's release, stays off, and rebuilds behind the tongue over ``air.BREATH_ON_S`` at the next
# key. Which notes is the music's (the keys' timing can't tell it: technique II's key gap is
# portato's), so ``perform``'s ``releases`` takes "breath" (every note before a silence), "tongue"
# or the key release times of the notes the breath ends (a score's reading). At fast tempi every
# player used the tongue. ``BREATH_RELEASE_S`` fitted on their melody's slow staccato with technique
# II's timing (``clarinet_depth.py release``): at 0.25 s T_ce -123 / -89 ms, T_sil 180 / 149 ms,
# p̂_m;e 1.46 / 1.31 kPa (p / f), inside their deviations; the release 72 / 101 ms to the note's
# steady level, short of their 152 (the tongue's here 81 / 98). Phrase ends weren't measured ("the
# last note release of every musical phrase is omitted"). Candidate, not the default.
RELEASES = "tongue"
BREATH_RELEASE_S = 0.25


def breath_release(
    ctl: Controls, events: list[Event], seconds: float, only: list[float] | None = None
) -> Controls:
    """``ctl`` with the notes before a silence ended by the breath (above): every one, or those
    whose key is released at a time in ``only`` (within 1 ms); the rest as they are."""
    from dataclasses import replace

    from . import air

    playable = sorted(
        (e for e in events if KEYWORK.fingering(e.midi) is not None), key=lambda e: (e.t_s, e.on)
    )
    mouth = ctl.mouth_pa.copy()
    n = mouth.size
    held: list[int] = []
    note_on = 0.0
    ends: list[tuple[float, float]] = []  # (the sounding note's start, its release)
    for e in playable:
        if e.on:
            note_on = e.t_s  # the newest key sounds from its press (a slur's next note too)
            held = [h for h in held if h != e.midi] + [e.midi]
        else:
            was = held[-1] if held else None
            held = [h for h in held if h != e.midi]
            if e.midi == was and not held:
                ends.append((note_on, e.t_s))
    onsets = [e.t_s for e in playable if e.on]
    for start, off in ends:
        nxt = next((t for t in onsets if t > off), seconds)
        if only is not None and not any(abs(off - t) < 1e-3 for t in only):
            continue
        r = min(BREATH_RELEASE_S, 0.5 * (off - start))
        i0, i1 = int(round((off - r) * FS_SIM)), min(int(round(off * FS_SIM)), n)
        i2 = min(int(round(nxt * FS_SIM)), n)
        x = np.arange(i0, i1)
        mouth[i0:i1] *= 0.5 + 0.5 * np.cos(np.pi * (x - i0) / max(i1 - i0, 1))
        mouth[i1:i2] = 0.0
        j = min(i2 + int(round(air.BREATH_ON_S * FS_SIM)), n)
        if j > i2:  # the next note's breath rebuilt from nothing behind the tongue
            w = np.arange(1, j - i2 + 1) / (j - i2)
            mouth[i2:j] *= 0.5 - 0.5 * np.cos(np.pi * w)
    return replace(ctl, mouth_pa=mouth)


def perform(
    events: list[Event],
    seconds: float,
    seed: int = 1,
    ideal: bool = False,
    start_midi: int | None = None,
    law: str = "players",
    attack: bool = True,
    gestures: str | None = None,
    releases: str | list[float] | None = None,
) -> Controls:
    """``air.perform`` on the clarinet's keywork. ``law``: "players" (the default since 2026-12-03)
    the players' pascals from mf up and each note's level curve below (``loudness.clarinet_players_
    gamma``); "level" (2026-12-01 to 12-03) the
    breath below mf per note from its measured level curve, pp ~11 dB under the note's mf
    (``loudness.clarinet_gamma``; from mf up, and so at every velocity >= 0.25, bit for bit
    the old law); "linear" ``air.perform``'s own (0.47-0.60 p_M). ``attack``: the breath's
    overshoot on tongued notes (``attack_overshoot``; False: the breath as the law gives it).
    ``gestures``: the breath between tongued notes, "smooth" or "measured" (``GESTURES`` unless
    given; ``gesture_breath``). ``releases``: how a note before a silence ends, "tongue",
    "breath", or the key release times of the notes the breath ends (``RELEASES`` unless given;
    ``breath_release``)."""
    gestures = GESTURES if gestures is None else gestures
    releases = RELEASES if releases is None else releases
    onsets = tongued_onsets(events)
    with air_reed():
        ctl = _perform(KEYWORK, HOLE_B, events, seconds, seed, ideal, start_midi)
        laws = {
            "players": loudness.clarinet_players_gamma,
            "level": loudness.clarinet_gamma,
            "linear": lambda _m, v: loudness.linear_gamma(v),
        }
        if law != "linear":
            ctl = loudness.reshape_breath(ctl, KEYWORK, events, seconds, laws[law])
        if gestures == "measured":
            ctl, onsets = gesture_breath(ctl, events, seconds, laws[law])
        elif gestures != "smooth":
            raise ValueError(f"unknown gestures {gestures!r}")
    if attack:
        ctl = attack_overshoot(ctl, onsets)
    if releases == "breath":
        ctl = breath_release(ctl, events, seconds)
    elif not isinstance(releases, str):
        ctl = breath_release(ctl, events, seconds, list(releases))
    elif releases != "tongue":
        raise ValueError(f"unknown releases {releases!r}")
    return ctl


def blow(
    geo: Geometry, midi: int, seconds: float = 0.4, vel: float = 0.4, law: str = "players"
) -> dict:
    """One fingering blown steadily (tongued at 0.02 s); ``law`` as ``perform``'s."""
    ev = [Event(0.02, midi, True, vel), Event(seconds, midi, False)]
    return simulate(geo, perform(ev, seconds + 0.01, ideal=True, law=law))


def played_hz(geo: Geometry, midi: int, vel: float = 0.4) -> float:
    out = blow(geo, midi, vel=vel)
    i0 = int(0.2 * FS_SIM)
    return pitch_hz(out["mouthpiece"][i0 : int(0.4 * FS_SIM)], FS_SIM, hz(midi))


LOWEST = midi_of("E3") - WRITTEN_SHIFT  # concert D3
NOTES = tuple(sorted(w - WRITTEN_SHIFT for w in CHART))


# The paper's Table 2 fingerings (written): the mouthpiece's target.
REFERENCE = ("E3", "F3", "G3", "A3", "A#3", "C4", "D4", "E4", "F4", "G4", "G#4", "A4",
             "B4", "C5", "D5", "E5", "F5", "G5", "A5")  # fmt: skip


def cents(geo: Geometry, written: str, vel: float = 0.4) -> float:
    m = midi_of(written) - WRITTEN_SHIFT
    return 1200 * math.log2(played_hz(geo, m, vel) / hz(m))


def tune(verbose: bool = True) -> Geometry:
    """The one tuned value, the mouthpiece's deficit, by the secant method (steps clipped
    to +-30 %) on the reference notes' mean deviation. Cached by the sources."""
    tag = "" if (VENTS, THROAT) == ("designed", "rh_down") else f"_{VENTS}_{THROAT}"
    if VENTS == "designed" and LOWER_VENT != "designed":
        tag += f"_lower{LOWER_VENT}"
    tag += reed_tag()
    path = CACHE / f"clarinet_tuning_{source_key('air.py', 'clarinet.py')}{tag}.json"
    if path.exists():
        return Geometry(json.loads(path.read_text())["mp_short_m"])

    def mean(v: float) -> float:
        return float(np.mean([cents(Geometry(v), w) for w in REFERENCE]))

    xa, xb = MP_GUESS_M, MP_GUESS_M * 0.9
    fa = mean(xa)
    for _ in range(10):
        fb = mean(xb)
        if verbose:
            print(f"  mouthpiece deficit {xb * 1000:.3f} mm: mean {fb:+.2f} c", flush=True)
        if abs(fb) < 0.5 or fb == fa:
            break
        step = max(-0.3 * xb, min(0.3 * xb, -fb * (xb - xa) / (fb - fa)))
        xa, xb, fa = xb, xb + step, fb
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"mp_short_m": xb}))
    return Geometry(xb)


def survey(geo: Geometry, vel: float = 0.4) -> dict[str, dict]:
    """Every fingering blown: its pitch in cents from equal temperament (A4 = 440)."""
    out = {}
    for m in NOTES:
        f = played_hz(geo, m, vel)
        out[name_of(m + WRITTEN_SHIFT)] = {
            "concert": name_of(m),
            "hz": round(f, 2),
            "cents": round(1200 * math.log2(f / hz(m)), 1) if np.isfinite(f) else None,
            "open": open_holes(m),
        }
    return out
