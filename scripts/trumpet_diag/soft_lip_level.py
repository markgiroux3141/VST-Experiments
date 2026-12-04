# ruff: noqa
# A scratch grid of the soft-lip study (docs/fable/TRUMPET_SOFT_LIP_FABLE.md, sections 3.2 and
# 4), kept as its record. Its early layouts are defined here; it plays them on lip_soft.GEO,
# whose slide was re-tuned afterwards (+9 c), so pitches read about 9 c above the write-up's.
"""Level against the breath at Fletcher & Tarnopolsky's point (1 m on axis), dB(A): the trumpet's
lip and door variants on written C4 (their Fig. 1 reads about 82 / 92 / 103 dB(A) at 2.0 / 3.3 /
6.6 kPa)."""

import sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from varimu.woodwind import lip_soft as ls
from varimu.woodwind import radiation
from varimu.woodwind import trumpet_lab as lab
from varimu.woodwind.brass import FS_SIM

RAD = radiation.Radiation(point="ft_1m")
PA = (2000.0, 3300.0, 4900.0, 6600.0)
M = 58


def a_weight_db(x, fs):
    sp = np.fft.rfft(x * np.hanning(x.size))
    f = np.fft.rfftfreq(x.size, 1 / fs)
    f2 = np.maximum(f, 1.0) ** 2
    ra = (
        12194.0**2
        * f2**2
        / ((f2 + 20.6**2) * np.sqrt((f2 + 107.7**2) * (f2 + 737.9**2)) * (f2 + 12194.0**2))
    )
    p = (
        np.sum((np.abs(sp) * ra * 10 ** (2.0 / 20)) ** 2)
        / np.sum(np.hanning(x.size) ** 2)
        * 2
        / x.size
    )
    return 10 * np.log10(p / (20e-6) ** 2 / 1.0)


def job(args):
    name, lip, ratio, pa = args
    over = pa / (7.0 * 440.0 * 2 ** ((M - 69) / 12))
    r = ls.held(lip, M, ratio, over, seconds=1.5, nl=1.0, rad=RAD, keep=True)
    out = r.pop("out")
    x = out["radiated"][int(0.7 * FS_SIM) :]
    return (
        name,
        pa,
        r.get("cents"),
        a_weight_db(x, FS_SIM),
        r.get("rad_db"),
        r.get("closed"),
        r.get("a_max_mm"),
    )


if __name__ == "__main__":
    lay = {
        "now r0.95": (lab.LIP, 0.95),
        "door g0.8": (ls.DOOR, 1.125),
        "door g0.5": (replace(ls.DOOR, swing_open=0.5), 1.125),
        "door g0.8 hs0.75": (replace(ls.DOOR, smooth_m=0.75e-3), 1.125),
        "door g1.0": (replace(ls.DOOR, swing_open=1.0), 1.125),
    }
    if len(sys.argv) > 1:
        lay = {}
        for spec in sys.argv[1:]:
            lay[spec] = (replace(ls.DOOR, **eval("dict(" + spec + ")")), 1.125)
    jobs = [(k, *v, pa) for k, v in lay.items() for pa in PA]
    with ProcessPoolExecutor(6) as ex:
        res = list(ex.map(job, jobs, chunksize=1))
    print("F&T Fig. 1 (low note): ~82 / 92 / (98) / 103 dB(A) at 2.0 / 3.3 / (4.9) / 6.6 kPa")
    for k in lay:
        print(
            f"{k:18s} "
            + " | ".join(
                f"{pa / 1e3:.1f} kPa: {dba:5.1f} dB(A) ({db} dB) {c}c cl{100 * (cl or 0):.0f}% a{a}"
                for name, pa, c, dba, db, cl, a in res
                if name == k
            )
        )
