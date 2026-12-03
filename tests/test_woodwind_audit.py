"""The whole-note audit (varimu/woodwind/audit.py, 2026-12-03) on tones whose answer is known: the
note even when its 4th harmonic leads by 20 dB (the model's D4), its octave and twelfth, a beating
regime, a vibrato, a break inside a note, a dropout, and the level gate."""

from __future__ import annotations

import numpy as np

from varimu.woodwind import audit

FS = 48_000
M = 62  # D4


def _series(f, seconds, amps, fs=FS, phase=0.0):
    t = np.arange(int(seconds * fs)) / fs
    return sum(a * np.sin(2 * np.pi * (k + 1) * f * t + phase * k) for k, a in enumerate(amps))


# D4 as the model plays it: h4 leading, h1 20 dB under it
D4_AMPS = [0.1, 0.3, 0.5, 1.0, 0.4, 0.3, 0.2, 0.1, 0.05]


def _one(x, t1=None):
    t1 = x.size / FS if t1 is None else t1
    return audit.audit(x, FS, [(M, 0.0, t1)])[0]


def test_a_note_with_a_strong_fourth_harmonic_is_the_note():
    f = audit.hz(M) * 2 ** (12 / 1200)
    r = _one(_series(f, 1.0, D4_AMPS) + 1e-4 * np.random.default_rng(1).standard_normal(FS))
    assert r["breaks"] == 0 and r["off_pct"] == 0
    assert abs(r["cents_median"] - 12) < 1.0 and r["wobble_c"] < 0.5
    assert r["off_harmonic_db"] < -30


def test_the_octave_and_the_twelfth_are_named():
    f = audit.hz(M)
    for k, name in ((2, "octave"), (3, "twelfth"), (4, "double")):
        tr = audit.track(_series(k * f, 0.5, [1.0, 0.5, 0.3]), FS, M)
        assert (tr.label[2:-2] == name).all(), (k, set(tr.label))


def test_a_beating_regime_reads_lost():
    f = audit.hz(M)
    x = _series(f, 1.0, [0.3, 0.3, 0.5, 1.0]) + _series(f * 1.37, 1.0, [1.0, 0.6, 0.4])
    r = _one(x)
    assert r["off_pct"] > 90


def test_vibrato_is_wobble_not_a_break():
    t = np.arange(FS) / FS
    depth_c = 20.0
    ph = 2 * np.pi * np.cumsum(audit.hz(M) * 2 ** (depth_c * np.sin(2 * np.pi * 5 * t) / 1200)) / FS
    x = sum(a * np.sin((k + 1) * ph) for k, a in enumerate(D4_AMPS))
    r = _one(x)
    assert r["breaks"] == 0
    assert 0.6 * depth_c / np.sqrt(2) < r["wobble_c"] < 1.2 * depth_c / np.sqrt(2)


def test_a_flip_to_the_twelfth_inside_the_note_is_one_break():
    f = audit.hz(M)
    a = _series(f, 0.5, D4_AMPS)
    b = _series(3 * f, 0.2, [1.0, 0.4, 0.2])
    x = np.concatenate([a, b, _series(f, 0.5, D4_AMPS)])
    r = _one(x)
    assert r["breaks"] == 1
    ex = r["excursions"][0]
    assert ex["regime"] == "twelfth" and abs(ex["t_s"] - 0.5) < 0.06 and 0.15 < ex["dur_s"] < 0.3


def test_a_dropout_inside_the_note_counts_and_the_tail_does_not():
    f = audit.hz(M)
    a = _series(f, 0.5, D4_AMPS)
    gap = 1e-4 * a[:4800]
    tail = a[:9600] * np.linspace(1, 1e-4, 9600)  # the release fading out
    r = _one(np.concatenate([a, gap, a, tail]))
    # the gap's frames straddle its edges: silent in the middle, unpitched at the edges
    assert r["breaks"] == 1 and r["excursions"][0]["regime"] in ("silent", "lost")


def test_faults_name_what_real_notes_do_not_do():
    clean = {"breaks": 0, "odd_db_p5": -6.0, "non3_db_p5": -1.0, "range_c": 8.0}
    assert audit.faults(clean) == []
    worn = clean | {"breaks": 2, "odd_db_p5": -22.0, "range_c": 60.0}
    assert audit.faults(worn) == ["break", "near_octave", "range"]


def test_a_quasi_periodic_comb_is_aperiodic_and_a_vibrato_is_not():
    f = audit.hz(M)
    clean = _series(f, 1.0, D4_AMPS)
    # a second series 6 Hz off the note's, 6 dB under: a frame hears one pulsing harmonic
    comb = clean + 0.5 * _series(f + 6.0, 1.0, D4_AMPS)
    a = audit.audit(clean, FS, [(M, 0.0, 1.0)])[0]
    b = audit.audit(comb, FS, [(M, 0.0, 1.0)])[0]
    assert a["aperiodic_db"] < -30 and b["aperiodic_db"] > -10
    t = np.arange(FS) / FS
    ph = 2 * np.pi * np.cumsum(f * 2 ** (20 * np.sin(2 * np.pi * 5 * t) / 1200)) / FS
    vib = sum(a_ * np.sin((k + 1) * ph) for k, a_ in enumerate(D4_AMPS))
    assert audit.audit(vib, FS, [(M, 0.0, 1.0)])[0]["aperiodic_db"] < -15


def test_weak_odd_harmonics_are_heard_as_the_octave():
    # the user's label (low_held_f_reedlaw's D4: "completely flips to a higher octave") had its odd
    # harmonics 18-28 dB under the series, not gone
    f = audit.hz(M)
    even = [0.0, 0.3, 0.0, 1.0, 0.0, 0.3, 0.0, 0.1]
    for odd_db, name in ((-18.0, "octave"), (-8.0, "note")):
        g = 10 ** (odd_db / 20) * np.sqrt(sum(a * a for a in even) / 4)
        amps = [g if k % 2 == 0 else a for k, a in enumerate(even)]
        tr = audit.track(_series(f, 0.5, amps), FS, M)
        assert (tr.label[2:-2] == name).all(), (odd_db, set(tr.label))


def test_a_start_a_semitone_low_is_a_wrong_start():
    # the user's label (the same file's A#3: "starts a semitone lower ... then hits the note")
    f = audit.hz(M)
    x = np.concatenate([_series(f * 2 ** (-75 / 1200), 0.3, D4_AMPS), _series(f, 0.9, D4_AMPS)])
    r = _one(x)
    assert r["breaks"] == 0 and 0.15 < r["wrong_start_s"] < 0.3
    assert "wrong_start" in audit.faults(r)
    assert "wrong_start" not in audit.faults(_one(_series(f, 1.2, D4_AMPS)))
