"""The clarinet taken apart: D1-D3 of docs/CLARINET_DEPTH_PLAN.md (and D0's baseline on the clarinet).

    uv run --extra fast --extra listen python scripts/clarinet_depth.py d1     # the reed's steady flow
    uv run --extra fast --extra listen python scripts/clarinet_depth.py d2     # the reed driven alone
    uv run --extra fast --extra listen python scripts/clarinet_depth.py d3 [--reeds main old ...]
    uv run --extra fast --extra listen python scripts/clarinet_depth.py d0     # the clarinet's notes, the same measures

-> reports/woodwind/depth/<d1|d2|d3|d0>/ (results.json, plots, WAVs at -20 LUFS, README.md there).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from varimu.woodwind import air  # noqa: E402
from varimu.woodwind.depth import measures as ms  # noqa: E402
from varimu.woodwind.depth import reed as rd  # noqa: E402
from varimu.woodwind.depth import theory as th  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "reports" / "woodwind" / "depth"
FS = air.FS_SIM
ENGINE = "rust"  # d3: --engine python runs the reference (no circuitsim build needed)
LUFS = -20.0


def write_wav(path: Path, x: np.ndarray, fs: int = FS) -> dict:
    """Dry, high-passed at 20 Hz, faded, resampled to 48 kHz, at -20 LUFS (never clipped)."""
    import pyloudnorm
    import soundfile as sf
    from scipy import signal

    x = signal.sosfilt(
        signal.butter(2, 20 / (fs / 2), "highpass", output="sos"), np.asarray(x, float)
    )
    y = signal.resample_poly(x, 1, 2)
    y = y / max(float(np.max(np.abs(y))), 1e-300) * 0.3  # above the meter's -70 LUFS gate
    fade = int(0.02 * 48000)
    y[:fade] *= np.linspace(0, 1, fade)
    y[-fade:] *= np.linspace(1, 0, fade)
    lufs = pyloudnorm.Meter(48000).integrated_loudness(y)
    y = y * 10 ** ((LUFS - lufs) / 20)
    peak = float(np.max(np.abs(y)))
    lowered = 0.0
    if peak > 0.99:
        lowered = 20 * math.log10(0.99 / peak)
        y *= 0.99 / peak
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, y.astype(np.float32), 48000, subtype="FLOAT")
    return {"file": path.name, "lufs_in": round(lufs, 1), "lowered_db": round(lowered, 1)}


def plt():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as p

    return p


def zeta_of(bore, r: rd.ReedParams) -> float:
    return th.zeta_of(ms.z_c(bore), r.width_m, r.opening_m, r.p_m_pa, air.RHO)


# --- D1 -------------------------------------------------------------------------------------


def d1() -> None:
    out = OUT / "d1"
    variants = {
        "main": rd.REEDS["main"],
        "measured_pm": rd.REEDS["measured_pm"],
        "channel_8mm": rd.ReedParams(channel_m=8e-3),  # Hirschberg et al. 1990's friction
        "curl_0.5": rd.ReedParams(curl_start=0.5),  # air.CURL_START: the reed curling onto the lay
    }
    res = {}
    p = plt()
    fig, ax = p.subplots(1, 2, figsize=(11, 4))
    for name, r in variants.items():
        # quasi-static on the engine's own reed: the pressure difference ramped over 3 s
        n = 3 * FS
        dp = np.linspace(0.0, 1.3 * r.p_m_pa, n)
        d = rd.drive(dp, np.zeros(n), r)
        u_closed = rd.static_flow(dp, r)
        k = int(np.argmax(d["flow"]))
        shut = np.flatnonzero(d["h"] <= 0)
        res[name] = {
            "p_m_pa": r.p_m_pa, "h0_mm": r.opening_m * 1e3,
            "flow_max_l_s": float(d["flow"][k] * 1e3),
            "dp_at_max_over_p_m": float(dp[k] / r.p_m_pa),
            "shut_at_over_p_m": float(dp[shut[0]] / r.p_m_pa) if shut.size else None,
            "h_at_p_m_over_h0": float(np.interp(r.p_m_pa, dp, d["h"]) / r.opening_m),
            "flow_at_p_m_over_max": float(np.interp(r.p_m_pa, dp, d["flow"]) / d["flow"][k]),
            "max_dev_from_closed_form": float(np.max(np.abs(d["flow"] - u_closed)) / d["flow"][k]),
        }  # fmt: skip
        ax[0].plot(dp / 1e3, d["flow"] * 1e3, label=name)
        ax[1].plot(dp / r.p_m_pa, d["h"] / r.opening_m, label=name)
    g = np.linspace(0, 1.2, 300)
    ax[0].set(
        xlabel="mouth - mouthpiece (kPa)",
        ylabel="flow (l/s)",
        title="steady flow (quasi-static drive)",
    )
    ax[1].plot(g, np.clip(1 - g, 0, None), "k:", label="linear spring")
    ax[1].set(xlabel="dp / p_M", ylabel="h / H0", title="the slit's opening")
    for a in ax:
        a.legend(fontsize=8)
        a.grid(alpha=0.3)
    fig.tight_layout()
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / "flow.png", dpi=90)
    (out / "results.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


# --- step 3 on the reed alone: Dalmont et al. 2003's Fig. 8 ------------------------------------


def fig8() -> dict:
    """data/datasheets/dalmont_2003_fig8.csv as {(branch, quantity): (dp_pa, value)}."""
    path = Path(__file__).resolve().parents[1] / "data" / "datasheets" / "dalmont_2003_fig8.csv"
    rows = np.genfromtxt(path, delimiter=",", names=True, dtype=None, encoding="utf-8")
    out = {}
    for br in ("a", "b"):
        for q in ("U", "H"):
            m = (rows["branch"] == br) & (rows["quantity"] == q)
            out[(br, q)] = (rows["dp_pa"][m].astype(float), rows["value_si"][m].astype(float))
    return out


def r1() -> dict:
    """The engine's reed alone (``depth.reed.drive``, quasi-static) on Fig. 8's embouchure, the roll
    (``air.REED_ROLL``) off and on, against the measured opening and flow; and with the channel's
    friction (``air.REED_CHANNEL_M``, Hirschberg et al. 1990) fitted on top, for the flow at small
    openings Dalmont et al. say needs it. -> reports/woodwind/depth/r1/."""
    from dataclasses import replace

    from scipy.optimize import minimize_scalar

    out = OUT / "r1"
    out.mkdir(parents=True, exist_ok=True)
    data = fig8()
    dp_h, h_meas = data[("a", "H")]
    dp_u, u_meas = data[("a", "U")]
    # the embouchure: H0 and p_M from the fit to branch a's opening (digitize_dalmont_2003.py), the
    # width from its peak flow, U_max = (2/3) w H0 sqrt(2 p_M / 3 rho)
    h0, p_m = 0.635e-3, 7210.0
    w = float(np.max(u_meas)) / ((2 / 3) * h0 * math.sqrt(2 * p_m / (3 * air.RHO)))
    base = rd.ReedParams(p_m_pa=p_m, opening_m=h0, width_m=w)
    n = 4 * FS
    dp = np.linspace(0.0, 82e2, n)

    def run(r):
        d = rd.drive(dp, np.zeros(n), r)
        return np.interp(dp_h, dp, d["h"]), np.interp(dp_u, dp, d["flow"])

    def rms(a, b, sel=None):
        sel = np.ones(a.size, bool) if sel is None else sel
        return float(np.sqrt(np.mean((a[sel] - b[sel]) ** 2)))

    res = {"embouchure": {"h0_mm": h0 * 1e3, "p_m_pa": p_m, "width_mm": round(w * 1e3, 2)}}
    variants = {"off": base, "roll": replace(base, roll=True)}
    hi = dp_u >= 4000

    def flow_err(L):
        _, u = run(replace(base, roll=True, channel_m=L))
        return rms(u, u_meas, hi)

    fit_l = minimize_scalar(
        flow_err, bounds=(1e-5, 2e-2), method="bounded", options={"xatol": 1e-5}
    )
    variants["roll_friction"] = replace(base, roll=True, channel_m=float(fit_l.x))
    res["channel_m_fitted"] = float(fit_l.x)
    p = plt()
    fig, ax = p.subplots(1, 2, figsize=(11, 4))
    ax[0].plot(dp_u / 100, u_meas * 1e6, "k", lw=2, label="measured (branch a)")
    ax[0].plot(*[v * (1e-2 if i == 0 else 1e6) for i, v in enumerate(data[("b", "U")])], "k:",
               label="measured (branch b)")  # fmt: skip
    ax[1].plot(dp_h / 100, h_meas * 1e3, "k", lw=2, label="measured (branch a)")
    ax[1].plot(*[v * (1e-2 if i == 0 else 1e3) for i, v in enumerate(data[("b", "H")])], "k:",
               label="measured (branch b)")  # fmt: skip
    for name, r in variants.items():
        h, u = run(r)
        at = int(np.argmin(np.abs(dp_u - p_m)))
        res[name] = {
            "h_rms_mm": round(rms(h, h_meas) * 1e3, 4),
            "h_rms_mm_above_40mbar": round(rms(h, h_meas, dp_h >= 4000) * 1e3, 4),
            "u_rms_cm3_s": round(rms(u, u_meas) * 1e6, 1),
            "u_rms_cm3_s_above_40mbar": round(rms(u, u_meas, hi) * 1e6, 1),
            "h_at_p_m_mm": round(float(np.interp(p_m, dp_h, h)) * 1e3, 4),
            "u_at_p_m_over_max": round(float(u[at] / np.max(u)), 3),
            "u_max_cm3_s": round(float(np.max(u)) * 1e6, 1),
        }
        ax[0].plot(dp_u / 100, u * 1e6, label=name)
        ax[1].plot(dp_h / 100, h * 1e3, label=name)
    at = int(np.argmin(np.abs(dp_u - p_m)))
    res["measured"] = {
        "h_at_p_m_mm": round(float(np.interp(p_m, dp_h, h_meas)) * 1e3, 4),
        "u_at_p_m_over_max": round(float(u_meas[at] / np.max(u_meas)), 3),
        "u_max_cm3_s": round(float(np.max(u_meas)) * 1e6, 1),
    }
    ax[0].set(xlabel="dP (mbar)", ylabel="U (cm^3/s)", title="flow: Dalmont et al. 2003 Fig. 8a")
    ax[1].set(xlabel="dP (mbar)", ylabel="H (mm)", title="opening: Fig. 8b")
    for a in ax:
        a.axvline(p_m / 100, color="0.6", lw=0.8)
        a.legend(fontsize=8)
        a.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out / "fig8.png", dpi=90)
    (out / "results.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))
    return res


# --- D2 -------------------------------------------------------------------------------------


def d2() -> None:
    out = OUT / "d2"
    res = {}
    p = plt()
    fig, ax = p.subplots(1, 2, figsize=(11, 4))
    f = np.geomspace(100, 8000, 40)
    for name in ("main", "old", "bare"):
        r = rd.REEDS[name]
        amp = 0.02 * r.p_m_pa  # small: the slit never shuts
        h = rd.frequency_response(f, amp, r, mean_dp_pa=0.4 * r.p_m_pa)
        a = rd.analytic_response(f, r)
        k = int(np.argmax(np.abs(h)))
        res[name] = {
            "f_r_hz": r.f_hz, "q_r": round(r.q_r, 3),
            "peak_hz": float(f[k]), "peak_over_static": float(np.abs(h[k]) / np.abs(h[0])),
            "max_dev_db_vs_analytic": float(np.max(np.abs(20 * np.log10(np.abs(h) / np.abs(a))))),
        }  # fmt: skip
        ax[0].loglog(f, np.abs(h) / np.abs(h[0]), "o", ms=3, label=f"{name} engine")
        ax[0].loglog(f, np.abs(a) / np.abs(a[0]), "-", lw=0.8)
        # amplitude dependence at 200 Hz: the ratio's fundamental vs drive level
        levels = np.array([0.02, 0.1, 0.2, 0.4, 0.6, 0.8, 1.0, 1.2])
        g = [
            abs(rd.frequency_response(np.array([200.0]), lv * r.p_m_pa, r, 0.4 * r.p_m_pa)[0])
            for lv in levels
        ]
        g = np.asarray(g) / g[0]
        res[name]["gain_200hz_vs_level"] = {
            f"{lv:.2f}": round(float(v), 3) for lv, v in zip(levels, g, strict=True)
        }
        ax[1].plot(levels, g, "o-", label=name)
        # the listening file: the reed alone, mouth 0.5 p_M, the mouthpiece's pressure a 147 Hz
        # sine rising 0 -> 0.6 p_M over 4 s (dp to 1.1 p_M: beating at the end): its flow's derivative
        n = int(5 * FS)
        t = np.arange(n) / FS
        env = np.clip(t / 4.0, 0, 1)
        mp = 0.6 * env * r.p_m_pa * np.sin(2 * math.pi * 146.87 * t)
        d = rd.drive(np.full(n, 0.5 * r.p_m_pa), mp, r)
        res[name]["wav"] = write_wav(out / f"reed_alone_{name}.wav", np.gradient(d["flow"]))
    ax[0].set(
        xlabel="Hz",
        ylabel="|opening / dp| re static",
        title="small drive: engine (dots) vs 2nd-order (lines)",
    )
    ax[1].set(
        xlabel="drive amplitude / p_M (mean dp 0.4 p_M)",
        ylabel="gain re small",
        title="200 Hz: does the response depend on amplitude?",
    )
    for a in ax:
        a.legend(fontsize=8)
        a.grid(alpha=0.3)
    fig.tight_layout()
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / "response.png", dpi=90)
    (out / "results.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


# --- D3 -------------------------------------------------------------------------------------


def lsa_threshold(bore, r: rd.ReedParams, gammas: np.ndarray) -> dict:
    """The linear theory of the same model (``fable.reeds.modes``): the first resonance's
    growth rate per gamma and its zero crossing."""
    from varimu.woodwind.fable import reeds as fr

    def z_of_s(s):
        return fr.tube_impedance(bore, np.zeros(0), s, hole_viscous=air.HOLE_VISCOUS)

    rows = []
    for g in gammas:
        pt = fr.SingleReedPoint(g * r.p_m_pa, r.p_m_pa, r.opening_m, r.width_m, r.f_hz, r.damping_s)
        m = fr.modes(z_of_s, pt, 60, 2500, n_grid=800)
        rows.append(
            {"gamma": float(g), "modes": [(round(x.f_hz, 2), round(x.growth_db_s, 1)) for x in m]}
        )
    first = [(row["gamma"], row["modes"][0][1]) for row in rows if row["modes"]]
    thr = ms.linear_threshold([{"gamma": g, "growth_db_s": s} for g, s in first])
    return {"rows": rows, "threshold": thr}


def raman_alpha_matching(bore, z1_target: float) -> float:
    lo, hi = 1e-4, 1.0
    for _ in range(40):
        mid = math.sqrt(lo * hi)
        with ms.raman_walls(mid):
            z1 = ms.tube_peaks(bore, f_hi=400)[0][1]
        if z1 > z1_target:
            lo = mid
        else:
            hi = mid
    return math.sqrt(lo * hi)


def d3(reeds: list[str], walls: list[str], hold_s: float, name: str = "d3") -> None:
    out = OUT / name
    bore = ms.cylinder()
    pk = ms.tube_peaks(bore)
    f1, z1 = pk[0]
    alpha = raman_alpha_matching(bore, z1)
    results = {
        "cylinder": {"length_m": bore.length_m, "radius_m": 7.3e-3},
        "peaks": pk[:6],
        "raman_alpha_np_m": alpha,
    }
    with ms.raman_walls(alpha):
        results["peaks_raman"] = ms.tube_peaks(bore)[:6]
    g_stair = np.round(np.arange(0.26, 1.2001, 0.01), 3)
    p = plt()
    maps: dict = {}
    for wall in walls:
        for name in reeds:
            r = rd.REEDS[name]
            key = f"{name}_{wall}"
            print("--", key, flush=True)
            zeta = zeta_of(bore, r)
            mu = 1 / z1
            row = {
                "reed": name, "walls": wall, "f_r_hz": r.f_hz, "q_r": round(r.q_r, 3),
                "p_m_pa": r.p_m_pa, "zeta": round(zeta, 4), "mu": round(mu, 5),
                "theory_static_threshold": th.static_threshold(zeta, mu),
                "theory_silva_threshold": th.silva_threshold(zeta, mu, f1 / r.f_hz),
            }  # fmt: skip
            ctx = ms.raman_walls(alpha) if wall == "raman" else _null()
            with ctx:
                if wall == "viscothermal":
                    lsa = lsa_threshold(bore, r, np.arange(0.30, 0.46, 0.02))
                    row["lsa_threshold"] = lsa["threshold"]
                    row["lsa"] = lsa["rows"]
                gr = [ms.growth(bore, g, r, f1, engine=ENGINE) for g in np.arange(0.30, 0.48, 0.01)]
                row["growth"] = [(round(x["gamma"], 3), round(x["growth_db_s"], 1)) for x in gr]
                row["time_domain_threshold"] = ms.linear_threshold(gr)
                st = ms.staircase(bore, r, g_stair, f1, hold_s=hold_s, engine=ENGINE)
                row["onset"] = ms.onset(st, row["time_domain_threshold"])
                row["staircase"] = {
                    d: [(s.gamma, round(s.a1, 4), round(s.half_p2p, 4), s.regime, round(s.shut_share, 3),
                         round(s.aperiodic_db, 1) if np.isfinite(s.aperiodic_db) else None, s.settled)
                        for s in st[d]]
                    for d in ("up", "down")
                }  # fmt: skip
                # the listening file: a slow swell, gamma 0.25 -> 0.75 -> 0.25 over 8 s
                n = 8 * FS
                tt = np.arange(n) / FS
                gam = 0.25 + 0.5 * np.sin(np.pi * tt / 8) ** 2
                o = ms.run(bore, gam * r.p_m_pa, r, engine=ENGINE)
                row["wav"] = write_wav(out / f"cylinder_swell_{key}.wav", o["radiated"])
            # the map (Raman, ideal end) with the same zeta and the first peak's mu
            mkey = (round(zeta, 6), round(mu, 6))
            if mkey not in maps:
                maps[mkey] = th.map_branches(zeta, th.lambda_of_mu(mu), g_stair)
            mb = maps[mkey]
            row["map"] = {
                d: [(pt.gamma, round(pt.amplitude, 4), pt.period, pt.beating) for pt in mb[d]]
                for d in ("up", "down")
            }
            results[key] = row
            print(
                json.dumps(
                    {
                        k: v
                        for k, v in row.items()
                        if k not in ("staircase", "lsa", "map", "growth")
                    },
                    indent=1,
                ),
                flush=True,
            )
            fig, ax = p.subplots(figsize=(7, 4))
            for d, sty in (("up", "o-"), ("down", "s--")):
                ax.plot(
                    [s.gamma for s in st[d]],
                    [s.half_p2p for s in st[d]],
                    sty,
                    ms=3,
                    label=f"engine {d}",
                )
                ax.plot(
                    [pt.gamma for pt in mb[d]],
                    [pt.amplitude for pt in mb[d]],
                    "k-" if d == "up" else "k:",
                    lw=1,
                    label=f"map {d}",
                )
            ax.axvline(row["theory_static_threshold"], color="g", lw=0.8, label="theory threshold")
            ax.set(
                xlabel="gamma = p_mouth / p_M",
                ylabel="half peak-to-peak / p_M",
                title=f"cylinder, reed {name}, walls {wall}",
            )
            ax.legend(fontsize=7)
            ax.grid(alpha=0.3)
            fig.tight_layout()
            out.mkdir(parents=True, exist_ok=True)
            fig.savefig(out / f"bifurcation_{key}.png", dpi=90)
            p.close(fig)
            (out / "results.json").write_text(json.dumps(results, indent=1, default=float))


class _null:
    def __enter__(self):
        return None

    def __exit__(self, *a):
        return False


# --- D0 on the clarinet ---------------------------------------------------------------------


def d0(hold_s: float) -> None:
    from varimu.woodwind import clarinet as cl

    out = OUT / "d0"
    geo = cl.tune(verbose=False)
    bore = geo.bore()
    r = rd.REEDS["main"]
    res = {}
    g_stair = np.round(np.arange(0.26, 1.2001, 0.01), 3)
    for written in ("E3", "G3", "C5", "G5"):
        midi = cl.midi_of(written) - cl.WRITTEN_SHIFT
        h = air.hole_heights(cl.KEYWORK, cl.fingering(midi)[None, :].astype(float))
        area = air.hole_area(h, np.asarray(cl.HOLE_B))[0]
        pk = ms.tube_peaks(bore, area)
        # the note's own resonance (on the clarion, the vented first peak lies under it): the
        # growth's band and the regimes' "first" are read against it
        f1 = min(pk, key=lambda q: abs(math.log(q[0] / air.hz(midi))))[0]
        gr = [ms.growth(bore, g, r, f1, hole_area=area) for g in np.arange(0.30, 0.50, 0.01)]
        st = ms.staircase(bore, r, g_stair, f1, hold_s=hold_s, hole_area=area)
        res[written] = {
            "peaks": pk[:4], "note_hz": air.hz(midi), "f_ref_hz": f1,
            "growth": [(round(x["gamma"], 3), round(x["growth_db_s"], 1)) for x in gr],
            "time_domain_threshold": ms.linear_threshold(gr),
            "onset": ms.onset(st, ms.linear_threshold(gr)),
            "staircase": {
                d: [(s.gamma, round(s.a1, 4), round(s.half_p2p, 4), s.regime, round(s.shut_share, 3),
                     round(s.aperiodic_db, 1) if np.isfinite(s.aperiodic_db) else None) for s in st[d]]
                for d in ("up", "down")
            },
        }  # fmt: skip
        print(
            written,
            json.dumps({k: res[written][k] for k in ("time_domain_threshold", "onset")}),
            flush=True,
        )
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps(res, indent=1, default=float))


# --- Pàmies-Vilà et al.'s melody (the order's step 1: measure only) ------------------------------

PV_FIELDS = (  # (key in summarize, Table 1's key, unit, scale to Table 1's unit)
    ("mean_pm", "mean_pm", "kPa"),
    ("T_A", "T_A", "ms"),
    ("T_R", "T_R", "ms"),
    ("T_A_steady", "T_A", "ms"),
    ("T_R_steady", "T_R", "ms"),
    ("T_sil", "T_sil", "ms"),
    ("P_d", "P_d", "kPa"),
    ("T_ce", "T_ce", "ms"),
    ("pm_e", "pm_e", "kPa"),
)


def _fmt(v) -> str:
    if v is None:
        return "-"
    if isinstance(v, (list, tuple)):
        return f"{v[0]:.3g} ({v[1]:.2g})"
    return f"{v:.3g}"


def pv(
    breaths: list[str], name: str = "pv", reed=None, tag: str = "", gestures: str | None = None
) -> dict:
    """Every condition on the main clarinet (``reed``: a ``depth.reed.ReedParams`` in place of the
    clarinet's, for step 2's option) -> reports/woodwind/depth/<name>/."""
    from varimu.woodwind import audit
    from varimu.woodwind import clarinet as cl
    from varimu.woodwind.depth import articulation as ar

    out = OUT / name
    out.mkdir(parents=True, exist_ok=True)
    from varimu.woodwind.depth import embouchure as emb

    geo = emb.tune(reed)
    res: dict = {}
    keep: dict = {}
    for breath in breaths:
        for art in ar.ARTICULATIONS:
            for tempo in ar.TEMPI:
                for dyn in ar.DYNAMICS:
                    key = f"{breath}_{art}_{tempo}_{dyn}"
                    with emb.clarinet_reed(reed):
                        ctl, notes, _ = ar.performance(art, tempo, dyn, breath, gestures=gestures)
                        o = cl.simulate(geo, ctl)
                    m = ar.measure(o, ctl, notes)
                    s = ar.summarize(m, art)
                    played = [
                        (cl.midi_of(x.written) - cl.WRITTEN_SHIFT, x.on_s, x.off_s) for x in notes
                    ]
                    s["audit"] = audit.summary(audit.audit(o["radiated"], FS, played))
                    # a take in which no note sounds gets no file (loudness matching would only
                    # amplify the shut reed's residue)
                    s["wav"] = (
                        None
                        if s["speaking"].startswith("0 /")
                        else write_wav(out / f"{key}{tag}.wav", o["radiated"])
                    )
                    res[key] = {"summary": s, "notes": m["notes"], "transitions": m["transitions"]}
                    keep[key] = (ctl, o, notes)
                    print(key, json.dumps(s), flush=True)
    (out / "results.json").write_text(json.dumps(res, indent=1, default=float))
    lines = [
        "| condition | breath | speaking | "
        + " | ".join(f"{f[0]} ({f[2]})" for f in PV_FIELDS)
        + " | p̃ (kPa) | p̃ / p̂_m | reed shut | audit: faulted / broken |",
        "|---" * (len(PV_FIELDS) + 7) + "|",
    ]
    for art in ar.ARTICULATIONS:
        for tempo in ar.TEMPI:
            for dyn in ar.DYNAMICS:
                ref = ar.TABLE1.get((art, tempo, dyn), {})
                env = ar.ENVELOPE_KPA[dyn]
                cells = [_fmt(ref.get(f[1])) for f in PV_FIELDS]
                lines.append(
                    f"| {art} {tempo} {dyn} | **measured (players)** | 11 players | "
                    + " | ".join(cells)
                    + f" | {env[0]} ({env[1]}) | ~0.64 | - | - |"
                )
                for breath in breaths:
                    s = res[f"{breath}_{art}_{tempo}_{dyn}"]["summary"]
                    cells = [_fmt(s.get(f[0])) for f in PV_FIELDS]
                    lines.append(
                        f"| | {breath} | {s['speaking']} | "
                        + " | ".join(cells)
                        + f" | {_fmt(s['env_mean'])} | {_fmt(s['env_over_pm'])}"
                        + f" | {_fmt(s['shut_share'])}"
                        + f" | {s['audit'].get('notes_faulted')} / {s['audit'].get('notes_broken')}"
                        + f" of {s['audit'].get('audited')} |"
                    )
    (out / "table.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    pv_plot(out, keep, breaths, tag)
    return res


def pv_plot(out: Path, keep: dict, breaths: list[str], tag: str) -> None:
    """Bar 2 (their Figs. 3-4's blue rectangle) at 120 bpm forte and piano: p̂_m and p̃ over the
    mouth and mouthpiece pressures, as their figures draw them."""
    from varimu.woodwind.depth import articulation as ar

    p = plt()
    for dyn in ar.DYNAMICS:
        fig, ax = p.subplots(len(breaths), 3, figsize=(14, 3.2 * len(breaths)), squeeze=False)
        for i, breath in enumerate(breaths):
            for j, art in enumerate(ar.ARTICULATIONS):
                ctl, o, notes = keep[f"{breath}_{art}_120_{dyn}"]
                t0, t1 = notes[7].on_s - 0.05, notes[11].on_s + 0.30
                sl = slice(int(t0 * FS), int(t1 * FS))
                t = np.arange(sl.start, sl.stop) / FS
                a = ax[i][j]
                a.plot(t, ctl.mouth_pa[sl] / 1e3, color="#7fb8e6", lw=0.6, label="p_m")
                a.plot(t, ar.blowing(ctl.mouth_pa)[sl] / 1e3, color="#123d7a", label="p̂_m")
                a.plot(t, o["mouthpiece"][sl] / 1e3, color="#7cc47c", lw=0.3, label="p")
                a.plot(t, ar.envelope(o["mouthpiece"])[sl] / 1e3, color="#1d5e1d", label="p̃")
                a.plot(t, ctl.tongue[sl] * -2, color="#d08a2a", lw=0.8, label="tongue x -2")
                a.set(title=f"{breath}: {art}, 120 bpm, {dyn}", xlabel="s", ylabel="kPa")
                a.grid(alpha=0.3)
                if i == j == 0:
                    a.legend(fontsize=7, loc="lower right")
        fig.tight_layout()
        fig.savefig(out / f"bar2_120_{dyn}{tag}.png", dpi=90)
        p.close(fig)


def ab_files(files: list[tuple[str, list[tuple[str, str]]]], out_name: str, bars: int = 2) -> list:
    """Listening files from ``pv`` runs: per file (name, [(folder, condition key), ...]) the first
    ``bars`` bars at 120 bpm (half as many at 60: ~4 s either way) of each segment in turn, 0.6 s
    apart, every segment at -20 LUFS (pyloudnorm, on the segment; a take in which no note sounds is
    silence) -> reports/woodwind/depth/<out_name>/<name>.wav and files.json."""
    import pyloudnorm
    import soundfile as sf

    from varimu.woodwind.depth import articulation as ar

    out = OUT / out_name
    out.mkdir(parents=True, exist_ok=True)
    meter = pyloudnorm.Meter(48000)
    rows = []
    for name, segments in files:
        parts, row = [], {"file": f"{name}.wav", "order": segments, "lufs_in": []}
        for folder, key in segments:
            tempo = int(key.split("_")[2])
            nb = bars if tempo == 120 else max(1, bars // 2)
            t_end = ar.START_S + nb * 8 * 30.0 / tempo
            res = json.loads((OUT / folder / "results.json").read_text())
            if res[key]["summary"]["speaking"].startswith("0 /"):
                # no note sounds (and pv wrote no file): silence, not the shut reed's residue
                fs = 48000
                seg = np.zeros(int(t_end * fs))
                row["lufs_in"].append(None)
                row.setdefault("silent", []).append([folder, key])
            else:
                y, fs = sf.read(OUT / folder / f"{key}.wav", dtype="float64")
                seg = y[: int(t_end * fs)].copy()
                fade = int(0.03 * fs)
                seg[-fade:] *= np.linspace(1, 0, fade)
                lufs = meter.integrated_loudness(seg)
                row["lufs_in"].append(round(lufs, 1))
                seg *= 10 ** ((LUFS - lufs) / 20) if np.isfinite(lufs) else 0.0
            parts += [seg, np.zeros(int(0.6 * fs))]
        y = np.concatenate(parts)
        peak = float(np.max(np.abs(y)))
        if peak > 0.99:
            y *= 0.99 / peak
        sf.write(out / f"{name}.wav", y.astype(np.float32), 48000, subtype="FLOAT")
        rows.append(row)
    (out / "files.json").write_text(json.dumps(rows, indent=1))
    return rows


AUDIT_DYN = {"pp": 0.0, "p": 0.12, "mf": 0.25, "f": 0.6, "ff": 0.85}
CLARINETS = {  # name: (depth reed or None = the clarinet's own, breath law[, variant dict])
    "now": (None, "players"),
    "before": ("main", "level"),  # this morning's: the 4 kPa reed, no roll, the level law
    # docs/CLARINET_DEPTH_PLAN.md "The squeak and written B4": candidates, not defaults
    "swept": (None, "players", {"swept_m": 7.5e-3}),  # the reed's induced flow, Nederveen's middle
    "lv250": (None, "players", {"lower_vent": "y250"}),  # the lower vent at the Y250's size
    "damp14": (None, "players", {"damping_x": 1.4}),  # the lip's damping 1.4 x (q_r 1.33)
    "lv250_swept": (None, "players", {"lower_vent": "y250", "swept_m": 7.5e-3}),
    "lvre": (None, "players", {"lower_vent": "redesigned"}),  # scripts/clarinet_lower_vent.py
    "gestures": (None, "players", {"gestures": "measured"}),  # step 4: Pàmies-Vilà's breath
    "lvre_gestures": (None, "players", {"lower_vent": "redesigned", "gestures": "measured"}),
}


def use_variant(v: dict | None) -> None:
    """The clarinet's module state for a variant (swept_m, lower_vent, damping_x; {} = the
    clarinet's own). Pool workers call it too."""
    from varimu.woodwind import clarinet as cl

    v = v or {}
    cl.use_swept(v.get("swept_m", 0.0))
    cl.use_reed((cl.REED[0], cl.REED[1] * v.get("damping_x", 1.0), *cl.REED[2:]))
    cl.GESTURES = v.get("gestures", "smooth")
    if cl.LOWER_VENT != v.get("lower_vent", "designed"):
        cl.use_lower_vent(v.get("lower_vent", "designed"))


def use_clarinet(which: str) -> None:
    """Module state for a ``CLARINETS`` entry (pool workers call it too)."""
    entry = CLARINETS[which]
    use_variant(entry[2] if len(entry) > 2 else None)


def _note_audit(args) -> dict:
    """One note tongued from silence at a dynamic, held 1.0 s, on a clarinet of ``CLARINETS``:
    the whole-note audit (``audit``), its level, mouth pressure and pitch."""
    from varimu.woodwind import audit
    from varimu.woodwind import clarinet as cl
    from varimu.woodwind.depth import embouchure as emb

    which, midi, dyn = args
    reed, law = CLARINETS[which][:2]
    use_clarinet(which)
    r = None if reed is None else rd.REEDS[reed]
    geo = emb.tune(r)
    with emb.clarinet_reed(r):
        ev = [air.Event(0.05, midi, True, AUDIT_DYN[dyn]), air.Event(1.05, midi, False)]
        ctl = cl.perform(ev, 1.2, seed=1, law=law)
        out = cl.simulate(geo, ctl)
    a = audit.audit(out["radiated"], FS, [(midi, 0.05, 1.05)])[0]
    i0, i1 = int(0.5 * FS), int(1.0 * FS)
    rad = out["radiated"][i0:i1]
    return {
        "clarinet": which, "midi": midi, "written": cl.name_of(midi + cl.WRITTEN_SHIFT),
        "dyn": dyn, "mouth_kpa": round(float(np.median(ctl.mouth_pa[i0:i1])) / 1e3, 3),
        "spl_db": round(float(20 * np.log10(max(np.sqrt(np.mean(rad**2)), 1e-9) / 2e-5)), 2),
        "faults": audit.faults(a), "breaks": a.get("breaks"), "cents": a.get("cents_median"),
        "off_pct": a.get("off_pct"),
    }  # fmt: skip


def notes_audit(which: list[str], workers: int = 7, out_name: str = "notes_audit") -> dict:
    """Every playable note at pp / p / mf / f / ff on each clarinet: faults, breaks, levels, and
    the level steps mf - pp, ff - mf against Iowa's per note."""
    from multiprocessing import Pool

    from varimu.woodwind import clarinet as cl
    from varimu.woodwind.depth import embouchure as emb

    for w in which:
        reed = CLARINETS[w][0]
        use_clarinet(w)
        emb.tune(None if reed is None else rd.REEDS[reed])
    use_clarinet("now")
    notes = [m for m in cl.NOTES if cl.fingering(m) is not None]
    jobs = [(w, m, d) for w in which for m in notes for d in AUDIT_DYN]
    with Pool(workers) as pool:
        rows = pool.map(_note_audit, jobs)
    root = Path(__file__).resolve().parents[1]
    iowa = json.loads((root / "reports/woodwind/loudness/iowa.json").read_text())["clarinet"]
    res = {"rows": rows, "summary": {}}
    for w in which:
        rs = [r for r in rows if r["clarinet"] == w]
        steps: dict = {"mf-pp": [], "ff-mf": [], "iowa_mf-pp": [], "iowa_ff-mf": []}
        for m in notes:
            lv = {r["dyn"]: r["spl_db"] for r in rs if r["midi"] == m}
            steps["mf-pp"].append(lv["mf"] - lv["pp"])
            steps["ff-mf"].append(lv["ff"] - lv["mf"])
            io = iowa["notes"].get(cl.name_of(m))
            if io:
                steps["iowa_mf-pp"].append(io["mf"] - io["pp"])
                steps["iowa_ff-mf"].append(io["ff"] - io["mf"])
        faulted = [r for r in rs if r["faults"]]
        res["summary"][w] = {
            "notes": len(rs),
            "faulted": len(faulted),
            "broken": sum(bool(r["breaks"]) for r in rs),
            "faulted_by_dyn": {d: sum(r["dyn"] == d for r in faulted) for d in AUDIT_DYN},
            "faulted_notes": sorted(
                f"{r['written']} {r['dyn']}: {','.join(r['faults'])}" for r in faulted
            ),
            "mouth_kpa_median": {
                d: round(float(np.median([r["mouth_kpa"] for r in rs if r["dyn"] == d])), 2)
                for d in AUDIT_DYN
            },
            "steps_median_db": {k: round(float(np.median(v)), 2) for k, v in steps.items() if v},
        }
        print(
            w,
            json.dumps({k: v for k, v in res["summary"][w].items() if k != "faulted_notes"}),
            flush=True,
        )
    out = OUT / out_name
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps(res, indent=1))
    return res


