"""Expression from a recording: a recording's own timing aligned to a score and played
(docs/VIOLIN_PLAN.md "Elman's timing")."""

from __future__ import annotations

import numpy as np

from varimu.violin import align, score


def _line(notes, fs=44100.0, tuning_cents=50.0, vib_cents=35.0, chord=(50, 57, 62)):
    """A violin-like line (harmonics 1..8 at 1 / k, a 5.5 Hz vibrato, each note faded in over
    20 ms) over a held piano-like chord, at a transfer's tuning offset: -> (x, fs, true onsets)."""
    t_total = sum(d for _m, d in notes) + 0.6
    t = np.arange(int(t_total * fs)) / fs
    x = np.zeros_like(t)
    rng = np.random.default_rng(3)
    for m in chord:  # the accompaniment, steady, a little weaker than the violin
        f0 = 440 * 2 ** ((m - 69 + tuning_cents / 100) / 12)
        for k in range(1, 6):
            x += 0.25 / k * np.sin(2 * np.pi * k * f0 * t + rng.uniform(0, 6.28))
    onsets, t0 = [], 0.3
    for m, d in notes:
        i0, i1 = int(t0 * fs), int((t0 + d) * fs)
        tt = t[i0:i1] - t0
        cents = tuning_cents + vib_cents * np.sin(2 * np.pi * 5.5 * tt)
        f = 440 * 2 ** ((m - 69 + cents / 100) / 12)
        ph = 2 * np.pi * np.cumsum(f) / fs
        env = np.minimum(tt / 0.02, 1.0)
        for k in range(1, 9):
            if k * f.max() < 4000:  # an acoustic recording's band
                x[i0:i1] += env / k * np.sin(k * ph)
        onsets.append(t0)
        t0 += d
    return x, fs, onsets


def test_the_aligner_finds_each_note_of_a_line_with_octaves_and_vibrato():
    """A line where notes sit an octave apart (A4 / A5, D5 / D6), a fast group and a held chord
    under it, at a transfer +50 c off A440: the tuning is resolved to the score's semitone (not
    -50) and every onset found to within 35 ms (the window's half-crossing puts them ~12 ms late
    alike, a shift the intervals don't hear; the scatter about it within 35 ms)."""
    notes = [(78, 1.2), (74, 0.4), (69, 0.3), (74, 0.15), (78, 0.15), (81, 0.5), (84, 0.8)]
    notes += [(86, 0.3), (74, 1.0), (69, 0.6), (81, 0.6)]
    x, fs, onsets = _line(notes)
    sp = align.spectrogram(x, fs)
    midis = [m for m, _d in notes]
    tune = align.tuning_cents(sp, None, midis)
    assert abs(tune - 50.0) < 8.0
    spans, _emit, _times = align.align(sp, midis, tune, 0.0, len(x) / fs)
    err = np.array([a - o for (a, _b), o in zip(spans, onsets, strict=True)])
    assert abs(np.median(err)) < 0.02, err
    assert np.max(np.abs(err - np.median(err))) < 0.035, err


def test_elmans_bar_4_d6_keeps_its_beat_over_the_pianos_d5():
    """On the recording (skipped without it): bar 4's D6, held a beat over the piano's D5 whose
    distant fundamental is all the horn kept, then the violin's own D5 (its 3rd harmonic arrives
    at ~14.7 s of the transfer, 25 dB up). D5's comb takes D6's partials and the piano's
    fundamental both; the octave test (D5's 3rd harmonic missing) gives D6 its beat back (it read
    84 ms). A synthetic line doesn't reproduce the error (its D6 wins either way), so the test is
    the recording's."""
    import sys
    from pathlib import Path

    import pytest

    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "scripts"))
    import violin_elman as ve

    if not ve.REC.exists():
        pytest.skip("Elman's recording isn't here (real instrument samples/)")
    x, fs = ve.load()
    sp = align.spectrogram(x, fs)
    midis = [83, 85, 86, 74, 76]  # bar 4's B5 C#6 D6, bar 5's D5 E5

    def d6(odd_w):
        mp = pytest.MonkeyPatch()
        mp.setattr(align, "ODD_W", odd_w)
        try:
            spans, _e, _t = align.align(sp, midis, 51.4, 11.2, 16.4)
        finally:
            mp.undo()
        return spans[2]

    a, b = d6(align.ODD_W)
    assert 13.7 < a < 13.95 and 14.45 < b < 14.8, (a, b)
    a0, b0 = d6(0.0)
    assert b0 - a0 < 0.3, (a0, b0)  # without it D6 is lost to D5 (session 19's alignment)


