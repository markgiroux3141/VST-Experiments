"""The listener's words (varimu/woodwind/describe.py, 2026-12-03) on tones whose answer is known: a
plain note, its octave, a high squeak (one upper harmonic's own series carrying the sound), the
in-between tone (fundamental 16 dB under the 2nd harmonic), a warble (a second, unlocked
oscillation) and breath noise, which is not a warble."""

from __future__ import annotations

import numpy as np

from varimu.woodwind import audit, describe

FS = 48_000
M = 58  # A#3, the depth cone's note
F = audit.hz(M)
# a plain low note's profile (dB re the strongest harmonic, after Iowa's A#3: h1 within 9 dB of h2)
NOTE_DB = [-6, -3, -5, 0, -2, -4, -6, -8, -10, -12, -14, -16]


def _tone(f, db, seconds=1.2, fs=FS, pad_s=0.1):
    t = np.arange(int(seconds * fs)) / fs
    x = sum(
        10 ** (d / 20) * np.sin(2 * np.pi * (k + 1) * f * t + 0.7 * k) for k, d in enumerate(db)
    )
    ramp = np.minimum(1.0, t / 0.02) * np.minimum(1.0, (t[-1] - t) / 0.02)
    return np.concatenate([np.zeros(int(pad_s * fs)), 0.1 * x * ramp, np.zeros(int(pad_s * fs))])


def _words(x, midi=M):
    d = describe.describe(x, FS, midi)
    return [
        s["word"] for s in d["segments"] if s["dur_s"] >= 0.1 and s["word"] not in ("onset",)
    ], d


def test_a_plain_note_is_a_note():
    w, d = _words(_tone(F, NOTE_DB))
    assert w == ["note"], d["segments"]
    assert d["speaks_s"] is not None and d["speaks_s"] < 0.1


def test_the_octave_regime_is_the_octave():
    w, _d = _words(_tone(2 * F, NOTE_DB[:6]))
    assert w == ["octave"]


def test_one_upper_harmonics_series_is_a_squeak():
    # the cone's 5th-harmonic regime (plain cone, today's reed): its own series h5, h10, h15, h20
    # carry it, the note's other harmonics weak
    db = [0.0 if (k + 1) == 5 else -6.0 if (k + 1) % 5 == 0 else -40.0 for k in range(24)]
    w, d = _words(_tone(F, db))
    assert w == ["squeak"]
    assert d["segments"][0]["regime"] == "h5"


def test_a_weak_fundamental_is_the_in_between_tone():
    # the attacks heard as "an in-between ring-mod tone": h1 -17, h2 -3, h3 -8 re the strongest
    db = [-17, -3, -8, -3, 0, -4, 0, -18, -8, -30, -20, -13]
    w, _d = _words(_tone(F, db))
    assert w == ["in_between"]
    # above A4 a real oboe's fundamental is weak: not a fault there
    w_hi, _ = _words(_tone(audit.hz(74), db[:8]), midi=74)
    assert "in_between" not in w_hi


def test_a_second_unlocked_oscillation_is_a_warble():
    x = _tone(F, NOTE_DB)
    y = _tone(F * 3.27, [-8])  # clear of the harmonics and their halves: the sum never repeats
    w, _d = _words(x + y)
    assert "warble" in w


def test_breath_noise_is_not_a_warble():
    x = _tone(F, NOTE_DB)
    noise = 0.004 * np.random.default_rng(3).standard_normal(x.size) * (np.abs(x) > 0).astype(float)
    w, _d = _words(x + noise)
    assert w == ["note"]


def test_a_note_held_a_semitone_off_is_off_pitch():
    d = describe.describe(_tone(F * 2 ** (-110 / 1200), NOTE_DB), FS, M, tuning_c=0.0)
    w = [s["word"] for s in d["segments"] if s["dur_s"] >= 0.1 and s["word"] != "onset"]
    assert w == ["off_pitch"]
    assert -125 < d["segments"][-1]["cents"] < -95
    # alone (no context) a flat note is just a note: the ear judges its steadiness
    assert _words(_tone(F * 2 ** (-110 / 1200), NOTE_DB))[0] == ["note"]
