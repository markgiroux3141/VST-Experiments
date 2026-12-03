"""Articulations from notation: the score's marks, the bowed tremolo and the trill
(docs/VIOLIN_PLAN.md "Articulations from notation")."""

from __future__ import annotations

import numpy as np
import pytest

from varimu.violin import engine as en
from varimu.violin import philharmonia as ph
from varimu.violin import player, score
from varimu.violin import violin as vn
from varimu.woodwind.air import Event

FS = en.FS_SIM


def test_the_score_reads_its_marks_into_the_players_spans():
    assert score.marks("t") == ["t"]
    assert score.marks("tz") == ["t", "z"]
    assert score.mark("tr:B5:4 t", "tr") == ["B5", "4"]
    assert score.mark("trem", "trem") == []
    assert score.mark("t", "tr") is None
    piece = score.Piece(
        [(1, [("A4", 2, 1, "trem:4"), ("D5", 1, 2, "tr:E5"), ("C5", 1, 3, "ftrem:E5 t")])],
        [(1, 0, 0.5)],
        60.0,
    )
    sch = score.schedule(piece, (1, 1), lead_s=0.0)
    # trem:4 on a half note at 60 bpm: four strokes a beat
    assert len(sch.tremolo) == 1 and abs(sch.tremolo[0][2] - 4.0) < 1e-9
    (a, b, aux, rate, start), (_a2, _b2, aux2, rate2, _s2) = sch.trills
    assert (aux, rate, start) == (score.midi("E5"), None, "main") and abs(a - 2.0) < 1e-9
    assert aux2 == score.midi("E5") and rate2 is None
    # the tenuto still raises the velocity
    assert sch.events[-2].vel > 0.5


def _speed_reversals(v: np.ndarray, i0: int, i1: int) -> int:
    s = np.sign(v[i0:i1])
    s = s[s != 0]
    return int(np.count_nonzero(s[1:] * s[:-1] < 0))


def test_a_bowed_tremolo_is_an_odd_number_of_strokes_at_the_maps_mean_speed():
    t0, t1 = 0.2, 1.2
    ev = [Event(t0, 69, True, 0.5), Event(t1, 69, False)]
    ctl, _ = player.perform(ev, 1.6, (vn.LENGTH_M,) * 4, seed=1, tremolo=[(t0, t1, None)])
    v = ctl.bow_v_m_s
    i0, i1 = int(t0 * FS), int(t1 * FS)
    strokes = _speed_reversals(v, i0, i1) + 1
    assert strokes % 2 == 1
    assert abs(strokes - player.tremolo_rate(0.5) * (t1 - t0)) <= 2
    sp, fo, _ = player.dynamics(0.5)
    assert abs(np.mean(np.abs(v[i0:i1])) / sp - player.TREMOLO_SPEED) < 0.1
    mid = (i0 + i1) // 2
    assert abs(ctl.bow_force_n[mid, 2] / fo - player.TREMOLO_FORCE) < 0.15
    # after the span the bow rests until the release's stop: no jump back to the stroke's speed
    assert np.max(np.abs(v[i1 : i1 + int(0.05 * FS)])) < 0.05


def test_a_trill_hammers_the_auxiliarys_finger_at_the_trills_rate():
    t0, t1 = 0.2, 1.2
    ev = [Event(t0, 70, True, 0.4), Event(t1, 70, False)]  # A#4 on the A string, first finger
    ctl, plan = player.perform(
        ev, 1.5, (vn.LENGTH_M,) * 4, seed=1, vibrato=True, trills=[(t0, t1, 72, None)]
    )
    p = plan.notes[0][2]
    fa, _off = player.trill_finger(p, 72)
    press = ctl.finger_press[int(t0 * FS) : int(t1 * FS), fa - 1]
    downs = int(np.count_nonzero(np.diff((press > 0.5).astype(int)) == 1))
    want = (t1 - t0 - player.TRILL_END_S) * player.TRILL_RATE / 2
    assert abs(downs - want) <= 1.5
    # the vibrato is off while it trills: the stopping finger holds still
    x = ctl.finger_x_m[int(0.5 * FS) : int(1.0 * FS), p.finger - 1]
    assert np.ptp(x) < 1e-6


def test_a_trilled_note_is_placed_where_its_auxiliary_has_a_finger():
    """D#5 with E#5: first position puts D#5 under the high third finger of the A string and E#5
    past the fourth's reach, so the hand plays it where a finger is left above (a position up).
    Until session 22 the table put D#5 under the fourth."""
    p = player.choose(75, 1)
    assert p.finger == 3 and player.trill_finger(p, 77) is None
    q = player.choose_trill(75, 77, 1)
    assert q is not None and player.trill_finger(q, 77) is not None


