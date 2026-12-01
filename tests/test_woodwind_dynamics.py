"""Dynamics within a note (varimu/woodwind/dynamics.py): the curves from a score, and the
controls following them on the oboe and the clarinet."""

from __future__ import annotations

import numpy as np
import pytest

from varimu.woodwind import air
from varimu.woodwind import clarinet as cl
from varimu.woodwind import double_reed as dr
from varimu.woodwind import dynamics as dy
from varimu.woodwind import oboe as ob
from varimu.woodwind import oboe_design as od

FS = air.FS_SIM


def test_hairpin_marks():
    assert dy.hairpin("(<>76") == ("<>", 0.76)
    assert dy.hairpin("<80~") == ("<", 0.80)
    assert dy.hairpin(">5") == (">", 0.05)
    for plain in ("", "(", ".", "tr0", "fp", "g("):
        assert dy.hairpin(plain) is None


def test_curves():
    # unmarked, no arc: flat
    assert dy.curve(1.0, 2.0, 60, 0.5).flat()
    # a crescendo arrives at its target, starts at the note's velocity
    s = dy.curve(1.0, 2.0, 60, 0.4, marks="<80")
    assert s.knots_v[0] == 0.4 and s.knots_v[-1] == pytest.approx(0.8)
    assert np.all(np.diff(s.knots_v) >= -1e-12)
    # a messa di voce peaks at its target mid-note and comes back
    s = dy.curve(0.0, 1.0, 60, 0.3, marks="<>70")
    assert float(np.interp(0.5, s.knots_t, s.knots_v)) == pytest.approx(0.7)
    assert s.knots_v[-1] == pytest.approx(0.3)
    # the arc through the note, offset by the note's accent
    arc = dy.arc_knots([(0.0, 1.0, 0.5, 0.7)])
    s = dy.curve(0.0, 1.0, 60, 0.53, arc)
    assert s.knots_v[-1] == pytest.approx(0.73)
    # fp: forte at the onset, the arc's level after the fall
    s = dy.curve(0.0, 1.0, 60, 0.8, arc, fp=True)
    assert s.knots_v[0] == 0.8
    t = dy.FP_HOLD_S + dy.FP_FALL_S + 0.01
    assert float(np.interp(t, s.knots_t, s.knots_v)) == pytest.approx(np.interp(t, *arc), abs=1e-3)


def test_arc_steps_at_a_barline_move_over_the_jump_time():
    ts, vs = dy.arc_knots([(0.0, 2.0, 0.5, 0.5), (2.0, 4.0, 0.6, 0.6), (4.0, 6.0, 0.6, 0.8)])
    assert np.all(np.diff(ts) > 0)
    assert np.interp(2.0 - dy.ARC_JUMP_S, ts, vs) == pytest.approx(0.5)
    assert np.interp(2.0, ts, vs) == pytest.approx(0.6)  # a note on the barline: its bar's
    assert np.interp(5.0, ts, vs) == pytest.approx(0.7)


def _oboe_ctl(vel=0.5, seconds=1.2):
    geo = od.main_oboe()
    m = ob.midi_of("C5")
    ev = [dr.Event(0.05, m, True, vel), dr.Event(1.0, m, False)]
    return geo, m, od.perform(geo, ev, seconds, ideal=True)


def test_flat_dynamics_leave_the_controls_alone():
    geo, m, ctl = _oboe_ctl()
    out = dy.apply(ctl, [dy.curve(0.05, 1.0, m, 0.5)], ob.breath_pa, dy.oboe_embouchure(geo))
    assert out is ctl


def test_the_breath_follows_the_dynamic_relative_to_the_note():
    geo, m, ctl = _oboe_ctl()
    s = dy.curve(0.05, 1.0, m, 0.5, marks="<90")
    out = dy.apply(ctl, [s], ob.breath_pa, None)
    i = int(0.8 * FS)  # past the attack, inside the crescendo
    v = float(np.interp(i / FS, s.knots_t, s.knots_v))
    want = ctl.mouth_pa[i] * ob.breath_pa(m, v) / ob.breath_pa(m, 0.5)
    assert out.mouth_pa[i] == pytest.approx(want, rel=2e-3)
    assert out.mouth_pa[: int(0.05 * FS)].tolist() == ctl.mouth_pa[: int(0.05 * FS)].tolist()
    # after the note's end the change hands back within the legato ramp
    j = int((1.0 + 0.031) * FS)
    assert out.mouth_pa[j:].tolist() == ctl.mouth_pa[j:].tolist()
    assert out.reed_hz is ctl.reed_hz  # breath only


