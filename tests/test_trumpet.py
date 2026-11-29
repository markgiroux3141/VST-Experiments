"""The Bb trumpet played by its valves (varimu/woodwind/brass.py, trumpet.py; docs
WOODWIND_PLAN.md "The trumpet"). On explicit geometries: no fitting run is needed."""

from __future__ import annotations

import math

import numpy as np
import pytest

from varimu.woodwind import brass, impedance
from varimu.woodwind import reference as ref
from varimu.woodwind import trumpet as tr

LIP_MU = 7.3  # about the fitted value (cache/woodwind/trumpet_lips_*.json)


def W(name: str) -> int:  # noqa: N802
    return tr.midi_of(name) - tr.WRITTEN_SHIFT


def test_the_profile_is_openwinds_file_verbatim():
    assert len(tr.PROFILE) == 34
    assert tr.PROFILE[0] == (0.0, 8.4e-3)
    assert tr.PROFILE[5] == (1.7734052e-02, 1.8250000e-03)  # the throat
    assert tr.PROFILE[-1] == (1.4187041e00, 6.1000000e-02)  # the bell's rim
    xs = [p[0] for p in tr.PROFILE]
    assert xs == sorted(xs)
    cyl = [r for x, r in tr.PROFILE if 0.31 < x < 0.79]
    assert cyl == [] or all(r == tr.BORE_R_M for r in cyl)
    assert tr.Geometry().horn().main.radius(np.array([0.5]))[0] == tr.BORE_R_M


def test_the_chart_is_the_standard_fingering():
    expect = {
        "F#3": ((1, 2, 3), 2), "G3": ((1, 3), 2), "C4": ((), 2), "C#4": ((1, 2, 3), 3),
        "D4": ((1, 3), 3), "E4": ((1, 2), 3), "F#4": ((2,), 3), "G4": ((), 3),
        "G#4": ((2, 3), 4), "A4": ((1, 2), 4), "C5": ((), 4), "D5": ((1,), 5),
        "E5": ((), 5), "F5": ((1,), 6), "G5": ((), 6), "A5": ((1, 2), 8), "C6": ((), 8),
    }  # fmt: skip
    for w, entry in expect.items():
        assert tr.CHART[tr.midi_of(w)] == entry, w
    assert min(tr.CHART) == tr.midi_of("F#3") and max(tr.CHART) == tr.midi_of("C6")
    assert len(tr.CHART) == tr.midi_of("C6") - tr.midi_of("F#3") + 1


def test_a_piston_switches_its_paths_and_half_down_opens_both():
    r = tr.BORE_R_M
    full = math.pi * r * r
    s, lp = brass.port_areas(np.array([0.0, 0.5, 1.0]), r)
    assert math.isclose(s[0], full) and lp[0] == 0.0
    assert s[2] == 0.0 and math.isclose(lp[2], full)
    assert 0 < s[1] < full and 0 < lp[1] < full  # half-valved
    assert math.isclose(
        brass.overlap_area(np.array([r]), r)[0], (2 * math.pi / 3 - math.sqrt(3) / 2) * r * r
    )


def test_the_network_integrates_the_cup_and_closes_the_loops_when_up():
    geo = tr.Geometry(lip_mu=LIP_MU)
    horn = geo.horn()
    net = brass.build(horn)
    dx = brass.C / brass.FS_SIM / brass.COURANT

    def exact(prof: brass.Profile, end: float) -> float:  # pi int r^2, r linear per piece
        x, r = np.array(prof.x_m), np.array(prof.r_m)  # pieces as listed (steps kept)
        keep = np.flatnonzero(x < end)
        xs = np.append(x[keep], end)
        rs = np.append(r[keep], prof.radius(np.array([end]))[0])
        r0, r1, h = rs[:-1], rs[1:], np.diff(xs)
        return float(np.sum(math.pi * h * (r0 * r0 + r0 * r1 + r1 * r1) / 3))

    total = exact(horn.main, net.end_node * dx)
    total += sum(exact(v.loop, v.loop.length_m) for v in horn.valves)
    # Simpson's rule across the profile's two radius steps: ~0.4 mm^3 in all
    assert math.isclose(net.volume.sum(), total, rel_tol=1e-3)
    cup = horn.main.volume(0, 0.0177)  # the cup to the throat, ~1.6 cm^3
    assert 1.3e-6 < cup < 1.9e-6
    f = np.arange(200.0, 700.0, 1.0)
    z_a = impedance.input_impedance(geo.horn(), np.zeros(3), f)
    longer = tr.Geometry(lip_mu=LIP_MU, loops_m=(0.3, 0.2, 0.5))
    z_b = impedance.input_impedance(longer.horn(), np.zeros(3), f)
    # valves up: the loops are sealed off (but for half a cell's air at each junction)
    assert np.max(np.abs(z_a - z_b) / np.abs(z_a)) < 1e-3


