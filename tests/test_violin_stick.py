"""The string driving the bow's stick modes (docs/VIOLIN_PLAN.md "The stick's modes"): a study
option, off by default."""

from __future__ import annotations

import numpy as np

from varimu.violin import engine as en
from varimu.violin import player
from varimu.violin import violin as vn
from varimu.woodwind.air import Event


def _run(gain: float) -> dict:
    ctl = vn.perform([Event(0.05, 62, True, 0.5), Event(0.25, 62, False)], 0.3, seed=1)
    old = vn.STICK_GAIN_PER_N
    vn.STICK_GAIN_PER_N = gain
    try:
        return vn.simulate(ctl)
    finally:
        vn.STICK_GAIN_PER_N = old


def test_the_stick_is_off_by_default_and_moves_the_sound_when_on():
    assert vn.STICK_GAIN_PER_N == 0.0
    assert player.STICK_NOISE == 0.0
    off = _run(0.0)
    on = _run(1.0)
    assert "stick" not in off and "stick" in on
    assert np.any(on["stick"] != 0.0)
    assert not np.array_equal(off["radiated"], on["radiated"])


def test_the_sticks_resonators_ignore_a_steady_pull():
    """The modes respond to the friction's changes, not to its mean (the player's)."""
    from scipy import signal

    for f in vn.STICK_MODES_HZ:
        b, a = signal.iirpeak(f, vn.STICK_Q, fs=en.FS_SIM)
        assert abs(np.polyval(b, 1.0) / np.polyval(a, 1.0)) < 1e-12
