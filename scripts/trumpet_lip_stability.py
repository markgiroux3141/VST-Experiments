"""Linear stability of the lips on the trumpet's horn (docs/fable/TRUMPET_LIP_FABLE.md).

Per written note (C4 / G4 / C5 / G5) and lip (the one-mode lip, the two-dimensional ones): the
threshold mouth pressure and the frequency of the oscillation born there, against the lips'
resonance (a ratio of the note), from the loop gain around the open equilibrium on the horn's
input impedance (``varimu/woodwind/lip_analysis.py``); and, with --time, the time-domain
threshold (``trumpet_lab.threshold_pa``) at a few ratios as the check. Fletcher & Tarnopolsky's
measured thresholds are K f, K = 4-8 Pa/Hz (7 for the professional).

    uv run --extra fast --extra listen python scripts/trumpet_lip_stability.py [--time]

-> reports/woodwind/trumpet/fable/stability.json and a table on stdout.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from trumpet_lip2d_study import OPTIONS  # noqa: E402

from varimu.woodwind import lip_analysis as la  # noqa: E402
from varimu.woodwind import trumpet as tr  # noqa: E402
from varimu.woodwind import trumpet_lab as lab  # noqa: E402
from varimu.woodwind.brass import hz  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "reports" / "woodwind" / "trumpet" / "fable"
NOTES = ("C4", "G4", "C5", "G5")
RATIOS = tuple(round(0.6 + 0.05 * k, 2) for k in range(15))  # 0.60 .. 1.30
TIME_RATIOS = (0.8, 0.9, 1.0, 1.1)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lips", nargs="*", default=["one_mode", "adachi", "fable"])
    ap.add_argument("--time", action="store_true")
    args = ap.parse_args()
    horn, net = lab.net_for()
    out = {}
    for nt in NOTES:
        m = lab.written(nt)
        f0 = hz(m)
        valves, _ = tr.note(lab.GEO, m)
        freqs = np.arange(0.6 * f0, 1.5 * f0, 0.25)
        z, _ = la.horn_response(horn, valves, freqs, net)
        near = (freqs > 0.9 * f0) & (freqs < 1.1 * f0)
        f_peak = float(freqs[near][np.argmax(np.abs(z[near]))])
        cents = 1200 * math.log2(f_peak / f0)
        print(f"== {nt} ({f0:.1f} Hz; the horn's peak {f_peak:.1f} Hz, {cents:+.0f} c)")
        out[nt] = {"f0": f0, "f_peak": f_peak}
        for name in args.lips:
            lip = OPTIONS[name]
            rows = []
            cells = []
            for r in RATIOS:
                pth, f = la.threshold(lip, r * f0, z, freqs)
                ok = not math.isnan(f)
                row = {
                    "ratio": r,
                    "threshold_pa": pth if ok else None,
                    "k_pa_hz": pth / f0 if ok else None,
                    "f_hz": f if ok else None,
                    "cents_re_peak": 1200 * math.log2(f / f_peak) if ok else None,
                }
                txt = (
                    f"{r:.2f}:{pth / f0:4.1f}/{row['cents_re_peak']:+4.0f}c"
                    if ok
                    else f"{r:.2f}:--"
                )
                if args.time and r in TIME_RATIOS:
                    row["time_threshold_pa"] = lab.threshold_pa(lip, m, r)
                    txt += f"[t {row['time_threshold_pa'] / f0:.1f}]"
                rows.append(row)
                cells.append(txt)
            out[nt][name] = rows
            print(f"  {name:9s} ratio: K Pa/Hz / cents re the peak   " + "  ".join(cells))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "stability.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
