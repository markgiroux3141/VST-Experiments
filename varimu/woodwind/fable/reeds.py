"""Claude Fable 5.2's tools for the reeds' attacks (docs/fable/HANDOFF_REEDS.md, 2026-12-02;
results in docs/fable/REEDS_FINDINGS.md).

Nothing here is imported by the instruments. Three things:

- ``tube_impedance``: the engines' own grid (``air.simulate`` / ``double_reed.simulate``)
  solved in the Laplace domain at any complex frequency, for either instrument, with the
  holes' viscous loss as an option (``air.hole_loss_terms``) and extra series resistance per
  cell (a reed channel's friction);
- the **linear stability analysis** (LSA) of a reed on that tube: the reed's linearized
  admittance Y(s) at its static equilibrium under a mouth pressure, and the roots of
  Z(s) Y(s) = 1 near each resonance (each mode's growth rate in dB/s and its frequency at
  the start of a note: which regime the oscillation finds first);
- ``run_double``: ``reed_rust.simulate_double`` with the tube and the reed model open to
  edits (hole viscous loss, a loss per cell), so a hypothesis runs at the Rust engine's speed
  without touching ``double_reed.py``.

Signs: Z = p / q at the reed's node, q the flow into the bore; Y = dq / dp of the reed's
flow at fixed mouth pressure. A mode grows when its root of Z Y = 1 has Re(s) > 0.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from types import SimpleNamespace

import numpy as np

from .. import air
from .. import double_reed as dr

# --- the tube at a complex frequency ---------------------------------------------------------


def tube_impedance(
    bore: air.Bore,
    hole_area_m2: np.ndarray,
    s: np.ndarray,
    reed_volume_m3: float = 0.0,
    hole_viscous: float = 0.0,
    cell_r: np.ndarray | None = None,
    wall_scale: float = 1.0,
) -> np.ndarray:
    """The input impedance (Pa s / m^3) at the reed's node for complex frequencies ``s``
    (1/s; j 2 pi f on the axis), the holes open by ``hole_area_m2`` (one area per hole).

    The engines' discretization in space (nodes' volumes with the closed chimneys and the
    reed's lump, the cells' masses and wall losses, each hole a mass into its radiation, the
    bell's load), continuous in time, linear (the holes' jet loss left out).
    ``hole_viscous``: ``air.HOLE_VISCOUS``'s factor (0: ``double_reed.py``'s holes).
    ``cell_r``: extra series resistance per cell (Pa s / m^3). ``wall_scale``: x the walls'
    visco-thermal loss."""
    s = np.atleast_1d(np.asarray(s, dtype=complex))
    dt = 1.0 / air.FS_SIM
    dx = air.C * dt / air.COURANT
    n_cells = int(bore.length_m / dx)
    extra = bore.length_m - n_cells * dx
    nn = n_cells + 1
    x_node = np.arange(nn) * dx
    r_node = bore.radius(x_node)
    r_half = bore.radius(x_node[:-1] + dx / 2)
    s_node, s_half = math.pi * r_node**2, math.pi * r_half**2
    vol = s_node * dx
    vol[0] /= 2
    vol[-1] /= 2
    vol[0] += reed_volume_m3
    b = np.asarray(bore.hole_b_m)
    t = np.asarray(bore.hole_t_m)
    hole_s = math.pi * b * b
    pos = np.asarray(bore.hole_x_m) / dx
    j = np.floor(pos).astype(int)
    a = pos - j
    np.add.at(vol, j, (1 - a) * hole_s * t)
    np.add.at(vol, j + 1, a * hole_s * t)
    mass = air.RHO * dx / s_half
    scale = air.LOSS_REF_RADIUS_M / r_half
    alpha0, alpha_k = air.loss_terms()
    corners = [2 * math.pi * fk for fk in air.LOSS_CORNERS_HZ]
    hp = sum(ak * s / (s + wk) for ak, wk in zip(alpha_k, corners, strict=True))
    z_cell = s[None, :] * mass[:, None] + wall_scale * 2 * air.C * (scale * mass)[:, None] * (
        alpha0 + hp
    )
    if cell_r is not None:
        z_cell = z_cell + np.asarray(cell_r)[:, None]
    y_cell = 1 / z_cell
    diag = s[None, :] * (vol / (air.RHO * air.C**2))[:, None]
    diag[:-1] += y_cell
    diag[1:] += y_cell
    r_end = float(r_node[-1])
    s_end = math.pi * r_end**2
    l_bell = air.RHO * (0.61 * r_end + extra) / s_end
    diag[-1] += s_end / (air.RHO * air.C) + 1 / (s * l_bell)
    off = -y_cell
    l_in = air.RHO * (t + air.HOLE_INNER_CORR * b) / hole_s
    if hole_viscous:
        r0_h, rk_h = air.hole_loss_terms(l_in, b, hole_viscous)
    area = np.asarray(hole_area_m2, dtype=float)
    for h in range(b.size):
        ah = area[h]
        if ah <= 1e-12:
            continue
        l_out = air.RHO * air.HOLE_OUTER_CORR * b[h] / ah
        z_out = 1 / (ah / (air.RHO * air.C) + 1 / (s * l_out))
        z_h = s * l_in[h] + z_out
        if hole_viscous:
            z_h = z_h + r0_h[h] + sum(rk_h[k, h] * s / (s + wk) for k, wk in enumerate(corners))
        y_h = 1 / z_h
        jj, aa = j[h], a[h]
        diag[jj] += (1 - aa) ** 2 * y_h
        diag[jj + 1] += aa * aa * y_h
        off[jj] = off[jj] + (1 - aa) * aa * y_h
    eff = diag[-1]
    for k in range(nn - 2, -1, -1):
        eff = diag[k] - off[k] ** 2 / eff
    return 1 / eff


def peaks(freqs_hz: np.ndarray, z: np.ndarray, floor: float = 0.03) -> list[tuple[float, float]]:
    """(Hz, |Z|) of the local maxima of |Z| at least ``floor`` x the largest, refined by a
    parabola in log |Z|."""
    m = np.abs(z)
    k = np.flatnonzero((m[1:-1] > m[:-2]) & (m[1:-1] >= m[2:])) + 1
    k = k[m[k] >= floor * m.max()]
    out = []
    lm = np.log(m)
    for i in k:
        den = lm[i - 1] - 2 * lm[i] + lm[i + 1]
        o = 0.0 if den == 0 else float(np.clip(0.5 * (lm[i - 1] - lm[i + 1]) / den, -1, 1))
        f = freqs_hz[i] + o * (
            freqs_hz[i + 1] - freqs_hz[i] if o >= 0 else freqs_hz[i] - freqs_hz[i - 1]
        )
        out.append((float(f), float(math.exp(lm[i] - 0.25 * (lm[i - 1] - lm[i + 1]) * o))))
    return out


# --- the reeds, linearized ---------------------------------------------------------------------


@dataclass(frozen=True)
class DoubleReedPoint:
    """The double reed (``double_reed.simulate``'s laws) at a mouth pressure: its static
    equilibrium and its admittance."""

    mouth_pa: float
    p_m_pa: float  # the beating pressure with the lips on (S0 = p_M / k_s)
    f_hz: float
    damping_s: float
    smooth: float = dr.SMOOTH_S
    c_p: float = dr.C_P
    swept_m: float = 0.0  # the blades' swept length (double_reed.SWEPT_LENGTH_M)
    channel_r: float = 0.0  # a series resistance between the slit and the bore (Pa s / m^3)

    def static(self) -> dict[str, float]:
        """The open reed's equilibrium (the bore's DC pressure taken as 0): S, the flow
        area se, the flow q, the constriction's pressure difference."""
        s0 = self.p_m_pa / dr.K_S_PA_M2
        a = self.smooth * s0
        cp_sc2 = self.c_p / dr.S_C_M2**2
        d = self.mouth_pa
        big_s = s0
        for _ in range(400):
            se = big_s * big_s / (big_s + a) if big_s > 0 else 0.0
            r = max(1 - cp_sc2 * se * se, dr.RECOVERY_FLOOR)
            new = s0 - d / (dr.K_S_PA_M2 * r)
            if abs(new - big_s) < 1e-16:
                big_s = new
                break
            big_s = 0.5 * (big_s + new)
        big_s = max(big_s, 0.0)
        se = big_s * big_s / (big_s + a) if big_s > 0 else 0.0
        r = max(1 - cp_sc2 * se * se, dr.RECOVERY_FLOOR)
        q = se * math.sqrt(2 * d / (air.RHO * r)) if se > 0 else 0.0
        return {"S": big_s, "se": se, "r": r, "q": q, "dpc": d / r, "s0": s0}

    def admittance(self, s: np.ndarray) -> np.ndarray:
        """dq / dp at the bore's node (fixed mouth pressure) at complex frequencies s."""
        s = np.asarray(s, dtype=complex)
        st = self.static()
        big_s, se, r, q, s0 = st["S"], st["se"], st["r"], st["q"], st["s0"]
        if se <= 0:
            return np.zeros_like(s)
        d = self.mouth_pa
        a = self.smooth * s0
        cp_sc2 = self.c_p / dr.S_C_M2**2
        se_s = big_s * (big_s + 2 * a) / (big_s + a) ** 2
        floor = r <= dr.RECOVERY_FLOOR + 1e-15
        # q = se sqrt(2 d / (rho r)), r = 1 - cp se^2 / Sc^2 (or the floor, constant)
        q_se = math.sqrt(2 * d / air.RHO) * (r**-0.5 if floor else r**-1.5)
        r_se = 0.0 if floor else -2 * cp_sc2 * se
        q_s = q_se * se_s
        q_d = q / (2 * d)
        w2 = (2 * math.pi * self.f_hz) ** 2
        big_b = -d * r_se * se_s / (r * r)  # d(dpc) / dS
        den = s * s + self.damping_s * s + w2 * (1 + big_b / dr.K_S_PA_M2)
        ds_dp = (w2 / (dr.K_S_PA_M2 * r)) / den  # dS / dp_bore (through dDelta = -dp)
        y = -q_d + q_s * ds_dp - self.swept_m * s * ds_dp
        if self.channel_r:
            y = y / (1 - self.channel_r * y)
        return y


