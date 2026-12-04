"""The third slide's kick (docs/TRUMPET_PLAN.md TP5 "The third slide"; trumpet_lab.Kicked):

    kick    the kick's extension at which concert B3 (written C#4, 1-2-3 + kick), its lips at the
            middle of its longest steady tension window at the breath map's pp / mf / ff, plays
            in tune at mf: the main slide's criterion (trumpet_door_fit.window_pitch;
            trumpet.tune_slide), the secant method from trumpet_lab.KICK_M.
            -> reports/woodwind/trumpet/door_fit/kick.json
    table   B3's tension refitted on the kicked horn (trumpet_door_fit.step_table, B3 only: the rest
            kept); then `trumpet_door_fit.py write` freezes config/woodwind/trumpet.json.

Set trumpet_lab.KICK_M to the kick step's result before the table step.

    uv run --no-sync python scripts/trumpet_kick_fit.py [kick] [table]
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import sys
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.woodwind import trumpet_lab as lab  # noqa: E402

DOOR_FIT = ROOT / "scripts" / "trumpet_door_fit.py"
spec = importlib.util.spec_from_file_location("trumpet_door_fit", DOOR_FIT)
df = importlib.util.module_from_spec(spec)
sys.modules["trumpet_door_fit"] = df
spec.loader.exec_module(df)

NOTES = sorted(lab.KICK_NOTES)


def step_kick() -> float:
    mp = df.load("map")["notes"]
    hist = []

    def err(kick_m: float) -> float:
        geo = replace(lab.GEO, kick_m=kick_m)
        by = df.cells(NOTES, lambda _m: df.RYS, mp, geo)
        got = {m: df.window_pitch(by[m]) for m in NOTES}
        c = [g[1] for g in got.values() if g]
        e = sum(c) / len(c) if c else float("nan")
        row = {
            "kick_mm": round(kick_m * 1e3, 2),
            "mean_cents": round(e, 2),
            "windows": {str(m): df.windows(by[m]) for m in NOTES},
            "notes": {
                str(m): None
                if g is None
                else {"mid_ratio": round(g[0], 4), "cents": round(g[1], 1)}
                for m, g in got.items()
            },  # fmt: skip
        }
        hist.append(row)
        print(f"  kick {kick_m * 1e3:.1f} mm: {row}", flush=True)
        return e

    xa, xb = lab.KICK_M, lab.KICK_M + 0.01
    fa = err(xa)
    fb = err(xb)
    for _ in range(4):
        if abs(fb) < 1.0 or fb == fa:
            break
        step = max(-0.02, min(0.02, -fb * (xb - xa) / (fb - fa)))
        xa, xb, fa = xb, max(xb + step, 0.002), fb
        fb = err(xb)
    measured = [r for r in hist if r["mean_cents"] == r["mean_cents"]]  # not nan
    best = min(measured, key=lambda r: abs(r["mean_cents"]))
    df.save("kick", {"kick_m": best["kick_mm"] / 1e3, "history": hist})
    print(f"-> kick {best['kick_mm']} mm ({best['mean_cents']} c)")
    return best["kick_mm"] / 1e3


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("steps", nargs="*", default=["kick"])
    a = ap.parse_args()
    if "kick" in a.steps:
        step_kick()
    if "table" in a.steps:
        mp = df.load("map")["notes"]
        df.step_table(mp, geo=lab.GEO, notes=NOTES)


if __name__ == "__main__":
    main()
