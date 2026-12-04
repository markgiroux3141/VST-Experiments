"""The oboe taken apart: O0, O1 and O3 of docs/OBOE_DEPTH_PLAN.md (the clarinet's ladder).

    uv run --extra fast --extra listen python scripts/oboe_depth.py o1      # the reed alone, quasi-static
    uv run --extra fast --extra listen python scripts/oboe_depth.py o0      # the main oboe's low notes
    uv run --extra fast --extra listen python scripts/oboe_depth.py o3      # the reed on a plain cone
    uv run --extra fast --extra listen python scripts/oboe_depth.py listen  # the listening files

-> reports/woodwind/oboe_depth/<o0|o1|o3|listen>/ (results.json, plots, WAVs at -20 LUFS; README.md).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from varimu.woodwind import air  # noqa: E402
from varimu.woodwind import double_reed as dr  # noqa: E402
from varimu.woodwind.depth import double as dd  # noqa: E402
from varimu.woodwind.depth import measures as ms  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "oboe_depth"
FS = air.FS_SIM
LOW = ("A#3", "B3", "C4", "C#4", "D4", "D#4", "E4", "F4", "F#4", "G4")
DYN = {"pp": 0.0, "mp": 1 / 3, "mf": 2 / 3, "f": 0.85, "ff": 1.0}


def plt():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as p

    return p


def write_wav(path: Path, x: np.ndarray, fs: int = FS) -> dict:
    from clarinet_depth import write_wav as ww  # the clarinet ladder's: dry, 48 kHz, -20 LUFS

    return ww(path, x, fs)


def jdump(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, default=float), encoding="utf-8")


# --- O1: the reed alone, quasi-static ------------------------------------------------------------


def measured() -> dict:
    rows = (
        (ROOT / "data/datasheets/almeida_2007_fig13.csv")
        .read_text(encoding="utf-8")
        .splitlines()[1:]
    )
    out: dict = {}
    for line in rows:
        kind, br, _i, dp, q = line.split(",")
        out.setdefault((kind, br), []).append((float(dp), float(q)))
    return {k: np.array(v) for k, v in out.items()}


def oboe_low_settings() -> dict:
    """Each low note's reed (p_M, f, damping, smoothing) and breath at pp-ff, the main oboe's."""
    from varimu.woodwind import oboe as ob
    from varimu.woodwind import oboe_design as od

    geo = od.main_oboe()
    res = {}
    for n in LOW:
        m = ob.midi_of(n)
        res[n] = {
            d: {"mouth_pa": geo.breath_at(m, v), "p_m_pa": geo.lip_pressure_at(m, v),
                "f_hz": geo.embouchure_at(m, v), "damping_s": geo.damping_at(m, v),
                "smooth": geo.smoothing_at(m, v)}
            for d, v in DYN.items()
        }  # fmt: skip
    return res


def o1() -> dict:
    out = OUT / "o1"
    data = measured()
    res: dict = {"source": "Almeida, Vergez & Causse 2007 (arXiv physics/0607011), Fig. 13 / 15"}
    # 1. the measured curve's own figures
    for br in ("rising", "falling"):
        d = data[("measured", br)]
        k = int(np.argmax(d[:, 1]))
        res[f"measured_{br}"] = {"n": len(d), "dp_max_pa": d[k, 0], "q_max_m3_s": d[k, 1]}
    # 2. the engine's law against the markers: per branch, the paper's parameters, with and without
    # the recovery and the closure's smoothing; rms over the markers up to the paper's p_M
    variants = {
        "engine (C_P 0.8, smooth 0.1)": {},
        "no smoothing (C_P 0.8, smooth 0)": {"smooth": 0.0},
        "elementary (C_P 0, smooth 0)": {"c_p": 0.0, "smooth": 0.0},
        "elementary + smooth 0.1": {"c_p": 0.0},
    }
    res["fits"] = {}
    for br, base in (("rising", dd.ALMEIDA_RISING), ("falling", dd.ALMEIDA_FALLING)):
        d = data[("measured", br)]
        m = (d[:, 0] > 0) & (d[:, 0] < 0.9 * base.p_m_pa)
        for name, kw in variants.items():
            from dataclasses import replace

            r = replace(base, **kw)
            q = dd.flow_at(d[m, 0], r)
            kp = dd.key_points(r)
            res["fits"][f"{br}: {name}"] = {
                "rms_l_s": float(np.sqrt(np.mean((q - d[m, 1]) ** 2)) * 1e3),
                "bias_l_s": float(np.mean(q - d[m, 1]) * 1e3),
                "max_over_pm": kp["max_over_pm"], "dp_max_pa": kp["dp_max_pa"],
                "q_max_l_s": kp["q_max_m3_s"] * 1e3, "recovery_at_max": kp["recovery_at_max"],
            }  # fmt: skip
        # the paper's own recovery curve (Fig. 15) against ours
        pc = data[("fig15_recovery", "increasing" if br == "rising" else "decreasing")]
        for name, kw in (("engine", {}), ("engine without smoothing", {"smooth": 0.0})):
            q = dd.flow_at(pc[:, 0], replace(base, **kw))
            res["fits"][f"{br}: {name} vs the paper's Fig. 15 curve"] = {
                "rms_l_s": float(np.sqrt(np.mean((q - pc[:, 1]) ** 2)) * 1e3)
            }
        pe = data[("fig13_elementary", "increasing" if br == "rising" else "decreasing")]
        q = dd.flow_at(pe[:, 0], replace(base, c_p=0.0, smooth=0.0))
        res["fits"][f"{br}: elementary vs the paper's Fig. 13 curve"] = {
            "rms_l_s": float(np.sqrt(np.mean((q - pe[:, 1]) ** 2)) * 1e3)
        }
    # 3. the dynamic reed on a slow ramp (the engine's lines, downstream imposed at 0) vs the static
    r = dd.ALMEIDA_RISING
    n = int(4.0 * FS)
    mouth = np.linspace(0, 40e3, n)
    dyn = dd.drive(mouth, np.zeros(n), r)
    qs = dd.flow_at(mouth, r)
    m = (mouth > 1e3) & (mouth < 0.95 * r.p_m_pa)
    res["dynamic_vs_static"] = {
        "ramp": "0-40 kPa over 4 s, reed 2500 Hz / 3000 1/s",
        "max_err_rel_qmax": float(np.max(np.abs(dyn["q"][m] - qs[m])) / qs.max()),
    }
    # 4. lips: the main oboe's low notes under each lip law
    sett = oboe_low_settings()
    res["oboe_low"] = {}
    for n_, per in sett.items():
        for dyn_, s in per.items():
            for law in dd.LIP_LAWS:
                rr = dd.lipped(s["p_m_pa"], law, smooth=s["smooth"])
                kp = dd.key_points(rr)
                g = dd.conductance(s["mouth_pa"], rr)
                res["oboe_low"][f"{n_} {dyn_} {law}"] = {
                    "gamma": s["mouth_pa"] / s["p_m_pa"], "max_over_pm": kp["max_over_pm"],
                    "breath_over_max": s["mouth_pa"] / kp["dp_max_pa"],
                    "q_l_s": float(dd.flow_at(np.array([s["mouth_pa"]]), rr)[0] * 1e3),
                    "q_max_l_s": kp["q_max_m3_s"] * 1e3, "s0_mm2": rr.s0_m2 * 1e6,
                    "k_s": rr.k_s, "conductance_m3_s_pa": g,
                    "recovery_at_max": kp["recovery_at_max"],
                }  # fmt: skip
    # the shape of each law at a typical low note (C4 mf), normalized by the maximum (their Fig. 12)
    p = plt()
    fig, axs = p.subplots(1, 2, figsize=(12, 4.5))
    for br, col in (("rising", "tab:blue"), ("falling", "tab:cyan")):
        d = data[("measured", br)]
        axs[0].plot(d[:, 0] / 1e3, d[:, 1] * 1e3, ".", ms=1.5, color=col, label=f"measured {br}")
    for br, base, sty in (
        ("rising", dd.ALMEIDA_RISING, "-"),
        ("falling", dd.ALMEIDA_FALLING, "--"),
    ):
        from dataclasses import replace

        c = dd.static_curve(base)
        axs[0].plot(c["dp"] / 1e3, c["q"] * 1e3, "k" + sty, lw=1, label=f"engine law, {br} params")
        c = dd.static_curve(replace(base, c_p=0.0, smooth=0.0))
        axs[0].plot(c["dp"] / 1e3, c["q"] * 1e3, "r" + sty, lw=0.8, label=f"elementary, {br}")
    axs[0].set(
        xlabel="dp_r, kPa", ylabel="q, l/s", title="the reed without lips: engine vs measured"
    )
    axs[0].legend(fontsize=7)
    axs[0].grid(alpha=0.3)
    s = sett["C4"]["mf"]
    d = data[("measured", "rising")]
    k = int(np.argmax(d[:, 1]))
    axs[1].plot(
        d[:, 0] / d[k, 0],
        d[:, 1] / d[k, 1],
        ".",
        ms=1.5,
        color="tab:blue",
        label="measured, no lips",
    )
    for law in dd.LIP_LAWS:
        rr = dd.lipped(s["p_m_pa"], law, smooth=s["smooth"])
        c = dd.static_curve(rr)
        kp = dd.key_points(rr)
        axs[1].plot(c["dp"] / kp["dp_max_pa"], c["q"] / kp["q_max_m3_s"], lw=1,
                    label=f"{law}: max at p_M/{1 / kp['max_over_pm']:.2f}")  # fmt: skip
        axs[1].axvline(
            s["mouth_pa"] / kp["dp_max_pa"], lw=0.6, ls=":", color=axs[1].lines[-1].get_color()
        )
    axs[1].set(xlabel="dp / dp at the maximum", ylabel="q / q_max", xlim=(0, 6),
               title=f"lip laws at C4 mf (p_M {s['p_m_pa'] / 1e3:.0f} kPa); dotted: its breath")  # fmt: skip
    axs[1].legend(fontsize=7)
    axs[1].grid(alpha=0.3)
    fig.tight_layout()
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / "characteristic.png", dpi=100)
    p.close(fig)
    jdump(out / "results.json", res)
    for k, v in res["fits"].items():
        print(f"{k:55s} {json.dumps({a: round(b, 4) for a, b in v.items()})}")
    print("dynamic vs static:", res["dynamic_vs_static"])
    for k in ("C4 mf", "A#3 mf", "D4 mf", "C#4 mf"):
        for law in dd.LIP_LAWS:
            v = res["oboe_low"][f"{k} {law}"]
            print(f"{k} {law:9s} gamma {v['gamma']:.3f} max at p_M/{1 / v['max_over_pm']:.2f} "
                  f"breath/max {v['breath_over_max']:.2f} q {v['q_l_s']:.3f} l/s (max {v['q_max_l_s']:.3f}) "
                  f"S0 {v['s0_mm2']:.2f} mm2 k_s {v['k_s']:.3g} G {v['conductance_m3_s_pa']:.3g}")  # fmt: skip
    return res


# --- O0: the main oboe's low notes ---------------------------------------------------------------


def _note_job(args) -> dict:
    """One note tongued from silence at a dynamic, held 1.0 s (the clarinet's ``notes_audit``):
    the whole-note audit on the radiated sound, its level, breath and pitch. ``law`` (optional
    4th item; a probe, docs/OBOE_DEPTH_PLAN.md O3): the reed's opening at rest under the lips by
    a lip law of ``depth.double.lipped`` at the note's mf p_M (k_s = p_M / S0; the embouchure
    cells, found for "shrink", unchanged)."""
    from varimu.woodwind import audit
    from varimu.woodwind import oboe as ob
    from varimu.woodwind import oboe_design as od

    name, dyn, seed = args[:3]
    law = args[3] if len(args) > 3 else "shrink"
    geo = od.main_oboe()
    m = ob.midi_of(name)
    ev = [air.Event(0.05, m, True, DYN[dyn]), air.Event(1.05, m, False)]
    ctl = od.perform(geo, ev, 1.25, seed=seed)
    keep = dr.K_S_PA_M2
    try:
        dr.K_S_PA_M2 = dd.lipped(geo.lip_pressure_at(m, DYN["mf"]), law).k_s
        out = od.simulate(geo, ctl)
    finally:
        dr.K_S_PA_M2 = keep
    a = audit.audit(out["radiated"], FS, [(m, 0.05, 1.05)])[0]
    i0, i1 = int(0.5 * FS), int(1.0 * FS)
    rad = out["radiated"][i0:i1]
    return {
        "note": name, "midi": m, "dyn": dyn, "seed": seed, "law": law,
        "flow_l_s": round(float(np.mean(out["flow"][i0:i1])) * 1e3, 4),
        "mouth_kpa": round(float(np.median(ctl.mouth_pa[i0:i1])) / 1e3, 3),
        "spl_db": round(float(20 * np.log10(max(np.sqrt(np.mean(rad**2)), 1e-9) / 2e-5)), 2),
        "faults": audit.faults(a), "breaks": a.get("breaks"), "cents": a.get("cents_median"),
        "off_pct": a.get("off_pct"), "range_c": a.get("range_c"), "wobble_c": a.get("wobble_c"),
        "aperiodic_db": a.get("aperiodic_db"),
    }  # fmt: skip


def _depth_job(args) -> dict:
    """A low note's fingering with its mf embouchure held: the tube's peaks, the linear analysis
    per gamma and a staircase up and down (the clarinet's D0 on the oboe)."""
    from varimu.woodwind import oboe as ob
    from varimu.woodwind import oboe_design as od
    from varimu.woodwind.fable import reeds as fr

    name, dyn = args
    geo = od.main_oboe()
    m = ob.midi_of(name)
    v = DYN[dyn]
    r = dd.DoubleParams(
        p_m_pa=geo.lip_pressure_at(m, v), f_hz=geo.embouchure_at(m, v),
        damping_s=geo.damping_at(m, v), smooth=geo.smoothing_at(m, v), volume_m3=geo.reed_volume_m3,
    )  # fmt: skip
    bore = geo.bore()
    area = fr.oboe_areas(geo, m)
    pk, _f, _z = dd.peaks(bore, r.volume_m3, area)
    f_note = air.hz(m)
    f1 = min(pk, key=lambda q: abs(math.log(q[0] / f_note)))[0]
    k1 = [p[0] for p in pk].index(f1)
    gam_lsa = np.round(np.arange(0.14, 0.50, 0.01), 3)
    rows = dd.lsa(bore, r, gam_lsa, area)
    thr = dd.lsa_threshold(rows, k1)
    breath = geo.breath_at(m, v) / r.p_m_pa
    g_st = np.round(np.arange(0.14, 0.50, 0.01), 3)
    st = dd.staircase(bore, r, g_st, f1, hold_s=0.5, hole_area=area)
    on = ms.onset(st, thr)
    kp = dd.key_points(dd.lipped(r.p_m_pa, "shrink", smooth=r.smooth))
    return {
        "note": name, "dyn": dyn, "reed": r.__dict__, "breath_gamma": breath,
        "peaks": [(round(a, 1), round(b / ms.z_c(bore), 2)) for a, b in pk[:5]],
        "f_note_hz": f_note, "f1_hz": f1, "z1_over_z2_db": 20 * math.log10(pk[k1][1] / pk[k1 + 1][1]) if k1 + 1 < len(pk) else None,
        "f2_over_f1": pk[k1 + 1][0] / f1 if k1 + 1 < len(pk) else None,
        "flow_max_gamma": kp["max_over_pm"], "lsa_threshold": thr,
        "first_unstable": dd.first_unstable(rows), "lsa": rows, "onset": on,
        "staircase": {d: [(s.gamma, round(s.a1, 4), s.regime, round(s.ratio, 3) if np.isfinite(s.ratio) else None,
                           round(s.shut_share, 3), s.settled) for s in st[d]] for d in ("up", "down")},
    }  # fmt: skip


def o0(a) -> dict:
    out = OUT / "o0"
    seeds = (1, 2, 3)
    jobs = [(n, d, s) for n in LOW for d in DYN for s in seeds]
    djobs = [(n, "mf") for n in ("A#3", "B3", "C4", "C#4", "D4", "E4", "G4")] + [
        (n, d) for n in ("A#3", "C4") for d in ("pp", "ff")
    ]
    with Pool(a.workers) as pool:
        rows = pool.map(_note_job, jobs)
        depth = pool.map(_depth_job, djobs, chunksize=1)
    iowa = json.loads((ROOT / "reports/woodwind/loudness/iowa.json").read_text())["oboe"]
    res: dict = {"rows": rows, "depth": depth, "summary": {}}
    faulted = [r for r in rows if r["faults"]]
    res["summary"]["faulted"] = f"{len(faulted)} of {len(rows)}"
    res["summary"]["by_note"] = {
        n: {
            d: sum(bool(r["faults"]) for r in rows if r["note"] == n and r["dyn"] == d) for d in DYN
        }
        for n in LOW
    }
    res["summary"]["faults"] = sorted(
        f"{r['note']} {r['dyn']} s{r['seed']}: {','.join(r['faults'])}" for r in faulted
    )
    lv = {}
    for n in LOW:
        lv[n] = {
            d: float(np.median([r["spl_db"] for r in rows if r["note"] == n and r["dyn"] == d]))
            for d in DYN
        }
    steps = {
        n: {"mf-pp": lv[n]["mf"] - lv[n]["pp"], "ff-mf": lv[n]["ff"] - lv[n]["mf"],
            "iowa_mf-pp": (iowa["notes"].get(n) or {}).get("mf", np.nan) - (iowa["notes"].get(n) or {}).get("pp", np.nan),
            "iowa_ff-mf": (iowa["notes"].get(n) or {}).get("ff", np.nan) - (iowa["notes"].get(n) or {}).get("mf", np.nan)}
        for n in LOW
    }  # fmt: skip
    res["summary"]["levels_db"] = lv
    res["summary"]["steps_db"] = steps
    jdump(out / "results.json", res)
    print("faulted:", res["summary"]["faulted"])
    for n in LOW:
        print(f"{n:4s} faults {res['summary']['by_note'][n]}  mf-pp {steps[n]['mf-pp']:5.1f} "
              f"(iowa {steps[n]['iowa_mf-pp']:5.1f})  ff-mf {steps[n]['ff-mf']:5.1f} (iowa {steps[n]['iowa_ff-mf']:5.1f})")  # fmt: skip
    for f in res["summary"]["faults"]:
        print("  ", f)
    for d in depth:
        o = d["onset"]
        print(f"{d['note']:4s} {d['dyn']}: breath gamma {d['breath_gamma']:.3f}, flow max {d['flow_max_gamma']:.3f}, "
              f"LSA threshold {d['lsa_threshold']:.3f}, on {o['gamma_on']} ({o['regime_on']}), off {o['gamma_off']} "
              f"({o['regime_off']}), kind {o.get('kind')}; f2/f1 {d['f2_over_f1']:.3f}, Z1/Z2 {d['z1_over_z2_db']:.1f} dB")  # fmt: skip
    return res


# --- O3: the reed on a plain cone ----------------------------------------------------------------

# The main oboe's A#3 at mf (its reed, lips and breath: oboe_low_settings), by lip law; the
# elementary characteristic (no recovery, no smoothing) is the theory's reed (Dalmont, Gilbert &
# Kergomard 2000; flow maximum at p_M / 3).
A3_REED = {"p_m_pa": 13e3, "f_hz": 1397.0, "damping_s": 3000.0, "smooth": 0.1}
O3_REEDS = {
    "today": ("shrink", {}),
    "kept": ("scaled_sc", {}),
    "free": ("free", {}),
    "open2": ("open2", {}),
    "elementary": ("shrink", {"c_p": 0.0, "smooth": 0.0}),
    "elementary_qs": (
        "shrink",
        {"c_p": 0.0, "smooth": 0.0, "f_hz": 8000.0, "damping_s": 2 * math.pi * 8000.0},
    ),
}
O3_TUBES = ("plain", "reed")  # the frustum alone; with the main oboe's reed volume (0.0756 cm^3)
O3_GAMMAS = np.round(np.arange(0.12, 0.5501, 0.01), 3)
ATTACK_GAMMAS = (0.25, 0.27, 0.29, 0.31, 0.33, 0.36)


def o3_reed(name: str, volume_m3: float) -> dd.DoubleParams:
    law, kw = O3_REEDS[name]
    base = {k: v for k, v in A3_REED.items() if k != "p_m_pa"} | kw
    return dd.lipped(A3_REED["p_m_pa"], law, volume_m3=volume_m3, **base)


def o3_bore():
    c = dd.oboe_cone()
    return dd.cone(c["length_m"], c["tan_half_angle"], c["apex_above_tip_m"]), c


def attack(bore, r: dd.DoubleParams, gamma: float, seconds: float = 1.3, f1: float = 230.0) -> dict:
    """A tongued note at gamma, the main oboe's attack (``double_reed.perform``'s: the breath built
    behind the tongue to gamma p_M + ATTACK_OVER_PA over BREATH_ON_S, the tongue off at
    TONGUE_DELAY_S over TONGUE_MOVE_S, the overshoot falling over ATTACK_FALL_S): the regime held at
    the end, and when it settled."""
    n = int(seconds * FS)
    t = np.arange(n) / FS
    steady = gamma * r.p_m_pa
    mouth = np.where(t < dr.BREATH_ON_S, t / dr.BREATH_ON_S, 1.0) * (steady + dr.ATTACK_OVER_PA)
    t_rel = dr.TONGUE_DELAY_S + dr.TONGUE_MOVE_S
    fall = np.clip((t - t_rel) / dr.ATTACK_FALL_S, 0, 1)
    mouth = np.where(t >= t_rel, steady + dr.ATTACK_OVER_PA * (1 - fall), mouth)
    tongue = np.clip(1 - (t - dr.TONGUE_DELAY_S) / dr.TONGUE_MOVE_S, 0, 1)
    nh = len(bore.hole_x_m)
    ctl = dr.ReedControls(mouth, tongue, np.zeros((n, nh)))
    reed = dr.Reed(p_m_pa=r.p_m_pa, volume_m3=r.volume_m3, f_hz=r.f_hz, damping_s=r.damping_s)
    from varimu.woodwind import reed_rust

    with dd.engine_double(r):
        out = reed_rust.simulate_double(bore, ctl, reed)
    mp = out["mouthpiece"]
    sl = slice(n - int(0.3 * FS), n)
    s = ms.steady(mp[sl], out["reed"][sl], gamma, r.p_m_pa, f1, r.f_hz)
    return {"gamma": gamma, "regime": s.regime, "ratio": s.ratio, "a1": s.a1, "out": out}


def _o3_job(args) -> dict:
    reed_name, tube = args
    bore, geo = o3_bore()
    vol = 0.0756e-6 if tube == "reed" else 0.0
    r = o3_reed(reed_name, vol)
    pk, _f, _z = dd.peaks(bore, vol)
    f1, z1 = pk[0]
    rows = dd.lsa(bore, r, O3_GAMMAS)
    thr = dd.lsa_threshold(rows, 0)
    # the quasi-static first-peak threshold: the reed's negative conductance meets 1 / Z1
    gs = np.linspace(0.12, 0.6, 961)
    g_cond = np.array([dd.conductance(g * r.p_m_pa, r) for g in gs])
    cross = np.flatnonzero(-g_cond >= 1 / z1)
    static_thr = float(gs[cross[0]]) if cross.size else float("nan")
    kp = dd.key_points(r)
    st = dd.staircase(bore, r, O3_GAMMAS, f1, hold_s=0.5)
    on = ms.onset(st, thr)
    atk = [attack(bore, r, g, f1=f1) for g in ATTACK_GAMMAS]
    return {
        "reed": reed_name, "tube": tube, "params": r.__dict__,
        "peaks": [(round(a, 1), round(b / ms.z_c(bore), 2)) for a, b in pk[:5]],
        "f2_over_f1": pk[1][0] / f1, "z1_over_z2_db": 20 * math.log10(z1 / pk[1][1]),
        "flow_max_gamma": kp["max_over_pm"], "static_threshold": static_thr, "lsa_threshold": thr,
        "first_unstable": dd.first_unstable(rows), "onset": on,
        "staircase": {d: [(s.gamma, round(s.a1, 4), s.regime, round(s.ratio, 3) if np.isfinite(s.ratio) else None,
                           round(s.shut_share, 3), s.settled) for s in st[d]] for d in ("up", "down")},
        "attacks": [{k: v for k, v in x.items() if k != "out"} for x in atk],
    }  # fmt: skip


def plot_staircases(panels: dict, path: Path, title: str) -> None:
    """Per panel, each run's staircase: the first register's amplitude as a line (up solid, down
    dashed, one colour per run), other regimes as crosses; the LSA threshold dotted."""
    p = plt()
    fig, axs = p.subplots(len(panels), 1, figsize=(9, 3.6 * len(panels)), sharex=True, squeeze=False)
    for ax, (key, runs) in zip(axs[:, 0], panels.items(), strict=True):
        for i, r in enumerate(runs):
            col = f"C{i}"
            for d, sty in (("up", "-"), ("down", "--")):
                pts = r["staircase"][d]
                g = np.array([q[0] for q in pts])
                a1 = np.array([q[1] if q[2] == "first" else np.nan for q in pts])
                ax.plot(g, a1, sty, color=col, lw=1.2, label=r.get("label", r["reed"]) if d == "up" else None)
                oth = [(q[0], q[1]) for q in pts if q[2] not in ("first", "silent") and q[1] > 0.005]
                if oth:
                    ax.plot(*zip(*oth), "x" if d == "up" else "+", color=col, ms=4)
            ax.axvline(r["lsa_threshold"], color=col, lw=0.7, ls=":")
        ax.axvspan(0.29, 0.31, color="0.88", label="the oboe's low-note breath")
        ax.set(ylabel="first register a1 / p_M", title=title.format(key) + ": up solid, down dashed, "
               "other regimes x / +, LSA threshold dotted")  # fmt: skip
        ax.legend(fontsize=7, ncol=3)
        ax.grid(alpha=0.3)
    axs[-1, 0].set_xlabel("gamma = mouth / p_M")
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=100)
    p.close(fig)


