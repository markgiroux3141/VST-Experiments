"""docs/CLARINET_DEPTH_PLAN.md D0-D3: the parts cut out of the engine are the engine's, and the
references are right where they have closed forms."""

import math

import numpy as np
import pytest

from varimu.woodwind import air
from varimu.woodwind.depth import measures as ms
from varimu.woodwind.depth import reed as rd
from varimu.woodwind.depth import theory as th


def test_the_lossless_map_is_the_closed_form_square_wave():
    # below beating (gamma 1/2); past it the lossless 2-cycle is only marginally stable and the
    # map wanders ~1 % around gamma
    g = np.arange(0.34, 0.49, 0.02)
    b = th.map_branches(0.24, 1 - 1e-9, g, settle=4000)
    amp = np.array([p.amplitude for p in b["up"]])
    assert np.allclose(amp, th.lossless_amplitude(g), atol=2e-4)


def test_the_maps_onset_is_taillard_and_kergomards_threshold():
    zeta, mu = 0.24, 0.03
    g = np.arange(0.37, 0.40, 0.001)
    b = th.map_branches(zeta, th.lambda_of_mu(mu), g)
    on = next(p for p in b["up"] if p.amplitude > 1e-4)
    assert abs(on.gamma - th.static_threshold(zeta, mu)) < 0.002


def test_the_reed_cut_out_of_a_coupled_run_is_the_engines_reed():
    bore = ms.cylinder()
    n = 24000
    mouth = np.full(n, 0.5 * 4000.0)
    mouth[:2000] = np.linspace(0, 2000, 2000)
    out = ms.run(bore, mouth, rd.REEDS["main"], engine="python")
    prev = np.concatenate([[0.0], out["mouthpiece"][:-1]])
    d = rd.drive(mouth, prev, rd.REEDS["main"])
    assert np.array_equal(d["h"], out["reed"])


def test_the_reeds_quasi_static_flow_is_the_bernoulli_characteristic():
    r = rd.REEDS["main"]
    n = 3 * air.FS_SIM
    dp = np.linspace(0.0, 1.2 * r.p_m_pa, n)
    d = rd.drive(dp, np.zeros(n), r)
    k = int(np.argmax(d["flow"]))
    assert abs(dp[k] / r.p_m_pa - 1 / 3) < 1e-3
    assert np.max(np.abs(d["flow"] - rd.static_flow(dp, r))) < 1e-3 * d["flow"][k]


@pytest.mark.parametrize("name", ["main", "bare"])
def test_the_reed_driven_alone_is_its_second_order_oscillator(name):
    r = rd.REEDS[name]
    f = np.array([200.0, 1000.0, r.f_hz, 3000.0])
    h = rd.frequency_response(f, 0.02 * r.p_m_pa, r, 0.4 * r.p_m_pa)
    a = rd.analytic_response(f, r)
    assert np.max(np.abs(20 * np.log10(np.abs(h) / np.abs(a)))) < 0.3


def test_the_rust_loop_is_the_reference_on_a_cylinder_with_any_reed_and_raman_walls():
    pytest.importorskip("circuitsim")
    bore = ms.cylinder()
    n = 9600
    mouth = np.full(n, 0.45 * 6030.0)
    r = rd.REEDS["measured_pm"]
    with ms.raman_walls(0.05):
        a = ms.run(bore, mouth, r, engine="python")["mouthpiece"]
        b = ms.run(bore, mouth, r, engine="rust")["mouthpiece"]
    assert np.max(np.abs(a - b)) <= 1e-9 * np.max(np.abs(a))


def test_the_cylinders_threshold_in_the_engine_is_the_theorys():
    """D3: the measured growth's zero crossing against Taillard & Kergomard's threshold with the
    tube's own first peak (mu = Z_c / Z_1): within 0.005 of gamma (measured 0.3832 vs 0.3829)."""
    pytest.importorskip("circuitsim")
    bore = ms.cylinder()
    (f1, z1), *_ = ms.tube_peaks(bore, f_hi=600)
    r = rd.REEDS["main"]
    rows = [ms.growth(bore, g, r, f1) for g in (0.36, 0.37, 0.38, 0.39, 0.40)]
    zeta = th.zeta_of(ms.z_c(bore), r.width_m, r.opening_m, r.p_m_pa, air.RHO)
    assert abs(ms.linear_threshold(rows) - th.static_threshold(zeta, 1 / z1)) < 0.005


def test_engine_reed_and_raman_walls_restore_air():
    keep = (air.REED_F_HZ, air.REED_DAMPING_S, air.REED_CLOSING_PA, air.loss_terms)
    with rd.engine_reed(rd.REEDS["bare"]), ms.raman_walls(0.1):
        assert air.REED_DAMPING_S != keep[1]
    assert (air.REED_F_HZ, air.REED_DAMPING_S, air.REED_CLOSING_PA, air.loss_terms) == keep


