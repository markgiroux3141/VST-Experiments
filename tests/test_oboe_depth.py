"""The double reed taken apart (docs/OBOE_DEPTH_PLAN.md O1, O3): ``depth.double``."""

from __future__ import annotations

import math
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from varimu.woodwind import double_reed as dr
from varimu.woodwind.depth import double as dd
from varimu.woodwind.fable import reeds as fr

ROOT = Path(__file__).resolve().parents[1]


def _digitized() -> dict:
    out: dict = {}
    for line in (
        (ROOT / "data/datasheets/almeida_2007_fig13.csv")
        .read_text(encoding="utf-8")
        .splitlines()[1:]
    ):
        kind, br, _i, dp, q = line.split(",")
        out.setdefault((kind, br), []).append((float(dp), float(q)))
    return {k: np.array(v) for k, v in out.items()}


def test_static_curve_is_the_engines_static_law():
    """The parametric curve equals ``fable.reeds.DoubleReedPoint.static`` (the engine's equilibrium
    solved by fixed point) at the same pressure difference."""
    for r in (dd.ALMEIDA_RISING, dd.lipped(13e3, "shrink")):
        with dd.engine_double(r):
            for g in (0.05, 0.15, 0.25, 0.4, 0.6):
                st = fr.DoubleReedPoint(
                    g * r.p_m_pa, r.p_m_pa, r.f_hz, r.damping_s, r.smooth, r.c_p
                ).static()
                q = dd.flow_at(np.array([g * r.p_m_pa]), r)[0]
                assert q == pytest.approx(st["q"], rel=2e-3)


def test_the_dynamic_reed_on_a_slow_ramp_is_the_static_one():
    r = dd.ALMEIDA_RISING
    n = int(2.0 * dr.FS_SIM)
    mouth = np.linspace(0, 40e3, n)
    out = dd.drive(mouth, np.zeros(n), r)
    q = dd.flow_at(mouth, r)
    m = (mouth > 1e3) & (mouth < 0.95 * r.p_m_pa)
    assert np.max(np.abs(out["q"][m] - q[m])) < 1e-4 * q.max()


def test_the_law_reproduces_almeidas_curves():
    """Without the closure's smoothing the engine's law is their eqs. 15-17: the paper's own Fig. 15
    curves to the digitization's accuracy; C_P 0 is their Fig. 13 elementary model."""
    d = _digitized()
    for br, base in (("increasing", dd.ALMEIDA_RISING), ("decreasing", dd.ALMEIDA_FALLING)):
        c15 = d[("fig15_recovery", br)]
        q = dd.flow_at(c15[:, 0], replace(base, smooth=0.0))
        assert np.sqrt(np.mean((q - c15[:, 1]) ** 2)) < 6e-6  # m^3/s (0.006 l/s)
        c13 = d[("fig13_elementary", br)]
        q = dd.flow_at(c13[:, 0], replace(base, c_p=0.0, smooth=0.0))
        assert np.sqrt(np.mean((q - c13[:, 1]) ** 2)) < 5e-6


def test_the_measured_reed_peaks_at_a_quarter_and_the_lipped_one_near_a_third():
    """Almeida et al. Sec. IV.A: the maximum between p_M / 4 and p_M / 5 (the recovery); with the
    lips as the model has them (the slit shrunk at the reed's stiffness) it moves back to
    ~p_M / 3.35."""
    assert 1 / 4.6 < dd.key_points(replace(dd.ALMEIDA_RISING, smooth=0.0))["max_over_pm"] < 1 / 3.9
    assert dd.key_points(dd.lipped(13e3, "shrink"))["max_over_pm"] == pytest.approx(
        1 / 3.35, rel=0.03
    )
    assert dd.key_points(dd.lipped(13e3, "free"))["max_over_pm"] == pytest.approx(1 / 4.1, rel=0.03)
    for law in dd.LIP_LAWS:
        r = dd.lipped(13e3, law)
        assert r.k_s * r.s0_m2 == pytest.approx(13e3)


def test_engine_double_restores_the_module():
    keep = (dr.K_S_PA_M2, dr.C_P, dr.S_C_M2, dr.SMOOTH_S, dr.REED_F_HZ, dr.REED_DAMPING_S)
    with dd.engine_double(dd.lipped(9e3, "scaled_sc", c_p=0.3, smooth=0.5)):
        assert dr.C_P == 0.3 and dr.SMOOTH_S == 0.5
    assert (dr.K_S_PA_M2, dr.C_P, dr.S_C_M2, dr.SMOOTH_S, dr.REED_F_HZ, dr.REED_DAMPING_S) == keep


