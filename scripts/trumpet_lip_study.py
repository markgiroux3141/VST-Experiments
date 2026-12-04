"""Which lip makes a trumpet's cup (docs/TRUMPET_PLAN.md, TP2).

Each lip option on written C4 / G4 / C5 / G5, swept over the lips' tension ratio and the breath
(over = p_mouth / (K f), K = 7 Pa/Hz, F&T's professional); per note the cell whose radiated
h1-h8 is closest to Iowa mf among those that speak in tune (within 40 c). Prints and writes
reports/woodwind/trumpet/lip_study/<name>.json: per option the cup's h1-h6 and the radiated
h1-h8 of the chosen cells, the rms against Iowa, the open share, the lowest over that spoke.

    uv run --extra fast python scripts/trumpet_lip_study.py [--only NAME ...] [--workers 6]
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from varimu.woodwind import lips  # noqa: E402
from varimu.woodwind import trumpet_lab as lab  # noqa: E402
from varimu.woodwind.brass import hz  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "reports" / "woodwind" / "trumpet" / "lip_study"
NOTES = ("C4", "G4", "C5", "G5")
RATIOS = tuple(round(0.70 + 0.05 * k, 2) for k in range(8))
OVERS = (1.5, 2.5, 4.0, 6.0, 8.0)
MU = lab.GEO.lip_mu
H = 8

OPTIONS: dict[str, lips.Lip] = {
    "baseline": lips.Lip(mu=MU),
    "area1.5": lips.Lip(mu=MU, area_exp=1.5),
    "area1": lips.Lip(mu=MU, area_exp=1.0, smooth_m=0.0),
    "pressed0.2": lips.Lip(mu=MU, h_offset_m=-2e-4),
    "pressed0.4": lips.Lip(mu=MU, h_offset_m=-4e-4),
    "contact": lips.Lip(mu=MU, contact_k=4.0, contact_q=1.0),
    "pressed0.4_contact": lips.Lip(mu=MU, h_offset_m=-4e-4, contact_k=4.0, contact_q=1.0),
    "swept5": lips.Lip(mu=MU, swept_m=5e-3),
    "area1_pressed0.4": lips.Lip(mu=MU, area_exp=1.0, smooth_m=0.0, h_offset_m=-4e-4),
    # Bounded lips: tissue stiffening (F&T's ~1 mm) and a soft, heavily damped collision.
    "stiff1": lips.Lip(mu=MU, stiff_m=1e-3),
    "stiff0.5": lips.Lip(mu=MU, stiff_m=5e-4),
    "stiff1_contact": lips.Lip(mu=MU, stiff_m=1e-3, contact_k=10.0, contact_q=0.3),
    "stiff0.5_contact": lips.Lip(mu=MU, stiff_m=5e-4, contact_k=10.0, contact_q=0.3),
    "stiff0.5_contact_pressed": lips.Lip(
        mu=MU, stiff_m=5e-4, contact_k=10.0, contact_q=0.3, h_offset_m=-3e-4
    ),
    "stiff0.5_contact_area1": lips.Lip(
        mu=MU, stiff_m=5e-4, contact_k=10.0, contact_q=0.3, area_exp=1.0, smooth_m=0.0
    ),
}


def cell(args):
    name, note, ratio, over = args
    m = lab.written(note)
    held = lab.blow(OPTIONS[name], m, ratio, over * 7.0 * hz(m))
    return name, note, ratio, over, held


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    names = args.only or list(OPTIONS)
    real = lab.iowa("mf")
    jobs = [(nm, nt, r, o) for nm in names for nt in NOTES for r in RATIOS for o in OVERS]
    with ProcessPoolExecutor(args.workers) as ex:
        rows = list(ex.map(cell, jobs, chunksize=4))
    OUT.mkdir(parents=True, exist_ok=True)
    np.set_printoptions(precision=0, suppress=True, linewidth=200)
    summary = {}
    for nm in names:
        per = {}
        for nt in NOTES:
            m = lab.written(nt)
            target = real[m].harmonics_db[:H]
            best = None
            for name, note, ratio, over, h in rows:
                if name != nm or note != nt or not h.speaks or abs(h.cents) > 40:
                    continue
                err = float(np.sqrt(np.mean((h.rad.harmonics_db[:H] - target) ** 2)))
                if best is None or err < best[0]:
                    best = (err, ratio, over, h)
            spoke = [o for (n2, t2, _r, o, h) in rows if n2 == nm and t2 == nt and h.speaks]
            if best is None:
                per[nt] = {"speaks": False}
                continue
            err, ratio, over, h = best
            per[nt] = {
                "rad_rms_db": round(err, 2),
                "ratio": ratio,
                "over": over,
                "lowest_over": min(spoke) if spoke else None,
                "cents": round(h.cents, 1),
                "open_share": round(h.open_share, 2),
                "h_peak_mm": round(h.h_peak_mm, 2),
                "cup_rms_pa": round(h.cup_rms_pa),
                "cup_h1_6": h.cup.harmonics_db[:6].round(1).tolist(),
                "rad_h1_8": h.rad.harmonics_db[:H].round(1).tolist(),
                "iowa_h1_8": target.round(1).tolist(),
                "bands": h.rad.bands_db.round(1).tolist(),
                "iowa_bands": real[m].bands_db.round(1).tolist(),
            }
        ok = [v["rad_rms_db"] for v in per.values() if "rad_rms_db" in v]
        summary[nm] = {
            "mean_rad_rms_db": round(float(np.mean(ok)), 2) if ok else None,
            "notes": per,
        }
        (OUT / f"{nm}.json").write_text(json.dumps(summary[nm], indent=1))
        print(f"== {nm}: radiated h1-h8 rms vs Iowa mf, mean {summary[nm]['mean_rad_rms_db']} dB")
        for nt, v in per.items():
            if "rad_rms_db" not in v:
                print(f"  {nt}: never speaks")
                continue
            print(
                f"  {nt}: {v['rad_rms_db']:5.1f} dB  ratio {v['ratio']} over {v['over']} "
                f"(lowest {v['lowest_over']}) open {v['open_share']} peak {v['h_peak_mm']} mm "
                f"{v['cents']:+.0f} c"
            )
            print(f"      cup {np.array(v['cup_h1_6'])}  rad {np.array(v['rad_h1_8'])}")
    (OUT / "summary.json").write_text(
        json.dumps({k: v["mean_rad_rms_db"] for k, v in summary.items()}, indent=1)
    )


if __name__ == "__main__":
    main()
