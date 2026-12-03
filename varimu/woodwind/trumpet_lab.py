"""Held trumpet notes with any lip, measured at the cup and at 1 m (docs/TRUMPET_PLAN.md, TP2).

The flute's ``flute_lab`` for the trumpet: a note blown steadily on ``lips.simulate`` (the fast
engine) with a ``lips.Lip``, a lip-tension ratio and a mouth pressure, and its figures: whether
its own partial speaks, its pitch, the cup's and the radiated harmonics, the bands, the lips'
open share, the threshold.

The horn is the 2026-11-29 trumpet's (``trumpet.Geometry``): OpenWInD's bore, the valve loops
tuned on the input impedance (lip-independent: 217.5 / 117.7 / 325.6 mm, the fit's values,
valid since air.py's shared constants are unchanged), the main slide at its played-pitch fit
(-12.8 mm, to be re-tuned once the lips settle).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from . import brass, lips, radiation
from . import reference as ref
from . import trumpet as tr
from .brass import FS_SIM, Event, hz, pitch_hz

GEO = tr.Geometry(
    loops_m=(0.21747624830330167, 0.11773997060675694, 0.3256416911230817),
    lip_mu=7.333729968577222,
    slide_m=-0.012802185008159175,
)
_NET: dict = {}

# The trumpet's lip since 2026-12-02 (the user: "2 lip is definitely better"): Fable's prototype
# `fable_w10` (docs/fable/TRUMPET_LIP_FABLE.md, its section 2.3 has every value's source): Adachi &
# Sato 1996's two-dimensional trumpet lip (ATR TR-H-177 Table I: L 4 mm, d 2 mm, x_rest 1 mm,
# m = 1.5 / ((2 pi)^2 f) kg per pair -> 678 / f kg/m^2 per face, Q 3, rest opening 0.2 mm, the
# swing's swept flow Eq. 6) with a stiff, lossy collision (100 x the opening's spring, Q 3:
# provisional, sized for Boutin 2015's ~10 % closure) and no channel force while the lips touch;
# channel width 10 mm (provisional, between Adachi & Sato's 7 and Boutin's 11-15 mm). Thresholds
# unfitted: 7.3 / 7.3 / 7.5 / 8.7 / 13.8 Pa/Hz at written C4 / G4 / C5 / G5 / C6 against Fletcher &
# Tarnopolsky's professional's 7 (the top too hard: open).
# Since 2026-12-03 (the user: "I definitely like the smooth lip closure"): the channel's area
# w h (h / (h + h_s))^0.5, Fletcher & Tarnopolsky's S ~ x^1.5 (JASA 105, 1999, eq. 3) near closure,
# so the flow has no corner as the lips close (the sizzle: docs/TRUMPET_PLAN.md "The sizzle");
# h_s 100 um provisional (model knowledge: the lips' rounded contact). -6 / -8 dB at 8-16 / 16-24
# kHz on a soft C4, pitch +3-6 c.
LIP = lips.Lip(
    mu_hz=678.0,
    q=3.0,
    width_m=10e-3,
    k_m_hz=0.0,
    h_offset_m=2e-4,
    smooth_m=1e-4,
    area_exp=1.5,
    swing_len_m=4e-3,
    thick_m=2e-3,
    x_rest_m=1e-3,
    q_closed=0.0,
    chan_closed=0.0,
    contact_k=100.0,
    contact_q=3.0,
    swing_sweep_m=4e-3,
)


def net_for(geo: tr.Geometry = GEO) -> tuple[brass.Horn, brass.Network]:
    horn = geo.horn()
    if horn not in _NET:
        _NET[horn] = brass.build(horn)
    return horn, _NET[horn]


# The bell's radiation from its 3D solution (docs/TRUMPET_PLAN.md, TP6): the horn cut at 20 mm
# radius, the BEM's load and the pressure at Iowa's microphone (5 ft on axis, assumed). The
# trumpet's bell since 2026-12-03 (the user: "bell definitely sounds better, a more rounded
# sound"); ``blow(..., rad=None)`` is brass.py's L || R and monopole with the on-axis shelf, kept
# only for comparisons with tools built on it (lip_analysis).
RAD = radiation.Radiation()


def written(name: str) -> int:
    """Written note name -> concert MIDI."""
    return tr.midi_of(name) - tr.WRITTEN_SHIFT


@dataclass
class Held:
    midi: int
    speaks: bool
    cents: float  # played pitch re equal temperament (nan when it doesn't speak)
    cup_rms_pa: float
    rad_rms_pa: float
    open_share: float  # the share of the cycle the lips are open
    h_peak_mm: float  # the lips' largest opening
    cup: ref.Tone
    rad: ref.Tone
    out: dict | None = None


def blow(
    lip: lips.Lip,
    midi: int,
    ratio: float,
    mouth_pa: float,
    seconds: float = 0.6,
    geo: tr.Geometry = GEO,
    keep: bool = False,
    t0: float | None = None,
    nl: float = 0.0,
    rad: radiation.Radiation | None = RAD,
) -> Held:
    """One note held: tongued at 10 ms, the breath ``mouth_pa``, the lips' resonance ``ratio``
    times the note; measured from ``t0`` (default: the second half) to the end."""
    valves, _ = tr.note(geo, midi)
    ev = [Event(0.01, midi, True, 0.5), Event(seconds + 1.0, midi, False)]
    chart = brass.Chart(tr.N_VALVES, lambda m: (valves, ratio * hz(midi)), "trumpet lab")
    ctl = brass.perform(chart, ev, seconds, ideal=True)
    ctl.mouth_pa = ctl.mouth_pa / max(float(ctl.mouth_pa.max()), 1e-9) * mouth_pa
    horn, net = net_for(geo)
    out = lips.simulate(horn, ctl, lip, net, nl=nl, radiation=rad)
    a = int((seconds / 2 if t0 is None else t0) * FS_SIM)
    cup = out["mouthpiece"][a:]
    rad = out["radiated"][a:]
    ac = cup - cup.mean()
    f = pitch_hz(cup, FS_SIM, hz(midi)) if np.sqrt(np.mean(ac**2)) > 100.0 else float("nan")
    ok = bool(np.isfinite(f) and abs(1200 * math.log2(f / hz(midi))) < 150)
    return Held(
        midi=midi,
        speaks=ok,
        cents=1200 * math.log2(f / hz(midi)) if ok else float("nan"),
        cup_rms_pa=float(np.sqrt(np.mean(ac**2))),
        rad_rms_pa=float(np.std(rad)),
        open_share=float(np.mean(out["lips"][a:] > 1e-9)),
        h_peak_mm=float(np.max(out["h"][a:]) * 1e3),
        cup=ref.tone(cup, FS_SIM, hz(midi)),
        rad=ref.tone(rad, FS_SIM, hz(midi)),
        out=out if keep else None,
    )


def threshold_pa(lip: lips.Lip, midi: int, ratio: float, steps: int = 8) -> float:
    """The lowest steady mouth pressure at which the note speaks (bisection in log pressure
    between 1 and 60 Pa/Hz times f)."""
    f = hz(midi)
    lo, hi = 1.0 * f, 60.0 * f
    for _ in range(steps):
        mid = math.sqrt(lo * hi)
        if blow(lip, midi, ratio, mid, seconds=0.5).speaks:
            hi = mid
        else:
            lo = mid
    return hi


def iowa(dyn: str = "mf") -> dict[int, ref.Tone]:
    return ref.reference_tones(dyn, ref.TRUMPET, verify_cents=60)


def with_mu(lip: lips.Lip, mu: float) -> lips.Lip:
    return replace(lip, mu=mu)
