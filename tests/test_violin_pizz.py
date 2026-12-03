"""Pizzicato and the strings' losses (docs/VIOLIN_PLAN.md "Pizzicato", "The strings' losses")."""

from __future__ import annotations

import math

import numpy as np
import pytest

from varimu.violin import engine as en
from varimu.violin import fd, player
from varimu.violin import violin as vn
from varimu.woodwind.air import Event

FS = en.FS_SIM


def _decay_t60(g: fd.Grid, f_hz: float) -> float:
    """The scheme's own T60 near ``f_hz`` (rigid ends), from its update matrix's eigenvalues."""
    m = g.n - 1
    a1 = g.a1.toarray()[:, 1:]
    a0 = g.a0.toarray()[:, 1:]
    big = np.block([[a1, a0], [np.eye(m), np.zeros((m, m))]])
    lam = np.linalg.eigvals(big)
    k = 1.0 / FS
    f = np.abs(np.angle(lam)) / (2 * math.pi * k)
    rate = -np.log(np.abs(lam)) / k
    i = int(np.argmin(np.abs(f - f_hz)))
    return 3 * math.log(10) / rate[i]


def test_a_string_decays_at_its_stated_t60():
    """The D string's fundamental at S08's Q and 4 kHz at T60_4K_S (Bilbao's 6 ln 10 halved
    them until 2026-11-30)."""
    g = vn.grids()[1]
    f0 = vn.OPEN_HZ[1]
    want = 6.908 * vn.STRINGS[1].q1 / (math.pi * f0)
    assert _decay_t60(g, f0) == pytest.approx(want, rel=0.02)
    assert _decay_t60(g, 4000.0) == pytest.approx(vn.T60_4K_S, rel=0.06)


def _pluck_controls(seconds: float, release_n: float, x_m: float = 0.075):
    n = int(seconds * FS)
    t = np.arange(n) / FS
    z = np.zeros
    return en.Controls(
        z(n),
        z((n, 4)),
        np.full(n, 0.03),
        np.full((n, 1), -1),
        z((n, 1)),
        z((n, 1)),
        pluck_string=np.full((n, 1), 1),
        pluck_x_m=np.full((n, 1), x_m),
        pluck_y_m=(0.006 * np.clip((t - 0.01) / 0.1, 0, 1))[:, None],
        pluck_press=np.where(t > 0.005, 1.0, 0.0)[:, None],
        pluck_release_n=np.full((n, 1), release_n),
    )


def test_the_pluck_lets_go_at_its_grip_and_displaces_the_string_by_its_force():
    """The pad pulls the open D aside until its force reaches the grip's limit, then lets go
    once; at that moment the string's displacement at the plucking point is the force over
    the string's static stiffness there (a slow pull: quasi-static, Chadefaux et al.)."""
    release = 0.8
    x = 0.075
    g = vn.grids()
    ctl = _pluck_controls(0.12, release, x)
    node = int(round(x / g[1].h))
    out = en.simulate(
        g, vn.body(), vn.FRICTION, vn.FINGER, 0.0, ctl, probes=(g[0].n + node,), pluck=vn.PLUCK
    )
    rel = out["pluck_release"]
    assert rel.shape == (1, 2)
    i = int(rel[0, 0])
    assert out["pluck_n"][i, 0] == pytest.approx(release, rel=0.01)
    k_s = player.string_stiffness_n_m(vn.tensions_n()[1], vn.LENGTH_M, node * g[1].h)
    assert out["probe"][i, 0] == pytest.approx(release / k_s, rel=0.15)
    # after the slipping phase the finger no longer touches the string
    after = i + int(2 * vn.PLUCK_SLIP_S * FS)
    assert np.max(np.abs(out["pluck_n"][after:, 0])) == 0.0


def _pizz(midi: int, release_s: float | None) -> dict:
    ev = [Event(0.12, midi, True, 0.5)]
    if release_s is not None:
        ev.append(Event(release_s, midi, False))
    ctl = vn.perform(ev, 0.8, seed=1, pizz=[(0.0, 1.0)])
    return {"ctl": ctl, **vn.simulate(ctl)}


def _rms(p: np.ndarray, a: float, b: float) -> float:
    return float(np.sqrt(np.mean(p[int(a * FS) : int(b * FS)] ** 2)))


def test_the_player_plucks_at_the_note_with_the_bow_off_and_damps_at_the_release():
    """A pizz note lets go within a few ms of its time; the bow never touches the string; the
    key's release damps the note (the touch at the plucking point): 0.15-0.25 s after it, F4 on
    the D string (no open string near its harmonics) at least 10 dB under the same note left
    ringing (12-15 dB; what remains is the open strings' sympathy, docs/VIOLIN_PLAN.md "The
    damping touch")."""
    t0, t1 = 0.12, 0.42
    out = _pizz(65, t1)
    assert np.max(out["ctl"].bow_force_n) == 0.0
    rel = out["pluck_release"]
    assert rel.shape[0] == 1 and rel[0, 1] == 0
    assert abs(rel[0, 0] / FS - t0) < 0.005
    damped = _rms(out["radiated"], t1 + 0.15, t1 + 0.25)
    held = _rms(_pizz(65, None)["radiated"], t1 + 0.15, t1 + 0.25)
    assert damped < held * 10 ** (-10 / 20)


