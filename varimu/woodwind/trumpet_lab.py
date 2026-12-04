"""Held trumpet notes with any lip, measured at the cup and at 1 m (docs/TRUMPET_PLAN.md, TP2).

The flute's ``flute_lab`` for the trumpet: a note blown steadily on ``lips.simulate`` (the fast
engine) with a ``lips.Lip``, a lip-tension ratio and a mouth pressure, and its figures: whether
its own partial speaks, its pitch, the cup's and the radiated harmonics, the bands, the lips'
open share, the threshold.

The horn is the 2026-11-29 trumpet's (``trumpet.Geometry``): OpenWInD's bore, the valve loops
tuned on the input impedance (lip-independent: 217.5 / 117.7 / 325.6 mm, the fit's values,
valid since air.py's shared constants are unchanged), the main slide at its played-pitch fit
(-12.8 mm on the two-dimensional lip, ``GEO_2D``; re-tuned for the door lip, ``GEO``).
"""

from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from . import brass, lips, radiation
from . import reference as ref
from . import trumpet as tr
from .brass import FS_SIM, Event, hz, pitch_hz

GEO = tr.Geometry(
    loops_m=(0.21747624830330167, 0.11773997060675694, 0.3256416911230817),
    lip_mu=7.333729968577222,
    slide_m=-0.012802185008159175,
)
_NET: dict = {}
# The slide's move re GEO_2D's (fitted: the played pitch, trumpet.tune_slide's criterion:
# scripts/trumpet_door_fit.py slide, the open notes written C4 G4 C5 E5 G5 at the middle of their
# steady tension windows at the breath map's pp / mf / ff, the steepening on). On the door lip
# (LIP_DOOR) it converged at -9.18 mm (mean +0.8 c; Fable's first estimate on the linear bore was
# -3.9 mm); on the wider door (LIP) the secant bounced on the windows' grid (-9.18 mm -1.7 c,
# -11.18 +3.1, -9.89 +2.3, -6.06 -6.4) and the best measured, the same -9.18 mm, is kept.
SLIDE_DOOR_M = -0.00917544910179641

# The trumpet's lip from 2026-12-02 to 2026-12-03 (the user: "2 lip is definitely better"): Fable's
# prototype `fable_w10` (docs/fable/TRUMPET_LIP_FABLE.md, its section 2.3 has every value's source):
# Adachi & Sato 1996's two-dimensional trumpet lip (ATR TR-H-177 Table I: L 4 mm, d 2 mm, x_rest
# 1 mm, m = 1.5 / ((2 pi)^2 f) kg per pair -> 678 / f kg/m^2 per face, Q 3, rest opening 0.2 mm,
# the swing's swept flow Eq. 6) with a stiff, lossy collision (100 x the opening's spring, Q 3:
# provisional) and no channel force while the lips touch; channel width 10 mm (provisional); the
# smooth closure w h (h / (h + h_s))^0.5 (Fletcher & Tarnopolsky's S ~ x^1.5, h_s 100 um). Kept
# only as the record the door was measured against (scripts/trumpet_soft_lip.py's "now", the
# tests); nothing plays it.
LIP_2D = lips.Lip(
    mu_hz=678.0,
    q=3.0,
    width_m=10e-3,
    k_m_hz=0.0,
    h_offset_m=2e-4,
    smooth_m=1e-4,
    area_exp=1.5,
    swing_len_m=4e-3,
    thick_m=2e-3,
    x_rest_m=1e-3,
    q_closed=0.0,
    chan_closed=0.0,
    contact_k=100.0,
    contact_q=3.0,
    swing_sweep_m=4e-3,
)
GEO_2D = GEO  # its horn: the slide set on its played pitch

