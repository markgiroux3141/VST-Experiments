"""The second octave's missing octave harmonic (docs/FLUTE_PLAN.md "FL2", the user's "almost
oboe like"): which of the jet's levers gives D5 / G5 / C6 their h2.

The player's renders have h2 10-18 dB under the reference flutes' (D5 -15.7 dB re h1, the
reference median at mf +2.3) while h3-h6 sit at or above them: odd harmonics over a weak octave,
a reed's balance. Each note starts from its ``search_v4a`` cell and varies:
- the aim ``yh`` (y0 / h) past the searches' 0.4;
- the breath ``p`` toward the octave above (Fletcher 1975: players blow "just short of that
  giving overblowing to the octave" for a rich tone);
- the lips' jet profile ``B_OVER_H`` (b / h);
- the edge's interaction length ``EDGE_AVERAGE`` (the deflection averaged over delta_d).

Measured as the searches are (``flute_embouchure.measure``), against the reference median
(``consensus-mf``). Writes reports/woodwind/flute/embouchure/h2_study_<grid>.json.

    uv run --extra fast --extra listen python scripts/flute_h2_study.py [--grid aim|profile]
        [--notes 74 79 84]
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

GRIDS = {
    # The first study (2026-12-02): the aim is the lever, best with a wider lip jet.
    "aim": {
        "yh": (0.2, 0.4, 0.7, 1.0, 1.4),
        "p": (1.0, 1.3, 1.7, 2.2),
        "B_OVER_H": (0.4, 0.75, 1.0),
        "EDGE_AVERAGE": (0.5, 1.0),
    },
    # The profile wider still: a softer clipping of the jet at the edge should lower the
    # h4-h6 plateau the second octave has over its weak h2-h3 (a pure tone plus a buzz).
    "profile": {
        "yh": (0.2, 0.4, 0.7, 1.0),
        "p": (1.0, 1.5, 2.2),
        "B_OVER_H": (0.75, 1.0, 1.3, 1.6, 2.0),
        "w": (1.0, 1.2),
    },
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--notes", type=int, nargs="*", default=[74, 79, 84])
    ap.add_argument("--search", default="search_v4a")
    ap.add_argument("--grid", default="aim", choices=sorted(GRIDS))
    a = ap.parse_args()
    grid = GRIDS[a.grid]
    res = json.loads((fe.OUT / f"{a.search}.json").read_text(encoding="utf-8"))
    base = {int(v["final"]["midi"]): v["final"] for v in res["notes"].values() if v}
    glob = res.get("global", fe.GLOBAL)
    keep = tuple(k for k in ("w", "wh", "window_r", "face") if k not in grid)
    cells = []
    for m in a.notes:
        for vals in itertools.product(*grid.values()):
            c = {**glob, "midi": m, **{k: base[m][k] for k in keep if k in base[m]}}
            c.update(dict(zip(grid, vals, strict=True)))
            cells.append(c)
    print(f"{len(cells)} cells")
    rows = fe.run_cells(cells)
    ref = fe.consensus("mf")
    for r in rows:
        t = ref[r["midi"]]
        h = np.subtract(r["h_db"][:6], r["h_db"][0])
        hr = np.subtract(t["h_db"][:6], t["h_db"][0])
        r["h2_vs_ref"] = float(h[1] - hr[1])
        r["h2_6_rms"] = float(np.sqrt(np.mean((h[1:] - hr[1:]) ** 2)))
    out = fe.OUT / f"h2_study_{a.grid}.json"
    out.write_text(json.dumps({"grid": grid, "rows": rows}, indent=0), encoding="utf-8")
    for m in a.notes:
        sub = [r for r in rows if r["midi"] == m and fe.speaks(r) and abs(r["cents"]) < 50]
        hr = np.subtract(ref[m]["h_db"][:6], ref[m]["h_db"][0])
        print(f"\n== {fl.name_of(m)}: {len(sub)} of {sum(r['midi'] == m for r in rows)} speak; "
              f"reference h2..h6 " + " ".join(f"{v:5.1f}" for v in hr[1:]))  # fmt: skip
        for k, vals in grid.items():
            line = []
            for v in vals:
                s = [r["h2_vs_ref"] for r in sub if r[k] == v]
                t = [r["h2_6_rms"] for r in sub if r[k] == v]
                line.append(
                    f"{v}: {np.median(s):+5.1f} / {np.median(t):4.1f} ({len(s)})"
                    if s
                    else f"{v}: -"
                )
            print(f"  {k:12s} h2 re ref / h2-h6 rms (median, n): " + "  ".join(line))
        for r in sorted(sub, key=lambda r: r["h2_6_rms"])[:5]:
            h = np.subtract(r["h_db"][:6], r["h_db"][0])
            lv = " ".join(f"{k} {r[k]}" for k in grid)
            print(f"  best: {lv}: "
                  f"h2..h6 " + " ".join(f"{v:5.1f}" for v in h[1:])
                  + f"  rms {r['h2_6_rms']:.1f} dB, {r['cents']:+.0f} c, speaks "
                  f"{r['speak_ms']:.0f} ms")  # fmt: skip


if __name__ == "__main__":
    main()
