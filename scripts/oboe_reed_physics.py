"""The oboe's reed and mouth in depth (docs/OBOE_REED_PHYSICS_HANDOFF.md), step by step.

    uv run --extra fast --extra listen python scripts/oboe_reed_physics.py s0 [--notes A#3 C4 ...]
        -> reports/woodwind/oboe_reed/s0.json

``s0`` (step 0, the sensitivity check): does anything the reed already has move the tone over
4 kHz by many dB? The main oboe's notes tongued from silence and held at mf and ff, each with one
reed value scaled (the closure's smoothing, the staple's recovery, the lips' damping, the reed's
resonance) and, on the Python reference only, a leak (a constant area beside the slit, x S0: the
measured reed never seals, OBOE_DEPTH_PLAN.md O1). Per take: the radiated bands against Iowa's
(``reference.tone``), the mouthpiece pressure's bands, and the radiated sound split into the
bell's and the holes' parts. Nothing in the engine changes.
"""

from __future__ import annotations

import argparse
import inspect
import json
import math
import sys
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.woodwind import air, audit  # noqa: E402
from varimu.woodwind import double_reed as dr  # noqa: E402
from varimu.woodwind import oboe as ob  # noqa: E402
from varimu.woodwind import oboe_design as od  # noqa: E402
from varimu.woodwind import reference as ref  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "oboe_reed"
FS = air.FS_SIM
DYN = {"pp": 0.0, "mp": 1 / 3, "mf": 2 / 3, "f": 0.85, "ff": 1.0}
NOTES = ("A#3", "C4", "D4", "E4", "G4", "A4", "C5", "E5")

# (name, what changes): ctl scales, module constants, or the Python reference with a leak.
VARIANTS = {
    "base": {},
    "smooth_x0.3": {"smooth": 0.3},
    "smooth_x3": {"smooth": 3.0},
    "smooth_x10": {"smooth": 10.0},
    "no_recovery": {"C_P": 0.0},
    "recovery_floor_0.5": {"RECOVERY_FLOOR": 0.5},
    "damping_x2": {"damping": 2.0},
    "damping_x4": {"damping": 4.0},
    "reed_hz_x0.7": {"reed_hz": 0.7},
    "reed_hz_x1.4": {"reed_hz": 1.4},
    "breath_noise_0": {"BREATH_NOISE": 0.0},
    "py_base": {"python": True},
    "py_leak_0.05": {"python": True, "leak": 0.05},
    "py_leak_0.2": {"python": True, "leak": 0.2},
}
# Step 2's probe: the reed's lumped volume (the blades' give, 0.0756 cm^3, the one value tuned on
# pitch) against the blades' swept flow (double_reed.SWEPT_LENGTH_M, both engines), which is a
# volume rho c^2 L / k_s below the reed's resonance: L_EQ the length equal to the lump at Almeida's
# k_s (5.6 mm); x0.7 / x1.4 the range a blade's geometry allows (provisional: a uniformly loaded
# cantilever's mean deflection 0.4 x its tip's over a 10-20 mm scraped length, 4-8 mm).
L_EQ_M = 0.0756e-6 * dr.K_S_PA_M2 / (dr.RHO * air.C**2)
VARIANTS |= {
    "swept_eq": {"volume": 0.0, "SWEPT_LENGTH_M": L_EQ_M},
    "swept_x0.7": {"volume": 0.0, "SWEPT_LENGTH_M": 0.7 * L_EQ_M},
    "swept_x1.4": {"volume": 0.0, "SWEPT_LENGTH_M": 1.4 * L_EQ_M},
    "lump_and_swept_eq": {"SWEPT_LENGTH_M": L_EQ_M},
    "no_lump": {"volume": 0.0},
    "py_slit_1mm": {"python": True, "slit_l": 1e-3},
    "py_slit_2mm": {"python": True, "slit_l": 2e-3},
    "py_slit_4mm": {"python": True, "slit_l": 4e-3},
    "py_slit_2mm_no_lump": {"python": True, "slit_l": 2e-3, "volume": 0.0},
    "channel_flat": {"channel": 1.0},
    "channel_flat_x2": {"channel": 2.0},
    "channel_flat_no_lump": {"channel": 1.0, "volume": 0.0},
    "channel_flat_x2_no_lump": {"channel": 2.0, "volume": 0.0},
}
# The reed channel's cross-section (step 2's probe): Almeida et al.'s measured areas (the bore's
# head, oboe.CHANNEL_MM2) on an ellipse whose width runs from the tip's to round at the staple.
# The tip's width: provisional, model knowledge (an oboe reed's tip is ~7 mm wide).
TIP_WIDTH_M = 7.0e-3


def channel_loss_factor(x_m: np.ndarray, r_m: np.ndarray) -> np.ndarray:
    """The wall losses' factor over a round duct's (perimeter / (2 area) x r: 1 when round) along
    the reed's channel (x from the tip, up to the staple's top), 1 elsewhere."""
    from varimu.woodwind import oboe as obo

    end = obo.CHANNEL_MM[-1] * 1e-3
    out = np.ones_like(x_m)
    m = x_m < end
    area = np.pi * r_m[m] ** 2
    r_end = float(np.sqrt(obo.CHANNEL_MM2[-1] * 1e-6 / np.pi))
    width = TIP_WIDTH_M + (2 * r_end - TIP_WIDTH_M) * x_m[m] / end
    a = width / 2
    b = np.minimum(area / (np.pi * a), a)
    a = area / (np.pi * b)  # keeps the area exact once round (a = b)
    perim = np.pi * (3 * (a + b) - np.sqrt((3 * a + b) * (a + 3 * b)))
    out[m] = perim / (2 * np.sqrt(np.pi * area))
    return out


def _channel_tube(tube: dict, v: dict, bore, factor: float) -> dict:
    """The Rust tube's loss coefficients with the channel's cells rescaled (the probe only)."""
    dx = v["dx"]
    nn = tube["nn"]
    x_half = np.arange(nn - 1) * dx + dx / 2
    r_half = bore.radius(x_half)
    f = 1 + factor * (channel_loss_factor(x_half, r_half) - 1)
    scale = air.LOSS_REF_RADIUS_M / r_half * f
    a0 = air.COURANT * v["alpha0"] * dx * scale
    z_half = dr.RHO * air.C / (np.pi * r_half**2)
    tube["c0"] = ((1 - a0) / (1 + a0)).tolist()
    tube["c1"] = (air.COURANT / (z_half * (1 + a0))).tolist()
    c2 = 2 * air.COURANT * dx * v["alpha_k"][:, None] * scale[None, :] / (1 + a0)[None, :]
    tube["c2"] = c2.ravel().tolist()
    return tube


