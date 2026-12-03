"""The real violin to compare with (docs/VIOLIN_PLAN.md, "Tone"): the University of Iowa MIS
violin (web: https://theremin.music.uiowa.edu/MISviolin.html), anechoic, a Neumann KM 84 at 5
feet, 16 bit / 44.1 kHz mono, arco, pp / mf / ff, each string's notes chromatically in its
own files (``Violin.arco.<dyn>.sul<S>.<from><to>.aiff``), concert pitch. Downloaded to the
untracked ``real instrument samples/Iowa MIS violin/``. The pages don't say whether the
notes have vibrato; ``vibrato_cents`` measures it.

Built on varimu.woodwind.reference (its note finder and tone measure).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np

from varimu.woodwind import reference as wr

ROOT = wr.SAMPLES / "Iowa MIS violin"
PREFIX = "Violin.arco"
_NAMES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def midi_of(name: str) -> int:
    m = re.fullmatch(r"([A-G])(b|#)?(\d)", name)
    if m is None:
        raise ValueError(name)
    pc = _NAMES[m.group(1)] + {"b": -1, "#": 1, None: 0}[m.group(2)]
    return 12 * (int(m.group(3)) + 1) + pc


def files(dyn: str) -> dict[str, range]:
    """'sulG.G3B3' -> the MIDI notes in it, for one dynamic."""
    out = {}
    for p in sorted(ROOT.glob(f"{PREFIX}.{dyn}.sul*.aiff")):
        key = p.name[len(PREFIX) + len(dyn) + 2 : -len(".aiff")]
        rng = key.split(".", 1)[1]
        parts = re.findall(r"[A-G][b#]?\d", rng)
        lo = midi_of(parts[0])
        hi = midi_of(parts[-1])
        out[key] = range(lo, hi + 1)
    return out


def string_set(dyn: str) -> wr.Set:
    return wr.Set(ROOT, PREFIX, files(dyn))


def reference_tones(dyn: str, verify_cents: float = 50.0) -> dict[tuple[str, int], wr.Tone]:
    """(string, midi) -> the held note's tone, for the notes whose f0 checks."""
    kind = string_set(dyn)
    out = {}
    for key in kind.octaves:
        for m, seg in wr.notes(dyn, key, kind).items():
            t = wr.tone(seg, 44100.0, wr.hz(m))
            if abs(1200 * np.log2(t.f0_hz / wr.hz(m))) < verify_cents:
                out[(key.split(".")[0][3:], m)] = t
    return out


def vibrato_cents(x: np.ndarray, fs: float, f0: float) -> float:
    """The rms deviation of a held note's pitch track (cents), 20 ms frames."""
    from varimu.woodwind.air import yin_track

    _t, f, _ = yin_track(x, fs, fmin=0.7 * f0, fmax=1.4 * f0, frame_s=0.02, hop_s=0.005)
    f = f[np.isfinite(f)]
    if f.size < 10:
        return float("nan")
    c = 1200 * np.log2(f / np.median(f))
    return float(np.sqrt(np.mean(c * c)))


# -- pizzicato (docs/VIOLIN_PLAN.md "Pizzicato"): the same site's pizz files
# (``Violin.pizz.<dyn>.sul<S>.<from><to>.aiff``, the same microphone and room), fetched
# 2026-11-30 to the untracked ``real instrument samples/Iowa MIS violin pizz/``. Each note is
# plucked once and left to ring (4-7 s apart, the file gated to digital silence between notes).
PIZZ_ROOT = wr.SAMPLES / "Iowa MIS violin pizz"
PIZZ_PREFIX = "Violin.pizz"
PIZZ_ONSET_DB = -25.0  # an onset's peak re the file's: quieter rises are knocks and noises


def pizz_files(dyn: str) -> dict[str, range]:
    """'sulD.D4Ab4' -> the MIDI notes in it, for one dynamic."""
    out = {}
    for p in sorted(PIZZ_ROOT.glob(f"{PIZZ_PREFIX}.{dyn}.sul*.aiff")):
        key = p.name[len(PIZZ_PREFIX) + len(dyn) + 2 : -len(".aiff")]
        parts = re.findall(r"[A-G][b#]?\d", key.split(".", 1)[1])
        out[key] = range(midi_of(parts[0]), midi_of(parts[-1]) + 1)
    return out


def onsets(x: np.ndarray, fs: float, min_gap_s: float = 0.8, rise_db: float = 15.0) -> list[int]:
    """Sample indices of plucks: the 10 ms envelope rising ``rise_db`` within 30 ms to a peak
    above ``PIZZ_ONSET_DB`` re the signal's, at least ``min_gap_s`` apart (the first sample of
    the rise)."""
    hop = int(0.01 * fs)
    env = np.sqrt(np.convolve(x * x, np.ones(hop) / hop, "same"))[::hop]
    db = 20 * np.log10(np.maximum(env, 1e-12) / max(env.max(), 1e-12))
    out = []
    for i in range(3, db.size):
        if db[i] - db[i - 3] > rise_db and db[i : i + 5].max() > PIZZ_ONSET_DB:
            if not out or i - out[-1] > min_gap_s / 0.01:
                out.append(i)
    # back up to where the rise starts
    res = []
    for i in out:
        j = i
        while j > 0 and db[j - 1] < db[j] - 0.5 and db[j] > db[i] - 30:
            j -= 1
        res.append(max(j - 1, 0) * hop)
    return res


