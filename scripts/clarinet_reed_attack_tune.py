"""The clarinet's damped reed and the attack's breath overshoot tuned together on the phrase bench
(docs/fable/HANDOFF_REEDS_ADOPT.md step 1; docs/WOODWIND_PLAN.md "The damped reed and the attack").

Per setting (reed Hz, damping 1/s, overshoot, hold s, fall s; ``clarinet.use_reed``): the whole
bench (``reed_phrases.py``'s ten clarinet phrases, p and mf, finger seeds 1 and 2: 456 notes) on
its own measures, and per tongued note
- ``t10_ms``: key to the fundamental within 10 dB of its steady level (Fable's measure,
  ``fable_clarinet_attack_demo.t10``);
- ``hf_db``: the radiated sound above 5 kHz in the 25 ms after the tongue leaves, re its level in
  the note's steady part (the pop check: today about -10 dB; Fable's 0.5 ms release +5 to +10).

The geometry is fixed for a search (``--mp`` mm, default today's tuning) so that settings compare
on one tube; ``--retune`` tunes it for the last setting first (``clarinet.tune``, cached).

    uv run --extra fast --extra listen python scripts/clarinet_reed_attack_tune.py --name NAME
        --set F:G:OVER[:HOLD:FALL] ... [--seeds 1 2] [--retune] [--audio] [--workers 12]
        -> reports/woodwind/clarinet/reed_attack/<NAME>.json (+ <NAME>/<phrase>_<dyn>.wav)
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

import fable_clarinet_attack_demo as demo  # noqa: E402
import reed_phrases as rp  # noqa: E402

from varimu.invented import common  # noqa: E402
from varimu.woodwind import air  # noqa: E402
from varimu.woodwind import clarinet as cl  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "clarinet" / "reed_attack"
HF_HZ = 5000.0
HF_WIN_S = 0.025


def hf_db(y: np.ndarray, fs: float, t_rel: float, t1: float) -> float:
    """The level above HF_HZ in HF_WIN_S after t_rel re the note's last 40 % (dB)."""
    sos = signal.butter(4, HF_HZ / (fs / 2), "high", output="sos")
    h = signal.sosfiltfilt(sos, y)
    i0, i1 = int(t_rel * fs), int((t_rel + HF_WIN_S) * fs)
    j1 = int(t1 * fs)
    j0 = int((t_rel + 0.6 * (t1 - t_rel)) * fs)
    if j1 - j0 < 64 or i1 > j1:
        return float("nan")
    burst = float(np.sqrt(np.mean(h[i0:i1] ** 2)))
    steady = float(np.sqrt(np.mean(h[j0:j1] ** 2)))
    return 20 * math.log10(max(burst, 1e-30) / max(steady, 1e-30))


def render(job) -> dict:
    reed, mp_m, phrase, dyn, seed, audio_dir = job
    cl.use_reed(reed)
    _t, _l, groups = rp.CLARINET[phrase]
    ev, notes, swells, seconds = rp.schedule("clarinet", groups, rp.DYN["clarinet"][dyn])
    geo = cl.Geometry(mp_m)
    ctl = cl.perform(ev, seconds, seed=seed)
    if swells:
        from varimu.woodwind import dynamics as dy
        from varimu.woodwind import loudness

        shaped = [dy.curve(t0, t1, m, 0.0, marks=f"<>{round(100 * v)}") for m, t0, t1, v in swells]
        ctl = dy.apply(ctl, shaped, loudness.clarinet_breath_pa, None, air.LEGATO_BREATH_S)
    out = cl.simulate(geo, ctl)
    fs2 = air.FS_SIM // 2
    mp = signal.resample_poly(out["mouthpiece"], 1, 2)
    rad = signal.resample_poly(out["radiated"], 1, 2)
    rows = rp.measure(mp, fs2, notes)
    onsets = set(round(t, 6) for t in cl.tongued_onsets(ev))
    for r, (m, t0, t1, _k) in zip(rows, notes, strict=True):
        r["note"] = cl.name_of(m + cl.WRITTEN_SHIFT)
        r["tongued"] = round(t0, 6) in onsets
        if r["tongued"] and r.get("result") in ("ok", "late"):
            r["t10_ms"] = demo.t10(mp, fs2, m, r["cents"], t0, t1)
            r["hf_db"] = round(hf_db(rad, fs2, t0 + air.TONGUE_DELAY_S, t1), 2)
    if audio_dir:
        common.finish(audio_dir, f"{phrase}_{dyn}", rad, root=OUT)
    return {"reed": list(reed), "phrase": phrase, "dyn": dyn, "seed": seed, "notes": rows}


