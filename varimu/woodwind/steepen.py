"""Nonlinear steepening of the horn's travelling waves (docs/TRUMPET_PLAN.md, TP3).

The established split for brass (Msallam, Dequidt, Caussé & Tassart, Acustica 86, 2000;
Hirschberg, Gilbert, Msallam & Wijnands, JASA 99, 1996): the linear staggered grid
(``lips.py``'s loop) carries the sound at c, and per step a correction adds each travelling
wave's self-steepening, the extra speed beta v of its own particle velocity (beta = (gamma + 1)
/ 2, the advection plus the adiabatic rise of the sound speed). The cross terms of
counter-propagating waves don't accumulate over the bore (Hamilton & Blackstock, "Nonlinear
Acoustics", ch. 4) and are left out.

Per step, in the bore's nonlinear region (chains of cells, ``Layout``):

1. at the region's nodes the characteristic variables w+- = (p +- Z_c U) / 2 from the state
   the corrections go to: p at step n and U the mean of the node's cells' new flows (n + 1/2),
   Z_c = rho c / S. (U averaged over the half steps either side, at p's time, split a click
   riding a loud wave into a part that moved with the wave and a part that didn't: against the
   exact simple-wave solution its 8-16 kHz fell 5 dB and its 16-24 kHz 15 dB in 0.8 m, in
   either direction; with the new flows the bands are within 0.3 / 2.4 dB);
2. each advanced by a conservative Burgers step for its own steepening: in the wave's direction
   dw/dt + d/dx (a w^2 / 2) = 0 with a = beta / (rho c) (for a simple wave w = p = rho c v, so the
   extra speed a w = beta v). The flux split by Lax-Friedrichs, each half reconstructed at the
   faces by Suresh & Huynh's MP5 (J. Comput. Phys. 136, 1997: fifth order on smooth waves,
   smooth extrema kept, monotone at shocks), stepped by SSP-RK3 (Gottlieb & Shu, Math. Comp.
   67, 1998) in substeps of Courant number <= ``CFL_MAX``; the breath's slow mean (a one-pole
   per node at ``MEAN_HZ``) is removed from the w the flux sees (the lips' jet isn't a
   travelling wave). The split flux's fifth-order dissipation scales with the largest wave's
   speed (~20 m/s in a played trumpet: 0.1 / 1 / 5 dB per metre-long pass at 8 / 12 / 16 kHz).
   Tried and not kept (docs/TRUMPET_PLAN.md, TP3): a sixth-order central flux where smooth
   (grew without bound beside shocks); an entropy-conservative sixth-order flux (LeFloch,
   Mercier & Rohde 2002) with MP5 only at shock-forming faces (as stable once the U above was
   fixed, but within 0.4 kHz of this on Fletcher & Tarnopolsky's Fig. 9 measure and 0.3-0.5 dB
   at 8-16 kHz on the trumpet); a sixth-difference filter of the grid's top modes (no effect);
3. p and the cells' q rebuilt from the corrections: dp = dw+ + dw-, dU = (dw+ - dw-) / Z_c at
   the nodes, each cell's dq the mean of its two nodes' dU.

The chains' end nodes (where a chain meets a valve's port, the throat or the flare) aren't
updated: the steepening starts at a chain's entry and leaves at its exit (no flux piles up). The
scale ``nl`` multiplies a (0: off, 1: physical).

``Steepener`` is the Python reference; circuitsim's ``brass.rs`` runs the same layout
(``Layout.as_json``) step for step.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .brass import FS_SIM, RHO, C

GAMMA = 1.4
BETA = (GAMMA + 1.0) / 2.0  # web: Hamilton & Blackstock, Nonlinear Acoustics (1998), eq. 4.1-4.3
# Per substep: the Burgers step's Courant number a |w| dt / dx at most this (MP5's
# monotonicity bound with alpha 4 is 1 / (1 + alpha) = 0.2, Suresh & Huynh 1997 sec. 2.4).
CFL_MAX = 0.2
# A guard, not physics: at most this many substeps per step (a wave of ~1.8 MPa at CFL_MAX); past
# it the step runs at a larger Courant number (a failing run then ends instead of stalling).
MAX_SUBSTEPS = 64
# A guard, not physics: the flux sees w clipped to +-W_MAX_PA (Mach ~0.2, the weakly nonlinear
# model's range); past it the bore is linear. Played notes stay under it; the lips at 18-25 kPa
# of breath on the low notes drive the cup to 140-240 kPa (below vacuum: TRUMPET_LIP_FABLE.md's
# too-deep dips), where the self-steepening's speed passes c and the run failed.
W_MAX_PA = 30_000.0
MP_ALPHA = 4.0  # MP5's alpha (Suresh & Huynh's recommended 4)
MP_EPS = 1e-10  # MP5's tolerance on its first test (flux units, Pa m/s)
MEAN_HZ = 10.0  # the breath's mean, removed from the w the flux sees (lips.py's NL_MEAN_HZ)
# Chains shorter than this many cells aren't steepened (a stray cell of the cup's taper whose
# radius falls in the region's range).
MIN_CELLS = 4


@dataclass
class Layout:
    """The nonlinear region as a flat list of chain nodes (chain after chain, each in its cells'
    left-to-right order)."""

    node: np.ndarray  # (K,) the network node of each entry
    lo: np.ndarray  # (K,) its chain's first and last entries
    hi: np.ndarray
    interior: np.ndarray  # (K,) bool: updated (not a chain end)
    inv_len: np.ndarray  # (K,) 1 / the node's length (0 at chain ends)
    zc: np.ndarray  # (K,) rho c / S at the node
    ua: np.ndarray  # (K,) the chain cells whose mean is the node's flow (ub -1: one cell)
    ub: np.ndarray
    cells: np.ndarray  # (M,) the chains' cells ...
    ck: np.ndarray  # (M,) ... each between entries ck and ck + 1
    face: np.ndarray  # (K,) bool: a face between entries k and k + 1
    dx_min: float

    @property
    def k(self) -> int:
        return int(self.node.size)

    def as_json(self) -> dict:
        return {
            "node": self.node.tolist(),
            "lo": self.lo.tolist(),
            "hi": self.hi.tolist(),
            "interior": self.interior.astype(int).tolist(),
            "inv_len": self.inv_len.tolist(),
            "zc": self.zc.tolist(),
            "ua": self.ua.tolist(),
            "ub": self.ub.tolist(),
            "cells": self.cells.tolist(),
            "ck": self.ck.tolist(),
            "face": self.face.astype(int).tolist(),
            "dx_min": self.dx_min,
        }


def layout(
    left: np.ndarray,
    right: np.ndarray,
    area: np.ndarray,
    cell_len: np.ndarray,
    mask: np.ndarray,
    n_nodes: int,
) -> Layout:
    """Chains of the cells in ``mask``: maximal runs joined through nodes with one masked cell
    in and one out. A node with two masked cells in or out isn't supported (the trumpet's ports
    are outside the region, so its junctions end chains)."""
    cells_m = np.flatnonzero(mask)
    n_in = np.bincount(right[cells_m], minlength=n_nodes)
    n_out = np.bincount(left[cells_m], minlength=n_nodes)
    if n_in.max(initial=0) > 1 or n_out.max(initial=0) > 1:
        raise ValueError("steepen: a branching node inside the nonlinear region")
    out_cell = np.full(n_nodes, -1)
    out_cell[left[cells_m]] = cells_m
    starts = [int(left[c]) for c in cells_m if n_in[left[c]] == 0]
    chains: list[list[int]] = []
    for s in sorted(starts):
        ch = []
        j = s
        while out_cell[j] >= 0:
            c = int(out_cell[j])
            ch.append(c)
            j = int(right[c])
            if j == s:
                break
        if len(ch) >= MIN_CELLS:
            chains.append(ch)
    node, lo, hi, interior, inv_len, zc, ua, ub, face = ([] for _ in range(9))
    cells, ck = [], []
    for ch in chains:
        k0 = len(node)
        nodes = [int(left[ch[0]])] + [int(right[c]) for c in ch]
        k1 = k0 + len(nodes) - 1
        for j, nd in enumerate(nodes):
            c_in = ch[j - 1] if j > 0 else -1
            c_out = ch[j] if j < len(ch) else -1
            adj = [c for c in (c_in, c_out) if c >= 0]
            node.append(nd)
            lo.append(k0)
            hi.append(k1)
            inner = c_in >= 0 and c_out >= 0
            interior.append(inner)
            inv_len.append(2.0 / (cell_len[c_in] + cell_len[c_out]) if inner else 0.0)
            zc.append(RHO * C / float(np.mean(area[adj])))
            ua.append(adj[0])
            ub.append(adj[1] if len(adj) > 1 else -1)
            face.append(c_out >= 0)
        for j, c in enumerate(ch):
            cells.append(c)
            ck.append(k0 + j)
    i = np.asarray
    return Layout(
        node=i(node, dtype=int),
        lo=i(lo, dtype=int),
        hi=i(hi, dtype=int),
        interior=i(interior, dtype=bool),
        inv_len=i(inv_len, dtype=float),
        zc=i(zc, dtype=float),
        ua=i(ua, dtype=int),
        ub=i(ub, dtype=int),
        cells=i(cells, dtype=int),
        ck=i(ck, dtype=int),
        face=i(face, dtype=bool),
        dx_min=float(np.min(cell_len[cells])) if cells else 1.0,
    )


def _minmod(a, b):
    return 0.5 * (np.sign(a) + np.sign(b)) * np.minimum(np.abs(a), np.abs(b))


def _minmod4(a, b, c, d):
    sa = np.sign(a)
    return (
        0.125
        * (sa + np.sign(b))
        * np.abs((sa + np.sign(c)) * (sa + np.sign(d)))
        * np.minimum(np.minimum(np.abs(a), np.abs(b)), np.minimum(np.abs(c), np.abs(d)))
    )


def mp5(v1, v2, v3, v4, v5):
    """Suresh & Huynh's MP5 value at the face between v3 and v4 from the left-biased stencil."""
    vor = (2.0 * v1 - 13.0 * v2 + 47.0 * v3 + 27.0 * v4 - 3.0 * v5) / 60.0
    vmp = v3 + _minmod(v4 - v3, MP_ALPHA * (v3 - v2))
    ok = (vor - v3) * (vor - vmp) <= MP_EPS
    djm1 = v1 - 2.0 * v2 + v3
    dj = v2 - 2.0 * v3 + v4
    djp1 = v3 - 2.0 * v4 + v5
    dm4p = _minmod4(4.0 * dj - djp1, 4.0 * djp1 - dj, dj, djp1)
    dm4m = _minmod4(4.0 * dj - djm1, 4.0 * djm1 - dj, dj, djm1)
    vul = v3 + MP_ALPHA * (v3 - v2)
    vav = 0.5 * (v3 + v4)
    vmd = vav - 0.5 * dm4p
    vlc = v3 + 0.5 * (v3 - v2) + 4.0 / 3.0 * dm4m
    vmin = np.maximum(np.minimum(np.minimum(v3, v4), vmd), np.minimum(np.minimum(v3, vul), vlc))
    vmax = np.minimum(np.maximum(np.maximum(v3, v4), vmd), np.maximum(np.maximum(v3, vul), vlc))
    return np.where(ok, vor, vor + _minmod(vmin - vor, vmax - vor))


