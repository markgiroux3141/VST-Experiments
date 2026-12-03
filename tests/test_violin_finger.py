"""The stopping finger's termination (docs/VIOLIN_PLAN.md "The finger's termination"):
measured in the engine as a reflection, and against S08 Table VI's open and stopped D."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from varimu.violin import violin as vn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def _bands(fields: dict) -> dict[int, dict]:
    import violin_finger as vf

    return {b["f_hz"]: b for b in vf.reflection_run("t", fields)["bands"]}


def test_a_rigid_stop_absorbs_nothing():
    """The harness's own floor: a stiff, undamped clamp reflects all it doesn't pass on."""
    b = _bands({"r_n_s_m": 0.0, "k_n_m": 1e7})
    assert all(abs(b[f]["absorbed"]) < 0.004 for f in (300, 1000, 3000, 6000))


def test_the_stops_compliance_moves_only_its_low_frequency_loss():
    """One lossy termination, no second scatterer: softening the clamp raises its absorption
    at the fundamentals and leaves the corner's frequencies alone (4 Z0 / r), unlike the pulp's
    damper beside it, which absorbs most of the corner at every reflection."""
    stiff = _bands({"k_n_m": 2.0e5})
    soft = _bands({"k_n_m": 1.1e5})
    pulp = _bands({"k_n_m": 2.0e5, "pulp_r_n_s_m": 1.0})
    assert soft[300]["absorbed"] > 1.8 * stiff[300]["absorbed"]
    assert soft[3000]["absorbed"] == pytest.approx(stiff[3000]["absorbed"], rel=0.15)
    assert soft[6000]["absorbed"] < 0.06
    assert pulp[6000]["absorbed"] > 0.5


def test_the_instruments_finger_damps_a_stopped_d_as_s08_measured():
    """S08 Table VI: the D on a violin, open tau1 0.448 s, stopped by a clamp adjusted to a
    finger's damping 0.296 s (x 0.661, at ~303 Hz); the model plucked the same way."""
    import violin_finger as vf

    open_ = vf.q_run("open", {}, 1.0)
    stopped = vf.q_run("stopped", {}, vf.S08_STOP)
    assert open_["tau1_s"] == pytest.approx(vf.S08_TAU_OPEN_S, rel=0.12)
    ratio = stopped["tau1_s"] / open_["tau1_s"]
    assert ratio == pytest.approx(vf.S08_TAU_STOPPED_S / vf.S08_TAU_OPEN_S, abs=0.04)
    assert vn.FINGER.k_n_m == pytest.approx(1.1e5)


def _loss(fields: dict, midi: int) -> list[float]:
    """Per harmonic, the stop's energy loss per reflection with its afterlength (the E string on a
    rigid bridge, against a rigid stop: ``violin_finger.stop_study``'s measure)."""
    import math

    import violin_finger as vf

    rigid = vf.stop_run("rigid", vf.VARIANTS["rigid"], 3, midi)
    run = vf.stop_run("t", fields, 3, midi)
    return [
        1 - math.exp(-2 * (a - b) / run["f1_hz"])
        for a, b in zip(run["decay_per_s"], rigid["decay_per_s"], strict=True)
    ]


def test_a_soft_stop_passes_the_harmonics_into_the_afterlength():
    """docs/VIOLIN_PLAN.md "The afterlength damped": session 13's soft E stop (1.3e4 N/m, 0.35
    kg/s) takes more at the fundamental than FINGER but lets h3-h4 through into the afterlength,
    which sends them back: the composite loses less there than the stiff stop does."""
    stiff = _loss({}, 82)
    soft = _loss({"k_n_m": 1.3e4, "r_n_s_m": 0.35}, 82)
    assert soft[0] > 1.5 * stiff[0]
    assert soft[2] < 0.5 * stiff[2] and soft[3] < 0.5 * stiff[3]


def test_the_fitted_e_stop_takes_what_iowas_decays_need():
    """docs/VIOLIN_PLAN.md "The afterlength damped": the E's own stop (fitted to the medians of
    Iowa's takes of F5-C6) loses ~3 % per reflection at the fundamentals and 3-4.5 % at h2-h4,
    twice FINGER's; the player stops it nearer the bridge by T / k's change (< 1 mm)."""
    fit = vn.FINGER_E_FIT
    e = _loss({"k_n_m": fit.k_n_m, "r_n_s_m": fit.r_n_s_m}, 80)
    finger = _loss({}, 80)
    assert 0.025 < e[0] < 0.04 and e[0] > 1.6 * finger[0]
    assert all(0.025 < v < 0.05 for v in e[1:3])
    old = vn.FINGER_E
    vn.FINGER_E = fit
    try:
        assert 0.0 < vn.stop_correction_m()[3] < 1e-3
        assert vn.stop_correction_m()[:3] == (0.0, 0.0, 0.0)
    finally:
        vn.FINGER_E = old
    assert (
        vn.FINGER_E is None
    )  # not adopted: the radiation refit moves the whole law (the user's call)
