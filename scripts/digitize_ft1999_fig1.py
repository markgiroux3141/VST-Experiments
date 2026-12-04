"""Fletcher & Tarnopolsky 1999 (JASA 105, 874), Fig. 1 digitized: the equivalent SPL at 1 m
(dB(A)) against the blowing pressure for the professional player GC, concert F3, C4, F4, C5, F5,
C6 (the names are sounding pitch: their Fig. 4 plots GC's same notes at 175-1050 Hz), each
"played with increasing loudness from pianissimo up to the fortissimo limit".

The page is rendered at 400 dpi; each marker's position, read by eye from the render, is snapped
to the centroid of the dark pixels within 12 px (the marker's own outline and the line through
it, symmetric about the centre); the axes are calibrated on the printed grid (1 / 10 kPa and 60 /
120 dB(A), the gridlines' pixel rows and columns found on the render).

    uv run --no-project --with pymupdf --with numpy python scripts/digitize_ft1999_fig1.py

-> data/datasheets/fletcher_tarnopolsky_1999_fig1.csv (note, f_hz, p_pa, spl_dba)
"""

from __future__ import annotations

import csv
import math
from pathlib import Path

import numpy as np
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / "cache" / "woodwind" / "sources" / "trumpet" / "fletcher_tarnopolsky_1999.pdf"
OUT = ROOT / "data" / "datasheets" / "fletcher_tarnopolsky_1999_fig1.csv"
DPI = 400
CLIP = (0.07, 0.04, 0.50, 0.33)  # the figure's box on page 2, as fractions of the page

# (note, f_hz, [(x_px, y_px) of each marker, read on the render, left to right])
GUESS = [
    ("F3", 174.6, [(376, 860), (466, 596), (511, 551), (619, 461), (676, 447), (716, 432)]),
    (
        "C4",
        261.6,
        [(452, 697), (619, 459), (676, 413), (739, 370), (785, 326), (808, 307), (852, 297)],
    ),  # fmt: skip
    ("F4", 349.2, [(564, 580), (709, 535), (722, 357), (789, 310), (824, 283), (861, 267)]),
    (
        "C5",
        523.3,
        [(620, 594), (738, 402), (808, 328), (820, 253), (925, 208), (995, 193), (1070, 193)],
    ),  # fmt: skip
    (
        "F5",
        698.5,
        [(740, 488), (857, 283), (964, 236), (1044, 190), (1143, 163), (1192, 159), (1219, 143)],
    ),  # fmt: skip
    ("C6", 1046.5, [(858, 415), (1011, 237), (1042, 223), (1235, 147), (1281, 132)]),
]


def render() -> np.ndarray:
    doc = pymupdf.open(PDF)
    page = doc[1]
    r = page.rect
    clip = pymupdf.Rect(r.x0 + CLIP[0] * r.width, r.y0 + CLIP[1] * r.height,
                        r.x0 + CLIP[2] * r.width, r.y0 + CLIP[3] * r.height)  # fmt: skip
    pix = page.get_pixmap(clip=clip, dpi=DPI, colorspace=pymupdf.csGRAY)
    return np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width).astype(float)


def near(lines: list[int], px: int) -> float:
    got = min(lines, key=lambda c: abs(c - px))
    if abs(got - px) > 6:
        raise SystemExit(f"no gridline near {px} px: {lines}")
    return float(got)


def gridlines(img: np.ndarray, axis: int, lo: int, hi: int) -> list[int]:
    """Pixel rows (axis 1) or columns (axis 0) of long dark lines between lo and hi."""
    dark = img < 200
    frac = dark.mean(axis=axis)
    idx = [i for i in range(lo, hi) if frac[i] > 0.3]
    lines: list[list[int]] = []
    for i in idx:
        if lines and i - lines[-1][-1] <= 2:
            lines[-1].append(i)
        else:
            lines.append([i])
    return [int(round(np.mean(g))) for g in lines]


def snap(img: np.ndarray, x: int, y: int, r: int = 12) -> tuple[float, float]:
    w = 255.0 - img[y - r : y + r + 1, x - r : x + r + 1]
    yy, xx = np.mgrid[-r : r + 1, -r : r + 1]
    s = w.sum()
    return x + float((w * xx).sum() / s), y + float((w * yy).sum() / s)


def main() -> None:
    img = render()
    h, w = img.shape
    # the plot's frame: x = 1 kPa is its left edge, y = 60 dB(A) its bottom edge; the gridlines
    # at 10 kPa (a vertical line) and at 120 (the top edge)
    cols = gridlines(img[30:890], 0, 0, w)
    rows = gridlines(img[:, 230:1360], 1, 0, h)
    print("vertical lines (px):", cols)
    print("horizontal lines (px):", rows)
    # the frame's left edge (1 kPa) and the 10 kPa line; the frame's bottom (60) and top (120);
    # checked: 2 / 3 / 5 / 20 / 30 kPa and 70-110 dB(A) fall within 1-2 px of their lines
    x1, x10 = near(cols, 212), near(cols, 996)
    y60, y120 = near(rows, 902), near(rows, 16)
    print(f"calibration: 1 kPa x {x1}, 10 kPa x {x10}, 60 dB(A) y {y60}, 120 dB(A) y {y120}")
    out = []
    for note, f, pts in GUESS:
        for x, y in pts:
            sx, sy = snap(img, x, y)
            p_kpa = 10 ** ((sx - x1) / (x10 - x1))
            spl = 60.0 + 60.0 * (y60 - sy) / (y60 - y120)
            out.append((note, f, round(1e3 * p_kpa), round(spl, 1)))
            print(f"  {note}: ({x},{y}) -> ({sx:.1f},{sy:.1f}) = {p_kpa:.2f} kPa, {spl:.1f} dB(A)"
                  f"  (snap moved {math.hypot(sx - x, sy - y):.1f} px)")  # fmt: skip
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        wr = csv.writer(fh, lineterminator="\n")
        wr.writerow(["note", "f_hz", "p_pa", "spl_dba"])
        wr.writerows(out)
    print(f"-> {OUT}")


if __name__ == "__main__":
    main()
