"""Off-the-string strokes (docs/VIOLIN_PLAN.md "Off-the-string strokes"): the bouncing bow
against Askenfelt & Guettler 1998 and Demoucron 2010, and the player's spiccato."""

from __future__ import annotations

import math

import numpy as np

from varimu.violin import player
from varimu.violin import violin as vn
from varimu.woodwind.air import Event


def _bounce_hz(r: float, tension: float = 1e9) -> float:
    m, k, _w = player.bounce_contact(r, 0.03, tension, vn.LENGTH_M)
    return math.sqrt(k / m) / (2 * math.pi)


def test_the_rigid_bow_bounces_as_askenfelt_and_guettler_measured():
    # their Fig. 2 (a rigid support, T 55 +- 5 N; the model's hair 60 N): 10 / 12.5 / 16 / 20.5 Hz
    for r, f in ((0.23, 10.0), (0.31, 12.5), (0.39, 16.0), (0.47, 20.5)):
        assert abs(_bounce_hz(r) / f - 1) < 0.12, (r, _bounce_hz(r))
    # the string's compliance lowers it 1-2 Hz (their text)
    drop = _bounce_hz(0.35) - _bounce_hz(0.35, vn.tensions_n()[1])
    assert 0.5 < drop < 2.5


def test_a_landing_is_as_measured():
    # A & G's mechanical spiccato: 0.35 m, 0.25 m/s landing, 0.5 N static: peak 1.5-2 N, contact
    # 40-60 ms, the force's initial rise 0.12-0.23 N/ms
    m, k, _w = player.bounce_contact(0.35, 0.03, vn.tensions_n()[1], vn.LENGTH_M)
    pulse = player.bounce_pulse(m, k, 0.5, 0.25)
    assert 1.4 < pulse.max() < 2.0
    assert 0.040 < pulse.size / player.FS_SIM < 0.060
    assert 0.12 < pulse[96] - pulse[0] < 0.23


def test_the_place_on_the_bow_follows_the_note_rate():
    ten = vn.tensions_n()[1]
    r11 = player.spiccato_hair_m(11.0, 0.03, ten, vn.LENGTH_M)
    assert 0.30 < r11 < 0.40  # A & G: the midpoint to 2-3 cm past it
    r6 = player.spiccato_hair_m(6.0, 0.03, ten, vn.LENGTH_M)
    m, k, w = player.bounce_contact(r6, 0.03, ten, vn.LENGTH_M)
    peak = player.SPICC_PEAK * player.dynamics(0.5)[1]
    f0 = min(w, player.SPICC_STATIC_SHARE * peak)
    pulse = player.bounce_pulse(m, k, f0, player.landing_speed(m, k, f0, peak))
    assert 0.055 < pulse.size / player.FS_SIM < 0.090  # Demoucron's ~70 ms bells at ~6 a second


def test_spiccato_lands_once_a_note_and_leaves_the_string():
    ioi, m = 0.25, 62 + 7
    starts = [0.3 + k * ioi for k in range(5)]
    ev = []
    for a in starts:
        ev += [Event(a, m, True, 0.7), Event(a + ioi + 0.01, m, False)]
    t1 = starts[-1] + ioi
    ctl, plan = player.perform(
        ev,
        t1 + 0.4,
        (vn.LENGTH_M,) * 4,
        strokes=[(a, a + ioi) for a in starts],
        articulations=[(a, a + ioi, "spiccato") for a in starts],
        tensions_n=tuple(vn.tensions_n()),
    )
    s = plan.notes[0][2].string
    f = ctl.bow_force_n[:, s]
    on = f > 0
    landings = np.flatnonzero(np.diff(on.astype(int)) == 1)
    assert landings.size == len(starts)
    assert np.all(np.abs(landings / player.FS_SIM - np.array(starts)) < 0.002)
    assert 0.2 < np.mean(on[int(0.3 * player.FS_SIM) : int(t1 * player.FS_SIM)]) < 0.5
    assert not np.any(on[int((t1 + 0.02) * player.FS_SIM) :])  # caught after the last
    target = player.SPICC_PEAK * player.dynamics(0.7)[1]
    assert abs(f.max() / target - 1) < 0.1
    v = ctl.bow_v_m_s
    signs = [np.sign(v[int((a + 0.01) * player.FS_SIM)]) for a in starts]
    assert all(a != b for a, b in zip(signs[:-1], signs[1:], strict=False))  # alternating strokes


def test_a_ricochet_bounces_freely_at_its_rate_with_guettler_and_askenfeltss_peaks():
    """docs/VIOLIN_PLAN.md "Off-the-string strokes": thrown once and left to bounce in the bow's
    upper half, the throw solved for 10.5 notes a second (Guettler & Askenfelt 1998: onsets ~95
    ms apart) gives peaks near their 1.4-1.5 N, falling bounce by bounce."""
    from varimu.violin import violin as vn

    m, k, w = player.bounce_contact(player.RICOCHET_HAIR_M, 0.025, vn.tensions_n()[2], vn.LENGTH_M)
    _pk, tr = player.ricochet_throw(10.5, 4, m, k, w)
    ls = player.landings(tr)
    assert ls.size >= 4
    ioi = np.diff(ls[:4]) / player.FS_SIM
    assert abs(float(np.mean(ioi)) - 1 / 10.5) < 0.006
    peaks = [float(tr[a:b].max()) for a, b in zip(ls[:4], ls[1:5], strict=True)]
    assert 1.0 < peaks[0] < 1.6 and peaks[3] < peaks[0]


def test_the_bounce_takes_the_violins_tensions_when_none_are_given():
    """violin_meditation.play passes no tensions: the bounce must ride on the real strings (until
    session 14 it took 1 N, a contact ~44 N/m)."""
    from varimu.violin import score
    from varimu.violin import violin as vn

    pc = score.Piece([(1, [("A4", 0.5, k, "spicc") for k in range(4)])], [(1, 0, 0.5)], 120.0)
    sch = score.schedule(pc, (1, 1))
    kw = {"strokes": sch.strokes, "articulations": sch.articulations}
    a, _ = player.perform(sch.events, 2.0, (vn.LENGTH_M,) * 4, **kw)
    b, _ = player.perform(
        sch.events, 2.0, (vn.LENGTH_M,) * 4, tensions_n=tuple(vn.tensions_n()), **kw
    )
    np.testing.assert_array_equal(a.bow_force_n, b.bow_force_n)
