"""The double reed taken apart (docs/OBOE_DEPTH_PLAN.md O1, O3; the clarinet's ladder).

Nothing here changes ``double_reed.py`` (whose bytes key the oboe design's caches): experiments set
its module constants inside ``engine_double`` and restore them; both engines (the Python reference
and ``reed_rust.simulate_double``) read them at call time.

- ``DoubleParams``: a double reed as the engine has it: Almeida, Vergez & Causse 2007's area
  stiffness k_s and beating pressure p_M (S0 = p_M / k_s), the staple's pressure recovery C_P at the
  constriction S_c, the closure's smoothing, the reed's resonance and damping;
- ``static_curve``: the engine's quasi-static law exactly, parametrized by the slit's area S (so a
  multivalued curve would show): Delta p_c = k_s (S0 - S), the flow area se = S^2 / (S + s S0),
  q = se sqrt(2 Delta p_c / rho), and the pressure difference across the whole reed
  Delta p_r = Delta p_c max(1 - C_P se^2 / S_c^2, floor) (their eqs. 15-17, as the engine solves
  them);
- ``drive``: ``double_reed.simulate``'s reed lines stepped with an imposed mouth and downstream
  pressure (the artificial mouth and diaphragm of Almeida et al.'s rig in the limit of a
  negligible diaphragm): the dynamic reed, checked to reduce to ``static_curve`` on a slow ramp;
- ``cone``: a plain conical frustum (no holes, no channel) with a given apex truncation;
- ``run`` / ``growth`` / ``staircase``: the double reed on any tube through the Rust loop (or the
  reference), read with ``depth.measures``' ``steady`` / ``onset`` / ``linear_threshold``.

gamma for the double reed is the mouth pressure over p_M (the lips' beating pressure), the
clarinet's convention.
"""

from __future__ import annotations

import math
from contextlib import contextmanager
from dataclasses import dataclass, replace

import numpy as np
from scipy import signal

from .. import air, reed_rust
from .. import double_reed as dr
from . import measures as ms

FS = air.FS_SIM


@dataclass(frozen=True)
class DoubleParams:
    p_m_pa: float = dr.P_M_REED_PA
    k_s: float = dr.K_S_PA_M2
    c_p: float = dr.C_P
    s_c_m2: float = dr.S_C_M2
    smooth: float = dr.SMOOTH_S
    f_hz: float = dr.REED_F_HZ
    damping_s: float = dr.REED_DAMPING_S
    floor: float = dr.RECOVERY_FLOOR
    volume_m3: float = 0.0  # the reed's lumped volume at the bore's first node
    # The measured closure (``double_reed.SIDE_SHARE`` / ``SIDE_STIFFNESS``; 0: off).
    side_share: float = 0.0
    side_stiffness: float = 0.0

    @property
    def s0_m2(self) -> float:
        return self.p_m_pa / self.k_s

    @property
    def q_r(self) -> float:
        return self.damping_s / (2 * math.pi * self.f_hz)


# Almeida, Vergez & Causse 2007, Fig. 13 / 15: the measured reed's two branches (no lips; C_P 0.8 at
# S_c 4 mm^2, eq. 17, Fig. 15), and the elementary model they also fitted (C_P 0).
ALMEIDA_RISING = DoubleParams(p_m_pa=35e3, k_s=1.04e10)
ALMEIDA_FALLING = DoubleParams(p_m_pa=27e3, k_s=8.86e9)


