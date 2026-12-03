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


def test_the_bare_double_reed_runs_alike():
    """No embouchure arrays: the reed's own constants."""
    geo = od.main_oboe()
    ctl = od.perform(geo, [dr.Event(0.02, 69, True, 0.5), dr.Event(0.2, 69, False)], 0.22)
    bare = air.Controls(ctl.mouth_pa, ctl.tongue, ctl.hole_area_m2)
    reed = dr.Reed(volume_m3=geo.reed().volume_m3)
    _close(reed_rust.simulate_double(geo.bore(), bare, reed), dr.simulate(geo.bore(), bare, reed))
