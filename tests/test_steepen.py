"""The travelling waves' steepening (varimu/woodwind/steepen.py; docs/TRUMPET_PLAN.md, TP3):
Fubini's solution on a straight lossless tube, and the trumpet's linear limit."""

from __future__ import annotations

import numpy as np
import pytest
from scipy.special import jv

from varimu.woodwind import brass, lips, steepen
from varimu.woodwind import trumpet as tr
from varimu.woodwind.brass import FS_SIM, RHO, C

F0_HZ = 1000.0
P1_PA = 3000.0


def _tube(probes, seconds, nl=1.0):
    t = np.arange(int(seconds * FS_SIM)) / FS_SIM
    ramp = 0.5 - 0.5 * np.cos(np.pi * np.minimum(t / 1e-3, 1.0))
    drive = P1_PA * ramp * np.sin(2 * np.pi * F0_HZ * t)
    return steepen.tube(3.0, 6e-3, drive, probes, nl=nl)


def _harmonics(y, x_m, n=3):
    a = int((x_m / C + 0.0025) * FS_SIM)
    seg = y[a : a + int(round(6 / F0_HZ * FS_SIM))]
    tt = np.arange(seg.size) / FS_SIM
    ks = range(1, n + 1)
    return np.array([abs(2 * np.mean(seg * np.exp(-2j * np.pi * k * F0_HZ * tt))) for k in ks])


def test_fubini():
    """Before the shock, harmonic n of a sine launched at p1 is 2 J_n(n s) / (n s) p1 at
    s = x / x_s, x_s = rho c^3 / (beta omega p1) (Blackstock 1966; Hamilton & Blackstock ch. 4)."""
    probes = [0.25, 0.5]
    out = _tube(probes, 0.5 / C + 0.0092)
    lin = _tube(probes, 0.5 / C + 0.0092, nl=0.0)
    x_s = RHO * C**3 / (steepen.BETA * 2 * np.pi * F0_HZ * P1_PA)
    for j, x in enumerate(probes):
        s = x / x_s
        exact = np.array([2 * jv(k, k * s) / (k * s) for k in (1, 2, 3)])
        h = _harmonics(out[j], x)
        assert abs(h[1] / h[0] / (exact[1] / exact[0]) - 1) < 0.01, (x, h, exact)
        assert abs(h[2] / h[0] / (exact[2] / exact[0]) - 1) < 0.03, (x, h, exact)
        hl = _harmonics(lin[j], x)
        assert hl[1] / hl[0] < 1e-6  # the linear grid makes none


def _trumpet():
    geo = tr.Geometry(loops_m=(0.2175, 0.1177, 0.3256), lip_mu=7.33, slide_m=-0.0128)
    horn = geo.horn()
    ev = [brass.Event(0.005, 58, True, 1.0), brass.Event(0.06, 56, True, 1.0)]
    return horn, brass.build(horn), tr.perform(geo, ev, 0.1, seed=3)


def test_a_tiny_nl_changes_nothing():
    pytest.importorskip("circuitsim")
    from varimu.woodwind import trumpet_lab

    horn, net, ctl = _trumpet()
    lin = lips.simulate(horn, ctl, trumpet_lab.LIP_2D, net)["radiated"]
    one = lips.simulate(horn, ctl, trumpet_lab.LIP_2D, net, nl=1.0)["radiated"]
    tiny = lips.simulate(horn, ctl, trumpet_lab.LIP_2D, net, nl=1e-6)["radiated"]
    tinier = lips.simulate(horn, ctl, trumpet_lab.LIP_2D, net, nl=1e-8)["radiated"]
    effect = float(np.max(np.abs(one - lin)))
    d6 = float(np.max(np.abs(tiny - lin)))
    d8 = float(np.max(np.abs(tinier - lin)))
    assert effect > 1e-3 * float(np.max(np.abs(lin)))
    # Continuous in nl: the difference scales with it (the attack amplifies it ~100x: it isn't
    # 1e-6 of the effect, but it goes as nl).
    assert d6 < 1e-3 * effect
    assert d8 < 0.03 * d6


