"""The reeds' time loops in Rust (docs/WOODWIND_PLAN.md, "The reeds in Rust", 2026-12-02).

``air.simulate`` (the single reed, with its optional vocal tract) and ``double_reed.simulate``
stay the references, unchanged: their bytes key the instruments' cached fits (the clarinet's
tuning, the trumpet's and tuba's, the oboe's design searches). This module builds the same grid
and constants with the references' own expressions, reading every module constant at call
time (scripts set them), runs circuitsim's ``single_reed_run`` / ``double_reed_run``
(``crates/circuitsim/src/woodwind.rs``), and radiates the holes' and the bell's flows as the
references do. ``tests/test_reed_rust.py`` checks both against the references (within 1e-9 of
each output's peak). The instruments pick the engine: ``clarinet.simulate`` and
``oboe_design.simulate`` take ``engine`` ("rust", the default ``ENGINE``, or "python").
"""

from __future__ import annotations

import json
import math

import numpy as np

from . import air
from . import double_reed as dr

ENGINE = "rust"


def check_engine(engine: str | None) -> str:
    engine = engine or ENGINE
    if engine not in ("rust", "python"):
        raise ValueError(f"engine {engine!r}: 'rust' or 'python'")
    return engine


def _tube(
    bore, A, reed_volume_m3: float = 0.0, viscous: bool = False, radiation: bool = True
) -> tuple[dict, dict]:
    """The bore, holes and bell as ``air.simulate`` builds them (``double_reed.simulate``'s
    are line for line the same, plus the reed's volume at the first node), ``A`` the module
    whose constants the reference reads (``air``, or ``double_reed``'s copies). Returns the
    Rust model's tube and the values the reeds need."""
    dt = 1.0 / A.FS_SIM
    dx = A.C * dt / A.COURANT
    n_cells = int(bore.length_m / dx)
    extra = bore.length_m - n_cells * dx
    nn = n_cells + 1
    x_node = np.arange(nn) * dx
    r_node = bore.radius(x_node)
    r_half = bore.radius(x_node[:-1] + dx / 2)
    s_node = math.pi * r_node**2
    s_half = math.pi * r_half**2
    vol = s_node * dx
    vol[0] /= 2
    vol[-1] /= 2
    if reed_volume_m3:
        vol[0] += reed_volume_m3
    nh = len(bore.hole_x_m)
    b = np.asarray(bore.hole_b_m)
    t = np.asarray(bore.hole_t_m)
    hole_s = math.pi * b * b
    pos = np.asarray(bore.hole_x_m) / dx
    j = np.floor(pos).astype(int)
    a = pos - j
    if np.any(j < 1) or np.any(j + 1 > n_cells - 1):
        raise ValueError(f"holes must sit inside the bore: {bore.hole_x_m}")
    w_hole = np.zeros((nn, nh))
    w_hole[j, np.arange(nh)] += 1 - a
    w_hole[j + 1, np.arange(nh)] += a
    vol += w_hole @ (hole_s * t)
    kp = dt * A.RHO * A.C * A.C / vol
    w_inj = kp[:, None] * w_hole
    l_in = A.RHO * (t + A.HOLE_INNER_CORR * b) / hole_s
    nk = len(A.LOSS_CORNERS_HZ)
    if viscous:
        r0_h, rk_h = A.hole_loss_terms(l_in, b)
        r_visc = r0_h + rk_h.sum(axis=0)
        km_h = [1 - math.exp(-2 * math.pi * fk * dt) for fk in A.LOSS_CORNERS_HZ]
    else:
        r_visc, rk_h, km_h = np.zeros(0), np.zeros((nk, 0)), []
    z_half = A.RHO * A.C / s_half
    scale = A.LOSS_REF_RADIUS_M / r_half
    alpha0, alpha_k = A.loss_terms()
    a0 = A.COURANT * alpha0 * dx * scale
    c0 = (1 - a0) / (1 + a0)
    c1 = A.COURANT / (z_half * (1 + a0))
    km = [1 - math.exp(-2 * math.pi * fk * dt) for fk in A.LOSS_CORNERS_HZ]
    c2 = 2 * A.COURANT * dx * alpha_k[:, None] * scale[None, :] / (1 + a0)[None, :]
    r_end = float(r_node[-1])
    s_end = math.pi * r_end**2
    l_bell = A.RHO * (0.61 * r_end + extra) / s_end
    r_bell = A.RHO * A.C / s_end
    beta = dt / (2 * l_bell)
    kpn = kp[-1]
    den_n = 1 + kpn * beta / 2 + kpn / r_bell
    tube = {
        "dt": dt, "nn": nn, "nh": nh, "nk": nk, "kp": kp.tolist(), "c0": c0.tolist(),
        "c1": c1.tolist(), "c2": c2.ravel().tolist(), "km": km,
        "hole_j": [int(v) for v in j],
        "hole_w0": [float(w_hole[jj, h]) for h, jj in enumerate(j)],
        "hole_w1": [float(w_hole[jj + 1, h]) for h, jj in enumerate(j)],
        "hole_inj0": [float(w_inj[jj, h]) for h, jj in enumerate(j)],
        "hole_inj1": [float(w_inj[jj + 1, h]) for h, jj in enumerate(j)],
        "l_in": l_in.tolist(), "hole_b": b.tolist(),
        "rho_outer": A.RHO * A.HOLE_OUTER_CORR, "loss_rho": A.HOLE_LOSS * A.RHO,
        "rho_c": A.RHO * A.C, "radiation": radiation, "viscous": viscous,
        "r_visc": np.atleast_1d(r_visc).tolist(), "rk_h": np.asarray(rk_h).ravel().tolist(),
        "km_h": km_h, "kpn": float(kpn), "beta": beta, "den_n": float(den_n), "r_bell": r_bell,
    }  # fmt: skip
    return tube, {"dt": dt, "dx": dx, "kp0": float(kp[0]), "alpha0": alpha0, "alpha_k": alpha_k}