def first_window(st: dict) -> dict:
    """The first register's strong window from a staircase: on the way down, the contiguous run of
    'first' steps (a1 > 0.1) that holds the most steps (its ends: the fold and the cap); on the way
    up, where it starts and stops."""
    out = {}
    for d in ("up", "down"):
        runs, cur = [], []
        for q in st[d]:
            if q[2] == "first" and q[1] > 0.1:
                cur.append(q)
            elif cur:
                runs.append(cur)
                cur = []
        if cur:
            runs.append(cur)
        best = max(runs, key=len) if runs else []
        out[d] = (best[0][0], best[-1][0], round(20 * math.log10(max(q[1] for q in best) / best[0][1]), 1)) if best else None
    return out


HARM_VOLUMES_CM3 = (0.0, 0.02, 0.04, 0.06, 0.0756, 0.09, 0.11)


def _harm_job(args) -> dict:
    reed_name, vol_cm3 = args
    bore, _c = o3_bore()
    r = o3_reed(reed_name, vol_cm3 * 1e-6)
    pk, _f, _z = dd.peaks(bore, r.volume_m3)
    f1 = pk[0][0]
    st = dd.staircase(bore, r, O3_GAMMAS, f1, hold_s=0.5)
    rows = dd.lsa(bore, r, np.round(np.arange(0.2, 0.5, 0.02), 3))
    sc = {d: [(s.gamma, round(s.a1, 4), s.regime, round(s.ratio, 3) if np.isfinite(s.ratio) else None)
              for s in st[d]] for d in ("up", "down")}  # fmt: skip
    return {
        "reed": reed_name, "volume_cm3": vol_cm3, "f2_over_f1": pk[1][0] / f1,
        "label": f"{reed_name} f2/f1 {pk[1][0] / f1:.3f}", "lsa_threshold": dd.lsa_threshold(rows, 0),
        "staircase": sc, "window": first_window(sc),
        "at_breath": {d: [(q[0], q[2], q[3]) for q in sc[d] if 0.285 < q[0] < 0.315] for d in sc},
    }  # fmt: skip


