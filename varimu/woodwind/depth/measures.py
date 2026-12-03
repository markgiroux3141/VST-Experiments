"""D0, the measures every rung of the ladder is read by (docs/CLARINET_DEPTH_PLAN.md).

- ``growth``: a held blowing pressure, the oscillation's growth (or decay) rate in dB/s while it
  is small; its zero crossing in gamma is the linear threshold, free of the dynamic delay a ramp
  has (the oscillation is slow to grow near its threshold: Bergeot, Almeida, Vergez & Gazengel,
  Nonlinear Dynamics 2013, on clarinet models under a linearly rising pressure);
- ``staircase``: gamma stepped up then down, each step held until it settles, every step read
  by ``steady``: the bifurcation diagram, onset and offset, the hysteresis between them, the
  regime that wins at each step, the reed's beating, the noise between harmonics;
- ``onset``: the onset's kind from a staircase: a direct (supercritical) onset grows from zero
  and leaves along the same small amplitudes; an inverse one jumps to a finite amplitude and
  holds below its threshold on the way down (a fold), the hysteresis.

Amplitudes are of the mouthpiece pressure in units of p_M (the theory's p). The tube is any
``air.Bore`` (``cylinder`` a plain one); the reed a ``reed.ReedParams``; runs on the Rust loop by
default (``engine``), which equals ``air.simulate`` on these tubes (``tests/test_reed_rust.py``).
"""

from __future__ import annotations

import math
from contextlib import contextmanager
from dataclasses import dataclass

import numpy as np
from scipy import signal

from .. import air, audit, reed_rust
from .reed import ReedParams, engine_reed

FS = air.FS_SIM


def cylinder(length_m: float = 0.57, radius_m: float = 7.3e-3) -> air.Bore:
    """A plain cylinder from the reed's tip to an open, unflanged end (the engine's radiation
    load): no holes, no mouthpiece. 0.57 m: a first resonance near 146 Hz, a clarinet's
    lowest tube; 7.3 mm: a clarinet's bore."""
    return air.Bore(length_m, (0.0, length_m), (radius_m, radius_m), (), (), ())


@contextmanager
def raman_walls(alpha_np_per_m: float):
    """The walls' loss frequency-independent (Raman's model: alpha Np/m at the bore's radius,
    the scheme still scaling it as 1 / radius) for the block: ``air.loss_terms`` patched, read
    at call time by both engines; restored after."""
    keep = air.loss_terms

    def raman():
        return alpha_np_per_m * 1.0, np.zeros(len(air.LOSS_CORNERS_HZ))

    air.loss_terms = raman
    try:
        yield
    finally:
        air.loss_terms = keep


def z_c(bore: air.Bore) -> float:
    return air.RHO * air.C / (math.pi * float(bore.radius(np.array([0.0]))[0]) ** 2)


def tube_peaks(bore: air.Bore, hole_area: np.ndarray | None = None, f_hi: float = 4000.0):
    """The tube's input-impedance peaks (Hz, |Z| / Z_c) on the engine's own grid
    (``fable.reeds.tube_impedance``, holes' viscous loss as ``air.HOLE_VISCOUS``)."""
    from ..fable import reeds as fr

    area = np.zeros(len(bore.hole_x_m)) if hole_area is None else hole_area
    f = np.geomspace(40.0, f_hi, 6000)
    z = fr.tube_impedance(bore, area, 2j * math.pi * f, hole_viscous=air.HOLE_VISCOUS)
    pk = fr.peaks(f, z)
    zc = z_c(bore)
    return [(fp, abs(zp) / zc) for fp, zp in pk]


def run(bore: air.Bore, mouth_pa: np.ndarray, r: ReedParams, hole_area=None, engine="rust"):
    n = mouth_pa.size
    area = (
        np.zeros((n, len(bore.hole_x_m)))
        if hole_area is None
        else np.broadcast_to(hole_area, (n, len(bore.hole_x_m)))
    )
    ctl = air.Controls(np.asarray(mouth_pa, dtype=float), np.zeros(n), np.ascontiguousarray(area))
    with engine_reed(r):
        if engine == "python":
            return air.simulate(bore, ctl)
        return reed_rust.simulate_single(bore, ctl)


def _cos_ramp(n: int, lo: float, hi: float) -> np.ndarray:
    s = np.arange(n) / max(n - 1, 1)
    return lo + (hi - lo) * (0.5 - 0.5 * np.cos(np.pi * s))


# --- the steady state -----------------------------------------------------------------------


@dataclass
class Steady:
    gamma: float
    a1: float  # the fundamental's amplitude, x p_M
    half_p2p: float  # (95th - 5th percentile) / 2, x p_M: a square wave's amplitude
    f0_hz: float  # the regime's fundamental (nan: silent)
    ratio: float  # f0 / the tube's first resonance
    regime: str  # silent, first, twelfth, fifth (x 5), reed, other
    shut_share: float  # the share of the time the reed is shut (beating)
    aperiodic_db: float  # energy off f0's harmonics re on them (mouthpiece pressure)
    settled: bool  # a1 within 5 % between the read's two halves


