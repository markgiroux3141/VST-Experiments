"""Thermal friction at the bow (docs/VIOLIN_PLAN.md, "VN4: the contact"): the rosin's friction
as a function of the contact's temperature, not of the sliding speed.

After Woodhouse, "Bowed string simulation using a thermal friction model", Acta Acustica 89
(2003) 355-368 (W03; web: https://euphonics.org/wp-content/uploads/2022/03/Thermal_bowing.pdf),
from Smith & Woodhouse's rosin measurements: the friction is a plastic yield of the rosin
whose strength falls with temperature, so

- **the friction coefficient depends only on the contact temperature** T (W03 section 2.1),
  mu(T), a property of the rosin: W03 derived it from Smith & Woodhouse's steady-sliding
  measurement on its own rig (Fig. 3: from its value at ambient it "falls approximately
  linearly in the temperature range from ambient up to about 40 [K] above that, then flattens
  out to a constant level", from 1.2 to 0.35: W03 eq. 2's values at rest and at speed).
  ``LAW`` "w03" is that law; "w03_s08" the same shape between S08's levels for the friction
  curve (mu_s 0.8 at ambient, mu_d 0.4 flat: ``engine.Friction``): a contact that never cools
  to ambient never reaches 0.8, so its Helmholtz region sat 1.3-2.5x above S08's measured
  forces (VN4); "steady", the first attempt, calibrated mu(T) on the bowing contact itself so
  that steady sliding gives S08's curve: 6x too shallow (0.0035 / K against W03's 0.021), it
  never let a string stick and slip in Helmholtz motion;
- **the heat** generated is the friction force times the sliding speed, over a contact whose
  area scales with the normal force (W03's simplification: Amontons' law, a coefficient of
  friction), so the heat flux q = mu |dv| / A1, A1 the area per newton;
- **the temperature** follows the heat conducted into the string and the bow (W03 eq. 1's first
  term; its Green's function, Smith & Woodhouse's reference [8], isn't open: here the exact
  mean surface temperature of a uniformly heated disc on two half-spaces that share it, W03's
  "two neighbouring solids", from their Table I's string and bow; its short-time limit is the
  one-dimensional kernel through the effusivities sqrt(k rho c), the only thermal parameter W03
  eq. 3 says the Green's function depends on). W03 eq. 1's other two terms, the heat carried
  by the rosin layer flowing through and its heat capacity, are dropped: with Table I's 1 um
  layer they are ~4 % of the conduction at 0.5 m/s and a few nanoseconds of storage;
- **sticking** is Coulomb's at the temperature reached by the last step (W03 section 3: a
  unique intersection, "no need for any numerical tricks"): stick while the force needed
  stays within mu(T) N, else slip at mu(T) N.

**The bow's hair moves past the contact** (since "Soft playing", docs/VIOLIN_PLAN.md): the
string's side of the contact is the same patch of string all along, but the hair slides past it
at the bow's speed, so each bit of hair is under the hot spot for only ~a / v. W03 eq. 1's
Green's function for "two neighbouring solids" is for the contact as it is; here the bow's
half-space moves at ``bow_speed_m_s`` (Jaeger's moving heat source: the half-space's heat
equation with the motion's advection, dT/dt + v dT/dx = alpha laplace T, averaged over the
disc), the string's stays put. Its Peclet number v a / (2 alpha) is ~100 at 20 cm/s, so the bow
side can't store heat for long: a stationary bow half-space (``bow_speed_m_s`` 0, the VN4
kernel, bit for bit) let the contact creep to 48-50 K above ambient over 3 s at mf's 28 cm/s and
knocked Helmholtz motion into multiple slipping (scripts/violin_soft.py; W03's simulated
contacts ran 17-31 K). One kernel per run: its speed is a reference, as its contact size is.

The kernel is fitted once as a sum of first-order lags (``Kernel``, normalized to 1 at DC)
and stepped exactly per sample; its input is mu |dv| times ``kelvin_per_m_s`` (the steady
temperature per unit mu |dv|), its output the temperature above ambient in kelvin.
"""

from __future__ import annotations

import functools
import math
from dataclasses import dataclass

import numpy as np
from scipy import optimize, special

# W03 Table I: (density kg/m^3, specific heat J/(kg K), conductivity W/(m K))
STRING = (3000.0, 1000.0, 1.4)  # "a string thermally shielded by transferred rosin"
BOW = (600.0, 1680.0, 0.2)  # W03's rod (PMMA-like); a horse hair (keratin) is close
CONTACT_RADIUS_1N_M = 250e-6  # W03 Table I: contact radius at 1 N normal load
REFERENCE_FORCE_N = 0.5  # the kernel's contact size: provisional, mid-region bow force


