"""The oboe: designed (docs/WOODWIND_PLAN.md, "The designed oboe", 2026-11-30).

**The main oboe** is ``main_oboe()``: the design chosen by the user (the dark reed, candidate
``v0p0756_lips2_held_pp``), frozen with its embouchures, its third octave, its per-note
lips and its ff embouchure (``Oboe.ff_slots`` / ``ff_lips``: the lips opened at ff, found by
``--ff``) in ``config/woodwind/oboe.json`` (written by ``scripts/oboe_design_study.py
--freeze``). What follows is how it was designed.

The measured Strasser (``oboe.py``) is a copy of one instrument from incomplete data: its
resonances are stretched (the 1979 table's cones lack a maker's reaming), Bb3 / B3 sat on
inharmonic resonances, and G#5 has no clean embouchure. Here the constraint is relaxed (the
user's call): an instrument that sounds like an oboe and plays in tune, with nothing warbling
or dead. The bore, the bell and the holes are **designed**, not measured; every value that
moved has the source ``design: optimized`` (see ``SOURCE``), starting from the Strasser and
kept near it.

Two layers:

1. **The tube on its input impedance** (cheap: ``input_impedance``, the time-domain
   engine's own discretization solved in the frequency domain, all fingerings at once). A
   least-squares fit (``design``) moves the bore's radius at control points, the bell's
   flare and each hole's place and size so that, per fingering:
   - the played resonance sits at the note plus the reed's pull (``pull_c``: measured on
     the played instrument, refined in the loop);
   - the note's harmonics fall on resonances (2 f and, in the low register, 3 f): what kills
     the quasi-periodic warble (Dalmont & Gilbert, Forum Acusticum 2023: inharmonic first
     resonances);
   - the wrong regime is weak: in the second register the resonance an octave down, in the
     first the one an octave up;
   - an oboe stays: radii within +-8 % of the Strasser's, the bell +-25 %, holes within
     reach, no hole wider than the bore, holes apart, a smooth bore.
2. **The played check** (expensive): the double reed (``double_reed.py``, unchanged) on the
   designed tube, the embouchure found per note (``oboe.most_secure``), every note blown at
   pp / mf / ff. The reed's pull per note feeds the next tube fit (``loop``).

The reed itself (Almeida et al.'s, the channel measured) is the original's; its lumped
volume (the blades' give) is the outer sweep's variable, since a larger volume darkens the
tone (the first round's 0.264 cm^3 matched Iowa's bands) and the designed bore can be made
harmonic around it.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass, field, replace
from functools import partial
from pathlib import Path

import numpy as np
from scipy.interpolate import PchipInterpolator

from . import double_reed as dr
from . import oboe as ob
from .air import FS_SIM, LOSS_CORNERS_HZ, LOSS_REF_RADIUS_M, RHO, Bore, C, Event, hz, loss_terms
from .chalumeau import source_key

SOURCE = (
    "design: optimized (varimu/woodwind/oboe_design.py, 2026-11-30) from the Strasser of "
    + ob.SOURCE
)
CACHE = ob.CACHE

# --- the design's variables ---------------------------------------------------------------

BORE_POINTS = 10  # radius multipliers along the upper and lower joints
BORE_SPAN = 0.08  # +-8 % of the Strasser's radius
BELL_POINTS = 3  # the bell's flare at 1/3, 2/3 and its mouth
BELL_SPAN = 0.25
HOLE_SPAN_KEY_M = 15e-3  # a keyed hole (a pad on a lever) may move this far
HOLE_SPAN_FINGER_M = 8e-3  # a finger's hole or plate: the hand's reach
HOLE_LOG_SPAN = 0.4  # radius x exp(+-0.4): 0.67-1.49
FIXED_HOLES = (17, 18)  # the trill keys: never opened by the chart, left as they are
STEP_M = 2e-3  # the designed bore's sampling
PLAYER_VERSION = 1  # bump when ``perform`` / ``blow`` / ``played`` here change a note
PP_VEL = 1 / 6  # velocities up to this play ``Oboe.pp_slots`` (pp is 0, mp 1/3: oboe.DYN_VEL)
# Between PP_VEL and mp the embouchure moves from the pp cell to the mf one (2026-12-01, for
# dynamics within a note, ``varimu/woodwind/dynamics.py``: a diminuendo must not jump the lips),
# by ((MP_VEL - vel) / (MP_VEL - PP_VEL))^2 of the way, in log frequency for the lips' place as
# ``ff_share``'s blend. Until then the cell switched at PP_VEL. No fit or test plays inside
# (PP_VEL, MP_VEL) (pp is 0, mp exactly 1/3), so PLAYER_VERSION and the caches stand.
# design: chosen, not measured.
MP_VEL = 1 / 3
# Above mf the embouchure moves toward ``Oboe.ff_slots`` / ``ff_lips`` (2026-11-30, the main
# oboe's ff): the share ((vel - MF_VEL) / (1 - MF_VEL))^2, 0 at and below mf (every note there
# exactly as before), 1 at ff; squared so that the louder phrases of the music (0.7-0.8) move
# little (0.01-0.16 of the way) and the change is smooth at mf. design: chosen, not measured
# (players open the lips as they push into ff; how far per dynamic isn't published).
MF_VEL = 2 / 3


def ff_share(vel: float) -> float:
    """How far toward the ff embouchure a note at ``vel`` is (0 up to mf, 1 at ff)."""
    if vel <= MF_VEL:
        return 0.0
    return min((vel - MF_VEL) / (1.0 - MF_VEL), 1.0) ** 2


def pp_share(vel: float) -> float:
    """How far toward the pp embouchure a note at ``vel`` is (1 up to PP_VEL, 0 from mp)."""
    if vel >= MP_VEL:
        return 0.0
    return min((MP_VEL - vel) / (MP_VEL - PP_VEL), 1.0) ** 2


_X0, _R0 = ob.bore_profile()
_X0, _R0 = np.asarray(_X0), np.asarray(_R0)
# The fixed head: the reed's channel and the staple (the reed's, not the maker's bore).
N_HEAD = len(ob.CHANNEL_MM) + 2
X_UPPER = float(_X0[N_HEAD])  # the upper joint's top
X_BELL = float(_X0[N_HEAD + 4])  # the lower joint's end = the bell's top
X_END = float(_X0[-1])
MOVABLE = [k for k in ob.HOLE_KEYS if k != "16p" and k not in FIXED_HOLES]
KIND = {r[0]: r[1] for r in ob.P_S_HOLES}


def n_vars() -> int:
    return BORE_POINTS + BELL_POINTS + 2 * len(MOVABLE) + 1


@dataclass(frozen=True)
class Oboe(ob.Geometry):
    """``oboe.Geometry`` (the reed, the embouchure per note) on a designed tube: the bore's
    profile and each hole's place and radius (``oboe.HOLE_KEYS``'s order)."""

    profile_x_m: tuple[float, ...] = tuple(_X0)
    profile_r_m: tuple[float, ...] = tuple(_R0)
    hole_x_m: tuple[float, ...] = ob.HOLE_X
    hole_b_m: tuple[float, ...] = ob.HOLE_B
    name: str = "strasser"
    # The reed's lips (a designed reed, 2026-11-30): the damping (1/s) and the closure's
    # smoothing (x S0); None: double_reed.py's REED_DAMPING_S / SMOOTH_S.
    damping_s: float | None = None
    smooth_s: float | None = None
    # The embouchure beyond oboe.Geometry's one cell a note (2026-11-30, second session; the
    # player's, as a real player's lips change with the note and the dynamic):
    # - ``pp_slots``: (MIDI, reed Hz, beating Pa) at velocities <= PP_VEL, blended into the
    #   mf cell up to MP_VEL (``pp_share``);
    # - ``lips``: (MIDI, damping 1/s, closure smoothing x S0), how much lip covers the reed.
    # Empty: as before (the keys and the played notes unchanged).
    pp_slots: tuple[tuple[int, float, float], ...] = ()
    lips: tuple[tuple[int, float, float], ...] = ()
    # The ff embouchure (2026-11-30, the main oboe's ff: the dark lips close the reed under
    # ff's breath): (MIDI, reed Hz, beating Pa) and (MIDI, damping 1/s, smoothing x S0), what a
    # note plays at vel 1, blended in above mf by ``ff_share``. Empty: as before.
    ff_slots: tuple[tuple[int, float, float], ...] = ()
    ff_lips: tuple[tuple[int, float, float], ...] = ()
    # The soft embouchure (2026-12-01, docs/WOODWIND_PLAN.md "Loudness": a real oboist plays
    # pp with the lips, at about the pressure of mp): (MIDI, damping 1/s, smoothing x S0) and
    # (MIDI, x Ob1's breath), what a note plays at pp, blended into mf's like ``pp_slots`` by
    # ``pp_share`` (its pp cells, the lips' place and beating pressure, are ``pp_slots``).
    # Empty: as before.
    pp_lips: tuple[tuple[int, float, float], ...] = ()
    pp_breath: tuple[tuple[int, float], ...] = ()
    # Chart entries beyond oboe.CHART (the third octave: THIRD_OCTAVE): (MIDI, controls).
    extra: tuple[tuple[int, tuple[str, ...]], ...] = ()
    # The open holes' viscous loss for an experiment (double_reed.HOLE_VISCOUS's factor for this
    # oboe's runs and impedances; None: the module's, on since 2026-12-03).
    hole_viscous: float | None = None
    # The reed following the tongue's release (2026-12-03, docs/fable/REEDS_FINDINGS.md R1
    # hypothesis 4, docs/WOODWIND_PLAN.md "The reed law"): the opening's share rises linearly
    # over this many seconds from the release (``tongue_opening``); None: the engine's tongue,
    # its 4 ms raised cosine.
    tongue_open_s: float | None = None
    # The reed's rest opening under the lips (m^2; 2026-12-03, docs/OBOE_DEPTH_PLAN.md Option 1,
    # the lip law "open2": a more open, softer reed, Almeida et al. 2007 Sec. III.B.1's "around
    # 2 mm^2"):
    # each note's area stiffness k_s = its mf beating pressure / this, so its rest opening at mf is
    # this; None: double_reed.K_S_PA_M2 for every note (the lips close the slit at the reed's own
    # stiffness), as before.
    reed_open_m2: float | None = None
    # The same per note (MIDI, m^2): a player opens the reed for the low notes and pinches it for
    # the high ones (docs/OBOE_DEPTH_PLAN.md "Option 1, worked"); a note not listed takes
    # ``reed_open_m2`` or, None, the reed's own stiffness. Empty: as before.
    reed_opens: tuple[tuple[int, float], ...] = ()

    def opening(self, midi: int) -> float | None:
        """The note's rest opening under the lips at mf (m^2), or None: its beating pressure /
        double_reed.K_S_PA_M2 (the lips close the slit at the reed's own stiffness)."""
        return next((a for m, a in self.reed_opens if m == midi), self.reed_open_m2)

    def stiffness_at(self, midi: int) -> float:
        """The reed's area stiffness for a note (Pa / m^2): its ``opening``'s law, else
        double_reed.K_S_PA_M2."""
        a = self.opening(midi)
        return dr.K_S_PA_M2 if a is None else self.lip_pressure_at(midi, MF_VEL) / a

    def embouchure_at(self, midi: int, vel: float) -> float:
        w = pp_share(vel)
        if w > 0.0:
            pp = next((f for m, f, _ in self.pp_slots if m == midi), None)
            if pp is not None:
                if w >= 1.0:
                    return pp
                f = self.embouchure(midi)
                return f * (pp / f) ** w
        f = self.embouchure(midi)
        w = ff_share(vel)
        if w > 0.0:
            ff = next((f2 for m, f2, _ in self.ff_slots if m == midi), None)
            if ff is not None:  # the lips' place: in log frequency
                return ff if w >= 1.0 else f * (ff / f) ** w
        return f

    def lip_pressure_at(self, midi: int, vel: float) -> float:
        w = pp_share(vel)
        if w > 0.0:
            pp = next((pm for m, _, pm in self.pp_slots if m == midi), None)
            if pp is not None:
                if w >= 1.0:
                    return pp
                pm = self.lip_pressure(midi)
                return pm + w * (pp - pm)
        pm = self.lip_pressure(midi)
        w = ff_share(vel)
        if w > 0.0:
            ff = next((p2 for m, _, p2 in self.ff_slots if m == midi), None)
            if ff is not None:
                return ff if w >= 1.0 else pm + w * (ff - pm)
        return pm

    def damping_at(self, midi: int, vel: float) -> float:
        own = dr.REED_DAMPING_S if self.damping_s is None else self.damping_s
        d = next((d for m, d, _ in self.lips if m == midi), own)
        w = pp_share(vel)
        if w > 0.0:
            pp = next((d2 for m, d2, _ in self.pp_lips if m == midi), None)
            if pp is not None:
                return pp if w >= 1.0 else d + w * (pp - d)
        w = ff_share(vel)
        if w > 0.0:
            ff = next((d2 for m, d2, _ in self.ff_lips if m == midi), None)
            if ff is not None:
                return ff if w >= 1.0 else d + w * (ff - d)
        return d

    def smoothing_at(self, midi: int, vel: float) -> float:
        own = dr.SMOOTH_S if self.smooth_s is None else self.smooth_s
        s = next((s for m, _, s in self.lips if m == midi), own)
        w = pp_share(vel)
        if w > 0.0:
            pp = next((s2 for m, _, s2 in self.pp_lips if m == midi), None)
            if pp is not None:
                return pp if w >= 1.0 else s + w * (pp - s)
        w = ff_share(vel)
        if w > 0.0:
            ff = next((s2 for m, _, s2 in self.ff_lips if m == midi), None)
            if ff is not None:
                return ff if w >= 1.0 else s + w * (ff - s)
        return s

    def breath_at(self, midi: int, vel: float) -> float:
        """The mouth pressure (Pa): Ob1's (``oboe.breath_pa``), x the soft embouchure's
        factor at pp, blended out by mp (``pp_share``)."""
        p = ob.breath_pa(midi, vel)
        w = pp_share(vel)
        if w > 0.0:
            k = next((k for m, k in self.pp_breath if m == midi), None)
            if k is not None:
                return p * (1.0 + w * (k - 1.0))
        return p

    def reed(self) -> dr.Reed:
        return dr.Reed(p_m_pa=self.p_m_pa, volume_m3=self.reed_volume_m3, damping_s=self.damping_s)

    def bore(self) -> Bore:
        return Bore(
            self.profile_x_m[-1], self.profile_x_m, self.profile_r_m, self.hole_x_m,
            self.hole_b_m, ob.HOLE_T,
        )  # fmt: skip

    def keys(self) -> dr.Keys:
        lift = list(ob.KEYS.lift_m)
        lift[ob.HOLE_KEYS.index("16p")] = self.hole_b_m[ob.HOLE_KEYS.index("16p")] / 2
        keys = replace(ob.KEYS, lift_m=tuple(lift))
        return keys if not self.extra else replace(keys, fingering=partial(_fingering, self.extra))

    def key(self) -> str:
        """A cache key: the tube, the reed and the engine's and player's sources (not this
        module's: its fit and plots don't change a played note; ``played`` and ``blow`` are
        ``oboe.py``'s, so a change to them must change ``PLAYER_VERSION``)."""
        d = json.dumps(
            [self.profile_x_m, self.profile_r_m, self.hole_x_m, self.hole_b_m,
             self.reed_volume_m3, self.p_m_pa, PLAYER_VERSION]
            + ([] if self.damping_s is None and self.smooth_s is None
               else [self.damping_s, self.smooth_s])
            + ([] if not self.lips else [["lips", *self.lips]])
            + ([] if not self.ff_lips else [["ff_lips", *self.ff_lips]])
            + ([] if not self.extra else [["extra", *self.extra]])
            + ([] if not self.hole_viscous else [["hole_viscous", self.hole_viscous]])
            + ([] if self.tongue_open_s is None else [["tongue_open_s", self.tongue_open_s]])
            + ([] if self.reed_open_m2 is None else [["reed_open_m2", self.reed_open_m2]])
            + ([] if not self.reed_opens else [["reed_opens", *self.reed_opens]]),
            sort_keys=True,
        )  # fmt: skip
        src = source_key("air.py", "double_reed.py", "oboe.py")
        return hashlib.sha256((d + src).encode()).hexdigest()[:16]


def _fingering(extra: tuple, midi: int):
    """oboe.fingering, with ``extra``'s entries (the third octave) added."""
    for m, controls in extra:
        if m == midi:
            out = np.zeros(len(ob.CONTROLS))
            out[[ob.CI[c] for c in controls]] = 1.0
            return out
    return ob.fingering(midi)


# The third octave, C#6-F6: the Woodwind Fingering Guide's "Basic" fingerings (web:
# http://www.wfg.woodwind.org/oboe/ob_bas_3.html; legend ob_fing.html: "0" the half-hole,
# "I" the thumb's octave key) as this model's controls, the one per note the main oboe plays
# (scripts/oboe_high_notes.py tried them all on the tube: reports/woodwind/oboe/design/
# high_notes.json). D6: the guide's "good intonation" one; D#6: the low-B one (the Eb one
# plays a semitone low here).
THIRD_OCTAVE = {
    "C#6": ("-23|1-- C", ("L2", "L3", "R1", "C")),
    "D6": ("023|-2- C", ("HH", "L2", "L3", "R2", "C")),
    "D#6": ("023B|-23", ("HH", "L2", "L3", "B", "R2", "R3")),
    "E6": ("I 02-|---", ("Oct1", "HH", "L2")),
    "F6": ("I 02- G# Eb|-23", ("Oct1", "HH", "L2", "G#", "Eb", "R2", "R3")),
}
MAIN_CONFIG = Path(__file__).resolve().parents[2] / "config" / "woodwind" / "oboe.json"


def main_oboe() -> Oboe:
    """The main oboe, from ``config/woodwind/oboe.json``: the designed tube (its 50
    variables on the Strasser), the reed, each note's embouchure (and pp embouchure), the
    lips per note, the ff embouchure (``ff``: the cells and lips a note plays at ff, when it
    has its own), the soft embouchure (``soft``: the cells, lips and breath a note plays at
    pp, when it has its own; its cells replace ``embouchure.pp``'s) and the third octave.
    ``$VARIMU_OBOE``: another config of the same form (a candidate, to listen to)."""
    import os

    path = os.environ.get("VARIMU_OBOE") or MAIN_CONFIG
    return main_oboe_from(json.loads(Path(path).read_text()))


def main_oboe_from(d: dict) -> Oboe:
    """``main_oboe`` from a config's contents."""
    midi = ob.midi_of
    ff = d.get("ff", {})
    soft = d.get("soft", {})
    pp = d["embouchure"]["pp"] | soft.get("slots", {})
    base = replace(
        strasser(d["reed"]["volume_m3"]),
        name=d["name"],
        damping_s=d["reed"].get("damping_s"),
        smooth_s=d["reed"].get("smooth_s"),
    )
    geo = from_vector(np.asarray(d["tube"]["u"], dtype=float), base)
    return replace(
        geo,
        slots=tuple((midi(n), f, pm) for n, (f, pm) in d["embouchure"]["mf"].items()),
        pp_slots=tuple((midi(n), f, pm) for n, (f, pm) in pp.items()),
        lips=tuple((midi(n), dmp, sm) for n, (dmp, sm) in d["lips"]["per_note"].items()),
        extra=tuple((midi(n), tuple(c)) for n, c in d["third_octave"]["controls"].items()),
        ff_slots=tuple((midi(n), f, pm) for n, (f, pm) in ff.get("slots", {}).items()),
        ff_lips=tuple((midi(n), dmp, sm) for n, (dmp, sm) in ff.get("lips", {}).items()),
        pp_lips=tuple((midi(n), dmp, sm) for n, (dmp, sm) in soft.get("lips", {}).items()),
        pp_breath=tuple((midi(n), k) for n, k in soft.get("breath", {}).items()),
        tongue_open_s=d.get("tongue_open_s"),
        reed_open_m2=d["reed"].get("open_m2"),
        reed_opens=tuple((midi(n), a) for n, a in d["reed"].get("opens", {}).items()),
    )


def reed_law(
    geo: Oboe, reed_hz: float, damping_s: float, p_m_pa: float, smooth: float, open_s: float
) -> Oboe:
    """One embouchure for every note and dynamic (2026-12-03, docs/fable/HANDOFF_REEDS_ADOPT.md
    step 3: the per-note cells replaced by a reed law): the reed's resonance, the lips' damping
    and beating pressure, the closure's smoothing and the reed's opening after the tongue."""
    notes = list(ob.NOTES) + [m for m, _ in geo.extra]
    return replace(
        geo,
        slots=tuple((m, reed_hz, p_m_pa) for m in notes),
        lips=tuple((m, damping_s, smooth) for m in notes),
        pp_slots=(), ff_slots=(), ff_lips=(), pp_lips=(), pp_breath=(),
        tongue_open_s=open_s,
    )  # fmt: skip


def strasser(reed_volume_m3: float = 0.0756e-6) -> Oboe:
    return Oboe(reed_volume_m3=reed_volume_m3)


def from_vector(u: np.ndarray, base: Oboe) -> Oboe:
    """The design for normalized variables u (each in [-1, 1]; 0 = the Strasser)."""
    u = np.asarray(u, float)
    i = 0
    bore_u = u[i : i + BORE_POINTS]
    i += BORE_POINTS
    bell_u = u[i : i + BELL_POINTS]
    i += BELL_POINTS
    dx_u = u[i : i + len(MOVABLE)]
    i += len(MOVABLE)
    db_u = u[i : i + len(MOVABLE)]
    i += len(MOVABLE)
    perf_u = u[i]
    # The bore: the Strasser's radius x (1 + delta), delta a smooth curve through the
    # control points (0 at the upper joint's top, where the staple meets it).
    xs_main = np.arange(X_UPPER, X_BELL + 1e-9, STEP_M)
    xs_main[-1] = X_BELL
    ctrl_x = np.linspace(X_UPPER, X_BELL, BORE_POINTS + 1)
    delta = PchipInterpolator(ctrl_x, np.concatenate([[0.0], BORE_SPAN * bore_u]))(xs_main)
    r_main = np.interp(xs_main, _X0, _R0) * (1 + delta)
    knees = _X0[(_X0 > X_BELL) & (_X0 <= X_END)]
    xs_bell = np.union1d(np.linspace(X_BELL, X_END, 13)[1:], knees)
    bell_x = np.linspace(X_BELL, X_END, BELL_POINTS + 1)
    bell_mult = np.concatenate([[delta[-1]], BELL_SPAN * bell_u])
    r_bell = np.interp(xs_bell, _X0, _R0) * (1 + PchipInterpolator(bell_x, bell_mult)(xs_bell))
    px = tuple(_X0[:N_HEAD]) + tuple(xs_main) + tuple(xs_bell)
    pr = tuple(_R0[:N_HEAD]) + tuple(r_main) + tuple(r_bell)
    hx, hb = list(ob.HOLE_X), list(ob.HOLE_B)
    for k, name in enumerate(MOVABLE):
        idx = ob.HOLE_KEYS.index(name)
        span = HOLE_SPAN_KEY_M if KIND[name] == "cap" else HOLE_SPAN_FINGER_M
        hx[idx] = ob.HOLE_X[idx] + span * dx_u[k]
        hb[idx] = ob.HOLE_B[idx] * math.exp(HOLE_LOG_SPAN * db_u[k])
    p = ob.HOLE_KEYS.index("16p")
    hx[p] = hx[ob.HOLE_KEYS.index(16)]
    hb[p] = ob.HOLE_B[p] * math.exp(HOLE_LOG_SPAN * perf_u)
    return replace(
        base,
        profile_x_m=tuple(float(v) for v in px),
        profile_r_m=tuple(float(v) for v in pr),
        hole_x_m=tuple(float(v) for v in hx),
        hole_b_m=tuple(float(v) for v in hb),
    )


# --- the tube in the frequency domain ------------------------------------------------------


def fingerings() -> np.ndarray:
    return np.stack([ob.fingering(m) for m in ob.NOTES])


def input_impedance(geo: Oboe, freqs_hz: np.ndarray, pressed: np.ndarray | None = None):
    """The input impedance at the reed's tip (Pa s / m^3; fingerings x freqs) with each
    fingering's holes held open or shut: ``double_reed.simulate``'s grid (the nodes'
    volumes with the reed's lump and the closed chimneys, the cells' masses and wall losses,
    each hole a mass into its radiation, the bell's load), linear (the holes' jet loss is
    left out). Solved by eliminating the tridiagonal system from the bell up."""
    bore = geo.bore()
    pressed = fingerings() if pressed is None else pressed
    dt = 1.0 / FS_SIM
    dx = C * dt / dr.COURANT
    n_cells = int(bore.length_m / dx)
    extra = bore.length_m - n_cells * dx
    nn = n_cells + 1
    x_node = np.arange(nn) * dx
    r_node = bore.radius(x_node)
    r_half = bore.radius(x_node[:-1] + dx / 2)
    s_node, s_half = math.pi * r_node**2, math.pi * r_half**2
    vol = s_node * dx
    vol[0] /= 2
    vol[-1] /= 2
    vol[0] += geo.reed_volume_m3
    b = np.asarray(bore.hole_b_m)
    t = np.asarray(bore.hole_t_m)
    hole_s = math.pi * b * b
    pos = np.asarray(bore.hole_x_m) / dx
    j = np.floor(pos).astype(int)
    a = pos - j
    np.add.at(vol, j, (1 - a) * hole_s * t)
    np.add.at(vol, j + 1, a * hole_s * t)
    w = 2 * math.pi * np.asarray(freqs_hz)[None, :]  # (1, nf)
    mass = RHO * dx / s_half  # (cells,)
    scale = LOSS_REF_RADIUS_M / r_half
    alpha0, alpha_k = loss_terms()
    hp = sum(
        ak * (1j * w) / (1j * w + 2 * math.pi * fk)
        for ak, fk in zip(alpha_k, LOSS_CORNERS_HZ, strict=True)
    )
    z_cell = 1j * w * mass[:, None] + 2 * C * (scale * mass)[:, None] * (alpha0 + hp)
    y_cell = 1 / z_cell  # (cells, nf)
    diag = 1j * w * (vol / (RHO * C * C))[:, None]  # (nodes, nf)
    diag = diag + 0j
    diag[:-1] += y_cell
    diag[1:] += y_cell
    r_end = float(r_node[-1])
    s_end = math.pi * r_end**2
    l_bell = RHO * (0.61 * r_end + extra) / s_end
    diag[-1] += 1 / (RHO * C / s_end) + 1 / (1j * w[0] * l_bell)
    off = -y_cell  # (cells, nf)
    nfing = pressed.shape[0]
    heights = dr.hole_heights(geo.keys(), pressed)  # (fingerings, holes)
    area = dr.hole_area(heights, b)
    d = np.broadcast_to(diag, (nfing,) + diag.shape).copy()  # (fing, nodes, nf)
    o = np.broadcast_to(off, (nfing,) + off.shape).copy()
    l_in = RHO * (t + dr.HOLE_INNER_CORR * b) / hole_s
    visc = dr.HOLE_VISCOUS if geo.hole_viscous is None else geo.hole_viscous
    if visc:  # the engine's chimney loss: R_0 + sum R_k j w / (j w + w_k)
        r0_h, rk_h = dr.hole_loss_terms(l_in, b, visc)
        jw = 1j * w
        r_h = r0_h[:, None, None] + sum(
            rk_h[k][:, None, None] * jw / (jw + 2 * math.pi * fk)
            for k, fk in enumerate(dr.LOSS_CORNERS_HZ)
        )  # (holes, 1, nf)
    for h in range(b.size):
        open_ = area[:, h] > 1e-12
        if not open_.any():
            continue
        ah = area[open_, h][:, None]
        l_out = RHO * dr.HOLE_OUTER_CORR * b[h] / ah
        z_out = 1 / (ah / (RHO * C) + 1 / (1j * w * l_out))
        z_in = 1j * w * l_in[h] + (r_h[h] if visc else 0.0)
        y_h = 1 / (z_in + z_out)  # (open fingerings, nf)
        jj, aa = j[h], a[h]
        d[open_, jj] += (1 - aa) ** 2 * y_h
        d[open_, jj + 1] += aa * aa * y_h
        o[open_, jj] += (1 - aa) * aa * y_h
    eff = d[:, -1]
    for k in range(nn - 2, -1, -1):
        eff = d[:, k] - o[:, k] ** 2 / eff
    return 1 / eff


FREQS_HZ = np.geomspace(170.0, 3400.0, 900)  # ~5.8 c a point
# The harmonics checked against resonances: below the tone holes' cutoff region (~1.3-1.5
# kHz on this oboe) the resonances are what the regime locks to; above it they are weak and
# irregular (the Strasser's B4 reads -100 c at 3 f, 1.5 kHz).
H2_MAX_HZ = 2000.0
H3_MAX_HZ = 1500.0


def peaks(z: np.ndarray, freqs_hz: np.ndarray = FREQS_HZ, floor: float = 0.08):
    """The resonances of one fingering: (Hz, |Z|) of each local maximum of |Z| (refined by a
    parabola in log |Z| over log f) at least ``floor`` x the largest."""
    m = np.abs(z)
    k = np.flatnonzero((m[1:-1] > m[:-2]) & (m[1:-1] >= m[2:])) + 1
    k = k[m[k] >= floor * m.max()]
    lm, lf = np.log(m), np.log(freqs_hz)
    den = lm[k - 1] - 2 * lm[k] + lm[k + 1]
    off = 0.5 * (lm[k - 1] - lm[k + 1]) / np.where(den != 0, den, 1.0)
    off = np.clip(off, -1, 1)
    f = np.exp(np.interp(k + off, np.arange(lf.size), lf))
    height = np.exp(lm[k] - 0.25 * (lm[k - 1] - lm[k + 1]) * off)
    return list(zip(f.tolist(), height.tolist(), strict=True))


def register(midi: int) -> int:
    """The register a chart fingering plays in: the second from C#5 (the half-hole, the
    octave keys, C6's alternate)."""
    return 2 if midi >= ob.midi_of("C#5") else 1


def cents(f: float, ref_hz: float) -> float:
    return 1200 * math.log2(f / ref_hz)


def nearest(pk: list, f_hz: float, within_c: float = 250.0):
    """The resonance nearest f (in cents), if within ``within_c``."""
    if not pk:
        return None
    best = min(pk, key=lambda p: abs(cents(p[0], f_hz)))
    return best if abs(cents(best[0], f_hz)) <= within_c else None


@dataclass
class Passive:
    """One fingering's resonances as the player sees them."""

    played_c: float | None  # the played resonance re the note (cents)
    harm2_c: float | None  # the resonance near 2 f re 2 f
    harm3_c: float | None  # near 3 f re 3 f (first register)
    wrong_ratio: float | None  # |Z| of the wrong regime's resonance re the played one
    # Second register: |Z| at f / 2 and 3 f / 2 re the played peak. Together with the played
    # resonance (2 x f / 2) they hold up a regime an octave below, the first register's: on
    # the first designed tube (2026-11-30) D5's 3 f / 2 went 0.34 -> 0.57 of its peak and the
    # reed hung on an octave low for ~50 ms after the key, tongued too.
    sub_half: float | None = None
    sub_3half: float | None = None


def passive(geo: Oboe, targets_c: dict[int, float] | None = None) -> dict[int, Passive]:
    """Every chart fingering's played resonance (the one nearest the note plus its target
    pull), its harmonics' resonances, its wrong regime's strength and (second register) the
    support for the regime an octave below."""
    z = input_impedance(geo, FREQS_HZ)
    lf = np.log(FREQS_HZ)
    out = {}
    for row, m in enumerate(ob.NOTES):
        pk = peaks(z[row])
        f_note = hz(m) * 2 ** ((targets_c or {}).get(m, 0.0) / 1200)
        p = nearest(pk, f_note, 300.0)
        if p is None:
            out[m] = Passive(None, None, None, None)
            continue
        f_p = p[0]
        h2 = nearest(pk, 2 * f_p, 200.0) if 2 * f_p < H2_MAX_HZ else None
        h3 = nearest(pk, 3 * f_p, 200.0) if register(m) == 1 and 3 * f_p < H3_MAX_HZ else None
        wrong = nearest(pk, f_p / 2 if register(m) == 2 else 2 * f_p, 250.0)
        sub = [None, None]
        if register(m) == 2:
            mag = np.abs(z[row])
            sub = [float(np.interp(math.log(k * f_p), lf, mag)) / p[1] for k in (0.5, 1.5)]
        out[m] = Passive(
            cents(f_p, hz(m)),
            None if h2 is None else cents(h2[0], 2 * f_p),
            None if h3 is None else cents(h3[0], 3 * f_p),
            None if wrong is None else wrong[1] / p[1],
            *sub,
        )
    return out


# --- the fit -------------------------------------------------------------------------------

W_TUNE_C = 4.0  # the played resonance: 4 c is one unit of misfit
W_H2_C = 8.0
W_H3_C = 16.0
# The wrong regime's |Z| re the played one, at most. In the first register the resonance an
# octave up is 1.1-1.8 x the played one on the Strasser (a cone's peaks rise), which plays
# there anyway: only a guard against growth. In the second the octave down must be weak.
WRONG_MAX = {1: 2.0, 2: 0.55}
W_WRONG = 0.05
W_MISSING = 20.0  # a fingering whose played resonance isn't found
W_REG_BORE = 0.3  # per unit of u: prefer the Strasser (an oboe)
W_REG_HOLE = 0.15
W_SMOOTH = 1.0  # the bore's control points' second difference, per 0.5 of u
W_GEOM = 50.0  # hard-ish limits: holes inside the bore's width and apart
# The octave-below regime's support in the second register (``Passive.sub_*``), at most: the
# Strasser's, whose arrivals at D5 settle in 17-33 ms (f / 2: 0.02-0.13 of the peak, 3 f / 2:
# 0.01-0.40, 0.34 at D5). Opt-in (``design(..., sub=True)``): the first designed tube was fitted
# without it.
SUB_MAX = (0.12, 0.35)
W_SUB = 0.05


def residuals(
    u: np.ndarray,
    base: Oboe,
    targets_c: dict[int, float],
    sub: bool = False,
    harm2_c: dict[int, float] | None = None,
) -> np.ndarray:
    """``harm2_c``: per note the passive second resonance's target re 2 f (cents; absent: 0,
    the exact octave, as before). The reed pulls it flat of the first (docs/fable/
    REEDS_FINDINGS.md R1: a ratio of 1.98 with the reed on favours the octave on re-attacks),
    so the bell notes' target sits a little over it. A note's None: its second resonance is
    left out (near 2 kHz it comes and goes under a tiny change, a kink the fit can't step over)."""
    geo = from_vector(u, base)
    pas = passive(geo, targets_c)
    res = []
    for m in ob.NOTES:
        p = pas[m]
        if sub and register(m) == 2:
            res += [
                0.0 if v is None else max(0.0, v - lim) / W_SUB
                for v, lim in zip((p.sub_half, p.sub_3half), SUB_MAX, strict=True)
            ]
        if p.played_c is None:
            res += [W_MISSING, 0.0, 0.0, 0.0]
            continue
        res.append((p.played_c - targets_c.get(m, 0.0)) / W_TUNE_C)
        h2 = 0.0 if harm2_c is None else harm2_c.get(m, 0.0)
        res.append(0.0 if p.harm2_c is None or h2 is None else (p.harm2_c - h2) / W_H2_C)
        res.append(0.0 if p.harm3_c is None else p.harm3_c / W_H3_C)
        lim = WRONG_MAX[register(m)]
        res.append(0.0 if p.wrong_ratio is None else max(0.0, p.wrong_ratio - lim) / W_WRONG)
    nb = BORE_POINTS
    res += list(W_REG_BORE * u[: nb + BELL_POINTS])
    res += list(W_REG_HOLE * u[nb + BELL_POINTS :])
    bu = np.concatenate([[0.0], u[:nb]])
    res += list(W_SMOOTH * (bu[:-2] - 2 * bu[1:-1] + bu[2:]) / 0.5)
    res += list(W_GEOM * geometry_violations(geo))
    return np.asarray(res, float)


def geometry_violations(geo: Oboe) -> np.ndarray:
    """In metres (0 = fine): each hole's diameter past 0.95 of the bore's at its place, each
    pair of neighbouring holes' centres closer than their radii plus 1.5 mm, the bore
    narrowing toward the bell (a reamer only widens)."""
    bore = geo.bore()
    v = []
    keys = [k for k in ob.HOLE_KEYS if k != "16p"]
    xs = np.array([geo.hole_x_m[ob.HOLE_KEYS.index(k)] for k in keys])
    bs = np.array([geo.hole_b_m[ob.HOLE_KEYS.index(k)] for k in keys])
    r = bore.radius(xs)
    v += list(np.maximum(0.0, bs - 0.95 * r))
    order = np.argsort(xs)
    xs, bs = xs[order], bs[order]
    v += list(np.maximum(0.0, bs[:-1] + bs[1:] + 1.5e-3 - np.diff(xs)))
    x = np.asarray(geo.profile_x_m)
    rr = np.asarray(geo.profile_r_m)
    main = (x >= X_UPPER) & (x <= X_END)
    v += [float(np.sum(np.maximum(0.0, -np.diff(rr[main]))))]
    return np.asarray(v) * 100.0  # 1 cm of violation is one unit (x W_GEOM)


def design(
    base: Oboe,
    targets_c: dict[int, float],
    u0: np.ndarray | None = None,
    verbose: bool = True,
    sub: bool = False,
    harm2_c: dict[int, float] | None = None,
    max_nfev: int | None = None,
) -> tuple[Oboe, np.ndarray]:
    """The tube fitted to the targets (least squares, bounded, finite differences); ``sub``
    also keeps the second register's octave-below support under SUB_MAX."""
    from scipy.optimize import least_squares

    u0 = np.zeros(n_vars()) if u0 is None else u0
    sol = least_squares(
        residuals,
        u0,
        bounds=(-np.ones(n_vars()), np.ones(n_vars())),
        args=(base, targets_c, sub, harm2_c),
        diff_step=2e-3,
        x_scale=1.0,
        max_nfev=max_nfev or 60 * n_vars(),
        verbose=2 if verbose else 0,
    )
    return from_vector(sol.x, base), sol.x


def passive_table(geo: Oboe, targets_c: dict[int, float] | None = None) -> dict[str, dict]:
    pas = passive(geo, targets_c)
    return {
        ob.name_of(m): {k: (None if v is None else round(v, 2)) for k, v in asdict(pas[m]).items()}
        for m in ob.NOTES
    }


# --- the played instrument (``oboe.py``'s player on a designed tube) -----------------------


def simulate(geo: Oboe, ctl, engine: str | None = None) -> dict[str, np.ndarray]:
    """``double_reed.simulate`` on the designed tube and reed (its closure smoothing is a
    module constant there: set for this run, then restored). ``engine``: "rust" (the default,
    ``reed_rust.ENGINE``) or "python" (``double_reed.simulate``, the reference)."""
    from . import reed_rust

    run = dr.simulate if reed_rust.check_engine(engine) == "python" else reed_rust.simulate_double
    if geo.smooth_s is None and geo.hole_viscous is None:
        return run(geo.bore(), ctl, geo.reed())
    keep = dr.SMOOTH_S, dr.HOLE_VISCOUS
    if geo.smooth_s is not None:
        dr.SMOOTH_S = geo.smooth_s
    if geo.hole_viscous is not None:
        dr.HOLE_VISCOUS = geo.hole_viscous
    try:
        return run(geo.bore(), ctl, geo.reed())
    finally:
        dr.SMOOTH_S, dr.HOLE_VISCOUS = keep


def perform(geo: Oboe, events, seconds, seed=1, ideal=False, start_midi=None, breath=None):
    """``breath``: the mouth pressure law (midi, vel) -> Pa; None: ``geo.breath_at`` (Ob1's,
    with the soft embouchure's factor at pp; ``oboe.breath_pa`` when the oboe has none)."""
    lips = bool(geo.lips or geo.ff_lips or geo.pp_lips)
    ctl = dr.perform(
        geo.keys(), geo.hole_b_m, events, seconds, breath or geo.breath_at, seed, ideal,
        start_midi, geo.embouchure_at, geo.lip_pressure_at,
        geo.damping_at if lips else None, geo.smoothing_at if lips else None,
        None if geo.reed_open_m2 is None and not geo.reed_opens else geo.stiffness_at,
    )  # fmt: skip
    if geo.tongue_open_s is not None:
        tongue_opening(ctl, geo.keys(), events, geo.tongue_open_s)
    return ctl


def tongue_opening(ctl, keys, events, open_s: float) -> None:
    """The tongued notes' release reshaped in place: from ``dr.TONGUE_DELAY_S`` after a key
    pressed from silence until the tongue stops the reed again, the reed's opening share rises
    linearly over ``open_s`` (the engine's tongue is a spring CONTACT_STIFFNESS x tongue x the
    reed's: share = 1 / (1 + CONTACT_STIFFNESS x tongue)), as ``fable_oboe_lowgrid.py --open``."""
    t = np.arange(ctl.tongue.size) / FS_SIM
    held: list[int] = []
    spans: list[list[float]] = []
    for e in sorted((e for e in events if keys.fingering(e.midi) is not None),
                    key=lambda e: (e.t_s, e.on)):  # fmt: skip
        if e.on:
            if not held:
                spans.append([e.t_s + dr.TONGUE_DELAY_S, math.inf])
            held = [h for h in held if h != e.midi] + [e.midi]
        else:
            held = [h for h in held if h != e.midi]
            if not held and spans and spans[-1][1] == math.inf:
                spans[-1][1] = e.t_s
    for t_rel, t_end in spans:
        sel = (t >= t_rel) & (t < t_end)
        share = np.clip((t[sel] - t_rel) / open_s, 1e-3, 1.0)
        ctl.tongue[sel] = np.minimum(1.0, (1 / share - 1) / dr.CONTACT_STIFFNESS)


def blow(geo: Oboe, midi: int, seconds: float = 0.5, vel: float = 2 / 3) -> dict:
    ev = [Event(0.02, midi, True, vel), Event(seconds, midi, False)]
    return simulate(geo, perform(geo, ev, seconds + 0.01, ideal=True))


def played(geo: Oboe, midi: int, vel: float = 2 / 3) -> tuple[float, float]:
    """(Hz or nan, off-harmonic dB) of the note held 0.9 s, measured over 0.45-0.9 s."""
    out = blow(geo, midi, seconds=0.9, vel=vel)
    f = ob.sounding(out, midi, 0.45)
    if not np.isfinite(f):
        return float("nan"), float("nan")
    seg = out["mouthpiece"][int(0.45 * dr.FS_SIM) :]
    return f, ob.off_harmonic_db(seg, f)


def _slot_row(args) -> list[list[float]]:
    geo, m = args
    return [
        [played(replace(geo, reed_hz=f, p_m_pa=pm, slots=()), m)[0] for f in ob.SLOT_HZ]
        for pm in ob.SLOT_PM
    ]


def find_slots(
    geo: Oboe, workers: int = 14, verbose: bool = True, key: str | None = None
) -> tuple[Oboe, dict]:
    """``oboe.find_slots`` on the designed tube, cached by its key (``key``: a recorded
    one, for a tube rebuilt from rounded variables). Returns the geometry with the slots
    and the table (each note's grid and its cell's neighbour count)."""
    path = CACHE / f"oboe_designed_slots_{key or geo.key()}.json"
    if path.exists():
        d = json.loads(path.read_text())
    else:
        rows = ob.pmap(_slot_row, [(replace(geo, slots=()), m) for m in ob.NOTES], workers)
        d = {"centre": {}, "played_hz": {}, "secure": {}}
        for m, grid in zip(ob.NOTES, rows, strict=True):
            ok = np.isfinite(np.asarray(grid, dtype=float))
            cell = ob.most_secure(ok)
            if cell is not None:
                d["centre"][str(m)] = (ob.SLOT_HZ[cell[1]], ob.SLOT_PM[cell[0]])
                pad = np.pad(ok.astype(int), 1)
                i, jj = cell
                d["secure"][str(m)] = int(pad[i : i + 3, jj : jj + 3].sum() - 1)
            d["played_hz"][str(m)] = [
                [None if not np.isfinite(f) else round(f, 2) for f in r] for r in grid
            ]
        CACHE.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(d, indent=1))
    if verbose:
        n = len(d["centre"])
        print(f"  slots: {n} of {len(ob.NOTES)} notes speak somewhere", flush=True)
    slots = tuple((int(k), f, pm) for k, (f, pm) in d["centre"].items())
    return replace(geo, slots=slots), d


