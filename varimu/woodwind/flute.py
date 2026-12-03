"""The flute: a Pearl PF-661 played by its fingers and its air jet (docs/FLUTE_PLAN.md).

**Measured, one instrument throughout.** Dickens's thesis ("Flute acoustics: measurement,
modelling and design", UNSW 2007, doi 10.26190/unsworks/17469; Appendix B's
``ModernFlute.xml``, also github buha/flute-thesis) gives a production Pearl PF-661 open-hole
flute: the head's bore, the embouchure hole, every tone hole's place, diameter, chimney, pad,
perforation and regulation lift, and (Appendix A.1, printed pp. 141-153) every standard
fingering's holes open or shut. The UNSW Music Acoustics lab measured that model's input
impedance per fingering (Wolfe, Smith, Tann & Fletcher, JSV 243, 2001; the spreadsheets
``Cfoot.xlsx`` / ``Bfoot.xlsx`` at https://www.phys.unsw.edu.au/music/flute/), the check of
the passive tube (``scripts/flute_impedance_check.py``). Positions are from the cork here
(Dickens's are from the embouchure hole's centre, the cork 17.5 mm above it).

**Inferred (provisional, model knowledge):** which finger or key moves which hole (the Boehm
mechanism; Coltman, "Designing the scale of the Boehm flute", Woodwind Quarterly 4, 1994,
p. 29 for the thumb, C# and A holes). ``tests/test_flute.py`` checks that each note's
controls open and shut exactly Dickens's holes. Not modelled yet: the B foot, the gizmo, the
Briccialdi lever's own pad (the thumb's Bb shuts the B hole with the C). The split E is
modelled (R2 also shuts the lower G#), so Dickens's E6_nosplit string, a flute without it, is
measured but not played.
"""

from __future__ import annotations

import itertools
import json
import math
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import jet
from .air import Bore, Keywork, hz

MM = 1e-3
CORK_MM = 17.5  # the cork's face above the embouchure hole's centre (Dickens; WSTF 2001)

# The bore from the cork (Dickens's ModernFlute.xml; the head's taper as published, a
# straight cone: its real profile is the maker's): (x from the embouchure, radius) in mm.
_BORE_MM = (
    (-17.5, 8.4),
    (0.0, 8.533587786259544),
    (113.5, 9.4),
    (150.5, 9.4),
    (150.5, 9.9),  # the tuning slide's gap, 4 mm (the slide out 4 mm)
    (154.5, 9.9),
    (154.5, 9.5),
    (600.4, 9.5),  # the C foot's open end
)

# Holes (Dickens's ModernFlute.xml, C foot): name, x from the embouchure (mm), diameter,
# pad diameter, perforation diameter, regulation lift, pad thickness; every hole's chimney
# 1.9 mm inside, its wall 1.0 mm. Named as Coltman / Dickens do: the note a hole sounds when
# it is the first open one.
HOLES = (
    ("Tr1", 200.7, 7.4, 13.0, 0.0, 1.6, 3.6),  # the D# trill
    ("Tr2", 218.0, 7.8, 13.0, 0.0, 1.6, 3.6),  # the D trill
    ("C#", 234.4, 7.0, 13.0, 0.0, 1.9, 3.6),  # the small C# hole
    ("C", 266.9, 13.2, 19.0, 0.0, 2.6, 3.6),
    ("B", 286.1, 13.2, 19.0, 0.0, 2.2, 4.0),
    ("A#", 307.1, 13.2, 19.0, 6.8, 2.5, 4.2),
    ("A", 330.3, 13.2, 19.0, 6.8, 2.4, 4.2),
    ("G#", 352.0, 13.4, 19.0, 0.0, 2.4, 4.0),  # closed-standing, the G# lever's
    ("G#2", 352.5, 13.4, 19.0, 0.0, 2.5, 4.0),  # open-standing, shut with L3
    ("G", 376.9, 14.2, 19.0, 0.0, 2.1, 4.0),
    ("F#", 402.6, 14.2, 19.0, 6.8, 2.3, 4.2),
    ("F", 429.9, 14.2, 19.0, 6.8, 2.5, 4.2),
    ("E", 458.7, 14.2, 19.0, 6.8, 2.4, 4.2),
    ("D#", 490.3, 15.4, 20.6, 0.0, 2.8, 4.0),  # closed-standing, the D# key's
    ("D", 524.3, 15.4, 20.6, 0.0, 2.8, 4.0),
    ("C#f", 557.3, 15.4, 20.6, 0.0, 2.8, 4.0),
)
HOLE_NAMES = tuple(h[0] for h in HOLES)
CHIMNEY_MM = 1.9
WALL_MM = 1.0
# The embouchure hole (Dickens; Botros et al. 2006 App. A): an area-equivalent cone through
# the lip plate, radius 6.4 mm at the bore, 5.7 mm outside, 4.4 mm long.
EMB = (6.4, 5.7, 4.4)

