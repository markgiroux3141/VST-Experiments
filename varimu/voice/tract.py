"""The airway's shapes: the vocal tract's area function, the nasal tract and the trachea.

**The vocal tract** is Story's parametric area-function model, 44 tubelets from just above the
glottis (1) to the lips (44):

    A(i) = pi / 4 [Omega(i) + q1 phi1(i) + q2 phi2(i)]^2  x  prod_k C_k(i)

- Omega, phi1, phi2 and each tubelet's length: Story, Vorperian, Bunton & Durtschi, "An
  age-dependent vocal tract model for males and females based on anatomic measurements",
  JASA 143(5), 3079-3102 (2018), Tables III (the adult male, built by PCA from the MRI vowels of
  Story, Titze & Hoffman 1996) and IV (the adult female, derived from it by the anatomic
  measurements of 10 adult female CT scans: VTL 15.53 cm against 17.6). Digits from the PDF's
  text, minus signs read off the page images (web:
  https://sites.arizona.edu/sapl/files/2023/10/Story_Vorperian_etal_2018-1.pdf).
- The vowels' [q1, q2]: the same paper's Table II (the ten MRI vowels; the paper applies them to
  every derived version).
- The consonants C_k (a Gaussian dip superimposed on whatever vowel is under it, so consonants
  coarticulate with their vowels): Story, "A parametric model of the vocal tract area function
  for vowel and consonant simulation", JASA 117(5), 3231-3254 (2005), Eqs. (4)-(9), Tables I
  (stops, nasals, fricatives) and II (the "b" versions of [r] and [l]), fitted to the same
  speaker's MRI consonants (web: https://sites.arizona.edu/sapl/files/2023/10/story_jasa2005-1.pdf).
  Eq. (5)'s split of the range around l_c is implemented as the prose and Eq. (4) define it
  (C = 0.5 at l_c - r_b and l_c + r_f, r_b + r_f = r_c, s_c > 1 puts more of it toward the
  glottis); the PDF's text of Eqs. (5), (7), (8) reads as the opposite, so this is a reading.
  The tables' own q1, q2 per consonant are ignored: Story says they are the speaker's static
  postures, while in speech the substrate is the surrounding vowels.

**The nasal tract**: digitized from Pruthi, Espy-Wilson & Story, "Simulation and analysis of
nasalized vowels based on MRI data", JASA 121(6), 3858-3873 (2007), Fig. 1 (the 1996 male
speaker, decongested): the nasopharynx from the coupling at 8 cm from the glottis, the left and
right passages from the bifurcation at 10 cm to the nostrils at 18.25 cm, summed as one tube of
two passages (web: https://sites.arizona.edu/sapl/files/2023/10/Pruthi_2007-1.pdf). Read by eye
off the figure, +-0.15 cm^2 / +-0.1 cm. The sinuses are left out.

**The trachea**: Bunton & Story, "Identification of synthetic vowels based on selected vocal
tract area functions", JASA 125(1), 19-22 (2009): tapered from 0.3 cm^2 just below the glottis
to a constant 1.5 cm^2, down to the bronchi (web:
https://sites.arizona.edu/sapl/files/2023/10/BuntonStory2009-2.pdf). Its length and taper
length are provisional.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

N_SECTIONS = 44
CM2 = 1e-4  # m^2 per cm^2

# --- Story et al. 2018, Table III (adult male) and Table IV (adult female) --------------------
_MALE_OMEGA = (
    0.80, 0.74, 0.71, 0.72, 0.85, 1.10, 1.35, 1.47, 1.44, 1.39, 1.38,
    1.42, 1.46, 1.49, 1.49, 1.49, 1.50, 1.53, 1.57, 1.59, 1.58, 1.57,
    1.56, 1.56, 1.53, 1.50, 1.46, 1.46, 1.52, 1.60, 1.68, 1.76, 1.86,
    1.97, 2.06, 2.13, 2.17, 2.13, 2.01, 1.84, 1.69, 1.55, 1.43, 1.31,
)  # fmt: skip
_MALE_PHI1 = (
    0.004, -0.014, -0.029, -0.042, -0.054, -0.066, -0.078, -0.091, -0.105, -0.120, -0.137,
    -0.153, -0.170, -0.184, -0.195, -0.203, -0.205, -0.201, -0.191, -0.174, -0.149, -0.118,
    -0.082, -0.040, 0.005, 0.051, 0.097, 0.141, 0.180, 0.213, 0.238, 0.255, 0.261,
    0.257, 0.244, 0.221, 0.192, 0.158, 0.122, 0.089, 0.061, 0.043, 0.038, 0.047,
)  # fmt: skip
_MALE_PHI2 = (
    0.003, -0.020, -0.052, -0.084, -0.109, -0.124, -0.131, -0.129, -0.121, -0.108, -0.092,
    -0.073, -0.053, -0.032, -0.009, 0.015, 0.040, 0.067, 0.095, 0.123, 0.150, 0.176,
    0.198, 0.214, 0.224, 0.224, 0.214, 0.193, 0.160, 0.117, 0.066, 0.009, -0.048,
    -0.100, -0.140, -0.163, -0.160, -0.129, -0.065, 0.028, 0.141, 0.256, 0.344, 0.356,
)  # fmt: skip
_FEMALE_OMEGA = (
    0.63, 0.58, 0.56, 0.60, 0.76, 1.00, 1.17, 1.18, 1.13, 1.14, 1.17,
    1.21, 1.24, 1.25, 1.25, 1.27, 1.30, 1.34, 1.35, 1.35, 1.35, 1.35,
    1.35, 1.34, 1.31, 1.30, 1.32, 1.40, 1.49, 1.58, 1.66, 1.76, 1.87,
    1.96, 2.03, 2.08, 2.07, 2.00, 1.86, 1.72, 1.60, 1.49, 1.39, 1.29,
)  # fmt: skip
_FEMALE_PHI1 = (
    0.003, -0.012, -0.026, -0.037, -0.048, -0.058, -0.069, -0.082, -0.096, -0.111, -0.126,
    -0.141, -0.154, -0.164, -0.170, -0.172, -0.168, -0.158, -0.141, -0.119, -0.090, -0.057,
    -0.019, 0.020, 0.061, 0.101, 0.139, 0.174, 0.203, 0.225, 0.240, 0.246, 0.244,
    0.234, 0.216, 0.192, 0.163, 0.132, 0.102, 0.074, 0.053, 0.040, 0.037, 0.047,
)  # fmt: skip
_FEMALE_PHI2 = (
    0.002, -0.018, -0.047, -0.074, -0.093, -0.104, -0.105, -0.101, -0.091, -0.077, -0.061,
    -0.044, -0.025, -0.005, 0.016, 0.039, 0.063, 0.088, 0.113, 0.137, 0.159, 0.178,
    0.192, 0.197, 0.197, 0.186, 0.166, 0.136, 0.097, 0.052, 0.002, -0.048, -0.094,
    -0.131, -0.155, -0.155, -0.138, -0.093, -0.023, 0.069, 0.172, 0.272, 0.340, 0.351,
)  # fmt: skip

# Table II: [q1, q2] of the ten MRI vowels. Schwa is the neutral tract (Story 2005: q = 0).
VOWEL_Q = {
    "i": (-5.10, 0.88),
    "ɪ": (-2.57, 0.93),
    "ɛ": (-1.07, 1.22),
    "æ": (0.66, 2.22),
    "ʌ": (2.55, 0.10),
    "ɑ": (3.86, 1.35),
    "ɔ": (3.47, -0.45),
    "o": (0.00, -2.69),
    "ʊ": (1.68, -1.87),
    "u": (-3.48, -1.70),
    "ə": (0.0, 0.0),
    # /e/ (the onset of "hayed"'s diphthong) isn't in the MRI set: provisional, the midpoint
    # of /ɪ/ and /ɛ/ in [q1, q2] (model knowledge: /e/ sits between them in F1-F2).
    "e": (-1.82, 1.08),
}


@dataclass(frozen=True)
class Constriction:
    """One superposition function C(i) (Story 2005 Eqs. (5)-(9)): location l_c (tubelet
    index, 1 = glottis end), constriction area a_c (cm^2), range r_c (tubelets between the
    C = 0.5 points), skewing quotient s_c, magnitude m_c (0 off, 1 the area realized, > 1
    spread over several tubelets)."""

    lc: float
    ac_cm2: float
    rc: float
    sc: float = 1.0
    mc: float = 1.0


@dataclass(frozen=True)
class Consonant:
    """A consonant's place and manner: its constrictions, the nasal port (cm^2), and what the
    glottis and the speaker do (``voiced``; ``manner`` stop / nasal / fricative / approximant
    / glottal)."""

    constrictions: tuple[Constriction, ...]
    manner: str
    voiced: bool
    nasal_cm2: float = 0.0


def _c(lc, ac, rc, sc, mc):
    return Constriction(lc, ac, rc, sc, mc)


# Story 2005 Table I (stops, nasals, fricatives) and Table II's "b" rows ([r], [l]). Voiced
# cognates share their voiceless partner's shape (the MRI shapes were held voiceless).
_P = (_c(44, 0.0, 4, 1.0, 1.1),)
_T = (_c(39, 0.0, 6, 1.1, 1.3),)
_K = (_c(30, 0.0, 10, 1.5, 1.2),)
_F = (_c(43, 0.1, 4, 1.0, 1.0),)
_TH = (_c(42, 0.05, 9, 0.3, 1.0),)
_S = (_c(41, 0.05, 9, 0.6, 1.0),)
_SH = (_c(36, 0.05, 11, 0.4, 1.0),)
CONSONANTS: dict[str, Consonant] = {
    "p": Consonant(_P, "stop", False),
    "b": Consonant(_P, "stop", True),
    "t": Consonant(_T, "stop", False),
    "d": Consonant(_T, "stop", True),
    "k": Consonant(_K, "stop", False),
    "g": Consonant(_K, "stop", True),
    "m": Consonant((_c(44, 0.0, 4, 1.0, 1.1),), "nasal", True, 1.04),
    "n": Consonant((_c(38, 0.0, 11, 3.0, 1.3),), "nasal", True, 1.09),
    "ŋ": Consonant((_c(31, 0.0, 8, 1.5, 2.0),), "nasal", True, 1.26),
    "f": Consonant(_F, "fricative", False),
    "v": Consonant(_F, "fricative", True),
    "θ": Consonant(_TH, "fricative", False),
    "ð": Consonant(_TH, "fricative", True),
    "s": Consonant(_S, "fricative", False),
    "z": Consonant(_S, "fricative", True),
    "ʃ": Consonant(_SH, "fricative", False),
    "ʒ": Consonant(_SH, "fricative", True),
    "r": Consonant((_c(12, 0.4, 4, 1, 1), _c(32, 0.1, 6, 1, 1)), "approximant", True),
    "l": Consonant((_c(12, 3.0, 4, 1, 1), _c(40, 0.1, 4, 1, 1)), "approximant", True),
    # Glides: provisional, model knowledge (Stevens, "Acoustic Phonetics" 1998, ch. 9: a
    # glide's constriction ~0.17-0.3 cm^2, narrower than its vowel's): [w] the lips of [u],
    # [j] the palate of [i] (its narrowest tubelets, ~33-36 in this model).
    "w": Consonant((_c(44, 0.17, 4, 1.0, 1.0), _c(30, 0.3, 8, 1.0, 1.0)), "approximant", True),
    "j": Consonant((_c(35, 0.2, 8, 1.0, 1.0),), "approximant", True),
    "h": Consonant((), "glottal", False),
}
# Where a consonant's substrate is pulled toward, if it has one (the glides' and [r]'s
# vowels; Story 2005 Table II's "b" q's for [r] and [l], on the 2005 modes, close to 2018's).
CONSONANT_Q = {"r": (0.0, -1.0), "l": (2.0, -2.0), "w": VOWEL_Q["u"], "j": VOWEL_Q["i"]}


# --- the nasal tract (Pruthi et al. 2007 Fig. 1) ---------------------------------------------
NASAL_X0_CM = 8.0  # the coupling, from the glottis
_NASOPHARYNX = ((8.0, 2.8), (8.3, 2.6), (8.7, 3.3), (9.2, 3.8), (9.5, 4.0), (9.8, 4.5), (10.0, 4.1))
_LEFT = (
    (10.0, 2.0), (10.3, 2.2), (10.8, 1.4), (11.2, 1.5), (11.6, 2.0), (12.0, 2.3), (12.3, 2.9),
    (12.8, 2.7), (13.2, 2.8), (13.6, 2.7), (14.0, 3.0), (14.4, 3.1), (14.8, 2.9), (15.2, 3.7),
    (15.4, 3.9), (15.8, 2.8), (16.3, 1.8), (16.8, 1.4), (17.2, 1.3), (17.6, 0.8), (18.0, 0.5),
    (18.25, 0.3),
)  # fmt: skip
_RIGHT = (
    (10.0, 1.9), (10.2, 2.2), (10.8, 1.5), (11.2, 1.6), (11.6, 2.0), (12.0, 2.0), (12.4, 1.9),
    (12.8, 1.7), (13.2, 1.6), (13.6, 1.8), (14.0, 1.8), (14.6, 1.9), (15.0, 1.2), (15.6, 1.2),
    (16.4, 1.0), (17.0, 1.1), (17.2, 1.3), (17.6, 0.9), (18.0, 1.0), (18.25, 0.5),
)  # fmt: skip
NASAL_END_CM = 18.25
NASAL_BIFURCATION_CM = 10.0


def nasal_area_cm2(x_cm: np.ndarray) -> np.ndarray:
    """The male speaker's nasal tract at x cm from the glottis (both passages summed)."""
    x = np.asarray(x_cm, dtype=float)
    npx = np.interp(x, *zip(*_NASOPHARYNX, strict=True))
    lr = np.interp(x, *zip(*_LEFT, strict=True)) + np.interp(x, *zip(*_RIGHT, strict=True))
    return np.where(x < NASAL_BIFURCATION_CM, npx, lr)


