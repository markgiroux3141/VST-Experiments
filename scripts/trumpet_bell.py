"""The bell's radiation by BEM (varimu/woodwind/bell.py, radiation.py; docs/TRUMPET_PLAN.md, TP6):
its checks and what it changes, each against a reference.

1. Checks: the BEM's unflanged pipe (a thin-walled tube, the cut 10 radii inside) against Levine &
   Schwinger 1948 (|R|, l/a, and their far-field identities G(0) = (ka)^2 / (1 - |R|^2),
   G(pi) / G(0) = |R|^2).
2. The bell (cut at 20 mm radius): the load's fit; the horn's input impedance with it (the BEM's
   admittance itself, no fit; the fit's cost in cents beside) against brass.py's L || R; the
   transfer from the cup to the listening point against the
   old one (third octaves); the directivity index against Bellows, Avila & Leishman 2025 (a played
   Bach: ~1.5 dB low, ~5 dB at 1 kHz, ~2 dB / octave to ~15 dB at 4 kHz) and the -3 dB widths
   against Masovic's table (arXiv:2111.01900 Table 1.6, unsourced there: 1 kHz 90 deg, 2 kHz 80,
   4 kHz 40); Fable's h1 excess (Iowa mf minus Benade 1973's loud cup, docs/fable/
   TRUMPET_LIP_FABLE.md 1.3) with the old and the new transfer.
3. Sensitivity: the mesh (2 -> 1 mm), the wall (0.5 -> 1 mm), the tail (0.15 -> 0.3 m), the cut
   (20 -> 16.7 / 12.75 mm), on the cup -> point transfer and the impedance's peaks.

    uv run --extra fast --extra listen python scripts/trumpet_bell.py

-> reports/woodwind/trumpet/bell/ (summary.json, bell.png). The BEM runs are cached in
cache/woodwind/bell/ (~5 min for the main grid on 6 workers).
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.woodwind import bell, impedance, radiation  # noqa: E402
from varimu.woodwind import trumpet_lab as lab  # noqa: E402
from varimu.woodwind.brass import FS_SIM, RHO, C, hz  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "trumpet" / "bell"
BENADE_LOUD = {  # Benade 1973 Figs. 13a / 13b / 14a as Fable read them (dB re h1)
    "C4": [0, -1.5, -2, -4.5, -7, -8.5, -9, -11.5],
    "C5": [0, -5.5, -11, -18.5, -26],
    "G5": [0, -12, -22.5, -26],
}
BELLOWS_DI = {250: 1.5, 1000: 5.0, 2000: 10.0, 4000: 15.0}  # read from their text (approx.)
THIRDS = (1000, 2000, 4000, 6300, 8000, 10000, 12500, 16000, 20000)


def warped(load: radiation.Load):
    return lambda f: load.y(1j * (2 * FS_SIM) * np.tan(np.pi * np.asarray(f) / FS_SIM))


def chain(horn, net0, rad: radiation.Radiation, fq: np.ndarray):
    """Cup -> point transfers (Pa / Pa at 1 m equivalent, open valves): brass.py's bell and the
    BEM's."""
    v = np.zeros(len(horn.valves))
    y_old = radiation.old_end_admittance(net0)
    _, rat = radiation.horn_response(horn, v, fq, net0, y_old)
    wc = C / net0.end_r_m
    shelf = (1j * 2 * np.pi * fq * 2 / wc + 1) / (1j * 2 * np.pi * fq / wc + 1)
    t_old = rat * y_old(fq) * 1j * 2 * np.pi * fq * RHO / (4 * np.pi) * shelf
    prep = radiation.prepare(horn, rad)
    yn = warped(prep.load)
    _, rat_n = radiation.horn_response(prep.horn, v, fq, prep.net, yn)
    r = radiation.bem(rad)
    h = radiation.transfer(rad, r) * radiation.POINTS[rad.point][0]  # to 1 m by 1 / r
    hn = np.interp(fq, r["f_hz"], h.real) + 1j * np.interp(fq, r["f_hz"], h.imag)
    return t_old, rat_n * yn(fq) * hn


def third_db(fq, a, b, fc):
    sel = (fq > fc / 2 ** (1 / 6)) & (fq < fc * 2 ** (1 / 6))
    return round(
        float(10 * np.log10(np.mean(np.abs(a[sel]) ** 2) / np.mean(np.abs(b[sel]) ** 2))), 1
    )


