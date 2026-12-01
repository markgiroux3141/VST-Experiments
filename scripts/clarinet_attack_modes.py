"""How much of the vented first resonance sounds in a clarion attack, real against the model
(docs/WOODWIND_PLAN.md, "The clarion's attacks").

A clarion fingering's first resonance (pushed up by the register vent to ~0.38-0.48 of the note,
scripts/clarinet_impedance_check.py) competes with the note's own as the note starts. Per note, in
windows after the first sound (-35 dB re its steady level): the strongest spectral peak between
0.3 and 0.6 of the note's frequency, in dB re the fundamental's peak. The real notes are the
Iowa MIS Bb clarinet's (``varimu.woodwind.reference``: anechoic, notes from silence), the model's
``clarinet.blow`` tongued at the same dynamic.

    uv run python scripts/clarinet_attack_modes.py [--dyn mf] [--vel 0.25] [--set NAME=VALUE ...]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.woodwind import air  # noqa: E402
from varimu.woodwind import clarinet as cl  # noqa: E402
from varimu.woodwind import reference as ref  # noqa: E402

NOTES = ("B4", "C#5", "E5", "F5", "A5")  # written; clarion, the register key open
WINDOWS_MS = ((0, 30), (30, 60), (60, 100), (150, 300))
KEY_S = 0.2  # a single note's key, in the studies that play one from silence


def time_to_pitch_ms(y: np.ndarray, fs: float, f0: float, on: int) -> float:
    """From sample ``on``: the first of 20 YIN frames in a row within 30 c of the note's
    steady pitch (the last 100 frames' median), ms; nan if it never gets there."""
    seg = y[on : on + int(0.5 * fs)]
    t, f, _ = air.yin_track(seg, fs, fmin=0.4 * f0, fmax=2.5 * f0, frame_s=0.012, hop_s=0.001)
    steady = np.nanmedian(f[-100:])
    ok = np.abs(1200 * np.log2(np.where(np.isnan(f), 1.0, f) / steady)) < 30
    ok &= ~np.isnan(f)
    run = 0
    for k, v in enumerate(ok):
        run = run + 1 if v else 0
        if run >= 20:
            return float(1000 * t[k - 19])
    return float("nan")


def onset(x: np.ndarray, fs: float) -> int:
    """The first sound: where the 4 ms envelope first passes -35 dB re the steady level."""
    hop = int(0.002 * fs)
    env = np.sqrt(np.convolve(x * x, np.ones(2 * hop) / (2 * hop), "same"))[::hop]
    steady = np.median(env[np.argmax(env > 0.3 * env.max()) :][:400])
    return int(np.argmax(env > steady * 10 ** (-35 / 20)) * hop)


def first_mode_db(x: np.ndarray, fs: float, f0: float) -> list[float]:
    """Per window after the first sound: max |X| in 0.3-0.6 f0 over max |X| in 0.9-1.1 f0, dB."""
    hop = int(0.002 * fs)
    env = np.sqrt(np.convolve(x * x, np.ones(2 * hop) / (2 * hop), "same"))[::hop]
    steady = np.median(env[np.argmax(env > 0.3 * env.max()) :][:400])
    on = np.argmax(env > steady * 10 ** (-35 / 20)) * hop
    out = []
    for a, b in WINDOWS_MS:
        seg = x[on + int(a * fs / 1000) : on + int(b * fs / 1000)]
        n = max(8192, 1 << int(np.ceil(np.log2(seg.size))))
        spec = np.abs(np.fft.rfft(seg * np.hanning(seg.size), n))
        f = np.fft.rfftfreq(n, 1 / fs)
        low = spec[(f > 0.3 * f0) & (f < 0.6 * f0)].max()
        fund = spec[(f > 0.9 * f0) & (f < 1.1 * f0)].max()
        out.append(20 * np.log10(low / fund))
    return out


def real_notes(dyn: str) -> dict[int, tuple[np.ndarray, float]]:
    """The Iowa notes from their onsets (``reference.notes``' cutting, without its trim)."""
    out = {}
    for octv in ("C4B4", "C5B5"):
        x, fs = sf.read(ref.IOWA / f"BbClar.{dyn}.{octv}.aiff")
        x = x.mean(axis=1) if x.ndim > 1 else x
        hop = int(0.01 * fs)
        env = np.sqrt(np.convolve(x * x, np.ones(hop) / hop, "same"))[::hop]
        on = 20 * np.log10(np.maximum(env, 1e-12) / env.max()) > -35
        runs, s = [], None
        for i, v in enumerate(np.append(on, False)):
            if v and s is None:
                s = i
            elif not v and s is not None:
                if (i - s) * 0.01 > 0.3:
                    runs.append((max(s - 5, 0) * hop, i * hop))
                s = None
        for m, (a, b) in zip(ref.OCTAVES[octv], runs, strict=False):
            out[m] = (x[a:b], fs)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dyn", default="mf")
    ap.add_argument("--vel", type=float, default=0.25)
    ap.add_argument("--set", nargs="*", default=[])
    args = ap.parse_args()
    for kv in args.set:
        k, v = kv.split("=")
        setattr(air, k, type(getattr(air, k))(float(v)))
    real = real_notes(args.dyn)
    geo = cl.tune(verbose=False)
    print("first resonance re the fundamental (dB), windows after the first sound:", WINDOWS_MS)
    for w in NOTES:
        m = cl.midi_of(w) - cl.WRITTEN_SHIFT
        x, fs = real[m]
        r = first_mode_db(x, fs, air.hz(m))
        y = cl.blow(geo, m, 0.6, args.vel)["radiated"]
        md = first_mode_db(signal.resample_poly(y, 1, 2), 48000, air.hz(m))
        fmt = " ".join(f"{v:+6.1f}" for v in r)
        fmm = " ".join(f"{v:+6.1f}" for v in md)
        print(f"  {w:4s} real {fmt}   model {fmm}", flush=True)


if __name__ == "__main__":
    main()
