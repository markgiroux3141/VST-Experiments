"""The jet's switching at the edge (docs/FLUTE_PLAN.md; the user's "nasal", "almost synth"): the
deflection's saturation (``jet.ETA_SAT``) and the flux noise pulsed with the jet's crossing
(``jet.JET_NOISE_PULSED``), on held notes at their search cells.

The linear deflection swings 2-3.5 b past the edge, so the flux clips into a square wave: weak
h2 / h3 under a flat h4-h6 plateau. Per setting, per register (C4-C#5, D5-D6): the median of
h2..h6 re h1 against the reference median at mf, its rms, the noise between the harmonics per
band against the reference, and how many notes still speak. Writes
reports/woodwind/flute/embouchure/jet_shape_<grid>.json.

    uv run --extra fast --extra listen python scripts/flute_jet_shape.py [--search search_v7x]
"""

from __future__ import annotations

import argparse
import itertools
import json
import os
import sys
from pathlib import Path

import numpy as np

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import flute_embouchure as fe  # noqa: E402

NOTES = (60, 64, 67, 71, 72, 74, 76, 79, 81, 83, 84, 86)
GRIDS = {
    "sat": {"ETA_SAT": (0.0, 3.0, 2.0, 1.5, 1.0, 0.7), "JET_NOISE_PULSED": (False, True)},
    # The window's separation by direction (ALPHA_VC_RATIO), with the saturation that set the
    # low register right (1.5 b) and without it.
    "asym": {
        "ALPHA_VC_RATIO": (0.4, 0.6, 0.8, 1.0, 1.25, 1.6, 2.5),
        "ETA_SAT": (0.0, 1.5),
        "JET_NOISE_PULSED": (True,),
    },
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--search", default="search_v7x")
    ap.add_argument("--notes", type=int, nargs="*", default=list(NOTES))
    ap.add_argument("--grid", default="sat", choices=sorted(GRIDS))
    a = ap.parse_args()
    GRID = GRIDS[a.grid]
    res = json.loads((fe.OUT / f"{a.search}.json").read_text(encoding="utf-8"))
    glob = res.get("global", fe.GLOBAL)
    base = {int(v["final"]["midi"]): v["final"] for v in res["notes"].values() if v}
    keep = ("p", "w", "wh", "yh", "window_r", "face")
    cells = []
    for m in a.notes:
        for vals in itertools.product(*GRID.values()):
            c = {**glob, "midi": m, **{k: base[m][k] for k in keep if k in base[m]}}
            c.update(dict(zip(GRID, vals, strict=True)))
            cells.append(c)
    print(f"{len(cells)} cells")
    rows = fe.run_cells(cells)
    ref = fe.consensus("mf")
    out = fe.OUT / f"jet_shape_{a.grid}.json"
    out.write_text(json.dumps({"grid": GRID, "rows": rows}, indent=0), encoding="utf-8")
    print("sat  pulsed | register: speak  h2..h6 re ref (median)  rms | noise re ref per band")
    for vals in itertools.product(*GRID.values()):
        line = " ".join(f"{v!s:5s}" for v in vals) + " |"
        for lab, lo, hi in (("low", 60, 73), ("high", 74, 86)):
            sub = [r for r in rows if tuple(r[k] for k in GRID) == vals
                   and lo <= r["midi"] <= hi]  # fmt: skip
            ok = [r for r in sub if fe.speaks(r) and abs(r["cents"]) < 50]
            if not ok:
                line += f" {lab}: 0/{len(sub)} |"
                continue
            d = np.median([np.subtract(r["h_db"][1:6], r["h_db"][0])
                           - np.subtract(ref[r["midi"]]["h_db"][1:6], ref[r["midi"]]["h_db"][0])
                           for r in ok], axis=0)  # fmt: skip
            nz = np.median(
                [np.subtract(r["noise_db"], ref[r["midi"]]["noise_db"]) for r in ok], axis=0
            )
            hs = " ".join(f"{v:+5.1f}" for v in d)
            ns = " ".join(f"{v:+5.1f}" for v in nz)
            line += f" {lab}: {len(ok)}/{len(sub)} {hs} {np.sqrt(np.mean(d**2)):4.1f} | {ns} |"
        print(line)


if __name__ == "__main__":
    main()
