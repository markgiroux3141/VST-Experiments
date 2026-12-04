"""The reeds' time loops in Rust (crates/circuitsim/src/woodwind.rs, driven by
``varimu.woodwind.reed_rust``) against the Python references ``air.simulate`` and
``double_reed.simulate``."""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("circuitsim")

from varimu.woodwind import air, reed_rust  # noqa: E402
from varimu.woodwind import clarinet as cl  # noqa: E402
from varimu.woodwind import double_reed as dr  # noqa: E402
from varimu.woodwind import oboe_design as od  # noqa: E402


def _close(a: dict, b: dict) -> None:
    assert set(a) == set(b)
    for k in b:
        x, y = np.asarray(a[k]), np.asarray(b[k])
        scale = max(float(np.max(np.abs(y))), 1e-30)
        err = float(np.max(np.abs(x - y))) / scale
        assert err < 1e-9, (k, err)


def _clarinet_phrase():
    """Tongued from silence, a slur up across the break and down, a re-attack: fingers moving,
    the register key, the tongue."""
    w = lambda n: cl.midi_of(n) - cl.WRITTEN_SHIFT  # noqa: E731
    ev = [
        air.Event(0.02, w("G4"), True, 0.25),
        air.Event(0.10, w("C5"), True, 0.25),
        air.Event(0.11, w("G4"), False),
        air.Event(0.18, w("E4"), True, 0.12),
        air.Event(0.19, w("C5"), False),
        air.Event(0.24, w("E4"), False),
        air.Event(0.26, w("E5"), True, 0.6),
        air.Event(0.32, w("E5"), False),
    ]
    return cl.tune(verbose=False), cl.perform(ev, 0.34, seed=3)


def test_the_clarinet_runs_alike_in_both_engines():
    geo, ctl = _clarinet_phrase()
    _close(cl.simulate(geo, ctl, engine="rust"), cl.simulate(geo, ctl, engine="python"))


@pytest.mark.parametrize("breath", [1.0, 2.2])
def test_the_reed_rolling_onto_the_lay_runs_alike(monkeypatch, breath):
    """air.REED_ROLL (docs/CLARINET_DEPTH_PLAN.md step 3), at the phrase's breath and past p_M."""
    monkeypatch.setattr(air, "REED_ROLL", True)
    geo, ctl = _clarinet_phrase()
    ctl = air.Controls(ctl.mouth_pa * breath, ctl.tongue, ctl.hole_area_m2)
    _close(cl.simulate(geo, ctl, engine="rust"), cl.simulate(geo, ctl, engine="python"))


@pytest.mark.parametrize("radiation,viscous", [(True, 0.0), (False, 1.0), (False, 0.0)])
def test_the_single_reeds_hole_variants_run_alike(monkeypatch, radiation, viscous):
    monkeypatch.setattr(air, "HOLE_RADIATION", radiation)
    monkeypatch.setattr(air, "HOLE_VISCOUS", viscous)
    monkeypatch.setattr(air, "CURL_START", 0.3)
    monkeypatch.setattr(air, "REED_SWEPT_M2", 5e-5)
    monkeypatch.setattr(air, "REED_CHANNEL_M", 2e-3)
    geo, ctl = _clarinet_phrase()
    ctl = air.Controls(ctl.mouth_pa[:20000], ctl.tongue[:20000], ctl.hole_area_m2[:20000])
    _close(cl.simulate(geo, ctl, engine="rust"), cl.simulate(geo, ctl, engine="python"))


def test_the_clarinet_with_a_vocal_tract_runs_alike():
    from varimu.woodwind import tract

    geo, ctl = _clarinet_phrase()
    tr = tract.from_story()
    _close(cl.simulate(geo, ctl, tr, engine="rust"), cl.simulate(geo, ctl, tr, engine="python"))


def test_the_oboe_runs_alike_in_both_engines():
    """The main oboe: its embouchure per sample (lips' place, beating pressure, damping,
    smoothing), tongued and slurred, a swell's worth of velocities."""
    geo = od.main_oboe()
    ev = [
        dr.Event(0.02, 62, True, 0.0),
        dr.Event(0.12, 74, True, 2 / 3),
        dr.Event(0.13, 62, False),
        dr.Event(0.22, 74, False),
        dr.Event(0.24, 59, True, 1.0),
        dr.Event(0.34, 59, False),
    ]
    ctl = od.perform(geo, ev, 0.36, seed=2)
    _close(od.simulate(geo, ctl, engine="rust"), od.simulate(geo, ctl, engine="python"))