def _leaky_simulate(leak: float):
    """``double_reed.simulate`` with a constant leak area ``leak`` x S0 beside the slit (the
    step-0 probe only: its source patched in one line, run in the module's namespace)."""
    src = inspect.getsource(dr.simulate)
    old = "se = s * s / (s + sm * s0) if s > 0 else 0.0"
    assert old in src
    src = src.replace(old, old + f"\n        se += {leak!r} * s0")
    ns = dict(vars(dr))
    exec(compile(src, "<leaky simulate>", "exec"), ns)
    return ns["simulate"]


def _inertial_simulate(slit_l_m: float):
    """``double_reed.simulate`` with the slit's air inertia (step 2's probe only, its source
    patched): the unsteady Bernoulli term rho l / se dq/dt beside the quasi-static drop, solved
    implicitly with the bore's first node as the engine's flow is."""
    nl = chr(10)
    src = inspect.getsource(dr.simulate)
    old_init = "    dpc = 0.0  # the pressure difference at the constriction, last step"
    old = (
        "            qr = math.copysign("
        "2 * abs(d) / (kp0 + math.sqrt(kp0 * kp0 + 4 * aa * abs(d))), d)"
    )
    assert old_init in src and old in src
    src = src.replace(old_init, old_init + nl + "    q_last = 0.0")
    new = nl.join(
        [
            f"            ell = RHO * {slit_l_m!r} / se / dt",
            "            bb = kp0 + ell",
            "            rhs = d + ell * q_last",
            "            qr = math.copysign("
            "2 * abs(rhs) / (bb + math.sqrt(bb * bb + 4 * aa * abs(rhs))), rhs)",
        ]
    )
    src = src.replace(old, new)
    src = src.replace("        out_q[i] = qr", "        out_q[i] = qr" + nl + "        q_last = qr")
    ns = dict(vars(dr))
    exec(compile(src, "<inertial simulate>", "exec"), ns)
    return ns["simulate"]


def _split(geo, ctl, x_bell_holes):
    """The radiated pressure from the bell's and the holes' flows apart (the references'
    monopoles, each from its own distance)."""
    from varimu.woodwind import reed_rust

    holes, bell = x_bell_holes
    bore = geo.bore()
    zeros_h = np.zeros_like(holes)
    zeros_b = np.zeros_like(bell)
    return (
        reed_rust._radiate(bore, zeros_h, bell, dr),
        reed_rust._radiate(bore, holes, zeros_b, dr),
    )


def _run_rust_flows(geo, ctl, channel: float = 0.0):
    """The Rust loop's raw outputs (the holes' and the bell's flows too)."""
    import circuitsim

    from varimu.woodwind import reed_rust

    reed = geo.reed()
    keep = dr.SMOOTH_S, dr.HOLE_VISCOUS
    if geo.smooth_s is not None:
        dr.SMOOTH_S = geo.smooth_s
    if geo.hole_viscous is not None:
        dr.HOLE_VISCOUS = geo.hole_viscous
    try:
        bore = geo.bore()
        tube, _v = reed_rust._tube(bore, dr, reed.volume_m3, viscous=bool(dr.HOLE_VISCOUS))
        if channel:
            tube = _channel_tube(tube, _v, bore, channel)
        n = ctl.mouth_pa.size
        col = reed_rust._col
        ks_ctl = getattr(ctl, "k_s_pa_m2", None)
        ks_arr = dr.K_S_PA_M2 if ks_ctl is None else np.asarray(ks_ctl, dtype=float)
        p_m = ctl.p_m_pa if ctl.p_m_pa is not None else np.full(n, reed.p_m_pa)
        f_r = ctl.reed_hz if ctl.reed_hz is not None else np.full(n, dr.REED_F_HZ)
        model = {
            "tube": tube, "k_s": dr.K_S_PA_M2, "contact": dr.CONTACT_STIFFNESS,
            "inv_sc2": dr.C_P / (dr.S_C_M2 * dr.S_C_M2), "recovery_floor": dr.RECOVERY_FLOOR,
            "swept_length_m": dr.SWEPT_LENGTH_M, "rho": dr.RHO,
        }  # fmt: skip
        area = np.ascontiguousarray(np.asarray(ctl.hole_area_m2, dtype=float)).ravel()
        holes, bell, mp, s, q = circuitsim.double_reed_run(
            json.dumps(model), col(ctl.mouth_pa, n), col(ctl.tongue, n), area,
            col((2 * math.pi * f_r) ** 2, n), col(p_m / ks_arr, n),
            col(ctl.damping_s if ctl.damping_s is not None else dr.REED_DAMPING_S, n),
            col(ctl.smooth_s if ctl.smooth_s is not None else dr.SMOOTH_S, n),
            None if ks_ctl is None else col(ks_arr, n),
        )  # fmt: skip
        holes = holes.reshape(n, tube["nh"])
        rad = reed_rust._radiate(bore, holes, bell, dr)
        return {"radiated": rad, "mouthpiece": mp, "reed": s, "flow": q}, (holes, bell)
    finally:
        dr.SMOOTH_S, dr.HOLE_VISCOUS = keep


def _rms(x) -> float:
    return float(np.sqrt(np.mean(np.square(x))))


def _r(v, nd: int) -> list[float]:
    return [round(float(b), nd) for b in v]