@dataclass(frozen=True)
class TractGeometry:
    """A speaker's airway structure (everything that isn't articulation)."""

    name: str
    omega: tuple[float, ...]
    phi1: tuple[float, ...]
    phi2: tuple[float, ...]
    section_m: float  # each tubelet's length
    nasal_coupling: int  # the tubelet the velum opens from (1-based)
    nasal_length_scale: float  # the nasal tract's length relative to the male speaker's
    nasal_area_scale: float  # and its areas
    trachea_m: float
    trachea_taper_m: float


MALE = TractGeometry(
    "male",
    _MALE_OMEGA,
    _MALE_PHI1,
    _MALE_PHI2,
    section_m=0.400e-2,
    # Story 2005 ("the nasal coupling location ... approximately section 22, or 8.7 cm").
    nasal_coupling=22,
    nasal_length_scale=1.0,
    nasal_area_scale=1.0,
    # provisional, model knowledge: glottis to the carina ~12 cm plus the main bronchi
    trachea_m=0.17,
    trachea_taper_m=0.01,
)
# The female speaker's nasal tract and trachea are the male's scaled: provisional, model
# knowledge (lengths by the VTL ratio 15.53 / 17.6, as Story et al. 2018 scale the tract's
# length; areas by the square of the two Omega's mean diameter ratio, 1.36 / 1.52).
_VTL_RATIO = 15.53 / 17.6
FEMALE = TractGeometry(
    "female",
    _FEMALE_OMEGA,
    _FEMALE_PHI1,
    _FEMALE_PHI2,
    section_m=0.353e-2,
    nasal_coupling=22,
    nasal_length_scale=_VTL_RATIO,
    nasal_area_scale=(1.36 / 1.52) ** 2,
    trachea_m=0.17 * _VTL_RATIO,
    trachea_taper_m=0.01 * _VTL_RATIO,
)


