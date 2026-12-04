"""The oboe's radiation in depth (docs/OBOE_RADIATION_HANDOFF.md), step by step.

    uv run --extra fast --extra listen python scripts/oboe_radiation.py r1 [--notes G4 F#4 A4 C5]
        -> reports/woodwind/oboe_radiation/r1.json, r1.png

``r1`` (step 1, the path alone): the engine's own grid (``double_reed.simulate``'s nodes, cells,
wall losses, holes with their inner masses and radiation loads, the bell's load; the reed's lump
at the first node), solved in the frequency domain for a unit flow into the reed's node: every
node's pressure, each open hole's flow, the bell's flow, and the radiated pressure at a listener
as the references sum it (each source a monopole, rho / (4 pi r) dQ/dt from its own distance and
delay). The transfer from the pressure at the bore's beginning (``od.X_UPPER``) to the radiated
pressure, at the note's harmonics, against the time-domain run's (the Python reference with a
probe there): with the holes' jet loss as played, and without it (``HOLE_LOSS`` 0, linear holes).
Nothing in the engine changes.
"""

from __future__ import annotations

import argparse
import inspect
import json
import math
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.woodwind import air  # noqa: E402
from varimu.woodwind import double_reed as dr  # noqa: E402
from varimu.woodwind import oboe as ob  # noqa: E402
from varimu.woodwind import oboe_design as od  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "oboe_radiation"
FS = air.FS_SIM
DYN = {"pp": 0.0, "mp": 1 / 3, "mf": 2 / 3, "f": 0.85, "ff": 1.0}
HOLD = (0.5, 1.0)  # the stretch of a held note analysed (s)


# --- the tube in the frequency domain, with its outputs ------------------------------------------


def tube_solution(geo, hole_area_m2: np.ndarray, freqs_hz: np.ndarray) -> dict:
    """The engine's grid driven by a unit flow (1 m^3/s) into the reed's node at each frequency:
    'p' every node's pressure (nodes x freqs), 'u_holes' each hole's flow (holes x freqs, 0 when
    shut), 'u_bell' the bell's, 'x_node', 'x_src' (the holes' places, then the bell's), linear
    (the holes' jet loss left out). ``oboe_design.input_impedance``'s system, solved in full."""
    bore = geo.bore()
    dt = 1.0 / air.FS_SIM
    dx = air.C * dt / dr.COURANT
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
    vol[0] += geo.reed_volume_m3
    b = np.asarray(bore.hole_b_m)
    t = np.asarray(bore.hole_t_m)
    hole_s = math.pi * b * b
    pos = np.asarray(bore.hole_x_m) / dx
    j = np.floor(pos).astype(int)
    a = pos - j
    np.add.at(vol, j, (1 - a) * hole_s * t)
    np.add.at(vol, j + 1, a * hole_s * t)
    w = 2 * math.pi * np.asarray(freqs_hz, dtype=float)
    rho, c = dr.RHO, dr.C
    mass = rho * dx / s_half
    scale = dr.LOSS_REF_RADIUS_M / r_half
    alpha0, alpha_k = dr.loss_terms()
    hp = sum(
        ak * (1j * w) / (1j * w + 2 * math.pi * fk)
        for ak, fk in zip(alpha_k, dr.LOSS_CORNERS_HZ, strict=True)
    )
    z_cell = 1j * w[None, :] * mass[:, None] + 2 * c * (scale * mass)[:, None] * (alpha0 + hp)
    y_cell = 1 / z_cell
    nf = w.size
    # The nodal admittance matrix, tridiagonal (each hole couples only its two nodes).
    d = (1j * w[None, :] * (vol / (rho * c * c))[:, None]).astype(complex)
    d[:-1] += y_cell
    d[1:] += y_cell
    o = -y_cell.copy()
    r_end = float(r_node[-1])
    s_end = math.pi * r_end**2
    l_bell = rho * (0.61 * r_end + extra) / s_end
    y_bell = 1 / (rho * c / s_end) + 1 / (1j * w * l_bell)
    d[-1] += y_bell
    l_in = rho * (t + dr.HOLE_INNER_CORR * b) / hole_s
    visc = dr.HOLE_VISCOUS if geo.hole_viscous is None else geo.hole_viscous
    if visc:
        r0_h, rk_h = dr.hole_loss_terms(l_in, b, visc)
    y_h = np.zeros((b.size, nf), dtype=complex)
    for h in range(b.size):
        ah = float(hole_area_m2[h])
        if ah <= 1e-12:
            continue
        l_out = rho * dr.HOLE_OUTER_CORR * b[h] / ah
        z_out = 1 / (ah / (rho * c) + 1 / (1j * w * l_out))
        z_in = 1j * w * l_in[h]
        if visc:
            z_in = (
                z_in
                + r0_h[h]
                + sum(
                    rk_h[k][h] * (1j * w) / (1j * w + 2 * math.pi * fk)
                    for k, fk in enumerate(dr.LOSS_CORNERS_HZ)
                )
            )
        y_h[h] = 1 / (z_in + z_out)
        d[j[h]] += (1 - a[h]) ** 2 * y_h[h]
        d[j[h] + 1] += a[h] ** 2 * y_h[h]
        o[j[h]] += (1 - a[h]) * a[h] * y_h[h]
    # Thomas' algorithm on the symmetric tridiagonal system, a unit flow into node 0.
    rhs = np.zeros((nn, nf), dtype=complex)
    rhs[0] = 1.0
    cp = np.zeros((nn - 1, nf), dtype=complex)
    dp = np.zeros((nn, nf), dtype=complex)
    cp[0] = o[0] / d[0]
    dp[0] = rhs[0] / d[0]
    for k in range(1, nn):
        den = d[k] - (o[k - 1] * cp[k - 1])
        if k < nn - 1:
            cp[k] = o[k] / den
        dp[k] = (rhs[k] - o[k - 1] * dp[k - 1]) / den
    p = np.zeros((nn, nf), dtype=complex)
    p[-1] = dp[-1]
    for k in range(nn - 2, -1, -1):
        p[k] = dp[k] - cp[k] * p[k + 1]
    p_hole = (1 - a)[:, None] * p[j] + a[:, None] * p[j + 1]
    u_holes = y_h * p_hole
    u_bell = y_bell * p[-1]
    return {
        "p": p, "u_holes": u_holes, "u_bell": u_bell, "x_node": x_node,
        "x_src": np.append(np.asarray(bore.hole_x_m), bore.length_m), "length_m": bore.length_m,
    }  # fmt: skip


