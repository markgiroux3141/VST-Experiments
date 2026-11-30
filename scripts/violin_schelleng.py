"""VN1: the model's Schelleng diagram against a real violin's (docs/VIOLIN_PLAN.md).

Schoonderwaldt, Guettler & Askenfelt (Acta Acustica 94, 2008), Table VII: on a violin's open
D (a Prim D, 1.29 g/m) bowed at 10 cm/s, Helmholtz motion held between F_min = c_lower /
beta^2 and F_max = c_upper / beta, c_lower 0.69 mN and c_upper 91 mN. Here the open D of the
model's violin (with S08's string in place of D1's), bowed steadily at 10 cm/s over a grid
of beta and force, the force and the speed rising together over 50 ms (full force from the
first sample and then the speed locks a double slip in: Guettler's attack, not the limit). A
run's last 0.2 s is Helmholtz when it has one main slip a period (an episode reaching 30 %
of the Helmholtz slip speed v (1 - beta) / beta; small secondary slips ride on real
Helmholtz motion too) and the bridge force repeats period to period (correlation >= 0.95);
multiple slipping with more main slips; raucous when it doesn't repeat.

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_schelleng.py [--workers 4]

-> reports/violin/schelleng/ (schelleng.png, summary.json)
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "violin" / "schelleng"
SPEED_M_S = 0.10
BETAS = (0.04, 0.06, 0.09, 0.13, 0.19)
FORCES_N = tuple(float(f) for f in np.geomspace(0.003, 4.0, 19))
SECONDS = 0.7
C_UPPER_N, C_LOWER_N = 0.091, 0.00069  # S08 Table VII, violin D open, 10 cm/s
PRIM_D_RHO_L = 1.29e-3  # S08


def run(beta: float, force: float) -> dict:
    from varimu.violin import engine as en
    from varimu.violin import violin as vn

    fs = en.FS_SIM
    strings = list(vn.STRINGS)
    strings[1] = dataclasses.replace(strings[1], rho_l=PRIM_D_RHO_L, source="S08 Prim D")
    vn_strings = vn.STRINGS
    vn.STRINGS = tuple(strings)
    try:
        grids = vn.grids()
    finally:
        vn.STRINGS = vn_strings
    n = int(SECONDS * fs)
    t = np.arange(n) / fs
    fsn = np.zeros((n, 4))
    fsn[:, 1] = force * np.clip(t / 0.05, 0, 1)  # force and speed rise together (Guettler)
    ctl = en.Controls(
        SPEED_M_S * np.clip(t / 0.05, 0, 1),
        fsn,
        np.full(n, beta * vn.LENGTH_M),
        np.full((n, 1), -1),
        np.zeros((n, 1)),
        np.zeros((n, 1)),
    )
    out = en.simulate(grids, vn.body(1), vn.FRICTION, vn.FINGER, vn.BOW_WIDTH_M, ctl)

    i0 = int((SECONDS - 0.2) * fs)
    dv = out["slip"][i0:, 1]
    f0 = vn.OPEN_HZ[1]
    period = int(round(fs / f0))
    # main slips: episodes reaching 30 % of the Helmholtz slip speed v (1 - beta) / beta
    main = 0.3 * SPEED_M_S * (1 - beta) / beta
    moving = np.abs(dv) > 1e-6
    edges = np.flatnonzero(np.diff(np.concatenate([[0], moving.astype(int), [0]])))
    peaks = [np.abs(dv[a:b]).max() for a, b in zip(edges[::2], edges[1::2], strict=True)]
    per_period = sum(p > main for p in peaks) / (dv.size / period)
    # periodicity: the bridge force's correlation between consecutive periods
    x = out["bridge_n"][i0:]
    a_, b_ = x[:-period], x[period:]
    corr = float(np.dot(a_, b_) / max(np.sqrt(np.dot(a_, a_) * np.dot(b_, b_)), 1e-30))
    if not moving.any():
        regime = "stuck"
    elif corr < 0.95:
        regime = "raucous" if per_period >= 0.9 else "decaying"
    elif abs(per_period - 1) < 0.05:
        regime = "helmholtz"
    elif per_period > 1.05:
        regime = "multiple"
    else:
        regime = "decaying"
    steady = corr
    return {
        "beta": beta,
        "force_n": force,
        "regime": regime,
        "slips_per_period": round(per_period, 3),
        "period_corr": round(steady, 4),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    jobs = [(b, f) for b in BETAS for f in FORCES_N]
    with ProcessPoolExecutor(args.workers) as ex:
        res = list(ex.map(run, *zip(*jobs, strict=True)))
    OUT.mkdir(parents=True, exist_ok=True)
    limits = {}
    for b in BETAS:
        ok = [r["force_n"] for r in res if r["beta"] == b and r["regime"] == "helmholtz"]
        limits[b] = {
            "model_min_n": min(ok) if ok else None,
            "model_max_n": max(ok) if ok else None,
            "s08_min_n": C_LOWER_N / b**2,
            "s08_max_n": C_UPPER_N / b,
        }
    for b, lim in limits.items():
        print(b, {k: (round(v, 4) if v else v) for k, v in lim.items()})
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(7, 5))
    colours = {
        "helmholtz": "tab:green",
        "multiple": "tab:blue",
        "raucous": "tab:red",
        "decaying": "tab:orange",
    }
    for r in res:
        ax.scatter(r["beta"], r["force_n"], c=colours.get(r["regime"], "grey"), s=30)
    bb = np.geomspace(0.03, 0.25, 50)
    ax.plot(bb, C_UPPER_N / bb, "r--", label="S08 F_max (violin D, 10 cm/s)")
    ax.plot(bb, C_LOWER_N / bb**2, "b--", label="S08 F_min")
    for k, c in colours.items():
        ax.scatter([], [], c=c, label=f"model: {k}")
    ax.scatter([], [], c="grey", label="model: other")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("beta (bow-bridge distance / string length)")
    ax.set_ylabel("bow force (N)")
    ax.set_title("Open D at 10 cm/s: the model against Schoonderwaldt et al. 2008")
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(OUT / "schelleng.png", dpi=110)
    (OUT / "summary.json").write_text(
        json.dumps({"runs": res, "limits": {str(k): v for k, v in limits.items()}}, indent=1)
    )
    print(
        "lower: model c_lower per beta",
        [round((v["model_min_n"] or math.nan) * b**2 * 1e3, 2) for b, v in limits.items()],
        "mN (S08 0.69)",
    )
    print(
        "upper: model c_upper per beta",
        [round((v["model_max_n"] or math.nan) * b * 1e3, 1) for b, v in limits.items()],
        "mN (S08 91)",
    )


if __name__ == "__main__":
    main()