@dataclass(frozen=True)
class SingleReedPoint:
    """The single reed (``air.simulate``'s) at a mouth pressure."""

    mouth_pa: float
    p_m_pa: float = air.REED_CLOSING_PA
    opening_m: float = air.REED_OPENING_M
    width_m: float = air.REED_WIDTH_M
    f_hz: float = air.REED_F_HZ
    damping_s: float = air.REED_DAMPING_S
    swept_m2: float = 0.0

    def static(self) -> dict[str, float]:
        h = self.opening_m * max(1 - self.mouth_pa / self.p_m_pa, 0.0)
        q = self.width_m * h * math.sqrt(2 * self.mouth_pa / air.RHO)
        return {"h": h, "q": q}

    def admittance(self, s: np.ndarray) -> np.ndarray:
        s = np.asarray(s, dtype=complex)
        st = self.static()
        if st["h"] <= 0:
            return np.zeros_like(s)
        d = self.mouth_pa
        w2 = (2 * math.pi * self.f_hz) ** 2
        mu = self.p_m_pa / self.opening_m / w2
        dx_dp = 1 / (mu * (s * s + self.damping_s * s + w2))
        q_h = self.width_m * math.sqrt(2 * d / air.RHO)
        return -st["q"] / (2 * d) + q_h * dx_dp - self.swept_m2 * s * dx_dp


