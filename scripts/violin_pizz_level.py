"""Pizzicato's level against arco's (docs/VIOLIN_PLAN.md "The takes' pizzicato pull"): the
Philharmonia violinist's pizz-normal notes against his own arco-normal notes at the same pitch and
dynamic (one player, one room: the pizz's peak over the arco's sustained level, 20 ms windows), and
the model's plucked notes at the dynamic's velocity against its bowed ones, the pull by the force
law (``player.PIZZ_FORCE`` with the strings' tensions) or the takes' fixed 4 mm (no tensions).

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_pizz_level.py [--workers 6]

-> reports/violin/pizz/level.json
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "violin" / "pizz"
sys.path.insert(0, str(ROOT / "scripts"))
DYN_VEL = {"piano": 0.3, "mezzo-piano": 0.4, "mezzo-forte": 0.5, "forte": 0.7}


def _levels(x: np.ndarray, fs: float) -> tuple[float, float]:
    """(peak, sustained median) in dB, 20 ms windows."""
    from varimu.violin import philharmonia as ph

    t, db = ph.envelope_db(x, fs, win_s=0.02)
    sl = ph.active(t, db)
    sus = float(np.median(db[sl])) if sl.stop - sl.start > 50 else float("nan")
    return float(db.max()), sus


def reference() -> list[dict]:
    from varimu.violin import philharmonia as ph

    arco = {}
    for s in ph.samples("arco-normal"):
        if s.length in ("1", "15"):
            arco.setdefault((s.midi, s.dynamic), []).append(s)
    rows = []
    for s in ph.samples("pizz-normal"):
        if (s.midi, s.dynamic) not in arco:
            continue
        x, fs = ph.load(s)
        pk, _ = _levels(x, fs)
        sus = [_levels(*ph.load(a))[1] for a in arco[(s.midi, s.dynamic)]]
        sus = [v for v in sus if np.isfinite(v)]
        if sus:
            rows.append(
                {
                    "midi": s.midi,
                    "dynamic": s.dynamic,
                    "pizz_peak_re_arco_db": pk - float(np.median(sus)),
                }
            )
    return rows


def _model(job) -> dict:
    m, dyn, kind = job
    from varimu.violin import engine as en
    from varimu.violin import player
    from varimu.violin import violin as vn
    from varimu.woodwind.air import Event

    vel = DYN_VEL[dyn]
    t0, t1 = 0.3, 1.5
    kw = {}
    if kind != "arco":
        kw["pizz"] = [(0.0, 3.0)]
    if kind != "pizz_4mm":
        kw["tensions_n"] = tuple(vn.tensions_n())
    ev = [Event(t0, m, True, vel), Event(t1, m, False)]
    ctl, _plan = player.perform(
        ev, t1 + 0.5, (vn.LENGTH_M,) * 4, seed=1, natural=True, vibrato=False, **kw
    )
    x = vn.simulate(ctl)["radiated"]
    pk, sus = _levels(x[int(0.2 * en.FS_SIM) :], en.FS_SIM)
    return {"midi": m, "dynamic": dyn, "kind": kind, "peak_db": pk, "sustained_db": sus}


def model(workers: int, ref: list[dict]) -> list[dict]:
    pairs = sorted(
        {(r["midi"], r["dynamic"]) for r in ref if r["dynamic"] in DYN_VEL and r["midi"] <= 88}
    )
    jobs = [(m, d, k) for m, d in pairs for k in ("arco", "pizz_law", "pizz_4mm")]
    with ProcessPoolExecutor(workers) as ex:
        res = list(ex.map(_model, jobs))
    rows = []
    for m, d in pairs:
        r = {x["kind"]: x for x in res if x["midi"] == m and x["dynamic"] == d}
        sus = r["arco"]["sustained_db"]
        rows.append(
            {
                "midi": m,
                "dynamic": d,
                "law_re_arco_db": round(r["pizz_law"]["peak_db"] - sus, 2),
                "fixed_4mm_re_arco_db": round(r["pizz_4mm"]["peak_db"] - sus, 2),
            }
        )
    return rows


def _q(v) -> list:
    v = [a for a in v if np.isfinite(a)]
    return [round(float(a), 1) for a in np.percentile(v, (25, 50, 75))] + [len(v)] if v else []


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    ref = reference()
    mod = model(args.workers, ref)
    res = {"reference": ref, "model": mod, "summary": {}}
    for d in DYN_VEL:
        res["summary"][d] = {
            "violinist": _q([r["pizz_peak_re_arco_db"] for r in ref if r["dynamic"] == d]),
            "law": _q([r["law_re_arco_db"] for r in mod if r["dynamic"] == d]),
            "fixed_4mm": _q([r["fixed_4mm_re_arco_db"] for r in mod if r["dynamic"] == d]),
        }
    res["summary"]["all"] = {
        "violinist": _q([r["pizz_peak_re_arco_db"] for r in ref]),
        "law": _q([r["law_re_arco_db"] for r in mod]),
        "fixed_4mm": _q([r["fixed_4mm_re_arco_db"] for r in mod]),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "level.json").write_bytes(json.dumps(res, indent=1).encode("utf-8"))
    print(json.dumps(res["summary"], indent=1))


if __name__ == "__main__":
    main()
