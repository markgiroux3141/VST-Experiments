"""The flute's passive tube against its measured impedance (docs/FLUTE_PLAN.md).

The Pearl PF-661 on ``jet.input_impedance`` (the time-domain model's grid, solved in the
frequency domain) at the UNSW bench's air, against UNSW's measured input impedance per
fingering (``Cfoot.xlsx``, Wolfe, Smith, Tann & Fletcher 2001; downloaded to
cache/woodwind/sources/flute/unsw_impedance/csv/). Compares the impedance minima (the
resonances a jet plays) in cents, per fingering, and plots |Z|.

The bench's head is a 7.8 mm pipe on the embouchure hole with a short stub for the lips
(WSTF 2001 s. 3); ``--entry`` sets the riser's top radius the model narrows to (Dickens's
``entryratio``: his model of the same measurements narrows the riser to the head's 3.9 mm),
``--stub-mm`` a stub's length at that radius.

    uv run python scripts/flute_impedance_check.py [--entry 3.9] [--stub-mm 0] [--plot]
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

import numpy as np

from varimu.woodwind import flute as fl
from varimu.woodwind import jet

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "cache" / "woodwind" / "sources" / "flute" / "unsw_impedance" / "csv"
OUT = ROOT / "reports" / "woodwind" / "flute" / "impedance"

# UNSW's C-foot columns -> Dickens's strings (the same fingerings; the site's names).
MEASURED = {
    "C4": "C4", "C#4": "C#4", "D4": "D4", "D#4": "D#4", "E4-5": "E4/5", "F4-5": "F4/5",
    "F#4-5": "F#4/5", "G4-5": "G4/5", "G#4-5": "G#4/5", "A4-5": "A4/5", "A#4-5": "A#4/5",
    "B4-5": "B4/5", "C5-6": "C5/6", "C#5-6": "C#5/6", "D5": "D5", "D#5": "D#5", "D#6": "D#6",
    "E6_split": "E6_split", "E6_nosplit": "E6_nosplit", "F6": "F6", "F#6": "F#6a", "G6": "G6",
    "G#6": "G#6", "A6": "A6", "A#6": "A#6", "B6": "B6", "C7": "C7", "D7": "D7", "E7": "E7",
    "F7": "F7", "F#7": "F#7",
}  # fmt: skip


def load(kind: str) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    rows = list(csv.reader(open(SRC / f"Cfoot_{kind}.csv", encoding="utf-8")))
    head = rows[0]
    data = np.array([[float(v) for v in r] for r in rows[1:]])
    cols = {}
    for k, name in enumerate(head[1:], start=1):
        cols.setdefault(name, data[:, k])  # the first of a repeated name
    return data[:, 0], cols


def measured() -> tuple[np.ndarray, dict[str, np.ndarray]]:
    f, re = load("real")
    _, im = load("imaginary")
    return f, {k: re[k] + 1j * im[k] for k in re}


def minima(
    f: np.ndarray, z: np.ndarray, fmin: float = 260.0, fmax: float = 3000.0, depth: float = 0.7
) -> np.ndarray:
    """|Z|'s prominent minima: log|Z| smoothed over ~11 Hz (the measurements' noise), each
    minimum at least ``depth`` (natural log) under the maxima on both sides."""
    from scipy.signal import find_peaks, savgol_filter

    lz = savgol_filter(np.log(np.abs(z)), 9, 2)
    k, _ = find_peaks(-lz, prominence=depth)
    k = k[(k > 0) & (k < f.size - 1)]
    den = lz[k - 1] - 2 * lz[k] + lz[k + 1]
    off = 0.5 * (lz[k - 1] - lz[k + 1]) / np.where(den != 0, den, 1.0)
    m = np.interp(k + off, np.arange(f.size), f)
    return m[(m > fmin) & (m < fmax)]


def cents(a: float, b: float) -> float:
    return 1200 * math.log2(a / b)


def compare(entry_mm: float, stub_mm: float, air: jet.Air = jet.UNSW_BENCH) -> dict:
    f, meas = measured()
    flute = fl.pearl_pf661()
    names = [n for n in MEASURED if n in meas]
    strings = [fl.DICKENS_STRINGS[MEASURED[n]] for n in names]
    lifts = np.stack([fl.lifts_of(fl.holes_of(s), flute) for s in strings])
    g = jet.grid(flute, air)
    stub = g.emb_rho * stub_mm * 1e-3 / (math.pi * (entry_mm * 1e-3) ** 2)
    zm = jet.input_impedance(flute, f, lifts, air, r_window_m=entry_mm * 1e-3, extra_mass=stub)
    out = {}
    for k, n in enumerate(names):
        mm = minima(f, meas[n])
        md = minima(f, zm[k])
        pairs = []
        for fm in mm[:6]:
            near = md[np.argmin(np.abs(np.log(md / fm)))] if md.size else float("nan")
            pairs.append((float(fm), float(near), cents(near, fm)))
        out[n] = {"pairs": pairs, "z_model": zm[k], "z_meas": meas[n]}
    return {"f": f, "rows": out}


def summary(res: dict) -> dict:
    rows = res["rows"]
    by_order = {}
    for r in rows.values():
        for j, (_, _, c) in enumerate(r["pairs"]):
            by_order.setdefault(j, []).append(c)
    first = [r["pairs"][0][2] for r in rows.values() if r["pairs"]]
    second = [r["pairs"][1][2] for r in rows.values() if len(r["pairs"]) > 1]
    return {
        "mean_c_by_minimum": {j + 1: float(np.mean(v)) for j, v in by_order.items()},
        "rms_c_by_minimum": {
            j + 1: float(np.sqrt(np.mean(np.square(v)))) for j, v in by_order.items()
        },
        "first_mean_c": float(np.mean(first)),
        "second_mean_c": float(np.mean(second)),
    }


def plot(res: dict, path: Path, names: list[str]) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    f = res["f"]
    fig, axes = plt.subplots(len(names), 1, figsize=(10, 2.2 * len(names)), sharex=True)
    for ax, n in zip(axes, names, strict=True):
        r = res["rows"][n]
        ax.semilogy(f, np.abs(r["z_meas"]), "k", lw=1, label="UNSW measured")
        ax.semilogy(f, np.abs(r["z_model"]), "C3", lw=1, label="model")
        ax.set_ylabel(n)
    axes[0].legend(loc="upper right")
    axes[-1].set_xlabel("Hz")
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=110)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--entry", type=float, default=3.9, help="the riser's top radius, mm")
    ap.add_argument("--stub-mm", type=float, default=0.0)
    ap.add_argument("--plot", action="store_true")
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    res = compare(a.entry, a.stub_mm)
    for n, r in res["rows"].items():
        cs = " ".join(f"{fm:7.1f}:{c:+6.1f}" for fm, _, c in r["pairs"][:5])
        print(f"{n:11s} {cs}")
    s = summary(res)
    print(json.dumps(s, indent=1))
    OUT.mkdir(parents=True, exist_ok=True)
    tag = a.tag or f"entry{a.entry:g}_stub{a.stub_mm:g}"
    rows = {n: [p for p in r["pairs"]] for n, r in res["rows"].items()}
    (OUT / f"minima_{tag}.json").write_text(
        json.dumps(
            {"entry_mm": a.entry, "stub_mm": a.stub_mm, "summary": s, "rows": rows}, indent=1
        ),
        encoding="utf-8",
    )
    if a.plot:
        plot(res, OUT / f"impedance_{tag}.png", ["C4", "G4-5", "C#5-6", "D5", "A6", "D7"])


if __name__ == "__main__":
    main()
