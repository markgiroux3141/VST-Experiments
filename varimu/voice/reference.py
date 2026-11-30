"""Real voices to compare the model with (docs/VOICE_PLAN.md, "Checks against reality").

Hillenbrand, Getty, Clark & Wheeler, "Acoustic characteristics of American English vowels",
JASA 97(5), 3099-3111 (1995): 45 men, 48 women (and children) from Michigan, each saying the
twelve words "heed, hid, hayed, head, had, hod, hawed, hoed, hood, who'd, hud, heard", 16 kHz
mono; their measured F0, F1-F4 (steady state, 20 / 50 / 80 % of the vowel), durations and vowel
boundaries. Hosted with permission from Jim Hillenbrand (web:
https://github.com/santiagobarreda/hillenbrand_et_al_1995, h95-alldata.zip), downloaded to the
untracked ``real instrument samples/Hillenbrand 1995 vowels/``.

``formants`` and ``spectrum_measures`` measure a recording and the model the same way.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy import signal

REPO = Path(__file__).resolve().parents[2]
SAMPLES = REPO / "real instrument samples"
H95 = SAMPLES / "Hillenbrand 1995 vowels"
if not H95.exists():  # a worktree: the untracked samples live in the main checkout
    H95 = REPO.parent / "VST Experiments" / "real instrument samples" / "Hillenbrand 1995 vowels"

# Hillenbrand's codes -> (the word, the model's phonemes for it).
WORDS = {
    "iy": ("heed", "i"),
    "ih": ("hid", "ɪ"),
    "ei": ("hayed", "eɪ"),  # the data files' code (the readme says "ey")
    "eh": ("head", "ɛ"),
    "ae": ("had", "æ"),
    "ah": ("hod", "ɑ"),
    "aw": ("hawed", "ɔ"),
    "oa": ("hoed", "oʊ"),
    "oo": ("hood", "ʊ"),
    "uw": ("who'd", "u"),
    "uh": ("hud", "ʌ"),
    "er": ("heard", "ɝ"),
}
SEX = {"male": "m", "female": "w"}


@dataclass(frozen=True)
class Token:
    file: str
    dur_ms: float
    f0: float
    f_ss: tuple[float, float, float, float]  # F1-F4 at steady state (0 = not measured)
    f_50: tuple[float, float, float]
    start_ms: float
    end_ms: float


def tokens() -> dict[str, Token]:
    """Every man's and woman's token, by file name (e.g. 'm01ae')."""
    times = {}
    for line in (H95 / "timedata.dat").read_text().splitlines():
        p = line.split()
        if len(p) == 5 and p[0][:1] in "mw" and p[0][1:3].isdigit():
            times[p[0]] = (float(p[1]), float(p[2]))
    out = {}
    for line in (H95 / "vowdata.dat").read_text().splitlines():
        p = line.split()
        if len(p) != 16 or p[0][:1] not in "mw" or not p[0][1:3].isdigit():
            continue
        v = [float(x) for x in p[1:]]
        st, en = times.get(p[0], (0.0, 0.0))
        out[p[0]] = Token(p[0], v[0], v[1], tuple(v[2:6]), tuple(v[9:12]), st, en)
    return out


def table(sex: str) -> dict[str, dict]:
    """Per vowel code: mean / sd of F1-F3 at 50 % and steady state, duration, F0 (zeros out)."""
    sx = SEX[sex]
    tk = [t for t in tokens().values() if t.file[0] == sx]
    out = {}
    for code in WORDS:
        ts = [t for t in tk if t.file[3:] == code]
        row = {"n": len(ts)}
        for k in range(3):
            v = np.array([t.f_50[k] for t in ts if t.f_50[k] > 0])
            row[f"F{k + 1}"] = float(v.mean())
            row[f"F{k + 1}_sd"] = float(v.std())
        row["dur_ms"] = float(np.mean([t.dur_ms for t in ts]))
        row["f0"] = float(np.mean([t.f0 for t in ts if t.f0 > 0]))
        out[code] = row
    return out


def load(file: str) -> tuple[np.ndarray, int]:
    import soundfile as sf

    folder = "men" if file[0] == "m" else "women"
    x, fs = sf.read(H95 / folder / f"{file}.wav")
    return np.asarray(x, dtype=float), fs


def lpc(x: np.ndarray, order: int) -> np.ndarray:
    """Autocorrelation LPC (Levinson-Durbin): a[0] = 1."""
    r = np.correlate(x, x, "full")[x.size - 1 : x.size + order]
    a = np.zeros(order + 1)
    a[0] = 1.0
    e = r[0]
    for i in range(1, order + 1):
        k = -(r[i] + np.dot(a[1:i], r[i - 1 : 0 : -1])) / e
        a[1:i] = a[1:i] + k * a[i - 1 : 0 : -1]
        a[i] = k
        e *= 1 - k * k
    return a


def formants(x: np.ndarray, fs: float, t_s: float, sex: str, win_s: float = 0.03) -> list[float]:
    """F1-F3 at t_s: LPC on a Hamming window after pre-emphasis, resampled to 10 kHz (men) /
    11 kHz (women), order 12 (the usual rule fs/1000 + 2); roots with bandwidth < 500 Hz
    above 90 Hz."""
    fr = 10_000 if sex == "male" else 11_000
    y = signal.resample_poly(x, fr, int(fs)) if fs != fr else x
    i0 = int((t_s - win_s / 2) * fr)
    seg = y[max(i0, 0) : max(i0, 0) + int(win_s * fr)]
    seg = np.append(seg[0], seg[1:] - 0.97 * seg[:-1]) * np.hamming(seg.size)
    a = lpc(seg, 12)
    roots = [r for r in np.roots(a) if r.imag > 0]
    cand = []
    for r in roots:
        f = np.angle(r) * fr / (2 * np.pi)
        bw = -np.log(abs(r)) * fr / np.pi
        if f > 90 and bw < 500:
            cand.append(f)
    cand = sorted(cand)
    return (cand + [0.0, 0.0, 0.0])[:3]


@dataclass
class Spectrum:
    """A vowel's source and spectrum measures: H1-H2 (the first two harmonics' difference, dB:
    open quotient / breathiness), H1-A1, H1-A3 (re the strongest harmonic near F1, F3: spectral
    tilt), all uncorrected; band shares (dB re total) for 0-1, 1-3, 3-5, 5-8 kHz."""

    h1_h2: float
    h1_a1: float
    h1_a3: float
    bands_db: np.ndarray


BANDS_HZ = ((60, 1000), (1000, 3000), (3000, 5000), (5000, 7900))


def spectrum_measures(
    x: np.ndarray, fs: float, t_s: float, f0: float, f1: float, f3: float
) -> Spectrum:
    """Measured on a 60 ms Hann window centred at t_s (zero-padded FFT)."""
    n = int(0.06 * fs)
    i0 = int(t_s * fs) - n // 2
    seg = x[max(i0, 0) : max(i0, 0) + n]
    seg = (seg - seg.mean()) * np.hanning(seg.size)
    nfft = 1 << 16
    sp = np.abs(np.fft.rfft(seg, nfft)) ** 2
    f = np.fft.rfftfreq(nfft, 1 / fs)
    db = 10 * np.log10(sp + 1e-30)

    def peak(fc, half):
        m = (f > fc - half) & (f < fc + half)
        return float(db[m].max()) if np.any(m) else -300.0

    h1 = peak(f0, 0.15 * f0)
    h2 = peak(2 * f0, 0.15 * f0)
    a1 = peak(f1, max(f0, 80.0))
    a3 = peak(f3, max(f0, 150.0))
    tot = sp[(f >= BANDS_HZ[0][0]) & (f < BANDS_HZ[-1][1])].sum()
    bands = np.array(
        [10 * np.log10(sp[(f >= a) & (f < b)].sum() / tot + 1e-30) for a, b in BANDS_HZ]
    )
    return Spectrum(h1 - h2, h1 - a1, h1 - a3, bands)
