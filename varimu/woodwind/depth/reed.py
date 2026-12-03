"""The single reed alone (docs/CLARINET_DEPTH_PLAN.md D1, D2).

``static_flow``: the reed's steady flow against the pressure difference, the model's
quasi-static characteristic (``air.simulate``'s Bernoulli slit closing linearly with pressure,
the lay's stiff contact, optional channel friction), the curve Dalmont, Gilbert & Ollivier 2003
measured on real reeds.

``drive``: the engine's own reed (``air.simulate``'s lines, unchanged) stepped with prescribed
mouth and mouthpiece pressures, as on a flow rig whose downstream pressure is imposed. Given the
coupled engine's own pressures it reproduces the coupled engine's reed opening to rounding
(``tests/test_clarinet_depth.py``): the reed's part is cut out exactly. ``frequency_response``
reads the reed's opening against a driving pressure difference (its resonance, damping and
whether the response depends on amplitude).

Reeds are given as ``ReedParams``; ``engine_reed`` sets ``air``'s module constants to one for an
engine run and restores them (``air.py``'s bytes are never touched).
"""

from __future__ import annotations

import math
from contextlib import contextmanager
from dataclasses import dataclass, replace

import numpy as np

from .. import air


@dataclass(frozen=True)
class ReedParams:
    f_hz: float = 1600.0  # the clarinet's since 2026-12-03 (clarinet.REED)
    damping_s: float = 9550.0
    p_m_pa: float = air.REED_CLOSING_PA
    opening_m: float = air.REED_OPENING_M
    width_m: float = air.REED_WIDTH_M
    lay_stiffness: float = air.LAY_STIFFNESS
    channel_m: float = air.REED_CHANNEL_M
    curl_start: float = air.CURL_START
    swept_m2: float = air.REED_SWEPT_M2
    roll: bool = air.REED_ROLL  # the reed rolling onto the lay (air.REED_ROLL, step 3)
    roll_start: float = air.ROLL_START
    roll_gain: float = air.ROLL_GAIN

    @property
    def q_r(self) -> float:
        return self.damping_s / (2 * math.pi * self.f_hz)

    def with_q(self, q_r: float) -> ReedParams:
        return replace(self, damping_s=q_r * 2 * math.pi * self.f_hz)


# The reeds the ladder compares (each value's source in docs/CLARINET_DEPTH_PLAN.md "D1-D3").
REEDS = {
    # the main clarinet's (clarinet.REED, 2026-12-03): 1600 Hz, q_r 0.95
    "main": ReedParams(),
    # before 2026-12-03: 2500 Hz, 6000 1/s (q_r 0.38, chosen by ear)
    "old": ReedParams(2500.0, 6000.0),
    # a bare reed: q_r 0.05 (Gazengel et al. via Karkar, Vergez & Cochelin 2012, Sec. 4.2)
    "bare": ReedParams(1600.0, 0.05 * 2 * math.pi * 1600.0),
    # nearly massless: the elementary model's quasi-static reed (5 kHz keeps the lay's contact
    # stable on the 96 kHz grid), q_r 1
    "massless": ReedParams(5000.0, 2 * math.pi * 5000.0),
    # the main reed's dynamics at a measured reed's p_M / H0 (Dalmont & Frappe 2007's set as
    # read in Dalmont, Guillemain & Taillard, Table 1: 6.03 kPa at 0.41 mm)
    "measured_pm": ReedParams(p_m_pa=6030.0, opening_m=0.41e-3),
    # Dalmont, Gilbert & Ollivier 2003's middle embouchure (depth.embouchure.DALMONT_MID: H0 0.6 mm,
    # k 100 mbar/mm so p_M 6.0 kPa, w 0.95 x 14 mm), the main reed's dynamics
    "dalmont_mid": ReedParams(p_m_pa=6000.0, opening_m=0.6e-3, width_m=13.3e-3),
}
# step 3: each with the reed rolling onto the lay (air.REED_ROLL, Dalmont et al. 2003's Fig. 8)
REEDS["main_roll"] = replace(REEDS["main"], roll=True)
REEDS["dalmont_mid_roll"] = replace(REEDS["dalmont_mid"], roll=True)


