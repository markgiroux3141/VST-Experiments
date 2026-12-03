"""R1's demonstration (docs/fable/REEDS_FINDINGS.md): the oboe's low phrases of the phrase bench
(``scripts/reed_phrases.py``: ``low_tongued``, ``low_held``) on the main oboe and on a variant,
measured by the bench's own ``measure`` and rendered for listening.

The variant (a demonstration, not a tuned instrument: only A#3-D4 are meant to be judged):
- **the tube**: the design's upper-bore variables u[1], u[2] moved +0.8 (a slightly wider upper
  joint, within the design's +-8 %), which raises the bell notes' second resonance from 1.98 to
  2.02-2.03 x the first with the reed on (Colinot et al. 2021: a ratio a little over 2 favours the
  first register, exactly 2 or less the octave);
- **the reed** for A#3-D4 at every dynamic: resonance 2.8 kHz, Q 1.4 (12566 1/s: lips on the
  blades), beating pressure 11.5 kPa, so that no bore mode is linearly unstable at the breath and
  the note starts from the tongue's release, not from a high mode's slow instability;
- **the tongue**: the reed opens linearly over 2 ms as the tongue leaves.

    uv run --extra fast --extra listen python scripts/fable_reed_demo.py [--no-audio]
        -> reports/woodwind/fable/r1/ (<phrase>_<dyn>_<main|variant>.wav, demo_measures.json)
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import replace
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
from varimu.woodwind import double_reed as dr  # noqa: E402
from varimu.woodwind import oboe as ob  # noqa: E402
from varimu.woodwind import oboe_design as od  # noqa: E402
from varimu.woodwind.fable import reeds as fr  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "fable"
LOW = ("A#3", "B3", "C4", "C#4", "D4")
# design: chosen on scripts/fable_oboe_lowgrid.py's grid t7_refine (50 of 60 attacks ok).
VARIANT = {"du": {1: 0.8, 2: 0.8}, "hz": 2800.0, "damp": 12566.0, "pm": 11500.0, "smooth": 0.1,
           "open_ms": 2.0}  # fmt: skip
PHRASES = ("low_tongued", "low_held")


def variant_oboe():
    geo = od.main_oboe()
    u = np.asarray(json.loads(od.MAIN_CONFIG.read_text(encoding="utf-8"))["tube"]["u"], float)
    for i, dv in VARIANT["du"].items():
        u[i] = min(max(u[i] + dv, -1.0), 1.0)
    geo = od.from_vector(u, geo)
    low = {ob.midi_of(n) for n in LOW}

    def keep(rows):
        return tuple(r for r in rows if r[0] not in low)

    return replace(
        geo,
        slots=keep(geo.slots) + tuple((m, VARIANT["hz"], VARIANT["pm"]) for m in sorted(low)),
        lips=keep(geo.lips) + tuple((m, VARIANT["damp"], VARIANT["smooth"]) for m in sorted(low)),
        pp_slots=keep(geo.pp_slots), ff_slots=keep(geo.ff_slots), ff_lips=keep(geo.ff_lips),
        pp_lips=keep(geo.pp_lips), pp_breath=keep(geo.pp_breath),
    )  # fmt: skip


def render(job) -> dict:
    which, phrase, dyn, seed, audio = job
    _title, _listen, groups = rp.OBOE[phrase]
    ev, notes, _swells, seconds = rp.schedule("oboe", groups, rp.DYN["oboe"][dyn])
    geo = od.main_oboe() if which == "main" else variant_oboe()
    ctl = od.perform(geo, ev, seconds, seed=seed)
    if which == "variant":
        low = {ob.midi_of(n) for n in LOW}
        t = np.arange(ctl.tongue.size) / air.FS_SIM
        for m, t0, t1, _kind in notes:
            if m not in low:
                continue
            t_rel = t0 + dr.TONGUE_DELAY_S
            sel = (t >= t_rel) & (t < t1)
            share = np.clip((t[sel] - t_rel) / (VARIANT["open_ms"] * 1e-3), 1e-3, 1.0)
            ctl.tongue[sel] = np.minimum(1.0, (1 / share - 1) / dr.CONTACT_STIFFNESS)
    out = fr.run_double(geo, ctl)
    mp = signal.resample_poly(out["mouthpiece"], 1, 2)
    rows = rp.measure(mp, air.FS_SIM // 2, notes)
    for r in rows:
        r["note"] = ob.name_of(r["midi"])
    take = f"{phrase}_{dyn}_{which}" + (f"_s{seed}" if seed != 1 else "")
    if audio:
        common.finish("r1", take, signal.resample_poly(out["radiated"], 1, 2), root=OUT)
    return {"take": take, "which": which, "phrase": phrase, "dyn": dyn, "seed": seed, "notes": rows}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--no-audio", action="store_true")
    ap.add_argument("--seeds", type=int, nargs="*", default=[1, 2])
    args = ap.parse_args()
    jobs = [
        (w, p, d, s, (not args.no_audio) and s == args.seeds[0])
        for w in ("main", "variant") for p in PHRASES for d in rp.PHRASE_DYNS["oboe"]
        for s in args.seeds
    ]  # fmt: skip
    with Pool(6) as pool:
        res = pool.map(render, jobs)
    (OUT / "r1").mkdir(parents=True, exist_ok=True)
    (OUT / "r1" / "demo_measures.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    low = set(LOW)
    for w in ("main", "variant"):
        for p in PHRASES:
            for d in rp.PHRASE_DYNS["oboe"]:
                rows = [n for r in res if (r["which"], r["phrase"], r["dyn"]) == (w, p, d)
                        for n in r["notes"] if n["note"] in low]  # fmt: skip
                ok = [n for n in rows if n["result"] == "ok"]
                wrong = [n for n in rows if n["result"] == "wrong"]
                st = [n["settle_ms"] for n in rows if math.isfinite(n.get("settle_ms", math.nan))]
                per = {}
                for n in rows:
                    per.setdefault(n["note"], []).append(n)
                txt = "  ".join(
                    f"{k} {sum(x['result'] == 'ok' for x in v)}/{len(v)}" for k, v in per.items()
                )
                print(
                    f"{w:8s} {p:12s} {d:3s} A#3-D4: {len(ok):2d}/{len(rows):2d} ok, {len(wrong):2d} wrong, "
                    f"settle median {np.median(st) if st else math.nan:5.1f} ms | {txt}"
                )


if __name__ == "__main__":
    main()
