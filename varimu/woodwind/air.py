"""The air, the reed and the player that the woodwinds share (docs/WOODWIND_PLAN.md).

One coupled system per sample at 96 kHz:

- **Bore**: plane waves on a staggered 1D grid (pressure at nodes, volume flow between
  them) over any radius profile (Webster's horn equation: node volumes from the section at
  the node, cell masses from the section between nodes), Courant 0.9. Wall losses as a
  series resistance fitted to the visco-thermal sqrt(f) law (a constant plus three
  high-passed parts), scaled as 1 / radius.
- **Reed**: a mass-spring-damper per unit area driven by the pressure difference across it,
  beating on the lay (a stiff contact), the flow through its slit
  U = w h sqrt(2 |dp| / rho) sgn(dp) solved implicitly with the mouthpiece pressure, plus
  the flow the reed sweeps as it moves. The tongue, when on, holds it shut.
- **Tone holes**: side branches at continuous positions (their flow split between the two
  nodes around them), each with its own radius b and chimney t: an acoustic mass
  rho (t + 0.7 b) / (pi b^2) + rho 0.7 b / A plus Bernoulli's quadratic loss through the
  open area A. A is the curtain 2 pi b h between the hole and whatever covers it (a
  finger, a pad) at height h, at most pi b^2. A closed hole leaves its chimney's volume.
- **Bell**: the open end as a radiation mass in parallel with rho c / S, trapezoidal.
- **Sound**: rho / (4 pi) d/dt of every hole's and the bell's outflow (monopoles, 1 m).

The player (``perform``): monophonic, last-note priority. Notes are fingerings of
*controls* (fingers, keys), and each hole follows the controls linked to it (``Keywork``):
an open-standing hole is shut by any of its controls pressed, a closed-standing pad is
lifted by any of them. A key pressed while another is held is legato: the breath stays,
and only the controls that differ move, each with its own lateness (drawn once per
control) and a jitter and speed per move. A key pressed from silence is tongued. A release
with nothing held stops the reed with the tongue; the breath goes after 0.25 s.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
from scipy import signal

from varimu.invented.common import rng

FS_SIM = 96_000
"""The grid's rate."""

COURANT = 0.9
"""c dt / dx (dx = 4.0 mm). At 1 the bare cylinder is exact, but that is the scheme's
stability limit, and every branch hung on a node (a hole's mass) pushes its highest mode
past it. At 0.9 the dispersion is 0.06 cents at 1 kHz, 1.5 cents at 5 kHz."""

RHO = 1.2  # kg/m^3, air at ~20 C
C = 343.0  # m/s, air at ~20 C (a played instrument is warmer: tuning absorbs it)

# The reed: provisional, model knowledge (typical clarinet values, Chaigne & Kergomard,
# "Acoustics of Musical Instruments" 2016, ch. 9; Dalmont et al. JASA 114, 2003).
REED_OPENING_M = 4.0e-4  # H0, the slit at rest
REED_CLOSING_PA = 4000.0  # p_M = K H0, the pressure that shuts the reed statically
REED_WIDTH_M = 12e-3  # the slit's effective width
REED_F_HZ = 2500.0  # the reed's resonance with the lip on it
REED_DAMPING_S = 6000.0  # g in x'' + g x' + ..., mostly the lip (Q 2.6; "Tone" below)
REED_SWEPT_M2 = 0.0  # the reed area whose motion pumps air into the mouthpiece (off: below)
LAY_STIFFNESS = 20.0  # the lay's contact stiffness, times the reed's (numerics: stiff)
CURL_START = 0.0  # the reed starts curling onto the lay below this opening, x H0 (0: off)
# Viscous flow in the reed channel: dp = rho / 2 (U / w h)^2 + 12 mu L U / (w h^3), the
# Bernoulli jet plus Poiseuille friction along the channel (Hirschberg, van de Laar,
# Marrou-Mauriere, Wijnands, Dane, Kruijswijk & Houtsma, "A quasi-stationary model of air
# flow in the reed channel of single-reed woodwind instruments", Acustica 70, 1990). The
# friction takes over as the slit closes, so the flow fades out instead of a corner.
AIR_VISCOSITY = 1.8e-5  # Pa s
REED_CHANNEL_M = 0.0  # L, the channel's length (0: Bernoulli alone); provisional
# The reed rolling onto the lay (2026-12-03; docs/CLARINET_DEPTH_PLAN.md, the order's step 3):
# measured, a real reed's opening is linear in the pressure difference only to ~40 mbar, then bends
# and never shuts at p_M ("the closing is never total"; the stiffness grows "as a result of a
# reduction of the free reed length due to contact with the lay": Dalmont, Gilbert & Ollivier, JASA
# 114, 2003, Sec. 4.3, Fig. 8). With REED_ROLL, below the opening h_c = ROLL_START x H0 the lay adds
# a pressure p_M ROLL_GAIN ((h_c - h) / H0)^2 against closing; both fitted to their Fig. 8's
# opening, rms 0.9 mbar over 0-80 mbar
# (scripts/digitize_dalmont_2003.py; data/datasheets/dalmont_2003_fig8.csv): h_c 0.263 mm and 631
# mbar/mm^2 at H0 0.635 mm, p_M 72 mbar. One embouchure was measured; scaling with H0 and p_M is an
# assumption. Statically the reed then shuts at (1 + ROLL_GAIN ROLL_START^2) p_M = 1.61 p_M, leaving
# 19 % of H0 open at p_M. Off (False, the default): the engine as before, bit for bit.
REED_ROLL = False
ROLL_START = 0.415
ROLL_GAIN = 3.52

