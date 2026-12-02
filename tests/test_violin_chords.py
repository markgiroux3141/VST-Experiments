"""Double stops and chords (docs/VIOLIN_PLAN.md "Double stops and chords")."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

from varimu.violin import engine as en
from varimu.violin import player, score
from varimu.violin import violin as vn
from varimu.woodwind.air import Event

FS = en.FS_SIM
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


def test_the_score_reads_a_chord_and_the_schedule_plays_every_note():
    pc = score.Piece([(1, [("Bb5/Db6", 2, 1, ""), ("C6", 2, 2, "")])], [(1, 0, 0.5)], 60.0)
    sch = score.schedule(pc, (1, 1))
    assert len(sch.chords) == 1 and sch.chords[0][2] == (82, 85)
    assert sch.notes[0][2] == 85  # the note carries the chord's top
    ons = [e.midi for e in sch.events if e.on and abs(e.t_s - sch.notes[0][0]) < 1e-9]
    assert ons == [82, 85]


def test_chords_are_fingered_as_a_violinist_would():
    """Adjacent strings in one position: a fifth one finger flat across two strings, the open
    strings a chord offers, Winter's high sixth in a high position."""
    fifth = player.chord_places((64, 71), 1)  # E4 / B4: the first finger across D and A
    assert [(p.string, p.finger) for p in fifth] == [(1, 1), (2, 1)]
    opens = player.chord_places((69, 76), 1)  # A4 / E5: the open A and E
    assert [(p.string, p.finger) for p in opens] == [(2, 0), (3, 0)]
    g = player.chord_places((55, 62, 71, 79), 1)  # G3 / D4 / B4 / G5
    assert [(p.string, p.finger) for p in g] == [(0, 0), (1, 0), (2, 1), (3, 2)]
    hi = player.chord_places((82, 85), 1)  # Bb5 / Db6
    assert [p.string for p in hi] == [2, 3] and hi[0].position >= 6


def _chord_controls(ms: tuple[int, ...]):
    t0, t1 = 0.2, 0.8
    ev = sorted(
        [e for m in ms for e in (Event(t0, m, True, 0.5), Event(t1, m, False))],
        key=lambda e: (e.t_s, e.on),
    )
    return player.perform(
        ev,
        1.0,
        (vn.LENGTH_M,) * 4,
        natural=False,
        tensions_n=tuple(vn.tensions_n()),
        chords=[(t0, t1, tuple(sorted(ms)))],
    )


def test_a_double_stop_bows_both_strings_and_tunes_the_upper_note_pure():
    ctl, _ = _chord_controls((70, 74))  # Bb4 / D5: a major third, D and A strings
    i = int(0.6 * FS)
    f = ctl.bow_force_n[i]
    assert f[1] > 0 and f[2] > 0 and f[0] == 0 and f[3] == 0
    ctl1, _ = player.perform(
        [Event(0.2, 70, True, 0.5), Event(0.8, 70, False)],
        1.0,
        (vn.LENGTH_M,) * 4,
        natural=False,
        tensions_n=tuple(vn.tensions_n()),
        only_string=1,  # alone, Bb4 would be the A string's first finger: on the chord's D
        position=2,
    )
    # each string takes a single note's force
    assert f[1] == pytest.approx(ctl1.bow_force_n[i, 1], rel=0.02)
    down = ctl.finger_press[i] > 0.5
    xs = {
        int(s): float(x)
        for s, x in zip(ctl.finger_string[i][down], ctl.finger_x_m[i][down], strict=True)
    }
    lo, hi = player.chord_places((70, 74), 1)
    x_lo = player.stop_m(vn.LENGTH_M, lo.offset)
    x_hi = player.stop_m(vn.LENGTH_M, hi.offset) * 2 ** (-player.JUST_CENTS[4] / 1200)
    assert xs[1] == pytest.approx(x_lo) and xs[2] == pytest.approx(x_hi)


