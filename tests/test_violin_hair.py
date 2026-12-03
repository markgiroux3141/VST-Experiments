"""The sixteenth session's mechanisms (docs/VIOLIN_PLAN.md "The hair's longitudinal modes", "The
thermal law's hysteresis", "Off-the-string strokes in a piece")."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

from varimu.violin import engine as en
from varimu.violin import player
from varimu.violin import violin as vn
from varimu.woodwind.air import Event

ROOT = Path(__file__).resolve().parents[1]


def _hair_admittance(h: en.HairWaves, n: int = 96_000) -> tuple[np.ndarray, np.ndarray]:
    """The contact's hair velocity per unit force impulse, the engine's update on its own."""
    buf = [np.zeros(h.delays[0]), np.zeros(h.delays[1])]
    lp, pos, v = [0.0, 0.0], [0, 0], np.zeros(n)
    c = 1 / (2 * h.z_kg_s)
    for i in range(n):
        for j in (0, 1):
            lp[j] = (1 - h.loss_a) * -buf[j][pos[j]] + h.loss_a * lp[j]
        vh = lp[0] + lp[1] - (c if i == 0 else 0.0)
        v[i] = vh
        for j in (0, 1):
            buf[j][pos[j]] = vh - lp[j]
            pos[j] = (pos[j] + 1) % h.delays[j]
    return np.fft.rfftfreq(n, 1 / en.FS_SIM), np.abs(np.fft.rfft(v))


def test_the_hairs_lines_are_the_spring_below_and_ring_at_their_quarter_wave():
    fr, y = _hair_admittance(vn.hair_waves())
    k = 2 * np.pi * fr[50] / y[50]  # at 50 Hz: a spring
    assert abs(k / vn.HAIR_K_N_M - 1) < 0.02
    band = (fr > 1000) & (fr < 2500)
    f1 = fr[band][np.argmax(y[band])]
    c = np.sqrt(vn.HAIR_E_PA / vn.HAIR_RHO_KG_M3)
    assert abs(f1 / (c / (4 * vn.HAIR_PLACE_M)) - 1) < 0.03
    p = int(np.flatnonzero(fr == f1)[0])
    half = y[p] / np.sqrt(2)
    lo, hi = p, p
    while y[lo] > half:
        lo -= 1
    while y[hi] > half:
        hi += 1
    assert abs(f1 / (fr[hi] - fr[lo]) / vn.HAIR_WAVE_Q - 1) < 0.15


def test_the_hair_waves_and_hair_noise_are_off_by_default():
    assert not vn.HAIR_WAVES and player.HAIR_NOISE == 0.0
    assert vn.bow_model(vn.BOW, 0.2).hair_waves is None


def test_a_flying_staccato_keeps_its_strokes_direction():
    ioi, m = 0.125, 69
    starts = [0.3 + k * ioi for k in range(8)]
    ev = []
    for a in starts:
        ev += [Event(a, m, True, 0.6), Event(a + ioi + 0.01, m, False)]
    t1 = starts[-1] + ioi
    ctl, _plan = player.perform(
        ev,
        t1 + 0.4,
        (vn.LENGTH_M,) * 4,
        strokes=[(starts[0], starts[4]), (starts[4], t1)],  # four notes to a stroke
        articulations=[(a, a + ioi, "spiccato") for a in starts],
        tensions_n=tuple(vn.tensions_n()),
    )
    v = ctl.bow_v_m_s
    # each note's speed at its middle (the half sine's peak sits near the landing)
    signs = [np.sign(v[int((a + 0.3 * ioi) * player.FS_SIM)]) for a in starts]
    assert len(set(signs[:4])) == 1 and len(set(signs[4:])) == 1
    assert signs[0] != signs[4]


def test_thermal_settings_rebind_the_kernels_defaults():
    sys.path.insert(0, str(ROOT / "scripts"))
    from violin_pitch import apply_settings

    from varimu.violin import thermal as th

    try:
        apply_settings(["thermal.REFERENCE_FORCE_N=0.25", "thermal.BOW=1300,1500,0.3"])
        defaults = th.kernel.__wrapped__.__defaults__
        assert defaults[0] == 0.25 and defaults[2] == (1300.0, 1500.0, 0.3)
    finally:
        apply_settings([])  # the module reloaded: its own constants back
    assert th.REFERENCE_FORCE_N == 0.5


def test_a_take_without_tensions_plucks_on_time():
    """``violin_meditation.play`` passes no tensions: the pull still lets go at the note (it used a
    fixed 4 mm and let go 35 ms early at mf)."""
    ev = [Event(0.3, 69, True, 0.5), Event(1.0, 69, False)]
    ctl, _plan = player.perform(ev, 1.2, (vn.LENGTH_M,) * 4, seed=1, pizz=[(0.0, 3.0)])
    r = vn.simulate(ctl)["pluck_release"]
    assert r.size and abs(r[0, 0] / en.FS_SIM - 0.3) < 0.003