LIP_MIN_NEIGHBOURS = 5  # "secure": of the 8 neighbouring embouchure cells, this many speak


def lipped(geo: Oboe, table: dict, min_neighbours: int = LIP_MIN_NEIGHBOURS):
    """The player tuning with the lips (a choice for the designed oboe, 2026-11-30): of a
    note's embouchure cells (``find_slots``' grid at mf) that speak with at least
    ``min_neighbours`` speaking neighbours, the one most in tune; with none so secure,
    ``oboe.most_secure``'s cell. Returns the geometry with those slots and per note
    (neighbours, cents at the cell)."""
    slots, info = [], {}
    for m in ob.NOTES:
        grid = np.array(
            [[np.nan if f is None else f for f in r] for r in table["played_hz"][str(m)]],
            dtype=float,
        )
        ok = np.isfinite(grid)
        if not ok.any():
            continue
        pad = np.pad(ok.astype(int), 1)
        nb = sum(
            pad[1 + di : 1 + di + ok.shape[0], 1 + dj : 1 + dj + ok.shape[1]]
            for di in (-1, 0, 1)
            for dj in (-1, 0, 1)
            if (di, dj) != (0, 0)
        )
        c = np.where(ok, 1200 * np.log2(np.where(ok, grid, 1.0) / hz(m)), np.inf)
        good = ok & (nb >= min_neighbours)
        if good.any():
            i, j = np.unravel_index(np.argmin(np.where(good, np.abs(c), np.inf)), c.shape)
        else:
            i, j = ob.most_secure(ok)
        slots.append((m, ob.SLOT_HZ[j], ob.SLOT_PM[i]))
        info[m] = (int(nb[i, j]), round(float(c[i, j]), 1))
    return replace(geo, slots=tuple(slots)), info


