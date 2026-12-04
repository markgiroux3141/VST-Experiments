# ruff: noqa
# A scratch grid of the soft-lip study (docs/fable/TRUMPET_SOFT_LIP_FABLE.md, sections 3.2 and
# 4), kept as its record. Its early layouts are defined here; it plays them on lip_soft.GEO,
# whose slide was re-tuned afterwards (+9 c), so pitches read about 9 c above the write-up's.
"""Variants around a door layout: held notes with the steepening, one line per cell."""

import json
import sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from varimu.woodwind import lip_soft as ls
from varimu.woodwind import trumpet_lab as lab

BASE = replace(lab.LIP, area_exp=2.0, smooth_m=2.9e-3, x_rest_m=0.0, lever=0.0, q=4.0, q_swing=1.7)


def door(rx=0.65, ry=1.15, g=0.8, hoff=0.0, sw=1.0, **kw):
    lip = replace(
        BASE, swing_ratio=rx / ry, swing_open=g, h_offset_m=hoff, swing_sweep_m=4e-3 * sw, **kw
    )
    return lip, ry


SETS = {
    "contact": {
        "B hs2.9": door(),
        "k30 q3": door(contact_k=30.0),
        "k10 q1": door(contact_k=10.0, contact_q=1.0),
        "k3 q1": door(contact_k=3.0, contact_q=1.0),
        "k10 q0.5": door(contact_k=10.0, contact_q=0.5),
        "k1 q0.5": door(contact_k=1.0, contact_q=0.5),
        "sw0": door(sw=0.0),
        "sw0 k10 q1": door(sw=0.0, contact_k=10.0, contact_q=1.0),
    },
}


def job(args):
    name, lip, ry, m, o, nl = args
    return name, m, o, ls.held(lip, m, ry, o, seconds=1.5, nl=nl)


if __name__ == "__main__":
    which = sys.argv[1]
    notes = [int(a) for a in sys.argv[2].split(",")]
    overs = [float(a) for a in sys.argv[3].split(",")]
    nl = float(sys.argv[4]) if len(sys.argv) > 4 else 1.0
    lay = SETS[which]
    jobs = [(k, *lay[k], m, o, nl) for k in lay for m in notes for o in overs]
    with ProcessPoolExecutor(6) as ex:
        res = list(ex.map(job, jobs, chunksize=1))
    for name, m, o, r in res:
        if not r["speaks"]:
            print(f"{name:14s} {m} {o}x silent")
            continue
        print(
            f"{name:14s} {m} {o}x {r['rad_db']:5.1f} dB {r['cents']:+5.0f}c cl {r['closed'] * 100:4.1f}% "
            f"a {r['a_mean_mm']:.2f}/{r['a_max_mm']:.2f} sw {r['swing_mm']:.1f} mod {r['mod_db']:.2f} | {r['bands_db']} | {r['rad_h_db'][:7]}"
        )