def lipped(p_m_pa: float, law: str = "shrink", **kw) -> DoubleParams:
    """A reed with lips on, beating at ``p_m_pa``, by a lip law (docs/OBOE_DEPTH_PLAN.md O1; no
    source measures a lipped double reed, Almeida et al. 2007 Sec. II.C: "artificial lips ... were
    not used"):
    - "shrink" (the model's since 2026-11-29): the lips close the slit at the reed's own stiffness,
      k_s = Almeida's 1.04e10, S0 = p_M / k_s;
    - "open2": the slit at rest 2 mm^2 ("around 2 mm^2" for an oboe reed, their Sec. III.B.1),
      k_s = p_M / S0;
    - "free": the slit at rest the measured reed's own 3.37 mm^2 (35 kPa / 1.04e10), k_s = p_M / S0
      (the lips set only the stiffness; the measured curve's shape, scaled);
    - "scaled_sc": "shrink" with the constriction scaled with the opening (S_c = 4 mm^2 x S0 / 3.37
      mm^2): the measured curve's shape at the lipped opening, an analysis device, not a
      geometry."""
    s0_free = ALMEIDA_RISING.s0_m2
    if law == "shrink":
        r = DoubleParams(p_m_pa=p_m_pa)
    elif law == "open2":
        r = DoubleParams(p_m_pa=p_m_pa, k_s=p_m_pa / 2e-6)
    elif law == "free":
        r = DoubleParams(p_m_pa=p_m_pa, k_s=p_m_pa / s0_free)
    elif law == "scaled_sc":
        s0 = p_m_pa / dr.K_S_PA_M2
        r = DoubleParams(p_m_pa=p_m_pa, s_c_m2=dr.S_C_M2 * s0 / s0_free)
    else:
        raise ValueError(law)
    return replace(r, **kw)


LIP_LAWS = ("shrink", "open2", "free", "scaled_sc")


# --- the reed alone, quasi-static -------------------------------------------------------------


def closure(big_s: np.ndarray, s0: float, r: DoubleParams, dpc=None) -> np.ndarray:
    """The engine's flow area: the tip's slit ``big_s`` smoothed, plus the sides' leak at the
    pressure difference ``dpc`` when the measured closure is on."""
    se = np.where(big_s > 0, big_s * big_s / np.maximum(big_s + r.smooth * s0, 1e-30), 0.0)
    if r.side_share > 0:
        se = se + np.maximum(r.side_share * s0 - np.asarray(dpc) / (r.side_stiffness * r.k_s), 0.0)
    return se


def static_curve(r: DoubleParams, n: int = 4000) -> dict[str, np.ndarray]:
    """The engine's quasi-static characteristic, parametrized by the slit's area S from S0 to 0
    (with the measured closure on, by the pressure difference at the constriction up to the sides'
    closing, the tip held shut by the contact meanwhile): 'dp' (Pa, mouth - reed output), 'q'
    (m^3/s), 'S' (the tip's slit), 'se', 'dpc'. Ordered by rising dp when the curve is single valued
    (``single_valued`` says)."""
    s0 = r.s0_m2
    if r.side_share > 0:
        s0_tip = (1 - r.side_share) * s0
        dpc_end = 1.02 * max(r.k_s * s0_tip, r.side_share * s0 * r.side_stiffness * r.k_s)
        dpc = np.linspace(0.0, dpc_end, n)
        big_s = s0_tip - dpc / r.k_s
        big_s = np.where(big_s < 0, big_s / (1 + dr.CONTACT_STIFFNESS), big_s)
    else:
        big_s = np.linspace(s0, 0.0, n)
        dpc = r.k_s * (s0 - big_s)
    se = closure(big_s, s0, r, dpc)
    rec = np.maximum(1.0 - r.c_p * se * se / (r.s_c_m2 * r.s_c_m2), r.floor)
    dp = dpc * rec
    q = se * np.sqrt(2.0 * dpc / air.RHO)
    return {
        "dp": dp,
        "q": q,
        "S": big_s,
        "se": se,
        "dpc": dpc,
        "single_valued": bool(np.all(np.diff(dp) > 0)),
    }


def flow_at(dp_pa: np.ndarray, r: DoubleParams) -> np.ndarray:
    """q at pressure differences ``dp_pa`` (interpolated on the parametric curve; 0 past closure,
    the backward branch's Bernoulli for dp < 0)."""
    c = static_curve(r)
    dp = np.asarray(dp_pa, dtype=float)
    q = np.interp(dp, c["dp"], c["q"], left=0.0, right=0.0)
    neg = dp < 0  # a backward jet: no recovery, S = S0 + |dp| / k_s
    if np.any(neg):
        s = r.s0_m2 * (1 - r.side_share) - dp[neg] / r.k_s
        se = closure(s, r.s0_m2, r, dp[neg])
        q[neg] = -se * np.sqrt(2 * np.abs(dp[neg]) / air.RHO)
    return q