def test_each_valve_lowers_the_resonances_by_about_its_interval():
    geo = tr.Geometry(lip_mu=LIP_MU)  # HyperPhysics' loop lengths
    f4 = tr.resonance_hz(geo, np.zeros(3), 460.0)
    for k, semis in enumerate(tr.INTERVALS):
        v = np.zeros(3)
        v[k] = 1.0
        target = f4 * 2 ** (-semis / 12)
        c = 1200 * math.log2(tr.resonance_hz(geo, v, target) / f4)
        assert abs(c + 100 * semis) < 40, (k, c)


def test_the_open_horn_plays_its_partials():
    geo = tr.Geometry(lip_mu=LIP_MU, lip_ratio=0.85)
    for w in ("C4", "G4", "C5"):
        m = W(w)
        out = tr.blow(geo, m, seconds=0.45)
        mp = out["mouthpiece"]
        assert np.all(np.isfinite(mp)) and np.max(np.abs(mp)) < brass.BREATH_MAX_PA * 3
        f = tr.sounding(out, m, 0.25)
        assert np.isfinite(f) and abs(1200 * math.log2(f / brass.hz(m))) < 60, (w, f)


def test_the_threshold_rises_with_the_note_as_fletcher_measured():
    geo = tr.Geometry(lip_mu=LIP_MU, lip_ratio=0.85)
    k = [tr.threshold_pa(geo, W(w), steps=6) / brass.hz(W(w)) for w in ("C4", "C5")]
    assert all(3.0 < x < 14.0 for x in k)  # Fletcher & Tarnopolsky: 4-8 Pa/Hz
    assert 0.5 < k[1] / k[0] < 2.0  # ~ proportional to f


def test_a_slur_keeps_the_breath_and_moves_the_lips_and_pistons():
    geo = tr.Geometry(lip_mu=LIP_MU)
    ev = [
        brass.Event(0.02, W("E4"), True),
        brass.Event(0.11, W("E4"), False),
        brass.Event(0.10, W("G4"), True),  # legato: valves 1 and 2 come up
        brass.Event(0.20, W("G4"), False),
    ]
    ctl = tr.perform(geo, ev, 0.3)
    i = int(0.09 * brass.FS_SIM)
    j = int(0.15 * brass.FS_SIM)
    assert np.all(ctl.valves[i, :2] == 1.0) and ctl.valves[i, 2] == 0.0
    assert np.all(ctl.valves[j] == 0.0)
    assert ctl.tongue[i:j].max() == 0.0  # no tongue in a slur
    assert ctl.lip_hz[j] > ctl.lip_hz[i]  # the 3rd partial's tension, a higher note
    assert ctl.mouth_pa[i:j].min() > 0.5 * ctl.mouth_pa[i]


@pytest.mark.skipif(not ref.IOWA_TRUMPET.exists(), reason="the Iowa trumpet isn't downloaded")
def test_the_iowa_trumpet_cuts_into_its_notes():
    for octave, midis in ref.TRUMPET.octaves.items():
        notes = ref.notes("mf", octave, ref.TRUMPET)
        assert sorted(notes) == list(midis)
        for m, x in notes.items():
            t = ref.tone(x, 44100.0, brass.hz(m))
            assert abs(1200 * math.log2(t.f0_hz / brass.hz(m))) < 50
