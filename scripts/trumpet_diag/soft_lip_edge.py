# ruff: noqa
# A scratch grid of the soft-lip study (docs/fable/TRUMPET_SOFT_LIP_FABLE.md, sections 3.2 and
# 4), kept as its record. Its early layouts are defined here; it plays them on lip_soft.GEO,
# whose slide was re-tuned afterwards (+9 c), so pitches read about 9 c above the write-up's.
"""The soft edge: a fine stepped crescendo, alternate-cycle difference (period doubling) and
cycle spread per level. Linear bore."""

import sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from varimu.woodwind import lip_soft as ls
from varimu.woodwind import trumpet_lab as lab

DOOR = replace(
    lab.LIP,
    area_exp=2.0,
    smooth_m=2.9e-3,
    x_rest_m=0.0,
    lever=0.5,
    q=4.0,
    q_swing=1.7,
    contact_k=10.0,
    contact_q=1.0,
    swing_ratio=0.75 / 1.1,
    swing_open=0.8,
    h_offset_m=0.0,
)
OVERS = tuple(round(0.9 + 0.05 * k, 2) for k in range(17))  # 0.9 .. 1.7
VARIANTS = {
    "rx.75 k10q1": {},
    "rx.75 k3q.5": dict(contact_k=3.0, contact_q=0.5),
    "rx.75 k10q.5": dict(contact_k=10.0, contact_q=0.5),
    "rx.75 k30q1": dict(contact_k=30.0, contact_q=1.0),
    "rx.65 k10q1": dict(swing_ratio=0.65 / 1.1),
    "rx.75 lever0": dict(lever=0.0),
    "rx.75 H+.2": dict(h_offset_m=2e-4),
    "rx.75 H-.2": dict(h_offset_m=-2e-4),
    "rx.75 hs1.5": dict(smooth_m=1.5e-3),
    "rx.75 Qx2.4": dict(q_swing=2.4),
    "rx.75 Qx1.2": dict(q_swing=1.2),
    "rx.65 hs1.5": dict(swing_ratio=0.65 / 1.1, smooth_m=1.5e-3),
    "rx.75 hs2.0": dict(smooth_m=2.0e-3),
    "rx.75 hs1.5 k3": dict(smooth_m=1.5e-3, contact_k=3.0, contact_q=0.5),
}


def job(args):
    name, kw, m, ry, down = args
    overs = OVERS[::-1] if down else OVERS
    return name, m, ls.swell(replace(DOOR, **kw), m, ry, overs, hold_s=0.6, ramp_s=0.15)


if __name__ == "__main__":
    names = sys.argv[1].split(",") if len(sys.argv) > 1 and sys.argv[1] != "all" else list(VARIANTS)
    notes = [int(a) for a in sys.argv[2].split(",")]
    ry = float(sys.argv[3]) if len(sys.argv) > 3 else 1.1
    down = len(sys.argv) > 4 and sys.argv[4] == "down"
    jobs = [(k, VARIANTS[k], m, ry, down) for k in names for m in notes]
    with ProcessPoolExecutor(6) as ex:
        res = list(ex.map(job, jobs, chunksize=1))
    print("breath:", " ".join(f"{o:4.2f}" for o in (OVERS[::-1] if down else OVERS)))
    for name, m, rows in res:
        t = []
        for r in rows:
            if not r["speaks"]:
                t.append("  . ")
            elif abs(r["cents"]) > 100:
                t.append(" hop")
            elif r["alt_db"] > 0.3:
                t.append(f"2:{min(r['alt_db'], 9.9):3.1f}"[:4])
            elif r["cyc_sd_db"] > 0.25:
                t.append(f"~{r['cyc_sd_db']:3.1f}")
            else:
                t.append("  ok" if r["closed"] > 0.002 else "  op")
        print(f"{name:13s} {m}: " + " ".join(t))