def _a1(x: np.ndarray, f: float) -> float:
    t = np.arange(x.size) / FS
    return float(2 * abs(np.mean((x - x.mean()) * np.exp(-2j * math.pi * f * t))))


def regime_of(ratio: float, f0: float, f_reed: float) -> str:
    if not np.isfinite(ratio):
        return "silent"
    if f_reed and abs(f0 / f_reed - 1) < 0.35 and ratio > 6:
        return "reed"
    for name, k in (("first", 1), ("twelfth", 3), ("fifth", 5)):
        if abs(ratio / k - 1) < 0.08:
            return name
    return "other"


def steady(
    mp: np.ndarray, h: np.ndarray, gamma: float, p_m: float, f1: float, f_reed: float
) -> Steady:
    """The regime of a held stretch of mouthpiece pressure ``mp`` (Pa) and reed opening ``h``."""
    x = mp - mp.mean()
    if np.sqrt(np.mean(x * x)) < 1e-4 * p_m:
        return Steady(
            gamma, 0.0, 0.0, float("nan"), float("nan"), "silent", 0.0, float("nan"), True
        )
    n = 1 << int(math.log2(x.size))
    seg = x[-n:] * np.hanning(n)
    spec = np.abs(np.fft.rfft(seg))
    freqs = np.fft.rfftfreq(n, 1 / FS)
    ok = freqs > 30
    m = spec[ok].max()
    pk = signal.find_peaks(np.where(ok, spec, 0), height=m * 10 ** (-25 / 20))[0]
    f0 = float(freqs[pk[0]]) if pk.size else float("nan")
    if pk.size:  # refine on the peak's parabola
        k = pk[0]
        a, b, c = np.log(spec[k - 1 : k + 2] + 1e-300)
        f0 += 0.5 * (a - c) / (a - 2 * b + c) * (freqs[1] - freqs[0])
    half = x.size // 2
    a1 = _a1(x, f0)
    a1a, a1b = _a1(x[:half], f0), _a1(x[half:], f0)
    ratio = f0 / f1
    return Steady(
        gamma,
        a1 / p_m,
        float(np.percentile(x, 95) - np.percentile(x, 5)) / 2 / p_m,
        f0,
        ratio,
        regime_of(ratio, f0, f_reed),
        float(np.mean(h <= 0)),
        audit.aperiodic_db(x, FS, f0),
        abs(a1a - a1b) <= 0.05 * max(a1a, a1b, 1e-30),
    )


# --- growth at a held pressure --------------------------------------------------------------


def growth(
    bore: air.Bore,
    gamma: float,
    r: ReedParams,
    f1: float,
    seconds: float = 1.0,
    ramp_s: float = 0.15,
    hole_area=None,
    engine: str = "rust",
) -> dict:
    """The mouth pressure brought to gamma p_M over ``ramp_s`` (a raised cosine, too gentle to
    excite the tube: a 20 ms one kicked it to 2.5e-3 p_M, too big to fit a growth above the
    threshold), held, and kicked 20 ms later (+2 % for 2 ms: ~1e-5-1e-4 p_M at f1); the first
    register's envelope (band 0.7-1.4 f1) fitted in dB/s
    over the stretch where it is small (1e-12 .. 1e-2 p_M) and past the reed's own transient."""
    n = int(seconds * FS)
    nr = int(ramp_s * FS)
    mouth = np.full(n, gamma * r.p_m_pa)
    mouth[:nr] = _cos_ramp(nr, 0.0, gamma * r.p_m_pa)
    k0, nk = nr + int(0.02 * FS), int(0.002 * FS)  # the kick: +2 % for 2 ms (a raised cosine)
    mouth[k0 : k0 + nk] *= 1 + 0.02 * (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(nk) / nk))
    out = run(bore, mouth, r, hole_area, engine)
    mp = out["mouthpiece"]
    sos = signal.butter(4, [0.7 * f1 / (FS / 2), 1.4 * f1 / (FS / 2)], "bandpass", output="sos")
    env = np.abs(signal.hilbert(signal.sosfiltfilt(sos, mp))) / r.p_m_pa
    t = np.arange(n) / FS
    t0 = ramp_s + 0.02 + 0.05
    t_end = seconds - 0.12  # sosfiltfilt's edge transient (seen at -120 dB re p_M)
    big = np.flatnonzero((env > 1e-2) & (t > t0))
    t1 = min(t[big[0]] if big.size else t_end, t_end) - 0.04
    inside = (t > t0) & (t < t1)
    floor = 1e-12
    if np.any(inside):  # a decay: only what lies 30 dB over its floor (the numerics' or the edge's)
        mn = float(np.min(env[inside]))
        if env[np.flatnonzero(inside)[0]] > 1e3 * mn:  # it decayed to a floor: cut above it
            floor = max(floor, 30 * mn)
        k_floor = np.flatnonzero(inside & (env <= floor))
        if k_floor.size:
            t1 = min(t1, t[k_floor[0]])
    w = (t > t0) & (t < t1) & (env > floor)
    if np.sum(w) < FS * 0.03:
        rate = float("nan")
    else:
        rate = float(np.polyfit(t[w], 20 * np.log10(env[w]), 1)[0])
    return {"gamma": gamma, "growth_db_s": rate, "window_s": (float(t0), float(t1))}


