"""The horn's peaks, its impedance and cup -> 1 m transfer at each note's harmonics, and the
cup and flow the Iowa recordings would imply through them (docs/fable/TRUMPET_LIP_FABLE.md,
"What the horn allows"). Prints only."""

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from varimu.woodwind import impedance
from varimu.woodwind import lip_analysis as la
from varimu.woodwind import trumpet as tr
from varimu.woodwind import trumpet_lab as lab
from varimu.woodwind.brass import hz

np.set_printoptions(precision=1, suppress=True, linewidth=220)
horn, net = lab.net_for()
f = np.arange(60.0, 1700.0, 1.0)
z, t = la.horn_response(horn, np.zeros(3), f, net)
pk = impedance.resonances_hz(f, z)
print("open horn peaks Hz:", pk.round(1))
print("  ratio to 116.54 :", (pk / 116.54).round(3))
print("  |Z| MOhm at peaks:", (np.abs(np.interp(pk, f, np.abs(z))) / 1e6).round(1))
real = {d: lab.iowa(d) for d in ("pp", "mf", "ff")}
for name in ("C4", "G4", "C5", "G5"):
    m = lab.written(name)
    f0 = hz(m)
    valves, _ = tr.note(lab.GEO, m)
    fh = f0 * np.arange(1, 13)
    zh, th = la.horn_response(horn, valves, fh, net)
    zf, _ = la.horn_response(horn, valves, np.arange(f0 * 0.8, f0 * 1.25, 0.5), net)
    fpk = np.arange(f0 * 0.8, f0 * 1.25, 0.5)[np.argmax(np.abs(zf))]
    print(
        f"== {name} f0 {f0:.1f} valves {valves} nearest peak {fpk:.1f} ({1200 * math.log2(fpk / f0):+.0f} c)"
    )
    print("  |Z(n f0)| MOhm:", (np.abs(zh) / 1e6))
    print(
        "  transfer dB re h1:",
        20 * np.log10(np.abs(th) / abs(th[0])),
        " abs h1 dB:",
        round(20 * math.log10(abs(th[0])), 1),
    )
    for d in ("pp", "mf", "ff"):
        if m in real[d]:
            r = real[d][m].harmonics_db[:12]
            cup = r - 20 * np.log10(np.abs(th) / abs(th[0]))
            print(
                f"  iowa {d} rad:",
                r,
                "\n     implied cup:",
                cup - cup[0],
                " implied flow:",
                (cup - cup[0]) - 20 * np.log10(np.abs(zh) / abs(zh[0])),
            )