def harm(a) -> dict:
    """The first register's window on the cone against its harmonicity (the reed's volume steps
    f2 / f1 from the plain frustum's 2.017 through 2.000), today's reed and the measured opening."""
    jobs = [(rn, v) for rn in ("today", "free") for v in HARM_VOLUMES_CM3]
    with Pool(a.workers) as pool:
        res = pool.map(_harm_job, jobs, chunksize=1)
    jdump(OUT / "o3" / "harmonicity.json", res)
    plot_staircases({rn: [r for r in res if r["reed"] == rn] for rn in ("today", "free")},
                    OUT / "o3" / "harmonicity.png", "cone, reed {}")  # fmt: skip
    for r in res:
        print(f"{r['reed']:6s} vol {r['volume_cm3']:.4f} f2/f1 {r['f2_over_f1']:.4f} LSA {r['lsa_threshold']:.3f} "
              f"window up {r['window']['up']} down {r['window']['down']} at breath {r['at_breath']['down']}")  # fmt: skip
    return {"runs": res}


def o3(a) -> dict:
    out = OUT / "o3"
    prev = out / "results.json"
    keep = []
    if a.reeds and prev.exists():  # add to an earlier run
        keep = [r for r in json.loads(prev.read_text())["runs"] if r["reed"] not in a.reeds]
    jobs = [(rn, t) for rn in (a.reeds or O3_REEDS) for t in O3_TUBES]
    with Pool(a.workers) as pool:
        res = keep + pool.map(_o3_job, jobs, chunksize=1)
    bore, c = o3_bore()
    jdump(
        out / "results.json",
        {
            "cone": c,
            "apex_volume_m3": dd.apex_volume_m3(c["tan_half_angle"], c["apex_above_tip_m"]),
            "runs": res,
        },
    )
    plot_staircases(
        {t: [x for x in res if x["tube"] == t and x["reed"] != "elementary_qs"] for t in O3_TUBES},
        out / "bifurcation.png",
        "cone, {}",
    )
    for r in res:
        o = r["onset"]
        print(f"{r['reed']:13s} {r['tube']:5s} f2/f1 {r['f2_over_f1']:.4f} Z1/Z2 {r['z1_over_z2_db']:+.1f} dB | "
              f"max {r['flow_max_gamma']:.3f} static thr {r['static_threshold']:.3f} LSA {r['lsa_threshold']:.3f} | "
              f"on {o['gamma_on']} {o['regime_on']} a1 {o['a1_on']} | off {o['gamma_off']} {o['regime_off']} "
              f"| {o.get('kind')} | attacks " + " ".join(f"{x['gamma']}:{x['regime']}" for x in r["attacks"]))  # fmt: skip
    return {"runs": res}


