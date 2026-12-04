# ruff: noqa: E501  (the provenance sidecars' text)
"""A played oboe reed's motion and the pressure under it, digitized (docs/OBOE_DEPTH_PLAN.md, "The
reed physics, step 3"): the first measurements of the reed *in play* the model can be held to.

    uv run --with pymupdf --with pillow python scripts/digitize_double_reed_motion.py [--show]
        -> data/datasheets/almeida_2002_fig10.csv, vergez_2003_fig12.csv (+ provenance sidecars)

Sources (PDFs in the untracked cache/woodwind/sources/oboe/, fetched by the user 2026-12-04):

- Almeida, Vergez, Causse & Rodet, "Physical study of double-reed instruments for application to
  sound-synthesis", ISMSA 2002, Mexico (HAL hal-01161426). Fig. 10: the slit's opening area (m^2)
  against time (s) of an oboe reed blown by an artificial mouth, filmed through a stroboscope and
  measured by image analysis, "unbitten" (free) and "bitten" (a clamping wire around a sponge in
  place of the lips). Vector paths: each vertex is one measured frame.
- Vergez, Almeida, Causse & Rodet, "Toward a simple physical model of double-reed musical
  instruments: influence of aero-dynamical losses in the embouchure ..." (the authors' preprint of
  Acta Acustica 89, 2003, 964-973). Fig. 12: "experimental results obtained with an oboe" (ref. [1],
  the ISMSA paper): the opening area / S0 and the pressure at the beginning of the bore, two
  periods, no time scale. Two raster images (3306 x 2570, 2511 x 891 px): the curve is read per
  pixel column (the blue line's centre), calibrated on the plot's own tick marks: the opening's
  ticks every 0.25 S0 from 0 at the frame's bottom (the closed stretch lies on it; the label "1"
  sits on the fourth tick), the pressure's every 1.78 "x 10^5 Pa" (the label as printed; read as a
  relative scale only: a played oboe's mouthpiece doesn't swing by hundreds of kPa).
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "cache/woodwind/sources/oboe"
ISMSA = SRC / "Physical Study of double reed instruments for application to sound-synthesis.pdf"
VERGEZ = SRC / "Toward_a_Simple_Physical_Model_of_Double-Reed_Musi.pdf"
OUT = ROOT / "data/datasheets"


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _spans(page):
    return [
        (s["text"].strip().replace("−", "-"), s["bbox"])
        for b in page.get_text("dict")["blocks"]
        for line in b.get("lines", [])
        for s in line["spans"]
    ]


def _fit(coords, values):
    a, b = np.polyfit(coords, values, 1)
    return a, b, float(np.max(np.abs(np.polyval([a, b], coords) - values)))


def fig10() -> dict:
    """Both traces of the ISMSA paper's Fig. 10 in SI units (and the calibrations' residuals)."""
    import pymupdf

    page = pymupdf.open(ISMSA)[5]
    spans = _spans(page)
    paths = {
        d["rect"].y0: d
        for d in page.get_drawings()
        if d.get("color") == (0.0, 0.0, 1.0) and d["rect"].x1 < 330 and 150 < d["rect"].y0 < 380
    }
    assert len(paths) == 2, len(paths)
    out = {}
    # (name, the plot's y span (pt), the x labels' row (pt), the y labels used)
    for (name, (y_lo, y_hi), x_row, y_vals), y0 in zip(
        (
            ("unbitten", (205, 270), 263.2, ("0", "1", "2", "3")),
            ("bitten", (285, 352), 346.1, ("0", "0.5", "1", "1.5", "2")),
        ),
        sorted(paths),
        strict=True,
    ):
        xs, xv, ys, yv = [], [], [], []
        for t, (x0, s0, x1, s1) in spans:
            cx, cy = (x0 + x1) / 2, (s0 + s1) / 2
            if abs(s0 - x_row) < 0.5 and t in "0123456" and len(t) == 1:
                xs.append(cx)
                xv.append(float(t) * 1e-3)
            elif 83.5 < x0 and x1 < 93 and y_lo < cy < y_hi and t in y_vals and (s1 - s0) < 9:
                ys.append(cy)
                yv.append(float(t) * 1e-6)
        ax, bx, rx = _fit(xs, xv)
        ay, by, ry = _fit(ys, yv)
        pts = []
        for item in paths[y0]["items"]:
            assert item[0] == "l"
            for pnt in item[1:]:
                pts.append((pnt.x, pnt.y))
        pts = np.array(pts)
        keep = np.r_[True, np.any(np.diff(pts, axis=0) != 0, axis=1)]  # drop repeated vertices
        pts = pts[keep]
        t = ax * pts[:, 0] + bx
        a = ay * pts[:, 1] + by
        out[name] = {
            "t_s": t, "area_m2": a,
            "calibration": {"x_ticks": len(xs), "x_resid_s": rx, "y_ticks": len(ys),
                            "y_resid_m2": ry},
        }  # fmt: skip
    return out


def _blue_centres(img: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Per pixel column, the centre row of the blue line (columns without blue: nan)."""
    r, g, b = (img[..., k].astype(int) for k in range(3))
    blue = (b > 150) & (r < 120) & (g < 120)
    rows = np.arange(img.shape[0])[:, None]
    n = blue.sum(axis=0)
    centre = np.where(n > 0, (blue * rows).sum(axis=0) / np.maximum(n, 1), np.nan)
    return np.arange(img.shape[1]), centre


