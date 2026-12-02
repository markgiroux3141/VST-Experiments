"""A tone measured frame by frame, for passages and held notes alike
(docs/fable/FLUTE_TONE_FABLE.md "A metric that tracks the ear").

The searches' ``flute_embouchure.measure`` reads one Welch spectrum of a held note: h1-h8 re the
strongest and four wide bands. It can't see what happens above h8, inside a band, or in time.
Here every 10 ms frame of any audio (a passage in a room, an anechoic note, a render) gives:

- the pitch (``performance.align.pitch_track``'s YIN) and whether the frame is steady;
- every harmonic up to 16 kHz (peak power within +-3 % of k f0) and the power between them;
- from those: the tristimulus, the spectral centroid, the odd / even balance, the roll-off, the
  noise share per band.

Frames are pooled per note (the pitch rounded to a semitone), so a passage needs no score and a
model passage compares with a player's recording of the same notes or with single notes.
Time measures (``flutter``) read the frames' sequence: how much each harmonic moves from frame
to frame, and how it moves with the vibrato.

Nothing here is in the render cache key.
"""

from __future__ import annotations

import math
import warnings
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy import signal

from varimu.performance import align

FS = 48_000  # everything is resampled to this
NFFT = 4096  # 85 ms Hann at 48 kHz: 11.7 Hz bins, harmonics of a 247 Hz note well apart
HOP = 480  # 10 ms
FMAX = 16_000.0
N_H = 24  # harmonics kept per frame (NaN above FMAX)
# Bands for the noise between the harmonics and for the long-term spectrum (Hz).
NOISE_BANDS = ((200, 1000), (1000, 2000), (2000, 4000), (4000, 8000), (8000, 16000))
# Bins either side of a harmonic's peak left out of the noise: a Hann window's side lobes within
# +-3 bins put a clean tone's "noise" at -41 dB re the tone; +-6 bins (+-70 Hz) at -54.
MASK = 6
STEADY_SEMITONES = 0.35  # a frame is steady when the pitch +-30 ms stays within this
STEADY_FRAMES = 3  # frames either side (x 10 ms)


