"""The bell's radiation in the brass loop (docs/TRUMPET_PLAN.md, "TP6. The bell's radiation").

``bell.py`` solves the bell past a cut in three dimensions (the air in the flare ahead of the cut
and the whole exterior). Here that solution joins the 1D horn:

- **The cut horn** (``cut_horn``): the main bore truncated at the cut (a radius on the flare);
  the network built on it ends at the cut. The bore between its last node and the cut (less than
  a cell) is a series mass in front of the load (brass.py folds it into its bell's inertance the
  same way).
- **The load** (``fit_load``): the admittance the end node sees, Y = 1 / (Z_cut + j w M_rest),
  fitted on the BEM's grid as a nonnegative sum of passive branches on fixed poles (a conductance,
  an inductor, series R-L, R-C and R-L-C branches): a physical RLC network, so passive by
  construction, and a passive load keeps the grid's energy bounded. Fitted against the bilinear
  transform's warped frequencies, so the discrete load matches the BEM at the true ones.
- **The discrete load** (``Load.discrete``): the branches as one state space x' = A x + b p,
  U = c x + d p, stepped by the trapezoidal rule on the node's pressure averaged over the step:
  U^{n+1/2} = u0 + g p^{n+1}, solved with the node implicitly (``lips.py``'s loop and
  circuitsim's ``brass_run``).
- **The output** (``Prepared.radiate``): the pressure at a stated listening point from the cut's
  flow, the BEM's transfer as an FIR (its bulk delay d / c removed, 1 ms of latency added for its
  causal tail and taken back off).

Listening points (``POINTS``): Iowa's (a KM 84 at 5 ft on the bell's axis, assumed: the
recordings' site describes an anechoic chamber, the distance is the assumption), Fletcher &
Tarnopolsky's 1 m on axis (their 1-1.5 m, corrected to 1 m: JASA 105, 1999, sec. I).
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass, replace

import numpy as np
from scipy import integrate, optimize, sparse
from scipy import special as sp
from scipy.sparse.linalg import spsolve

from . import bell, brass
from .air import LOSS_CORNERS_HZ, LOSS_REF_RADIUS_M, loss_terms
from .brass import FS_SIM, RHO, C

FIR_LATENCY = 96  # samples (1 ms at 96 kHz): room for the FIR's acausal ringing
TOP_HZ = (21_000.0, 24_000.0)  # the BEM's band; the output rolls off to zero over this span

POINTS = {
    "iowa": (1.524, 0.0),  # 5 ft on axis (provisional: the distance assumed, see the docstring)
    "ft_1m": (1.0, 0.0),  # Fletcher & Tarnopolsky 1999: on axis, levels corrected to 1 m
}


@dataclass(frozen=True)
class Radiation:
    """The bell's radiation as the loop's load and the output's filter."""

    cut_r_m: float = 20e-3  # where the 1D horn hands over to the BEM (the steepening's top)
    point: str = "iowa"
    df_hz: float = 25.0
    body: tuple = ()  # bell.Body overrides as (name, value) pairs

    def body_obj(self) -> bell.Body:
        return bell.trumpet_body(self.cut_r_m, **dict(self.body))


# --- the cut horn -----------------------------------------------------------------------


SLIDE_PREFIX = "slide:"  # a "valve" that is a slide's extension (trumpet_lab.Kicked): no casing


def without_casing(horn: brass.Horn, net: brass.Network) -> brass.Network:
    """``net`` with the air brass.build keeps at a piston's junctions (half its loop's end cells:
    the piston's casing) taken off again for the valves named ``SLIDE_PREFIX...``: a slide's
    extension in series with the bore has no casing, so unpressed it leaves the horn as it was
    (with the air kept, a kick after valve 3 moved the open horn's resonances 0-5 c flat)."""
    slides = [v for v in horn.valves if v.name.startswith(SLIDE_PREFIX)]
    if not slides:
        return net
    vol = np.array(net.volume, dtype=float)
    dx = C / FS_SIM / brass.COURANT
    for v in slides:  # as brass.build lays the loop
        length = v.loop.length_m
        dxs = length / max(int(length / dx), 3)
        vol[int(round(v.entry_m / dx))] -= v.loop.volume(0.0, dxs / 2)
        vol[int(round(v.exit_m / dx))] -= v.loop.volume(length - dxs / 2, length)
    return replace(net, volume=vol)


