"""Is the real oboe "smoother" than the model, and in what sense? (2026-12-04, a first check)

Usage: python -I scripts/oboe_smoothness.py reports/woodwind/oboe_radiation/r5_listen [--glob PAT]

Per file (loudness-matched; default glob ``r5_*_mf_*.wav``, the radiation session's set): f0 per
frame (refined peak), harmonic levels h1-h20 per frame, then
- envelope jaggedness: rms of the 2nd difference of the median harmonic levels (dB) over h1-h20;
- shimmer: per harmonic the frame-to-frame std of its level (dB), median over h1-h10;
- jitter: std of f0 over frames (cents), after removing a linear trend;
- noise between harmonics: energy outside +-f0/6 of every harmonic, re the harmonics', 0-8 kHz.
  Every harmonic below 8 kHz is masked (2026-12-04, scripts/oboe_source.py t1): the first version
  masked only h1-h20, so on C4 (h20 = 5.2 kHz) the model's strong h21-h30 read as "noise", +14 dB
  over Iowa; with all of them masked the model's C4 is ~3 dB cleaner than Iowa's.

``analyse_array(x, fs)`` is the same on an array (``middle``: the share of it kept, centred; the
files' frames are 4096 samples at their 48 kHz, ~85 ms, kept at any rate). Used by
``scripts/oboe_source.py``.
"""

import argparse
import sys
from pathlib import Path

import numpy as np

FRAME_S = 4096 / 48000


def _frames(x, n):
    hop = n // 2
    w = np.hanning(n)
    out = []
    for i in range(0, len(x) - n, hop):
        seg = x[i : i + n] * w
        if np.sqrt(np.mean(seg**2)) < 1e-4 * max(float(np.max(np.abs(x))), 1e-30) / 0.3:
            continue
        out.append(seg)
    return out


def analyse_array(x, fs, middle: float = 0.6, f0_hint: float | None = None):
    """(jaggedness dB, shimmer dB, jitter c, between dB, median harmonic levels h1-h20 dB)."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    lo = 0.5 - middle / 2
    x = x[int(lo * n) : int((lo + middle) * n)]
    nfr = int(round(FRAME_S * fs))
    segs = _frames(x, nfr)
    nfft = 8 * nfr
    f = np.fft.rfftfreq(nfft, 1 / fs)
    if f0_hint is None:
        spec = np.abs(np.fft.rfft(x * np.hanning(len(x)), 8 * len(x)))
        fw = np.fft.rfftfreq(8 * len(x), 1 / fs)
        cands = np.linspace(180, 1000, 4000)
        score = [sum(np.interp(k * c, fw, spec) for k in range(1, 6)) for c in cands]
        f0g = cands[int(np.argmax(score))]
    else:
        f0g = f0_hint
    levels, f0s, noise = [], [], []
    for seg in segs:
        S = np.abs(np.fft.rfft(seg, nfft))
        P = S**2
        ests = []
        for k in (1, 2, 3):
            m = (f > k * f0g * 0.97) & (f < k * f0g * 1.03)
            if m.any():
                ests.append(f[m][np.argmax(S[m])] / k)
        f0 = float(np.median(ests))
        f0s.append(f0)
        lv = []
        harm_mask = np.zeros_like(f, bool)
        for k in range(1, max(21, int(8000 / f0) + 2)):
            m = (f > (k - 1 / 6) * f0) & (f < (k + 1 / 6) * f0)
            harm_mask |= m
            if k <= 20:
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


def analyse(path):
    import soundfile as sf

    x, fs = sf.read(path)
    if x.ndim > 1:
        x = x.mean(axis=1)
    return analyse_array(x, fs)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--glob", default="r5_*_mf_*.wav")
    ap.add_argument("--all-tags", action="store_true", help="every file, not r5's three tags")
    a = ap.parse_args()
    for p in sorted(Path(a.root).glob(a.glob)):
        if "_mf_" in p.stem and not a.all_tags:
            tag = p.stem.split("_mf_")[1]
            note = p.stem.split("_")[1]
            if tag not in ("abeam", "front_bellD", "iowa"):
                continue
        else:
            note, tag = p.stem, ""
        jag, shim, jit, noi, med = analyse(p)
        print(
            f"{note:3s} {tag:12s} jag {jag:5.1f} dB  shimmer {shim:4.2f} dB  jitter {jit:5.2f} c  "
            f"between {noi:6.1f} dB   h1-h12 " + " ".join(f"{v - med.max():5.0f}" for v in med[:12])
        )


if __name__ == "__main__":
    main()
