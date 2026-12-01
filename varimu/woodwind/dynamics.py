"""Dynamics within a note: a crescendo, a diminuendo, a messa di voce, an fp, or a phrase's arc
followed through a held note (2026-12-01, the user's ask: the violin could, the reeds couldn't).

A performance's notes each start at a velocity: the player's breath for it and, on the oboe, the
embouchure set for it (``air.perform``, ``double_reed.perform``). A note's *dynamic* is its
velocity over time while it sounds; ``apply`` makes the controls follow it relative to the
velocity the note started with, as the violin's player does (its ``dynamic``):
- the breath by the ratio breath(midi, v(t)) / breath(midi, v0) (the note's attack, its
  turbulence and any vibrato after scale with it);
- the embouchure, when the instrument sets one per dynamic (the oboe's pp / mf / ff cells and
  lips, ``oboe_design.Oboe.*_at``): the lips' place (the reed's resonance) by its ratio (a
  blend in log frequency, as the cells are blended), the beating pressure, the lips' damping
  and the closure's smoothing by their difference.
Where v(t) is the note's own velocity the controls are unchanged, bit for bit. After a note's
end its change fades out over the instrument's own legato ramp, while the next note's breath
and lips take over (``LEGATO_BREATH_S``, ``EMBOUCHURE_S``), so a slur out of a swell is
continuous.

The score's side (``curve``): a phrase arc as (start, end, v_start, v_end) per bar, followed
through every note (a note's own offset from it, an accent, kept), plus a note's hairpin mark:
``<NN`` a crescendo to velocity NN / 100 by the note's end, ``>NN`` a diminuendo to it, ``<>NN``
a messa di voce peaking at it, and ``fp`` (forte, then the arc's piano at once).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace

import numpy as np

from .air import FS_SIM

STEP = 96  # the curves are evaluated every 1 ms and interpolated between
# fp: the forte held this long after the onset, then down to the arc over FP_FALL_S.
# provisional: model knowledge (an fp's accent is the attack; the piano follows at once).
FP_HOLD_S = 0.04
FP_FALL_S = 0.12
# A hairpin's ramp over this share of the note (a crescendo / diminuendo starts after the
# attack and arrives just before the release); a messa di voce's sin(pi s) over the same.
HAIRPIN_SPAN = (0.05, 0.95)
SWELL_SPAN = (0.10, 0.90)
ARC_JUMP_S = 0.06  # where a phrase arc steps at a barline, a held note moves over this
_MARK = re.compile(r"(<>|<|>)(\d+)")


@dataclass(frozen=True)
class Shaped:
    """One note's dynamic: its span (s), MIDI note, the velocity it started with, and its
    velocity over the span as knots (times, velocities; linear between)."""

    t0_s: float
    t1_s: float
    midi: int
    vel: float
    knots_t: np.ndarray
    knots_v: np.ndarray

    def flat(self) -> bool:
        return bool(np.all(self.knots_v == self.vel))


# --- the score's side ------------------------------------------------------------------------


def hairpin(marks: str) -> tuple[str, float] | None:
    """A note's hairpin mark: ("<" | ">" | "<>", the target velocity), or None."""
    m = _MARK.search(marks)
    return None if m is None else (m.group(1), int(m.group(2)) / 100)


def arc_knots(bars: Sequence[tuple[float, float, float, float]]) -> tuple[np.ndarray, np.ndarray]:
    """A phrase arc's knots from (t_start, t_end, v_start, v_end) per bar, in time order; a
    step at a barline moves over the ARC_JUMP_S before it (a note starting on the barline
    starts at its bar's level; a note held across it moves)."""
    ts: list[float] = []
    vs: list[float] = []
    for a, b, v0, v1 in bars:
        if ts and abs(a - ts[-1]) < 1e-9:
            if v0 == vs[-1]:  # continuous: one knot
                ts.pop()
                vs.pop()
            else:
                ts[-1] -= min(ARC_JUMP_S, 0.5 * (ts[-1] - ts[-2]))
        ts += [a, b]
        vs += [v0, v1]
    return np.asarray(ts), np.asarray(vs)


def curve(
    t0_s: float,
    t1_s: float,
    midi: int,
    vel: float,
    arc: tuple[np.ndarray, np.ndarray] | None = None,
    marks: str = "",
    fp: bool = False,
    piano: float | None = None,
    points_s: float = 0.005,
) -> Shaped:
    """A note's dynamic: the arc through it (offset to start at ``vel``: an accent stays), its
    hairpin (``marks``) toward its target on top. ``fp``: ``vel`` is the forte, held FP_HOLD_S,
    then down to the piano (``piano``, else the arc) over FP_FALL_S. ``arc`` None: the note
    holds ``vel`` (unless marked)."""
    n = max(2, int(np.ceil((t1_s - t0_s) / points_s)) + 1)
    t = np.linspace(t0_s, t1_s, n)
    if arc is not None:
        base = np.interp(t, *arc)
        start = float(np.interp(t0_s, *arc))
    else:
        base = np.full(n, vel)
        start = vel
    u = (t - t0_s) / max(t1_s - t0_s, 1e-12)
    if fp:
        p = base - start + (start if piano is None else piano)  # the piano, through the arc
        fall = np.clip((t - t0_s - FP_HOLD_S) / FP_FALL_S, 0.0, 1.0)
        v = vel + (p - vel) * (0.5 - 0.5 * np.cos(np.pi * fall))
    else:
        v = base + (vel - start)
    hp = hairpin(marks)
    if hp is not None:  # toward the target from wherever the arc has the note
        kind, target = hp
        a, b = SWELL_SPAN if kind == "<>" else HAIRPIN_SPAN
        s = np.clip((u - a) / (b - a), 0.0, 1.0)
        w = np.sin(np.pi * s) if kind == "<>" else 0.5 - 0.5 * np.cos(np.pi * s)
        v = v + (target - v) * w
    v = np.clip(v, 0.0, 1.0)
    v[0] = vel  # the note starts where its controls were set
    if np.allclose(v, vel, rtol=0, atol=1e-12):
        v = np.full(n, vel)
    return Shaped(t0_s, t1_s, midi, vel, t, v)


