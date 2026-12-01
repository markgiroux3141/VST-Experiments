"""The chalumeau played by its fingers (varimu/woodwind/chalumeau.py; docs/WOODWIND_PLAN.md).
On the first-guess geometry, so no tuning run is needed."""

from __future__ import annotations

import math

import numpy as np

from varimu.woodwind import chalumeau as ch


def test_the_curtain_opens_the_hole_in_its_last_millimetres():
    b = ch.HOLE_RADIUS_M
    a = ch.hole_area(np.array([0.0, b / 4, b / 2, ch.FINGER_UP_M]), b)
    full = math.pi * b * b
    assert a[0] == 0.0
    assert math.isclose(a[1], full / 2)
    assert math.isclose(a[2], full) and math.isclose(a[3], full)


def test_the_bore_speaks_near_its_quarter_wave_and_is_stable():
    geo = ch.first_guess()
    for midi in (50, 62):
        out = ch.blow(geo, midi, seconds=0.3)
        mp = out["mouthpiece"]
        assert np.all(np.isfinite(mp)) and np.max(np.abs(mp)) < 2 * ch.REED_CLOSING_PA
        f = ch.pitch_hz(mp[int(0.15 * ch.FS_SIM) :], ch.FS_SIM, ch.hz(midi))
        assert abs(1200 * math.log2(f / ch.hz(midi))) < 100  # untuned: within a semitone


def test_legato_keeps_the_breath_and_detached_uses_the_tongue():
    ev = [
        ch.Event(0.02, 50, True),
        ch.Event(0.11, 50, False),
        ch.Event(0.10, 57, True),  # legato: pressed before the release
        ch.Event(0.20, 57, False),
        ch.Event(0.25, 54, True),  # detached
        ch.Event(0.30, 54, False),
    ]
    ctl = ch.perform(ev, 0.4, ideal=True)
    at = lambda t: int(t * ch.FS_SIM)  # noqa: E731
    assert ctl.tongue[at(0.06)] == 0.0
    assert np.all(ctl.tongue[at(0.06) : at(0.19)] == 0.0)  # no tongue across the slur
    assert np.all(ctl.mouth_pa[at(0.06) : at(0.19)] > 0.3 * ch.REED_CLOSING_PA)
    assert ctl.tongue[at(0.22)] == 1.0  # the release stopped the reed
    assert ctl.tongue[at(0.28)] == 0.0  # and the next note was tongued


def test_fingers_move_at_their_own_times_and_takes_differ():
    ev = [ch.Event(0.02, 50, True), ch.Event(0.11, 50, False), ch.Event(0.10, 57, True)]

    def first_open_ms(ctl: ch.Controls) -> np.ndarray:
        moved = ctl.hole_area_m2[:, :4] > 0
        return np.array([np.argmax(moved[:, k]) for k in range(4)]) / ch.FS_SIM * 1000

    real = first_open_ms(ch.perform(ev, 0.2, seed=1))
    again = first_open_ms(ch.perform(ev, 0.2, seed=1))
    other = first_open_ms(ch.perform(ev, 0.2, seed=2))
    ideal = first_open_ms(ch.perform(ev, 0.2, ideal=True))
    assert np.array_equal(real, again)  # seeded
    assert not np.array_equal(real, other)
    assert np.ptp(ideal) == 0.0
    assert np.ptp(real) > 2.0  # four fingers spread over milliseconds
    assert np.all(ch.perform(ev, 0.2).hole_area_m2[:, 4:] == 0)  # the rest stay down


def test_a_slur_keeps_the_air_column_ringing():
    geo = ch.first_guess()
    ev = [ch.Event(0.02, 50, True, 0.6), ch.Event(0.26, 50, False), ch.Event(0.25, 57, True, 0.6)]
    mp = ch.simulate(geo, ch.perform(ev, 0.45))["mouthpiece"]
    block = int(0.005 * ch.FS_SIM)
    seg = mp[int(0.15 * ch.FS_SIM) : int(0.40 * ch.FS_SIM)]
    rms = np.sqrt(np.mean(seg[: seg.size // block * block].reshape(-1, block) ** 2, axis=1))
    assert 20 * np.log10(rms.min() / np.median(rms)) > -6


def test_a_mechanism_can_require_or_block_a_pad():
    """air.Keywork's requires / blocked_by (a saxophone's automatic octave vents): a pad moves
    only while a required control is pressed too, and stays put while a blocking one is."""
    from varimu.woodwind import air

    kw = air.Keywork(
        n_controls=3,
        fingering=lambda m: None,
        standing=("C", "C", "C"),
        links=((0,), (0,), (0,)),
        lift_m=(1e-3, 1e-3, 1e-3),
        rng_name="test keys",
        requires=((1,), (), ()),
        blocked_by=((), (1,), ()),
    )
    pressed = np.array([[1.0, 1.0, 0.0], [1.0, 0.0, 0.0], [1.0, 0.5, 0.0]])
    h = air.hole_heights(kw, pressed)
    assert np.allclose(h[0], [1e-3, 0.0, 1e-3])  # control 1 down: the first pad, not the second
    assert np.allclose(h[1], [0.0, 1e-3, 1e-3])  # control 1 up: the second
    assert np.allclose(h[2], [0.5e-3, 0.5e-3, 1e-3])  # halfway: both halfway