def test_the_oboe_with_the_holes_viscous_loss_runs_alike(monkeypatch):
    """double_reed.HOLE_VISCOUS on (docs/fable/REEDS_FINDINGS.md R2): the half-hole and the
    octave key open (D5, A5), the reference's new branch against the Rust tube's."""
    monkeypatch.setattr(dr, "HOLE_VISCOUS", 1.0)
    geo = od.main_oboe()
    ev = [
        dr.Event(0.02, 74, True, 2 / 3),
        dr.Event(0.12, 81, True, 2 / 3),
        dr.Event(0.13, 74, False),
        dr.Event(0.22, 81, False),
    ]
    ctl = od.perform(geo, ev, 0.24, seed=2)
    a = od.simulate(geo, ctl, engine="rust")
    _close(a, od.simulate(geo, ctl, engine="python"))
    monkeypatch.setattr(dr, "HOLE_VISCOUS", 0.0)
    b = od.simulate(geo, ctl, engine="rust")
    assert np.max(np.abs(a["mouthpiece"] - b["mouthpiece"])) > 1.0  # the loss acts


def test_the_oboe_with_a_set_reed_opening_runs_alike():
    """Oboe.reed_open_m2 (docs/OBOE_DEPTH_PLAN.md Option 1): the reed's stiffness per sample, moved
    on a slur, in both engines; at a note's mf the rest opening is the set one."""
    from dataclasses import replace

    plain = replace(od.main_oboe(), reed_opens=(), reed_open_m2=None)
    geo = replace(plain, reed_open_m2=2e-6)
    ev = [
        dr.Event(0.02, 58, True, 2 / 3),
        dr.Event(0.12, 61, True, 2 / 3),
        dr.Event(0.13, 58, False),
        dr.Event(0.22, 61, False),
    ]
    ctl = od.perform(geo, ev, 0.24, seed=2)
    assert ctl.k_s_pa_m2 is not None
    k = int(0.08 * dr.FS_SIM)
    assert abs(ctl.p_m_pa[k] / ctl.k_s_pa_m2[k] - 2e-6) < 1e-12
    a = od.simulate(geo, ctl, engine="rust")
    _close(a, od.simulate(geo, ctl, engine="python"))
    b = od.simulate(plain, od.perform(plain, ev, 0.24, seed=2), engine="rust")
    assert np.max(np.abs(a["mouthpiece"] - b["mouthpiece"])) > 1.0  # the opening acts


def test_the_clarinets_reed_is_its_own():
    """clarinet.REED (set inside clarinet.simulate for both engines, the chalumeau's air.py reed
    restored after) with its attack's overshoot, in both engines."""
    geo, ctl = _clarinet_phrase()
    a = cl.simulate(geo, ctl, engine="rust")
    assert (air.REED_F_HZ, air.REED_DAMPING_S) == (2500.0, 6000.0)
    try:
        cl.use_reed((2500.0, 6000.0, 0.0, 0.03, 0.06))
        b = cl.simulate(geo, ctl, engine="rust")
    finally:
        cl.use_reed()
    assert np.max(np.abs(a["mouthpiece"] - b["mouthpiece"])) > 1.0


def test_the_bare_double_reed_runs_alike():
    """No embouchure arrays: the reed's own constants."""
    geo = od.main_oboe()
    ctl = od.perform(geo, [dr.Event(0.02, 69, True, 0.5), dr.Event(0.2, 69, False)], 0.22)
    bare = air.Controls(ctl.mouth_pa, ctl.tongue, ctl.hole_area_m2)
    reed = dr.Reed(volume_m3=geo.reed().volume_m3)
    _close(reed_rust.simulate_double(geo.bore(), bare, reed), dr.simulate(geo.bore(), bare, reed))


@pytest.mark.parametrize("smooth_cells", [True, False])
def test_the_measured_closure_runs_alike(monkeypatch, smooth_cells):
    """double_reed.SIDE_SHARE (docs/OBOE_DEPTH_PLAN.md "The reed physics, step 1"): the tip's slit
    and the sides' leak, tongued, re-attacked and slurred, with the embouchure's smoothing cells or
    without them, in both engines; the sides act."""
    monkeypatch.setattr(dr, "SIDE_SHARE", dr.MEASURED_SIDE_SHARE)
    monkeypatch.setattr(dr, "SIDE_STIFFNESS", dr.MEASURED_SIDE_STIFFNESS)
    monkeypatch.setattr(dr, "SMOOTH_S", dr.MEASURED_SMOOTH_S)
    geo = od.main_oboe()
    ev = [
        dr.Event(0.02, 60, True, 2 / 3),
        dr.Event(0.10, 60, False),
        dr.Event(0.12, 60, True, 1.0),
        dr.Event(0.20, 72, True, 2 / 3),
        dr.Event(0.21, 60, False),
        dr.Event(0.28, 72, False),
    ]
    ctl = od.perform(geo, ev, 0.30, seed=2)
    if not smooth_cells:
        ctl.smooth_s = None
    a = od.simulate(geo, ctl, engine="rust")
    _close(a, od.simulate(geo, ctl, engine="python"))
    monkeypatch.setattr(dr, "SIDE_SHARE", 0.0)
    b = od.simulate(geo, ctl, engine="rust")
    assert np.max(np.abs(a["mouthpiece"] - b["mouthpiece"])) > 1.0  # the sides act
