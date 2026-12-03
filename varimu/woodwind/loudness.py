"""How loud the reeds play by dynamic (docs/WOODWIND_PLAN.md "Loudness", 2026-12-01).

Real players span ~13-14 dB from pp to ff on these instruments, most of it between pp and mf:
the Iowa MIS recordings' medians are mf - pp 10.9 dB, ff - mf 2.1 dB (clarinet), 10.8 / 2.5 dB
(oboe) (``scripts/woodwind_loudness_study.py iowa``). The models' breath laws played only the
top of their level curves, where a beating reed's level hardly grows: 2.5 dB (oboe), 5 dB
(clarinet) from pp to ff.

**The clarinet.** Its level falls smoothly with the breath down to the oscillation's threshold
(gamma ~0.36-0.40 of p_M; a direct onset, as theory has it for a clarinet: Taillard, Kergomard &
Laloe; web: https://arxiv.org/abs/1307.6325), and players use that range: piano ~1.1-1.35x
threshold, forte ~1.5-2x (Pamies-Vila, Hofmann & Chatziioannou 2018, Frontiers in Psychology
9:617; their 2019 ISMA paper's thresholds). So below mf the breath is the player's per note:
the gamma whose steady level is a velocity's target re the note's mf, read from each note's
measured level curve (``config/woodwind/clarinet_loudness.json``, steady tongued notes on the
model, ``woodwind_loudness_study.py table``), never below the lowest gamma at which that note
was heard to speak tongued. From mf up the law is ``air.perform``'s, unchanged (the tone fit's
mf and ff, docs/WOODWIND_PLAN.md "Tone"). The clarinet's velocities keep their meaning: mf
~0.25, ff ~0.85 (the tone fit), pp 0, levels linear in dB between pp and mf.
"""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path

import numpy as np

from . import air

CONFIG = Path(__file__).resolve().parents[2] / "config" / "woodwind"

# The Iowa MIS medians (woodwind_loudness_study.py iowa, reports/woodwind/loudness/iowa.json).
CLARINET_PP_DB = -10.9  # pp re mf
CLARINET_MF_VEL = 0.25  # the clarinet's mf in its velocities (the tone fit's, 0.50 p_M)
# The table for the clarinet's reed (``clarinet.use_reed`` sets it: one per reed).
CLARINET_TABLE = "clarinet_loudness.json"


def linear_gamma(vel: float) -> float:
    """``air.perform``'s law: p_mouth / p_M for a velocity (0.47 .. 0.60)."""
    lo, hi = air.BREATH_GAMMA
    return lo + (hi - lo) * min(max(vel, 0.0), 1.0)


def clarinet_table() -> dict[int, tuple[np.ndarray, np.ndarray]]:
    """Per concert MIDI: the gammas at which the note speaks tongued (ascending, from its
    lowest) and its steady level there (dB, made non-decreasing). From ``CLARINET_TABLE``; the
    default table when the reed's own isn't measured yet."""
    path = CONFIG / CLARINET_TABLE
    return _clarinet_table(path if path.exists() else CONFIG / "clarinet_loudness.json")


@cache
def _clarinet_table(path: Path) -> dict[int, tuple[np.ndarray, np.ndarray]]:
    d = json.loads(path.read_text(encoding="utf-8"))
    out = {}
    for m, row in d["notes"].items():
        g = np.asarray(row["gamma"], float)
        lv = np.maximum.accumulate(np.asarray(row["level_db"], float))
        out[int(m)] = (g, lv)
    return out


def clarinet_gamma(midi: int, vel: float) -> float:
    """p_mouth / p_M for a note at a velocity: ``linear_gamma`` from mf up; below, the gamma
    whose level is CLARINET_PP_DB x (mf - vel) / mf re the note's level at mf."""
    return _below_mf(midi, vel, linear_gamma(CLARINET_MF_VEL), linear_gamma)


def _below_mf(midi: int, vel: float, g_mf: float, law) -> float:
    """``law(vel)`` from mf up (and for a note without a level curve); below mf the gamma whose
    level is CLARINET_PP_DB x (mf - vel) / mf re the note's level at ``g_mf``."""
    if vel >= CLARINET_MF_VEL:
        return law(vel)
    table = clarinet_table().get(midi)
    if table is None:
        return law(vel)
    g, lv = table
    if g_mf <= g[0]:  # the note speaks only from mf up (a throat note)
        return law(vel)
    target = float(np.interp(g_mf, g, lv)) + CLARINET_PP_DB * (1 - max(vel, 0.0) / CLARINET_MF_VEL)
    if target <= lv[0]:
        return float(g[0])
    # The lowest gamma reaching the target (levels are non-decreasing in the table).
    k = int(np.searchsorted(lv, target))
    if lv[k] == lv[k - 1]:
        return float(g[k])
    w = (target - lv[k - 1]) / (lv[k] - lv[k - 1])
    return float(g[k - 1] + w * (g[k] - g[k - 1]))