def effusivity(m: tuple[float, float, float]) -> float:
    rho, c, k = m
    return math.sqrt(k * rho * c)


def disc_impedance(
    s: np.ndarray, a_m: float, m: tuple[float, float, float], v_m_s: float = 0.0
) -> np.ndarray:
    """The mean surface temperature of a disc of radius ``a_m`` heated uniformly on a
    half-space, per unit heat flux (K / (W/m^2)), at complex frequencies ``s``:
    (2 a / k) int_0^inf J1(l)^2 / (l sqrt(l^2 + s a^2 / alpha)) dl (Hankel transform). With
    the half-space sliding past the disc at ``v_m_s``, the wavenumber's direction phi matters
    (advection adds i v k cos(phi) to s): the same integral averaged over phi."""
    if v_m_s:
        return _moving_disc_impedance(np.asarray(s, dtype=complex), a_m, m, v_m_s)
    rho, c, k = m
    alpha = k / (rho * c)
    b2 = np.asarray(s, dtype=complex) * a_m * a_m / alpha
    lc = 200.0
    lam = np.linspace(1e-6, lc, 40_001)
    j1 = special.j1(lam) ** 2 / lam
    f = j1[None, :] / np.sqrt(lam[None, :] ** 2 + b2[:, None])
    body = np.trapezoid(f, lam, axis=1)
    # the tail: J1(l)^2 ~ 1 / (pi l), int_lc^inf dl / (pi l sqrt(l^2 + b^2))
    b = np.sqrt(b2)
    small = np.abs(b) < 1e-9
    tail = np.where(
        small, 1 / (math.pi * lc), np.arcsinh(b / lc) / (math.pi * np.where(small, 1, b))
    )
    return 2 * a_m / k * (body + tail)


def _moving_disc_impedance(
    s: np.ndarray, a_m: float, m: tuple[float, float, float], v_m_s: float
) -> np.ndarray:
    """``disc_impedance`` on a half-space moving at ``v_m_s``: (2 a / k) int dl J1(l)^2 / l
    < (l^2 + s a^2 / alpha + i P l cos phi)^(-1/2) >_phi, P = v a / alpha. Up to l = 200 on a
    fine grid, then J1^2 by its mean 1 / (pi l) on a log grid to 1e7 (the advection term needs
    l up to a few P), the rest as l^-3."""
    rho, c, k = m
    alpha = k / (rho * c)
    pe = v_m_s * a_m / alpha
    n_phi = 64
    cphi = np.cos((np.arange(n_phi) + 0.5) * np.pi / n_phi)  # the mean over [0, pi]
    lam1 = np.linspace(1e-6, 200.0, 8001)
    g1 = special.j1(lam1) ** 2 / lam1
    lam2 = np.geomspace(200.0, 1e7, 3000)
    g2 = 1 / (np.pi * lam2 * lam2)
    out = np.empty(s.size, dtype=complex)
    for i, si in enumerate(s):
        b2 = si * a_m * a_m / alpha
        parts = 0.0
        for lam, g in ((lam1, g1), (lam2, g2)):
            root = np.sqrt(lam[None, :] ** 2 + b2 + 1j * pe * lam[None, :] * cphi[:, None])
            parts = parts + np.trapezoid(g * np.mean(1 / root, axis=0), lam)
        out[i] = parts + 1 / (2 * np.pi * 1e7**2)  # the tail past 1e7: int dl / (pi l^3)
    return 2 * a_m / k * out


@dataclass(frozen=True)
class Kernel:
    """theta(s) / u(s) = sum r / (s + p), normalized to 1 at DC; u = mu |dv| / v0."""

    poles: np.ndarray  # 1/s
    residues: np.ndarray
    fit_rms: float  # relative, over the fitted band
    # the steady temperature above ambient per unit mu |dv| (K s / m); None: the stationary
    # kernel's at the reference force (``kelvin_per_m_s``)
    k_per_m_s: float | None = None

    def step(self, k_s: float) -> tuple[np.ndarray, np.ndarray]:
        """The exact step of each lag with its input held over a step: x+ = e x + w u."""
        e = np.exp(-self.poles * k_s)
        w = self.residues * (1 - e) / self.poles
        return e, w

    def response(self, s: np.ndarray) -> np.ndarray:
        return (self.residues[None, :] / (s[:, None] + self.poles[None, :])).sum(axis=1)


