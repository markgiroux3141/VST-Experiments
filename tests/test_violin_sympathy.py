"""The open strings' sympathy and the left hand's plucks (docs/VIOLIN_PLAN.md "The after-ring, read
again", "The pull-off")."""

from __future__ import annotations

import numpy as np
from scipy import signal

from varimu.violin import engine as en
from varimu.violin import player
from varimu.violin import violin as vn
from varimu.woodwind.air import Event

FS = en.FS_SIM


def _rest_stop(midi: int) -> tuple[np.ndarray, float]:
    """A note bowed 0.6 s on the G string, in equal temperament with no intonation error, then the
    bow stopped on the string (a staccato stop), the finger held: (the sound, the stop's time)."""
    t0, bow = 0.3, 0.6
    t1 = t0 + bow + 0.5
    share = player.STACCATO_SHARE
    try:
        player.STACCATO_SHARE = bow / (t1 - t0)
        ctl, _ = player.perform(
            [Event(t0, midi, True, 0.5), Event(t1, midi, False)],
            t1 + 0.1,
            (vn.LENGTH_M,) * 4,
            natural=False,
            only_string=0,
            tensions_n=tuple(vn.tensions_n()),
            articulations=[(t0, t1, "staccato")],
        )
    finally:
        player.STACCATO_SHARE = share
    return vn.simulate(ctl)["radiated"], t0 + bow


def _after(p: np.ndarray, f_hz: float, t_stop: float, dt: float) -> float:
    """Fletcher & Sanders' measure: the partial's band, 20 ms levels re its maximum over the 0.5 s
    before the stop, ``dt`` after it."""
    sos = signal.butter(4, [0.97 * f_hz, 1.03 * f_hz], "bandpass", fs=FS, output="sos")
    y = signal.sosfiltfilt(sos, p)
    e = np.convolve(y**2, np.ones(int(0.02 * FS)) / int(0.02 * FS), mode="same")
    lv = 10 * np.log10(e + 1e-30)
    i = int(t_stop * FS)
    return float(lv[i + int(dt * FS)] - lv[i - int(0.5 * FS) : i].max())


def test_an_in_tune_d_on_the_g_string_rings_on_in_the_open_d():
    """Fletcher & Sanders (JASA 41, 1967, Fig. 15): D on the G string's fundamental 17 dB under its
    maximum ~0.25 s after the bowed tone ends (the open D ringing on), A# on the G string's gone at
    ~350 dB/s. In tune (equal temperament sounds within ~4 c of the free open D here) the model's
    D rings on at least as strongly; a semitone off it doesn't."""
    p, ts = _rest_stop(62)
    d = _after(p, vn.OPEN_HZ[1], ts, 0.25)
    p2, _ = _rest_stop(63)
    ds = _after(p2, vn.OPEN_HZ[1] * 2 ** (1 / 12), ts, 0.25)
    assert d > -17.0
    assert ds < -35.0
