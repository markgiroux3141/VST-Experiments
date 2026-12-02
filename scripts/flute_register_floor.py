"""Each second-octave note's register floor: the least breath at which it holds its register when
started over the note before (docs/FLUTE_PLAN.md "FL2"; the user heard the Sarabande's G#5 / A5
at 75.6 s "like an oboe": the player's soft phrase end dropped them to the octave below).

A searched cell holds its register from silence; in a line the tube still rings the note
before, and the octave below is a regime the second-octave fingerings also have. For each note
D5-D6 (the fingerings with a lower octave) a two-note phrase is played by the flute's player
(its tongue and its vibrato: the vibrato's trough is where a note falls) after each of
``PREDECESSORS`` (the same fingering an octave down, the worst case; a step below and above; a
fourth below), over a grid of breath x lip opening. A note holds when its pitch track stays
within half a semitone of the note on >= 85 % of its frames. The floor per lip opening is the
least breath from which every higher breath on the grid holds after every predecessor.

    uv run --extra fast --extra listen python scripts/flute_register_floor.py [--tone now|b]

Writes the tone profile's floors (``flute_play.TONES``: register_floor.json for "now",
register_floor_b.json for "b"; read by ``varimu.woodwind.flute_player.note_scales``).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import flute_embouchure as fe  # noqa: E402
import flute_play as fpl  # noqa: E402

from varimu.performance import align, rules  # noqa: E402
from varimu.woodwind import flute as fl  # noqa: E402
from varimu.woodwind import flute_player as fp  # noqa: E402
from varimu.woodwind import jet  # noqa: E402
from varimu.woodwind.air import FS_SIM  # noqa: E402

NOTES = tuple(range(74, 87))  # D5-D6
PREDECESSORS = (-12, -2, 2, -5)
P_GRID = (0.8, 0.9, 1.0, 1.1, 1.25, 1.4, 1.5)
H_GRID = (0.7, 0.85, 1.0, 1.2)
PREV_S, NOTE_S = 0.45, 0.75
HOLD_SHARE = 0.85


def run(args) -> dict:
    midi, prev, p, h, emb, tone = args
    cells, glob = fpl.load_cells(emb)
    for c in fe.CONSTS:
        if c in glob:
            setattr(jet, c, glob[c])
    fpl.apply_tone(tone)
    style = rules.STYLES["slow"]
    pm = min(max(midi + prev, 60), 86)
    phrase = [
        rules.Played(pm, 0.0, PREV_S, True, False, False, 0.0, 0),
        rules.Played(midi, PREV_S, NOTE_S, True, True, False, 0.0, 0),
    ]
    turb = float(glob.get("turb", 0.003))
    scales = [fp.dynamic_scales(0.0), (p, h)]
    ctl = fp.controls(phrase, cells, style, seed=midi * 7 + prev, turb=turb, scales=scales)
    x = jet.simulate(fl.pearl_pf661(), ctl, seed=1)["radiated"]
    seg = x[int((PREV_S + 0.08) * FS_SIM) : int((PREV_S + NOTE_S) * FS_SIM)]
    tr = align.pitch_track(seg, FS_SIM)
    m = tr.midi[np.isfinite(tr.level_db)]
    ok = np.isfinite(m) & (np.abs(m - midi) < 0.5)
    low = np.isfinite(m) & (np.abs(m - (midi - 12)) < 0.5)
    return {"midi": midi, "prev": prev, "p": p, "h": h, "hold": float(ok.mean()),
            "octave_below": float(low.mean())}  # fmt: skip


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tone", default="now", choices=sorted(fpl.TONES))
    ap.add_argument("--emb", default=None)
    ap.add_argument("--notes", type=int, nargs="*", default=list(NOTES))
    a = ap.parse_args()
    emb = a.emb or fpl.TONES[a.tone]["emb"]
    jobs = [
        (m, d, p, h, emb, a.tone)
        for m in a.notes
        for d in PREDECESSORS
        for p in P_GRID
        for h in H_GRID
    ]
    print(f"{len(jobs)} phrases")
    with ProcessPoolExecutor(fe.WORKERS) as ex:
        rows = list(ex.map(run, jobs, chunksize=2))
    out = {"emb": emb, "tone": a.tone, "predecessors": PREDECESSORS, "p_grid": P_GRID,
           "h_grid": H_GRID, "hold_share": HOLD_SHARE, "notes": {}, "rows": rows}  # fmt: skip
    for m in a.notes:
        floors = []
        for h in H_GRID:
            mine = [r for r in rows if r["midi"] == m and r["h"] == h]
            holds = [all(r["hold"] >= HOLD_SHARE for r in mine if r["p"] == p) for p in P_GRID]
            # The least p from which every higher p holds.
            f = float("nan")
            for k in range(len(P_GRID) - 1, -1, -1):
                if holds[k]:
                    f = P_GRID[k]
                else:
                    break
            floors.append(f)
        out["notes"][str(m)] = {"h": list(H_GRID), "p_floor": floors}
        low = max(r["octave_below"] for r in rows if r["midi"] == m)
        print(f"{fl.name_of(m):4s} floor (breath x median) per lip opening "
              + "  ".join(f"h{h}: {f}" for h, f in zip(H_GRID, floors, strict=True))
              + f"   worst octave-below share {low:.2f}")  # fmt: skip
    path = fpl.FLOORS_DIR / fpl.TONES[a.tone]["floors"]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=0), encoding="utf-8")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