# Tone holes: provisional, model knowledge (Keefe JASA 72, 1982; Dalmont et al. 2002).
HOLE_INNER_CORR = 0.7  # x b: the inner end correction
HOLE_OUTER_CORR = 0.7  # x b: the outer (radiation) end correction, on a cylinder's wall
HOLE_LOSS = 1.0  # Bernoulli's coefficient on rho / (2 A^2) U |U| (jet separation)
HOLE_RADIATION = True  # the outer end as a mass in parallel with rho c / A (as the bell)
LISTENER_M = 1.0  # the listener's distance from the bore's middle, abeam (0: in phase, 1 m)
# Viscous loss in each open hole's chimney (with its inner end correction): a tube's series
# resistance R = omega L delta_v / b with the boundary layer delta_v = sqrt(2 mu / (rho
# omega)), so R grows as sqrt(f) (e.g. Keefe, JASA 72, 1982, the series term's real part),
# times HOLE_VISCOUS (1 = the wide-tube theory; 0 = off, the engine as before 2026-11-30, bit
# for bit). The sqrt(f) law is the walls' (``loss_terms``: a constant plus resistances on the
# high-passed flow). Without it the register vent hardly weakened the clarion fingerings'
# first resonance: 10-13 dB over the UNSW clarinet's measured impedance; with it, within ~1 dB
# (scripts/clarinet_impedance_check.py; docs/WOODWIND_PLAN.md, "The clarion's attacks").
HOLE_VISCOUS = 1.0


def hole_loss_terms(
    l_in: np.ndarray, b: np.ndarray, factor: float | None = None
) -> tuple[np.ndarray, np.ndarray]:
    """The open holes' viscous resistance (Pa s / m^3) as (R_0 per hole, R_k per corner and
    hole): R(f) ~ R_0 + sum R_k f^2 / (f^2 + f_k^2) ~ factor L sqrt(4 pi mu f / rho) / b,
    the walls' fitted sqrt(f) shape (``loss_terms``) rescaled; ``factor`` HOLE_VISCOUS unless
    given. In the frequency domain each R_k acts on the flow high-passed at f_k:
    R_k j w / (j w + w_k)."""
    alpha0, alpha_k = loss_terms()
    shape = LOSS_REF_RADIUS_M / VISCOTHERMAL  # loss_terms' fit / shape ~ sqrt(f)
    coef = (
        (HOLE_VISCOUS if factor is None else factor)
        * l_in
        * math.sqrt(4 * math.pi * AIR_VISCOSITY / RHO)
        / b
    )
    return coef * alpha0 * shape, np.outer(alpha_k * shape, coef)


# Wall losses: the visco-thermal law alpha = 3.0e-5 sqrt(f) / a Np/m (a in m; Fletcher &
# Rossing, "The Physics of Musical Instruments", 2nd ed., 8.2), as a constant plus three
# resistances on high-passed flow (corners LOSS_CORNERS_HZ), fitted by NNLS over
# 50 Hz-8 kHz (``loss_terms``). Until 2026-11-29 a two-level stand-in (0.05 Np/m, +0.15
# above 600 Hz) overdamped the clarion's 12th and underdamped its fundamental by ~30 %.
VISCOTHERMAL = 3.0e-5
LOSS_CORNERS_HZ = (150.0, 700.0, 3000.0)
LOSS_REF_RADIUS_M = 7.3e-3  # the radius the fitted alphas hold at (they scale as 1 / a)


