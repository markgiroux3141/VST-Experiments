# ruff: noqa
# A scratch grid of the soft-lip study (docs/fable/TRUMPET_SOFT_LIP_FABLE.md, sections 3.2 and
# 4), kept as its record. Its early layouts are defined here; it plays them on lip_soft.GEO,
# whose slide was re-tuned afterwards (+9 c), so pitches read about 9 c above the write-up's.
"""Selection: held notes with the steepening, compact rows per variant and note."""

import json
import sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from varimu.woodwind import lip_soft as ls
from varimu.woodwind import trumpet_lab as lab

BASE = replace(
    lab.LIP,
    area_exp=2.0,
    smooth_m=2.9e-3,
    x_rest_m=0.0,
    lever=0.0,
    q=4.0,
    q_swing=1.7,
    contact_k=3.0,
    contact_q=0.5,
)


def door(rx=0.65, ry=1.15, g=0.8, hoff=0.0, sw=1.0, **kw):
    lip = replace(
        BASE, swing_ratio=rx / ry, swing_open=g, h_offset_m=hoff, swing_sweep_m=4e-3 * sw, **kw
    )
    return lip, ry


SETS = {
    "sel1": {
        "k3 q0.5": door(),
        "k10 q1": door(contact_k=10.0, contact_q=1.0),
        "k30 q1": door(contact_k=30.0, contact_q=1.0),
        "k30 q3": door(contact_k=30.0, contact_q=3.0),
        "k3 q0.5 lever1": door(lever=1.0),
        "k10 q1 lever0.5": door(contact_k=10.0, contact_q=1.0, lever=0.5),
    },
    "sel2": {
        "k10 q1 ry1.2": door(ry=1.2, rx=0.68, contact_k=10.0, contact_q=1.0),
        "k10 q1 Qy3": door(contact_k=10.0, contact_q=1.0, q=3.0),
        "k10 q1 g1.0": door(contact_k=10.0, contact_q=1.0, g=1.0),
        "k10 q1 H+0.2": door(contact_k=10.0, contact_q=1.0, hoff=2e-4),
        "k10 q1 H-0.2": door(contact_k=10.0, contact_q=1.0, hoff=-2e-4),
        "k10 q1 sw0.5": door(contact_k=10.0, contact_q=1.0, sw=0.5),
    },
}
SETS["sel3"] = {
    "rx.65 ry1.1": door(ry=1.1, rx=0.65, contact_k=10.0, contact_q=1.0, lever=0.5),
    "rx.75 ry1.1": door(ry=1.1, rx=0.75, contact_k=10.0, contact_q=1.0, lever=0.5),
    "rx.75 ry1.1 Qy3": door(ry=1.1, rx=0.75, contact_k=10.0, contact_q=1.0, lever=0.5, q=3.0),
}
OVERS = (1.2, 1.5, 2.0, 2.5, 3.2)


def job(args):
    name, lip, ry, m, o = args
    return name, m, o, ls.held(lip, m, ry, o, seconds=2.0, nl=1.0)


if __name__ == "__main__":
    lay = SETS[sys.argv[1]]
    notes = [int(a) for a in sys.argv[2].split(",")]
    jobs = [(k, *lay[k], m, o) for k in lay for m in notes for o in OVERS]
    with ProcessPoolExecutor(6) as ex:
        res = list(ex.map(job, jobs, chunksize=1))
    print("breaths", OVERS)
    for k in lay:
        for m in notes:
            rows = [r for name, mm, o, r in res if name == k and mm == m]

            def col(key, fmt, idx=None):
                out = []
                for r in rows:
                    if not r["speaks"]:
                        out.append("  . ")
                    else:
                        v = r[key] if idx is None else r[key][idx]
                        out.append(fmt.format(v))
                return " ".join(out)

            closed = " ".join(f"{100 * r.get('closed', 0):3.0f}" for r in rows)
            print(
                f"{k:16s} {m}: c[{col('cents', '{:+4.0f}')}] dB[{col('rad_db', '{:4.0f}')}] 4-8k[{col('bands_db', '{:4.0f}', 2)}] "
                f"8-16k[{col('bands_db', '{:4.0f}', 3)}] cl%[{closed}] "
                f"cyc[{col('cyc_sd_db', '{:.2f}')}] a[{col('a_max_mm', '{:.1f}')}]"
            )
    json.dump(res, open(sys.argv[3], "w"))
