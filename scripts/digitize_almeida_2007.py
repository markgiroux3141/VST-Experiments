"""Almeida, Vergez & Causse 2007's measured double-reed characteristic from the PDF's vector paths
(docs/OBOE_DEPTH_PLAN.md, O1) -> data/datasheets/almeida_2007_fig13.csv (+ its provenance sidecar).

    uv run --with pymupdf python scripts/digitize_almeida_2007.py [--show] [--inspect]

The source is the arXiv preprint (physics/0607011v1; the JASA version, 121, 536-546, has the same
figures). Fig. 13 (preprint p. 8): a natural cane oboe reed (Glotin), moist air, no lips, the
volume flow q (l/s) against the pressure difference (Delta p)_r = p_m - p_r (kPa), measured (1137
blue markers, the run of their Fig. 8: pressure up past closure, held, then down) and the
elementary model fitted to each branch (red increasing: p_M 35 kPa, k_s 1.04e10; green decreasing:
p_M 27 kPa, k_s 8.86e9). Fig. 15 (p. 9): the same markers with the pressure-recovery model (C_P
0.8, S_c 4 mm^2, the same k_s and S0 per branch).

Each marker's centre is one measured point. The markers are drawn in the run's order (checked:
the drawing order's largest pressure splits it into a rising and a falling half; ``--inspect``
prints it), so the branch is the point's place before or after it. The model curves (each colour
several paths, sorted by pressure) are digitized too, as checks of our implementation of their
laws. Axis calibration: the tick labels' centres, a straight line through them.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / "cache/woodwind/sources/oboe/almeida_vergez_causse_2007_physics0607011.pdf"
OUT = ROOT / "data/datasheets"
PAGES = {"fig13": 7, "fig15": 8}  # 0-based
BLUE = (0.0, 0.0, 1.0)
RED = (1.0, 0.0, 0.0)
GREEN_G = 0.49804699420928955


def _spans(page):
    return [
        (s["text"], s["bbox"])
        for b in page.get_text("dict")["blocks"]
        for line in b.get("lines", [])
        for s in line["spans"]
    ]


def _axis(spans, values, box, horizontal):
    """value = a * coord + b from the tick labels inside ``box`` (x0, x1, y0, y1)."""
    pc, vals = [], []
    for text, (x0, y0, x1, y1) in spans:
        t = text.strip().replace("−", "-")
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if t in values and box[0] < cx < box[1] and box[2] < cy < box[3]:
            pc.append(cx if horizontal else cy)
            vals.append(float(t))
    a, b = np.polyfit(pc, vals, 1)
    resid = np.max(np.abs(np.polyval([a, b], pc) - vals)) if pc else np.nan
    return a, b, len(pc), float(resid)


def _line_points(drawing) -> np.ndarray:
    pts = []
    for it in drawing["items"]:
        if it[0] == "l":
            pts += [(it[1].x, it[1].y), (it[2].x, it[2].y)]
    return np.array(pts)


def read_figure(doc, key: str, inspect: bool = False) -> dict:
    page = doc[PAGES[key]]
    spans = _spans(page)
    dr = page.get_drawings()
    dots = [d for d in dr if len(d["items"]) == 4 and d.get("fill") == BLUE]
    centres = np.array([((d["rect"].x0 + d["rect"].x1) / 2, (d["rect"].y0 + d["rect"].y1) / 2)
                        for d in dots])  # fmt: skip
    # the plot frame: the axes box around the markers (a 'qu' path)
    cx0, cy0 = centres.mean(axis=0)
    frames = [d["rect"] for d in dr if d["items"] and d["items"][0][0] == "qu"
              and d["rect"].x0 < cx0 < d["rect"].x1 and d["rect"].y0 < cy0 < d["rect"].y1]  # fmt: skip
    fr = min(frames, key=lambda r: r.width * r.height)
    if inspect:
        print("frame", fr)
        for text, bb in spans:
            if fr.x0 - 30 < bb[0] < fr.x1 + 30 and fr.y0 - 20 < bb[1] < fr.y1 + 20:
                print(repr(text), [round(v, 1) for v in bb])
    # 0-50 only: the "-10" label's box is off-centre by ~1.9 pt (the minus glyph)
    xa = _axis(spans, [str(v) for v in range(0, 60, 10)],
               (fr.x0 - 10, fr.x1 + 10, fr.y1 + 2, fr.y1 + 12), True)  # fmt: skip
    ya = _axis(spans, ["0", "0.05", "0.1", "0.15", "0.2", "0.25", "0.3", "0.35"],
               (fr.x0 - 20, fr.x0, fr.y0 - 5, fr.y1 + 2), False)  # fmt: skip
    # the legend marker: the one dot outside the data's cloud (beside the "experimental" label)
    legend = [i for i, (cx, cy) in enumerate(centres)
              if any(t.strip() == "experimental" and abs(cy - (bb[1] + bb[3]) / 2) < 4
                     and bb[0] - 20 < cx < bb[0] for t, bb in spans)]  # fmt: skip
    keep = np.ones(len(centres), bool)
    keep[legend] = False
    c = centres[keep]
    dp = xa[0] * c[:, 0] + xa[1]
    q = ya[0] * c[:, 1] + ya[1]
    k_top = int(np.argmax(dp))
    branch = np.where(np.arange(len(dp)) <= k_top, "rising", "falling")
    curves = {}
    for name, col in (("increasing", RED), ("decreasing", (0.0, GREEN_G, 0.0))):
        paths = [d for d in dr if d.get("color") == col and len(d["items"]) > 50]
        pts = np.concatenate([_line_points(d) for d in paths])
        x = xa[0] * pts[:, 0] + xa[1]
        y = ya[0] * pts[:, 1] + ya[1]
        o = np.argsort(x)
        curves[name] = (x[o], y[o])
    if inspect:
        print(f"{key}: {len(dots)} markers, legend {legend}; axes x {xa}, y {ya}; top at {k_top}")
        step = max(1, len(dp) // 30)
        for i in range(0, len(dp), step):
            print(f"  {i:5d} {branch[i]:8s} dp {dp[i]:7.2f} kPa q {q[i]:.4f} l/s")
    return {"dp_kpa": dp, "q_l_s": q, "branch": branch, "axes": (xa, ya), "curves": curves,
            "legend": legend}  # fmt: skip


def main() -> None:
    import pymupdf

    ap = argparse.ArgumentParser()
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    doc = pymupdf.open(PDF)
    f13 = read_figure(doc, "fig13", args.inspect)
    f15 = read_figure(doc, "fig15", args.inspect)
    same = len(f13["dp_kpa"]) == len(f15["dp_kpa"]) and np.allclose(
        f13["dp_kpa"], f15["dp_kpa"], atol=0.3
    ) and np.allclose(f13["q_l_s"], f15["q_l_s"], atol=0.003)  # fmt: skip
    print(f"Fig. 13 and Fig. 15 markers the same: {same}")
    for k, f in (("13", f13), ("15", f15)):
        xa, ya = f["axes"]
        print(
            f"Fig. {k}: x {xa[2]} labels (worst {xa[3]:.3f} kPa), y {ya[2]} labels (worst {ya[3]:.4f} l/s)"
        )
    csv = OUT / "almeida_2007_fig13.csv"
    with csv.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("kind,branch,index,dp_pa,q_m3_s\n")
        for i, (dp, q, br) in enumerate(
            zip(f13["dp_kpa"], f13["q_l_s"], f13["branch"], strict=True)
        ):
            fh.write(f"measured,{br},{i},{dp * 1e3:.1f},{q * 1e-3:.6g}\n")
        for fig, f in (("fig13_elementary", f13), ("fig15_recovery", f15)):
            for name, (x, y) in f["curves"].items():
                # thinned to every 0.25 kPa (the median within +-0.125)
                grid = np.arange(np.ceil(x.min() * 4) / 4, x.max(), 0.25)
                for g in grid:
                    m = np.abs(x - g) <= 0.125
                    if m.any():
                        fh.write(
                            f"{fig},{name},,{g * 1e3:.1f},{float(np.median(y[m])) * 1e-3:.6g}\n"
                        )
    sha = hashlib.sha256(PDF.read_bytes()).hexdigest()
    (OUT / "almeida_2007.provenance.yaml").write_text(
        f"""device: "natural cane oboe reed (Glotin, ready to play), moist air, masses on the blades, no lips"