@contextmanager
def engine_reed(r: ReedParams):
    """``air``'s reed constants set to ``r`` for the block (both engines read them at call time)."""
    names = (
        "REED_F_HZ", "REED_DAMPING_S", "REED_CLOSING_PA", "REED_OPENING_M", "REED_WIDTH_M",
        "LAY_STIFFNESS", "REED_CHANNEL_M", "CURL_START", "REED_SWEPT_M2", "REED_ROLL",
        "ROLL_START", "ROLL_GAIN",
    )  # fmt: skip
    vals = (
        r.f_hz, r.damping_s, r.p_m_pa, r.opening_m, r.width_m, r.lay_stiffness, r.channel_m,
        r.curl_start, r.swept_m2, r.roll, r.roll_start, r.roll_gain,
    )  # fmt: skip
    keep = [getattr(air, k) for k in names]
    try:
        for k, v in zip(names, vals, strict=True):
            setattr(air, k, v)
        yield
    finally:
        for k, v in zip(names, keep, strict=True):
            setattr(air, k, v)


def static_flow(dp_pa: np.ndarray, r: ReedParams = REEDS["main"]) -> np.ndarray:
    """The steady flow (m^3/s) at a pressure difference (mouth - mouthpiece): the reed at rest
    under it (h = H0 (1 - dp / p_M), shut past p_M: the lay's contact is 20 x the reed's
    stiffness, so the slit stays shut), Bernoulli through w h, plus the channel's Poiseuille
    friction when ``channel_m`` > 0 (the engine's quadratic, solved as it does)."""
    dp = np.asarray(dp_pa, dtype=float)
    h = opening(dp, r)
    gg = r.width_m * math.sqrt(2.0 / air.RHO) * np.maximum(h, 0.0)
    if r.channel_m <= 0:
        u = gg * np.sqrt(np.abs(dp)) * np.sign(dp)
    else:
        c = 12 * air.AIR_VISCOSITY * r.channel_m / r.width_m / np.maximum(h, 1e-12) ** 3
        with np.errstate(divide="ignore", invalid="ignore"):
            u = np.sign(dp) * 2 * np.abs(dp) / (c + np.sqrt(c * c + 4 * np.abs(dp) / gg**2))
        u = np.nan_to_num(u)
    return np.where(h > 1e-9, u, 0.0)


def opening(dp_pa: np.ndarray, r: ReedParams) -> np.ndarray:
    """The reed's opening at rest under a pressure difference: H0 (1 - dp / p_M), with the roll
    (``r.roll``) below s H0 the root of dp / p_M = 1 - e + G (s - e)^2 (e = h / H0), the lay's
    contact past the closing (negative, as the engine's) unchanged."""
    dp = np.asarray(dp_pa, dtype=float)
    e = 1.0 - dp / r.p_m_pa
    if r.roll:
        s, g = r.roll_start, r.roll_gain
        q = dp / r.p_m_pa
        # G e^2 - (2 G s + 1) e + (G s^2 + 1 - q) = 0, the smaller root (e < s)
        b = 2 * g * s + 1
        disc = np.maximum(b * b - 4 * g * (g * s * s + 1 - q), 0.0)
        e_roll = (b - np.sqrt(disc)) / (2 * g)
        e = np.where(e < s, e_roll, e)
    return r.opening_m * e