class Steepener:
    """The correction's state (the slow means) and its step, on a ``Layout``."""

    def __init__(self, lay: Layout, nl: float, dt: float = 1.0 / FS_SIM):
        self.lay = lay
        self.a = nl * BETA / (RHO * C)
        self.dt = dt
        self.mean_a = 1.0 - math.exp(-2 * math.pi * MEAN_HZ * dt)
        k = lay.k
        self.wbar = np.zeros((2, k))
        idx = np.arange(k)[:, None] + np.arange(-3, 4)[None, :]
        self.st = np.clip(idx, lay.lo[:, None], lay.hi[:, None])  # (K, 7): offsets -3..+3

    def _rhs(self, w: np.ndarray, s: float) -> np.ndarray:
        """-(F_k - F_{k-1}) / L_k for one wave (s +1: travelling left to right, -1: back)."""
        lay = self.lay
        w = np.clip(w, -W_MAX_PA, W_MAX_PA)
        f = s * 0.5 * self.a * w * w
        alpha = self.a * float(np.max(np.abs(w)))
        fp = 0.5 * (f + alpha * w)
        fm = 0.5 * (f - alpha * w)
        st = self.st
        # The face between k and k + 1: fp from k-2..k+2, fm mirrored from k+3..k-1.
        g = fp[st]
        h = fm[st]
        gl = mp5(g[:, 1], g[:, 2], g[:, 3], g[:, 4], g[:, 5])
        hr = mp5(h[:, 6], h[:, 5], h[:, 4], h[:, 3], h[:, 2])
        face = np.where(lay.face, gl + hr, 0.0)
        prev = np.concatenate(([0.0], face[:-1]))
        return np.where(lay.interior, -lay.inv_len * (face - prev), 0.0)

    def _burgers(self, w: np.ndarray, s: float) -> np.ndarray:
        """w advanced over dt by its own steepening (SSP-RK3 substeps)."""
        wmax = min(float(np.max(np.abs(w))), W_MAX_PA)
        n = max(1, math.ceil(self.a * wmax * self.dt / (self.lay.dx_min * CFL_MAX)))
        n = min(n, MAX_SUBSTEPS) if math.isfinite(wmax) else 1
        h = self.dt / n
        for _ in range(n):
            w1 = w + h * self._rhs(w, s)
            w2 = 0.75 * w + 0.25 * (w1 + h * self._rhs(w1, s))
            w = w / 3.0 + 2.0 / 3.0 * (w2 + h * self._rhs(w2, s))
        return w

    def apply(self, p: np.ndarray, q_new: np.ndarray) -> None:
        """Corrects the nodes' p (at step n) and the cells' q_new (n + 1/2) in place."""
        lay = self.lay
        ub = np.maximum(lay.ub, 0)
        u = np.where(lay.ub >= 0, 0.5 * (q_new[lay.ua] + q_new[ub]), q_new[lay.ua])
        pk = p[lay.node]
        zu = lay.zc * u
        d = np.zeros((2, lay.k))
        for j, s in enumerate((1.0, -1.0)):
            w = 0.5 * (pk + s * zu)
            wac = w - self.wbar[j]
            d[j] = self._burgers(wac, s) - wac
            self.wbar[j] += self.mean_a * (w - self.wbar[j])
        dp = d[0] + d[1]
        du = (d[0] - d[1]) / lay.zc
        p[lay.node] += dp
        q_new[lay.cells] += 0.5 * (du[lay.ck] + du[lay.ck + 1])