# Controls (provisional, the Boehm mechanism): the left thumb on the B lever (Th) or the Bb
# (Briccialdi) lever (ThBb), the left fingers L1-L3, the G# lever L4, the right fingers
# R1-R3, the right little finger on the D# key, the C# roller or the C roller, the two trill
# keys (right hand, between R1-R2 and R2-R3).
CONTROLS = ("Th", "ThBb", "L1", "L2", "L3", "L4", "R1", "R2", "R3", "Dsh", "CshR", "CR", "T1", "T2")
_C = {name: k for k, name in enumerate(CONTROLS)}
# Per hole: standing ('O' open until pressed shut, 'C' closed until pressed open), controls.
_LINKS = {
    "Tr1": ("C", ("T1",)),
    "Tr2": ("C", ("T2",)),
    "C#": ("O", ("L1",)),
    "C": ("O", ("Th", "ThBb")),
    "B": ("O", ("ThBb", "L2", "R1")),  # the Bb lever, L2's linkage, R1's Bb clutch
    "A#": ("O", ("L2",)),
    "A": ("O", ("L3",)),
    "G#": ("C", ("L4",)),
    "G#2": ("O", ("L3", "R2")),  # R2: the split-E mechanism (Dickens's E6_split string)
    "G": ("O", ("R1", "R2", "R3")),  # the clutch
    "F#": ("O", ("R1",)),
    "F": ("O", ("R2",)),
    "E": ("O", ("R3",)),
    "D#": ("C", ("Dsh",)),
    "D": ("O", ("CshR", "CR")),
    "C#f": ("O", ("CR",)),
}

# Dickens's Appendix A.1, C foot: X shut, O open, holes in HOLES' order.
DICKENS_STRINGS = {
    "C4": "XXXXXXXXXXXXXXXX",
    "C#4": "XXXXXXXXXXXXXXXO",
    "D4": "XXXXXXXXXXXXXXOO",
    "D#4": "XXXXXXXXXXXXXOOO",
    "E4/5": "XXXXXXXXXXXXOOOO",
    "F4/5": "XXXXXXXXXXXOOOOO",
    "F#4/5": "XXXXXXXXXXOOXOOO",
    "G4/5": "XXXXXXXXXOOOOOOO",
    "G#4/5": "XXXXXXXOXOOOOOOO",
    "A4/5": "XXXXXXOXOOOOOOOO",
    "A#4/5": "XXXXXOOXOOOOOOOO",
    "B4/5": "XXXXOOOXOOOOOOOO",
    "C5/6": "XXXOOOOXOOOOOOOO",
    "C#5/6": "XXOOOOOXOOOOOOOO",
    "D5": "XXOXXXXXXXXXXXOO",
    "D#5": "XXOXXXXXXXXXXOOO",
    "D6": "XXOXXXXXXOOOOOOO",
    "D#6": "XXXXXXXOXXXXXOOO",
    "E6_split": "XXXXXXOXXXXXOOOO",
    "E6_nosplit": "XXXXXXOXOXXXOOOO",
    "F6": "XXXXXOXXXXXOOOOO",
    "F#6a": "XXXXOOXXXXOOXOOO",
    "G6": "XXXOXXXXXOOOOOOO",
    "G#6": "XXOOXXXOXOOOOOOO",
    "A6": "XXOXXXOXOXXOOOOO",
    "A#6": "XOXXXOOXOXXOOOOO",
    "B6": "OXXXOOXXXOOOOOOO",
    "C7": "XXXOXXXOXXXOOXOO",
    "C#7": "XXOOXXOOOXXOXXXX",
    "D7": "XXOXXOXXXXXXOXXX",
    "D#7": "XOOXXOXXXXXOOXXX",
    "E7": "OXXOXXXXXXOXXXOO",
    "F7": "OXOOXXOXOXOOXOXO",
    "F#7": "XXOXXXXOXXOXXXOO",
}