def test_the_melody_is_pamies_vilas_and_the_tongue_rests_their_contact():
    from varimu.woodwind.depth import articulation as ar

    for art in ar.ARTICULATIONS:
        notes = ar.schedule(art, 120)
        assert [n.written for n in notes] == [w for bar in ar.MELODY for w in bar]
        assert len(notes) == 28
    ctl, notes, _ = ar.performance("portato", 120, "p", "measured")
    k = int(round(notes[2].off_s * air.FS_SIM))
    on = np.flatnonzero(ctl.tongue[k - 100 : k + 10000] >= 0.5)
    run = np.flatnonzero(np.diff(on) > 1)
    n_on = (run[0] + 1) if run.size else on.size
    assert abs(n_on / air.FS_SIM - ar.PORTATO_TC_S) < 2e-4


def test_the_articulation_measures_read_a_known_envelope():
    """A tone gated on with a 100 ms linear rise and off with a 200 ms fall: T_A and T_R are 90 % of
    the ramps (5 % to 95 %), give or take the envelope's 2 T1 window; the blowing pressure's mean
    is what it was held at."""
    from varimu.woodwind.depth import articulation as ar

    fs = air.FS_SIM
    notes = [ar.Note("G3", 0.1, 0.8, True), ar.Note("A3", 1.0, 1.7, True)]
    n = int(2.2 * fs)
    t = np.arange(n) / fs
    g = np.zeros(n)
    for x in notes:
        up = np.clip((t - x.on_s) / 0.1, 0, 1)
        dn = np.clip((x.off_s - t) / 0.2, 0, 1)
        g = np.maximum(g, np.minimum(up, dn))
    mp = 2000.0 * g * np.sin(2 * math.pi * 300 * t)
    ctl = air.Controls(np.full(n, 3000.0), np.zeros(n), np.zeros((n, 0)))
    m = ar.measure({"mouthpiece": mp, "reed": np.ones(n)}, ctl, notes)
    for row in m["notes"]:
        assert abs(row["T_A_ms"] - 90.0) < 6 and abs(row["T_R_ms"] - 180.0) < 6
        assert row["speaks"]
    assert abs(m["mean_pm_kpa"] - 3.0) < 1e-9
    assert m["transitions"][0]["T_sil_ms"] > 50


def test_dalmonts_middle_embouchure_flows_inside_their_measured_range():
    from varimu.woodwind.depth import embouchure as emb

    for r, lo, hi in ((emb.DALMONT_MID, 200e-6, 600e-6), (rd.REEDS["main"], 0, 200e-6)):
        u_max = 2 / 3 * r.width_m * r.opening_m * math.sqrt(2 * r.p_m_pa / (3 * air.RHO))
        assert lo < u_max < hi
    assert math.isclose(emb.DALMONT_MID.p_m_pa / emb.DALMONT_MID.opening_m, 1e7)  # k 100 mbar/mm


def test_the_reed_rolling_onto_the_lay_opens_as_dalmonts_fig8():
    """Step 3: air.REED_ROLL on the figure's embouchure (H0 0.635 mm, p_M 72.1 mbar), driven
    quasi-statically: the opening within 0.01 mm rms of the measured branch a over 0-80 mbar and
    0.117 mm at p_M (off: shut there), equal to the closed form ``reed.opening``."""
    from dataclasses import replace
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    rows = np.genfromtxt(
        root / "data/datasheets/dalmont_2003_fig8.csv",
        delimiter=",", names=True, dtype=None, encoding="utf-8",
    )  # fmt: skip
    m = (rows["branch"] == "a") & (rows["quantity"] == "H")
    dp_h, h_meas = rows["dp_pa"][m].astype(float), rows["value_si"][m].astype(float)
    r = rd.ReedParams(p_m_pa=7210.0, opening_m=0.635e-3, width_m=13.0e-3, roll=True)
    n = 2 * air.FS_SIM
    dp = np.linspace(0.0, 8200.0, n)
    h = rd.drive(dp, np.zeros(n), r)["h"]
    assert np.sqrt(np.mean((np.interp(dp_h, dp, h) - h_meas) ** 2)) < 1e-5
    assert abs(np.interp(7210.0, dp, h) - 0.117e-3) < 0.005e-3
    assert np.max(np.abs(h - np.maximum(rd.opening(dp, r), 0))) < 2e-3 * r.opening_m
    off = rd.drive(dp, np.zeros(n), replace(r, roll=False))["h"]
    assert np.interp(7210.0, dp, off) < 1e-6


def test_steady_reads_a_square_wave_and_its_regime():
    fs = air.FS_SIM
    t = np.arange(int(0.25 * fs)) / fs
    x = 400.0 * np.sign(np.sin(2 * math.pi * 150 * t))
    s = ms.steady(x, np.ones_like(x), 0.5, 4000.0, 150.0, 1600.0)
    assert s.regime == "first" and abs(s.half_p2p - 0.1) < 1e-6
    assert abs(s.a1 - 0.1 * 4 / math.pi) < 2e-3