def test_the_oboes_embouchure_reaches_the_ff_cell_inside_a_crescendo():
    geo = od.main_oboe()
    m = next(m for m, *_ in geo.ff_slots if ob.name_of(m) not in dy.OBOE_HOLD_LIPS)
    ev = [dr.Event(0.05, m, True, 0.5), dr.Event(1.0, m, False)]
    ctl = od.perform(geo, ev, 1.2, ideal=True)
    s = dy.curve(0.05, 1.0, m, 0.5, marks="<100")
    out = dy.apply(ctl, [s], ob.breath_pa, dy.oboe_embouchure(geo))
    i = int(0.99 * FS)  # the crescendo's end (95 % of the note) passed
    assert out.reed_hz[i] == pytest.approx(geo.embouchure_at(m, 1.0), rel=1e-9)
    assert out.p_m_pa[i] == pytest.approx(geo.lip_pressure_at(m, 1.0), rel=1e-9)
    assert out.mouth_pa[i] == pytest.approx(
        ctl.mouth_pa[i] * ob.breath_pa(m, 1.0) / ob.breath_pa(m, 0.5), rel=1e-9
    )


def test_the_pp_embouchure_blends_into_mf_up_to_mp():
    geo = od.main_oboe()
    m, f_pp, pm_pp = geo.pp_slots[0]
    f_mf, pm_mf = geo.embouchure(m), geo.lip_pressure(m)
    assert od.pp_share(0.0) == 1.0 and od.pp_share(od.PP_VEL) == 1.0 and od.pp_share(1 / 3) == 0.0
    assert (geo.embouchure_at(m, od.PP_VEL), geo.lip_pressure_at(m, od.PP_VEL)) == (f_pp, pm_pp)
    assert (geo.embouchure_at(m, 1 / 3), geo.lip_pressure_at(m, 1 / 3)) == (f_mf, pm_mf)
    vs = np.linspace(0, 2 / 3, 201)
    hz = np.array([geo.embouchure_at(m, v) for v in vs])
    assert np.max(np.abs(np.diff(np.log(hz)))) < 0.05 * abs(np.log(f_pp / f_mf)) + 1e-12


def test_the_clarinets_breath_follows_and_nothing_else_moves():
    m = cl.NOTES[10]
    ev = [air.Event(0.05, m, True, 0.2), air.Event(1.0, m, False)]
    ctl = cl.perform(ev, 1.2, ideal=True)
    lo, hi = air.BREATH_GAMMA

    def breath(_m, v):
        return (lo + (hi - lo) * v) * air.REED_CLOSING_PA

    s = dy.curve(0.05, 1.0, m, 0.2, marks="<>40")
    out = dy.apply(ctl, [s], breath, dy.oboe_embouchure(od.main_oboe()))  # ignored: no fields
    i = int(0.525 * FS)
    want = ctl.mouth_pa[i] * breath(m, 0.4) / breath(m, 0.2)
    assert out.mouth_pa[i] == pytest.approx(want, rel=1e-3)
    assert out.hole_area_m2 is ctl.hole_area_m2


def test_the_held_notes_keep_their_lips_and_follow_on_the_breath():
    geo = od.main_oboe()
    held = "A5"  # a note with ff cells and lips of its own, held here by name
    m = ob.midi_of(held)
    ev = [dr.Event(0.05, m, True, 0.5), dr.Event(1.0, m, False)]
    ctl = od.perform(geo, ev, 1.2, ideal=True)
    out = dy.apply(ctl, [dy.curve(0.05, 1.0, m, 0.5, marks="<100")], ob.breath_pa,
                   dy.oboe_embouchure(geo, (held,)))  # fmt: skip
    for f in ("reed_hz", "p_m_pa", "damping_s", "smooth_s"):
        assert np.array_equal(getattr(out, f), getattr(ctl, f)), f
    assert not np.array_equal(out.mouth_pa, ctl.mouth_pa)