# The trumpet's lip on 2026-12-03/04, the "door lip" (the user, of the soft Air: "has fairly
# consistent notes ... we can go ahead and adopt door fully"; docs/fable/TRUMPET_SOFT_LIP_FABLE.md,
# section 3 has every value's source); since 2026-12-04 the record LIP is built from (nothing plays
# it). Adachi & Sato's masses and lengths (as LIP_2D) with
# - the swing opening the aperture (swing_open 0.8: provisional, a door hinged at the lip's joint
#   opens 2 tan(theta) per unit swing, 0.5-1.2 for 15-30 deg), the lever's share halved (lever
#   0.5, fitted: Iowa's pitch by dynamic), the swing measured from its rest (x_rest 0);
# - the resonances as Newton, Campbell & Gilbert measured them on players (JASA 123, 2008; Newton's
#   thesis 2009, sec. 4.4): an outward one under the note (the swing at 0.682 of the opening's
#   resonance, Q 1.7; theirs 0.47-0.66 of the note on trombone, Q 1.5-2.4: provisional for a
#   trumpet's closer partials) and an inward one above it (the tension per note, Q 4; theirs 2-5);
# - an eye-shaped opening, area 10 mm a^2 / (a + 1.5 mm) (Bromage 2007, Fig. 4.28(b): trombone F4
#   mf, 3.5 mm^2 at 1 mm, 5.5 at 1.25; this law 4.0 and 5.7);
# - lips that just touch at rest (h_offset 0) and a soft, lossy contact (10 x the opening's spring,
#   Q 1: provisional, between Adachi & Sato's 3 x / Q 0.5 and LIP_2D's 100 x / Q 3; the lips stay
#   shut 5-9 % of the cycle, Boutin et al. 2015: 6 % at F4, 10 % at Bb2 on trombone).
LIP_DOOR = lips.Lip(
    mu_hz=678.0,
    q=4.0,
    width_m=10e-3,
    k_m_hz=0.0,
    h_offset_m=0.0,
    smooth_m=1.5e-3,
    area_exp=2.0,
    swing_len_m=4e-3,
    thick_m=2e-3,
    x_rest_m=0.0,
    swing_ratio=0.75 / 1.1,
    q_swing=1.7,
    q_closed=0.0,
    chan_closed=0.0,
    contact_k=10.0,
    contact_q=1.0,
    swing_sweep_m=4e-3,
    swing_open=0.8,
    lever=0.5,
)
# The trumpet's lip since 2026-12-04, the wider, freer door (the user: "I like wide door a lot, we
# can probably adopt this"; Fable's later option, docs/fable/TRUMPET_SOFT_LIP_FABLE.md 5.6 and
# section 7 step 2): LIP_DOOR with
# - a wider eye, area 10 mm a^2 / (a + 0.75 mm) (provisional: 1.4-2.7 x Bromage 2007's trombone F4
#   areas, plausible for a trumpet's low register, unsourced);
# - the swing opening the aperture more, swing_open 1.0 (provisional: inside a hinged door's 0.5-1.2
#   for 15-30 deg).
# Within 3.1 dB(A) of Fletcher & Tarnopolsky's levels at every pressure (LIP_DOOR: 8-10 under);
# h1 about 1 dB under h2 (LIP_DOOR: level with it; URMP's players 3-6 under); every note steady at
# ff. The cost: thresholds 1.6-1.9 Pa/Hz against F&T's players' 4-8 (Fable 5.6; open).
LIP = replace(LIP_DOOR, smooth_m=0.75e-3, swing_open=1.0)
# The third slide kicked (2026-12-04; docs/TRUMPET_PLAN.md TP5 "The third slide"): the horn plays
# 1-2-3 ~24 c sharp, as a trumpet does (each loop tuned alone: trumpet.py's docstring), and the
# table could pull concert B3 (written C#4) into tune only onto a narrow lip-tension island between
# period-doubled cells, where it doubled in a line (12 of 14 notes in Jesu). A trumpeter kicks the
# third slide out on it (URMP's players: their B3 in tune with their other notes). Modelled as tube
# in series with the bore, as the slide's extension is: a fourth piston just after valve 3 whose
# loop is its windway plus the extension, pressed with the fingers on the kicked notes (the
# slide's move as a piston's stroke: provisional), unpressed elsewhere (a sealed loop on the bore,
# without the air a piston's casing keeps: radiation.without_casing; unpressed, the horn's
# impedance is the three-valve horn's). Its place on the bore: provisional, in the cylinder after
# valve 3 (which ends at 0.799 m, before the slide's shift).
KICK_SPAN_M = (0.74, 0.77)
KICK_NOTES = frozenset({59})  # concert B3 (written C#4); E3, F3, C4 play in tune unkicked