def _simulate_variant(variant: str, m: int, dyn: str):
    """One held note (tongued from silence at 0.05 s, released at 1.05 s, 1.25 s) with a
    variant's change: the engine's outputs and (Rust runs) the bell's and holes' radiation."""
    v = VARIANTS[variant]
    geo = od.main_oboe()
    if "volume" in v:
        geo = replace(geo, reed_volume_m3=v["volume"])
    keep = {k: getattr(dr, k) for k in ("C_P", "RECOVERY_FLOOR", "BREATH_NOISE", "SWEPT_LENGTH_M")}
    try:
        for k in keep:
            if k in v:
                setattr(dr, k, v[k])
        ev = [air.Event(0.05, m, True, DYN[dyn]), air.Event(1.05, m, False)]
        ctl = od.perform(geo, ev, 1.25, seed=1)
        for k, f in (("smooth", "smooth_s"), ("damping", "damping_s"), ("reed_hz", "reed_hz")):
            if k in v:
                setattr(ctl, f, np.asarray(getattr(ctl, f), dtype=float) * v[k])
        split = None
        if v.get("python"):
            if "leak" in v:
                sim = _leaky_simulate(v["leak"])
            elif "slit_l" in v:
                sim = _inertial_simulate(v["slit_l"])
            else:
                sim = dr.simulate
            keep_s = dr.SMOOTH_S
            if geo.smooth_s is not None:
                dr.SMOOTH_S = geo.smooth_s
            try:
                out = sim(geo.bore(), ctl, geo.reed())
            finally:
                dr.SMOOTH_S = keep_s
        else:
            out, flows = _run_rust_flows(geo, ctl, v.get("channel", 0.0))
            split = _split(geo, ctl, flows)
    finally:
        for k, val in keep.items():
            setattr(dr, k, val)
    return out, split


def _take(args) -> dict:
    variant, m, dyn = args
    out, split = _simulate_variant(variant, m, dyn)
    x = out["radiated"]
    a = audit.audit(x, FS, [(m, 0.05, 1.05)])[0]
    i0, i1 = int(0.5 * FS), int(1.0 * FS)
    f0 = air.hz(m)
    rt = ref.tone(x[i0:i1], FS, f0)
    mt = ref.tone(out["mouthpiece"][i0:i1], FS, f0)
    row = {
        "variant": variant, "midi": m, "note": ob.name_of(m), "dyn": dyn,
        "faults": audit.faults(a), "cents": a.get("cents_median"),
        "spl_db": round(20 * math.log10(max(_rms(x[i0:i1]), 1e-9) / 2e-5), 2),
        "bands_db": _r(rt.bands_db, 2), "mp_bands_db": _r(mt.bands_db, 2),
        "mp_harm_db": _r(mt.harmonics_db, 1), "rad_harm_db": _r(rt.harmonics_db, 1),
        "closed_share": round(float(np.mean(out["reed"][i0:i1] <= 1e-12)), 3),
    }  # fmt: skip
    if split is not None:
        bell, holes = split
        eb = float(np.mean(bell[i0:i1] ** 2))
        eh = float(np.mean(holes[i0:i1] ** 2))
        row["bell_bands_db"] = _r(ref.tone(bell[i0:i1], FS, f0).bands_db, 2)
        row["holes_bands_db"] = _r(ref.tone(holes[i0:i1], FS, f0).bands_db, 2)
        row["bell_over_holes_db"] = round(10 * math.log10(max(eb, 1e-30) / max(eh, 1e-30)), 1)
    return row


def s0(a) -> None:
    notes = [ob.midi_of(n) for n in a.notes]
    variants = a.variants or list(VARIANTS)
    jobs = [(v, m, dy) for v in variants for m in notes for dy in ("mf", "ff")]
    with Pool(a.workers) as pool:
        rows = pool.map(_take, jobs, chunksize=1)
    iowa = {dy: ref.reference_tones(dy, ref.OBOE, verify_cents=60) for dy in ("mf", "ff")}
    summary = {}
    for v in variants:
        summary[v] = {}
        for dy in ("mf", "ff"):
            rs = [r for r in rows if r["variant"] == v and r["dyn"] == dy and r["midi"] in iowa[dy]]
            d = np.array([np.asarray(r["bands_db"]) - iowa[dy][r["midi"]].bands_db for r in rs])
            summary[v][dy] = {
                "vs_iowa_per_band_db": [round(float(x), 1) for x in d.mean(0)],
                "faulted": sum(bool(r["faults"]) for r in rs),
                "closed_share": round(float(np.mean([r["closed_share"] for r in rs])), 3),
                "mp_bands_db": _r(np.mean([r["mp_bands_db"] for r in rs], 0), 1),
            }
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{a.name}.json"
    path.write_text(json.dumps({"summary": summary, "rows": rows}, indent=1), encoding="utf-8")
    print("variant              dyn  vs Iowa: 50-1.5k 1.5-4k 4-8k 8-16k  faulted closed", end="")
    print("  mouthpiece bands")
    for v in variants:
        for dy in ("mf", "ff"):
            s = summary[v][dy]
            b = " ".join(f"{x:6.1f}" for x in s["vs_iowa_per_band_db"])
            mp = " ".join(f"{x:6.1f}" for x in s["mp_bands_db"])
            print(f"{v:20s} {dy:3s}  {b}   {s['faulted']:3d}   {s['closed_share']:.2f}  {mp}")
    print(f"wrote {path}")


def _render(args):
    variant, m, dyn = args
    v = VARIANTS[variant]
    geo = od.main_oboe()
    ev = [air.Event(0.05, m, True, DYN[dyn]), air.Event(1.05, m, False)]
    ctl = od.perform(geo, ev, 1.25, seed=1)
    for k, f in (("smooth", "smooth_s"), ("damping", "damping_s"), ("reed_hz", "reed_hz")):
        if k in v:
            setattr(ctl, f, np.asarray(getattr(ctl, f), dtype=float) * v[k])
    return od.simulate(geo, ctl)["radiated"]


def s0_listen(a) -> None:
    """Step 0's listening set: per note, Iowa and the model at mf and ff (and the closure's
    smoothing x3 at mf: a probe, not physics), each file alone at -20 LUFS, dry."""
    sys.path.insert(0, str(ROOT / "scripts"))
    from clarinet_depth import write_wav

    out = OUT / "s0_listen"
    notes = [ob.midi_of(n) for n in a.notes]
    kinds = (("base", "mf"), ("base", "ff"), ("smooth_x3", "mf"))
    jobs = [(v, m, dy) for m in notes for v, dy in kinds]
    with Pool(a.workers) as pool:
        xs = pool.map(_render, jobs)
    for (v, m, dy), x in zip(jobs, xs, strict=True):
        tag = "model" if v == "base" else "smooth_x3_probe"
        name = f"s0_{ob.name_of(m).replace('#', 's')}_{dy}_{tag}.wav"
        write_wav(out / name, x[int(0.05 * FS) : int(1.1 * FS)])
    for dy in ("mf", "ff"):
        for m in notes:
            octave = next(k for k, r in ref.OBOE.octaves.items() if m in r)
            seg = ref.notes(dy, octave, ref.OBOE).get(m)
            if seg is not None:
                seg96 = signal.resample_poly(seg, 320, 147)  # 44.1 -> 96 kHz, the helper's rate
                write_wav(out / f"s0_{ob.name_of(m).replace('#', 's')}_{dy}_iowa.wav", seg96)
    print(f"wrote {out}")