def loss_terms() -> tuple[float, np.ndarray]:
    """(alpha_0, alpha_k per corner) in Np/m at LOSS_REF_RADIUS_M: alpha(f) ~ alpha_0 +
    sum alpha_k f^2 / (f^2 + f_k^2) fitted to the visco-thermal law (relative error)."""
    from scipy.optimize import nnls

    f = np.geomspace(50.0, 8000.0, 200)
    target = VISCOTHERMAL * np.sqrt(f) / LOSS_REF_RADIUS_M
    cols = [np.ones_like(f)] + [f * f / (f * f + fk * fk) for fk in LOSS_CORNERS_HZ]
    a = np.stack(cols, axis=1) / target[:, None]
    coef, _ = nnls(a, np.ones_like(f))
    return float(coef[0]), coef[1:]


# Fingers: provisional, model knowledge (orders of magnitude after Almeida, Chow, Smith &
# Wolfe, "The kinetics and acoustics of fingering and note transitions with the flute",
# JASA 126, 2009: key motions take ~10 ms, fingers in one transition differ by up to tens
# of ms, intermediate fingerings are heard).
FINGER_UP_M = 8e-3  # a lifted finger's height over its hole
FINGER_CLOSE_S = 7e-3  # pressing: accelerates into the hole
FINGER_OPEN_S = 10e-3  # releasing: accelerates away from rest
FINGER_BIAS_S = 10e-3  # each control's own lateness, drawn once in [0, this]
FINGER_JITTER_S = 3e-3  # per move: rms
FINGER_SPEED_SPREAD = 0.15  # per move: the duration's relative rms

# Breath and tongue: design choices.
BREATH_GAMMA = (0.47, 0.60)  # p_mouth / p_M at velocity 0 and 1 (fitted, "Tone" below)
BREATH_ON_S = 0.015  # a tongued note: the breath builds behind the tongue
LEGATO_BREATH_S = 0.03  # a legato note's change of blowing pressure
TONGUE_DELAY_S = 0.012  # a tongued note: the tongue leaves the reed this long after the key
TONGUE_MOVE_S = 0.004
BREATH_HOLD_S = 0.25  # after the last release, the breath waits this long, then goes
BREATH_OFF_S = 0.08
BREATH_NOISE = 0.003  # the mouth pressure's turbulence, relative rms, below 2 kHz

# Tone (2026-11-29; docs/WOODWIND_PLAN.md "Tone"): fitted to the Iowa MIS Bb clarinet
# (varimu/woodwind/reference.py) on nine notes by scripts/clarinet_tone.py. The first
# renders were 25-40 dB too bright above 4 kHz (bands rms 21.8 dB re mf). What moved it:
# - BREATH_NOISE 0.02 -> 0.003: the noise floor between harmonics was 30-40 dB over the
#   recordings' (-65 to -84 dB re the strongest) and stirred the reed;
# - BREATH_GAMMA (0.42, 0.75) -> (0.47, 0.60): every note was beating hard (the reed shut a
#   third of each cycle); mf matches at ~0.50, ff at ~0.58;
# - REED_SWEPT_M2 1e-4 -> 0: a rigid one-mode reed striking a rigid lay turns each impact
#   into an impulse of swept flow (7-14 dB of the excess above 4 kHz); a real reed touches
#   down along its length;
# - REED_DAMPING_S 3000 -> 9000 (Q ~1.7: a firm lip), 1-3 dB; since 2026-11-30 6000 (Q 2.6),
#   the user's choice by ear (reed B of three): with the tone holes'
#   viscous loss the tone is no worse (bands rms 7.53 dB re mf, was 7.68) and written B5
#   speaks (scripts/clarinet_reed_fit.py).
# Tried without effect: hole radiation and the listener's geometry (kept: more physical),
# viscous flow in the reed channel (REED_CHANNEL_M), a 192 kHz grid (no aliasing),
# a softer lay (LAY_STIFFNESS). The reed curling onto the lay (CURL_START) made it worse.
# Result: bands rms 6.9 dB re mf, 8.3 re ff; the clarion within a few dB per harmonic, the
# chalumeau's h4-h8 still 5-20 dB rich (the even harmonics the cylinder should suppress).


def hz(midi: float) -> float:
    return 440.0 * 2.0 ** ((midi - 69.0) / 12.0)


@dataclass(frozen=True)
class Bore:
    """The air column from the reed tip (x = 0) to the open end (length_m): its radius
    linear between (profile_x_m, profile_r_m) points, held beyond them; the tone holes'
    positions, radii and chimneys."""

    length_m: float
    profile_x_m: tuple[float, ...]
    profile_r_m: tuple[float, ...]
    hole_x_m: tuple[float, ...]
    hole_b_m: tuple[float, ...]
    hole_t_m: tuple[float, ...]

    def radius(self, x_m: np.ndarray) -> np.ndarray:
        return np.interp(x_m, self.profile_x_m, self.profile_r_m)