@dataclass(frozen=True)
class Kicked(tr.Geometry):
    """``trumpet.Geometry`` with the third slide's kick as a fourth piston (``kick_m`` of tube
    added when pressed; 0: no fourth piston, ``trumpet.Geometry``'s horn exactly)."""

    kick_m: float = 0.0

    def horn(self) -> brass.Horn:
        h = super().horn()
        if self.kick_m <= 0:
            return h
        # named as a slide: radiation.without_casing takes off the air brass.build keeps at a
        # piston's junctions (a slide has no casing; kept, the unpressed kick moved the open
        # horn's resonances 0-5 c flat)
        a, b = (x + 2 * self.slide_m if x > tr.SLIDE_AT_M else x for x in KICK_SPAN_M)
        loop = brass.Profile((0.0, (b - a) + self.kick_m), (tr.BORE_R_M, tr.BORE_R_M))
        kick = brass.Valve(f"{radiation.SLIDE_PREFIX} third slide kick", a, b, loop, tr.BORE_R_M)
        return brass.Horn(h.main, (*h.valves, kick))


def n_valves(geo: tr.Geometry) -> int:
    return tr.N_VALVES + (1 if getattr(geo, "kick_m", 0.0) > 0 else 0)


def note(geo: tr.Geometry, concert_midi: int) -> tuple[np.ndarray, float] | None:
    """``trumpet.note`` on a horn with or without the kick: the pistons (the kick pressed on
    ``KICK_NOTES``) and the geometry's own lip resonance."""
    got = tr.note(geo, concert_midi)
    if got is None or n_valves(geo) == tr.N_VALVES:
        return got
    valves, f = got
    return np.append(valves, 1.0 if concert_midi in KICK_NOTES else 0.0), f


# The kick's extension: the length at which B3, its lips at the middle of its steady tension
# window, plays in tune at mf (the main slide's criterion; scripts/trumpet_kick_fit.py kick,
# reports/woodwind/trumpet/door_fit/kick.json: 30 mm +8.7 c, 40 mm +1.5, 42.08 mm -0.2; B3's window
# 1.025-1.125, its middle 1.075, its neighbours' tension; unkicked 1.05-1.125 at +33 c). 42 mm of
# tube is a third slide pulled ~21 mm (provisional: plausible for a kick, unmeasured).
KICK_M = 0.04208

# The horn the trumpet plays since 2026-12-03: the main slide re-tuned on the played pitch
# (SLIDE_DOOR_M above); since 2026-12-04 with the third slide's kick.
GEO = Kicked(**{**vars(GEO_2D), "slide_m": GEO_2D.slide_m + SLIDE_DOOR_M}, kick_m=KICK_M)

# A variant of the trumpet for a study, by $VARIMU_TRUMPET (unset: the trumpet): its lip fields and
# slide move, its config (config/woodwind/trumpet_<name>.json) and its scripts' output folders
# (``tag``). None at present ("wide" was one until it was adopted, 2026-12-04).
VARIANTS: dict[str, tuple[dict, float]] = {}
VARIANT = os.environ.get("VARIMU_TRUMPET", "")
if VARIANT:
    _kw, _slide = VARIANTS[VARIANT]
    LIP = replace(LIP, **_kw)
    GEO = replace(GEO, slide_m=GEO_2D.slide_m + _slide)


def tag() -> str:
    """The variant's suffix for output folders and files ("" for the trumpet)."""
    return f"_{VARIANT}" if VARIANT else ""


# The trumpet's fitted tables, frozen by scripts/trumpet_door_fit.py write: the tension per note
# (trumpet_tension.table) and the breath's mapping (breath_pa).
CONFIG = Path(__file__).resolve().parents[2] / "config" / "woodwind" / (
    f"trumpet_{os.environ['VARIMU_TRUMPET']}.json" if os.environ.get("VARIMU_TRUMPET")
    else "trumpet.json"
)  # fmt: skip
_CONFIG: dict = {}