def substrate_cm2(g: TractGeometry, q1: float, q2: float) -> np.ndarray:
    """The vowel substrate's 44 areas (cm^2)."""
    d = np.asarray(g.omega) + q1 * np.asarray(g.phi1) + q2 * np.asarray(g.phi2)
    return math.pi / 4 * np.maximum(d, 0.0) ** 2


def superposition(c: Constriction, v_cm2: np.ndarray) -> np.ndarray:
    """C(i) over the 44 tubelets for a constriction on the substrate v (Story 2005)."""
    i = np.arange(1, N_SECTIONS + 1, dtype=float)
    v_lc = float(np.interp(c.lc, i, v_cm2))
    dc = 1.0 - c.ac_cm2 / max(v_lc, 1e-9)
    rb = c.rc * c.sc / (1 + c.sc)
    rf = c.rc / (1 + c.sc)
    w = np.where(i < c.lc, rb, rf)
    shape = np.exp(-math.log(2.0) * ((i - c.lc) / np.maximum(w, 1e-6)) ** 2)
    return np.maximum(1.0 - c.mc * dc * shape, 0.0)


def area_cm2(
    g: TractGeometry,
    q1: float,
    q2: float,
    constrictions: tuple[tuple[Constriction, float], ...] = (),
) -> np.ndarray:
    """The 44 areas (cm^2): the substrate times each (constriction, activation 0..1); the
    activation scales m_c (Story's timing parameter)."""
    v = substrate_cm2(g, q1, q2)
    a = v.copy()
    for c, act in constrictions:
        if act <= 0:
            continue
        cc = Constriction(c.lc, c.ac_cm2, c.rc, c.sc, c.mc * act)
        a *= superposition(cc, v)
    return a


def nasal_cells_cm2(g: TractGeometry, dx_m: float) -> np.ndarray:
    """The nasal tract (both passages summed) sampled at cell centres dx apart, from the
    velopharyngeal port to the nostrils (the first cell's area is the port's: set per sample)."""
    length_m = (NASAL_END_CM - NASAL_X0_CM) * 1e-2 * g.nasal_length_scale
    n = max(int(round(length_m / dx_m)), 4)
    x_cm = NASAL_X0_CM + (np.arange(n) + 0.5) / n * (NASAL_END_CM - NASAL_X0_CM)
    return nasal_area_cm2(x_cm) * g.nasal_area_scale


def trachea_cells_cm2(g: TractGeometry, dx_m: float) -> np.ndarray:
    """The trachea from the bronchi (index 0) up to just below the glottis."""
    n = max(int(round(g.trachea_m / dx_m)), 4)
    depth = (n - np.arange(n) - 0.5) * dx_m  # below the glottis
    return np.interp(depth, [0.0, g.trachea_taper_m], [0.3, 1.5])