@dataclass
class Mode:
    f_tube_hz: float  # the passive resonance
    z_peak: float
    f_hz: float  # the coupled mode's frequency
    growth_db_s: float  # 20 log10(e) Re(s)
    q_tube: float = float("nan")


def modes(z_of_s, reed, f_lo: float, f_hi: float, n_grid: int = 1500, y_up=None) -> list[Mode]:
    """Each tube resonance in [f_lo, f_hi] with the reed on it: the root of Z(s) Y(s) = 1
    continued from the passive resonance (the reed's admittance turned on in steps).
    ``z_of_s(s) -> Z``; ``reed.admittance(s) -> Y``; ``y_up(s)``: an upstream impedance in
    series with the reed (a vocal tract seen from the reed: Y -> Y / (1 + Z_up Y) ... passed
    as a function returning Z_up), None: an ideal pressure source."""
    f = np.geomspace(f_lo, f_hi, n_grid)
    z = z_of_s(2j * math.pi * f)
    out = []

    def y_reed(s):
        y = reed.admittance(s)
        if y_up is not None:
            y = y / (1 - y_up(s) * y)  # the pressure difference loses Z_up q
        return y

    for fp, zp in peaks(f, z):
        # The passive pole: 1 / Z(s) = 0 near j w_p.
        s = complex(-2 * math.pi * fp / 60, 2 * math.pi * fp)
        ok = True
        for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
            for _ in range(40):
                h = 1e-4 * abs(s)
                f0 = 1 / z_of_s(np.array([s]))[0] - frac * y_reed(np.array([s]))[0]
                f1 = 1 / z_of_s(np.array([s + h]))[0] - frac * y_reed(np.array([s + h]))[0]
                step = f0 * h / (f1 - f0)
                if abs(step) > 0.2 * abs(s):
                    step *= 0.2 * abs(s) / abs(step)
                s -= step
                if abs(step) < 1e-9 * abs(s):
                    break
            else:
                ok = False
            if frac == 0.0:
                q_tube = abs(s.imag / (2 * s.real)) if s.real != 0 else float("inf")
        if ok:
            out.append(Mode(fp, zp, s.imag / (2 * math.pi), 20 / math.log(10) * s.real, q_tube))
    return out


