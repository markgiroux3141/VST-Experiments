"""Harmonics, the bow's place (sul ponticello, sul tasto, flautando) and the mute
(docs/VIOLIN_PLAN.md "Harmonics", "Sul ponticello, sul tasto, flautando", "The mute")."""

from __future__ import annotations

import math

import numpy as np

from varimu.violin import body as bd
from varimu.violin import engine as en
from varimu.violin import philharmonia as ph
from varimu.violin import player, score
from varimu.violin import violin as vn
from varimu.woodwind.air import Event

FS = en.FS_SIM
L = vn.LENGTH_M


def test_the_score_reads_harmonic_and_bow_place_marks():
    piece = score.Piece(
        [
            (
                1,
                [
                    ("E6", 1, 1, "harm"),
                    ("A6", 1, 2, "aharm"),
                    ("D5", 1, 3, "pont"),
                    ("G3", 1, 4, "tasto"),
                ],
            )
        ],
        [(1, 0, 0.5)],
        60.0,
    )
    sch = score.schedule(piece, (1, 1), lead_s=0.0)
    assert [k for *_ab, k in sch.articulations] == ["harmonic", "artificial", "ponticello", "tasto"]


def test_the_player_finds_each_harmonic_where_a_violinist_would():
    # natural: the lowest partial of an open string (E6: the E's octave; B6 its twelfth; A6 the
    # A's fourth partial); G6 is only the G's 8th partial, above HARMONIC_MAX_N: artificial
    assert player.natural_harmonic(score.midi("E6")) == (3, 2)
    assert player.natural_harmonic(score.midi("B6")) == (3, 3)
    assert player.natural_harmonic(score.midi("A6")) == (2, 4)
    assert player.natural_harmonic(score.midi("G6")) is None
    # artificial: stopped two octaves under where it is lowest on the neck (G4: the D's fifth
    # semitone), the first finger with the hand there
    p = player.artificial_harmonic(score.midi("G6"))
    assert (p.string, p.finger, p.offset, p.position) == (1, 1, 5, 5)
    # the touch damps as the fingertip's pulp does (Wiertlewski & Hayward: ~1 N s/m)
    pr = player.touch_press(player.HARMONIC_TOUCH_R)
    y = pr / player.FINGER_CLAMP_FROM
    assert abs(player.FINGER_FULL_R * y * y * (3 - 2 * y) - player.HARMONIC_TOUCH_R) < 1e-6


def _note(midi: int, kind: str | None, seconds: float = 1.0, vel: float = 0.5):
    t0, t1 = 0.2, 0.2 + seconds
    arts = [(t0, t1, kind)] if kind else None
    ctl, plan = player.perform(
        [Event(t0, midi, True, vel), Event(t1, midi, False)],
        t1 + 0.3,
        (L,) * 4,
        seed=1,
        articulations=arts,
    )
    return ctl, plan, t0, t1


def test_a_natural_harmonic_is_a_light_touch_at_the_node_and_the_bow_on_its_segment():
    m = score.midi("A6")  # the A string's 4th partial: touched at 3 L / 4
    ctl, plan, t0, t1 = _note(m, "harmonic")
    mid = int(0.5 * (t0 + t1) * FS)
    on = ctl.finger_press[mid] > 0
    assert np.count_nonzero(on) == 1  # one finger, touching
    k = int(np.flatnonzero(on)[0])
    assert ctl.finger_string[mid, k] == 2
    assert abs(ctl.finger_x_m[mid, k] - 0.75 * L) < 0.01 * L
    assert ctl.finger_press[mid, k] < player.FINGER_CLAMP_FROM  # damps, never clamps
    # the bow's beta on the bridge-side segment L / 4
    _sp, _fo, beta = player.dynamics(0.5)
    assert abs(ctl.bow_x_m[mid] - max(beta * L / 4, player.BOW_MIN_X_M)) < 1e-6
    assert plan.notes[0][2].finger == 0  # no vibrato on a natural harmonic