def _ticks(img: np.ndarray) -> tuple[int, int, list[float]]:
    """The frame's left / bottom and the left axis's tick rows (dark pixels just inside the
    frame's left edge, the frame itself excluded)."""
    dark = img.sum(axis=2) < 200
    col = dark.sum(axis=0)
    left = int(np.argmax(col > 0.5 * img.shape[0]))
    rowsum = dark.sum(axis=1)
    bottom = int(np.max(np.flatnonzero(rowsum > 0.5 * img.shape[1])))
    top = int(np.min(np.flatnonzero(rowsum > 0.5 * img.shape[1])))
    band = dark[:, left + 8 : left + 25].any(axis=1)  # tick marks reach into the plot
    rows = np.flatnonzero(band)
    groups, cur = [], [rows[0]]
    for v in rows[1:]:
        if v - cur[-1] <= 2:
            cur.append(v)
        else:
            groups.append(cur)
            cur = [v]
    groups.append(cur)
    ticks = [float(np.mean(gr)) for gr in groups if top + 5 < np.mean(gr) < bottom - 5]
    return left, bottom, ticks


def fig12() -> dict:
    """Vergez et al.'s Fig. 12: the opening / S0 and the pressure (as labelled), against the
    image's x as a fraction of its plot width (two periods)."""
    import pymupdf

    doc = pymupdf.open(VERGEZ)
    out = {}
    for xref, name in ((252, "opening_over_s0"), (251, "pressure_as_labelled")):
        pix = pymupdf.Pixmap(doc, xref)
        img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
        img = img[..., :3]
        left, bottom, ticks = _ticks(img)
        x, c = _blue_centres(img)
        ok = ~np.isnan(c) & (x > left + 2)
        if name == "opening_over_s0":
            # ticks every 0.25 S0; the frame's bottom is 0 (the closed stretch lies on it)
            step = float(np.median(np.diff(ticks)))
            val = (bottom - c[ok]) / (4 * step)
            calib = {"tick_rows": ticks, "bottom_row": bottom, "px_per_s0": 4 * step,
                     "tick_spacing_sd_px": float(np.std(np.diff(ticks)))}  # fmt: skip
        else:
            # four labelled ticks, top to bottom: 1.78, 0, -1.78, -3.56
            assert len(ticks) == 4, ticks
            a, b, r = _fit(ticks, [1.78, 0.0, -1.78, -3.56])
            val = a * c[ok] + b
            calib = {"tick_rows": ticks, "resid": r}
        xf = (x[ok] - left) / (img.shape[1] - left)
        out[name] = {"x_frac": xf, "value": val, "calibration": calib,
                     "image_px": [pix.width, pix.height]}  # fmt: skip
    return out