# --- the oboe ----------------------------------------------------------------------------------


def oboe_areas(geo, midi: int) -> np.ndarray:
    """Each hole's open area for a chart fingering of an ``oboe_design.Oboe``."""
    keys = geo.keys()
    pressed = keys.fingering(midi)[None, :]
    h = dr.hole_heights(keys, pressed)
    return dr.hole_area(h, np.asarray(geo.hole_b_m))[0]


def oboe_point(
    geo, midi: int, vel: float, mouth_pa: float | None = None, **over
) -> DoubleReedPoint:
    """The main oboe's reed for a note at a velocity, at its steady breath (or ``mouth_pa``)."""
    kw = dict(
        mouth_pa=geo.breath_at(midi, vel) if mouth_pa is None else mouth_pa,
        p_m_pa=geo.lip_pressure_at(midi, vel),
        f_hz=geo.embouchure_at(midi, vel),
        damping_s=geo.damping_at(midi, vel),
        smooth=geo.smoothing_at(midi, vel),
    )
    kw.update(over)
    return DoubleReedPoint(**kw)


def oboe_modes(
    geo, midi: int, vel: float, f_hi: float = 3000.0, tube_kw: dict | None = None, **over
):
    bore = geo.bore()
    area = oboe_areas(geo, midi)
    tube_kw = {"hole_viscous": dr.HOLE_VISCOUS} | (tube_kw or {})

    def z_of_s(s):
        return tube_impedance(bore, area, s, geo.reed_volume_m3, **tube_kw)

    return modes(z_of_s, oboe_point(geo, midi, vel, **over), 0.6 * air.hz(midi), f_hi)


# --- the Rust double reed, open to edits -----------------------------------------------------


