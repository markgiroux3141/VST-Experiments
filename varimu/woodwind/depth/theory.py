"""The elementary single-reed model on a cylinder: its known answers (CLARINET_DEPTH_PLAN.md D3).

Dimensionless (Taillard & Kergomard, "An analytical prediction of the bifurcation scheme of a
clarinet-like instrument: effects of resonator losses", Acta Acustica 101, 2015, web:
https://arxiv.org/abs/1307.6325, Sec. 2, eqs. 1-7): p = P_mouthpiece / P_M, u = U Z_c / P_M,
gamma = P_mouth / P_M, Dp = gamma - p; u = zeta F(Dp) with F = sgn(Dp) (1 - Dp) sqrt(|Dp|) for
Dp < 1 and 0 beyond (the reed shut); zeta = Z_c w H0 sqrt(2 / (rho P_M)).

On a cylinder with frequency-independent losses (lambda = exp(-2 alpha L) per round trip) and an
ideal open end the system is exactly an iterated map on the outgoing / incoming waves (their
eqs. 9-16): Dp_n = H^-1(K(Dp_{n-1})), H(x) = x + zeta F(x), K(x) = gamma (1 + lambda) -
lambda (x - zeta F(x)). ``map_branches`` follows it up and down in gamma: the exact bifurcation
diagram of that idealization, the reference the engine's cylinder is checked against when its
walls and end are made as close to it as the engine allows.

Thresholds:
- ``static_threshold``: where the static regime goes unstable, f'(Dp) = -beta1 with
  beta1 = mu / zeta, mu = tanh(alpha L) = (1 - lambda) / (1 + lambda) (their eqs. 11-12, 19, 28-29):
  Dp* = (beta1 + sqrt(beta1^2 + 3))^2 / 9, gamma = Dp* + beta F(Dp*) with beta = zeta mu (eq. 17).
  The same as zeta (3 Dp - 1) / (2 sqrt(Dp)) = mu, the first-peak form (1 / z1 = mu) of Dalmont et
  al.'s threshold for any losses represented by the first resonance.
- ``silva_threshold``: the reed's dynamics added (Silva et al., "Interaction of reed and acoustic
  resonator in clarinetlike systems", JASA 124, 2008, web: https://arxiv.org/abs/0810.2870,
  eq. 25): gamma ~ (1 - theta^2) / (3 - theta^2) + 2 Re(Y_e) / (3 sqrt(3) zeta), theta the
  playing frequency over the reed's resonance, Y_e the bore's normalized admittance at the peak.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np


def F(dp: np.ndarray | float) -> np.ndarray:
    """The characteristic per zeta: sgn(Dp) (1 - Dp) sqrt(|Dp|), zero where Dp >= 1."""
    d = np.asarray(dp, dtype=float)
    return np.where(d < 1.0, np.sign(d) * (1.0 - d) * np.sqrt(np.abs(d)), 0.0)


def zeta_of(z_c: float, width_m: float, opening_m: float, p_m_pa: float, rho: float) -> float:
    return z_c * width_m * opening_m * math.sqrt(2.0 / (rho * p_m_pa))


def mu_of_lambda(lam: float) -> float:
    return (1.0 - lam) / (1.0 + lam)


def lambda_of_mu(mu: float) -> float:
    return (1.0 - mu) / (1.0 + mu)


def static_threshold(zeta: float, mu: float) -> float:
    """gamma where the static regime goes unstable (Taillard & Kergomard 2015, eqs. 17, 28-29)."""
    beta1 = mu / zeta
    dp = (beta1 + math.sqrt(beta1 * beta1 + 3.0)) ** 2 / 9.0
    return float(dp + zeta * mu * F(dp))


def silva_threshold(zeta: float, y_e: float, theta: float) -> float:
    """Silva et al. 2008 eq. 25: the first register's threshold with the reed's dynamics."""
    return (1 - theta * theta) / (3 - theta * theta) + 2 * y_e / (3 * math.sqrt(3) * zeta)


def _h_inverse(y: float, zeta: float, x0: float) -> float:
    """x with x + zeta F(x) = y (H is increasing for zeta < 1): Newton from x0, bisection guard."""
    lo, hi = -10.0, 10.0
    x = x0
    for _ in range(60):
        fx = x + zeta * float(F(x)) - y
        if fx > 0:
            hi = min(hi, x)
        else:
            lo = max(lo, x)
        if x < 1.0 and x != 0.0:
            d = 1.0 + zeta * (
                (1 - 3 * x) / (2 * math.sqrt(x))
                if x > 0
                else math.sqrt(-x) + (1 - x) / (2 * math.sqrt(-x))
            )
        else:
            d = 1.0
        step = fx / d if d > 0 else 0.0
        xn = x - step
        if not (lo < xn < hi) or d <= 0:
            xn = 0.5 * (lo + hi)
        if abs(xn - x) < 1e-14:
            return xn
        x = xn
    return x


def iterate(gamma: float, zeta: float, lam: float, dp0: float, n: int) -> np.ndarray:
    """n steps of the map from Dp = dp0 (one step = one round trip, 2L / c)."""
    out = np.empty(n)
    x = dp0
    for k in range(n):
        k_val = gamma * (1 + lam) - lam * (x - zeta * float(F(x)))
        x = _h_inverse(k_val, zeta, x)
        out[k] = x
    return out


def static_dp(gamma: float, zeta: float, mu: float) -> float:
    """The static regime's Dp: gamma = Dp + beta F(Dp) (eq. 17), beta = zeta mu."""
    beta = zeta * mu
    lo, hi = 0.0, max(gamma, 1e-9)
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        if mid + beta * float(F(mid)) > gamma:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