@functools.cache
def kernel(
    force_n: float = REFERENCE_FORCE_N,
    string: tuple[float, float, float] = STRING,
    bow: tuple[float, float, float] = BOW,
    n_poles: int = 30,
    bow_speed_m_s: float = 0.0,
) -> Kernel:
    """The contact's two half-spaces sharing one temperature (their impedances in parallel),
    a disc of W03's radius at ``force_n`` (area proportional to the force), the bow's moving
    past at ``bow_speed_m_s`` (0: standing, the VN4 kernel), fitted with positive lags from 1
    rad/s to 1e8 rad/s, normalized to 1 at DC."""
    a = CONTACT_RADIUS_1N_M * math.sqrt(force_n)
    w = np.geomspace(1.0, 3e7, 160)
    s = 1j * w
    z1, z2 = disc_impedance(s, a, string), disc_impedance(s, a, bow, bow_speed_m_s)
    z = z1 * z2 / (z1 + z2)
    z0 = 1 / (
        1 / disc_impedance(np.array([0.0]), a, string)[0].real
        + 1 / disc_impedance(np.array([0.0]), a, bow, bow_speed_m_s)[0].real
    )
    target = z / z0
    poles = np.geomspace(1.0, 1e8, n_poles)
    basis = 1 / (s[:, None] + poles[None, :])
    wt = 1 / np.abs(target)
    rows = np.vstack(
        [(basis.real * wt[:, None]), (basis.imag * wt[:, None]), 1e3 * (1 / poles)[None, :]]
    )
    rhs = np.concatenate([target.real * wt, target.imag * wt, [1e3]])
    r, _ = optimize.nnls(rows, rhs, maxiter=20_000)
    fit = (basis @ r) / target - 1
    k_per = None if not bow_speed_m_s else z0 / (math.pi * CONTACT_RADIUS_1N_M**2)
    return Kernel(poles, r, float(np.sqrt(np.mean(np.abs(fit) ** 2))), k_per)


def temperature_scale_k(force_n: float = REFERENCE_FORCE_N, v0_m_s: float = 0.2) -> float:
    """Kelvin per unit theta: the steady temperature when mu v = v0 (the calibration's)."""
    a = CONTACT_RADIUS_1N_M * math.sqrt(force_n)
    z0 = 1 / (
        1 / disc_impedance(np.array([0.0]), a, STRING)[0].real
        + 1 / disc_impedance(np.array([0.0]), a, BOW)[0].real
    )
    area_per_n = math.pi * CONTACT_RADIUS_1N_M**2
    return z0 * v0_m_s / area_per_n


def kelvin_per_m_s(force_n: float = REFERENCE_FORCE_N) -> float:
    """The contact's steady temperature above ambient per unit mu |dv| (K s / m)."""
    return temperature_scale_k(force_n, 1.0)


LAW = "w03"
W03_MU = (1.2, 0.35)  # W03 eq. 2 (Smith & Woodhouse's rosin): at rest 0.4 + 0.45 + 0.35; at speed
W03_FALL_K = 40.0  # W03 Fig. 3: the friction's fall from ambient, then flat
W03_KNEE = 0.1  # the knee's rounding, of the fall (provisional: the figure's "flattens out")


def law(kind: str, mu_s: float, mu_d: float, v0_m_s: float):
    """mu(T) for T above ambient in kelvin (the module's docstring)."""
    if kind == "w03":
        mu_s, mu_d = W03_MU
    d_mu = mu_s - mu_d
    if kind in ("w03", "w03_s08"):
        d = W03_KNEE
        norm = d * math.log1p(math.exp(1 / d))

        def mu_w03(t_k: float) -> float:
            x = (1.0 - t_k / W03_FALL_K) / d
            sp = x + math.log1p(math.exp(-x)) if x > 0 else math.log1p(math.exp(x))
            return mu_d + d_mu * d * sp / norm

        return mu_w03
    if kind == "steady":
        scale = temperature_scale_k(v0_m_s=v0_m_s)

        def mu_steady(t_k: float) -> float:
            return mu_of_theta(t_k / scale, mu_d, d_mu)

        return mu_steady
    raise ValueError(kind)


def mu_of_theta(theta: float, mu_d: float, d_mu: float) -> float:
    """The friction coefficient at normalized temperature ``theta`` >= 0: steady sliding on
    the hyperbolic curve mu = mu_d + d_mu v0 / (v0 + v) heats to theta = mu v / v0, so
    mu^2 + (theta - d_mu - mu_d) mu - theta mu_d = 0."""
    b = theta - d_mu - mu_d
    return 0.5 * (-b + math.sqrt(b * b + 4 * theta * mu_d))


def coulomb(dv_free: float, c: float, fn: float, mu: float) -> tuple[float, float, bool]:
    """Friction with a fixed coefficient (W03's Friedlander intersection): dv = dv_free + c F.
    Returns (F, dv, stuck)."""
    lim = mu * fn
    if abs(dv_free) <= c * lim:
        return -dv_free / c, 0.0, True
    f = -math.copysign(lim, dv_free)
    return f, dv_free + c * f, False
