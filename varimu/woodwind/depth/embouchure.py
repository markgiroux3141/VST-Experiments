"""The measured embouchure as an option (docs/CLARINET_DEPTH_PLAN.md, the order's step 2).

Dalmont, Gilbert & Ollivier 2003 (JASA 114, 2253; ``cache/woodwind/sources/clarinet/``) measured the
quasi-static reed on real mouthpieces and reeds in an artificial mouth with a lip. Their Table 1 /
Sec. 4.5: H0 0.4-1.0 mm (0.4 mm "a rather tight embouchure", ~1 mm the free reed), k ~100 mbar/mm
(varying under 50 %), p_M ~60 mbar tight to ~80 loose, the effective width w = alpha x 14 mm (the
tip's) with alpha 0.85-1.30 (Fig. 9's embouchure 0.95). The clarinet's reed sits at the tight /
narrow ends: H0 0.4 mm, w 12 mm, so p_M 4 kPa and U_max 151 cm^3/s, under their measured
200-600 cm^3/s.

``DALMONT_MID``: their middle, the plan's agreed set: H0 0.6 mm (Fig. 7's and Fig. 8's embouchures,
both 0.6 mm), k unchanged at 100 mbar/mm (Sec. 4.5's typical), so p_M 6.0 kPa (Table 1's tight 60
mbar), w 13.3 mm (Fig. 9: alpha 0.95 x 14 mm). U_max = (2/3) w H0 sqrt(2 p_M / 3 rho) = 308 cm^3/s,
inside their range. The reed's dynamics are kept (1600 Hz, 9550 1/s): with k unchanged the mass per
area p_M / H0 / w_r^2 is the clarinet's too, so only the opening at rest and the slit's width move.

The clarinet's breath law is in gamma = p_mouth / p_M (``air.perform``, ``loudness``) and reads
``air.REED_CLOSING_PA`` at call time, so under this reed every velocity blows 1.5 x the pascals (its
per-note level table, measured on the clarinet's reed, is reused: a stand-in). Tuning: ``tune`` runs
``clarinet.tune``'s secant (the mouthpiece's deficit, the one tuned value) under this reed, cached
apart from the clarinet's (``clarinet.tune``'s cache tag knows only the reed's f and g).
"""

from __future__ import annotations

from contextlib import contextmanager

from .. import clarinet as cl
from .reed import REEDS, ReedParams, engine_reed

DALMONT_MID = REEDS["dalmont_mid"]


@contextmanager
def clarinet_reed(r: ReedParams | None):
    """``air``'s reed constants set to ``r`` for clarinet runs (None: the clarinet's own). The
    reed's f and g must be the clarinet's (``clarinet.simulate`` sets those from
    ``clarinet.REED``)."""
    if r is None:
        yield
        return
    if (r.f_hz, r.damping_s) != (cl.REED_F_HZ, cl.REED_DAMPING_S):
        raise ValueError(
            "clarinet runs take the clarinet's reed dynamics: change f / g by use_reed"
        )
    keep = (cl.REED_P_M_PA, cl.REED_H0_M, cl.REED_W_M, cl.REED_ROLL)
    cl.use_embouchure(r.p_m_pa, r.opening_m, r.width_m, r.roll)  # clarinet.air_reed sets air's
    try:
        with engine_reed(r):
            yield
    finally:
        cl.use_embouchure(*keep)


def tag(r: ReedParams) -> str:
    roll = f"_roll{r.roll_start:g}_{r.roll_gain:g}" if r.roll else ""
    return f"pm{r.p_m_pa:.0f}_h{r.opening_m * 1e6:.0f}_w{r.width_m * 1e5:.0f}{roll}"


def tune(r: ReedParams | None, verbose: bool = False) -> cl.Geometry:
    """The clarinet's tuning (its mouthpiece deficit) under reed ``r``; None: the clarinet's own.
    ``clarinet.tune``'s cache keeps reeds apart (``clarinet.reed_tag``)."""
    if r is None:
        return cl.tune(verbose=verbose)
    with clarinet_reed(r):
        return cl.tune(verbose=verbose)