def guard_json() -> dict:
    """The guards for ``brass::SteepModel``."""
    return {"max_substeps": MAX_SUBSTEPS, "w_max": W_MAX_PA}


def tube(
    length_m: float,
    radius_m: float,
    drive_pa: np.ndarray,
    probes_m: list[float],
    nl: float = 1.0,
    engine: str = "python",
) -> np.ndarray:
    """A straight lossless tube on the horn's grid (``brass.build``'s cells at ``brass``'s
    Courant number), its first node driven by ``drive_pa`` (one value per step), its last node
    ended by rho c / S; returns the pressure at each probe position (probes x steps). The
    steepening's check against Fubini's solution (``tests/test_steepen.py``). ``engine``
    "rust": circuitsim's ``brass_tube``, the same step for step."""
    from .brass import COURANT

    dt = 1.0 / FS_SIM
    dx = C / FS_SIM / COURANT
    n = int(round(length_m / dx))
    s = math.pi * radius_m**2
    left = np.arange(n)
    right = left + 1
    area = np.full(n, s)
    cell_len = np.full(n, dx)
    mass = RHO * dx / s
    vol = np.full(n + 1, s * dx)
    vol[[0, -1]] = s * dx / 2
    kp = dt * RHO * C * C / vol
    r_end = RHO * C / s
    lay = layout(left, right, area, cell_len, np.ones(n, bool), n + 1)
    st = Steepener(lay, nl, dt) if nl else None
    p = np.zeros(n + 1)
    q = np.zeros(n)
    idx = [int(round(x / dx)) for x in probes_m]
    if engine == "rust":
        import json

        from varimu.sim import fast

        fast.check_build()
        import circuitsim

        steep = None
        if st is not None:
            steep = {
                **st.lay.as_json(),
                "a": st.a,
                "mean_a": st.mean_a,
                "cfl_max": CFL_MAX,
                "mp_alpha": MP_ALPHA,
                "mp_eps": MP_EPS,
                **guard_json(),
                "dt_tube": dt,
            }
        model = {"n": n, "kp": kp.tolist(), "c1": dt / mass, "r_end": r_end, "probes": idx}
        model["steep"] = steep
        out = circuitsim.brass_tube(json.dumps(model), np.ascontiguousarray(drive_pa, float))
        return np.asarray(out).reshape(len(idx), drive_pa.size)
    out = np.zeros((len(idx), drive_pa.size))
    for i in range(drive_pa.size):
        p[0] = drive_pa[i]
        q_new = q - (dt / mass) * (p[right] - p[left])
        if st is not None:
            st.apply(p, q_new)
        q = q_new
        div = np.bincount(right, q, n + 1) - np.bincount(left, q, n + 1)
        p_end = p[-1]
        p += kp * div
        p[-1] = (p_end + kp[-1] * div[-1]) / (1.0 + kp[-1] / r_end)
        out[:, i] = p[idx]
    return out
