"""The door lip adopted (docs/TRUMPET_PLAN.md "The door lip adopted"): the frozen tables, the
breath's mapping, the played-note checks."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from varimu.woodwind import trumpet as tr
from varimu.woodwind import trumpet_lab as lab
from varimu.woodwind import trumpet_tension as tension
from varimu.woodwind.brass import FS_SIM, hz

ROOT = Path(__file__).resolve().parents[1]


def test_the_config_is_the_fit_and_covers_the_trumpet():
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "trumpet_door_fit.py"),
                          "write", "--check"], capture_output=True, text=True)  # fmt: skip
    assert out.returncode == 0, out.stdout + out.stderr
    cfg = lab.config()
    assert cfg["slide_m"] == pytest.approx(lab.GEO.slide_m)
    assert cfg["kick_m"] == pytest.approx(lab.GEO.kick_m)
    assert cfg["lip"] == json.loads(json.dumps(lab.LIP.__dict__))
    tab = tension.table()
    assert set(tab) == set(tr.NOTES) and all(v["ratio"] for v in tab.values())
    cents = [v["cents"] for v in tab.values()]
    assert np.sqrt(np.mean(np.square(cents))) < 8.0  # one tension per note, in tune at mf


def test_the_breath_follows_the_dynamics_and_inverts():
    for m in tr.NOTES:
        pa = [lab.breath_pa(m, lab.DYNAMICS[d]) for d in ("pp", "p", "mp", "mf", "f", "ff")]
        assert all(b >= a for a, b in zip(pa, pa[1:], strict=False)), (m, pa)
        assert pa[-1] > 1.5 * pa[0], (m, pa)
        assert lab.breath_pa(m, lab.DYNAMICS["mf"], 3.0) >= pa[3]
    m = 67
    vel, db = lab.dynamic_of(m, 1.5)
    assert lab.breath_pa(m, vel, db) == pytest.approx(1.5 * 7.0 * hz(m), rel=0.02)
    # the level the map aims at is GC's: rising with the velocity, pp under ff by 15-35 dB
    assert 15.0 < lab.level_dba(m, 1.0) - lab.level_dba(m, 0.0) < 35.0


def test_note_health_reads_steady_and_beating_notes():
    t = np.arange(int(0.8 * FS_SIM)) / FS_SIM
    f0 = 392.0
    tone = sum(0.5**k * np.sin(2 * np.pi * (k + 1) * f0 * t) for k in range(8))
    beat = tone * (1 + 0.3 * np.sin(2 * np.pi * 67.0 * t))
    notes = [(0.0, 67, 0.8)]
    steady = tension.note_health(tone, FS_SIM, notes)[0]
    beating = tension.note_health(beat, FS_SIM, notes)[0]
    assert steady["steady"] and steady["cyc_sd_db"] < 0.05 and steady["on_pitch"] > 0.9
    assert not beating["steady"] and beating["cyc_sd_db"] > 1.0


def test_the_third_slide_kick_is_only_where_it_is_pressed():
    # docs/TRUMPET_PLAN.md TP5 "The third slide": unpressed, the kick leaves the horn's input
    # impedance the three-valve horn's (radiation.without_casing); pressed, it lowers 1-2-3's
    # resonances; only B3 (written C#4) presses it
    from dataclasses import replace

    from varimu.woodwind import lip_soft as ls

    three = replace(lab.GEO, kick_m=0.0)
    assert lab.n_valves(lab.GEO) == 4 and lab.n_valves(three) == 3
    for m in tr.NOTES:
        v = lab.note(lab.GEO, m)[0]
        assert v[3] == (1.0 if m in lab.KICK_NOTES else 0.0), m
    for m in (58, 64):  # open, and valve 2
        z, z3 = ls.impedance(m, geo=lab.GEO), ls.impedance(m, geo=three)
        assert np.max(np.abs(z - z3) / np.abs(z3)) < 1e-9
    p, p3 = ls.peaks(ls.impedance(59, geo=lab.GEO)), ls.peaks(ls.impedance(59, geo=three))
    assert p[2][0] < p3[2][0] * 2 ** (-10 / 1200)  # B3's own (third) resonance lowered
