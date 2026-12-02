"""A stiff, lossy string on a finite-difference grid (docs/VIOLIN_PLAN.md, "The engine").

Bilbao, *Numerical Sound Synthesis* (Wiley 2009), ch. 7: the explicit scheme for

    rho A u_tt = T u_xx - E I u_xxxx - 2 rho A sigma0 u_t + 2 rho A sigma1 u_txx + J F

    (1 + sigma0 k) u+ = 2 u - (1 - sigma0 k) u- + k^2 (c^2 Dxx u - kappa^2 Dxxxx u)
                        + 2 sigma1 k (Dxx u - Dxx u-) + k^2 / (rho A) J F

with c^2 = T / (rho A), kappa^2 = E I / (rho A), and the frequency-dependent loss sigma0 +
sigma1 k^2 fitted to two decay times. The grid spacing is the stability bound's (7.27), so
the scheme is as close to dispersion-free as it can be.

Ends: node 0 is the bridge, whose displacement w is set from outside (the bridge's motion;
simply supported about it: the ghost u_-1 = 2 w - u_1), node N the nut (simply supported,
fixed). The state vector of a string is its interior nodes 1..N-1; operators act on z = [w,
u_1, ..., u_{N-1}].

Point forces (the bow, a finger) act through a spreading vector J (a raised cosine over a
width, normalized so h sum J = 1); the interpolated value of a grid function is J . u h.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy import sparse


def grid_spacing(c: float, kappa: float, sigma1: float, k: float) -> float:
    """The stability bound on h (Bilbao 2009, eq. 7.27, with the sigma1 term)."""
    a = c * c * k * k + 4.0 * sigma1 * k
    return math.sqrt(0.5 * (a + math.sqrt(a * a + 16.0 * kappa * kappa * k * k)))


# The decay's 60 dB in nepers for the scheme's amplitude decay rate sigma0 + sigma1 xi (the
# PDE's -2 sigma0 u_t + 2 sigma1 u_txx: u ~ exp(-(sigma0 + sigma1 xi) t)): a displacement falls
# 60 dB (x 1000) in 3 ln 10 / rate. Bilbao 2009's eq. 7.29 writes 6 ln 10, which put every
# string's T60 at half its source's until 2026-11-30 (docs/VIOLIN_PLAN.md "The strings' losses";
# checked on the scheme's own eigenvalues, ``test_a_string_decays_at_its_stated_t60``).
# 6 ln 10 reproduces the earlier sessions' strings.
DECAY_NEPERS = 3 * math.log(10)


def losses(f1_hz: float, t1_s: float, f2_hz: float, t2_s: float, c: float, kappa: float):
    """sigma0, sigma1 giving T60 t1 at f1 and t2 at f2 (after Bilbao 2009, eq. 7.29, with
    ``DECAY_NEPERS``)."""

    def xi(f: float) -> float:
        w = 2 * math.pi * f
        if kappa == 0.0:  # no stiffness (a torsional wave): the wavenumber squared
            return (w / c) ** 2
        return (-(c * c) + math.sqrt(c**4 + 4 * kappa * kappa * w * w)) / (2 * kappa * kappa)

    x1, x2 = xi(f1_hz), xi(f2_hz)
    ln = DECAY_NEPERS
    sigma0 = ln / (x2 - x1) * (x2 / t1_s - x1 / t2_s)
    sigma1 = ln / (x2 - x1) * (-1 / t1_s + 1 / t2_s)
    return sigma0, sigma1


@dataclass
class Grid:
    """One string's grid and update operators (z = [w, u_1..u_{N-1}] -> u_1..u_{N-1})."""

    n: int  # intervals
    h: float
    length_m: float
    rho_a: float  # kg/m
    a1: sparse.csr_matrix  # u+ = a1 z + a0 z- + b J F
    a0: sparse.csr_matrix
    b: float  # k^2 / (rho A (1 + sigma0 k))
    tension_n: float

    def x(self) -> np.ndarray:
        """Interior nodes' positions from the bridge (m)."""
        return np.arange(1, self.n) * self.h

    def spread(self, x_m: float, width_m: float) -> np.ndarray:
        """A raised cosine of ``width_m`` centred at ``x_m`` on the interior nodes, h sum = 1
        (at least ~2 nodes wide, so a moving contact glides between nodes)."""
        x = self.x()
        half = max(0.5 * width_m, 1.01 * self.h)
        d = np.abs(x - x_m) / half
        j = np.where(d < 1, 0.5 + 0.5 * np.cos(np.pi * np.minimum(d, 1)), 0.0)
        s = j.sum() * self.h
        return j / s if s > 0 else j


def build(
    length_m: float,
    tension_n: float,
    rho_a: float,
    ei: float,
    t60: tuple[float, float, float, float],
    fs: float,
    h_scale: float = 1.0,
) -> Grid:
    """The grid for a string; ``t60`` = (f1, T60 at f1, f2, T60 at f2); ``h_scale`` >= 1
    coarsens it (a looser, cheaper grid)."""
    k = 1.0 / fs
    c = math.sqrt(tension_n / rho_a)
    kappa = math.sqrt(ei / rho_a)
    s0, s1 = losses(*t60, c, kappa)
    h_min = grid_spacing(c, kappa, s1, k)
    n = int(math.floor(length_m / (h_min * h_scale)))
    h = length_m / n
    m = n - 1  # interior nodes
    # D2 on z (m x n): row l (node l+1) reads z[l] (node l), z[l+1] (node l+1), z[l+2]
    rows, cols, vals = [], [], []
    for r in range(m):
        for dc, v in ((0, 1.0), (1, -2.0), (2, 1.0)):
            col = r + dc
            if col < n:  # column n would be the nut (u_N = 0)
                rows.append(r)
                cols.append(col)
                vals.append(v / (h * h))
    d2 = sparse.csr_matrix((vals, (rows, cols)), shape=(m, n))
    # Dxx u is 0 at both ends (simply supported), so D4 = D2int @ D2
    d2int = sparse.diags(
        [np.ones(m - 1), -2 * np.ones(m), np.ones(m - 1)], [-1, 0, 1], shape=(m, m)
    ) / (h * h)
    d4 = d2int @ d2
    e = sparse.hstack([sparse.csr_matrix((m, 1)), sparse.identity(m)]).tocsr()
    den = 1 + s0 * k
    a1 = (2 * e + k * k * (c * c * d2 - kappa * kappa * d4) + 2 * s1 * k * d2) / den
    a0 = (-(1 - s0 * k) * e - 2 * s1 * k * d2) / den
    return Grid(n, h, length_m, rho_a, a1.tocsr(), a0.tocsr(), k * k / (rho_a * den), tension_n)
