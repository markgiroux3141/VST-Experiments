"""The listening player's ear (varimu/woodwind/feedback.py, 2026-12-03): what it calls a note, an
upper regime and its pitch, on tones whose answer is known."""

from __future__ import annotations

import numpy as np

from varimu.woodwind import air
from varimu.woodwind import feedback as fb


def _tone(f: float, seconds: float = 0.1) -> np.ndarray:
    t = np.arange(int(seconds * air.FS_SIM)) / air.FS_SIM
    return np.sin(2 * np.pi * f * t) + 0.5 * np.sin(4 * np.pi * f * t + 0.3)


def test_the_ear_reads_the_note_its_pitch_and_the_upper_regimes():
    m = 62
    ear = fb.LipListener(m, 0.0, 9.0)
    i = int(0.09 * air.FS_SIM)
    state, cents = ear.hear(_tone(air.hz(m) * 2 ** (20 / 1200)), i)
    assert state == "note" and abs(cents - 20) <= 5
    assert ear.hear(_tone(2 * air.hz(m)), i)[0] == "octave"
    assert ear.hear(_tone(3 * air.hz(m)), i)[0] == "twelfth"
    assert ear.hear(np.zeros(i + 10), i)[0] == "lost"


def test_the_muscles_fluctuate_by_seed_at_their_sizes():
    n = 4 * air.FS_SIM
    a = fb.fluctuation(n, 1, "muscle bite", 0.015, 0.003)
    assert np.array_equal(a, fb.fluctuation(n, 1, "muscle bite", 0.015, 0.003))
    assert not np.array_equal(a, fb.fluctuation(n, 2, "muscle bite", 0.015, 0.003))
    assert 0.005 < np.std(a) < 0.03


def test_a_player_who_does_nothing_leaves_the_run_bit_for_bit():
    from varimu.woodwind import double_reed as dr
    from varimu.woodwind import oboe_design as od

    geo = od.main_oboe()
    m = 62
    ev = [dr.Event(0.02, m, True, 2 / 3), dr.Event(0.25, m, False)]
    ctl = od.perform(geo, ev, 0.3, seed=1)
    keep = dr.SMOOTH_S
    if geo.smooth_s is not None:
        dr.SMOOTH_S = geo.smooth_s
    try:
        a = dr.simulate(geo.bore(), ctl, geo.reed())
        idle = fb.Player([(m, 0.02, 0.25)], pitch=False, rescue=False)
        b = dr.simulate(geo.bore(), ctl, geo.reed(), player=idle, player_every=fb.HOP)
    finally:
        dr.SMOOTH_S = keep
    assert np.array_equal(a["mouthpiece"], b["mouthpiece"])
