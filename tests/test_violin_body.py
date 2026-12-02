"""VN2's measured bodies and VN1's torsion (docs/VIOLIN_PLAN.md): the CNSM admittances made
passive by their channel delay, the fitted bodies against them, their state space, and the
torsional grids."""

from __future__ import annotations

import math

import numpy as np
import pytest

from varimu.violin import body as bd
from varimu.violin import body_fit as bf
from varimu.violin import cnsm, fd
from varimu.violin import engine as en
from varimu.violin import violin as vn

needs_cnsm = pytest.mark.skipif(not cnsm.available(), reason="CNSM dataset not downloaded")


@needs_cnsm
@pytest.mark.parametrize("violin", cnsm.VIOLINS)
def test_the_delay_removed_the_admittance_is_passive(violin: str) -> None:
    f, y, _ = cnsm.mean_admittance(violin, 1)
    band = (f > 180) & (f < 12_000)
    assert np.mean(y[band].real > 0) > 0.98  # a driving point's conductance is positive


@pytest.mark.parametrize("violin", cnsm.VIOLINS)
def test_a_fitted_body_follows_its_measurement(violin: str) -> None:
    body = bf.load(violin)
    assert body["fit"]["rms_db"] < 1.5
    assert body["fit"]["above_split_rms_db"] < 4.0
    if cnsm.available():
        f, y, _ = cnsm.mean_admittance(violin, 1)
        band = (f > 300) & (f < 5000)
        model = bf.modal_admittance(f[band], bf.modes(body, vn.BODY, 1))
        err = 20 * np.log10(np.abs(model) / np.abs(y[band]))
        assert np.median(np.abs(err)) < 1.0


def test_the_state_space_is_the_modal_sum() -> None:
    modes = bf.modes(bf.load("Stoppani"), vn.BODY, 1)
    f = np.geomspace(100, 20_000, 500)
    a = bd.admittance(bd.direct_state_space(modes), f)
    assert np.max(np.abs(a / bf.modal_admittance(f, modes) - 1)) < 1e-9


def test_the_residual_does_not_radiate_and_areas_follow_mass() -> None:
    modes = bf.modes(bf.load("Stoppani"), vn.BODY, 1, law=None)
    res = [m for m in modes if m.name == "residual"]
    assert len(res) == 1 and res[0].area_m2 == 0.0
    # the A0 band's lightest mode carries A0's area, scaled by sqrt(mass)
    a0 = vn.BODY.signature[0]
    lo, hi = bd.SIGNATURE_BANDS_HZ["A0"]
    m = min((m for m in modes if lo <= m.f_hz < hi), key=lambda m: m.mass_kg)
    assert m.area_m2 == pytest.approx(a0.area_m2 * math.sqrt(m.mass_kg / a0.mass_kg))


@pytest.mark.parametrize("s", range(4))
def test_a_torsional_grid_rings_at_its_speed(s: int) -> None:
    g = vn.torsion_grids()[s]
    ts = vn.TORSION[s]
    f1 = ts.speed_ratio * vn.OPEN_HZ[s]  # c_T / (2 L)
    # the grid's lowest mode: its operator's eigen-frequency (u+ = a1 u + a0 u-)
    m = g.n - 1
    a1 = g.a1[:, 1:].toarray()
    a0 = g.a0[:, 1:].toarray()
    comp = np.block([[a1, a0], [np.eye(m), np.zeros((m, m))]])
    ev = np.linalg.eigvals(comp)
    w = np.abs(np.angle(ev)) * en.FS_SIM
    lowest = np.min(w[w > 1]) / (2 * math.pi)
    assert lowest == pytest.approx(f1, rel=0.01)


def test_a_stiff_twist_is_no_twist() -> None:
    """Torsion's limit: a surface far stiffer and heavier than the string barely moves, so the
    bowed string's slip follows the untwisted one's (over the attack, before the motion's
    sensitivity to tiny changes, which is real, amplifies the difference: a 0.2 % change of
    force already flips Helmholtz motion into a double slip on this string)."""
    mu, f0, length = 0.6e-3, 440.0, 0.328
    fs = en.FS_SIM
    # the T60s halved: what the stated ones played as before fd.DECAY_NEPERS's fix (2026-11-30)
    string = fd.build(length, (2 * length * f0) ** 2 * mu, mu, 2e-6, (f0, 5.0, 4400, 1.5), fs)
    c_t = 4.3 * 2 * length * f0
    m_t = 0.7 * mu * 1e6
    f1 = c_t / (2 * length)
    t60 = 0.5 * 6.91 * 50 / (math.pi * f1)
    tor = fd.build(length, m_t * c_t**2, m_t, 0.0, (f1, t60, 4 * f1, t60 / 4), fs)
    w0, q, mb = 2 * math.pi * 500.0, 30.0, 0.1
    body = en.Body(
        np.array([[0.0, 1.0], [-w0 * w0, -w0 / q]]),
        np.array([0.0, 1 / mb]),
        np.array([1.0, 0.0]),
        np.array([0.0, 1.0]),
    )
    n = int(0.03 * fs)
    t = np.arange(n) / fs
    ramp = np.clip(t / 0.05, 0, 1)
    ctl = en.Controls(
        0.2 * ramp,
        np.full((n, 1), 0.5) * ramp[:, None],
        np.full(n, 0.1 * length),
        np.full((n, 1), -1),
        np.zeros((n, 1)),
        np.zeros((n, 1)),
    )
    fr = en.Friction(0.8, 0.3, 0.1)
    finger = en.Finger(2e5, 20.0, 0.008)
    plain = en.simulate([string], body, fr, finger, 0.0, ctl)["bridge_n"]
    stiff = en.simulate([string], body, fr, finger, 0.0, ctl, torsion=[tor])["bridge_n"]
    assert np.max(np.abs(stiff - plain)) < 0.01 * np.max(np.abs(plain))
