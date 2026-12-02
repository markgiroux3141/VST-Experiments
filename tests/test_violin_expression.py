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


def test_a_notes_own_vibrato_reaches_the_finger():
    """``perform(vibrato_notes=)``: a stopped B4 with a 7.2 Hz, 36 c vibrato from its start swings
    its finger at that rate and depth (within 10 %) once grown in; without it the player's
    VIBRATO_HZ / VIBRATO_CENTS."""
    from varimu.violin import engine as en
    from varimu.violin import player
    from varimu.violin import violin as vn
    from varimu.woodwind.air import Event

    ev = [Event(0.1, 71, True, 0.4), Event(1.6, 71, False)]

    def swing(**kw):
        ctl, _ = player.perform(
            ev, 1.8, (vn.LENGTH_M,) * 4, seed=1, vibrato=True, strokes=[(0.1, 1.6)], **kw
        )
        k = int(np.argmax([np.count_nonzero(ctl.finger_press[:, j] > 0.5) for j in range(4)]))
        i0, i1 = int(0.7 * en.FS_SIM), int(1.5 * en.FS_SIM)
        x = ctl.finger_x_m[i0:i1, k]
        c = 1200 * np.log2(np.median(x) / x)  # the stop's pitch, cents re its median
        y = c - c.mean()
        f = np.fft.rfftfreq(y.size, 1 / en.FS_SIM)
        spec = np.abs(np.fft.rfft(y * np.hanning(y.size)))
        return float(f[np.argmax(spec)]), 0.5 * float(np.ptp(c))

    rate, half = swing(vibrato_notes=[(0.1, 7.2, 36.0, 0.05)])
    assert abs(rate - 7.2) < 0.72 and abs(half - 36.0) < 3.6
    rate0, half0 = swing()
    assert abs(rate0 - player.VIBRATO_HZ) < 0.7 and abs(half0 - player.VIBRATO_CENTS) < 2.5
