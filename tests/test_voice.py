"""The human voice as one coupled airway (varimu/voice/; docs/VOICE_PLAN.md). Targeted: the
tables as transcribed, Story's superposition, the airway against an independent chain-matrix
calculation, and that the hard cases (closures, an opening velum) stay finite."""

from __future__ import annotations

import math

import numpy as np
import pytest

from varimu.voice import sim, speech, tract


@pytest.mark.parametrize("g", [tract.MALE, tract.FEMALE])
def test_the_tables_are_44_sections_with_smooth_sign_runs(g):
    for arr in (g.omega, g.phi1, g.phi2):
        assert len(arr) == tract.N_SECTIONS
    # Minus signs were read off the page images: each mode changes sign only where it
    # crosses zero smoothly (no lone flipped entry).
    for phi in (g.phi1, g.phi2):
        d = np.diff(np.asarray(phi))
        assert np.max(np.abs(d)) < 0.12
    assert g.omega[0] == (0.80 if g is tract.MALE else 0.63)
    assert g.phi2[-1] == (0.356 if g is tract.MALE else 0.351)


def test_every_vowel_is_open_everywhere_and_the_lengths_are_storys():
    for g in (tract.MALE, tract.FEMALE):
        for q in tract.VOWEL_Q.values():
            a = tract.substrate_cm2(g, *q)
            assert np.all(a > 0.05)
    assert tract.MALE.section_m * 44 == pytest.approx(0.176)
    assert tract.FEMALE.section_m * 44 == pytest.approx(0.1553, abs=1e-4)


def test_a_stop_closes_at_its_place_and_a_fricative_leaves_its_area():
    v = tract.substrate_cm2(tract.MALE, *tract.VOWEL_Q["ɑ"])
    t = tract.CONSONANTS["t"].constrictions[0]
    a = v * tract.superposition(t, v)
    assert a[38] == 0.0  # tubelet 39, m_c 1.3 spreads it
    assert a[30] == pytest.approx(v[30], rel=0.02)  # far away, untouched
    s = tract.CONSONANTS["s"].constrictions[0]
    a = v * tract.superposition(s, v)
    assert a[40] == pytest.approx(0.05, rel=1e-6)


def test_the_range_is_between_the_half_points():
    # Story 2005 Fig. 3: l_c 24, r_c 8 -> C = 0.5 at i = 20 and 28.
    c = tract.Constriction(24, 0.0, 8, 1.0, 1.0)
    cc = tract.superposition(c, np.ones(44))
    assert cc[19] == pytest.approx(0.5) and cc[27] == pytest.approx(0.5)
    # s_c > 1 puts more of the range toward the glottis.
    c = tract.Constriction(24, 0.0, 8, 3.0, 1.0)
    cc = tract.superposition(c, np.ones(44))
    assert cc[17] == pytest.approx(0.5) and cc[25] == pytest.approx(0.5)


def _tl_resonances(areas_cm2: np.ndarray, length_m: float) -> list[float]:
    """Rigid-walled, lossless chain matrices with the lips' radiation load: U_lips / U_glottis."""
    from scipy.signal import find_peaks

    rho, c = sim.RHO, sim.C
    f = np.arange(100.0, 4000.0, 2.0)
    h = []
    for fk in f:
        k, w = 2 * math.pi * fk / c, 2 * math.pi * fk
        m = np.eye(2, dtype=complex)
        for a in areas_cm2 * 1e-4:
            z = rho * c / a
            ck, sk = math.cos(k * length_m), math.sin(k * length_m)
            m = m @ np.array([[ck, 1j * z * sk], [1j * sk / z, ck]])
        al = areas_cm2[-1] * 1e-4
        rr = 128 * rho * c / (9 * math.pi**2 * al)
        lr = 8 * rho / (3 * math.pi * math.sqrt(math.pi * al))
        zr = 1j * w * lr * rr / (rr + 1j * w * lr)
        h.append(1 / abs(m[1, 0] * zr + m[1, 1]))
    pk, _ = find_peaks(20 * np.log10(h), prominence=3)
    return [float(f[p]) for p in pk[:3]]


@pytest.mark.parametrize("vowel", ["ɑ", "æ"])
def test_the_airway_rings_where_its_area_function_says(vowel, monkeypatch):
    monkeypatch.setattr(sim, "WALL_MASS", 1e12)  # rigid, as the chain matrices
    v = speech.MALE.voice
    a = tract.area_cm2(v.tract, *tract.VOWEL_Q[vowel])
    f, h = sim.response(v, a, seconds=0.4)
    got = sim.resonances(f, h)
    want = _tl_resonances(a, v.tract.section_m)
    for g, w in zip(got, want, strict=True):
        assert g == pytest.approx(w, rel=0.03)


@pytest.mark.parametrize(
    "text",
    ["h:0.08 i:0.2 d:0.06", "m ˈɑ m ə"],  # a closure under full breath; an opening velum
)
def test_closures_and_the_velum_stay_finite(text):
    r = speech.say(speech.MALE, text)
    assert np.all(np.isfinite(r["radiated"]))
    assert np.max(np.abs(r["radiated"])) < 5.0  # Pa at 1 m: no blow-up


