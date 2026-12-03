"""The reed tools of docs/fable/REEDS_FINDINGS.md (``varimu/woodwind/fable/reeds.py``): the tube
in the Laplace domain against the design's own impedance, the reeds' admittances against their
static laws, the fast YIN against ``air.yin_track``, and the two findings the linear stability
analysis rests on (the main oboe's low notes start on a high mode; the clarinet's twelfth mode
grows like the fundamental with the model's reed and not with a lip-damped one)."""

from __future__ import annotations

import math

import numpy as np
import pytest

from varimu.woodwind import air
from varimu.woodwind import double_reed as dr
from varimu.woodwind import oboe as ob
from varimu.woodwind import oboe_design as od
from varimu.woodwind.fable import reeds as fr


@pytest.fixture(scope="module")
def oboe():
    return od.main_oboe()


def test_tube_impedance_is_the_designs(oboe):
    f = np.geomspace(170.0, 3400.0, 120)
    for name in ("A#3", "G4", "D5"):
        m = ob.midi_of(name)
        z0 = od.input_impedance(oboe, f, ob.fingering(m)[None, :])[0]
        z1 = fr.tube_impedance(
            oboe.bore(), fr.oboe_areas(oboe, m), 2j * np.pi * f, oboe.reed_volume_m3,
            hole_viscous=dr.HOLE_VISCOUS,
        )  # fmt: skip
        assert np.max(np.abs(z1 - z0) / np.abs(z0)) < 1e-9


def test_the_designs_impedance_has_the_engines_hole_loss(oboe, monkeypatch):
    """oboe_design.input_impedance with double_reed.HOLE_VISCOUS set equals the Laplace-domain tube
    with the loss (the design tool and the engine agree)."""
    monkeypatch.setattr(dr, "HOLE_VISCOUS", 1.0)
    f = np.geomspace(170.0, 3400.0, 120)
    for name in ("G4", "D5", "A5"):
        m = ob.midi_of(name)
        z0 = od.input_impedance(oboe, f, ob.fingering(m)[None, :])[0]
        z1 = fr.tube_impedance(
            oboe.bore(), fr.oboe_areas(oboe, m), 2j * np.pi * f, oboe.reed_volume_m3,
            hole_viscous=1.0,
        )  # fmt: skip
        assert np.max(np.abs(z1 - z0) / np.abs(z0)) < 1e-9


def test_hole_viscous_loss_only_touches_open_holes(oboe):
    f = np.geomspace(170.0, 2000.0, 200)
    s = 2j * np.pi * f
    m = ob.midi_of("A#3")  # every hole shut
    z0 = fr.tube_impedance(oboe.bore(), fr.oboe_areas(oboe, m), s, oboe.reed_volume_m3)
    z1 = fr.tube_impedance(
        oboe.bore(), fr.oboe_areas(oboe, m), s, oboe.reed_volume_m3, hole_viscous=1.0
    )
    assert np.allclose(z0, z1, rtol=1e-12)
    m = ob.midi_of("G4")
    z0 = fr.tube_impedance(oboe.bore(), fr.oboe_areas(oboe, m), s, oboe.reed_volume_m3)
    z1 = fr.tube_impedance(
        oboe.bore(), fr.oboe_areas(oboe, m), s, oboe.reed_volume_m3, hole_viscous=1.0
    )
    assert np.abs(z1).max() < np.abs(z0).max()


def test_single_reed_admittance_is_the_static_law():
    """At low frequency: Y = w H0 sqrt(2 / (rho p_M)) (3 gamma - 1) / (2 sqrt(gamma))."""
    for gamma in (0.3, 0.5, 0.7):
        pt = fr.SingleReedPoint(mouth_pa=gamma * air.REED_CLOSING_PA)
        y = pt.admittance(np.array([1e-3 + 0j]))[0]
        want = (
            air.REED_WIDTH_M * air.REED_OPENING_M * math.sqrt(2 / (air.RHO * air.REED_CLOSING_PA))
            * (3 * gamma - 1) / (2 * math.sqrt(gamma))
        )  # fmt: skip
        assert y.real == pytest.approx(want, rel=1e-6)


def test_double_reed_admittance_is_the_static_curves_slope():
    """At low frequency Y is minus the slope of the static flow against the pressure
    difference (the bore's pressure up = the difference down), recovery included."""
    for pm, p_m in ((3800.0, 13e3), (3800.0, 8e3), (6000.0, 35e3)):
        kw = dict(p_m_pa=p_m, f_hz=2500.0, damping_s=9000.0)
        d = 1.0
        q1 = fr.DoubleReedPoint(mouth_pa=pm + d, **kw).static()["q"]
        q0 = fr.DoubleReedPoint(mouth_pa=pm - d, **kw).static()["q"]
        y = fr.DoubleReedPoint(mouth_pa=pm, **kw).admittance(np.array([1e-3 + 0j]))[0]
        assert y.real == pytest.approx(-(q1 - q0) / (2 * d), rel=2e-3)