# --- the controls' side ----------------------------------------------------------------------

# An embouchure control: its ``ReedControls`` field, the function (midi, vel) -> value, and how
# it follows: "ratio" (scaled) or "add" (offset).
Embouchure = Mapping[str, tuple[Callable[[int, float], float], str]]


# Notes whose lips hold during a dynamic (the breath alone follows it): their ff cells, found
# for notes attacked at ff, break the note when moved into while it sounds. Measured by
# scripts/woodwind_swell_study.py on the main oboe (2026-12-01; pp -> ff -> pp over 4 s): D4
# turns aperiodic above vel 0.97 with the lips following and holds to ff on the breath; C#4
# jumps an octave at vel 0.86 with them, at 1.0 without. Empty since the same day: both now play
# one embouchure at every dynamic (config/woodwind/oboe.json, docs/WOODWIND_PLAN.md "The low
# register's warble"), so nothing moves; the mechanism stays for a note that needs it.
OBOE_HOLD_LIPS: tuple[str, ...] = ()


def oboe_embouchure(geo, hold: Sequence[str] = OBOE_HOLD_LIPS) -> dict:
    """The designed oboe's embouchure per dynamic (``oboe_design.Oboe``), as ``apply`` takes
    it; the notes ``hold`` keep the lips they started with."""
    from .oboe import midi_of

    held = {midi_of(n) for n in hold}

    def per_note(f):
        return lambda m, v: f(m, 2 / 3) if m in held else f(m, v)

    return {
        "reed_hz": (per_note(geo.embouchure_at), "ratio"),
        "p_m_pa": (per_note(geo.lip_pressure_at), "add"),
        "damping_s": (per_note(geo.damping_at), "add"),
        "smooth_s": (per_note(geo.smoothing_at), "add"),
    }


def _tail(n: int) -> np.ndarray:
    """1 -> 0 over n samples, a raised cosine (the legato ramps' shape)."""
    s = np.arange(1, n + 1) / max(n, 1)
    return 0.5 + 0.5 * np.cos(np.pi * s)


def _follow(target: np.ndarray, s: Shaped, f, how: str, grid, v, fade: int) -> None:
    """Scales ("ratio") or offsets ("add") ``target`` over the note's samples ``grid[0]`` ..
    ``grid[-1]`` by f(midi, v) against f(midi, the note's velocity), then hands back over
    ``fade`` samples."""
    i0, i1 = int(grid[0]), int(grid[-1])
    own = f(s.midi, s.vel)
    vals = np.array([f(s.midi, float(x)) for x in v])
    d = vals / own if how == "ratio" else vals - own
    one = 1.0 if how == "ratio" else 0.0
    seg = np.interp(np.arange(i0, i1), grid, d)
    nt = min(fade, target.size - i1)
    tail = one + (d[-1] - one) * _tail(fade)[:nt]
    if how == "ratio":
        target[i0:i1] *= seg
        target[i1 : i1 + nt] *= tail
    else:
        target[i0:i1] += seg
        target[i1 : i1 + nt] += tail


def apply(
    ctl,
    notes: Sequence[Shaped],
    breath: Callable[[int, float], float],
    embouchure: Embouchure | None = None,
    fade_s: float = 0.03,
    emb_fade_s: float = 0.02,
):
    """The controls with each note's dynamic (``Shaped``): ``breath(midi, vel)`` the mouth
    pressure the player blows a note with, ``embouchure`` the controls set per dynamic (None:
    the breath only). ``fade_s`` / ``emb_fade_s``: how fast a note's change hands back after
    its end (the instrument's LEGATO_BREATH_S / EMBOUCHURE_S)."""
    if all(s.flat() for s in notes):
        return ctl
    n = ctl.mouth_pa.size
    emb = {
        k: (f, how)
        for k, (f, how) in (embouchure or {}).items()
        if getattr(ctl, k, None) is not None
    }
    mouth = np.ones(n)
    fields = {k: (np.ones(n) if how == "ratio" else np.zeros(n)) for k, (_, how) in emb.items()}
    nf, nef = int(round(fade_s * FS_SIM)), int(round(emb_fade_s * FS_SIM))
    for s in notes:
        if s.flat():
            continue
        i0 = min(max(int(round(s.t0_s * FS_SIM)), 0), n)
        i1 = min(max(int(round(s.t1_s * FS_SIM)), i0), n)
        if i1 <= i0:
            continue
        grid = np.unique(np.r_[np.arange(i0, i1, STEP), i1])
        v = np.interp(grid / FS_SIM, s.knots_t, s.knots_v)
        _follow(mouth, s, breath, "ratio", grid, v, nf)
        for k, (f, how) in emb.items():
            _follow(fields[k], s, f, how, grid, v, nef)
    changes = {"mouth_pa": ctl.mouth_pa * mouth}
    for k, (_, how) in emb.items():
        x = getattr(ctl, k)
        changes[k] = x * fields[k] if how == "ratio" else x + fields[k]
    return replace(ctl, **changes)
