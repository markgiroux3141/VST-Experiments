"""PA4's treatments: what a loud ear does that a quiet one doesn't, and device controls.

Each treatment takes mono audio at FS and returns audio of the same length. The treatments that
depend on absolute level (the reflex) take pascals at the *source* level, the loud ear's input.
The rest are level-free.

The loud ear's signature (docs/PSYCHOACOUSTIC_DEVICES.md, "The ear's own dynamics"):
- `contour`: the balance a loud listener hears, for a quiet one: the ISO 226 equal-loudness
  contours' difference between the source's and the playback's loudness level (the hi-fi
  LOUDNESS button's curve, with the levels reversed in meaning).
- `reflex`: the stapedius reflex as the middle ear's transmission: a low band pulled down
  with a dead time, a level-dependent onset, a relaxation and a slow adaptation.

The device controls, for comparison (what compressors and drive actually do):
- `compressor`: fast feed-forward 4:1 (release.py's).
- `saturation`: a soft, slightly asymmetric clip.
- `bright`: a +3 dB first-order shelf from ~2.5 kHz (the spectral cue of playing harder).

Every number is provisional model knowledge, named in its dataclass with its reason. These are
prototypes of behaviour, not models of a person's ear.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import signal

from . import FS

P_REF_PA = 20e-6


def lr4(x: np.ndarray, fc_hz: float, fs: int = FS) -> tuple[np.ndarray, np.ndarray]:
    """A Linkwitz-Riley 4th-order split: (low, high), low + high an all-pass of x."""
    lo = signal.butter(2, fc_hz, "low", fs=fs, output="sos")
    hi = signal.butter(2, fc_hz, "high", fs=fs, output="sos")
    low = signal.sosfilt(lo, signal.sosfilt(lo, x))
    high = signal.sosfilt(hi, signal.sosfilt(hi, x))
    return low, high  # LR4's branches sum in phase (LR2's would need the high one inverted)


# -- the equal-loudness contour -----------------------------------------------------------


def contour_gain_db(freqs_hz: np.ndarray, play_phon: float, src_phon: float) -> np.ndarray:
    """The EQ that gives a listener at `play_phon` the balance one at `src_phon` hears, in dB
    re 1 kHz (ISO 226 via MOSQITO; held flat outside its 20 Hz - 12.5 kHz). Where the quiet
    contour rises more than the loud one (the bass), it boosts."""
    from mosqito.sq_metrics import equal_loudness_contours

    spl_p, f = equal_loudness_contours(play_phon)
    spl_s, _ = equal_loudness_contours(src_phon)
    i1k = int(np.argmin(np.abs(f - 1000.0)))
    d = (spl_p - spl_p[i1k]) - (spl_s - spl_s[i1k])
    return np.interp(np.log(np.maximum(freqs_hz, 1.0)), np.log(f), d)


def contour_filter(
    play_phon: float, src_phon: float, fs: int = FS, taps: int = 16385
) -> np.ndarray:
    """A minimum-phase FIR (an analog loudness circuit is minimum phase) with contour_gain_db's
    magnitude. Designed as a linear-phase filter on the squared magnitude, then made minimum
    phase (scipy's homomorphic method returns the square root of the magnitude)."""
    f = np.linspace(0.0, fs / 2, 2049)
    g = 10.0 ** (contour_gain_db(f, play_phon, src_phon) / 20.0)
    h = signal.firwin2(taps, f, g**2, fs=fs)
    return signal.minimum_phase(h, method="homomorphic")


def contour(
    x: np.ndarray, play_phon: float = 65.0, src_phon: float = 95.0, fs: int = FS
) -> np.ndarray:
    h = contour_filter(play_phon, src_phon, fs)
    return signal.fftconvolve(x, h)[: len(x)]


# -- the stapedius reflex -----------------------------------------------------------------


@dataclass(frozen=True)
class Reflex:
    """The acoustic reflex's parameters (provisional: model knowledge of the clinical
    literature; Wikipedia's summary for the size; docs/PSYCHOACOUSTIC_DEVICES.md)."""

    # Broadband sound triggers it ~20 dB below pure tones (85-90 dB SPL); music sits between.
    threshold_db_spl: float = 80.0
    # ~15 dB at 20 dB above threshold [web: Wikipedia, Acoustic reflex].
    slope_db_per_db: float = 0.75
    max_db: float = 20.0
    # The shortest latency is ~25 ms; onset is slower near threshold (~100+ ms).
    dead_time_s: float = 0.025
    tau_on_near_s: float = 0.100
    tau_on_far_s: float = 0.020
    tau_off_s: float = 0.150
    # The clinical reflex decay test: a normal ear holds > 50 % for 10 s at 500 / 1000 Hz.
    adapt_tau_s: float = 10.0
    adapt_depth: float = 0.5
    # It acts mostly below 1-2 kHz: an LR4 split, half its depth at the crossover.
    crossover_hz: float = 1000.0
    # Temporal summation: the reflex threshold falls with a burst's duration up to ~200-300 ms
    # (~10 dB per decade), so its drive is the energy over ~150 ms, not a sample's level. A
    # 10 ms detector made every drum hit pump 13-15 dB.
    detector_s: float = 0.150
    control_hz: float = 1000.0


def reflex_attenuation_db(x_pa: np.ndarray, r: Reflex | None = None, fs: int = FS) -> np.ndarray:
    """The reflex's attenuation of the low band over time (dB, >= 0), at the control rate."""
    r = r or Reflex()
    hop = int(round(fs / r.control_hz))
    n = len(x_pa) // hop
    power = np.mean(x_pa[: n * hop].reshape(n, hop) ** 2, axis=1)
    a_det = np.exp(-1.0 / (r.detector_s * r.control_hz))
    power = signal.lfilter([1 - a_det], [1, -a_det], power)
    level = 10.0 * np.log10(np.maximum(power, 1e-20) / P_REF_PA**2)
    over = level - r.threshold_db_spl
    target = np.clip(r.slope_db_per_db * over, 0.0, r.max_db)
    delay = int(round(r.dead_time_s * r.control_hz))
    target = np.concatenate([np.zeros(delay), target[: n - delay]])
    over_d = np.concatenate([np.full(delay, -1.0), over[: n - delay]])
    dt = 1.0 / r.control_hz
    k_adapt = 1.0 - np.exp(-dt / r.adapt_tau_s)
    k_off = 1.0 - np.exp(-dt / r.tau_off_s)
    out = np.zeros(n)
    a = 0.0
    h = 0.0
    for i in range(n):
        h += (target[i] / r.max_db - h) * k_adapt
        t = target[i] * (1.0 - r.adapt_depth * h)
        if t > a:
            frac = float(np.clip(over_d[i] / 20.0, 0.0, 1.0))
            tau = r.tau_on_near_s * (r.tau_on_far_s / r.tau_on_near_s) ** frac
            a += (t - a) * (1.0 - np.exp(-dt / tau))
        else:
            a += (t - a) * k_off
        out[i] = a
    return out


def reflex(
    x_pa: np.ndarray, r: Reflex | None = None, fs: int = FS
) -> tuple[np.ndarray, np.ndarray]:
    """The middle ear's output with the reflex (pascals in, pascals out) and its attenuation
    trace (dB at r.control_hz)."""
    r = r or Reflex()
    att = reflex_attenuation_db(x_pa, r, fs)
    hop = fs / r.control_hz
    t_ctl = (np.arange(len(att)) + 0.5) * hop
    g = 10.0 ** (-np.interp(np.arange(len(x_pa)), t_ctl, att) / 20.0)
    low, high = lr4(x_pa, r.crossover_hz, fs)
    return high + g * low, att


# -- the device controls ------------------------------------------------------------------


def saturation(x: np.ndarray, drive: float = 2.0, bias: float = 0.1, fs: int = FS) -> np.ndarray:
    """A soft clip, slightly asymmetric (even harmonics, as a single-ended stage), on x scaled
    to peak 1; DC removed at 10 Hz. Provisional: a control, not a device."""
    peak = float(np.max(np.abs(x))) or 1.0
    u = x / peak
    y = (np.tanh(drive * (u + bias)) - np.tanh(drive * bias)) / drive
    y = signal.sosfilt(signal.butter(1, 10.0, "high", fs=fs, output="sos"), y)
    return y * peak


def bright(x: np.ndarray, db: float = 3.0, corner_hz: float = 2500.0, fs: int = FS) -> np.ndarray:
    """A first-order high shelf (the spectral cue of playing or singing harder: provisional,
    model knowledge of vocal effort studies, e.g. Lienard & Di Benedetto 1999)."""
    hp = signal.sosfilt(signal.butter(1, corner_hz, "high", fs=fs, output="sos"), x)
    return x + (10.0 ** (db / 20.0) - 1.0) * hp
