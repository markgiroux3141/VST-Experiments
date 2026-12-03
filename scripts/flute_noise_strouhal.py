"""The flux noise's corner on the jet's Strouhal frequency (``jet.JET_NOISE_STROUHAL``), against
the fixed corner (docs/FLUTE_PLAN.md "Step 6, adopted", Open: step 5, the noise).

    uv run --extra fast --extra listen python scripts/flute_noise_strouhal.py
        [--notes 62 65 69 74 76 79 81 83 84 86] [--flute PATH]

The main flute's noise between the harmonics is within about +-3 dB of the pp reference below G5
and 5-8 dB short of it above 2 kHz from G5 up (``flute_notes.py``'s Sarabande, the five bands);
Fable's fit (``fable_flute_noise.py``: 0.008 at one 1.5 kHz corner on D4-C6) left D4 too breathy
and A5 and up too dry. A turbulent jet's noise spectrum scales with its Uj / h, which on the
cells rises ~5x from C4 to D6. Each note is held on its cell at its line's drive
(``flute_player.Drive`` at the piece's level), read as the recordings are (``tone.held``), against
the median of Iowa pp / mf and TinySOL pp / mf (``fable_flute_noise.reference``). Prints each
setting's error per register and band; writes reports/woodwind/flute/tone/noise_strouhal.json.
"""

from __future__ import annotations

import argparse
import itertools
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy import signal

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import fable_flute_noise as fn  # noqa: E402

from varimu.woodwind import flute as fl  # noqa: E402
from varimu.woodwind import flute_lab as lab  # noqa: E402
from varimu.woodwind import flute_player as fp  # noqa: E402
from varimu.woodwind import flute_tone as tone  # noqa: E402
from varimu.woodwind.air import FS_SIM  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "reports" / "woodwind" / "flute" / "tone"
# design: chosen; the reference 32,000 / s is the median Uj / h of the notes JET_NOISE was
# fitted on.
SETTINGS = {
    "fixed": {"JET_NOISE_STROUHAL": 0.0},
    **{
        f"st{ref // 1000}k_n{lvl}": {"JET_NOISE_STROUHAL": float(ref), "JET_NOISE": lvl}
        for ref, lvl in itertools.product((24000, 32000, 44000), (0.006, 0.008, 0.011))
    },
}


def run(job: dict) -> dict:
    main = fl.main_flute()
    main.apply_jet()
    cell = main.cells[job["midi"]]
    x = fp.Drive(main.drive, main.drive_line).at(job["midi"], 0.0)[0] if main.drive else 1.0
    out = lab.held(job["midi"], cell, seconds=1.2, turb=main.turb, drive=x, **job["set"])
    i0 = int(0.4 * FS_SIM)
    y = signal.resample_poly(out["radiated"][i0:], tone.FS, int(FS_SIM))
    d = tone.held(y, job["midi"]) or {}
    return {"midi": job["midi"], "name": job["name"], "x": x, "noise_db": d.get("noise_db")}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--notes", type=int, nargs="*", default=[62, 65, 69, 74, 76, 79, 81, 83, 84, 86]
    )
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--flute", type=Path, default=None, help="a candidate flute's config")
    a = ap.parse_args()
    if a.flute:
        os.environ[fl.CONFIG_ENV] = str(a.flute.resolve())
        fl.main_flute.cache_clear()
    jobs = [{"midi": m, "name": k, "set": v} for m in a.notes for k, v in SETTINGS.items()]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(run, jobs))
    refs = {m: fn.reference(m) for m in a.notes}
    regs = {"C4-B4": (60, 71), "C5-F#5": (72, 78), "G5-D6": (79, 86)}
    table = []
    for k in SETTINGS:
        sub = [r for r in rows if r["name"] == k and r["noise_db"]]
        err = np.array([np.subtract(r["noise_db"], refs[r["midi"]]) for r in sub])
        by_reg = {
            g: err[[lo <= r["midi"] <= hi for r in sub]].mean(axis=0)
            for g, (lo, hi) in regs.items()
        }
        table.append((float(np.sqrt(np.mean(err[:, 1:] ** 2))), k, by_reg))
    print(
        "rms 1-16 kHz, dB; mean error per register (model - real), bands 0.2-1/1-2/2-4/4-8/8-16 kHz"
    )
    for rms, k, by_reg in sorted(table, key=lambda z: z[0]):
        print(
            f"{rms:5.2f}  {k:14s} " + "  ".join(f"{g} {np.round(v, 1)}" for g, v in by_reg.items())
        )
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "noise_strouhal.json").write_text(
        json.dumps(
            {
                "settings": SETTINGS,
                "rows": rows,
                "reference": {m: r.tolist() for m, r in refs.items()},
                "flute": str(fl.config_path()),
            },
            indent=0,
            default=float,
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
