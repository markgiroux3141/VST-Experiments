"""The jet's width across the hole as the dynamic's lever (docs/fable/FLUTE_TONE_FABLE.md
section 8).

    uv run --extra fast --extra listen python scripts/fable_flute_width.py
        [--emb search_ern_pp_level3] [--notes 60 67 74 81 86]

The model's jet is two-dimensional: the lip opening h is its thickness, and its width across
the embouchure hole is taken to fill the hole. A flautist's lip opening is a slit some 6-12 mm
wide and about 1 mm high, and its area changes with the dynamic (Fletcher 1975; de la Cuadra
2005 s. 3.5: the jet's flow follows the dynamic). In Verge's source the pressure across the
window is the jet's flux over the window's area, so a jet covering a share ``x`` of the window's
width drives it ``x`` times as hard: the same factor as ``jet.DELTA_D_SCALE``. The growth along
the jet depends on h and is untouched.

Here each note is held on its cell with the drive scaled by x 0.5 to x 4 (``DELTA_D_SCALE`` =
2.25 x, the Rust engine) and read beside Iowa's pp / mf / ff notes: level, pitch, the jet's
swing, h2-h6, the brightness, the speech. Writes reports/woodwind/fable/flute_tone/width.json.

``--pitch-table`` runs every note of the cells at four drives and once with the uncovered window
5 % wider, and writes width_pitch.json: each note's pitch against the drive and its cents per
unit of relative coverage, for a player that holds the pitch with the lips as the drive changes
(``fable_flute_play.py --rule width``).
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

import fable_flute_growth as fg  # noqa: E402

from varimu.woodwind import flute_lab as jetx  # noqa: E402

OUT = fg.OUT
SCALES = (0.5, 0.7, 1.0, 1.4, 2.0, 2.8, 4.0)


def run(job: dict) -> dict:
    consts = {**job["consts"], "DELTA_D_SCALE": job["consts"]["DELTA_D_SCALE"] * job["x"]}
    out = jetx.held(job["midi"], job["cell"], turb=fg.TURB, **consts)
    r = jetx.inside(out)
    r["speak_ms"] = jetx.speak_ms(out)
    return {"midi": job["midi"], "x": job["x"], **r}


PITCH_X = (0.8, 1.0, 1.4, 2.0, 2.8)
WINDOW_STEP = 1.05


def pitch_table(emb: str) -> None:
    cells, consts = fg.cells_of(emb)
    jobs = []
    for m, c in cells.items():
        jobs += [{"midi": m, "cell": c, "consts": consts, "x": x} for x in PITCH_X]
        wide = {**c, "window_r": c["window_r"] * WINDOW_STEP}
        jobs.append({"midi": m, "cell": wide, "consts": consts, "x": 1.0, "wide": True})
    with ProcessPoolExecutor(6) as ex:
        rows = list(ex.map(run, jobs))
    out = {}
    for m in sorted(cells):
        mine = [r for r, j in zip(rows, jobs, strict=True) if j["midi"] == m]
        by_x = {r["x"]: r for r, j in zip(rows, jobs, strict=True)
                if j["midi"] == m and not j.get("wide")}  # fmt: skip
        wide = mine[-1]
        ok = [x for x in PITCH_X if abs(by_x[x]["cents"]) < 60 and (by_x[x]["t1"] or 0) > 0.3]
        out[str(m)] = {
            "x": ok,
            "cents": [by_x[x]["cents"] for x in ok],
            "spl_db": [by_x[x]["spl_db"] for x in ok],
            "speak_ms": [by_x[x]["speak_ms"] for x in ok],
            "cents_per_window": (wide["cents"] - by_x[1.0]["cents"]) / (WINDOW_STEP - 1),
        }
        print(f"{fg.name_of(m):4s} in register at x {ok}: cents "
              + " ".join(f"{c:+4.0f}" for c in out[str(m)]["cents"])
              + f"; {out[str(m)]['cents_per_window'] * 0.01:+.1f} c per 1 % of window")  # fmt: skip
    (OUT / "width_pitch.json").write_text(json.dumps(out, indent=0), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--emb", default="search_ern_pp_level3")
    ap.add_argument("--notes", type=int, nargs="*", default=[60, 67, 74, 81, 86])
    ap.add_argument("--name", default="width")
    ap.add_argument("--pitch-table", action="store_true")
    a = ap.parse_args()
    if a.pitch_table:
        pitch_table(a.emb)
        return
    cells, consts = fg.cells_of(a.emb)
    jobs = [
        {"midi": m, "cell": cells[m], "consts": consts, "x": x} for m in a.notes for x in SCALES
    ]
    with ProcessPoolExecutor(6) as ex:
        rows = list(ex.map(run, jobs))
    (OUT / f"{a.name}.json").write_text(json.dumps(rows, indent=0), encoding="utf-8")
    sv = json.loads((OUT / "survey.json").read_text(encoding="utf-8"))
    for m in a.notes:
        print(f"\n{fg.name_of(m)}  cell {cells[m]}")
        for s in ("iowa_nonvib_pp", "iowa_nonvib_mf", "iowa_nonvib_ff"):
            d = sv[s].get(str(m))
            if d:
                hs = " ".join(f"{v:5.0f}" for v in d["h_db"][1:6])
                tail = f"   >3k {d['above_3k_db']:6.1f}  noise 4-8k {d['noise_db'][3]:5.0f}"
                print(f"   {s[-2:]:>6s} (Iowa) {'':43s} h2-h6 {hs}{tail}")
        for r in [r for r in rows if r["midi"] == m]:
            ok = abs(r["cents"]) < 50 and (r["t1"] or 0) > 0.3
            noise = r["noise_db"][3] if r["noise_db"] else float("nan")
            hs = " ".join(f"{v:5.0f}" for v in r["rad_h_db"][1:6])
            print(f"   x {r['x']:3.1f}  {r['cents']:+5.0f} c  {r['spl_db']:5.1f} dB"
                  f"  eta/b {r['eta_over_b']:4.2f}  speak {r['speak_ms']:4.0f} ms  h2-h6 {hs}"
                  f"   >3k {r['above_3k_db'] or 0:6.1f}  noise 4-8k {noise:5.0f}"
                  + ("" if ok else "   OFF THE NOTE"))  # fmt: skip
    # The level's reach and the brightness's direction, per note.
    print()
    for m in a.notes:
        ok = [r for r in rows if r["midi"] == m and abs(r["cents"]) < 50 and (r["t1"] or 0) > 0.3]
        if len(ok) >= 2:
            lv = np.array([r["spl_db"] for r in ok])
            br = np.array([r["above_3k_db"] for r in ok])
            print(f"{fg.name_of(m)}: x {ok[0]['x']}-{ok[-1]['x']} in register;"
                  f" level {lv.min():.1f}-{lv.max():.1f} dB;"
                  f" brightness {np.polyfit(lv, br, 1)[0]:+.2f} dB per dB of level")  # fmt: skip


if __name__ == "__main__":
    main()
