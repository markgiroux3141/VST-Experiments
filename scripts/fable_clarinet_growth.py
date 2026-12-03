"""R3 (docs/fable/HANDOFF_REEDS.md): the clarinet's clarion attack in the time domain against the
linear stability analysis.

Per written clarion note and breath (``air.perform``'s linear law: gamma 0.47 + 0.13 vel), tongued
from silence on the main clarinet: the note's growth rate in its exponential stage (the slope of
the fundamental's level between -40 and -10 dB re its steady level, dB/s), the level of the
fingering's first resonance re the fundamental when the fundamental passes -10 dB, and the growth
the LSA predicts for both at the steady breath (``fable.reeds.modes``). ``--delay``: the tongue's
release after the key (``air.TONGUE_DELAY_S``, 12 ms: before the 15 ms breath ramp has finished;
60 ms: the breath built first, as Li et al. 2016 measured players do).

    uv run --extra fast --extra listen python scripts/fable_clarinet_growth.py
        -> reports/woodwind/fable/r3/growth.json
"""

from __future__ import annotations

import itertools
import json
import math
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.woodwind import air  # noqa: E402
from varimu.woodwind import clarinet as cl  # noqa: E402
from varimu.woodwind.fable import reeds as fr  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "fable" / "r3"
NOTES = ("B4", "C5", "E5", "G5", "A5", "C6")
VELS = (0.25, 0.6, 1.0)
DELAYS = (0.012, 0.060)
T_KEY = 0.05


def level(x: np.ndarray, f: float, win_s: float = 0.006, hop_s: float = 0.001):
    w = int(win_s * air.FS_SIM)
    hop = int(hop_s * air.FS_SIM)
    tw = np.arange(w) / air.FS_SIM
    basis = np.exp(-2j * np.pi * f * tw) * np.hanning(w)
    t, a = [], []
    for s in range(0, x.size - w, hop):
        a.append(2 * abs(basis @ x[s : s + w]) / np.hanning(w).sum())
        t.append((s + w / 2) / air.FS_SIM)
    return np.array(t), 20 * np.log10(np.maximum(np.array(a), 1e-6))


def cell(job) -> dict:
    name, vel, delay = job
    geo = cl.tune(verbose=False)
    m = cl.midi_of(name) - cl.WRITTEN_SHIFT
    ev = [air.Event(T_KEY, m, True, vel), air.Event(T_KEY + 0.45, m, False)]
    keep = air.TONGUE_DELAY_S
    air.TONGUE_DELAY_S = delay
    try:
        ctl = cl.perform(ev, T_KEY + 0.5, seed=1, law="linear")
    finally:
        air.TONGUE_DELAY_S = keep
    out = cl.simulate(geo, ctl)
    mp = out["mouthpiece"]
    gamma = 0.47 + 0.13 * vel
    # The LSA at the steady breath.
    pressed = cl.fingering(m)[None, :]
    area = air.hole_area(air.hole_heights(cl.KEYWORK, pressed), np.asarray(cl.HOLE_B))[0]
    bore = geo.bore()
    f_et = air.hz(m)
    mds = fr.modes(
        lambda s: fr.tube_impedance(bore, area, s, hole_viscous=air.HOLE_VISCOUS),
        fr.SingleReedPoint(mouth_pa=gamma * air.REED_CLOSING_PA), 0.25 * f_et, 1.4 * f_et,
    )  # fmt: skip
    own = min(mds, key=lambda md: abs(math.log(md.f_hz / f_et)))
    low = min(mds, key=lambda md: md.f_hz)
    # The played pitch late in the note, then the levels.
    i0, i1 = int((T_KEY + 0.3) * air.FS_SIM), int((T_KEY + 0.44) * air.FS_SIM)
    f0 = air.pitch_hz(mp[i0:i1], air.FS_SIM, f_et)
    row = {"note": name, "vel": vel, "gamma": gamma, "delay_ms": 1000 * delay,
           "lsa_own_db_s": round(own.growth_db_s), "lsa_low_hz": round(low.f_hz, 1),
           "lsa_low_db_s": round(low.growth_db_s) if low is not own else None}  # fmt: skip
    if not math.isfinite(f0) or abs(1200 * math.log2(f0 / f_et)) > 100:
        return row | {"result": "wrong or silent"}
    t, db = level(mp, f0)
    steady = float(np.median(db[(t > T_KEY + 0.3) & (t < T_KEY + 0.44)]))
    rel = db - steady
    after = t > T_KEY + delay
    i10 = int(np.argmax(after & (rel > -10)))
    below = np.flatnonzero(after & (rel < -40) & (np.arange(t.size) < i10))
    i40 = int(below[-1]) if below.size else int(np.argmax(after))
    slope = (rel[i10] - rel[i40]) / max(t[i10] - t[i40], 1e-4)
    row |= {
        "growth_db_s": round(float(slope)),
        "to_minus10_ms": round(1000 * (t[i10] - T_KEY - delay), 1),
    }
    if low is not own:
        _, db_low = level(mp, low.f_hz, win_s=0.012)
        k = int(np.argmin(np.abs(t - t[i10])))
        row["low_re_own_db"] = round(float(db_low[k] - db[k]), 1)
    return row


def main() -> None:
    cl.tune(verbose=False)
    jobs = list(itertools.product(NOTES, VELS, DELAYS))
    with Pool(6) as pool:
        res = pool.map(cell, jobs)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "growth.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    for r in res:
        print(
            f"{r['note']:3s} gamma {r['gamma']:.2f} release {r['delay_ms']:3.0f} ms: grows "
            f"{r.get('growth_db_s', float('nan')):6.0f} dB/s (LSA {r['lsa_own_db_s']:5d}), -10 dB "
            f"{r.get('to_minus10_ms', float('nan')):5.1f} ms after the release; first resonance "
            f"{r['lsa_low_hz']:6.1f} Hz LSA {r['lsa_low_db_s']!s:>5} dB/s, {r.get('low_re_own_db', float('nan')):6.1f} dB re the note"
        )


if __name__ == "__main__":
    main()