def test_an_artificial_harmonic_stops_with_the_first_finger_and_touches_a_fourth_above():
    m = score.midi("E7")  # E5 on the A string stopped, touched at 3 / 4 of its length
    ctl, _plan, t0, t1 = _note(m, "artificial")
    mid = int(0.5 * (t0 + t1) * FS)
    stop = player.stop_m(L, 7)
    assert ctl.finger_string[mid, 0] == 2 and ctl.finger_press[mid, 0] > 0.99
    assert abs(ctl.finger_x_m[mid, 0] - stop) < 0.01 * stop
    assert ctl.finger_press[mid, 3] < player.FINGER_CLAMP_FROM
    assert abs(ctl.finger_x_m[mid, 3] - 0.75 * stop) < 0.01 * stop


def test_a_natural_harmonic_speaks_at_its_pitch():
    m = score.midi("D5")  # the D string's octave
    ctl, _plan, _t0, _t1 = _note(m, "harmonic", 0.9)
    out = vn.simulate(ctl)
    h = ph.harmonicity(out["radiated"], FS, 440 * 2 ** ((m - 69) / 12))
    assert h["speaks"] >= 0.8 and h["share"] > 0.95


def test_sul_ponticello_and_sul_tasto_place_the_bow_from_the_bridge():
    for kind, x in (("ponticello", player.PONT_X_M), ("tasto", player.TASTO_X_M)):
        ctl, _plan, t0, t1 = _note(score.midi("G3"), kind)
        mid = int(0.5 * (t0 + t1) * FS)
        assert abs(ctl.bow_x_m[mid] - x) < 1e-6
    # a note too short for the place: the bow at its speaking length's half
    ctl, _plan, t0, t1 = _note(score.midi("E7"), "tasto")
    mid = int(0.5 * (t0 + t1) * FS)
    assert ctl.bow_x_m[mid] <= 0.5 * player.stop_m(L, 24) + 1e-6
    # an ordinary note keeps beta's place
    ctl, _plan, t0, t1 = _note(score.midi("G3"), None)
    mid = int(0.5 * (t0 + t1) * FS)
    assert abs(ctl.bow_x_m[mid] - player.dynamics(0.5)[2] * L) < 1e-6


def test_a_mute_is_a_mass_on_the_bridges_top():
    b = vn.body()
    m = 2e-3
    bm = bd.with_top_mass(b, m)
    n = b.a.shape[0]
    for f in (500.0, 2000.0, 4000.0):
        s = 2j * math.pi * f
        y0 = s * b.cw @ np.linalg.solve(s * np.eye(n) - b.a, b.b)  # velocity / force
        y1 = s * bm.cw @ np.linalg.solve(s * np.eye(n) - bm.a, bm.b)
        assert abs(y1 - y0 / (1 + s * m * y0)) < 1e-9 * abs(y0)
    assert bd.with_top_mass(b, 0.0) is b


def test_a_rubber_mute_is_a_mass_on_a_compliant_clip():
    b = vn.body()
    m, fr, q = vn.MUTE_KG, vn.MUTE_F_HZ, vn.MUTE_Q
    bm = bd.with_mute(b, m, fr, q)
    k, c = m * (2 * math.pi * fr) ** 2, m * 2 * math.pi * fr / q
    for f in (300.0, 1500.0, 6000.0):
        s = 2j * math.pi * f
        y0 = s * b.cw @ np.linalg.solve(s * np.eye(b.a.shape[0]) - b.a, b.b)
        y1 = s * bm.cw @ np.linalg.solve(s * np.eye(bm.a.shape[0]) - bm.a, bm.b)
        zm = 1 / (1 / (s * m) + s / (k + c * s))  # the mass behind its clip, seen from the top
        assert abs(y1 - y0 / (1 + zm * y0)) < 1e-9 * abs(y0)
    # far above the clip's resonance the mute lets go of the top
    s = 2j * math.pi * 10_000.0
    y0 = s * b.cw @ np.linalg.solve(s * np.eye(b.a.shape[0]) - b.a, b.b)
    y1 = s * bm.cw @ np.linalg.solve(s * np.eye(bm.a.shape[0]) - bm.a, bm.b)
    assert abs(20 * math.log10(abs(y1) / abs(y0))) < 3.0
