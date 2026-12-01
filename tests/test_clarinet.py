"""The Bb clarinet (varimu/woodwind/clarinet.py): the measured Y250 it is built on (its
paper's tables, under the ``measured`` fixture) and the clarinet, its designed vents."""

from __future__ import annotations

import math

import numpy as np
import pytest

from varimu.woodwind import air
from varimu.woodwind import clarinet as cl
from varimu.woodwind import reference as ref

# Moers & Kergomard 2011, Table 2: written note -> the first opened hole(s); the clarion
# repeats the chalumeau a twelfth up with the register hole (24) open.
TABLE_2 = {
    "E3": (), "F3": (1,), "G3": (3,), "A3": (5,), "A#3": (6,), "C4": (8, 9), "D4": (11,),
    "E4": (14, 15), "F4": (16,), "G4": (18, 19), "G#4": (20,), "A4": (21,),
    "B4": (), "C5": (1,), "D5": (3,), "E5": (5,), "F5": (6,), "G5": (8, 9), "A5": (11,),
}  # fmt: skip


def W(name: str) -> int:  # noqa: N802
    return cl.midi_of(name) - cl.WRITTEN_SHIFT


@pytest.fixture
def measured():
    """The measured Y250 (its holes, keys and chart), then the clarinet again."""
    cl.use_vents("y250", "open")
    yield
    cl.use_vents("designed", "rh_down")


def test_the_table_has_the_papers_24_holes():
    assert [r[0] for r in cl.Y250_HOLES] == list(range(24, 0, -1))
    xs = [r[1] for r in cl.Y250_HOLES]
    assert xs == sorted(xs)
    assert cl.Y250_HOLES[0] == (24, 156.50, 1.50, 7.53, 12.50)
    assert cl.Y250_HOLES[-1] == (1, 544.10, 5.71, 8.40, 4.46)


@pytest.mark.parametrize("written", sorted(TABLE_2))
def test_the_keywork_opens_what_table_2_lists_first(written, measured):
    lattice = set(cl.open_holes(W(written))) - {24}
    expect = TABLE_2[written]
    # the topmost open holes: a listed pair both open, nothing open above them
    assert (max(lattice) if lattice else None) == (max(expect) if expect else None)
    assert set(expect) <= lattice
    clarion = cl.midi_of(written) >= cl.midi_of("B4")
    assert (24 in cl.open_holes(W(written))) == clarion


def test_the_chromatic_notes_open_one_closed_pad_each(measured):
    pads = {"F#3": 2, "G#3": 4, "B3": 7, "C#4": 10, "D#4": 12, "F#4": 17}
    for written, pad in pads.items():
        assert pad in cl.open_holes(W(written))
    assert {20, 21, 24} <= set(cl.open_holes(W("A#4")))  # the throat Bb: A key + register


def test_the_range_ends_where_the_model_speaks(measured):
    assert min(cl.NOTES) == W("E3") and max(cl.NOTES) == W("B5")
    assert cl.fingering(W("C6")) is None


def test_the_clarinet_reaches_written_c6():
    assert min(cl.NOTES) == W("E3") and max(cl.NOTES) == W("C6")


def test_the_register_key_overblows_to_the_twelfth(measured):
    geo = cl.Geometry(0.0279)
    f_low = cl.played_hz(geo, W("F3"))
    f_high = cl.played_hz(geo, W("C5"))
    twelfth = 1200 * math.log2(f_high / f_low)
    assert abs(twelfth - 1902) < 40  # a real clarinet's twelfths are a little wide


def test_the_bell_is_a_catenoid_to_a_30_mm_mouth():
    geo = cl.Geometry()
    assert math.isclose(geo.mouth_radius_m(), cl.BELL_MOUTH_R_M, rel_tol=1e-3)
    bore = geo.bore()
    x1 = cl.HOLES[-1][1] * 1e-3 - geo.mp_short_m
    assert math.isclose(float(bore.radius(np.array([x1]))[0]), 8.40e-3, rel_tol=1e-6)


