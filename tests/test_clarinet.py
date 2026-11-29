"""The Bb clarinet on the Y250's measured geometry (varimu/woodwind/clarinet.py)."""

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


def test_the_table_has_the_papers_24_holes():
    assert [r[0] for r in cl.Y250_HOLES] == list(range(24, 0, -1))
    xs = [r[1] for r in cl.Y250_HOLES]
    assert xs == sorted(xs)
    assert cl.Y250_HOLES[0] == (24, 156.50, 1.50, 7.53, 12.50)
    assert cl.Y250_HOLES[-1] == (1, 544.10, 5.71, 8.40, 4.46)


@pytest.mark.parametrize("written", sorted(TABLE_2))
def test_the_keywork_opens_what_table_2_lists_first(written):
    lattice = set(cl.open_holes(W(written))) - {24}
    expect = TABLE_2[written]
    # the topmost open holes: a listed pair both open, nothing open above them
    assert (max(lattice) if lattice else None) == (max(expect) if expect else None)
    assert set(expect) <= lattice
    clarion = cl.midi_of(written) >= cl.midi_of("B4")
    assert (24 in cl.open_holes(W(written))) == clarion


def test_the_chromatic_notes_open_one_closed_pad_each():
    pads = {"F#3": 2, "G#3": 4, "B3": 7, "C#4": 10, "D#4": 12, "F#4": 17}
    for written, pad in pads.items():
        assert pad in cl.open_holes(W(written))
    assert {20, 21, 24} <= set(cl.open_holes(W("A#4")))  # the throat Bb: A key + register


def test_the_range_ends_where_the_model_speaks():
    assert min(cl.NOTES) == W("E3") and max(cl.NOTES) == W("A#5")
    assert cl.fingering(W("B5")) is None


def test_the_register_key_overblows_to_the_twelfth():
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
