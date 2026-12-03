"""Freezes the main flute into config/woodwind/flute.json (docs/FLUTE_PLAN.md; the pattern of
config/woodwind/oboe.json): the jet's constants, the position turbulence, each note's
embouchure cell, the second octave's register floors and the player's breath line.

    uv run python scripts/flute_freeze.py [--emb DIR/SEARCH.json] [--floors FILE] [--check]

The defaults are the take the user approved on 2026-12-02, Claude Fable 5.2's
``sarabande_ern_level2`` (docs/fable/FLUTE_TONE_FABLE.md, HANDOFF_FLUTE_ADOPT.md step 1). The jet's
constants are read from ``jet.py`` (its defaults, which must be the played jet's), so the file and
the defaults can't drift apart unseen: ``tests/test_flute.py`` checks them equal. ``--check``
exits 1 when the file would change.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import flute_embouchure as fe  # noqa: E402

from varimu.woodwind import flute as fl  # noqa: E402
from varimu.woodwind import jet  # noqa: E402

FABLE = ROOT / "reports" / "woodwind" / "fable" / "flute_tone"
EMB = FABLE / "search_ern_pp_level3.json"
FLOORS = FABLE / "floors_search_ern_pp_level3.json"
DRIVE = FABLE / "width_pitch.json"
# What the player reads (flute_player.cell_embouchure), then the search's record of each cell.
CELL_KEYS = ("p", "w", "wh", "yh", "window_r")
MEASURED = ("cents", "f0_hz", "rms_pa", "speak_ms", "wobble", "hiss_db", "h_db")

SOURCES = {
    "ALPHA_I_H": "Ernoult's thesis 2016, s. 7.2.2 and Fig. 7.3 (this jet-drive model fitted to a "
    "recorder's measured amplitudes; provisional for a flute's lips); de la Cuadra's thesis 2005, "
    "Figs 2.17b and 4.11: 0.20-0.25 at the flute's Strouhal number",
    "DELTA_D_SCALE": "Ernoult's thesis 2016, s. 7.2.2 and Fig. 7.3 (with ALPHA_I_H 0.195)",
    "B_OVER_H": "design: chosen (FL1's search; Bickley 0.4 vs a lip jet's ~0.75)",
    "JET_NOISE": "design: fitted to the median of Iowa and TinySOL at pp and mf "
    "(scripts/fable_flute_noise.py --grid flux_fine: 4.4 dB rms over six notes)",
    "JET_NOISE_HZ": "design: fitted with JET_NOISE",
    "ETA_SAT": "off: it clipped a symptom of too much growth (FLUTE_TONE_FABLE.md)",
    "other": "jet.py's comments per constant",
}


def build(emb: Path, floors: Path, drive: Path = DRIVE) -> dict:
    res = json.loads(emb.read_text(encoding="utf-8"))
    dt = json.loads(drive.read_text(encoding="utf-8"))
    fls = json.loads(floors.read_text(encoding="utf-8"))
    cells = {}
    for name, v in res["notes"].items():
        f = v["final"]
        cells[name] = {k: f[k] for k in (*CELL_KEYS, *MEASURED) if k in f}
    return {
        "name": "flute",
        "candidate": "sarabande_ern_level2",
        "frozen": "2026-12-02, the user's approval of Claude Fable 5.2's take sarabande_ern_level2 "
        "(docs/fable/FLUTE_TONE_FABLE.md, docs/fable/HANDOFF_FLUTE_ADOPT.md step 1)",
        "instrument": "the measured Pearl PF-661 (varimu/woodwind/flute.py pearl_pf661)",
        "jet": {
            "constants": {k: getattr(jet, k) for k in fe.CONSTS},
            "source": SOURCES,
        },
        "turb": {
            "value": 0.0005,
            "source": "design: the position turbulence (x b) under the flux noise "
            "(scripts/fable_flute_noise.py; was 0.003 b before the flux noise carried the breath)",
        },
        "player": {
            "breath_from_cells": True,
            "p_range": [0.8, 2.2],
            "source": "the line's breath from the cells' up to 2.2 x Fletcher's median "
            "(varimu/woodwind/flute_player.py)",
        },
        "cells": {
            "source": f"design: searched ({emb.relative_to(ROOT).as_posix()}: "
            f"scripts/fable_flute_search.py, {res.get('note', '')})",
            "target": res.get("target"),
            "notes": cells,
        },
        "drive": {
            "source": f"measured: {drive.relative_to(ROOT).as_posix()} "
            "(scripts/fable_flute_width.py --pitch-table: each note held on its cell at five "
            "drives, its level and pitch, and its cents per relative coverage); the dynamic "
            "on the jet's drive since 2026-12-02 (the user preferred sarabande_ern_width; "
            "flute_player.Drive)",
            "notes": {fl.name_of(int(m)): v for m, v in dt.items()},
        },
        "floors": {
            "source": f"measured: {floors.relative_to(ROOT).as_posix()} "
            "(scripts/fable_flute_floor.py: each of D5-D6 after four predecessors, the bottom of "
            "the longest run of breaths that hold)",
            "predecessors": fls["predecessors"],
            "p_grid": fls["p_grid"],
            "hold_share": fls["hold_share"],
            "notes": {fl.name_of(int(m)): v for m, v in fls["notes"].items()},
        },
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--emb", type=Path, default=EMB)
    ap.add_argument("--floors", type=Path, default=FLOORS)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    text = json.dumps(build(a.emb.resolve(), a.floors.resolve()), indent=1) + "\n"
    path = fl.MAIN_CONFIG
    if a.check:
        old = path.read_text(encoding="utf-8") if path.exists() else ""
        sys.exit(0 if old == text else 1)
    path.write_text(text, encoding="utf-8")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
