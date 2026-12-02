"""The flute (varimu/woodwind/flute.py, jet.py; docs/FLUTE_PLAN.md)."""

from __future__ import annotations

import importlib.util
import math
from pathlib import Path

import numpy as np
import pytest

from varimu.woodwind import flute as fl
from varimu.woodwind import jet
from varimu.woodwind.air import FS_SIM, hz

ROOT = Path(__file__).resolve().parents[1]
UNSW = ROOT / "cache" / "woodwind" / "sources" / "flute" / "unsw_impedance" / "csv"


def test_every_note_s_controls_make_dickens_s_holes():
    table = fl._control_table()
    for name, string in fl.DICKENS_STRINGS.items():
        if name == "E6_nosplit":  # a flute without the split E (ours has it)
            continue
        got = "".join("O" if h else "X" for h in fl.holes_from_controls(table[name]))
        assert got == string, name


def test_the_chart_covers_c4_to_f_sharp_7():
    assert sorted(fl.CHART) == list(range(60, 103))
    assert all(fl.fingering(m) is not None for m in fl.CHART)


def test_the_air_s_sound_speed():
    # Cramer 1993: dry air at 20 C, 343.2-343.4 m/s; the played flute's warm, humid air faster.
    assert abs(jet.speed_of_sound(20.0, 0.0, 0.0004) - 343.3) < 0.3
    c_played, _ = jet.PLAYED.at(np.array([0.0, 0.6]))
    assert c_played[0] > c_played[1] > 343.5


@pytest.mark.skipif(not UNSW.exists(), reason="UNSW's measured impedance not downloaded")
def test_the_tube_s_minima_match_the_measured_flute():
    """The passive tube against UNSW's measured C-foot impedance: with the bench head's stub
    fitted (3.5 mm) the first and second minima within a few cents on average, ~10 c apart."""
    spec = importlib.util.spec_from_file_location(
        "ic", ROOT / "scripts" / "flute_impedance_check.py"
    )
    ic = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ic)
    res = ic.compare(3.9, 3.5)
    c = np.array(
        [[p[2] for p in r["pairs"][:2]] for r in res["rows"].values() if len(r["pairs"]) > 1]
    )
    c = np.where(np.abs(c) > 150, np.nan, c)  # a minimum paired across a gap
    assert np.nanmean(np.abs(np.nanmean(c, axis=0))) < 6.0
    assert np.all(np.nanstd(c, axis=0) < 12.0)


def test_the_time_domain_tube_admits_as_the_frequency_domain_one():
    flute = fl.pearl_pf661()
    midi = 62
    emb = fl.median_embouchure(midi)
    n = int(0.4 * FS_SIM)
    ctl = fl.held_note(midi, 0.4, emb)
    ctl.mouth_pa[:] = 0.0
    d = np.zeros(n)
    d[10] = 100.0
    out = jet.simulate(flute, ctl, drive_pa=d)
    f = np.fft.rfftfreq(n, 1 / FS_SIM)
    y_td = -np.fft.rfft(out["u_window"]) / np.fft.rfft(d)
    saved = jet.EMB_G_PER_HZ
    jet.EMB_G_PER_HZ = 0.0  # the time domain has no shunt
    try:
        lifts = fl.lifts_of(fl.holes_of(fl.DICKENS_STRINGS[fl.CHART[midi][0]]), flute)
        z = jet.input_impedance(
            flute, f[1:4000], lifts[None], jet.PLAYED, emb.window_r_m, emb.face
        )[0]
    finally:
        jet.EMB_G_PER_HZ = saved
    for fm in jet.minima_hz(f[1:4000], z)[:4]:
        lo, hi = np.searchsorted(f, fm * 0.97), np.searchsorted(f, fm * 1.03)
        k = lo + int(np.argmax(np.abs(y_td[lo:hi])))
        want = 1 / np.min(np.abs(z[lo - 1 : hi - 1]))
        assert abs(abs(y_td[k]) / want - 1) < 0.2
        assert abs(1200 * math.log2(f[k] / fm)) < 30.0


def test_g4_speaks_in_its_first_register():
    flute = fl.pearl_pf661()
    x = jet.simulate(flute, fl.held_note(67, 0.4))["radiated"][int(0.25 * FS_SIM) :]
    f = fl.sounding_hz(x, FS_SIM)
    assert abs(1200 * math.log2(f / hz(67))) < 30.0
    assert np.sqrt(np.mean(x**2)) > 5e-3


def test_a5_speaks_on_a4_s_fingering_an_octave_up():
    flute = fl.pearl_pf661()
    x = jet.simulate(flute, fl.held_note(81, 0.4))["radiated"][int(0.25 * FS_SIM) :]
    assert abs(1200 * math.log2(fl.sounding_hz(x, FS_SIM) / hz(81))) < 30.0


def test_the_edge_average_is_the_history_s_mean():
    # jet._cum_at integrates the history's linear interpolation exactly: the mean over a span
    # of a ramp is its value at the span's centre.
    hist = np.arange(20, dtype=float) * 0.5
    cum = np.concatenate([[0.0], np.cumsum(0.5 * (hist[1:] + hist[:-1]))])
    a, b = 3.3, 9.7
    mean = (jet._cum_at(hist, cum, b) - jet._cum_at(hist, cum, a)) / (b - a)
    assert abs(mean - 0.5 * (a + b) / 2) < 1e-12


def test_c4_speaks_without_jitter_with_the_edge_s_averaging():
    """FL1: with the jet's deflection averaged over its interaction length and no convection
    jitter, C4 speaks on its first resonance (without the averaging it goes aeolian)."""
    saved = (jet.TAU_JITTER, jet.EDGE_AVERAGE)
    jet.TAU_JITTER, jet.EDGE_AVERAGE = 0.0, 1.0
    try:
        x = jet.simulate(fl.pearl_pf661(), fl.held_note(60, 0.45))["radiated"]
    finally:
        jet.TAU_JITTER, jet.EDGE_AVERAGE = saved
    f = fl.sounding_hz(x[int(0.3 * FS_SIM) :], FS_SIM)
    assert abs(1200 * math.log2(f / hz(60))) < 30.0