@dataclass
class Controls:
    """Per-sample inputs at FS_SIM: the mouth pressure (Pa), the tongue (0 free .. 1 on the
    reed) and each hole's open area (m^2, n x holes); the covers' heights for plots."""

    mouth_pa: np.ndarray
    tongue: np.ndarray
    hole_area_m2: np.ndarray
    hole_h_m: np.ndarray = field(default_factory=lambda: np.zeros((0, 0)))


def hole_area(h_m: np.ndarray, b: float | np.ndarray) -> np.ndarray:
    """A cover at height h over a hole of radius b leaves the curtain 2 pi b h open, at most
    the hole's own area."""
    b = np.asarray(b)
    return np.minimum(math.pi * b * b, 2 * math.pi * b * np.maximum(h_m, 0.0))


def simulate(bore: Bore, ctl: Controls, tract=None) -> dict[str, np.ndarray]:
    """Runs the instrument over the controls. Returns 'radiated' (Pa at 1 m), 'mouthpiece'
    (Pa) and 'reed' (the slit's opening, m), all at FS_SIM. ``tract``: the player's airway
    upstream of the reed (``varimu.woodwind.tract.Tract``; then also 'mouth', Pa), its mean
    pressure held at ``ctl.mouth_pa``; None: the mouth an ideal pressure source (as before)."""
    dt = 1.0 / FS_SIM
    dx = C * dt / COURANT
    n_cells = int(bore.length_m / dx)
    extra = bore.length_m - n_cells * dx
    nn = n_cells + 1  # nodes 0..n_cells
    x_node = np.arange(nn) * dx
    r_node = bore.radius(x_node)
    r_half = bore.radius(x_node[:-1] + dx / 2)
    s_node = math.pi * r_node**2
    s_half = math.pi * r_half**2
    vol = s_node * dx
    vol[0] /= 2
    vol[-1] /= 2
    nh = len(bore.hole_x_m)
    b = np.asarray(bore.hole_b_m)
    t = np.asarray(bore.hole_t_m)
    hole_s = math.pi * b * b
    pos = np.asarray(bore.hole_x_m) / dx
    j = np.floor(pos).astype(int)
    a = pos - j
    if np.any(j < 1) or np.any(j + 1 > n_cells - 1):
        raise ValueError(f"holes must sit inside the bore: {bore.hole_x_m}")
    w_hole = np.zeros((nn, nh))  # a hole's share of each node
    w_hole[j, np.arange(nh)] += 1 - a
    w_hole[j + 1, np.arange(nh)] += a
    vol += w_hole @ (hole_s * t)
    kp = dt * RHO * C * C / vol  # pressure change per unit net inflow
    kp_in = kp[1:-1]
    w_inj = kp[:, None] * w_hole
    w_t = np.ascontiguousarray(w_hole.T)
    # Hole masses and losses per sample (the area moves with the covers).
    ah = np.maximum(ctl.hole_area_m2, 1e-14)
    l_in = RHO * (t + HOLE_INNER_CORR * b) / hole_s
    l_out = RHO * HOLE_OUTER_CORR * b / ah
    l_hole = l_in + l_out
    k_hole = HOLE_LOSS * RHO / (2 * ah * ah)
    if HOLE_VISCOUS:  # u's low-passed parts per corner (the walls' km below)
        r0_h, rk_h = hole_loss_terms(l_in, b)
        r_visc = r0_h + rk_h.sum(axis=0)
        km_h = np.array([[1 - math.exp(-2 * math.pi * fk * dt)] for fk in LOSS_CORNERS_HZ])
        mh = np.zeros((len(LOSS_CORNERS_HZ), nh))
    if HOLE_RADIATION:  # p_o = g (U - Phi_o / L_o), g = 1 / (1 / R_o + dt / L_o)
        g_rad = 1.0 / (ah / (RHO * C) + dt / l_out)
    # Cells: a cell's mass over dt is z / COURANT; wall losses trapezoidal on the constant
    # part, explicit on the high one.
    z_half = RHO * C / s_half
    scale = LOSS_REF_RADIUS_M / r_half
    alpha0, alpha_k = loss_terms()
    a0 = COURANT * alpha0 * dx * scale
    c0 = (1 - a0) / (1 + a0)
    c1 = COURANT / (z_half * (1 + a0))
    km = np.array([[1 - math.exp(-2 * math.pi * fk * dt)] for fk in LOSS_CORNERS_HZ])
    c2 = 2 * COURANT * dx * alpha_k[:, None] * scale[None, :] / (1 + a0)[None, :]
    # Bell: the radiation mass in parallel with rho c / S, trapezoidal with the end node.
    r_end = float(r_node[-1])
    s_end = math.pi * r_end**2
    l_bell = RHO * (0.61 * r_end + extra) / s_end
    r_bell = RHO * C / s_end
    beta = dt / (2 * l_bell)
    kpn = kp[-1]
    den_n = 1 + kpn * beta / 2 + kpn / r_bell
    # Reed.
    w2 = (2 * math.pi * REED_F_HZ) ** 2
    mu = REED_CLOSING_PA / REED_OPENING_M / w2  # mass per unit area
    w2_lay = LAY_STIFFNESS * w2
    g_lay = 2 * math.sqrt(w2_lay)
    gflow = REED_WIDTH_M * math.sqrt(2 / RHO)
    kp0 = float(kp[0])
    h_curl = CURL_START * REED_OPENING_M
    h_roll = ROLL_START * REED_OPENING_M
    roll = w2 * REED_OPENING_M * ROLL_GAIN  # p_M ROLL_GAIN / mu
    visc = 12 * AIR_VISCOSITY * REED_CHANNEL_M / REED_WIDTH_M
    if tract is not None:  # the airway: the bore's scheme on the tract's areas
        from .tract import wall_area_m2, wall_constants

        at = np.asarray(tract.area_m2)
        nt = at.size
        vol_t = at * dx
        vol_t[0] /= 2
        vol_t[-1] /= 2
        kpt = dt * RHO * C * C / vol_t
        at_half = 0.5 * (at[1:] + at[:-1])
        scale_t = LOSS_REF_RADIUS_M / np.sqrt(at_half / math.pi)
        a0_t = COURANT * alpha0 * dx * scale_t
        c0_t = (1 - a0_t) / (1 + a0_t)
        c1_t = COURANT / (RHO * C / at_half * (1 + a0_t))
        c2_t = 2 * COURANT * dx * alpha_k[:, None] * scale_t[None, :] / (1 + a0_t)[None, :]
        wm, wr, wk = wall_constants()
        wall_a = wall_area_m2(tract)
        k_hold = 1 - math.exp(-2 * math.pi * tract.hold_hz * dt)
        pt = np.zeros(nt)
        qt = np.zeros(nt - 1)
        mt = np.zeros((len(LOSS_CORNERS_HZ), nt - 1))
        wv = np.zeros(nt)
        wy = np.zeros(nt)
        ug = ug_lp = 0.0
        out_mouth = np.zeros(ctl.mouth_pa.size)

    n = ctl.mouth_pa.size
    p = np.zeros(nn)
    q = np.zeros(nn - 1)
    m = np.zeros((len(LOSS_CORNERS_HZ), nn - 1))
    u = np.zeros(nh)
    phi = np.zeros(nh)
    phi_o = np.zeros(nh)
    u_hist = np.zeros((ctl.mouth_pa.size, nh))
    bell_hist = np.zeros(ctl.mouth_pa.size)
    u_bell = 0.0
    x = x_prev = 0.0
    out_flow = np.zeros(n)
    out_mp = np.zeros(n)
    out_h = np.zeros(n)
    pm_arr, tongue_arr = ctl.mouth_pa, ctl.tongue
    for i in range(n):
        # Flows from the pressures at step i (half step ahead).
        dq = q - m
        m += km * dq
        q *= c0
        q -= c1 * (p[1:] - p[:-1])
        q -= (c2 * dq).sum(axis=0)
        ph = w_t @ p
        if HOLE_RADIATION:
            lo = l_out[i]
            gr = g_rad[i]
            if HOLE_VISCOUS:
                u = (l_in * u / dt + ph + gr * phi_o / lo + (rk_h * mh).sum(axis=0)) / (
                    l_in / dt + k_hole[i] * np.abs(u) + gr + r_visc
                )
                mh += km_h * (u - mh)
            else:
                den = l_in / dt + k_hole[i] * np.abs(u) + gr
                u = (l_in * u / dt + ph + gr * phi_o / lo) / den
            phi_o += dt * gr * (u - phi_o / lo)
        else:
            lh = l_hole[i]
            phi += dt * ph
            if HOLE_VISCOUS:
                u = (phi + dt * (rk_h * mh).sum(axis=0)) / (
                    lh + dt * (k_hole[i] * np.abs(u) + r_visc)
                )
                mh += km_h * (u - mh)
            else:
                u = phi / (lh + dt * k_hole[i] * np.abs(u))
            phi = lh * u
        if tract is not None:  # the airway's flows and walls from its pressures at step i
            dqt = qt - mt
            mt += km * dqt
            qt *= c0_t
            qt -= c1_t * (pt[1:] - pt[:-1])
            qt -= (c2_t * dqt).sum(axis=0)
            lg, rg = tract.glottis_l, tract.glottis_r
            ug = (lg * ug / dt + pm_arr[i] - pt[0] + rg * ug_lp) / (lg / dt + rg)
            ug_lp += k_hold * (ug - ug_lp)
            wv = (wv + dt / wm * (pt - wk * wy)) / (1 + dt * wr / wm)
            wy += dt * wv
            u_wall = wall_a * wv
        # The reed, from the pressure difference at step i.
        p0 = p[0]
        pm = pm_arr[i] if tract is None else pt[-1]
        tg = tongue_arr[i]
        force = -(pm - p0) / mu - w2 * x
        g = REED_DAMPING_S
        shut = x + REED_OPENING_M
        if shut < 0:
            force -= w2_lay * shut
            g += g_lay
        if h_curl > 0 and shut < h_curl:  # curling onto the lay: the stiffness grows
            d = (h_curl - shut) / h_curl
            force += w2_lay * h_curl * d * d * d / 3
            g += g_lay * d
        if REED_ROLL and shut < h_roll:  # rolling onto the lay (Dalmont et al. 2003, Fig. 8)
            d = (h_roll - shut) / REED_OPENING_M
            force += roll * d * d
        if tg > 0:
            force -= tg * w2_lay * shut
            g += tg * g_lay
        hg = 0.5 * g * dt
        x_new = (2 * x - (1 - hg) * x_prev + dt * dt * force) / (1 + hg)
        u_swept = -REED_SWEPT_M2 * (x_new - x) / dt
        x_prev, x = x, x_new
        # Pressures to step i + 1.
        p[1:-1] -= kp_in * (q[1:] - q[:-1])
        p -= w_inj @ u
        pn0 = p[-1]
        pn1 = (pn0 + kpn * (q[-1] - u_bell - beta * pn0 / 2)) / den_n
        u_bell_new = u_bell + beta * (pn0 + pn1)
        bell_out = 0.5 * (u_bell + u_bell_new) + pn1 / r_bell
        u_bell = u_bell_new
        p[-1] = pn1
        # The mouthpiece node with the reed's flow, implicit: p0' = A + B U.
        base = p0 + kp0 * (u_swept - q[0])
        h = x + REED_OPENING_M
        if tract is None:
            d = pm - base
            kpm = 0.0
        else:  # the mouth node loses the reed's flow, implicit too: pm' = A_m - B_m U
            pt[0] += kpt[0] * (ug - qt[0] - u_wall[0])
            pt[1:-1] -= kpt[1:-1] * (qt[1:] - qt[:-1] + u_wall[1:-1])
            base_m = pt[-1] + kpt[-1] * (qt[-1] - u_wall[-1])
            kpm = kpt[-1]
            d = base_m - base
        if h > 1e-9 and d != 0:
            # a U|U| + c U = d with a = 1 / (w h sqrt(2 / rho))^2, c = viscous + kp0 (+ kpm)
            gg = gflow * h
            c = kp0 + visc / (h * h * h)
            if tract is not None:
                c += kpm
            u_reed = math.copysign(2 * abs(d) / (c + math.sqrt(c * c + 4 * abs(d) / (gg * gg))), d)
        else:
            u_reed = 0.0
        p[0] = base + kp0 * u_reed
        if tract is not None:
            pt[-1] = base_m - kpm * u_reed
            out_mouth[i] = pt[-1]
        out_flow[i] = bell_out + u.sum()
        u_hist[i] = u
        bell_hist[i] = bell_out
        out_mp[i] = p[0]
        out_h[i] = max(h, 0.0)
    if LISTENER_M > 0:  # each source from its own distance and delay, abeam the middle
        t_s = np.arange(n) * dt
        mid = bore.length_m / 2
        xs = list(bore.hole_x_m) + [bore.length_m]
        flows = [u_hist[:, k] for k in range(nh)] + [bell_hist]
        radiated = np.zeros(n)
        for xk, fk in zip(xs, flows, strict=True):
            r = math.hypot(LISTENER_M, xk - mid)
            dk = np.gradient(fk, dt)
            radiated += np.interp(t_s - r / C, t_s, dk, left=0.0) * (LISTENER_M / r)
        radiated *= RHO / (4 * math.pi)
    else:
        radiated = RHO / (4 * math.pi) * np.gradient(out_flow, dt)
    out = {"radiated": radiated, "mouthpiece": out_mp, "reed": out_h}
    if tract is not None:
        out["mouth"] = out_mouth
    return out