PA_NOTES = ("E3", "A3", "D4", "G4", "B4", "D5", "G5", "A5")  # written, across the registers
PA_GRID = tuple(round(1400.0 + 200.0 * i) for i in range(19))  # 1.4 .. 5.0 kPa


def _pa_level(args) -> dict:
    """One tongued note at a mouth pressure (Pa) on a reed: its steady level (dB SPL, 0.45-1.08 s)
    and whether it speaks in tune (within 50 c), as ``woodwind_loudness_study.py table`` does."""
    from dataclasses import replace

    from varimu.woodwind import clarinet as cl
    from varimu.woodwind import loudness
    from varimu.woodwind.depth import embouchure as emb

    reed_name, written, pa = args
    r = None if reed_name == "clarinet" else rd.REEDS[reed_name]
    geo = emb.tune(r)
    midi = cl.midi_of(written) - cl.WRITTEN_SHIFT
    with emb.clarinet_reed(r):
        ev = [air.Event(0.02, midi, True, 0.5), air.Event(1.1, midi, False)]
        ctl = cl.perform(ev, 1.15, ideal=True, law="linear")
        g = loudness.linear_gamma(0.5) * air.REED_CLOSING_PA
        out = cl.simulate(geo, replace(ctl, mouth_pa=ctl.mouth_pa * pa / g))
    i0, i1 = int(0.45 * FS), int(1.08 * FS)
    rad = out["radiated"][i0:i1]
    spl = float(20 * np.log10(max(np.sqrt(np.mean(rad**2)), 1e-9) / 2e-5))
    f = air.pitch_hz(out["mouthpiece"][i0:i1], FS, air.hz(midi))
    ok = bool(np.isfinite(f) and abs(1200 * math.log2(f / air.hz(midi))) < 50)
    return {"reed": reed_name, "note": written, "pa": pa, "spl_db": round(spl, 2), "ok": ok}