def _tract_model(tract, dx: float, dt: float, alpha0: float, alpha_k) -> dict:
    """``air.simulate``'s airway constants."""
    from .tract import wall_area_m2, wall_constants

    A = air
    at = np.asarray(tract.area_m2)
    nt = at.size
    vol_t = at * dx
    vol_t[0] /= 2
    vol_t[-1] /= 2
    kpt = dt * A.RHO * A.C * A.C / vol_t
    at_half = 0.5 * (at[1:] + at[:-1])
    scale_t = A.LOSS_REF_RADIUS_M / np.sqrt(at_half / math.pi)
    a0_t = A.COURANT * alpha0 * dx * scale_t
    c0_t = (1 - a0_t) / (1 + a0_t)
    c1_t = A.COURANT / (A.RHO * A.C / at_half * (1 + a0_t))
    c2_t = 2 * A.COURANT * dx * alpha_k[:, None] * scale_t[None, :] / (1 + a0_t)[None, :]
    wm, wr, wk = wall_constants()
    return {
        "nt": nt, "kpt": kpt.tolist(), "c0": c0_t.tolist(), "c1": c1_t.tolist(),
        "c2": c2_t.ravel().tolist(), "wm": wm, "wr": wr, "wk": wk,
        "wall_a": wall_area_m2(tract).tolist(),
        "k_hold": 1 - math.exp(-2 * math.pi * tract.hold_hz * dt),
        "glottis_l": tract.glottis_l, "glottis_r": tract.glottis_r,
    }  # fmt: skip


def _radiate(bore, holes: np.ndarray, bell: np.ndarray, A) -> np.ndarray:
    """The references' radiated pressure from the holes' and the bell's flows."""
    n = bell.size
    dt = 1.0 / A.FS_SIM
    if A.LISTENER_M > 0:
        t_s = np.arange(n) * dt
        mid = bore.length_m / 2
        xs = list(bore.hole_x_m) + [bore.length_m]
        flows = [holes[:, k] for k in range(holes.shape[1])] + [bell]
        radiated = np.zeros(n)
        for xk, fk in zip(xs, flows, strict=True):
            r = math.hypot(A.LISTENER_M, xk - mid)
            dk = np.gradient(fk, dt)
            radiated += np.interp(t_s - r / A.C, t_s, dk, left=0.0) * (A.LISTENER_M / r)
        return radiated * (A.RHO / (4 * math.pi))
    return A.RHO / (4 * math.pi) * np.gradient(bell + holes.sum(axis=1), dt)


def _col(x, n: int) -> np.ndarray:
    return np.ascontiguousarray(np.broadcast_to(np.asarray(x, dtype=float), (n,)))


