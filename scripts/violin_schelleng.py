"""VN1: the model's Schelleng diagram against a real violin's (docs/VIOLIN_PLAN.md).

Schoonderwaldt, Guettler & Askenfelt (Acta Acustica 94, 2008; S08; an open copy at web:
https://knutsacoustics.com/files/schoonderwaldt-et-al.-empirical-schelleng.pdf), Table VII:
the open D (a Prim D, 1.29 g/m) on a violin bowed at 10 cm/s holds Helmholtz motion between
F_min = c_lower / beta^2 and F_max = c_upper / beta, c_lower 0.69 mN and c_upper 91 mN.

**The protocol matters.** S08's limits are where *established* Helmholtz motion survives:
each bow stroke (their Figure 1) starts with an attack the experimenter chose for a short
pre-Helmholtz transient, then moves the force smoothly to the target over T_trans (0.5-1 s)
and holds it (T_steady 0.65-4 s); Table VII's limits came from slow force ramps. ``s08``
(default) does that: an attack found per beta (``attack_force``), then the force moved to the
target over 0.5 s, held, the last 0.3 s classified. ``attack`` is the first session's: force
and speed rising together from rest to the target, i.e. which motion an attack at that force
falls into (in this model an attack's outcome is sensitive to 0.2 % of force, and multiple
slipping is stable inside the region too, so that measures something else).

Classification (``classify``, S08 section 2.6): a slip is the string moving back faster than
the bow moves forward; Helmholtz motion one slip a period at the period's interval; multiple
slipping more, regularly; raucous irregular.

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_schelleng.py [--workers 4]
        [--body Stoppani | provisional] [--torsion] [--protocol s08 | attack] [--name NAME]
        [--stop 1.032 [--finger-k N_PER_M] [--finger-w M]]   # S08 Table VII's stopped D

-> reports/violin/schelleng/[NAME/] (schelleng.png, summary.json)
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import math
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "violin" / "schelleng"
SPEED_M_S = 0.10
BETAS = (0.04, 0.06, 0.09, 0.13, 0.19)
FORCES_N = tuple(float(f) for f in np.geomspace(0.003, 4.0, 19))
SECONDS = 0.7  # the attack protocol
ATTACK_S = 0.05  # force and speed rising together (Guettler: full force first locks a double slip)
ATTACK_TEST_S = 0.4
T_ATTACK_S, T_TRANS_S, T_STEADY_S = 0.25, 0.5, 0.45  # S08's T_trans 0.5-1 s, T_steady 0.65-4 s
CLASSIFY_S = 0.3
C_UPPER_N, C_LOWER_N = 0.091, 0.00069  # S08 Table VII, violin D open, 10 cm/s
PRIM_D_RHO_L = 1.29e-3  # S08


def _grids(torsion: bool):
    from varimu.violin import violin as vn

    strings = list(vn.STRINGS)
    strings[1] = dataclasses.replace(strings[1], rho_l=PRIM_D_RHO_L, source="S08 Prim D")
    vn_strings = vn.STRINGS
    vn.STRINGS = tuple(strings)
    try:
        return vn.grids(), (vn.torsion_grids() if torsion else None)
    finally:
        vn.STRINGS = vn_strings


def _play(
    force_n: np.ndarray, beta: float, body: str, torsion: bool, ramp_s: float = 0.05
) -> np.ndarray:
    """The open D bowed at SPEED_M_S (reached with the force's first rise), the force a
    contour; returns the relative slip at the bow."""
    from varimu.violin import engine as en
    from varimu.violin import violin as vn

    if os.environ.get("VIOLIN_SET"):  # ``--set``: violin / thermal constants (violin_pitch's)
        import sys

        sys.path.insert(0, str(ROOT / "scripts"))
        from violin_pitch import apply_settings

        apply_settings(os.environ["VIOLIN_SET"].split())
    fs = en.FS_SIM
    n = force_n.size
    t = np.arange(n) / fs
    grids, tor = _grids(torsion)
    fsn = np.zeros((n, 4))
    fsn[:, 1] = force_n
    # S08 Table VI-VII's stopped D (``--stop``): the string stopped at the frequency ratio, the
    # vibrating length 1 / ratio of the open one, beta relative to it
    stop = float(os.environ.get("VIOLIN_STOP") or 0.0)
    length = vn.LENGTH_M / stop if stop else vn.LENGTH_M
    ctl = en.Controls(
        SPEED_M_S * np.clip(t / ramp_s, 0, 1),
        fsn,
        np.full(n, beta * length),
        np.full((n, 1), 1 if stop else -1),
        np.full((n, 1), length),
        np.full((n, 1), 1.0 if stop else 0.0),
    )
    rosin = float(os.environ.get("VIOLIN_ROSIN", ROSIN))
    if rosin:
        from varimu.violin import player

        ctl.rosin = player.rosin_noise(n, 1, rosin)
    b = vn.body(1, None if body == "provisional" else body)
    finger = vn.FINGER
    for key, field in (("VIOLIN_FINGER_K", "k_n_m"), ("VIOLIN_FINGER_W", "width_m")):
        if os.environ.get(key):
            finger = dataclasses.replace(finger, **{field: float(os.environ[key])})
    out = en.simulate(
        grids,
        b,
        vn.FRICTION,
        finger,
        vn.BOW_WIDTH_M,
        ctl,
        torsion=tor,
        bow_model=vn.bow_model(os.environ.get("VIOLIN_BOW") or vn.BOW, SPEED_M_S),
    )
    return out["slip"][:, 1]


ROSIN = 0.0  # the rosin noise's level in _play (player.rosin_noise), for the VN4 studies


def classify(dv: np.ndarray, beta: float) -> dict:
    """S08's classification (section 2.6): a slip is the string moving back faster than
    the bow moves forward (string velocity < -v_B: dv < -2 v_B); Helmholtz motion is one
    slip a period at the period's interval; multiple slipping more, regularly; raucous
    irregular intervals; 'decaying' none (the string ends stuck or the motion dies)."""
    from varimu.violin import engine as en
    from varimu.violin import violin as vn

    period = en.FS_SIM / vn.OPEN_HZ[1]
    slip = dv < -2 * SPEED_M_S
    starts = np.flatnonzero(np.diff(slip.astype(int)) == 1)
    per_period = starts.size / (dv.size / period)
    if starts.size < 3:
        return {"regime": "decaying", "slips_per_period": round(per_period, 3)}
    iv = np.diff(starts) / period
    regular_one = float(np.mean(np.abs(iv - 1) < 0.1))
    if abs(per_period - 1) < 0.05 and regular_one > 0.95:
        regime = "helmholtz"
    elif per_period > 1.05:
        # periodic multiple slipping repeats its intervals' pattern each period
        pattern = np.abs(np.diff(starts[:: max(int(round(per_period)), 1)]) / period - 1)
        regime = "multiple" if np.mean(pattern < 0.1) > 0.9 else "raucous"
    else:
        regime = "decaying" if per_period < 0.9 else "raucous"
    _ = beta
    return {
        "regime": regime,
        "slips_per_period": round(per_period, 3),
        "one_period_intervals": round(regular_one, 3),
    }


def attack_force(beta: float, body: str, torsion: bool) -> tuple[float, float] | None:
    """The experimenter's attack (S08 2.4: chosen for short pre-Helmholtz transients): the
    first (force, ramp time), forces across S08's region from its middle outwards, whose
    attack alone (force and speed rising together over the ramp) is in Helmholtz motion
    after ATTACK_TEST_S. Helmholtz motion is reached from rest only in patches of the model's
    (force, acceleration) plane (Guettler's diagram), so the search is wide."""
    from varimu.violin import engine as en

    lo, hi = C_LOWER_N / beta**2, min(C_UPPER_N / beta, 3.0)
    forces = np.geomspace(lo, hi, 13)
    mid = math.sqrt(lo * hi)
    forces = sorted(forces, key=lambda f: abs(math.log(f / mid)))
    n = int(ATTACK_TEST_S * en.FS_SIM)
    t = np.arange(n) / en.FS_SIM
    for ramp in (0.05, 0.02, 0.1, 0.01, 0.2):
        for f in forces:
            dv = _play(f * np.clip(t / ramp, 0, 1), beta, body, torsion, ramp)
            if classify(dv[int(0.15 * en.FS_SIM) :], beta)["regime"] == "helmholtz":
                return float(f), ramp
    return None


def run(beta: float, force: float, body: str, torsion: bool, protocol: str, f_att) -> dict:
    """One condition. ``attack``: force and speed rise together to the target from rest
    (the first session's: which motion an attack at that force falls into). ``s08``: S08's
    bow stroke (their Figure 1): the experimenter's attack, then the force moved smoothly to
    the target over T_TRANS_S, held T_STEADY_S, the last CLASSIFY_S classified (where
    established Helmholtz motion survives)."""
    from varimu.violin import engine as en

    fs = en.FS_SIM
    if protocol == "attack":
        n = int(SECONDS * fs)
        t = np.arange(n) / fs
        contour = force * np.clip(t / ATTACK_S, 0, 1)
    else:
        if f_att is None:
            return {"beta": beta, "force_n": force, "regime": "no attack"}
        f_att, ramp = f_att
        n = int((T_ATTACK_S + T_TRANS_S + T_STEADY_S) * fs)
        t = np.arange(n) / fs
        x = np.clip((t - T_ATTACK_S) / T_TRANS_S, 0, 1)
        w = 0.5 - 0.5 * np.cos(np.pi * x)
        contour = np.exp((1 - w) * math.log(f_att) + w * math.log(force))
        contour *= np.clip(t / ramp, 0, 1)
    dv = _play(contour, beta, body, torsion, ramp if protocol == "s08" else ATTACK_S)
    res = classify(dv[-int(CLASSIFY_S * fs) :], beta)
    return {"beta": beta, "force_n": force, **res}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--body", default="Stoppani")
    ap.add_argument("--torsion", action="store_true")
    ap.add_argument("--name", default="")
    ap.add_argument("--protocol", choices=("s08", "attack"), default="s08")
    ap.add_argument("--bow", default="point", help="violin.bow_model's kind (VN4)")
    ap.add_argument("--rosin", type=float, default=0.0, help="the rosin noise's level (VN4)")
    ap.add_argument("--stop", type=float, default=0.0, help="stopped at f / f_open (S08: 1.032)")
    ap.add_argument("--finger-k", type=float, default=0.0, help="the stop's stiffness (N/m)")
    ap.add_argument("--finger-w", type=float, default=0.0, help="the stop's width (m)")
    ap.add_argument("--set", nargs="*", default=[], help="NAME=VALUE / thermal.NAME=VALUE")
    args = ap.parse_args()
    os.environ["VIOLIN_SET"] = " ".join(args.set)
    os.environ["VIOLIN_STOP"] = str(args.stop or "")
    os.environ["VIOLIN_FINGER_K"] = str(args.finger_k or "")
    os.environ["VIOLIN_FINGER_W"] = str(args.finger_w or "")
    os.environ["VIOLIN_BOW"] = args.bow  # the workers read them (spawned: the environment)
    os.environ["VIOLIN_ROSIN"] = str(args.rosin)
    with ProcessPoolExecutor(args.workers) as ex:
        if args.protocol == "s08":
            att = dict(
                zip(
                    BETAS,
                    ex.map(
                        attack_force,
                        BETAS,
                        [args.body] * len(BETAS),
                        [args.torsion] * len(BETAS),
                    ),
                    strict=True,
                )
            )
            print("attack forces", att)
        else:
            att = dict.fromkeys(BETAS)
        jobs = [
            (b, f, args.body, args.torsion, args.protocol, att[b]) for b in BETAS for f in FORCES_N
        ]
        res = list(ex.map(run, *zip(*jobs, strict=True)))
    out = OUT / args.name if args.name else OUT
    out.mkdir(parents=True, exist_ok=True)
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
    ax.set_title(
        f"Open D at 10 cm/s ({args.body} body{', torsion' if args.torsion else ''}, "
        f"{args.protocol} protocol): "
        "the model against S08",
        fontsize=9,
    )
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(out / "schelleng.png", dpi=110)
    (out / "summary.json").write_text(
        json.dumps(
            {
                "body": args.body,
                "torsion": args.torsion,
                "protocol": args.protocol,
                "attack_forces_n": {str(k): v for k, v in att.items()},
                "runs": res,
                "limits": {str(k): v for k, v in limits.items()},
            },
            indent=1,
        )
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