# The chart: concert MIDI -> Dickens's fingering and the resonance it plays (1 the first
# impedance minimum, 2 the second, ...: the jet chooses it; Wolfe et al.'s site names them).
_NOTE = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


def midi_of(name: str) -> int:
    n = name.rstrip("0123456789")
    return 12 * (int(name[len(n) :]) + 1) + _NOTE.index(n)


def name_of(midi: int) -> str:
    return f"{_NOTE[midi % 12]}{midi // 12 - 1}"


def _chart() -> dict[int, tuple[str, int]]:
    out: dict[int, tuple[str, int]] = {}
    low = ("C4", "C#4", "D4", "D#4", "E4/5", "F4/5", "F#4/5", "G4/5", "G#4/5", "A4/5", "A#4/5",
           "B4/5", "C5/6", "C#5/6")  # fmt: skip
    for k, s in enumerate(low):
        out[60 + k] = (s, 1)
    out[74] = ("D5", 2)
    out[75] = ("D#5", 2)
    for k, s in enumerate(low[4:]):  # E5 .. C#6 on the first octave's fingerings
        out[76 + k] = (s, 2)
    top = {
        "D6": 3, "D#6": 3, "E6_split": 3, "F6": 3, "F#6a": 3, "G6": 3, "G#6": 3, "A6": 3,
        "A#6": 3, "B6": 3, "C7": 4, "C#7": 4, "D7": 4, "D#7": 4, "E7": 4, "F7": 5, "F#7": 5,
    }  # fmt: skip
    for k, (s, mode) in enumerate(top.items()):
        out[86 + k] = (s, mode)
    return out


CHART = _chart()
"""midi -> (Dickens's fingering, the impedance minimum it plays). The third octave's modes are
the usual reading (D6 is G4's fingering's 3rd); ``scripts/flute_impedance_check.py`` reports
where each played note's minimum actually falls."""


def holes_of(string: str) -> np.ndarray:
    """A Dickens string as 1 open / 0 shut per hole."""
    return np.array([1.0 if ch == "O" else 0.0 for ch in string])


def holes_from_controls(pressed: np.ndarray) -> np.ndarray:
    """Each hole open (1) or shut (0) for the controls' pressing (0 / 1 per control)."""
    out = np.zeros(len(HOLES))
    for k, name in enumerate(HOLE_NAMES):
        st, links = _LINKS[name]
        any_pressed = any(pressed[_C[c]] > 0.5 for c in links)
        out[k] = (0.0 if any_pressed else 1.0) if st == "O" else (1.0 if any_pressed else 0.0)
    return out


@lru_cache(maxsize=1)
def _control_table() -> dict[str, np.ndarray]:
    """Per Dickens string, the fewest controls that make it (ties: the thumb's B lever before
    the Bb lever, the C roller before the C# roller and the D# key), found exhaustively."""
    combos = []
    for bits in itertools.product((0, 1), repeat=len(CONTROLS)):
        v = np.array(bits, dtype=float)
        combos.append((v, "".join("O" if h else "X" for h in holes_from_controls(v))))
    prefer = np.array([0.0, 0.5, 0, 0, 0, 0, 0, 0, 0, 0.0, 0.3, 0.0, 0, 0])
    out = {}
    for name, s in DICKENS_STRINGS.items():
        if name == "E6_nosplit":
            continue
        cands = [v for v, hs in combos if hs == s]
        if not cands:
            raise ValueError(f"no controls make {name} {s}")
        out[name] = min(cands, key=lambda v: (v.sum(), float(v @ prefer)))
    return out


def fingering(midi: int) -> np.ndarray | None:
    """The controls pressed for a note (0 / 1 per CONTROLS), None if the chart lacks it."""
    if midi not in CHART:
        return None
    return _control_table()[CHART[midi][0]].copy()


def keywork() -> Keywork:
    standing = tuple(_LINKS[n][0] for n in HOLE_NAMES)
    links = tuple(tuple(_C[c] for c in _LINKS[n][1]) for n in HOLE_NAMES)
    lifts = tuple(h[5] * MM for h in HOLES)
    return Keywork(len(CONTROLS), fingering, standing, links, lifts, "flute fingers")


