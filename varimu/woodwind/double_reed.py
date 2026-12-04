"""The double reed on the woodwind engine (docs/WOODWIND_PLAN.md, "The oboe").

``air.py``'s bore, tone holes, bell and radiation, driven by a double reed instead of a
single one, and a player whose keywork has two things the clarinet's lacks: keys whose
motion another finger can block (the conservatoire oboe's interlocks) and perforated
plates (the half-hole). Kept beside ``air.py`` rather than in it so the clarinet's and
the trumpet's fits (cached by ``air.py``'s bytes) stay valid; the bore / hole / bell
update is ``air.simulate``'s, line for line.

The reed, after Almeida, Vergez & Causse, "Quasistatic nonlinear characteristics of
double-reed instruments" (JASA 121, 2007, 536-546; arXiv:physics/0607011):

- **Opening**: the slit's area S, a mass-spring-damper in area driven by the pressure
  difference across the blades at the duct's constriction, Delta p_c = p_m - p_c:
  S'' + g S' + w_r^2 (S - S0) = -(w_r^2 / k_s) Delta p_c, with the static law
  Delta p_c = k_s (S0 - S) (their eq. 16). The blades beating together are a stiff contact
  (the clarinet's lay, numerics); the tongue on the tip shuts it.
- **Flow**: Bernoulli through the slit, q = S sqrt(2 Delta p_c / rho) (eq. 15), and the
  **pressure recovery** of the conical duct downstream of the constriction (the staple
  as a diffuser): p_r - p_c = C_P rho / 2 (q / S_c)^2 (eqs. 14, 17), with their C_P 0.8
  and constriction S_c 4 mm^2. So p_m - p_r = rho / 2 q |q| (1 / S^2 - C_P / S_c^2) for
  q > 0 (no recovery for a backward jet), solved implicitly with the bore's first node.
  Applied as a lump at the slit: the quasistatic curve between the mouth and the staple's
  output is then their measured one.
- **Closure**: the flow's area is S^2 / (S + S_s) near closure, smooth (a rigid corner
  made buzz on the clarinet and the trumpet). Switched on (SIDE_SHARE), the measured reed's
  closure: the tip's slit (the oscillator, S) closes first and the blades' sides, a share of the
  opening with their own, larger stiffness, keep leaking (``side_area``).
- **The reed's volume**: the cane channel and the blades' compliance as one lumped volume
  at the bore's first node (Plitnik & Strong's "reed cavity", JASA 65, 1979): the one
  value an oboe module tunes on played pitch, as an oboist chooses and places a reed.
"""

from __future__ import annotations

import math
import os
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from scipy import signal

from varimu.invented.common import rng

from . import air
from .air import (  # noqa: F401  (re-exported)
    COURANT,
    FINGER_BIAS_S,
    FINGER_CLOSE_S,
    FINGER_JITTER_S,
    FINGER_OPEN_S,
    FINGER_SPEED_SPREAD,
    FS_SIM,
    HOLE_INNER_CORR,
    HOLE_LOSS,
    HOLE_OUTER_CORR,
    LISTENER_M,
    LOSS_CORNERS_HZ,
    LOSS_REF_RADIUS_M,
    RHO,
    Bore,
    C,
    Controls,
    Event,
    _Track,
    hole_area,
    hz,
    loss_terms,
    pitch_hz,
    yin_track,
)

# Almeida et al. 2007 (above): the measured reed (natural cane, moist air, no lips).
K_S_PA_M2 = 1.04e10  # area stiffness k_s, Pa per m^2 (their Fig. 13, increasing pressure)
P_M_REED_PA = 35e3  # the beating pressure without lips (Fig. 13; ~33 kPa in Fig. 11)
C_P = 0.8  # the staple's pressure recovery coefficient (Fig. 15)
S_C_M2 = 4e-6  # the duct's section at the constriction (Fig. 14)
RECOVERY_FLOOR = 0.1  # numerics: the recovery never cancels more than 90 % of 1 / S^2

