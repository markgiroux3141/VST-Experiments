"""The oboe's holes' viscous loss (docs/fable/HANDOFF_REEDS_ADOPT.md step 2; docs/WOODWIND_PLAN.md
"The reeds' fixes"): the main oboe's survey (every note held at pp / mf / ff: cents and
off-harmonic dB, ``oboe_design.survey``) without and with ``hole_viscous`` = 1, side by side.

    uv run --extra fast --extra listen python scripts/oboe_hole_loss_check.py [--factor 1.0]
        -> reports/woodwind/oboe/hole_loss/survey.json

The bench and the K. 314 bars run on the candidate through ``$VARIMU_OBOE_HOLE_VISCOUS``:
    VARIMU_OBOE_HOLE_VISCOUS=1 uv run ... scripts/reed_phrases.py --inst oboe --tag holevisc
    VARIMU_OBOE_HOLE_VISCOUS=1 uv run ... scripts/oboe_mozart_k314.py --dir mozart_k314_holevisc
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.woodwind import oboe_design as od  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "oboe" / "hole_loss"


def stats(s: dict) -> dict:
    out = {}
    for d, notes in s.items():
        c = [v["cents"] for v in notes.values() if v["cents"] is not None]
        off = [v["off_harmonic_db"] for v in notes.values() if v["off_harmonic_db"] is not None]
        out[d] = {
            "speak": len(c),
            "of": len(notes),
            "rms_c": round(float(np.sqrt(np.mean(np.square(c)))), 1),
            "mean_c": round(float(np.mean(c)), 1),
            "worst_off_db": round(float(max(off)), 1),
            "silent": [n for n, v in notes.items() if v["cents"] is None],
            "not_periodic": [
                n
                for n, v in notes.items()
                if v["off_harmonic_db"] is not None
                and v["off_harmonic_db"] > od.ACCEPT["periodic_ppff_db"]
            ],  # fmt: skip
        }
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--factor", type=float, default=1.0)
    args = ap.parse_args()
    geo = od.main_oboe()
    if geo.hole_viscous:
        raise SystemExit("unset VARIMU_OBOE_HOLE_VISCOUS: this compares the two itself")
    res = {"today": od.survey(geo), "hole_loss": od.survey(replace(geo, hole_viscous=args.factor))}
    OUT.mkdir(parents=True, exist_ok=True)
    summary = {k: stats(v) for k, v in res.items()}
    (OUT / "survey.json").write_text(
        json.dumps({"summary": summary, **res}, indent=1), encoding="utf-8"
    )
    for k, v in summary.items():
        for d, s in v.items():
            print(f"{k:10s} {d:3s} {s['speak']:2d}/{s['of']} speak, rms {s['rms_c']:5.1f} c, mean "
                  f"{s['mean_c']:+5.1f} c, worst off {s['worst_off_db']:+5.1f} dB, silent {s['silent']}, "  # noqa: E501
                  f"not periodic {s['not_periodic']}")  # fmt: skip
    print(f"{'note':5s} " + "  ".join(f"{d:>18s}" for d in ("pp", "mf", "ff")))
    for n in res["today"]["mf"]:
        cells = []
        for d in ("pp", "mf", "ff"):
            a, b = res["today"][d][n]["cents"], res["hole_loss"][d][n]["cents"]
            cells.append(
                f"{'-' if a is None else f'{a:+6.1f}'} -> {'-' if b is None else f'{b:+6.1f}'}"
            )
        print(f"{n:5s} " + "  ".join(f"{c:>18s}" for c in cells))


if __name__ == "__main__":
    main()
