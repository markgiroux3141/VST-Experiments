"""The Bb tuba played by its valves (varimu/woodwind/tuba.py on brass.py; docs WOODWIND_PLAN.md
"The tuba"). On explicit geometries where a fit would be slow: only the measured curve is read."""

from __future__ import annotations

import math

import numpy as np
import pytest

from varimu.woodwind import brass
from varimu.woodwind import reference as ref
from varimu.woodwind import tuba as tu

N = tu.midi_of


def test_the_measured_impedance_has_the_be994s_resonances():
    r = tu.measured_resonances()
    assert r.size == 11
    # The 2nd resonance is Bb1's (58.27 Hz); the series is near-harmonic on Bb0, a cone's
    assert abs(1200 * math.log2(r[0] / brass.hz(N("A#1")))) < 10
    n = np.arange(2, 13)
    c = 1200 * np.log2(r / (n * r[0] / 2))
    assert np.all(np.abs(c) < 45)
    assert c[1] < -25  # the 3rd resonance is flat (F2 played on a lip that lifts it)


def test_the_bore_has_its_published_ends_and_a_monotone_branch():
    b = tu.Branch()
    p = tu.main_profile(b)
    assert p.r_m[0] == tu.CUP_R_M == 16.5e-3
    assert min(p.r_m) == tu.THROAT_R_M == 4.15e-3
    assert math.isclose(p.r_m[-1], tu.BELL_R_M) and math.isclose(tu.BELL_R_M, 0.2415)
    y = np.linspace(0, 1, 500)
    r = tu.branch_radius(b, y)
    assert math.isclose(r[0], tu.BORE_R_M) and np.all(np.diff(r) > 0)
    # the slide adds twice its pull to the valve section
    assert math.isclose(tu.main_profile(b, 0.01).length_m - p.length_m, 0.02)


def test_the_chart_is_the_four_valve_fingering():
    expect = {
        "D#1": ((1, 4), 2), "E1": ((2, 4), 2), "F1": ((4,), 2), "G1": ((1, 2), 2),
        "A#1": ((), 2), "B1": ((2, 4), 3), "C2": ((4,), 3), "F2": ((), 3),
        "F#2": ((2, 3), 4), "A#2": ((), 4), "B2": ((1, 2), 5), "D3": ((), 5),
        "D#3": ((1,), 6), "F3": ((), 6), "F#3": ((2, 3), 8), "A#3": ((), 8),
        "B3": ((2,), 9), "C4": ((), 9), "C#4": ((2,), 10), "D4": ((), 10),
    }  # fmt: skip
    for n, entry in expect.items():
        assert tu.CHART[N(n)] == entry, n
    assert tu.NOTES == tuple(range(N("D#1"), N("D4") + 1))


def test_the_engine_constants_are_set_only_inside_the_tubas_calls():
    stroke = brass.VALVE_STROKE_M
    with tu.engine():
        assert brass.VALVE_STROKE_M == pytest.approx(3.1 * tu.BORE_R_M)
        assert brass.VALVE_STROKE_M > 2 * tu.BORE_R_M  # the straight ports close fully
        assert brass.LIP_H_MAX_M >= 1.0
    assert brass.VALVE_STROKE_M == stroke


def test_each_valve_lowers_the_resonances_by_about_its_interval():
    geo = tu.Geometry()  # the loops' first guess
    f4 = tu.resonance_hz(geo, np.zeros(4), 115.0)
    for k, semis in enumerate(tu.INTERVALS):
        v = np.zeros(4)
        v[k] = 1.0
        c = 1200 * math.log2(tu.resonance_hz(geo, v, f4 * 2 ** (-semis / 12)) / f4)
        assert abs(c + 100 * semis) < 60, (k, c)


def test_valves_up_seal_the_loops():
    geo = tu.Geometry()
    f = np.arange(50.0, 200.0, 1.0)
    za = tu.input_impedance(geo, np.zeros(4), f)
    longer = tu.Geometry(loops_m=tuple(1.3 * x for x in tu.loop_guess()))
    zb = tu.input_impedance(longer, np.zeros(4), f)
    assert np.max(np.abs(za - zb) / np.abs(za)) < 2e-3