def drive(
    mouth_pa: np.ndarray,
    mouthpiece_pa: np.ndarray,
    r: ReedParams = REEDS["main"],
    tongue: np.ndarray | None = None,
) -> dict[str, np.ndarray]:
    """The engine's reed stepped with prescribed pressures, line for line ``air.simulate``'s:
    at step i the force uses mouth[i] and the mouthpiece pressure *before* step i's update
    (pass the engine's ``mouthpiece`` output shifted by one sample to reproduce a coupled run).
    Returns 'h' (the slit's opening, m, as the engine's 'reed'), 'x' (the displacement) and
    'flow' (m^3/s through the slit at the imposed downstream pressure: Bernoulli on w h)."""
    n = mouth_pa.size
    dt = 1.0 / air.FS_SIM
    w2 = (2 * math.pi * r.f_hz) ** 2
    mu = r.p_m_pa / r.opening_m / w2
    w2_lay = r.lay_stiffness * w2
    g_lay = 2 * math.sqrt(w2_lay)
    h_curl = r.curl_start * r.opening_m
    h_roll = r.roll_start * r.opening_m
    roll = w2 * r.opening_m * r.roll_gain
    tg_arr = np.zeros(n) if tongue is None else tongue
    gflow = r.width_m * math.sqrt(2 / air.RHO)
    visc = 12 * air.AIR_VISCOSITY * r.channel_m / r.width_m
    x = x_prev = 0.0
    out_h = np.zeros(n)
    out_x = np.zeros(n)
    flow = np.zeros(n)
    for i in range(n):
        pm = mouth_pa[i]
        p0 = mouthpiece_pa[i]
        tg = tg_arr[i]
        force = -(pm - p0) / mu - w2 * x
        g = r.damping_s
        shut = x + r.opening_m
        if shut < 0:
            force -= w2_lay * shut
            g += g_lay
        if h_curl > 0 and shut < h_curl:
            d = (h_curl - shut) / h_curl
            force += w2_lay * h_curl * d * d * d / 3
            g += g_lay * d
        if r.roll and shut < h_roll:
            d = (h_roll - shut) / r.opening_m
            force += roll * d * d
        if tg > 0:
            force -= tg * w2_lay * shut
            g += tg * g_lay
        hg = 0.5 * g * dt
        x_new = (2 * x - (1 - hg) * x_prev + dt * dt * force) / (1 + hg)
        x_prev, x = x, x_new
        h = x + r.opening_m
        out_h[i] = max(h, 0.0)
        out_x[i] = x
        d = pm - p0
        if h > 1e-9 and d != 0:  # the engine's quadratic with the downstream pressure imposed
            gg = gflow * h
            c = visc / (h * h * h)
            flow[i] = math.copysign(2 * abs(d) / (c + math.sqrt(c * c + 4 * abs(d) / (gg * gg))), d)
    return {"h": out_h, "x": out_x, "flow": flow}


def analytic_response(f_hz: np.ndarray, r: ReedParams) -> np.ndarray:
    """The reed's opening per pressure difference (m / Pa), the continuous 2nd-order
    oscillator: -1 / (mu (w_r^2 - w^2 + j g w)) (more difference shuts the reed)."""
    w = 2 * math.pi * np.asarray(f_hz, dtype=float)
    w2 = (2 * math.pi * r.f_hz) ** 2
    mu = r.p_m_pa / r.opening_m / w2
    return -1.0 / (mu * (w2 - w * w + 1j * r.damping_s * w))


def frequency_response(
    f_hz: np.ndarray,
    amplitude_pa: float,
    r: ReedParams,
    mean_dp_pa: float = 0.0,
    cycles: int = 40,
) -> np.ndarray:
    """The engine's reed driven by a sine of pressure difference around ``mean_dp_pa``: the
    complex ratio of the opening's fundamental to the drive's (m / Pa), from the last half of
    ``cycles`` cycles. Linear while the slit stays open; past the lay the opening clips."""
    out = []
    fs = air.FS_SIM
    for f in np.atleast_1d(f_hz):
        n_per = fs / f
        # long enough that the free ringing (time constant 2 / g) is 60 dB down before the read
        settle_cyc = math.ceil(f * 14.0 / max(r.damping_s, 1.0))
        ncyc = max(cycles, 2 * settle_cyc)
        n = int(round(ncyc * n_per))
        t = np.arange(n) / fs
        ramp = np.minimum(t / (8 / f), 1.0)
        dp = mean_dp_pa + amplitude_pa * ramp * np.sin(2 * math.pi * f * t)
        res = drive(dp, np.zeros(n), r)
        k = slice(n - int(round((ncyc // 2) * n_per)), n)
        tk = t[k]
        e = np.exp(-2j * math.pi * f * tk)
        num = 2 * np.mean((res["x"][k] - res["x"][k].mean()) * e)
        den = 2 * np.mean((dp[k] - dp[k].mean()) * e)
        out.append(num / den)
    return np.asarray(out)
