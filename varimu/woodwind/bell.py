"""The bell's radiation by the boundary-element method (docs/TRUMPET_PLAN.md, "TP6. The bell's
radiation"; docs/TRUMPET_HANDOFF.md, task 3).

The 1D horn (brass.py's grid of plane waves) is cut inside the flare, at a radius where the bore
still carries a plane wave (the cut), and everything past it is solved in three dimensions, once,
offline: the air in the flare ahead of the cut and the whole exterior, around a rigid body of
revolution. The body's generating curve (z along the bell's axis, the mouth's plane at z = 0, the
bell pointing to +z):

- the **cut**, a disk across the bore at z_c, moving as a piston with the plane wave's uniform
  velocity (the plane mode is the only one the 1D side carries; a uniform velocity over the
  section excites only it);
- the flare's **inner wall** from the cut to the mouth (``trumpet.PROFILE``);
- a rounded **rim** (the wall's thickness turned through a half circle);
- the **outer wall**, the inner offset by the brass' thickness, back past the cut along the bore
  to a **tail**, then capped. Behind the cut the bore is filled (a plug): only the cut's face
  radiates into it.

Solved per frequency (``e^{+j w t}``, G = e^{-jkR} / (4 pi R), n out of the body into the air):
the Kirchhoff-Helmholtz equation on the surface,
    p / 2 - int p dG/dn dS = -int G dp/dn dS,   dp/dn = -j w rho v_n,
with CHIEF points inside the plug (Schenck 1968; least squares), constant pressure per panel,
collocation at the panels' midpoints. The double layer is ``varimu.mics.bor``'s (its kernels,
the static singularity subtracted with Gauss's identity); the single layer is added here: its
static part over the ring in closed form (4 K(m) / sqrt(A + B)), its log singularity on the self
panel integrated by a quadratic substitution on each half, the rest (e^{-jkR} - 1) / (4 pi R)
bounded and integrated by the trapezoid rule in phi.

Outputs, per frequency, for a unit flow U through the cut:
- ``z``: the radiation impedance at the cut, <p>_cut / U (the area average);
- ``axis``: the pressure at given distances on the axis (the exact kernel);
- ``far``: the far-field pattern r e^{jkr} p(theta) / U at given angles (closed form in phi:
  J0, J1).

Checked against the pulsating sphere's exact impedance and Levine & Schwinger's unflanged pipe
(``tests/test_bell.py``, ``scripts/trumpet_bell.py``).
"""

from __future__ import annotations

import ast
import hashlib
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
from scipy.special import ellipk, j0, j1

from varimu.mics import bor

from .brass import RHO, C

CACHE = Path(__file__).resolve().parents[2] / "cache" / "woodwind" / "bell"

VIB = 1  # the cut's panels (the vibrating disk)

# The brass' thickness (provisional, model knowledge: trumpet bells are spun from ~0.5 mm
# yellow brass; the rim's bead is left out, the edge turned through a half circle of the wall).
WALL_M = 0.5e-3
TAIL_M = 0.15  # the bore modelled behind the cut (the bell's tube runs back ~0.5 m to its bow
# on a real trumpet; the rest of the instrument and the player aren't axisymmetric: provisional,
# its sensitivity measured in scripts/trumpet_bell.py)


@dataclass(frozen=True)
class Body:
    """A bell's body of revolution: the inner profile (z_m, r_m, increasing z), the mouth at
    z = 0 (the last point; z < 0 behind it, at least ``tail_m`` past the cut), cut at z_cut_m.
    Panel sizes: ``panel_m`` on the walls, finer toward the rim (``rim_panel_m``), coarser on
    the tail (``tail_panel_m``)."""

    z_m: tuple[float, ...]
    r_m: tuple[float, ...]
    z_cut_m: float
    wall_m: float = WALL_M
    tail_m: float = TAIL_M
    panel_m: float = 2.0e-3
    rim_panel_m: float = 0.3e-3
    tail_panel_m: float = 4.0e-3

    def radius(self, z) -> np.ndarray:
        return np.interp(z, self.z_m, self.r_m)

    def key(self) -> str:
        return hashlib.sha256(json.dumps(asdict(self), sort_keys=True).encode()).hexdigest()[:16]


