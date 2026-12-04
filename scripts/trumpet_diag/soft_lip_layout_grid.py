# ruff: noqa
# A scratch grid of the soft-lip study (docs/fable/TRUMPET_SOFT_LIP_FABLE.md, sections 3.2 and
# 4), kept as its record. Its early layouts are defined here; it plays them on lip_soft.GEO,
# whose slide was re-tuned afterwards (+9 c), so pitches read about 9 c above the write-up's.
"""Time-domain grid on door layouts: a stepped crescendo per layout and note (linear bore)."""

import itertools
import json
import sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from varimu.woodwind import lip_soft as ls
from varimu.woodwind import trumpet_lab as lab

OVERS = (0.8, 1.0, 1.2, 1.5, 2.0, 2.5, 3.2)
NOTES = (60, 67, 72)
BASE = replace(lab.LIP, area_exp=2.0, smooth_m=4.9e-3, x_rest_m=0.0, lever=0.0, q=4.0, q_swing=1.7)


def job(args):
    name, lip, ry, m = args
    try:
        return name, m, ls.swell(lip, m, ry, OVERS, hold_s=0.5, ramp_s=0.25)
    except Exception as e:  # noqa: BLE001
        return name, m, repr(e)


def fmt(rows):
    if isinstance(rows, str):
        return rows
    out = []
    for r in rows:
        if not r["speaks"]:
            out.append("  .  ")
        else:
            flag = "~" if r["mod_db"] > 1.0 else " "
            out.append(f"{r['cents']:+4.0f}{flag}{'c' if r['closed'] > 0.005 else 'o'}")
    return " ".join(out)


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "grid1"
    lay = {}
    if which == "now":
        for r in (0.95, 1.0, 1.05, 1.0875):
            lay[f"now r{r}"] = (lab.LIP, r)
    elif which == "grid1":
        for rx, ry, g, hoff, sw in itertools.product(
            (0.55, 0.65, 0.75), (1.15, 1.2, 1.3), (0.5, 0.8, 1.2), (-3e-4, 0.0), (0.0, 1.0)
        ):
            lip = replace(
                BASE, swing_ratio=rx / ry, swing_open=g, h_offset_m=hoff, swing_sweep_m=4e-3 * sw
            )
            lay[f"rx{rx} ry{ry} g{g} H{hoff * 1e3:+.1f} sw{sw:.0f}"] = (lip, ry)
    jobs = [(k, lip, ry, m) for k, (lip, ry) in lay.items() for m in NOTES]
    with ProcessPoolExecutor(6) as ex:
        res = list(ex.map(job, jobs, chunksize=2))
    by = {}
    for name, m, rows in res:
        by.setdefault(name, {})[m] = rows
    print("overs:", OVERS, " (cents, ~ = modulated > 1 dB, c = lips close, o = open, . = silent)")
    for name, d in by.items():
        print(f"{name:34s} | " + " | ".join(fmt(d[m]) for m in NOTES))
    with open(sys.argv[2] if len(sys.argv) > 2 else "explore3.json", "w", encoding="utf-8") as f:
        json.dump(by, f)
