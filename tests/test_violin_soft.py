"""Soft playing (docs/VIOLIN_PLAN.md, "Soft playing"): the player's dynamics from measured
violinists, the bow's brightness following force as a real string's, gentle attacks, and takes
at a fixed playback level."""

from __future__ import annotations

import numpy as np
import pytest

from varimu.violin import engine as en
from varimu.violin import playback, player
from varimu.violin import violin as vn
from varimu.woodwind.air import Event


def test_the_dynamics_are_schoonderwaldts_players() -> None:
    """pp / mf / f land on Fig. 2.14's means (half notes, D / A / E strings); louder is a
    faster, heavier bow nearer the bridge, all the way."""
    assert player.dynamics(0.2) == pytest.approx((0.18, 0.11, 0.18))
    assert player.dynamics(0.5) == pytest.approx((0.28, 0.35, 0.12))
    assert player.dynamics(0.7) == pytest.approx((0.30, 0.93, 0.075))
    v = np.linspace(0, 1, 41)
    sp, fo, be = np.array([player.dynamics(x) for x in v]).T
    assert np.all(np.diff(sp) >= 0) and np.all(np.diff(fo) > 0) and np.all(np.diff(be) <= 0)
    assert be.min() >= player.BETA_RANGE[0] and be.max() <= player.BETA_RANGE[1]


def test_a_slow_stroke_keeps_its_force_and_moves_toward_the_bridge() -> None:
    """A stroke too long for the bow at the note's speed is played slower with the same force,
    the bow nearer the bridge (BETA_PER_SPEED), as Schoonderwaldt's whole notes."""
    held_s = 6.0
    ev = [Event(0.1, 69, True, 0.5), Event(0.1 + held_s, 69, False)]
    ctl, _ = player.perform(ev, held_s + 0.5, (vn.LENGTH_M,) * 4, strokes=[(0.1, 0.1 + held_s)])
    sp, fo, be = player.dynamics(0.5)
    fo *= player.FORCE_COMPENSATION
    i = int(3.0 * en.FS_SIM)
    factor = player.BOW_PLAN * player.BOW_LENGTH_M / held_s / sp
    assert abs(ctl.bow_v_m_s[i]) == pytest.approx(sp * factor, rel=1e-6)
    assert ctl.bow_force_n[i].max() == pytest.approx(fo, rel=1e-6)
    assert ctl.bow_x_m[i] / vn.LENGTH_M == pytest.approx(be * factor**player.BETA_PER_SPEED)


def test_a_soft_note_starts_as_guettlers_attack() -> None:
    """From silence at pp the bow is set on the string at the note's force (no bite), then
    accelerates uniformly at the soft attack's rate (ATTACK_ACCEL: Schoonderwaldt's Fig. 4.1)."""
    t0 = 0.1
    ev = [Event(t0, 69, True, 0.2), Event(1.5, 69, False)]
    ctl, _ = player.perform(ev, 2.0, (vn.LENGTH_M,) * 4)
    sp, fo, _ = player.dynamics(0.2)
    fo *= player.FORCE_COMPENSATION
    acc = player.attack_accel(0.2)
    assert acc == pytest.approx(0.5)
    fs = en.FS_SIM
    f = ctl.bow_force_n.max(axis=1)
    v = ctl.bow_v_m_s
    i_set = int((t0 + player.SETTLE_S) * fs)
    assert f[i_set] == pytest.approx(fo, rel=1e-3) and abs(v[i_set]) < 1e-3
    assert f[: int(1.4 * fs)].max() == pytest.approx(fo, rel=1e-6)  # no bite
    ramp = sp / acc
    mid = int((t0 + player.SETTLE_S + ramp / 2) * fs)
    assert (v[mid + 100] - v[mid - 100]) / (200 / fs) == pytest.approx(acc, rel=1e-3)
    assert v[int((t0 + player.SETTLE_S + ramp + 0.01) * fs)] == pytest.approx(sp)


def test_a_soft_attack_speaks_within_guettlers_limit() -> None:
    """The model's string, stopped (G4 on the D string, Fig. 4.1's note), started as a soft
    attack (0.12 N held, 0.5 m/s^2, beta 1/5.5) is in Helmholtz motion within Guettler &
    Askenfelt's 50 ms; the same force raised with the speed takes far longer (the old way)."""
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import violin_soft as vsft

    held = vsft._attack_run(1 / 5.5, 0.5, 0.12, "held", 0)
    rising = vsft._attack_run(1 / 5.5, 0.5, 0.12, "rising", 0)
    assert held["transient_s"] is not None and held["transient_s"] < 0.05
    assert rising["transient_s"] is None or rising["transient_s"] > 4 * held["transient_s"]