# The reed's dynamics with the lips on it: provisional, model knowledge (reeds resonate
# at ~2-3 kHz without lips; web: https://ccrma.stanford.edu/CCRMA/Courses/152/
# woodwinds.html; the lips add mass and damping). Chosen for playability (2026-11-29,
# docs/WOODWIND_PLAN.md "The oboe"): with the clarinet's 2.5 kHz and 9000 1/s, the low
# notes tongued from silence jumped to their octaves (Bb3) or stayed silent (D4); a grid
# over the resonance, damping and p_M found the first register starting at Ob1's mf with a
# lighter damping and a resonance near the bore's tone-hole cutoff (~1.3 kHz), where the
# top notes then fail. So the resonance is the player's per note (``ReedControls.reed_hz``:
# how much lip is on the reed), REED_F_HZ only its default.
REED_F_HZ = 2500.0
REED_DAMPING_S = 3000.0
CONTACT_STIFFNESS = 20.0  # the blades beating together, x the reed's (numerics: stiff)
SMOOTH_S = 0.1  # S_s, the closure's smoothing area, x S0 (provisional)
# The measured closure (2026-12-04, docs/OBOE_DEPTH_PLAN.md "The reed physics, step 1"; 0: off, bit
# for bit). Almeida, Vergez & Causse 2007's Fig. 13 markers, inverted for the slit's area, close
# faster than their linear law from ~0.6 p_M, then hold a small area that shrinks slowly to 47 kPa
# (0.136 -> 0.098 mm^2 over 36-46 kPa): the blades meet at the tip first and the sides keep leaking
# ("very hard to completely close the reed", their Sec. III). Two slits in parallel: the tip's,
# the reed's oscillator S at rest (1 - SIDE_SHARE) S0, and the sides', at rest SIDE_SHARE S0 and
# closing quasi-statically at SIDE_STIFFNESS x k_s under the same pressure difference. Both x the
# lipped opening (an assumption: no lipped reed was measured); a tongue on the tip shuts the sides
# too. Fitted to the rising branch by ``scripts/oboe_reed_physics.py s1``.
SIDE_SHARE = 0.0
SIDE_STIFFNESS = 0.0
# The fit (reports/woodwind/oboe_reed/s1_fit.json): the sides' stiffness from the markers' area
# declining past p_M (53 markers), then their share and the tip's smoothing by least squares on
# the rising branch; the falling branch held out (rms 0.010 l/s, today's smoothing 0.018).
MEASURED_SIDE_SHARE = 0.0778
MEASURED_SIDE_STIFFNESS = 29.7
MEASURED_SMOOTH_S = 0.0655


def use_measured_closure(on: bool = True) -> None:
    """The measured closure on (the fit's three values) or off (today's: no sides, SMOOTH_S 0.1);
    module state, so pool workers must call it too. The embouchure's per-note smoothing (a
    ``ReedControls.smooth_s``) still overrides SMOOTH_S."""
    global SIDE_SHARE, SIDE_STIFFNESS, SMOOTH_S
    if on:
        SIDE_SHARE, SIDE_STIFFNESS = MEASURED_SIDE_SHARE, MEASURED_SIDE_STIFFNESS
        SMOOTH_S = MEASURED_SMOOTH_S
    else:
        SIDE_SHARE, SIDE_STIFFNESS, SMOOTH_S = 0.0, 0.0, 0.1


# ``$VARIMU_OBOE_CLOSURE=measured``: the measured closure on at import (so pool workers and scripts
# such as reed_phrases.py play it too; a candidate to listen to, like ``$VARIMU_OBOE``).
if os.environ.get("VARIMU_OBOE_CLOSURE") == "measured":
    use_measured_closure()


def side_area(s0: float, dpc: float, ks: float, tongue: float = 0.0) -> float:
    """The sides' leak (m^2) at the constriction's pressure difference ``dpc`` (SIDE_SHARE > 0)."""
    return max(SIDE_SHARE * s0 - dpc / (SIDE_STIFFNESS * ks), 0.0) * max(1.0 - tongue, 0.0)


# The blades' swept flow: as the slit's area S moves, the blades displace L_b dS of air into
# the staple (L_b their effective length; 0: off). Below the reed's resonance it is the
# reed's compliance, a volume rho c^2 L_b / k_s at the staple's top; toward the resonance it
# grows, so it pulls the bore's upper resonances down more than the first.
SWEPT_LENGTH_M = 0.0