# --- listening files -----------------------------------------------------------------------------


def _swell(args) -> tuple[str, dict]:
    reed_name, tube, lo, hi, seconds = args
    bore, _c = o3_bore()
    r = o3_reed(reed_name, 0.0756e-6 if tube == "reed" else 0.0)
    n = int(seconds * FS)
    t = np.arange(n) / FS
    gam = lo + (hi - lo) * np.sin(np.pi * t / seconds) ** 2
    out = dd.run(bore, gam * r.p_m_pa, r)
    name = f"cone_{tube}_swell_{reed_name}.wav"
    w = write_wav(OUT / "listen" / name, out["radiated"])
    mp = out["mouthpiece"]
    # where it sounds (the first register's band at the staple, 50 ms frames)
    from scipy import signal

    sos = signal.butter(2, [150 / (FS / 2), 6000 / (FS / 2)], "bandpass", output="sos")
    env = np.sqrt(signal.sosfiltfilt(sos, mp) ** 2)
    hop = int(0.05 * FS)
    fr = np.array([env[i : i + hop].mean() for i in range(0, n - hop, hop)]) / r.p_m_pa
    on = fr > 0.02
    g_fr = gam[: len(fr) * hop : hop][: len(fr)]
    k_on = np.flatnonzero(on)
    info = {"gamma_range": (lo, hi), "seconds": seconds, **w}
    if k_on.size:
        info["sounds_from_gamma_up"] = float(g_fr[k_on[0]])
        info["sounds_until_gamma_down"] = float(g_fr[k_on[-1]])
    return name, info