def test_the_cone_and_its_missing_apex():
    c = dd.oboe_cone()
    assert 0.6 < c["half_angle_deg"] < 0.9
    assert 0.05 < c["apex_above_tip_m"] < 0.1
    v = dd.apex_volume_m3(c["tan_half_angle"], c["apex_above_tip_m"])
    assert v == pytest.approx(0.0756e-6, rel=0.15)  # the reed's volume fills the missing apex
    b = dd.cone(c["length_m"], c["tan_half_angle"], c["apex_above_tip_m"])
    assert b.radius(np.array([0.0]))[0] == pytest.approx(
        c["tan_half_angle"] * c["apex_above_tip_m"]
    )
    pk, _f, _z = dd.peaks(b, v)
    assert pk[1][0] / pk[0][0] == pytest.approx(2.0, abs=0.01)


def test_rust_equals_the_reference_on_the_cone():
    pytest.importorskip("circuitsim")
    c = dd.oboe_cone()
    b = dd.cone(c["length_m"], c["tan_half_angle"], c["apex_above_tip_m"])
    for r in (
        dd.lipped(13e3, "scaled_sc", f_hz=1397.0, volume_m3=0.0756e-6),
        dd.lipped(13e3, "free"),
    ):
        n = int(0.1 * dr.FS_SIM)
        mouth = np.minimum(np.arange(n) / 2000, 1) * 0.32 * r.p_m_pa
        a = dd.run(b, mouth, r, engine="rust")
        p = dd.run(b, mouth, r, engine="python")
        for k in ("mouthpiece", "reed", "flow"):
            assert np.max(np.abs(a[k] - p[k])) <= 1e-9 * max(np.max(np.abs(p[k])), 1e-30)
    assert math.isfinite(dr.K_S_PA_M2)


def test_a_notes_reed_opening_sets_its_stiffness():
    """Oboe.reed_opens (docs/OBOE_DEPTH_PLAN.md "Option 1, worked"): a listed note's stiffness is
    its mf beating pressure / its opening, the others keep the reed's own; a config's reed.opens
    reads in."""
    import json
    from dataclasses import replace

    from varimu.woodwind import double_reed as dr
    from varimu.woodwind import oboe_design as od

    geo = replace(od.main_oboe(), reed_opens=((58, 1.75e-6),), reed_open_m2=None)
    assert abs(geo.stiffness_at(58) * 1.75e-6 - geo.lip_pressure_at(58, od.MF_VEL)) < 1e-6
    assert geo.stiffness_at(60) == dr.K_S_PA_M2
    assert replace(geo, reed_opens=()).opening(58) is None
    cfg = json.loads(od.MAIN_CONFIG.read_text(encoding="utf-8"))
    cfg["reed"]["opens"] = {"A#3": 1.75e-6}
    assert od.main_oboe_from(cfg).reed_opens == ((58, 1.75e-6),)


def _measured_closure(base: dd.DoubleParams) -> dd.DoubleParams:
    return replace(
        base,
        side_share=dr.MEASURED_SIDE_SHARE,
        side_stiffness=dr.MEASURED_SIDE_STIFFNESS,
        smooth=dr.MEASURED_SMOOTH_S,
    )


def test_the_measured_closure_follows_the_markers_past_closing():
    """double_reed.SIDE_SHARE (the reed physics' step 1): on Fig. 13's markers it beats today's
    smoothing near and past closing on the fitted rising branch and on the held-out falling one,
    and keeps the sides' leak (~0.02-0.03 l/s) where today's law has sealed."""
    d = _digitized()
    for br, base in (("rising", dd.ALMEIDA_RISING), ("falling", dd.ALMEIDA_FALLING)):
        m = d[("measured", br)]
        near = m[(m[:, 0] > 0.7 * base.p_m_pa) & (m[:, 0] < 1.35 * base.p_m_pa)]
        rms = {
            k: float(np.sqrt(np.mean((dd.flow_at(near[:, 0], r) - near[:, 1]) ** 2)))
            for k, r in (("today", base), ("measured", _measured_closure(base)))
        }
        assert rms["measured"] < 0.6 * rms["today"], rms
        past = m[m[:, 0] > 1.05 * base.p_m_pa]
        q = dd.flow_at(past[:, 0], _measured_closure(base))
        assert 0.6 < float(np.mean(q)) / float(np.mean(past[:, 1])) < 1.5
        assert float(np.max(dd.flow_at(past[:, 0], base))) == 0.0


def test_the_measured_closure_driven_slowly_is_its_static_law():
    r = _measured_closure(dd.ALMEIDA_RISING)
    assert dd.static_curve(r)["single_valued"]
    n = int(2.0 * dr.FS_SIM)
    mouth = np.linspace(0, 40e3, n)
    out = dd.drive(mouth, np.zeros(n), r)
    q = dd.flow_at(mouth, r)
    m = (mouth > 1e3) & (mouth < 0.95 * r.p_m_pa)
    assert np.max(np.abs(out["q"][m] - q[m])) < 1e-4 * q.max()
