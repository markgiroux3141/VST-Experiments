"""Frequency-domain tools for the brass lips (docs/fable/TRUMPET_LIP_FABLE.md).

Everything here works on the horn exactly as ``brass.simulate`` / ``lips.simulate`` discretize
it (``impedance.py``'s matrices), so analysis and time-domain runs see one instrument:

- ``horn_response``: the input impedance at the cup and the cup -> 1 m transfer (the monopole
  of the bell's outflow with the on-axis shelf), per frequency;
- ``forced``: the periodic steady state for a *prescribed* lip opening area S(t) (harmonic
  balance on the quasi-static Bernoulli flow): what cup and radiated spectrum a given lip
  motion makes, with no lip dynamics. The inverse question "which lip motion makes a trumpet's
  tone" is asked here;
- ``threshold``: linear stability of a lip (one or two modes, a channel-pressure term) on the
  horn: the lowest mouth pressure at which the equilibrium loses stability and the frequency
  of the growing oscillation.

Nothing in the time-domain model depends on this module.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import splu

from . import brass
from .air import LOSS_CORNERS_HZ, LOSS_REF_RADIUS_M, RHO, C, loss_terms


def horn_response(
    horn: brass.Horn,
    valves: np.ndarray,
    freqs_hz: np.ndarray,
    net: brass.Network | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """(Z, T) per frequency: the input impedance at the cup (Pa s / m^3) and the pressure at
    1 m on the bell's axis per pascal in the cup (``lips.simulate``'s 'radiated' over its
    'mouthpiece'), with the pistons held at ``valves``."""
    net = net or brass.build(horn)
    nn = net.n_nodes
    scale = LOSS_REF_RADIUS_M / net.radius
    alpha0, alpha_k = loss_terms()
    r_end = net.end_r_m
    s_end = math.pi * r_end**2
    l_bell = RHO * (0.61 * r_end + net.extra_m) / s_end
    r_bell = RHO * C / s_end
    mass = net.mass.copy()
    conn = np.ones(net.left.size, dtype=bool)
    for cell, k, kind in net.ports:
        s, lp = brass.port_areas(np.array([valves[k]]), horn.valves[k].port_r_m)
        a = min(float((s if kind == "straight" else lp)[0]), float(net.area[cell]))
        if a <= 1e-12:
            conn[cell] = False
        else:
            inv = 1 / a - 1 / net.area[cell]
            mass[cell] += RHO * (brass.VALVE_ORIFICE_M + 0.85 * math.sqrt(a / math.pi)) * inv
    li, ri, mc, sc = net.left[conn], net.right[conn], mass[conn], scale[conn]
    rows = np.concatenate([li, ri, li, ri, np.arange(nn)])
    cols = np.concatenate([li, ri, ri, li, np.arange(nn)])
    rhs = np.zeros(nn, dtype=complex)
    rhs[0] = 1.0
    z = np.zeros(freqs_hz.size, dtype=complex)
    t = np.zeros(freqs_hz.size, dtype=complex)
    fk2 = np.asarray(LOSS_CORNERS_HZ) ** 2
    wc = C / r_end
    for n, f in enumerate(freqs_hz):
        w = 2 * math.pi * f
        alpha = alpha0 + float(np.sum(alpha_k * f * f / (f * f + fk2)))
        y = 1 / (1j * w * mc + 2 * alpha * sc * C * mc)
        d = (1j * w * net.volume / (RHO * C * C)).astype(complex)
        y_bell = 1 / r_bell + 1 / (1j * w * l_bell)
        d[net.end_node] += y_bell
        a = sparse.coo_matrix(
            (np.concatenate([y, y, -y, -y, d]), (rows, cols)), shape=(nn, nn)
        ).tocsc()
        p = splu(a).solve(rhs)
        z[n] = p[0]
        u_bell = p[net.end_node] * y_bell
        shelf = (2j * w / wc + 1) / (1j * w / wc + 1) if brass.BELL_AXIS_GAIN else 1.0
        t[n] = RHO / (4 * math.pi) * 1j * w * u_bell * shelf / p[0]
    return z, t


@dataclass
class Periodic:
    """One period of a forced steady state, n samples."""

    f0_hz: float
    area_m2: np.ndarray
    cup_pa: np.ndarray
    flow_m3s: np.ndarray
    cup_h: np.ndarray  # complex amplitudes of harmonics 1.. (Pa)
    rad_h: np.ndarray  # at 1 m (Pa)
    converged: bool

    def db(self, x: np.ndarray, n: int = 8) -> np.ndarray:
        a = 20 * np.log10(np.maximum(np.abs(x[:n]), 1e-30))
        return a - a[0]

    @property
    def rad_spl_db(self) -> float:
        rms = math.sqrt(float(np.sum(np.abs(self.rad_h) ** 2) / 2))
        return 20 * math.log10(max(rms, 1e-30) / 2e-5)


def forced(
    z_h: np.ndarray,
    t_h: np.ndarray,
    f0_hz: float,
    area_m2: np.ndarray,
    mouth_pa: float,
    swept_m3s: np.ndarray | None = None,
    iters: int = 200,
) -> Periodic:
    """The periodic cup pressure for a prescribed opening area over one period (``area_m2``,
    n samples), the flow U = S sqrt(2 |p_m - p| / rho) sgn(p_m - p) (+ ``swept_m3s``, a flow the
    lips' motion sweeps), the horn as its impedance at the harmonics (``z_h``, ``t_h``: Z and
    the cup -> 1 m transfer at f0, 2 f0, ...; the mean flow sees no impedance). Newton on the
    samples, damped."""
    n = area_m2.size
    nh = min(z_h.size, n // 2 - 1)
    zfull = np.zeros(n, dtype=complex)
    zfull[1 : nh + 1] = z_h[:nh]
    zfull[-nh:] = np.conj(z_h[:nh][::-1])
    # p = L u, L circulant: L[i, j] = k[(i - j) mod n], k = ifft(zfull).
    k = np.fft.ifft(zfull).real
    idx = (np.arange(n)[:, None] - np.arange(n)[None, :]) % n
    lmat = k[idx]
    g = area_m2 * math.sqrt(2 / RHO)
    eps = 1.0  # Pa: the square root's regularization at p = p_m
    sw = np.zeros(n) if swept_m3s is None else swept_m3s

    def flow(p):
        d = mouth_pa - p
        r = np.sqrt(np.abs(d) + eps)
        u = g * d / r
        du = -g * (1 / r - 0.5 * np.abs(d) / r**3)  # dU/dp
        return u + sw, du

    p = np.zeros(n)
    ok = False
    for _ in range(iters):
        u, du = flow(p)
        res = p - lmat @ u
        err = float(np.max(np.abs(res)))
        if err < 1e-6 * max(mouth_pa, 1.0):
            ok = True
            break
        jac = np.eye(n) - lmat * du[None, :]
        step = np.linalg.solve(jac, -res)
        lam = 1.0
        while lam > 1e-3:
            p2 = p + lam * step
            u2, _ = flow(p2)
            if float(np.max(np.abs(p2 - lmat @ u2))) < err:
                break
            lam *= 0.5
        p = p + lam * step
    u, _ = flow(p)
    ph = np.fft.fft(p)[1 : nh + 1] * 2 / n
    return Periodic(f0_hz, area_m2, p, u, ph, ph * t_h[:nh], ok)


def clipped_cosine(n: int, peak_m: float, open_share: float) -> np.ndarray:
    """A lip opening h(t) >= 0 over one period: a sinusoid about a mean, clipped at closure,
    open for ``open_share`` of the cycle (1: it just touches), peaking at ``peak_m``."""
    th = 2 * math.pi * np.arange(n) / n
    if open_share >= 1.0:
        c = -1.0
    else:
        c = math.cos(math.pi * open_share)  # h > 0 while cos(th) > c
    h = (np.cos(th) - c) / (1 - c)
    return peak_m * np.maximum(h, 0.0)


# --- linear stability ---------------------------------------------------------------------


def lip_linear(lip, f_lip_hz: float, mouth_pa: float, freqs_hz: np.ndarray):
    """A ``lips.Lip`` linearized about its open equilibrium at ``mouth_pa`` (the cup at ~0 Pa):
    (h_eq, dh/dp, dU_swept/dp) with p the cup's pressure. One mode: h = H + p_m / (mu w^2),
    dh/dp = -G / mu. Two-dimensional: the swing x_eq = x_rest + p_m / (mu w_x^2), the opening
    h_eq = H + 2 p_m x_eq / (L mu w^2), dh/dp = (2 G_y / (L mu)) ((d - x_eq) - p_m G_x / mu),
    the swing's swept flow j w (width x sweep) (-G_x / mu)."""
    w = 2 * math.pi * freqs_hz
    wl = 2 * math.pi * f_lip_hz
    mu = lip.mu_hz / f_lip_hz if lip.mu_hz > 0 else lip.mu
    h_rest = min(lip.k_m_hz / max(f_lip_hz, 1.0), lip.h_max_m) + lip.h_offset_m
    g_y = 1 / (wl * wl - w * w + 1j * w * wl / lip.q)
    if lip.swing_len_m <= 0:
        h_eq = h_rest + mouth_pa / (mu * wl * wl)
        return h_eq, -g_y / mu, 1j * w * lip.width_m * lip.swept_m * (-g_y / mu)
    wx = wl * lip.swing_ratio
    qx = lip.q_swing if lip.q_swing > 0 else lip.q
    g_x = 1 / (wx * wx - w * w + 1j * w * wx / qx)
    x_eq = lip.x_rest_m + mouth_pa / (mu * wx * wx)
    h_eq = h_rest + 2 * mouth_pa * x_eq / (lip.swing_len_m * mu * wl * wl)
    dh = 2 * g_y / (lip.swing_len_m * mu) * ((lip.thick_m - x_eq) - mouth_pa * g_x / mu)
    sw = 1j * w * lip.width_m * lip.swing_sweep_m * (-g_x / mu)
    return h_eq, dh, sw


