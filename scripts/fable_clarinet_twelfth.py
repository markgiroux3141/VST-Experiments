"""R3b (docs/fable/HANDOFF_REEDS.md): the twelfth that holds on a chalumeau fingering with no vent.

1. The linear stability analysis on written E4 / F4 / G4 (and C4, E3 for scale): the growth of the
   fundamental and of the third-harmonic mode (the twelfth) at the bench's breath, for the model's
   reed and for more lip on it (the damping; Gazengel et al. as cited by Karkar, Vergez & Cochelin
   2012, arXiv:1202.2562 Sec. 4.2: q_r = g / w_r from 0.05 bare to 1.54 under high lip pressure;
   the model's 6000 1/s at 2.5 kHz is 0.38).
2. The phrase bench's ``break_down_slurred`` (slurs down across the break, the fingers as they are:
   the register key still late) with the same reeds: how many lower notes stay on the twelfth.

    uv run --extra fast --extra listen python scripts/fable_clarinet_twelfth.py
        -> reports/woodwind/fable/r3b/twelfth.json
"""

from __future__ import annotations

import itertools
import json
import math
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import reed_phrases as rp  # noqa: E402

from varimu.woodwind import air  # noqa: E402
from varimu.woodwind import clarinet as cl  # noqa: E402
from varimu.woodwind.fable import reeds as fr  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "fable" / "r3b"
REEDS = (
    (2500.0, 6000.0),
    (2500.0, 12000.0),
    (2500.0, 24000.0),
    (1800.0, 11300.0),
    (1500.0, 14500.0),
)


def lsa() -> list[dict]:
    geo = cl.tune(verbose=False)
    bore = geo.bore()
    rows = []
    for name in ("E3", "C4", "E4", "F4", "G4"):
        m = cl.midi_of(name) - cl.WRITTEN_SHIFT
        f0 = air.hz(m)
        pressed = cl.fingering(m)[None, :]
        area = air.hole_area(air.hole_heights(cl.KEYWORK, pressed), np.asarray(cl.HOLE_B))[0]
        for f_r, g in REEDS:
            for gamma in (0.45, 0.50, 0.55):
                pt = fr.SingleReedPoint(mouth_pa=gamma * air.REED_CLOSING_PA, f_hz=f_r, damping_s=g)
                mds = fr.modes(
                    lambda s: fr.tube_impedance(bore, area, s, hole_viscous=air.HOLE_VISCOUS),
                    pt, 0.5 * f0, 3.6 * f0,
                )  # fmt: skip
                own = min(mds, key=lambda md: abs(math.log(md.f_hz / f0)))
                third = min(mds, key=lambda md: abs(math.log(md.f_hz / (3 * f0))))
                rows.append({"note": name, "reed_hz": f_r, "damping_s": g, "q_r": g / (2 * math.pi * f_r),
                             "gamma": gamma, "own_db_s": round(own.growth_db_s),
                             "twelfth_db_s": round(third.growth_db_s)})  # fmt: skip
    return rows


def phrase(job) -> dict:
    (f_r, g), dyn, seed = job
    _t, _l, groups = rp.CLARINET["break_down_slurred"]
    ev, notes, _sw, seconds = rp.schedule("clarinet", groups, rp.DYN["clarinet"][dyn])
    geo = cl.tune(verbose=False)
    ctl = cl.perform(ev, seconds, seed=seed)
    keep = air.REED_F_HZ, air.REED_DAMPING_S
    air.REED_F_HZ, air.REED_DAMPING_S = f_r, g
    try:
        out = cl.simulate(geo, ctl)
    finally:
        air.REED_F_HZ, air.REED_DAMPING_S = keep
    mp = signal.resample_poly(out["mouthpiece"], 1, 2)
    rows = rp.measure(mp, air.FS_SIM // 2, notes)
    lower = rows[1::2]  # each pair's second note
    return {"reed_hz": f_r, "damping_s": g, "dyn": dyn, "seed": seed,
            "wrong": sum(r["result"] == "wrong" for r in lower), "late": sum(r["result"] == "late" for r in lower),
            "n": len(lower), "upper_wrong": sum(r["result"] != "ok" for r in rows[0::2])}  # fmt: skip


def main() -> None:
    cl.tune(verbose=False)
    rows = lsa()
    print("LSA: growth of the fundamental / the twelfth's mode, dB/s (gamma 0.45, 0.50, 0.55)")
    for name in ("E3", "C4", "E4", "F4", "G4"):
        for f_r, g in REEDS:
            sel = [
                r for r in rows if r["note"] == name and r["reed_hz"] == f_r and r["damping_s"] == g
            ]
            print(f"  {name} reed {f_r:.0f} Hz g {g:6.0f} (q_r {sel[0]['q_r']:.2f}): "
                  + "  ".join(f"{r['own_db_s']:5d} / {r['twelfth_db_s']:5d}" for r in sel))  # fmt: skip
    jobs = list(itertools.product(REEDS, ("p", "mf"), (1, 2, 3, 4)))
    with Pool(6) as pool:
        res = pool.map(phrase, jobs)
    print(
        "break_down_slurred: lower notes left on a wrong regime (of 48: 6 slurs x p, mf x 4 seeds)"
    )
    for f_r, g in REEDS:
        sel = [r for r in res if r["reed_hz"] == f_r and r["damping_s"] == g]
        print(f"  reed {f_r:.0f} Hz g {g:6.0f}: wrong {sum(r['wrong'] for r in sel):2d}, late {sum(r['late'] for r in sel):2d}, "
              f"upper notes not ok {sum(r['upper_wrong'] for r in sel)}")  # fmt: skip
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "twelfth.json").write_text(
        json.dumps({"lsa": rows, "phrase": res}, indent=1), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