def key_points(r: DoubleParams) -> dict:
    """The curve's maximum (dp, q, dp / p_M), the closing pressure (dp where S = 0) and the shape's
    figure the paper reads: the maximum's place as a fraction of p_M (elementary 1/3; measured
    1/4-1/5, their Sec. IV.A)."""
    c = static_curve(r)
    k = int(np.argmax(c["q"]))
    return {
        "dp_max_pa": float(c["dp"][k]), "q_max_m3_s": float(c["q"][k]),
        "max_over_pm": float(c["dp"][k] / r.p_m_pa), "s_at_max_m2": float(c["S"][k]),
        "recovery_at_max": float(1 - c["dp"][k] / c["dpc"][k]),
        "closing_pa": float(c["dp"][-1]), "single_valued": c["single_valued"],
    }  # fmt: skip


def conductance(dp_pa: float, r: DoubleParams, h: float = 5.0) -> float:
    """dq / d(Delta p_r) at a pressure difference (m^3 / (s Pa)): negative past the maximum (the
    reed's negative resistance)."""
    q = flow_at(np.array([dp_pa - h, dp_pa + h]), r)
    return float((q[1] - q[0]) / (2 * h))


# --- the engine's reed lines driven ------------------------------------------------------------


@contextmanager
def engine_double(r: DoubleParams):
    """``double_reed``'s module constants set to ``r`` for the block (both engines read them at
    call time); restored after."""
    names = (
        "K_S_PA_M2",
        "C_P",
        "S_C_M2",
        "SMOOTH_S",
        "REED_F_HZ",
        "REED_DAMPING_S",
        "RECOVERY_FLOOR",
        "SIDE_SHARE",
        "SIDE_STIFFNESS",
    )
    vals = (
        r.k_s, r.c_p, r.s_c_m2, r.smooth, r.f_hz, r.damping_s, r.floor,
        r.side_share, r.side_stiffness,
    )  # fmt: skip
    keep = [getattr(dr, k) for k in names]
    try:
        for k, v in zip(names, vals, strict=True):
            setattr(dr, k, v)
        yield
    finally:
        for k, v in zip(names, keep, strict=True):
            setattr(dr, k, v)


def drive(
    mouth_pa: np.ndarray, downstream_pa: np.ndarray, r: DoubleParams
) -> dict[str, np.ndarray]:
    """``double_reed.simulate``'s reed, line for line, with the pressure after the reed imposed
    (the flow solved with kp0 -> 0: the downstream node can't move). Returns 'S' (the slit's area),
    'se' (the flow area), 'q' (m^3/s), 'dpc'."""
    n = mouth_pa.size
    dt = 1.0 / FS
    w2 = (2 * math.pi * r.f_hz) ** 2
    s0 = r.s0_m2
    w2_c = dr.CONTACT_STIFFNESS * w2
    g_c = 2 * math.sqrt(w2_c)
    inv_sc2 = r.c_p / (r.s_c_m2 * r.s_c_m2)
    s = s_prev = s0 * (1 - r.side_share)
    s0_tip = s
    dpc = 0.0
    out = {k: np.zeros(n) for k in ("S", "se", "q", "dpc")}
    for i in range(n):
        force = -(w2 / r.k_s) * dpc - w2 * (s - s0_tip)
        g = r.damping_s
        if s < 0:
            force -= w2_c * s
            g += g_c
        hg = 0.5 * g * dt
        s_new = (2 * s - (1 - hg) * s_prev + dt * dt * force) / (1 + hg)
        s_prev, s = s, s_new
        d = mouth_pa[i] - downstream_pa[i]
        se = s * s / (s + r.smooth * s0) if s > 0 else 0.0
        if r.side_share > 0:
            se += max(r.side_share * s0 - dpc / (r.side_stiffness * r.k_s), 0.0)
        if se > 1e-13 and d != 0:
            inv_s2 = 1.0 / (se * se)
            gq = max(inv_s2 - inv_sc2, r.floor * inv_s2) if d > 0 else inv_s2
            qr = math.copysign(math.sqrt(2 * abs(d) / (air.RHO * gq)), d)
            dpc = 0.5 * air.RHO * qr * abs(qr) * inv_s2
        else:
            qr = 0.0
            dpc = d
        out["S"][i], out["se"][i], out["q"][i], out["dpc"][i] = s, max(se, 0.0), qr, dpc
    return out


# --- tubes -------------------------------------------------------------------------------------


