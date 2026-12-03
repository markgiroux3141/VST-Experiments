"""The violin engine's mechanics (docs/VIOLIN_PLAN.md): the friction solve, Helmholtz motion,
a finger's stop and a light touch's harmonic, on a test string and a one-mode body."""

from __future__ import annotations

import math

import numpy as np
import pytest

from varimu.violin import engine as en
from varimu.violin import fd

FS = en.FS_SIM
L = 0.328
FR = en.Friction(0.8, 0.3, 0.1)
FINGER = en.Finger(2e5, 20.0, 0.008)


def _string(f0: float = 440.0) -> fd.Grid:
    # a test string's T60s 5 s at f0 and 1.5 s at 10 f0: what its stated 10 s / 3 s played as
    # before fd.DECAY_NEPERS's fix (2026-11-30), so the tests keep the same string
    mu = 0.6e-3
    return fd.build(L, (2 * L * f0) ** 2 * mu, mu, 2e-6, (f0, 5.0, 10 * f0, 1.5), FS)


def _body() -> en.Body:
    w0, q, m = 2 * math.pi * 500.0, 30.0, 0.1
    a = np.array([[0.0, 1.0], [-w0 * w0, -w0 / q]])
    return en.Body(a, np.array([0.0, 1 / m]), np.array([1.0, 0.0]), np.array([0.0, 1.0]))


def _controls(n, v=0.2, force=0.5, x_bow=0.1 * L, finger=None):
    t = np.arange(n) / FS
    fs_, fx, fp = np.full((n, 1), -1), np.zeros((n, 1)), np.zeros((n, 1))
    if finger is not None:
        fs_[:] = 0
        fx[:] = finger[0]
        fp[:] = finger[1]
    return en.Controls(
        v * np.clip(t / 0.05, 0, 1), np.full((n, 1), force), np.full(n, x_bow), fs_, fx, fp
    )


def _f0(x: np.ndarray, guess: float) -> float:
    spec = np.abs(np.fft.rfft(x * np.hanning(x.size), 8 * x.size))
    f = np.fft.rfftfreq(8 * x.size, 1 / FS)
    w = (f > 0.8 * guess) & (f < 1.2 * guess)
    return float(f[w][np.argmax(spec[w])])


@pytest.mark.parametrize("dv_free", [-0.3, -0.01, 0.0, 0.02, 0.5])
@pytest.mark.parametrize("stuck", [True, False])
def test_friction_obeys_its_law(dv_free: float, stuck: bool) -> None:
    c, fn = 0.4, 0.8
    f, dv, st = en.friction_force(dv_free, c, fn, FR, 0.1, stuck)
    assert dv == pytest.approx(dv_free + c * f, abs=1e-12)
    if st:
        assert dv == 0.0 and abs(f) <= FR.mu_s * fn + 1e-12
    else:
        mu = FR.mu_d + (FR.mu_s - FR.mu_d) * FR.v0_m_s / (FR.v0_m_s + abs(dv))
        assert f == pytest.approx(-math.copysign(mu * fn, dv), rel=1e-9)


def test_bowed_string_settles_into_helmholtz_motion() -> None:
    n = int(0.6 * FS)
    out = en.simulate([_string()], _body(), FR, FINGER, 0.0, _controls(n))
    slip = np.abs(out["slip"][int(0.3 * FS) :, 0]) > 1e-9
    periods = 0.3 * 440.0
    assert np.sum(np.diff(slip.astype(int)) == 1) / periods == pytest.approx(1.0, abs=0.02)
    assert 1 - slip.mean() == pytest.approx(0.9, abs=0.02)  # sticks 1 - beta of each period
    x = out["bridge_n"][int(0.3 * FS) :]
    assert np.all(np.isfinite(x))


def test_a_pressed_finger_stops_the_string() -> None:
    n = int(0.6 * FS)
    x_stop = L * 2 ** (-2 / 12)  # a whole tone up
    ctl = _controls(n, x_bow=0.08 * x_stop, finger=(x_stop, 1.0))
    out = en.simulate([_string()], _body(), FR, FINGER, 0.0, ctl)
    f = _f0(out["bridge_n"][int(0.3 * FS) :], 440 * 2 ** (2 / 12))
    cents = 1200 * math.log2(f / (440 * 2 ** (2 / 12)))
    assert abs(cents) < 25  # the finger's width and the clamp's give, not a semitone


def test_a_light_touch_at_the_middle_sounds_the_octave() -> None:
    n = int(0.6 * FS)
    ctl = _controls(n, x_bow=0.1 * L, finger=(L / 2, 0.45))  # touching, not clamping
    out = en.simulate([_string()], _body(), FR, FINGER, 0.0, ctl)
    x = out["bridge_n"][int(0.3 * FS) :]
    spec = np.abs(np.fft.rfft(x * np.hanning(x.size)))
    f = np.fft.rfftfreq(x.size, 1 / FS)

    def level(h):
        w = (f > h * 440 * 0.97) & (f < h * 440 * 1.03)
        return 20 * np.log10(spec[w].max())

    assert level(2) - level(1) > 15  # the fundamental's node is damped away