BREATH_NOISE = 0.003  # relative rms below 2 kHz (the clarinet's fit)
BREATH_ON_S = 0.02
LEGATO_BREATH_S = 0.03
TONGUE_DELAY_S = 0.025  # the tongue lets go once the breath is built (after BREATH_ON_S)
TONGUE_MOVE_S = 0.004
BREATH_HOLD_S = 0.25
BREATH_OFF_S = 0.08
# A tongued attack: the pressure built behind the tongue overshoots the note's and falls
# back after the onset. Fuks & Sundberg ("Blowing pressures in reed woodwind instruments",
# KTH TMH-QPSR 3/1996, Fig. 7: oboe G4 mf) measured the peak 3.0-7.0 cm H2O over the
# steady pressure, the pattern 0.35-0.60 s long; ATTACK_OVER_PA is its middle (5 cm H2O),
# the fall ATTACK_FALL_S provisional (the build-up before the key is compressed into
# BREATH_ON_S). Without it (and with the tongue letting go at 12 ms, before the breath was
# built) the low notes rarely started in their own register: Bb3 at mf at none of ten
# embouchures (two sounded 180-330 c off), with it at seven (2026-11-29,
# docs/WOODWIND_PLAN.md "The oboe").
ATTACK_OVER_PA = 490.0
ATTACK_FALL_S = 0.25
EMBOUCHURE_S = 0.02  # the lips' move on a slur (provisional, the trumpet's LIP_SLUR_S)
# The open holes' viscous loss in their chimneys, ``air.HOLE_VISCOUS``'s law (2026-12-03,
# docs/fable/REEDS_FINDINGS.md R2): 1 = the wide-tube theory, as on the clarinet; 0 = off (the
# engine before 2026-12-03, bit for bit). The vents are the instrument's narrowest holes (the
# half-hole's perforation 1 mm, the octave holes 2.6 mm), and without it the first register's
# resonance they leave under C#5-A5 stood 6-10 dB too strong. On since 2026-12-03 (the user, by
# ear: "holevisc sounds good, let's go with it"; the mid scale at pp 13 -> 19 of 30).
HOLE_VISCOUS = 1.0


def hole_loss_terms(
    l_in: np.ndarray, b: np.ndarray, factor: float | None = None
) -> tuple[np.ndarray, np.ndarray]:
    """``air.hole_loss_terms`` at this module's HOLE_VISCOUS (``reed_rust._tube`` reads it)."""
    return air.hole_loss_terms(l_in, b, HOLE_VISCOUS if factor is None else factor)


def use_hole_viscous(factor: float) -> None:
    """Sets HOLE_VISCOUS (module state: pool workers must call it too)."""
    global HOLE_VISCOUS
    HOLE_VISCOUS = float(factor)


@dataclass(frozen=True)
class Reed:
    """The embouchure's reed: p_m_pa the beating pressure with the lips on it (Almeida et
    al.'s k_s kept, so the rest area S0 = p_m / k_s), volume_m3 the lumped reed volume."""

    p_m_pa: float = P_M_REED_PA
    volume_m3: float = 0.2e-6
    f_hz: float | None = None  # None: REED_F_HZ when simulated
    damping_s: float | None = None  # None: REED_DAMPING_S

    @property
    def s0_m2(self) -> float:
        return self.p_m_pa / K_S_PA_M2


@dataclass
class ReedControls(Controls):
    """``air.Controls`` plus the embouchure per sample: the reed's resonance (Hz: where the
    lips sit), its beating pressure (Pa: how hard they press), the lips' damping (1/s) and
    the closure's smoothing (x S0: how much lip covers the blades); None: the reed's own."""

    reed_hz: np.ndarray | None = None
    p_m_pa: np.ndarray | None = None
    damping_s: np.ndarray | None = None
    smooth_s: np.ndarray | None = None
    # The reed's area stiffness per sample (Pa / m^2; 2026-12-03, docs/OBOE_DEPTH_PLAN.md Option 1:
    # a reed whose rest opening under the lips is set, k_s = p_M / S0); None: K_S_PA_M2, as before.
    k_s_pa_m2: np.ndarray | None = None


