"""Diagnose the K. 622 takes: per note, the attack (time to a steady pitch), squeaks (pitch far
above the note) and their level, for variants: "transposed" (the A part a semitone down, as the
first renders), "transposed_ideal" (the same, every key moving at once) and "written" (the A
clarinet's fingerings: the written notes fingered on the Bb, sounding a semitone sharp; the
script's default since 2026-11-30).

    uv run --extra listen python scripts/clarinet_k622_diagnose.py
        -> reports/woodwind/mozart_k622/diagnosis/diag.json
"""

import json
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy import signal

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))
OUT = REPO / "reports" / "woodwind" / "mozart_k622" / "diagnosis"


def run(args):
    import clarinet_mozart_k622 as k

    from varimu.woodwind import air
    from varimu.woodwind import clarinet as cl

    key, seed, variant = args
    k.A_TO_CONCERT = 3 if variant.startswith("transposed") else 2
    geo = cl.tune(verbose=False)
    played = k.perform(key)
    ev = k.events(played)
    seconds = max(e.t_s for e in ev) + 0.6
    ctl = k.swell(
        cl.perform(ev, seconds, seed=seed, ideal=variant.endswith("ideal")), played, k.PASSAGES[key]
    )
    out = cl.simulate(geo, ctl)
    tag = f"{key}_{variant}_s{seed}"
    # per-note analysis on the mouthpiece at 48 kHz
    x = signal.resample_poly(out["mouthpiece"], 1, 2)
    rad = signal.resample_poly(out["radiated"], 1, 2)
    fs = air.FS_SIM / 2
    t_all, f_all, _ = air.yin_track(x, fs, fmin=110, fmax=3000, frame_s=0.012, hop_s=0.004)
    _, _, r_all = air.yin_track(rad, fs, fmin=110, fmax=3000, frame_s=0.012, hop_s=0.004)
    rows = []
    for p in played:
        a, b = p.t_s, p.t_s + p.dur_s
        sel = (t_all >= a) & (t_all < b)
        if sel.sum() < 3:
            continue
        ref = air.hz(p.midi)
        c = 1200 * np.log2(np.where(np.isfinite(f_all[sel]), f_all[sel], np.nan) / ref)
        ok = np.abs(c) < 40
        # attack: first time from which 3 frames in a row are in tune
        settle = next((i for i in range(len(ok) - 2) if ok[i] and ok[i + 1] and ok[i + 2]), None)
        squeak = c > 600  # well above the note: a higher regime
        lvl = 20 * np.log10(np.maximum(r_all[sel], 1e-12))
        rows.append(
            {
                "bar": p.bar,
                "written_a": p.written,
                "concert": cl.name_of(p.midi),
                "t_s": round(a, 3),
                "dur_ms": round(1000 * p.dur_s),
                "slurred": p.slurred_in,
                "settle_ms": None if settle is None else round(1000 * (t_all[sel][settle] - a)),
                "low_frames": int(np.sum(c < -600)),
                "squeak_frames": int(squeak.sum()),
                "squeak_cents": round(float(np.nanmedian(c[squeak])), 0) if squeak.any() else None,
                "peak_db": round(float(lvl.max()), 1),
            }
        )
    return tag, rows


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    jobs = [
        ("I_b57-64", 2, "transposed"),
        ("I_b57-64", 2, "transposed_ideal"),
        ("I_b57-64", 1, "written"),
        ("I_b57-64", 2, "written"),
        ("I_b134-140", 1, "written"),
        ("I_b134-140", 2, "written"),
        ("I_b134-140", 2, "transposed_ideal"),
    ]
    with Pool(len(jobs)) as pool:
        res = pool.map(run, jobs)
    (OUT / "diag.json").write_text(json.dumps(dict(res), indent=1))
    print("done", flush=True)