# The players' pressures (2026-12-03; docs/CLARINET_DEPTH_PLAN.md, after step 3): with the reed
# rolling onto the lay (clarinet.REED_ROLL) the blowing pressures real clarinettists use span the
# Iowa clarinet's dynamics in tone (piano near Iowa mf, forte near Iowa ff), where the law above
# (0.47-0.60 p_M: 1.9-2.4 kPa) plays 40-45 % under them and its forte soft (the user, by ear).
# Velocity -> mouth pressure (kPa), linear between the anchors, the clarinet's velocities kept (pp
# 0, p 0.12, mf 0.25, f 0.6, ff 0.85):
PLAYERS_KPA = (
    # pp: provisional, between the softest attacks Li, Almeida, Smith & Wolfe measured (~2.1 kPa,
    # JASA 139, 825, 2016) and the clarion pp of Fuks & Sundberg (2.3-2.9 kPa)
    (0.0, 2.2),
    # p: Pamies-Vila, Hofmann & Chatziioannou 2018 (Front. Psychol. 9:617), Table 1, the mean mouth
    # pressure at piano, slow and fast (2.7, sd 0.3)
    (0.12, 2.7),
    # mf: provisional, the geometric mean of their p and f (no mf was measured)
    (0.25, 3.3),
    # f: their forte, 3.8 (slow) to 4.1-4.2 (fast), the mean
    (0.6, 4.0),
    # ff and the top: provisional, extrapolated (their study has no ff; to source: Fuks & Sundberg,
    # "Blowing pressures in bassoon, clarinet, oboe and saxophone", Acta Acustica 85, 267, 1999)
    (0.85, 4.6),
    (1.0, 5.0),
)


def players_gamma(vel: float) -> float:
    """p_mouth / p_M for a velocity on ``PLAYERS_KPA`` (``air.REED_CLOSING_PA`` read now)."""
    v, kpa = zip(*PLAYERS_KPA, strict=True)
    return float(np.interp(min(max(vel, 0.0), 1.0), v, kpa)) * 1e3 / air.REED_CLOSING_PA


def clarinet_players_gamma(midi: int, vel: float) -> float:
    """The clarinet's law since 2026-12-03: ``PLAYERS_KPA`` from mf up; below mf each note's level
    curve, as ``clarinet_gamma`` (Iowa's pp CLARINET_PP_DB under the note's mf, levels linear in
    dB between), its mf at the players' 3.3 kPa. The pp / p anchors stand in for a note without a
    curve; where the curve puts pp and p is a check (2.1-2.9 kPa and 2.7 kPa measured)."""
    return _below_mf(midi, vel, players_gamma(CLARINET_MF_VEL), players_gamma)


def clarinet_breath_pa(midi: int, vel: float) -> float:
    return clarinet_gamma(midi, vel) * air.REED_CLOSING_PA


def breath_track(kw, events, seconds: float, gamma) -> np.ndarray:
    """``air.perform``'s breath (no noise) with ``gamma(midi, vel)`` (x p_M) in place of its
    law: the same ramps at the same times (its event logic line for line)."""
    n = int(round(seconds * air.FS_SIM))
    playable = [e for e in events if kw.fingering(e.midi) is not None]
    breath = air._Track(n, 0.0)
    held: list[int] = []
    sounding = False
    vel_of: dict[int, float] = {}
    pm = air.REED_CLOSING_PA
    for e in sorted(playable, key=lambda e: (e.t_s, e.on)):
        if e.on:
            vel_of[e.midi] = e.vel
            held = [h for h in held if h != e.midi] + [e.midi]
            if sounding:
                breath.ramp(e.t_s, air.LEGATO_BREATH_S, gamma(e.midi, e.vel) * pm)
            else:
                breath.ramp(e.t_s, air.BREATH_ON_S, gamma(e.midi, e.vel) * pm)
                sounding = True
        else:
            was = held[-1] if held else None
            held = [h for h in held if h != e.midi]
            if e.midi != was:
                continue
            if held:
                breath.ramp(e.t_s, air.LEGATO_BREATH_S, gamma(held[-1], vel_of[held[-1]]) * pm)
            else:
                breath.ramp(e.t_s + air.BREATH_HOLD_S, air.BREATH_OFF_S, 0.0)
                sounding = False
    return breath.a


def reshape_breath(ctl: air.Controls, kw, events, seconds: float, gamma) -> air.Controls:
    """``ctl`` (from ``air.perform`` on these events) with its breath following ``gamma``
    instead of the linear law: the mouth pressure x new / old per sample (the breath noise
    kept relative); bit for bit ``ctl`` where the two laws agree."""
    from dataclasses import replace

    old = breath_track(kw, events, seconds, lambda _m, v: linear_gamma(v))
    new = breath_track(kw, events, seconds, gamma)
    if np.array_equal(old, new):
        return ctl
    ratio = np.divide(new, old, out=np.ones_like(new), where=old > 0)
    return replace(ctl, mouth_pa=ctl.mouth_pa * ratio)