def trumpet_body(cut_r_m: float = 20e-3, **kw) -> Body:
    """The trumpet's bell (``trumpet.PROFILE``, the mouth at the last point) cut where its radius
    is ``cut_r_m``."""
    from .trumpet import PROFILE

    x = np.array([p[0] for p in PROFILE])
    r = np.array([p[1] for p in PROFILE])
    z = x - x[-1]
    keep = z > -0.8  # the bell's tube, well past any tail
    z, r = z[keep], r[keep]
    # the cut on the flare's last rise to the mouth (the radius rises monotonically there)
    k = len(z) - 1
    while k > 0 and r[k - 1] <= r[k]:
        k -= 1
    z_cut = float(np.interp(cut_r_m, r[k:], z[k:]))
    return Body(tuple(z.tolist()), tuple(r.tolist()), z_cut, **kw)


def _resample(pts: np.ndarray, size_of) -> np.ndarray:
    """A polyline's points resampled to panels of about size_of(arc length fraction) each, the
    corners kept."""
    out = [pts[0]]
    for a, b in zip(pts[:-1], pts[1:], strict=True):
        n = max(1, int(np.ceil(np.hypot(*(b - a)) / size_of(0.5 * (a + b)))))
        t = np.linspace(0, 1, n + 1)[1:]
        out += list(a[None, :] + t[:, None] * (b - a)[None, :])
    return np.array(out)