def test_a_recordings_timing_places_each_note():
    """A timed piece: each timed note starts at the recording's onset (shifted to lead_s) and
    lasts its recorded length; tempo, rall. and rubato don't apply to it."""
    sc = [(1, [("D5", 2, 1, ""), ("E5", 2, 1, "")]), (2, [("F#5", 4, 2, "")])]
    timing = {(1, 0): (10.0, 11.5), (1, 1): (11.5, 11.9), (2, 0): (11.9, 14.0)}
    pc = score.Piece(sc, [(1, 0, 0.5)], 60.0, rall={1: 0.5}, phrases=((1, 2),), rubato=0.3)
    pc.timing = timing
    sch = score.schedule(pc, (1, 2), lead_s=0.4)
    starts = [round(n[0], 6) for n in sch.notes]
    lengths = [round(n[1] - n[0], 6) for n in sch.notes]
    assert starts == [0.4, 1.9, 2.3]
    assert lengths == [1.5, 0.4, 2.1]
    assert np.allclose(sch.strokes, [(0.4, 2.3), (2.3, 4.4)])


def _finger_cents(ctl, t0, t1):
    """The busiest finger's stop as cents re its median over [t0, t1]: (t_s, cents)."""
    from varimu.violin import engine as en

    i0, i1 = int(t0 * en.FS_SIM), int(t1 * en.FS_SIM)
    k = int(np.argmax([np.count_nonzero(ctl.finger_press[i0:i1, j] > 0.5) for j in range(4)]))
    x = ctl.finger_x_m[i0:i1, k]
    step = 64  # the measure needs no more than ~1.4 kHz
    t = (i0 + np.arange(0, x.size, step)) / en.FS_SIM
    return t, 1200 * np.log2(np.median(x) / x[::step])


def test_a_notes_own_vibrato_reaches_the_finger():
    """``perform(vibrato_notes=)``: a stopped B4 with a 7.2 Hz, 36 c vibrato swings its finger at
    that rate and depth, read by the recording's measure (``align.vibrato``: the hand's cycles
    vary, so the median); without it the player's VIBRATO_HZ / VIBRATO_CENTS."""
    from varimu.violin import player
    from varimu.violin import violin as vn
    from varimu.woodwind.air import Event

    ev = [Event(0.1, 71, True, 0.4), Event(2.6, 71, False)]

    def swing(**kw):
        ctl, _ = player.perform(
            ev, 2.8, (vn.LENGTH_M,) * 4, seed=1, vibrato=True, strokes=[(0.1, 2.6)], **kw
        )
        v = align.vibrato(*_finger_cents(ctl, 0.7, 2.3))
        return v["rate_hz"], v["extent_cents"]

    rate, half = swing(vibrato_notes=[(0.1, 7.2, 36.0, 0.05, 2.6)])
    assert abs(rate - 7.2) < 0.5 and abs(half - 36.0) < 5.0
    rate0, half0 = swing()
    assert abs(rate0 - player.VIBRATO_HZ) < 0.5 and abs(half0 - player.VIBRATO_CENTS) < 2.5


def test_a_hands_vibrato_waits_for_the_shift_grows_in_and_narrows_at_the_end():
    """Elman's hand (``player.VIBRATO_ARRIVE`` ...): F#5 to D6 on the E string shifts from the
    first position to the fourth; while the hand travels the finger moves as without vibrato,
    from its arrival the swing grows (the first 0.1 s under the note's middle), and it narrows
    over the note's last 0.2 s. Each cycle's swing varies (not a constant sine)."""
    from varimu.violin import engine as en
    from varimu.violin import player
    from varimu.violin import violin as vn
    from varimu.woodwind.air import Event

    ev = [Event(0.1, 78, True, 0.4), Event(1.2, 78, False), Event(1.2, 86, True, 0.4)]
    ev += [Event(3.2, 86, False)]
    notes = [(0.1, 6.7, 34.0, 0.0, 1.2), (1.2, 6.7, 34.0, 0.0, 3.2)]

    def run(**kw):
        return player.perform(
            ev, 3.4, (vn.LENGTH_M,) * 4, seed=1, strokes=[(0.1, 1.2), (1.2, 3.2)], **kw
        )

    ctl, plan = run(vibrato=True, vibrato_notes=notes)
    flat, _ = run(vibrato=False)
    (_t0, _m0, p0), (_t1, _m1, p1) = [x[:3] for x in plan.notes]
    assert p0.string == p1.string and p1.position != p0.position  # a guided shift
    arrive = 1.2 + player.SHIFT_S * 0.85
    i0, ia = int(1.2 * en.FS_SIM), int(arrive * en.FS_SIM)
    assert np.array_equal(ctl.finger_x_m[i0:ia], flat.finger_x_m[i0:ia])

    t, c = _finger_cents(ctl, arrive + 0.02, 3.2)
    t_f, c_f = _finger_cents(flat, arrive + 0.02, 3.2)
    y = c - c_f  # the vibrato alone (the stop's own motion removed)

    def half_swing(a, b):
        m = (t >= a) & (t < b)
        return 0.5 * float(np.ptp(y[m]))

    start, middle = half_swing(arrive, arrive + 0.1), half_swing(1.8, 2.9)
    end = half_swing(3.1, 3.2)
    assert start < 0.85 * middle and end < 0.85 * middle, (start, middle, end)
    cycles = [half_swing(a, a + 1 / 6.7) for a in np.arange(1.8, 2.9, 1 / 6.7)]
    assert np.std(cycles) / np.mean(cycles) > 0.05  # each cycle its own