def test_the_bows_brightness_follows_its_force() -> None:
    """Schoonderwaldt's bowing machine (thesis Fig. 2.5): the centroid rises ~1.9x from 0.1 to
    1 N, beta barely mattering. The model's bridge force on S08's protocol, beta 0.09 at 10
    cm/s (scripts/violin_soft.py palette): 0.065 -> 0.5 N, the centroid x 1.5-2.2 and 4-8 kHz
    re the sawtooth up > 8 dB (since the strings' losses were fixed, 2026-11-30, the upper limit
    at beta 0.09 is ~0.54 N: 0.75 N, the test's force before, lies above it)."""
    import json
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "scripts"))
    import violin_soft as vsft

    att = json.loads(
        (root / "reports/violin/schelleng/s08_stoppani_full_losses/summary.json").read_text()
    )
    f_att, ramp = att["attack_forces_n"]["0.09"]
    soft = vsft._palette_run(0.09, 0.10, 0.065, f_att, ramp)
    loud = vsft._palette_run(0.09, 0.10, 0.5, f_att, ramp)
    assert soft["helmholtz"] and loud["helmholtz"]
    assert 1.5 < loud["centroid_amp_hz"] / soft["centroid_amp_hz"] < 2.2
    assert loud["re_saw_4_8k_db"] - soft["re_saw_4_8k_db"] > 8.0


def test_a_take_keeps_its_level(tmp_path) -> None:
    """No normalization: a take 20 dB quieter in pascals is 20 dB quieter in the file, at
    0 dBFS = FULL_SCALE_PA; its stated SPL is its pressure's."""
    import soundfile as sf

    from varimu.invented import common

    t = np.arange(common.FS) / common.FS
    loud = 0.5 * np.sin(2 * np.pi * 440 * t)
    a = playback.finish("x", "loud", loud, root=tmp_path)
    b = playback.finish("x", "soft", 0.1 * loud, root=tmp_path)
    xa, _ = sf.read(tmp_path / "x" / "loud.wav")
    xb, _ = sf.read(tmp_path / "x" / "soft.wav")
    k = slice(common.FS // 4, common.FS // 2)
    assert 20 * np.log10(np.std(xa[k]) / np.std(xb[k])) == pytest.approx(20.0, abs=0.01)
    assert np.max(np.abs(xa[k])) == pytest.approx(0.5 / playback.FULL_SCALE_PA, rel=0.01)
    assert a["spl_db_rms"] - b["spl_db_rms"] == pytest.approx(20.0, abs=0.01)
    assert a["spl_db_0p4s_max"] == pytest.approx(20 * np.log10(0.5 / np.sqrt(2) / 20e-6), abs=0.1)
    # the plate's send is fixed: the wet files differ by the same 20 dB
    pa, _ = sf.read(tmp_path / "x" / "loud_plate.wav")
    pb, _ = sf.read(tmp_path / "x" / "soft_plate.wav")
    assert 20 * np.log10(np.std(pa) / np.std(pb)) == pytest.approx(20.0, abs=0.01)


def test_the_moving_hair_is_jaegers_moving_heat_source() -> None:
    """The bow's half-space sliding past the contact (varimu.violin.thermal): standing, the
    uniformly heated disc's mean temperature is 8 / (3 pi) q a / k; moving fast, each line of
    the disc conducts in one dimension for its exposure time, which averaged over the disc is
    0.6885 q a / (k sqrt(Pe)), Pe = v a / (2 alpha) (Jaeger's high-Peclet limit)."""
    import math

    from varimu.violin import thermal as th

    a = th.CONTACT_RADIUS_1N_M * math.sqrt(0.5)
    rho, c, k = th.BOW
    alpha = k / (rho * c)
    z0 = th.disc_impedance(np.array([0.0]), a, th.BOW)[0].real
    assert z0 * k / a == pytest.approx(8 / (3 * math.pi), rel=0.01)
    for v in (0.2, 1.0):
        pe = v * a / (2 * alpha)
        z = th.disc_impedance(np.array([0.0]), a, th.BOW, v)[0]
        assert z.real * k / a == pytest.approx(0.6885 / math.sqrt(pe), rel=0.06)
    # the moving kernel cools: its steady temperature per unit mu |dv| is below the standing one
    kern = th.kernel(bow_speed_m_s=0.2)
    assert kern.fit_rms < 0.02 and kern.k_per_m_s < 0.5 * th.kelvin_per_m_s()