def checks() -> dict:
    a, depth = 0.01, 0.1
    body = bell.Body(z_m=(-0.5, 0.0), r_m=(a, a), z_cut_m=-depth, wall_m=0.2e-3, tail_m=0.15,
                     panel_m=0.75e-3, rim_panel_m=0.05e-3, tail_panel_m=1.5e-3)  # fmt: skip
    kas = np.array([0.25, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5])
    r = bell.responses(body, kas * C / (2 * np.pi * a))
    zc = RHO * C / (math.pi * a * a)
    th = np.radians(r["theta_deg"])
    rows = []
    for i, ka in enumerate(kas):
        k = ka / a
        re = (r["z"][i] - zc) / (r["z"][i] + zc) * np.exp(2j * k * depth)
        mag, la = radiation.levine_schwinger(float(ka))
        far2 = np.abs(r["far"][i]) ** 2
        g = 2 * far2 / np.trapezoid(far2 * np.sin(th), th)  # re an isotropic source
        rows.append({
            "ka": float(ka),
            "R": round(float(abs(re)), 4), "R_ls": round(mag, 4),
            "l_a": round(float(-np.angle(-re) / (2 * k) / a), 4), "l_a_ls": round(la, 4),
            "G0_db": round(float(10 * np.log10(g[0])), 2),
            "G0_ls_db": round(float(10 * np.log10(ka**2 / (1 - mag**2))), 2),
            "Gpi_over_G0_db": round(float(10 * np.log10(g[-1] / g[0])), 2),
            "Gpi_over_G0_ls_db": round(float(20 * np.log10(mag)), 2),
        })  # fmt: skip
    return {"unflanged_pipe": rows}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    out: dict = {"checks": checks()}
    for row in out["checks"]["unflanged_pipe"]:
        print("  pipe", row)
    horn, net0 = lab.net_for()
    rad = radiation.Radiation()
    prep = radiation.prepare(horn, rad)
    out["load_fit"] = prep.report
    print("load fit", prep.report)
    # input impedance
    f = np.arange(20.0, 3000.0, 0.5)
    v = np.zeros(len(horn.valves))
    z_old = impedance.input_impedance(horn, v, f, net0)
    exact = radiation.exact_end_admittance(rad, horn)  # the BEM's load, no fit: the physics
    z_new, _ = radiation.horn_response(prep.horn, v, f, prep.net, exact)
    z_fit, _ = radiation.horn_response(prep.horn, v, f, prep.net, warped(prep.load))
    pk_f = impedance.resonances_hz(f, z_fit)[:12]
    pk_o, pk_n = impedance.resonances_hz(f, z_old)[:12], impedance.resonances_hz(f, z_new)[:12]
    h_o = [float(np.abs(z_old[int(round((p - 20) * 2))]) / 1e6) for p in pk_o]
    h_n = [float(np.abs(z_new[int(round((p - 20) * 2))]) / 1e6) for p in pk_n]
    out["impedance"] = {
        "peaks_hz_old": [round(float(x), 1) for x in pk_o],
        "peaks_hz_new": [round(float(x), 1) for x in pk_n],
        "cents_new_minus_old": [
            round(1200 * math.log2(b / a), 1) for a, b in zip(pk_o, pk_n, strict=False)
        ],
        "height_mohm_old": [round(x) for x in h_o],
        "height_mohm_new": [round(x) for x in h_n],
        "fit_cents_vs_exact": [
            round(1200 * math.log2(b / a), 2) for a, b in zip(pk_n, pk_f, strict=False)
        ],
    }
    print("impedance", out["impedance"])
    # cup -> point
    fq = np.geomspace(100.0, 20000.0, 600)
    t_old, t_new = chain(horn, net0, rad, fq)
    out["transfer_new_minus_old_db"] = {str(fc): third_db(fq, t_new, t_old, fc) for fc in THIRDS}
    print("transfer new - old", out["transfer_new_minus_old_db"])
    # directivity
    r = radiation.bem(rad)
    th = np.radians(r["theta_deg"])
    di = {}
    for fc in (250, 500, 1000, 2000, 4000, 8000, 16000):
        i = int(round(fc / rad.df_hz)) - 1
        far2 = np.abs(r["far"][i]) ** 2
        rel = 10 * np.log10(far2 / far2[0])
        j3 = int(np.argmax(rel < -3))
        di[str(fc)] = {
            "di_db": round(
                float(10 * np.log10(far2[0] / (np.trapezoid(far2 * np.sin(th), th) / 2))), 1
            ),
            "minus3db_half_angle_deg": float(r["theta_deg"][j3]) if j3 else None,
            "rel_db_30_60_90_180": [round(float(rel[k]), 1) for k in (6, 12, 18, 36)],
        }
    out["directivity"] = {"bem": di, "bellows_2025_di_db": BELLOWS_DI}
    print("directivity", di)
    # Fable's h1 excess
    iowa = lab.iowa("mf")
    fable = {}
    for name in ("C4", "G4", "C5", "G5"):
        m = lab.written(name)
        fh = hz(m) * np.arange(1, 9)
        to, tn = chain(horn, net0, rad, fh)
        lo, ln = 20 * np.log10(np.abs(to)), 20 * np.log10(np.abs(tn))
        row = {
            "old_re_h1": np.round(lo - lo[0], 1).tolist(),
            "new_re_h1": np.round(ln - ln[0], 1).tolist(),
        }
        if name in BENADE_LOUD:
            b = np.array(BENADE_LOUD[name])
            n = b.size
            need = (iowa[m].harmonics_db[:n] - iowa[m].harmonics_db[0]) - b
            row["needed_re_h1"] = np.round(need, 1).tolist()
            row["excess_old"] = np.round((lo - lo[0])[:n] - need, 1).tolist()
            row["excess_new"] = np.round((ln - ln[0])[:n] - need, 1).tolist()
        fable[name] = row
        print("fable", name, row)
    out["fable_h1"] = fable
    # sensitivity
    variants = {
        "panel1mm": radiation.Radiation(
            df_hz=250.0, body=(("panel_m", 1e-3), ("tail_panel_m", 2e-3))
        ),
        "wall1mm": radiation.Radiation(df_hz=250.0, body=(("wall_m", 1e-3),)),
        "tail30": radiation.Radiation(df_hz=250.0, body=(("tail_m", 0.30),)),
        "cut16": radiation.Radiation(cut_r_m=16.7e-3, df_hz=250.0),
        "cut12": radiation.Radiation(cut_r_m=12.75e-3, df_hz=250.0),
    }
    base = radiation.Radiation(df_hz=250.0)
    fq2 = np.geomspace(250.0, 20000.0, 300)
    _, t_base = chain(horn, net0, base, fq2)
    pb = radiation.prepare(horn, base)
    zb, _ = radiation.horn_response(
        pb.horn, v, f, pb.net, radiation.exact_end_admittance(base, horn)
    )
    pk_b = impedance.resonances_hz(f, zb)[:12]
    sens = {}
    for name, vr in variants.items():
        _, tv = chain(horn, net0, vr, fq2)
        pv = radiation.prepare(horn, vr)
        zv, _ = radiation.horn_response(
            pv.horn, v, f, pv.net, radiation.exact_end_admittance(vr, horn)
        )
        pk_v = impedance.resonances_hz(f, zv)[:12]
        sens[name] = {
            "transfer_db_vs_base": {str(fc): third_db(fq2, tv, t_base, fc) for fc in THIRDS},
            "peaks_cents_vs_base": [
                round(1200 * math.log2(b / a), 1) for a, b in zip(pk_b, pk_v, strict=False)
            ],
            "fit_rel_err_p95": round(pv.report["rel_err_p95"], 4),
        }
        print("sensitivity", name, sens[name])
    out["sensitivity"] = sens
    (OUT / "summary.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    plot(fq, t_old, t_new, r, prep, rad)
    print(f"-> {OUT}")


def plot(fq, t_old, t_new, r, prep, rad) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(2, 2, figsize=(13, 9))
    a = ax[0, 0]
    ref = np.abs(t_old[np.argmin(np.abs(fq - 233))])
    a.semilogx(
        fq, 20 * np.log10(np.abs(t_old) / ref), label="brass.py's bell (L || R, monopole, shelf)"
    )
    a.semilogx(fq, 20 * np.log10(np.abs(t_new) / ref), label="BEM bell, 5 ft on axis (as at 1 m)")
    a.set(title="cup -> listening point (open horn)", xlabel="Hz", ylabel="dB re old at 233 Hz")
    a.legend()
    a.grid(True, which="both", alpha=0.3)
    a = ax[0, 1]
    f = r["f_hz"]
    zc = RHO * C / float(r["cut_area_m2"])
    a.semilogx(f, r["z"].real / zc, label="Re Z_cut / Zc")
    a.semilogx(f, r["z"].imag / zc, label="Im Z_cut / Zc")
    s = 1j * (2 * FS_SIM) * np.tan(np.pi * f / FS_SIM)
    length = prep.horn.main.length_m
    m_rest = RHO * prep.horn.main.inertance_len(length - prep.net.extra_m, length)
    zf = 1 / prep.load.y(s) - 1j * 2 * np.pi * f * m_rest
    a.semilogx(f, zf.real / zc, "--", label="fit (Re)")
    a.semilogx(f, zf.imag / zc, "--", label="fit (Im)")
    a.set(title="the impedance at the cut (20 mm), BEM and passive fit", xlabel="Hz")
    a.legend()
    a.grid(True, which="both", alpha=0.3)
    a = ax[1, 0]
    th = r["theta_deg"]
    for fc in (500, 1000, 2000, 4000, 8000, 16000):
        i = int(round(fc / rad.df_hz)) - 1
        far = np.abs(r["far"][i])
        a.plot(th, 20 * np.log10(far / far[0]), label=f"{fc} Hz")
    a.set(
        title="far-field directivity (re on axis)",
        xlabel="deg from the axis",
        ylabel="dB",
        ylim=(-40, 5),
    )
    a.legend()
    a.grid(True, alpha=0.3)
    a = ax[1, 1]
    m = bell.mesh(rad.body_obj())
    for q0, q1, t in zip(m.p0, m.p1, m.tag, strict=True):
        a.plot([q0[1], q1[1]], [q0[0], q1[0]], "r-" if t else "k-", lw=0.8)
    a.set(title="the body (r vs z, mouth at z = 0; the cut in red)", aspect="equal")
    fig.tight_layout()
    fig.savefig(OUT / "bell.png", dpi=110)


if __name__ == "__main__":
    main()
