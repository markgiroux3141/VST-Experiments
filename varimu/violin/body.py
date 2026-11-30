"""The violin's body seen from the bridge (docs/VIOLIN_PLAN.md, "The body").

The bridge's top is a mass on the rocking stiffness of the bridge (its feet on the top
plate), and the body is modes driven at the bridge's foot:

    m_t w_t'' = F - k_r (w_t - w_b) - c_r (w_t' - w_b')
    m_i x_i'' + m_i (w_i / Q_i) x_i' + m_i w_i^2 x_i = k_r (w_t - w_b) + c_r (w_t' - w_b'),
    w_b = sum x_i

F is the strings' horizontal pull at the top. The rocking bridge on the body's admittance
makes the "bridge hill" (Woodhouse, Acta Acustica 91, 2005). The modes:
- **the signature modes** (A0, CBR, B1-, B1+): measured frequencies, dampings and masses
  (``SIGNATURE``);
- **the statistical modes** above them: a violin's high modes are too dense and too
  individual to list, so they are drawn per instrument (``unit``) from published averages:
  their spacing, damping and mean effective mass at the bridge (Woodhouse & Langley 2012's
  statistical admittance). A unit is one violin.

The sound is the radiated pressure 1 m away: each mode a monopole of an effective area
(p = rho A_i x_i'' / (4 pi r)), the A0 air mode the f-holes' volume flow. Provisional
(the directivity of a real violin above ~1 kHz is ragged; ``radiation``).
"""

from __future__ import annotations

import math
import zlib
from dataclasses import dataclass

import numpy as np

from .engine import Body

RHO_AIR = 1.2


@dataclass(frozen=True)
class Mode:
    name: str
    f_hz: float
    q: float
    mass_kg: float  # effective mass at the bridge's foot (horizontal drive)
    area_m2: float  # effective radiating area (signed: its phase against the others)


@dataclass(frozen=True)
class BodySpec:
    signature: tuple[Mode, ...]
    stat_from_hz: float
    stat_to_hz: float
    spacing_hz: float  # mean spacing of the statistical modes
    q_stat: float
    mass_stat_kg: float  # a statistical mode's effective mass at a mean mode shape
    area_stat_m2: float  # rms effective radiating area of a statistical mode
    bridge_mass_kg: float
    bridge_f_hz: float  # the bridge's rocking resonance on a rigid foot
    bridge_q: float


def unit_modes(spec: BodySpec, unit: int) -> list[Mode]:
    """The signature modes plus one violin's draw of the statistical ones."""
    g = np.random.default_rng([unit, zlib.crc32(b"violin body")])
    modes = list(spec.signature)
    f = spec.stat_from_hz
    while True:
        # spacings from a Rayleigh law (repelling neighbours, the GOE's Wigner surmise)
        f += spec.spacing_hz * g.rayleigh(math.sqrt(2 / math.pi))
        if f > spec.stat_to_hz:
            break
        # |mode shape|^2 at the bridge is exponential (mean 1): the mass is the mean's over it
        mass = spec.mass_stat_kg / max(g.chisquare(2) / 2, 0.02)
        area = spec.area_stat_m2 * g.standard_normal()
        q = spec.q_stat * math.exp(0.2 * g.standard_normal())
        modes.append(Mode(f"m{len(modes)}", f, q, mass, area))
    return modes


def state_space(spec: BodySpec, modes: list[Mode], distance_m: float = 1.0) -> Body:
    """State [x_1, v_1, ..., x_n, v_n, w_t, v_t]."""
    n = len(modes)
    dim = 2 * n + 2
    a = np.zeros((dim, dim))
    b = np.zeros(dim)
    cw = np.zeros(dim)
    cp = np.zeros(dim)
    wb = 2 * math.pi * spec.bridge_f_hz
    k_r = spec.bridge_mass_kg * wb * wb
    c_r = spec.bridge_mass_kg * wb / spec.bridge_q
    it, ivt = 2 * n, 2 * n + 1
    # F_b = k_r (w_t - sum x) + c_r (v_t - sum v): its row over the state
    fb = np.zeros(dim)
    fb[it], fb[ivt] = k_r, c_r
    for i in range(n):
        fb[2 * i] -= k_r
        fb[2 * i + 1] -= c_r
    for i, m in enumerate(modes):
        w = 2 * math.pi * m.f_hz
        a[2 * i, 2 * i + 1] = 1.0
        a[2 * i + 1, 2 * i] = -w * w
        a[2 * i + 1, 2 * i + 1] = -w / m.q
        a[2 * i + 1] += fb / m.mass_kg
        cp += RHO_AIR * m.area_m2 / (4 * math.pi * distance_m) * a[2 * i + 1]
    a[it, ivt] = 1.0
    a[ivt] -= fb / spec.bridge_mass_kg
    b[ivt] = 1.0 / spec.bridge_mass_kg
    cw[it] = 1.0
    return Body(a, b, cw, cp)


def _response(body: Body, f_hz: np.ndarray, c: np.ndarray, deriv: bool) -> np.ndarray:
    """c . (s I - A)^-1 b (times s if ``deriv``) from the eigen-decomposition."""
    ev, vec = np.linalg.eig(body.a)
    left = c @ vec
    right = np.linalg.solve(vec, body.b)
    s = 2j * math.pi * np.asarray(f_hz, dtype=float)
    h = (left * right)[None, :] / (s[:, None] - ev[None, :])
    out = h.sum(axis=1)
    return s * out if deriv else out


def admittance(body: Body, f_hz: np.ndarray) -> np.ndarray:
    """The bridge top's velocity per unit horizontal force (m/s/N), complex."""
    return _response(body, f_hz, body.cw, True)


def radiativity(body: Body, f_hz: np.ndarray) -> np.ndarray:
    """The pressure 1 m away per unit horizontal force at the bridge's top (Pa/N), complex."""
    return _response(body, f_hz, body.cp, False)