def monopole_sum(sol: dict, freqs_hz: np.ndarray, listener_xy) -> np.ndarray:
    """The radiated pressure at a listener (x along the bore from the reed's tip, y off its axis;
    m) as the references sum it: each source rho / (4 pi r) j w Q e^(-j w r / c)."""
    w = 2 * math.pi * np.asarray(freqs_hz, dtype=float)
    q = np.vstack([sol["u_holes"], sol["u_bell"][None, :]])
    lx, ly = listener_xy
    r = np.hypot(lx - sol["x_src"], ly)
    ph = np.exp(-1j * w[None, :] * r[:, None] / dr.C)
    return (dr.RHO / (4 * math.pi)) * (1j * w[None, :] * q * ph / r[:, None]).sum(axis=0)


def abeam(sol: dict) -> tuple[float, float]:
    """The references' listener: ``LISTENER_M`` abeam the bore's middle."""
    return sol["length_m"] / 2, dr.LISTENER_M


def node_pressure(sol: dict, x_m: float) -> np.ndarray:
    k = int(round(x_m / (sol["x_node"][1] - sol["x_node"][0])))
    return sol["p"][k]


# --- the time-domain runs ------------------------------------------------------------------------


def _probing_simulate(x_m: float, overrides: dict):
    """``double_reed.simulate`` recording the pressure at the node nearest ``x_m`` ('probe') and
    the holes' and bell's flows ('holes', 'bell'), module constants overridden (the source
    patched in a namespace of its own; the module untouched)."""
    nl = chr(10)
    src = inspect.getsource(dr.simulate)
    a = "    out_q = np.zeros(n)"
    b = "        out_q[i] = qr"
    c = '    return {"radiated": radiated, "mouthpiece": out_mp, "reed": out_s, "flow": out_q}'
    assert a in src and b in src and c in src
    src = src.replace(
        a, a + nl + "    out_probe = np.zeros(n)" + nl + f"    k_probe = int(round({x_m!r} / dx))"
    )
    src = src.replace(b, b + nl + "        out_probe[i] = p[k_probe]")
    src = src.replace(c, c[:-1] + ', "probe": out_probe, "holes": u_hist, "bell": bell_hist}')
    ns = dict(vars(dr)) | overrides
    exec(compile(src, "<probing simulate>", "exec"), ns)
    return ns["simulate"]


def held(note: str, dyn: str, seconds: float = 1.25):
    geo = od.main_oboe()
    m = ob.midi_of(note)
    ev = [air.Event(0.05, m, True, DYN[dyn]), air.Event(seconds - 0.2, m, False)]
    ctl = od.perform(geo, ev, seconds, seed=1)
    return geo, m, ctl


def run_probe(note: str, dyn: str, overrides: dict | None = None) -> dict:
    geo, m, ctl = held(note, dyn)
    keep = dr.SMOOTH_S
    if geo.smooth_s is not None:
        dr.SMOOTH_S = geo.smooth_s
    try:
        ov = dict(overrides or {})
        if geo.smooth_s is not None:
            ov.setdefault("SMOOTH_S", geo.smooth_s)
        out = _probing_simulate(od.X_UPPER, ov)(geo.bore(), ctl, geo.reed())
    finally:
        dr.SMOOTH_S = keep
    i0 = int(HOLD[0] * FS)
    return out | {"geo": geo, "midi": m, "area": np.asarray(ctl.hole_area_m2)[i0]}


def harmonic_phasors(x: np.ndarray, f0_hz: float, n_h: int) -> np.ndarray:
    """Complex amplitudes at k f0 (k = 1..n_h) of a held stretch, by least squares on a
    Hann-windowed stretch at the measured f0 (sharper than a bin lookup, phase kept)."""
    n = x.size
    tt = np.arange(n) / FS
    win = np.hanning(n)
    out = np.zeros(n_h, dtype=complex)
    for k in range(1, n_h + 1):
        e = np.exp(-2j * math.pi * k * f0_hz * tt)
        out[k - 1] = 2 * np.sum(win * x * e) / np.sum(win)
    return out


def measured_f0(x: np.ndarray, guess_hz: float) -> float:
    """The held stretch's fundamental: the peak of a zero-padded spectrum near the guess,
    refined over the first few harmonics."""
    n = x.size
    spec = np.abs(np.fft.rfft(np.hanning(n) * (x - x.mean()), 16 * n))
    f = np.fft.rfftfreq(16 * n, 1 / FS)
    best = []
    for k in (1, 2, 3):
        sel = (f > k * guess_hz * 0.94) & (f < k * guess_hz * 1.06)
        best.append(f[sel][np.argmax(spec[sel])] / k)
    return float(np.median(best))


def _r(v, nd: int = 1) -> list[float]:
    return [round(float(x), nd) for x in v]