@dataclass
class MapPoint:
    gamma: float
    amplitude: float  # (p_i - p_j) / 2 of the two-state regime, x P_M (0: static)
    period: int  # 1 static, 2 the square wave, >2 doubled / irregular
    beating: bool  # the reed shut in one state (Dp >= 1)


def map_branches(
    zeta: float, lam: float, gammas: np.ndarray, settle: int = 3000, keep: int = 64
) -> dict[str, list[MapPoint]]:
    """The map followed up in gamma (each point from the last's state, the first from a tiny
    perturbation of the static regime) and back down: the static and periodic branches, with
    any hysteresis. A real oscillation never starts from exactly static, so each up point is
    nudged by 1e-9."""
    mu = mu_of_lambda(lam)

    def read(seq: np.ndarray, g: float) -> MapPoint:
        tail = seq[-keep:]
        amp = 0.5 * float(np.max(tail) - np.min(tail))
        if amp < 1e-6:
            return MapPoint(g, 0.0, 1, False)
        period = keep
        for per in (2, 4, 8, 16):
            if np.max(np.abs(tail[per:] - tail[:-per])) < 1e-7:
                period = per
                break
        return MapPoint(g, amp, period, bool(np.max(tail) >= 1.0))

    up, down = [], []
    x = static_dp(float(gammas[0]), zeta, mu)
    for g in gammas:
        seq = iterate(float(g), zeta, lam, x + 1e-9, settle)
        up.append(read(seq, float(g)))
        x = seq[-1]
    for g in gammas[::-1]:
        seq = iterate(float(g), zeta, lam, x, settle)
        down.append(read(seq, float(g)))
        x = seq[-1] if read(seq, float(g)).amplitude > 0 else x
    return {"up": up, "down": down[::-1]}


def lossless_amplitude(gamma: np.ndarray) -> np.ndarray:
    """The lossless map's square wave (zeta < 1): sqrt((3 gamma - 1)(1 - gamma)) below beating
    (gamma 1/2), gamma above, zero under 1/3. From the two-state condition F(gamma - p) =
    F(gamma + p) (Taillard & Kergomard eq. 21 with beta1 = 0); checked against ``map_branches``."""
    g = np.asarray(gamma, dtype=float)
    a = np.sqrt(np.clip((3 * g - 1) * (1 - g), 0, None))
    return np.where(g < 1 / 3, 0.0, np.where(g < 0.5, a, np.where(g < 1.0, g, 0.0)))