def _markers() -> dict[str, np.ndarray]:
    out: dict = {}
    for line in (ROOT / "data/datasheets/almeida_2007_fig13.csv").read_text().splitlines()[1:]:
        kind, br, _i, dp, q = line.split(",")
        if kind == "measured":
            out.setdefault(br, []).append((float(dp), float(q)))
    return {k: np.array(v) for k, v in out.items()}


def _marker_area(d: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Each marker's flow area and the pressure difference at the constriction, through the
    recovery law (C_P 0.8, S_c 4 mm^2): 1 / S^2 = 2 dp_r / (rho q^2) + C_P / S_c^2."""
    dp, q = d[:, 0], d[:, 1]
    ok = (dp > 0) & (q > 0)
    s = 1 / np.sqrt(2 * dp[ok] / (dr.RHO * q[ok] ** 2) + dr.C_P / dr.S_C_M2**2)
    return dr.RHO * q[ok] ** 2 / (2 * s * s), s


def s1(a) -> None:
    """Step 1, the reed alone: the measured closure fitted to Fig. 13's rising markers (only its
    floor and width; k_s and p_M the paper's), the falling branch held out (its own k_s and p_M,
    the same floor and width), against today's smoothing on both."""
    from dataclasses import replace

    from scipy import optimize

    from varimu.woodwind.depth import double as dd

    data = _markers()
    rise, fall = data["rising"], data["falling"]

    def err(r, d, lo=0.0, hi=np.inf):
        m = (d[:, 0] > lo * r.p_m_pa) & (d[:, 0] < hi * r.p_m_pa)
        q = dd.flow_at(d[m, 0], r)
        return q - d[m, 1]

    def rms(r, d, lo=0.0, hi=np.inf):
        return round(float(np.sqrt(np.mean(err(r, d, lo, hi) ** 2))) * 1e3, 4)

    def fit(names, x0, lo, hi, kappa) -> dict:
        def resid(u):
            kw = dict(zip(names, u, strict=True))
            return err(replace(dd.ALMEIDA_RISING, side_stiffness=kappa, **kw), rise)

        best = None
        for k in range(4):  # a few starts: the curve is piecewise, the cost has corners
            start = np.clip(np.asarray(x0) * (1 + 0.5 * (k - 1.5) / 1.5), lo, hi)
            f = optimize.least_squares(resid, start, bounds=(lo, hi), diff_step=1e-2)
            if best is None or f.cost < best.cost:
                best = f
        cov = np.linalg.pinv(best.jac.T @ best.jac) * float(np.mean(best.fun**2))
        return {
            "values": {n: round(float(v), 5) for n, v in zip(names, best.x, strict=True)},
            "sd": {
                n: round(float(v), 5) for n, v in zip(names, np.sqrt(np.diag(cov)), strict=True)
            },
        }

    # the sides' stiffness from the area's own decline past p_M (a separate measure: the slope of
    # the markers' area against the constriction's pressure difference, the tip shut)
    dpc, s = _marker_area(rise)
    past = dpc > 1.03 * dd.ALMEIDA_RISING.p_m_pa
    slope = float(np.polyfit(dpc[past], s[past], 1)[0])
    kappa = -1.0 / (slope * dd.ALMEIDA_RISING.k_s)
    sides = fit(("side_share", "smooth"), [0.06, 0.08], [0.005, 0.0], [0.4, 1.0], kappa)
    res: dict = {
        "source": "Almeida, Vergez & Causse 2007 (arXiv physics/0607011) Fig. 13 markers",
        "side_stiffness_from_decline": round(kappa, 2),
        "decline_markers": int(past.sum()),
        "fit (rising branch)": sides, "rows": {},
    }  # fmt: skip
    meas = {**sides["values"], "side_stiffness": round(kappa, 2)}
    models = {
        "today (smoothing 0.1)": {},
        "no smoothing": {"smooth": 0.0},
        "measured closure": meas,
    }
    ranges = {"all": (0, np.inf), "below 0.9 p_M": (0, 0.9), "closure (0.7-1.35 p_M)": (0.7, 1.35)}
    for name, kw in models.items():
        for br, base, d in (
            ("rising", dd.ALMEIDA_RISING, rise),
            ("falling", dd.ALMEIDA_FALLING, fall),
        ):
            r = replace(base, **kw)
            row = {k: rms(r, d, *v) for k, v in ranges.items()}
            hi = d[d[:, 0] > 1.05 * r.p_m_pa]
            row["flow past p_M: model / measured (l/s)"] = [
                round(float(np.mean(dd.flow_at(hi[:, 0], r))) * 1e3, 4),
                round(float(np.mean(hi[:, 1])) * 1e3, 4),
            ]
            res["rows"][f"{br}: {name}"] = row
    # the markers' areas against each model's (the closure's region)
    edges = np.arange(20e3, 47.6e3, 2.5e3)
    res["area_mm2"] = []
    for lo, hi in zip(edges[:-1], edges[1:], strict=True):
        m = (dpc >= lo) & (dpc < hi)
        if not m.any():
            continue
        mid = float(np.median(dpc[m]))
        row = {"dpc_kpa": round(mid / 1e3, 1), "measured": round(float(np.median(s[m])) * 1e6, 3)}
        for name, kw in models.items():
            c = dd.static_curve(replace(dd.ALMEIDA_RISING, **kw))
            row[name] = round(float(np.interp(mid, c["dpc"], c["se"], right=0.0)) * 1e6, 3)
        res["area_mm2"].append(row)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "s1_fit.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))
    _s1_plot(rise, fall, models)


