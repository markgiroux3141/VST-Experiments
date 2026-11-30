"""The airway as one coupled system per sample (docs/VOICE_PLAN.md, "The model").

Lungs -> trachea -> vocal folds -> vocal tract -> lips, with the nasal tract hung on the tract at
the velum and out through the nostrils. Nothing is a source-filter: the glottal flow is what the
folds' opening and the pressures on both sides of it make of each other, every sample.

- **Air**: plane waves on a staggered grid, one pressure node per tubelet (its volume A L) and one
  volume flow per joint (its mass rho (L_a / 2 A_a + L_b / 2 A_b)), the tubelets' areas moving
  with the articulation (they don't pump air: Story's area function doesn't conserve the
  tongue's volume, so its dV/dt overstates what the articulators push; with it a /d/ closure
  blew 500 cm^3/s out of the lips, a click 15 dB over the vowel: ``PUMP``). The tract's 44
  tubelets are Story's (``tract.py``); the step is chosen so c dt / L <= COURANT_MAX: 120 kHz
  for the male tract's 4.00 mm tubelets, 144 kHz for the female's 3.53 mm (c dt / L 0.73,
  0.69). At the woodwinds' 0.9 (96 kHz) a tubelet between two heavier joints oscillates at
  w dt ~1.8, near leapfrog's limit of 2, and an opening velum port's node was pumped over it
  (2026-11-29: "mama", "no" diverged at 96 kHz, not at 120). Below FLOOR_CM2 a tubelet's
  volume is held (numerics, see there).
- **Losses**: the visco-thermal law alpha = 3.0e-5 sqrt(f) / a Np/m (Fletcher & Rossing, "The
  Physics of Musical Instruments" 2nd ed. 8.2) as a constant plus three high-passed
  resistances (the woodwinds' ``loss_terms``, copied), Poiseuille's 8 pi mu L / A^2 for
  narrow passages, and Borda-Carnot's rho / 2 (U / A_n)^2 (1 - A_n / A_w)^2 where flow leaves a
  narrow tubelet for a wider one (the jet's loss: what makes a fricative's constriction hold
  back the lungs' pressure).
- **Yielding walls**: per unit wall area a mass, a resistance and a stiffness (Sondhi &
  Schroeter, "A hybrid time-frequency domain articulatory speech synthesizer", IEEE ASSP 35,
  1987: 1.5 g/cm^2, 1600 dyn s/cm^3, 3e5 dyn/cm^3), on the tract's and the nasal tract's
  tubelets. Their motion is radiated too (the neck and cheeks: a voiced stop's murmur).
- **Vocal folds**: Ishizaka & Flanagan's two-mass model ("Synthesis of voiced sounds from a
  two-mass model of the vocal cords", Bell Syst. Tech. J. 51, 1972): see ``Folds``. The flow
  between the trachea's top and the tract's first tubelet obeys the masses' areas implicitly
  (inertance, Bernoulli with the vena contracta's 1.37, viscous losses, the exit's pressure
  recovery; separated at the first mass's exit when the glottis diverges, after Lous,
  Hofmans, Veldhuis & Hirschberg, Acustica 84, 1998). A posterior chink leaks in parallel.
- **Turbulence**: Story's noise (Samlan & Story, JSLHR 54, 2011, Eqs. (1)-(2), after Titze
  2006 and Fant 1960): a flow U_n = N (Re^2 - Re_c^2) 4e-6 cm^3/s with Re = rho U / (mu L),
  Re_c = 1200, N uniform in +-0.5 band-passed 300-3000 Hz, added to the glottal flow (L = the
  glottis' length). In the tract Stevens' jet law instead (``TRACT_NOISE_G``'s comment).
- **Radiation**: lips and nostrils each a radiation mass 8 rho / (3 pi sqrt(pi A)) in parallel
  with 128 rho c / (9 pi^2 A) (Flanagan, "Speech Analysis, Synthesis and Perception" 1972),
  trapezoidal with their node; the lungs a pressure behind rho c / A at the trachea's bottom
  (an absorbing bronchial tree: provisional). The sound is rho / (4 pi r) d/dt of the lips',
  nostrils' and walls' outflow at 1 m.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy import signal

from .tract import CM2, N_SECTIONS, TractGeometry, nasal_cells_cm2, trachea_cells_cm2

RHO = 1.14  # kg/m^3, air at body temperature, saturated (Titze 2006: 0.00114 g/cm^3)
C = 350.0  # m/s, at 37 C (Story's models use 350)
MU = 1.86e-5  # Pa s (Titze 2006: 1.86e-4 poise)
COURANT_MAX = 0.75  # see the module's docstring
FLOOR_CM2 = 0.1  # a tubelet's volume never counts below this area, and its area changes
# below it don't pump (numerics: a nearly shut tubelet is a tiny volume between two heavy
# joints, oscillating at 2 c / L, w dt ~1.8 at the Courant number used: the area changing
# each sample pumped it past leapfrog's limit; its joints keep the true area)
A_MIN = 1e-9  # m^2: an occlusion's numerical leak
CONTROL_HZ = 1000  # articulation is given at this rate and interpolated

# Walls (Sondhi & Schroeter 1987), per unit area, SI.
WALL_MASS = 15.0  # kg/m^2
WALL_R = 16000.0  # kg/(m^2 s)
WALL_K = 3.0e6  # N/m^3
NASAL_PERIMETER = 3.0  # x a circle's: the nasal passages' folded mucosa (provisional, model
# knowledge: the turbinates make the passages slit-like; it sets their losses and wall area)
RADIATE_WALLS = True

# Losses (the woodwinds' fit, air.py loss_terms).
VISCOTHERMAL = 3.0e-5
LOSS_CORNERS_HZ = (150.0, 700.0, 3000.0)
LOSS_REF_RADIUS_M = 7.3e-3

# Turbulence (Samlan & Story 2011).
RE_CRIT = 1200.0  # the glottis (Samlan & Story 2011)
PUMP = 0.0  # x the tubelets' dV/dt pumped into their nodes (0: off; see the docstring)
NOISE_GAIN = 4e-6 * 1e-6  # Story's 4e-6 cm^3/s -> m^3/s
# The tract's turbulence (Stevens, "Airflow and turbulence noise for fricative and stop
# consonants: static considerations", JASA 50, 1971: the source's pressure ~ rho u^3 sqrt(A) / c
# for a jet of speed u through a constriction A, so a narrow jet against the teeth dominates and
# an open tube barely hisses): a pressure source p = G rho u^3 sqrt(A) / c N at every joint,
# applied one tubelet downstream, N band-passed 300 Hz-10 kHz in +-0.5. G is set by a male
# /s/'s level (``TRACT_NOISE_G``; checked separately on the talkers' [h]). Story's Reynolds law
# can't tell those apart: at the tract's joints it made the [h] (790 cm^3/s through the 0.5 cm^2
# epilarynx, Re ~3900) 27-41 dB over the vowel (2026-11-29).
TRACT_NOISE_G = 800.0  # a male /s/ ~18 dB under the vowel (rms): see "Turbulence" in VOICE_PLAN.md
# A jet hitting the teeth radiates far more than one along the walls (Stevens 1971; Shadle,
# "The acoustics of fricative consonants", MIT thesis 1985: obstacle vs wall sources, ~15-20
# dB): the full G for jets formed just behind the incisors (joints after tubelets 36-43: the
# sibilants' places and the labiodental /f/), WALL_NOISE x G elsewhere (provisional). With one
# G for all, an [h] before /i/ hissed +9 dB over the vowel while /s/ sat at -24 (2026-11-29).
OBSTACLE_JOINTS = (36, 43)
WALL_NOISE = 0.1
U_JET_MAX = math.sqrt(2 * 2000.0 / RHO)  # Bernoulli's speed for 2 kPa: a nearly shut joint's
# numerical leak over its 1e-9 m^2 gave unphysical speeds, cubed (a 24 Pa spike at a /d/)
NOISE_BAND_GLOTTIS_HZ = (300.0, 3000.0)
NOISE_BAND_TRACT_HZ = (300.0, 10000.0)

LISTENER_M = 1.0
LUNG_SHORT_HZ = 20.0  # below this the bronchial termination stops absorbing (provisional)


def loss_terms() -> tuple[float, np.ndarray]:
    """(alpha_0, alpha_k per corner) Np/m at LOSS_REF_RADIUS_M fitted to the visco-thermal
    sqrt(f) law over 50 Hz-8 kHz (the woodwinds' air.py, copied)."""
    from scipy.optimize import nnls

    f = np.geomspace(50.0, 8000.0, 200)
    target = VISCOTHERMAL * np.sqrt(f) / LOSS_REF_RADIUS_M
    cols = [np.ones_like(f)] + [f * f / (f * f + fk * fk) for fk in LOSS_CORNERS_HZ]
    a = np.stack(cols, axis=1) / target[:, None]
    coef, _ = nnls(a, np.ones_like(f))
    return float(coef[0]), coef[1:]


@dataclass(frozen=True)
class Folds:
    """Ishizaka & Flanagan's two-mass vocal folds (1972, their Table I values for the male),
    SI. Q scales the stiffnesses up and the masses down (their tension parameter: F0 ~ Q).
    Areas: A_k = A_rest + 2 L x_k (both folds move symmetrically)."""

    m1: float = 0.125e-3
    m2: float = 0.025e-3
    k1: float = 80.0
    k2: float = 8.0
    kc: float = 25.0
    d1: float = 0.25e-2
    d2: float = 0.05e-2
    length: float = 1.4e-2
    eta_k: float = 1.0e6  # 100 cm^-2: the springs' cubic stiffening
    eta_h: float = 5.0e6  # 500 cm^-2: the contact's
    h_ratio: float = 3.0  # contact stiffness x k
    zeta1_open: float = 0.1
    zeta1_closed: float = 1.1
    zeta2_open: float = 0.6
    zeta2_closed: float = 1.9


MALE_FOLDS = Folds()
# The female folds: provisional, model knowledge (Titze, "Physiologic and acoustic
# differences between male and female voices", JASA 85, 1989: membranous length ~1.6x the
# female's, similar stress, so F0 ~1.6x at the same tension; the vibrating thickness ~15 %
# less). Length / 1.6, thickness x 0.85, the vibrating depth x 0.5; masses (~ L T D) and
# stiffnesses (~ stress T D / L) follow, so the masses' frequencies are 1.6x at the same Q.
# The depth: at the male's (x 1) the folds swung half as wide as real female folds (peak area
# 0.068 cm^2, MFDR 150 L/s^2, the vowel 18 dB under the male's); at x 0.5 0.11 cm^2 and
# 330 L/s^2, within the female ranges of Holmberg, Hillman & Perkell, JASA 84, 1988
# (2026-11-29, a held /a/ at 800 Pa).
_LR, _TR, _DR = 1 / 1.6, 0.85, 0.5
FEMALE_FOLDS = Folds(
    m1=0.125e-3 * _LR * _TR * _DR,
    m2=0.025e-3 * _LR * _TR * _DR,
    k1=80.0 * _LR * _TR * _DR * 1.6**2,
    k2=8.0 * _LR * _TR * _DR * 1.6**2,
    kc=25.0 * _LR * _TR * _DR * 1.6**2,
    d1=0.25e-2 * _TR,
    d2=0.05e-2 * _TR,
    length=1.4e-2 * _LR,
)


@dataclass(frozen=True)
class Voice:
    """One speaker's body: tract and nasal geometry, folds, the posterior chink."""

    name: str
    tract: TractGeometry
    folds: Folds
    fs_sim: int
    chink_cm2: float  # the posterior glottal gap, open all cycle (breathiness)


@dataclass
class Controls:
    """Articulation at CONTROL_HZ (m frames): the tract's 44 areas (cm^2), the velopharyngeal
    port (cm^2), the folds' rest area (cm^2, each mass), their tension Q, the lungs' pressure
    (Pa)."""

    tract_cm2: np.ndarray  # (m, 44)
    nasal_port_cm2: np.ndarray  # (m,)
    rest_area_cm2: np.ndarray  # (m,)
    q: np.ndarray  # (m,)
    lung_pa: np.ndarray  # (m,)
    seed: int = 1

    @property
    def seconds(self) -> float:
        return (self.q.size - 1) / CONTROL_HZ


def _band_noise(g: np.random.Generator, n: int, fs: float, band: tuple[float, float]) -> np.ndarray:
    x = g.uniform(-0.5, 0.5, n)
    hi = min(band[1], 0.45 * fs)
    return signal.sosfilt(signal.butter(2, [band[0], hi], "bandpass", fs=fs, output="sos"), x)


def _upsample(a: np.ndarray, n: int, fs: float) -> np.ndarray:
    """Control frames (CONTROL_HZ) to n samples at fs, linearly."""
    t_ctrl = np.arange(a.shape[0]) / CONTROL_HZ
    t = np.arange(n) / fs
    if a.ndim == 1:
        return np.interp(t, t_ctrl, a)
    out = np.empty((n, a.shape[1]))
    for k in range(a.shape[1]):
        out[:, k] = np.interp(t, t_ctrl, a[:, k])
    return out


def simulate(
    voice: Voice,
    ctl: Controls,
    block: int = 4096,
    trace: tuple[float, float] | None = None,
    drive: np.ndarray | None = None,
) -> dict[str, np.ndarray]:
    """Runs the airway over the controls. Returns at voice.fs_sim: 'radiated' (Pa at 1 m),
    'glottal_flow' (m^3/s, chink included), 'glottal_area' (m^2, the narrower mass), 'lips'
    (the lips' outflow), 'nose' (the nostrils'), 'subglottal' and 'oral' (Pa, below and above
    the glottis). ``drive``: a flow (m^3/s per sample) injected just above a shut, still glottis
    instead of the folds (the airway's response: ``response``)."""
    fs = voice.fs_sim
    dt = 1.0 / fs
    g = voice.tract
    fo = voice.folds
    if C * dt / g.section_m > COURANT_MAX:
        raise ValueError(f"{voice.name}: c dt / L = {C * dt / g.section_m:.3f}; raise fs_sim")
    n = int(round(ctl.seconds * fs)) + 1
    rng = np.random.default_rng([ctl.seed, 0x701CE])

    # --- the network: trachea | tract | nose --------------------------------------------
    dx_tr = C * dt / 0.9
    a_tr = trachea_cells_cm2(g, dx_tr) * CM2
    dx_n = g.section_m  # the nasal tract's cells are the tract's tubelets' length
    a_nose = nasal_cells_cm2(g, dx_n) * CM2
    nt, nv, nn = a_tr.size, N_SECTIONS, a_nose.size
    i_tr, i_vt, i_ns = 0, nt, nt + nv
    nodes = nt + nv + nn
    length = np.concatenate([np.full(nt, dx_tr), np.full(nv, g.section_m), np.full(nn, dx_n)])
    frm = np.concatenate(
        [
            np.arange(nt - 1),
            i_vt + np.arange(nv - 1),
            [i_vt + g.nasal_coupling - 1],
            i_ns + np.arange(nn - 1),
        ]
    )
    to = np.concatenate(
        [np.arange(1, nt), i_vt + np.arange(1, nv), [i_ns], i_ns + np.arange(1, nn)]
    )
    n_edges = frm.size
    port_edge = (nt - 1) + (nv - 1)
    lips, nostrils, bottom = i_vt + nv - 1, i_ns + nn - 1, 0
    glot_lo, glot_hi = i_tr + nt - 1, i_vt
    perim_factor = np.ones(nodes)
    perim_factor[i_ns:] = NASAL_PERIMETER
    walled = np.zeros(nodes, dtype=bool)
    walled[i_vt:] = True  # tract and nose; the trachea's cartilage is taken as rigid
    vt_edges = np.arange(nt - 1, nt - 1 + nv - 1)  # joints inside the tract

    # --- control tracks at fs ---------------------------------------------------------------
    alpha0, alpha_k = loss_terms()
    km = np.array([1 - math.exp(-2 * math.pi * fk * dt) for fk in LOSS_CORNERS_HZ])[:, None]
    noise_g = _band_noise(rng, n, fs, NOISE_BAND_GLOTTIS_HZ)
    noise_t = _band_noise(rng, n, fs, NOISE_BAND_TRACT_HZ)

    # Folds.
    def fold_params(qv: float):
        m1, m2 = fo.m1 / qv, fo.m2 / qv
        k1, k2, kc = fo.k1 * qv, fo.k2 * qv, fo.kc * qv
        return m1, m2, k1, k2, kc

    x1 = x2 = v1 = v2 = 0.0
    u_glot = u_chink = 0.0
    a_chink = voice.chink_cm2 * CM2

    p = np.zeros(nodes)
    q = np.zeros(n_edges)
    mhp = np.zeros((len(LOSS_CORNERS_HZ), n_edges))
    wy = np.zeros(nodes)
    wv = np.zeros(nodes)
    ul_lips = ul_nose = ul_lung = 0.0
    out_rad = np.zeros(n)
    out_ug = np.zeros(n)
    out_ag = np.zeros(n)
    out_lips = np.zeros(n)
    out_nose = np.zeros(n)
    out_sub = np.zeros(n)
    out_oral = np.zeros(n)
    a_prev_vt = None
    traced: list[np.ndarray] = []
    p_src = np.zeros(N_SECTIONS - 1)
    jet_gain = np.full(N_SECTIONS - 1, WALL_NOISE)
    jet_gain[OBSTACLE_JOINTS[0] - 1 : OBSTACLE_JOINTS[1]] = 1.0  # joint k follows tubelet k

    for b0 in range(0, n, block):
        b1 = min(n, b0 + block)
        nb = b1 - b0
        t_ctrl = np.arange(ctl.q.size) / CONTROL_HZ
        tb = (b0 + np.arange(nb)) / fs
        avt = np.empty((nb, nv))
        for k in range(nv):
            avt[:, k] = np.interp(tb, t_ctrl, ctl.tract_cm2[:, k])
        avt = np.maximum(avt * CM2, A_MIN)
        port = np.maximum(np.interp(tb, t_ctrl, ctl.nasal_port_cm2) * CM2, A_MIN)
        rest = np.interp(tb, t_ctrl, ctl.rest_area_cm2) * CM2
        qq = np.interp(tb, t_ctrl, ctl.q)
        lung = np.interp(tb, t_ctrl, ctl.lung_pa)
        # Node areas per sample (nb, nodes).
        an = np.empty((nb, nodes))
        an[:, i_tr:i_vt] = a_tr
        an[:, i_vt:i_ns] = avt
        an[:, i_ns:] = a_nose
        an[:, i_ns] = port
        vol = np.maximum(an, FLOOR_CM2 * CM2) * length
        kp = dt * RHO * C * C / vol
        # Pumping: the tract's volume change above the floor.
        af = np.maximum(avt, FLOOR_CM2 * CM2)
        if a_prev_vt is None:
            a_prev_vt = af[0]
        dv = np.diff(np.vstack([a_prev_vt, af]), axis=0) * g.section_m  # (nb, nv)
        a_prev_vt = af[-1]
        # Joints: masses, linear loss, Borda-Carnot coefficients, hp loss coefficients.
        aa, ab = an[:, frm], an[:, to]
        la, lb = length[frm], length[to]
        mass = RHO * (la / (2 * aa) + lb / (2 * ab))
        mass[:, port_edge] = RHO * lb[port_edge] / (2 * ab[:, port_edge])
        a_e = 2.0 / (1.0 / aa + 1.0 / ab)
        l_e = 0.5 * (la + lb)
        pf = 0.5 * (perim_factor[frm] + perim_factor[to])
        r_eq = np.sqrt(a_e / math.pi) / pf  # the hydraulic radius' stand-in
        z_e = RHO * C / a_e
        scale = LOSS_REF_RADIUS_M / r_eq
        r_lin = 2 * alpha0 * scale * l_e * z_e + 8 * math.pi * MU * l_e * pf**2 / a_e**2
        gdt = dt / mass
        a_lin = 0.5 * r_lin * gdt
        bc_pos = np.where(aa < ab, RHO / (2 * aa**2) * (1 - aa / ab) ** 2, 0.0) * 0.5 * gdt
        bc_neg = np.where(ab < aa, RHO / (2 * ab**2) * (1 - ab / aa) ** 2, 0.0) * 0.5 * gdt
        c2base = 2 * alpha_k[:, None, None] * (scale * l_e * z_e)[None] * gdt[None]  # (3, nb, E)
        # Walls.
        wall_area = 2 * np.sqrt(math.pi * an) * perim_factor * length
        # Radiation.
        a_lips = an[:, lips]
        a_nos = an[:, nostrils]
        r_lips = 128 * RHO * C / (9 * math.pi**2 * a_lips)
        l_lips = 8 * RHO / (3 * math.pi * np.sqrt(math.pi * a_lips))
        r_nos = 128 * RHO * C / (9 * math.pi**2 * a_nos)
        l_nos = 8 * RHO / (3 * math.pi * np.sqrt(math.pi * a_nos))
        r_lung = RHO * C / a_tr[0]
        l_lung = r_lung / (2 * math.pi * LUNG_SHORT_HZ)

        for j in range(nb):
            i = b0 + j
            # Joints' flows from p at step i.
            # M dq/dt = dp - R_lin q (trapezoidal) - sum R_k (q - m_k) (backward Euler: a
            # narrow passage's R_k dt / M exceeds 1, where the explicit form diverges).
            a = a_lin[j] + np.where(q > 0, bc_pos[j], bc_neg[j]) * np.abs(q)
            c2 = c2base[:, j]
            den = 1.0 + a + c2.sum(axis=0)
            dp = p[frm] - p[to]
            dp[vt_edges] += p_src
            q = ((1.0 - a) * q + gdt[j] * dp + (c2 * mhp).sum(axis=0)) / den
            mhp += km * (q - mhp)
            # The glottis.
            m1, m2, k1, k2, kc = fold_params(qq[j])
            a1 = rest[j] + 2 * fo.length * x1
            a2 = rest[j] + 2 * fo.length * x2
            ps = p[glot_lo]
            p1 = p[glot_hi]
            at = an[j, glot_hi]
            if drive is not None:
                a1 = a2 = -1.0  # shut and still
            if a1 > 1e-12 and a2 > 1e-12:
                conv = a2 <= a1
                inert = RHO * (fo.d1 / a1 + fo.d2 / a2)
                if conv:
                    r = a2 / at
                    kkin = 0.5 * RHO * (0.37 / a1**2 + (1 - 2 * r * (1 - r)) / a2**2)
                    rv = 12 * MU * fo.length**2 * (fo.d1 / a1**3 + fo.d2 / a2**3)
                else:
                    kkin = 0.5 * RHO * 1.37 / a1**2
                    rv = 12 * MU * fo.length**2 * fo.d1 / a1**3
                bb = inert / dt + rv
                rhs = ps - p1 + inert / dt * u_glot
                u_glot = math.copysign(
                    2 * abs(rhs) / (bb + math.sqrt(bb * bb + 4 * kkin * abs(rhs))), rhs
                )
                uu = u_glot
                p11 = ps - 1.37 * 0.5 * RHO * (uu / a1) ** 2
                p12 = p11 - 12 * MU * fo.length**2 * fo.d1 * uu / a1**3
                if conv:
                    p21 = p12 - 0.5 * RHO * uu * uu * (1 / a2**2 - 1 / a1**2)
                    p22 = p21 - 12 * MU * fo.length**2 * fo.d2 * uu / a2**3
                else:
                    p21 = p22 = p1
                pm1 = 0.5 * (p11 + p12)
                pm2 = 0.5 * (p21 + p22)
            else:
                u_glot = 0.0
                pm1 = ps
                pm2 = p1 if a1 <= 1e-12 else ps
            if a_chink > 0:
                inert_c = RHO * (fo.d1 + fo.d2) / a_chink
                kc_kin = 0.5 * RHO * 1.37 / a_chink**2
                bb = inert_c / dt
                rhs = ps - p1 + bb * u_chink
                u_chink = math.copysign(
                    2 * abs(rhs) / (bb + math.sqrt(bb * bb + 4 * kc_kin * abs(rhs))), rhs
                )
            # The masses (pressures at step i, the new flow).
            f1 = fo.length * fo.d1 * pm1
            f2 = fo.length * fo.d2 * pm2
            s1 = k1 * x1 * (1 + fo.eta_k * x1 * x1)
            s2 = k2 * x2 * (1 + fo.eta_k * x2 * x2)
            z1, z2 = fo.zeta1_open, fo.zeta2_open
            if a1 < 0:
                y = x1 + rest[j] / (2 * fo.length)
                s1 += fo.h_ratio * k1 * y * (1 + fo.eta_h * y * y)
                z1 = fo.zeta1_closed
            if a2 < 0:
                y = x2 + rest[j] / (2 * fo.length)
                s2 += fo.h_ratio * k2 * y * (1 + fo.eta_h * y * y)
                z2 = fo.zeta2_closed
            r1 = 2 * z1 * math.sqrt(m1 * k1)
            r2 = 2 * z2 * math.sqrt(m2 * k2)
            cpl = kc * (x1 - x2)
            if drive is not None:
                f1 = f2 = s1 = s2 = cpl = 0.0
            v1 += dt * (f1 - s1 - cpl - r1 * v1) / m1
            v2 += dt * (f2 - s2 + cpl - r2 * v2) / m2
            x1 += dt * v1
            x2 += dt * v2
            # Turbulence: the glottis' and each tract joint's, one tubelet downstream.
            re_g = RHO * abs(u_glot + u_chink) / (MU * fo.length)
            u_ng = noise_g[i] * NOISE_GAIN * max(re_g * re_g - RE_CRIT * RE_CRIT, 0.0)
            ae_v = a_e[j, vt_edges]
            u_jet = np.minimum(np.abs(q[vt_edges]) / ae_v, U_JET_MAX)
            p_jet = (TRACT_NOISE_G * RHO / C * noise_t[i]) * jet_gain * u_jet**3 * np.sqrt(ae_v)
            p_src[1:] = p_jet[:-1]  # felt by the next joint's flow at the next step
            # Walls (pressures at step i).
            wv = (wv + dt / WALL_MASS * (p - WALL_K * wy)) / (1 + dt * WALL_R / WALL_MASS)
            wv[~walled] = 0.0
            wy += dt * wv
            u_wall = wall_area[j] * wv
            # Pressures to step i + 1.
            net = np.bincount(to, q, nodes) - np.bincount(frm, q, nodes) - u_wall
            if PUMP:
                net[i_vt:i_ns] -= PUMP * dv[j] / dt
            ug = u_glot + u_chink + u_ng
            if drive is not None:
                ug = drive[i]
            net[glot_lo] -= ug
            net[glot_hi] += ug
            # Tract noise: a flow source across the joint downstream of where it is made.
            pk = kp[j]
            p_old_l, p_old_n, p_old_b = p[lips], p[nostrils], p[bottom]
            p += pk * net
            # Boundaries, implicit with their node: lips, nostrils, lungs.
            beta = dt / (2 * l_lips[j])
            k = pk[lips]
            pl = (p[lips] - k * (ul_lips + beta * p_old_l / 2)) / (1 + k * beta / 2 + k / r_lips[j])
            ul_new = ul_lips + beta * (p_old_l + pl)
            lips_out = 0.5 * (ul_lips + ul_new) + pl / r_lips[j]
            ul_lips = ul_new
            p[lips] = pl
            beta = dt / (2 * l_nos[j])
            k = pk[nostrils]
            pn = (p[nostrils] - k * (ul_nose + beta * p_old_n / 2)) / (
                1 + k * beta / 2 + k / r_nos[j]
            )
            un_new = ul_nose + beta * (p_old_n + pn)
            nose_out = 0.5 * (ul_nose + un_new) + pn / r_nos[j]
            ul_nose = un_new
            p[nostrils] = pn
            k = pk[bottom]
            # The lungs: P_L behind r_lung || l_lung (absorbing, but a DC short).
            beta = dt / (2 * l_lung)
            pb = (p[bottom] + k * (ul_lung + beta * (lung[j] - p_old_b / 2) + lung[j] / r_lung)) / (
                1 + k * beta / 2 + k / r_lung
            )
            ul_lung += beta * (2 * lung[j] - p_old_b - pb)
            p[bottom] = pb
            # Outputs.
            out_rad[i] = lips_out + nose_out + (u_wall.sum() if RADIATE_WALLS else 0.0)
            out_ug[i] = u_glot + u_chink
            out_ag[i] = max(min(a1, a2), 0.0)
            out_lips[i] = lips_out
            out_nose[i] = nose_out
            out_sub[i] = ps
            out_oral[i] = p1
            if trace is not None and trace[0] * fs <= i < trace[1] * fs:
                traced.append(np.concatenate([p, q]))
    radiated = RHO / (4 * math.pi * LISTENER_M) * np.gradient(out_rad, dt)
    return {
        "radiated": radiated,
        "glottal_flow": out_ug,
        "glottal_area": out_ag,
        "lips": out_lips,
        "nose": out_nose,
        "subglottal": out_sub,
        "oral": out_oral,
        "trace": np.array(traced),
        "layout": np.array([nt, nv, nn]),
    }


def response(
    voice: Voice, area_cm2: np.ndarray, port_cm2: float = 0.0, seconds: float = 1.0, seed: int = 7
) -> tuple[np.ndarray, np.ndarray]:
    """The airway's transfer from a volume velocity above the shut glottis to the radiated
    pressure at 1 m, for a held shape (44 areas, cm^2): white flow in, Welch's H1 estimate.
    Returns (f_hz, |H| dB)."""
    m = int(seconds * CONTROL_HZ) + 1
    ctl = Controls(
        np.tile(area_cm2, (m, 1)), np.full(m, port_cm2), np.zeros(m), np.ones(m), np.zeros(m), seed
    )
    fs = voice.fs_sim
    n = int(round(ctl.seconds * fs)) + 1
    u = np.random.default_rng([seed, 0xD21]).standard_normal(n) * 1e-5
    r = simulate(voice, ctl, drive=u)
    skip = int(0.05 * fs)
    f, pxy = signal.csd(u[skip:], r["radiated"][skip:], fs, nperseg=1 << 13)
    _, pxx = signal.welch(u[skip:], fs, nperseg=1 << 13)
    return f, 20 * np.log10(np.abs(pxy / pxx) + 1e-30)


def resonances(f: np.ndarray, h_db: np.ndarray, n: int = 3, lo: float = 150.0) -> list[float]:
    """The first n peaks of a response (parabolic interpolation), above lo Hz. The radiation's
    +6 dB / octave is taken out first, so a peak is the airway's own."""
    g = h_db - 20 * np.log10(np.maximum(f, 1.0))
    pk, _ = signal.find_peaks(g, prominence=3.0)
    out = []
    for k in pk:
        if f[k] < lo or k == 0 or k >= g.size - 1:
            continue
        y0, y1, y2 = g[k - 1], g[k], g[k + 1]
        d = 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2)
        out.append(float(f[k] + d * (f[1] - f[0])))
        if len(out) == n:
            break
    return (out + [0.0] * n)[:n]
