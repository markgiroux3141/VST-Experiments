"""R2's demonstration (docs/fable/REEDS_FINDINGS.md): the oboe's second-register phrases of the
phrase bench (``mid_tongued_scale``, ``octave_slurs``) and, as a control, its low ones, on the main
oboe as it is and with **the viscous loss of the open holes' chimneys** (``air.HOLE_VISCOUS``'s
boundary-layer resistance, factor 1: the wide-tube theory the clarinet already has; the Rust
engine's tube takes it, ``fable.reeds.run_double(hole_viscous=1)``). Nothing else changes: the same
tube, reed and embouchures, so the pitch column says what a retune would have to absorb.

    uv run --extra fast --extra listen python scripts/fable_oboe_holevisc_demo.py [--no-audio]
        -> reports/woodwind/fable/r2/ (<phrase>_<dyn>_<main|holevisc>.wav, demo_measures.json)
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import reed_phrases as rp  # noqa: E402

from varimu.invented import common  # noqa: E402
from varimu.woodwind import air  # noqa: E402
from varimu.woodwind import oboe as ob  # noqa: E402
from varimu.woodwind.fable import reeds as fr  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "fable"
PHRASES = ("mid_tongued_scale", "octave_slurs", "low_tongued", "low_slurred_chromatic")
AUDIO = ("mid_tongued_scale", "octave_slurs")


def render(job) -> dict:
    which, phrase, dyn, seed, audio = job
    _t, _l, groups = rp.OBOE[phrase]
    ev, notes, swells, seconds = rp.schedule("oboe", groups, rp.DYN["oboe"][dyn])
    geo, ctl = rp.controls("oboe", ev, seconds, seed, swells)
    out = fr.run_double(geo, ctl, hole_viscous=1.0 if which == "holevisc" else 0.0)
    mp = signal.resample_poly(out["mouthpiece"], 1, 2)
    rows = rp.measure(mp, air.FS_SIM // 2, notes)
    for r in rows:
        r["note"] = ob.name_of(r["midi"])
    if audio:
        common.finish(
            "r2", f"{phrase}_{dyn}_{which}", signal.resample_poly(out["radiated"], 1, 2), root=OUT
        )
    return {"which": which, "phrase": phrase, "dyn": dyn, "seed": seed, "notes": rows}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--no-audio", action="store_true")
    args = ap.parse_args()
    jobs = [
        (w, p, d, s, (not args.no_audio) and s == 1 and p in AUDIO)
        for w in ("main", "holevisc") for p in PHRASES for d in rp.PHRASE_DYNS["oboe"] for s in (1, 2)
    ]  # fmt: skip
    with Pool(6) as pool:
        res = pool.map(render, jobs)
    (OUT / "r2").mkdir(parents=True, exist_ok=True)
    (OUT / "r2" / "demo_measures.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    for p in PHRASES:
        for d in rp.PHRASE_DYNS["oboe"]:
            txt = []
            for w in ("main", "holevisc"):
                rows = [
                    n
                    for r in res
                    if (r["which"], r["phrase"], r["dyn"]) == (w, p, d)
                    for n in r["notes"]
                ]
                ok = sum(n["result"] == "ok" for n in rows)
                wrong = sum(n["result"] in ("wrong", "silent") for n in rows)
                st = [n["settle_ms"] for n in rows if math.isfinite(n.get("settle_ms", math.nan))]
                wms = sum(n.get("wrong_ms", 0) for n in rows)
                cs = [n["cents"] for n in rows if n["result"] in ("ok", "late")]
                txt.append(
                    f"{w}: {ok:2d}/{len(rows):2d} ok, {wrong:2d} wrong, settle {np.median(st):4.0f} "
                    f"(worst {max(st):4.0f}) ms, {wms:4d} ms in wrong regimes, {np.mean(cs):+5.1f} c"
                )
            print(f"{p:22s} {d:3s} " + " | ".join(txt))
    bad = {}
    for r in res:
        for n in r["notes"]:
            if n["result"] != "ok":
                bad.setdefault((r["which"], r["phrase"]), []).append(f"{n['note']}@{r['dyn']}")
    for k, v in sorted(bad.items()):
        print(f"  not ok, {k[0]} {k[1]}: " + " ".join(sorted(v)))


if __name__ == "__main__":
    main()
