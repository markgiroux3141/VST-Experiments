"""VN4's bow contact (docs/VIOLIN_PLAN.md): the thermal friction's heat kernel and law, the
ribbon's points with compliant hair, and the old point bow kept bit for bit."""

from __future__ import annotations

import math

import numpy as np
import pytest

from varimu.violin import engine as en
from varimu.violin import player
from varimu.violin import thermal as th
from varimu.violin import violin as vn
from varimu.woodwind.air import Event


@pytest.fixture(scope="module")
def kernel() -> th.Kernel:
    return th.kernel()


def test_the_heat_kernel_is_the_disc_on_two_half_spaces(kernel: th.Kernel) -> None:
    assert kernel.fit_rms < 0.02
    assert (kernel.residues / kernel.poles).sum() == pytest.approx(1.0, rel=1e-4)
    # short times: the one-dimensional kernel through the summed effusivities
    k = 1 / en.FS_SIM
    e, w = kernel.step(k)
    x = np.zeros_like(e)
    steps = 30  # ~0.3 ms: past the fit's top, before the disc's spreading (a^2 / alpha ~70 ms)
    t_s = steps * k
    for _ in range(steps):
        x = e * x + w
    z0 = th.kelvin_per_m_s() * math.pi * th.CONTACT_RADIUS_1N_M**2  # K / (W/m^2)
    one_d = (
        2
        * math.sqrt(t_s)
        / (math.sqrt(math.pi) * (th.effusivity(th.STRING) + th.effusivity(th.BOW)))
    )
    assert x.sum() * z0 == pytest.approx(one_d, rel=0.05)


def test_the_rosin_law_falls_over_forty_kelvin_then_flattens() -> None:
    mu = th.law("w03_s08", 0.8, 0.4, 0.2)
    assert mu(0.0) == pytest.approx(0.8, abs=1e-6)
    assert mu(20.0) == pytest.approx(0.6, abs=0.01)  # linear through the middle
    assert mu(80.0) == pytest.approx(0.4, abs=1e-3)
    w03 = th.law("w03", 0.8, 0.4, 0.2)  # W03's own rosin: the levels are its, not S08's
    assert w03(0.0) == pytest.approx(1.2, abs=1e-6) and w03(80.0) == pytest.approx(0.35, abs=1e-3)
    ts = np.linspace(0, 100, 201)
    assert np.all(np.diff([mu(t) for t in ts]) <= 1e-12)


def test_the_steady_law_gives_back_the_friction_curve() -> None:
    """The first attempt's calibration: steady sliding at v heats to the temperature whose
    mu is the hyperbolic curve's."""
    fr = vn.FRICTION
    mu = th.law("steady", fr.mu_s, fr.mu_d, fr.v0_m_s)
    scale = th.temperature_scale_k(v0_m_s=fr.v0_m_s)
    for v in (0.01, 0.1, 0.5, 2.0):
        mu_v = fr.mu_d + (fr.mu_s - fr.mu_d) * fr.v0_m_s / (fr.v0_m_s + v)
        assert mu(scale * mu_v * v / fr.v0_m_s) == pytest.approx(mu_v, rel=1e-9)


def test_coulomb_sticks_exactly_within_its_limit() -> None:
    f, dv, st = th.coulomb(0.3, 2.0, 0.5, 0.4)  # needs 0.15 N, may take 0.2
    assert st and dv == 0.0 and f == pytest.approx(-0.15)
    f, dv, st = th.coulomb(0.5, 2.0, 0.5, 0.4)
    assert not st and f == pytest.approx(-0.2) and dv == pytest.approx(0.1)


def _ctl() -> en.Controls:
    ev = [Event(0.05, 62, True, 0.5), Event(0.25, 62, False)]
    ctl, _ = player.perform(ev, 0.3, (vn.LENGTH_M,) * 4)
    return ctl


def test_the_default_bow_model_is_the_old_point_bow() -> None:
    ctl = _ctl()
    old = en.simulate(vn.grids(), vn.body(), vn.FRICTION, vn.FINGER, 0.0, ctl)
    new = en.simulate(
        vn.grids(), vn.body(), vn.FRICTION, vn.FINGER, 0.0, ctl, bow_model=en.BowModel()
    )
    assert np.array_equal(old["radiated"], new["radiated"])


def test_stiff_hair_is_rigid_hair() -> None:
    """Over the attack's first 7.5 ms: on the friction curve the motion's sensitivity to tiny
    changes (VN1) amplifies any difference later (K = 1e12 departs at 8.9 ms)."""
    ctl = _ctl()
    run = [
        en.simulate(
            vn.grids(),
            vn.body(),
            vn.FRICTION,
            vn.FINGER,
            0.0,
            ctl,
            bow_model=en.BowModel(width_m=vn.RIBBON_WIDTH_M, hair_k_n_m=k),
        )["bridge_n"][int(0.05 * en.FS_SIM) : int(0.0575 * en.FS_SIM)]
        for k in (math.inf, 1e12)
    ]
    assert np.max(np.abs(run[1] - run[0])) < 1e-3 * np.max(np.abs(run[0]))


def test_the_ribbon_has_as_many_points_as_its_width_allows() -> None:
    for g in vn.grids():
        p = en._Points()
        npt = min(4, int(vn.RIBBON_WIDTH_M / (2 * g.h)) + 1)
        p.place(npt, 0.03, vn.RIBBON_WIDTH_M, g, None, 0)
        # spreading vectors at least two spacings apart: no node shared with weight
        for a, b in zip(p.c, p.c[1:], strict=False):
            assert b.x - a.x >= 2 * g.h - 1e-12
            shared = set(range(a.i0, a.i1)) & set(range(b.i0, b.i1))
            for node in shared:
                assert a.j[node - a.i0] * b.j[node - b.i0] < 1e-6 * np.max(a.j) ** 2


def test_a_thermal_bow_warms_its_contact() -> None:
    out = vn.simulate(_ctl(), bow="full")
    t = out["temperature_k"][:, 1]
    held = t[int(0.15 * en.FS_SIM) : int(0.25 * en.FS_SIM)]
    assert 5.0 < held.mean() < 80.0  # W03 Fig. 6: 17-31 K above ambient in Helmholtz motion
    assert t[: int(0.05 * en.FS_SIM)].max() == 0.0  # cold before the bow touches
