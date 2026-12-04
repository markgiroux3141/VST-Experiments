# ruff: noqa
# A scratch grid of the soft-lip study (docs/fable/TRUMPET_SOFT_LIP_FABLE.md, sections 3.2 and
# 4), kept as its record. Its early layouts are defined here; it plays them on lip_soft.GEO,
# whose slide was re-tuned afterwards (+9 c), so pitches read about 9 c above the write-up's.
"""Variants of lip_soft.DOOR: linear thresholds, a fine soft-edge sweep and a coarse breath sweep
(linear bore), one line per note."""

import sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from varimu.woodwind import lip_soft as ls
from varimu.woodwind.brass import hz

FINE = tuple(round(0.8 + 0.05 * k, 2) for k in range(15))  # 0.8 .. 1.5
COARSE = (1.2, 1.5, 2.0, 2.5, 3.2)


def job(args):
    kw, m, ry = args
    lip = replace(ls.DOOR, **kw)
    return (
        m,
        ls.swell(lip, m, ry, FINE, hold_s=0.6, ramp_s=0.15),
        ls.swell(lip, m, ry, COARSE, hold_s=0.6, ramp_s=0.2),
    )


def code(r):
    if not r["speaks"]:
        return "  . "
    if abs(r["cents"]) > 100:
        return " hop"
    if r["alt_db"] > 0.3:
        return "  2 "
    if r["cyc_sd_db"] > 0.25:
        return "  ~ "
    return "  ok" if r["closed"] > 0.002 else "  op"


if __name__ == "__main__":
    kw = eval("dict(" + sys.argv[1] + ")")
    notes = [int(a) for a in sys.argv[2].split(",")]
    ry = float(sys.argv[3]) if len(sys.argv) > 3 else 1.1
    lip = replace(ls.DOOR, **kw)
    print(
        "K:",
        " ".join(
            f"{m}:{ls.threshold(lip, ry * hz(m), ls.impedance(m), hz(m))[0] / hz(m):.1f}"
            for m in notes
        ),
    )
    with ProcessPoolExecutor(6) as ex:
        res = list(ex.map(job, [(kw, m, ry) for m in notes], chunksize=1))
    print("fine", FINE, "| coarse", COARSE, ": cents, dB, closed %")
    for m, fine, coarse in res:
        c = " ".join(
            f"{r['cents']:+.0f}/{r['rad_db']:.0f}/{100 * r['closed']:.0f}" if r["speaks"] else "."
            for r in coarse
        )
        print(f"{m}: " + "".join(code(r) for r in fine) + " | " + c)
