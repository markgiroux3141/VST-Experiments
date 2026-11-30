"""Figure 3a of Mattéoli, Gilbert, Maugeais, Vergez, Terrien & Ablitzer, "Diversity of ghost
notes in tubas, euphoniums and saxhorns" (arXiv:2207.05395v3, 2022; Acta Acustica 6, 32): the
measured input impedance (modulus, the blue curve) of a Besson BE994 Bb contrabass tuba with a
Perantucci PT-50 mouthpiece, valves up, from the figure's vector path. For the tuba's bore
(varimu/woodwind/tuba.py; data/datasheets/matteoli_2022_be994.provenance.yaml).

    uv run --no-project --with pymupdf --with numpy python scripts/digitize_be994_impedance.py \
        cache/woodwind/sources/matteoli_2022_ghost_notes_arxiv_2207.05395v3.pdf \
        data/datasheets/matteoli_2022_be994_impedance.csv

Prints the grid lines found (the calibration) and the curve's resonance peaks.
"""

import sys

import numpy as np
import pymupdf

sys.stdout.reconfigure(encoding="utf-8")
BLUE = (0.12156862765550613, 0.46666666865348816, 0.7058823704719543)  # matplotlib C0
# The modulus panel's frame on page 5 (pt): x 86.6-190.8, y 62.6-123.4.
FRAME = (86.0, 62.0, 191.5, 124.0)


def main() -> None:
    pdf, out = sys.argv[1], sys.argv[2]
    page = pymupdf.open(pdf)[4]
    curve, vs, hs = None, set(), set()
    for dr in page.get_drawings():
        r = dr["rect"]
        if not (FRAME[0] <= r.x0 and r.x1 <= FRAME[2] and FRAME[1] <= r.y0 and r.y1 <= FRAME[3]):
            continue
        items = dr["items"]
        if len(items) == 1 and items[0][0] == "l":
            a, b = items[0][1], items[0][2]
            if abs(a.x - b.x) < 0.01 and abs(a.y - b.y) > 50:
                vs.add(round(a.x, 2))
            elif abs(a.y - b.y) < 0.01 and abs(a.x - b.x) > 50:
                hs.add(round(a.y, 2))
        elif dr.get("color") == BLUE and len(items) > 100:
            curve = []
            for it in items:
                if it[0] == "l":
                    curve += [(it[1].x, it[1].y), (it[2].x, it[2].y)]
                elif it[0] == "c":  # end points only: control points lie off the curve
                    curve += [(it[1].x, it[1].y), (it[4].x, it[4].y)]
    print("vertical grid (100..500 Hz):", sorted(vs))
    print("horizontal grid:", sorted(hs))
    # 100 Hz and 500 Hz grid lines; the decades 1e5 / 1e6 / 1e7 are the heavier minor-less
    # lines at y 123.4 / 101.8 / 80.2 (the panel's tick labels 10^5, 10^6, 10^7).
    x100, x500 = 103.94, 190.8
    y5, y7 = 123.43, 80.17
    for x in (x100, x500):
        assert min(abs(v - x) for v in vs) < 0.05, x
    for y in (y5, 101.8, y7):
        assert min(abs(v - y) for v in hs) < 0.05, y
    pts = np.array(curve)
    f = 100 + (pts[:, 0] - x100) * 400 / (x500 - x100)
    z = 10 ** (5 + (y5 - pts[:, 1]) * 2 / (y5 - y7))
    o = np.argsort(f, kind="stable")
    f, z = f[o], z[o]
    keep = np.r_[True, np.diff(f) > 1e-6]  # each segment's end repeats the next one's start
    f, z = f[keep], z[keep]
    np.savetxt(out, np.c_[f, z], fmt=("%.3f", "%.5e"), delimiter=",",
               header="f_hz,z_pa_s_per_m3", comments="")  # fmt: skip
    print(f"{f.size} points, {f.min():.1f}-{f.max():.1f} Hz -> {out}")
    lz = np.log(z)
    smooth = np.convolve(lz, np.ones(9) / 9, "same")  # the noisy floor below 50 Hz
    for k in range(5, f.size - 5):
        if smooth[k] == smooth[k - 5 : k + 6].max() and z[k] > 4e6:
            print(f"  peak {f[k]:7.2f} Hz  |Z| {z[k]:.3e}")


if __name__ == "__main__":
    main()
