"""The flute's time loop in Rust (crates/circuitsim/src/flute.rs) against the Python reference
(``jet.simulate(..., engine="python")``)."""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("circuitsim")

from varimu.performance import rules  # noqa: E402
from varimu.woodwind import flute as fl  # noqa: E402
from varimu.woodwind import flute_player as fp  # noqa: E402
from varimu.woodwind import jet  # noqa: E402

KEYS = ("radiated", "window", "v_ac", "eta", "uj", "u_window", "front")


def _close(a: dict, b: dict) -> None:
    for k in KEYS:
        x, y = np.asarray(a[k]), np.asarray(b[k])
        scale = max(float(np.max(np.abs(y))), 1e-30)
        err = float(np.max(np.abs(x - y))) / scale
        assert err < 1e-9, (k, err)


def test_a_held_note_runs_alike_in_both_engines():
    ctl = fl.held_note(79, 0.12, fl.median_embouchure(79), 0.012)
    ctl.turbulence = np.full(ctl.mouth_pa.size, 0.003)
    a = jet.simulate(fl.pearl_pf661(), ctl, seed=2, engine="rust")
    b = jet.simulate(fl.pearl_pf661(), ctl, seed=2, engine="python")
    _close(a, b)


def test_a_tongued_phrase_with_finger_moves_runs_alike():
    style = rules.STYLES["slow"]
    phrase = [
        rules.Played(67, 0.0, 0.06, True, False, False, 0.0, 0),
        rules.Played(72, 0.06, 0.06, True, False, False, -1.0, 0),
        rules.Played(79, 0.12, 0.08, True, True, False, 1.0, 0),
    ]
    cell = {"p": 1.0, "w": 1.0, "wh": 8.0, "yh": 0.2, "window_r": 0.004, "face": 1.0}
    cells = fp.Cells({m: {**cell, "midi": m} for m in range(60, 87)})
    ctl = fp.controls(phrase, cells, style, seed=3, turb=0.003)
    a = jet.simulate(fl.pearl_pf661(), ctl, seed=3, engine="rust")
    b = jet.simulate(fl.pearl_pf661(), ctl, seed=3, engine="python")
    assert np.max(a["front"]) == 1.0 and np.min(a["uj"][100:]) == 0.0  # restarted jets
    _close(a, b)


def test_the_flux_noise_runs_alike_and_adds_noise(monkeypatch):
    monkeypatch.setattr(jet, "JET_NOISE", 0.1)
    ctl = fl.held_note(72, 0.12, fl.median_embouchure(72), 0.012)
    ctl.turbulence = np.full(ctl.mouth_pa.size, 0.003)
    a = jet.simulate(fl.pearl_pf661(), ctl, seed=2, engine="rust")
    b = jet.simulate(fl.pearl_pf661(), ctl, seed=2, engine="python")
    _close(a, b)
    monkeypatch.setattr(jet, "JET_NOISE", 0.0)
    c = jet.simulate(fl.pearl_pf661(), ctl, seed=2, engine="rust")
    assert np.max(np.abs(a["radiated"] - c["radiated"])) > 0


def test_the_saturated_deflection_and_pulsed_noise_run_alike(monkeypatch):
    monkeypatch.setattr(jet, "ETA_SAT", 1.5)
    monkeypatch.setattr(jet, "JET_NOISE_PULSED", True)
    ctl = fl.held_note(79, 0.12, fl.median_embouchure(79), 0.012)
    ctl.turbulence = np.full(ctl.mouth_pa.size, 0.003)
    a = jet.simulate(fl.pearl_pf661(), ctl, seed=2, engine="rust")
    b = jet.simulate(fl.pearl_pf661(), ctl, seed=2, engine="python")
    _close(a, b)


def test_an_asymmetric_window_loss_runs_alike(monkeypatch):
    monkeypatch.setattr(jet, "ALPHA_VC_RATIO", 0.6)
    ctl = fl.held_note(74, 0.12, fl.median_embouchure(74), 0.012)
    ctl.turbulence = np.full(ctl.mouth_pa.size, 0.003)
    a = jet.simulate(fl.pearl_pf661(), ctl, seed=2, engine="rust")
    b = jet.simulate(fl.pearl_pf661(), ctl, seed=2, engine="python")
    _close(a, b)


def test_a_constant_jet_drive_is_delta_d_scale_times_it(monkeypatch):
    """HANDOFF_FLUTE_ADOPT.md step 6: JetControls.drive scales the jet's source, so a constant
    drive x plays as DELTA_D_SCALE x x, in both engines."""
    ctl = fl.held_note(74, 0.15)
    ctl.drive = np.full(ctl.mouth_pa.size, 1.6)
    for engine in ("rust", "python"):
        a = jet.simulate(fl.pearl_pf661(), ctl, engine=engine)["radiated"]
        with monkeypatch.context() as m:
            m.setattr(jet, "DELTA_D_SCALE", jet.DELTA_D_SCALE * 1.6)
            ctl0 = fl.held_note(74, 0.15)
            b = jet.simulate(fl.pearl_pf661(), ctl0, engine=engine)["radiated"]
        assert np.max(np.abs(a - b)) <= 1e-9 * np.max(np.abs(b))