# --- the player -------------------------------------------------------------------------


@dataclass(frozen=True)
class Event:
    t_s: float
    midi: int
    on: bool
    vel: float = 0.7  # 0..1, note-ons only


def legato_phrase(
    notes: list[tuple[int, float]], start_s: float = 0.1, vel: float = 0.7, overlap_s: float = 0.01
) -> list[Event]:
    """(midi, seconds) in a row, each key pressed overlap_s before the last is released."""
    ev, t = [], start_s
    for k, (midi, dur) in enumerate(notes):
        ev.append(Event(t, midi, True, vel))
        last = k == len(notes) - 1
        ev.append(Event(t + dur + (0.0 if last else overlap_s), midi, False))
        t += dur
    return sorted(ev, key=lambda e: (e.t_s, e.on))


@dataclass(frozen=True)
class Keywork:
    """How fingerings reach the holes.

    fingering(midi) -> 0 / 1 per control (1 pressed), or None for a note it can't play;
    per hole: ``standing`` 'O' (open until a linked control is pressed) or 'C' (closed until
    one is pressed), ``links`` the controls that move it, ``lift_m`` the cover's height
    when the hole is open (a finger's lift or a pad's). Optional, per hole (empty: none),
    for automatic mechanisms (a saxophone's octave vents): ``requires`` controls of which one
    must also be pressed for the links to move it, ``blocked_by`` controls any of which,
    pressed, keeps it where it stands."""

    n_controls: int
    fingering: Callable[[int], np.ndarray | None]
    standing: tuple[str, ...]
    links: tuple[tuple[int, ...], ...]
    lift_m: tuple[float, ...]
    rng_name: str
    requires: tuple[tuple[int, ...], ...] = ()
    blocked_by: tuple[tuple[int, ...], ...] = ()