def _r1_job(args) -> dict:
    note, dyn, n_h, linear = args
    out = run_probe(note, dyn, {"HOLE_LOSS": 0.0} if linear else None)
    i0, i1 = int(HOLD[0] * FS), int(HOLD[1] * FS)
    f0 = measured_f0(out["probe"][i0:i1], air.hz(out["midi"]))
    fk = f0 * np.arange(1, n_h + 1)
    hp = harmonic_phasors(out["probe"][i0:i1], f0, n_h)
    hr = harmonic_phasors(out["radiated"][i0:i1], f0, n_h)
    sol = tube_solution(out["geo"], out["area"], fk)
    fd = monopole_sum(sol, fk, abeam(sol)) / node_pressure(sol, od.X_UPPER)
    td = hr / hp
    hb = harmonic_phasors(out["bell"][i0:i1], f0, n_h)
    hh = np.array([harmonic_phasors(u[i0:i1], f0, n_h) for u in out["holes"].T])
    # the flows' share: the bell's against the holes' summed powers (the time domain's, then the
    # frequency domain's), dB
    pow_h_td = np.sum(np.abs(hh) ** 2, axis=0)
    pow_h_fd = np.sum(np.abs(sol["u_holes"]) ** 2, axis=0)
    open_ = [ob.HOLE_KEYS[k] for k in range(len(out["area"])) if out["area"][k] > 1e-12]
    return {
        "note": note, "dyn": dyn, "linear_holes": linear, "f0_hz": round(f0, 2),
        "open_holes": open_,
        "probe_harm_db": _r(20 * np.log10(np.abs(hp) / abs(hp[0]))),
        "radiated_harm_db": _r(20 * np.log10(np.abs(hr) / abs(hr[0]))),
        "transfer_td_db": _r(20 * np.log10(np.abs(td) / abs(td[0]))),
        "transfer_fd_db": _r(20 * np.log10(np.abs(fd) / abs(fd[0]))),
        "td_minus_fd_db": _r(20 * np.log10(np.abs(td / fd) / abs(td[0] / fd[0]))),
        "phase_td_minus_fd_deg": _r(np.degrees(np.angle(td / fd * (fd[0] / td[0])))),
        "bell_over_holes_td_db": _r(10 * np.log10(np.abs(hb) ** 2 / pow_h_td)),
        "bell_over_holes_fd_db": _r(10 * np.log10(np.abs(sol["u_bell"]) ** 2 / pow_h_fd)),
    }  # fmt: skip


