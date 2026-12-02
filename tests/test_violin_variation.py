"""VN2's radiation and VN3's variation (docs/VIOLIN_PLAN.md): the radiated pressure's direct
term, the radiation law fitted to the Stoppani's recordings, and the player's human variation."""

from __future__ import annotations

import math

import numpy as np
import pytest

from varimu.violin import body as bd
from varimu.violin import body_fit as bf
from varimu.violin import engine as en
from varimu.violin import player
from varimu.violin import violin as vn
from varimu.woodwind.air import Event


def test_the_radiated_pressure_is_each_modes_acceleration() -> None:
    """p = rho A x'' / (4 pi r) with x'' the whole acceleration, the force's direct part
    included: the state space (``cp``, ``dp``) against the closed form."""
    modes = bf.modes(bf.load("Stoppani"), vn.BODY, 1)
    f = np.geomspace(100, 20_000, 400)
    a = bd.radiativity(bd.direct_state_space(modes), f)
    assert np.max(np.abs(a / bf.modal_radiativity(f, modes) - 1)) < 1e-9


def test_a_modes_radiation_above_its_resonance_is_its_mass_line() -> None:
    """Far above a mode's resonance its acceleration is F / m: the pressure tends to
    rho A / (4 pi r m) (dropping the direct term sent it to zero as (f_i / f)^2)."""
    m = bd.Mode("x", 200.0, 30.0, 0.1, 1e-2)
    body = bd.direct_state_space([m])
    p = bd.radiativity(body, np.array([20_000.0]))[0]
    assert abs(p) == pytest.approx(bd.RHO_AIR * m.area_m2 / (4 * math.pi * m.mass_kg), rel=1e-3)


def test_the_fitted_law_is_for_the_instruments_bow() -> None:
    """VN4: the law is fitted through the played bow's bridge force (its rounded corner), so
    it is the instrument's only with that bow."""
    import json

    law = bf.radiation("Stoppani")
    assert law is not None and "CNSM recordings" in law.source
    rec = json.loads((bf.RADIATION / "stoppani.json").read_text())
    assert rec["bridge"] == vn.BOW
    lawless = bf.modes(bf.load("Stoppani"), vn.BODY, 1, law=None)
    fitted = bf.modes(bf.load("Stoppani"), vn.BODY, 1)
    for a, b in zip(lawless, fitted, strict=True):
        if a.f_hz > 2000 and a.name != "residual":
            assert b.area_m2 == pytest.approx(a.area_m2 * law.stat_scale(a.f_hz))
    assert (
        vn.body().a.shape
        == bd.direct_state_space(
            bf.modes(bf.load("Stoppani"), vn.BODY, bf.radiation_unit("Stoppani"))
        ).a.shape
    )


def _held(midi: int, **kw) -> en.Controls:
    ev = [Event(0.1, midi, True, 0.5), Event(2.6, midi, False)]
    ctl, _ = player.perform(ev, 2.8, (vn.LENGTH_M,) * 4, **kw)
    return ctl


def test_the_bow_wanders_as_measured_only_when_natural() -> None:
    fs = en.FS_SIM
    held = slice(int(0.6 * fs), int(2.5 * fs))
    plain = _held(62)
    natural = _held(62, natural=True)
    assert np.ptp(plain.bow_v_m_s[held]) < 1e-12  # a machine's bow
    rel = natural.bow_v_m_s[held] / plain.bow_v_m_s[held] - 1
    assert 0.3 * player.WANDER_SPEED < np.std(rel) < 2 * player.WANDER_SPEED
    # and it is slow: no faster than a few hertz
    f = np.fft.rfftfreq(rel.size, 1 / fs)
    p = np.abs(np.fft.rfft(rel - rel.mean())) ** 2
    assert np.sum(p[f > 6]) < 0.05 * np.sum(p)
    dx = natural.bow_x_m[held] - plain.bow_x_m[held]
    assert 0.2 * player.WANDER_X_M < np.std(dx) < 2 * player.WANDER_X_M
    # the same seed, the same take
    again = _held(62, natural=True)
    assert np.array_equal(again.bow_v_m_s, natural.bow_v_m_s)