def test_a_simulated_trill_alternates_at_the_rate_the_player_hammers():
    # three seeds: ``trill`` counts crossings over ~0.5 s (six cycles), so one missed pair moves a
    # single take's rate by 2.5 a second (seed 1 at ROSIN_NOISE 0.03 read 10.0, seeds 2-3 12.3-12.5)
    t0, t1 = 0.15, 0.95
    ev = [Event(t0, 70, True, 0.4), Event(t1, 70, False)]
    f0 = 440 * 2 ** (1 / 12)
    rates, depths = [], []
    for seed in (1, 2, 3):
        ctl, _ = player.perform(
            ev, 1.1, (vn.LENGTH_M,) * 4, seed=seed, natural=True, trills=[(t0, t1, 72, None)]
        )
        out = vn.simulate(ctl)
        r = ph.trill(out["radiated"], FS, f0, f0 * 2 ** (2 / 12))
        rates.append(r["rate_hz"])
        depths.append(r["depth_db"])
    assert abs(float(np.median(rates)) - player.TRILL_RATE) < 1.5
    assert min(depths) > 20


def test_a_simulated_tremolo_dips_at_each_reversal():
    t0, t1 = 0.15, 1.15
    ev = [Event(t0, 69, True, 0.5), Event(t1, 69, False)]
    ctl, _ = player.perform(
        ev, 1.3, (vn.LENGTH_M,) * 4, seed=1, natural=True, tremolo=[(t0, t1, None)]
    )
    out = vn.simulate(ctl)
    r = ph.tremolo(out["radiated"], FS)
    assert abs(r["rate_hz"] - player.tremolo_rate(0.5)) < 1.0
    assert r["swing_db"][1] > 6.0


def test_a_staccato_stroke_stops_on_the_string_and_a_martele_bites_first():
    a, b = 0.2, 0.47
    ev = [Event(a, 69, True, 0.7), Event(b + 0.01, 69, False), Event(b, 69, True, 0.7)]
    ev.append(Event(b + 0.28, 69, False))
    for kind, share, stop_s in (
        ("staccato", player.STACCATO_SHARE, player.STACCATO_STOP_S),
        ("martele", player.MARTELE_SHARE, player.MARTELE_STOP_S),
    ):
        ctl, _ = player.perform(
            ev,
            1.0,
            (vn.LENGTH_M,) * 4,
            seed=1,
            strokes=[(a, b), (b, b + 0.27)],
            articulations=[(a, b, kind), (b, b + 0.27, kind)],
        )
        v, f = np.abs(ctl.bow_v_m_s), ctl.bow_force_n[:, 2]
        stop = a + share * (b - a) + stop_s
        assert v[int((stop + 0.005) * FS) : int(b * FS)].max() < 1e-9  # at rest ...
        assert f[int((stop + 0.005) * FS)] > 0.5 * player.dynamics(0.7)[1]  # ... on the string
        if kind == "martele":  # the pinch before the bow moves
            moving = int(np.flatnonzero(v[int(a * FS) :] > 1e-6)[0]) + int(a * FS)
            assert f[moving] > 0.9 * player.MARTELE_BITE * player.dynamics(0.7)[1]


def test_an_accent_is_louder_at_its_start_and_bites():
    piece = score.Piece(
        [(1, [("A4", 1, 1, ""), ("A4", 1, 2, ">")])], [(1, 0, 0.5), (2, 0, 0.5)], 60.0
    )
    sch = score.schedule(piece, (1, 1), lead_s=0.0)
    dyn = score.dynamic_curve(piece, sch.notes, int(2.2 * FS), FS)
    assert abs(dyn[int(0.5 * FS)] - 0.5) < 1e-9
    assert dyn[int(1.005 * FS)] > 0.5 + 0.9 * score.ACCENT_VEL
    assert sch.articulations == [(1.0, 2.0, "accent")]


def test_simulated_staccato_notes_fall_between_them():
    starts = [0.15 + k * 0.266 for k in range(4)]
    ev = []
    for t in starts:
        ev += [Event(t, 69, True, 0.7), Event(t + 0.276, 69, False)]
    ctl, _ = player.perform(
        ev,
        1.4,
        (vn.LENGTH_M,) * 4,
        seed=1,
        natural=True,
        strokes=[(t, t + 0.266) for t in starts],
        articulations=[(t, t + 0.266, "staccato") for t in starts],
    )
    r = ph.articulated(vn.simulate(ctl)["radiated"], FS)
    assert r["notes"] >= 2
    assert 0.03 < r["fall10_s"] < 0.12 and r["end_db"] < -15


