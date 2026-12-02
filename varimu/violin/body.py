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


# where the signature modes are looked for among a measured body's (the strongest, lightest,
# in each band: CNSM's violins peak at ~270 (A0), ~410, ~530 and ~600 Hz)
SIGNATURE_BANDS_HZ = {"A0": (220, 330), "CBR": (360, 450), "B1-": (450, 560), "B1+": (560, 700)}


@dataclass(frozen=True)
class Radiation:
    """A body's radiating areas, scaled from ``with_areas``' provisional ones: A0's (the
    f-holes' air) by ``air``, the other signature modes' by ``plate``, the rest by ``stat``
    times ``(1 + (f / knee_hz)^(2 slope))^(-1/2)``: a plate mode's net volume velocity cancels
    between its cells more as they shrink, so above the knee its monopole area falls as
    f^-slope (the radiation efficiency of plate modes below coincidence: the uncancelled
    strips at the edges radiate)."""

    air: float
    plate: float
    stat: float
    knee_hz: float
    slope: float
    source: str

    def stat_scale(self, f_hz: float) -> float:
        return self.stat / math.sqrt(1.0 + (f_hz / self.knee_hz) ** (2 * self.slope))


def with_areas(
    modes: list[Mode], spec: BodySpec, unit: int, law: Radiation | None = None
) -> list[Mode]:
    """Radiating areas for modes from a measurement (which has none), provisional.

    A mode of modal mass M with shape value phi_b at the bridge has the mass m = M / phi_b^2
    there and the area A = int(phi dS) / phi_b = int(phi dS) sqrt(m / M): a mode light at the
    bridge (strongly driven) moves its plates less per bridge displacement. So each area
    scales with sqrt(m) from a reference: each signature mode's (``spec``: area at its mass)
    for the lightest mode in its band, the statistical rms (``spec.area_stat_m2`` at
    ``spec.mass_stat_kg``) with a seeded sign for the rest, then ``law`` (a body's areas
    fitted to its recordings) when given. A mode named ``residual`` (the modes above the data
    as a compliance) doesn't radiate."""
    g = np.random.default_rng([unit, zlib.crc32(b"violin areas")])
    area = {
        i: spec.area_stat_m2 * math.sqrt(m.mass_kg / spec.mass_stat_kg) * g.standard_normal()
        for i, m in enumerate(modes)
    }
    sig = {m.name: m for m in spec.signature}
    for name, (lo, hi) in SIGNATURE_BANDS_HZ.items():
        inb = [i for i, m in enumerate(modes) if lo <= m.f_hz < hi]
        if inb and name in sig:
            i = min(inb, key=lambda i: modes[i].mass_kg)
            area[i] = sig[name].area_m2 * math.sqrt(modes[i].mass_kg / sig[name].mass_kg)
    if law is not None:
        sig_i = {}
        for name, (lo, hi) in SIGNATURE_BANDS_HZ.items():
            inb = [i for i, m in enumerate(modes) if lo <= m.f_hz < hi]
            if inb and name in sig:
                sig_i[min(inb, key=lambda i: modes[i].mass_kg)] = name
        for i, m in enumerate(modes):
            if i in sig_i:
                area[i] *= law.air if sig_i[i] == "A0" else law.plate
            else:
                area[i] *= law.stat_scale(m.f_hz)
    for i, m in enumerate(modes):
        if m.name == "residual":
            area[i] = 0.0
    return [Mode(m.name, m.f_hz, m.q, m.mass_kg, area[i]) for i, m in enumerate(modes)]


def direct_state_space(modes: list[Mode], distance_m: float = 1.0) -> Body:
    """Modes driven directly at the bridge's top (a measured admittance, bridge included):
    state [x_1, v_1, ...], w = sum x_i."""
    n = len(modes)
    a = np.zeros((2 * n, 2 * n))
    b = np.zeros(2 * n)
    cw = np.zeros(2 * n)
    cp = np.zeros(2 * n)
    dp = 0.0
    for i, m in enumerate(modes):
        w = 2 * math.pi * m.f_hz
        a[2 * i, 2 * i + 1] = 1.0
        a[2 * i + 1, 2 * i] = -w * w
        a[2 * i + 1, 2 * i + 1] = -w / m.q
        b[2 * i + 1] = 1 / m.mass_kg
        cw[2 * i] = 1.0
        # p = rho A x'' / (4 pi r), x'' = a-row . x + F / m: the force's part is the direct
        # term (until 2026-11-30 it was dropped, which gave every mode above a frequency a
        # false -A F / m there and cut each mode's mass line above its resonance)
        g = RHO_AIR * m.area_m2 / (4 * math.pi * distance_m)
        cp += g * a[2 * i + 1]
        dp += g / m.mass_kg
    return Body(a, b, cw, cp, dp)