def cut_horn(horn: brass.Horn, body: bell.Body) -> brass.Horn:
    """The horn's main bore truncated at the body's cut (the mouth at its last point)."""
    x = np.array(horn.main.x_m)
    r = np.array(horn.main.r_m)
    x_cut = x[-1] + body.z_cut_m
    keep = x < x_cut - 1e-9
    r_cut = float(np.interp(x_cut, x, r))
    main = brass.Profile(tuple(x[keep].tolist()) + (x_cut,), tuple(r[keep].tolist()) + (r_cut,))
    return replace(horn, main=main)


# --- the load ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Load:
    """A rational admittance Y(s) = d + w_l / s + sum r / (s - p) (real poles) + sum [r / (s - p)
    + conj] (complex pairs, Im p > 0): the inductor w_l / s is the open end's air mass."""

    d: float
    w_l: float
    real: tuple[tuple[float, float], ...]  # (p, r)
    pairs: tuple[tuple[float, float, float, float], ...]  # (Re p, Im p, Re r, Im r)

    def y(self, s: np.ndarray) -> np.ndarray:
        out = self.d + self.w_l / s
        for p, r in self.real:
            out = out + r / (s - p)
        for pr, pi, rr, ri in self.pairs:
            p, r = complex(pr, pi), complex(rr, ri)
            out = out + r / (s - p) + np.conj(r) / (s - np.conj(p))
        return out

    def state_space(self):
        """Block diagonal: the inductor's flow, one state per real pole, a 2 x 2 block per pair
        (z' = p z + u with x = (Re z, Im z), the output 2 Re(r z))."""
        n = 1 + len(self.real) + 2 * len(self.pairs)
        A = np.zeros((n, n))
        b = np.zeros(n)
        c = np.zeros(n)
        b[0], c[0] = 1.0, self.w_l
        k = 1
        for p, r in self.real:
            A[k, k], b[k], c[k] = p, 1.0, r
            k += 1
        for pr, pi, rr, ri in self.pairs:
            A[k : k + 2, k : k + 2] = [[pr, -pi], [pi, pr]]
            b[k] = 1.0
            c[k], c[k + 1] = 2 * rr, -2 * ri
            k += 2
        return A, b, c, self.d

    def discrete(self, dt: float) -> dict:
        """The trapezoidal step: x' = M x + N (p_n + p_{n+1}); U = cm . x + g (p_n + p_{n+1})."""
        A, b, c, d = self.state_space()
        n = A.shape[0]
        inv = np.linalg.inv(np.eye(n) - 0.5 * dt * A)
        M = inv @ (np.eye(n) + 0.5 * dt * A)
        N = inv @ (0.5 * dt * b)
        return {"m": M, "n": N, "cm": 0.5 * c @ (np.eye(n) + M), "g": 0.5 * float(c @ N + d)}

    def as_json(self) -> dict:
        return asdict(self)


def _basis(s: np.ndarray, poles: np.ndarray) -> np.ndarray:
    """Real-valued unknowns' columns: per real pole 1 / (s - p); per pair (Im p > 0)
    1 / (s - p) + 1 / (s - p*) and j / (s - p) - j / (s - p*)."""
    cols = []
    for p in poles:
        if p.imag == 0:
            cols.append(1 / (s - p.real))
        else:
            cols.append(1 / (s - p) + 1 / (s - np.conj(p)))
            cols.append(1j / (s - p) - 1j / (s - np.conj(p)))
    return np.array(cols).T