def pa_levels(reeds: list[str], workers: int = 7, out_name: str = "pa_levels") -> dict:
    """Levels against the mouth pressure in pascals per reed on ``PA_NOTES``, and the players'
    breath law (``loudness.PLAYERS_KPA``) read off them per dynamic, against the Iowa clarinet's
    per-note steps (mf - pp, ff - mf)."""
    from multiprocessing import Pool

    from varimu.woodwind import clarinet as cl
    from varimu.woodwind import loudness
    from varimu.woodwind.depth import embouchure as emb

    for name in reeds:  # tune once here, not in every worker
        emb.tune(None if name == "clarinet" else rd.REEDS[name])
    jobs = [(n, w, pa) for n in reeds for w in PA_NOTES for pa in PA_GRID]
    with Pool(workers) as pool:
        rows = pool.map(_pa_level, jobs)
    root = Path(__file__).resolve().parents[1]
    iowa = json.loads((root / "reports/woodwind/loudness/iowa.json").read_text())["clarinet"]
    v, kpa = zip(*loudness.PLAYERS_KPA, strict=True)
    dyn = {"pp": 0.0, "p": 0.12, "mf": 0.25, "f": 0.6, "ff": 0.85}
    res = {"grid_pa": PA_GRID, "rows": rows, "players_kpa": loudness.PLAYERS_KPA, "reeds": {}}
    for name in reeds:
        per = {}
        for w in PA_NOTES:
            rs = [r for r in rows if r["reed"] == name and r["note"] == w]
            pa = np.array([r["pa"] for r in rs])
            lv = np.array([r["spl_db"] for r in rs])
            ok = np.array([r["ok"] for r in rs])
            e = {"speaks_from_pa": float(pa[ok][0]) if ok.any() else None}
            for d, vel in dyn.items():
                x = float(np.interp(vel, v, kpa)) * 1e3
                k = int(np.argmin(np.abs(pa - x)))
                e[d] = round(float(np.interp(x, pa, lv)), 2) if ok[k] else None
            if e["pp"] is not None and e["mf"] is not None:
                e["mf-pp"] = round(e["mf"] - e["pp"], 2)
            if e["ff"] is not None and e["mf"] is not None:
                e["ff-mf"] = round(e["ff"] - e["mf"], 2)
            io = iowa["notes"].get(cl.name_of(cl.midi_of(w) - cl.WRITTEN_SHIFT))
            if io:
                e["iowa_mf-pp"] = round(io["mf"] - io["pp"], 2)
                e["iowa_ff-mf"] = round(io["ff"] - io["mf"], 2)
            per[w] = e

        def med(k, per=per):
            x = [e[k] for e in per.values() if e.get(k) is not None]
            return round(float(np.median(x)), 2) if x else None

        res["reeds"][name] = {"notes": per, "median": {k: med(k) for k in ("mf-pp", "ff-mf")}}
        print(name, res["reeds"][name]["median"], json.dumps(per), flush=True)
    out = OUT / out_name
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps(res, indent=1))
    return res


