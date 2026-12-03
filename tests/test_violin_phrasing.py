"""The player's phrasing: the careful left hand, a dynamic that moves within a note, the phrase
arch (docs/VIOLIN_PLAN.md "The careful left hand", "Legato, the dynamic and rubato")."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

from varimu.violin import engine as en
from varimu.violin import player
from varimu.violin import violin as vn
from varimu.woodwind.air import Event

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
FS = en.FS_SIM


def _perform(events, seconds, **kw):
    ctl, plan = player.perform(events, seconds, (vn.LENGTH_M,) * 4, seed=1, **kw)
    return ctl, plan


def test_a_finger_leaving_a_ringing_string_damps_it_on_the_way():
    """F#5 on the E string (first finger), then D5 on the A string: the first finger leaves the
    E string through a light touch (LIFT_TOUCH_PRESS for LIFT_TOUCH_S) instead of snapping off."""
    ev = [Event(0.1, 78, True, 0.3), Event(0.6, 74, True, 0.3), Event(0.61, 78, False)]
    ev.append(Event(1.2, 74, False))
    ctl, _ = _perform(ev, 1.4, strokes=[(0.1, 1.2)])
    k = 0  # the first finger
    on_e = ctl.finger_string[:, k] == 3
    touch = on_e & (ctl.finger_press[:, k] > 0.5 * player.LIFT_TOUCH_PRESS)
    touch &= ctl.finger_press[:, k] < 2 * player.LIFT_TOUCH_PRESS
    assert np.count_nonzero(touch) / FS > 0.6 * player.LIFT_TOUCH_S


def test_a_dynamic_moves_the_bow_within_a_note():
    """A crescendo through one held note: its force and speed rise while it sounds (without
    ``dynamic`` the note holds the force it started with)."""
    t0, t1 = 0.1, 2.1
    ev = [Event(t0, 74, True, 0.3), Event(t1, 74, False)]
    n = int(2.4 * FS) + 2
    t = np.arange(n) / FS
    dyn = np.where((t >= t0) & (t < t1), 0.3 + 0.3 * (t - t0) / (t1 - t0), 0.0)
    flat, _ = _perform(ev, 2.4)
    cres, _ = _perform(ev, 2.4, dynamic=dyn)
    f_flat = flat.bow_force_n.max(axis=1)
    f_cres = cres.bow_force_n.max(axis=1)
    i_mid, i_end = int(0.8 * FS), int(1.9 * FS)
    assert f_flat[i_end] == pytest.approx(f_flat[i_mid], rel=0.02)
    assert f_cres[i_end] > 1.5 * f_cres[i_mid]
    assert abs(cres.bow_v_m_s[i_end]) > abs(cres.bow_v_m_s[i_mid])


def test_the_phrase_arch_keeps_the_phrases_length():
    """The rubato moves time inside each phrase (slower ends, a moving middle) and keeps its
    length: the arch's mean over a phrase is 1."""
    import violin_meditation as vm

    for b0, b1 in vm.PHRASES:
        beats = np.linspace(0, (b1 - b0 + 1) * 4, 4001)[:-1] + 1e-4
        f = [vm.tempo_arch(b0 + int(b // 4), b % 4) for b in beats]
        assert np.mean(f) == pytest.approx(1.0, abs=2e-3)
        assert f[0] < 1 < f[len(f) // 2]


def test_the_bow_glides_to_a_new_stops_place():
    """A slurred change from D5 (third finger on the A) to the open A: the bow's distance from
    the bridge (beta times the speaking length) moves over ``BOW_X_GLIDE_S``, never in one
    sample (sessions 1-17 jumped ~1 cm: a stuck bow let the string go as a pluck,
    docs/VIOLIN_PLAN.md "The louré's ticks")."""
    ev = [Event(0.1, 74, True, 0.5), Event(0.6, 69, True, 0.5), Event(0.61, 74, False)]
    ev.append(Event(1.2, 69, False))
    ctl, _ = _perform(ev, 1.4, strokes=[(0.1, 1.2)])
    i = int(0.6 * FS)
    step = np.abs(np.diff(ctl.bow_x_m[i - 10 : i + int(0.08 * FS)]))
    assert ctl.bow_x_m[i + int(0.07 * FS)] > 1.2 * ctl.bow_x_m[i - 10]  # it moved ...
    assert step.max() < 1e-5  # ... but continuously (< 10 um per sample)


def test_a_dynamic_holds_through_the_bows_stop_before_a_rest():
    """A note with a dynamic followed by a rest: while the bow stops and lifts, its force falls
    with the stop's ramps, not in one step to pp's (``DYN_HOLD``)."""
    t0, t1 = 0.1, 0.6
    ev = [Event(t0, 74, True, 0.6), Event(t1, 74, False)]
    n = int(1.2 * FS) + 2
    t = np.arange(n) / FS
    dyn = np.where((t >= t0) & (t < t1), 0.6, 0.0)
    ctl, _ = _perform(ev, 1.2, dynamic=dyn)
    f = ctl.bow_force_n.max(axis=1)
    i = int(t1 * FS)
    # until session 18 it fell x 0.09 within 1 ms (the ratios' grid) at the note's end
    assert f[i + int(0.002 * FS)] > 0.9 * f[i - int(0.001 * FS)]
