"""The clarinet's dynamic range on its current reed (docs/WOODWIND_PLAN.md "Loudness" and "The
reeds' fixes"): every note tongued from silence at pp / p / mf / ff (velocities 0 / 0.12 / 0.25 /
0.85, ``ideal`` fingers, seeds 1 and 2), its radiated level over 0.45 s .. the end, whether it
speaks (``oboe.sounding``) and its pitch. Prints mf - pp and ff - mf medians (Iowa: 10.9 / 2.1 dB).

    uv run --extra fast --extra listen python
        scripts/clarinet_loudness_check.py [--tag NAME]
        -> reports/woodwind/loudness/clarinet_check_<tag>.json
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.woodwind import air  # noqa: E402
from varimu.woodwind import clarinet as cl  # noqa: E402
from varimu.woodwind import oboe as ob  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "loudness"
DYNS = {"pp": 0.0, "p": 0.12, "mf": 0.25, "ff": 0.85}
SECONDS = 1.1


def one(job) -> dict:
    m, dyn, seed = job
    geo = cl.tune(verbose=False)
    ev = [air.Event(0.02, m, True, DYNS[dyn]), air.Event(SECONDS, m, False)]
    out = cl.simulate(geo, cl.perform(ev, SECONDS + 0.05, seed=seed, ideal=True))
    fs = air.FS_SIM
    rad = out["radiated"][int(0.45 * fs) : int((SECONDS - 0.02) * fs)]
    spl = float(20 * np.log10(max(np.sqrt(np.mean(rad**2)), 1e-9) / 2e-5))
    f = ob.sounding({"mouthpiece": out["mouthpiece"]}, m, 0.45, SECONDS - 0.02, 50.0)
    row = {"midi": m, "note": cl.name_of(m + cl.WRITTEN_SHIFT), "dyn": dyn, "seed": seed,
           "spl_db": round(spl, 2), "ok": bool(np.isfinite(f))}  # fmt: skip
    if row["ok"]:
        row["cents"] = round(1200 * math.log2(f / air.hz(m)), 1)
    return row


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--tag", default="main")
    ap.add_argument("--workers", type=int, default=12)
    args = ap.parse_args()
    cl.tune(verbose=False)
    notes = [m for m in cl.NOTES if cl.fingering(m) is not None]
    jobs = [(m, d, s) for m in notes for d in DYNS for s in (1, 2)]
    with Pool(args.workers) as p:
        rows = p.map(one, jobs)
    OUT.mkdir(parents=True, exist_ok=True)
    lv = {}
    for r in rows:
        if r["ok"]:
            lv.setdefault((r["midi"], r["dyn"]), []).append(r["spl_db"])
    speak_all = [m for m in notes if all((m, d) in lv and len(lv[(m, d)]) == 2 for d in DYNS)]
    mean = {k: float(np.mean(v)) for k, v in lv.items()}
    mf_pp = [mean[(m, "mf")] - mean[(m, "pp")] for m in speak_all]
    ff_mf = [mean[(m, "ff")] - mean[(m, "mf")] for m in speak_all]
    pp_c = [r["cents"] for r in rows if r["ok"] and r["dyn"] == "pp"]
    mf_c = [r["cents"] for r in rows if r["ok"] and r["dyn"] == "mf"]
    summary = {
        "reed": [cl.REED_F_HZ, cl.REED_DAMPING_S, cl.ATTACK_OVER],
        "notes": len(notes), "speak_every_dynamic": len(speak_all),
        "silent": sorted({r["note"] + " " + r["dyn"] for r in rows if not r["ok"]}),
        "mf_minus_pp_db": round(float(np.median(mf_pp)), 2),
        "ff_minus_mf_db": round(float(np.median(ff_mf)), 2),
        "pp_cents_median": round(float(np.median(pp_c)), 1),
        "mf_cents_median": round(float(np.median(mf_c)), 1),
        "mf_cents_rms": round(float(np.sqrt(np.mean(np.square(mf_c)))), 1),
    }  # fmt: skip
    path = OUT / f"clarinet_check_{args.tag}.json"
    path.write_text(json.dumps({"summary": summary, "rows": rows}, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
