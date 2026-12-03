"""R3 / R3b (docs/fable/REEDS_FINDINGS.md): the whole clarinet phrase bench (``reed_phrases.py``'s
ten phrases, p and mf, two finger seeds, its own measures) for a reed (resonance Hz, damping 1/s),
with or without the player's attack of ``fable_clarinet_attack_demo.py`` (the breath's overshoot
and a clean release). The reed is set through ``air.REED_F_HZ`` / ``air.REED_DAMPING_S`` inside a
try / finally around each run; nothing in ``air.py`` changes.

    uv run --extra fast --extra listen python scripts/fable_clarinet_reed_bench.py
        [--reeds 2500:6000 2500:24000 1800:11300] [--attack 0 1 2] [--audio TAG]
        (--attack: 0 none, 1 the overshoot and the fast release, 2 the overshoot alone)
        -> reports/woodwind/fable/r3b/bench.json (+ <phrase>_<dyn>_<TAG>.wav with --audio, the
           last reed and attack setting). The runs kept: bench_all.json (the default reeds plus
           2500:12000), bench_damped_attack.json (--reeds 1800:11300 --attack 1 --audio
           damped_attack), bench_overshoot.json (--reeds 2500:6000 1800:11300 --attack 2 --audio
           damped_overshoot: the overshoot without the fast release, the one to adopt).
"""

from __future__ import annotations

import argparse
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

import fable_clarinet_attack_demo as demo  # noqa: E402
import reed_phrases as rp  # noqa: E402

from varimu.invented import common  # noqa: E402
from varimu.woodwind import air  # noqa: E402
from varimu.woodwind import clarinet as cl  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "fable"


def render(job) -> dict:
    (f_r, g), with_attack, phrase, dyn, seed, audio = job
    _t, _l, groups = rp.CLARINET[phrase]
    ev, notes, swells, seconds = rp.schedule("clarinet", groups, rp.DYN["clarinet"][dyn])
    geo, ctl = rp.controls("clarinet", ev, seconds, seed, swells)
    if with_attack:
        demo.attack(ctl, notes, demo.tongued(groups), fast_release=with_attack == 1)
    keep = air.REED_F_HZ, air.REED_DAMPING_S
    air.REED_F_HZ, air.REED_DAMPING_S = f_r, g
    try:
        out = cl.simulate(geo, ctl)
    finally:
        air.REED_F_HZ, air.REED_DAMPING_S = keep
    mp = signal.resample_poly(out["mouthpiece"], 1, 2)
    rows = rp.measure(mp, air.FS_SIM // 2, notes)
    for r in rows:
        r["note"] = cl.name_of(r["midi"] + cl.WRITTEN_SHIFT)
    if audio:
        common.finish(
            "r3b", f"{phrase}_{dyn}_{audio}", signal.resample_poly(out["radiated"], 1, 2), root=OUT
        )
    return {"reed_hz": f_r, "damping_s": g, "attack": with_attack, "phrase": phrase, "dyn": dyn,
            "seed": seed, "notes": rows}  # fmt: skip


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--reeds", nargs="*", default=["2500:6000", "2500:24000", "1800:11300"])
    ap.add_argument("--attack", type=int, nargs="*", default=[0, 1])
    ap.add_argument("--audio", default="")
    args = ap.parse_args()
    cl.tune(verbose=False)
    reeds = [tuple(float(v) for v in r.split(":")) for r in args.reeds]
    last = (reeds[-1], args.attack[-1])
    jobs = [
        (reed, a, p, d, s, args.audio if args.audio and (reed, a) == last and s == 1 else "")
        for reed, a, p, d, s in itertools.product(
            reeds, args.attack, rp.CLARINET, ("p", "mf"), (1, 2)
        )
    ]
    with Pool(6) as pool:
        res = pool.map(render, jobs)
    (OUT / "r3b").mkdir(parents=True, exist_ok=True)
    path = OUT / "r3b" / "bench.json"
    path.write_text(json.dumps(res, indent=1), encoding="utf-8")
    cols = [(reed, a) for reed in reeds for a in args.attack]
    print(
        f"{'phrase':24s} "
        + " | ".join(f"{r[0]:.0f}/{r[1]:.0f}{(' +attack', ' +over  ')[a - 1] if a else '':8s}" for r, a in cols)
    )
    tot = {c: [0, 0, 0] for c in cols}
    for p in rp.CLARINET:
        cells = []
        for c in cols:
            rows = [n for r in res if ((r["reed_hz"], r["damping_s"]), r["attack"], r["phrase"]) == (c[0], c[1], p)
                    for n in r["notes"]]  # fmt: skip
            ok = sum(n["result"] == "ok" for n in rows)
            wrong = sum(n["result"] in ("wrong", "silent") for n in rows)
            st = [n["settle_ms"] for n in rows if math.isfinite(n.get("settle_ms", math.nan))]
            tot[c][0] += ok
            tot[c][1] += wrong
            tot[c][2] += len(rows)
            cells.append(f"{ok:3d}/{len(rows):3d} w{wrong:2d} {np.median(st):4.0f}ms")
        print(f"{p:24s} " + " | ".join(cells))
    print(
        f"{'all':24s} " + " | ".join(f"{t[0]:3d}/{t[2]:3d} w{t[1]:2d}       " for t in tot.values())
    )


if __name__ == "__main__":
    main()