def loop_gain(lip, f_lip_hz, mouth_pa, z, freqs_hz) -> np.ndarray:
    """The small-signal loop gain p -> lips -> flow -> p around the open equilibrium: the flow
    u = w v dh - (w h_eq / (rho v)) p + swept, v = sqrt(2 p_m / rho) (the area law w h), into
    the horn's impedance. The equilibrium is unstable where the gain passes 1 (zero phase,
    magnitude >= 1). nan where the lips are shut at rest."""
    h_eq, dh, sw = lip_linear(lip, f_lip_hz, mouth_pa, freqs_hz)
    if h_eq <= 0:
        return np.full(freqs_hz.size, np.nan, dtype=complex)
    v = math.sqrt(2 * mouth_pa / RHO)
    c_p = lip.width_m * h_eq / (RHO * v)
    return z / (1 + z * c_p) * (lip.width_m * v * dh + sw)


def unstable_hz(lip, f_lip_hz, mouth_pa, z, freqs_hz) -> float:
    """The frequency of the strongest growing oscillation at this pressure, nan when stable."""
    g = loop_gain(lip, f_lip_hz, mouth_pa, z, freqs_hz)
    if np.isnan(g[0]):
        return float("nan")
    ph = np.angle(g)
    k = np.flatnonzero((ph[:-1] > 0) & (ph[1:] <= 0) & (ph[:-1] - ph[1:] < 2.0))
    best, best_mag = float("nan"), 1.0
    for i in k:
        fr = ph[i] / (ph[i] - ph[i + 1])
        mag = abs(g[i]) + fr * (abs(g[i + 1]) - abs(g[i]))
        if mag >= best_mag:
            best, best_mag = freqs_hz[i] + fr * (freqs_hz[i + 1] - freqs_hz[i]), mag
    return best


def threshold(lip, f_lip_hz, z, freqs_hz, lo_pa=100.0, hi_pa=40_000.0, steps=90):
    """(threshold mouth pressure, the frequency born there): the lowest pressure on a log grid
    at which the open equilibrium is unstable, refined by bisection. (nan, nan) when nothing
    grows below ``hi_pa``."""
    prev = lo_pa
    for pm in np.geomspace(lo_pa, hi_pa, steps):
        if not math.isnan(unstable_hz(lip, f_lip_hz, pm, z, freqs_hz)):
            lo, hi = prev, float(pm)
            for _ in range(20):
                mid = math.sqrt(lo * hi)
                if math.isnan(unstable_hz(lip, f_lip_hz, mid, z, freqs_hz)):
                    lo = mid
                else:
                    hi = mid
            return hi, unstable_hz(lip, f_lip_hz, hi, z, freqs_hz)
        prev = float(pm)
    return float("nan"), float("nan")