def levels(table: str = "clarinet_loudness.json", out_name: str = "levels") -> dict:
    """Each breath law's steady levels at pp / mf / ff per note, read off a measured level table
    (``config/woodwind/<table>``: each note tongued at fixed gammas, ``woodwind_loudness_study.py
    table``), against the Iowa clarinet's per-note levels (``reports/woodwind/loudness/iowa.json``):
    the steps mf - pp and ff - mf, per note and their medians. A law's gamma outside a note's
    speaking range is reported as such."""
    from varimu.woodwind import clarinet as cl
    from varimu.woodwind import loudness

    root = Path(__file__).resolve().parents[1]
    tab = json.loads((root / "config" / "woodwind" / table).read_text(encoding="utf-8"))["notes"]
    iowa = json.loads((root / "reports/woodwind/loudness/iowa.json").read_text())["clarinet"]
    dyn_vel = {"pp": 0.0, "p": 0.12, "mf": 0.25, "f": 0.6, "ff": 0.85}
    laws = {"level": loudness.clarinet_gamma, "players": loudness.clarinet_players_gamma}
    res = {"iowa_median": iowa["median_db"], "laws": {}}
    for law, gamma in laws.items():
        rows = {}
        for m, row in tab.items():
            g, lv = np.asarray(row["gamma"]), np.maximum.accumulate(np.asarray(row["level_db"]))
            r = {"note": row["name"]}
            for d, v in dyn_vel.items():
                x = gamma(int(m), v)
                r[f"gamma_{d}"] = round(x, 3)
                r[d] = round(float(np.interp(x, g, lv)), 2) if g[0] <= x <= g[-1] else None
            if r["pp"] is not None and r["mf"] is not None:
                r["mf-pp"] = round(r["mf"] - r["pp"], 2)
            if r["ff"] is not None and r["mf"] is not None:
                r["ff-mf"] = round(r["ff"] - r["mf"], 2)
            name = cl.name_of(int(m))
            if name in iowa["notes"]:
                io = iowa["notes"][name]
                r["iowa_mf-pp"] = round(io["mf"] - io["pp"], 2)
                r["iowa_ff-mf"] = round(io["ff"] - io["mf"], 2)
            rows[name] = r

        def med(k, rows=rows):
            v = [r[k] for r in rows.values() if r.get(k) is not None]
            return round(float(np.median(v)), 2) if v else None

        res["laws"][law] = {
            "median": {k: med(k) for k in ("mf-pp", "ff-mf")},
            "silent_at": {d: [n for n, r in rows.items() if r[d] is None] for d in dyn_vel},
            "notes": rows,
        }
        print(
            law,
            res["laws"][law]["median"],
            {d: len(v) for d, v in res["laws"][law]["silent_at"].items()},
        )
    print("iowa", iowa["median_db"])
    out = OUT / out_name
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps(res, indent=1))
    return res


