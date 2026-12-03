"""The air jet on the woodwind engine (docs/FLUTE_PLAN.md).

A flute's bore driven by a player's air jet instead of a reed. Kept beside ``air.py`` (as
``double_reed.py`` is) so the reeds' fits, cached by ``air.py``'s bytes, stay valid. The
bore, tone holes, foot and radiation follow ``air.simulate``; what differs:

- **The air is the played flute's**: warm, humid and with exhaled CO2, its temperature
  falling along the tube, T = 30.3 - 7.7 x C (x in m from the embouchure, at least the
  room's 21 C; Coltman 1968a as used by Dickens 2007, Woodwind.h's WW_T_*), each node with
  its own sound speed (Cramer 1993) and density (Giacomo), ported from Dickens's
  Acoustics.c. The grid's step is set by the fastest node (Courant 0.9 there).
- **The cork end** is closed: the first node has no outflow but into the bore.
- **The tone holes' corrections are the large-hole formulas** Dickens's model uses for this
  flute (Dalmont et al. 2002 / Nederveen et al. 1998 for the matching and inner lengths;
  Dalmont et al. 2001 for a pad over an open hole), not ``air.py``'s clarinet constants
  (0.7 b), which hold for small holes.
- **The embouchure hole** is a side branch at its place on the head: the riser (a cone from
  the bore to the uncovered window) as a mass with Dickens's corrections, and at its outer
  end the window's radiation, the jet's drive and the flow's separation loss in series.

The jet (Auvray, Ernoult, Fabre & Lagree, JASA 136, 2014, eqs 1-5; Terrien's thesis 2014,
eqs 1.1-1.23; Ernoult's thesis 2016, eq. 2.33; de la Cuadra's thesis 2005):

- Uj from the mouth pressure through the lips' channel: rho lc dUj/dt + rho Uj^2 / 2 = p_m.
- Receptivity (de la Cuadra's measured law): eta0(t) = (h / Uj) v_ac(t), v_ac the window's
  acoustic velocity (its flow over its area).
- Convection and growth: eta(t) = exp(alpha_i W) eta0(t - tau), tau = W / (GAMMA Uj).
- The drive (Verge's flux dipole on a Bickley profile, half-width b = 2 h / 5):
  dp_src = (rho delta_d / W) d/dt [b Uj tanh((eta - y0) / b)], delta_d = (4 / pi) sqrt(2 h W).
- The separation loss at the edge: dp_los = (rho / 2) (v_ac / alpha_vc)^2 sgn(v_ac).
- Breath turbulence: noise on the jet's position (``JetControls.turbulence``, x b); the
  convection delay's jitter (TAU_JITTER) is off since FL1.
- The edge's interaction length (EDGE_AVERAGE), the jet's delay carried from its launch
  (CONVECTION) and the pads' viscous gap (PAD_GAP_VISCOUS): FL1 (docs/FLUTE_PLAN.md).
- Fletcher's dead interval: the jet's first DEAD_M by the lips is shielded from the field.
- The jet's front (FRONT): nothing reaches the edge until the starting jet's head does, then
  the flux into the tube there (Verge's Q_in, its mean included) arrives as the head passes: a
  kick that rings the tube (Fabre et al. 1992; Ernoult's thesis 2016 s. 7.3.1).

The source is explicit (tau is ~40-100 samples at 96 kHz): its d/dt is centred on the
window's half step from the jet's position one sample apart, both read off the window's
velocity history with 4-point Lagrange interpolation.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy import signal

from .air import (  # noqa: F401  (re-exported)
    AIR_VISCOSITY,
    FS_SIM,
    LOSS_CORNERS_HZ,
    LOSS_REF_RADIUS_M,
    VISCOTHERMAL,
    Bore,
    Controls,
    hole_area,
    hz,
    loss_terms,
    pitch_hz,
    yin_track,
)

COURANT = 0.9  # at the fastest node
P_ATM = 101325.0

# The jet: Auvray et al. 2014 Table I and eqs 1-5 (recorder values), Terrien 2014, de la
# Cuadra 2005 (docs/FLUTE_PLAN.md "The jet"). GAMMA spans 0.3-0.5 in the literature
# (0.4: Auvray, Terrien, Coltman 1968 p. 31; 0.3: de la Cuadra ch. 4); ALPHA_I_H 0.2-0.6
# (0.3: Auvray citing de la Cuadra and Blanc; 0.4: Terrien eq. 1.4).
GAMMA = 0.4  # the jet's perturbations convect at GAMMA Uj
# 0.4 since 2026-12-02 (the user chose search v4a's flute by ear: faster speech in a passage;
# FL1 had 0.3). 0.195 since 2026-12-02, later (the user approved Fable's take
# sarabande_ern_level2: docs/fable/FLUTE_TONE_FABLE.md): Ernoult's thesis 2016, s. 7.2.2 and
# Fig. 7.3, this jet-drive model fitted to a recorder's measured amplitudes (provisional for a
# flute's lips); de la Cuadra's thesis 2005, Figs 2.17b and 4.11, measured 0.20-0.25 at the
# flute's Strouhal number. At 0.4 the jet was driven hardest on the soft notes: their reedy,
# nasal tone (the diagnosis, FLUTE_TONE_FABLE.md "The answer").
ALPHA_I_H = 0.195  # their spatial growth rate alpha_i = ALPHA_I_H / h
# The jet's half-width at the edge over the lips' opening: Bickley's 0.4 (b = 2 h / 5, the
# momentum of a Poiseuille exit) or a sharper lip-jet profile's ~0.75 (de la Cuadra saw
# top-hat-like lip jets; the same momentum argument): 0.75 beat 0.4 in FL1's search
# (FLUTE_PLAN.md "FL1"). design: chosen by the search (provisional between the two). 1.3 since
# 2026-12-02 (``flute_h2_study.py --grid profile``, ``search_v7x``): with the aim to ~1 h it gives
# the notes their octave harmonic and speaks 2-3x faster than 1.0; wider (1.6-2.0) purifies the
# tone and loses it again. 0.75 again since 2026-12-02, later (Fable's approved take, on the
# measured growth above: 1.3 was a fix for the over-driven jet's missing octave harmonic).
B_OVER_H = 0.75
ALPHA_VC = 0.6  # the vena contracta of the flow separating at the edge
# The window's flow separates differently by direction (opt-in, 1 = symmetric, as before): for
# the flow of one sign (ue < 0) the vena contracta is ALPHA_VC x ALPHA_VC_RATIO. Air leaving the
# embouchure past the lip plate and the face and air entering past the sharp edge don't separate
# alike; a direction-dependent loss makes even harmonics, which every other nonlinearity here
# (the centred tanh, the symmetric loss) can't (the second octave's h2 7-18 dB under the
# reference with h3-h6 on it). provisional: model knowledge (the ratio fitted,
# ``scripts/flute_jet_shape.py --grid asym``).
ALPHA_VC_RATIO = 1.0
# The drive's sign in the window's equation, with eta = +gain x v_ac (v_ac outward). The loop
# 1 = -JET_SIGN K j w exp(-j w tau) Y meets its phase at tau ~ T / 4 (St ~ GAMMA / 4, the
# normal regime) only for -1; +1 oscillates at tau ~ 3 T / 4 (docs/FLUTE_PLAN.md, "The jet").
JET_SIGN = -1.0
# delta_d as a multiple of Verge's (4 / pi) sqrt(2 h W); Ernoult's thesis (2016) s. 7.2.2
# fitted 2.25 (with GAMMA 0.498, ALPHA_I_H 0.195) to a recorder's measured regimes (s. 7.2.2,
# Fig. 7.3; provisional for a flute's lips). 1.0 (Verge's) until 2026-12-02; 2.25 since, with
# ALPHA_I_H 0.195 (Fable's approved take, docs/fable/FLUTE_TONE_FABLE.md).
DELTA_D_SCALE = 2.25
# de la Cuadra's spread psi (thesis eq. 4.27): the jet's profile at the edge is psi times
# wider than at the lips (a real-time control there; 1: Verge's Bickley jet unchanged).
JET_SPREAD = 1.0
# Fletcher's dead interval (JASA 57, 1975, eq. 5): the first DEAD_M of the jet, by the lips,
# shielded from the acoustic field; the jet's convection and growth act over W - DEAD_M.
DEAD_M = 1.8e-3  # Fletcher's 1.8 mm; 0 left every low note on an aeolian regime
# The receptivity: "cuadra", eta0 = (h / Uj) v_ac (de la Cuadra's measured law, no phase) or
# "fletcher", the jet carried by the air's displacement xi = int v_ac dt with its root held
# at the lips: eta(t) = xi(t) - cosh(alpha_i W) xi(t - tau) (Fletcher 1976 / Fletcher &
# Rossing ch. 16; de la Cuadra's thesis eq. 4.23: Verge kept it "because it fit data better
# than any of the available models").
RECEPTIVITY = "cuadra"
XI_HIGHPASS_HZ = 20.0  # the displacement's integrator forgets below this (numerics: no drift)
# The jet's convection jitter: a transitional lip jet's velocity fluctuates (Verge, "Jet
# formation and jet velocity fluctuations in a flue organ pipe", JASA 95, 1994), so the
# convection delay wanders: tau (1 + TAU_JITTER n(t)), n unit-rms noise below
# TAU_JITTER_HZ. It decorrelates a regime by the jet cycles it spans (ALSO a breathy tone's
# pitch jitter). 0: off.
# FL0 used 0.2 to keep C4 / D4 off aeolian regimes; it was all of FL0's hiss, and it can't
# select regimes quietly (FLUTE_PLAN.md "FL1"): off since FL1, the edge's averaging does it.
TAU_JITTER = 0.0
TAU_JITTER_HZ = 300.0
# The edge's interaction length (FL1; 0 = FL0's point interaction): Verge's
# source injects the jet's flux over the region delta_d around the edge, so the deflection it
# sees is the jet's averaged over EDGE_AVERAGE x delta_d of its length, i.e. over that span of
# convection delays. A boxcar in the jet's delay is a sinc in the jet wave's wavelength: no
# loss where the wave is long (the note) and much where it is as short as delta_d (the upper
# resonances an aeolian regime takes). provisional: model knowledge (the averaging's span).
EDGE_AVERAGE = 1.0
# How the jet's delay follows a changing jet speed (FL1's passage): "arrival" (FL0)
# reads the history tau = W_active / (GAMMA Uj) back with today's Uj, so a quick change of the
# breath (a tongue) jumps the read through the history: a click; "launch" carries each
# perturbation at the convection speed it met along its way (the launch time s solving
# int_s^t GAMMA Uj dt' = W_active), identical at a steady breath.
CONVECTION = "launch"
# A pad near its seat (FL1's passage): the flow squeezing through the gap between
# the pad and the chimney's rim meets a viscous resistance, 12 mu l / (2 pi b lift^3) (plane
# Poiseuille flow through the curtain, l the rim's width), which closes the hole smoothly. Off
# (FL0), the curtain's Bernoulli loss alone stops the hole's air in a sample as the pad seats:
# a water-hammer click at every finger change.
PAD_GAP_VISCOUS = True
# The breath turbulence's spectrum (``JetControls.turbulence``): a one-pole low-pass at TURB_HZ
# on white noise. provisional: model knowledge (FL0 drafted 5 kHz; FL1's 2.5 kHz puts the
# second octave's noise floor near Iowa's at 0.003-0.005 b).
TURB_HZ = 2500.0
# The jet's own turbulence as sound (2026-12-02): the flux the turbulent jet carries into the
# tube fluctuates (Re = Uj h / nu ~ 2000: a transitional jet; the edge's broadband aeroacoustic
# noise). ``TURB_HZ``'s turbulence moves the jet's position, which steers the oscillation (more
# than 0.003 b knocks notes off their register: FL1 item 6); this one adds to the flux at the
# edge, JET_NOISE x b Uj x coloured noise (white through a one-pole low-pass at JET_NOISE_HZ:
# the source's d/dt is then flat above it), gated with the jet's head like the flux itself.
# Without it the model's noise between the harmonics sat 18-22 dB under the reference flutes'
# at 1.5-4 kHz (the user: "nasal", "almost synth"). 0 = off (before 2026-12-02); the level and
# corner are fitted to the reference median's noise floors (design: fitted, the replica can't
# reach them; ``scripts/flute_breath_noise.py``). 0.008 at 1500 Hz since 2026-12-02, later
# (design: fitted on the measured jet growth to the median of Iowa and TinySOL at pp and mf,
# ``scripts/fable_flute_noise.py --grid flux_fine``: 4.4 dB rms over six notes; was 0.06 at
# 700 Hz on the over-driven jet).
JET_NOISE = 0.008
JET_NOISE_HZ = 1500.0
JET_NOISE_POLES = 2  # the low-pass's order (one-pole sections at JET_NOISE_HZ)
# The flux noise's corner follows the jet's Strouhal frequency Uj / h (0 = a fixed corner at
# JET_NOISE_HZ, before 2026-12-02's drive search): a turbulent jet's velocity spectrum scales with
# Uj / h at a fixed relative intensity (Strouhal scaling, e.g. Pope, "Turbulent Flows", 2000,
# s. 5.4: a free shear flow's spectra collapse on the local velocity and width), so the corner is
# JET_NOISE_HZ x (Uj / h) / JET_NOISE_STROUHAL, Uj = sqrt(2 p / rho) from the mouth's pressure,
# the noise's variance kept. On the main flute Uj / h runs from 21,000 / s (C4) to 104,000 (D6);
# JET_NOISE was fitted with one corner on six notes D4-C6, whose median is ~32,000. Clipped to
# 1 / 4 .. 8 x JET_NOISE_HZ, from the controls smoothed over JET_NOISE_SMOOTH_S, in blocks of
# JET_NOISE_BLOCK samples (the noise column both engines read: no engine change). 32,000 since
# 2026-12-02, the user's choice of the drive search's candidate (docs/FLUTE_PLAN.md "The drive
# search, the noise's corner and the vibrato"); 0 before.
JET_NOISE_STROUHAL = 32000.0
JET_NOISE_SMOOTH_S = 0.01
JET_NOISE_BLOCK = 64
# The flux noise made where the jet crosses the edge (False = stationary, before 2026-12-02):
# weighted by sech^2((eta - y0) / b), the share of the jet's profile at the edge, so it pulses
# once a period with the tone (Chafe, ICASSP 1990, "Pulsed noise in self-sustained
# oscillations of musical instruments"; a stationary noise beside a periodic tone is a
# synthesizer's breath patch). On since 2026-12-02 (flute_jet_shape.py, flute_breath_noise.py
# --grid pulsed: the same level 0.06 then fits within 1.8 dB rms, the deflection saturated).
JET_NOISE_PULSED = True
# The jet's deflection saturates (0 = linear, before 2026-12-02): eta -> s tanh(eta / s), s =
# ETA_SAT x b. The linear deflection swings 2-3.5 b past the edge on the searched cells, so the
# flux b Uj tanh((eta - y0) / b) clips for most of a period, a square wave whose transitions'
# steepness makes a flat h4-h6 plateau over a weak h2 (the user's "nasal", "almost synth"); a
# real jet's lateral excursion saturates as it rolls into vortices (provisional: model
# knowledge; the scale is fitted, ``scripts/flute_jet_shape.py``).
# 1.5 for part of 2026-12-02 (the low register's h2-h6 2.6 -> 1.4 dB rms re the reference); off
# again since Fable's approved take: it clipped a symptom of too much growth (don't bring it back,
# docs/fable/HANDOFF_FLUTE_ADOPT.md).
ETA_SAT = 0.0
# Fitted 2026-12-02 (``flute_breath_noise.py --grid two_pole``, ten notes C4-D6 on search_v7x):
# the noise between the harmonics within 0.4-1.0 dB of the reference median in every band (was
# 8-21 dB under), all notes speaking, h2-h4 re h1 moved <= 0.1 dB. One pole overshot 4-16 kHz
# by 14-19 dB at any level (the radiated pressure is the flux's d/dt).
# The jet's front (the attack; FLUTE_PLAN.md "The jet front's arrival"). A starting jet's head
# advances slower than the fluid behind it, which piles into the head, so nothing of the jet
# reaches the edge until the head does; then the flux there jumps from 0 to the jet's (Fabre et
# al. 1992 phase 2; Ernoult's thesis 2016 s. 7.3.1, Fig. 7.9: "avant impact Uj = 0", the
# discontinuity at the arrival initiates the oscillation). Off (FL1), the jet's flux is at the
# edge from the first sample and its d/dt there (Ernoult's eq. 7.10, p_Uj) acts before the jet
# could: a note grows from the breath's noise. On, the flux into the tube at the edge is Verge's
# Q_in / H = b Uj (1 - tanh((eta - y0) / b)) (eta outward, y0 into the tube) times the head's
# passage (0 before the arrival, 1 after), so its mean b Uj counts too (FRONT_MEAN). On by
# default since 2026-12-02 (the user chose the front's takes, B).
FRONT = True
# The head's speed over the jet's (Uj at the lips): a starting jet's head moves at about half
# the jet's speed; Ernoult's bounds (thesis eqs 4.2-4.3) put the arrival between int Uj dt = W
# and sqrt(4 h / (3 pi) int Uj dt) = W. provisional: model knowledge (the half).
FRONT_SPEED = 0.5
# The head's passage over the edge, as front travel in lip openings h (the head's vortex pair is
# a few jet widths across, and it spreads as it travels). provisional: model knowledge; 8 since
# 2026-12-02: at 2 the flux into the tube stepped in ~0.3 ms and every tongued note clicked
# (+25-30 dB re the note's 2-16 kHz over 1 ms); 8 leaves speech after a tongue unchanged
# (FLUTE_PLAN.md FL1 item 14), 16 and more changed some held notes.
FRONT_HEAD_H = 8.0
# Verge's mean flux into the tube (the "1" of 1 - tanh) counted from the arrival; off, only the
# fluctuating part is gated (the step is then b Uj tanh(-y0 / b), the other sign).
FRONT_MEAN = True
# A closed channel stops the jet (on since 2026-12-02 with FRONT; False = the old coasting
# jet): where the mouth pressure is 0 (a tongue on the teeth ridge, or no breath) the lips' flow
# is 0, so the jet's head starts again from the lips when it reopens. Without it the jet coasts
# on the channel's inertia (Uj ~ 1 / t: 0.5 m/s 10 ms after a full stop) and never re-arrives.
# provisional: model knowledge (a 'd' tongue seals the airway; Ernoult 2016 ch. 3's attacks
# start from Uj = 0). As the tongue closes, Uj is held under the pressure's Bernoulli speed
# sqrt(2 pm / rho) (an instant stop from the coasting jet clicked), and a restarted jet's edge
# reads only its own air (with FRONT: the launch time never reaches back past the restart).
CHANNEL_STOP = True
LIP_CHANNEL_M = 3e-3  # lc, the lips' channel length for Uj's inertia (provisional)
# Where 'radiated' is heard: LISTEN_R_M from the flute's middle, LISTEN_DEG from its axis toward
# the head (a microphone in front of the player). FL0 listened abeam the middle (90 deg), where
# the flute's nearly balanced sources cancel for some modes: D5-F5 came out 11-17 dB under C5
# though the tube oscillated as strongly. At 45 deg the note-to-note level follows Iowa's
# (2.3 dB rms, C#5 -> D5 +0.1 dB, Iowa -0.7; the power average over all directions 2.0;
# FLUTE_PLAN.md "A passage"). provisional: Iowa's mic position is not stated.
LISTEN_R_M = 1.0
LISTEN_DEG = 45.0
# The embouchure's empirical losses (Dickens 2007, Woodwind.c: embouchureSeriesResistance /
# embouchureShuntConductance, fitted to UNSW's measurements of this flute): a series
# resistance Z0 x EMB_R_PER_HZ f and a shunt conductance EMB_G_PER_HZ f / Z0 at the window,
# Z0 = rho c / (pi r_w^2). Without them the model's minima were 1.3-1.8x too deep at every
# resonance (scripts/flute_impedance_check.py).
EMB_R_PER_HZ = 6.9e-6
EMB_G_PER_HZ = 1.3e-4
# In the time domain the series resistance is a sum of resistances on the high-passed flow,
# R(f) ~ sum r_k f^2 / (f^2 + f_k^2), fitted to Z0 EMB_R_PER_HZ f over 100 Hz-6 kHz
# (``emb_r_terms``). The shunt is left out there: at the minima a flute plays at, it carries
# ~1e-3 of the window's flow (it matters at the impedance's maxima).
EMB_R_CORNERS_HZ = (150.0, 600.0, 2400.0, 9600.0)


def emb_r_terms() -> np.ndarray:
    """r_k (per unit Z0) for EMB_R_CORNERS_HZ: sum r_k f^2 / (f^2 + f_k^2) ~ EMB_R_PER_HZ f."""
    from scipy.optimize import nnls

    f = np.geomspace(100.0, 6000.0, 200)
    cols = [f * f / (f * f + fk * fk) for fk in EMB_R_CORNERS_HZ]
    a = np.stack(cols, axis=1) / (EMB_R_PER_HZ * f)[:, None]
    coef, _ = nnls(a, np.ones_like(f))
    return coef


# --- the air ----------------------------------------------------------------------------


def _p_sv(t_k: float) -> float:
    """Water's saturation vapour pressure, Pa (Dickens's Acoustics.c)."""
    return math.exp(1.2811805e-5 * t_k**2 - 1.9509874e-2 * t_k + 34.04926034 - 6.3536311e3 / t_k)


def speed_of_sound(t_c: float, humidity: float, co2: float, p: float = P_ATM) -> float:
    """Cramer (JASA 93, 1993) for humid air with CO2, as Dickens's speedSound."""
    f = 1.00062 + 3.14e-8 * p + 5.6e-7 * t_c**2
    xw = humidity * f * _p_sv(t_c + 273.15) / p
    a = (331.5024, 0.603055, -0.000528, 51.471935, 0.1495874, -0.000782, -1.82e-7, 3.73e-8,
         -2.93e-10, -85.20931, -0.228525, 5.91e-5, -2.835149, -2.15e-13, 29.179762,
         0.000486)  # fmt: skip
    t = t_c
    terms = (1.0, t, t * t, xw, t * xw, t * t * xw, p, t * p, t * t * p, co2, t * co2,
             t * t * co2, xw * xw, p * p, co2 * co2, xw * p * co2)  # fmt: skip
    return float(sum(ai * ti for ai, ti in zip(a, terms, strict=True)))