class _Track:
    """A per-sample control whose future is rewritten from each event on."""

    def __init__(self, n: int, value: float) -> None:
        self.a = np.full(n, value)

    def ramp(self, t_s: float, dur_s: float, target: float, shape: str = "cos") -> None:
        i0 = min(max(int(round(t_s * FS_SIM)), 0), self.a.size - 1)
        start = self.a[i0]
        nd = max(int(round(dur_s * FS_SIM)), 1)
        s = np.arange(1, nd + 1) / nd
        # "press": accelerates into the end (a finger hitting the hole); "release":
        # accelerates away from rest; else a raised cosine.
        w = s * s if shape in ("press", "release") else 0.5 - 0.5 * np.cos(np.pi * s)
        seg = start + (target - start) * w
        end = min(i0 + nd, self.a.size)
        self.a[i0:end] = seg[: end - i0]
        self.a[end:] = target


def hole_heights(kw: Keywork, pressed: np.ndarray) -> np.ndarray:
    """Each hole's cover height (n x holes) from the controls' pressing (n x controls,
    0 up .. 1 down): an open-standing hole follows its most-pressed control down, a
    closed-standing pad follows its most-pressed control up."""
    out = np.zeros((pressed.shape[0], len(kw.links)))
    for k, (st, links, lift) in enumerate(zip(kw.standing, kw.links, kw.lift_m, strict=True)):
        if not links:
            continue
        most = pressed[:, list(links)].max(axis=1)
        if kw.requires and kw.requires[k]:
            most = np.minimum(most, pressed[:, list(kw.requires[k])].max(axis=1))
        if kw.blocked_by and kw.blocked_by[k]:
            most = most * (1 - pressed[:, list(kw.blocked_by[k])].max(axis=1))
        out[:, k] = lift * (1 - most) if st == "O" else lift * most
    return out