def _attacks(args) -> tuple[str, dict]:
    reed_name, gamma = args
    bore, _c = o3_bore()
    r = o3_reed(reed_name, 0.0756e-6)
    parts, regimes = [], []
    for k in range(4):  # four tongued notes at the same breath (deterministic: the same each time)
        a = attack(bore, r, gamma + 0.005 * k, seconds=0.9)
        parts += [a["out"]["radiated"], np.zeros(int(0.25 * FS))]
        regimes.append((round(gamma + 0.005 * k, 3), a["regime"]))
    name = f"cone_reed_attacks_g{round(100 * gamma)}_{reed_name}.wav"
    w = write_wav(OUT / "listen" / name, np.concatenate(parts))
    return name, {"regimes": regimes, **w}


def _oboe_notes(args) -> tuple[str, dict]:
    from varimu.woodwind import audit
    from varimu.woodwind import oboe as ob
    from varimu.woodwind import oboe_design as od

    dyn, notes = args[:2]
    law = args[2] if len(args) > 2 else "shrink"
    geo = od.main_oboe()
    parts, faults = [], []
    for n in notes:  # each note on its own (a lip law's k_s is per note), 1 s tongued, 0.4 s apart
        m = ob.midi_of(n)
        ev = [air.Event(0.1, m, True, DYN[dyn]), air.Event(1.1, m, False)]
        ctl = od.perform(geo, ev, 1.5, seed=1)
        keep = dr.K_S_PA_M2
        try:
            dr.K_S_PA_M2 = dd.lipped(geo.lip_pressure_at(m, DYN["mf"]), law).k_s
            out = od.simulate(geo, ctl)
        finally:
            dr.K_S_PA_M2 = keep
        faults.append((n, audit.faults(audit.audit(out["radiated"], FS, [(m, 0.1, 1.1)])[0])))
        parts.append(out["radiated"])
    name = f"oboe_main_{'_'.join(n.replace('#', 's') for n in notes)}_{dyn}_{law}.wav"
    w = write_wav(OUT / "listen" / name, np.concatenate(parts))
    return name, {"faults": faults, **w}


