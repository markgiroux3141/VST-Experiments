"""The cup a prescribed lip opening makes (lip_analysis.forced: harmonic balance, no lip
dynamics): clipped-cosine openings over peak, open share, area law and breath on one written
note (argument, default C4). docs/fable/TRUMPET_LIP_FABLE.md, "The inverse question".
Prints only."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from varimu.woodwind import lip_analysis as la
from varimu.woodwind import trumpet as tr
from varimu.woodwind import trumpet_lab as lab
from varimu.woodwind.brass import hz

np.set_printoptions(precision=1, suppress=True, linewidth=220)
horn, net = lab.net_for()
name = sys.argv[1] if len(sys.argv) > 1 else "C4"
m = lab.written(name)
f0 = hz(m)
valves, _ = tr.note(lab.GEO, m)
N = 512
fh = f0 * np.arange(1, 60)
zh, th = la.horn_response(horn, valves, fh, net)
BEN = {
    "C4": {
        "fff": [0, -1.5, -2, -4.5, -7, -8.5, -9, -11.5],
        "mp": [0, -1.5, -3, -6, -8.5, -13, -17.5, -23.5],
        "p": [0, -4.5, -11, -15.5, -17.5, -20],
    }
}
print(name, f0, "Benade:", BEN.get(name))
for pm in (3300.0, 6600.0):
    for peak in (0.5e-3, 1e-3, 2e-3):
        for share in (0.15, 0.25, 0.35, 0.5, 0.65, 0.8, 0.9, 1.0):
            h = la.clipped_cosine(N, peak, share)
            for law, area in (
                ("wh", 12e-3 * h),
                ("soft", 12e-3 * h * h / (h + 3e-4)),
                ("ell", 8e-3 * np.sqrt(np.clip(h / 1e-3, 0, None)) * h * 0.785),
            ):
                r = la.forced(zh, th, f0, area, pm)
                print(
                    f"pm {pm:6.0f} peak {peak * 1e3:.2f} open {share:.2f} {law:4s} ok {int(r.converged)} cup {r.db(r.cup_h)}  max/pm {r.cup_pa.max() / pm:5.2f} min/pm {r.cup_pa.min() / pm:6.2f} h1/pm {abs(r.cup_h[0]) / pm:.2f} SPL {r.rad_spl_db:5.1f} flow mean {r.flow_m3s.mean() * 1e3:.3f} l/s"
                )