def perform(
    kw: Keywork,
    hole_b_m: tuple[float, ...],
    events: list[Event],
    seconds: float,
    seed: int = 1,
    ideal: bool = False,
    start_midi: int | None = None,
) -> Controls:
    """The player's breath, tongue and controls for the key events (monophonic, last-note
    priority). ``ideal``: every control moves at once in 0.3 ms (the control experiment).
    ``start_midi``: the fingering the hands rest on before the first note (default: the
    first note's, as a player sets the fingers before blowing). Keys the keywork can't
    play are ignored."""
    n = int(round(seconds * FS_SIM))
    playable = [e for e in events if kw.fingering(e.midi) is not None]
    first = next((e.midi for e in playable if e.on), None)
    rest = kw.fingering(start_midi if start_midi is not None else first) if first else None
    rest = np.zeros(kw.n_controls) if rest is None else rest
    tracks = [_Track(n, float(rest[k])) for k in range(kw.n_controls)]
    breath = _Track(n, 0.0)
    tongue = _Track(n, 1.0)
    g = rng(seed, kw.rng_name)
    bias = g.uniform(0.0, FINGER_BIAS_S, kw.n_controls)
    target = np.asarray(rest, dtype=float).copy()
    held: list[int] = []
    sounding = False

    def gamma(vel: float) -> float:
        lo, hi = BREATH_GAMMA
        return (lo + (hi - lo) * min(max(vel, 0.0), 1.0)) * REED_CLOSING_PA

    def move_to(t: float, midi: int) -> None:
        nonlocal target
        new = np.asarray(kw.fingering(midi), dtype=float)
        for k in np.flatnonzero(new != target):
            press = new[k] > 0
            if ideal:
                delay, dur = 0.0, 3e-4
            else:
                delay = max(0.0, bias[k] + FINGER_JITTER_S * g.standard_normal())
                base = FINGER_CLOSE_S if press else FINGER_OPEN_S
                dur = base * max(0.3, 1 + FINGER_SPEED_SPREAD * g.standard_normal())
            tracks[k].ramp(t + delay, dur, new[k], "press" if press else "release")
        target = new

    vel_of: dict[int, float] = {}
    for e in sorted(playable, key=lambda e: (e.t_s, e.on)):
        if e.on:
            vel_of[e.midi] = e.vel
            held = [h for h in held if h != e.midi] + [e.midi]
            move_to(e.t_s, e.midi)
            if sounding:
                breath.ramp(e.t_s, LEGATO_BREATH_S, gamma(e.vel))
            else:
                breath.ramp(e.t_s, BREATH_ON_S, gamma(e.vel))
                tongue.ramp(e.t_s + TONGUE_DELAY_S, TONGUE_MOVE_S, 0.0)
                sounding = True
        else:
            was = held[-1] if held else None
            held = [h for h in held if h != e.midi]
            if e.midi != was:
                continue
            if held:
                move_to(e.t_s, held[-1])
                breath.ramp(e.t_s, LEGATO_BREATH_S, gamma(vel_of[held[-1]]))
            else:
                tongue.ramp(e.t_s, TONGUE_MOVE_S, 1.0)
                breath.ramp(e.t_s + BREATH_HOLD_S, BREATH_OFF_S, 0.0)
                sounding = False
    noise = signal.sosfilt(
        signal.butter(2, 2000 / (FS_SIM / 2), output="sos"),
        rng(
            seed, kw.rng_name.replace("fingers", "breath").replace("keys", "breath")
        ).standard_normal(n),
    )
    noise /= max(float(np.sqrt(np.mean(noise**2))), 1e-30)
    mouth = breath.a * (1 + BREATH_NOISE * noise)
    pressed = np.stack([tr.a for tr in tracks], axis=1)
    h = hole_heights(kw, pressed)
    return Controls(mouth, tongue.a, hole_area(h, np.asarray(hole_b_m)), h)