def test_e4_on_the_d_string_rings_on_in_the_open_e():
    """Fletcher & Sanders (JASA 41, 1967, Fig. 15): "E on the D string" has "a definite
    after-ring" from the open E, which damping the D string can't stop: 0.15-0.25 s after the
    touch the note is under 6 dB from left ringing, its residual mostly at the open E's
    partials."""
    t1 = 0.42
    out = _pizz(64, t1)
    p = out["radiated"]
    damped = _rms(p, t1 + 0.15, t1 + 0.25)
    held = _rms(_pizz(64, None)["radiated"], t1 + 0.15, t1 + 0.25)
    assert damped > held * 10 ** (-6 / 20)
    seg = p[int((t1 + 0.15) * FS) : int((t1 + 0.25) * FS)]
    sp = np.abs(np.fft.rfft(seg * np.hanning(seg.size), 1 << 16)) ** 2
    f = np.fft.rfftfreq(1 << 16, 1 / FS)

    def near(fc):
        return float(sp[(f > fc / 1.02) & (f < fc * 1.02)].sum())

    e_open = vn.OPEN_HZ[3]
    assert near(e_open) + near(2 * e_open) > 0.3 * float(sp[(f > 100) & (f < 5000)].sum())


def test_a_pizz_note_after_an_arco_note_lifts_the_bow():
    """Arco, then "pizz.": the bow's force falls to zero before the pluck lets go."""
    ev = [Event(0.05, 69, True, 0.5), Event(0.45, 69, False), Event(0.5, 71, True, 0.5)]
    ev.append(Event(0.8, 71, False))
    ctl = vn.perform(ev, 1.0, seed=1, pizz=[(0.48, 1.0)])
    t_pluck = int(0.5 * FS)
    assert np.max(ctl.bow_force_n[int(0.2 * FS) : int(0.4 * FS)]) > 0.05
    assert np.max(ctl.bow_force_n[t_pluck - int(0.005 * FS) :]) == 0.0
    assert ctl.pluck_press[int(0.47 * FS), 0] > 0.5  # the finger already on the string


def test_the_second_polarization_at_no_coupling_is_the_first_alone():
    """The option ``vertical`` (not adopted): with the twins uncoupled from the bridge and a
    pull in the bowing plane, the sound is the one-polarization engine's."""
    g = vn.grids()
    ctl = _pluck_controls(0.08, 0.8)
    a = en.simulate(g, vn.body(), vn.FRICTION, vn.FINGER, 0.0, ctl, pluck=vn.PLUCK)
    b = en.simulate(g, vn.body(), vn.FRICTION, vn.FINGER, 0.0, ctl, pluck=vn.PLUCK, vertical=0.0)
    assert np.allclose(a["radiated"], b["radiated"], rtol=1e-9, atol=1e-12)


def test_a_left_hand_pizz_plucks_an_open_string_near_the_nut():
    """In a left-hand span an open string is plucked by the left hand's fourth finger at its
    place in first position (0.71 of the length from the bridge), less hard; a stopped note there
    is a pull-off (the fourth finger between the stop and the bridge, the stopping finger down:
    docs/VIOLIN_PLAN.md "The pull-off"), and a note the fourth finger stops itself falls back to
    the right hand."""
    ev = [Event(0.1, 69, True, 0.5), Event(0.3, 69, False)]
    ev += [Event(0.35, 71, True, 0.5), Event(0.55, 71, False)]
    # B5 on the E string, the fourth finger's own note in first position (on the lower strings its
    # place is the next open string's unison, played open; D#5 was the fourth's until session 22)
    ev += [Event(0.6, 83, True, 0.5), Event(0.8, 83, False)]
    ctl = vn.perform(ev, 0.95, seed=1, natural=False, vibrato=False, lh_pizz=[(0.0, 1.0)])
    i = int(0.09 * FS)
    assert ctl.pluck_string[i, 2] == 2 and ctl.pluck_string[i, 0] == -1
    x_want = player.stop_m(vn.LENGTH_M, 1 + player.TETRA[player.LH_PIZZ_FINGER])
    assert ctl.pluck_x_m[i, 2] == pytest.approx(x_want)
    assert ctl.pluck_release_n[i, 2] == pytest.approx(player.LH_PIZZ_FORCE * player.pizz_force(0.5))
    j = int(0.349 * FS)  # B4, stopped by the first finger: a pull-off by the fourth
    assert ctl.pluck_string[j, 2] == 2 and ctl.pluck_string[j, 0] == -1
    x_stop = player.stop_m(vn.LENGTH_M, 2)
    down = (ctl.finger_string[j] == 2) & (ctl.finger_press[j] > 0.5)
    assert float(ctl.finger_x_m[j][down].min()) == pytest.approx(x_stop)
    assert ctl.pluck_x_m[j, 2] == pytest.approx(x_want) and ctl.pluck_x_m[j, 2] < x_stop
    k = int(0.599 * FS)  # B5, the fourth finger's own note: the right hand
    assert ctl.pluck_string[k, 0] == 3 and ctl.pluck_x_m[k, 0] == pytest.approx(player.PIZZ_X_M)
    out = vn.simulate(ctl)
    assert sorted(out["pluck_release"][:, 1].tolist()) == [0, 2, 2]


def test_the_scores_pizz_and_arco_become_the_players_spans():
    """A score's "pizz." ... "arco" notes (flag "z") and its left-hand "+" notes merge into
    the spans ``player.perform`` reads; arco notes between them split the spans."""
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import violin_meditation as vm

    notes = [
        (0.0, 0.5, 69, 1, 0.0, 1, "z"),
        (0.5, 1.0, 71, 1, 1.0, 2, "z"),
        (1.0, 1.5, 73, 1, 2.0, 3, ""),
        (1.5, 2.0, 76, 1, 3.0, 4, "+"),
    ]
    pizz, lh = vm.pizz_spans(notes)
    assert pizz == [(pytest.approx(-0.001), 1.0)]
    assert lh == [(pytest.approx(1.499), 2.0)]
