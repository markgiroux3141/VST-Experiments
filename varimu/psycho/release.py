"""PA2's compressor: feed-forward, log domain (Giannoulis, Massberg & Reiss 2012's decoupled
smoothing [memory]), with two kinds of release.

- `Exponential(tau_s)`: one pole, the textbook release.
- `Ladder(taus_s, weights)`: parallel branches, each charged by the attack and released by its
  own pole, summed with weights that add to 1 (so the steady gain reduction is the same). After
  a step it recovers as a sum of exponentials a decade apart, close to equal dB per decade of
  time: the shape of forward masking's decay (roughly linear in log time, gone by ~200 ms;
  Jesteadt et al. 1982 [memory]). It's the physical idea of the 670's TC 5-6 and of two- or
  three-capacitor program-dependent release networks: buildable from RCs and diodes.

A prototype of behaviour (plain DSP), not a device.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from . import FS


@dataclass(frozen=True)
class Exponential:
    tau_s: float

    def branches(self) -> tuple[tuple[float, ...], tuple[float, ...]]:
        return (self.tau_s,), (1.0,)


@dataclass(frozen=True)
class Ladder:
    taus_s: tuple[float, ...] = (0.03, 0.3, 3.0)
    weights: tuple[float, ...] = (0.5, 0.3, 0.2)

    def branches(self) -> tuple[tuple[float, ...], tuple[float, ...]]:
        return self.taus_s, self.weights


@dataclass(frozen=True)
class Compressor:
    threshold_dbfs: float
    ratio: float = 4.0
    knee_db: float = 6.0
    attack_s: float = 0.005
    release: Exponential | Ladder = Exponential(0.1)
    detector_s: float = 0.002  # the level detector's peak hold (a fast RMS-ish follower)


def static_gr_db(level_db: np.ndarray, c: Compressor) -> np.ndarray:
    """The gain computer's gain reduction (dB, >= 0) with a soft knee."""
    over = level_db - c.threshold_dbfs
    slope = 1.0 - 1.0 / c.ratio
    w = c.knee_db
    if w <= 0.0:
        return np.maximum(slope * over, 0.0)
    knee = slope * (over + w / 2) ** 2 / (2 * w)
    return np.where(over <= -w / 2, 0.0, np.where(over >= w / 2, slope * over, knee))


def detector_db(x: np.ndarray, c: Compressor, fs: int = FS) -> np.ndarray:
    """The level the gain computer sees: |x| through a fast peak follower, in dBFS."""
    a = np.exp(-1.0 / (c.detector_s * fs))
    from scipy import signal

    env = signal.lfilter([1 - a], [1, -a], np.abs(x))
    # a peak reading: the mean of |sine| is 2 / pi of its peak
    return 20.0 * np.log10(np.maximum(env * (np.pi / 2), 1e-9))


def gain_reduction_db(x: np.ndarray, c: Compressor, fs: int = FS) -> np.ndarray:
    target = static_gr_db(detector_db(x, c, fs), c)
    taus, weights = c.release.branches()
    k_att = 1.0 - np.exp(-1.0 / (c.attack_s * fs))
    k_rel = [1.0 - np.exp(-1.0 / (t * fs)) for t in taus]
    states = [0.0] * len(taus)
    out = np.empty_like(target)
    for i, t in enumerate(target):
        total = 0.0
        for j in range(len(states)):
            s = states[j]
            s += (t - s) * (k_att if t > s else k_rel[j])
            states[j] = s
            total += weights[j] * s
        out[i] = total
    return out


def compress(x: np.ndarray, c: Compressor, fs: int = FS) -> tuple[np.ndarray, np.ndarray]:
    gr = gain_reduction_db(x, c, fs)
    return x * 10.0 ** (-gr / 20.0), gr


def threshold_for(
    x: np.ndarray, gr_db: float, ratio: float = 4.0, percentile: float = 90.0, fs: int = FS
) -> float:
    """A threshold that puts `gr_db` of static gain reduction at the detector's `percentile`
    (over the samples where the signal sounds: within 40 dB of its peak)."""
    probe = Compressor(threshold_dbfs=0.0, ratio=ratio)
    lev = detector_db(x, probe, fs)
    lev = lev[lev > lev.max() - 40.0]
    return float(np.percentile(lev, percentile) - gr_db / (1.0 - 1.0 / ratio))
