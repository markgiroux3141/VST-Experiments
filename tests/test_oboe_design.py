"""The designed oboe's tube layer (varimu/woodwind/oboe_design.py)."""

from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest

from varimu.woodwind import oboe as ob
from varimu.woodwind import oboe_design as od
from varimu.woodwind.air import VISCOTHERMAL, C


def test_zero_design_is_the_strasser():
    geo = od.from_vector(np.zeros(od.n_vars()), od.strasser())
    s = od.strasser()
    assert np.allclose(geo.hole_x_m, s.hole_x_m)
    assert np.allclose(geo.hole_b_m, s.hole_b_m)
    x = np.linspace(0.001, od.X_END, 500)
    assert np.allclose(
        np.interp(x, geo.profile_x_m, geo.profile_r_m),
        np.interp(x, s.profile_x_m, s.profile_r_m),
        rtol=2e-3,
    )
    assert od.geometry_violations(geo).max() == 0.0


def test_a_closed_open_cylinder_resonates_at_its_odd_quarter_waves():
    r, length = 7e-3, 0.6534
    geo = replace(
        od.strasser(0.0),
        profile_x_m=(0.0, length),
        profile_r_m=(r, r),
        hole_b_m=tuple(1e-6 for _ in ob.HOLE_KEYS),
    )
    f = np.geomspace(100.0, 1200.0, 3000)
    z = od.input_impedance(geo, f, np.zeros((1, len(ob.CONTROLS))))[0]
    pk = [p[0] for p in od.peaks(z, f)]
    # The quarter waves slowed by the wall's boundary layer: k = w / c + alpha, so the phase
    # velocity is c / (1 + alpha c / w), alpha the visco-thermal law the engine is fitted to.
    want = []
    for n in (1, 2, 3):
        f0 = (2 * n - 1) * C / (4 * (length + 0.61 * r))
        alpha = VISCOTHERMAL * math.sqrt(f0) / r
        want.append(f0 / (1 + alpha * C / (2 * math.pi * f0)))
    for w in want:
        got = min(pk, key=lambda p: abs(p - w))
        assert abs(1200 * math.log2(got / w)) < 6.0


def test_the_strassers_low_notes_are_inharmonic():
    """The warble's cause (docs/WOODWIND_PLAN.md): Bb3's next resonance at ~2.1 x its own."""
    pas = od.passive(od.strasser())
    for n in ("A#3", "B3"):
        assert 60.0 < pas[ob.midi_of(n)].harm2_c < 110.0


def test_the_fit_moves_toward_its_targets():
    base = od.strasser()
    targets = {m: 25.0 for m in ob.NOTES}
    r0 = od.residuals(np.zeros(od.n_vars()), base, targets)
    from scipy.optimize import least_squares

    sol = least_squares(
        od.residuals, np.zeros(od.n_vars()), bounds=(-1, 1), args=(base, targets),
        diff_step=2e-3, max_nfev=3 * od.n_vars(),
    )  # fmt: skip
    assert sol.cost < 0.5 * 0.5 * float(r0 @ r0)


def test_the_embouchure_per_dynamic_and_the_lips_per_note():
    m = ob.midi_of("A5")
    geo = replace(
        od.strasser(),
        slots=((m, 2306.0, 13000.0),),
        pp_slots=((m, 1651.0, 9000.0),),
        lips=((m, 6000.0, 0.5),),
    )
    assert geo.embouchure_at(m, 0.0) == 1651.0 and geo.lip_pressure_at(m, 0.0) == 9000.0
    assert geo.embouchure_at(m, 2 / 3) == 2306.0 and geo.lip_pressure_at(m, 1.0) == 13000.0
    assert geo.damping_at(m, 0.5) == 6000.0 and geo.smoothing_at(m, 0.5) == 0.5
    other = ob.midi_of("C5")
    assert geo.damping_at(other, 0.5) == od.dr.REED_DAMPING_S
    assert geo.smoothing_at(other, 0.5) == od.dr.SMOOTH_S
    # Only what plays a note keys a cache: lips do, pp cells (like slots) key the survey.
    plain = od.strasser()
    assert replace(plain, pp_slots=geo.pp_slots).key() == plain.key()
    assert replace(plain, lips=geo.lips).key() != plain.key()


