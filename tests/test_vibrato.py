"""The reed player's vibrato (varimu/woodwind/vibrato.py): on the controls, not the engine."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from varimu.woodwind import double_reed as dr
from varimu.woodwind import oboe as ob
from varimu.woodwind import oboe_design as od
from varimu.woodwind import vibrato as vb


def _ctl(seconds: float = 2.0):
    m = ob.midi_of("C5")
    ev = [dr.Event(0.0, m, True, 2 / 3), dr.Event(seconds - 0.1, m, False)]
    return od.perform(od.strasser(), ev, seconds)


def test_only_long_notes_carry_it_and_it_eases_in():
    n = int(2.0 * dr.FS_SIM)
    v = vb.Vibrato()
    env = vb.envelope(n, [(0.1, 0.4), (0.5, 1.9)], v)
    t = np.arange(n) / dr.FS_SIM
    assert np.all(env[(t > 0.1) & (t < 0.4)] == 0)  # 0.3 s: below min_note_s
    onset = 0.5 + np.clip(v.onset * 1.4, *v.onset_s)
    assert np.all(env[(t > 0.5) & (t < onset)] == 0)
    assert env[np.searchsorted(t, 1.5)] == pytest.approx(1.0)
    assert env[-1] == 0


def test_the_rate_is_remleys():
    v = vb.Vibrato()
    s = vb.oscillator(int(20 * dr.FS_SIM), v, seed=3)
    crossings = np.flatnonzero((s[:-1] < 0) & (s[1:] >= 0))
    rate = (crossings.size - 1) / ((crossings[-1] - crossings[0]) / dr.FS_SIM)
    assert 5.0 < rate < 5.8
    periods = np.diff(crossings) / dr.FS_SIM
    assert 0.08 < np.std(periods) / np.mean(periods) < 0.22  # Remley's ~15 % irregularity


def test_breath_and_lips_pulse_together_and_nothing_else_moves():
    ctl = _ctl()
    out = vb.apply(ctl, [(0.0, 1.9)], seed=1)
    rb = out.mouth_pa / np.where(ctl.mouth_pa == 0, 1, ctl.mouth_pa) - 1
    rl = out.reed_hz / ctl.reed_hz - 1
    on = np.abs(rl) > 1e-6
    assert on.any()
    assert np.allclose(rb[on] / rl[on], vb.Vibrato().breath / vb.Vibrato().lips)  # in phase
    assert np.abs(rl).max() <= vb.Vibrato().lips + 1e-12
    assert np.array_equal(out.hole_h_m, ctl.hole_h_m)
    same = vb.apply(ctl, [], seed=1)  # no long notes: the controls unchanged
    assert np.array_equal(same.mouth_pa, ctl.mouth_pa)
    with pytest.raises(ValueError):
        vb.apply(replace(ctl, reed_hz=None), [(0.0, 1.9)])