def listen(a) -> dict:
    swells = [(rn, "reed", 0.15, 0.45, 9.0) for rn in ("today", "kept", "free", "elementary")] + [
        (rn, "plain", 0.15, 0.45, 9.0) for rn in ("today", "free")
    ]
    atk = [(rn, 0.29) for rn in ("today", "kept", "free")]
    notes = [
        (d, ("A#3", "C4", "C#4"), law) for d in ("mp", "ff") for law in ("shrink", "open2", "free")
    ]
    with Pool(a.workers) as pool:
        r1 = pool.map(_swell, swells, chunksize=1)
        r2 = pool.map(_attacks, atk, chunksize=1)
        r3 = pool.map(_oboe_notes, notes, chunksize=1)
    res = dict(r1 + r2 + r3)
    jdump(OUT / "listen" / "listen.json", res)
    for k, v in res.items():
        print(k, json.dumps(v))
    return res


PROBE_NOTES = ("A#3", "B3", "C4", "C#4", "D4")


def probe(a) -> dict:
    """The main oboe's lowest notes with the reed's opening under the lips by lip law (a probe:
    nothing else changed, the embouchure cells are today's): faults, levels, flow, pitch."""
    laws = ("shrink", "open2", "free")
    jobs = [(n, d, s, law) for law in laws for n in PROBE_NOTES for d in DYN for s in (1, 2, 3)]
    with Pool(a.workers) as pool:
        rows = pool.map(_note_job, jobs)
    res: dict = {"rows": rows, "summary": {}}
    for law in laws:
        rs = [r for r in rows if r["law"] == law]
        lv = {
            n: {
                d: float(np.median([r["spl_db"] for r in rs if r["note"] == n and r["dyn"] == d]))
                for d in DYN
            }
            for n in PROBE_NOTES
        }

        def med(key, n, d="mf", rs=rs):
            v = [r[key] for r in rs if r["note"] == n and r["dyn"] == d and r[key] is not None]
            return float(np.median(v)) if v else float("nan")

        res["summary"][law] = {
            "faulted": sum(bool(r["faults"]) for r in rs), "notes": len(rs),
            "faults": sorted(f"{r['note']} {r['dyn']} s{r['seed']}: {','.join(r['faults'])}"
                             for r in rs if r["faults"]),
            "mf-pp_db": {n: round(lv[n]["mf"] - lv[n]["pp"], 1) for n in PROBE_NOTES},
            "ff-mf_db": {n: round(lv[n]["ff"] - lv[n]["mf"], 1) for n in PROBE_NOTES},
            "mf_spl_db": {n: round(lv[n]["mf"], 1) for n in PROBE_NOTES},
            "flow_mf_l_s": {n: med("flow_l_s", n) for n in PROBE_NOTES},
            "cents_mf": {n: med("cents", n) for n in PROBE_NOTES},
        }  # fmt: skip
        print(law, json.dumps(res["summary"][law]))
    jdump(OUT / "o3" / "probe.json", res)
    return res