def load(path: Path | str) -> np.ndarray:
    """Any audio file as mono float at FS."""
    import soundfile as sf

    x, fs = sf.read(str(path))
    if x.ndim > 1:
        x = x.mean(axis=1)
    if int(fs) != FS:
        g = math.gcd(int(fs), FS)
        x = signal.resample_poly(x, FS // g, int(fs) // g)
    return np.asarray(x, float)


@dataclass
class Frames:
    """Per 10 ms frame: time, pitch (MIDI, NaN unvoiced), steady flag, harmonics' power
    (frames x N_H, linear, NaN above FMAX), the noise power between harmonics per NOISE_BANDS,
    the total power 50 Hz-16 kHz."""

    t_s: np.ndarray
    midi: np.ndarray
    steady: np.ndarray
    harm: np.ndarray
    noise: np.ndarray
    total: np.ndarray


def frames(x: np.ndarray, fmin: float = 230.0, fmax: float = 2500.0) -> Frames:
    """``x`` at FS. The harmonics are read at the frame's own pitch, so vibrato and a room's
    detuning don't smear them."""
    x = np.asarray(x, float)
    tr = align.pitch_track(x, FS, fmin=fmin, fmax=fmax, hop_s=0.005)
    n = max(0, (x.size - NFFT) // HOP)
    win = np.hanning(NFFT)
    fr = np.fft.rfftfreq(NFFT, 1 / FS)
    df = fr[1]
    t = (np.arange(n) * HOP + NFFT / 2) / FS
    # The pitch at each frame's centre: the median of the track +-10 ms (the track hops 5 ms).
    k = np.clip(np.searchsorted(tr.t_s, t), 2, max(tr.t_s.size - 3, 2))
    if tr.t_s.size < 6:
        midi = np.full(n, np.nan)
    else:
        stack = np.stack([tr.midi[k + d] for d in (-2, -1, 0, 1, 2)])
        ok = np.sum(np.isfinite(stack), axis=0) >= 4
        with np.errstate(all="ignore"), warnings.catch_warnings():
            warnings.simplefilter("ignore")
            midi = np.where(ok, np.nanmedian(stack, axis=0), np.nan)
    steady = np.zeros(n, bool)
    for i in range(STEADY_FRAMES, n - STEADY_FRAMES):
        w = midi[i - STEADY_FRAMES : i + STEADY_FRAMES + 1]
        steady[i] = bool(np.all(np.isfinite(w)) and np.ptp(w) < STEADY_SEMITONES)
    harm = np.full((n, N_H), np.nan)
    noise = np.zeros((n, len(NOISE_BANDS)))
    total = np.zeros(n)
    band_masks = [(fr >= lo) & (fr < hi) for lo, hi in NOISE_BANDS]
    all_mask = (fr >= 50) & (fr < FMAX)
    for i in range(n):
        seg = x[i * HOP : i * HOP + NFFT]
        sp = np.abs(np.fft.rfft((seg - seg.mean()) * win)) ** 2
        total[i] = sp[all_mask].sum()
        if not np.isfinite(midi[i]):
            continue
        f0 = 440.0 * 2 ** ((midi[i] - 69) / 12)
        # Refine f0 on the fundamental's peak (parabola in log power).
        lo, hi = int(0.94 * f0 / df), int(1.06 * f0 / df) + 1
        j = lo + int(np.argmax(sp[lo : hi + 1]))
        if 1 <= j < sp.size - 1:
            la, lb, lc = np.log(sp[j - 1 : j + 2] + 1e-300)
            den = la - 2 * lb + lc
            off = 0.5 * (la - lc) / den if den else 0.0
            f0 = (j + min(max(off, -1.0), 1.0)) * df
        is_harm = np.zeros(fr.size, bool)
        for h in range(1, N_H + 1):
            fh = h * f0
            if fh > FMAX:
                break
            half = max(2, int(math.ceil(0.03 * fh / df)))
            c = int(round(fh / df))
            a, b = max(c - half, 1), min(c + half + 1, sp.size)
            p = a + int(np.argmax(sp[a:b]))
            # A Hann peak's power: the bins +-2 around it (its main lobe).
            harm[i, h - 1] = sp[max(p - 2, 0) : p + 3].sum()
            is_harm[max(p - MASK, 0) : p + MASK + 1] = True
        for b, m in enumerate(band_masks):
            free = m & ~is_harm
            # The noise per band, scaled to the whole band's width (the harmonics' bins left out).
            share = max(free.sum(), 1) / max(m.sum(), 1)
            noise[i, b] = sp[free].sum() / share
    return Frames(t, midi, steady, harm, noise, total)


def _db(v: np.ndarray | float) -> np.ndarray:
    return 10 * np.log10(np.maximum(v, 1e-30))


def describe(harm: np.ndarray, noise: np.ndarray, total: np.ndarray, f0: float) -> dict:
    """One note's frames pooled (power means): the descriptors the write-up compares."""
    with np.errstate(all="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore")
        h = np.nanmean(harm, axis=0)
    h = np.where(np.isfinite(h), h, 0.0)
    hs = h.sum()
    k = np.arange(1, N_H + 1)
    fk = k * f0
    out = {
        "f0_hz": float(f0),
        "frames": int(harm.shape[0]),
        # Harmonics re h1, dB.
        "h_db": np.round(_db(h) - _db(h[0]), 2).tolist(),
        # Tristimulus (Pollard & Jansson 1982): the fundamental, h2-h4, h5 and up.
        "t1": float(h[0] / hs),
        "t2": float(h[1:4].sum() / hs),
        "t3": float(h[4:].sum() / hs),
        "centroid_hz": float(np.sum(fk * h) / hs),
        "centroid_h": float(np.sum(k * h) / hs),
        # Odd harmonics from h3 over even ones (h1 left out: it dominates either way), dB.
        "odd_even_db": float(_db(h[2::2].sum()) - _db(h[1::2].sum())),
        # The harmonics' power above 2 / 3 / 5 kHz re all harmonics, dB ("hardness").
        "above_2k_db": float(_db(h[fk > 2000].sum() / hs)),
        "above_3k_db": float(_db(h[fk > 3000].sum() / hs)),
        "above_5k_db": float(_db(h[fk > 5000].sum() / hs)),
        # h5 and up re h2-h4 (the plateau over the body), dB.
        "upper_re_body_db": float(_db(h[4:].sum()) - _db(h[1:4].sum())),
        # The noise between the harmonics per band re the harmonics' total, dB.
        "noise_db": np.round(_db(np.mean(noise, axis=0) / hs), 2).tolist(),
        "noise_total_db": float(_db(np.mean(noise, axis=0).sum() / hs)),
    }
    return out


def by_note(f: Frames, tuning: float | None = None, min_frames: int = 8) -> dict[int, dict]:
    """Steady frames pooled per note (MIDI). ``tuning``: semitones the recording sits off A440
    (None: the median of the steady frames' offsets)."""
    ok = f.steady & np.isfinite(f.midi)
    if not ok.any():
        return {}
    if tuning is None:
        tuning = float(np.median(f.midi[ok] - np.round(f.midi[ok])))
    note = np.round(f.midi - tuning)
    out = {}
    for m in np.unique(note[ok]):
        sel = ok & (note == m)
        if sel.sum() < min_frames:
            continue
        f0 = 440.0 * 2 ** ((float(np.median(f.midi[sel])) - 69) / 12)
        d = describe(f.harm[sel], f.noise[sel], f.total[sel], f0)
        d.update(flutter(f, sel))
        out[int(m)] = d
    return out


def flutter(f: Frames, sel: np.ndarray, min_run: int = 30) -> dict:
    """How a note moves in time, over its steady runs of at least ``min_run`` frames (0.3 s):

    - ``jitter_c``: the pitch's frame-to-frame movement faster than vibrato (the track high-passed
      at 12 Hz), cents rms;
    - ``vib_c``: the pitch's movement at 4-8 Hz, cents rms; ``vib_hz`` its rate;
    - ``shimmer_h1_db`` / ``shimmer_up_db``: the level of h1 and of h3 and up, high-passed at 12 Hz,
      dB rms (the micro-variation a turbulent jet gives a real tone);
    - ``vib_h1_db`` / ``vib_up_db``: the same levels at 4-8 Hz, dB rms: a real flute's vibrato
      moves the upper harmonics far more than the fundamental;
    - ``bright_per_c``: dB of upper-harmonic level per cent of pitch at the vibrato rate, signed
      (the regression's slope): how the brightness follows the pitch;
    - ``vib_h_db``: h1-h5's levels at 4-8 Hz, each dB rms.
    """
    idx = np.flatnonzero(sel)
    if idx.size == 0:
        return {}
    runs = np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1)
    runs = [r for r in runs if r.size >= min_run]
    if not runs:
        return {}
    fs_f = FS / HOP
    hp = signal.butter(2, 12.0, "highpass", fs=fs_f, output="sos")
    bp = signal.butter(2, (4.0, 8.0), "bandpass", fs=fs_f, output="sos")
    acc: dict[str, list] = {
        k: []
        for k in (
            "jit",
            "vib",
            "sh1",
            "shu",
            "vh1",
            "vhu",
            "slope_n",
            "slope_d",
            "rate",
            "w",
            "vhn",
        )
    }
    for r in runs:
        c = 100 * (f.midi[r] - np.mean(f.midi[r]))
        h1 = _db(f.harm[r, 0])
        up = _db(np.nansum(f.harm[r, 2:], axis=1))
        c_v = signal.sosfiltfilt(bp, c)
        u_v = signal.sosfiltfilt(bp, up - up.mean())
        trim = slice(5, -5)
        acc["jit"].append(np.mean(signal.sosfiltfilt(hp, c)[trim] ** 2))
        acc["vib"].append(np.mean(c_v[trim] ** 2))
        acc["sh1"].append(np.mean(signal.sosfiltfilt(hp, h1 - h1.mean())[trim] ** 2))
        acc["shu"].append(np.mean(signal.sosfiltfilt(hp, up - up.mean())[trim] ** 2))
        acc["vh1"].append(np.mean(signal.sosfiltfilt(bp, h1 - h1.mean())[trim] ** 2))
        acc["vhu"].append(np.mean(u_v[trim] ** 2))
        per = []
        for n in range(5):
            hn = _db(f.harm[r, n])
            hn = np.where(np.isfinite(hn), hn, np.nanmean(hn) if np.isfinite(hn).any() else 0.0)
            per.append(np.mean(signal.sosfiltfilt(bp, hn - hn.mean())[trim] ** 2))
        acc["vhn"].append(per)
        acc["slope_n"].append(np.sum(c_v[trim] * u_v[trim]))
        acc["slope_d"].append(np.sum(c_v[trim] ** 2))
        sp = np.abs(np.fft.rfft(c_v * np.hanning(c_v.size), 1024))
        fr = np.fft.rfftfreq(1024, 1 / fs_f)
        acc["rate"].append(fr[int(np.argmax(sp))])
        acc["w"].append(r.size)
    w = np.asarray(acc["w"], float)

    def rms(key: str) -> float:
        return float(np.sqrt(np.sum(w * np.asarray(acc[key])) / w.sum()))

    return {
        "runs": len(runs),
        "jitter_c": rms("jit"),
        "vib_c": rms("vib"),
        "vib_hz": float(np.sum(w * np.asarray(acc["rate"])) / w.sum()),
        "shimmer_h1_db": rms("sh1"),
        "shimmer_up_db": rms("shu"),
        "vib_h1_db": rms("vh1"),
        "vib_up_db": rms("vhu"),
        "bright_per_c": float(np.sum(acc["slope_n"]) / max(np.sum(acc["slope_d"]), 1e-12)),
        # Each of h1-h5's level at the vibrato rate, dB rms (Fletcher 1975 Table I's delta_n: a
        # sinusoidal index delta is ~6.1 delta dB rms).
        "vib_h_db": np.sqrt(np.sum(w[:, None] * np.asarray(acc["vhn"]), axis=0) / w.sum()).tolist(),
    }


def held(x: np.ndarray, midi_hint: int | None = None) -> dict | None:
    """A single held note at FS: its strongest note's descriptors."""
    notes = by_note(frames(x))
    if not notes:
        return None
    if midi_hint is not None and midi_hint in notes:
        return notes[midi_hint]
    return max(notes.values(), key=lambda d: d["frames"])


# --- notes at known times (a score-aligned passage) -----------------------------------------


def stft(x: np.ndarray) -> np.ndarray:
    """The power spectrum per 10 ms frame (frames x bins, float32), ``frames``'s window."""
    n = max(0, (x.size - NFFT) // HOP)
    win = np.hanning(NFFT)
    out = np.empty((n, NFFT // 2 + 1), np.float32)
    for i in range(n):
        seg = x[i * HOP : i * HOP + NFFT]
        out[i] = np.abs(np.fft.rfft((seg - seg.mean()) * win)) ** 2
    return out


def frame_time(i: int | np.ndarray) -> np.ndarray:
    return (np.asarray(i) * HOP + NFFT / 2) / FS


def at_pitch(sp: np.ndarray, f0_guess: float, search: float = 0.05) -> dict | None:
    """One frame's spectrum read at a known note: the fundamental's peak within +-``search`` of
    the guess, the harmonics, the noise between them per band, and the **half-harmonics** (the
    peaks at 0.5, 1.5, 2.5, 3.5 f0: the octave below sounding under the note), each as power."""
    df = FS / NFFT
    lo, hi = int((1 - search) * f0_guess / df), int((1 + search) * f0_guess / df) + 1
    j = lo + int(np.argmax(sp[lo : hi + 1]))
    f0 = j * df
    if 1 <= j < sp.size - 1:
        la, lb, lc = np.log(sp[j - 1 : j + 2].astype(float) + 1e-300)
        den = la - 2 * lb + lc
        off = 0.5 * (la - lc) / den if den else 0.0
        f0 = (j + min(max(off, -1.0), 1.0)) * df
    fr = np.arange(sp.size) * df
    harm = np.full(N_H, np.nan)
    is_harm = np.zeros(sp.size, bool)
    for h in range(1, N_H + 1):
        fh = h * f0
        if fh > FMAX:
            break
        half = max(2, int(math.ceil(0.02 * fh / df)))
        c = int(round(fh / df))
        a, b = max(c - half, 1), min(c + half + 1, sp.size)
        pk = a + int(np.argmax(sp[a:b]))
        harm[h - 1] = float(sp[max(pk - 2, 0) : pk + 3].sum())
        is_harm[max(pk - MASK, 0) : pk + MASK + 1] = True
    sub = []
    for h in (0.5, 1.5, 2.5, 3.5):
        c = int(round(h * f0 / df))
        a, b = max(c - 2, 1), min(c + 3, sp.size)
        pk = a + int(np.argmax(sp[a:b]))
        sub.append(float(sp[max(pk - 2, 0) : pk + 3].sum()))
    noise = []
    for lo_hz, hi_hz in NOISE_BANDS:
        m = (fr >= lo_hz) & (fr < hi_hz)
        free = m & ~is_harm
        noise.append(float(sp[free].sum()) / (max(free.sum(), 1) / max(m.sum(), 1)))
    total = float(sp[(fr >= 50) & (fr < FMAX)].sum())
    return {"f0": f0, "harm": harm, "sub": np.asarray(sub), "noise": np.asarray(noise),
            "total": total}  # fmt: skip


def note(spec: np.ndarray, t0: float, t1: float, f0_guess: float, skip_s: float = 0.05,
         tail_s: float = 0.03) -> dict | None:  # fmt: skip
    """A note sounding from t0 to t1 (s) in a passage's ``stft``: its descriptors over the
    frames whose 85 ms window lies mostly inside the note, the attack's first ``skip_s`` left
    out. None for notes too short to hold a frame (< ~0.13 s)."""
    i0 = int(math.ceil(((t0 + skip_s) * FS - NFFT * 0.25) / HOP))
    i1 = int(math.floor(((t1 - tail_s) * FS - NFFT * 0.75) / HOP))
    i0, i1 = max(i0, 0), min(i1, spec.shape[0] - 1)
    if i1 < i0:
        return None
    rows = [at_pitch(spec[i], f0_guess) for i in range(i0, i1 + 1)]
    harm = np.stack([r["harm"] for r in rows])
    noise = np.stack([r["noise"] for r in rows])
    total = np.asarray([r["total"] for r in rows])
    f0 = float(np.median([r["f0"] for r in rows]))
    d = describe(harm, noise, total, f0)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        hs = float(np.nansum(np.nanmean(harm, axis=0)))
    sub = np.mean(np.stack([r["sub"] for r in rows]), axis=0)
    # The octave below: the half-harmonics' power re the harmonics', and re the noise a bin
    # between the harmonics carries (a tonal half-harmonic stands well over it).
    d["sub_db"] = float(_db(sub.sum() / hs))
    d["sub_half_db"] = float(_db(sub[0] / hs))
    d["level_db"] = float(_db(np.mean(total)))
    d["cents"] = float(1200 * math.log2(f0 / f0_guess))
    return d


def ltas(
    x: np.ndarray, bands_per_octave: int = 3, fmin: float = 200.0
) -> tuple[np.ndarray, np.ndarray]:
    """The long-term average spectrum in fractional-octave bands (centres Hz, dB re the total)."""
    f, p = signal.welch(x, FS, nperseg=8192, window="hann")
    n = int(math.floor(bands_per_octave * math.log2(FMAX / fmin)))
    fc = fmin * 2 ** ((np.arange(n) + 0.5) / bands_per_octave)
    edges = fmin * 2 ** (np.arange(n + 1) / bands_per_octave)
    tot = p[(f >= fmin) & (f < edges[-1])].sum()
    lv = [p[(f >= a) & (f < b)].sum() / tot for a, b in zip(edges[:-1], edges[1:], strict=True)]
    return fc, _db(np.asarray(lv))