def simulate(
    bore: Bore,
    ctl: Controls,
    reed: Reed,
    player: Callable | None = None,
    player_every: int = 480,
) -> dict[str, np.ndarray]:
    """Runs the instrument over the controls (``ReedControls.reed_hz``, when given, is the
    reed's resonance per sample). Returns 'radiated' (Pa at 1 m), 'mouthpiece' (Pa at the
    staple's top), 'reed' (the slit's area, m^2) and 'flow' (m^3/s), at FS_SIM.

    ``player`` (research, 2026-12-03: a player who listens and corrects, docs/WOODWIND_PLAN.md
    "A player who listens"): called every ``player_every`` samples as ``player(i, mouthpiece,
    knobs)`` with the staple's pressure so far (samples 0..i-1 filled) and ``knobs`` the arrays
    the loop reads ("mouth" Pa, "s0" the reed's rest opening m^2 = p_M / K_S, "w2" (2 pi f_r)^2,
    "damping" 1/s), copies the player may change from sample i on. None: as before, bit for bit
    (the Rust loop has no player)."""
    dt = 1.0 / FS_SIM
    dx = C * dt / COURANT
    n_cells = int(bore.length_m / dx)
    extra = bore.length_m - n_cells * dx
    nn = n_cells + 1
    x_node = np.arange(nn) * dx
    r_node = bore.radius(x_node)
    r_half = bore.radius(x_node[:-1] + dx / 2)
    s_node = math.pi * r_node**2
    s_half = math.pi * r_half**2
    vol = s_node * dx
    vol[0] /= 2
    vol[-1] /= 2
    vol[0] += reed.volume_m3
    nh = len(bore.hole_x_m)
    b = np.asarray(bore.hole_b_m)
    t = np.asarray(bore.hole_t_m)
    hole_s = math.pi * b * b
    pos = np.asarray(bore.hole_x_m) / dx
    j = np.floor(pos).astype(int)
    a = pos - j
    if np.any(j < 1) or np.any(j + 1 > n_cells - 1):
        raise ValueError(f"holes must sit inside the bore: {bore.hole_x_m}")
    w_hole = np.zeros((nn, nh))
    w_hole[j, np.arange(nh)] += 1 - a
    w_hole[j + 1, np.arange(nh)] += a
    vol += w_hole @ (hole_s * t)
    kp = dt * RHO * C * C / vol
    kp_in = kp[1:-1]
    w_inj = kp[:, None] * w_hole
    w_t = np.ascontiguousarray(w_hole.T)
    ah = np.maximum(ctl.hole_area_m2, 1e-14)
    l_in = RHO * (t + HOLE_INNER_CORR * b) / hole_s
    l_out = RHO * HOLE_OUTER_CORR * b / ah
    k_hole = HOLE_LOSS * RHO / (2 * ah * ah)
    g_rad = 1.0 / (ah / (RHO * C) + dt / l_out)
    if HOLE_VISCOUS:  # air.simulate's: u's low-passed parts per corner
        r0_h, rk_h = hole_loss_terms(l_in, b)
        r_visc = r0_h + rk_h.sum(axis=0)
        km_h = np.array([[1 - math.exp(-2 * math.pi * fk * dt)] for fk in LOSS_CORNERS_HZ])
        mh = np.zeros((len(LOSS_CORNERS_HZ), nh))
    z_half = RHO * C / s_half
    scale = LOSS_REF_RADIUS_M / r_half
    alpha0, alpha_k = loss_terms()
    a0 = COURANT * alpha0 * dx * scale
    c0 = (1 - a0) / (1 + a0)
    c1 = COURANT / (z_half * (1 + a0))
    km = np.array([[1 - math.exp(-2 * math.pi * fk * dt)] for fk in LOSS_CORNERS_HZ])
    c2 = 2 * COURANT * dx * alpha_k[:, None] * scale[None, :] / (1 + a0)[None, :]
    r_end = float(r_node[-1])
    s_end = math.pi * r_end**2
    l_bell = RHO * (0.61 * r_end + extra) / s_end
    r_bell = RHO * C / s_end
    beta = dt / (2 * l_bell)
    kpn = kp[-1]
    den_n = 1 + kpn * beta / 2 + kpn / r_bell
    # The reed (in area).
    f_fixed = REED_F_HZ if reed.f_hz is None else reed.f_hz
    reed_hz = getattr(ctl, "reed_hz", None)
    f_r = np.full(ctl.mouth_pa.size, f_fixed) if reed_hz is None else reed_hz
    w2_arr = (2 * math.pi * f_r) ** 2
    damping = REED_DAMPING_S if reed.damping_s is None else reed.damping_s
    damp_ctl = getattr(ctl, "damping_s", None)
    smooth = SMOOTH_S
    smooth_ctl = getattr(ctl, "smooth_s", None)
    p_m_ctl = getattr(ctl, "p_m_pa", None)
    ks_ctl = getattr(ctl, "k_s_pa_m2", None)
    ks_arr = K_S_PA_M2 if ks_ctl is None else np.asarray(ks_ctl, dtype=float)
    if p_m_ctl is None:
        s0_arr = np.full(ctl.mouth_pa.size, reed.p_m_pa) / ks_arr
    else:
        s0_arr = p_m_ctl / ks_arr
    s0 = float(s0_arr[0])
    inv_sc2 = C_P / (S_C_M2 * S_C_M2)
    if player is not None:  # the player's own copies of what it may change
        w2_arr = np.array(w2_arr, dtype=float)
        s0_arr = np.array(s0_arr, dtype=float)
        damp_ctl = (
            np.full(ctl.mouth_pa.size, damping) if damp_ctl is None else np.array(damp_ctl, float)
        )
    kp0 = float(kp[0])

    n = ctl.mouth_pa.size
    p = np.zeros(nn)
    q = np.zeros(nn - 1)
    m = np.zeros((len(LOSS_CORNERS_HZ), nn - 1))
    u = np.zeros(nh)
    phi_o = np.zeros(nh)
    u_hist = np.zeros((n, nh))
    bell_hist = np.zeros(n)
    u_bell = 0.0
    s = s_prev = float(s0_arr[0]) * (1.0 - SIDE_SHARE)
    dpc = 0.0  # the pressure difference at the constriction, last step
    out_flow = np.zeros(n)
    out_mp = np.zeros(n)
    out_s = np.zeros(n)
    out_q = np.zeros(n)
    pm_arr, tongue_arr = ctl.mouth_pa, ctl.tongue
    if player is not None:
        pm_arr = np.array(pm_arr, dtype=float)
        knobs = {"mouth": pm_arr, "s0": s0_arr, "w2": w2_arr, "damping": damp_ctl}
    for i in range(n):
        if player is not None and i % player_every == 0:
            player(i, out_mp, knobs)
        dq = q - m
        m += km * dq
        q *= c0
        q -= c1 * (p[1:] - p[:-1])
        q -= (c2 * dq).sum(axis=0)
        ph = w_t @ p
        lo = l_out[i]
        gr = g_rad[i]
        if HOLE_VISCOUS:
            u = (l_in * u / dt + ph + gr * phi_o / lo + (rk_h * mh).sum(axis=0)) / (
                l_in / dt + k_hole[i] * np.abs(u) + gr + r_visc
            )
            mh += km_h * (u - mh)
        else:
            u = (l_in * u / dt + ph + gr * phi_o / lo) / (l_in / dt + k_hole[i] * np.abs(u) + gr)
        phi_o += dt * gr * (u - phi_o / lo)
        # The reed, from the constriction's pressure difference at step i.
        pm = pm_arr[i]
        tg = tongue_arr[i]
        w2 = w2_arr[i]
        s0 = s0_arr[i]
        w2_c = CONTACT_STIFFNESS * w2
        g_c = 2 * math.sqrt(w2_c)
        ks = K_S_PA_M2 if ks_ctl is None else ks_arr[i]
        s0_tip = s0 * (1.0 - SIDE_SHARE) if SIDE_SHARE > 0 else s0
        force = -(w2 / ks) * dpc - w2 * (s - s0_tip)
        g = damping if damp_ctl is None else damp_ctl[i]
        if s < 0:
            force -= w2_c * s
            g += g_c
        if tg > 0:
            force -= tg * w2_c * s
            g += tg * g_c
        hg = 0.5 * g * dt
        s_new = (2 * s - (1 - hg) * s_prev + dt * dt * force) / (1 + hg)
        u_swept = -SWEPT_LENGTH_M * (max(s_new, 0.0) - max(s, 0.0)) / dt
        s_prev, s = s, s_new
        # Pressures to step i + 1.
        p[1:-1] -= kp_in * (q[1:] - q[:-1])
        p -= w_inj @ u
        pn0 = p[-1]
        pn1 = (pn0 + kpn * (q[-1] - u_bell - beta * pn0 / 2)) / den_n
        u_bell_new = u_bell + beta * (pn0 + pn1)
        bell_out = 0.5 * (u_bell + u_bell_new) + pn1 / r_bell
        u_bell = u_bell_new
        p[-1] = pn1
        # The staple's top with the reed's flow, implicit: p0' = base + kp0 q.
        base = p[0] + kp0 * (u_swept - q[0])
        d = pm - base
        sm = smooth if smooth_ctl is None else smooth_ctl[i]
        se = s * s / (s + sm * s0) if s > 0 else 0.0
        if SIDE_SHARE > 0:
            se += side_area(s0, dpc, ks, tg)
        if se > 1e-13 and d != 0:
            inv_s2 = 1.0 / (se * se)
            gq = max(inv_s2 - inv_sc2, RECOVERY_FLOOR * inv_s2) if d > 0 else inv_s2
            aa = 0.5 * RHO * gq
            qr = math.copysign(2 * abs(d) / (kp0 + math.sqrt(kp0 * kp0 + 4 * aa * abs(d))), d)
            dpc = 0.5 * RHO * qr * abs(qr) * inv_s2
        else:
            qr = 0.0
            dpc = d
        p[0] = base + kp0 * qr
        out_flow[i] = bell_out + u.sum()
        u_hist[i] = u
        bell_hist[i] = bell_out
        out_mp[i] = p[0]
        out_s[i] = max(se, 0.0)
        out_q[i] = qr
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
    return {"radiated": radiated, "mouthpiece": out_mp, "reed": out_s, "flow": out_q}