def density(t_c: float, humidity: float, co2: float, p: float = P_ATM) -> float:
    """Giacomo's density of moist air with CO2, as Dickens's densityAirGiacomo."""
    tk = 273.15 + t_c
    m_a = (28.9635 + 12.011 * (co2 - 0.0004)) * 1e-3
    m_w = 18.015e-3
    f = 1.00062 + 3.14e-8 * p + 5.6e-7 * t_c**2
    xw = humidity * f * _p_sv(tk) / p
    t = t_c
    z = (1 - p * (1.62419e-6 - 2.8969e-8 * t + 1.0880e-10 * t * t
                  + (5.757e-6 - 2.589e-8 * t) * xw + (1.9297e-4 - 2.285e-6 * t) * xw * xw) / tk
         + p * p * (1.73e-11 - 1.034e-8 * xw * xw) / tk**2)  # fmt: skip
    return p * m_a * (1 - xw * (1 - m_w / m_a)) / (z * 8.314472 * tk)


@dataclass(frozen=True)
class Air:
    """The air in the tube: its temperature at the embouchure falling along the bore to at
    least the room's, its humidity (0-1) and CO2 fraction. The default is the played flute
    (Dickens 2007 Woodwind.h, after Coltman 1968a); ``UNSW_BENCH`` the impedance bench."""

    t0_c: float = 30.3
    grad_c_per_m: float = -7.7
    t_room_c: float = 21.0
    humidity: float = 1.0
    co2: float = 0.025

    def at(self, x_from_emb_m: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """(c, rho) at each distance from the embouchure (upstream counts as at it)."""
        t = np.maximum(self.t0_c + self.grad_c_per_m * np.maximum(x_from_emb_m, 0.0), self.t_room_c)
        c = np.array([speed_of_sound(float(v), self.humidity, self.co2) for v in np.ravel(t)])
        rho = np.array([density(float(v), self.humidity, self.co2) for v in np.ravel(t)])
        return c.reshape(t.shape), rho.reshape(t.shape)


PLAYED = Air()
# Wolfe, Smith, Tann & Fletcher (JSV 243, 2001) s. 3.1: 25 +- 0.5 C, 58 +- 2 % RH, room CO2.
UNSW_BENCH = Air(25.0, 0.0, 25.0, 0.58, 0.0004)


# --- the hole corrections (Dickens's Woodwind.c) ----------------------------------------


def matching_length(a: float, b: float) -> float:
    """Dalmont et al. 2002 eq. 6 / Nederveen et al. 1998 eq. 37: the hole's matching length."""
    d = b / a
    return b * d * (1 + 0.207 * d**3) / 8


def inner_length(a: float, b: float) -> float:
    """Dalmont et al. 2002 eq. 4 / Nederveen et al. 1998 eq. 40: the inner end's length."""
    d = b / a
    return b * (0.82 - 1.4 * d * d + 0.75 * d**2.7)


def pad_length(b: float, lift: float, pad_r: float, wall: float, perf_r: float = 0.0,
               pad_thick: float = 0.0) -> float:  # fmt: skip
    """Dalmont et al. (JSV 244, 2001) eqs 48, 51, 52: the extra outer length of an open hole
    of radius b under a pad of radius pad_r lifted ``lift`` over a chimney wall ``wall``
    thick, plus Dickens's empirical +0.1 b; reduced for a perforated pad (open-hole keys)."""
    h = np.maximum(lift, 1e-6)
    d_corr = b / (3.5 * (h / b) ** 0.8 * (h / b + 3 * wall / b) ** -0.4 + 30 * (h / pad_r) ** 2.6)
    d_corr += 0.1 * b
    if perf_r > 0:
        de = 1.64 * b / perf_r - 0.15 * b / pad_r - 1.1 + pad_thick * b / (perf_r * perf_r)
        d_corr /= 1 + 5 * de**-1.35 * (h / b) ** -0.2
    return d_corr


def radiation_length(b: float, wall: float) -> float:
    """The low-frequency end correction of a hole of radius b in a flange of width ``wall``
    (Dickens's radiationZ: between unflanged 0.6133 b and flanged 0.8216 b, plus the edge
    term), ka -> 0."""
    a_on_b = b / (b + wall)
    return 0.8216 * b + a_on_b * (0.6133 - 0.8216) * b + 0.057 * a_on_b * (1 - a_on_b**5) * b


# --- geometry ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Embouchure:
    """The embouchure hole: centre ``x_m`` from the cork, the riser from radius r_in_m at
    the bore to r_out_m at the lip plate over length_m (area-equivalent cone)."""

    x_m: float
    r_in_m: float
    r_out_m: float
    length_m: float


@dataclass(frozen=True)
class Pads:
    """Per hole: the open pad's lift (m) and radius, the perforation's radius (0: none), the
    pad's thickness and the chimney's wall; a finger hole has pad_r 0 (not on a flute)."""

    lift_m: tuple[float, ...]
    pad_r_m: tuple[float, ...]
    perf_r_m: tuple[float, ...]
    thick_m: tuple[float, ...]
    wall_m: tuple[float, ...]


@dataclass(frozen=True)
class Flute:
    bore: Bore  # x = 0 the cork
    emb: Embouchure
    pads: Pads


@dataclass
class Grid:
    """The flute on the grid: nodes, cells, holes' and the embouchure's lumped constants."""

    dt: float
    dx: float
    nn: int
    extra: float
    x_node: np.ndarray
    c_node: np.ndarray
    rho_node: np.ndarray
    vol: np.ndarray  # node volumes incl. chimneys
    mass: np.ndarray  # cells: rho dx / S
    r_half: np.ndarray
    c_half: np.ndarray
    w_hole: np.ndarray  # (nodes, holes)
    w_emb: np.ndarray  # (nodes,)
    hole_l_in: np.ndarray  # the inner mass of each hole (chimney + matching + inner end)
    hole_rho: np.ndarray
    hole_c: np.ndarray
    emb_rho: float
    emb_c: float
    r_end: float


def grid(fl: Flute, air: Air = PLAYED, fs: float = FS_SIM) -> Grid:
    bore = fl.bore
    dt = 1.0 / fs
    c_max = float(air.at(np.array([0.0]))[0][0])
    dx = c_max * dt / COURANT
    n_cells = int(bore.length_m / dx)
    extra = bore.length_m - n_cells * dx
    nn = n_cells + 1
    x_node = np.arange(nn) * dx
    xe = fl.emb.x_m
    c_node, rho_node = air.at(x_node - xe)
    c_half, rho_half = air.at(x_node[:-1] + dx / 2 - xe)
    r_node = bore.radius(x_node)
    r_half = bore.radius(x_node[:-1] + dx / 2)
    vol = math.pi * r_node**2 * dx
    vol[0] /= 2
    vol[-1] /= 2
    nh = len(bore.hole_x_m)
    b = np.asarray(bore.hole_b_m)
    t = np.asarray(bore.hole_t_m)
    pos = np.asarray(bore.hole_x_m) / dx
    j = np.floor(pos).astype(int)
    a = pos - j
    if np.any(j < 1) or np.any(j + 1 > n_cells - 1):
        raise ValueError(f"holes must sit inside the bore: {bore.hole_x_m}")
    w_hole = np.zeros((nn, nh))
    w_hole[j, np.arange(nh)] += 1 - a
    w_hole[j + 1, np.arange(nh)] += a
    vol += w_hole @ (math.pi * b * b * t)
    pe = xe / dx
    je = int(math.floor(pe))
    ae = pe - je
    w_emb = np.zeros(nn)
    w_emb[je] += 1 - ae
    w_emb[je + 1] += ae
    e = fl.emb
    vol += w_emb * (math.pi * e.length_m * (e.r_in_m**2 + e.r_in_m * e.r_out_m + e.r_out_m**2) / 3)
    a_bore = bore.radius(np.asarray(bore.hole_x_m))
    hc, hr = air.at(np.asarray(bore.hole_x_m) - xe)
    l_in = np.array([
        hr[k] * (t[k] + matching_length(a_bore[k], b[k]) + inner_length(a_bore[k], b[k]))
        / (math.pi * b[k] ** 2)
        for k in range(nh)
    ])  # fmt: skip
    ec, er = air.at(np.array([0.0]))
    return Grid(
        dt, dx, nn, extra, x_node, c_node, rho_node, vol, rho_half * dx / (math.pi * r_half**2),
        r_half, c_half, w_hole, w_emb, l_in, hr, hc, float(er[0]), float(ec[0]), float(r_node[-1]),
    )  # fmt: skip


def hole_outer_length(fl: Flute, k: int, lift_m: float | np.ndarray | None = None):
    """An open keyed hole's outer length with its pad lifted ``lift_m`` (default the
    regulation lift): its radiation end plus the pad's (Dalmont 2001), which grows without
    bound as the pad closes (about as lift^-0.8)."""
    b = fl.bore.hole_b_m[k]
    p = fl.pads
    lift = p.lift_m[k] if lift_m is None else lift_m
    lift = np.maximum(lift, 1e-6)
    return radiation_length(b, p.wall_m[k]) + pad_length(
        b, lift, p.pad_r_m[k], p.wall_m[k], p.perf_r_m[k], p.thick_m[k]
    )


def riser_mass(fl: Flute, g: Grid, r_window_m: float) -> float:
    """The riser's acoustic mass (kg/m^4) from the bore to an uncovered window of radius
    r_window_m: a cone r_in -> min(r_out, r_window) with Dickens's corrections (the matching
    length, the inner end, the embouchure's extra b delta^2 / 2)."""
    e = fl.emb
    a = float(fl.bore.radius(np.array([e.x_m]))[0])
    r_top = min(e.r_out_m, r_window_m)
    t_m = matching_length(a, e.r_in_m)
    t_i = inner_length(a, e.r_in_m) + e.r_in_m * 0.5 * (e.r_in_m / a) ** 2
    cone = (e.length_m + t_m) / (math.pi * e.r_in_m * r_top)
    return g.emb_rho * (cone + t_i / (math.pi * e.r_in_m**2))


def window_mass(g: Grid, r_window_m: float, face: float = 1.0) -> float:
    """The window's radiation mass (flanged, 0.8216 r: the lip plate and face), times
    ``face`` (Dickens's played impedance scales the face's load per note)."""
    return face * g.emb_rho * 0.8216 * r_window_m / (math.pi * r_window_m**2)


# --- the linear tube --------------------------------------------------------------------


def input_impedance(
    fl: Flute,
    freqs_hz: np.ndarray,
    lift_m: np.ndarray,
    air: Air = PLAYED,
    r_window_m: float | None = None,
    face: float | None = None,
    extra_mass: float = 0.0,
) -> np.ndarray:
    """The impedance looking into the embouchure at the window (Pa s / m^3; fingerings x
    freqs), ``simulate``'s grid solved in the frequency domain, linear (no separation
    losses): each open hole its inner mass and viscous loss into its outer mass in parallel
    with its radiation resistance; closed holes their chimneys' volume; the foot's
    radiation. ``lift_m`` (fingerings x holes): each hole's pad height (0 shut).
    ``r_window_m``: the riser's top (default its outer radius); ``face``: the window's
    radiation mass factor added in series (None: none, the bench's plane);
    ``extra_mass``: a further series mass (a measurement head's stub)."""
    g = grid(fl, air)
    lift_m = np.atleast_2d(lift_m)
    w = 2 * math.pi * np.asarray(freqs_hz)[None, :]
    alpha0, alpha_k = loss_terms()
    scale = LOSS_REF_RADIUS_M / g.r_half
    hp = sum(
        ak * (1j * w) / (1j * w + 2 * math.pi * fk)
        for ak, fk in zip(alpha_k, LOSS_CORNERS_HZ, strict=True)
    )
    z_cell = 1j * w * g.mass[:, None] + 2 * (g.c_half * scale * g.mass)[:, None] * (alpha0 + hp)
    y_cell = 1 / z_cell
    diag = (1j * w * (g.vol / (g.rho_node * g.c_node**2))[:, None]) + 0j
    diag[:-1] += y_cell
    diag[1:] += y_cell
    s_end = math.pi * g.r_end**2
    rho_e, c_e = g.rho_node[-1], g.c_node[-1]
    l_foot = rho_e * (0.61 * g.r_end + g.extra) / s_end
    diag[-1] += 1 / (rho_e * c_e / s_end) + 1 / (1j * w[0] * l_foot)
    off = -y_cell
    nf = lift_m.shape[0]
    d = np.broadcast_to(diag, (nf,) + diag.shape).copy()
    o = np.broadcast_to(off, (nf,) + off.shape).copy()
    b = np.asarray(fl.bore.hole_b_m)
    for h in range(b.size):
        lf = lift_m[:, h]
        op = lf > 1e-9
        if not op.any():
            continue
        jj = int(np.flatnonzero(g.w_hole[:, h])[0])
        aa = float(g.w_hole[jj + 1, h])
        l_out_len = np.asarray(hole_outer_length(fl, h, lf[op]))[:, None]
        rho_h, c_h = g.hole_rho[h], g.hole_c[h]
        s_h = math.pi * b[h] ** 2
        l_out = rho_h * l_out_len / s_h
        r_rad = rho_h * c_h / s_h
        z_out = 1 / (1 / r_rad + 1 / (1j * w * l_out))
        visc = g.hole_l_in[h] * np.sqrt(w * AIR_VISCOSITY / (2 * rho_h)) * math.sqrt(2) / b[h]
        y_h = 1 / (1j * w * g.hole_l_in[h] + visc + z_out)
        d[op, jj] += (1 - aa) ** 2 * y_h
        d[op, jj + 1] += aa * aa * y_h
        o[op, jj] += (1 - aa) * aa * y_h
    # The flow injected at the window splits between the embouchure's two nodes: Z = w^T A^-1 w.
    je = int(np.flatnonzero(g.w_emb)[0])
    ae = float(g.w_emb[je + 1])
    rhs = np.zeros((nf, g.nn, w.size), dtype=complex)
    rhs[:, je] = 1 - ae
    rhs[:, je + 1] = ae
    x = _tridiag(o, d, rhs)
    z_bore = (1 - ae) * x[:, je] + ae * x[:, je + 1]
    r_w = fl.emb.r_out_m if r_window_m is None else r_window_m
    z = z_bore + 1j * w * riser_mass(fl, g, r_w)
    z0 = g.emb_rho * g.emb_c / (math.pi * r_w**2)
    f_hz = w / (2 * math.pi)
    z = EMB_R_PER_HZ * f_hz * z0 + 1 / (EMB_G_PER_HZ * f_hz / z0 + 1 / z)
    z = z + 1j * w * extra_mass
    if face is not None:
        lw = window_mass(g, r_w, face)
        rw = g.emb_rho * g.emb_c / (math.pi * r_w**2)
        z = z + 1 / (1 / rw + 1 / (1j * w * lw))
    return z


def _tridiag(o: np.ndarray, d: np.ndarray, rhs: np.ndarray) -> np.ndarray:
    """Solves the symmetric tridiagonal systems (diagonal d, off-diagonal o) for rhs, batched
    over fingerings and frequencies (axes 0 and 2)."""
    n = d.shape[1]
    cp = np.zeros_like(o)
    dp = np.zeros_like(rhs)
    den = d[:, 0]
    cp[:, 0] = o[:, 0] / den
    dp[:, 0] = rhs[:, 0] / den
    for k in range(1, n):
        den = d[:, k] - o[:, k - 1] * cp[:, k - 1]
        if k < n - 1:
            cp[:, k] = o[:, k] / den
        dp[:, k] = (rhs[:, k] - o[:, k - 1] * dp[:, k - 1]) / den
    x = np.zeros_like(rhs)
    x[:, -1] = dp[:, -1]
    for k in range(n - 2, -1, -1):
        x[:, k] = dp[:, k] - cp[:, k] * x[:, k + 1]
    return x


def minima_hz(freqs_hz: np.ndarray, z: np.ndarray) -> np.ndarray:
    """|Z|'s local minima (the flute's playing resonances), refined by a parabola in log."""
    m = np.log(np.abs(z))
    k = np.flatnonzero((m[1:-1] < m[:-2]) & (m[1:-1] < m[2:])) + 1
    den = m[k - 1] - 2 * m[k] + m[k + 1]
    off = 0.5 * (m[k - 1] - m[k + 1]) / np.where(den != 0, den, 1.0)
    return np.interp(k + off, np.arange(freqs_hz.size), freqs_hz)


# --- the played instrument --------------------------------------------------------------


@dataclass
class JetControls:
    """Per-sample inputs at FS_SIM: the mouth pressure (Pa), the jet's length W from the lips
    to the edge (m), the lips' opening h (m), the jet's offset y0 from the edge (m, + into
    the tube), the uncovered window's equivalent radius (m), the face's load factor, the
    turbulence (the jet's position noise, x b), each hole's pad height (m, n x holes;
    0 shut)."""

    mouth_pa: np.ndarray
    jet_w_m: np.ndarray
    lip_h_m: np.ndarray
    y0_m: np.ndarray
    window_r_m: np.ndarray
    hole_lift_m: np.ndarray
    face: np.ndarray | None = None
    turbulence: np.ndarray | None = None
    # The jet's drive (None: ones), a scale on the flux's source dp_src that leaves the growth along
    # the jet alone: how much of the hole's width the jet covers and the flute's absolute loop gain
    # (docs/fable/FLUTE_TONE_FABLE.md section 8; a constant x is DELTA_D_SCALE x x). The player's
    # dynamic moves it (HANDOFF_FLUTE_ADOPT.md step 6).
    drive: np.ndarray | None = None


def radiate(
    xs: list[float],
    flows: list[np.ndarray],
    dt: float,
    c: float,
    rho: float,
    observer: tuple[float, float],
) -> np.ndarray:
    """The pressure at ``observer`` (x along the flute from the cork, y off its axis; m) from
    monopoles at ``xs`` with outward volume flows ``flows``: rho / (4 pi r) dq/dt(t - r / c)."""
    n = flows[0].size
    t_s = np.arange(n) * dt
    out = np.zeros(n)
    for xk, fk in zip(xs, flows, strict=True):
        r = math.hypot(observer[1], xk - observer[0])
        out += np.interp(t_s - r / c, t_s, np.gradient(fk, dt), left=0.0) / r
    return out * rho / (4 * math.pi)


def _cum_at(hist: np.ndarray, cum: np.ndarray, x: float) -> float:
    """The integral of the history's linear interpolation from index 0 to x (cum: at integers)."""
    k = int(math.floor(x))
    f = x - k
    return cum[k] + f * (hist[k] + 0.5 * f * (hist[k + 1] - hist[k]))


def _lagrange4(hist: np.ndarray, pos: float) -> float:
    k = int(math.floor(pos))
    f = pos - k
    a, b, c, d = hist[k - 1], hist[k], hist[k + 1], hist[k + 2]
    return (
        -f * (f - 1) * (f - 2) / 6 * a
        + (f + 1) * (f - 1) * (f - 2) / 2 * b
        - (f + 1) * f * (f - 2) / 2 * c
        + (f + 1) * f * (f - 1) / 6 * d
    )


ENGINE = "rust"


def _run_rust(v: dict) -> tuple:
    """``simulate``'s time loop in circuitsim (its locals as built for the Python loop)."""
    import json as _json

    from varimu.sim import fast

    fast.check_build()
    import circuitsim

    g, fl, ctl = v["g"], v["fl"], v["ctl"]
    nn, nh = g.nn, v["nh"]
    kp = v["kp"]
    hole_j = [int(np.flatnonzero(g.w_hole[:, h])[0]) for h in range(nh)]
    w_inj, we_inj = v["w_inj"], v["we_inj"]
    je = int(np.flatnonzero(g.w_emb)[0])
    e = fl.emb
    a_b = float(fl.bore.radius(np.array([e.x_m]))[0])
    t_m = matching_length(a_b, e.r_in_m)
    t_i = inner_length(a_b, e.r_in_m) + e.r_in_m * 0.5 * (e.r_in_m / a_b) ** 2
    model = {
        "fs": float(v["fs"]), "dt": float(v["dt"]), "nn": nn, "nh": nh,
        "nk": len(LOSS_CORNERS_HZ), "kp": kp.tolist(), "c0": v["c0"].tolist(),
        "c1": v["c1"].tolist(), "c2": v["c2"].ravel().tolist(), "km": v["km"].ravel().tolist(),
        "hole_j": hole_j,
        "hole_w0": [float(g.w_hole[j, h]) for h, j in enumerate(hole_j)],
        "hole_w1": [float(g.w_hole[j + 1, h]) for h, j in enumerate(hole_j)],
        "hole_inj0": [float(w_inj[j, h]) for h, j in enumerate(hole_j)],
        "hole_inj1": [float(w_inj[j + 1, h]) for h, j in enumerate(hole_j)],
        "l_in": v["l_in"].tolist(), "r_visc": np.atleast_1d(v["r_visc"]).tolist(),
        "rk_h": v["rk_h"].ravel().tolist(),
        "emb_j": je, "emb_w0": float(g.w_emb[je]), "emb_w1": float(g.w_emb[je + 1]),
        "emb_inj0": float(we_inj[je]), "emb_inj1": float(we_inj[je + 1]),
        "kpn": float(v["kpn"]), "beta": float(v["beta"]), "den_n": float(v["den_n"]),
        "r_foot": float(v["r_foot"]), "rho_j": float(v["rho_j"]), "emb_c": float(g.emb_c),
        "re_k": v["re_k"].tolist(), "km_e": v["km_e"].tolist(), "k_xi": float(v["k_xi"]),
        "riser_len": e.length_m + t_m, "riser_r_in": e.r_in_m, "riser_r_out": e.r_out_m,
        "riser_inner": t_i / (math.pi * e.r_in_m**2), "alpha_vc": ALPHA_VC,
        "alpha_vc_ratio": float(ALPHA_VC_RATIO),
        "lip_channel_m": LIP_CHANNEL_M, "gamma": GAMMA, "alpha_i_h": ALPHA_I_H,
        "dead_m": DEAD_M, "b_over_h": B_OVER_H, "jet_spread": JET_SPREAD,
        "edge_average": float(EDGE_AVERAGE), "front": bool(FRONT), "front_speed": FRONT_SPEED,
        "front_head_h": FRONT_HEAD_H, "front_mean": bool(FRONT_MEAN),
        "channel_stop": bool(CHANNEL_STOP), "launch": bool(v["launch"]),
        "fletcher": bool(v["fletcher"]), "delta_d_scale": DELTA_D_SCALE, "jet_sign": JET_SIGN,
        "jet_noise": float(JET_NOISE), "jet_noise_pulsed": bool(JET_NOISE_PULSED),
        "eta_sat": float(ETA_SAT),
    }  # fmt: skip
    n = v["n"]
    cols = [ctl.mouth_pa, ctl.jet_w_m, ctl.lip_h_m, ctl.y0_m, v["r_w"], v["face"], v["turb"],
            v["nz"], v["nzt"], v["nf"], v["jd"]]  # fmt: skip
    per = np.ascontiguousarray(
        np.concatenate([np.broadcast_to(np.asarray(c, float), (n,)) for c in cols])
    )
    drive = v["drive_pa"]
    drive = np.zeros(0) if drive is None else np.ascontiguousarray(np.asarray(drive, float)[:n])
    table = np.ascontiguousarray(np.concatenate([
        np.broadcast_to(np.asarray(x, float), v["lift"].shape).ravel()
        for x in (v["l_out"], v["g_rad"], v["k_hole"], v["r_gap"])
    ]))  # fmt: skip
    rows = np.ascontiguousarray(v["ridx"].astype(np.uint32))
    emb, holes, foot, win, vv, eta, uj, front = circuitsim.flute_run(
        _json.dumps(model), per, drive, rows, table
    )
    return emb, holes.reshape(n, nh), foot, win, vv, eta, uj, front


def _strouhal_noise(white: np.ndarray, ctl: JetControls, rho: float, dt: float) -> np.ndarray:
    """The flux noise (unit variance) through JET_NOISE_POLES one-pole low-passes whose corner
    follows the jet's Uj / h (``JET_NOISE_STROUHAL``), block by block with the filters' states
    carried, each block scaled by its corner's stationary gain (the variance kept)."""
    n = white.size
    k = max(int(round(JET_NOISE_SMOOTH_S / dt)), 1)
    box = np.ones(k) / k
    p = np.convolve(np.maximum(np.asarray(ctl.mouth_pa, float), 0.0), box, "same")
    h = np.convolve(np.broadcast_to(np.asarray(ctl.lip_h_m, float), (n,)), box, "same")
    st = np.sqrt(2 * p / float(np.mean(rho))) / np.maximum(h, 1e-6)
    fc = JET_NOISE_HZ * st / JET_NOISE_STROUHAL
    fc = np.clip(fc, JET_NOISE_HZ / 4, min(8 * JET_NOISE_HZ, 0.2 / dt))
    out = np.empty(n)
    zi = [np.zeros(1) for _ in range(JET_NOISE_POLES)]
    for i0 in range(0, n, JET_NOISE_BLOCK):
        i1 = min(i0 + JET_NOISE_BLOCK, n)
        a = math.exp(-2 * math.pi * float(np.mean(fc[i0:i1])) * dt)
        y = white[i0:i1]
        for s in range(JET_NOISE_POLES):
            y, zi[s] = signal.lfilter([1 - a], [1, -a], y, zi=zi[s])
        # White noise's variance through the cascade: one pole (1 - a) / (1 + a); two
        # (1 - a)^4 (1 + a^2) / (1 - a^2)^3 (sum of (k + 1)^2 a^2k).
        if JET_NOISE_POLES == 1:
            var = (1 - a) / (1 + a)
        elif JET_NOISE_POLES == 2:
            var = (1 - a) ** 4 * (1 + a * a) / (1 - a * a) ** 3
        else:
            raise ValueError("JET_NOISE_STROUHAL takes JET_NOISE_POLES 1 or 2")
        out[i0:i1] = y / math.sqrt(var)
    return out


def simulate(
    fl: Flute,
    ctl: JetControls,
    air: Air = PLAYED,
    seed: int = 1,
    fs: float = FS_SIM,
    drive_pa: np.ndarray | None = None,
    observers: list[tuple[float, float]] | None = None,
    engine: str | None = None,
) -> dict[str, np.ndarray]:
    """Runs the flute over the controls (``drive_pa``: a pressure source at the window in
    the jet's place, for checking the tube's admittance; the jet is then off). Returns
    'radiated' (Pa at the listening point: LISTEN_R_M, LISTEN_DEG; ``observers``: also
    'observed', one row per (x from the cork, y off the axis) point), 'window' (the bore's
    pressure under the embouchure, Pa), 'v_ac' (the window's acoustic velocity, m/s), 'eta'
    (the jet's deflection at the edge, m), 'uj' (m/s), 'u_window' (the window's flow, m^3/s) and
    'front' (the jet's head's passage over the edge, 0-1; zeros with FRONT off).

    ``engine``: "rust" (the default, ``ENGINE``: circuitsim's ``flute_run``,
    crates/circuitsim/src/flute.rs, ~50x faster) or "python" (this loop, the reference;
    ``tests/test_flute_rust.py`` keeps them together). Everything but the time loop is built
    here for both."""
    from varimu.invented.common import rng

    engine = engine or ENGINE
    if engine not in ("rust", "python"):
        raise ValueError(f"engine {engine!r}: 'rust' or 'python'")

    g = grid(fl, air, fs)
    dt = g.dt
    nn = g.nn
    bore = fl.bore
    b = np.asarray(bore.hole_b_m)
    nh = b.size
    hole_s = math.pi * b * b
    kp = dt * g.rho_node * g.c_node**2 / g.vol
    kp_in = kp[1:-1]
    w_inj = kp[:, None] * g.w_hole
    w_t = np.ascontiguousarray(g.w_hole.T)
    we_inj = kp * g.w_emb
    # The holes: inner mass fixed; outer mass from the pad's height (Dalmont), the jet's loss
    # through the curtain 2 pi b h (at most the hole).
    lift_all = np.asarray(ctl.hole_lift_m, dtype=float)
    new_row = np.concatenate([[True], np.any(lift_all[1:] != lift_all[:-1], axis=1)])
    ridx = np.cumsum(new_row) - 1  # each sample's lift state
    lift = lift_all[new_row]
    ah = np.maximum(hole_area(lift, b), 1e-14)
    lo_len = np.stack([hole_outer_length(fl, k, lift[:, k]) for k in range(nh)], axis=1)
    l_in = g.hole_l_in
    l_out = g.hole_rho * lo_len / hole_s
    k_hole = g.hole_rho / (2 * ah * ah)
    if PAD_GAP_VISCOUS:
        wall = np.asarray(fl.pads.wall_m)
        r_gap = 12 * AIR_VISCOSITY * wall / (2 * math.pi * b * np.maximum(lift, 1e-6) ** 3)
    else:
        r_gap = np.zeros_like(lift)
    g_rad = 1.0 / (hole_s / (g.hole_rho * g.hole_c) + dt / l_out)
    alpha0, alpha_k = loss_terms()
    # The holes' viscous loss, as air.hole_loss_terms (rescaled sqrt(f) on the walls' fit).
    shape = LOSS_REF_RADIUS_M / VISCOTHERMAL
    coef = l_in * math.sqrt(4 * math.pi * AIR_VISCOSITY / float(np.mean(g.hole_rho))) / b
    r0_h = coef * alpha0 * shape
    rk_h = np.outer(alpha_k * shape, coef)
    r_visc = r0_h + rk_h.sum(axis=0)
    km = np.array([[1 - math.exp(-2 * math.pi * fk * dt)] for fk in LOSS_CORNERS_HZ])
    mh = np.zeros((len(LOSS_CORNERS_HZ), nh))
    # Cells.
    scale = LOSS_REF_RADIUS_M / g.r_half
    a0 = g.c_half * dt * alpha0 * scale
    c0 = (1 - a0) / (1 + a0)
    c1 = dt / (g.mass * (1 + a0))
    c2 = 2 * g.c_half[None, :] * dt * alpha_k[:, None] * scale[None, :] / (1 + a0)[None, :]
    # The foot.
    s_end = math.pi * g.r_end**2
    rho_e, c_e = float(g.rho_node[-1]), float(g.c_node[-1])
    l_foot = rho_e * (0.61 * g.r_end + g.extra) / s_end
    r_foot = rho_e * c_e / s_end
    beta = dt / (2 * l_foot)
    kpn = kp[-1]
    den_n = 1 + kpn * beta / 2 + kpn / r_foot
    # The embouchure.
    n = ctl.mouth_pa.size
    face = np.ones(n) if ctl.face is None else ctl.face
    turb = np.zeros(n) if ctl.turbulence is None else ctl.turbulence
    jd = np.ones(n) if ctl.drive is None else np.asarray(ctl.drive, float)
    rho_j = g.emb_rho
    r_w = ctl.window_r_m
    s_w = math.pi * r_w * r_w
    re_k = emb_r_terms()
    km_e = np.array([1 - math.exp(-2 * math.pi * fk * dt) for fk in EMB_R_CORNERS_HZ])
    me = np.zeros(len(EMB_R_CORNERS_HZ))
    noise = rng(seed, "flute jet turbulence").standard_normal(n)
    # Turbulence below TURB_HZ (Verge's coloured noise; provisional shape): one-pole low-pass.
    a_lp = math.exp(-2 * math.pi * TURB_HZ * dt)
    nz = np.zeros(n)
    acc = 0.0
    for i in range(n):
        acc = a_lp * acc + (1 - a_lp) * noise[i]
        nz[i] = acc
    nz /= max(float(np.std(nz)), 1e-30)
    nf = np.zeros(n)  # the flux's turbulence (JET_NOISE), unit rms
    if JET_NOISE > 0 and JET_NOISE_STROUHAL > 0:
        nf = _strouhal_noise(rng(seed, "flute jet flux noise").standard_normal(n), ctl, rho_j, dt)
    elif JET_NOISE > 0:
        nf = rng(seed, "flute jet flux noise").standard_normal(n)
        a_f = math.exp(-2 * math.pi * JET_NOISE_HZ * dt)
        for _ in range(JET_NOISE_POLES):
            nf = signal.lfilter([1 - a_f], [1, -a_f], nf)
        nf /= max(float(np.std(nf)), 1e-30)
    nzt = np.zeros(n)
    if TAU_JITTER > 0:
        nt = rng(seed, "flute jet convection").standard_normal(n)
        a_t = math.exp(-2 * math.pi * TAU_JITTER_HZ * dt)
        acc = 0.0
        for i in range(n):
            acc = a_t * acc + (1 - a_t) * nt[i]
            nzt[i] = acc
        nzt *= TAU_JITTER / max(float(np.std(nzt)), 1e-30)

    p = np.zeros(nn)
    q = np.zeros(nn - 1)
    m = np.zeros((len(LOSS_CORNERS_HZ), nn - 1))
    u = np.zeros(nh)
    phi_o = np.zeros(nh)
    u_hist = np.zeros((n, nh))
    foot_hist = np.zeros(n)
    u_foot = 0.0
    ue = 0.0
    phi_w = 0.0  # the window's radiation mass flux
    uj = 0.0
    v_hist = np.zeros(n + 4)  # the window's velocity at half steps (index i + 2: t_{i+1/2})
    v_cum = np.zeros(n + 4)  # its running integral (EDGE_AVERAGE)
    xi_hist = np.zeros(n + 4)  # the air's displacement there (Fletcher's receptivity)
    xi = 0.0
    k_xi = math.exp(-2 * math.pi * XI_HIGHPASS_HZ * dt)
    fletcher = RECEPTIVITY == "fletcher"
    g_prev = 0.0
    launch = CONVECTION == "launch"
    x_conv = np.zeros(n + 1)  # the convection's distance travelled, int GAMMA Uj dt, at t_i
    x_front = 0.0  # the jet's head, from the lips (FRONT)
    i_born = 0.0  # the sample the jet (re)started at: its first air (FRONT)
    stopped = True
    out_front = np.zeros(n)  # the head's passage over the edge, 0-1
    out_win = np.zeros(n)
    out_v = np.zeros(n)
    out_eta = np.zeros(n)
    out_uj = np.zeros(n)
    out_emb = np.zeros(n)
    pm_arr = ctl.mouth_pa
    if engine == "rust":
        res = _run_rust(locals())
        out_emb, u_hist, foot_hist, out_win, out_v, out_eta, out_uj, out_front = res
        n_loop = 0
    else:
        n_loop = n
    for i in range(n_loop):
        # The jet's speed (the lips' channel's inertia, implicit).
        pm = max(float(pm_arr[i]), 0.0)
        lc = LIP_CHANNEL_M
        # rho lc (Uj' - Uj) / dt + rho Uj'^2 / 2 = pm
        aq = 0.5 * dt / lc
        uj = (-1 + math.sqrt(1 + 4 * aq * (uj + dt * pm / (rho_j * lc)))) / (2 * aq)
        if CHANNEL_STOP:
            # The closing tongue throttles the channel: the jet no faster than the pressure
            # behind it drives it (0 when sealed; an instant stop from a coasting jet clicked).
            uj = min(uj, math.sqrt(2 * pm / rho_j))
        # The jet's position at t_{i+1} (its d/dt is centred on the window's half step).
        wj = float(ctl.jet_w_m[i])
        hj = float(ctl.lip_h_m[i])
        bj = B_OVER_H * hj * JET_SPREAD
        wa = max(wj - DEAD_M, 0.5e-3)  # the jet's active length
        dp_src = 0.0
        g_now = 0.0
        x_conv[i + 1] = x_conv[i] + GAMMA * uj * dt
        if uj > 0.05 and stopped:
            i_born, stopped = float(i), False
        if launch:
            # The launch time s with x_conv(t_{i+1}) - x_conv(s) = wa, in samples back.
            target = x_conv[i + 1] - wa
            k = int(np.searchsorted(x_conv[: i + 2], target)) - 1
            if target <= 0 or k < 0:
                tau_launch = math.inf
            else:
                frac = (target - x_conv[k]) / max(x_conv[k + 1] - x_conv[k], 1e-30)
                tau_launch = ((i + 1) - (k + frac)) * dt
            if FRONT and i_born > 0 and ((i + 1) - i_born) * dt < tau_launch:
                # A restarted jet: the air at the edge is its own, the head's first air at the
                # latest (the stopped jet's air is gone; reading it jumped the launch time across
                # the stop and clicked).
                tau_launch = ((i + 1) - i_born) * dt
        if uj > 0.05:
            tau = (tau_launch if launch else wa / (GAMMA * uj)) * (1 + nzt[i])
            pos = (i + 2) - tau * fs - 0.5  # t_{i+1} - tau on the half-step history
            if fletcher:
                xi_del = _lagrange4(xi_hist, pos) if pos >= 1 else 0.0
                eta = xi_hist[i + 1] - math.cosh(ALPHA_I_H / hj * wa) * xi_del
            else:
                gain = hj / uj * math.exp(ALPHA_I_H / hj * wa)
                if EDGE_AVERAGE > 0 and pos >= 1:
                    # The deflection averaged over EDGE_AVERAGE delta_d of the jet around the
                    # edge: delays tau +- half that span over the convection speed.
                    span = EDGE_AVERAGE * 4 / math.pi * math.sqrt(2 * hj * wj)
                    half = min(0.5 * span / (GAMMA * uj) * fs, pos - 1, (i + 1) - pos)
                    if half > 1e-3:
                        v_del = (_cum_at(v_hist, v_cum, pos + half)
                                 - _cum_at(v_hist, v_cum, pos - half)) / (2 * half)  # fmt: skip
                    else:
                        v_del = _lagrange4(v_hist, pos)
                else:
                    v_del = _lagrange4(v_hist, pos) if pos >= 1 else 0.0
                eta = gain * v_del
            eta += bj * turb[i] * nz[i]
            if ETA_SAT > 0:
                s_sat = ETA_SAT * bj
                eta = s_sat * math.tanh(eta / s_sat)
            arg = (eta - float(ctl.y0_m[i])) / bj
            g_now = bj * uj * math.tanh(arg)
            if JET_NOISE_PULSED:
                # sech^2, its argument clamped: a throttled jet's tiny b overflowed cosh
                # (OverflowError; the Rust loop's f64 cosh goes to inf, sech^2 to 0, the same).
                g_now += JET_NOISE * bj * uj * nf[i] / math.cosh(min(abs(arg), 300.0)) ** 2
            else:
                g_now += JET_NOISE * bj * uj * nf[i]
            if FRONT:
                # The head's passage over the edge, smoothstep over FRONT_HEAD_H h of travel.
                x_front += FRONT_SPEED * uj * dt
                r = min(max((x_front - wj) / (FRONT_HEAD_H * hj), 0.0), 1.0)
                r = r * r * (3 - 2 * r)
                out_front[i] = r
                g_now = r * (g_now - bj * uj) if FRONT_MEAN else r * g_now
            delta_d = DELTA_D_SCALE * 4 / math.pi * math.sqrt(2 * hj * wj)
            dp_src = JET_SIGN * rho_j * delta_d / wj * (g_now - g_prev) / dt * float(jd[i])
            out_eta[i] = eta
        else:
            x_front = 0.0  # the jet has stopped: a new one starts from the lips
            stopped = True
        g_prev = g_now
        if drive_pa is not None:
            dp_src = float(drive_pa[i])
        out_uj[i] = uj
        # Flows from the pressures at step i.
        dq = q - m
        m += km * dq
        q *= c0
        q -= c1 * (p[1:] - p[:-1])
        q -= (c2 * dq).sum(axis=0)
        ph = w_t @ p
        ri = ridx[i]
        lo = l_out[ri]
        gr = g_rad[ri]
        u = (l_in * u / dt + ph + gr * phi_o / lo + (rk_h * mh).sum(axis=0)) / (
            l_in / dt + k_hole[ri] * np.abs(u) + gr + r_visc + r_gap[ri]
        )
        mh += km * (u - mh)
        phi_o += dt * gr * (u - phi_o / lo)
        # The window: riser mass, the window's radiation (mass || rho c / S), the separation
        # loss and the jet's drive in series.
        rw = float(r_w[i])
        sw = float(s_w[i])
        l_e = riser_mass(fl, g, rw)
        l_wr = window_mass(g, rw, float(face[i]))
        gw = 1.0 / (sw / (rho_j * g.emb_c) + dt / l_wr)
        a_vc = ALPHA_VC * ALPHA_VC_RATIO if ue < 0 else ALPHA_VC
        k_los = rho_j / (2 * (a_vc * sw) ** 2)
        pe = float(g.w_emb @ p)
        rk = re_k * (rho_j * g.emb_c / sw)
        ue = (l_e * ue / dt + pe - dp_src + gw * phi_w / l_wr + float(rk @ me)) / (
            l_e / dt + k_los * abs(ue) + gw + float(rk.sum())
        )
        me += km_e * (ue - me)
        phi_w += dt * gw * (ue - phi_w / l_wr)
        v_hist[i + 2] = ue / sw
        v_cum[i + 2] = v_cum[i + 1] + 0.5 * (v_hist[i + 1] + v_hist[i + 2])
        xi = k_xi * xi + dt * ue / sw
        xi_hist[i + 2] = xi
        out_v[i] = ue / sw
        # Pressures to step i + 1.
        p[1:-1] -= kp_in * (q[1:] - q[:-1])
        p[0] -= kp[0] * q[0]
        p -= w_inj @ u
        p -= we_inj * ue
        pn0 = p[-1]
        pn1 = (pn0 + kpn * (q[-1] - u_foot - beta * pn0 / 2)) / den_n
        u_foot_new = u_foot + beta * (pn0 + pn1)
        foot_hist[i] = 0.5 * (u_foot + u_foot_new) + pn1 / r_foot
        u_foot = u_foot_new
        p[-1] = pn1
        u_hist[i] = u
        out_emb[i] = ue
        out_win[i] = pe
    # Radiated: monopoles from the window, the open holes and the foot, at the listening point.
    xs = [fl.emb.x_m] + list(bore.hole_x_m) + [bore.length_m]
    flows = [out_emb] + [u_hist[:, k] for k in range(nh)] + [foot_hist]
    a = math.radians(LISTEN_DEG)
    listen = (bore.length_m / 2 - LISTEN_R_M * math.cos(a), LISTEN_R_M * math.sin(a))
    radiated = radiate(xs, flows, dt, c_e, rho_e, listen)
    extra = {}
    if observers is not None:
        extra["observed"] = np.stack([radiate(xs, flows, dt, c_e, rho_e, obs) for obs in observers])
    return {
        **extra,
        "radiated": radiated,
        "window": out_win,
        "v_ac": out_v,
        "eta": out_eta,
        "uj": out_uj,
        "u_window": out_emb,
        "front": out_front,
    }
