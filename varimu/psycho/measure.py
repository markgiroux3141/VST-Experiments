"""Calibration, loudness matching by a hearing model, and the metrics PA4 / PA2 report.

Audio is digital (1.0 = full scale) except where a hearing model needs pascals: `to_pa` scales
a signal so its sounding RMS is a given SPL. Loudness matching uses ECMA-418-2's loudness
(Sottek's hearing model: it has the ear's filters and compression, and it is ~6x faster than
ISO 532-1's here); LUFS is reported beside it. Matching by a hearing model is stricter than the
project's LUFS rule (CLAUDE.md, "Loudness lies") and in its spirit: PA4's treatments change the
spectrum, which K-weighting judges differently from the ear.
"""

from __future__ import annotations

import numpy as np

from . import FS
from .ear import P_REF_PA


def sounding_rms(x: np.ndarray, fs: int = FS, block_s: float = 0.05) -> float:
    """RMS over the 50 ms blocks that sound: an absolute gate at -70 dBFS, then a relative one
    20 dB under the gated blocks' power mean (BS.1770's shape, looser)."""
    n = int(block_s * fs)
    m = len(x) // n
    p = np.mean(x[: m * n].reshape(m, n) ** 2, axis=1)
    p = p[p > 1e-7]
    if p.size == 0:
        return 0.0
    p = p[p > np.mean(p) * 0.01]
    return float(np.sqrt(np.mean(p)))


def to_pa(x: np.ndarray, spl_db: float, fs: int = FS) -> np.ndarray:
    return x * (P_REF_PA * 10.0 ** (spl_db / 20.0) / sounding_rms(x, fs))


def lufs(x: np.ndarray, fs: int = FS) -> float:
    import pyloudnorm

    return float(pyloudnorm.Meter(fs).integrated_loudness(x))


def ecma_loudness(p: np.ndarray, fs: int = FS) -> float:
    """ECMA-418-2's representative loudness (sone_HMS) of pascals at 48 kHz."""
    from mosqito.sq_metrics import loudness_ecma

    assert fs == 48_000, "ECMA-418-2 runs at 48 kHz"
    return float(loudness_ecma(p, fs)[0])


def match_gain_db(p: np.ndarray, target_sone: float, fs: int = FS, tol: float = 0.005) -> float:
    """The gain (dB) that brings p's ECMA loudness to target_sone: a secant on log2(N) against
    dB (loudness ~ doubles per 10 dB), to within tol relative."""
    g0, n0 = 0.0, ecma_loudness(p, fs)
    g1 = g0 + 10.0 * np.log2(target_sone / n0)
    for _ in range(8):
        n1 = ecma_loudness(p * 10.0 ** (g1 / 20.0), fs)
        if abs(n1 / target_sone - 1.0) < tol:
            return float(g1)
        slope = (np.log2(n1) - np.log2(n0)) / (g1 - g0) if g1 != g0 else 0.1
        slope = slope if slope > 0.02 else 0.1
        g0, n0 = g1, n1
        g1 = g1 + np.log2(target_sone / n1) / slope
    return float(g1)


def band_share_db(x: np.ndarray, lo_hz: float, hi_hz: float, fs: int = FS) -> float:
    """The energy between lo and hi as a share of the total, in dB."""
    spec = np.abs(np.fft.rfft(x)) ** 2
    f = np.fft.rfftfreq(len(x), 1.0 / fs)
    band = spec[(f >= lo_hz) & (f < hi_hz)].sum()
    return float(10.0 * np.log10(band / spec.sum()))


def crest_db(x: np.ndarray, fs: int = FS) -> float:
    return float(20.0 * np.log10(np.max(np.abs(x)) / sounding_rms(x, fs)))


def hearing_metrics(p: np.ndarray, fs: int = FS) -> dict:
    """ISO 532-1 time-varying loudness (N5: exceeded 5 % of the time, and the mean, sones),
    DIN 45692 sharpness from it (median, acum), ECMA-418-2 loudness and roughness."""
    from mosqito.sq_metrics import loudness_zwtv, roughness_ecma, sharpness_din_from_loudness

    n, n_spec, bark, _ = loudness_zwtv(p, fs)
    skip = int(len(n) * 0.05)
    s = sharpness_din_from_loudness(n, n_spec)
    s = np.asarray(s)[skip:]
    r = roughness_ecma(p, fs)[0]
    return {
        "zwicker_n5_sone": float(np.percentile(n[skip:], 95)),
        "zwicker_mean_sone": float(np.mean(n[skip:])),
        "sharpness_acum": float(np.median(s)),
        "ecma_sone": ecma_loudness(p, fs),
        "roughness_asper": float(r),
    }


def spl_of(p: np.ndarray, fs: int = FS) -> float:
    return float(20.0 * np.log10(sounding_rms(p, fs) / P_REF_PA))
