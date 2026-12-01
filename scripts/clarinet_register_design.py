"""Designing the register vent (docs/WOODWIND_PLAN.md, "Designing the register vent"; the user's
2026-11-30 rule, as the oboe's: the clarinet need not copy the Y250, any physical change is allowed
if it sounds like a clarinet).

The growl in clarion attacks is the vented first resonance standing as tall as the playing one
(A5: +2.8 dB over it), so the reed can't tell them apart early in the note. The register vent's
job is to destroy that resonance; here its radius, chimney and position are swept on the input
impedance (``clarinet_impedance_check.model_impedance``, the engine's own grid and losses), for
every fingering that opens the register key (the throat A#4, the clarion B4-A#5, B5, C6):
- ``first_db``: the first peak re the playing peak (lower = less growl);
- ``cents``: how far each playing peak moves from today's vent (the tuning's cost; the throat
  A#4, which plays its first peak, counted too).

    uv run python scripts/clarinet_register_design.py [--top 15]
        -> reports/woodwind/clarinet/register_design.json

``--engine``: the designed vents (``clarinet.DESIGN_VENTS``, ``use_vents("designed")``) sized in the
engine instead: each vent over a grid of radius, chimney and position, on the notes it serves (the
lower vent B4-F#5, the upper A#4 and G5-C6), every note tongued from silence (today's tongue,
velocity 0.25, fingers ideal, the geometry pinned): the first mode's level in its first 60 ms
(``clarinet_attack_modes.first_mode_db``), the time to pitch and the steady pitch (a note off by
more than 50 c has fallen into another regime) -> reports/woodwind/clarinet/register_engine.json
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import clarinet_impedance_check as ic  # noqa: E402

from varimu.woodwind import clarinet as cl  # noqa: E402

MP_M = 0.020604337414587143  # clarinet.tune() at c397082
# The record of the first design: it starts from the measured Y250 (the impedance part), and the
# engine part sizes the three vents of that day (hole 27, added later by clarinet_break_sweep.py,
# left out; the throat notes as the Y250's chart).
cl.use_vents("y250", "open")
for _w, _base in (("B5", "E4"), ("C6", "F4")):
    cl.CHART[cl.midi_of(_w)] = cl.CHALUMEAU[_base] + ("Reg",)
NOTES = tuple(cl.name_of(w) for w in sorted(cl.CHART) if "Reg" in cl.CHART[w])
CLARION = tuple(w for w in NOTES if w != "A#4")


def evaluate(r_f: float, t_f: float, dx_m: float) -> dict:
    geo = cl.Geometry(MP_M)
    out = {}
    for w in NOTES:
        pressed = cl.fingering(cl.midi_of(w) - cl.WRITTEN_SHIFT)
        c = ic.compare(ic.FREQS, ic.model_impedance(pressed, r_f, t_f, None, dx_m, geo), w)
        out[w] = c
    return out


LOWER_NOTES = ("B4", "C5", "C#5", "D5", "D#5", "E5", "F5", "F#5")
UPPER_NOTES = ("A#4", "G5", "G#5", "A5", "A#5", "B5", "C6")
LOWER_GRID = [
    (b, t, x) for b in (0.75, 0.9, 1.05) for t in (2.5, 3.75, 6.0) for x in (146.5, 156.5)
]
UPPER_GRID = [
    (b, t, x) for b in (0.6, 0.75, 0.9) for t in (2.0, 2.5, 4.0) for x in (86.5, 96.5, 106.5)
]


def engine_note(job: tuple[str, tuple[float, float, float], str]) -> tuple:
    """One note with one vent sized (b mm, chimney mm, x mm), the other vent as designed."""
    import clarinet_attack_modes as cam
    from scipy import signal

    from varimu.woodwind import air

    which, (b, t, x), w = job
    no = 24 if which == "lower" else 25
    cl.DESIGN_VENTS[no] = (no, x, b, 7.53, t)
    for table in (cl.DESIGN_VENTS, cl.DESIGN_REQUIRES, cl.DESIGN_BLOCKED):
        table.pop(27, None)
    cl.use_vents("designed", "open")
    m = cl.midi_of(w) - cl.WRITTEN_SHIFT
    f0 = air.hz(m)
    ev = [cl.Event(cam.KEY_S, m, True, 0.25), cl.Event(0.9, m, False)]
    o = cl.simulate(cl.Geometry(MP_M), cl.perform(ev, 0.95, ideal=True))
    y = signal.resample_poly(o["radiated"], 1, 2)
    md = cam.first_mode_db(y, 48000, f0)
    ttp = cam.time_to_pitch_ms(y, 48000, f0, cam.onset(y, 48000))
    fs = air.FS_SIM
    seg = o["mouthpiece"][int(0.6 * fs) : int(0.85 * fs)]
    _, f, _ = air.yin_track(seg[::2], fs / 2, fmin=110, fmax=3000, frame_s=0.01)
    c = 1200 * math.log2(float(np.nanmedian(f)) / f0) if np.any(np.isfinite(f)) else float("nan")
    return which, (b, t, x), w, [round(v, 1) for v in md], ttp, round(c, 1)


def engine(top: int) -> None:
    from multiprocessing import Pool

    jobs = [("lower", g, w) for g in LOWER_GRID for w in LOWER_NOTES]
    jobs += [("upper", g, w) for g in UPPER_GRID for w in UPPER_NOTES]
    with Pool(14, maxtasksperchild=1) as pool:
        res = pool.map(engine_note, jobs, chunksize=1)
    rows = []
    for which, grid in (("lower", LOWER_GRID), ("upper", UPPER_GRID)):
        for g in grid:
            notes = {w: (md, t, c) for wh, gg, w, md, t, c in res if wh == which and gg == g}
            early = [float(np.mean(md[:2])) for md, _, _ in notes.values()]
            cents = [c for _, _, c in notes.values()]
            good = [c for c in cents if abs(c) < 50]
            rows.append(
                {
                    "vent": which,
                    "b_mm": g[0],
                    "chimney_mm": g[1],
                    "x_mm": g[2],
                    "early_first_mode_db": round(float(np.mean(early)), 1),
                    "worst_early_db": round(float(np.max(early)), 1),
                    "jumps": len(cents) - len(good),
                    "cents_rms": round(float(np.sqrt(np.mean(np.square(good or [0])))), 1),
                    "ms_to_pitch_mean": round(
                        float(np.nanmean([t for _, t, _ in notes.values()])), 0
                    ),
                    "notes": {
                        w: {"first_mode_db": md, "ms_to_pitch": t, "cents": c}
                        for w, (md, t, c) in notes.items()
                    },
                }
            )
    path = ROOT / "reports" / "woodwind" / "clarinet" / "register_engine.json"
    path.write_text(json.dumps(rows, indent=1))
    for which in ("lower", "upper"):
        print(f"{which} vent: early first mode (mean / worst dB), jumps, cents rms, ms to pitch")
        mine = [r for r in rows if r["vent"] == which]
        for r in sorted(mine, key=lambda r: (r["jumps"], r["early_first_mode_db"]))[:top]:
            print(
                f"  b {r['b_mm']:.2f} t {r['chimney_mm']:.2f} x {r['x_mm']:.1f}: "
                f"{r['early_first_mode_db']:+6.1f} / {r['worst_early_db']:+6.1f}  jumps "
                f"{r['jumps']}  {r['cents_rms']:5.1f} c  {r['ms_to_pitch_mean']:4.0f} ms"
            )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--top", type=int, default=15)
    ap.add_argument("--engine", action="store_true")
    args = ap.parse_args()
    if args.engine:
        engine(args.top)
        return
    base = evaluate(1.0, 1.0, 0.0)
    rows = []
    grid = itertools.product(
        (0.6, 0.8, 1.0, 1.2, 1.4, 1.7, 2.0),
        (0.3, 0.5, 0.75, 1.0, 1.5, 2.0),
        (-0.03, -0.015, 0.0, 0.015, 0.03),
    )
    for r_f, t_f, dx in grid:
        ev = evaluate(r_f, t_f, dx)
        if any(ev[w] is None for w in NOTES):
            continue
        first = {w: ev[w]["first_db"] for w in CLARION}
        cents = {w: 1200 * math.log2(ev[w]["play_hz"] / base[w]["play_hz"]) for w in NOTES}
        rows.append(
            {
                "radius_x": r_f,
                "chimney_x": t_f,
                "shift_mm": dx * 1000,
                "first_db": {w: round(v, 1) for w, v in first.items()},
                "cents": {w: round(v, 1) for w, v in cents.items()},
                "worst_first_db": round(max(first.values()), 1),
                "mean_first_db": round(float(np.mean(list(first.values()))), 1),
                "cents_rms": round(float(np.sqrt(np.mean(np.square(list(cents.values()))))), 1),
            }
        )
    path = ROOT / "reports" / "woodwind" / "clarinet" / "register_design.json"
    path.write_text(json.dumps(rows, indent=1))
    today = next(
        r for r in rows if r["radius_x"] == 1 and r["chimney_x"] == 1 and r["shift_mm"] == 0
    )
    print(f"notes: {', '.join(NOTES)}")

    def show(r):
        f = " ".join(f"{r['first_db'][w]:+5.1f}" for w in CLARION)
        c = " ".join(f"{r['cents'][w]:+4.0f}" for w in NOTES)
        print(
            f"  r x{r['radius_x']:.1f} t x{r['chimney_x']:.2f} {r['shift_mm']:+4.0f} mm  worst "
            f"{r['worst_first_db']:+5.1f} mean {r['mean_first_db']:+5.1f}  cents rms "
            f"{r['cents_rms']:4.1f} | first: {f} | cents: {c}"
        )

    print("today:")
    show(today)
    for lim in (5, 10, 20):
        ok = [r for r in rows if r["cents_rms"] <= lim]
        print(f"best by the worst first peak, tuning moved <= {lim} c rms:")
        for r in sorted(ok, key=lambda r: (r["worst_first_db"], r["mean_first_db"]))[
            : args.top // 3
        ]:
            show(r)


if __name__ == "__main__":
    main()
