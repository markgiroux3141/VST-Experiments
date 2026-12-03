"""Dalmont, Gilbert & Ollivier 2003's Fig. 8 from the PDF's vector paths
(docs/CLARINET_DEPTH_PLAN.md, the order's step 3) -> data/datasheets/dalmont_2003_fig8.csv (+ its
provenance sidecar), and the fit of the reed rolling onto the lay to its opening curve.

    uv run --with pymupdf python scripts/digitize_dalmont_2003.py [--show]

Fig. 8 (a Vandoren B40 mouthpiece, a Plasticover No. 3 reed, H0 = 0.6 mm; their Sec. 4.3): (a)
the volume flow U and (b) the reed's opening H against the pressure difference dP, measured (two
solid curves each, unlabelled: the hysteresis of their Sec. 4.2 between rising and falling
pressure) and the elementary model (dashed, P_M 73 mbar). Branch "a" is the curve the dashed
model follows to ~40 mbar (the higher flow, the larger H at rest), "b" the other. Read at every 1
mbar, the median of each path's points within +-0.5 mbar (on the path's line where one segment
spans more). Axis calibration: the tick labels' centres, a straight line through them.

The fit (branch a's H over 0-80 mbar): a linear spring dP = k (H0 - H) plus, below a contact
height h_c, a pressure C (h_c - H)^2, the reed meeting the lay (Dalmont et al.: the stiffness
grows above ~40 mbar, "a reduction of the free reed length due to contact with the lay", only
past P_M / 3). Least squares on dP(H); reported dimensionless as air.py's switch takes it: h_c /
H0 and C H0^2 / (k H0).
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PDF = (
    ROOT
    / "cache/woodwind/sources/clarinet"
    / "2003_Dalmont_al_Jasa_NonlinearCharacteristicsOfSingleReedInstruments.pdf"
)
OUT = ROOT / "data/datasheets"
PAGE = 39  # 0-based: the page printed "39", Figure 8
# path indices on that page (pymupdf get_drawings), checked by their extents
U_A, U_B, H_A, H_B = ((79, 80), (81,), (164,), (165,))


def _points(drawing) -> np.ndarray:
    pts = []
    for it in drawing["items"]:
        if it[0] == "l":
            pts += [(it[1].x, it[1].y), (it[2].x, it[2].y)]
        elif it[0] == "c":
            pts += [(it[1].x, it[1].y), (it[4].x, it[4].y)]
    return np.array(pts)


def _axis(spans, values: list[str], box: tuple[float, float, float, float], horizontal: bool):
    """A linear map page coordinate -> value from the tick labels whose centres lie in ``box``
    (x0, x1, y0, y1): their centre's x for a horizontal axis, y for a vertical one."""
    pc, vals = [], []
    for text, (x0, y0, x1, y1) in spans:
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if text.strip() in values and box[0] < cx < box[1] and box[2] < cy < box[3]:
            pc.append(cx if horizontal else cy)
            vals.append(float(text))
    a, b = np.polyfit(pc, vals, 1)
    return a, b, len(pc)