def _survey_one(args):
    geo, m, vel = args
    f, off = played(geo, m, vel)
    return (None if not np.isfinite(f) else cents(f, hz(m))), (
        None if not np.isfinite(off) else off
    )


def survey(geo: Oboe, workers: int = 14) -> dict[str, dict[str, dict]]:
    """Every note at pp / mf / ff: cents and off-harmonic dB (cached by the tube's key)."""
    path = CACHE / f"oboe_designed_survey_{geo.key()}_{_slots_key(geo)}.json"
    if path.exists():
        return json.loads(path.read_text())
    dyns = {"pp": 0.0, "mf": 2 / 3, "ff": 1.0}
    jobs = [(geo, m, v) for v in dyns.values() for m in ob.NOTES]
    res = ob.pmap(_survey_one, jobs, workers)
    out: dict = {}
    k = 0
    for dname in dyns:
        out[dname] = {}
        for m in ob.NOTES:
            c, off = res[k]
            k += 1
            out[dname][ob.name_of(m)] = {
                "cents": None if c is None else round(c, 1),
                "off_harmonic_db": None if off is None else round(off, 1),
            }
    path.write_text(json.dumps(out, indent=1))
    return out


def _slots_key(geo: Oboe) -> str:
    d = geo.slots if not geo.pp_slots else [geo.slots, "pp", geo.pp_slots]
    if geo.ff_slots:
        d = [d, "ff", geo.ff_slots]
    if geo.pp_lips or geo.pp_breath:
        d = [d, "soft", geo.pp_lips, geo.pp_breath]
    return hashlib.sha256(json.dumps(d).encode()).hexdigest()[:8]