def summary(res: list[dict]) -> dict:
    rows = [n for r in res for n in r["notes"]]
    bds = [n for r in res if r["phrase"] == "break_down_slurred" for n in r["notes"]]
    clar = [
        n
        for r in res
        if r["phrase"] in ("clarion_tongued_scale", "clarion_tongued_repeats")
        for n in r["notes"]
        if n["tongued"]
    ]
    soft = [n for r in res if r["phrase"] == "soft_entrances" for n in r["notes"]]

    def med(xs, key):
        v = [x[key] for x in xs if math.isfinite(x.get(key, math.nan))]
        return round(float(np.median(v)), 1) if v else math.nan

    def by_dyn(xs_fn, key):
        return {d: med(xs_fn(d), key) for d in ("p", "mf")}

    def clar_d(d):
        return [
            n
            for r in res
            if r["dyn"] == d and r["phrase"] in ("clarion_tongued_scale", "clarion_tongued_repeats")
            for n in r["notes"]
            if n["tongued"]
        ]

    def soft_d(d):
        return [
            n for r in res if r["dyn"] == d and r["phrase"] == "soft_entrances" for n in r["notes"]
        ]

    tongued = [n for n in rows if n.get("tongued")]
    hf = [n["hf_db"] for n in tongued if math.isfinite(n.get("hf_db", math.nan))]
    return {
        "ok": sum(n["result"] == "ok" for n in rows),
        "wrong": sum(n["result"] in ("wrong", "silent") for n in rows),
        "late": sum(n["result"] == "late" for n in rows),
        "n": len(rows),
        "break_down_slurred_ok": sum(n["result"] == "ok" for n in bds),
        "break_down_slurred_wrong": sum(n["result"] in ("wrong", "silent") for n in bds),
        "clarion_tongued_ok": sum(n["result"] == "ok" for n in clar),
        "clarion_late": sum(n["result"] == "late" for n in clar),
        "soft_ok": sum(n["result"] == "ok" for n in soft),
        "clarion_t10_ms": by_dyn(clar_d, "t10_ms"),
        "soft_t10_ms": by_dyn(soft_d, "t10_ms"),
        "hf_db_median": round(float(np.median(hf)), 1) if hf else math.nan,
        "hf_db_p90": round(float(np.percentile(hf, 90)), 1) if hf else math.nan,
        "cents_median": med(rows, "cents"),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--name", required=True)
    ap.add_argument("--set", nargs="+", required=True, help="F:G:OVER[:HOLD:FALL]")
    ap.add_argument("--seeds", type=int, nargs="*", default=[1, 2])
    ap.add_argument("--mp", type=float, default=None, help="mouthpiece deficit, mm")
    ap.add_argument("--retune", action="store_true")
    ap.add_argument("--audio", action="store_true", help="WAVs of the last setting, seed 1")
    ap.add_argument("--workers", type=int, default=12)
    args = ap.parse_args()
    sets = []
    for s in args.set:
        v = [float(x) for x in s.split(":")]
        sets.append(tuple(v + list(cl.REED[3:]))[:5] if len(v) == 3 else tuple(v))
    if args.retune:
        cl.use_reed(sets[-1])
    mp_m = args.mp * 1e-3 if args.mp is not None else cl.tune(verbose=True).mp_short_m
    cl.use_reed()
    print(f"mouthpiece deficit {mp_m * 1000:.3f} mm", flush=True)
    jobs = [
        (reed, mp_m, p, d, s, args.name if args.audio and reed == sets[-1] and s == args.seeds[0] else "")  # noqa: E501
        for reed in sets for p in rp.CLARINET for d in ("p", "mf") for s in args.seeds
    ]  # fmt: skip
    with Pool(args.workers) as pool:
        res = pool.map(render, jobs)
    OUT.mkdir(parents=True, exist_ok=True)
    table = []
    for reed in sets:
        sub = [r for r in res if tuple(r["reed"]) == reed]
        table.append({"reed": list(reed), "mp_m": mp_m, **summary(sub)})
    (OUT / f"{args.name}.json").write_text(
        json.dumps({"summary": table, "runs": res}, indent=1), encoding="utf-8"
    )
    print(
        f"{'reed':34s} ok   wr late bds(ok/w) clar(ok/late) soft  t10 clar p/mf  soft p/mf  hf med/p90  c"  # noqa: E501
    )
    for t in table:
        f, g, o, h, fa = t["reed"]
        print(
            f"{f:5.0f} {g:6.0f} over {o:.2f} {h * 1000:3.0f}/{fa * 1000:3.0f} ms  "
            f"{t['ok']:3d} {t['wrong']:3d} {t['late']:3d}  {t['break_down_slurred_ok']:2d}/{t['break_down_slurred_wrong']:2d}"  # noqa: E501
            f"     {t['clarion_tongued_ok']:3d}/{t['clarion_late']:2d}     {t['soft_ok']:2d}  "
            f"{t['clarion_t10_ms']['p']:5.1f}/{t['clarion_t10_ms']['mf']:5.1f}  "
            f"{t['soft_t10_ms']['p']:5.1f}/{t['soft_t10_ms']['mf']:5.1f}  "
            f"{t['hf_db_median']:5.1f}/{t['hf_db_p90']:5.1f} {t['cents_median']:5.1f}"
        )


if __name__ == "__main__":
    main()
