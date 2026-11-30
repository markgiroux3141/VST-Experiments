"""The violin (docs/VIOLIN_PLAN.md, "The instrument"): strings, rosin, fingers, bridge and body
with their sources, and ``simulate`` / ``perform`` for the studies.

Sources (docs/VIOLIN_PLAN.md "Sources" has the full citations):
- **D1** Desvages, *Physical modelling of the bowed string and applications to sound
  synthesis*, PhD thesis, Edinburgh 2018, "Table of physical parameters" pp. xxix-xxxi
  (from Pickering 1985 and Percival 2013): linear densities, radii, Young's moduli, the
  rule that only a wound string's core (radius r / 2) bends; the finger's damping.
- **S08** Schoonderwaldt, Guettler & Askenfelt, "An empirical investigation of bow-force
  limits in the Schelleng diagram", Acta Acustica 94, 2008: the plain steel E (0.26 mm, 0.41
  g/m), the Prim D (1.29 g/m), the hyperbolic rosin curve (mu_d 0.4, K 8 cm/s, z0 20 cm/s:
  mu_s 0.8), the strings' measured decays (Table VI), the bow's hair ribbon (10 mm).
- **G** Guettler, "Some typical properties of bowed strings" (knutsacoustics.com): the
  violin's string length 32.8 cm.
- **M** McLennan, PhD thesis, UNSW, Table 8.3: a (baroque-set-up) violin's signature modes
  measured near the bridge's bass foot.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from varimu.woodwind.air import Event

from . import body as bd
from . import engine as en
from . import fd, player

LENGTH_M = 0.328  # G
OPEN_HZ = tuple(440.0 * 2 ** ((m - 69) / 12) for m in player.OPEN_MIDI)
STEEL_E_PA = 200e9  # provisional: model knowledge (a carbon steel's modulus)


@dataclass(frozen=True)
class StringSpec:
    name: str
    rho_l: float  # kg/m
    ei: float  # N m^2
    q1: float  # the fundamental's Q, the string alone
    source: str


def _core_ei(e_pa: float, r_m: float) -> float:
    """D1's rule: a wound string bends by its core, radius r / 2."""
    return e_pa * math.pi * (r_m / 2) ** 4 / 4


STRINGS = (
    StringSpec("G", 2.79e-3, _core_ei(4.79e9, 0.425e-3), 480.0, "D1; Q: S08's D (provisional)"),
    StringSpec("D", 1.61e-3, _core_ei(4.56e9, 0.44e-3), 480.0, "D1; Q: S08 Table VI, monochord D"),
    StringSpec(
        "A", 0.72e-3, _core_ei(19.5e9, 0.30e-3), 700.0, "D1; Q: between S08's D and E (provisional)"
    ),
    # D1's E radius gives ~4800 kg/m^3, not steel: S08's measured plain E instead
    StringSpec(
        "E",
        0.41e-3,
        STEEL_E_PA * math.pi * 0.13e-3**4 / 4,
        945.0,
        "S08 (0.26 mm plain steel); Q: S08 Table VI",
    ),
)
# The high end of a string's loss: T60 at 4 kHz, D1's loss fit (violin A, M = 8, M' = 3)
# evaluated there (Q ~2700); provisional for the other strings.
T60_4K_S = 1.4

FRICTION = en.Friction(0.8, 0.4, 0.20)  # S08's hyperbolic curve
# The bow as a point (spread over the grid's two nearest spacings): the classical bowed string.
# S08's ribbon is 10 mm, but one friction force over 10 mm chatters (secondary slips, 2-3 a
# period): a real ribbon sticks and slips across its width (Pitteroff & Woodhouse), an option.
BOW_WIDTH_M = 0.0
FINGER = en.Finger(
    k_n_m=2.0e5,  # provisional: the pressed finger's grip, stiff enough to stop within ~25 c
    r_n_s_m=30.0,  # D1's finger damping lambda (30 kg/s, "conjectured")
    width_m=0.008,  # provisional: a fingertip's contact with the string
)

BODY = bd.BodySpec(
    signature=(
        # M Table 8.3; A0's row is inconsistent as printed: its mass at the bridge is chosen so
        # its admittance peak is a third of B1-'s (provisional), its area is the f-holes' air
        bd.Mode("A0", 281.0, 18.0, 0.30, 1.2e-2),
        bd.Mode("CBR", 411.0, 29.0, 0.15, 2e-3),
        bd.Mode("B1-", 470.0, 36.0, 0.12, 1.2e-2),
        bd.Mode("B1+", 581.0, 58.0, 0.04, -1.0e-2),
        bd.Mode("M620", 620.0, 26.0, 0.20, 4e-3),
    ),
    # the statistical modes: provisional, model knowledge, to be fitted to a measured
    # admittance (the CNSM dataset, docs/VIOLIN_PLAN.md "Open")
    stat_from_hz=700.0,
    stat_to_hz=12_000.0,
    spacing_hz=55.0,
    q_stat=40.0,
    mass_stat_kg=0.08,
    area_stat_m2=2.5e-3,
    bridge_mass_kg=1.5e-3,
    bridge_f_hz=3000.0,
    bridge_q=3.0,
)


def grids(fs: float = en.FS_SIM) -> list[fd.Grid]:
    out = []
    for s, f0 in zip(STRINGS, OPEN_HZ, strict=True):
        t = s.rho_l * (2 * LENGTH_M * f0) ** 2
        t60_1 = 6.91 * s.q1 / (math.pi * f0)
        out.append(fd.build(LENGTH_M, t, s.rho_l, s.ei, (f0, t60_1, 4000.0, T60_4K_S), fs))
    return out


def tensions_n() -> list[float]:
    return [s.rho_l * (2 * LENGTH_M * f0) ** 2 for s, f0 in zip(STRINGS, OPEN_HZ, strict=True)]


def body(unit: int = 1) -> en.Body:
    return bd.state_space(BODY, bd.unit_modes(BODY, unit))


def simulate(ctl: en.Controls, unit: int = 1) -> dict:
    return en.simulate(grids(), body(unit), FRICTION, FINGER, BOW_WIDTH_M, ctl)


def perform(events: list[Event], seconds: float, seed: int = 1, **kw) -> en.Controls:
    ctl, _ = player.perform(events, seconds, (LENGTH_M,) * 4, seed=seed, **kw)
    return ctl


def to_wav(x: np.ndarray, fs_out: int = 48_000) -> np.ndarray:
    from scipy import signal

    return signal.resample_poly(x, fs_out, en.FS_SIM)