def linear_threshold(rows: list[dict]) -> float:
    """gamma where the measured growth crosses zero (linear between the bracketing points)."""
    pts = [(r["gamma"], r["growth_db_s"]) for r in rows if np.isfinite(r["growth_db_s"])]
    pts.sort()
    for (g0, s0), (g1, s1) in zip(pts, pts[1:], strict=False):
        if s0 < 0 <= s1:
            return g0 + (g1 - g0) * (-s0) / (s1 - s0)
    return float("nan")


# --- the staircase --------------------------------------------------------------------------


def staircase(
    bore: air.Bore,
    r: ReedParams,
    gammas: np.ndarray,
    f1: float,
    hold_s: float = 0.6,
    step_s: float = 0.01,
    hole_area=None,
    engine: str = "rust",
    read_s: float = 0.25,
) -> dict:
    """gamma up through ``gammas`` and back down, in one run (each step reached by a ``step_s``
    raised cosine, held ``hold_s``, its last ``read_s`` read by ``steady``). Returns 'up' and
    'down' lists of ``Steady`` (down in ascending gamma), and the run's outputs."""
    seq = list(gammas) + list(gammas[::-1])
    nh, ns = int(hold_s * FS), int(step_s * FS)
    parts = [_cos_ramp(ns, 0.0, seq[0] * r.p_m_pa), np.full(nh, seq[0] * r.p_m_pa)]
    for g_prev, g in zip(seq, seq[1:], strict=False):
        parts += [_cos_ramp(ns, g_prev * r.p_m_pa, g * r.p_m_pa), np.full(nh, g * r.p_m_pa)]
    mouth = np.concatenate(parts)
    out = run(bore, mouth, r, hole_area, engine)
    nr = int(read_s * FS)
    rows = []
    for k, g in enumerate(seq):
        end = (k + 1) * (ns + nh)
        sl = slice(end - nr, end)
        rows.append(steady(out["mouthpiece"][sl], out["reed"][sl], float(g), r.p_m_pa, f1, r.f_hz))
    m = len(gammas)
    return {"up": rows[:m], "down": rows[m:][::-1], "out": out, "mouth": mouth}


def onset(st: dict, linear_threshold_gamma: float | None = None, sound: float = 0.01) -> dict:
    """Onset and offset from a staircase: the first step up with a1 > ``sound`` x p_M and the
    lowest step down that still sounds *and has settled*; the hysteresis between them.

    The up branch starts late on its own: the oscillation grows from roundoff, slowly near the
    threshold (the dynamic delay), so up-minus-down is not by itself a fold. The kind is read
    against the linear threshold (``growth``'s zero crossing) when given: inverse if a settled
    oscillation holds more than a step below it (a fold, the hysteresis real), else direct.
    Likewise at the top (extinction) when the staircase reaches it."""
    up, down = st["up"], st["down"]
    g = [s.gamma for s in up]
    step = float(np.median(np.diff(g))) if len(g) > 1 else float("nan")
    on = next((s for s in up if s.a1 > sound), None)
    snd_down = [s for s in down if s.a1 > sound and s.settled]
    off = snd_down[0] if snd_down else None
    res = {
        "step": step,
        "gamma_on": on.gamma if on else None,
        "a1_on": on.a1 if on else None,
        "regime_on": on.regime if on else None,
        "gamma_off": off.gamma if off else None,
        "a1_off": off.a1 if off else None,
        "regime_off": off.regime if off else None,
        "hysteresis": (on.gamma - off.gamma) if on and off else None,
    }
    if off and linear_threshold_gamma is not None and np.isfinite(linear_threshold_gamma):
        res["below_linear_threshold"] = linear_threshold_gamma - off.gamma
        res["kind"] = "inverse" if res["below_linear_threshold"] > step else "direct"
    top_up = [s for s in up if s.a1 > sound]
    top_down = [s for s in down if s.a1 > sound]
    if top_up and top_down and top_up[-1].gamma < g[-1]:
        res["gamma_extinct_up"] = top_up[-1].gamma
        res["gamma_extinct_down"] = top_down[-1].gamma
    return res
