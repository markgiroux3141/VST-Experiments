"""The jet's flux turbulence fitted to the reference flutes' noise floor (docs/FLUTE_PLAN.md;
``jet.JET_NOISE``, ``jet.JET_NOISE_HZ``).

The model's noise between the harmonics sat 18-22 dB under the reference median's at 1.5-4 kHz
and 10-18 dB above 4 kHz (the user: "nasal", "almost synth"). Held notes across the range, each
on its search cell, over the flux noise's level and corner; per cell the noise between the
harmonics per band (``flute_embouchure.measure``) against the reference median at mf, and
whether the note still speaks (the noise must not knock it off its register). Writes
reports/woodwind/flute/embouchure/breath_noise_<grid>.json.

    uv run --extra fast --extra listen python scripts/flute_breath_noise.py [--grid two_pole]
        [--search search_v7x]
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

from varimu.woodwind import flute as fl  # noqa: E402

NOTES = (60, 64, 67, 71, 72, 76, 79, 83, 84, 86)
# The first grid (one pole: 0.05 x b Uj already +14..+19 dB over the reference at 4-16 kHz,
# the radiated pressure being the flux's d/dt) and the second (two poles):
GRIDS = {
    "one_pole": {
        "JET_NOISE": (0.0, 0.05, 0.1, 0.2, 0.4, 0.8),
        "JET_NOISE_HZ": (700.0, 1500.0, 3000.0),
        "JET_NOISE_POLES": (1,),
    },
    "two_pole": {
        "JET_NOISE": (0.0, 0.015, 0.025, 0.04, 0.06),
        "JET_NOISE_HZ": (700.0, 1500.0, 2500.0),
        "JET_NOISE_POLES": (2,),
    },
    # Pulsed (JET_NOISE_PULSED) with the deflection saturated at 1.5 b: its level again.
    "pulsed": {
        "JET_NOISE": (0.0, 0.06, 0.09, 0.13, 0.18, 0.25),
        "JET_NOISE_HZ": (700.0, 1100.0),
        "JET_NOISE_POLES": (2,),
        "JET_NOISE_PULSED": (True,),
        "ETA_SAT": (1.5,),
    },
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--search", default="search_v7x")
    ap.add_argument("--notes", type=int, nargs="*", default=list(NOTES))
    ap.add_argument("--grid", default="two_pole", choices=sorted(GRIDS))
    a = ap.parse_args()
    GRID = GRIDS[a.grid]
    res = json.loads((fe.OUT / f"{a.search}.json").read_text(encoding="utf-8"))
    glob = res.get("global", fe.GLOBAL)
    base = {int(v["final"]["midi"]): v["final"] for v in res["notes"].values() if v}
    keep = ("p", "w", "wh", "yh", "window_r", "face")
    cells = []
    for m in a.notes:
        for vals in itertools.product(*GRID.values()):
            if vals[0] == 0.0 and vals[1] != GRID["JET_NOISE_HZ"][0]:
                continue
            c = {**glob, "midi": m, **{k: base[m][k] for k in keep if k in base[m]}}
            c.update(dict(zip(GRID, vals, strict=True)))
            cells.append(c)
    print(f"{len(cells)} cells")
    rows = fe.run_cells(cells)
    ref = fe.consensus("mf")
    for r in rows:
        r["noise_vs_ref"] = np.subtract(r["noise_db"], ref[r["midi"]]["noise_db"]).tolist()
    out = fe.OUT / f"breath_noise_{a.grid}.json"
    out.write_text(json.dumps({"grid": GRID, "rows": rows}, indent=0), encoding="utf-8")
    print(
        "level  corner  speak  noise re ref per band (median over notes)  rms   h2..h4 re h1 shift"
    )
    zero = {r["midi"]: r for r in rows if r["JET_NOISE"] == 0.0}
    for vals in itertools.product(*GRID.values()):
        sub = [r for r in rows if tuple(r[k] for k in GRID) == vals]
        if not sub:
            continue
        ok = [r for r in sub if fe.speaks(r) and abs(r["cents"]) < 50]
        d = np.median([r["noise_vs_ref"] for r in ok], axis=0) if ok else np.full(4, np.nan)
        rms = float(np.sqrt(np.nanmean(d**2)))
        dh = np.median([np.subtract(r["h_db"][1:4], r["h_db"][0])
                        - np.subtract(zero[r["midi"]]["h_db"][1:4], zero[r["midi"]]["h_db"][0])
                        for r in ok], axis=0) if ok else np.full(3, np.nan)  # fmt: skip
        print(f"{vals[0]:5.2f} {vals[1]:7.0f}  {len(ok):2d}/{len(sub):2d}  "
              + " ".join(f"{v:6.1f}" for v in d) + f"   {rms:5.1f}   "
              + " ".join(f"{v:+5.1f}" for v in dh))  # fmt: skip
    print(
        "notes that stop speaking:",
        sorted(
            {
                (fl.name_of(r["midi"]), r["JET_NOISE"], r["JET_NOISE_HZ"], r["JET_NOISE_POLES"])
                for r in rows
                if not (fe.speaks(r) and abs(r["cents"]) < 50)
            }
        ),
    )


if __name__ == "__main__":
    main()
