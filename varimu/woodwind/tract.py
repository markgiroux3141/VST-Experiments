"""The player's airway upstream of the reed (docs/WOODWIND_PLAN.md, "The vocal tract").

The reed is loaded by the bore and the player's vocal tract in series (Benade; Fritz & Wolfe,
"How do clarinet players adjust the resonances of their vocal tracts for different playing
effects?", JASA 118(5), 3306-3315, 2005, web: https://arxiv.org/abs/physics/0505195): what drives
the reed is the pressure difference between the mouth and the mouthpiece, and the mouth's
pressure answers the reed's flow through the tract's own impedance. Fritz & Wolfe measured it
in the mouth of 16 clarinettists while they played: "usually three vocal tract resonances, at
typically 0.3, 1.3 and 2.3 kHz", the first "between 200 and 300 Hz" with "an amplitude between
1.8 and 5.6 MPa.s.m-3" (Sec. 3.3); most players hold "a single, highly stable vocal tract
configuration over most of the playing range, except for the altissimo register" (abstract).

The model is theirs (Sec. 4):
- a concatenated-tube tract from the glottis to the lips, here Story's area function (the voice
  model's ``varimu.voice.tract``: Story, Vorperian, Bunton & Durtschi 2018, the adult male, 44
  tubelets; Fritz & Wolfe used Story & Titze's MRI data, 170.4 mm, 44 elements of 4 mm), on the
  engine's grid, with the walls' visco-thermal losses (``air.loss_terms``) scaled by the radius;
- the glottis a slit of 15 mm^2 (an expert's, Sec. 4.6) whose effective length is 4.7 mm (Sec.
  4.2: a mass), the empirical glottal resistance of 1.5 MPa s m^-3 they added to match the peak
  heights (Sec. 4.5), and the subglottal load purely resistive, a 9 mm radius (Sec. 4.3):
  rho c / (pi 9 mm^2);
- the lips sealed round the mouthpiece: the reed's channel is the tract's one opening;
- the walls soft: per unit wall area a mass, a resistance and a stiffness (Sondhi & Schroeter
  1987, the voice model's ``varimu.voice.sim`` WALL_*), which raise the closed tract's lowest
  resonance.

The player holds the mean mouth pressure (the controls' ``mouth_pa`` keeps its meaning, as Li et
al. 2016 measured it): the lungs' pressure is the control plus the glottis' resistive drop on the
mean flow (the flow low-passed at ``hold_hz``), so the tract adds only its acoustic load.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from . import air

FW_SOURCE = "web: https://arxiv.org/abs/physics/0505195 (Fritz & Wolfe 2005, Sec. 4)"
GLOTTIS_AREA_M2 = 15e-6  # an expert's slit (Sec. 4.6)
GLOTTIS_LENGTH_M = 4.7e-3  # its effective length (Sec. 4.2)
GLOTTAL_R = 1.5e6  # Pa s / m^3, the empirical resistance (Sec. 4.5)
SUBGLOTTAL_RADIUS_M = 9e-3  # a purely resistive load (Sec. 4.3)
HOLD_HZ = 4.0  # the player's hold on the mean mouth pressure (provisional: slower than notes)


def wall_constants() -> tuple[float, float, float]:
    from varimu.voice import sim as vs

    return vs.WALL_MASS, vs.WALL_R, vs.WALL_K


@dataclass(frozen=True)
class Tract:
    """Cells from the glottis (index 0) to the mouth at the reed (last), each air.dx long."""

    area_m2: tuple[float, ...]  # per pressure node
    glottis_l: float  # kg / m^4, the slit's mass
    glottis_r: float  # Pa s / m^3, glottal plus subglottal
    hold_hz: float = HOLD_HZ
    vowel: str = ""


def dx_m() -> float:
    return air.C / air.FS_SIM / air.COURANT


def from_story(vowel: str = "ɔ", sections: slice | None = None) -> Tract:
    """Story's adult male tract for a vowel (``varimu.voice.tract.VOWEL_Q``), resampled at the
    engine's cell length (its 44 tubelets of 4.00 mm against the grid's ~3.97 mm)."""
    from varimu.voice import tract as vt

    a_cm2 = vt.area_cm2(vt.MALE, *vt.VOWEL_Q[vowel])
    if sections is not None:
        a_cm2 = a_cm2[sections]
    length = a_cm2.size * vt.MALE.section_m
    n = max(int(round(length / dx_m())), 4)
    x = (np.arange(n) + 0.5) / n * a_cm2.size
    a = np.interp(x, np.arange(a_cm2.size) + 0.5, a_cm2) * 1e-4
    r_sub = air.RHO * air.C / (math.pi * SUBGLOTTAL_RADIUS_M**2)
    return Tract(
        area_m2=tuple(np.maximum(a, 0.05e-4).tolist()),
        glottis_l=air.RHO * GLOTTIS_LENGTH_M / GLOTTIS_AREA_M2,
        glottis_r=GLOTTAL_R + r_sub,
        vowel=vowel,
    )


def impedance(tract: Tract, freqs_hz: np.ndarray) -> np.ndarray:
    """The tract's input impedance at the mouth (Pa s / m^3, complex), as ``air.simulate``
    discretizes it: the nodes' compliances, the cells' masses with the walls' losses, the
    glottis' mass and resistance to the lungs (an acoustic ground; the hold on the mean pressure
    makes the resistance act above ``hold_hz`` only)."""
    dx = dx_m()
    a = np.asarray(tract.area_m2)
    n = a.size
    vol = a * dx
    vol[0] /= 2
    vol[-1] /= 2
    a_half = 0.5 * (a[1:] + a[:-1])
    r_half = np.sqrt(a_half / math.pi)
    mass = air.RHO * dx / a_half
    scale = air.LOSS_REF_RADIUS_M / r_half
    alpha0, alpha_k = air.loss_terms()
    w = 2 * math.pi * np.asarray(freqs_hz)[None, :]
    hp = sum(
        ak * (1j * w) / (1j * w + 2 * math.pi * fk)
        for ak, fk in zip(alpha_k, air.LOSS_CORNERS_HZ, strict=True)
    )
    z_cell = 1j * w * mass[:, None] + 2 * air.C * (scale * mass)[:, None] * (alpha0 + hp)
    hold = (1j * w[0]) / (1j * w[0] + 2 * math.pi * tract.hold_hz)
    z_g = 1j * w[0] * tract.glottis_l + tract.glottis_r * hold
    wm, wr, wk = wall_constants()
    y_wall = wall_area_m2(tract)[:, None] / (1j * w * wm + wr + wk / (1j * w))
    shunt = 1j * w * (vol / (air.RHO * air.C**2))[:, None] + y_wall
    # From the glottis up: the admittance looking toward the lungs at each node.
    y = 1 / z_g + shunt[0]
    for k in range(n - 1):
        y = 1 / (z_cell[k] + 1 / y) + shunt[k + 1]
    return 1 / y


def wall_area_m2(tract: Tract) -> np.ndarray:
    """Each node's wall area (a circle's perimeter over its length; half at the ends)."""
    a = np.asarray(tract.area_m2)
    w = 2 * np.sqrt(math.pi * a) * dx_m()
    w[0] /= 2
    w[-1] /= 2
    return w


def peaks(freqs_hz: np.ndarray, z: np.ndarray) -> list[tuple[float, float]]:
    m = np.abs(z)
    k = np.flatnonzero((m[1:-1] > m[:-2]) & (m[1:-1] >= m[2:])) + 1
    return [(float(freqs_hz[i]), float(m[i])) for i in k]
