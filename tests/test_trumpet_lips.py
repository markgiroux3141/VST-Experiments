"""The brass engine with a configurable lip (docs/TRUMPET_PLAN.md, TP1): ``lips.simulate``'s
Python loop is ``brass.simulate`` bit for bit at ``Lip()``, and circuitsim's ``brass_run`` agrees
with it, with every option on."""

from __future__ import annotations

import numpy as np
import pytest

from varimu.woodwind import brass, lips
from varimu.woodwind import trumpet as tr

GEO = tr.Geometry(loops_m=(0.2175, 0.1177, 0.3256), lip_mu=7.33, slide_m=-0.0128)


def _controls(seconds: float = 0.12):
    # A tongued note, then valve 1 pressed mid-note (half-valved ports included).
    ev = [brass.Event(0.005, 58, True, 0.6), brass.Event(0.06, 56, True, 0.6)]
    return tr.perform(GEO, ev, seconds, seed=3)


def _horn():
    horn = GEO.horn()
    return horn, brass.build(horn)


def test_python_loop_is_brass_simulate():
    horn, net = _horn()
    ctl = _controls()
    a = brass.simulate(horn, ctl, net, lip_mu=GEO.lip_mu)
    b = lips.simulate(horn, ctl, lips.Lip(mu=GEO.lip_mu), net, engine="python")
    for k in ("radiated", "mouthpiece", "lips"):
        assert np.array_equal(a[k], b[k]), k


OPTIONS = [
    lips.Lip(mu=7.33),
    lips.Lip(
        mu=7.33,
        h_offset_m=-2e-4,
        area_exp=1.5,
        contact_k=4.0,
        contact_q=2.0,
        swept_m=3e-3,
        stiff_m=5e-4,
    ),
    lips.Lip(mu=5.0, area_exp=1.0, smooth_m=0.0, q=5.0),
]


@pytest.mark.parametrize("lip", OPTIONS)
def test_rust_agrees_with_python(lip):
    pytest.importorskip("circuitsim")
    horn, net = _horn()
    ctl = _controls()
    a = lips.simulate(horn, ctl, lip, net, engine="python")
    b = lips.simulate(horn, ctl, lip, net, engine="rust")
    for k in ("radiated", "mouthpiece", "lips", "h", "flow"):
        scale = max(float(np.max(np.abs(a[k]))), 1e-30)
        err = float(np.max(np.abs(a[k] - b[k]))) / scale
        assert err < 1e-9, (k, err)
    assert np.max(np.abs(a["mouthpiece"])) > 100.0  # it played


# The two-dimensional lip (docs/fable/TRUMPET_LIP_FABLE.md): Adachi & Sato's values, then
# every new option away from its default.
TWO_D = [
    lips.Lip(
        mu_hz=678.0,
        q=3.0,
        width_m=7e-3,
        k_m_hz=0.0,
        h_offset_m=2e-4,
        smooth_m=0.0,
        area_exp=1.0,
        swing_len_m=4e-3,
        thick_m=2e-3,
        x_rest_m=1e-3,
        q_closed=0.5,
        contact_k=6.0,
        contact_q=1e9,
    ),
    lips.Lip(
        mu_hz=900.0,
        q=3.0,
        width_m=10e-3,
        k_m_hz=0.0,
        h_offset_m=-1e-4,
        smooth_m=1e-4,
        area_exp=1.5,
        swing_len_m=4e-3,
        thick_m=2e-3,
        x_rest_m=1e-3,
        swing_ratio=0.8,
        q_swing=2.0,
        contact_k=100.0,
        contact_q=3.0,
        chan_closed=0.0,
        swing_sweep_m=4e-3,
        stiff_m=2e-3,
    ),
]


@pytest.mark.parametrize("lip", TWO_D)
def test_two_dimensional_lip_agrees(lip):
    pytest.importorskip("circuitsim")
    horn, net = _horn()
    ctl = _controls()
    a = lips.simulate(horn, ctl, lip, net, engine="python")
    b = lips.simulate(horn, ctl, lip, net, engine="rust")
    for k in ("radiated", "mouthpiece", "lips", "h", "flow", "swing"):
        scale = max(float(np.max(np.abs(a[k]))), 1e-30)
        err = float(np.max(np.abs(a[k] - b[k]))) / scale
        assert err < 1e-9, (k, err)
    assert np.max(np.abs(a["mouthpiece"])) > 100.0
    assert np.ptp(a["swing"]) > 1e-4  # the swing moved


def test_stability_analysis_finds_the_time_domain_threshold():
    """The loop gain's threshold (lip_analysis) against the engine's, on written C4."""
    pytest.importorskip("circuitsim")
    from varimu.woodwind import lip_analysis as la
    from varimu.woodwind import trumpet_lab as lab

    lip = TWO_D[0]
    m = lab.written("C4")
    f0 = brass.hz(m)
    horn, net = lab.net_for()
    valves, _ = tr.note(lab.GEO, m)
    freqs = np.arange(0.6 * f0, 1.5 * f0, 0.5)
    z, _ = la.horn_response(horn, valves, freqs, net)
    pth, f = la.threshold(lip, f0, z, freqs)
    assert 4.0 < pth / f0 < 8.0  # Fletcher & Tarnopolsky's K, Pa/Hz
    assert abs(1200 * np.log2(f / f0)) < 150
    # the analysis' horn is brass.py's bell: the engine's on the same horn
    below = lab.blow(lip, m, 1.0, 0.7 * pth, seconds=0.5, rad=None)
    above = lab.blow(lip, m, 1.0, 1.4 * pth, seconds=0.5, rad=None)
    assert below.cup_rms_pa < 0.02 * 0.7 * pth
    assert above.cup_rms_pa > 0.2 * 1.4 * pth


def test_the_trumpets_lip_is_fables_prototype():
    import importlib.util
    from pathlib import Path

    from varimu.woodwind import trumpet_lab

    path = Path(__file__).resolve().parents[1] / "scripts" / "trumpet_lip2d_study.py"
    spec = importlib.util.spec_from_file_location("lip2d", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    from dataclasses import replace

    # Fable's prototype with the smooth closure (2026-12-03)
    assert trumpet_lab.LIP == replace(mod.OPTIONS["fable_w10"], area_exp=1.5, smooth_m=1e-4)


def test_nonlinear_propagation_rust_agrees_and_stays_finite():
    """TP3: the bore's steepening (lips.simulate's ``nl``, steepen.py) in both engines, on the
    trumpet's lip with a valve change, loud enough for the Burgers step to take substeps."""
    pytest.importorskip("circuitsim")
    from varimu.woodwind import trumpet_lab

    horn, net = _horn()
    ev = [brass.Event(0.005, 58, True, 1.0), brass.Event(0.06, 56, True, 1.0)]
    ctl = tr.perform(GEO, ev, 0.12, seed=3)
    a = lips.simulate(horn, ctl, trumpet_lab.LIP, net, engine="python", nl=1.0)
    b = lips.simulate(horn, ctl, trumpet_lab.LIP, net, engine="rust", nl=1.0)
    lin = lips.simulate(horn, ctl, trumpet_lab.LIP, net, engine="rust")
    for k in ("radiated", "mouthpiece", "h", "flow"):
        assert np.all(np.isfinite(a[k])), k
        scale = max(float(np.max(np.abs(a[k]))), 1e-30)
        err = float(np.max(np.abs(a[k] - b[k]))) / scale
        assert err < 1e-9, (k, err)
    assert np.max(np.abs(a["radiated"] - lin["radiated"])) > 0  # it did something
