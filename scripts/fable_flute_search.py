"""The embouchure search on another set of jet constants, kept out of the flute's own files
(docs/fable/FLUTE_TONE_FABLE.md "Experiments": the measured jet growth).

    uv run --extra fast --extra listen python scripts/fable_flute_search.py --name ern
        --set ALPHA_I_H=0.195 DELTA_D_SCALE=2.25 [--targets consensus-mf consensus-pp]

``flute_embouchure.py``'s search (its cells, measures, cost and coverage tuning, unchanged) on the
"b" jet (before the tone round: B_OVER_H 0.75, no flux noise, no deflection saturation) with
``--set`` over it, on one grid wide enough for soft and loud cells (p 0.6-2.2 x Fletcher's
median, W 0.85-1.2 x, W / h 4-10, y0 / h 0.1-1.0). The grid runs once; each target chooses its
cells from the same rows (``flute_embouchure.rescore``'s way). Writes
reports/woodwind/fable/flute_tone/search_<name>_rows.json and search_<name>_<target>.json (the
searches' format, so ``fable_flute_play.py --emb-dir`` plays them).
"""

from __future__ import annotations

import argparse
import itertools
import json
import os
import shutil
import sys
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import flute_embouchure as fe  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "reports" / "woodwind" / "fable" / "flute_tone"
# The "b" jet (scripts/flute_play.py TONES["b"]) over the searches' GLOBAL.
B_JET = {"B_OVER_H": 0.75, "JET_NOISE": 0.0, "ETA_SAT": 0.0, "JET_NOISE_PULSED": False}
GRID = {
    "p": (0.6, 0.8, 1.0, 1.2, 1.5, 1.8, 2.2),
    "w": (0.85, 1.0, 1.2),
    "wh": (4.0, 6.0, 8.0, 10.0),
    "yh": (0.1, 0.2, 0.4, 0.7, 1.0),
}


def level_chooser(
    ref_mpa: float,
    slope_db_oct: float,
    weight: float,
    speak_free: float = 60.0,
    hiss_weight: float = 0.0,
):
    """``flute_embouchure.choose`` with a level line added to its cost: ``weight`` dB of cost
    per dB a cell's level at 1 m sits off ``ref_mpa`` at C5 rising ``slope_db_oct`` per octave.
    The searches choose each note alone, so a line's low notes come out 15-20 dB under its high
    ones (Goff's Sarabande: level against pitch -0.7 dB per octave). ``hiss_weight``: cost per dB
    a cell's noise above 4 kHz sits over the target's (the level line alone picked thick, breathy
    jets for the low notes: the user heard them as "very breathy")."""
    import math

    def choose(rows: list[dict], grid: dict, target: dict) -> dict | None:
        keys = list(grid)
        idx = {k: {v: i for i, v in enumerate(grid[k])} for k in keys}
        sec = fe.security(rows, grid)
        ok = [r for r in rows if r["speaks"] and abs(r["cents"]) < fe.IN_TUNE_C]
        best, best_cost = None, math.inf
        for r in ok:
            d = fe.distance(r, target)
            sc = sec[tuple(idx[k][r[k]] for k in keys)]
            want = 20 * math.log10(ref_mpa * 1e-3) + slope_db_oct * (r["midi"] - 72) / 12
            off = abs(20 * math.log10(r["rms_pa"]) - want)
            cost = d["harm_rms_db"] + 0.5 * d["bands_rms_db"] + 10 * (1 - sc) + weight * off
            cycles = min(r["speak_ms"], 400.0) * 1e-3 * fe.hz(r["midi"])
            cost += fe.SPEAK_WEIGHT * max(0.0, cycles - speak_free)
            cost += fe.WOBBLE_WEIGHT * max(0.0, r["wobble"] - fe.WOBBLE_FREE)
            cost += hiss_weight * max(0.0, d["hiss_db"])
            if cost < best_cost:
                best, best_cost = {**r, **d, "security": sc, "cost": cost}, cost
        return best

    # speak_free, periods: real soft notes take 20-60 from 5 % to 70 % (attacks.json).
    return choose


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--level", type=float, nargs="+", default=None,
                    metavar="MPA SLOPE W [SPEAK_FREE [HISS_W]]",
                    help="a level line in the cost: mPa at C5, dB per octave, cost per dB off, "
                         "the periods of speech that cost nothing (60), cost per dB of noise "
                         "above 4 kHz over the target's (0)")  # fmt: skip
    ap.add_argument("--tag", default="", help="appended to the outputs' names")
    ap.add_argument("--set", nargs="*", default=[])
    ap.add_argument("--notes", type=int, nargs="*", default=list(range(60, 87)))
    ap.add_argument("--targets", nargs="*", default=["consensus-mf", "consensus-pp"])
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--reuse", action="store_true", help="choose again from the saved rows")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    for f in fe.OUT.glob("consensus_*.json"):  # the targets' caches
        if not (OUT / f.name).exists():
            shutil.copy(f, OUT / f.name)
    fe.OUT = OUT
    fe.WORKERS = a.workers
    fe.HARM_WEIGHT = "resolved"
    fe.GLOBAL.update(B_JET)
    fe.GLOBAL.update(fe.parse_set(a.set))
    fe.SEARCH_GRIDS["fable"] = GRID
    rows_path = OUT / f"search_{a.name}_rows.json"
    if a.reuse:
        rows = json.loads(rows_path.read_text(encoding="utf-8"))
        # The saved run's jet constants (the tuning and the check re-run cells from GLOBAL's keys).
        fe.GLOBAL.update({k: rows[0][k] for k in (*fe.CONSTS, "turb") if k in rows[0]})
    else:
        keys = list(GRID)
        cells = [
            {"midi": m, **fe.GLOBAL, **dict(zip(keys, vals, strict=True))}
            for m in a.notes
            for vals in itertools.product(*GRID.values())
        ]
        print(f"{len(cells)} cells, global {fe.GLOBAL}")
        rows = fe.run_cells(cells)
        rows_path.write_text(json.dumps(rows, indent=0), encoding="utf-8")
    if a.level:
        fe.choose = level_chooser(*a.level)
    for target in a.targets:
        print(f"\n--- {target} ---")
        out_name = f"search_{a.name}_{target.replace('consensus-', '')}{a.tag}"
        fe.finish([r for r in rows if r["midi"] in a.notes], a.notes, out_name, target, "fable")


if __name__ == "__main__":
    main()
