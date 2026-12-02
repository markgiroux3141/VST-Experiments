"""The flute's first notes (docs/FLUTE_PLAN.md): which register each fingering speaks in at the
median player's settings, its pitch, and its tone against the Iowa MIS flute.

    uv run --extra listen python scripts/flute_study.py --survey   # every chart note -> survey.json
    uv run --extra listen python scripts/flute_study.py --ab       # model vs Iowa mf, LUFS-matched

Writes reports/woodwind/flute/ (README the listening guide). Notes run in parallel, each its
own process (pin BLAS: OPENBLAS_NUM_THREADS=1 when the machine is busy).
"""

from __future__ import annotations

import argparse
import json
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from varimu.woodwind import flute as fl
from varimu.woodwind import jet
from varimu.woodwind import reference as ref
from varimu.woodwind.air import FS_SIM, hz

OUT = Path(__file__).resolve().parents[1] / "reports" / "woodwind" / "flute"
AB_NOTES = (60, 64, 67, 69, 72, 76, 79, 81, 84)
SETTLE_S = 0.3  # analysis starts after the attack


def play(midi: int, seconds: float = 0.7) -> np.ndarray:
    flute = fl.pearl_pf661()
    return jet.simulate(flute, fl.held_note(midi, seconds))["radiated"]


def _survey_one(midi: int) -> dict:
    x = play(midi, 0.5)[int(SETTLE_S * FS_SIM) :]
    f = hz(midi)
    pk = fl.sounding_hz(x, FS_SIM)
    rms = float(np.sqrt(np.mean(x**2)))
    cents = 1200 * math.log2(pk / f) if pk > 0 else float("nan")
    speaks = rms > 1e-3 and abs(cents) < 80
    return {
        "midi": midi, "note": fl.name_of(midi), "fingering": fl.CHART[midi][0],
        "sounding_hz": pk, "cents": cents, "rms_pa": rms, "speaks": bool(speaks),
    }  # fmt: skip


def survey() -> dict:
    with ProcessPoolExecutor(12) as ex:
        rows = list(ex.map(_survey_one, sorted(fl.CHART)))
    good = [r["cents"] for r in rows if r["speaks"]]
    out = {
        "rows": rows,
        "speaking": len(good),
        "of": len(rows),
        "cents_mean": float(np.mean(good)) if good else None,
        "cents_rms": float(np.sqrt(np.mean(np.square(good)))) if good else None,
    }
    for r in rows:
        flag = "" if r["speaks"] else "  <- not in register"
        level = f"{r['rms_pa'] * 1e3:7.1f} mPa"
        print(f"{r['note']:4s} {r['fingering']:10s} {r['cents']:+8.0f} c  {level}{flag}")
    tail = f"cents mean {out['cents_mean']:.1f}, rms {out['cents_rms']:.1f}"
    print(f"speaking: {out['speaking']} of {out['of']}; {tail}")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "survey.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    return out


def _ab_one(midi: int) -> tuple[int, np.ndarray]:
    return midi, play(midi, 1.6)


def ab(dyn: str = "mf") -> dict:
    import soundfile as sf
    from scipy import signal

    from varimu.invented import common

    real = {}
    for octave in ref.FLUTE_OCTAVES:
        real.update(ref.notes(dyn, octave, ref.FLUTE))
    with ProcessPoolExecutor(len(AB_NOTES)) as ex:
        model = dict(ex.map(_ab_one, AB_NOTES))
    fs = common.FS
    gap = np.zeros(int(0.25 * fs))
    parts, tones = [], {}
    for m in AB_NOTES:
        y = model[m]
        tm = ref.tone(y[int(SETTLE_S * FS_SIM) :], FS_SIM, hz(m))
        tr = ref.tone(real[m], 44100.0, hz(m)) if m in real else None
        tones[fl.name_of(m)] = {
            "model_h1_8_db": np.round(tm.harmonics_db[:8], 1).tolist(),
            "iowa_h1_8_db": None if tr is None else np.round(tr.harmonics_db[:8], 1).tolist(),
            "model_bands_db": np.round(tm.bands_db, 1).tolist(),
            "iowa_bands_db": None if tr is None else np.round(tr.bands_db, 1).tolist(),
        }
        y48 = signal.resample_poly(y, fs, FS_SIM)[int(SETTLE_S * fs) : int(1.5 * fs)]
        if m in real:
            r48 = signal.resample_poly(real[m], fs, 44100)[: y48.size]
            pair = (r48, y48)
        else:
            pair = (y48,)
        for z in pair:
            z = z * common.loudness_gain(z)
            fade = int(0.01 * fs)
            z[:fade] *= np.linspace(0, 1, fade)
            z[-fade:] *= np.linspace(1, 0, fade)
            parts += [z, gap]
        parts.append(gap)
    out = np.concatenate(parts)
    out *= min(1.0, 0.99 / np.max(np.abs(out)))
    OUT.mkdir(parents=True, exist_ok=True)
    sf.write(OUT / f"vs_iowa_{dyn}.wav", out.astype(np.float32), fs, subtype="FLOAT")
    d = np.array(
        [
            np.subtract(v["model_bands_db"], v["iowa_bands_db"])
            for v in tones.values()
            if v["iowa_bands_db"]
        ]
    )
    summary = {
        "tones": tones,
        "bands_model_minus_iowa_mean_db": np.round(d.mean(axis=0), 1).tolist(),
        "bands_rms_db": float(np.sqrt(np.mean(d**2))),
    }
    (OUT / f"tone_{dyn}.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "tones"}, indent=1))
    return summary


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--survey", action="store_true")
    ap.add_argument("--ab", action="store_true")
    a = ap.parse_args()
    if a.survey:
        survey()
    if a.ab:
        ab()


if __name__ == "__main__":
    main()
