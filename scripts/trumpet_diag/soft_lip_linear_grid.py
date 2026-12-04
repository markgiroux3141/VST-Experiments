# ruff: noqa
# A scratch grid of the soft-lip study (docs/fable/TRUMPET_SOFT_LIP_FABLE.md, sections 3.2 and
# 4), kept as its record. Its early layouts are defined here; it plays them on lip_soft.GEO,
# whose slide was re-tuned afterwards (+9 c), so pitches read about 9 c above the write-up's.
import itertools
import sys
from pathlib import Path
from dataclasses import replace

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from varimu.woodwind import lip_soft as ls
from varimu.woodwind import trumpet_lab as lab
from varimu.woodwind.brass import hz

notes = [int(a) for a in sys.argv[1].split(",")] if len(sys.argv) > 1 else [67]
BASE = replace(lab.LIP, area_exp=2.0, smooth_m=4.9e-3, x_rest_m=0.0, lever=0.0, q=4.0, q_swing=1.7)
grid = itertools.product((0.55, 0.65), (1.2, 1.3), (0.5, 0.8, 1.2), (-3e-4, 0.0, 2e-4), (0.0, 1.0))
for rx, ry, g, hoff, sweep in grid:
    lip = replace(
        BASE, swing_ratio=rx / ry, swing_open=g, h_offset_m=hoff, swing_sweep_m=4e-3 * sweep
    )
    row = []
    for m in notes:
        z = ls.impedance(m)
        thr = ls.threshold(lip, ry * hz(m), z, hz(m))
        txt = f"K {thr[0] / hz(m):5.2f} {ls.cents(thr[1], m) if thr[1] == thr[1] else float('nan'):+5.0f}c oth {thr[2]:.2f}"
        for over in (1.2, 2.5):
            ms, s = ls.modes(lip, ry * hz(m), over * 7 * hz(m), z)
            top = " ".join(
                f"[{ls.cents(mm.f_hz, m):+.0f}c g{mm.gain:.1f} ld{mm.load:.1f} {mm.lip_deg:+.0f}d]"
                for mm in (ms or [])[:3]
                if mm.gain > 0.7
            )
            txt += f" | {over}x a{s.a_eq * 1e3:.2f} {top}"
        row.append(txt)
    print(f"rx {rx} ry {ry} g {g} H {hoff * 1e3:+.1f} sw {sweep:.0f}: " + " || ".join(row))
