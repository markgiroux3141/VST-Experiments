"""Each render against the real recording: spectral shape, rises, falls, vibrato."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

here = Path(__file__).parent


def mod(name):
    spec = importlib.util.spec_from_file_location(name, here / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    sys.argv, keep = [sys.argv[0]], sys.argv
    spec.loader.exec_module(m)
    sys.argv = keep
    return m


real_path = sys.argv[1]
files = sys.argv[2:]
a1 = mod("analyze")
centres = 1000 * 2 ** (np.arange(-9, 9) / 3)  # 125 Hz - 5 kHz


def shape(x, fs):
    f, p = signal.welch(x, fs, nperseg=16384)
    b = np.array(
        [10 * np.log10(p[(f >= c / 2 ** (1 / 6)) & (f < c * 2 ** (1 / 6))].sum()) for c in centres]
    )
    ref = 10 * np.log10(p[(f >= 500) & (f < 1000)].sum())
    return b - ref


def env(x, fs, lo=300, hi=2000):
    sos = signal.butter(4, [lo, hi], "band", fs=fs, output="sos")
    y = signal.sosfilt(sos, x)
    n = int(0.02 * fs)
    k = len(y) // n
    return 10 * np.log10(np.mean(y[: k * n].reshape(k, n) ** 2, axis=1) + 1e-20)


def rises_falls(x, fs):
    e = env(x, fs)
    d = np.diff(e)
    rises, falls = [], []
    i = 0
    while i < len(e) - 30:
        if d[i] > 1.5:
            base = e[max(0, i - 3) : i + 1].min()
            j = i
            while j < len(e) - 1 and e[j + 1] > e[j] - 0.3 and j - i < 100:
                j += 1
            if e[j] - base > 6:
                seg = e[i : j + 1]
                lo_t = np.argmax(seg > e[j] - (e[j] - base) * 0.9)
                hi_t = np.argmax(seg > e[j] - (e[j] - base) * 0.1)
                rises.append((hi_t - lo_t) * 20)
            i = j + 1
        else:
            i += 1
    for i in range(10, len(e) - 30):
        if e[i - 5] - e[i] > 4 and e[i] < e[i - 1]:
            s = np.polyfit(np.arange(25) * 0.02, e[i : i + 25], 1)[0]
            if s < 0:
                falls.append(-s)
    return np.median(rises) if rises else np.nan, np.median(falls) if falls else np.nan


def load(p):
    x, fs = sf.read(p, dtype="float64", always_2d=True)
    return x.mean(axis=1), fs


xr, fsr = load(real_path)
ref_shape = shape(xr, fsr)
rr, fr = rises_falls(xr, fsr)
rates, depths, am = a1.vibrato(xr / np.std(xr), fsr)
print(
    f"{'real':28s} shape rms 0.0 dB  rise {rr:4.0f} ms  fall {fr:5.1f} dB/s  vib {np.median(rates):.2f} Hz {np.median(depths):4.1f} c AM {np.median(am):.2f} dB"  # noqa: E501
)
for p in files:
    x, fs = load(p)
    sh = shape(x, fs)
    dist = np.sqrt(np.mean((sh - ref_shape) ** 2))
    tilt = np.polyfit(np.log2(centres), sh - ref_shape, 1)[0]
    r, f = rises_falls(x, fs)
    rates, depths, am = a1.vibrato(x / np.std(x), fs)
    vib = (
        f"vib {np.median(rates):.2f} Hz {np.median(depths):4.1f} c AM {np.median(am):.2f} dB"
        if len(rates)
        else "vib -"
    )
    print(
        f"{Path(p).stem:28s} shape rms {dist:4.1f} dB (tilt {tilt:+.1f} dB/oct)  rise {r:4.0f} ms  fall {f:5.1f} dB/s  {vib}"  # noqa: E501
    )
    print(
        "    bands re real: "
        + " ".join(f"{c:.0f}:{v:+.0f}" for c, v in zip(centres, sh - ref_shape, strict=True))
    )