def oboe_cone(geo=None) -> dict:
    """The main oboe's bore between the staple's end and the bell (x 75-545 mm) as one cone: its
    half-angle and its apex's distance above the reed's tip (the truncation), by least squares."""
    from .. import oboe_design as od

    geo = geo or od.main_oboe()
    b = geo.bore()
    x = np.asarray(b.profile_x_m)
    rr = np.asarray(b.profile_r_m)
    m = (x >= od.X_UPPER) & (x <= od.X_BELL)
    slope, icpt = np.polyfit(x[m], rr[m], 1)
    x_apex = -icpt / slope  # negative: above the reed's tip
    return {"tan_half_angle": float(slope), "half_angle_deg": math.degrees(math.atan(slope)),
            "apex_above_tip_m": float(-x_apex), "length_m": float(b.length_m),
            "rms_m": float(np.sqrt(np.mean((np.polyval([slope, icpt], x[m]) - rr[m]) ** 2))),
            }  # fmt: skip


def cone(length_m: float, tan_half_angle: float, apex_above_tip_m: float) -> air.Bore:
    """A plain conical frustum from the reed (x = 0) to an open, unflanged end: radius
    tan_half_angle (x + apex_above_tip_m); no holes, no channel."""
    x = (0.0, length_m)
    r = tuple(tan_half_angle * (xx + apex_above_tip_m) for xx in x)
    return air.Bore(length_m, x, r, (), (), ())


def apex_volume_m3(tan_half_angle: float, apex_above_tip_m: float) -> float:
    """The missing apex's volume (the cone cut off above the reed): pi tan^2 x0^3 / 3."""
    return math.pi * tan_half_angle**2 * apex_above_tip_m**3 / 3


def peaks(bore: air.Bore, volume_m3: float = 0.0, hole_area=None, f_hi: float = 3000.0):
    """The tube's input-impedance peaks (Hz, |Z| Pa s/m^3) on the engine's own grid, the reed's
    volume at the first node (``fable.reeds.tube_impedance``, holes' viscous loss as the engine)."""
    from ..fable import reeds as fr

    area = np.zeros(len(bore.hole_x_m)) if hole_area is None else np.asarray(hole_area)
    f = np.geomspace(60.0, f_hi, 8000)
    z = fr.tube_impedance(bore, area, 2j * math.pi * f, volume_m3, hole_viscous=dr.HOLE_VISCOUS)
    return fr.peaks(f, z), f, z


# --- the double reed on a tube -----------------------------------------------------------------


def run(bore: air.Bore, mouth_pa: np.ndarray, r: DoubleParams, hole_area=None, engine="rust"):
    n = mouth_pa.size
    nh = len(bore.hole_x_m)
    area = np.zeros((n, nh)) if hole_area is None else np.broadcast_to(hole_area, (n, nh))
    ctl = dr.ReedControls(np.asarray(mouth_pa, float), np.zeros(n), np.ascontiguousarray(area))
    reed = dr.Reed(p_m_pa=r.p_m_pa, volume_m3=r.volume_m3, f_hz=r.f_hz, damping_s=r.damping_s)
    with engine_double(r):
        if engine == "python":
            return dr.simulate(bore, ctl, reed)
        return reed_rust.simulate_double(bore, ctl, reed)


def lsa(bore: air.Bore, r: DoubleParams, gammas, hole_area=None, f_lo=None, f_hi=3000.0) -> list:
    """The linear stability analysis (``fable.reeds.modes``: the engine's tube at complex frequency
    with the reed's linearized admittance at its static point) per gamma: each mode's frequency
    and growth (dB/s)."""
    from ..fable import reeds as fr

    area = np.zeros(len(bore.hole_x_m)) if hole_area is None else np.asarray(hole_area)

    def z_of_s(s):
        return fr.tube_impedance(bore, area, s, r.volume_m3, hole_viscous=dr.HOLE_VISCOUS)

    pk, _f, _z = peaks(bore, r.volume_m3, area, f_hi)
    lo = f_lo or 0.6 * pk[0][0]
    rows = []
    with engine_double(r):
        for g in gammas:
            pt = fr.DoubleReedPoint(g * r.p_m_pa, r.p_m_pa, r.f_hz, r.damping_s, r.smooth, r.c_p)
            md = fr.modes(z_of_s, pt, lo, f_hi, n_grid=1500)
            rows.append(
                {
                    "gamma": float(g),
                    "modes": [(round(m.f_hz, 2), round(m.growth_db_s, 1)) for m in md],
                }
            )
    return rows