def r1(a) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = [(n, a.dyn, a.harmonics, lin) for n in a.notes for lin in (False, True)]
    with Pool(a.workers) as pool:
        rows = pool.map(_r1_job, jobs, chunksize=1)
    (OUT / "r1.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    for r in rows:
        tag = "linear holes" if r["linear_holes"] else "as played"
        print(f"{r['note']} {r['dyn']} ({tag}), f0 {r['f0_hz']} Hz, open {r['open_holes']}")
        for k in ("probe_harm_db", "radiated_harm_db", "transfer_td_db", "transfer_fd_db",
                  "td_minus_fd_db", "phase_td_minus_fd_deg"):  # fmt: skip
            print(f"  {k:22s}", r[k])
    _r1_plot(a)


def _compare_job(args) -> dict:
    note, dyn = args
    from varimu.woodwind import reference as rf

    out = run_probe(note, dyn)
    i0, i1 = int(HOLD[0] * FS), int(HOLD[1] * FS)
    f0 = measured_f0(out["probe"][i0:i1], air.hz(out["midi"]))
    hp = harmonic_phasors(out["probe"][i0:i1], f0, 15)
    t = rf.tone(out["radiated"][i0:i1], FS, f0)
    rad = t.harmonics_db[:15] - t.harmonics_db[0]
    return {
        "note": note, "dyn": dyn, "internal_db": _r(20 * np.log10(np.abs(hp) / abs(hp[0]))),
        "radiated_db": _r(rad),
    }  # fmt: skip


def r1_compare(a) -> None:
    """Step 3's model-against-reality comparison redone with the internal pressure's harmonics
    read at the measured f0 (``s3-probe`` read them at the opening's period, rounded to whole
    samples, which put h10-h15 bins off their harmonics). Real: Vergez et al. 2003 Fig. 12's
    pressure at the bore's beginning and Iowa's radiated oboe (another oboe, reed, dynamic)."""
    import oboe_reed_physics as rp

    from varimu.woodwind import reference as rf

    real_int = np.array(rp._reference_figures()["Vergez 2003 Fig. 12 pressure"]["harmonics_db"])
    jobs = [(n, d) for n in a.notes for d in ("mf", "ff")]
    with Pool(a.workers) as pool:
        rows = pool.map(_compare_job, jobs, chunksize=1)
    iowa = {dy: rf.reference_tones(dy, rf.OBOE, verify_cents=60) for dy in ("mf", "ff")}
    for r in rows:
        h = iowa[r["dyn"]][ob.midi_of(r["note"])].harmonics_db[:15]
        h = h - h[0]
        mi, mr = np.array(r["internal_db"]), np.array(r["radiated_db"])
        r |= {
            "vergez_internal_db": _r(real_int), "iowa_radiated_db": _r(h),
            "internal_model_minus_real": _r(mi - real_int),
            "radiated_model_minus_real": _r(mr - h),
            "transfer_model_db": _r(mr - mi), "transfer_real_db": _r(h - real_int),
            "transfer_model_minus_real": _r((mr - mi) - (h - real_int)),
        }  # fmt: skip
    (OUT / "r1_compare.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")

    def bands(v):
        v = np.asarray(v)
        return f"h2-4 {v[1:4].mean():+.1f}, h5-9 {v[4:9].mean():+.1f}, h10-15 {v[9:15].mean():+.1f}"

    for r in rows:
        print(f"{r['note']} {r['dyn']}")
        print("   internal, model - Vergez Fig. 12:", bands(r["internal_model_minus_real"]))
        print("   radiated, model - Iowa:          ", bands(r["radiated_model_minus_real"]))
        print("   path, model - real:              ", bands(r["transfer_model_minus_real"]))


def far_field_power(sol: dict, freqs_hz: np.ndarray) -> np.ndarray:
    """The monopoles' radiated power in free space (W, peak amplitudes): rho w^2 / (8 pi c)
    sum_kl Re(Q_k Q_l*) sinc(k d_kl) (the sources on the bore's axis)."""
    w = 2 * math.pi * np.asarray(freqs_hz, dtype=float)
    q = np.vstack([sol["u_holes"], sol["u_bell"][None, :]])
    x = sol["x_src"]
    d = np.abs(x[:, None] - x[None, :])
    out = np.zeros(w.size)
    for i, wi in enumerate(w):
        kd = wi / dr.C * d
        sinc = np.where(kd > 0, np.sin(kd) / np.where(kd > 0, kd, 1), 1.0)
        qq = q[:, i]
        out[i] = dr.RHO * wi**2 / (8 * math.pi * dr.C) * float(np.real(qq @ sinc @ qq.conj()))
    return out


def energy_audit(geo, hole_area_m2, freqs_hz) -> dict:
    """Per frequency, for a unit flow into the reed's node: the power entering the bore at
    X_UPPER, the power the loop's radiation loads take (holes' outer R || L, the bell's), the
    monopoles' far-field power, and the pressure at X_UPPER (peak amplitudes, W and Pa)."""
    sol = tube_solution(geo, hole_area_m2, freqs_hz)
    w = 2 * math.pi * np.asarray(freqs_hz, dtype=float)
    dx = sol["x_node"][1] - sol["x_node"][0]
    k = int(round(od.X_UPPER / dx))
    bore = geo.bore()
    r_half = bore.radius(np.array([(k + 0.5) * dx]))[0]
    s_half = math.pi * r_half**2
    alpha0, alpha_k = dr.loss_terms()
    hp = sum(
        ak * (1j * w) / (1j * w + 2 * math.pi * fk)
        for ak, fk in zip(alpha_k, dr.LOSS_CORNERS_HZ, strict=True)
    )
    mass = dr.RHO * dx / s_half
    z_cell = 1j * w * mass + 2 * dr.C * (dr.LOSS_REF_RADIUS_M / r_half) * mass * (alpha0 + hp)
    u_in = (sol["p"][k] - sol["p"][k + 1]) / z_cell
    p_in = 0.5 * (sol["p"][k] + sol["p"][k + 1])
    w_in = 0.5 * np.real(p_in * u_in.conj())
    b = np.asarray(bore.hole_b_m)
    w_load = np.zeros(w.size)
    for h in range(b.size):
        ah = float(hole_area_m2[h])
        if ah <= 1e-12:
            continue
        l_out = dr.RHO * dr.HOLE_OUTER_CORR * b[h] / ah
        z_out = 1 / (ah / (dr.RHO * dr.C) + 1 / (1j * w * l_out))
        w_load += 0.5 * np.real(z_out) * np.abs(sol["u_holes"][h]) ** 2
    r_end = float(bore.radius(np.array([bore.length_m]))[0])
    s_end = math.pi * r_end**2
    extra = bore.length_m - (len(sol["x_node"]) - 1) * dx
    l_bell = dr.RHO * (0.61 * r_end + extra) / s_end
    z_bell = 1 / (s_end / (dr.RHO * dr.C) + 1 / (1j * w * l_bell))
    w_bell_load = 0.5 * np.real(z_bell) * np.abs(sol["u_bell"]) ** 2
    return {
        "sol": sol, "p_upper": sol["p"][k], "w_in": w_in, "w_holes_load": w_load,
        "w_bell_load": w_bell_load, "w_far": far_field_power(sol, freqs_hz), "s_upper": s_half,
    }  # fmt: skip


def listener_at(sol: dict, deg_from_bell_axis: float, r_m: float = 1.0) -> tuple[float, float]:
    """A listener ``r_m`` from the bore's middle at an angle from the bell's axis (0: beyond the
    bell, along the bore; 90: abeam; 180: behind the reed)."""
    t = math.radians(deg_from_bell_axis)
    mid = sol["length_m"] / 2
    return mid + r_m * math.cos(t), r_m * math.sin(t)


ANGLES = (0, 30, 45, 60, 90, 120, 150, 180)


def _r2_job(args) -> dict:
    note, dyn = args
    geo, m, ctl = held(note, dyn)
    area = np.asarray(ctl.hole_area_m2)[int(HOLD[0] * FS)]
    f = np.geomspace(150, 12_000, 600)
    e = energy_audit(geo, area, f)
    sol, pu = e["sol"], e["p_upper"]
    db = lambda v: 20 * np.log10(np.maximum(np.abs(v), 1e-30))  # noqa: E731
    p_eq = np.sqrt(2 * dr.RHO * dr.C * e["w_far"] / (4 * math.pi))  # at 1 m
    by_angle = {a: db(monopole_sum(sol, f, listener_at(sol, a)) / pu) for a in ANGLES}
    # the ceiling: every watt entering at X_UPPER radiated, uniformly
    bound = np.sqrt(2 * dr.RHO * dr.C * e["w_in"].clip(1e-40) / (4 * math.pi)) / np.abs(pu)
    return {
        "note": note, "dyn": dyn, "f_hz": f.tolist(), "transfer_abeam_db": db(
            monopole_sum(sol, f, abeam(sol)) / pu).tolist(),
        "transfer_power_avg_db": db(p_eq / pu).tolist(),
        "transfer_bound_db": db(bound).tolist(),
        "by_angle_db": {str(a): v.tolist() for a, v in by_angle.items()},
        "radiated_share_far_db": (10 * np.log10(e["w_far"] / e["w_in"])).tolist(),
        "radiated_share_load_db": (
            10 * np.log10((e["w_holes_load"] + e["w_bell_load"]) / e["w_in"])).tolist(),
        "bell_share_load_db": (10 * np.log10(
            e["w_bell_load"] / (e["w_holes_load"] + e["w_bell_load"]))).tolist(),
    }  # fmt: skip


def _bandavg(f, v, lo, hi):
    f, v = np.asarray(f), np.asarray(v)
    sel = (f >= lo) & (f < hi)
    return float(10 * np.log10(np.mean(10 ** (v[sel] / 10))))


R2_BANDS = ((300, 700), (700, 1500), (1500, 3000), (3000, 6000), (6000, 12000))


def r2(a) -> None:
    """The radiation's energy audit and directivity on the engine's grid (unit flow at the reed;
    everything re the pressure at X_UPPER): abeam (the references' listener), the power average
    of the monopoles' far field, the bound (all power entering at X_UPPER radiated uniformly),
    the shares radiated, the bell's share of the radiation, the level by angle."""
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = [(n, a.dyn) for n in a.notes]
    with Pool(a.workers) as pool:
        rows = pool.map(_r2_job, jobs, chunksize=1)
    (OUT / "r2.json").write_text(json.dumps(rows), encoding="utf-8")
    summary = []
    for r in rows:
        f = r["f_hz"]
        s = {"note": r["note"], "bands_hz": R2_BANDS}
        for key in ("transfer_abeam_db", "transfer_power_avg_db", "transfer_bound_db"):
            s[key] = [round(_bandavg(f, r[key], lo, hi), 1) for lo, hi in R2_BANDS]
        for key in ("radiated_share_far_db", "radiated_share_load_db", "bell_share_load_db"):
            s[key] = [round(_bandavg(f, np.asarray(r[key]) * 2, lo, hi) / 2, 1)
                      for lo, hi in R2_BANDS]  # fmt: skip
        s["by_angle_minus_power_avg_db"] = {
            ang: [round(_bandavg(f, v, lo, hi) - _bandavg(f, r["transfer_power_avg_db"], lo, hi),
                        1) for lo, hi in R2_BANDS]
            for ang, v in r["by_angle_db"].items()
        }  # fmt: skip
        summary.append(s)
    (OUT / "r2_summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    for s in summary:
        print(s["note"], "bands", [f"{lo}-{hi}" for lo, hi in R2_BANDS])
        for k, v in s.items():
            if k in ("note", "bands_hz", "by_angle_minus_power_avg_db"):
                continue
            print(f"  {k:26s}", v)
        for ang, v in s["by_angle_minus_power_avg_db"].items():
            print(f"  at {ang:>3s} deg - power avg    ", v)
    _r2_plot(rows)


def _r2_plot(rows) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(len(rows), 1, figsize=(9, 3.0 * len(rows)), sharex=True)
    for ax, r in zip(np.atleast_1d(axes), rows, strict=True):
        f = r["f_hz"]
        ax.semilogx(f, r["transfer_bound_db"], "k--", lw=1, label="bound: all power in radiated")
        ax.semilogx(f, r["transfer_power_avg_db"], "k", lw=1.5, label="monopoles, power average")
        ax.semilogx(f, r["transfer_abeam_db"], lw=0.8, label="abeam middle (today)")
        ax.semilogx(f, r["by_angle_db"]["30"], lw=0.8, label="30 deg from the bell axis")
        ax.set_ylabel("dB re 1 (Pa at 1 m / Pa)")
        ax.set_ylim(-110, -40)
        ax.set_title(f"{r['note']} {r['dyn']}: radiated / pressure at the bore's beginning")
        ax.grid(alpha=0.3)
    np.atleast_1d(axes)[0].legend(fontsize=7, loc="lower right")
    np.atleast_1d(axes)[-1].set_xlabel("Hz")
    fig.tight_layout()
    fig.savefig(OUT / "r2.png", dpi=110)


R3_EDGES_HZ = (0, 700, 1500, 2500, 4000, 6000, 9000, 16000)
R3_NOTES = ("A#3", "C4", "D4", "E4", "G4", "A4", "C5", "E5")


def _band_shape(f_hz, level_db, edges=R3_EDGES_HZ) -> np.ndarray:
    """Harmonic levels (dB) summed per band, as a share of their total power (dB)."""
    f, p = np.asarray(f_hz), 10 ** (np.asarray(level_db) / 10)
    p = p / p.sum()
    out = []
    for lo, hi in zip(edges[:-1], edges[1:], strict=True):
        sel = (f >= lo) & (f < hi)
        out.append(10 * np.log10(p[sel].sum()) if sel.any() else np.nan)
    return np.array(out)


def _r3_job(args) -> dict:
    note, dyn = args
    from varimu.woodwind import reference as rf

    out = run_probe(note, dyn)
    i0, i1 = int(HOLD[0] * FS), int(HOLD[1] * FS)
    f0 = measured_f0(out["probe"][i0:i1], air.hz(out["midi"]))
    nh = int(min(rf.N_HARMONICS, 16_000 // f0))
    fk = f0 * np.arange(1, nh + 1)
    hp = harmonic_phasors(out["probe"][i0:i1], f0, nh)
    t = rf.tone(out["radiated"][i0:i1], FS, f0)
    sol = tube_solution(out["geo"], out["area"], fk)
    pu = node_pressure(sol, od.X_UPPER)
    p_eq = np.sqrt(2 * dr.RHO * dr.C * far_field_power(sol, fk) / (4 * math.pi))
    return {
        "note": note, "dyn": dyn, "midi": out["midi"], "f0_hz": f0, "fk": fk.tolist(),
        "internal_db": (20 * np.log10(np.abs(hp))).tolist(),
        "radiated_db": t.harmonics_db[:nh].tolist(),
        "path_power_avg_db": (20 * np.log10(p_eq / np.abs(pu))).tolist(),
        "path_abeam_db": (20 * np.log10(np.abs(monopole_sum(sol, fk, abeam(sol)) / pu))).tolist(),
    }  # fmt: skip


def r3(a) -> None:
    """The source a real oboe needs, through the model's (validated) path: Iowa's radiated
    harmonics minus the path (the monopoles' power average: smooth; abeam: the references'
    point, with its comb), as band shapes (a share of the harmonics' total power), against the
    model's internal pressure at the bore's beginning and Vergez et al.'s Fig. 12."""
    import oboe_reed_physics as rp

    from varimu.woodwind import reference as rf

    jobs = [(n, d) for n in a.notes for d in ("mf", "ff")]
    with Pool(a.workers) as pool:
        rows = pool.map(_r3_job, jobs, chunksize=1)
    iowa = {dy: rf.reference_tones(dy, rf.OBOE, verify_cents=60) for dy in ("mf", "ff")}
    v12 = np.array(rp._reference_figures()["Vergez 2003 Fig. 12 pressure"]["harmonics_db"])
    out = {"edges_hz": R3_EDGES_HZ, "rows": [], "mean": {}}
    acc: dict = {}
    for r in rows:
        if r["midi"] not in iowa[r["dyn"]]:
            continue
        fk = np.array(r["fk"])
        nh = fk.size
        h_io = iowa[r["dyn"]][r["midi"]].harmonics_db[:nh]
        shapes = {
            "model_internal": _band_shape(fk, r["internal_db"]),
            "needed_internal_power_avg": _band_shape(fk, h_io - np.array(r["path_power_avg_db"])),
            "needed_internal_abeam": _band_shape(fk, h_io - np.array(r["path_abeam_db"])),
            "model_radiated": _band_shape(fk, r["radiated_db"]),
            "iowa_radiated": _band_shape(fk, h_io),
        }
        if r["note"] in ("F#4", "G4"):
            shapes["vergez_fig12"] = _band_shape(fk[: v12.size], v12[:nh])
        row = {"note": r["note"], "dyn": r["dyn"]} | {k: _r(v) for k, v in shapes.items()}
        out["rows"].append(row)
        for k, v in shapes.items():
            acc.setdefault((r["dyn"], k), []).append(v)
    for (dyn, k), vs in acc.items():
        out["mean"].setdefault(dyn, {})[k] = _r(np.nanmean(np.array(vs), axis=0))
    (OUT / "r3.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("band shapes, dB share of the harmonics' power, mean over notes;", R3_EDGES_HZ)
    for dyn, d in out["mean"].items():
        print(dyn)
        for k, v in d.items():
            print(f"  {k:28s}", v)
        diff = np.array(d["model_internal"]) - np.array(d["needed_internal_power_avg"])
        print(f"  {'model - needed (power avg)':28s}", _r(diff))


# --- the bell's directivity on the body (a probe; nothing in the engine) -------------------------

# The oboe's outside, provisional: model knowledge (an oboe's joints are ~24 mm across outside
# and its wall at the bell's rim a few mm thick; the Strasser's drawings give only the bore).
BODY_OUTER_R_M = 12e-3
BELL_WALL_M = 4e-3
CACHE = ROOT / "cache" / "woodwind" / "oboe_radiation"


def bell_mesh(geo, panel_m: float = 2.5e-3):
    """The oboe's outside as a body of revolution about its axis, z = 0 at the bell's mouth and
    the body toward -z: the mouth a uniform piston (bor.FRONT, averaged over its area), the rim,
    the bell's outside (its bore + BELL_WALL_M, at least BODY_OUTER_R_M), the joints' outside
    up to the top, the top closed."""
    from varimu.mics import bor

    bore = geo.bore()
    L = bore.length_m
    r_mouth = float(bore.radius(np.array([L]))[0])
    x = np.linspace(od.X_BELL, L, 12)
    r_out = np.maximum(bore.radius(x) + BELL_WALL_M, BODY_OUTER_R_M)
    corners = [(0.0, 0.0), (r_mouth, 0.0)]
    corners += [(float(r), float(xx - L)) for r, xx in zip(r_out[::-1], x[::-1], strict=True)]
    corners += [(BODY_OUTER_R_M, -L), (0.0, -L)]
    tags = [bor.FRONT] + [0] * (len(corners) - 2)
    m = bor.polyline_mesh(corners, tags, panel_m, r_mouth)
    from dataclasses import replace as _rep

    return _rep(m, uniform=(bor.FRONT,))


D_GRID_HZ = np.geomspace(100, 20_000, 120)
D_DISTANCE_M = 1.0


def _d_freq_job(f_hz: float) -> np.ndarray:
    from varimu.mics import bor

    op = bor.operator(bell_mesh(od.main_oboe()))
    d, _rear = bor.entry_factors(op, np.array([f_hz]), np.radians(D_GRID_DEG), D_DISTANCE_M)
    return d[0]


def bell_directivity_grid(geo, workers: int = 10) -> np.ndarray:
    """D (D_GRID_HZ x D_GRID_DEG, complex): the bell's radiated pressure over a monopole's of the
    same flow at the mouth, D_DISTANCE_M from the mouth toward each angle (0: along the bell's
    axis), by reciprocity (the mouth's mean blocked pressure from a point source there over its
    free field at the mouth). Cached by the geometry (the main oboe's: the jobs build it)."""
    import hashlib

    key = hashlib.sha256(
        json.dumps(
            [geo.key(), BODY_OUTER_R_M, BELL_WALL_M, D_GRID_HZ.tolist(), D_GRID_DEG, D_DISTANCE_M]
        ).encode()  # fmt: skip
    ).hexdigest()[:16]
    path = CACHE / f"bell_D_{key}.npy"
    if path.exists():
        return np.load(path)
    with Pool(workers) as pool:
        d = np.array(pool.map(_d_freq_job, D_GRID_HZ.tolist(), chunksize=1))
    CACHE.mkdir(parents=True, exist_ok=True)
    np.save(path, d)
    return d


def r4_directivity(a) -> None:
    """The bell's directivity factor on the oboe's body (bor.py's BEM by reciprocity), per
    angle from the bell's axis at 1 m from the mouth: dB re a monopole of the same flow, and the
    power average (the sphere's mean of |D|^2, from 19 angles)."""
    OUT.mkdir(parents=True, exist_ok=True)
    angles = list(D_GRID_DEG)
    f = D_GRID_HZ
    dmat = bell_directivity_grid(od.main_oboe(), a.workers)
    th = np.radians(angles)
    wts = np.sin(th) * np.gradient(th)
    p_avg = (np.abs(dmat) ** 2 @ wts) / wts.sum()
    rows = {"f_hz": f.tolist(), "angles_deg": angles,
            "D_db": (20 * np.log10(np.abs(dmat))).tolist(),
            "power_avg_db": (10 * np.log10(p_avg)).tolist()}  # fmt: skip
    (OUT / "r4_bell_directivity.json").write_text(json.dumps(rows), encoding="utf-8")
    pick = [500, 1000, 2000, 3000, 4000, 6000, 8000, 12000, 16000]
    print("Hz      ", pick)
    for j, ang in enumerate(angles):
        if ang % 30 == 0 or ang == 45:
            v = [np.interp(fp, f, 20 * np.log10(np.abs(dmat[:, j]))) for fp in pick]
            print(f"{ang:4d} deg", _r(v))
    print("pow avg ", _r([np.interp(fp, f, 10 * np.log10(p_avg)) for fp in pick]))


# Listening points for r5: (r from the bore's middle, deg from the bell's axis). "abeam": the
# references' (1 m, 90). "front": Iowa's KM 84 at 5 ft (MISoboe.html), its angle an inference: in
# front of the player (MIS.html's later setup) with the oboe pointing down ~30-40 deg (Patynen &
# Lokki 2010 p. 147: its strongest region turns to the bell's direction, downward), so ~45 deg
# off the bell's axis. Provisional.
POINTS = {"abeam": (1.0, 90.0), "front": (1.524, 45.0)}
D_GRID_DEG = tuple(range(0, 181, 10))


def _d_at(geo, f_hz: np.ndarray, deg: float) -> np.ndarray:
    """The bell's D (complex) at an angle from the cached 10-degree grid at 1 m (r4), linear in
    angle, on ``f_hz`` (linear in frequency; 1 below the grid)."""
    fg = D_GRID_HZ
    grid = bell_directivity_grid(geo)
    lo = int(min(170, 10 * math.floor(deg / 10)))
    w = (deg - lo) / 10
    d = (1 - w) * grid[:, lo // 10] + w * grid[:, lo // 10 + 1]
    re = np.interp(f_hz, fg, d.real, left=1.0, right=d.real[-1])
    im = np.interp(f_hz, fg, d.imag, left=0.0, right=d.imag[-1])
    return re + 1j * im


def radiate_at(geo, holes: np.ndarray, bell: np.ndarray, point: str, bell_d: bool) -> np.ndarray:
    """The references' monopole sum at a listening point; ``bell_d``: the bell's part through its
    directivity on the body (D at the angle the listener makes with the mouth)."""
    bore = geo.bore()
    L = bore.length_m
    r_mid, deg = POINTS[point]
    t = math.radians(deg)
    lx, ly = L / 2 + r_mid * math.cos(t), r_mid * math.sin(t)
    n = bell.size
    dt = 1.0 / FS
    t_s = np.arange(n) * dt
    out = np.zeros(n)
    xs = list(bore.hole_x_m) + [L]
    flows = [holes[:, k] for k in range(holes.shape[1])] + [bell]
    for k, (xk, fk) in enumerate(zip(xs, flows, strict=True)):
        r = math.hypot(lx - xk, ly)
        part = np.interp(t_s - r / dr.C, t_s, np.gradient(fk, dt), left=0.0) / r
        if bell_d and k == len(xs) - 1:
            ang = math.degrees(math.atan2(ly, lx - L))
            spec = np.fft.rfft(part)
            spec *= _d_at(geo, np.fft.rfftfreq(n, dt), ang)
            part = np.fft.irfft(spec, n)
        out += part
    return out * dr.RHO / (4 * math.pi)


R5_VARIANTS = (("abeam", False), ("abeam", True), ("front", False), ("front", True))


def _r5_job(args):
    note, dyn = args
    import oboe_reed_physics as rp

    from varimu.woodwind import reference as rf

    geo, m, ctl = held(note, dyn)
    _out, (holes, bell) = rp._run_rust_flows(geo, ctl)
    i0, i1 = int(HOLD[0] * FS), int(HOLD[1] * FS)
    res = {"note": note, "dyn": dyn, "midi": m, "audio": {}}
    for point, bd in R5_VARIANTS:
        x = radiate_at(geo, holes, bell, point, bd)
        tag = f"{point}{'_bellD' if bd else ''}"
        t = rf.tone(x[i0:i1], FS, air.hz(m))
        res[tag] = {"bands_db": _r(t.bands_db, 2), "harm_db": _r(t.harmonics_db, 1)}
        res["audio"][tag] = x
    return res


def r5(a) -> None:
    """The radiation's candidates on the main oboe as played (the Rust loop's flows, radiated
    afterwards: nothing in the loop changes, so the notes' faults can't change): today's
    monopoles abeam, the bell through its directivity on the body (r4), each abeam and at a
    frontal Iowa-like place; bands vs Iowa (reference.tone) and band shapes of the harmonics'
    power; listening files for ``--listen`` notes."""
    sys.path.insert(0, str(ROOT / "scripts"))
    from clarinet_depth import write_wav
    from scipy import signal as sg

    from varimu.woodwind import reference as rf

    jobs = [(n, d) for n in a.notes for d in ("mf", "ff")]
    with Pool(a.workers) as pool:
        rows = pool.map(_r5_job, jobs, chunksize=1)
    iowa = {dy: rf.reference_tones(dy, rf.OBOE, verify_cents=60) for dy in ("mf", "ff")}
    tags = [f"{p}{'_bellD' if b else ''}" for p, b in R5_VARIANTS]
    summary: dict = {}
    for r in rows:
        if r["midi"] not in iowa[r["dyn"]]:
            continue
        io = iowa[r["dyn"]][r["midi"]]
        f0 = air.hz(r["midi"])
        fk = f0 * np.arange(1, rf.N_HARMONICS + 1)
        ok = fk < 16_000
        for tg in tags:
            d = summary.setdefault(r["dyn"], {}).setdefault(tg, {"bands": [], "shape": []})
            d["bands"].append(np.array(r[tg]["bands_db"]) - io.bands_db)
            d["shape"].append(
                _band_shape(fk[ok], np.array(r[tg]["harm_db"])[ok])
                - _band_shape(fk[ok], io.harmonics_db[ok])
            )
    bands_hz = [list(b) for b in rf.BANDS_HZ]
    out = {"points": POINTS, "bands_hz": bands_hz, "shape_edges_hz": R3_EDGES_HZ}
    print("model - Iowa, mean over notes: bands (50-1.5k / 1.5-4k / 4-8k / 8-16k) | harmonic shape",
          R3_EDGES_HZ)  # fmt: skip
    for dyn, dd in summary.items():
        for tg, d in dd.items():
            b = np.nanmean(np.array(d["bands"]), axis=0)
            s = np.nanmean(np.array(d["shape"]), axis=0)
            out.setdefault("mean", {}).setdefault(dyn, {})[tg] = {"bands": _r(b), "shape": _r(s)}
            print(f"  {dyn} {tg:14s}", _r(b), "|", _r(s))
    out["rows"] = [{k: v for k, v in r.items() if k != "audio"} for r in rows]
    (OUT / "r5.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    lst = OUT / "r5_listen"
    for r in rows:
        if r["note"] not in a.listen or r["dyn"] != "mf":
            continue
        nm = r["note"].replace("#", "s")
        for tg in tags:
            write_wav(lst / f"r5_{nm}_mf_{tg}.wav", r["audio"][tg][int(0.05 * FS) : int(1.1 * FS)])
        octave = next(k for k, v in rf.OBOE.octaves.items() if r["midi"] in v)
        seg = rf.notes("mf", octave, rf.OBOE).get(r["midi"])
        if seg is not None:
            write_wav(lst / f"r5_{nm}_mf_iowa.wav", sg.resample_poly(seg, 320, 147))
    print(f"wrote {OUT / 'r5.json'}, {lst}")


def _r1_plot(a) -> None:
    """The frequency-domain transfer (radiated abeam / pressure at X_UPPER) per note over
    100 Hz-10 kHz, with the time-domain harmonics on it."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    rows = json.loads((OUT / "r1.json").read_text(encoding="utf-8"))
    f = np.geomspace(100, 10_000, 1500)
    fig, axes = plt.subplots(len(a.notes), 1, figsize=(9, 3.0 * len(a.notes)), sharex=True)
    for ax, note in zip(np.atleast_1d(axes), a.notes, strict=True):
        geo, m, ctl = held(note, a.dyn)
        area = np.asarray(ctl.hole_area_m2)[int(HOLD[0] * FS)]
        sol = tube_solution(geo, area, f)
        tr = monopole_sum(sol, f, abeam(sol)) / node_pressure(sol, od.X_UPPER)
        row = next(r for r in rows if r["note"] == note and not r["linear_holes"])
        fk = row["f0_hz"] * np.arange(1, len(row["transfer_td_db"]) + 1)
        tr1 = np.abs(monopole_sum(sol, fk[:1], abeam(sol)) / node_pressure(sol, od.X_UPPER)[:1])
        ax.semilogx(f, 20 * np.log10(np.abs(tr) / tr1), lw=1, label="frequency domain (linear)")
        ax.plot(fk, row["transfer_td_db"], "o", ms=4, label="time domain, as played")
        lin = next(r for r in rows if r["note"] == note and r["linear_holes"])
        ax.plot(fk, lin["transfer_td_db"], "x", ms=5, label="time domain, linear holes")
        ax.set_ylabel("dB re h1")
        ax.set_title(f"{note} {a.dyn}: radiated (1 m abeam) / pressure at the bore's beginning")
        ax.grid(alpha=0.3)
    np.atleast_1d(axes)[0].legend(fontsize=8)
    np.atleast_1d(axes)[-1].set_xlabel("Hz")
    fig.tight_layout()
    fig.savefig(OUT / "r1.png", dpi=110)


def main() -> None:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = p.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("r1")
    q.add_argument("--notes", nargs="+", default=["G4", "F#4", "A4", "C5"])
    q.add_argument("--dyn", default="mf")
    q.add_argument("--harmonics", type=int, default=15)
    q.add_argument("--workers", type=int, default=8)
    q = sub.add_parser("r1-compare")
    q.add_argument("--notes", nargs="+", default=["G4", "F#4"])
    q.add_argument("--workers", type=int, default=4)
    q = sub.add_parser("r2")
    q.add_argument("--notes", nargs="+", default=["G4", "F#4", "A4", "C5"])
    q.add_argument("--dyn", default="mf")
    q.add_argument("--workers", type=int, default=4)
    q = sub.add_parser("r3")
    q.add_argument("--notes", nargs="+", default=list(R3_NOTES))
    q.add_argument("--workers", type=int, default=8)
    q = sub.add_parser("r4-directivity")
    q.add_argument("--workers", type=int, default=10)
    q = sub.add_parser("r5")
    q.add_argument("--notes", nargs="+", default=list(R3_NOTES))
    q.add_argument("--listen", nargs="+", default=["C4", "G4", "E5"])
    q.add_argument("--workers", type=int, default=8)
    a = p.parse_args()
    sys.path.insert(0, str(ROOT / "scripts"))
    cmds = {
        "r1": r1, "r1-compare": r1_compare, "r2": r2, "r3": r3,
        "r4-directivity": r4_directivity, "r5": r5,
    }  # fmt: skip
    cmds[a.cmd](a)


if __name__ == "__main__":
    main()