def main() -> None:
    import pymupdf

    ap = argparse.ArgumentParser()
    ap.add_argument("--show", action="store_true")
    args = ap.parse_args()
    doc = pymupdf.open(PDF)
    page = doc[PAGE]
    spans = [
        (s["text"], s["bbox"])
        for b in page.get_text("dict")["blocks"]
        for line in b.get("lines", [])
        for s in line["spans"]
    ]
    dr = page.get_drawings()
    # x axes: the labels under each plot; y axes: the labels left of them
    xa_u = _axis(spans, [str(v) for v in range(0, 90, 10)], (140, 480, 250, 263), True)
    xa_h = _axis(spans, [str(v) for v in range(0, 90, 10)], (140, 480, 398, 412), True)
    ya_u = _axis(spans, ["0", "100", "200", "300", "400"], (115, 140, 130, 255), False)
    ya_h = _axis(spans, ["0", "0.2", "0.4", "0.6"], (115, 140, 290, 403), False)
    for name, ax in (("x U", xa_u), ("x H", xa_h), ("y U", ya_u), ("y H", ya_h)):
        print(f"axis {name}: value = {ax[0]:.5f} * coord + {ax[1]:.3f} ({ax[2]} labels)")

    def curve(ids, xa, ya):
        pts = np.concatenate([_points(dr[k]) for k in ids])
        x = xa[0] * pts[:, 0] + xa[1]
        y = ya[0] * pts[:, 1] + ya[1]
        grid = np.arange(0.0, 80.01, 1.0)
        order = np.argsort(x)
        xs, ys = x[order], y[order]
        out = []
        for g in grid:
            m = np.abs(x - g) <= 0.5
            if m.any():
                out.append(float(np.median(y[m])))
            elif xs[0] <= g <= xs[-1]:  # a long segment spans the step: on its line
                out.append(float(np.interp(g, xs, ys)))
            else:
                out.append(np.nan)
        return grid, np.array(out)

    rows = []
    res = {}
    for key, ids, xa, ya in (
        ("U_a", U_A, xa_u, ya_u),
        ("U_b", U_B, xa_u, ya_u),
        ("H_a", H_A, xa_h, ya_h),
        ("H_b", H_B, xa_h, ya_h),
    ):
        g, v = curve(ids, xa, ya)
        res[key] = (g, v)
        unit = 1e-6 if key[0] == "U" else 1e-3  # cm^3/s -> m^3/s, mm -> m
        for gg, vv in zip(g, v, strict=True):
            if np.isfinite(vv):
                rows.append((key[2], key[0], gg * 100.0, vv * unit))
    csv = OUT / "dalmont_2003_fig8.csv"
    with csv.open("w", encoding="utf-8", newline="\n") as f:
        f.write("branch,quantity,dp_pa,value_si\n")
        for br, q, dp, val in rows:
            f.write(f"{br},{q},{dp:.1f},{val:.6g}\n")
    sha = hashlib.sha256(PDF.read_bytes()).hexdigest()
    (OUT / "dalmont_2003.provenance.yaml").write_text(
        f"""device: "clarinet reed on a Vandoren B40 mouthpiece (Plasticover No. 3, H0 0.6 mm)"
curve: "Fig. 8: (a) volume flow U, (b) reed opening H, against the pressure difference dP"
document: "Nonlinear characteristics of single-reed instruments: quasistatic volume flow and reed
  opening measurements (J. Acoust. Soc. Am. 114(4), 2253-2262, 2003; HAL hal-00474990,
  author version)"
publisher: "Dalmont, Gilbert, Ollivier (Laboratoire d'Acoustique de l'Universite du Maine)"
date: 2003
figure: "Fig. 8 (author version p. 39)"
scan_source: "web: https://hal.science/hal-00474990 (fetched by the user; local copy
  cache/woodwind/sources/clarinet/, sha256 {sha})"
digitized_with: "scripts/digitize_dalmont_2003.py (the PDF's vector paths, pymupdf)"
digitized_by: "Claude (Opus 5.5)"
digitized_on: 2026-12-03
axis_calibration: "tick-label centres, a straight-line fit per axis"
estimated_error: "the paths are the plotted data: ~0.1 mbar, ~1 cm^3/s, ~0.003 mm (label centring)"
files: [dalmont_2003_fig8.csv]
notes: "branch a: the curve the paper's dashed elementary model (P_M 73 mbar) follows to ~40 mbar;
  b: the other (rising / falling pressure, unlabelled). Columns: branch, quantity (U m^3/s, H m),
  dp_pa, value_si; 1 mbar steps, the median of each path's points within +-0.5 mbar."
""",
        encoding="utf-8",
    )
    # the fit: dP = k (H0 - H) + C (h_c - H)^2 for H < h_c, on branch a
    from scipy.optimize import least_squares

    g, h = res["H_a"]
    ok = np.isfinite(h)
    dp, hh = g[ok], h[ok]  # mbar, mm

    def model(p, hv):
        k, h0, hc, c = p
        return k * (h0 - hv) + c * np.clip(hc - hv, 0, None) ** 2

    fit = least_squares(lambda p: model(p, hh) - dp, x0=[110.0, 0.65, 0.22, 1500.0])
    k, h0, hc, c = fit.x
    rms = float(np.sqrt(np.mean(fit.fun**2)))
    lin = least_squares(lambda p: p[0] * (p[1] - hh[dp <= 39]) - dp[dp <= 39], x0=[110.0, 0.65])
    print(
        f"fit on H_a, 0-80 mbar: k {k:.1f} mbar/mm, H0 {h0:.3f} mm, h_c {hc:.3f} mm,"
        f" C {c:.0f} mbar/mm^2,"
        f" rms {rms:.2f} mbar"
    )
    print(f"  linear only, 0-39 mbar: k {lin.x[0]:.1f} mbar/mm, H0 {lin.x[1]:.3f} mm")
    print(
        f"  dimensionless: h_c / H0 = {hc / h0:.3f}, C H0^2 / (k H0) = {c * h0 / k:.2f};"
        f" P_M = k H0 = {k * h0:.1f} mbar"
    )
    for key in ("U_a", "U_b", "H_a", "H_b"):
        gg, v = res[key]
        print(key, " ".join(f"{int(x)}:{y:.3g}" for x, y in zip(gg[::10], v[::10], strict=True)))
    if args.show:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots(1, 2, figsize=(10, 3.6))
        for key in ("U_a", "U_b"):
            ax[0].plot(*res[key], label=key)
        for key in ("H_a", "H_b"):
            ax[1].plot(*res[key], label=key)
        hv = np.linspace(0.05, h0, 200)
        ax[1].plot(model(fit.x, hv), hv, "k:", label="fit")
        for a in ax:
            a.legend()
            a.grid(alpha=0.3)
        fig.savefig(ROOT / "reports/woodwind/depth/dalmont_fig8_digitized.png", dpi=90)
    sys.stdout.flush()


if __name__ == "__main__":
    main()