def pizz_notes(dyn: str) -> dict[tuple[str, int], np.ndarray]:
    """(string, midi) -> one pluck from its onset to the next onset (or the file's end), at
    44.1 kHz; each onset is assigned the file's note nearest its measured pitch (within 60 c),
    the first such onset kept."""
    import soundfile as sf

    from varimu.woodwind.air import yin_track

    out = {}
    for key, rng in pizz_files(dyn).items():
        x, fs = sf.read(PIZZ_ROOT / f"{PIZZ_PREFIX}.{dyn}.{key}.aiff")
        if x.ndim > 1:
            x = x.mean(axis=1)
        ons = onsets(x, fs)
        string = key.split(".")[0][3:]
        for k, a in enumerate(ons):
            b = ons[k + 1] if k + 1 < len(ons) else x.size
            seg = x[a:b]
            fmin = wr.hz(rng[0]) * 0.8
            fmax = wr.hz(rng[-1]) * 1.25
            lo = int(0.05 * fs)
            _t, f, _ = yin_track(seg[lo : lo + int(0.5 * fs)], fs, fmin=fmin, fmax=fmax)
            f = f[np.isfinite(f)]
            if f.size < 5:
                continue
            m = 69 + 12 * np.log2(np.median(f) / 440.0)
            mi = int(round(m))
            if mi in rng and abs(m - mi) < 0.6 and (string, mi) not in out:
                out[(string, mi)] = seg
    return out


@dataclass
class Pluck:
    """A plucked note measured from its onset: the broadband level's decay (``t20_s`` from the
    10 ms envelope's peak to 20 dB below it; ``t60_s`` from a line fitted over -5 .. -35 dB or
    the floor + 10 dB), each harmonic's T60 (its own envelope, fitted over its first 25 dB),
    the first 100 ms's harmonics re the strongest and the spectral centroid (harmonic
    numbers), and the peak's rms level (the first 50 ms)."""

    f0_hz: float
    t20_s: float
    t60_s: float
    harmonic_t60_s: list
    early_harmonics_db: list
    early_centroid_h: float
    peak_rms: float


PLUCK_HARMONICS = 12


def _line_t60(db: np.ndarray, dt: float, top: float, bottom: float) -> float:
    i0 = int(np.argmax(db))
    seg = db[i0:] - db[i0]
    ok = (seg <= top) & (seg >= bottom)
    idx = np.flatnonzero(ok)
    if idx.size < 4:
        return float("nan")
    # the first contiguous run through the window
    stop = idx[0]
    while stop + 1 < seg.size and seg[stop + 1] >= bottom:
        stop += 1
    t = np.arange(idx[0], stop + 1) * dt
    y = seg[idx[0] : stop + 1]
    slope = np.polyfit(t, y, 1)[0]
    return float(-60.0 / slope) if slope < 0 else float("inf")


def pluck_measure(x: np.ndarray, fs: float, f0_guess: float) -> Pluck:
    x = np.asarray(x, dtype=float)
    hop = int(0.01 * fs)
    env = np.sqrt(np.convolve(x * x, np.ones(hop) / hop, "same"))[::hop]
    db = 20 * np.log10(np.maximum(env, 1e-12))
    i0 = int(np.argmax(db))
    floor = float(np.percentile(db[i0:], 5)) if db.size > i0 + 10 else db[i0] - 80
    below = np.flatnonzero(db[i0:] < db[i0] - 20)
    t20 = float(below[0] * 0.01) if below.size else float("nan")
    bottom = max(-35.0, floor - db[i0] + 10.0)
    t60 = _line_t60(db, 0.01, -5.0, bottom)
    # early spectrum
    n = int(0.1 * fs)
    a = max(i0 * hop - hop, 0)
    seg = x[a : a + n] * np.hanning(min(n, x.size - a))
    nfft = 1 << 16
    spec = np.abs(np.fft.rfft(seg, nfft)) ** 2
    f = np.fft.rfftfreq(nfft, 1 / fs)
    w = (f > 0.94 * f0_guess) & (f < 1.06 * f0_guess)
    f0 = float(f[w][np.argmax(spec[w])])
    hs = []
    for h in range(1, PLUCK_HARMONICS + 1):
        w = (f > h * f0 * 0.98) & (f < h * f0 * 1.02)
        hs.append(float(spec[w].max()) if np.any(w) else 1e-30)
    hdb = 10 * np.log10(np.maximum(hs, 1e-30))
    ww = (f >= 50) & (f < 16000)
    centroid = float(np.sum(f[ww] * spec[ww]) / np.sum(spec[ww]) / f0)
    # each harmonic's decay (a +-2.5 % band around it)
    from scipy import signal as _sg

    ht60 = []
    for h in range(1, 7):
        fc = h * f0
        if fc * 1.03 > fs / 2:
            ht60.append(float("nan"))
            continue
        sos = _sg.butter(2, (fc * 0.975, fc * 1.025), "bandpass", fs=fs, output="sos")
        y = _sg.sosfiltfilt(sos, x)
        e = np.sqrt(np.convolve(y * y, np.ones(hop) / hop, "same"))[::hop]
        edb = 20 * np.log10(np.maximum(e, 1e-12))
        j0 = int(np.argmax(edb))
        fl = float(np.percentile(edb[j0:], 5)) if edb.size > j0 + 10 else edb[j0] - 80
        ht60.append(_line_t60(edb, 0.01, -3.0, max(-28.0, fl - edb[j0] + 10.0)))
    peak = float(np.sqrt(np.mean(x[a : a + int(0.05 * fs)] ** 2)))
    return Pluck(f0, t20, t60, ht60, list(hdb - hdb.max()), centroid, peak)