def wav_ab(files: list[str], out_path: str, match_s: float | None = None) -> dict:
    """Whole WAVs under reports/woodwind/depth/ in turn, 0.6 s apart, each at -20 LUFS (measured
    on the first ``match_s`` seconds when given: a part the takes share)."""
    import pyloudnorm
    import soundfile as sf

    meter = pyloudnorm.Meter(48000)
    parts, lufs_in = [], []
    for f in files:
        y, fs = sf.read(OUT / f, dtype="float64")
        lv = meter.integrated_loudness(y if match_s is None else y[: int(match_s * fs)])
        lufs_in.append(round(lv, 1))
        parts += [y * 10 ** ((LUFS - lv) / 20), np.zeros(int(0.6 * fs))]
    y = np.concatenate(parts)
    y *= min(1.0, 0.99 / float(np.max(np.abs(y))))
    out = OUT / out_path
    out.parent.mkdir(parents=True, exist_ok=True)
    sf.write(out, y.astype(np.float32), 48000, subtype="FLOAT")
    return {"file": out_path, "order": files, "lufs_in": lufs_in}


SQUEAK_TAKES = {  # name: (CLARINETS entry, ideal fingers)
    "now": ("now", False),
    "swept": ("swept", False),  # the reed's induced flow (Nederveen): the instrument-side cure
    "fingers_together": ("now", True),  # every control at once: what a coordinated player gives
    "lvre": ("lvre", False),  # the lower vent redesigned under today's reed
}


