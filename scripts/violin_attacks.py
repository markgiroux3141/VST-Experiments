"""VN1: how often an attack from rest reaches Helmholtz motion (docs/VIOLIN_PLAN.md, "VN1").

S08's limits are where established Helmholtz motion survives (scripts/violin_schelleng.py);
a player starts every note from rest. Here, at one bow-bridge distance on the open D (S08's
Prim D, 10 cm/s), a grid of attacks: force across S08's region x the time over which force
and speed rise together x three tiny jitters of the force (+-0.2 %: the attack's outcome is
sensitive to them, so one run per cell says little). The share that ends in Helmholtz
motion is the model's playability from rest (Guettler's attack diagram, coarsely).

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_attacks.py [--beta 0.09] [--torsion]
        [--body Stoppani] [--workers 6]

-> reports/violin/attacks/<name>.json
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import violin_schelleng as vs

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "violin" / "attacks"
RAMPS_S = (0.01, 0.02, 0.05, 0.1, 0.2)
JITTER = (0.998, 1.0, 1.002)
SECONDS = 0.5


def one(beta: float, force: float, ramp: float, body: str, torsion: bool) -> str:
    from varimu.violin import engine as en

    n = int(SECONDS * en.FS_SIM)
    t = np.arange(n) / en.FS_SIM
    dv = vs._play(force * np.clip(t / ramp, 0, 1), beta, body, torsion, ramp)
    return vs.classify(dv[-int(0.2 * en.FS_SIM) :], beta)["regime"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--beta", type=float, default=0.09)
    ap.add_argument("--body", default="Stoppani")
    ap.add_argument("--torsion", action="store_true")
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    lo, hi = vs.C_LOWER_N / args.beta**2, min(vs.C_UPPER_N / args.beta, 3.0)
    forces = np.geomspace(lo * 1.2, hi / 1.2, 8)
    jobs = [(f * j, r) for f in forces for r in RAMPS_S for j in JITTER]
    with ProcessPoolExecutor(args.workers) as ex:
        res = list(
            ex.map(
                one,
                [args.beta] * len(jobs),
                [f for f, _ in jobs],
                [r for _, r in jobs],
                [args.body] * len(jobs),
                [args.torsion] * len(jobs),
            )
        )
    grid = {}
    for (f, r), reg in zip(jobs, res, strict=True):
        grid.setdefault(f"{r}", []).append({"force_n": round(float(f), 4), "regime": reg})
    share = float(np.mean([r == "helmholtz" for r in res]))
    by_ramp = {r: float(np.mean([x["regime"] == "helmholtz" for x in v])) for r, v in grid.items()}
    OUT.mkdir(parents=True, exist_ok=True)
    name = f"{args.body.lower()}_beta{args.beta:g}{'_torsion' if args.torsion else ''}"
    (OUT / f"{name}.json").write_text(
        json.dumps(
            {
                "beta": args.beta,
                "body": args.body,
                "torsion": args.torsion,
                "helmholtz_share": share,
                "by_ramp_s": by_ramp,
                "runs": grid,
            },
            indent=1,
        )
        + "\n",
        newline="\n",
    )
    print(
        name,
        "Helmholtz share",
        round(share, 3),
        "by ramp",
        {k: round(v, 2) for k, v in by_ramp.items()},
    )


if __name__ == "__main__":
    main()