# --- the acceptance test (docs/WOODWIND_PLAN.md, "The designed oboe") ----------------------

ACCEPT = {
    # Off-harmonic energy (``oboe.off_harmonic_db`` on 0.45-0.9 s of a held note), at most.
    # Calibrated on this measure (2026-11-30): the Strasser's clean notes read -22 to -28 dB
    # at mf (the breath's noise is the floor), its warbling Bb3 / B3 +3 / +4, wrong regimes
    # +26 to +44. (The plan's "-37 to -48" was not this measure.)
    "periodic_mf_db": -18.0,
    "periodic_ppff_db": -15.0,
    "pitch_mf_c": 10.0,  # |cents| at mf, every note
    "pitch_ppff_c": 25.0,  # at pp and ff (dynamics move a real oboe's pitch too)
    "secure_neighbours": 3,  # the chosen embouchure cell's speaking neighbours, at least
    "settle_ms": 50.0,  # the transitions into D5
    "tone_bands_rms_db": 8.0,  # vs the Iowa oboe at mf
}


def verdict(sv: dict, slot_table: dict) -> dict:
    """The acceptance test's played part, per criterion: what passes and what doesn't."""
    out: dict = {"fail": {}}
    for dname in ("pp", "mf", "ff"):
        lim_c = ACCEPT["pitch_mf_c"] if dname == "mf" else ACCEPT["pitch_ppff_c"]
        lim_db = ACCEPT["periodic_mf_db"] if dname == "mf" else ACCEPT["periodic_ppff_db"]
        bad = {}
        for n, e in sv[dname].items():
            if e["cents"] is None:
                bad[n] = "silent / wrong regime"
            elif abs(e["cents"]) > lim_c:
                bad[n] = f"{e['cents']:+.0f} c"
            elif e["off_harmonic_db"] > lim_db:
                bad[n] = f"{e['off_harmonic_db']:.0f} dB off-harmonic"
        out["fail"][dname] = bad
        played_c = [abs(e["cents"]) for e in sv[dname].values() if e["cents"] is not None]
        out[f"speaks_{dname}"] = f"{len(played_c)} of {len(sv[dname])}"
        if played_c:
            out[f"rms_c_{dname}"] = round(float(np.sqrt(np.mean(np.square(played_c)))), 1)
    insecure = {
        ob.name_of(int(k)): v
        for k, v in slot_table.get("secure", {}).items()
        if v < ACCEPT["secure_neighbours"]
    }
    missing = [ob.name_of(m) for m in ob.NOTES if str(m) not in slot_table["centre"]]
    out["fail"]["secure"] = insecure | {n: "no cell" for n in missing}
    return out


# --- the loop --------------------------------------------------------------------------------


@dataclass
class Round:
    targets_c: dict[int, float]
    u: list[float]
    passive: dict
    survey: dict | None = None
    verdict: dict | None = None
    key: str = ""
    notes: list[str] = field(default_factory=list)
