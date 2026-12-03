"""Brassiness: the trumpet's top against the breath, linear and nonlinear bore
(docs/TRUMPET_PLAN.md, TP3), against Fletcher & Tarnopolsky 1999.

Written C4, C5 and C6 held at breaths from threshold to ~20 kPa (the trumpet's lip, the player's
lip tension per note from scripts/trumpet_phrases.py's table), with lips.simulate's ``nl`` 0 and
1. Per cell: the level at 1 m (dB SPL, and A-weighted), and F&T's Fig. 9 measure, the frequency
above which every harmonic is more than 20 dB below the spectrum's peak.

F&T's Fig. 9 (player GC, a Bb trumpet; read off the figure to about +-1 kHz): the measure is
about linear in blowing pressure, C4's line through ~2 kHz at 2 kPa and ~16 kHz at ~8.5 kPa; C5's
and C6's are C4's with the pressures times 2^(3/4) and 4^(3/4) (their eq. 8's scaling, which their
points follow). Their Fig. 1: a low note ~92 dB(A) at 3.3 kPa, ~103 at 6.6 kPa.

    uv run --extra fast --extra listen python scripts/trumpet_brassiness.py [--flux ec|mp5]

-> reports/woodwind/trumpet/brassiness/ (summary.json, brassiness.png; with --flux, a subfolder).
On the trumpet's bell (the BEM's radiation, radiation.py) heard at F&T's point, 1 m on axis.
"""

from __future__ import annotations

import glob
import json
import math
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.woodwind import brass, lips, radiation, steepen  # noqa: E402
from varimu.woodwind import trumpet as tr  # noqa: E402
from varimu.woodwind import trumpet_lab as lab  # noqa: E402
from varimu.woodwind.brass import FS_SIM, Event, hz  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "trumpet" / "brassiness"
NOTES = {"C4": (1.6, 20.0), "C5": (2.8, 20.0), "C6": (5.0, 24.0)}  # kPa range per note
N_P = 9
FT_POINT = radiation.Radiation(point="ft_1m")  # the trumpet's bell, heard where F&T measured


def fandt_khz(note: str, p_kpa: float) -> float:
    """F&T's Fig. 9 lines: C4 2 kHz at 2 kPa, 16 kHz at 8.5 kPa; C5 / C6 pressures x 2^0.75,
    4^0.75."""
    scale = {"C4": 1.0, "C5": 2**0.75, "C6": 4**0.75}[note]
    p = p_kpa / scale
    return max(0.0, 2.0 + (16.0 - 2.0) * (p - 2.0) / (8.5 - 2.0))


def ratio_table() -> dict[int, float]:
    # the two_d lip's own tables (not another lip's, e.g. two_d_x15), the newest
    paths = sorted(
        (
            q
            for q in glob.glob(str(ROOT / "cache" / "woodwind" / "trumpet_phrases_two_d_*.json"))
            if re.fullmatch(r"trumpet_phrases_two_d_[0-9a-f]{12}\.json", Path(q).name)
        ),
        key=lambda q: Path(q).stat().st_mtime,
    )
    d = json.loads(Path(paths[-1]).read_text(encoding="utf-8"))
    return {int(k): v["ratio"] for k, v in d.items() if v["ratio"] is not None}


def a_weight_db(f: np.ndarray) -> np.ndarray:
    f2 = f * f
    ra = (
        12194**2
        * f2
        * f2
        / ((f2 + 20.6**2) * np.sqrt((f2 + 107.7**2) * (f2 + 737.9**2)) * (f2 + 12194**2))
    )
    return 20 * np.log10(np.maximum(ra, 1e-12)) + 2.0


def measure(y: np.ndarray, f0: float) -> dict:
    f, pw = signal.welch(y, FS_SIM, nperseg=1 << 14)
    hs = []
    for k in range(1, int(20000 / f0)):
        w = (f > k * f0 * 0.97) & (f < k * f0 * 1.03)
        hs.append((k * f0, float(pw[w].max()) if np.any(w) else 1e-30))
    lv = np.array([10 * math.log10(max(v, 1e-30)) for _, v in hs])
    fr = np.array([x for x, _ in hs])
    above = np.flatnonzero(lv > lv.max() - 20.0)
    cutoff = float(fr[above[-1]]) if above.size else float("nan")
    spl = 20 * math.log10(max(float(np.std(y)), 1e-12) / 2e-5)
    df = f[1] - f[0]
    spl_a = 10 * math.log10(
        max(float(np.sum(pw * 10 ** (a_weight_db(np.maximum(f, 1.0)) / 10)) * df), 1e-30) / 4e-10
    )
    return {"cutoff_khz": cutoff / 1e3, "spl": spl, "spl_a": spl_a, "harm_db": (lv - lv.max())[:12]}