def _graded(a, b, h0: float, h1: float, grow: float = 1.15) -> np.ndarray:
    """Points from a to b, the panels growing geometrically from h0 at a to at most h1."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    length = float(np.hypot(*(b - a)))
    s, h, out = 0.0, h0, [0.0]
    while s + h < length:
        s += h
        out.append(s)
        h = min(h * grow, h1)
    if length - out[-1] < 0.5 * h and len(out) > 1:
        out[-1] = length
    else:
        out.append(length)
    t = np.array(out) / length
    return a[None, :] + t[:, None] * (b - a)[None, :]


def mesh(body: Body) -> bor.Mesh:
    """The body's panels as a ``bor.Mesh`` (points (r, z)), the cut tagged VIB."""
    zc = body.z_cut_m
    rc = float(body.radius(zc))
    zs = np.r_[zc, [z for z in body.z_m if z > zc]]
    inner = np.c_[body.radius(zs), zs]  # (r, z), the cut to the mouth
    # the outer wall: the inner offset by the wall along its normal (miter at the corners)
    d = np.diff(inner, axis=0)
    d /= np.hypot(d[:, 0], d[:, 1])[:, None]
    nrm = np.c_[d[:, 1], -d[:, 0]]  # to the right of travel (cut -> mouth): into the brass
    vn = np.vstack([nrm[:1], nrm[:-1] + nrm[1:], nrm[-1:]])
    vn /= np.hypot(vn[:, 0], vn[:, 1])[:, None]
    cosh = np.r_[1.0, np.einsum("ij,ij->i", vn[1:-1], nrm[1:]), 1.0]
    outer = inner + body.wall_m * vn / cosh[:, None]
    # behind the cut: the bore's profile (to the tail), offset by the wall
    z_tail = zc - body.tail_m
    zb = np.array(body.z_m)
    keep = (zb < zc) & (zb > z_tail)
    zt = np.r_[zc, zb[keep][::-1], z_tail]
    back = np.c_[body.radius(zt) + body.wall_m, zt]
    back[0] = outer[0]

    def wall_size(p):  # finer toward the rim (the mouth at z = 0, r = R0)
        dist = np.hypot(p[0] - inner[-1, 0], p[1] - inner[-1, 1])
        return min(body.panel_m, body.rim_panel_m + 0.25 * dist)

    segs: list[tuple[np.ndarray, int]] = []
    segs.append((_graded((0.0, zc), (rc, zc), body.panel_m, body.panel_m), VIB))
    segs.append((_resample(inner, wall_size), 0))
    # the rim: a half circle of the wall's thickness from the inner to the outer surface
    c = 0.5 * (inner[-1] + outer[-1])
    rad = 0.5 * body.wall_m
    a0 = math.atan2(inner[-1, 1] - c[1], inner[-1, 0] - c[0])
    n_rim = max(6, int(math.ceil(math.pi * rad / body.rim_panel_m)))
    ang = a0 + np.linspace(0.0, math.pi, n_rim + 1)  # counter-clockwise: round the front
    rim = c[None, :] + rad * np.c_[np.cos(ang), np.sin(ang)]
    # the half circle must pass ahead of the mouth (z > 0); else turn the other way
    if rim[n_rim // 2, 1] < c[1]:
        ang = a0 - np.linspace(0.0, math.pi, n_rim + 1)
        rim = c[None, :] + rad * np.c_[np.cos(ang), np.sin(ang)]
    rim[-1] = outer[-1]
    segs.append((rim, 0))
    segs.append((_resample(outer[::-1], wall_size), 0))

    def tail_size(p):
        return min(body.tail_panel_m, body.panel_m + 0.05 * (zc - p[1]))

    segs.append((_resample(back, tail_size), 0))
    segs.append((_graded(back[-1], (0.0, z_tail), body.panel_m, body.tail_panel_m), 0))
    p0, p1, tag = [], [], []
    for pts, t in segs:
        p0.append(pts[:-1])
        p1.append(pts[1:])
        tag += [t] * (len(pts) - 1)
    p0, p1 = np.vstack(p0), np.vstack(p1)
    ok = np.hypot(*(p1 - p0).T) > 1e-9
    # CHIEF points: inside the plug, away from its surface
    zi = np.linspace(zc - 0.01, z_tail + 0.01, 8)
    ri = body.radius(zi) * np.array([0.3, 0.6, 0.45, 0.2, 0.55, 0.35, 0.5, 0.25])
    interior = np.c_[ri, zi]
    return bor.Mesh(p0[ok], p1[ok], np.array(tag)[ok], rc, interior, uniform=(VIB,))


# --- the single layer -----------------------------------------------------------------------


def _static_single(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """The phi-integral of G0 = 1 / (4 pi R) over the ring through y (per r' dphi)."""
    r, z = x[..., 0], x[..., 1]
    rp, zp = y[..., 0], y[..., 1]
    dz = zp - z
    A = r * r + rp * rp + dz * dz
    B = 2 * r * rp
    mpar = np.clip(2 * B / (A + B), 0.0, 1.0 - 1e-16)
    return 4 * ellipk(mpar) / np.sqrt(A + B) / (4 * np.pi)


def _dynamic_single(R: np.ndarray, k: float) -> np.ndarray:
    """The phi-integral of (G - G0): (e^{-jkR} - 1) / (4 pi R) (-jk / (4 pi) at R = 0)."""
    x = 1j * k * R
    with np.errstate(invalid="ignore", divide="ignore"):
        f = np.where(R > 1e-12, np.expm1(-x) / np.where(R > 1e-12, R, 1.0), -1j * k) / (4 * np.pi)
    return f @ bor._PHI_W


def _self_single(m: bor.Mesh, i: int, n: int = 16) -> float:
    """The static single layer of panel i at its own midpoint: each half integrated from the
    midpoint with s = (L / 2) u^2 (the log singularity smoothed)."""
    u, w = np.polynomial.legendre.leggauss(n)
    u, w = 0.5 * (u + 1), 0.5 * w
    a, b = m.p0[i], m.p1[i]
    mid = 0.5 * (a + b)
    half = 0.5 * m.length[i]
    total = 0.0
    for end in (a, b):
        d = (end - mid) / half  # unit direction
        s = half * u * u
        pts = mid[None, :] + s[:, None] * d[None, :]
        jac = half * 2 * u  # ds / du
        total += float(np.sum(_static_single(mid[None, :], pts) * pts[:, 0] * jac * w))
    return total


@dataclass
class Operator:
    mesh: bor.Mesh
    d0: np.ndarray  # (N + M, N) static double layer (surface diagonal 0: Gauss' identity)
    s0: np.ndarray  # (N + M, N) static single layer
    R: np.ndarray  # (N + M, N, q, PHI + 1)
    dRdn: np.ndarray
    wt: np.ndarray  # (N, q)


_GL4 = np.polynomial.legendre.leggauss(4)


def operator(m: bor.Mesh) -> Operator:
    """The frequency-independent parts. The static kernels on 8 Gauss points per panel (near
    panels subdivided), the dynamic kernels' geometry on 4 (smooth there)."""
    pts, wt = bor._quad_points(m, np.arange(m.n), 1, bor._GL)
    nrm = m.normal
    xs = np.vstack([m.mid, m.interior])
    nr = len(xs)
    d0 = np.einsum(
        "ijq,jq->ij", bor._static_ring(xs[:, None, None, :], pts[None], nrm[None, :, None, :]), wt
    )
    s0 = np.einsum("ijq,jq->ij", _static_single(xs[:, None, None, :], pts[None]), wt)
    dist = np.min(np.hypot(*(xs[:, None, None, :] - pts[None]).transpose(3, 0, 1, 2)), axis=2)
    near = (dist < 2.0 * m.length[None, :]) & (np.arange(nr)[:, None] != np.arange(m.n)[None, :])
    for i, j in zip(*np.nonzero(near), strict=True):
        p, w = bor._quad_points(m, np.array([j]), bor._NEAR_SUB, bor._GL_NEAR)
        d0[i, j] = np.sum(bor._static_ring(xs[i], p[0], nrm[j]) * w[0])
        s0[i, j] = np.sum(_static_single(xs[i][None, :], p[0]) * w[0])
    d0[np.arange(m.n), np.arange(m.n)] = 0.0
    for i in range(m.n):
        s0[i, i] = _self_single(m, i)
    p4, w4 = bor._quad_points(m, np.arange(m.n), 1, _GL4)
    R, dRdn = bor._geometry(xs[:, None, None, :], p4[None], nrm[None, :, None, :])
    return Operator(m, d0, s0, R, dRdn, w4)


def solve(op: Operator, f_hz: float, vn: np.ndarray) -> np.ndarray:
    """The surface pressure per panel for normal velocities ``vn`` (N,) at f_hz."""
    k = 2 * np.pi * f_hz / C
    n = op.mesh.n
    dd = np.einsum("ijq,jq->ij", bor._dynamic(op.R, op.dRdn, k), op.wt)
    ds = np.einsum("ijq,jq->ij", _dynamic_single(op.R, k), op.wt)
    a = -(op.d0 + dd)
    a[np.arange(n), np.arange(n)] += 1.0 + op.d0[:n].sum(axis=1)
    rhs = 1j * 2 * np.pi * f_hz * RHO * ((op.s0 + ds) @ vn)
    return np.linalg.lstsq(a, rhs, rcond=None)[0]


def _ring_points(m: bor.Mesh, q: int = 8):
    pts, wt = bor._quad_points(m, np.arange(m.n), 1, np.polynomial.legendre.leggauss(q))
    return pts, wt  # (N, q, 2), (N, q) (weights carry r')


def field_axis(m: bor.Mesh, f_hz: float, p: np.ndarray, vn: np.ndarray, z_obs: np.ndarray):
    """The pressure at points on the axis (z_obs, m), from the surface's p and vn."""
    k = 2 * np.pi * f_hz / C
    pts, wt = _ring_points(m)
    nrm = m.normal
    rp, zp = pts[..., 0], pts[..., 1]
    out = []
    for zo in np.atleast_1d(z_obs):
        dz = zp - zo
        R = np.sqrt(rp * rp + dz * dz)
        g = np.exp(-1j * k * R) / (4 * np.pi * R)
        dgdn = -(1 + 1j * k * R) * g / (R * R) * (rp * nrm[:, None, 0] + dz * nrm[:, None, 1])
        dpdn = -1j * 2 * np.pi * f_hz * RHO * vn
        integrand = p[:, None] * dgdn - g * dpdn[:, None]
        out.append(2 * np.pi * np.sum(integrand * wt))
    return np.array(out)


def field_far(m: bor.Mesh, f_hz: float, p: np.ndarray, vn: np.ndarray, theta_rad: np.ndarray):
    """The far-field pattern r e^{jkr} p(r, theta) at angles theta from the axis (closed form in
    phi), the origin at the mouth's centre."""
    k = 2 * np.pi * f_hz / C
    pts, wt = _ring_points(m)
    nrm = m.normal
    rp, zp = pts[..., 0], pts[..., 1]
    dpdn = -1j * 2 * np.pi * f_hz * RHO * vn
    out = []
    for th in np.atleast_1d(theta_rad):
        st, ct = math.sin(th), math.cos(th)
        a = k * rp * st
        ph = np.exp(1j * k * zp * ct)
        dbl = 1j * k * (nrm[:, None, 0] * st * 1j * j1(a) + nrm[:, None, 1] * ct * j0(a))
        integrand = (p[:, None] * dbl - dpdn[:, None] * j0(a)) * ph
        out.append(2 * np.pi / (4 * np.pi) * np.sum(integrand * wt))
    return np.array(out)


# --- the bell's responses -------------------------------------------------------------------


def code_key() -> str:
    """This module's syntax tree without docstrings (formatting and comments don't move the
    BEM's cache; the code does)."""
    tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if (
            isinstance(body, list)
            and body
            and isinstance(body[0], ast.Expr)
            and isinstance(body[0].value, ast.Constant)
            and isinstance(body[0].value.value, str)
        ):
            node.body = body[1:] or [ast.Pass()]
    return hashlib.sha256(ast.dump(tree).encode()).hexdigest()


def responses(
    body: Body,
    f_hz: np.ndarray,
    axis_m: tuple[float, ...] = (1.0, 1.524),
    theta_deg: tuple[float, ...] = tuple(range(0, 181, 5)),
    workers: int = 6,
) -> dict:
    """Per frequency, for a unit flow through the cut: ``z`` (Pa s / m^3), ``axis`` (Pa at
    ``axis_m`` on the axis ahead of the mouth), ``far`` (Pa m, the far-field pattern at
    ``theta_deg``). Cached in cache/woodwind/bell/ by the body, the grid and this file."""
    f_hz = np.asarray(f_hz, float)
    src = code_key().encode()
    key = hashlib.sha256(
        src + body.key().encode() + f_hz.tobytes() + json.dumps([axis_m, theta_deg]).encode()
    ).hexdigest()[:16]
    path = CACHE / f"bell_{key}.npz"
    if path.exists():
        d = np.load(path)
        return {k: d[k] for k in d.files}
    chunks = np.array_split(np.arange(f_hz.size), max(1, workers * 3))
    jobs = [(body, f_hz[c], axis_m, theta_deg) for c in chunks if c.size]
    if workers > 1:
        from concurrent.futures import ProcessPoolExecutor

        with ProcessPoolExecutor(workers) as ex:
            parts = list(ex.map(_chunk, jobs))
    else:
        parts = [_chunk(j) for j in jobs]
    out = {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}
    out["f_hz"] = f_hz
    out["axis_m"] = np.array(axis_m)
    out["theta_deg"] = np.array(theta_deg, float)
    m = mesh(body)
    out["cut_area_m2"] = np.array(math.pi * m.diaphragm_radius_m**2)
    CACHE.mkdir(parents=True, exist_ok=True)
    np.savez(path, **out)
    return out


def _chunk(args) -> dict:
    body, fs, axis_m, theta_deg = args
    m = mesh(body)
    op = operator(m)
    s_cut = math.pi * m.diaphragm_radius_m**2
    vn = np.where(m.tag == VIB, 1.0 / s_cut, 0.0)  # a unit flow through the cut
    w = m.face_weights(VIB)
    z_obs = np.asarray(axis_m, float)
    th = np.radians(np.asarray(theta_deg, float))
    z, ax, far = [], [], []
    for f in fs:
        p = solve(op, float(f), vn)
        z.append(w @ p)
        ax.append(field_axis(m, float(f), p, vn, z_obs))
        far.append(field_far(m, float(f), p, vn, th))
    return {"z": np.array(z), "axis": np.array(ax), "far": np.array(far)}
