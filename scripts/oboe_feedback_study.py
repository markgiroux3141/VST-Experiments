"""A player who listens (research, 2026-12-03; docs/WOODWIND_PLAN.md "A player who listens"): the
oboe's breaking low notes with and without ``feedback.LipListener`` (the player hears the staple's
pressure, reacts after a latency, moves only the lips' pressure). On the Python reference
(``double_reed.simulate(..., player=)``), so ~4x slower than real time.

Cases: the reed-law candidate's notes the user heard break (``law6``: D4 in a swell, D4 held at f,
C#4 held at mf) and the main oboe's D4 under a lip-pressure sweep (the sweep as a disturbance the
player has to ride). Each note judged as the whole-note audit judges it: frames more than 150 c
off after the first 60 ms, breaks, wobble.

    uv run --extra fast --extra listen python scripts/oboe_feedback_study.py [--only CASE ...]
        [--latency 0.06] [--tag NAME]
        -> reports/woodwind/oboe/feedback/<case>_<open|listening>.wav, results<_tag>.json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from varimu.invented import common  # noqa: E402
from varimu.woodwind import air  # noqa: E402
from varimu.woodwind import double_reed as dr  # noqa: E402
from varimu.woodwind import feedback as fb  # noqa: E402
from varimu.woodwind import oboe as ob  # noqa: E402
from varimu.woodwind import oboe_design as od  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "oboe" / "feedback"
LAW6 = ROOT / "reports" / "woodwind" / "oboe" / "reed_law" / "law6_config.json"
# case: (config or None for the main oboe, kind, note, dynamic velocity)
CASES = {
    "law6_D4_swell_mf": (LAW6, "swell", "D4", 2 / 3),
    "law6_D4_held_f": (LAW6, "held", "D4", 0.85),
    "law6_Cs4_held_mf": (LAW6, "held", "C#4", 2 / 3),
    "main_D4_lips_sweep": (None, "lips_sweep", "D4", 2 / 3),
}


def controls(case: str):
    cfg, kind, note, vel = CASES[case]
    if cfg:
        os.environ["VARIMU_OBOE"] = str(cfg)
    else:
        os.environ.pop("VARIMU_OBOE", None)
    import reed_phrases as rp

    geo = od.main_oboe()
    m = ob.midi_of(note)
    if kind == "swell":
        ev, notes, swells, seconds = rp.schedule("oboe", [[(note, 1.6, "w")]], vel)
        _g, ctl = rp.controls("oboe", ev, seconds, 1, swells)
        t0, t1 = notes[0][1], notes[0][2]
    elif kind == "held":
        t0, t1 = 0.15, 0.15 + 1.5
        ev = [dr.Event(t0, m, True, vel), dr.Event(t1, m, False)]
        seconds = t1 + 0.3
        ctl = od.perform(geo, ev, seconds, seed=1)
    else:  # the lips swept 7 -> 17 -> 7 kPa over 12 s
        t0, t1 = 0.02, 12.02
        ev = [dr.Event(t0, m, True, vel), dr.Event(t1, m, False)]
        seconds = t1 + 0.3
        ctl = od.perform(geo, ev, seconds, seed=1)
        t = np.arange(ctl.mouth_pa.size) / air.FS_SIM
        x = np.clip((t - 1.0) / 5.0, 0, 2)
        ctl.p_m_pa = 7000.0 + 10000.0 * np.where(x <= 1, x, 2 - x)
    return geo, ctl, m, t0, t1


def run(job) -> dict:
    case, listening, latency = job
    geo, ctl, m, t0, t1 = controls(case)
    player = None
    if listening:
        player = fb.LipListener(m, t_listen_s=t0 + 0.08, t_stop_s=t1, latency_s=latency)
    keep = dr.SMOOTH_S
    if geo.smooth_s is not None:
        dr.SMOOTH_S = geo.smooth_s
    try:
        out = dr.simulate(geo.bore(), ctl, geo.reed(), player=player)
    finally:
        dr.SMOOTH_S = keep
    fs2 = air.FS_SIM // 2
    mp = signal.resample_poly(out["mouthpiece"], 1, 2)
    t, f, _ = air.yin_track(
        mp, fs2, fmin=0.4 * air.hz(m), fmax=3.2 * air.hz(m), frame_s=0.02, hop_s=0.005
    )
    c = 1200 * np.log2(f / air.hz(m))
    # the body: after the attack, before the release, and sounding (within 25 dB of the note's peak)
    env = np.sqrt(np.convolve(mp * mp, np.ones(480) / 480, "same"))
    lv = np.interp(t, np.arange(mp.size) / fs2, env)
    body = (t > t0 + 0.06) & (t < t1)
    body &= lv > lv[body].max() * 10 ** (-25 / 20)
    cb = c[body]
    off = ~np.isfinite(cb) | (np.abs(np.nan_to_num(cb, nan=1e4)) > 150)
    res = {
        "case": case, "listening": listening, "latency_s": latency,
        "off_pct": round(100 * float(off.mean()), 1),
        "breaks": int(np.sum(np.diff(off.astype(int)) != 0)),
        "wobble_c": round(float(np.std(cb[~off])), 1) if (~off).sum() > 5 else None,
        "cents_median": round(float(np.median(cb[~off])), 1) if (~off).sum() > 5 else None,
    }  # fmt: skip
    if player is not None:
        fac = [x[3] for x in player.log]
        res["factor_range"] = [round(min(fac), 3), round(max(fac), 3)] if fac else None
        res["heard"] = {
            s: sum(x[1] == s for x in player.log) for s in ("note", "octave", "twelfth", "lost")
        }
    name = f"{case}_{'listening' if listening else 'open'}"
    y = signal.resample_poly(out["radiated"], 1, 2)
    common.finish("feedback", name, y, root=OUT.parent)
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--latency", type=float, default=0.06)
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    cases = a.only or list(CASES)
    jobs = [(c, lis, a.latency) for c in cases for lis in (False, True)]
    with Pool(min(8, len(jobs))) as p:
        res = p.map(run, jobs)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"results{'_' + a.tag if a.tag else ''}.json").write_text(
        json.dumps(res, indent=1), encoding="utf-8"
    )
    for r in res:
        print(
            f"{r['case']:22s} {'listening' if r['listening'] else 'open     '}: off {r['off_pct']:5.1f} %, "
            f"breaks {r['breaks']:2d}, wobble {r['wobble_c']} c, pitch {r['cents_median']} c"
            + (f", lips x {r['factor_range']}, heard {r['heard']}" if r["listening"] else "")
        )


if __name__ == "__main__":
    main()
