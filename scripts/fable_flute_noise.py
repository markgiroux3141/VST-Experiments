"""The breath's turbulence refitted on the measured jet growth
(docs/fable/FLUTE_TONE_FABLE.md "After the user's listening").

    uv run --extra fast --extra listen python scripts/fable_flute_noise.py
        [--emb search_ern_pp_level] [--notes 62 65 69 74 81 84]

The user heard the measured-growth take's low notes as "very breathy". Its only noise is the
jet's position turbulence (``JetControls.turbulence`` 0.003 b through a one-pole low-pass at
``jet.TURB_HZ`` 2.5 kHz), a level and colour chosen on the old, hard-driven jet. Here held notes
on the take's cells run over a grid of that level and corner. Each is read as the recordings are
(``tone.held``: the noise between the harmonics in five bands, re the harmonics) and compared
with the real flutes' soft and mf notes at the same pitch (the median of Iowa pp / mf and TinySOL
pp / mf in ``survey.json``).

Writes reports/woodwind/fable/flute_tone/noise_fit_<grid>.json and prints the grid's error per
setting (rms over notes and the bands from 1 kHz up, dB) with the worst note. ``--grid flux``
runs the jet's flux noise (``jet.JET_NOISE``) over a low position turbulence instead.
"""

from __future__ import annotations

import argparse
import itertools
import json
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy import signal

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

from varimu.woodwind import flute_lab as jetx
from varimu.woodwind import flute_tone as tone  # noqa: E402
from varimu.woodwind.air import FS_SIM  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "reports" / "woodwind" / "fable" / "flute_tone"
REFS = ("iowa_nonvib_pp", "iowa_nonvib_mf", "tinysol_pp", "tinysol_mf")
# The grids: "turb" the position turbulence's level and corner alone; "flux" the jet's flux noise
# (jet.JET_NOISE: x b Uj, two poles at JET_NOISE_HZ, pulsed with the jet's crossing) over a low
# position turbulence.
GRIDS = {
    "turb": {
        "turb": (0.0003, 0.0006, 0.001, 0.002, 0.003),
        "TURB_HZ": (300.0, 600.0, 1200.0, 2500.0),
    },
    "flux": {
        "turb": (0.0005, 0.001),
        "JET_NOISE": (0.01, 0.02, 0.04, 0.08),
        "JET_NOISE_HZ": (400.0, 700.0, 1500.0, 3000.0),
        "JET_NOISE_POLES": (2,),
        "JET_NOISE_PULSED": (True,),
    },
    "flux_fine": {
        "turb": (0.0005,),
        "JET_NOISE": (0.004, 0.006, 0.008, 0.012),
        "JET_NOISE_HZ": (1000.0, 1500.0, 2200.0),
        "JET_NOISE_POLES": (2,),
        "JET_NOISE_PULSED": (True,),
    },
}


def cells_of(name: str) -> tuple[dict[int, dict], dict]:
    res = json.loads((OUT / f"{name}.json").read_text(encoding="utf-8"))
    cells = {
        int(v["final"]["midi"]): {k: v["final"][k] for k in jetx.CELL_KEYS if k in v["final"]}
        for v in res["notes"].values()
        if v
    }
    consts = {k: v for k, v in res["global"].items() if k not in ("turb",)}
    return cells, consts


def run(job: dict) -> dict:
    out = jetx.held(job["midi"], job["cell"], seconds=1.2, turb=job["turb"], **job["consts"])
    i0 = int(0.4 * FS_SIM)
    y = signal.resample_poly(out["radiated"][i0:], tone.FS, int(FS_SIM))
    d = tone.held(y, job["midi"]) or {}
    r = jetx.inside(out)
    return {
        "midi": job["midi"],
        "turb": job["turb"],
        "set": job["set"],
        "noise_db": d.get("noise_db"),
        "shimmer_h1_db": d.get("shimmer_h1_db"),
        "jitter_c": d.get("jitter_c"),
        "cents": r["cents"],
        "t1": r["t1"],
        "speak_ms": jetx.speak_ms(out),
    }


def reference(midi: int) -> np.ndarray:
    sv = json.loads((OUT / "survey.json").read_text(encoding="utf-8"))
    rows = []
    for s in REFS:
        near = [sv[s][str(m)]["noise_db"] for m in (midi - 1, midi, midi + 1) if str(m) in sv[s]]
        if near:
            rows.append(np.median(near, axis=0))
    return np.median(rows, axis=0)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--emb", default="search_ern_pp_level")
    ap.add_argument("--notes", type=int, nargs="*", default=[62, 65, 69, 74, 81, 84])
    ap.add_argument("--grid", default="turb", choices=sorted(GRIDS))
    a = ap.parse_args()
    cells, consts = cells_of(a.emb)
    grid = GRIDS[a.grid]
    keys = list(grid)
    combos = [dict(zip(keys, vals, strict=True)) for vals in itertools.product(*grid.values())]
    jobs = [
        {
            "midi": m,
            "cell": cells[m],
            "turb": c["turb"],
            "set": c,
            "consts": {**consts, **{k: v for k, v in c.items() if k != "turb"}},
        }
        for m in a.notes
        for c in combos
    ]
    with ProcessPoolExecutor(6) as ex:
        rows = list(ex.map(run, jobs))
    refs = {m: reference(m) for m in a.notes}
    saved = {"emb": a.emb, "rows": rows, "reference": {m: r.tolist() for m, r in refs.items()}}
    (OUT / f"noise_fit_{a.grid}.json").write_text(json.dumps(saved, indent=0), encoding="utf-8")
    print("reference noise per band (0.2-1, 1-2, 2-4, 4-8, 8-16 kHz), dB re the harmonics:")
    for m in a.notes:
        print(f"  {m}: {np.round(refs[m], 1)}")
    print("\nrms error 1-16 kHz, dB   mean error per band (model - real)   worst note   "
          "off the note / unsteady   setting")  # fmt: skip
    table = []
    for c in combos:
        sub = [r for r in rows if r["set"] == c and r["noise_db"]]
        err = np.array([np.subtract(r["noise_db"], refs[r["midi"]]) for r in sub])
        per_note = np.sqrt(np.mean(err[:, 1:] ** 2, axis=1))
        bad = [r["midi"] for r in sub if abs(r["cents"]) > 30 or (r["t1"] or 0) < 0.3
               or (r["shimmer_h1_db"] or 0) > 0.5]  # fmt: skip
        rms_all = float(np.sqrt(np.mean(err[:, 1:] ** 2)))
        worst_note = sub[int(np.argmax(per_note))]["midi"]
        table.append((rms_all, c, err.mean(axis=0), worst_note, float(per_note.max()), bad))
    for rms, c, mean, worst, wv, bad in sorted(table, key=lambda x: x[0])[:14]:
        print(f"  {rms:5.1f}   {np.round(mean, 1)}   {worst} ({wv:.1f})   {bad}   {c}")


if __name__ == "__main__":
    main()