def cell(args):
    note, p_kpa, nl, ratio, flux = args
    if flux:
        steepen.FLUX = flux
    m = lab.written(note)
    valves, _ = tr.note(lab.GEO, m)
    chart = brass.Chart(tr.N_VALVES, lambda _m: (valves, ratio * hz(m)), "brassiness")
    ctl = brass.perform(chart, [Event(0.01, m, True, 0.5), Event(2.0, m, False)], 0.7, ideal=True)
    ctl.mouth_pa = ctl.mouth_pa / max(float(ctl.mouth_pa.max()), 1e-9) * p_kpa * 1e3
    horn, net = lab.net_for()
    out = lips.simulate(horn, ctl, lab.LIP, net, nl=nl, radiation=FT_POINT)
    y = out["radiated"][int(0.35 * FS_SIM) :]
    cup = out["mouthpiece"][int(0.35 * FS_SIM) :]
    ok = bool(np.all(np.isfinite(y)))
    r = (
        measure(y, hz(m))
        if ok
        else {
            "cutoff_khz": float("nan"),
            "spl": float("nan"),
            "spl_a": float("nan"),
            "harm_db": np.full(12, np.nan),
        }
    )
    f = brass.pitch_hz(cup, FS_SIM, hz(m)) if ok else float("nan")
    speaks = bool(np.isfinite(f) and abs(1200 * math.log2(f / hz(m))) < 100)
    return note, p_kpa, nl, speaks, r


def main() -> None:
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--flux", choices=("ec", "mp5"), default=None)
    args = ap.parse_args()
    out = OUT / f"flux_{args.flux}" if args.flux else OUT
    radiation.bem(FT_POINT)  # the BEM once, before the workers
    ratios = ratio_table()
    jobs = []
    for note, (lo, hi) in NOTES.items():
        for p in np.geomspace(lo, hi, N_P):
            for nl in (0.0, 1.0):
                jobs.append((note, round(float(p), 2), nl, ratios[lab.written(note)], args.flux))
    with ProcessPoolExecutor(6) as ex:
        rows = list(ex.map(cell, jobs))
    out.mkdir(parents=True, exist_ok=True)
    summary = []
    for note, p, nl, speaks, r in rows:
        ref_khz = fandt_khz(note, p)
        summary.append(
            {
                "note": note,
                "p_kpa": p,
                "nl": nl,
                "speaks": speaks,
                "cutoff_khz": round(r["cutoff_khz"], 2),
                "fandt_khz": round(ref_khz, 2),
                "spl": round(r["spl"], 1),
                "spl_a": round(r["spl_a"], 1),
                "harm_db": np.round(r["harm_db"], 1).tolist(),
            }
        )
        print(
            f"{note} {p:5.1f} kPa nl {nl:.0f} speaks {int(speaks)}: 20 dB width "
            f"{r['cutoff_khz']:5.1f} kHz (F&T ~{ref_khz:4.1f}), {r['spl_a']:5.1f} dB(A)"
        )
    (out / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    colors = {"C4": "C0", "C5": "C1", "C6": "C2"}
    for note in NOTES:
        for nl, ls in ((0.0, ":"), (1.0, "-")):
            pts = [s for s in summary if s["note"] == note and s["nl"] == nl and s["speaks"]]
            ax[0].plot(
                [s["p_kpa"] for s in pts],
                [s["cutoff_khz"] for s in pts],
                ls,
                color=colors[note],
                marker="o",
                ms=3,
                label=f"{note} {'nonlinear' if nl else 'linear'}",
            )
            ax[1].plot(
                [s["p_kpa"] for s in pts],
                [s["spl_a"] for s in pts],
                ls,
                color=colors[note],
                marker="o",
                ms=3,
            )
        pp = np.linspace(*NOTES[note], 50)
        ax[0].plot(
            pp,
            [min(fandt_khz(note, x), 20) for x in pp],
            "--",
            color=colors[note],
            alpha=0.4,
            label=f"{note} F&T Fig. 9",
        )
    ax[1].plot([3.3, 6.6], [92, 103], "k^", label="F&T Fig. 1, a low note")
    ax[0].set(
        xscale="log", xlabel="blowing pressure (kPa)", ylabel="20 dB bandwidth (kHz)", ylim=(0, 20)
    )
    ax[1].set(xscale="log", xlabel="blowing pressure (kPa)", ylabel="dB(A) at 1 m")
    ax[0].legend(fontsize=6, ncol=2)
    ax[1].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(out / "brassiness.png", dpi=120)
    print(f"-> {out}")


if __name__ == "__main__":
    main()
