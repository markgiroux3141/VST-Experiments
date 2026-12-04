"""The checks Fable's section 6 lists as not run on the door lip
(docs/fable/TRUMPET_SOFT_LIP_FABLE.md; docs/TRUMPET_PLAN.md "The door lip adopted"), on the
trumpet as it plays (the door lip, its table, the breath's mapping, the steepening, the bell, the
player):

    slurs     lip slurs across partials on the open horn (written C4 G4 C5 E5 G5 and back),
              0.35 s notes, at p / mf / f
    valves    valve slurs through half-valve: written C5 down chromatically to F#4 and back, every
              change a valve change, slurred, 0.3 s notes, p / mf / f
    legato    the same line legato-tongued (Habits.tongue_depth 0.5)
    seeds     the Ode to Joy at mf, seeds 1, 2, 3 (the player's draws)
    loud      the breaths above 3.2 x 7 Pa/Hz x f: from door_fit's level step, the breath up to
              which each note holds its partial steadily

Per note: on its pitch (10 ms frames within 50 c over its middle 60 %), steady (cycle by cycle,
trumpet_tension.note_health), its pitch; per line the count of notes off pitch or unsteady.

    uv run --extra fast --extra listen python scripts/trumpet_door_checks.py [STEP ...]

-> reports/woodwind/trumpet/door_checks/<step>.json and a .wav per line (-20 LUFS)
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.invented import common  # noqa: E402
from varimu.performance import align  # noqa: E402
from varimu.woodwind import lips, study  # noqa: E402
from varimu.woodwind import trumpet_lab as lab  # noqa: E402
from varimu.woodwind import trumpet_player as tp  # noqa: E402
from varimu.woodwind import trumpet_tension as tension  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "trumpet" / "door_checks"
FS = 48_000
W = lab.written


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def slurred_line(written: list[str], dur: float, vel: float, slur: bool = True):
    return [tp.LineNote(W(n), 0.3 + k * dur, dur if k < len(written) - 1 else 0.7,
                        slur and k > 0, vel) for k, n in enumerate(written)]  # fmt: skip


SLURS = ["C4", "G4", "C5", "E5", "G5", "E5", "C5", "G4", "C4"]
VALVES = ["C5", "B4", "A#4", "A4", "G#4", "G4", "F#4", "G4", "G#4", "A4", "A#4", "B4", "C5"]


def lines(step: str) -> dict[str, tuple[list[tp.LineNote], tp.Habits, int]]:
    out = {}
    if step.startswith("slurs_over"):  # slurs_over<C>: the upward slurs' overshoot C cents
        c = float(step.removeprefix("slurs_over"))
        for dyn in ("p", "mf", "f"):
            out[dyn] = (slurred_line(SLURS, 0.35, lab.DYNAMICS[dyn]),
                        replace(tp.Habits(), slur_overshoot_cents=c), 1)  # fmt: skip
    elif step in ("slurs", "valves", "legato"):
        notes = SLURS if step == "slurs" else VALVES
        dur = 0.35 if step == "slurs" else 0.3
        for dyn in ("p", "mf", "f"):
            v = lab.DYNAMICS[dyn]
            if step == "legato":
                out[dyn] = (slurred_line(notes, dur, v, slur=False),
                            replace(tp.Habits(), tongue_depth=0.5), 1)  # fmt: skip
            else:
                out[dyn] = (slurred_line(notes, dur, v), tp.Habits(), 1)
    elif step == "seeds":
        ph = _load("ph", "trumpet_phrases.py")
        for seed in (1, 2, 3):
            ln = tp.from_phrase(ph.passages()["ode"].notes)
            for n in ln:
                n.vel = tension.VEL
            out[f"seed{seed}"] = (ln, tp.Habits(), seed)
    return out


def _run(args):
    step, name, line, habits, seed = args
    ctl = tp.controls(line, tension.chart(), tp.seconds_of(line), habits, seed=seed)
    horn, net = lab.net_for()
    y = study.to48(lips.simulate(horn, ctl, lab.LIP, net, nl=1.0, radiation=lab.RAD)["radiated"])
    if not np.all(np.isfinite(y)):
        return step, name, None, y
    health = tension.note_health(y, FS, [(n.onset_s, n.midi, n.dur_s) for n in line])
    trk = align.pitch_track(y, FS, fmin=140.0, fmax=1500.0, hop_s=0.01)
    rows = []
    for n, h in zip(line, health, strict=True):
        sel = (trk.t_s >= n.onset_s + 0.3 * n.dur_s) & (trk.t_s <= n.onset_s + 0.8 * n.dur_s)
        pm = trk.midi[sel]
        pm = pm[np.isfinite(pm) & (np.abs(pm - n.midi) < 0.5)]
        rows.append({"midi": n.midi, "on_pitch": round(h["on_pitch"], 2), "steady": h["steady"],
                     "cyc_sd_db": h["cyc_sd_db"], "level_db": round(h["level"], 1),
                     "cents": round(float(100 * np.median(pm - n.midi)), 1) if pm.size else None})  # fmt: skip  # noqa: E501
    return step, name, rows, y


def summarize(rows: list[dict]) -> dict:
    c = [r["cents"] for r in rows if r["cents"] is not None]
    return {
        "notes": len(rows),
        "off_pitch": sum(r["on_pitch"] < tension.ON_PITCH for r in rows),
        "unsteady": sum(not r["steady"] for r in rows),
        "cents_mean": round(float(np.mean(c)), 1) if c else None,
        "cents_sd": round(float(np.std(c)), 1) if c else None,
    }


def step_loud() -> dict:
    lv = json.loads((ROOT / "reports" / "woodwind" / "trumpet" / "door_fit" / "level.json")
                    .read_text(encoding="utf-8"))  # fmt: skip
    res = {}
    for m, cells in lv["notes"].items():
        held = [float(o) for o, c in cells.items() if c.get("speaks") and c["steady"]]
        lost = sorted(float(o) for o, c in cells.items()
                      if float(o) > 3.2 and not (c.get("speaks") and c["steady"]))  # fmt: skip
        res[m] = {"steady_to_over": max(held) if held else None,
                  "first_lost_over_3p2": lost[0] if lost else None}  # fmt: skip
        print(f"  {m}: steady to {res[m]['steady_to_over']}x, first lost above 3.2x: "
              f"{res[m]['first_lost_over_3p2']}", flush=True)  # fmt: skip
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    steps = ("slurs", "valves", "legato", "seeds", "loud")
    ap.add_argument("steps", nargs="*", default=list(steps))
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = [(s, name, ln, h, seed) for s in a.steps if s != "loud"
            for name, (ln, h, seed) in lines(s).items()]  # fmt: skip
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_run, jobs, chunksize=1))
    res: dict = {}
    for step, name, r, y in rows:
        res.setdefault(step, {})[name] = (
            {"diverged": True} if r is None else {"summary": summarize(r), "notes": r}
        )
        if r is not None:
            common.finish("door_checks", f"{step}_{name}", y, root=OUT.parent)
            print(f"{step:7s} {name:6s} {summarize(r)}", flush=True)
            bad = [(rr["midi"], rr["on_pitch"], rr["cyc_sd_db"]) for rr in r
                   if rr["on_pitch"] < tension.ON_PITCH or not rr["steady"]]  # fmt: skip
            if bad:
                print(f"    off pitch or unsteady (midi, on_pitch, cycle sd): {bad}")
    if "loud" in a.steps:
        res["loud"] = step_loud()
    for step, v in res.items():
        (OUT / f"{step}.json").write_text(json.dumps(v, indent=1, default=float), encoding="utf-8")


if __name__ == "__main__":
    main()
