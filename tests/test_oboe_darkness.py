"""The oboe's darkness probes (scripts/oboe_darkness.py, docs/fable/OBOE_DARKNESS_FINDINGS.md): the
readers, and the two findings a later session builds on (a note holds when its embouchure settles
after the attack, and is darker there; one lever alone doesn't get there from the cell)."""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import oboe_darkness as dk  # noqa: E402

from varimu.woodwind import air  # noqa: E402
from varimu.woodwind import oboe as ob  # noqa: E402


def test_ramp_holds_its_ends():
    f = dk.ramp(int(2.0 * dk.FS), 0.5, 1.5, 3.0)
    assert f[0] == 1.0 and f[int(0.4 * dk.FS)] == 1.0
    assert math.isclose(f[int(1.0 * dk.FS)], math.sqrt(3.0), rel_tol=1e-4)  # geometric
    assert math.isclose(f[-1], 3.0)


def test_band_shares_reads_a_known_spectrum():
    fs, f0 = 48000.0, 400.0
    t = np.arange(int(0.6 * fs)) / fs
    # amplitudes per harmonic (the first four present: the reader finds f0 on them)
    amp = {1: 1.0, 2: 0.5, 3: 0.3, 4: 0.2, 5: 0.1, 12: 0.01}
    x = sum(a * np.sin(2 * math.pi * k * f0 * t) for k, a in amp.items())
    total = sum(a * a for a in amp.values())

    def share(ks):
        return 10 * math.log10(sum(amp[k] ** 2 for k in ks) / total)

    b = dk.band_shares(x, fs, f0)
    assert abs(b["top"] - share([12])) < 0.5  # 4.8 kHz
    assert abs(b["4000-6000"] - share([12])) < 0.5
    assert abs(b["1500-2500"] - share([4, 5])) < 0.5  # 1.6 and 2 kHz
    assert abs(b["0-700"] - share([1])) < 0.5


def test_the_paths_and_states_name_real_controls():
    assert set(dk.PATHS) >= {"pinch", "tighten", "tighten_damp", "reed3k"}
    for note, states in dk.SETTLED.items():
        assert ob.midi_of(note)
        assert all(len(x) == 4 and min(x) > 0 for x in states)


def test_a_note_settled_after_its_attack_holds_and_is_darker():
    """E5, tongued on today's mf cell, then the slit closed to 2/3 and the lips' damping doubled
    once it sounds (the findings' experiment 4): a steady note in tune, 10 dB or more darker on
    top, a few dB quieter."""
    pytest.importorskip("circuitsim")
    from varimu.woodwind import oboe_design as od

    geo = od.main_oboe()
    m = ob.midi_of("E5")
    today = dk._body(*dk._settled_run(geo, m, (1.0, 1.0, 1.0, 1.0)), m)
    state = dk.SETTLED["E5"][0]
    settled = dk._body(*dk._settled_run(geo, m, state), m)
    assert today["speaks"] and settled["speaks"]
    assert settled["periodic"] > 1.3 and settled["cents_sd"] < 4
    assert abs(settled["cents"]) < 20
    assert settled["top_db"] < today["top_db"] - 10
    assert -6.0 < settled["level_db"] - today["level_db"] < -1.0
    assert settled["swing"] < today["swing"]  # nearer the closing pressure than the cell


def test_frames_reads_the_reed_and_the_pitch():
    pytest.importorskip("circuitsim")
    from varimu.woodwind import oboe_design as od

    geo = od.main_oboe()
    m = ob.midi_of("G4")
    ctl = dk.held_ctl(geo, m, 1.2)
    out = od.simulate(geo, ctl)
    body = [f for f in dk.frames(out, ctl, m) if 0.6 < f["t_s"] < 1.0]
    assert body and not any(f.get("silent") for f in body)
    assert all(abs(f["cents"]) < 30 for f in body)
    assert all(0.05 < f["shut"] < 0.25 for f in body)  # a beating reed, shut ~13 % of the period
    assert all(f["swing"] > 1.0 for f in body)
    assert abs(air.hz(m) - 392.0) < 0.1