def test_yin_fast_is_yin_track():
    fs = 48_000
    t = np.arange(int(0.25 * fs)) / fs
    f = 240 * 2 ** (0.2 * t)
    x = np.sin(2 * np.pi * np.cumsum(f) / fs) + 0.3 * np.sin(6 * np.pi * np.cumsum(f) / fs)
    x[: int(0.03 * fs)] = 0
    ta, fa, _ = air.yin_track(x, fs, fmin=100, fmax=800, frame_s=0.012, hop_s=0.002)
    tb, fb = fr.yin_fast(x, fs, fmin=100, fmax=800, frame_s=0.012, hop_s=0.002)
    assert np.allclose(ta, tb)
    assert np.array_equal(np.isfinite(fa), np.isfinite(fb))
    ok = np.isfinite(fa)
    assert np.allclose(fa[ok], fb[ok], rtol=1e-9)


def test_passive_modes_decay(oboe):
    class Off:
        def admittance(self, s):
            return np.zeros_like(np.asarray(s, dtype=complex))

    m = ob.midi_of("A#3")
    bore, area = oboe.bore(), fr.oboe_areas(oboe, m)
    mds = fr.modes(
        lambda s: fr.tube_impedance(bore, area, s, oboe.reed_volume_m3), Off(), 150.0, 1500.0
    )
    assert len(mds) >= 5
    for md in mds:
        assert md.growth_db_s < 0
        assert md.growth_db_s == pytest.approx(
            -20 / math.log(10) * math.pi * md.f_hz / md.q_tube, rel=0.02
        )


def test_the_main_oboes_low_notes_start_on_a_high_mode(oboe):
    """The finding behind R1: at the mf breath the first two modes of A#3 / B3 / C4 are linearly
    stable (the breath is under the fundamental's threshold) and a mode near 3-4 f0, pulled flat
    by the 1397 Hz reed, is the one that grows."""
    for name in ("A#3", "B3", "C4"):
        m = ob.midi_of(name)
        mds = fr.oboe_modes(oboe, m, 2 / 3, f_hi=5.5 * air.hz(m))
        assert mds[0].growth_db_s < -100 and mds[1].growth_db_s < 0
        top = max(mds, key=lambda md: md.growth_db_s)
        assert top.growth_db_s > 500 and 2.5 < top.f_hz / air.hz(m) < 4.6
    # A lip-damped stiffer reed at the same lips: nothing grows; the note needs the tongue's kick.
    m = ob.midi_of("A#3")
    mds = fr.oboe_modes(
        oboe, m, 2 / 3, f_hi=5.5 * air.hz(m), f_hz=2800.0, damping_s=12566.0, p_m_pa=11.5e3
    )
    assert max(md.growth_db_s for md in mds) < 150


def test_the_clarinets_twelfth_needs_a_lightly_damped_reed():
    """The finding behind R3b: on written G4's fingering (no vent) the third-harmonic mode grows
    as fast as the fundamental with the model's reed (q_r 0.38) and far slower with the lip's
    damping at the top of the measured range (q_r ~1.5)."""
    from varimu.woodwind import clarinet as cl

    geo = cl.tune(verbose=False)
    bore = geo.bore()
    m = cl.midi_of("G4") - cl.WRITTEN_SHIFT
    f0 = air.hz(m)
    area = air.hole_area(
        air.hole_heights(cl.KEYWORK, cl.fingering(m)[None, :]), np.asarray(cl.HOLE_B)
    )[0]

    def growth(damping):
        pt = fr.SingleReedPoint(mouth_pa=0.5 * air.REED_CLOSING_PA, damping_s=damping)
        mds = fr.modes(
            lambda s: fr.tube_impedance(bore, area, s, hole_viscous=air.HOLE_VISCOUS),
            pt,
            0.5 * f0,
            3.6 * f0,
        )
        own = min(mds, key=lambda md: abs(math.log(md.f_hz / f0)))
        third = min(mds, key=lambda md: abs(math.log(md.f_hz / (3 * f0))))
        return own.growth_db_s, third.growth_db_s

    own, third = growth(air.REED_DAMPING_S)
    assert third > 0.9 * own > 0
    own, third = growth(24000.0)
    assert own > 500 and third < 0.2 * own


def test_run_double_is_the_engine(oboe):
    m = ob.midi_of("G4")
    ev = [dr.Event(0.02, m, True, 2 / 3), dr.Event(0.12, m, False)]
    ctl = od.perform(oboe, ev, 0.15, seed=1)
    a = od.simulate(oboe, ctl)
    b = fr.run_double(oboe, ctl)
    for k in ("mouthpiece", "radiated", "reed", "flow"):
        assert np.max(np.abs(a[k] - b[k])) <= 1e-12 * max(np.max(np.abs(a[k])), 1e-30)
