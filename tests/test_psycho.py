"""varimu/psycho (docs/PSYCHOACOUSTIC_DEVICES.md, PA4 / PA2): the treatments and the compressor
do what their docstrings say. Tests needing MOSQITO (the `psycho` extra) skip without it."""

from __future__ import annotations

import numpy as np
import pytest

from varimu.psycho import FS, ear, measure
from varimu.psycho import release as rel


def noise(seconds: float, seed: int = 0) -> np.ndarray:
    return np.random.default_rng([seed, 7]).standard_normal(int(seconds * FS))


def test_lr4_sums_flat():
    x = noise(1.0)
    lo, hi = ear.lr4(x, 1000.0)
    h = np.fft.rfft(np.r_[1.0, np.zeros(FS - 1)])
    lo_i, hi_i = ear.lr4(np.r_[1.0, np.zeros(FS - 1)], 1000.0)
    mag = np.abs(np.fft.rfft(lo_i + hi_i)) / np.abs(h)
    assert np.max(np.abs(20 * np.log10(mag[20:-20]))) < 0.01


def test_sounding_rms_of_a_sine():
    t = np.arange(FS) / FS
    assert measure.sounding_rms(0.5 * np.sin(2 * np.pi * 440 * t)) == pytest.approx(
        0.5 / np.sqrt(2), rel=1e-3
    )


def test_reflex_is_silent_below_threshold():
    r = ear.Reflex()
    x = measure.to_pa(noise(2.0), r.threshold_db_spl - 5.0)
    assert ear.reflex_attenuation_db(x, r).max() == 0.0


def test_reflex_latency_size_and_adaptation():
    r = ear.Reflex()
    over = 20.0
    x = measure.to_pa(noise(30.0), r.threshold_db_spl + over)
    att = ear.reflex_attenuation_db(x, r)
    t = np.arange(len(att)) / r.control_hz
    # nothing before the dead time
    assert att[t < r.dead_time_s].max() == 0.0
    # within ~1 s, near the static size (the detector's 150 ms integration in front)
    peak = att[t < 2.0].max()
    assert peak == pytest.approx(r.slope_db_per_db * over, abs=1.0)
    # it decays under sustained sound, but holds more than half after 10 s (a normal ear)
    at_10 = att[np.searchsorted(t, 10.0)]
    assert 0.5 * peak < at_10 < 0.9 * peak


def test_reflex_acts_on_the_low_band_only():
    r = ear.Reflex()
    t = np.arange(4 * FS) / FS
    lo = np.sin(2 * np.pi * 200 * t)
    hi = np.sin(2 * np.pi * 6000 * t)
    x = measure.to_pa(lo + hi, r.threshold_db_spl + 20.0)
    y, _ = ear.reflex(x, r)
    tail = slice(2 * FS, 3 * FS)

    def amp(sig, f):
        s = np.fft.rfft(sig[tail] * np.hanning(FS))
        return np.abs(s[f])

    assert 20 * np.log10(amp(y, 200) / amp(x, 200)) < -8.0
    assert abs(20 * np.log10(amp(y, 6000) / amp(x, 6000))) < 0.1


@pytest.mark.parametrize("release", [rel.Exponential(0.1), rel.Ladder()])
def test_compressor_steady_state_is_the_static_curve(release):
    c = rel.Compressor(threshold_dbfs=-20.0, ratio=4.0, knee_db=0.0, release=release)
    t = np.arange(4 * FS) / FS
    x = 10 ** (-8 / 20) * np.sin(2 * np.pi * 1000 * t)  # 12 dB over: 9 dB of gain reduction
    gr = rel.gain_reduction_db(x, c)
    assert gr[-FS:].mean() == pytest.approx(9.0, abs=0.15)


def test_ladder_recovers_as_its_branches_sum():
    lad = rel.Ladder()
    c = rel.Compressor(threshold_dbfs=-20.0, ratio=4.0, knee_db=0.0, release=lad)
    t = np.arange(14 * FS) / FS
    x = np.where(t < 10.0, 10 ** (-8 / 20), 0.0) * np.sin(2 * np.pi * 1000 * t)
    gr = rel.gain_reduction_db(x, c)
    g0 = gr[int(9.9 * FS)]
    after = gr[int((10.0 + 0.2) * FS)] / g0
    want = sum(w * np.exp(-0.2 / tau) for tau, w in zip(lad.taus_s, lad.weights, strict=True))
    assert after == pytest.approx(want, abs=0.02)


def test_contour_filter_follows_its_curve():
    pytest.importorskip("mosqito")
    h = ear.contour_filter(65.0, 95.0)
    n = 1 << 16
    resp = 20 * np.log10(np.abs(np.fft.rfft(h, n)))
    f = np.fft.rfftfreq(n, 1 / FS)
    for fc in (40.0, 125.0, 1000.0, 4000.0, 10000.0):
        got = resp[np.argmin(np.abs(f - fc))]
        assert got == pytest.approx(
            float(ear.contour_gain_db(np.array([fc]), 65.0, 95.0)[0]), abs=0.3
        )


def test_loudness_match_reaches_its_target():
    pytest.importorskip("mosqito")
    x = measure.to_pa(noise(2.0), 65.0)
    target = measure.ecma_loudness(x)
    g = measure.match_gain_db(x * 10 ** (6 / 20), target)
    assert g == pytest.approx(-6.0, abs=0.2)