def _squeak_take(args) -> tuple[str, str]:
    """One take of ``squeak``'s phrases: "slur" = written B4 slurred to E4 at mf (quarter = 133:
    the phrase bench's last pair, seed 1, alone), "b4" = written A#4 B4 C5 tongued at mf, then B4
    at pp p mf f ff (0.8 s each, 0.3 s apart)."""
    import soundfile as sf
    from scipy import signal as sg

    from varimu.woodwind import clarinet as cl

    phrase, take = args
    which, ideal = SQUEAK_TAKES[take]
    use_clarinet(which)
    geo = cl.tune(verbose=False)
    ev, t = [], 0.15
    if phrase == "slur":
        b4, e4 = (cl.midi_of(n) - cl.WRITTEN_SHIFT for n in ("B4", "E4"))
        mf = AUDIT_DYN["mf"]
        ev = [air.Event(t, b4, True, mf), air.Event(t + 0.45, e4, True, mf),
              air.Event(t + 0.46, b4, False), air.Event(t + 0.45 + 0.51, e4, False)]  # fmt: skip
        seconds = 1.4
    else:
        seq = [(n, "mf") for n in ("A#4", "B4", "C5")] + [("B4", d) for d in AUDIT_DYN]
        for n, d in seq:
            m = cl.midi_of(n) - cl.WRITTEN_SHIFT
            ev += [air.Event(t, m, True, AUDIT_DYN[d]), air.Event(t + 0.8, m, False)]
            t += 1.1
        seconds = t + 0.3
    out = cl.simulate(geo, cl.perform(ev, seconds, seed=1, ideal=ideal))
    y = sg.resample_poly(out["radiated"], 1, 2)
    name = f"squeak/{phrase}_{take}.wav"
    (OUT / "squeak").mkdir(parents=True, exist_ok=True)
    sf.write(OUT / name, (y / max(float(np.max(np.abs(y))), 1e-9) * 0.5).astype(np.float32), 48000,
             subtype="FLOAT")  # fmt: skip
    return phrase, name