def test_a_word_final_release_is_not_a_snap():
    # 2026-11-29, the user: the words ended in snaps (+19 dB over the vowel).
    r = speech.say(speech.MALE, "h:0.08 ɑ:0.25 d:0.06")
    x, fs = r["audio48"], 48_000
    (_, a, b), (_, _, db) = r["plan"].intervals[1], r["plan"].intervals[2]
    vowel = np.max(np.abs(x[int((a + 0.05) * fs) : int((b - 0.03) * fs)]))
    burst = np.max(np.abs(x[int(db * fs) : int((db + 0.1) * fs)]))
    assert 20 * np.log10(burst / vowel) < 0.0


def test_the_folds_phonate_and_f0_rises_with_tension():
    for sp in (speech.MALE, speech.FEMALE):
        q, f0 = speech.f0_table(sp)
        assert np.all(np.isfinite(f0))
        assert np.all(np.diff(f0) > 0)
        qq = speech.q_for_f0(sp, np.array([sp.f0_hz]))
        assert 0.4 < qq[0] < 2.0


# --- singing (varimu/voice/singing.py) --------------------------------------------------


def _two_notes(technique, a=60, b=62):
    from varimu.voice import singing

    singer = singing.Singer(speech.MALE)
    return singing.perform(singer, [singing.Note(a, 2), singing.Note(b, 2)], 60.0, technique)


def test_legato_overshoots_and_prepares_like_saitous_singers():
    p = _two_notes("straight")  # no vibrato, so the transition is readable
    t, c = p.t, p.cents
    on = p.onsets_s[1]
    after = c[(t > on) & (t < on + 0.3)]
    before = c[(t > on - 0.15) & (t < on)]
    # ~13 % of the 200-cent step past the new note (zeta 0.5422), give or take the jitter
    assert 6200 + 15 < after.max() < 6200 + 45
    assert before.min() < 6000 - 5  # the preparation dips away first


def test_portamento_slides_at_the_measured_rate():
    from varimu.voice import singing

    p = _two_notes("portamento", 60, 67)
    t, c = p.t, p.cents
    on = p.onsets_s[1]
    near = (t > on - 0.5) & (t < on + 0.5)
    moving = near & (c > 6100) & (c < 6600)  # clear of the held notes' vibrato (+-45 c)
    dur = (t[moving].max() - t[moving].min()) * 700 / 500  # the whole 700-cent slide
    assert singing.PORTAMENTO_MIN_S * 0.7 < dur < singing.PORTAMENTO_MAX_S


def test_the_glottis_does_what_each_technique_says():
    from varimu.voice import singing

    on = 2.0 + singing.LEAD_S
    k = int(round(on * sim.CONTROL_HZ))
    assert _two_notes("glottal").rest_cm2[k] < 0  # pressed: a glottal stop
    assert _two_notes("aspirated").rest_cm2[k] > speech.MALE.rest_cm2  # opened: an [h]
    assert _two_notes("legato").rest_cm2[k] == pytest.approx(speech.MALE.rest_cm2)
    st = _two_notes("staccato")
    assert st.rest_cm2[int(round((singing.LEAD_S + 1.5) * sim.CONTROL_HZ))] < 0  # the gap


def test_tension_inverts_the_measured_grid(monkeypatch):
    from varimu.voice import singing

    q = np.asarray(singing.GRID_Q)
    grid = np.stack([100 * q**0.8 * (pa / 1000) ** 0.1 for pa in singing.GRID_PA], axis=1)
    grid[-1, 0] = 50.0  # a fold past its range: must be ignored
    monkeypatch.setattr(singing, "f0_grid", lambda sp, workers=1: grid)
    got = singing.q_for(speech.MALE, np.array([100.0, 200.0]), np.array([1000.0, 1000.0]))
    assert got == pytest.approx([1.0, 2.0 ** (1 / 0.8)], rel=1e-6)


def test_a_note_is_sung_on_the_least_changed_shade_that_holds_it(monkeypatch):
    from varimu.voice import singing

    grid = np.arange(5700.0, 7601.0, 10.0)
    held = np.ones((len(singing.SHADES), grid.size), dtype=bool)
    held[0, (grid > 6150) & (grid < 6330)] = False  # plain /a/ can't hold D4
    held[1, (grid > 6150) & (grid < 6330)] = False  # nor can the first shade
    smap = {
        "grid": grid.tolist(),
        "shades": [list(x) for x in singing.SHADES],
        "held": held.tolist(),
    }
    monkeypatch.setattr(singing, "stability_map", lambda sp, vowel="ɑ", workers=1: smap)
    q0 = tract.VOWEL_Q["ɑ"]
    got = singing.tuned_vowels(speech.FEMALE, [60, 62])
    assert got[0] == pytest.approx(q0)  # held: unchanged
    d = (got[1][0] - q0[0], got[1][1] - q0[1])
    assert d != (0.0, 0.0) and d != tuple(singing.SHADES[1])
    assert d[0] ** 2 + d[1] ** 2 == pytest.approx(0.75**2)  # the smallest change that holds
