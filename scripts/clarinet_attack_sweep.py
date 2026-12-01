"""What sets how fast a tongued clarion note starts, and whether written B5 / C6 speak: a sweep
of single levers on the clarinet (``varimu/woodwind/clarinet.py``), measurement only (no model
change; docs/WOODWIND_PLAN.md, "Mozart's K. 622 on it").

The K. 622 renders found tongued clarion notes taking 47-155 ms to reach their pitch, through
the octave below, where the Iowa MIS clarinet's lock in 5-17 ms
(scripts/clarinet_attack_anatomy.py); the chalumeau's attacks are fine. Each variant here
changes one value from the instrument as it is, and blows each note tongued from silence
(ideal fingers, the fingering set before the breath):
- written C#5, F5, A5: the clarion's attack (time to pitch: 3 frames in a row within 40 c, from
  the tongue's release) and whether the octave below shows on the way;
- written B5, C6 (E4 / F4 fingerings + the register key, not in the chart): the regime they
  settle in (cents from the note at 0.3-0.5 s);
- written F#3, E4: the chalumeau, which must not get worse.

    uv run python scripts/clarinet_attack_sweep.py [--only VARIANT ...]
        -> reports/woodwind/clarinet/attack_sweep.json (and a table on stdout)
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.woodwind import air  # noqa: E402
from varimu.woodwind import clarinet as cl  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "clarinet" / "attack_sweep.json"
CLARION = ("C#5", "F5", "A5")
TOP = ("B5", "C6")
LOW = ("F#3", "E4")
VEL = 0.25  # the tone fit's mezzo-forte
REG = next(k for k, r in enumerate(cl.HOLES) if r[0] == 24)  # the register hole's index

# name -> (air.py constants to set, register hole radius / chimney factors, velocity)
VARIANTS: dict[str, tuple[dict, tuple[float, float], float]] = {
    "base": ({}, (1.0, 1.0), VEL),
    "damping_6000": ({"REED_DAMPING_S": 6000.0}, (1.0, 1.0), VEL),
    "damping_3000": ({"REED_DAMPING_S": 3000.0}, (1.0, 1.0), VEL),
    "reed_2000hz": ({"REED_F_HZ": 2000.0}, (1.0, 1.0), VEL),
    "reed_3200hz": ({"REED_F_HZ": 3200.0}, (1.0, 1.0), VEL),
    "register_r_x1.4": ({}, (1.4, 1.0), VEL),
    "register_r_x0.7": ({}, (0.7, 1.0), VEL),
    "register_chimney_x0.5": ({}, (1.0, 0.5), VEL),
    "tongue_fast_1ms": ({"TONGUE_MOVE_S": 0.001}, (1.0, 1.0), VEL),
    "tongue_slow_15ms": ({"TONGUE_MOVE_S": 0.015}, (1.0, 1.0), VEL),
    "breath_behind_tongue": ({"TONGUE_DELAY_S": 0.04}, (1.0, 1.0), VEL),
    "breath_loud": ({}, (1.0, 1.0), 0.85),
    # the chimneys' viscous loss (air.HOLE_VISCOUS; scripts/clarinet_impedance_check.py)
    "chimney_loss_0.5": ({"HOLE_VISCOUS": 0.5}, (1.0, 1.0), VEL),
    "chimney_loss_1": ({"HOLE_VISCOUS": 1.0}, (1.0, 1.0), VEL),
    "chimney_loss_2": ({"HOLE_VISCOUS": 2.0}, (1.0, 1.0), VEL),
    "chimney_loss_1+damping_6000": (
        {"HOLE_VISCOUS": 1.0, "REED_DAMPING_S": 6000.0},
        (1.0, 1.0),
        VEL,
    ),
    "chimney_loss_1+damping_3000": (
        {"HOLE_VISCOUS": 1.0, "REED_DAMPING_S": 3000.0},
        (1.0, 1.0),
        VEL,
    ),
    "chimney_loss_1+loud": ({"HOLE_VISCOUS": 1.0}, (1.0, 1.0), 0.85),
}

# Every constant any variant sets, at the engine's values (reset before each blow).
DEFAULTS = {k: getattr(air, k) for c, _, _ in VARIANTS.values() for k in c}


def concert(written: str) -> int:
    return cl.midi_of(written) - cl.WRITTEN_SHIFT


def blow(variant: str, written: str) -> dict:
    consts, (r_f, t_f), vel = VARIANTS[variant]
    for k, v in (DEFAULTS | consts).items():  # a pool worker keeps the last job's settings
        setattr(air, k, v)
    for w, base in (("B5", "E4"), ("C6", "F4")):  # the top fingerings, as the chart would
        cl.CHART[cl.midi_of(w)] = cl.CHALUMEAU[base] + ("Reg",)
    geo = cl.tune(verbose=False)
    m = concert(written)
    release = 0.02 + air.TONGUE_DELAY_S
    ev = [air.Event(0.02, m, True, vel), air.Event(0.55, m, False)]
    ctl = cl.perform(ev, 0.6, ideal=True)
    bore = geo.bore()
    if (r_f, t_f) != (1.0, 1.0):
        b = list(bore.hole_b_m)
        t = list(bore.hole_t_m)
        b[REG] *= r_f
        t[REG] *= t_f
        bore = replace(bore, hole_b_m=tuple(b), hole_t_m=tuple(t))
        ctl = replace(ctl, hole_area_m2=air.hole_area(ctl.hole_h_m, np.asarray(b)))
    out = air.simulate(bore, ctl)
    x = signal.resample_poly(out["mouthpiece"], 1, 2)
    fs = air.FS_SIM / 2
    seg = x[int(release * fs) :]
    t, f0, _ = air.yin_track(seg, fs, fmin=110, fmax=3000, frame_s=0.01, hop_s=0.002)
    c = 1200 * np.log2(f0 / air.hz(m))
    ok = np.abs(c) < 40
    k = next((i for i in range(len(ok) - 2) if ok[i] and ok[i + 1] and ok[i + 2]), None)
    to_pitch = None if k is None else round(1000 * float(t[k]))
    sub = bool(np.any(np.abs(c[: k if k is not None else len(c)] + 1200) < 80))
    late = (t > 0.28) & (t < 0.5)
    settled = float(np.nanmedian(c[late])) if np.any(np.isfinite(c[late])) else float("nan")
    return {"variant": variant, "note": written, "to_pitch_ms": to_pitch, "sub_octave": sub,
            "settled_cents": None if not math.isfinite(settled) else round(settled)}  # fmt: skip


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", nargs="*", default=None)
    args = ap.parse_args()
    names = [v for v in VARIANTS if not args.only or v in args.only]
    cl.tune()
    jobs = [(v, w) for v in names for w in (*CLARION, *TOP, *LOW)]
    with Pool(8) as p:
        rows = p.starmap(blow, jobs)
    by = {v: {r["note"]: r for r in rows if r["variant"] == v} for v in names}
    head = "variant".ljust(24) + "".join(n.rjust(12) for n in (*CLARION, *TOP, *LOW))
    print(head)
    for v in names:
        cells = []
        for n in (*CLARION, *LOW):
            r = by[v][n]
            s = "-" if r["to_pitch_ms"] is None else f"{r['to_pitch_ms']}ms"
            cells.append((s + ("*" if r["sub_octave"] else "")).rjust(12))
        top = [f"{by[v][n]['settled_cents']}c".rjust(12) for n in TOP]
        print(v.ljust(24) + "".join(cells[:3] + top + cells[3:]))
    print("ms: time to pitch from the tongue's release (* through the octave below); B5 / C6:"
          " cents from the note at 0.3-0.5 s (about -1900: the low regime)")  # fmt: skip
    OUT.write_text(json.dumps({"vel": VEL, "rows": rows}, indent=1))


if __name__ == "__main__":
    main()
