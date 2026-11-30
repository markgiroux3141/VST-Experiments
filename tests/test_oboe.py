"""The oboe on Plitnik & Strong's measured Strasser oboe (varimu/woodwind/oboe.py) and the
double reed (varimu/woodwind/double_reed.py)."""

from __future__ import annotations

import math

import numpy as np
import pytest

from varimu.woodwind import double_reed as dr
from varimu.woodwind import oboe as ob

# Each note's highest open tone hole (Table IV's numbers; "16p" the half-hole's
# perforation), octave keys aside: the ladder the keywork was inferred from.
FIRST_OPEN = {
    "A#3": None, "B3": 1, "C4": 2, "C#4": 3, "D4": 4, "D#4": 5, "E4": 6, "F4": 7,
    "F#4": 8, "G4": 10, "G#4": 11, "A4": 12, "A#4": 13, "B4": 14, "C5": 15,
    "C#5": "16p", "D5": "16p", "D#5": "16p",
}  # fmt: skip


def _rank(h) -> float:
    return 16.5 if h == "16p" else float(h)


def test_the_tables_are_the_papers():
    assert [r[0] for r in ob.P_S_HOLES] == list(range(1, 21))
    xs = [r[3] for r in ob.P_S_HOLES]
    assert xs == sorted(xs)
    assert ob.P_S_HOLES[0][3:6] == (9.72, 1.1, 0.6)
    assert ob.P_S_HOLES[15][1] == "cap-hole" and ob.P_S_HOLES[15][9] == 0.10
    assert ob.P_S_HOLES[-1][3:6] == (57.02, 0.26, 0.70)
    # every row's length is its distances' difference but the second bell row's (7.53 for
    # 3.53: a misprint); the profile takes the distances
    ends = [0.0] + [j[4] for j in ob.JOINTS]
    spans = [b - a for a, b in zip(ends[:-1], ends[1:], strict=True)]
    lengths = [j[1] for j in ob.JOINTS]
    assert [round(x, 2) for x in spans] == [7.32, 3.53, 23.83, 23.17, 4.68]
    assert [ln for ln, sp in zip(lengths, spans, strict=True) if abs(ln - sp) > 0.01] == [7.53]


def test_the_bore_runs_reed_tip_to_bell():
    xs, rs = ob.bore_profile()
    n = len(ob.CHANNEL_MM)
    # the reed's channel (Almeida et al. Fig. 14): 28 mm, 2.6 mm^2 at the tip
    assert xs[0] == 0.0 and xs[n - 1] == pytest.approx(0.028)
    assert math.pi * rs[0] ** 2 == pytest.approx(2.6e-6)
    # then the staple from its 4.15 mm^2 top, the whole 28 mm + 62.53 cm long
    assert rs[n] == pytest.approx(1.15e-3) and xs[-1] == pytest.approx(0.6534, abs=2e-4)
    assert rs[-1] == pytest.approx(18.2e-3)
    # the staple's 4.7 mm end steps down onto the upper joint's 4.0 mm top
    assert rs[n + 1] == pytest.approx(2.35e-3) and rs[n + 2] == pytest.approx(2.0e-3)
    assert xs[n + 2] - xs[n + 1] < 1e-3
    assert ob.HOLE_X[0] == pytest.approx(ob.STAPLE_AT_M + (62.53 - 9.72) / 100)
    # the bell's flare: 7.32 cm from 19.0 to 36.4 mm across
    assert xs[-1] - xs[-2] == pytest.approx(0.0732, abs=2e-4)


@pytest.mark.parametrize("name", sorted(FIRST_OPEN))
def test_each_fingering_opens_its_hole_first(name):
    vents = {19, 20}
    opened = [h for h in ob.open_holes(ob.midi_of(name)) if h not in vents]
    top = max(opened, key=_rank) if opened else None
    assert top == FIRST_OPEN[name]


def test_the_conservatoire_interlocks():
    def opened(name):
        return set(ob.open_holes(ob.midi_of(name)))

    assert {13, 15}.isdisjoint(opened("F#4"))  # R1 down, L2 and L3 hold both vents shut
    assert 13 in opened("A#4") and 15 not in opened("A#4")  # L3 up: the Bb vent
    assert {13, 15} <= opened("C5")  # L2 and L3 up: both
    assert {13, 15}.isdisjoint(opened("B4"))  # R1 up: neither
    assert 9 not in opened("C5") and 9 in opened("B4")  # Plitnik & Strong's hole 9


def test_the_half_hole():
    assert "16p" in ob.open_holes(ob.midi_of("D5")) and 16 not in ob.open_holes(ob.midi_of("D5"))
    assert {16, "16p"}.isdisjoint(ob.open_holes(ob.midi_of("D4")))
    c_sharp5 = ob.open_holes(ob.midi_of("C#5"))
    assert "16p" in c_sharp5 and 16 not in c_sharp5
    assert 19 in ob.open_holes(ob.midi_of("E5")) and 20 in ob.open_holes(ob.midi_of("A5"))


def test_the_breath_is_ob1s():
    # Table A5, Bb3 mf: 40 up, 38 down (cm H2O)
    assert ob.breath_pa(ob.midi_of("A#3"), 2 / 3) == pytest.approx(39 * ob.CM_H2O_PA)
    assert ob.breath_pa(ob.midi_of("A#3"), 0.0) == pytest.approx(39 * ob.CM_H2O_PA)
    lo, hi = ob.breath_pa(ob.midi_of("D5"), 0.0), ob.breath_pa(ob.midi_of("D5"), 1.0)
    assert lo < ob.breath_pa(ob.midi_of("D5"), 0.5) < hi


def test_the_reeds_flow_law_holds_in_the_engine():
    """Below threshold the reed sits still: the mouth-to-staple drop is Bernoulli through
    the slit less the staple's recovery (Almeida et al. 2007, eqs. 15-17)."""
    geo = ob.Geometry(reed_volume_m3=0.0756e-6, reed_hz=1650.0)
    out = ob.blow(geo, ob.midi_of("D4"), seconds=0.4, mouth_pa=1000.0)
    i = slice(int(0.3 * dr.FS_SIM), int(0.4 * dr.FS_SIM))
    q, p0, s = out["flow"][i].mean(), out["mouthpiece"][i].mean(), out["reed"][i].mean()
    pm = 1000.0
    drop = 0.5 * dr.RHO * q * q * (1 / s**2 - dr.C_P / dr.S_C_M2**2)
    assert pm - p0 == pytest.approx(drop, rel=0.02)
    assert s < geo.reed().s0_m2  # the drop at the constriction closes it a little


@pytest.mark.parametrize(
    ("name", "reed_hz", "p_m_pa"),
    [("A#3", 2306.0, 11e3), ("D4", 1651.0, 13e3), ("A4", 2726.0, 13e3), ("D5", 3807.0, 13e3)],
)
def test_notes_speak_in_their_own_register(name, reed_hz, p_m_pa):
    """Tongued from silence at mf with the slot's embouchure (cache/woodwind/
    oboe_slots_tuned_*.json, 2026-11-29) and Fuks & Sundberg's attack: the fundamental, not
    the octave, and periodic (with the clarinet's reed and no attack the low notes jumped up
    or stayed silent; Bb3 and B3 once warbled)."""
    geo = ob.Geometry(reed_volume_m3=0.0756e-6, reed_hz=reed_hz, p_m_pa=p_m_pa)
    m = ob.midi_of(name)
    f = ob.played_hz(geo, m)
    assert np.isfinite(f)
    assert abs(1200 * math.log2(f / ob.hz(m))) < 120
