"""The drive search's pieces (scripts/flute_drive_search.py) and the flux noise on the jet's
Strouhal frequency (``jet.JET_NOISE_STROUHAL``): docs/FLUTE_PLAN.md "The drive search"."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def _ctl(p_pa: float, h_m: float, n: int):
    from varimu.woodwind import jet

    return jet.JetControls(
        mouth_pa=np.full(n, p_pa),
        jet_w_m=np.full(n, 6e-3),
        lip_h_m=np.full(n, h_m),
        y0_m=np.full(n, 1e-4),
        window_r_m=np.full(n, 4e-3),
        hole_lift_m=np.zeros((n, 1)),
    )


def _corner_hz(x: np.ndarray, fs: float) -> float:
    f, pxx = signal.welch(x, fs, nperseg=8192)
    lo = pxx[(f > 50) & (f < 200)].mean()
    return float(f[np.flatnonzero((pxx < lo / 2) & (f > 200))[0]])  # the -3 dB point


def test_the_strouhal_noise_keeps_its_variance_and_moves_its_corner(monkeypatch):
    from varimu.woodwind import jet

    monkeypatch.setattr(jet, "JET_NOISE_STROUHAL", 32000.0)
    fs, n = 192000.0, 400000
    white = np.random.default_rng(1).standard_normal(n)
    rho = 1.2
    # At the reference Uj / h the corner is JET_NOISE_HZ; at twice it, twice.
    h = 0.7e-3
    p_ref = 0.5 * rho * (32000.0 * h) ** 2
    a = jet._strouhal_noise(white, _ctl(p_ref, h, n), rho, 1 / fs)
    b = jet._strouhal_noise(white, _ctl(4 * p_ref, h, n), rho, 1 / fs)
    assert np.std(a) == pytest.approx(1.0, abs=0.03) and np.std(b) == pytest.approx(1.0, abs=0.03)
    # Two poles at fc: -3 dB at 0.64 fc.
    ca, cb = _corner_hz(a, fs), _corner_hz(b, fs)
    assert ca == pytest.approx(0.64 * jet.JET_NOISE_HZ, rel=0.15)
    assert cb / ca == pytest.approx(2.0, rel=0.15)


def test_the_main_flute_plays_the_strouhal_corner():
    from varimu.woodwind import flute as fl
    from varimu.woodwind import jet

    assert jet.JET_NOISE_STROUHAL == 32000.0 == fl.main_flute().jet["JET_NOISE_STROUHAL"]


def _row(x: float, level: float, ok: bool = True) -> dict:
    return {
        "x": x,
        "level_db": level,
        "speaks": ok,
        "cents": 0.0,
        "sub_early_db": -50.0,
        "h_db": [0.0] * 8,
        "above_3k_db": -40.0,
        "upper_re_body_db": -20.0,
        "noise_db": [-45.0] * 5,
        "speak_periods": 20.0,
    }


def test_a_point_is_read_between_holding_drives_and_clipped_past_them():
    import flute_drive_search as ds

    rows = [_row(0.8, 60.0, ok=False), _row(1.2, 70.0), _row(1.8, 74.0), _row(2.7, 78.0)]
    assert [r["x"] for r in ds._run(rows)] == [1.2, 1.8, 2.7]
    d = ds.at_level(rows, 72.0)  # halfway 1.2 -> 1.8 in log drive
    assert d["x"] == pytest.approx(np.sqrt(1.2 * 1.8)) and d["short_db"] == 0.0
    d = ds.at_level(rows, 65.0)  # under the quietest holding drive: clipped there
    assert d["x"] == pytest.approx(1.2) and d["short_db"] == pytest.approx(-5.0)
    assert ds.at_level([_row(1.2, 70.0)], 70.0) is None  # one holding drive: no run


def test_the_main_flute_is_the_drive_search_s_candidate():
    """config/woodwind/flute.json is flute_d1_cand.json frozen (scripts/flute_freeze.py): the
    search's cells to E5 (tuned at their line's drive, ``x_ref``), the old main's from F5."""
    import json

    from varimu.woodwind import flute as fl

    m = fl.main_flute()
    assert all("x_ref" in m.drive[k] for k in m.drive if k < 77)
    assert all("x_ref" not in m.drive[k] for k in m.drive if k >= 77)
    path = ROOT / "reports" / "woodwind" / "flute" / "embouchure" / "flute_d1_cand.json"
    cand = json.loads(path.read_text(encoding="utf-8"))
    main = json.loads(fl.MAIN_CONFIG.read_text(encoding="utf-8"))
    assert main["cells"] == cand["cells"] and main["drive"] == cand["drive"]