# --- the keywork and the player ----------------------------------------------------------


@dataclass(frozen=True)
class Keys:
    """How fingerings reach the holes, with interlocks and perforations.

    fingering(midi) -> 0 / 1 per control, or None. Per hole: ``standing``
    - 'O': open until any of ``links`` is pressed;
    - 'C': closed until any of ``links`` is pressed, unless any of ``blockers`` is pressed
      (a key another finger's ring holds shut);
    - 'P': a perforation in a plate: open while any of ``links`` holds the plate down and
      none of ``blockers`` (the finger) covers it;
    ``lift_m`` the cover's height when open (a 'P' hole: b / 2, so its curtain is its
    whole area)."""

    n_controls: int
    fingering: Callable[[int], np.ndarray | None]
    standing: tuple[str, ...]
    links: tuple[tuple[int, ...], ...]
    blockers: tuple[tuple[int, ...], ...]
    lift_m: tuple[float, ...]
    rng_name: str


def hole_heights(keys: Keys, pressed: np.ndarray) -> np.ndarray:
    """Each hole's cover height (n x holes) from the controls' pressing (n x controls)."""
    out = np.zeros((pressed.shape[0], len(keys.links)))
    for k, (st, links, block, lift) in enumerate(
        zip(keys.standing, keys.links, keys.blockers, keys.lift_m, strict=True)
    ):
        most = pressed[:, list(links)].max(axis=1) if links else np.zeros(pressed.shape[0])
        free = 1 - pressed[:, list(block)].max(axis=1) if block else 1.0
        if st == "O":
            out[:, k] = lift * (1 - most)
        else:  # 'C' and 'P'
            out[:, k] = lift * most * free
    return out