def run_double(
    geo,
    ctl,
    hole_viscous: float | None = None,
    wall_scale: float = 1.0,
    model_edit: dict | None = None,
    smooth: float | None = None,
) -> dict[str, np.ndarray]:
    """``oboe_design.simulate``'s Rust run with options the reference lacks:
    ``hole_viscous`` (``air.HOLE_VISCOUS``'s factor on the open chimneys, None: the engine's
    ``double_reed.HOLE_VISCOUS``; through the Rust
    tube's own viscous branch), ``wall_scale`` (x the walls' loss), ``model_edit`` (keys of
    the Rust model: k_s, contact, inv_sc2, recovery_floor, swept_length_m)."""
    import circuitsim

    from .. import reed_rust

    hole_viscous = dr.HOLE_VISCOUS if hole_viscous is None else hole_viscous
    reed = geo.reed()
    bore = geo.bore()
    ns = SimpleNamespace(**{k: getattr(dr, k) for k in dir(dr) if k.isupper()})
    ns.hole_loss_terms = lambda l_in, b: air.hole_loss_terms(l_in, b, hole_viscous)
    if wall_scale != 1.0:
        a0, ak = air.loss_terms()
        ns.loss_terms = lambda: (wall_scale * a0, wall_scale * ak)
    else:
        ns.loss_terms = air.loss_terms
    tube, _v = reed_rust._tube(bore, ns, reed.volume_m3, viscous=bool(hole_viscous))
    n = ctl.mouth_pa.size
    f_fixed = dr.REED_F_HZ if reed.f_hz is None else reed.f_hz
    reed_hz = getattr(ctl, "reed_hz", None)
    f_r = np.full(n, f_fixed) if reed_hz is None else reed_hz
    w2_arr = (2 * math.pi * f_r) ** 2
    damping = dr.REED_DAMPING_S if reed.damping_s is None else reed.damping_s
    damp_ctl = getattr(ctl, "damping_s", None)
    smooth_ctl = getattr(ctl, "smooth_s", None)
    p_m_ctl = getattr(ctl, "p_m_pa", None)
    s0_arr = np.full(n, reed.s0_m2) if p_m_ctl is None else p_m_ctl / dr.K_S_PA_M2
    own_smooth = geo.smooth_s if geo.smooth_s is not None else dr.SMOOTH_S
    if smooth is not None:
        own_smooth = smooth
    model = {
        "tube": tube, "k_s": dr.K_S_PA_M2, "contact": dr.CONTACT_STIFFNESS,
        "inv_sc2": dr.C_P / (dr.S_C_M2 * dr.S_C_M2), "recovery_floor": dr.RECOVERY_FLOOR,
        "swept_length_m": dr.SWEPT_LENGTH_M, "rho": dr.RHO,
    }  # fmt: skip
    model.update(model_edit or {})
    col = reed_rust._col
    area = np.ascontiguousarray(np.asarray(ctl.hole_area_m2, dtype=float)).ravel()
    holes, bell, mp, s, q = circuitsim.double_reed_run(
        json.dumps(model), col(ctl.mouth_pa, n), col(ctl.tongue, n), area, col(w2_arr, n),
        col(s0_arr, n), col(damping if damp_ctl is None else damp_ctl, n),
        col(own_smooth if smooth_ctl is None else smooth_ctl, n),
    )  # fmt: skip
    holes = holes.reshape(n, tube["nh"])
    return {
        "radiated": reed_rust._radiate(bore, holes, bell, dr), "mouthpiece": mp, "reed": s,
        "flow": q,
    }  # fmt: skip


# --- measures of an attack -----------------------------------------------------------------


def harmonic_envelopes(
    x: np.ndarray, fs: float, f0: float, n_harm: int = 8, win_s: float = 0.02, hop_s: float = 0.005
) -> tuple[np.ndarray, np.ndarray]:
    """(t, amplitude per frame and harmonic of f0), Hann-windowed heterodyne."""
    w = int(win_s * fs)
    hop = int(hop_s * fs)
    tw = np.arange(w) / fs
    win = np.hanning(w)
    basis = np.exp(-2j * np.pi * np.outer(np.arange(1, n_harm + 1) * f0, tw)) * win
    ts, rows = [], []
    for st in range(0, x.size - w, hop):
        rows.append(2 * np.abs(basis @ x[st : st + w]) / win.sum())
        ts.append((st + w / 2) / fs)
    return np.array(ts), np.array(rows)


