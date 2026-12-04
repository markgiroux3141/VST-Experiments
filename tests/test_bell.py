"""The bell's radiation (varimu/woodwind/bell.py, radiation.py; docs/TRUMPET_PLAN.md, TP6): the
BEM against exact solutions, the passive load's fit, and the loop with the load in both engines."""

from __future__ import annotations

import math

import numpy as np
import pytest

from varimu.mics import bor
from varimu.woodwind import bell, radiation
from varimu.woodwind.brass import RHO, C


def test_levine_schwinger_limits():
    mag, la = radiation.levine_schwinger(1e-3)
    assert la == pytest.approx(0.6127, abs=2e-4)  # the static integral (0.612727; "0.6133")
    assert radiation.levine_schwinger(1.0)[0] == pytest.approx(0.6951, abs=1e-4)


def test_pulsating_sphere():
    a = 0.05
    m = bor.sphere_mesh(a, 0.01, panels=120)
    op = bell.operator(m)
    vn = np.ones(m.n)
    for f in (100.0, 1000.0, 8000.0):
        k = 2 * math.pi * f / C
        exact = RHO * C * (1j * k * a) / (1 + 1j * k * a)
        p = bell.solve(op, f, vn)
        assert abs(p.mean() / exact - 1) < 1e-3
        ax = bell.field_axis(m, f, p, vn, np.array([1.0]))[0]
        assert abs(ax / (exact * a * np.exp(-1j * k * (1.0 - a))) - 1) < 1e-3
        far = bell.field_far(m, f, p, vn, np.radians([0.0, 90.0]))
        assert np.all(np.abs(far / (exact * a * np.exp(1j * k * a)) - 1) < 1e-3)


def test_unflanged_pipe_against_levine_schwinger():
    """A thin-walled tube (wall 2 % of the radius), the cut 10 radii inside: the end's
    reflection within 0.02 of |R| and 0.03 a of the end correction for 0.5 <= ka <= 3."""
    a, depth = 0.01, 0.1
    body = bell.Body(z_m=(-0.5, 0.0), r_m=(a, a), z_cut_m=-depth, wall_m=0.2e-3, tail_m=0.15,
                     panel_m=0.75e-3, rim_panel_m=0.05e-3, tail_panel_m=1.5e-3)  # fmt: skip
    m = bell.mesh(body)
    op = bell.operator(m)
    s = math.pi * a * a
    vn = np.where(m.tag == bell.VIB, 1.0 / s, 0.0)
    w = m.face_weights(bell.VIB)
    zc = RHO * C / s
    for ka in (0.5, 1.0, 2.0, 3.0):
        k = ka / a
        z = w @ bell.solve(op, ka * C / (2 * np.pi * a), vn)
        r_end = (z - zc) / (z + zc) * np.exp(2j * k * depth)
        mag, la = radiation.levine_schwinger(ka)
        assert abs(abs(r_end) - mag) < 0.02
        assert abs(-np.angle(-r_end) / (2 * k) / a - la) < 0.03


def test_the_load_fit_recovers_a_passive_admittance():
    """Vector fitting recovers a known rational admittance (an inductor, a real pole, four
    resonances) to round-off, on the warped axis."""
    f = np.arange(1, 961) * 25.0
    s = 1j * 2 * 96_000 * np.tan(np.pi * f / 96_000)
    w = 2 * np.pi * np.array([800.0, 2500.0, 6000.0, 13000.0])
    true = radiation.Load(
        2e-6, 50.0, ((-3000.0, 1e-3),), tuple((-0.05 * x, x, 1e-8 * x, 2e-5) for x in w)
    )
    load, rep = radiation.fit_load(f, true.y(s), n_pairs=8)
    assert rep["rel_err_max"] < 1e-9


def test_the_bells_load_is_passive():
    """The trumpet's fitted load: Re Y >= 0 to far past Nyquist, stable poles, within 4 % of
    the BEM in band at the 95th percentile (its cost in pitch, <= 1 cent, is
    scripts/trumpet_bell.py's)."""
    from varimu.woodwind import trumpet_lab as lab

    horn, _ = lab.net_for()
    prep = radiation.prepare(horn, radiation.Radiation())
    assert prep.report["rel_err_p95"] < 0.04
    assert prep.report["max_pole_re"] < 0
    s = 1j * np.geomspace(1.0, 1e10, 4000)
    assert np.all(prep.load.y(s).real >= -1e-15)


def _load_case():
    from varimu.woodwind import brass, lips
    from varimu.woodwind import trumpet_lab as lab
    from varimu.woodwind.brass import Event, hz

    m = lab.written("C4")
    valves = np.zeros(lab.n_valves(lab.GEO))  # the third slide's kick among them
    chart = brass.Chart(valves.size, lambda _m: (valves, 0.9 * hz(m)), "test")
    ctl = brass.perform(chart, [Event(0.01, m, True, 0.5), Event(1.0, m, False)], 0.08, ideal=True)
    ctl.mouth_pa = ctl.mouth_pa / ctl.mouth_pa.max() * 4000.0
    horn, _ = lab.net_for()
    return lips, horn, ctl


def test_rust_and_python_agree_with_the_bell_load():
    pytest.importorskip("circuitsim")
    lips, horn, ctl = _load_case()
    rad = radiation.Radiation()
    from varimu.woodwind import trumpet_lab as lab

    for nl in (0.0, 1.0):
        a = lips.simulate(horn, ctl, lab.LIP, engine="python", nl=nl, radiation=rad)
        b = lips.simulate(horn, ctl, lab.LIP, engine="rust", nl=nl, radiation=rad)
        for key in ("mouthpiece", "bell", "radiated"):
            scale = np.max(np.abs(a[key]))
            assert scale > 0
            assert np.max(np.abs(a[key] - b[key])) <= 1e-9 * scale