def test_a_flat_finger_fifth_holds_both_strings_and_both_speak():
    ctl, _ = _chord_controls((64, 71))  # E4 / B4: the first finger flat across D and A
    assert ctl.finger_string.shape[1] == player.N_FINGERS + 1
    i = int(0.6 * FS)
    down = ctl.finger_press[i] > 0.5
    assert sorted(ctl.finger_string[i][down].tolist()) == [1, 2]
    out = vn.simulate(ctl)
    from violin_listen import classify

    a, b = int(0.45 * FS), int(0.78 * FS)
    vb = float(np.median(np.abs(ctl.bow_v_m_s[a:b])))
    sgn = np.sign(ctl.bow_v_m_s[a:b])
    for s, m in ((1, 64), (2, 71)):
        f0 = 440 * 2 ** ((m - 69) / 12)
        assert classify(out["slip"][a:b, s] * sgn, f0, vb, FS) == "helmholtz"


def _two_chords(guided: bool):
    """E4 / B4 (first position, the first finger flat) then Bb4 / D5 (a position up), detached."""
    ev = []
    for t0, t1, ms in ((0.2, 0.7, (64, 71)), (0.7, 1.2, (70, 74))):
        # each released just after the next starts (legato keys: the hand goes on from it)
        ev += [e for m in ms for e in (Event(t0, m, True, 0.5), Event(t1 + 0.01, m, False))]
    ev.sort(key=lambda e: (e.t_s, e.on))
    old = player.CHORD_GUIDED
    player.CHORD_GUIDED = guided
    try:
        return player.perform(
            ev,
            1.4,
            (vn.LENGTH_M,) * 4,
            natural=False,
            tensions_n=tuple(vn.tensions_n()),
            chords=[(0.2, 0.7, (64, 71)), (0.7, 1.2, (70, 74))],
            strokes=[(0.2, 0.7), (0.7, 1.2)],
        )
    finally:
        player.CHORD_GUIDED = old


def _longest_unstopped_s(ctl, string: int, t0: float, t1: float) -> float:
    i0, i1 = int(t0 * FS), int(t1 * FS)
    on = np.zeros(i1 - i0, bool)
    for k in range(ctl.finger_string.shape[1]):
        on |= (ctl.finger_string[i0:i1, k] == string) & (ctl.finger_press[i0:i1, k] >= 0.1)
    runs = np.diff(np.concatenate([[0], (~on).astype(int), [0]]))
    lens = np.flatnonzero(runs == -1) - np.flatnonzero(runs == 1)
    return float(lens.max(initial=0)) / FS


def test_a_chord_shift_slides_its_fingers_instead_of_leaving_the_strings_open():
    """docs/VIOLIN_PLAN.md "Double stops' leftovers": a change of position between chords slides
    the fingers already on the strings (the flat finger too), so neither voice's string is bowed
    open while the hand moves (lifted, each was open for SHIFT_S, 90 ms)."""
    ctl, plan = _two_chords(True)
    assert [len(ps) for _t, ps in plan.chords] == [2, 2]
    assert plan.chords[1][1][0].position != plan.chords[0][1][0].position  # it shifts
    for s in (1, 2):
        assert _longest_unstopped_s(ctl, s, 0.7, 0.9) < 0.03
    ctl0, _ = _two_chords(False)
    assert max(_longest_unstopped_s(ctl0, s, 0.7, 0.9) for s in (1, 2)) > 0.06


def test_settle_time_reads_a_regular_low_note_as_settled_wherever_its_windows_fall():
    """A Helmholtz slip train at G3 (3.92 periods in 20 ms): every window must count it as one
    slip a period (session 14: a 2.2-period span's phase made some read 0.77, "never settled")."""
    from violin_multislip import settle_time

    f0 = 196.0
    for phase in (0.0, 0.3, 0.7):
        t = np.arange(int(1.0 * FS)) / FS
        dv = np.where(((t * f0 + phase) % 1.0) < 0.15, -1.0, 0.0)  # one slip a period
        assert settle_time(dv, f0, np.full(t.size, 0.1), FS) == 0.0