def yin_fast(
    x: np.ndarray,
    fs: float,
    fmin: float = 100.0,
    fmax: float = 1000.0,
    frame_s: float = 0.02,
    hop_s: float = 0.002,
    thresh: float = 0.15,
    t0: float = 0.0,
    t1: float | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """``air.yin_track``'s (t, f0) with the difference function from one correlation per
    frame (the same algorithm and picks; ~50x faster), over frames centred in [t0, t1)."""
    w = int(frame_s * fs)
    hop = int(hop_s * fs)
    lmax = int(fs / fmin)
    lmin = int(fs / fmax)
    ts, fs_out = [], []
    lags = np.arange(1, lmax + 1)
    for s in range(0, x.size - w - lmax, hop):
        tc = (s + w / 2) / fs
        if tc < t0 or (t1 is not None and tc >= t1):
            continue
        fr = x[s : s + w + lmax]
        a = fr[:w]
        cs = np.concatenate([[0.0], np.cumsum(fr * fr)])
        e = cs[w : w + lmax + 1] - cs[: lmax + 1]
        d = e[0] + e - 2 * np.correlate(fr, a, "valid")
        d = np.maximum(d, 0.0)
        cm = d[1:] * lags / np.maximum(np.cumsum(d[1:]), 1e-30)
        cm = np.concatenate([[1.0], cm])
        cand = np.flatnonzero(cm[lmin:] < thresh)
        f0 = float("nan")
        if cand.size:
            t = lmin + cand[0]
            while t + 1 < cm.size and cm[t + 1] < cm[t]:
                t += 1
            if 1 <= t < cm.size - 1:
                den = cm[t - 1] - 2 * cm[t] + cm[t + 1]
                t = t + (0.5 * (cm[t - 1] - cm[t + 1]) / den if den != 0 else 0.0)
            f0 = fs / t
        ts.append(tc)
        fs_out.append(f0)
    return np.array(ts), np.array(fs_out)


def settle(mp: np.ndarray, fs: float, midi: int, t_key: float, t_end: float) -> dict:
    """``scripts/reed_phrases.py``'s measures for one note (the same YIN settings)."""
    f_et = air.hz(midi)
    t, f = yin_fast(
        mp, fs, fmin=0.4 * f_et, fmax=3.2 * f_et, frame_s=0.012, hop_s=0.001,
        t0=t_key - 0.002, t1=t_end + 0.002,
    )  # fmt: skip
    sel = (t >= t_key) & (t < t_end)
    tt, ff = t[sel], f[sel]
    n = ff.size
    tail = ff[int(0.6 * n) :]
    if not np.any(np.isfinite(tail)):
        return {"result": "silent"}
    steady = float(np.nanmedian(tail))
    c = 1200 * math.log2(steady / f_et)
    target = steady if abs(c) <= 60 else f_et
    off = np.full(n, np.inf)
    ok = np.isfinite(ff)
    off[ok] = np.abs(1200 * np.log2(ff[ok] / target))
    good = off < 30
    st, run = float("nan"), 0
    for i, g in enumerate(good):
        run = run + 1 if g else 0
        if run >= 20:
            st = 1000 * (tt[i - 19] - t_key)
            break
    stop = int(st) if math.isfinite(st) else n
    res = "wrong" if abs(c) > 60 else ("late" if not math.isfinite(st) or st > 50 else "ok")
    return {
        "cents": round(c, 1), "settle_ms": round(st, 1),
        "wrong_ms": int(np.sum(ok[:stop] & (off[:stop] > 150))), "result": res,
    }  # fmt: skip