def test_the_open_horn_plays_its_partials():
    geo = tu.Geometry(breath_k_pa_hz=20.0)
    for n in ("A#1", "A#2"):
        m = N(n)
        out = tu.blow(geo, m)
        mp = out["mouthpiece"]
        assert np.all(np.isfinite(mp)) and np.max(np.abs(mp)) < 1e5
        f = tu.sounding(out, m)
        assert np.isfinite(f) and abs(1200 * math.log2(f / brass.hz(m))) < 120, (n, f)


def test_a_slur_keeps_the_breath_and_moves_the_lips_and_valves():
    geo = tu.Geometry()
    ev = [
        brass.Event(0.02, N("C2"), True),  # valve 4, partial 3
        brass.Event(0.21, N("C2"), False),
        brass.Event(0.20, N("A#2"), True),  # legato: valve 4 up, partial 4
        brass.Event(0.40, N("A#2"), False),
    ]
    ctl = tu.perform(geo, ev, 0.5)
    i, j = int(0.19 * brass.FS_SIM), int(0.30 * brass.FS_SIM)
    assert ctl.valves[i, 3] == 1.0 and np.all(ctl.valves[i, :3] == 0.0)
    assert np.all(ctl.valves[j] == 0.0)
    assert ctl.tongue[i:j].max() == 0.0
    assert ctl.lip_hz[j] > ctl.lip_hz[i]
    assert ctl.mouth_pa[i:j].min() > 0.5 * ctl.mouth_pa[i]


@pytest.mark.skipif(not ref.IOWA_TUBA.exists(), reason="the Iowa tuba isn't downloaded")
def test_the_iowa_tuba_cuts_into_verified_notes():
    mf = ref.reference_tones("mf", ref.TUBA, verify_cents=50)
    assert set(range(N("F1"), N("C4") + 1)) <= set(mf)
    # its low notes' fundamental is weak: the energy sits around h4-h6
    for m in (N("F1"), N("A#1"), N("C2")):
        assert mf[m].harmonics_db[0] < -10


def test_the_breath_follows_the_tubas_own_threshold_law():
    geo = tu.Geometry(breath_k_pa_hz=8.0, breath_exp=1.6)
    with tu.engine(**geo.constants()):
        lo = brass.breath_pa(N("A#1"), 0.0)
        hi = brass.breath_pa(N("A#3"), 0.0)
        loud = brass.breath_pa(N("A#1"), 1.0)
    law = 8.0 * 100 * (brass.hz(N("A#1")) / 100) ** 1.6
    assert lo == pytest.approx(brass.BREATH_OVER[0] * law)
    assert loud == pytest.approx(brass.BREATH_OVER[1] * law)
    assert hi / lo == pytest.approx(4**1.6)  # two octaves
    assert brass.breath_pa(N("A#1"), 0.0) == pytest.approx(  # restored: the trumpet's K f
        brass.BREATH_K_PA_HZ * brass.hz(N("A#1")) * brass.BREATH_OVER[0]
    )


# The fitted bore (cache/woodwind/tuba_bore_*.json, 2026-11-29), written out so no fit runs.
FITTED = tu.Branch(
    4.6595034085981215,
    (0.015079442507531009, 0.025969172991939196, 0.043703163918101556,
     0.07471227970076572, 0.10432354930415333),
    0.3624457936797385,
    0.5256252957424379,
)  # fmt: skip


def test_the_fitted_bore_has_the_be994s_resonances_and_even_valves():
    c = tu.resonance_cents(FITTED)  # the pedal first, then the 11
    assert abs(c[0]) < 40  # the measured pedal resonance, 33.0 Hz
    assert np.sqrt(np.mean(c**2)) < 15 and np.max(np.abs(c)) < 30
    sh = tu.valve_shifts(FITTED)  # valves 1 and 4 on resonances 2-6
    assert np.all(np.abs(sh[0] + 200) < 40) and np.all(np.abs(sh[1] + 500) < 80)
    assert tu.valve_spread_cents(FITTED) < 20
    # the first fit's horn (open resonances only) had uneven valves: what the spread term fixed
    first = tu.Branch(
        3.9615394694889243,
        (0.021803962980539743, 0.035128304026632313, 0.07631652526745478,
         0.09670335376944127, 0.13653559970767218),
    )  # fmt: skip
    assert tu.valve_spread_cents(first) > 50