# The dynamics as velocities on the breath's mapping (0: GC's pianissimo, 1: his fortissimo on
# Fletcher & Tarnopolsky's Fig. 1, the level even in dB between). mf: Iowa's trumpeter plays mf
# 8.7 dB over pp (median of 32 notes; q25-q75 7.9-10.0, unweighted rms of the notes' middles;
# Iowa's ff files are levelled at mf, 0.3 dB over it, so they don't place ff), 0.35 of GC's
# median pp-ff range of ~25 dB. p, mp, f: provisional (model knowledge: spaced around mf).
DYNAMICS = {"pp": 0.0, "p": 0.15, "mp": 0.25, "mf": 0.35, "f": 0.65, "ff": 1.0}


def config() -> dict:
    if not _CONFIG:
        if not CONFIG.exists():
            raise FileNotFoundError(f"{CONFIG}: run scripts/trumpet_door_fit.py map table write")
        _CONFIG.update(json.loads(CONFIG.read_text(encoding="utf-8")))
    return _CONFIG


def level_dba(midi: int, vel: float) -> float:
    """The level (dB(A) at 1 m on axis) a note is played at for a velocity: GC's at the same
    point between his pp and ff (scripts/trumpet_door_fit.py map)."""
    row = config()["breath"][str(midi)]
    return float(np.interp(vel, row["vels"], row["target_dba"]))


def breath_pa(midi: int, vel: float, db: float = 0.0) -> float:
    """The mouth pressure for concert ``midi`` at velocity ``vel`` (0 pp .. 1 ff) and ``db`` more
    level (a phrase's dynamic, a swell): the door's breath that radiates GC's level at that point
    of his range on Fletcher & Tarnopolsky's Fig. 1, plus ``db``, from the door's own measured
    level against its breath (``trumpet_door_fit.py level``). Under the door's softest steady
    cell, or over its loudest, the breath stays at that cell (the door plays no softer, or no
    louder, steadily: under ~1.0x the top notes double their period, over ~4x the low ones jump
    to the regime above). The breath's mapping since 2026-12-03 (brass.BREATH_OVER,
    1.25-3.0 x 7 Pa/Hz x f, was fitted for the old lip and is the tuba's)."""
    row = config()["breath"][str(midi)]
    t = float(np.interp(min(max(vel, 0.0), 1.0), row["vels"], row["target_dba"])) + db
    over, lv = np.asarray(row["door_over"]), np.asarray(row["door_dba"])
    if t <= lv[0]:
        o = float(over[0])
    elif t >= lv[-1]:
        o = float(over[-1])
    else:
        o = float(np.exp(np.interp(t, lv, np.log(over))))
    return min(o * brass.BREATH_K_PA_HZ * hz(midi), brass.BREATH_MAX_PA)


def dynamic_of(midi: int, over: float) -> tuple[float, float]:
    """``breath_pa``'s inverse: the (velocity, dB) at which the player blows ``over`` x 7 Pa/Hz x
    f on the note (the velocity clamped to 0..1, the rest of the level in dB), for studies that
    give the breath directly."""
    row = config()["breath"][str(midi)]
    o, lv = np.asarray(row["door_over"]), np.asarray(row["door_dba"])
    if over <= o[0]:
        level = lv[0] + 40.0 * math.log10(over / o[0])
    else:
        level = float(np.interp(math.log(over), np.log(o), lv))
    t = np.asarray(row["target_dba"])
    vel = float(np.interp(level, t, row["vels"]))  # target_dba rises with the velocity
    return vel, level - float(np.interp(vel, row["vels"], t))


def net_for(geo: tr.Geometry = GEO) -> tuple[brass.Horn, brass.Network]:
    horn = geo.horn()
    if horn not in _NET:
        _NET[horn] = radiation.without_casing(horn, brass.build(horn))
    return horn, _NET[horn]