def test_the_vibrato_grows_into_a_stopped_note() -> None:
    fs = en.FS_SIM
    ctl = _held(71, vibrato=True)  # B4: the A string's second finger
    k = int(np.argmax(np.ptp(ctl.finger_press, axis=0)))
    x = ctl.finger_x_m[:, k]
    early = x[int(0.15 * fs) : int(0.25 * fs)]
    late = x[int(1.0 * fs) : int(2.0 * fs)]
    cents = lambda y: 1200 * np.log2(np.max(y) / np.min(y)) / 2  # noqa: E731
    assert cents(late) == pytest.approx(player.VIBRATO_CENTS, rel=0.1)
    assert cents(early) < 0.75 * cents(late)


def test_each_stopped_note_lands_off_by_its_own_error() -> None:
    ev = []
    for i in range(12):
        ev += [Event(0.1 + 0.3 * i, 71, True, 0.5), Event(0.3 + 0.3 * i, 71, False)]
    ctl, plan = player.perform(ev, 4.0, (vn.LENGTH_M,) * 4, natural=True)
    fs = en.FS_SIM
    x_eq = player.stop_m(vn.LENGTH_M, 2)
    cents = []
    for i in range(12):
        row = ctl.finger_x_m[int((0.25 + 0.3 * i) * fs)]
        press = ctl.finger_press[int((0.25 + 0.3 * i) * fs)]
        # the playing finger: the pressed one nearest the bridge
        k = int(np.argmax(np.where(press > 0.5, -row, -np.inf)))
        cents.append(1200 * math.log2(x_eq / row[k]))
    assert 0.3 * player.INTONATION_CENTS < np.std(cents) < 2.5 * player.INTONATION_CENTS


def test_a_scores_slurs_are_bow_strokes() -> None:
    """``strokes``: a legato note starting a stroke turns the bow without stopping it, and a
    stroke too long for the bow at the note's speed is played slower to fit."""
    fs = en.FS_SIM
    ev = [
        Event(0.1, 62, True, 0.5),
        Event(1.11, 62, False),
        Event(1.1, 64, True, 0.5),
        Event(5.1, 64, False),
    ]
    strokes = [(0.1, 1.1), (1.1, 5.1)]
    ctl, _ = player.perform(ev, 5.3, (vn.LENGTH_M,) * 4, strokes=strokes)
    v = ctl.bow_v_m_s
    first, second = v[int(0.6 * fs)], v[int(3.0 * fs)]
    assert first > 0 > second  # turned at the slur's boundary
    assert np.min(np.abs(v[int(1.2 * fs) : int(5.0 * fs)])) > 0  # without stopping
    used = np.sum(np.abs(v[int(1.1 * fs) : int(5.1 * fs)])) / fs
    assert used <= player.BOW_PLAN * player.BOW_LENGTH_M * 1.05  # the 4 s stroke fits the bow
    plain, _ = player.perform(ev, 5.3, (vn.LENGTH_M,) * 4)
    assert abs(second) < abs(plain.bow_v_m_s[int(3.0 * fs)])  # slower than unplanned


def test_a_key_pressed_again_before_its_release_keeps_sounding() -> None:
    """The same note re-struck in a new stroke: the first press's release (after the second
    press) doesn't end the second (it did, and the bow stopped for a second in the Méditation's
    bar 8)."""
    fs = en.FS_SIM
    ev = [
        Event(0.1, 71, True, 0.5),
        Event(0.6, 71, True, 0.5),
        Event(0.61, 71, False),
        Event(1.6, 71, False),
    ]
    ctl, _ = player.perform(ev, 1.8, (vn.LENGTH_M,) * 4, strokes=[(0.1, 0.6), (0.6, 1.6)])
    assert np.all(ctl.bow_force_n[int(0.7 * fs) : int(1.5 * fs)].sum(axis=1) > 0)
