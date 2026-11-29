"""A brass network's input impedance (docs/WOODWIND_PLAN.md, "The trumpet"): the same
discretized horn ``brass.simulate`` runs, solved in the frequency domain. For checks and
for the valves' study; nothing in the time-domain model depends on it."""

from __future__ import annotations

import math

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import spsolve

from . import brass
from .air import LOSS_CORNERS_HZ, LOSS_REF_RADIUS_M, RHO, C, loss_terms


def input_impedance(
    horn: brass.Horn,
    valves: np.ndarray,
    freqs_hz: np.ndarray,
    net: brass.Network | None = None,
) -> np.ndarray:
    """The input impedance at the cup (Pa s / m^3) with the pistons held at ``valves``
    (0..1 each): the nodes' volumes, the cells' masses and wall losses (the fitted law as a
    frequency-dependent resistance), the ports' masses (Borda-Carnot's loss is nonlinear and
    left out) and the bell's load, as ``brass.simulate`` has them."""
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
    rows = np.concatenate([li, ri, li, ri])
    cols = np.concatenate([li, ri, ri, li])
    diag = np.arange(nn)
    rhs = np.zeros(nn, dtype=complex)
    rhs[0] = 1.0
    out = np.zeros(freqs_hz.size, dtype=complex)
    fk2 = np.asarray(LOSS_CORNERS_HZ) ** 2
    for n, f in enumerate(freqs_hz):
        w = 2 * math.pi * f
        alpha = alpha0 + float(np.sum(alpha_k * f * f / (f * f + fk2)))
        y = 1 / (1j * w * mc + 2 * alpha * sc * C * mc)
        d = 1j * w * net.volume / (RHO * C * C)
        d = d.astype(complex)
        d[net.end_node] += 1 / r_bell + 1 / (1j * w * l_bell)
        a = sparse.coo_matrix(
            (np.concatenate([y, y, -y, -y, d]), (np.concatenate([rows, diag]),
             np.concatenate([cols, diag]))),
            shape=(nn, nn),
        ).tocsc()  # fmt: skip
        out[n] = spsolve(a, rhs)[0]
    return out


def resonances_hz(freqs_hz: np.ndarray, z: np.ndarray) -> np.ndarray:
    """The impedance's peaks (local maxima of |Z|, refined by a parabola in log |Z|)."""
    m = np.abs(z)
    k = np.flatnonzero((m[1:-1] > m[:-2]) & (m[1:-1] > m[2:])) + 1
    lm = np.log(m)
    d = lm[k - 1] - 2 * lm[k] + lm[k + 1]
    off = 0.5 * (lm[k - 1] - lm[k + 1]) / np.where(d != 0, d, 1.0)
    return np.interp(k + off, np.arange(freqs_hz.size), freqs_hz)