def lsa_threshold(rows: list, mode: int = 0) -> float:
    pts = [
        {"gamma": r["gamma"], "growth_db_s": r["modes"][mode][1]}
        for r in rows
        if len(r["modes"]) > mode
    ]
    return ms.linear_threshold(pts)


def first_unstable(rows: list) -> list:
    """Per gamma, the fastest-growing mode (Hz, dB/s) if any grows."""
    out = []
    for r in rows:
        grow = [m for m in r["modes"] if m[1] > 0]
        out.append((r["gamma"], max(grow, key=lambda m: m[1]) if grow else None))
    return out


def growth(
    bore, gamma, r: DoubleParams, f1, seconds=1.0, ramp_s=0.15, hole_area=None, engine="rust"
) -> dict:
    """``measures.growth`` for the double reed (the same held pressure, kick and fit)."""
    n = int(seconds * FS)
    nr = int(ramp_s * FS)
    mouth = np.full(n, gamma * r.p_m_pa)
    mouth[:nr] = ms._cos_ramp(nr, 0.0, gamma * r.p_m_pa)
    k0, nk = nr + int(0.02 * FS), int(0.002 * FS)
    mouth[k0 : k0 + nk] *= 1 + 0.02 * (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(nk) / nk))
    out = run(bore, mouth, r, hole_area, engine)
    mp = out["mouthpiece"]
    sos = signal.butter(4, [0.7 * f1 / (FS / 2), 1.4 * f1 / (FS / 2)], "bandpass", output="sos")
    env = np.abs(signal.hilbert(signal.sosfiltfilt(sos, mp))) / r.p_m_pa
    t = np.arange(n) / FS
    t0 = ramp_s + 0.02 + 0.05
    t_end = seconds - 0.12
    big = np.flatnonzero((env > 1e-2) & (t > t0))
    t1 = min(t[big[0]] if big.size else t_end, t_end) - 0.04
    inside = (t > t0) & (t < t1)
    floor = 1e-12
    if np.any(inside):
        mn = float(np.min(env[inside]))
        if env[np.flatnonzero(inside)[0]] > 1e3 * mn:
            floor = max(floor, 30 * mn)
        k_floor = np.flatnonzero(inside & (env <= floor))
        if k_floor.size:
            t1 = min(t1, t[k_floor[0]])
    w = (t > t0) & (t < t1) & (env > floor)
    rate = (
        float("nan")
        if np.sum(w) < FS * 0.03
        else float(np.polyfit(t[w], 20 * np.log10(env[w]), 1)[0])
    )
    return {"gamma": float(gamma), "growth_db_s": rate}


def staircase(bore, r: DoubleParams, gammas, f1, hold_s=0.6, step_s=0.01, hole_area=None,
              engine="rust", read_s=0.25) -> dict:  # fmt: skip
    """``measures.staircase`` for the double reed: gamma up through ``gammas`` and back down in
    one run, each step held and read by ``measures.steady``."""
    seq = list(gammas) + list(gammas[::-1])
    nh, ns = int(hold_s * FS), int(step_s * FS)
    parts = [ms._cos_ramp(ns, 0.0, seq[0] * r.p_m_pa), np.full(nh, seq[0] * r.p_m_pa)]
    for g_prev, g in zip(seq, seq[1:], strict=False):
        parts += [ms._cos_ramp(ns, g_prev * r.p_m_pa, g * r.p_m_pa), np.full(nh, g * r.p_m_pa)]
    mouth = np.concatenate(parts)
    out = run(bore, mouth, r, hole_area, engine)
    nr = int(read_s * FS)
    rows = []
    for k, g in enumerate(seq):
        end = (k + 1) * (ns + nh)
        sl = slice(end - nr, end)
        rows.append(
            ms.steady(out["mouthpiece"][sl], out["reed"][sl], float(g), r.p_m_pa, f1, r.f_hz)
        )
    m = len(gammas)
    return {"up": rows[:m], "down": rows[m:][::-1], "out": out, "mouth": mouth}