def pearl_pf661() -> jet.Flute:
    """The Pearl PF-661 with its C foot."""
    x = tuple((p[0] + CORK_MM) * MM for p in _BORE_MM)
    r = tuple(p[1] * MM for p in _BORE_MM)
    # Steps (the slide) as 0.2 mm ramps, which the grid averages over its 4 mm cells.
    xs = list(x)
    for k in range(1, len(xs)):
        if xs[k] <= xs[k - 1]:
            xs[k] = xs[k - 1] + 0.2 * MM
    bore = Bore(
        length_m=x[-1],
        profile_x_m=tuple(xs),
        profile_r_m=r,
        hole_x_m=tuple((h[1] + CORK_MM) * MM for h in HOLES),
        hole_b_m=tuple(h[2] / 2 * MM for h in HOLES),
        hole_t_m=tuple(CHIMNEY_MM * MM for _ in HOLES),
    )
    emb = jet.Embouchure(CORK_MM * MM, EMB[0] * MM, EMB[1] * MM, EMB[2] * MM)
    pads = jet.Pads(
        lift_m=tuple(h[5] * MM for h in HOLES),
        pad_r_m=tuple(h[3] / 2 * MM for h in HOLES),
        perf_r_m=tuple(h[4] / 2 * MM for h in HOLES),
        thick_m=tuple(h[6] * MM for h in HOLES),
        wall_m=tuple(WALL_MM * MM for _ in HOLES),
    )
    return jet.Flute(bore, emb, pads)


def lifts_of(open_: np.ndarray, fl: jet.Flute | None = None) -> np.ndarray:
    """Each hole's pad height for open (1) / shut (0) flags: the regulation lift or 0."""
    fl = fl or pearl_pf661()
    return np.asarray(open_) * np.asarray(fl.pads.lift_m)


# --- the median player (docs/FLUTE_PLAN.md, "The player") -----------------------------------


@dataclass(frozen=True)
class Embouchure:
    """The player's settings for a note: mouth pressure (Pa), jet length W from the lips to the
    edge (m), lip opening h (m), the jet's offset y0 from the edge (m), the uncovered window's
    equivalent radius (m) and the face's load factor."""

    pressure_pa: float
    jet_w_m: float
    lip_h_m: float
    y0_m: float
    window_r_m: float
    face: float


W_OVER_H = 7.0  # de la Cuadra 2005: W / h 4-10 on flautists (optimum ~8); provisional
Y0_OVER_H = 0.1  # the aim: the recorder's 0.1 mm at h = 1 mm (Auvray 2014 Table I); provisional
WINDOW_R_M = 3.9e-3  # Dickens's played entry radius (Woodwind.h WW_EMB_RADIUS)


def median_embouchure(midi: int, pressure_scale: float = 1.0) -> Embouchure:
    """Fletcher's medians over four players (JASA 57, 1975, eqs 1-2: p = 0.8 f Pa, W = 1.8 +
    100 / sqrt(f) mm, f the sounding frequency), h = W / W_OVER_H, the face's load per note
    from Dickens's played impedance (Woodwind.c faceZ: 2.937 ln(midi) - 11.6284)."""
    f = hz(midi)
    w = (1.8 + 100 / math.sqrt(f)) * MM
    h = w / W_OVER_H
    face = 2.9370 * math.log(midi) - 11.6284
    return Embouchure(0.8 * f * pressure_scale, w, h, Y0_OVER_H * h, WINDOW_R_M, face)


def held_note(
    midi: int, seconds: float, emb: Embouchure | None = None, rise_s: float = 0.03
) -> jet.JetControls:
    """A note held at a fixed embouchure, its fingering's pads at their lifts, the breath
    rising over ``rise_s``."""
    emb = emb or median_embouchure(midi)
    fl = pearl_pf661()
    n = int(round(seconds * jet.FS_SIM))
    t = np.arange(n) / jet.FS_SIM
    lifts = lifts_of(holes_of(DICKENS_STRINGS[CHART[midi][0]]), fl)
    full = np.full
    return jet.JetControls(
        mouth_pa=emb.pressure_pa * np.minimum(t / rise_s, 1.0),
        jet_w_m=full(n, emb.jet_w_m),
        lip_h_m=full(n, emb.lip_h_m),
        y0_m=full(n, emb.y0_m),
        window_r_m=full(n, emb.window_r_m),
        hole_lift_m=np.tile(lifts, (n, 1)),
        face=full(n, emb.face),
    )