def test_the_player_takes_the_velocity_only_where_asked():
    assert not od.dr._arity(lambda midi: 1.0)
    assert od.dr._arity(lambda midi, vel: 1.0)
    geo = od.strasser()
    ev = [od.dr.Event(0.0, ob.midi_of("C5"), True, 0.5), od.dr.Event(0.01, ob.midi_of("C5"), False)]
    ctl = od.perform(geo, ev, 0.02)
    assert ctl.damping_s is None and ctl.smooth_s is None
    lips = replace(geo, lips=((ob.midi_of("C5"), 6000.0, 1.0),))
    ctl = od.perform(lips, ev, 0.02)
    assert np.all(ctl.damping_s == 6000.0) and np.all(ctl.smooth_s == 1.0)


def test_the_strassers_second_register_holds_little_octave_below():
    pas = od.passive(od.strasser())
    d5 = pas[ob.midi_of("D5")]
    assert 0.25 < d5.sub_3half < 0.45 and d5.sub_half < 0.15
    assert pas[ob.midi_of("D4")].sub_half is None  # first register: not asked


def test_the_main_oboe_is_the_frozen_dark_design():
    geo = od.main_oboe()
    assert od.MAIN_CONFIG.exists()
    d5, d6 = ob.midi_of("D5"), ob.midi_of("D6")
    assert geo.damping_at(d5, 0.5) == od.dr.REED_DAMPING_S  # D5 on the reed's own lips
    assert geo.damping_at(ob.midi_of("E5"), 0.5) == 6000.0  # the dark lips
    assert np.array_equal(geo.keys().fingering(d6) > 0, od._fingering(geo.extra, d6) > 0)
    on = [c for c, v in zip(ob.CONTROLS, geo.keys().fingering(d6), strict=True) if v]
    assert on == list(od.THIRD_OCTAVE["D6"][1])
    assert {m for m, *_ in geo.slots} >= set(ob.NOTES) | {ob.midi_of(n) for n in od.THIRD_OCTAVE}


def test_the_main_oboe_speaks_across_its_range():
    geo = od.main_oboe()
    for name in ("A#3", "D5", "C6", "D6", "F6"):
        m = ob.midi_of(name)
        f, off = od.played(geo, m)
        assert np.isfinite(f), name
        assert abs(od.cents(f, ob.hz(m))) < 30, name
        assert off < od.ACCEPT["periodic_mf_db"], name


def test_the_ff_embouchure_blends_in_above_mf_only():
    """Oboe.ff_slots / ff_lips: nothing moves up to mf; at ff the ff values exactly; between,
    a squared share; a note without ff entries plays its mf embouchure at every velocity."""
    assert od.ff_share(0.0) == 0.0 and od.ff_share(2 / 3) == 0.0 and od.ff_share(1.0) == 1.0
    assert 0.0 < od.ff_share(0.75) < od.ff_share(0.8) < 0.2 < od.ff_share(0.9) < 1.0
    m, other = ob.midi_of("C5"), ob.midi_of("E5")
    mf = replace(
        od.strasser(),
        slots=((m, 2306.0, 13000.0), (other, 2726.0, 13000.0)),
        lips=((m, 6000.0, 1.0), (other, 6000.0, 1.0)),
    )
    geo = replace(mf, ff_slots=((m, 1651.0, 16000.0),), ff_lips=((m, 3000.0, 0.1),))
    fns = ("embouchure_at", "lip_pressure_at", "damping_at", "smoothing_at")
    for vel in (0.0, 0.1, 1 / 3, 0.5, 2 / 3):
        for fn in fns:
            assert getattr(geo, fn)(m, vel) == getattr(mf, fn)(m, vel)
    assert (geo.embouchure_at(m, 1.0), geo.lip_pressure_at(m, 1.0)) == (1651.0, 16000.0)
    assert (geo.damping_at(m, 1.0), geo.smoothing_at(m, 1.0)) == (3000.0, 0.1)
    assert 1651.0 < geo.embouchure_at(m, 0.9) < 2306.0
    assert 3000.0 < geo.damping_at(m, 0.9) < 6000.0
    for vel in (0.0, 2 / 3, 0.9, 1.0):
        for fn in fns:
            assert getattr(geo, fn)(other, vel) == getattr(mf, fn)(other, vel)
    # ff lips key the played notes' caches, ff cells the survey's (as lips and pp cells do);
    # empty, both keys as before.
    plain = od.strasser()
    assert replace(plain, ff_slots=geo.ff_slots).key() == plain.key()
    assert replace(plain, ff_lips=geo.ff_lips).key() != plain.key()
    assert od._slots_key(replace(mf, ff_slots=geo.ff_slots)) != od._slots_key(mf)


