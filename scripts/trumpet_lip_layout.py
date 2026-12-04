"""The lips' resonances laid out as measured on players (docs/TRUMPET_PLAN.md, "Soft playing"):
Newton, Campbell & Gilbert (JASA EL 123, 2008): a dominant outward-striking resonance well below
the played note (trombone pedal Bb1: 32 Hz against 58 Hz, 0.55x), a weaker inward-striking one
above it (74 Hz, 1.27x), human lips' Q ~1.4-1.6 (their Gazengel et al. citation; 10-20 % of
artificial lips' 8-10). The trumpet's lip (``trumpet_lab.LIP``) has both at one frequency just
under the note (``swing_ratio`` 1, the tension ratio ~0.95) and Q 3.

Per layout (the opening's resonance ``r`` x the note, the swing's ``s`` x the note, Q for both)
and note (written D4 / A4 / D5, concert C4 / G4 / C5), a breath sweep (x F&T's 7 Pa/Hz x f):
where it speaks first (the threshold), its pitch there and at 2.5x (re the note, cents), how the
pitch moves between them, whether the lips close, the radiated 4-8 kHz band (re the whole).
Targets (measured): Iowa's trumpet pp - mf +2 c, ff - mf +10 c (``reference.notes``, 32 notes);
soft notes' 4-8 kHz near Iowa pp's -49 dB and URMP's -48 to -54 (lips that don't close, Bromage
2007), mf's near Iowa mf's -29; thresholds near F&T's 7 Pa/Hz (1x).

    uv run --no-sync python scripts/trumpet_lip_layout.py [--quick]

-> reports/woodwind/trumpet/lip_layout/summary.json
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.woodwind import brass, lips  # noqa: E402
from varimu.woodwind import reference as ref  # noqa: E402
from varimu.woodwind import trumpet as tr  # noqa: E402
from varimu.woodwind import trumpet_lab as lab  # noqa: E402
from varimu.woodwind.air import Event  # noqa: E402
from varimu.woodwind.brass import FS_SIM, hz  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "trumpet" / "lip_layout"
NOTES = (60, 67, 72)
BREATHS = (0.5, 0.65, 0.8, 1.0, 1.3, 1.7, 2.5)


def held(lip: lips.Lip, m: int, ratio: float, over: float) -> dict:
    valves, _ = tr.note(lab.GEO, m)
    chart = brass.Chart(tr.N_VALVES, lambda _m: (valves, ratio * hz(m)), "layout")
    ctl = brass.perform(chart, [Event(0.01, m, True, 0.5), Event(3.0, m, False)], 1.5, ideal=True)
    ctl.mouth_pa = ctl.mouth_pa / ctl.mouth_pa.max() * over * 7.0 * hz(m)
    horn, net = lab.net_for()
    out = lips.simulate(horn, ctl, lip, net, nl=1.0, radiation=lab.RAD)
    a = int(0.9 * FS_SIM)
    h, cup, rad = out["h"][a:], out["mouthpiece"][a:], out["radiated"][a:]
    ac = cup - cup.mean()
    if not (np.all(np.isfinite(cup)) and np.sqrt(np.mean(ac**2)) > 100.0):
        return {"speaks": False}
    f = brass.pitch_hz(cup, FS_SIM, hz(m))
    if not np.isfinite(f) or abs(1200 * np.log2(f / hz(m))) > 300:
        return {"speaks": False}
    t = ref.tone(rad, FS_SIM, f)
    return {
        "speaks": True,
        "cents": round(float(1200 * np.log2(f / hz(m))), 1),
        "closed": round(float(np.mean(h <= 0)), 3),
        "band_4_8k_db": round(float(t.bands_db[2]), 1),
        "cup_db_spl": round(float(20 * np.log10(np.sqrt(np.mean(ac**2)) / 20e-6)), 1),
    }


def _cell(args):
    key, lip, m, ratio, over = args
    return key, m, over, held(lip, m, ratio, over)


def layouts(quick: bool) -> dict[str, tuple[lips.Lip, float]]:
    """name -> (lip, the opening's resonance re the note)."""
    out = {"now (table 0.95, s 1, Q 3)": (lab.LIP, 0.95)}
    rs = (1.1, 1.25) if quick else (1.0, 1.1, 1.2, 1.3)
    ss = (0.55,) if quick else (0.5, 0.55, 0.6)
    for q in (1.5, 3.0):
        for r in rs:
            for s in ss:
                lip = replace(lab.LIP, q=q, q_swing=q, swing_ratio=s / r)
                out[f"r {r} s {s} Q {q}"] = (lip, r)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    lay = layouts(a.quick)
    jobs = [(k, lip, m, r, o) for k, (lip, r) in lay.items() for m in NOTES for o in BREATHS]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_cell, jobs, chunksize=2))
    res = {}
    for k, (lip, r) in lay.items():
        per = {}
        for m in NOTES:
            cells = {o: c for kk, mm, o, c in rows if kk == k and mm == m}
            sp = [o for o in BREATHS if cells[o]["speaks"]]
            if not sp:
                per[m] = None
                continue
            lo, top = cells[sp[0]], cells.get(2.5, {"speaks": False})
            per[m] = {
                "threshold_x": sp[0],
                "cents_at_threshold": lo["cents"],
                "cents_at_2p5": top.get("cents"),
                "drift_c": round(top["cents"] - lo["cents"], 1) if top.get("speaks") else None,
                "closed_at_threshold": lo["closed"],
                "band_at_threshold_db": lo["band_4_8k_db"],
                "band_at_2p5_db": top.get("band_4_8k_db"),
                "cells": {str(o): cells[o] for o in BREATHS},
            }
        ok = [v for v in per.values() if v and v["drift_c"] is not None]
        res[k] = {
            "lip": asdict(lip),
            "ratio": r,
            "notes": {str(m): v for m, v in per.items()},
            "drift_c_mean": round(float(np.mean([v["drift_c"] for v in ok])), 1) if ok else None,
            "cents_2p5_rms": round(float(np.sqrt(np.mean([v["cents_at_2p5"] ** 2 for v in ok]))), 1)
            if ok
            else None,
        }
        parts = []
        for m, v in per.items():
            if not v:
                parts.append(f"{m}: silent")
                continue
            thr = f"thr {v['threshold_x']}x {v['cents_at_threshold']:+.0f}c"
            thr += f" cl{v['closed_at_threshold']:.2f} {v['band_at_threshold_db']:.0f}dB"
            parts.append(f"{m}: {thr} -> 2.5x {v['cents_at_2p5']}c {v['band_at_2p5_db']}dB")
        head = f"drift {res[k]['drift_c_mean']} c, pitch@2.5 rms {res[k]['cents_2p5_rms']}"
        print(f"{k:28s} {head} | {' | '.join(parts)}", flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
