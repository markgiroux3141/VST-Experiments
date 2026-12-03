"""The Philharmonia Orchestra's violin samples: a real violinist's articulations
(docs/VIOLIN_PLAN.md "Articulations from notation").

The orchestra's free sound samples (web: https://philharmonia.co.uk/audio-sound-samples/, the
"Strings" zip: https://philharmonia-assets.s3-eu-west-1.amazonaws.com/uploads/2020/02/12112005/
Strings.zip), recorded by the orchestra's players; licence: "free to use ... the only
restriction is they must not be sold or made available 'as is'", so they stay in the untracked
``real instrument samples/Philharmonia strings/violin/`` and are only measured here. One violin,
mono mp3 at 44.1 kHz, named ``violin_<note>_<length>_<dynamic>_<technique>.mp3`` (``As4`` = A#4;
lengths 025 / 05 / 1 / 15 seconds, ``long``, ``very-long``, ``phrase``). The techniques measured:
arco-tremolo (pp / mp / mf / ff), arco-major-trill (mp), arco-martele, arco-staccato,
arco-spiccato, arco-sul-ponticello, arco-sul-tasto, natural- / artificial-harmonic, con-sord,
arco-normal. The recording's distance and room are unknown (close, dry-ish): compare shapes and
rates, not absolute levels.

The measures take any mono pressure signal, so the model's takes go through the same functions.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy import signal

from varimu.woodwind import reference as wr

DIR = wr.SAMPLES / "Philharmonia strings" / "violin"
_RE = re.compile(r"violin_([A-G]s?\d)_([^_]+)_([^_]+)_(.+)\.mp3$")


@dataclass(frozen=True)
class Sample:
    path: Path
    note: str  # "A#4"
    midi: int
    length: str
    dynamic: str
    technique: str


def available() -> bool:
    return DIR.exists()


def samples(technique: str | None = None, dynamic: str | None = None) -> list[Sample]:
    out = []
    for p in sorted(DIR.glob("violin_*.mp3")):
        m = _RE.match(p.name)
        if not m:
            continue
        note, length, dyn, tech = m.groups()
        name = note.replace("s", "#")
        if (technique is None or tech == technique) and (dynamic is None or dyn == dynamic):
            out.append(Sample(p, name, _midi(name), length, dyn, tech))
    return out


def _midi(name: str) -> int:
    pcs = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
    pc = pcs[name[0]] + (1 if "#" in name else 0)
    return 12 * (int(name[-1]) + 1) + pc


def load(s: Sample) -> tuple[np.ndarray, float]:
    import soundfile as sf

    x, fs = sf.read(s.path)
    x = x if x.ndim == 1 else x.mean(axis=1)
    return x.astype(float), float(fs)


def envelope_db(x: np.ndarray, fs: float, win_s: float = 0.005, hop_s: float = 0.001):
    """(t_s, rms level in dB) on a ``hop_s`` grid over ``win_s`` windows."""
    w, h = max(int(win_s * fs), 1), max(int(hop_s * fs), 1)
    p = np.convolve(x * x, np.ones(w) / w, "same")[::h]
    return np.arange(p.size) * h / fs, 10 * np.log10(np.maximum(p, 1e-20))


def active(t: np.ndarray, db: np.ndarray, below_db: float = 20.0, trim_s: float = 0.15):
    """The span where the level is within ``below_db`` of its 95th percentile, its first and last
    ``trim_s`` left out (the attack and the release)."""
    top = np.percentile(db, 95)
    on = np.flatnonzero(db > top - below_db)
    if on.size == 0:
        return slice(0, 0)
    a, b = t[on[0]] + trim_s, t[on[-1]] - trim_s
    return slice(int(np.searchsorted(t, a)), int(np.searchsorted(t, b)))


def spectrum(x: np.ndarray, fs: float, f0: float, n_harm: int = 10) -> dict:
    """A held (or tremolo) note's long-term spectrum over its active span (Welch, 0.1 s Hann
    segments, so vibrato stays within each harmonic's band): ``harm_db`` each harmonic's power
    (+-3 % of n f0) in dB re the first ``n_harm``'s sum; ``floor_db`` the power between harmonics
    (the bands at (n + 1/2) f0, n = 1..8, +-3 %) re the mean harmonic's in those bands' range;
    ``centroid_hz`` the harmonics' power centroid."""
    t, db = envelope_db(x, fs)
    sl = active(t, db)
    i0, i1 = int(t[sl.start] * fs) if sl.stop > sl.start else 0, int(t[max(sl.stop - 1, 0)] * fs)
    y = x[i0:i1]
    nper = min(int(0.1 * fs), y.size)
    if nper < int(0.05 * fs):
        return {}
    f, p = signal.welch(y, fs=fs, nperseg=nper, window="hann")

    def band(fc: float) -> float:
        m = (f > fc * 0.97) & (f < fc * 1.03)
        return float(p[m].sum()) if np.any(m) else 1e-30

    h = np.array([band(k * f0) for k in range(1, n_harm + 1)])
    mid = np.array([band((k + 0.5) * f0) for k in range(1, 9)])
    harm_mid = np.array([band(k * f0) for k in range(1, 10)])
    k = np.arange(1, n_harm + 1) * f0
    return {
        "harm_db": [round(float(v), 2) for v in 10 * np.log10(h / h.sum())],
        "floor_db": round(float(10 * np.log10(mid.mean() / harm_mid.mean())), 2),
        "centroid_hz": round(float(np.sum(k * h) / h.sum()), 1),
    }


