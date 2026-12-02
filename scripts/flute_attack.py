"""The flute's attack from silence (docs/FLUTE_PLAN.md "The jet front's arrival").

Each searched note (an embouchure search's chosen cell) is started from silence with the cells'
12 ms breath rise and measured per variant of the jet's attack constants (``VARIANTS``):

- speech: the fundamental's envelope to 70 % of its held level (``flute_embouchure.speech``),
  in ms and in the note's periods (Grobben 1967: 20-25 for a staccato; Ernoult's thesis 2016
  on recorders: 4-7 periods' delay, then ~12 periods 10-90 %);
- the seed: the fundamental's level when the jet's front has passed the edge, dB re its held
  level; the growth: the envelope's steepest rise per period over -40 to -6 dB;
- the chiff: the 6-16 kHz energy in the 30 ms after the breath starts over the held note's;
- in register, in tune and the tone against the reference median (``consensus``), as the search.

    uv run --extra listen python scripts/flute_attack.py [--emb search_v3_mf] [--variants off front]
        [--notes 60 67 72 79 84]

Writes reports/woodwind/flute/attack/<emb>_<variant>.json.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy import signal

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import flute_embouchure as fe  # noqa: E402

from varimu.woodwind import flute as fl  # noqa: E402
from varimu.woodwind import jet  # noqa: E402
from varimu.woodwind.air import FS_SIM, hz  # noqa: E402

OUT = fe.OUT.parent / "attack"
# Variants: the jet module's attack constants (any other jet constant may be set too).
VARIANTS = {
    "off": {"FRONT": False},
    "front": {"FRONT": True},
    "front_nomean": {"FRONT": True, "FRONT_MEAN": False},
    "front_fast": {"FRONT": True, "FRONT_SPEED": 1.0},
    "front_slow": {"FRONT": True, "FRONT_SPEED": 0.3},
    "front_sharp": {"FRONT": True, "FRONT_HEAD_H": 0.5},
    "front_soft": {"FRONT": True, "FRONT_HEAD_H": 6.0},
    # Which constant sets the small-signal growth after the kick:
    "front_noedge": {"FRONT": True, "EDGE_AVERAGE": 0.0},
    "front_alpha04": {"FRONT": True, "ALPHA_I_H": 0.4},
    "front_dead1": {"FRONT": True, "DEAD_M": 1.0e-3},
    "front_embr05": {"FRONT": True, "EMB_R_PER_HZ": 3.45e-6},
    "front_vc08": {"FRONT": True, "ALPHA_VC": 0.8},
    # The sealing tongue's passage runs (the arrival's width; FLUTE_PLAN.md FL1 item 14):
    "stop": {"FRONT": True, "CHANNEL_STOP": True},
    "stop_h8": {"FRONT": True, "CHANNEL_STOP": True, "FRONT_HEAD_H": 8.0},
    "stop_a04": {"FRONT": True, "CHANNEL_STOP": True, "ALPHA_I_H": 0.4},
    "stop_a04_h8": {"FRONT": True, "CHANNEL_STOP": True, "ALPHA_I_H": 0.4, "FRONT_HEAD_H": 8.0},
}
DEFAULT_NOTES = (60, 64, 67, 71, 72, 76, 79, 83, 84, 86)


def cells_of(emb: str) -> dict[int, dict]:
    res = json.loads((fe.OUT / f"{emb}.json").read_text(encoding="utf-8"))
    out = {}
    for v in res["notes"].values():
        if v:
            f = v["final"]
            out[int(f["midi"])] = {
                k: f[k]
                for k in f
                if k
                in (
                    *fe.CONSTS,
                    "midi",
                    "turb",
                    "p",
                    "w",
                    "wh",
                    "yh",
                    "window_r",
                    "face",
                )  # fmt: skip
            }
    return out


def attack(x: np.ndarray, front: np.ndarray, midi: int) -> dict:
    """The seed, the growth per period and the chiff of a note from silence."""
    fs = FS_SIM
    f0 = hz(midi)
    sos = signal.butter(2, (f0 * 0.85, f0 * 1.15), "bandpass", fs=fs, output="sos")
    env = np.abs(signal.hilbert(signal.sosfiltfilt(sos, x)))
    k = int(0.004 * fs)
    env = np.convolve(env, np.ones(k) / k, "same")
    level = float(np.median(env[int(fe.SETTLE_S * fs) :]))
    db = 20 * np.log10(np.maximum(env, 1e-30) / level)
    arr = np.flatnonzero(front >= 1.0)
    i_arr = int(arr[0]) if arr.size else int(0.003 * fs)
    seed_db = float(db[min(i_arr + int(1.5 / f0 * fs), db.size - 1)])
    # The steepest rise per period between -40 and -6 dB (over one period's span).
    per = max(int(fs / f0), 1)
    up = np.flatnonzero(db > -6)
    stop = int(up[0]) if up.size else db.size - per
    span = db[:stop]
    rise = span[per:] - span[:-per] if span.size > per else np.array([0.0])
    ok = (span[:-per] > -40) if span.size > per else np.array([True])
    growth = float(np.max(rise[ok])) if np.any(ok) else float("nan")
    sos_hf = signal.butter(4, (6000, 16000), "bandpass", fs=fs, output="sos")
    hf = signal.sosfiltfilt(sos_hf, x) ** 2
    a, b = int(0.03 * fs), int(fe.SETTLE_S * fs)
    chiff = 10 * math.log10(max(hf[:a].mean(), 1e-30) / max(hf[b:].mean(), 1e-30))
    return {"arrival_ms": i_arr / fs * 1e3, "seed_db": seed_db, "growth_db_per_period": growth,
            "chiff_db": chiff}  # fmt: skip


def run(args: tuple[dict, dict]) -> dict:
    cell, consts = args
    for k, v in {**fe.GLOBAL, **consts}.items():
        if k.isupper():
            setattr(jet, k, v)
    midi = cell["midi"]
    ctl = fl.held_note(midi, fe.SECONDS, fe.emb_of(midi, cell), fe.RISE_S)
    ctl.turbulence = np.full(ctl.mouth_pa.size, float(fe.GLOBAL["turb"]))
    res = jet.simulate(fl.pearl_pf661(), ctl, seed=1)
    x = res["radiated"]
    r = fe.measure(x[int(fe.SETTLE_S * FS_SIM) :], FS_SIM, midi)
    sp = fe.speech(x, FS_SIM, midi)
    return {
        "midi": midi,
        **r,
        **sp,
        "periods": sp["speak_ms"] * 1e-3 * hz(midi),
        "speaks": fe.speaks(r),
        **attack(x, res["front"], midi),
    }


def study(emb: str, variants: list[str], notes: list[int], target: str) -> None:
    cells = cells_of(emb)
    ref = fe.target_tones(target)
    jobs = [(cells[m], VARIANTS[v], v) for v in variants for m in notes if m in cells]
    with ProcessPoolExecutor(fe.WORKERS) as ex:
        rows = list(ex.map(run, [(c, k) for c, k, _ in jobs], chunksize=1))
    OUT.mkdir(parents=True, exist_ok=True)
    for v in variants:
        sub = [r for r, (_, _, name) in zip(rows, jobs, strict=True) if name == v]
        for r in sub:
            r.update(fe.distance(r, fe.nearest_ref(r["midi"], ref)))
        (OUT / f"{emb}_{v}.json").write_text(json.dumps(sub, indent=0), encoding="utf-8")
        print(f"\n== {emb} / {v} {VARIANTS[v]}")
        for r in sub:
            print(
                f"{fl.name_of(r['midi']):4s} {'ok ' if r['speaks'] else 'OFF'} "
                f"{r['cents']:+5.1f} c speaks {r['speak_ms']:6.1f} ms = {r['periods']:5.1f} T"
                f"  wobble {r['wobble'] * 100:4.1f} %"
                f"  seed {r['seed_db']:+6.1f} dB  growth {r['growth_db_per_period']:4.1f} dB/T"
                f"  chiff {r['chiff_db']:+5.1f} dB  harm {r['harm_rms_db']:4.1f} bands "
                f"{r['bands_rms_db']:4.1f}  {20 * math.log10(r['rms_pa']):+5.1f} dB"
            )
        ok = [r for r in sub if r["speaks"]]
        if ok:
            print(
                f"  {len(ok)}/{len(sub)} speak; periods median "
                f"{np.median([r['periods'] for r in ok]):.1f}"
                f" (max {max(r['periods'] for r in ok):.1f}); wobble median "
                f"{np.median([r['wobble'] for r in ok]) * 100:.1f} %; harm "
                f"{np.mean([r['harm_rms_db'] for r in ok]):.1f} bands "
                f"{np.mean([r['bands_rms_db'] for r in ok]):.1f}; chiff median "
                f"{np.median([r['chiff_db'] for r in ok]):+.1f} dB"
            )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--emb", default="search_v3_mf")
    ap.add_argument("--target", default=None, help="default: consensus-pp for search_pp*, else -mf")
    ap.add_argument("--variants", nargs="*", default=["off", "front"])
    ap.add_argument("--notes", type=int, nargs="*", default=list(DEFAULT_NOTES))
    a = ap.parse_args()
    target = a.target or ("consensus-pp" if "pp" in a.emb else "consensus-mf")
    study(a.emb, a.variants, a.notes, target)


if __name__ == "__main__":
    main()