curve: "Fig. 13 (and Fig. 15): volume flow q against the pressure difference (Delta p)_r = p_m - p_r, measured; the fitted models"
document: "Quasi-static non-linear characteristics of double-reed instruments (J. Acoust. Soc. Am.
  121(1), 536-546, 2007; arXiv physics/0607011v1, the preprint read)"
publisher: "Almeida, Vergez, Causse (IRCAM / LMA Marseille)"
date: 2007
figure: "Fig. 13 (preprint p. 8): markers + elementary model per branch (red increasing p_M 35 kPa,
  k_s 1.04e10; green decreasing p_M 27 kPa, k_s 8.86e9); Fig. 15 (p. 9): the recovery model, C_P 0.8"
scan_source: "web: https://arxiv.org/pdf/physics/0607011 (local copy cache/woodwind/sources/oboe/, sha256 {sha})"
digitized_with: "scripts/digitize_almeida_2007.py (the PDF's vector paths, pymupdf)"
digitized_by: "Claude (Opus 5.5)"
digitized_on: 2026-12-03
axis_calibration: "tick-label centres, a straight-line fit per axis"
estimated_error: "each marker's centre: ~0.1 kPa, ~0.001 l/s (label centring); the markers are the data"
files: [almeida_2007_fig13.csv]
notes: "kind measured: one row per marker in drawing order (= the run's order: up to the largest
  pressure 'rising', after it 'falling'; the legend's marker dropped). kind fig13_elementary /
  fig15_recovery: the paper's fitted curves (branch increasing / decreasing), every 0.25 kPa.
  Columns: kind, branch, index, dp_pa, q_m3_s. Fig. 15's markers equal Fig. 13's (checked)."
""",
        encoding="utf-8",
    )
    print(f"wrote {csv} ({len(f13['dp_kpa'])} measured points)")
    if args.show:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots(figsize=(7, 4.5))
        for br, col in (("rising", "tab:blue"), ("falling", "tab:cyan")):
            m = f13["branch"] == br
            ax.plot(f13["dp_kpa"][m], f13["q_l_s"][m], ".", ms=2, color=col, label=f"measured {br}")
        for fig_key, f, sty in (("Fig. 13 elementary", f13, "-"), ("Fig. 15 recovery", f15, "--")):
            for name, (x, y) in f["curves"].items():
                ax.plot(x, y, sty, lw=1, label=f"{fig_key} {name}")
        ax.set(xlabel="(Delta p)_r, kPa", ylabel="q, l/s", title="Almeida et al. 2007, digitized")
        ax.legend(fontsize=7)
        ax.grid(alpha=0.3)
        out = ROOT / "reports/woodwind/oboe_depth/o1"
        out.mkdir(parents=True, exist_ok=True)
        fig.tight_layout()
        fig.savefig(out / "almeida_2007_digitized.png", dpi=100)
        print(f"plot: {out / 'almeida_2007_digitized.png'}")


if __name__ == "__main__":
    main()