def _tone_job(args) -> dict:
    from varimu.woodwind import oboe as ob
    from varimu.woodwind import oboe_design as od
    from varimu.woodwind import reference as ref

    name, dyn, law = args
    geo = od.main_oboe()
    m = ob.midi_of(name)
    ev = [air.Event(0.05, m, True, DYN[dyn]), air.Event(1.25, m, False)]
    ctl = od.perform(geo, ev, 1.3, seed=1)
    keep = dr.K_S_PA_M2
    try:
        dr.K_S_PA_M2 = dd.lipped(geo.lip_pressure_at(m, DYN["mf"]), law).k_s
        out = od.simulate(geo, ctl)
    finally:
        dr.K_S_PA_M2 = keep
    t = ref.tone(out["radiated"][int(0.5 * FS) : int(1.2 * FS)], FS, air.hz(m))
    return {
        "note": name,
        "dyn": dyn,
        "law": law,
        "bands_db": t.bands_db.tolist(),
        "harm_db": t.harmonics_db[:8].tolist(),
    }


def tone(a) -> dict:
    """The probe's tone against the Iowa oboe (``reference.tone``'s bands, the oboe design's
    measure): A#3, B3, C4 (the notes Iowa names reliably at every dynamic) at mf and ff."""
    from varimu.woodwind import oboe as ob
    from varimu.woodwind import reference as ref

    laws = ("shrink", "open2", "free")
    jobs = [(n, d, law) for law in laws for n in ("A#3", "B3", "C4") for d in ("mf", "ff")]
    with Pool(a.workers) as pool:
        rows = pool.map(_tone_job, jobs)
    iowa = {d: ref.reference_tones(d, ref.OBOE, verify_cents=60) for d in ("mf", "ff")}
    res: dict = {"rows": rows, "bands_hz": list(ref.BANDS_HZ), "summary": {}}
    for law in laws:
        for d in ("mf", "ff"):
            diffs = []
            for r in rows:
                if r["law"] == law and r["dyn"] == d and ob.midi_of(r["note"]) in iowa[d]:
                    diffs.append(np.array(r["bands_db"]) - iowa[d][ob.midi_of(r["note"])].bands_db)
            dd_ = np.array(diffs)
            res["summary"][f"{law} {d}"] = {
                "bands_rms_db": round(float(np.sqrt(np.mean(dd_**2))), 2),
                "mean_diff_per_band_db": np.round(dd_.mean(axis=0), 1).tolist(),
            }
            print(law, d, res["summary"][f"{law} {d}"])
    jdump(OUT / "o3" / "tone.json", res)
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("mode", choices=("o0", "o1", "o3", "harm", "probe", "tone", "listen"))
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--reeds", nargs="*", default=None)
    a = ap.parse_args()
    if a.mode == "o1":
        o1()
    else:
        globals()[a.mode](a)


if __name__ == "__main__":
    main()