# --- the squeak, written B4 and step 4 (docs/CLARINET_DEPTH_PLAN.md, third session) ----------


def test_the_new_switches_default_to_the_clarinet_as_it_was():
    from varimu.woodwind import clarinet as cl

    assert cl.REED_SWEPT_DL_M == 0.0 and cl.swept_m2() == 0.0
    assert cl.LOWER_VENT == "designed" and cl.GESTURES == "smooth"
    assert cl.reed_tag() == "" and cl.loudness_table_name() == "clarinet_loudness.json"
    assert [r for r in cl.HOLES if r[0] == 24] == [cl.DESIGN_VENTS[24]]
    ev = [air.Event(0.05, 60, True, 0.25), air.Event(0.3, 60, False),
          air.Event(0.34, 62, True, 0.25), air.Event(0.6, 62, False)]  # fmt: skip
    a = cl.perform(ev, 0.7, seed=3)
    b = cl.perform(ev, 0.7, seed=3, gestures="smooth")
    assert np.array_equal(a.mouth_pa, b.mouth_pa)


def test_the_swept_area_is_nederveens_length_correction():
    from varimu.woodwind import clarinet as cl

    s_r = cl.swept_m2(7.5e-3)
    k_a = cl.REED_P_M_PA / cl.REED_H0_M
    s = math.pi * (cl.HOLES[0][3] * 1e-3) ** 2
    assert math.isclose(air.RHO * air.C**2 * s_r / (k_a * s), 7.5e-3, rel_tol=1e-12)
    assert 0.9e-4 < s_r < 1.0e-4


def test_the_lower_vent_switch_rebuilds_the_hole_and_keeps_its_caches_apart():
    from varimu.woodwind import clarinet as cl

    try:
        cl.use_lower_vent("redesigned")
        assert [r for r in cl.HOLES if r[0] == 24] == [cl.LOWER_VENTS["redesigned"]]
        assert cl.loudness_table_name() == "clarinet_loudness_lowerredesigned.json"
        cl.use_lower_vent("y250")
        assert [r for r in cl.HOLES if r[0] == 24] == [cl.Y250_HOLES[0]]
    finally:
        cl.use_lower_vent("designed")
    assert [r for r in cl.HOLES if r[0] == 24] == [cl.DESIGN_VENTS[24]]


@pytest.mark.parametrize(("art", "tempo", "dyn", "p_d"), [
    ("portato", 120, "f", 0.0), ("staccato", 60, "p", 1.2), ("staccato", 120, "f", 0.8),
])  # fmt: skip
def test_the_measured_gestures_hold_portato_and_dip_staccato_by_pamies_vilas_p_d(
    art, tempo, dyn, p_d
):
    from varimu.woodwind.depth import articulation as ar

    ctl, notes, _ = ar.performance(art, tempo, dyn, "ours", gestures="measured")
    pm = ar.blowing(ctl.mouth_pa)
    a, b = int(notes[1].on_s * ar.FS), int(notes[4].on_s * ar.FS)
    level = float(pm[int((notes[2].on_s + 0.06) * ar.FS)])  # a note's own level
    assert abs((pm[a:b].max() - pm[a:b].min()) / 1e3 - p_d) < 0.15
    assert pm[a:b].max() < 1.02 * level  # no overshoot inside the phrase


def test_the_breath_release_fades_the_breath_and_defaults_to_the_tongue():
    from varimu.woodwind import clarinet as cl

    assert cl.RELEASES == "tongue"
    ev = [air.Event(0.05, 60, True, 0.25), air.Event(0.8, 60, False),
          air.Event(1.3, 62, True, 0.25), air.Event(1.9, 62, False)]  # fmt: skip
    tongue = cl.perform(ev, 2.0, seed=2)
    breath = cl.perform(ev, 2.0, seed=2, releases="breath")
    only_first = cl.perform(ev, 2.0, seed=2, releases=[0.8])
    fs = air.FS_SIM
    i_off, i_r = int(0.8 * fs), int((0.8 - cl.BREATH_RELEASE_S) * fs)
    assert np.array_equal(tongue.mouth_pa[:i_r], breath.mouth_pa[:i_r])
    assert breath.mouth_pa[i_off - 10] < 0.01 * tongue.mouth_pa[i_off - 10]
    assert np.all(breath.mouth_pa[i_off : int(1.3 * fs)] == 0)
    assert tongue.mouth_pa[i_off + 100] > 0  # the tongue's: the breath held behind it
    j = int(1.9 * fs) - 10  # the second note's end: only the first was asked for
    assert only_first.mouth_pa[j] == tongue.mouth_pa[j]
    assert breath.mouth_pa[j] < 0.01 * tongue.mouth_pa[j]
