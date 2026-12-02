"""Register floors for cells kept in the discovery folder (docs/fable/FLUTE_TONE_FABLE.md).

    uv run --extra fast --extra listen python scripts/fable_flute_floor.py --emb search_ern_mf
        [--tone b] [--out floors_ern_mf.json]

``flute_register_floor.py``'s measurement (each of D5-D6 after four predecessors, with the
player's tongue and vibrato, over breath x lip opening), on cells read from
reports/woodwind/fable/flute_tone/ and their own jet constants (the search's "global"), with the
breath grid reaching the wider searches' 2.2 x. Writes the floors there
(``flute_player.use_floors`` reads them; ``fable_flute_play.py --floors``).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import flute_embouchure as fe  # noqa: E402
import flute_register_floor as frf  # noqa: E402

from varimu.woodwind import flute as fl  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "reports" / "woodwind" / "fable" / "flute_tone"
P_GRID = (0.6, 0.8, 1.0, 1.2, 1.5, 1.8, 2.2)


def floor_of(holds: list[bool]) -> float:
    """The least breath of the longest run of breaths that hold. (The flute's own script asks
    that every higher breath holds too; on the wider grid here a note can leave its register at
    the top, 2.2 x, as well: E5 / F5 after a fourth below. That is a ceiling, not a missing
    floor.)"""
    best, start = (0, -1), None
    for k, ok in enumerate([*holds, False]):
        if ok and start is None:
            start = k
        if not ok and start is not None:
            if k - start > best[0]:
                best = (k - start, start)
            start = None
    return float(P_GRID[best[1]]) if best[1] >= 0 else float("nan")


def run(args) -> dict:
    fe.OUT = OUT
    return frf.run(args)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--emb", required=True)
    ap.add_argument("--tone", default="b")
    ap.add_argument("--out", default=None)
    ap.add_argument("--notes", type=int, nargs="*", default=list(frf.NOTES))
    ap.add_argument("--reuse", action="store_true", help="the floors again from the saved rows")
    a = ap.parse_args()
    jobs = [
        (m, d, p, h, a.emb, a.tone)
        for m in a.notes
        for d in frf.PREDECESSORS
        for p in P_GRID
        for h in frf.H_GRID
    ]
    path = OUT / (a.out or f"floors_{a.emb}.json")
    if a.reuse:
        rows = json.loads(path.read_text(encoding="utf-8"))["rows"]
    else:
        print(f"{len(jobs)} phrases")
        with ProcessPoolExecutor(6) as ex:
            rows = list(ex.map(run, jobs, chunksize=2))
    out = {
        "emb": a.emb,
        "tone": a.tone,
        "predecessors": frf.PREDECESSORS,
        "p_grid": P_GRID,
        "h_grid": frf.H_GRID,
        "hold_share": frf.HOLD_SHARE,
        "notes": {},
        "rows": rows,
    }
    for m in a.notes:
        floors = []
        for h in frf.H_GRID:
            mine = [r for r in rows if r["midi"] == m and r["h"] == h]
            holds = [all(r["hold"] >= frf.HOLD_SHARE for r in mine if r["p"] == p) for p in P_GRID]
            floors.append(floor_of(holds))
        out["notes"][str(m)] = {"h": list(frf.H_GRID), "p_floor": floors}
        low = max(r["octave_below"] for r in rows if r["midi"] == m)
        print(f"{fl.name_of(m):4s} floor per lip opening "
              + "  ".join(f"h{h}: {f}" for h, f in zip(frf.H_GRID, floors, strict=True))
              + f"   worst octave-below share {low:.2f}")  # fmt: skip
    path.write_text(json.dumps(out, indent=0), encoding="utf-8")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
