"""The reeds' loudness by dynamic (varimu/woodwind/loudness.py; docs/WOODWIND_PLAN.md,
"Loudness")."""

from __future__ import annotations

import math

import numpy as np

from varimu.woodwind import air, loudness
from varimu.woodwind import clarinet as cl


def notes_in_table() -> list[int]:
    return sorted(loudness.clarinet_table())


def test_from_mf_up_the_clarinet_keeps_its_old_law():
    for m in notes_in_table():
        for v in (0.25, 0.4, 0.85, 1.0):
            assert loudness.clarinet_gamma(m, v) == loudness.linear_gamma(v)


def test_below_mf_the_breath_falls_to_the_notes_floor_and_no_lower():
    for m in notes_in_table():
        g, _ = loudness.clarinet_table()[m]
        if g[0] >= loudness.linear_gamma(loudness.CLARINET_MF_VEL):
            continue  # speaks only from mf up (A4): the old law, as before
        vals = [loudness.clarinet_gamma(m, v) for v in np.linspace(0, 0.25, 11)]
        assert all(b >= a - 1e-12 for a, b in zip(vals, vals[1:], strict=False))  # monotone
        assert vals[0] >= g[0] - 1e-12
        assert vals[-1] == loudness.linear_gamma(0.25)


def test_a_low_notes_pp_is_about_eleven_db_under_its_mf_in_the_table():
    m = 52  # E3
    g, lv = loudness.clarinet_table()[m]
    l_mf = float(np.interp(loudness.linear_gamma(0.25), g, lv))
    l_pp = float(np.interp(loudness.clarinet_gamma(m, 0.0), g, lv))
    assert abs(l_mf - l_pp + loudness.CLARINET_PP_DB) < 0.2


def test_the_breath_is_reshaped_only_where_the_laws_differ():
    ev = [air.Event(0.02, 60, True, 0.5), air.Event(0.3, 60, False)]
    a = cl.perform(ev, 0.4, ideal=True, law="level")
    b = cl.perform(ev, 0.4, ideal=True, law="linear")
    assert np.array_equal(a.mouth_pa, b.mouth_pa)
    ev = [air.Event(0.02, 60, True, 0.0), air.Event(0.3, 60, False)]
    a = cl.perform(ev, 0.4, ideal=True, law="level")
    b = cl.perform(ev, 0.4, ideal=True, law="linear")
    i = int(0.2 * air.FS_SIM)
    want = loudness.clarinet_gamma(60, 0.0) / loudness.linear_gamma(0.0)
    assert math.isclose(a.mouth_pa[i] / b.mouth_pa[i], want, rel_tol=1e-9)
    assert np.array_equal(a.tongue, b.tongue)


def test_the_clarinets_law_blows_the_players_pascals_from_mf_up():
    """clarinet.perform's default law (2026-12-03): loudness.PLAYERS_KPA from mf up, in pascals,
    whatever the reed's p_M; below mf each note's level curve, which puts pp inside the players'
    measured softest (2.1-2.9 kPa) and p near Pamies-Vila's 2.7 kPa."""
    v, kpa = zip(*loudness.PLAYERS_KPA, strict=True)
    for vel in (0.25, 0.6, 0.85):
        ev = [air.Event(0.02, 60, True, vel), air.Event(0.3, 60, False)]
        ctl = cl.perform(ev, 0.4, ideal=True, attack=False)
        i = int(0.2 * air.FS_SIM)
        assert abs(ctl.mouth_pa[i] / 1e3 - float(np.interp(vel, v, kpa))) < 0.02 * kpa[-1]
    with cl.air_reed():
        pp = [loudness.clarinet_players_gamma(m, 0.0) * cl.REED_P_M_PA for m in notes_in_table()]
        p = [loudness.clarinet_players_gamma(m, 0.12) * cl.REED_P_M_PA for m in notes_in_table()]
    assert 2100 < np.median(pp) < 2900
    assert 2400 < np.median(p) < 3300


def test_a_clarinet_pp_sounds_about_eleven_db_under_its_mf():
    geo = cl.tune(verbose=False)
    fs = air.FS_SIM

    def spl(vel: float) -> float:
        ev = [air.Event(0.02, 55, True, vel), air.Event(0.8, 55, False)]
        out = cl.simulate(geo, cl.perform(ev, 0.85, ideal=True))
        rad = out["radiated"][int(0.45 * fs) : int(0.78 * fs)]
        return 20 * math.log10(float(np.sqrt(np.mean(rad**2))))

    assert 9.0 < spl(0.25) - spl(0.0) < 13.0


def test_the_oboes_soft_embouchure_changes_nothing_from_mp_up():
    from varimu.woodwind import oboe as ob
    from varimu.woodwind import oboe_design as od

    geo = od.main_oboe()
    assert geo.pp_lips and geo.pp_breath
    for m, _ in geo.pp_breath:
        for v in (od.MP_VEL, 0.5, od.MF_VEL, 1.0):
            assert geo.breath_at(m, v) == ob.breath_pa(m, v)
        k = dict(geo.pp_breath)[m]
        assert math.isclose(geo.breath_at(m, 0.0), k * ob.breath_pa(m, 0.0))
        d_pp = dict((n, d) for n, d, _ in geo.pp_lips)[m]
        assert geo.damping_at(m, 0.0) == d_pp
        mid = geo.damping_at(m, 0.25)  # blended between pp's and mf's
        lo, hi = sorted((d_pp, geo.damping_at(m, od.MP_VEL)))
        assert lo <= mid <= hi


def test_an_oboe_pp_sounds_several_db_under_its_mf():
    from varimu.woodwind import double_reed as dr
    from varimu.woodwind import oboe as ob
    from varimu.woodwind import oboe_design as od

    geo = od.main_oboe()
    m = ob.midi_of("A5")
    fs = dr.FS_SIM

    def spl(vel: float) -> float:
        ev = [dr.Event(0.02, m, True, vel), dr.Event(0.9, m, False)]
        out = od.simulate(geo, od.perform(geo, ev, 0.95, ideal=True))
        assert np.isfinite(ob.sounding(out, m, 0.45, 0.88, 25.0))
        rad = out["radiated"][int(0.45 * fs) : int(0.88 * fs)]
        return 20 * math.log10(float(np.sqrt(np.mean(rad**2))))

    assert spl(od.MF_VEL) - spl(0.0) > 6.0