def squeak() -> list:
    """docs/CLARINET_DEPTH_PLAN.md "The squeak and written B4": the listening files ->
    reports/woodwind/depth/squeak/ (the takes, then the A/B files at -20 LUFS each)."""
    from multiprocessing import Pool

    from varimu.woodwind import clarinet as cl

    for take in SQUEAK_TAKES.values():  # tune once here
        use_clarinet(take[0])
        cl.tune(verbose=False)
    jobs = [("slur", k) for k in ("now", "swept", "fingers_together")] + [
        ("b4", k) for k in ("now", "lvre")
    ]
    with Pool(5) as pool:
        names = dict(((ph, n.split("_", 1)[1][:-4]), n) for ph, n in pool.map(_squeak_take, jobs))
    files = [
        wav_ab([names[("slur", k)] for k in ("now", "swept", "fingers_together")],
               "squeak/AB_slur_B4_E4_mf.wav", match_s=0.6),
        wav_ab([names[("b4", k)] for k in ("now", "lvre")], "squeak/AB_written_B4.wav"),
    ]  # fmt: skip
    (OUT / "squeak" / "files.json").write_text(json.dumps(files, indent=1))
    return files


RELEASE_GRID_S = (0.10, 0.15, 0.20, 0.25)


def _release_run(args) -> dict:
    """Pamies-Vila's melody, slow staccato, with the notes ended by the breath at release time r
    (None: today's tongue): their measures."""
    from varimu.woodwind import clarinet as cl
    from varimu.woodwind.depth import articulation as ar

    dyn, r = args
    if r is not None:
        cl.BREATH_RELEASE_S = r
    geo = cl.tune(verbose=False)
    # technique II's timing with the breath release; today's: technique I's with the tongue
    art = "staccato" if r is None else "staccato_ii"
    rel = "tongue" if r is None else "breath"
    ctl, notes, _ = ar.performance(art, 60, dyn, "ours", releases=rel)
    o = cl.simulate(geo, ctl)
    m = ar.measure(o, ctl, notes)
    s = ar.summarize(m, "staccato")
    return {"dyn": dyn, "release_s": r, **{k: s[k] for k in ("T_R", "T_R_steady", "T_A", "pm_e", "T_ce",
            "T_sil", "speaking")}}  # fmt: skip