def with_top_mass(body: Body, mass_kg: float) -> Body:
    """The body with a mass clipped onto the bridge's top (a mute, docs/VIOLIN_PLAN.md "The
    mute"): the strings' force F drives the top and the mass, F_body = F - m w'', so the top's
    admittance becomes Y / (1 + i omega m Y), exactly. w'' = cw A^2 x + (cw A b) F_body (the
    top's acceleration has a direct part in the force: the modes' 1 / m_i at the drive), so
    F_body = (F - m cw A^2 x) / (1 + m cw A b): a rank-one change of A, b, cp and dp."""
    if mass_kg <= 0.0:
        return body
    a, b = body.a, body.b
    g = body.cw @ a @ a  # w'' over the state
    alpha = float(body.cw @ a @ b)  # w'' per force
    d = 1.0 + mass_kg * alpha
    a2 = a - np.outer(b, mass_kg * g / d)
    cp2 = body.cp - body.dp * mass_kg * g / d
    return Body(a2, b / d, body.cw.copy(), cp2, body.dp / d)


def with_mute(body: Body, mass_kg: float, f_hz: float | None = None, q: float = 2.0) -> Body:
    """The body with a mute on the bridge's top (docs/VIOLIN_PLAN.md "The mute"). ``f_hz``
    None: a rigid mass (``with_top_mass``). Else the mute is a mass on a compliant clip (a rubber
    mute), a spring and damper to the top resonating at ``f_hz`` with ``q``: below it the mass
    loads the top, above it the mass decouples. Two states more, the mute's displacement u and
    velocity: m u'' = k (w - u) + c (w' - u'), and the top feels F - k (w - u) - c (w' - u')
    (w' = cw A x: the top's velocity is a state's, the force reaching it only through the modes'
    accelerations)."""
    if mass_kg <= 0.0:
        return body
    if f_hz is None:
        return with_top_mass(body, mass_kg)
    a, b, cw = body.a, body.b, body.cw
    n = a.shape[0]
    wr = 2 * math.pi * f_hz
    k = mass_kg * wr * wr
    c = mass_kg * wr / q
    cwa = cw @ a  # w' over the state
    if abs(float(cw @ b)) > 1e-12:
        raise ValueError("with_mute: the top's displacement has a direct part in the force")
    gx = k * cw + c * cwa  # the clip's force on the top, per body state (u, u' with - signs)
    a2 = np.zeros((n + 2, n + 2))
    a2[:n, :n] = a - np.outer(b, gx)
    a2[:n, n] = b * k
    a2[:n, n + 1] = b * c
    a2[n, n + 1] = 1.0
    a2[n + 1, :n] = gx / mass_kg
    a2[n + 1, n] = -k / mass_kg
    a2[n + 1, n + 1] = -c / mass_kg
    b2 = np.concatenate([b, [0.0, 0.0]])
    cw2 = np.concatenate([cw, [0.0, 0.0]])
    cp2 = np.concatenate([body.cp - body.dp * gx, [body.dp * k, body.dp * c]])
    return Body(a2, b2, cw2, cp2, body.dp)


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


def _response(
    body: Body, f_hz: np.ndarray, c: np.ndarray, deriv: bool, direct: float = 0.0
) -> np.ndarray:
    """c . (s I - A)^-1 b (times s if ``deriv``) plus ``direct``, from the
    eigen-decomposition."""
    ev, vec = np.linalg.eig(body.a)
    left = c @ vec
    right = np.linalg.solve(vec, body.b)
    s = 2j * math.pi * np.asarray(f_hz, dtype=float)
    h = (left * right)[None, :] / (s[:, None] - ev[None, :])
    out = h.sum(axis=1)
    return s * out if deriv else out + direct


def admittance(body: Body, f_hz: np.ndarray) -> np.ndarray:
    """The bridge top's velocity per unit horizontal force (m/s/N), complex."""
    return _response(body, f_hz, body.cw, True)


def radiativity(body: Body, f_hz: np.ndarray) -> np.ndarray:
    """The pressure 1 m away per unit horizontal force at the bridge's top (Pa/N), complex."""
    return _response(body, f_hz, body.cp, False, body.dp)