def test_a_portato_note_can_start_from_rest_as_an_attack():
    """docs/VIOLIN_PLAN.md "Double stops' leftovers": after a dotted note stopped within a slur,
    the option ``PORTATO_ATTACK`` (off) starts the next as Guettler's attack at the dynamic's
    acceleration; by default the 30 ms legato ramp. The option needs the bow stopped between the
    notes: ``PORTATO_MIN_SPEED`` 0 here (the louré, session 17's default, never stops)."""
    vel, dur = 0.7, 0.34
    ts = [0.2, 0.2 + dur]
    # slurred: each key released just after the next is pressed, as the score's schedule does
    ev = [e for t in ts for e in (Event(t, 65, True, vel), Event(t + dur + 0.01, 65, False))]
    ev.sort(key=lambda e: (e.t_s, e.on))
    arts = [(t, t + dur, "staccato") for t in ts]
    sp, _fo, _be = player.dynamics(vel)

    def rise_s(attack: bool) -> float:
        old = player.PORTATO_ATTACK, player.PORTATO_MIN_SPEED
        player.PORTATO_ATTACK, player.PORTATO_MIN_SPEED = attack, 0.0
        try:
            ctl, _ = player.perform(
                ev, 1.2, (vn.LENGTH_M,) * 4, strokes=[(ts[0], ts[1] + dur)], articulations=arts
            )
        finally:
            player.PORTATO_ATTACK, player.PORTATO_MIN_SPEED = old
        i0 = int(ts[1] * FS)
        assert abs(ctl.bow_v_m_s[i0]) < 0.05 * sp  # the first note's stroke stopped
        v = np.abs(ctl.bow_v_m_s[i0 : i0 + int(0.2 * FS)])
        return float(np.flatnonzero(v >= 0.5 * v.max())[0]) / FS

    t_att, t_leg = rise_s(True), rise_s(False)
    assert abs(t_att - (player.SETTLE_S + 0.5 * sp / player.attack_accel(vel))) < 0.01
    assert t_leg < 0.025


def test_a_portato_is_a_loure_by_default():
    """docs/VIOLIN_PLAN.md "Portato as a louré" (session 17, the user's call): between dotted
    notes under a slur the bow slows to ``PORTATO_MIN_SPEED`` of its speed and doesn't stop."""
    vel, dur = 0.5, 0.3
    ts = [0.2, 0.2 + dur]
    ev = [e for t in ts for e in (Event(t, 65, True, vel), Event(t + dur + 0.01, 65, False))]
    ev.sort(key=lambda e: (e.t_s, e.on))
    arts = [(t, t + dur, "staccato") for t in ts]
    sp, _fo, _be = player.dynamics(vel)
    ctl, _ = player.perform(
        ev, 1.0, (vn.LENGTH_M,) * 4, strokes=[(ts[0], ts[1] + dur)], articulations=arts
    )
    slow = ts[0] + player.STACCATO_SHARE * dur + player.STACCATO_STOP_S  # the slow-down's end
    v = np.abs(ctl.bow_v_m_s[int(slow * FS) : int(ts[1] * FS)])
    assert 0.0 < player.PORTATO_MIN_SPEED < 1.0
    assert v.min() == pytest.approx(player.PORTATO_MIN_SPEED * sp, rel=0.05)
    assert np.abs(ctl.bow_v_m_s[int((ts[1] + 0.06) * FS)]) == pytest.approx(sp, rel=0.05)


def test_a_string_mark_plays_the_open_string_where_the_hand_is():
    """A bariolage's open E between stopped notes in a high position (``sul:E`` on E5): the hand
    stays in its position (session 16's takes went to first position for each one)."""
    hi = player.choose(80, 1, only=2)  # G#5 on the A string
    assert hi is not None and hi.finger and hi.position > 2
    p = player.choose(76, hi.position, only=3)  # E5, sul:E
    assert p is not None and p.finger == 0 and p.position == hi.position
    assert player.choose(76, 1, only=3).position == 1


def test_a_crossing_fits_between_short_notes():
    """docs/VIOLIN_PLAN.md "The three-string bariolage": slurred sixteenths at 8 a second rocking
    A-E-A-D get the bow's whole force on each note's own string at its middle (the measured 0.22 s
    crossing, unfitted, left the open E and the D at 39 %); a long note's crossing keeps CROSS_S."""
    dur, t0 = 0.125, 0.2
    midis = [80, 76, 80, 75] * 3  # G#5 (A), E5 (E, open), G#5 (A), D#5 (D)
    only = [2, 3, 2, 1] * 3
    ts = [t0 + k * dur for k in range(len(midis))]
    ev = [
        e
        for t, m in zip(ts, midis, strict=True)
        for e in (Event(t, m, True, 0.5), Event(t + dur + 0.01, m, False))
    ]
    ev.sort(key=lambda e: (e.t_s, e.on))
    arts = [(t, t + dur, f"sul_{'GDAE'[s]}") for t, s in zip(ts, only, strict=True)]
    ctl, plan = player.perform(
        ev,
        ts[-1] + 0.6,
        (vn.LENGTH_M,) * 4,
        natural=True,
        strokes=[(ts[0], ts[-1] + dur)],
        articulations=arts,
    )
    for t, s in zip(ts[1:-1], only[1:-1], strict=True):
        i = int((t + 0.5 * dur) * FS)
        f = ctl.bow_force_n[i]
        assert f[s] / f.sum() > 0.95
    # a slow crossing (half notes) still takes the measured ramp: midway along it, the tilt shares
    ev = [
        Event(0.2, 69, True, 0.5),
        Event(1.21, 69, False),
        Event(1.2, 76, True, 0.5),
        Event(2.2, 76, False),
    ]
    ev.sort(key=lambda e: (e.t_s, e.on))
    ctl, _ = player.perform(ev, 2.6, (vn.LENGTH_M,) * 4, natural=True, strokes=[(0.2, 2.2)])
    f = ctl.bow_force_n[int(1.2 * FS)]
    assert f[2] > 0.2 * f.sum() and f[3] > 0.2 * f.sum()