def write(f10: dict, f12: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    lines = ["kind,t_s,area_m2"]
    for k, v in f10.items():
        lines += [f"{k},{t:.7e},{a:.5e}" for t, a in zip(v["t_s"], v["area_m2"], strict=True)]
    (OUT / "almeida_2002_fig10.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    lines = ["kind,x_frac,value"]
    for k, v in f12.items():
        step = max(1, len(v["x_frac"]) // 1200)  # ~600 points a period: past the line's own width
        lines += [
            f"{k},{x:.5f},{y:.5f}"
            for x, y in zip(v["x_frac"][::step], v["value"][::step], strict=True)
        ]
    (OUT / "vergez_2003_fig12.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    c10 = {k: v["calibration"] for k, v in f10.items()}
    (OUT / "almeida_2002_fig10.provenance.yaml").write_text(
        f"""device: "an oboe reed (cane) blown by an artificial mouth (a 90 deg tube with windows), the reed free
  ('unbitten') or clamped by a wire around a sponge in place of the lips ('bitten')"
curve: "Fig. 10: the slit's opening area (m^2) against time (s), image analysis of stroboscopic films"
document: "Physical study of double-reed instruments for application to sound-synthesis (International
  Symposium on Musical Acoustics, Mexico, Dec 2002; HAL hal-01161426)"
publisher: "Almeida, Vergez, Causse, Rodet (IRCAM / LMA Marseille)"
date: 2002
figure: "Fig. 10 (p. 5): top 'Unbitten reed', bottom 'Bitten reed'; also Fig. 11 (area = 5.18e-3 m x
  width - 6.25e-8 m^2 unbitten, 5.35e-3 x width - 1.04e-7 bitten; the slit's length 5.3-5.9 mm, gamma
  0.8-0.9) and Sec. V.D (the closed time 'usually does not vary with the period length')"
scan_source: "user-supplied PDF from HAL (cache/woodwind/sources/oboe/, sha256 {_sha(ISMSA)})"
digitized_with: "scripts/digitize_double_reed_motion.py (the PDF's vector paths, pymupdf)"
digitized_by: "Claude (Opus 5.5)"
digitized_on: 2026-12-04
axis_calibration: "tick-label centres, a straight-line fit per axis: {c10}"
estimated_error: "the vertices are the plotted samples (one per film frame, ~35 us apart); calibration
  residuals as above"
files: [almeida_2002_fig10.csv]
notes: "columns kind (unbitten / bitten), t_s, area_m2; one row per plotted vertex in time order. The note
  played is not stated; the periods read ~2.65 ms unbitten (~377 Hz), ~2.95 ms bitten (~340 Hz)."
""",
        encoding="utf-8",
    )
    c12 = {k: v["calibration"] for k, v in f12.items()}
    (OUT / "vergez_2003_fig12.provenance.yaml").write_text(
        f"""device: "an oboe blown by an artificial mouth (the ISMSA 2002 paper's set-up)"
curve: "Fig. 12: 'experimental results obtained with an oboe ([1])': the reed's opening area / S0 (S0 the
  area at rest) and the pressure at the beginning of the bore, two periods, no time scale"
document: "Toward a simple physical model of double-reed musical instruments: influence of aero-dynamical
  losses in the embouchure on the coupling between the reed and the bore of the resonator (authors'
  preprint of Acta Acustica united with Acustica 89, 2003, 964-973)"
publisher: "Vergez, Almeida, Causse, Rodet (LMA Marseille / IRCAM)"
date: 2003
figure: "Fig. 12 (preprint p. 13), two embedded raster images (xrefs 252: opening, 251: pressure)"
scan_source: "user-supplied PDF (cache/woodwind/sources/oboe/, sha256 {_sha(VERGEZ)})"
digitized_with: "scripts/digitize_double_reed_motion.py (the blue line's centre per pixel column)"
digitized_by: "Claude (Opus 5.5)"
digitized_on: 2026-12-04
axis_calibration: "the plots' own tick marks: {c12}"
estimated_error: "~1 px of a ~1500 px period / 1456 px per S0 for the opening and ~108 px per 1.78 units
  for the pressure; steep stretches read as the column's centre"
files: [vergez_2003_fig12.csv]
notes: "columns kind (opening_over_s0 / pressure_as_labelled), x_frac (x across the plot, 0-1: two
  periods), value. The pressure's label reads 'x 10^5 Pa', ticks +-1.78 / -3.56: implausible as Pa
  for a mouthpiece (a calibration printed in other units); use its shape and harmonics only. Which
  note and dynamic is not stated."
""",
        encoding="utf-8",
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--show", action="store_true", help="plot the digitized curves to the scratch")
    a = ap.parse_args()
    f10, f12 = fig10(), fig12()
    write(f10, f12)
    for k, v in f10.items():
        print(k, len(v["t_s"]), "points", v["calibration"])
    for k, v in f12.items():
        print(k, len(v["x_frac"]), "columns", v["calibration"])
    if a.show:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, axs = plt.subplots(2, 2, figsize=(12, 6))
        for ax, (k, v) in zip(axs[0], f10.items(), strict=True):
            ax.plot(v["t_s"] * 1e3, v["area_m2"] * 1e6, ".-", ms=2)
            ax.set(title=f"ISMSA Fig. 10 {k}", xlabel="ms", ylabel="mm^2")
        for ax, (k, v) in zip(axs[1], f12.items(), strict=True):
            ax.plot(v["x_frac"], v["value"], lw=0.8)
            ax.set(title=f"Vergez Fig. 12 {k}")
        fig.tight_layout()
        path = ROOT / "reports/woodwind/oboe_reed/digitized_reed_motion.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(path, dpi=110)
        print("wrote", path)
    sys.exit(0)


if __name__ == "__main__":
    main()
