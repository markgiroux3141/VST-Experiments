"""Measure the YouTube Novachord recording against our renders.

usage: python analyze_real.py FILE [FILE ...]
"""

import sys

import numpy as np
import soundfile as sf
from scipy import signal


def load(path):
    x, fs = sf.read(path, dtype="float64", always_2d=True)
    corr = None
    if x.shape[1] == 2:
        a, b = x[:, 0], x[:, 1]
        corr = float(np.corrcoef(a, b)[0, 1])
        side = 20 * np.log10(np.std(a - b) / np.std(a + b) + 1e-12)
    else:
        side = None
    x = x.mean(axis=1)
    return x / (np.sqrt(np.mean(x**2)) or 1), fs, corr, side


def db(v):
    return 20 * np.log10(np.maximum(v, 1e-12))


def thirds(x, fs):
    f, p = signal.welch(x, fs, nperseg=16384)
    centres = 1000 * 2 ** (np.arange(-16, 14) / 3)
    out = []
    for c in centres:
        m = (f >= c / 2 ** (1 / 6)) & (f < c * 2 ** (1 / 6))
        out.append(10 * np.log10(p[m].sum() + 1e-30) if m.any() else np.nan)
    out = np.array(out)
    return centres, out - np.nanmax(out)


def frames_rms(x, fs, win_s=0.05):
    n = int(win_s * fs)
    k = len(x) // n
    return np.sqrt(np.mean(x[: k * n].reshape(k, n) ** 2, axis=1))