def _s1_plot(rise, fall, models) -> None:
    from dataclasses import replace

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from varimu.woodwind.depth import double as dd

    fig, axs = plt.subplots(1, 2, figsize=(12, 4.5))
    for ax, (br, base, d) in zip(
        axs,
        (("rising", dd.ALMEIDA_RISING, rise), ("falling", dd.ALMEIDA_FALLING, fall)),
        strict=True,
    ):
        ax.plot(d[:, 0] / 1e3, d[:, 1] * 1e3, ".", ms=2, color="0.6", label="measured (Fig. 13)")
        for name, kw in models.items():
            c = dd.static_curve(replace(base, **kw))
            m = c["dp"] < 48e3
            ax.plot(c["dp"][m] / 1e3, c["q"][m] * 1e3, label=name)
        ax.set_title(f"{br} branch")
        ax.set_xlabel("Delta p (kPa)")
        ax.set_ylabel("q (l/s)")
        ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT / "s1_fit.png", dpi=120)


# --- step 1's listening set ----------------------------------------------------------------------

S1_LISTEN = (
    # the tone, on notes clean in both: (note, dyn, variants)
    ("C4", "mf", ("today", "closure")),
    ("C4", "pp", ("today", "closure")),
    ("G4", "mf", ("today", "closure", "nopatch")),
    ("E5", "mf", ("today", "closure")),
    # the cost: notes the closure breaks with today's embouchure cells
    ("A#3", "ff", ("today", "closure")),
    ("D#5", "f", ("today", "closure")),
)


def _s1_render(args):
    variant, m, dyn = args
    dr.use_measured_closure(variant != "today")
    if variant == "nopatch":
        cfg = json.loads((OUT / "measured_closure_config.json").read_text(encoding="utf-8"))
        geo = od.main_oboe_from(cfg)
    else:
        geo = od.main_oboe()
    ev = [air.Event(0.05, m, True, DYN[dyn]), air.Event(1.05, m, False)]
    ctl = od.perform(geo, ev, 1.25, seed=1)
    return od.simulate(geo, ctl)["radiated"]


def s1_listen(a) -> None:
    """Step 1's listening set: each held note (1 s, tongued from silence) on today's reed, with the
    measured closure (the embouchure cells kept) and, on G4, with no smoothing patch at all; each
    file alone at -20 LUFS, dry."""
    sys.path.insert(0, str(ROOT / "scripts"))
    from clarinet_depth import write_wav

    out = OUT / "s1_listen"
    jobs = [(v, ob.midi_of(n), dy) for n, dy, vs in S1_LISTEN for v in vs]
    with Pool(a.workers) as pool:
        xs = pool.map(_s1_render, jobs, chunksize=1)
    for (v, m, dy), x in zip(jobs, xs, strict=True):
        name = f"s1_{ob.name_of(m).replace('#', 's')}_{dy}_{v}.wav"
        write_wav(out / name, x[int(0.05 * FS) : int(1.1 * FS)])
    print(f"wrote {out}")


S2_LISTEN = ("base", "no_lump", "swept_eq", "py_slit_2mm")


def _s2_render(args):
    variant, m, dyn = args
    return _simulate_variant(variant, m, dyn)[0]["radiated"]


def s2_listen(a) -> None:
    """Step 2's listening set: C4 and G4 at mf, today and with each of the step's probes (the
    reed's lumped volume removed; the blades' swept flow in its place; the slit's air inertia):
    each file alone at -20 LUFS, dry."""
    sys.path.insert(0, str(ROOT / "scripts"))
    from clarinet_depth import write_wav

    out = OUT / "s2_listen"
    jobs = [(v, ob.midi_of(n), "mf") for n in ("C4", "G4") for v in S2_LISTEN]
    with Pool(a.workers) as pool:
        xs = pool.map(_s2_render, jobs, chunksize=1)
    for (v, m, dy), x in zip(jobs, xs, strict=True):
        tag = "today" if v == "base" else v.removeprefix("py_")
        name = f"s2_{ob.name_of(m).replace('#', 's')}_{dy}_{tag}.wav"
        write_wav(out / name, x[int(0.05 * FS) : int(1.1 * FS)])
    print(f"wrote {out}")


# --- step 3's reference: the played reed (Almeida 2002 Fig. 10, Vergez 2003 Fig. 12) ---


def _ref_csv(name: str) -> dict[str, np.ndarray]:
    out: dict = {}
    lines = (ROOT / "data/datasheets" / name).read_text(encoding="utf-8").splitlines()[1:]
    for line in lines:
        k, a, b = line.split(",")
        out.setdefault(k, []).append((float(a), float(b)))
    return {k: np.array(v) for k, v in out.items()}