def test_the_main_oboe_up_to_mf_ignores_its_ff_embouchure():
    """pp, mp and mf performances bit for bit as without the ff tables (the controls are all
    a run depends on besides the instrument)."""
    geo = od.main_oboe()
    bare = replace(geo, ff_slots=(), ff_lips=())
    ev, t = [], 0.02
    for name, vel in (("D4", 0.0), ("A4", 0.5), ("C5", 2 / 3), ("E5", 0.6), ("A5", 0.1)):
        m = ob.midi_of(name)
        ev += [od.dr.Event(t, m, True, vel), od.dr.Event(t + 0.05, m, False)]
        t += 0.07
    a, b = od.perform(geo, ev, t + 0.02), od.perform(bare, ev, t + 0.02)
    for f in ("mouth_pa", "reed_hz", "p_m_pa", "damping_s", "smooth_s", "hole_h_m"):
        assert np.array_equal(getattr(a, f), getattr(b, f)), f


def test_the_main_oboe_speaks_at_ff():
    """Four notes the dark lips closed at ff (silent before the ff embouchure, 2026-11-30)."""
    geo = od.main_oboe()
    assert geo.ff_slots and geo.ff_lips
    for name in ("D4", "A4", "C5", "E5"):
        m = ob.midi_of(name)
        f, off = od.played(geo, m, vel=1.0)
        assert np.isfinite(f), name
        assert abs(od.cents(f, ob.hz(m))) < od.ACCEPT["pitch_ppff_c"], name
        assert off < od.ACCEPT["periodic_ppff_db"], name


def test_the_reed_law_sets_every_note_and_the_tongue_opens_linearly():
    """oboe_design.reed_law (2026-12-03, docs/WOODWIND_PLAN.md "The reed law"): one embouchure
    for every chart and third-octave note, no per-dynamic cells; the reed's opening share after
    the tongue rises linearly over ``tongue_open_s``."""
    from varimu.woodwind import double_reed as dr

    geo = od.reed_law(od.main_oboe(), 2800.0, 12566.0, 11500.0, 0.1, 0.002)
    notes = set(ob.NOTES) | {m for m, _ in geo.extra}
    assert {m for m, _, _ in geo.slots} == notes
    assert all((f, pm) == (2800.0, 11500.0) for _, f, pm in geo.slots)
    assert not (geo.pp_slots or geo.ff_slots or geo.ff_lips or geo.pp_lips)
    m = ob.midi_of("C5")
    ev = [dr.Event(0.02, m, True, 2 / 3), dr.Event(0.2, m, False)]
    ctl = od.perform(geo, ev, 0.25, ideal=True)
    fs = dr.FS_SIM
    t_rel = 0.02 + dr.TONGUE_DELAY_S
    share = 1 / (1 + dr.CONTACT_STIFFNESS * ctl.tongue)
    assert share[int((t_rel + 0.001) * fs)] == pytest.approx(0.5, abs=0.02)
    assert share[int((t_rel + 0.003) * fs)] == pytest.approx(1.0)
    assert ctl.tongue[int(0.01 * fs)] == 1.0  # before the key: the tongue on the reed


def test_a_candidate_config_reads_back(tmp_path, monkeypatch):
    """$VARIMU_OBOE: a config of config/woodwind/oboe.json's form is the main oboe."""
    import json

    d = json.loads(od.MAIN_CONFIG.read_text(encoding="utf-8"))
    d["tongue_open_s"] = 0.002
    p = tmp_path / "cand.json"
    p.write_text(json.dumps(d), encoding="utf-8")
    monkeypatch.setenv("VARIMU_OBOE", str(p))
    geo = od.main_oboe()
    assert geo.tongue_open_s == 0.002
    monkeypatch.delenv("VARIMU_OBOE")
    assert od.main_oboe().tongue_open_s is None
