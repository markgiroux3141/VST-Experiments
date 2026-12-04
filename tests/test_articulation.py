"""The articulation analyzer (varimu/performance/articulation.py) on synthetic notes with known
answers: an attack of known rise, a vibrato of known rate and depth, slow drift (no vibrato), a
slur of known length."""

from __future__ import annotations

import numpy as np

from varimu.performance import articulation as art

FS = 48_000


def tone(f0: np.ndarray, amp_db: np.ndarray) -> np.ndarray:
    """A harmonic tone from per-sample f0 (Hz) and level (dB)."""
    ph = 2 * np.pi * np.cumsum(f0) / FS
    x = sum(np.sin(k * ph) / k for k in range(1, 6))
    return x * 10 ** (amp_db / 20)


def test_an_attack_of_known_rise():
    """-40 -> 0 dB linearly in dB over 30 ms: -20 -> -6 dB takes 10.5 ms."""
    n = int(1.2 * FS)
    t = np.arange(n) / FS
    lv = np.where(t < 0.3, -120.0, np.clip(-40 + 40 * (t - 0.3) / 0.03, -40, 0))
    x = tone(np.full(n, 440.0), lv)
    r = art.measure(x, FS, [art.NoteIn(0.3, 69, 0.8)])[0]
    assert r.kind == "start"
    assert abs(r.rise_ms - 10.5) < 3.0


def test_vibrato_and_drift():
    n = int(2.0 * FS)
    t = np.arange(n) / FS
    on = np.where(t < 0.2, -120.0, 0.0)
    vib = 440 * 2 ** (15 * np.sin(2 * np.pi * 6.0 * t) / 1200)  # 15 c peak = 10.6 c rms
    r = art.measure(tone(vib, on), FS, [art.NoteIn(0.2, 69, 1.7)])[0]
    assert r.vibrato
    assert abs(r.vib_hz - 6.0) < 0.5
    assert abs(r.vib_cents - 10.6) < 2.5
    drift = 440 * 2 ** (20 * np.sin(2 * np.pi * 0.8 * t) / 1200)
    r = art.measure(tone(drift, on), FS, [art.NoteIn(0.2, 69, 1.7)])[0]
    assert not r.vibrato
    assert r.wander_cents > 5.0


def test_a_slur_of_known_length():
    """A4 -> B4 gliding over 40 ms (its 10 -> 90 % in 32 ms), no level dip."""
    n = int(1.4 * FS)
    t = np.arange(n) / FS
    f = np.where(t < 0.7, 440.0, 493.88)
    g = (t >= 0.7) & (t < 0.74)
    f[g] = 440 * 2 ** (2 * (t[g] - 0.7) / 0.04 / 12)
    on = np.where(t < 0.2, -120.0, 0.0)
    notes = [art.NoteIn(0.2, 69, 0.5), art.NoteIn(0.7, 71, 0.6)]
    r = art.measure(tone(f, on), FS, notes)[1]
    assert r.kind == "slurred"
    assert abs(r.slur_ms - 32.0) < 8.0