def noise_floor(x, fs):
    r = frames_rms(x, fs)
    sounding = r > 10 ** (-40 / 20) * np.median(r)
    floor = np.percentile(db(r), 3)
    loud = np.percentile(db(r[sounding]), 50)
    # the quietest 2% of frames' spectrum: hum lines
    n = int(0.05 * fs)
    idx = np.argsort(r)[: max(4, len(r) // 50)]
    seg = np.concatenate([x[i * n : (i + 1) * n] for i in idx])
    f, p = signal.welch(seg, fs, nperseg=min(len(seg), 8192))
    hum = {}
    for h in (50, 60, 100, 120, 180, 240):
        m = (f > h - 3) & (f < h + 3)
        around = (f > h - 30) & (f < h + 30) & ~m
        hum[h] = round(10 * np.log10(p[m].max() / np.median(p[around])), 1)
    return floor, loud, hum


def peaks_track(x, fs, fmin=120, fmax=2000):
    """The strongest spectral peak per frame, refined (Hz), and its magnitude (dB)."""
    nfft, hop = 8192, 256
    f, t, z = signal.stft(x, fs, nperseg=nfft, noverlap=nfft - hop, window="hann")
    mag = np.abs(z)
    lo, hi = np.searchsorted(f, fmin), np.searchsorted(f, fmax)
    band = mag[lo:hi]
    k = np.argmax(band, axis=0) + lo
    fr, amp = [], []
    for j, i in enumerate(k):
        a, b, c = np.log(mag[i - 1 : i + 2, j] + 1e-12)
        d = 0.5 * (a - c) / (a - 2 * b + c) if (a - 2 * b + c) != 0 else 0.0
        fr.append((i + d) * fs / nfft)
        amp.append(20 * np.log10(mag[i, j] + 1e-12))
    return np.array(t), np.array(fr), np.array(amp), fs / hop


def vibrato(x, fs):
    """Rate and depth from stretches where the strongest peak holds one note > 0.6 s."""
    t, fr, amp, frate = peaks_track(x, fs)
    cents = 1200 * np.log2(fr / 440.0)
    rates, depths, am = [], [], []
    i = 0
    n_min = int(0.6 * frate)
    while i < len(cents) - n_min:
        j = i
        while j + 1 < len(cents) and abs(cents[j + 1] - cents[i]) < 60:
            j += 1
        if j - i >= n_min:
            c = cents[i : j + 1]
            c = signal.detrend(c)
            a = signal.detrend(amp[i : j + 1])
            spec = np.abs(np.fft.rfft(c * np.hanning(len(c)), 8 * len(c)))
            ff = np.fft.rfftfreq(8 * len(c), 1 / frate)
            m = (ff > 3) & (ff < 12)
            if m.any():
                rates.append(ff[m][np.argmax(spec[m])])
                b, a_ = signal.butter(2, [3 / (frate / 2), 12 / (frate / 2)], "band")
                cf = signal.filtfilt(b, a_, c) if len(c) > 30 else c
                depths.append(2 * np.sqrt(2) * np.std(cf))  # peak to peak of a sine
                af = signal.filtfilt(b, a_, a) if len(a) > 30 else a
                am.append(2 * np.sqrt(2) * np.std(af))
        i = j + 1
    return np.array(rates), np.array(depths), np.array(am)


def tuning(x, fs):
    """Every strong spectral peak's distance from 12-TET at A440 (cents), per pitch class."""
    f, t, z = signal.stft(x, fs, nperseg=16384, noverlap=16384 - 2048)
    mag = np.abs(z)
    devs, pcs = [], []
    lo, hi = np.searchsorted(f, 100), np.searchsorted(f, 1200)
    for j in range(mag.shape[1]):
        col = mag[:, j]
        thr = col[lo:hi].max() * 10 ** (-12 / 20)
        pk = signal.find_peaks(col[lo:hi], height=thr, distance=8)[0] + lo
        for i in pk:
            a, b, c = np.log(col[i - 1 : i + 2] + 1e-12)
            d = 0.5 * (a - c) / (a - 2 * b + c)
            fr = (i + d) * fs / 16384
            semis = 12 * np.log2(fr / 440.0)
            near = np.round(semis)
            devs.append(100 * (semis - near))
            pcs.append(int(near) % 12)
    devs, pcs = np.array(devs), np.array(pcs)
    ang = np.exp(2j * np.pi * devs / 100)
    offset = 100 * np.angle(ang.mean()) / (2 * np.pi)
    per = {}
    names = ["A", "A#", "B", "C", "C#", "D", "D#", "E", "F", "F#", "G", "G#"]
    for p in range(12):
        m = pcs == p
        if m.sum() > 20:
            per[names[p]] = round(100 * np.angle(ang[m].mean()) / (2 * np.pi) - offset, 1)
    return offset, per


def dynamics(x, fs):
    r = frames_rms(x, fs, 0.4)
    d = db(r[r > np.percentile(r, 20)])
    return np.percentile(d, 95) - np.percentile(d, 10)


def decay_after_end(x, fs):
    """The fall after the last loud frame (dB/s over the first 20 dB): release and room."""
    r = db(frames_rms(x, fs, 0.02))
    peak = np.max(r)
    last = np.where(r > peak - 15)[0][-1]
    tail = r[last:]
    end = np.where(tail < tail[0] - 25)[0]
    if not len(end):
        return None
    seg = tail[: end[0]]
    tt = np.arange(len(seg)) * 0.02
    slope = np.polyfit(tt, seg, 1)[0]
    return round(-60 / slope, 2) if slope < 0 else None


for path in sys.argv[1:]:
    x, fs, corr, side = load(path)
    print(f"\n=== {path.split('/')[-1]}  ({fs} Hz, {len(x) / fs:.1f} s)")
    if corr is not None:
        print(f"  stereo: L/R correlation {corr:.3f}, side re mid {side:.1f} dB")
    c, b = thirds(x, fs)
    keep = [(cc, bb) for cc, bb in zip(c, b, strict=True) if 40 <= cc <= 16000]
    print("  third octaves (dB re max): " + " ".join(f"{cc:.0f}:{bb:.0f}" for cc, bb in keep))
    floor, loud, hum = noise_floor(x, fs)
    print(
        f"  floor (3rd pct of 50 ms) {floor - loud:.1f} dB re the median sounding frame; hum lines dB over their neighbourhood {hum}"  # noqa: E501
    )
    print(f"  dynamics (95th - 10th pct, 400 ms) {dynamics(x, fs):.1f} dB")
    rates, depths, am = vibrato(x, fs)
    if len(rates):
        print(
            f"  vibrato on {len(rates)} held stretches: rate median {np.median(rates):.2f} Hz (IQR {np.percentile(rates, 25):.2f}-{np.percentile(rates, 75):.2f}), depth p-p median {np.median(depths):.1f} c (IQR {np.percentile(depths, 25):.1f}-{np.percentile(depths, 75):.1f}), AM p-p median {np.median(am):.2f} dB"  # noqa: E501
        )
    off, per = tuning(x, fs)
    print(f"  tuning: offset from A440 {off:+.1f} c; pitch classes re offset {per}")
    print(f"  end decay RT60-equivalent {decay_after_end(x, fs)} s")
