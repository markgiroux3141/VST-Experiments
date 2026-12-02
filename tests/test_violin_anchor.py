"""The radiation's anchor (docs/VIOLIN_PLAN.md "Soft playing", "The anchor"): the CNSM scales'
dynamic from the motion capture's bowing, the radiation fitted through each note's own bridge
force, and the band measures that compare held notes with a recording."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

from varimu.violin import body_fit as bf
from varimu.violin import cnsm

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def test_the_bowing_geometry_finds_the_contact_and_the_bows_speed(monkeypatch) -> None:
    """Synthetic markers: the string from the bridge (x = 0) to the nut (x = 330 mm), the hair
    crossing it 30 mm from the bridge, 8 mm above, sliding along itself at 0.3 m/s."""
    t = np.arange(240) / 120.0
    n = t.size

    def rep(p):
        return np.tile(np.asarray(p, float), (n, 1))

    s = 300.0 * t  # mm along the hair from the frog marker's start
    m = {
        "GstringBridge": rep([0, -5, 0]),
        "AstringBridge": rep([0, 5, 0]),
        "GstringNut": rep([330, -5, 0]),
        "AstringNut": rep([330, 5, 0]),
        "HairFrog": np.column_stack([np.full(n, 30.0), -400 + s, np.full(n, 8.0)]),
        "HairTip": np.column_stack([np.full(n, 30.0), 250 + s, np.full(n, 8.0)]),
    }
    monkeypatch.setattr(cnsm, "markers", lambda folder: (t, m))
    b = cnsm.bowing("x")
    assert np.allclose(b["x_mm"], 30.0)
    assert np.allclose(b["length_mm"], 330.0)
    assert np.allclose(b["gap_mm"], 8.0)
    # the frog marker moves +300 mm/s along the hair: the contact moves -300 mm/s along it
    assert np.allclose(np.abs(b["v_mm_s"]), 300.0)


def test_beta_is_relative_to_the_vibrating_length() -> None:
    """As Schoonderwaldt's (his 0.03 = 7 mm on a stopped fourth): first position, the highest
    open string at or below the note."""
    import violin_anchor as va

    lv = va._vib_length_mm(np.array([69.0, 74.0, 55.0, 91.0]), 328.0)
    assert lv[0] == pytest.approx(328.0)
    assert lv[1] == pytest.approx(328.0 * 2 ** (-5 / 12))
    assert lv[2] == pytest.approx(328.0)
    assert lv[3] == pytest.approx(328.0 * 2 ** (-15 / 12))  # G6 on the E string


def test_band_levels_are_referenced_to_energy_not_to_empty_bands() -> None:
    """A held note's line spectrum: a tone at 600 Hz and one 20 dB down at 5 kHz read -20 dB
    whatever the valleys between them (a mean of band dB would sink with them)."""
    import violin_anchor as va

    fs = 48_000.0
    t = np.arange(int(2 * fs)) / fs
    x = np.sin(2 * np.pi * 600 * t) + 0.1 * np.sin(2 * np.pi * 5000 * t)
    th = va.thirds_re_energy(x, fs)
    assert th[5000] == pytest.approx(-20.0, abs=0.3)
    assert th[8000] < -60


def test_the_fit_weights_each_note_by_its_own_bridge_force() -> None:
    """With PER_NOTE a note's harmonics take its measured dB re 1 / n; a note with 0 dB
    everywhere is the plain sawtooth, and a note's measured rolloff lowers its top."""
    import violin_radiation_fit as rf

    try:
        rf.PER_NOTE, rf.ROUNDING = None, None
        f0, w0 = rf._harmonics([60])
        rf.PER_NOTE = {60: np.zeros(4)}
        f1, w1 = rf._harmonics([60])
        assert np.allclose(f0, f1) and np.allclose(w0, w1)
        rf.PER_NOTE = {60: -np.arange(f0.size, dtype=float)}
        _, w2 = rf._harmonics([60])
        assert np.allclose(10 * np.log10(w2 / w0), -np.arange(f0.size))
    finally:
        rf.PER_NOTE, rf.ROUNDING = None, None


def test_the_radiation_is_anchored_at_the_scales_dynamic() -> None:
    """The law in config/violin/radiation/ was fitted through each note's bridge force at f,
    the CNSM scales' dynamic (the mocap's v / beta, Schoonderwaldt's f), and says so."""
    import violin_radiation_fit as rf

    rec = json.loads((bf.RADIATION / "stoppani.json").read_text())
    assert rec["velocity"] == pytest.approx(rf.ANCHOR_VELOCITY) == pytest.approx(0.7)
    assert rec["rounding"] == "per-note"
    assert "velocity 0.7" in rec["source"] and "each note's own" in rec["source"]