# The bell's radiation from its 3D solution (docs/TRUMPET_PLAN.md, TP6): the horn cut at 20 mm
# radius, the BEM's load and the pressure at Iowa's microphone (5 ft on axis, assumed). The
# trumpet's bell since 2026-12-03 (the user: "bell definitely sounds better, a more rounded
# sound"); ``blow(..., rad=None)`` is brass.py's L || R and monopole with the on-axis shelf, kept
# only for comparisons with tools built on it (lip_analysis).
RAD = radiation.Radiation()


def written(name: str) -> int:
    """Written note name -> concert MIDI."""
    return tr.midi_of(name) - tr.WRITTEN_SHIFT


@dataclass
class Held:
    midi: int
    speaks: bool
    cents: float  # played pitch re equal temperament (nan when it doesn't speak)
    cup_rms_pa: float
    rad_rms_pa: float
    open_share: float  # the share of the cycle the lips are open
    h_peak_mm: float  # the lips' largest opening
    cup: ref.Tone
    rad: ref.Tone
    out: dict | None = None


def blow(
    lip: lips.Lip,
    midi: int,
    ratio: float,
    mouth_pa: float,
    seconds: float = 0.6,
    geo: tr.Geometry = GEO,
    keep: bool = False,
    t0: float | None = None,
    nl: float = 0.0,
    rad: radiation.Radiation | None = RAD,
) -> Held:
    """One note held: tongued at 10 ms, the breath ``mouth_pa``, the lips' resonance ``ratio``
    times the note; measured from ``t0`` (default: the second half) to the end."""
    valves, _ = note(geo, midi)
    ev = [Event(0.01, midi, True, 0.5), Event(seconds + 1.0, midi, False)]
    chart = brass.Chart(n_valves(geo), lambda m: (valves, ratio * hz(midi)), "trumpet lab")
    ctl = brass.perform(chart, ev, seconds, ideal=True)
    ctl.mouth_pa = ctl.mouth_pa / max(float(ctl.mouth_pa.max()), 1e-9) * mouth_pa
    horn, net = net_for(geo)
    out = lips.simulate(horn, ctl, lip, net, nl=nl, radiation=rad)
    a = int((seconds / 2 if t0 is None else t0) * FS_SIM)
    cup = out["mouthpiece"][a:]
    rad = out["radiated"][a:]
    ac = cup - cup.mean()
    f = pitch_hz(cup, FS_SIM, hz(midi)) if np.sqrt(np.mean(ac**2)) > 100.0 else float("nan")
    ok = bool(np.isfinite(f) and abs(1200 * math.log2(f / hz(midi))) < 150)
    return Held(
        midi=midi,
        speaks=ok,
        cents=1200 * math.log2(f / hz(midi)) if ok else float("nan"),
        cup_rms_pa=float(np.sqrt(np.mean(ac**2))),
        rad_rms_pa=float(np.std(rad)),
        open_share=float(np.mean(out["lips"][a:] > 1e-9)),
        h_peak_mm=float(np.max(out["h"][a:]) * 1e3),
        cup=ref.tone(cup, FS_SIM, hz(midi)),
        rad=ref.tone(rad, FS_SIM, hz(midi)),
        out=out if keep else None,
    )


def threshold_pa(lip: lips.Lip, midi: int, ratio: float, steps: int = 8) -> float:
    """The lowest steady mouth pressure at which the note speaks (bisection in log pressure
    between 1 and 60 Pa/Hz times f)."""
    f = hz(midi)
    lo, hi = 1.0 * f, 60.0 * f
    for _ in range(steps):
        mid = math.sqrt(lo * hi)
        if blow(lip, midi, ratio, mid, seconds=0.5).speaks:
            hi = mid
        else:
            lo = mid
    return hi


def iowa(dyn: str = "mf") -> dict[int, ref.Tone]:
    return ref.reference_tones(dyn, ref.TRUMPET, verify_cents=60)


def with_mu(lip: lips.Lip, mu: float) -> lips.Lip:
    return replace(lip, mu=mu)