# --- pitch ------------------------------------------------------------------------------


def pitch_hz(x: np.ndarray, fs: float, f_guess: float) -> float:
    """The mean period between upward zero crossings of x low-passed under 2 f_guess."""
    sos = signal.butter(4, min(1.6 * f_guess, 0.45 * fs) / (fs / 2), output="sos")
    y = signal.sosfiltfilt(sos, x - np.mean(x))
    k = np.flatnonzero((y[:-1] < 0) & (y[1:] >= 0))
    if k.size < 3:
        return float("nan")
    t = k + y[k] / (y[k] - y[k + 1])
    return float(fs / np.mean(np.diff(t)))


def yin_track(
    x: np.ndarray,
    fs: float,
    fmin: float = 100.0,
    fmax: float = 1000.0,
    frame_s: float = 0.02,
    hop_s: float = 0.002,
    thresh: float = 0.15,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(t, f0 Hz or nan, rms) per frame: YIN's cumulative mean normalized difference."""
    w = int(frame_s * fs)
    hop = int(hop_s * fs)
    lmax = int(fs / fmin)
    lmin = int(fs / fmax)
    ts, fs_out, rms = [], [], []
    for s in range(0, x.size - w - lmax, hop):
        fr = x[s : s + w + lmax]
        a = fr[:w]
        d = np.array([np.sum((a - fr[t : t + w]) ** 2) for t in range(lmax + 1)])
        cm = d[1:] * np.arange(1, lmax + 1) / np.maximum(np.cumsum(d[1:]), 1e-30)
        cm = np.concatenate([[1.0], cm])
        cand = np.flatnonzero(cm[lmin:] < thresh)
        f0 = float("nan")
        if cand.size:
            t = lmin + cand[0]
            while t + 1 < cm.size and cm[t + 1] < cm[t]:
                t += 1
            if 1 <= t < cm.size - 1:
                den = cm[t - 1] - 2 * cm[t] + cm[t + 1]
                t = t + (0.5 * (cm[t - 1] - cm[t + 1]) / den if den != 0 else 0.0)
            f0 = fs / t
        ts.append((s + w / 2) / fs)
        fs_out.append(f0)
        rms.append(float(np.sqrt(np.mean(a * a))))
    return np.array(ts), np.array(fs_out), np.array(rms)