def _ls(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    m = np.vstack([a.real, a.imag])
    scale = np.linalg.norm(m, axis=0)
    scale[scale == 0] = 1.0
    x = np.linalg.lstsq(m / scale, np.r_[b.real, b.imag], rcond=None)[0]
    return x / scale


def fit_load(
    f_hz: np.ndarray,
    y: np.ndarray,
    dt: float = 1.0 / FS_SIM,
    n_pairs: int = 24,
    iters: int = 12,
    passive: bool = True,
    weight: np.ndarray | None = None,
    constant: bool = True,
):
    """A passive Load fitted to the admittance y(f): vector fitting (Gustavsen & Semlyen, IEEE
    Trans. Power Delivery 14, 1999) on the bilinear transform's warped frequencies, relative
    weighting, a fixed pole at s = 0 (the open end's mass); then the residues refitted with
    passivity as linear constraints (Re Y(j W) >= 0 on a dense warped grid to W -> infinity, the
    inductor and the constant >= 0), the smallest change in the least-squares metric (whitened by
    its SVD; Gustavsen & Semlyen 2001's residue perturbation in its simplest form). ``weight``:
    per point, on the relative error. ``constant`` False: Y(inf) = 0 (no d term: a series mass
    in front of the load). Returns (load, report)."""
    s = 1j * (2 / dt) * np.tan(np.pi * f_hz * dt)
    wt = (1 if weight is None else weight) / np.abs(y)
    wmax = float(np.abs(s[-1]))
    band = np.ones(f_hz.size, bool) if weight is None else np.asarray(weight) >= 1
    beta = np.geomspace(2 * np.pi * 50.0, float(np.abs(s[band][-1])), n_pairs)  # the band's
    poles = -beta / 100 + 1j * beta
    for _ in range(iters):
        phi = _basis(s, poles)
        npar = phi.shape[1]
        # sigma f ~ fit: [phi, 1, 1/s, -f phi] x = f (sigma's constant fixed at 1)
        one = np.full((s.size, 1), float(constant))
        a = np.hstack([phi, one, (1 / s)[:, None], -y[:, None] * phi]) * wt[:, None]
        x = _ls(a, y * wt)
        ct = x[npar + 2 :]
        # the zeros of sigma: eig(A - b ct) in real block form
        A_blk, b_blk, k = np.zeros((npar, npar)), np.zeros(npar), 0
        for p in poles:
            if p.imag == 0:
                A_blk[k, k], b_blk[k] = p.real, 1.0
                k += 1
            else:
                A_blk[k : k + 2, k : k + 2] = [[p.real, p.imag], [-p.imag, p.real]]
                b_blk[k], b_blk[k + 1] = 2.0, 0.0
                k += 2
        z = np.linalg.eigvals(A_blk - np.outer(b_blk, ct))
        z = np.where(z.real > 0, -np.conj(z), z)  # unstable poles flipped
        z = np.where(z.real == 0, z - 1e-3 * np.abs(z) - 1.0, z)
        keep = z.imag >= 0
        poles = np.sort_complex(z[keep])
        poles = np.array([p.real + 0j if abs(p.imag) < 1e-9 * abs(p) else p for p in poles])
    # final residues with passivity constraints
    phi = _basis(s, poles)
    npar = phi.shape[1]
    base = np.hstack([phi, np.full((s.size, 1), float(constant)), (1 / s)[:, None]])
    a = base * wt[:, None]
    am = np.vstack([a.real, a.imag])
    scale = np.linalg.norm(am, axis=0)
    scale[scale == 0] = 1.0
    rhs = np.r_[(y * wt).real, (y * wt).imag]
    x0 = np.linalg.lstsq(am / scale, rhs, rcond=None)[0]
    sc = 1j * np.geomspace(1.0, 1e3 * wmax, 8000)
    re_rows = np.hstack([_basis(sc, poles), np.ones((sc.size, 1)), (1 / sc)[:, None]]).real / scale
    re_rows[:, -1] = 0.0  # Re(1 / jW) = 0
    pos = np.zeros((2, npar + 2))
    pos[0, npar], pos[1, npar + 1] = 1.0, 1.0  # d >= 0, w_l >= 0
    cons = np.vstack([re_rows, pos / scale])
    h = am / scale
    # a margin under the in-band Re Y's smallest, so the dips between constraint points stay >= 0
    # (to the fitted range; past it Re Y -> 0, so none there; the d, w_l rows none)
    m0 = 1e-3 * float(np.min(y[band].real.clip(min=0)))
    margin = np.r_[np.where(np.abs(sc) <= wmax, m0, 0.0), 0.0, 0.0]
    viol0 = float(np.min(cons @ x0 - margin))
    err0 = np.abs((base @ (x0 / scale)) / y - 1)
    if passive and viol0 < 0:
        # the smallest change in the fit (whitened by the LS problem's SVD: the objective is
        # then |u|^2 / 2 exactly) that meets the constraints
        _, sv, vt = np.linalg.svd(h, full_matrices=False)
        keep = sv > sv[0] * 1e-12
        tmat = vt[keep].T / sv[keep]  # dx = tmat u
        g, c0 = cons @ tmat, cons @ x0 - margin
        res = optimize.minimize(
            lambda u: 0.5 * float(u @ u),
            np.zeros(int(keep.sum())),
            jac=lambda u: u,
            constraints=[{"type": "ineq", "fun": lambda u: c0 + g @ u, "jac": lambda u: g}],
            method="SLSQP",
            options={"maxiter": 1000, "ftol": 1e-16},
        )
        if not res.success:
            raise RuntimeError(f"fit_load: the passivity step failed ({res.message})")
        x0 = x0 + tmat @ res.x
    x = x0 / scale
    real, pairs, k = [], [], 0
    for p in poles:
        if p.imag == 0:
            real.append((float(p.real), float(x[k])))
            k += 1
        else:  # r = (x_k + j x_{k+1}) on 1 / (s - p): the basis' two columns
            pairs.append((float(p.real), float(p.imag), float(x[k]), float(x[k + 1])))
            k += 2
    load = Load(float(x[npar]), float(x[npar + 1]), tuple(real), tuple(pairs))
    err = np.abs(load.y(s) / y - 1)[band]
    err0 = err0[band]
    re_min = float(np.min(load.y(sc).real))
    report = {
        "unconstrained_rel_err_median": float(np.median(err0)),
        "unconstrained_re_min": viol0,
        "poles": len(real) + 2 * len(pairs),
        "states": 1 + len(real) + 2 * len(pairs),
        "rel_err_median": float(np.median(err)),
        "rel_err_p95": float(np.quantile(err, 0.95)),
        "rel_err_max": float(err.max()),
        "re_y_min": re_min,
        "max_pole_re": float(max([p.real for p in poles])),
    }
    return load, report


# --- the prepared radiation for one horn ------------------------------------------------


@dataclass
class Prepared:
    horn: brass.Horn  # the cut horn
    net: brass.Network
    load: Load
    discrete: dict
    fir: np.ndarray
    report: dict

    def radiate(self, flow: np.ndarray) -> np.ndarray:
        """The pressure at the listening point from the cut's flow (both at FS_SIM)."""
        from scipy import signal

        y = signal.oaconvolve(flow, self.fir)[: flow.size + FIR_LATENCY]
        return y[FIR_LATENCY:] if y.size >= flow.size + FIR_LATENCY else np.r_[
            y[FIR_LATENCY:], np.zeros(flow.size + FIR_LATENCY - y.size)
        ]  # fmt: skip


def grid(rad: Radiation) -> np.ndarray:
    return np.arange(1, int(TOP_HZ[1] / rad.df_hz) + 1) * rad.df_hz


def bem(rad: Radiation) -> dict:
    return bell.responses(rad.body_obj(), grid(rad))


def transfer(rad: Radiation, r: dict | None = None) -> np.ndarray:
    """p(point) / U_cut on the grid, the bulk delay d / c removed."""
    r = r or bem(rad)
    d, th = POINTS[rad.point]
    f = r["f_hz"]
    k = 2 * np.pi * f / C
    if th == 0.0 and np.any(np.isclose(r["axis_m"], d)):
        h = r["axis"][:, int(np.argmin(np.abs(r["axis_m"] - d)))]
    else:  # the far field at the angle
        j = int(np.argmin(np.abs(r["theta_deg"] - th)))
        h = r["far"][:, j] * np.exp(-1j * k * d) / d
    return h * np.exp(1j * k * d)


def fir(rad: Radiation, h: np.ndarray) -> np.ndarray:
    """The FIR at FS_SIM from the transfer on the grid (FIR_LATENCY samples late)."""
    n_fft = int(round(FS_SIM / rad.df_hz))
    f = grid(rad)
    taper = np.where(
        f <= TOP_HZ[0], 1.0, 0.5 * (1 + np.cos(np.pi * (f - TOP_HZ[0]) / (TOP_HZ[1] - TOP_HZ[0])))
    )
    full = np.zeros(n_fft // 2 + 1, complex)
    full[1 : f.size + 1] = h * taper * np.exp(-2j * np.pi * f * FIR_LATENCY / FS_SIM)
    return np.fft.irfft(full, n_fft)


_PREP: dict = {}


def prepare(horn: brass.Horn, rad: Radiation) -> Prepared:
    """The cut horn, its network, the fitted load and the output's FIR (cached per horn)."""
    key = (horn, rad)
    if key in _PREP:
        return _PREP[key]
    body = rad.body_obj()
    r = bem(rad)
    hc = cut_horn(horn, body)
    net = without_casing(hc, brass.build(hc))
    if abs(net.end_r_m - body.radius(body.z_cut_m)) > 1e-6:
        raise ValueError("the cut horn's end isn't the bell's cut")
    length = hc.main.length_m
    m_rest = RHO * hc.main.inertance_len(length - net.extra_m, length)
    # Above the BEM's band the plane wave leaves the cut whole (Z -> rho c / S: the BEM's Z is
    # within 3 % of it from 19 kHz): anchor points to the grid's Nyquist, at a low weight, so the
    # fit stays passive past the band it is asked to match.
    zc = RHO * C / float(r["cut_area_m2"])
    f_top = np.arange(TOP_HZ[1] + 250.0, FS_SIM / 2, 250.0)
    f = np.r_[r["f_hz"], f_top]
    z = np.r_[r["z"], np.full(f_top.size, zc)]
    y = 1.0 / (z + 1j * 2 * np.pi * f * m_rest)
    weight = np.r_[np.ones(r["f_hz"].size), np.full(f_top.size, 0.03)]
    cache = bell.CACHE / f"load_{_key(r, m_rest)}.json"
    if cache.exists():
        d = json.loads(cache.read_text(encoding="utf-8"))
        load = Load(d["d"], d["w_l"], *(tuple(tuple(x) for x in d[k]) for k in ("real", "pairs")))
        report = d["report"]
    else:
        load, report = fit_load(f, y, weight=weight, constant=False)
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({**load.as_json(), "report": report}), encoding="utf-8")
    h = transfer(rad, r)
    out = Prepared(hc, net, load, load.discrete(1.0 / FS_SIM), fir(rad, h), report)
    _PREP[key] = out
    return out


def _key(r: dict, m_rest: float) -> str:
    src = open(__file__, "rb").read()  # noqa: SIM115
    return hashlib.sha256(src + r["z"].tobytes() + np.float64(m_rest).tobytes()).hexdigest()[:16]


# --- checks: the horn's input impedance with a general end load --------------------------


def horn_response(
    horn: brass.Horn,
    valves: np.ndarray,
    freqs_hz: np.ndarray,
    net: brass.Network,
    y_end,
) -> tuple[np.ndarray, np.ndarray]:
    """``impedance.input_impedance`` (left untouched: the tuba's fits key on it) with the end
    node's load an admittance y_end(f) in place of the L || R. Returns the input impedance at
    the cup (Pa s / m^3) and p_end / p_cup, per frequency."""
    nn = net.n_nodes
    scale = LOSS_REF_RADIUS_M / net.radius
    alpha0, alpha_k = loss_terms()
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
    z_in = np.zeros(freqs_hz.size, dtype=complex)
    ratio = np.zeros(freqs_hz.size, dtype=complex)
    fk2 = np.asarray(LOSS_CORNERS_HZ) ** 2
    ye = np.asarray(y_end(freqs_hz), complex)
    for n, f in enumerate(freqs_hz):
        w = 2 * math.pi * f
        alpha = alpha0 + float(np.sum(alpha_k * f * f / (f * f + fk2)))
        y = 1 / (1j * w * mc + 2 * alpha * sc * C * mc)
        d = (1j * w * net.volume / (RHO * C * C)).astype(complex)
        d[net.end_node] += ye[n]
        a = sparse.coo_matrix(
            (np.concatenate([y, y, -y, -y, d]), (rows, cols)), shape=(nn, nn)
        ).tocsc()
        sol = spsolve(a, rhs)
        z_in[n] = sol[0]
        ratio[n] = sol[net.end_node] / sol[0]
    return z_in, ratio


def exact_end_admittance(rad: Radiation, horn: brass.Horn):
    """The BEM's admittance at the cut horn's end node (the remainder's mass included), no fit:
    cubic splines through the grid (for checks in the frequency domain)."""
    from scipy.interpolate import CubicSpline

    r = bem(rad)
    hc = cut_horn(horn, rad.body_obj())
    net = brass.build(hc)
    length = hc.main.length_m
    m_rest = RHO * hc.main.inertance_len(length - net.extra_m, length)
    f = r["f_hz"]
    y = 1.0 / (r["z"] + 1j * 2 * np.pi * f * m_rest)
    re, im = CubicSpline(f, y.real), CubicSpline(f, y.imag)
    return lambda ff: re(np.asarray(ff)) + 1j * im(np.asarray(ff))


def old_end_admittance(net: brass.Network):
    """brass.py's bell: L || R at the end node (L the end correction 0.61 r plus the bore past
    the last node, R = rho c / S)."""
    s_end = math.pi * net.end_r_m**2
    l_bell = RHO * (0.61 * net.end_r_m + net.extra_m) / s_end
    r_bell = RHO * C / s_end
    return lambda f: 1 / r_bell + 1 / (1j * 2 * np.pi * np.asarray(f) * l_bell)


# --- the reference for the checks ------------------------------------------------------


def levine_schwinger(ka: float) -> tuple[float, float]:
    """|R| and l/a of the unflanged thin-walled pipe (Levine & Schwinger, Phys. Rev. 73, 383,
    1948, sec. II; the arctan on its continuous branch atan2(J1, -N1), their eq. VI.13)."""

    def s(t):
        return ka * np.sin(t)

    i1 = integrate.quad(lambda t: np.arctan2(sp.j1(s(t)), -sp.y1(s(t))) / s(t), 1e-12, np.pi / 2,
                        limit=200)[0]  # fmt: skip
    mag = math.exp(-(2 * ka / np.pi) * i1)
    i2 = integrate.quad(
        lambda t: np.log(np.pi * sp.j1(s(t)) * np.hypot(sp.j1(s(t)), sp.y1(s(t)))) / s(t),
        1e-12, np.pi / 2, limit=200,
    )[0]  # fmt: skip

    def g3(x):
        return -np.log(2 * sp.ive(1, x) * sp.kve(1, x)) / (x * np.sqrt(x * x + ka * ka))

    i3 = integrate.quad(g3, 1e-9, 50, limit=400)[0] + integrate.quad(g3, 50, np.inf)[0]
    return mag, (i2 + i3) / np.pi
