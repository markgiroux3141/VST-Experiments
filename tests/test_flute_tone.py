"""The discovery session's tone measures on signals whose answer is known
(varimu/woodwind/flute_tone.py; docs/fable/FLUTE_TONE_FABLE.md)."""

from __future__ import annotations

import numpy as np
import pytest

from varimu.woodwind import flute_lab as jetx
from varimu.woodwind import flute_tone as tone
from varimu.woodwind import jet

FS = tone.FS
H_DB = (0.0, -10.0, -20.0, -30.0, -40.0, -50.0)


def _tone(
    f0: float,
    seconds: float,
    vib_c: float = 0.0,
    am3: float = 0.0,
    sub_db: float | None = None,
    seed: int = 3,
) -> np.ndarray:
    """Harmonics at H_DB with a 5.5 Hz vibrato of ``vib_c`` cents rms; the 3rd harmonic's
    amplitude swinging by ``am3`` with it; a half-harmonic at ``sub_db`` re h1."""
    t = np.arange(int(seconds * FS)) / FS
    vib = np.sin(2 * np.pi * 5.5 * t)
    cents = vib_c * np.sqrt(2) * vib
    phase = 2 * np.pi * np.cumsum(f0 * 2 ** (cents / 1200)) / FS
    x = np.zeros_like(t)
    for k, db in enumerate(H_DB, start=1):
        a = 10 ** (db / 20) * (1 + (am3 * vib if k == 3 else 0.0))
        x += a * np.sin(k * phase)
    if sub_db is not None:
        x += 10 ** (sub_db / 20) * np.sin(0.5 * phase)
    x += 1e-5 * np.random.default_rng(seed).standard_normal(t.size)
    return x


def test_the_harmonics_of_a_known_tone_come_back():
    notes = tone.by_note(tone.frames(_tone(440.0, 1.5)))
    assert list(notes) == [69]
    d = notes[69]
    assert np.allclose(d["h_db"][:6], H_DB, atol=0.5)
    assert d["t1"] == pytest.approx(1 / (1 + 0.1 + 0.01 + 0.001 + 1e-4 + 1e-5), rel=0.02)
    # h5 and up re h2-h4: -40 dB and -50 dB against -10, -20, -30.
    assert d["upper_re_body_db"] == pytest.approx(-29.6, abs=0.7)
    assert d["noise_total_db"] < -50  # the measure's own floor (window side lobes)


def test_a_vibrato_is_read_in_pitch_and_per_harmonic():
    d = tone.by_note(tone.frames(_tone(587.33, 2.5, vib_c=6.0, am3=0.4)))[74]
    assert d["vib_c"] == pytest.approx(6.0, rel=0.25)
    assert d["vib_hz"] == pytest.approx(5.5, abs=0.4)
    # An index of 0.4 is ~6.1 x 0.4 dB rms on h3 alone; h1 stays put.
    assert d["vib_h_db"][2] == pytest.approx(2.5, rel=0.3)
    assert d["vib_h_db"][0] < 0.3
    assert d["bright_per_c"] > 0  # the upper harmonics rise with the pitch


def test_a_note_at_known_times_shows_the_octave_below():
    clean = _tone(880.0, 1.0)
    low = _tone(880.0, 1.0, sub_db=-12.0)
    a = tone.note(tone.stft(clean), 0.0, 1.0, 880.0)
    b = tone.note(tone.stft(low), 0.0, 1.0, 880.0)
    assert a["sub_db"] < -55
    assert b["sub_half_db"] == pytest.approx(-12.0, abs=1.0)
    assert tone.note(tone.stft(clean), 0.0, 0.1, 880.0) is None  # too short for a frame


def test_jet_constants_come_back_after_an_experiment():
    before = (jet.ALPHA_I_H, jet.DELTA_D_SCALE)
    with jetx.consts(ALPHA_I_H=0.4, DELTA_D_SCALE=1.0):
        assert (jet.ALPHA_I_H, jet.DELTA_D_SCALE) == (0.4, 1.0)
    assert (jet.ALPHA_I_H, jet.DELTA_D_SCALE) == before


@pytest.mark.parametrize("midi", [67, 74, 81])  # G4, D5, A5
def test_the_player_s_loud_dynamic_is_brighter_than_its_soft_one(midi):
    """The guard against the old fault (FLUTE_TONE_FABLE.md "The answer": soft notes were the
    harshest): on the main flute, the player's dynamic (the jet's drive, flute_player.Drive, the
    coverage holding the pitch) at +4 dB measures brighter above 3 kHz than at -4 dB. (With the
    dynamic on breath and lips together, before the drive, A5's soft end was 6.7 dB brighter.)"""
    from varimu.woodwind import flute as fl
    from varimu.woodwind import flute_player as fp

    main = fl.main_flute()
    cells = jetx.main_cells()
    drive = fp.Drive(main.drive)
    p0 = fp.note_scales(midi, 0.0, fp.Cells(cells).breath(midi))[0]
    bright = {}
    for d in (-4.0, 4.0):
        x, k = drive.at(midi, d)
        cell = {**cells[midi], "p": p0, "window_r": cells[midi]["window_r"] * (1 + k)}
        r = jetx.inside(jetx.held(midi, cell, turb=main.turb, drive=x))
        assert abs(r["cents"]) < 60  # on its note
        bright[d] = r["above_3k_db"]
    assert bright[4.0] > bright[-4.0]