OCTAVES_HZ = (250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0)


def interharmonic(x: np.ndarray, fs: float, f0: float, max_k: int = 25, mid: float = 0.2) -> dict:
    """Where a held note's noise lies (docs/VIOLIN_PLAN.md "The bow's noise"): over the active
    span (Welch, 0.1 s Hann segments, as ``spectrum``), per octave from each of ``OCTAVES_HZ``, the
    median power density in the middle of the gaps between harmonics (|f / f0 - k - 1/2| <
    ``mid``), as the power in one f0 of bandwidth, in dB re the note's total harmonic power
    (``noise_db``) and re the mean harmonic in that octave (``snr_db``, negative: noise under the
    harmonics). An octave reaching past harmonic ``max_k`` is None (vibrato smears the gaps)."""
    t, db = envelope_db(x, fs)
    sl = active(t, db)
    i0, i1 = int(t[sl.start] * fs) if sl.stop > sl.start else 0, int(t[max(sl.stop - 1, 0)] * fs)
    y = x[i0:i1]
    nper = min(int(0.1 * fs), y.size)
    if nper < int(0.05 * fs):
        return {}
    f, p = signal.welch(y, fs=fs, nperseg=nper, window="hann")
    kk = np.arange(1, int(min(fs / 2, 20000.0) / f0) + 1)
    hp = np.array([float(p[(f > k * f0 * 0.97) & (f < k * f0 * 1.03)].sum()) for k in kk])
    total = float(hp.sum())
    frac = f / f0 - np.floor(f / f0)
    gap = np.abs(frac - 0.5) < mid
    noise, snr = {}, {}
    for lo in OCTAVES_HZ:
        hi = 2 * lo
        key = f"{int(lo)}"
        inb = gap & (f >= max(lo, 0.5 * f0 + f0)) & (f < hi)
        hk = (kk * f0 >= lo) & (kk * f0 < hi)
        if hi / f0 > max_k or not np.any(inb) or not np.any(hk) or hi > fs / 2:
            noise[key], snr[key] = None, None
            continue
        per_f0 = float(np.median(p[inb])) * f0
        noise[key] = round(float(10 * np.log10(per_f0 / total)), 2)
        snr[key] = round(float(10 * np.log10(per_f0 / hp[hk].mean())), 2)
    # the recording's background: the quietest 0.1 s of the file, the same units (None for a take
    # without silence, e.g. a model's anechoic note that starts at once)
    seg = int(0.1 * fs)
    bg = {}
    if x.size > 3 * seg:
        e = np.array([np.mean(x[j : j + seg] ** 2) for j in range(0, x.size - seg, seg // 2)])
        j = int(np.argmin(e)) * (seg // 2)
        fb, pb = signal.welch(x[j : j + seg], fs=fs, nperseg=seg, window="hann")
        for lo in OCTAVES_HZ:
            m = (fb >= lo) & (fb < 2 * lo)
            bg[f"{int(lo)}"] = (
                round(float(10 * np.log10(np.median(pb[m]) * f0 / total + 1e-30)), 2)
                if np.any(m)
                else None
            )
    return {"noise_db": noise, "snr_db": snr, "background_db": bg}


def tremolo(x: np.ndarray, fs: float, band_hz=(4.0, 30.0)) -> dict:
    """A bowed tremolo's stroke rate (strokes a second: the level dips at each reversal, so the
    envelope's modulation peak) and its dips: per stroke, the level's swing (max - min, dB) on a
    5 ms envelope, the median and quartiles; ``mod_db`` the envelope's rms deviation (dB)."""
    t, db = envelope_db(x, fs)
    sl = active(t, db)
    e = db[sl]
    if e.size < 400:
        return {"rate_hz": float("nan")}
    e = e - signal.savgol_filter(e, min(301, e.size // 2 * 2 - 1), 2)  # the slow dynamic out
    f, pxx = signal.welch(e, fs=1000.0, nperseg=min(1024, e.size), detrend="constant")
    m = (f >= band_hz[0]) & (f <= band_hz[1])
    k = int(np.argmax(pxx[m]))
    rate = float(f[m][k])
    # refine: parabolic on log power
    i = np.flatnonzero(m)[k]
    if 0 < i < f.size - 1:
        a, b, c = np.log(pxx[i - 1 : i + 2] + 1e-30)
        rate += float(0.5 * (a - c) / (a - 2 * b + c + 1e-30) * (f[1] - f[0]))
    per = max(int(round(1000.0 / rate)), 2)
    swings = [float(np.ptp(e[j : j + per])) for j in range(0, e.size - per, per)]
    return {
        "rate_hz": round(rate, 2),
        "swing_db": [round(float(q), 2) for q in np.percentile(swings, (25, 50, 75))],
        "mod_db": round(float(np.std(e)), 2),
        "seconds": round(float(e.size) / 1000.0, 2),
    }


def trill(x: np.ndarray, fs: float, f_main: float, f_aux: float, hop_s: float = 0.002) -> dict:
    """A trill between ``f_main`` and ``f_aux`` (Hz): each note's fundamental band energy (+-1/4
    of the interval), their level difference over time; a note change where it crosses its
    median. ``rate_hz`` notes a second (two per cycle), ``transition_s`` the median 20-80 % time
    of the difference's swing at a change, ``depth_db`` the difference's swing (the median of each
    cycle's max - min)."""
    nper = int(0.03 * fs)
    hop = int(hop_s * fs)
    f, tt, z = signal.stft(x, fs=fs, nperseg=nper, noverlap=nper - hop, nfft=8 * nper)
    p = np.abs(z) ** 2
    half = 0.25 * abs(f_aux - f_main)

    def band(fc: float) -> np.ndarray:
        m = (f > fc - half) & (f < fc + half)
        return 10 * np.log10(p[m].sum(axis=0) + 1e-20)

    d = band(f_aux) - band(f_main)
    tot = 10 * np.log10(p.sum(axis=0) + 1e-20)
    sl = active(tt, tot)
    d = d[sl]
    if d.size < 50:
        return {"rate_hz": float("nan")}
    d = signal.savgol_filter(d, 5, 2)
    mid = np.median(d)
    s = np.sign(d - mid)
    zc = np.flatnonzero(s[1:] * s[:-1] < 0)
    if zc.size < 3:
        return {"rate_hz": float("nan"), "changes": int(zc.size)}
    rate = float((zc.size - 1) / ((zc[-1] - zc[0]) * hop_s))
    lo, hi = np.percentile(d, (10, 90))
    trans = []
    for i in zc:
        j0, j1 = i, i + 1
        up = d[i + 1] > d[i]
        a20 = lo + 0.2 * (hi - lo)
        a80 = lo + 0.8 * (hi - lo)
        while j0 > 0 and ((d[j0] > a20) if up else (d[j0] < a80)):
            j0 -= 1
        while j1 < d.size - 1 and ((d[j1] < a80) if up else (d[j1] > a20)):
            j1 += 1
        trans.append((j1 - j0) * hop_s)
    cyc = max(int(round(2.0 / rate / hop_s)), 2)
    swings = [float(np.ptp(d[j : j + cyc])) for j in range(0, d.size - cyc, cyc)]
    return {
        "rate_hz": round(rate, 2),
        "transition_s": round(float(np.median(trans)), 4),
        "depth_db": round(float(np.median(swings)), 2) if swings else float("nan"),
        "seconds": round(float(d.size) * hop_s, 2),
    }


def articulated(x: np.ndarray, fs: float, rise_db: float = 10.0, min_gap_s: float = 0.12) -> dict:
    """Repeated articulated notes (staccato, martelé, détaché): onsets where the 10 ms level rises
    ``rise_db`` within 40 ms from a local minimum; per note but the last (to the next onset):
    ``ioi_s``, ``attack_s`` (onset to 3 dB under the note's peak), ``fall10_s`` (the peak to 10 dB
    under it), ``end_db`` (the level just before the next onset re the peak). Medians over the
    notes and the count."""
    t, db = envelope_db(x, fs, win_s=0.01, hop_s=0.002)
    hop = t[1] - t[0]
    w = int(0.04 / hop)
    ons = []
    i = w
    while i < db.size:
        lo = int(np.argmin(db[i - w : i])) + i - w
        if db[i] - db[lo] >= rise_db and db[i] > np.percentile(db, 99) - 30:
            ons.append(lo)
            i = lo + int(min_gap_s / hop)
            continue
        i += 1
    rows = []
    for a, b in zip(ons[:-1], ons[1:], strict=False):
        seg = db[a:b]
        k = int(np.argmax(seg))
        pk = seg[k]
        att = int(np.flatnonzero(seg >= pk - 3)[0])
        below = np.flatnonzero(seg[k:] < pk - 10)
        rows.append(
            {
                "ioi_s": (b - a) * hop,
                "attack_s": att * hop,
                "fall10_s": (below[0] if below.size else seg.size - k) * hop,
                "end_db": float(np.min(seg[-int(0.02 / hop) :]) - pk),
            }
        )
    if not rows:
        return {"notes": 0}
    return {
        "notes": len(rows),
        **{k: round(float(np.median([r[k] for r in rows])), 3) for k in rows[0]},
    }


THIRDS_HZ = (
    250,
    315,
    400,
    500,
    630,
    800,
    1000,
    1250,
    1600,
    2000,
    2500,
    3150,
    4000,
    5000,
    6300,
    8000,
    10000,
)


def thirds(x: np.ndarray, fs: float) -> dict:
    """Third-octave levels over the active span (``active``), dB re the summed power in 400-1250
    Hz (docs/VIOLIN_HANDOFF.md: compare held notes by energy, not by a mean of band dB)."""
    t, db = envelope_db(x, fs)
    sl = active(t, db)
    i0, i1 = (
        (int(t[sl.start] * fs), int(t[max(sl.stop - 1, 0)] * fs)) if sl.stop > sl.start else (0, 0)
    )
    y = x[i0:i1] if i1 - i0 > int(0.2 * fs) else x
    f, p = signal.welch(y - y.mean(), fs, nperseg=min(4096, y.size))
    ref = p[(f >= 400 / 2 ** (1 / 6)) & (f < 1250 * 2 ** (1 / 6))].sum()
    out = {}
    for c in THIRDS_HZ:
        m = (f >= c / 2 ** (1 / 6)) & (f < c * 2 ** (1 / 6))
        out[c] = round(float(10 * np.log10(max(p[m].sum(), 1e-30) / max(ref, 1e-30))), 2)
    return out


def pitch_hz(x: np.ndarray, fs: float, guess_hz: float) -> float:
    """The strongest spectral peak within a semitone of ``guess_hz`` over the active span (a
    sample's sounding pitch check: a file whose peak there is weak is off its name)."""
    t, db = envelope_db(x, fs)
    sl = active(t, db)
    i0, i1 = (
        (int(t[sl.start] * fs), int(t[max(sl.stop - 1, 0)] * fs)) if sl.stop > sl.start else (0, 0)
    )
    y = x[i0:i1] if i1 - i0 > int(0.2 * fs) else x
    f, p = signal.welch(y, fs=fs, nperseg=min(int(0.2 * fs), y.size), nfft=1 << 16)
    m = (f > guess_hz * 2 ** (-1 / 12)) & (f < guess_hz * 2 ** (1 / 12))
    return float(f[m][np.argmax(p[m])])


def harmonicity(x: np.ndarray, fs: float, f0: float, win_s: float = 0.1) -> dict:
    """Does a note speak at ``f0``: per ``win_s`` window over the active span, the share of the
    power within +-3 % of k f0 (k = 1..20, below fs / 2.2); ``share`` the median window's,
    ``speaks`` the share of windows above 0.8 whose strongest component is a harmonic of f0. A
    measure of the sound, for notes the bowed string's averaged slip can't judge (a harmonic's
    short segment under the ribbon: docs/VIOLIN_PLAN.md "Harmonics")."""
    t, db = envelope_db(x, fs)
    sl = active(t, db)
    if sl.stop <= sl.start:
        return {"share": float("nan"), "speaks": 0.0}
    i0, i1 = int(t[sl.start] * fs), int(t[sl.stop - 1] * fs)
    w = int(win_s * fs)
    shares, oks = [], []
    for a in range(i0, i1 - w + 1, w):
        y = x[a : a + w]
        sp = np.abs(np.fft.rfft((y - y.mean()) * np.hanning(w))) ** 2
        f = np.fft.rfftfreq(w, 1 / fs)
        m = (f > 0.5 * f0) & (f < fs / 2.2)
        hm = np.zeros_like(m)
        for k in range(1, 21):
            hm |= (f > k * f0 * 0.97) & (f < k * f0 * 1.03)
        tot = sp[m].sum()
        if tot <= 0:
            continue
        sh = float(sp[m & hm].sum() / tot)
        j = int(np.argmax(np.where(m, sp, 0.0)))
        shares.append(sh)
        oks.append(sh > 0.8 and bool(hm[j]))
    if not shares:
        return {"share": float("nan"), "speaks": 0.0}
    return {"share": round(float(np.median(shares)), 3), "speaks": round(float(np.mean(oks)), 3)}


def stroke_envelope(
    x: np.ndarray, fs: float, span_s: float = 0.26, rise_db: float = 10.0, min_gap_s: float = 0.12
) -> list[float]:
    """Repeated articulated notes' shape: each note's 10 ms level from its onset (``articulated``'s
    onsets) re its peak, over ``span_s``; the median over the notes on a 10 ms grid (NaN where
    no note reaches). The shoulder and fall a ``fall10_s`` alone can't tell apart."""
    t, db = envelope_db(x, fs, win_s=0.01, hop_s=0.002)
    hop = t[1] - t[0]
    w = int(0.04 / hop)
    ons = []
    i = w
    while i < db.size:
        lo = int(np.argmin(db[i - w : i])) + i - w
        if db[i] - db[lo] >= rise_db and db[i] > np.percentile(db, 99) - 30:
            ons.append(lo)
            i = lo + int(min_gap_s / hop)
            continue
        i += 1
    rows = []
    for a, b in zip(ons[:-1], ons[1:], strict=False):
        seg = db[a:b]
        g = np.full(int(span_s / hop), np.nan)
        n = min(g.size, seg.size)
        g[:n] = seg[:n] - seg.max()
        rows.append(g)
    if not rows:
        return []
    with np.errstate(all="ignore"):
        m = np.nanmedian(np.array(rows), axis=0)
    step = int(round(0.01 / hop))
    return [round(float(v), 2) for v in m[::step]]
