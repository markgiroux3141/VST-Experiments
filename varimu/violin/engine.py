"""One coupled violin per sample (docs/VIOLIN_PLAN.md, "The engine").

The four strings (``fd``, one transverse polarization: the bow's, parallel to the top plate)
end on the bridge's top, whose horizontal motion they share; the bridge rocks on the body
(``body``: one linear system, diagonalized and stepped exactly per sample with the strings'
force held over the step). The string ends move with the bridge (implicit: the strings' end
springs T / h are solved with the bridge's step; explicit, the light bridge and the lightest
body modes went unstable).

Contacts, each through a spreading vector on its string (``fd.Grid.spread``), solved
implicitly inside the step:
- **the bow** at a distance from the bridge, its hair moving at the bow's speed and pressed
  with a normal force per string (the bow's angle shares it out); the friction force
  follows the rosin curve with stick, its root chosen with hysteresis (McIntyre, Schumacher
  & Woodhouse 1983: stay stuck while the static limit holds, keep to the slipping branch
  that continues the last sample's);
- **a finger**: a spring and a damper from the string to the fingerboard, both growing as
  the finger presses (a light touch damps, a pressed finger clamps), averaged over the step
  (energy-conserving for the spring).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from scipy import sparse
from scipy.sparse._sparsetools import csr_matvec as _csr_matvec

from . import fd

FS_SIM = 96_000


@dataclass(frozen=True)
class Friction:
    """mu(dv) = mu_d + (mu_s - mu_d) v0 / (v0 + |dv|) while slipping, up to mu_s sticking."""

    mu_s: float
    mu_d: float
    v0_m_s: float


@dataclass(frozen=True)
class Finger:
    """A finger's contact: stiffness and damping when fully pressed, and how pressing
    reaches them (``press`` 0..1: the damping from the first touch, the stiffness once the
    string is pushed onto the board, past ``clamp_from``)."""

    k_n_m: float
    r_n_s_m: float
    width_m: float
    clamp_from: float = 0.5


@dataclass
class Body:
    """A linear system driven by the horizontal force F at the bridge's top:
    x' = A x + b F, the top's displacement w = cw . x, the sound p = cp . x (Pa at 1 m)."""

    a: np.ndarray
    b: np.ndarray
    cw: np.ndarray
    cp: np.ndarray


@dataclass
class Controls:
    """Per sample at FS_SIM. ``bow_force_n`` (n x strings); ``bow_x_m`` the bow's distance
    from the bridge; ``fingers``: per finger (string index (n, int; -1 off), its distance
    from the bridge (n), press 0..1 (n))."""

    bow_v_m_s: np.ndarray
    bow_force_n: np.ndarray
    bow_x_m: np.ndarray
    finger_string: np.ndarray  # (n, fingers) int
    finger_x_m: np.ndarray  # (n, fingers)
    finger_press: np.ndarray  # (n, fingers)
    noise: np.ndarray | None = None  # (n,) the bow force's relative fluctuation (hair, rosin)


@dataclass
class _Contact:
    """A spreading vector cached for its position: nodes [i0, i1) of its string."""

    x: float = -1.0
    i0: int = 0
    i1: int = 0
    j: np.ndarray = field(default_factory=lambda: np.zeros(0))
    jj: float = 0.0  # h sum J^2


def _place(c: _Contact, g: fd.Grid, x_m: float, width_m: float, tol_m: float) -> _Contact:
    if abs(x_m - c.x) < tol_m:
        return c
    j = g.spread(x_m, width_m)
    nz = np.flatnonzero(j)
    i0, i1 = int(nz[0]), int(nz[-1]) + 1
    jj = float(np.sum(j[i0:i1] ** 2) * g.h)
    return _Contact(x_m, i0, i1, j[i0:i1].copy(), jj)


def _discretize(body: Body, k: float):
    """Diagonal exact (zero-order hold) step of the body: q+ = lam q + beta F,
    w = Re(cw' q), p = Re(cp' q)."""
    ev, vec = np.linalg.eig(body.a)
    inv = np.linalg.inv(vec)
    lam = np.exp(ev * k)
    beta = (lam - 1) / ev * (inv @ body.b)
    return lam, beta, body.cw @ vec, body.cp @ vec


def friction_force(
    dv_free: float, c: float, fn: float, fr: Friction, prev_dv: float, stuck: bool
) -> tuple[float, float, bool]:
    """The friction force F on the string, with the relative slip after it, where dv =
    dv_free + c F (c > 0). Returns (F, dv, stuck)."""
    if fn <= 0.0:
        return 0.0, dv_free, False
    f_stick = -dv_free / c
    can_stick = abs(f_stick) <= fr.mu_s * fn
    if stuck and can_stick:
        return f_stick, 0.0, True
    roots = {}
    a = c * fn
    for side in (1.0, -1.0):
        # side * dv > 0: dv = dv_free - side a (mu_d + dmu v0 / (v0 + side dv))
        # y = side dv: y^2 + (v0 - s) y - s v0 + a dmu v0 = 0, s = side dv_free - a mu_d
        s = side * dv_free - a * fr.mu_d
        bq = fr.v0_m_s - s
        cq = -s * fr.v0_m_s + a * (fr.mu_s - fr.mu_d) * fr.v0_m_s
        disc = bq * bq - 4 * cq
        if disc < 0:
            continue
        sq = math.sqrt(disc)
        ys = [y for y in ((-bq + sq) / 2, (-bq - sq) / 2) if y > 0]
        if ys:
            roots[side] = ys
    if not stuck:
        side = 1.0 if prev_dv > 0 else -1.0
        if side in roots:
            y = min(roots[side], key=lambda y: abs(y - side * prev_dv))
            dv = side * y
            return (dv - dv_free) / c, dv, False
    if can_stick:
        return f_stick, 0.0, True
    # leaving stick (or the slipping branch ended): the far root, in the direction the
    # string is pulled
    side = 1.0 if dv_free > 0 else -1.0
    if side not in roots:
        side = -side
    if side not in roots:  # cannot happen with c > 0; stick at the limit
        f = -math.copysign(fr.mu_s * fn, dv_free)
        return f, dv_free + c * f, False
    dv = side * max(roots[side])
    return (dv - dv_free) / c, dv, False


def simulate(
    grids: list[fd.Grid],
    body: Body,
    friction: Friction,
    finger: Finger,
    bow_width_m: float,
    ctl: Controls,
    probes: tuple[int, ...] = (),
) -> dict[str, np.ndarray]:
    """The sound (``radiated``, Pa at 1 m), the bridge's horizontal force (``bridge_n``), the
    bow's relative slip per string (``slip``, n x strings) and the bow's friction force
    (``bow_n``)."""
    k = 1.0 / FS_SIM
    n = ctl.bow_v_m_s.size
    ns = len(grids)
    sizes = [g.n - 1 for g in grids]
    zoff = np.concatenate([[0], np.cumsum([s + 1 for s in sizes])])  # z blocks: [w, u...]
    # the operators onto z's layout (the bridge rows empty: the bridge sets them)
    zi = np.concatenate([np.arange(zoff[s] + 1, zoff[s + 1]) for s in range(ns)])
    sel = sparse.csr_matrix((np.ones(zi.size), (zi, np.arange(zi.size))), shape=(zoff[-1], zi.size))
    a1 = (sel @ sparse.block_diag([g.a1 for g in grids])).tocsr()
    a0 = (sel @ sparse.block_diag([g.a0 for g in grids])).tocsr()
    a1.sort_indices()
    a0.sort_indices()
    nz = zoff[-1]
    zw = zoff[:-1]  # the bridge entries in z
    z1 = zoff[:-1] + 1  # each string's node 1
    z, zp, zn = np.zeros(nz), np.zeros(nz), np.zeros(nz)
    lam, beta, cw, cp = _discretize(body, k)
    q = np.zeros(lam.size, dtype=complex)
    tmp = np.zeros(lam.size, dtype=complex)
    bow = [_Contact() for _ in range(ns)]
    nf = ctl.finger_x_m.shape[1]
    fing = [_Contact() for _ in range(nf)]
    fing_string = [-1] * nf
    stuck = [True] * ns
    prev_dv = [0.0] * ns
    out_p = np.zeros(n)
    out_f = np.zeros(n)
    out_slip = np.zeros((n, ns))
    out_bow = np.zeros((n, ns))
    out_probe = np.zeros((n, len(probes)))
    t_h = np.array([g.tension_n / g.h for g in grids])
    k_end = float(t_h.sum())
    y0 = float(np.real(cw @ beta))  # the bridge's displacement per force held over a step
    noise = ctl.noise
    bow_v, bow_f, bow_x = ctl.bow_v_m_s, ctl.bow_force_n, ctl.bow_x_m
    f_s, f_x, f_p = ctl.finger_string, ctl.finger_x_m, ctl.finger_press
    mv1 = (nz, nz, a1.indptr, a1.indices, a1.data)
    mv0 = (nz, nz, a0.indptr, a0.indices, a0.data)
    bk = [g.b for g in grids]
    hk = [g.h for g in grids]
    k2 = 2 * k
    for i in range(n):
        zn.fill(0.0)
        _csr_matvec(*mv1, z, zn)
        _csr_matvec(*mv0, zp, zn)  # every interior node, free of the contacts
        # the bow on each string it touches
        vb = bow_v[i]
        for s in range(ns):
            fn = bow_f[i, s]
            if fn <= 0.0:
                stuck[s], prev_dv[s] = False, 0.0
                continue
            if noise is not None:
                fn *= 1.0 + noise[i]
            g = grids[s]
            c_ = bow[s] = _place(bow[s], g, bow_x[i], bow_width_m, 0.05 * hk[s])
            zs = slice(zoff[s] + 1 + c_.i0, zoff[s] + 1 + c_.i1)
            v_free = hk[s] * float(c_.j @ (zn[zs] - zp[zs])) / k2
            f, dv, st = friction_force(
                v_free - vb, bk[s] * c_.jj / k2, fn, friction, prev_dv[s], stuck[s]
            )
            stuck[s], prev_dv[s] = st, dv
            zn[zs] += (bk[s] * f) * c_.j
            out_slip[i, s] = dv
            out_bow[i, s] = f
        # the fingers
        for m in range(nf):
            s = int(f_s[i, m])
            p = f_p[i, m]
            if s < 0 or p <= 0.0:
                fing_string[m] = -1
                continue
            g = grids[s]
            if fing_string[m] != s:
                fing[m] = _Contact()
                fing_string[m] = s
            c_ = fing[m] = _place(fing[m], g, f_x[i, m], finger.width_m, 0.002 * hk[s])
            zs = slice(zoff[s] + 1 + c_.i0, zoff[s] + 1 + c_.i1)
            r = finger.r_n_s_m * _smooth(p / finger.clamp_from)
            kk = finger.k_n_m * _smooth((p - finger.clamp_from) / (1 - finger.clamp_from))
            gg = bk[s] * c_.jj
            phi_free = hk[s] * float(c_.j @ zn[zs])
            phi_m = hk[s] * float(c_.j @ zp[zs])
            # phi+ = phi_free + gg F, F = -kk (phi+ + phi-) / 2 - r (phi+ - phi-) / (2 k)
            num = phi_free - gg * kk * phi_m / 2 + gg * r * phi_m / k2
            phi_n = num / (1 + gg * kk / 2 + gg * r / k2)
            zn[zs] += ((phi_n - phi_free) / c_.jj) * c_.j
        # the strings' pull on the bridge and the bridge's step together: w+ = w_free +
        # y0 F, F = sum T (u_1+ - w+) / h (the end springs implicit)
        q *= lam
        w_free = float(np.real(cw @ q))
        u1 = zn[z1]
        w_next = (w_free + y0 * float(t_h @ u1)) / (1 + y0 * k_end)
        f_br = float(t_h @ u1) - k_end * w_next
        np.multiply(beta, f_br, out=tmp)
        q += tmp
        zn[zw] = w_next
        zp, z, zn = z, zn, zp
        out_p[i] = float(np.real(cp @ q))
        out_f[i] = f_br
        for j, node in enumerate(probes):
            out_probe[i, j] = z[node]
    return {
        "radiated": out_p,
        "bridge_n": out_f,
        "slip": out_slip,
        "bow_n": out_bow,
        "probe": out_probe,
    }


def _smooth(x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    return x * x * (3 - 2 * x)