def perform(
    keys: Keys,
    hole_b_m: tuple[float, ...],
    events: list[Event],
    seconds: float,
    breath_pa: Callable[[int, float], float],
    seed: int = 1,
    ideal: bool = False,
    start_midi: int | None = None,
    reed_hz: Callable[..., float] | None = None,
    reed_pm: Callable[..., float] | None = None,
    reed_damp: Callable[..., float] | None = None,
    reed_smooth: Callable[..., float] | None = None,
    reed_ks: Callable[..., float] | None = None,
) -> ReedControls:
    """``air.perform``'s player (monophonic, last-note priority, legato keeps the breath,
    a note from silence is tongued) on ``Keys``; ``breath_pa(midi, vel)`` the mouth
    pressure a note is blown with; the embouchure for a note, each ``(midi)`` or
    ``(midi, vel)``: ``reed_hz`` and ``reed_pm`` the reed's resonance and beating pressure,
    ``reed_damp`` and ``reed_smooth`` the lips' damping and the closure's smoothing (None: the
    reed's own), ``reed_ks`` the reed's area stiffness (None: K_S_PA_M2), moved over
    EMBOUCHURE_S on a slur."""
    n = int(round(seconds * FS_SIM))
    playable = [e for e in events if keys.fingering(e.midi) is not None]
    first_e = next((e for e in playable if e.on), None)
    first = None if first_e is None else first_e.midi
    rest = keys.fingering(start_midi if start_midi is not None else first) if first else None
    rest = np.zeros(keys.n_controls) if rest is None else rest
    tracks = [_Track(n, float(rest[k])) for k in range(keys.n_controls)]
    breath = _Track(n, 0.0)
    tongue = _Track(n, 1.0)
    emb = {
        k: (f, _arity(f))
        for k, f in (
            ("hz", reed_hz),
            ("pm", reed_pm),
            ("damp", reed_damp),
            ("smooth", reed_smooth),
            ("ks", reed_ks),
        )
        if f is not None
    }

    def at(k: str, midi: int, vel: float) -> float:
        f, two = emb[k]
        return f(midi, vel) if two else f(midi)

    def start(k: str, own: float) -> float:
        return at(k, first, first_e.vel) if k in emb and first_e is not None else own

    lips = _Track(n, start("hz", REED_F_HZ))
    tight = _Track(n, start("pm", 0.0))
    damp = _Track(n, start("damp", REED_DAMPING_S))
    smooth = _Track(n, start("smooth", SMOOTH_S))
    stiff = _Track(n, start("ks", K_S_PA_M2))
    emb_tracks = (("hz", lips), ("pm", tight), ("damp", damp), ("smooth", smooth), ("ks", stiff))
    g = rng(seed, keys.rng_name)
    bias = g.uniform(0.0, FINGER_BIAS_S, keys.n_controls)
    target = np.asarray(rest, dtype=float).copy()
    held: list[int] = []
    sounding = False

    def move_to(t: float, midi: int, vel: float) -> None:
        nonlocal target
        new = np.asarray(keys.fingering(midi), dtype=float)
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
        for k, tr in emb_tracks:
            if k in emb:
                tr.ramp(t, 3e-4 if ideal else EMBOUCHURE_S, at(k, midi, vel))

    vel_of: dict[int, float] = {}
    for e in sorted(playable, key=lambda e: (e.t_s, e.on)):
        if e.on:
            vel_of[e.midi] = e.vel
            held = [h for h in held if h != e.midi] + [e.midi]
            move_to(e.t_s, e.midi, e.vel)
            if sounding:
                breath.ramp(e.t_s, LEGATO_BREATH_S, breath_pa(e.midi, e.vel))
            else:
                steady = breath_pa(e.midi, e.vel)
                breath.ramp(e.t_s, BREATH_ON_S, steady + ATTACK_OVER_PA)
                tongue.ramp(e.t_s + TONGUE_DELAY_S, TONGUE_MOVE_S, 0.0)
                if ATTACK_OVER_PA > 0:
                    breath.ramp(e.t_s + TONGUE_DELAY_S + TONGUE_MOVE_S, ATTACK_FALL_S, steady)
                sounding = True
        else:
            was = held[-1] if held else None
            held = [h for h in held if h != e.midi]
            if e.midi != was:
                continue
            if held:
                move_to(e.t_s, held[-1], vel_of[held[-1]])
                breath.ramp(e.t_s, LEGATO_BREATH_S, breath_pa(held[-1], vel_of[held[-1]]))
            else:
                tongue.ramp(e.t_s, TONGUE_MOVE_S, 1.0)
                breath.ramp(e.t_s + BREATH_HOLD_S, BREATH_OFF_S, 0.0)
                sounding = False
    noise = signal.sosfilt(
        signal.butter(2, 2000 / (FS_SIM / 2), output="sos"),
        rng(seed, keys.rng_name + " breath").standard_normal(n),
    )
    noise /= max(float(np.sqrt(np.mean(noise**2))), 1e-30)
    mouth = breath.a * (1 + BREATH_NOISE * noise)
    pressed = np.stack([tr.a for tr in tracks], axis=1)
    h = hole_heights(keys, pressed)
    return ReedControls(
        mouth,
        tongue.a,
        hole_area(h, np.asarray(hole_b_m)),
        pressed,
        reed_hz=None if reed_hz is None else lips.a,
        p_m_pa=None if reed_pm is None else tight.a,
        damping_s=None if reed_damp is None else damp.a,
        smooth_s=None if reed_smooth is None else smooth.a,
        k_s_pa_m2=None if reed_ks is None else stiff.a,
    )


def _arity(f: Callable[..., float]) -> bool:
    """Whether an embouchure function takes the velocity too: ``f(midi, vel)``."""
    import inspect

    try:
        params = inspect.signature(f).parameters.values()
    except (TypeError, ValueError):
        return False
    pos = [p for p in params if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)]
    return len(pos) >= 2 or any(p.kind == p.VAR_POSITIONAL for p in params)
