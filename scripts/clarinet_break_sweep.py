"""The designed clarinet's lower register vents sized on K. 622's break crossings
(docs/WOODWIND_PLAN.md, "Designing the register vent", "Crossing the break"): each size of hole 24
(radius, chimney, position; ``clarinet.DESIGN_VENTS``) plays the passages where written B4 / C5
fall into another regime in fast staccato and slurs (I bars 57-64 and 134-140, both takes), the
throat notes right hand down (``clarinet.THROAT``), the mouthpiece pinned at the designed tuning
(a vent's size moves the pitch a few cents; the check allows 50). Counts the notes that miss,
and plays the lower vents' notes B4-F#5 tongued from silence as ``clarinet_register_design.py
--engine`` does (the first mode's level in the first 60 ms, the time to pitch, the cents).
Grids: ``lower`` resizes hole 24 (hole 27 left out, as when it ran); ``split`` / ``split2`` keep
it and size hole 27 below it, opened by the register key with R3 down and neither the G# nor the
A key (B4-D5; adopted at 191.5 mm, b 1.2, chimney 2.5).

    uv run --extra listen python scripts/clarinet_break_sweep.py [--grid NAME]
        -> reports/woodwind/clarinet/break_sweep_<grid>.json
"""

from __future__ import annotations

import argparse
import itertools
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

MP_M = 0.02023283109648468  # clarinet.tune() for "designed" + "rh_down" (2026-11-30)
PASSAGES = ("I_b57-64", "I_b134-140")
GRIDS = {
    "lower": list(itertools.product((1.05, 1.2, 1.35, 1.5), (2.5, 4.0), (156.5, 166.5, 176.5))),
    "split": list(itertools.product((1.05, 1.2, 1.35), (2.5,), (171.5, 176.5, 181.5))),
    "split2": list(itertools.product((0.9, 1.05, 1.2), (2.5,), (181.5, 186.5, 191.5)))
    + [(1.2, 4.0, 181.5), (1.35, 4.0, 181.5)],
}
LOWER_NOTES = ("B4", "C5", "C#5", "D5", "D#5", "E5", "F5", "F#5")


def setup(grid: str, g: tuple[float, float, float]) -> None:
    from varimu.woodwind import clarinet as cl

    b, t, x = g
    if grid == "lower":
        for table in (cl.DESIGN_VENTS, cl.DESIGN_REQUIRES, cl.DESIGN_BLOCKED):
            table.pop(27, None)
        cl.DESIGN_VENTS[24] = (24, x, b, 7.53, t)
    else:
        cl.DESIGN_VENTS[27] = (27, x, b, 7.53, t)
        cl.DESIGN_REQUIRES[27] = ("R3",)
        cl.DESIGN_BLOCKED[27] = ("G#", "A")
    cl.use_vents("designed", "rh_down")


def attack(args: tuple[str, tuple[float, float, float], str]) -> tuple:
    import clarinet_attack_modes as cam
    from scipy import signal

    from varimu.woodwind import air
    from varimu.woodwind import clarinet as cl

    grid, g, w = args
    setup(grid, g)
    m = cl.midi_of(w) - cl.WRITTEN_SHIFT
    f0 = air.hz(m)
    ev = [cl.Event(cam.KEY_S, m, True, 0.25), cl.Event(0.9, m, False)]
    o = cl.simulate(cl.Geometry(MP_M), cl.perform(ev, 0.95, ideal=True))
    y = signal.resample_poly(o["radiated"], 1, 2)
    md = cam.first_mode_db(y, 48000, f0)
    ttp = cam.time_to_pitch_ms(y, 48000, f0, cam.onset(y, 48000))
    seg = o["mouthpiece"][int(0.6 * air.FS_SIM) : int(0.85 * air.FS_SIM)]
    _, f, _ = air.yin_track(seg[::2], air.FS_SIM / 2, fmin=110, fmax=3000, frame_s=0.01)
    c = 1200 * np.log2(float(np.nanmedian(f)) / f0) if np.any(np.isfinite(f)) else float("nan")
    return "attack", g, w, [round(v, 1) for v in md], ttp, round(float(c), 1)


def job(args: tuple[str, tuple[float, float, float], str, int]) -> tuple:
    import clarinet_mozart_k622 as k622

    from varimu.woodwind import clarinet as cl

    grid, g, key, seed = args
    setup(grid, g)
    played = k622.perform(key)
    ev = k622.events(played)
    seconds = max(e.t_s for e in ev) + 0.6
    ctl = k622.swell(cl.perform(ev, seconds, seed=seed), played, k622.PASSAGES[key])
    out = cl.simulate(cl.Geometry(MP_M), ctl)
    rows = k622.check(played, out["mouthpiece"])
    bad = [f"b{r['bar']} {r['fingered_bb']} {r['result']}" for r in rows if r["result"] != "ok"]
    return "k622", g, key, seed, len(rows), bad


def run(args: tuple) -> tuple:
    return attack(args) if len(args) == 3 else job(args)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--grid", default="lower", choices=sorted(GRIDS))
    args = ap.parse_args()
    grid = GRIDS[args.grid]
    jobs = [(args.grid, g, k, s) for g in grid for k in PASSAGES for s in (1, 2)]
    if args.grid != "lower":
        jobs += [(args.grid, g, w) for g in grid for w in LOWER_NOTES]
    with Pool(14, maxtasksperchild=1) as pool:
        res = pool.map(run, jobs, chunksize=1)
    rows = []
    for g in grid:
        mine = [r for r in res if r[0] == "k622" and r[1] == g]
        bad = [f"{k}#{s}: {b}" for _, _, k, s, _, bs in mine for b in bs]
        att = {w: {"first_mode_db": md, "ms_to_pitch": t, "cents": c}
               for kind, gg, w, md, t, c in res if kind == "attack" and gg == g}  # fmt: skip
        early = [float(np.mean(a["first_mode_db"][:2])) for a in att.values()]
        rows.append({"b_mm": g[0], "chimney_mm": g[1], "x_mm": g[2],
                     "notes": sum(r[4] for r in mine), "missed": len(bad), "misses": bad,
                     "attacks": att,
                     "early_worst_db": round(max(early), 1) if early else None})  # fmt: skip
    path = ROOT / "reports" / "woodwind" / "clarinet" / f"break_sweep_{args.grid}.json"
    path.write_text(json.dumps(rows, indent=1))
    for r in sorted(rows, key=lambda r: r["missed"]):
        print(f"  b {r['b_mm']:.2f} t {r['chimney_mm']:.2f} x {r['x_mm']:.1f}: "
              f"{r['missed']} of {r['notes']} missed", flush=True)  # fmt: skip
        if r["attacks"]:
            print("     worst early first mode", r["early_worst_db"], "dB | " + "  ".join(
                f"{w} {a['first_mode_db'][1]:+.0f} {a['ms_to_pitch']:.0f}ms {a['cents']:+.0f}c"
                for w, a in r["attacks"].items()), flush=True)  # fmt: skip


if __name__ == "__main__":
    main()