def sounding_hz(x: np.ndarray, fs: float, fmax: float = 8000.0) -> float:
    """The strongest spectral peak (Hz) of a held note, refined by a parabola in dB."""
    seg = (x - np.mean(x)) * np.hanning(x.size)
    sp = np.abs(np.fft.rfft(seg, 1 << 17))
    fr = np.fft.rfftfreq(1 << 17, 1 / fs)
    k = int(np.argmax(sp * (fr < fmax)))
    if 0 < k < sp.size - 1:
        la, lb, lc = np.log(sp[k - 1 : k + 2] + 1e-300)
        den = la - 2 * lb + lc
        k = k + (0.5 * (la - lc) / den if den != 0 else 0.0)
    return float(k * fs / (1 << 17))


# --- the main flute ---------------------------------------------------------------------------

MAIN_CONFIG = Path(__file__).resolve().parents[2] / "config" / "woodwind" / "flute.json"
# A candidate flute in its place (a path to a config in the same format), for studies: set by
# ``flute_play.py --flute``, read by every process (pool workers inherit it).
CONFIG_ENV = "VARIMU_FLUTE"


def config_path() -> Path:
    return Path(os.environ.get(CONFIG_ENV) or MAIN_CONFIG)


@dataclass(frozen=True)
class MainFlute:
    """The main flute as frozen in ``config/woodwind/flute.json`` (``scripts/flute_freeze.py``):
    the jet's constants, the position turbulence (x b), each note's embouchure cell (by MIDI
    note), the second octave's register floors (MIDI -> (lip openings, breath floors)), the
    player's breath line and each note's level and pitch against the jet's drive (the dynamic's
    lever: ``flute_player.Drive``)."""

    jet: dict
    turb: float
    cells: dict
    floors: dict
    breath_from_cells: bool
    p_range: tuple[float, float]
    drive: dict | None = None  # MIDI -> the note's level and pitch against the jet's drive
    # The drive's level line (``{"c5_db", "slope_db"}``; None: C5 at flute_player.DRIVE_C5's level)
    drive_line: dict | None = None
    # The line's breath: "median" (the cells' over BREATH_SPAN semitones, raised to the register
    # floors) or "cell" (each note's own cell's: a drive search's cells, whose drives hold them)
    breath: str = "median"
    # The vibrato's split ({"breath": VIB_BREATH, "drive": VIB_DRIVE}, flute_player's; None: theirs)
    vibrato: dict | None = None

    def apply_jet(self) -> None:
        """Sets the jet's module constants to this flute's (``jet.py``'s defaults are the same:
        this undoes an experiment's changes in a process)."""
        for k, v in self.jet.items():
            setattr(jet, k, v)


@lru_cache(maxsize=1)
def main_flute() -> MainFlute:
    """The main flute (since 2026-12-02: Claude Fable 5.2's approved take sarabande_ern_level2,
    docs/fable/FLUTE_TONE_FABLE.md)."""
    d = json.loads(config_path().read_text(encoding="utf-8"))
    cells = {midi_of(n): {**c, "midi": midi_of(n)} for n, c in d["cells"]["notes"].items()}
    floors = {midi_of(n): (v["h"], v["p_floor"]) for n, v in d["floors"]["notes"].items()}
    return MainFlute(
        jet=dict(d["jet"]["constants"]),
        turb=float(d["turb"]["value"]),
        cells=cells,
        floors=floors,
        breath_from_cells=bool(d["player"]["breath_from_cells"]),
        p_range=tuple(d["player"]["p_range"]),
        drive={midi_of(n): v for n, v in d["drive"]["notes"].items()} if "drive" in d else None,
        drive_line=d.get("drive", {}).get("line"),
        breath=d["player"].get("breath", "median"),
        vibrato=d["player"].get("vibrato"),
    )


__all__ = [
    "CHART",
    "CONTROLS",
    "HOLES",
    "MainFlute",
    "fingering",
    "hz",
    "keywork",
    "main_flute",
    "midi_of",
    "pearl_pf661",
]
