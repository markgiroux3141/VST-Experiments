"""Attack anatomy, real (Iowa MIS, notes from silence) vs the model (cl.blow, tongued): from the
first sound (-35 dB re the note's steady level) to the level within 3 dB (rise) and to the pitch
within 40 c for 3 frames (pitch), and whether a sub-octave shows on the way.

    uv run python scripts/clarinet_attack_anatomy.py   (prints the table)
"""

import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from varimu.woodwind import air
from varimu.woodwind import clarinet as cl
from varimu.woodwind import reference as ref


def anatomy(x, fs, midi):
    hop = int(0.002 * fs)
    env = np.sqrt(np.convolve(x * x, np.ones(hop * 2) / (hop * 2), "same"))[::hop]
    steady = np.median(env[np.argmax(env > 0.3 * env.max()) :][:400])
    on = np.argmax(env > steady * 10 ** (-35 / 20))
    rise = np.argmax(env[on:] > steady * 10 ** (-3 / 20))
    seg = x[on * hop : on * hop + int(0.4 * fs)]
    t, f, _ = air.yin_track(seg, fs, fmin=110, fmax=3000, frame_s=0.01, hop_s=0.002)
    c = 1200 * np.log2(f / air.hz(midi))
    ok = np.abs(c) < 40
    p = next((i for i in range(len(ok) - 2) if ok[i] and ok[i + 1] and ok[i + 2]), None)
    sub = bool(np.any(np.abs(c[: p or 0] + 1200) < 80))
    return 2 * rise, (None if p is None else round(1000 * t[p])), sub


print("real (Iowa), tongued from silence:")
for dyn in ("pp", "mf", "ff"):
    rows = []
    for octv in ("D3B3", "C4B4", "C5B5"):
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
            if m in (52, 58, 62, 67, 71, 74, 79):  # concert D3.. across registers (Bb written E3..)
                rows.append((cl.name_of(m + 2), *anatomy(x[a:b], fs, m)))
    for r in rows:
        print(f"  {dyn} written {r[0]:4s} rise {r[1]:4d} ms  pitch {r[2]} ms  sub-octave {r[3]}")

print("model (cl.blow, tongued at 0.02 s):")
geo = cl.tune(verbose=False)
for vel in (0.0, 0.25, 0.85):
    for w in ("F#3", "C4", "E4", "A4", "C#5", "A5"):
        m = cl.midi_of(w) - 2
        y = cl.blow(geo, m, 0.5, vel)["radiated"]
        r = anatomy(signal.resample_poly(y, 1, 2), 48000, m)
        print(
            f"  vel {vel} written {w:4s} rise {r[0]:4d} ms  pitch {r[1]} ms  sub-octave {r[2]}",
            flush=True,
        )