def release() -> dict:
    """The breath release (``clarinet.RELEASES`` "breath") fitted to Pamies-Vila et al. 2018's
    technique II on their melody's slow staccato: T_R 152 (47) ms, p̂_m;e 1.7 (0.3) kPa, T_ce
    -137 (64) ms, T_A 52 / 36 ms (p / f); today's tongue for comparison ->
    reports/woodwind/depth/release/results.json."""
    from multiprocessing import Pool

    from varimu.woodwind import clarinet as cl

    cl.tune(verbose=False)
    jobs = [(d, r) for d in ("p", "f") for r in (None, *RELEASE_GRID_S)]
    with Pool(min(12, len(jobs))) as pool:
        rows = pool.map(_release_run, jobs)
    for r in rows:
        print(json.dumps(r), flush=True)
    out = OUT / "release"
    out.mkdir(parents=True, exist_ok=True)
    ref = {"T_R": (152, 47), "pm_e": (1.7, 0.3), "T_ce": (-137, 64), "T_A": {"p": 52, "f": 36}}
    (out / "results.json").write_text(json.dumps({"technique_II": ref, "rows": rows}, indent=1))
    return {"rows": rows}


def pv_ab(folders: list[str], keys: list[str], out_name: str) -> list:
    """One file per condition: that condition from each folder in turn (reeds compared)."""
    return ab_files([(k, [(f, k) for f in folders]) for k in keys], out_name)


def breath_ab(folders: list[str], conds: list[str], out_name: str) -> list:
    """One file per reed folder and condition (e.g. legato_60_p): our breath law, then the players'
    measured pressures, on the same reed and phrase."""
    label = {"pv": "main", "pv_dalmont_mid": "embouchure"}
    files = [
        (f"{label.get(f, f)}_{c}", [(f, f"ours_{c}"), (f, f"measured_{c}")])
        for f in folders
        for c in conds
    ]
    return ab_files(files, out_name)


def tone(
    reeds: list[str], vels: list[float], out_name: str = "tone", gammas: list[float] | None = None
) -> dict:
    """``scripts/clarinet_tone.py``'s nine notes and score against the Iowa MIS clarinet, per reed
    (``clarinet`` the clarinet's own; else a ``depth.reed.REEDS`` name, with its own tuning) and
    velocity (the clarinet's law, ``clarinet.perform``'s default); scored against
    Iowa mf and ff -> reports/woodwind/depth/<out_name>/results.json. ``gammas``: every note blown
    at these p_mouth / p_M instead (``clarinet_tone.py --gamma``), past the law's 0.60 (the players'
    pascals)."""
    import importlib.util

    from varimu.woodwind import clarinet as cl
    from varimu.woodwind import loudness
    from varimu.woodwind import reference as ref
    from varimu.woodwind.depth import embouchure as emb

    spec = importlib.util.spec_from_file_location(
        "clarinet_tone", Path(__file__).with_name("clarinet_tone.py")
    )
    ct = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ct)
    real = {d: ref.reference_tones(d) for d in ("mf", "ff")}
    res = {}
    for name in reeds:
        r = None if name == "clarinet" else rd.REEDS[name]  # "clarinet": its own reed
        geo = emb.tune(r)
        for v in gammas or vels:
            keep = air.BREATH_GAMMA
            try:
                if gammas:
                    air.BREATH_GAMMA = (v, v)
                with emb.clarinet_reed(r):
                    model = ct.model_tones(
                        geo, 0.5 if gammas else v, "linear" if gammas else "players"
                    )
                    if gammas:
                        pa = v * cl.REED_P_M_PA
                    elif v >= loudness.CLARINET_MF_VEL:  # the players' pascals
                        pa = float(np.interp(v, *zip(*loudness.PLAYERS_KPA, strict=True))) * 1e3
                    else:  # below mf each note's own (its level curve)
                        pa = float("nan")
            finally:
                air.BREATH_GAMMA = keep
            row = {"gamma" if gammas else "vel": v, "mouth_pa": None if pa != pa else round(pa)}
            for d in ("mf", "ff"):
                row[d] = ct.score(model, real[d], False)
            res[f"{name}_{'g' if gammas else 'vel'}{v}"] = row
            print(name, json.dumps(row), flush=True)
    out = OUT / out_name
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps(res, indent=1))
    return res


DEFAULT_REEDS = ["massless", "main", "old", "bare", "measured_pm"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "what",
        choices=(
            "d0",
            "d1",
            "d2",
            "d3",
            "pv",
            "ab",
            "breath_ab",
            "tone",
            "r1",
            "wav_ab",
            "levels",
            "pa_levels",
            "notes_audit",
            "squeak",
            "release",
        ),
    )
    ap.add_argument("--vels", nargs="*", type=float, default=[0.25, 0.5, 0.85])
    ap.add_argument("--gammas", nargs="*", type=float, help="tone: blow at these gammas")
    ap.add_argument("--folders", nargs="*", help="ab: pv folders in playing order")
    ap.add_argument("--keys", nargs="*", help="ab: conditions, e.g. measured_portato_120_p")
    ap.add_argument("--breaths", nargs="*", default=["ours", "measured"])
    ap.add_argument("--reed", help="pv: a depth.reed.REEDS name in place of the clarinet's")
    ap.add_argument("--reeds", nargs="*", default=DEFAULT_REEDS)
    ap.add_argument("--walls", nargs="*", default=["viscothermal", "raman"])
    ap.add_argument("--hold", type=float, default=0.8)
    ap.add_argument("--name", help="d3: the output folder (default d3)")
    ap.add_argument("--engine", default="rust", choices=("rust", "python"))
    ap.add_argument("--clarinets", nargs="*", default=["now", "before"], help="notes_audit")
    ap.add_argument("--gestures", choices=("smooth", "measured"), help="pv: clarinet.GESTURES")
    a = ap.parse_args()
    global ENGINE
    ENGINE = a.engine
    if a.what == "d1":
        d1()
    elif a.what == "d2":
        d2()
    elif a.what == "d3":
        d3(a.reeds, a.walls, a.hold, a.name or "d3")
    elif a.what == "release":
        release()
    elif a.what == "squeak":
        print(json.dumps(squeak(), indent=1))
    elif a.what == "notes_audit":
        notes_audit(a.clarinets, out_name=a.name or "notes_audit")
    elif a.what == "pa_levels":
        pa_levels(a.reeds if a.reeds != DEFAULT_REEDS else ["clarinet", "dalmont_mid_roll"])
    elif a.what == "levels":
        levels()
    elif a.what == "wav_ab":
        print(wav_ab(a.keys, a.name))
    elif a.what == "r1":
        r1()
    elif a.what == "tone":
        tone(
            a.reeds if a.reeds != DEFAULT_REEDS else ["clarinet", "main"],
            a.vels,
            a.name or "tone",
            a.gammas,
        )
    elif a.what == "breath_ab":
        breath_ab(a.folders, a.keys, a.name or "listen_breath")
    elif a.what == "ab":
        pv_ab(a.folders, a.keys, a.name or "listen")
    elif a.what == "pv":
        if a.reed:
            pv(a.breaths, a.name or f"pv_{a.reed}", rd.REEDS[a.reed], gestures=a.gestures)
        else:
            pv(a.breaths, a.name or "pv", gestures=a.gestures)
    else:
        d0(a.hold)


if __name__ == "__main__":
    main()