def test_the_wall_losses_follow_sqrt_f():
    a0, ak = air.loss_terms()
    f = np.array([100.0, 300.0, 1000.0, 3000.0])
    corners = zip(ak, air.LOSS_CORNERS_HZ, strict=True)
    fit = a0 + sum(a * f * f / (f * f + fk * fk) for a, fk in corners)
    law = air.VISCOTHERMAL * np.sqrt(f) / air.LOSS_REF_RADIUS_M
    assert np.all(np.abs(fit / law - 1) < 0.06)


@pytest.mark.skipif(not ref.IOWA.exists(), reason="the Iowa MIS recordings aren't downloaded")
def test_the_iowa_scales_cut_into_their_notes():
    for octave, midis in ref.OCTAVES.items():
        notes = ref.notes("mf", octave)
        assert sorted(notes) == list(midis)
        for m, x in notes.items():
            t = ref.tone(x, 44100.0, air.hz(m))
            assert abs(1200 * math.log2(t.f0_hz / air.hz(m))) < 50


def test_the_designed_vents_follow_the_fingering():
    """docs/WOODWIND_PLAN.md, "Designing the register vent": the register key opens the lower
    vent with R1 down (B4-F#5), the upper one with R1 and the A key up (G5-C6), the throat vent
    with the A key down (A#4); B4-D5 a second lower vent too."""
    assert cl.VENTS == "designed" and cl.THROAT == "rh_down"
    try:
        assert len(cl.HOLES) == 27
        assert [r[1] for r in cl.HOLES] == sorted(r[1] for r in cl.HOLES)
        expect = {"A#4": [26], "B4": [24, 27], "D5": [24, 27], "D#5": [24], "F#5": [24],
                  "G5": [25], "A5": [25], "C6": [25]}  # fmt: skip
        for w, vents in expect.items():
            opened = cl.open_holes(cl.midi_of(w) - cl.WRITTEN_SHIFT)
            assert [v for v in (24, 25, 26, 27) if v in opened] == vents, w
        for w in ("E3", "A4", "F4"):
            opened = cl.open_holes(cl.midi_of(w) - cl.WRITTEN_SHIFT)
            assert not {24, 25, 26, 27} & set(opened), w
        # the keywork's per-sample heights agree with open_holes
        pressed = cl.fingering(cl.midi_of("G5") - cl.WRITTEN_SHIFT)[None, :]
        h = air.hole_heights(cl.KEYWORK, pressed)[0]
        nos = [r[0] for r in cl.HOLES]
        assert h[nos.index(25)] > 0 and h[nos.index(24)] == 0 and h[nos.index(26)] == 0
        assert h[nos.index(27)] == 0
        cl.use_vents("y250", "open")
        assert len(cl.HOLES) == 24 and cl.midi_of("C6") not in cl.CHART
    finally:
        cl.use_vents("designed", "rh_down")
    assert len(cl.HOLES) == 27 and cl.midi_of("C6") in cl.CHART


def test_the_throat_notes_keep_the_right_hand_down():
    """clarinet.THROAT "rh_down": written G4-A#4 with R1-R3 down open the same vents (the
    designed vents: R1 down doesn't open the lower vent on A#4, the A key blocks it)."""
    try:
        for w in cl.THROAT_NOTES:
            pressed = cl.fingering(cl.midi_of(w) - cl.WRITTEN_SHIFT)
            assert all(pressed[cl.CI[c]] for c in cl.RH_DOWN), w
        opened = cl.open_holes(cl.midi_of("A#4") - cl.WRITTEN_SHIFT)
        assert [v for v in (24, 25, 26, 27) if v in opened] == [26]
        cl.use_vents("y250", "open")
        assert not cl.fingering(cl.midi_of("G4") - cl.WRITTEN_SHIFT).any()
    finally:
        cl.use_vents("designed", "rh_down")