def test_the_region_is_the_bore():
    """The chains: the leadpipe, cylinder, loops and flare runs, not the cup."""
    _horn, net, _ = _trumpet()
    cell_len = net.area * net.mass / RHO
    mask = (net.radius >= lips.NL_RADIUS_M[0]) & (net.radius <= lips.NL_RADIUS_M[1])
    mask[[p[0] for p in net.ports]] = False
    lay = steepen.layout(net.left, net.right, net.area, cell_len, mask, net.n_nodes)
    # all but the cup's two cells (their radius falls in the range: a chain too short to keep)
    assert set(np.flatnonzero(mask).tolist()) - set(lay.cells.tolist()) == {0, 1}


def _clicks_on_a_wave(seconds):
    t = np.arange(int(seconds * FS_SIM)) / FS_SIM
    ramp = 0.5 - 0.5 * np.cos(np.pi * np.minimum(t / 1e-3, 1.0))
    y = P1_PA * ramp * np.sin(2 * np.pi * F0_HZ * t)
    for k in range(int(seconds * F0_HZ) + 1):  # a click on each trough, as the lips' closure
        y += ramp * 300.0 * np.exp(-0.5 * ((t - (k + 0.75) / F0_HZ) / 20e-6) ** 2)
    return t, y


def test_rust_tube_is_the_python_tube():
    pytest.importorskip("circuitsim")
    _t, y = _clicks_on_a_wave(0.004)
    a = steepen.tube(1.0, 6e-3, y, [0.3, 0.6], engine="python")
    b = steepen.tube(1.0, 6e-3, y, [0.3, 0.6], engine="rust")
    assert float(np.max(np.abs(a - b))) <= 1e-9 * float(np.max(np.abs(a)))


def test_a_click_riding_a_wave_keeps_its_top():
    """Against the exact simple-wave solution (Poisson: p(x, tau) = p0(tau + beta x p /
    (rho c^3)) before shocks): the 8-16 kHz band of clicks on a 3 kPa wave after 0.8 m. U formed
    from the half steps' mean took 5 dB (steepen.py's docstring, step 1)."""
    pytest.importorskip("circuitsim")
    x = 0.8
    t, y = _clicks_on_a_wave(0.0095)
    out = steepen.tube(2.0, 6e-3, y, [x], engine="rust")[0]
    os_ = 16
    tf = np.arange(t.size * os_) / (FS_SIM * os_)
    yf = np.interp(tf, t, y)
    tau = tf - steepen.BETA * x / (RHO * C**3) * yf
    assert np.all(np.diff(tau) > 0)  # no shock yet
    exact = np.interp(t - x / C, tau, yf)
    a, b = int(0.004 * FS_SIM), int(0.009 * FS_SIM)

    def band(v):
        v_ = np.fft.rfft(v[a:b] * np.hanning(b - a))
        f = np.fft.rfftfreq(b - a, 1 / FS_SIM)
        return 10 * np.log10(np.sum(np.abs(v_[(f > 8e3) & (f < 16e3)]) ** 2))

    assert abs(band(out) - band(exact)) < 1.0


def test_a_low_note_at_25_kpa_stays_finite():
    pytest.importorskip("circuitsim")
    from varimu.woodwind import trumpet_lab as lab

    m = 52  # concert E3, written F#3: the lips drive the cup past an atmosphere here
    valves, _ = lab.note(lab.GEO, m)
    chart = brass.Chart(lab.n_valves(lab.GEO), lambda _m: (valves, 0.95 * brass.hz(m)), "test")
    ctl = brass.perform(chart, [brass.Event(0.01, m, True, 0.5)], 0.3, ideal=True)
    ctl.mouth_pa = ctl.mouth_pa / float(ctl.mouth_pa.max()) * 25e3
    horn, net = lab.net_for()
    out = lips.simulate(horn, ctl, lab.LIP, net, nl=1.0)
    assert np.all(np.isfinite(out["radiated"])) and np.all(np.isfinite(out["mouthpiece"]))
