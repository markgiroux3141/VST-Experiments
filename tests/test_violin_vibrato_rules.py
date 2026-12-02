"""VN5a: vibrato rules, where a violinist vibrates and how much (docs/VIOLIN_PLAN.md "Vibrato
rules")."""

from __future__ import annotations

import numpy as np

from varimu.violin import vibrato_rules as vr


def _tone(f0, swing_c, seconds=1.5, fs=44100.0, rate=6.6):
    t = np.arange(int(seconds * fs)) / fs
    f = f0 * 2 ** (swing_c / 1200 * np.sin(2 * np.pi * rate * t))
    ph = 2 * np.pi * np.cumsum(f) / fs
    x = sum(np.sin(k * ph) / k for k in range(1, 12))
    return x + 0.02 * np.random.default_rng(0).standard_normal(t.size), fs


def test_a_notes_swing_reads_a_sine_from_one_cycle_and_a_drifting_hand():
    """``note_swing``: a + b t + a sine per 0.3 s window. A 30 c sine with 3 c of noise reads 30 c
    within 1.5 c from a 0.2 s span; a hand whose rate and swing drift reads its mean swing with the
    residual at the noise (one sine over the whole note left a residual growing with the swing)."""
    g = np.random.default_rng(1)
    dt = 128 / 44100
    for span in (0.2, 0.6, 1.5):
        r = []
        for k in range(20):
            t = np.arange(0, span, dt)
            ph = np.cumsum(2 * np.pi * 6.6 * (1 + 0.08 * np.sin(2 * np.pi * 0.7 * t + k))) * dt
            c = 30 * (1 + 0.2 * np.sin(2 * np.pi * 0.5 * t + k)) * np.sin(ph)
            r.append(vr.note_swing(t, c + 3 * g.standard_normal(t.size) + 20 * t))
        assert abs(np.median([x["swing_cents"] for x in r]) - 30) < 1.5, span
        assert np.median([x["resid_cents"] for x in r]) < 4.0, span
    t = np.arange(0, 0.1, dt)
    assert vr.note_swing(t, np.sin(t)) is None  # under MIN_SPAN_S


def test_the_pitch_curve_reads_a_bowed_tones_swing_on_every_string():
    """``pitch_curve`` (the harmonic sum on a 2 c grid): a sawtooth-like tone's 30 c vibrato reads
    within 7 % at G3, D5 and F#6, and a steady tone under 4 c (the G string's floor)."""
    for f0, midi in ((196.0, 55), (587.3, 74), (1480.0, 90)):
        tune = 1200 * np.log2(f0 / (440 * 2 ** ((midi - 69) / 12)))
        for swing in (0.0, 30.0):
            x, fs = _tone(f0, swing)
            t, c = vr.pitch_curve(x, fs, midi, tune, 0.2, 1.3)
            s = vr.note_swing(t, c)["swing_cents"]
            if swing:
                assert abs(s - swing) < 0.07 * swing, (f0, s)
            else:
                assert s < 4.0, (f0, s)


def test_the_forward_model_reads_the_hands_growth_on_short_notes():
    """``reading_gain``: what the measure reads of a unit target through the hand's arrival and
    growth; a short note after a shift reads less than a long one at once."""
    long_ = vr.reading_gain(2.0, 0.0)
    assert 0.95 < long_ <= 1.01
    assert vr.reading_gain(0.3, 0.09) < vr.reading_gain(0.3, 0.0) < long_
    assert vr.reading_gain(0.15, 0.0) is None


def test_the_rules_widen_with_the_dynamic_and_leave_passagework_still():
    """``target_swing``: one level for every note (the hand shapes it), wider at louder dynamics
    (Elman's ``dyn``), none in passagework (a note under ``fast_none_s`` at ``fast_none_hz``)."""
    st = vr.VibratoStyle(26.0, 6.8, dyn=1.0, depth=0.69)
    base = {"note_rate_hz": 2.0, "length_s": 0.6, "velocity": vr.VEL_REF, "phrase_last": False}
    assert abs(vr.target_swing(st, base) - 0.69 * 26.0) < 1e-9
    assert vr.target_swing(st, {**base, "velocity": 0.7}) > 1.3 * vr.target_swing(st, base)
    assert vr.target_swing(st, {**base, "note_rate_hz": 7.0, "length_s": 0.12}) == 0.0
    st.phrase_end_db = 6.0
    assert (
        abs(vr.target_swing(st, {**base, "phrase_last": True}) / vr.target_swing(st, base) - 2.0)
        < 0.01
    )


def test_long_or_slurred_notes_at_an_open_strings_pitch_are_stopped():
    """``stopped_open_notes``: an E5 held 1.8 s goes to the A string, a passing A4 of 0.5 s stays
    open, G3 has no string below, a score's own string mark is kept, and a short D4 slurred from a
    C#4 on the G string stays on the G string (Elman's bar 17)."""
    notes = [(0.0, 1.8, 76), (1.8, 2.3, 69), (2.3, 4.0, 55), (4.0, 5.0, 62)]
    marks = vr.stopped_open_notes(notes, marked=[(4.0, 5.0, "sul_D")])
    assert marks == [(0.0, 1.8, "sul_A")]
    slur = [(0.0, 0.4, 61, 17, 3.0, 38, ""), (0.4, 0.9, 62, 17, 3.5, 38, "")]
    assert vr.stopped_open_notes(slur) == [(0.4, 0.9, "sul_G")]
    apart = [(0.0, 0.4, 61, 17, 3.0, 37, ""), (0.4, 0.9, 62, 17, 3.5, 38, "")]
    assert vr.stopped_open_notes(apart) == []


def test_a_rule_vibrato_reaches_the_finger():
    """A style's plan through ``player.perform(vibrato_notes=)``: a held B4 at p vibrates at the
    style's rate and its target swing (the hand's cycles vary: the median of ``note_swing``)."""
    from varimu.violin import engine as en
    from varimu.violin import player
    from varimu.violin import violin as vn
    from varimu.woodwind.air import Event

    st = vr.VibratoStyle(26.0, 6.8, dyn=1.0, depth=0.69)
    feats = vr.note_features([{"t0": 0.1, "t1": 2.6, "midi": 71, "velocity": 0.3}])
    notes = vr.plan(feats, st)
    target = notes[0][2]
    ev = [Event(0.1, 71, True, 0.3), Event(2.6, 71, False)]
    ctl, _ = player.perform(
        ev, 2.8, (vn.LENGTH_M,) * 4, seed=1, vibrato=True, strokes=[(0.1, 2.6)], vibrato_notes=notes
    )
    i0, i1 = int(0.6 * en.FS_SIM), int(2.2 * en.FS_SIM)
    k = int(np.argmax([np.count_nonzero(ctl.finger_press[i0:i1, j] > 0.5) for j in range(4)]))
    x = ctl.finger_x_m[i0:i1:64, k]
    t = (i0 + 64 * np.arange(x.size)) / en.FS_SIM
    s = vr.note_swing(t, 1200 * np.log2(np.median(x) / x))
    assert abs(s["swing_cents"] - target) < 0.15 * target, (s, target)
    assert abs(s["rate_hz"] - 6.8) < 0.6
