"""Is the real oboe "smoother" than the model, and in what sense? (2026-12-04, a first check)

Usage: python -I scripts/oboe_smoothness.py reports/woodwind/oboe_radiation/r5_listen

Per file (r5_listen, loudness-matched): f0 per 46 ms frame (refined peak), harmonic levels h1-h20
per frame, then
- envelope jaggedness: rms of the 2nd difference of the median harmonic levels (dB) over h1-h20;
- shimmer: per harmonic the frame-to-frame std of its level (dB), median over h1-h10;
- jitter: std of f0 over frames (cents), after removing a linear trend;
- noise between harmonics: energy outside +-f0/6 of every harmonic, re the harmonics', 0-8 kHz.
"""

import sys
from pathlib import Path

import numpy as np
import soundfile as sf

sys.stdout.reconfigure(encoding="utf-8")
root = Path(sys.argv[1])
N = 4096


def frames(x, fs):
    hop = N // 2
    w = np.hanning(N)
    out = []
    for i in range(0, len(x) - N, hop):
        seg = x[i : i + N] * w
        if np.sqrt(np.mean(seg**2)) < 1e-4:
            continue
        out.append(seg)
    return out


def analyse(path):
    x, fs = sf.read(path)
    if x.ndim > 1:
        x = x.mean(axis=1)
    # middle 60 % (skip attack and release)
    n = len(x)
    x = x[int(0.2 * n) : int(0.8 * n)]
    segs = frames(x, fs)
    nfft = 8 * N
    f = np.fft.rfftfreq(nfft, 1 / fs)
    # f0 guess from the whole
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x)), 8 * len(x)))
    fw = np.fft.rfftfreq(8 * len(x), 1 / fs)
    band = (fw > 180) & (fw < 1200)
    # harmonic-sum f0
    cands = np.linspace(180, 1000, 4000)
    score = [sum(np.interp(k * c, fw, spec) for k in range(1, 6)) for c in cands]
    f0g = cands[int(np.argmax(score))]
    del band
    levels, f0s, noise = [], [], []
    for seg in segs:
        S = np.abs(np.fft.rfft(seg, nfft))
        P = S**2
        f0 = f0g
        # refine on h1-h3
        ests = []
        for k in (1, 2, 3):
            m = (f > k * f0 * 0.97) & (f < k * f0 * 1.03)
            if m.any():
                ests.append(f[m][np.argmax(S[m])] / k)
        f0 = float(np.median(ests))
        f0s.append(f0)
        lv = []
        harm_mask = np.zeros_like(f, bool)
        for k in range(1, 21):
            m = (f > (k - 1 / 6) * f0) & (f < (k + 1 / 6) * f0)
            harm_mask |= m
            lv.append(10 * np.log10(P[m].sum() + 1e-30))
        levels.append(lv)
        lim = f < 8000
        noise.append(10 * np.log10(P[lim & ~harm_mask].sum() / P[lim & harm_mask].sum()))
    L = np.array(levels)
    med = np.median(L, axis=0)
    jag = float(np.sqrt(np.mean(np.diff(med, 2) ** 2)))
    shim = float(np.median(np.std(np.diff(L[:, :10], axis=0), axis=0) / np.sqrt(2)))
    c = 1200 * np.log2(np.array(f0s) / np.median(f0s))
    t = np.arange(len(c))
    c = c - np.polyval(np.polyfit(t, c, 1), t)
    return jag, shim, float(np.std(c)), float(np.median(noise)), med


rows = []
for p in sorted(root.glob("r5_*_mf_*.wav")):
    tag = p.stem.split("_mf_")[1]
    note = p.stem.split("_")[1]
    if tag not in ("abeam", "front_bellD", "iowa"):
        continue
    jag, shim, jit, noi, med = analyse(p)
    rows.append((note, tag, jag, shim, jit, noi))
    print(
        f"{note:3s} {tag:12s} jag {jag:5.1f} dB  shimmer {shim:4.2f} dB  jitter {jit:5.2f} c  "
        f"between {noi:6.1f} dB   h1-h12 " + " ".join(f"{v - med.max():5.0f}" for v in med[:12])
    )