def opening_figures(t_s: np.ndarray, area: np.ndarray) -> dict:
    """A played reed's opening, cycle by cycle (``t_s`` uniform): its period, the share of it shut,
    the plateau (the open stretch's median past its first quarter), the overshoot after opening
    (the first peak / the plateau), the ringing's frequency (from that peak to the first trough
    after it, a half period), the opening's rise (shut to the first peak) and its fall (from 0.8
    of the plateau down to shut), medians over the whole cycles."""
    dt = float(t_s[1] - t_s[0])
    peak = float(np.max(area))
    shut = area < 0.03 * peak
    ups = np.flatnonzero(shut[:-1] & ~shut[1:]) + 1  # opening instants
    rows = []
    for i0, i1 in zip(ups[:-1], ups[1:], strict=True):
        a = area[i0:i1]
        s = shut[i0:i1]
        open_n = int(np.argmax(s)) if s.any() else len(a)
        op = a[:open_n]
        if open_n < 8:
            continue
        plateau = float(np.median(op[open_n // 4 :]))
        k_pk = int(np.argmax(op[: max(open_n // 3, 2)]))
        rising = np.flatnonzero(np.diff(op[k_pk:]) > 0)
        k_tr = k_pk + int(rising[0]) if rising.size else k_pk
        above = np.flatnonzero(op > 0.8 * plateau)
        rows.append(
            {
                "period_s": (i1 - i0) * dt,
                "shut_share": float(s.mean()),
                "plateau": plateau,
                "overshoot": float(op[k_pk] / plateau),
                "ring_hz": 1.0 / (2 * (k_tr - k_pk) * dt) if k_tr > k_pk else np.nan,
                "rise_s": k_pk * dt,
                "fall_s": (open_n - above[-1]) * dt if above.size else np.nan,
            }
        )
    figs = {k: float(np.nanmedian([r[k] for r in rows])) for k in rows[0]}
    return figs | {"cycles": len(rows)}


def refined_period(x: np.ndarray, period_n: float) -> float:
    """The period (samples) refined on a 16x zero-padded spectrum's peaks at h1-h3 near
    ``period_n``. An opening's period from ``opening_figures`` is a whole number of samples, which
    over ~200 periods put the h10-h15 bins off their harmonics (2026-12-04, docs/OBOE_DEPTH_PLAN.md
    "The radiation": s3-probe's model pressure read 10-29 dB too low there)."""
    n = x.size
    spec = np.abs(np.fft.rfft(np.hanning(n) * (x - x.mean()), 16 * n))
    f = np.fft.rfftfreq(16 * n, 1 / FS)
    g = FS / period_n
    best = []
    for k in (1, 2, 3):
        sel = (f > k * g * 0.94) & (f < k * g * 1.06)
        best.append(f[sel][np.argmax(spec[sel])] / k)
    return float(FS / np.median(best))


def harmonics_db(x: np.ndarray, period_n: float, n_h: int = 15) -> np.ndarray:
    """A periodic signal's harmonics (dB re the first) from a whole number of its periods
    (``period_n`` must be exact to a small fraction of a sample: ``refined_period``)."""
    n_per = int(len(x) // period_n)
    seg = x[: int(round(n_per * period_n))]
    seg = seg - seg.mean()
    spec = np.abs(np.fft.rfft(seg))
    h = np.array([spec[k * n_per] if k * n_per < len(spec) else 0.0 for k in range(1, n_h + 1)])
    return 20 * np.log10(np.maximum(h, 1e-12) / h[0])


def _reference_figures() -> dict:
    f10 = _ref_csv("almeida_2002_fig10.csv")
    f12 = _ref_csv("vergez_2003_fig12.csv")
    out = {}
    for k, v in f10.items():
        t = np.arange(v[0, 0], v[-1, 0], 1e-6)
        a = np.interp(t, v[:, 0], v[:, 1])
        out[f"Almeida 2002 Fig. 10 {k}"] = opening_figures(t, a)
    op = f12["opening_over_s0"]
    x = np.linspace(op[0, 0], op[-1, 0], 4000)
    a = np.interp(x, op[:, 0], op[:, 1])
    out["Vergez 2003 Fig. 12 opening /S0"] = opening_figures(x, a)  # its period in plot widths
    pr = f12["pressure_as_labelled"]
    xp = np.linspace(pr[0, 0], pr[-1, 0], 4000)
    p = np.interp(xp, pr[:, 0], pr[:, 1])
    pc = p - p.mean()
    ac = np.correlate(pc, pc, "full")[len(pc) - 1 :]
    lag = int(np.argmax(ac[800:2600])) + 800  # the second period's peak
    out["Vergez 2003 Fig. 12 pressure"] = {
        "period_points": lag,
        "harmonics_db": _r(harmonics_db(p, lag), 1),
    }
    return out


def _model_figures(args) -> dict:
    note, dyn = args
    out, _split = _simulate_variant("base", ob.midi_of(note), dyn)
    i0, i1 = int(0.5 * FS), int(1.05 * FS)
    area = out["reed"][i0:i1]
    fig = opening_figures(np.arange(area.size) / FS, area)
    mp = out["mouthpiece"][i0:i1]
    return {
        "note": note,
        "dyn": dyn,
        "f0_hz": 1 / fig["period_s"],
        "opening": fig,
        "pressure_harmonics_db": _r(harmonics_db(mp, refined_period(mp, fig["period_s"] * FS)), 1),
    }


def s3_ref(a) -> None:
    """The played reed against its measurements: the opening's figures and the pressure's
    harmonics, the references beside the model's notes near their pitch (F4 ~ the bitten reed's
    ~340 Hz, F#4 / G4 ~ the unbitten's ~377 Hz)."""
    ref_figs = _reference_figures()
    jobs = [(n, d) for n in a.notes for d in ("pp", "mf", "ff")]
    with Pool(a.workers) as pool:
        model = pool.map(_model_figures, jobs, chunksize=1)
    res = {"references": ref_figs, "model": model}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "s3_reference.json").write_text(
        json.dumps(res, indent=1, default=float), encoding="utf-8"
    )
    print(
        "                                  period    shut  plateau overshoot ring_Hz  rise   fall"
    )
    for k, f in ref_figs.items():
        if "period_s" not in f:
            continue
        ms_, mm = (1e3, 1e6) if "Fig. 10" in k else (1.0, 1.0)
        print(
            f"{k:33s} {f['period_s'] * ms_:6.3f} {f['shut_share']:6.3f} {f['plateau'] * mm:7.3f} "
            f"{f['overshoot']:8.2f} {f['ring_hz'] / ms_:7.0f} {f['rise_s'] * ms_:6.3f} "
            f"{f['fall_s'] * ms_:6.3f}"
        )
    for r in model:
        f = r["opening"]
        print(
            f"model {r['note']:4s} {r['dyn']:2s} ({r['f0_hz']:4.0f} Hz)       "
            f"{f['period_s'] * 1e3:6.3f} {f['shut_share']:6.3f} {f['plateau'] * 1e6:7.3f} "
            f"{f['overshoot']:8.2f} {f['ring_hz']:7.0f} {f['rise_s'] * 1e3:6.3f} "
            f"{f['fall_s'] * 1e3:6.3f}"
        )
    print("(Fig. 10 and the model: ms, mm^2, Hz; Fig. 12's opening: plot widths, x S0)")
    print("the pressure's harmonics, dB re h1 (h1..h15):")
    print("  Vergez Fig. 12:", ref_figs["Vergez 2003 Fig. 12 pressure"]["harmonics_db"])
    for r in model:
        print(f"  model {r['note']} {r['dyn']}:", r["pressure_harmonics_db"])
    _s3_plot()


def _s3_plot() -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    f10 = _ref_csv("almeida_2002_fig10.csv")
    f12 = _ref_csv("vergez_2003_fig12.csv")
    fig, axs = plt.subplots(2, 1, figsize=(11, 7))
    for k, v in f10.items():
        axs[0].plot(v[:, 0] * 1e3, v[:, 1] * 1e6, label=f"measured, {k} (Almeida 2002 Fig. 10)")
    for note in ("F#4", "G4"):
        out, _s = _simulate_variant("base", ob.midi_of(note), "mf")
        i0 = int(0.6 * FS)
        seg = out["reed"][i0 : i0 + int(0.006 * FS)]
        axs[0].plot(np.arange(seg.size) / FS * 1e3, seg * 1e6, "--", label=f"model {note} mf")
        mp = out["mouthpiece"][i0 : i0 + int(0.006 * FS)]
        axs[1].plot(np.arange(mp.size) / FS * 1e3, mp / np.ptp(mp), "--", label=f"model {note} mf")
    pr = f12["pressure_as_labelled"]
    axs[1].plot(
        pr[:, 0] * 5.4,
        pr[:, 1] / np.ptp(pr[:, 1]),
        label="measured (Vergez 2003 Fig. 12), its two periods drawn over ~5.4 ms",
    )
    axs[0].set(xlabel="ms", ylabel="opening area (mm^2)")
    axs[1].set(xlabel="ms", ylabel="pressure / its peak to peak")
    for ax in axs:
        ax.legend(fontsize=7)
        ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT / "s3_reference.png", dpi=110)


def _probing_simulate(x_m: float):
    """``double_reed.simulate`` recording the pressure at the bore's node nearest ``x_m`` too (as
    'probe'; step 3's comparison with a sensor after the reed and staple; the source patched)."""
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
    src = src.replace(c, c[:-1] + ', "probe": out_probe}')
    ns = dict(vars(dr))
    exec(compile(src, "<probing simulate>", "exec"), ns)
    return ns["simulate"]


def _probe_job(args) -> dict:
    note, dyn = args
    geo = od.main_oboe()
    m = ob.midi_of(note)
    ev = [air.Event(0.05, m, True, DYN[dyn]), air.Event(1.05, m, False)]
    ctl = od.perform(geo, ev, 1.25, seed=1)
    keep = dr.SMOOTH_S
    if geo.smooth_s is not None:
        dr.SMOOTH_S = geo.smooth_s
    try:
        out = _probing_simulate(od.X_UPPER)(geo.bore(), ctl, geo.reed())
    finally:
        dr.SMOOTH_S = keep
    i0, i1 = int(0.5 * FS), int(1.05 * FS)
    fig = opening_figures(np.arange(i1 - i0) / FS, out["reed"][i0:i1])
    per = refined_period(out["probe"][i0:i1], fig["period_s"] * FS)
    return {
        "note": note,
        "dyn": dyn,
        "at_reed_tip": _r(harmonics_db(out["mouthpiece"][i0:i1], per), 1),
        "at_staple_end": _r(harmonics_db(out["probe"][i0:i1], per), 1),
        "staple_end_pk_pk_pa": float(np.ptp(out["probe"][i0:i1])),
        "mouth_pa": float(np.mean(ctl.mouth_pa[i0:i1])),
    }


def s3_probe(a) -> None:
    """The model's pressure where the references' sensor sat (the bore's beginning, after the reed
    and staple: od.X_UPPER, 75 mm from the tip) against the reed's tip, beside Vergez Fig. 12."""
    jobs = [(n, d) for n in a.notes for d in ("pp", "mf", "ff")]
    with Pool(a.workers) as pool:
        rows = pool.map(_probe_job, jobs, chunksize=1)
    ref_h = _reference_figures()["Vergez 2003 Fig. 12 pressure"]["harmonics_db"]
    (OUT / "s3_probe.json").write_text(
        json.dumps({"vergez_fig12": ref_h, "rows": rows}, indent=1), encoding="utf-8"
    )
    print("dB re h1, h1..h15")
    print(f"  {'Vergez Fig. 12':24s}", ref_h)
    for r in rows:
        print(f"  {r['note']} {r['dyn']} at the reed's tip ", r["at_reed_tip"])
        print(
            f"  {r['note']} {r['dyn']} at the staple's end",
            r["at_staple_end"],
            f"(pk-pk {r['staple_end_pk_pk_pa'] / 1e3:.1f} kPa,",
            f"mouth {r['mouth_pa'] / 1e3:.2f} kPa)",
        )


def _transfer_job(args) -> dict:
    note, dyn = args
    from varimu.woodwind import reference as rf

    m = ob.midi_of(note)
    out, _s = _simulate_variant("base", m, dyn)
    x = out["radiated"][int(0.5 * FS) : int(1.0 * FS)]
    t = rf.tone(x, FS, air.hz(m))
    return {"note": note, "dyn": dyn, "radiated": _r(t.harmonics_db[:15] - t.harmonics_db[0], 1)}


def s3_transfer(a) -> None:
    """The path from the bore to the listener, model against reality, per harmonic: the radiated
    harmonics (re h1) minus the pressure's at the bore's beginning. Real: Iowa's oboe over Vergez
    et al.'s measured pressure (Fig. 12; another oboe, reed and dynamic: a rough reference);
    model: its radiated sound over its pressure at the staple's end (``s3-probe``'s)."""
    from varimu.woodwind import reference as rf

    probe = json.loads((OUT / "s3_probe.json").read_text(encoding="utf-8"))
    real_int = np.array(probe["vergez_fig12"])
    jobs = [(r["note"], r["dyn"]) for r in probe["rows"] if r["dyn"] in ("mf", "ff")]
    with Pool(a.workers) as pool:
        rad = pool.map(_transfer_job, jobs, chunksize=1)
    iowa = {dy: rf.reference_tones(dy, rf.OBOE, verify_cents=60) for dy in ("mf", "ff")}
    rows = []
    for r in rad:
        m = ob.midi_of(r["note"])
        h_io = iowa[r["dyn"]][m].harmonics_db[:15]
        h_io = h_io - h_io[0]
        mod_int = np.array(
            next(
                x["at_staple_end"]
                for x in probe["rows"]
                if x["note"] == r["note"] and x["dyn"] == r["dyn"]
            )  # fmt: skip
        )
        t_real = h_io - real_int
        t_model = np.array(r["radiated"]) - mod_int
        rows.append(
            {
                "note": r["note"], "dyn": r["dyn"], "iowa_radiated": _r(h_io, 1),
                "model_radiated": r["radiated"], "transfer_real": _r(t_real, 1),
                "transfer_model": _r(t_model, 1), "model_minus_real": _r(t_model - t_real, 1),
            }
        )  # fmt: skip
    (OUT / "s3_transfer.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    for r in rows:
        d = np.array(r["model_minus_real"])
        print(
            f"{r['note']} {r['dyn']}: model - real transfer, h2-h4 {np.mean(d[1:4]):+.1f} dB, "
            f"h5-h9 {np.mean(d[4:9]):+.1f}, h10-h15 {np.mean(d[9:15]):+.1f}"
        )


def main() -> None:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = p.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("s0")
    q.add_argument("--notes", nargs="+", default=list(NOTES))
    q.add_argument("--variants", nargs="+")
    q.add_argument("--name", default="s0")
    q.add_argument("--workers", type=int, default=12)
    q = sub.add_parser("s0-listen")
    q.add_argument("--notes", nargs="+", default=["C4", "A4"])
    q.add_argument("--workers", type=int, default=6)
    sub.add_parser("s1")
    q = sub.add_parser("s1-cone")
    q.add_argument("--workers", type=int, default=4)
    q = sub.add_parser("s1-listen")
    q.add_argument("--workers", type=int, default=6)
    q = sub.add_parser("s2-listen")
    q.add_argument("--workers", type=int, default=8)
    q = sub.add_parser("s3-ref")
    q.add_argument("--notes", nargs="+", default=["F4", "F#4", "G4"])
    q.add_argument("--workers", type=int, default=9)
    q = sub.add_parser("s3-probe")
    q.add_argument("--notes", nargs="+", default=["G4", "F#4"])
    q.add_argument("--workers", type=int, default=6)
    q = sub.add_parser("s3-transfer")
    q.add_argument("--workers", type=int, default=4)
    a = p.parse_args()
    cmds = {
        "s3-transfer": s3_transfer,
        "s3-probe": s3_probe,
        "s3-ref": s3_ref,
        "s0": s0, "s0-listen": s0_listen, "s1": s1, "s1-cone": s1_cone, "s1-listen": s1_listen,
        "s2-listen": s2_listen,
    }  # fmt: skip
    cmds[a.cmd](a)


# --- step 1 on the plain cone ------------------------------------------------------------------


def _cone_reeds():
    """O3's reed (the main oboe's A#3 at mf: p_M 13 kPa, 1397 Hz, 3000 1/s, today's lips) and the
    same with the measured closure."""
    from dataclasses import replace

    from varimu.woodwind.depth import double as dd

    base = dd.lipped(13e3, "shrink", f_hz=1397.0, damping_s=3000.0, smooth=0.1)
    meas = replace(
        base,
        side_share=dr.MEASURED_SIDE_SHARE,
        side_stiffness=dr.MEASURED_SIDE_STIFFNESS,
        smooth=dr.MEASURED_SMOOTH_S,
    )
    return {"today": base, "measured": meas}


def _cone_job(args) -> dict:
    sys.path.insert(0, str(ROOT / "scripts"))
    from dataclasses import replace

    import oboe_depth as od3

    from varimu.woodwind.depth import double as dd

    name, tube = args
    bore, _c = od3.o3_bore()
    vol = 0.0756e-6 if tube == "reed" else 0.0
    r = replace(_cone_reeds()[name], volume_m3=vol)
    pk, _f, _z = dd.peaks(bore, vol)
    f1, z1 = pk[0]
    gs = np.linspace(0.12, 0.6, 961)
    g_cond = np.array([dd.conductance(g * r.p_m_pa, r) for g in gs])
    cross = np.flatnonzero(-g_cond >= 1 / z1)
    st = dd.staircase(bore, r, od3.O3_GAMMAS, f1, hold_s=0.5)
    sc = {
        d: [
            (s.gamma, round(s.a1, 4), s.regime, round(s.ratio, 3) if np.isfinite(s.ratio) else None)
            for s in st[d]
        ]
        for d in ("up", "down")
    }
    atk = [od3.attack(bore, r, g, f1=f1) for g in od3.ATTACK_GAMMAS]
    spectra = {}
    for x in atk:  # the source: the mouthpiece pressure's bands at each attack's end
        mp = x["out"]["mouthpiece"][-int(0.3 * FS) :]
        spectra[x["gamma"]] = _r(ref.tone(mp, FS, f1).bands_db, 1)
    return {
        "reed": name, "tube": tube, "f2_over_f1": round(pk[1][0] / f1, 4),
        "flow_max_gamma": round(dd.key_points(r)["max_over_pm"], 3),
        "static_threshold": float(gs[cross[0]]) if cross.size else None,
        "staircase": sc, "window": od3.first_window(sc),
        "attacks": [(x["gamma"], x["regime"], round(x["a1"], 3)) for x in atk],
        "mouthpiece_bands": spectra,
    }  # fmt: skip


def s1_cone(a) -> None:
    """Step 1 on the plain cone (O3's frustum, alone and with the reed's volume): today's reed
    against the measured closure; and the driven reed against its static law on a slow ramp."""
    from varimu.woodwind.depth import double as dd

    res: dict = {}
    n = int(4.0 * FS)
    mouth = np.linspace(0, 40e3, n)
    for name, r in _cone_reeds().items():
        r2 = r.__class__(**{**r.__dict__, "f_hz": 2500.0})
        dyn = dd.drive(mouth, np.zeros(n), r2)
        qs = dd.flow_at(mouth, r2)
        m = (mouth > 1e3) & (mouth < 35e3)
        res[f"drive vs static ({name})"] = round(
            float(np.max(np.abs(dyn["q"][m] - qs[m])) / qs.max()), 5
        )
    jobs = [(rn, t) for rn in _cone_reeds() for t in ("plain", "reed")]
    with Pool(a.workers) as pool:
        runs = pool.map(_cone_job, jobs, chunksize=1)
    res["runs"] = runs
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "s1_cone.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    for k, v in res.items():
        if k != "runs":
            print(k, v)
    for r in runs:
        print(
            f"{r['reed']:9s} {r['tube']:5s} f2/f1 {r['f2_over_f1']} flow max {r['flow_max_gamma']} "
            f"static thr {r['static_threshold']} window {r['window']}"
        )
        print("   attacks", r["attacks"])
        print("   mouthpiece bands at 0.29 / 0.31:", r["mouthpiece_bands"].get(0.29),
              r["mouthpiece_bands"].get(0.31))  # fmt: skip


if __name__ == "__main__":
    main()