def simulate_single(bore, ctl, tract=None) -> dict[str, np.ndarray]:
    """``air.simulate`` in Rust: the same outputs."""
    import circuitsim

    A = air
    tube, v = _tube(bore, A, viscous=bool(A.HOLE_VISCOUS), radiation=bool(A.HOLE_RADIATION))
    w2 = (2 * math.pi * A.REED_F_HZ) ** 2
    w2_lay = A.LAY_STIFFNESS * w2
    model = {
        "tube": tube, "opening_m": A.REED_OPENING_M, "w2": w2,
        "mu": A.REED_CLOSING_PA / A.REED_OPENING_M / w2, "w2_lay": w2_lay,
        "g_lay": 2 * math.sqrt(w2_lay), "damping": A.REED_DAMPING_S,
        "gflow": A.REED_WIDTH_M * math.sqrt(2 / A.RHO), "h_curl": A.CURL_START * A.REED_OPENING_M,
        "visc": 12 * A.AIR_VISCOSITY * A.REED_CHANNEL_M / A.REED_WIDTH_M,
        "swept_m2": A.REED_SWEPT_M2,
        "h_roll": A.ROLL_START * A.REED_OPENING_M if A.REED_ROLL else 0.0,
        "roll": w2 * A.REED_OPENING_M * A.ROLL_GAIN if A.REED_ROLL else 0.0,
        "tract": None,
    }  # fmt: skip
    if tract is not None:
        model["tract"] = _tract_model(tract, v["dx"], v["dt"], v["alpha0"], v["alpha_k"])
    n = ctl.mouth_pa.size
    area = np.ascontiguousarray(np.asarray(ctl.hole_area_m2, dtype=float)).ravel()
    holes, bell, mp, reed, mouth = circuitsim.single_reed_run(
        json.dumps(model), _col(ctl.mouth_pa, n), _col(ctl.tongue, n), area
    )
    holes = holes.reshape(n, tube["nh"])
    out = {"radiated": _radiate(bore, holes, bell, A), "mouthpiece": mp, "reed": reed}
    if tract is not None:
        out["mouth"] = mouth
    return out


def simulate_double(bore, ctl, reed) -> dict[str, np.ndarray]:
    """``double_reed.simulate`` in Rust: the same outputs."""
    import circuitsim

    tube, _v = _tube(bore, dr, reed.volume_m3, viscous=bool(dr.HOLE_VISCOUS))
    n = ctl.mouth_pa.size
    f_fixed = dr.REED_F_HZ if reed.f_hz is None else reed.f_hz
    reed_hz = getattr(ctl, "reed_hz", None)
    f_r = np.full(n, f_fixed) if reed_hz is None else reed_hz
    w2_arr = (2 * math.pi * f_r) ** 2
    damping = dr.REED_DAMPING_S if reed.damping_s is None else reed.damping_s
    damp_ctl = getattr(ctl, "damping_s", None)
    smooth_ctl = getattr(ctl, "smooth_s", None)
    p_m_ctl = getattr(ctl, "p_m_pa", None)
    ks_ctl = getattr(ctl, "k_s_pa_m2", None)
    ks_arr = dr.K_S_PA_M2 if ks_ctl is None else np.asarray(ks_ctl, dtype=float)
    s0_arr = (np.full(n, reed.p_m_pa) if p_m_ctl is None else p_m_ctl) / ks_arr
    model = {
        "tube": tube, "k_s": dr.K_S_PA_M2, "contact": dr.CONTACT_STIFFNESS,
        "inv_sc2": dr.C_P / (dr.S_C_M2 * dr.S_C_M2), "recovery_floor": dr.RECOVERY_FLOOR,
        "swept_length_m": dr.SWEPT_LENGTH_M, "rho": dr.RHO,
    }  # fmt: skip
    if dr.SIDE_SHARE > 0:  # the measured closure (absent: off, the old model's JSON)
        model["side_share"] = dr.SIDE_SHARE
        model["side_stiffness"] = dr.SIDE_STIFFNESS
    area = np.ascontiguousarray(np.asarray(ctl.hole_area_m2, dtype=float)).ravel()
    holes, bell, mp, s, q = circuitsim.double_reed_run(
        json.dumps(model),
        _col(ctl.mouth_pa, n),
        _col(ctl.tongue, n),
        area,
        _col(w2_arr, n),
        _col(s0_arr, n),
        _col(damping if damp_ctl is None else damp_ctl, n),
        _col(dr.SMOOTH_S if smooth_ctl is None else smooth_ctl, n),
        None if ks_ctl is None else _col(ks_arr, n),
    )
    holes = holes.reshape(n, tube["nh"])
    return {"radiated": _radiate(bore, holes, bell, dr), "mouthpiece": mp, "reed": s, "flow": q}
