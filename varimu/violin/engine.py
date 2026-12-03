"""One coupled violin per sample (docs/VIOLIN_PLAN.md, "The engine").

The four strings (``fd``, one transverse polarization: the bow's, parallel to the top plate)
end on the bridge's top, whose horizontal motion they share; the bridge rocks on the body
(``body``: one linear system, diagonalized and stepped exactly per sample with the strings'
force held over the step). The string ends move with the bridge (implicit: the strings' end
springs T / h are solved with the bridge's step; explicit, the light bridge and the lightest
body modes went unstable).

Contacts, each through a spreading vector on its string (``fd.Grid.spread``), solved
implicitly inside the step:
- **the bow** at a distance from the bridge, its hair moving at the bow's speed and pressed
  with a normal force per string (the bow's angle shares it out); the friction force
  follows the rosin curve with stick, its root chosen with hysteresis (McIntyre, Schumacher
  & Woodhouse 1983: stay stuck while the static limit holds, keep to the slipping branch
  that continues the last sample's);
- **a finger**: a spring and a damper from the string to the fingerboard, both growing as
  the finger presses (a light touch damps, a pressed finger clamps), averaged over the step
  (energy-conserving for the spring).

**Torsion** (optional, ``torsion``: a grid per string, docs/VIOLIN_PLAN.md "VN1"): the bow
grips the string's surface, which moves at u_t + r theta_t, so the friction force also twists
the string. Each string's twist is a second grid for its surface's displacement r theta (a
wave of the torsional speed, mass per length I / r^2, rigid at the bridge and the nut: the
bridge takes almost no torque, Woodhouse & Loach 1999 via Mores 2019), driven by the same
friction force at the bow, its free surface velocity added to the transverse one in the
friction solve (the impedance the bow sees is the two in parallel, Z0 ZT / (Z0 + ZT): Cremer;
Schoonderwaldt). A finger grips the surface as it grips the string (the same contact).

**The bow's contact** (optional, ``BowModel``, docs/VIOLIN_PLAN.md "VN4"): instead of one
point with the rosin's friction curve,
- the hair ribbon as several contact points across its width (Pitteroff & Woodhouse 1998's
  finite-width bow: each point sticks and slips on its own, "differential slipping"), spaced at
  least two grid spacings apart so their spreading vectors don't overlap (within a step the
  explicit scheme couples nothing farther apart): as many as the width allows on each string,
  the normal force shared equally;
- each point's hair compliant along the bowing direction (a massless spring of the ribbon's
  stiffness shared by the points: the hair's contact moves at the bow's speed less the rate of
  its stretch, dv = v_string - v_bow + (F - F_prev) / (K k)); or, with ``hair_waves``
  (docs/VIOLIN_PLAN.md "The hair's longitudinal modes"), the hair's two halves as lossy
  waveguides from the contact to the frog and to the tip (clamped ends: velocity waves reflect
  inverted, a one-pole low-pass per round trip, unity at DC, for the loss): the contact's hair
  moves at v_in - F / (2 Z), Z each half's wave impedance per point (``HairWaves``), so the
  friction drives the hair's quarter-wave modes; at low frequencies the two lines are the
  spring E A (1 / L1 + 1 / L2);
- **thermal friction** (``thermal``: varimu.violin.thermal, Woodhouse 2003): each point's
  friction coefficient a function of its own contact temperature, heated by its friction
  power, Coulomb's within the step;
- per point, the rosin's fast fluctuation of the friction (``Controls.rosin``); with
  ``BowModel.rosin_slip_v_m_s`` > 0 its amplitude grows with the point's own sliding speed, as
  (|dv| / rosin_slip_v_m_s) ** rosin_slip_exp (capped at ``rosin_slip_cap``), and vanishes while
  the point sticks (docs/VIOLIN_PLAN.md "The bow's noise": a rough contact's friction noise rises
  with the sliding speed, Ben Abdelounis et al., Wear 268, 2010; 0: the old fluctuation).

**A plucking finger** (optional, ``Pluck`` and ``Controls.pluck_*``, docs/VIOLIN_PLAN.md
"Pizzicato"), after Chadefaux, Le Carrou & Fabre's harp plucking (JASA 131, 2012; 133, 2013):
the fingertip's pad a spring and a damper in parallel (their Kelvin-Voigt finger) from the
string, over the pad's width, to the fingertip's lateral position, solved implicitly as the
stopping finger is but toward the fingertip instead of the fingerboard (the sticking phase);
when the pad's force reaches the grip's limit (the skin's friction times the finger's push,
``pluck_release_n``) the string slips off the skin, the contact fading over ``slip_s`` (the
slipping phase), and the finger stays off the string until it is lifted (press 0) and touches
again.

**The second polarization** (optional, ``vertical``: the coupling c, docs/VIOLIN_PLAN.md
"Pizzicato"): each string's motion normal to the top plate on a twin grid, its end on the
bridge's vertical motion, which is c times the body's coordinate (a vertical force drives the
body as c F: the vertical admittance c^2 times the measured horizontal one, the same modes;
provisional, fitted to the Iowa pizzicato's decays). The bow drives the horizontal polarization
only; a stopping finger holds both; a plucking finger pulls at ``Pluck.angle_rad`` from the
bowing plane (one isotropic pad: it lets go when its force's magnitude reaches the grip).

**The stick's modes** (optional, ``Stick``, docs/VIOLIN_PLAN.md "The stick's modes"): the string
drives the bow. The friction force along the hair (summed over the strings) excites the bow's
modes above the bounce (resonators with no response at DC: the steady pull is the player's), and
their sum modulates every string's bow force one sample later, fn (1 + m). The friction is
periodic in Helmholtz motion, at f0 and above, past the modes; irregular slipping is broadband and
drives them at resonance.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from scipy import sparse
from scipy.sparse._sparsetools import csr_matvec as _csr_matvec

from . import fd
from . import thermal as th

FS_SIM = 96_000


@dataclass(frozen=True)
class Friction:
    """mu(dv) = mu_d + (mu_s - mu_d) v0 / (v0 + |dv|) while slipping, up to mu_s sticking."""

    mu_s: float
    mu_d: float
    v0_m_s: float


@dataclass(frozen=True)
class Finger:
    """A finger's contact: stiffness and damping when fully pressed, and how pressing
    reaches them (``press`` 0..1: the damping from the first touch, the stiffness once the
    string is pushed onto the board, past ``clamp_from``)."""

    k_n_m: float
    r_n_s_m: float
    width_m: float
    clamp_from: float = 0.5
    # the fingertip's pulp on the speaking string beside the clamp (docs/VIOLIN_PLAN.md
    # "Pizzicato"): a damper only, ``pulp_offset_m`` toward the bridge from the stopping point
    # over ``pulp_width_m``, growing with the press as the damping does (0: none)
    pulp_r_n_s_m: float = 0.0
    pulp_offset_m: float = 0.004
    pulp_width_m: float = 0.006


@dataclass(frozen=True)
class Pluck:
    """A plucking fingertip: the pad's stiffness and damping, its contact's width along the
    string, and the slipping phase's length (the contact fading as the string slides off)."""

    k_n_m: float
    r_n_s_m: float
    width_m: float
    slip_s: float
    angle_rad: float = 0.0  # the pull's direction from the bowing plane (the second polarization)


@dataclass(frozen=True)
class Stick:
    """The bow's modes driven by the friction (the module's docstring): their frequencies, Q,
    and the gain at resonance, the bow force's relative change per newton of friction."""

    modes_hz: tuple[float, ...]
    q: float
    gain_per_n: float


@dataclass(frozen=True)
class HairWaves:
    """The hair's longitudinal waves (the module's docstring): the bundle's wave impedance
    E A / c (kg/s), each half's round trip in samples (frog side, tip side), the loss filter's
    pole (each round trip y = (1 - a) x + a y)."""

    z_kg_s: float
    delays: tuple[int, int]
    loss_a: float


@dataclass(frozen=True)
class BowModel:
    """The bow's contact (the module's docstring). ``hair_k_n_m``: the ribbon's longitudinal
    stiffness at the contact, inf for rigid hair; ``thermal``: the contact's heat kernel, None
    for the friction curve (``Friction``, which also calibrates the thermal law)."""

    width_m: float = 0.0
    max_points: int = 4
    hair_k_n_m: float = math.inf
    thermal: th.Kernel | None = None
    thermal_law: str = th.LAW
    rosin_slip_v_m_s: float = 0.0
    rosin_slip_exp: float = 0.75
    rosin_slip_cap: float = 10.0
    hair_waves: HairWaves | None = None
    # the contact's heat while the bow is off the string (a study, docs/VIOLIN_PLAN.md "Spiccato's
    # landing, the friction"): 0 it keeps (frozen, the default), 1 it decays as in contact (the
    # kernel's own lags), inf it is gone (each landing on cold rosin); between, the lags' decay per
    # step raised to this power
    flight_cool: float = 0.0


@dataclass
class Body:
    """A linear system driven by the horizontal force F at the bridge's top:
    x' = A x + b F, the top's displacement w = cw . x, the sound p = cp . x + dp F (Pa at
    1 m; ``dp`` the force's direct part: modes driven at the bridge accelerate by F / m at
    once)."""

    a: np.ndarray
    b: np.ndarray
    cw: np.ndarray
    cp: np.ndarray
    dp: float = 0.0


@dataclass
class Controls:
    """Per sample at FS_SIM. ``bow_force_n`` (n x strings); ``bow_x_m`` the bow's distance
    from the bridge; ``fingers``: per finger (string index (n, int; -1 off), its distance
    from the bridge (n), press 0..1 (n))."""

    bow_v_m_s: np.ndarray
    bow_force_n: np.ndarray
    bow_x_m: np.ndarray
    finger_string: np.ndarray  # (n, fingers) int
    finger_x_m: np.ndarray  # (n, fingers)
    finger_press: np.ndarray  # (n, fingers)
    noise: np.ndarray | None = None  # (n,) the bow force's relative fluctuation (hair, rosin)
    # (n, BowModel.max_points): each contact point's own fluctuation of its friction, relative
    rosin: np.ndarray | None = None
    # plucking fingers (n, P): string (int, -1 off), distance from the bridge, the fingertip's
    # lateral position (m, along the bowing direction), the pad's press 0..1 (0: off the
    # string; a touch from 0 re-arms the grip), the grip's limit (N; inf: a damping touch that
    # never lets go)
    pluck_string: np.ndarray | None = None
    pluck_x_m: np.ndarray | None = None
    pluck_y_m: np.ndarray | None = None
    pluck_press: np.ndarray | None = None
    pluck_release_n: np.ndarray | None = None
    # (n,) the share of the hair ribbon's points touching the string, 0..1 (None: all of them):
    # the hairs landing one by one (a tilted bow's fingerboard-side edge first: the points nearest
    # the fingerboard carry the force), docs/VIOLIN_PLAN.md "Off-the-string strokes"
    bow_contact: np.ndarray | None = None
    # an open-loop study (None: off): (sample, string, factor) entries, each string's motion
    # (displacement and velocity, its torsion too) scaled by the factor before that sample's step
    # (spiccato's landing on a stronger or quieter old corner, docs/VIOLIN_PLAN.md "Spiccato's
    # landing, the old corner")
    state_scale: list | None = None


@dataclass
class _Contact:
    """A spreading vector cached for its position: nodes [i0, i1) of its string."""

    x: float = -1.0
    i0: int = 0
    i1: int = 0
    j: np.ndarray = field(default_factory=lambda: np.zeros(0))
    jj: float = 0.0  # h sum J^2


def _place(c: _Contact, g: fd.Grid, x_m: float, width_m: float, tol_m: float) -> _Contact:
    if abs(x_m - c.x) < tol_m:
        return c
    j = g.spread(x_m, width_m)
    nz = np.flatnonzero(j)
    i0, i1 = int(nz[0]), int(nz[-1]) + 1
    jj = float(np.sum(j[i0:i1] ** 2) * g.h)
    return _Contact(x_m, i0, i1, j[i0:i1].copy(), jj)


def _discretize(body: Body, k: float):
    """Diagonal exact (zero-order hold) step of the body: q+ = lam q + beta F,
    w = Re(cw' q), p = Re(cp' q)."""
    ev, vec = np.linalg.eig(body.a)
    inv = np.linalg.inv(vec)
    lam = np.exp(ev * k)
    beta = (lam - 1) / ev * (inv @ body.b)
    return lam, beta, body.cw @ vec, body.cp @ vec


def friction_force(
    dv_free: float, c: float, fn: float, fr: Friction, prev_dv: float, stuck: bool
) -> tuple[float, float, bool]:
    """The friction force F on the string, with the relative slip after it, where dv =
    dv_free + c F (c > 0). Returns (F, dv, stuck)."""
    if fn <= 0.0:
        return 0.0, dv_free, False
    f_stick = -dv_free / c
    can_stick = abs(f_stick) <= fr.mu_s * fn
    if stuck and can_stick:
        return f_stick, 0.0, True
    roots = {}
    a = c * fn
    for side in (1.0, -1.0):
        # side * dv > 0: dv = dv_free - side a (mu_d + dmu v0 / (v0 + side dv))
        # y = side dv: y^2 + (v0 - s) y - s v0 + a dmu v0 = 0, s = side dv_free - a mu_d
        s = side * dv_free - a * fr.mu_d
        bq = fr.v0_m_s - s
        cq = -s * fr.v0_m_s + a * (fr.mu_s - fr.mu_d) * fr.v0_m_s
        disc = bq * bq - 4 * cq
        if disc < 0:
            continue
        sq = math.sqrt(disc)
        ys = [y for y in ((-bq + sq) / 2, (-bq - sq) / 2) if y > 0]
        if ys:
            roots[side] = ys
    if not stuck:
        side = 1.0 if prev_dv > 0 else -1.0
        if side in roots:
            y = min(roots[side], key=lambda y: abs(y - side * prev_dv))
            dv = side * y
            return (dv - dv_free) / c, dv, False
    if can_stick:
        return f_stick, 0.0, True
    # leaving stick (or the slipping branch ended): the far root, in the direction the
    # string is pulled
    side = 1.0 if dv_free > 0 else -1.0
    if side not in roots:
        side = -side
    if side not in roots:  # cannot happen with c > 0; stick at the limit
        f = -math.copysign(fr.mu_s * fn, dv_free)
        return f, dv_free + c * f, False
    dv = side * max(roots[side])
    return (dv - dv_free) / c, dv, False


def simulate(
    grids: list[fd.Grid],
    body: Body,
    friction: Friction,
    finger: Finger | tuple,
    bow_width_m: float,
    ctl: Controls,
    probes: tuple[int, ...] = (),
    torsion: list[fd.Grid] | None = None,
    bow_model: BowModel | None = None,
    pluck: Pluck | None = None,
    vertical: float | None = None,
    stick: Stick | None = None,
) -> dict[str, np.ndarray]:
    """The sound (``radiated``, Pa at 1 m), the bridge's horizontal force (``bridge_n``), the
    bow's relative slip per string (``slip``, n x strings; with a ``bow_model`` its points'
    mean) and the bow's friction force (``bow_n``); with a thermal bow, each string's mean
    contact temperature above ambient (``temperature_k``); with plucking fingers, each one's
    force on the string (``pluck_n``, n x P) and the samples it let go at (``pluck_release``)."""
    k = 1.0 / FS_SIM
    n = ctl.bow_v_m_s.size
    nh = len(grids)  # the strings (their horizontal polarization)
    vert = vertical is not None
    if vert:
        grids = list(grids) + list(grids)  # the twins: the vertical polarization
    ns = len(grids)
    sizes = [g.n - 1 for g in grids]
    zoff = np.concatenate([[0], np.cumsum([s + 1 for s in sizes])])  # z blocks: [w, u...]
    # the operators onto z's layout (the bridge rows empty: the bridge sets them)
    zi = np.concatenate([np.arange(zoff[s] + 1, zoff[s + 1]) for s in range(ns)])
    sel = sparse.csr_matrix((np.ones(zi.size), (zi, np.arange(zi.size))), shape=(zoff[-1], zi.size))
    a1 = (sel @ sparse.block_diag([g.a1 for g in grids])).tocsr()
    a0 = (sel @ sparse.block_diag([g.a0 for g in grids])).tocsr()
    a1.sort_indices()
    a0.sort_indices()
    nz = zoff[-1]
    zw = zoff[:-1]  # the bridge entries in z
    z1 = zoff[:-1] + 1  # each string's node 1
    z, zp, zn = np.zeros(nz), np.zeros(nz), np.zeros(nz)
    lam, beta, cw, cp = _discretize(body, k)
    # one stop per string (``finger`` a Finger for all, or a sequence of four)
    fingers = list(finger) if isinstance(finger, (list, tuple)) else [finger] * nh
    dp = body.dp
    q = np.zeros(lam.size, dtype=complex)
    tmp = np.zeros(lam.size, dtype=complex)
    bow = [_Contact() for _ in range(nh)]
    nf = ctl.finger_x_m.shape[1]
    fing = [_Contact() for _ in range(nf)]
    pulp = [_Contact() for _ in range(nf)]
    fing_string = [-1] * nf
    stuck = [True] * nh
    prev_dv = [0.0] * nh
    out_p = np.zeros(n)
    out_f = np.zeros(n)
    out_slip = np.zeros((n, nh))
    out_bow = np.zeros((n, nh))
    st_on = stick is not None and stick.gain_per_n != 0.0
    if st_on:
        from scipy import signal as _sg

        st_ba = [_sg.iirpeak(f, stick.q, fs=FS_SIM) for f in stick.modes_hz]
        st_x = [[0.0, 0.0, 0.0, 0.0] for _ in st_ba]  # x1, x2, y1, y2 per mode
        st_m = 0.0
        out_stick = np.zeros(n)
    out_probe = np.zeros((n, len(probes)))
    t_h = np.array([g.tension_n / g.h for g in grids])
    k_end = float(t_h.sum())
    if vert:
        cvec = np.array([1.0] * nh + [float(vertical)] * nh)
        ct_h = cvec * t_h
        k_end_c = float(np.sum(cvec * ct_h))
    y0 = float(np.real(cw @ beta))  # the bridge's displacement per force held over a step
    noise = ctl.noise
    contact = ctl.bow_contact
    bow_v, bow_f, bow_x = ctl.bow_v_m_s, ctl.bow_force_n, ctl.bow_x_m
    f_s, f_x, f_p = ctl.finger_string, ctl.finger_x_m, ctl.finger_press
    mv1 = (nz, nz, a1.indptr, a1.indices, a1.data)
    mv0 = (nz, nz, a0.indptr, a0.indices, a0.data)
    bk = [g.b for g in grids]
    hk = [g.h for g in grids]
    k2 = 2 * k
    # torsion: the surfaces' grids, rigid at both ends (their bridge entries stay 0)
    tor = torsion is not None
    if tor:
        toff = np.concatenate([[0], np.cumsum([g.n for g in torsion])])
        ti = np.concatenate([np.arange(toff[s] + 1, toff[s + 1]) for s in range(ns)])
        tsel = sparse.csr_matrix(
            (np.ones(ti.size), (ti, np.arange(ti.size))), shape=(toff[-1], ti.size)
        )
        ta1 = (tsel @ sparse.block_diag([g.a1 for g in torsion])).tocsr()
        ta0 = (tsel @ sparse.block_diag([g.a0 for g in torsion])).tocsr()
        ta1.sort_indices()
        ta0.sort_indices()
        nt = toff[-1]
        tv1 = (nt, nt, ta1.indptr, ta1.indices, ta1.data)
        tv0 = (nt, nt, ta0.indptr, ta0.indices, ta0.data)
        y_t, yp_t, yn_t = np.zeros(nt), np.zeros(nt), np.zeros(nt)
        tbk = [g.b for g in torsion]
        thk = [g.h for g in torsion]
        tbow = [_Contact() for _ in range(ns)]
        tfing = [_Contact() for _ in range(nf)]
    bm = bow_model
    if bm is not None:
        pts = [_Points() for _ in range(nh)]
        rosin = ctl.rosin
        out_temp = np.zeros((n, nh))
        hw = bm.hair_waves
        if hw is not None:
            out_hair = np.zeros((n, nh))
            hw_a, hw_b = hw.loss_a, 1.0 - hw.loss_a
        if bm.thermal is not None:
            th_e, th_w = bm.thermal.step(k)
            npl = th_e.size
            k_per = bm.thermal.k_per_m_s or th.kelvin_per_m_s()
            mu_t = th.law(bm.thermal_law, friction.mu_s, friction.mu_d, friction.v0_m_s)
    plucking = ctl.pluck_string is not None
    if plucking:
        if pluck is None:
            raise ValueError("plucking controls need a Pluck")
        npk = ctl.pluck_string.shape[1]
        pk = [_Contact() for _ in range(npk)]
        pk_string = [-1] * npk
        pk_state = [0] * npk  # 0 off, 1 gripping, 2 slipping, 3 let go (until lifted)
        pk_slip = [0] * npk  # samples into the slipping phase
        slip_n = max(int(round(pluck.slip_s * FS_SIM)), 1)
        pk_y = np.zeros(npk)
        out_pk = np.zeros((n, npk))
        cos_a, sin_a = math.cos(pluck.angle_rad), math.sin(pluck.angle_rad)
        pols = ((0, cos_a), (nh, sin_a)) if vert else ((0, 1.0),)
        releases: list[tuple[int, int]] = []
        p_s, p_x, p_y = ctl.pluck_string, ctl.pluck_x_m, ctl.pluck_y_m
        p_p, p_r = ctl.pluck_press, ctl.pluck_release_n
    scales: dict[int, list[tuple[int, float]]] = {}
    for i_, s_, f_ in ctl.state_scale or ():
        scales.setdefault(int(i_), []).append((int(s_), float(f_)))
        if vert:
            scales[int(i_)].append((int(s_) + nh, float(f_)))
    for i in range(n):
        for s_, f_ in scales.get(i, ()):
            zs_ = slice(zoff[s_] + 1, zoff[s_ + 1])
            z[zs_] *= f_
            zp[zs_] *= f_
            if tor:
                ts_ = slice(toff[s_] + 1, toff[s_ + 1])
                y_t[ts_] *= f_
                yp_t[ts_] *= f_
        zn.fill(0.0)
        _csr_matvec(*mv1, z, zn)
        _csr_matvec(*mv0, zp, zn)  # every interior node, free of the contacts
        if tor:
            yn_t.fill(0.0)
            _csr_matvec(*tv1, y_t, yn_t)
            _csr_matvec(*tv0, yp_t, yn_t)
        # the bow on each string it touches
        vb = bow_v[i]
        for s in range(nh):
            fn = bow_f[i, s]
            if fn <= 0.0:
                stuck[s], prev_dv[s] = False, 0.0
                if bm is not None:
                    pts[s].lift()
                    if bm.thermal is not None and bm.flight_cool > 0.0:
                        for xs in pts[s].temp:
                            if math.isinf(bm.flight_cool):
                                xs.fill(0.0)
                            else:
                                xs *= th_e if bm.flight_cool == 1.0 else th_e**bm.flight_cool
                    if hw is not None:
                        pts[s].hair_reset()
                continue
            if noise is not None:
                fn *= 1.0 + noise[i]
            if st_on:
                fn *= max(1.0 + st_m, 0.0)
            if bm is not None:
                ps = pts[s]
                g = grids[s]
                if abs(bow_x[i] - ps.x) >= 0.05 * hk[s]:
                    npt = (
                        1
                        if bm.width_m <= 0
                        else min(bm.max_points, int(bm.width_m / (2 * hk[s])) + 1)
                    )
                    ps.place(
                        npt,
                        bow_x[i],
                        bm.width_m,
                        g,
                        torsion[s] if tor else None,
                        0 if bm.thermal is None else npl,
                        None if hw is None else hw.delays,
                    )
                npt = ps.n
                m0 = 0  # the first point touching (the ribbon's fingerboard side touches first)
                if contact is not None and contact[i] < 1.0:
                    m0 = npt - max(1, min(npt, int(round(contact[i] * npt))))
                    for m_ in range(m0):  # the hairs not yet down
                        ps.stuck[m_], ps.prev_dv[m_], ps.f_prev[m_] = False, 0.0, 0.0
                n_on = npt - m0
                fp = fn / n_on
                if hw is not None:  # the two halves' lines in parallel at the contact
                    c_hair = n_on / (2.0 * hw.z_kg_s)
                elif math.isfinite(bm.hair_k_n_m):
                    c_hair = n_on / (bm.hair_k_n_m * k)
                else:
                    c_hair = 0.0
                dv_sum = 0.0
                vh_sum = 0.0
                f_sum = 0.0
                t_sum = 0.0
                for m_ in range(m0, npt):
                    c_ = ps.c[m_]
                    zs = slice(zoff[s] + 1 + c_.i0, zoff[s] + 1 + c_.i1)
                    v_free = hk[s] * float(c_.j @ (zn[zs] - zp[zs])) / k2
                    comp = bk[s] * c_.jj / k2 + c_hair
                    if tor:
                        ct = ps.ct[m_]
                        ts = slice(toff[s] + 1 + ct.i0, toff[s] + 1 + ct.i1)
                        v_free += thk[s] * float(ct.j @ (yn_t[ts] - yp_t[ts])) / k2
                        comp += tbk[s] * ct.jj / k2
                    if hw is not None:  # the waves coming back from the frog and the tip
                        hb = ps.hbuf[m_]
                        ps.hlp[m_, 0] = hw_b * -hb[0][ps.hpos[0]] + hw_a * ps.hlp[m_, 0]
                        ps.hlp[m_, 1] = hw_b * -hb[1][ps.hpos[1]] + hw_a * ps.hlp[m_, 1]
                        v_in = ps.hlp[m_, 0] + ps.hlp[m_, 1]
                        dvf = v_free - vb - v_in
                    else:
                        dvf = v_free - vb - c_hair * ps.f_prev[m_]
                    if rosin is None:
                        jitter = 1.0
                    elif bm.rosin_slip_v_m_s > 0.0:
                        g_ = min(
                            (abs(ps.prev_dv[m_]) / bm.rosin_slip_v_m_s) ** bm.rosin_slip_exp,
                            bm.rosin_slip_cap,
                        )
                        jitter = max(1.0 + rosin[i, m_] * g_, 0.05)
                    else:
                        jitter = 1.0 + rosin[i, m_]
                    if bm.thermal is None:
                        f, dv, st = friction_force(
                            dvf, comp, fp * jitter, friction, ps.prev_dv[m_], ps.stuck[m_]
                        )
                        ps.stuck[m_], ps.prev_dv[m_] = st, dv
                    else:
                        xs = ps.temp[m_]
                        temp = float(xs.sum())
                        mu = mu_t(temp) * jitter
                        f, dv, st = th.coulomb(dvf, comp, fp, mu)
                        ps.prev_dv[m_] = dv  # (read only by the slip-scaled rosin)
                        u = 0.0 if st else mu * abs(dv) * k_per
                        np.multiply(xs, th_e, out=xs)
                        if u:
                            xs += th_w * u
                        t_sum += temp
                    ps.f_prev[m_] = f
                    if hw is not None:  # the hair at the contact, and the waves it sends out
                        v_h = v_in - c_hair * f
                        hb[0][ps.hpos[0]] = v_h - ps.hlp[m_, 0]
                        hb[1][ps.hpos[1]] = v_h - ps.hlp[m_, 1]
                        vh_sum += v_h
                    zn[zs] += (bk[s] * f) * c_.j
                    if tor:
                        yn_t[ts] += (tbk[s] * f) * ct.j
                    dv_sum += dv
                    f_sum += f
                out_slip[i, s] = dv_sum / n_on
                out_bow[i, s] = f_sum
                if hw is not None:
                    out_hair[i, s] = vh_sum / n_on
                    ps.hpos[0] = (ps.hpos[0] + 1) % hw.delays[0]
                    ps.hpos[1] = (ps.hpos[1] + 1) % hw.delays[1]
                if bm.thermal is not None:
                    out_temp[i, s] = t_sum / n_on
                continue
            g = grids[s]
            c_ = bow[s] = _place(bow[s], g, bow_x[i], bow_width_m, 0.05 * hk[s])
            zs = slice(zoff[s] + 1 + c_.i0, zoff[s] + 1 + c_.i1)
            v_free = hk[s] * float(c_.j @ (zn[zs] - zp[zs])) / k2
            comp = bk[s] * c_.jj / k2
            if tor:
                ct = tbow[s] = _place(tbow[s], torsion[s], bow_x[i], bow_width_m, 0.05 * thk[s])
                ts = slice(toff[s] + 1 + ct.i0, toff[s] + 1 + ct.i1)
                v_free += thk[s] * float(ct.j @ (yn_t[ts] - yp_t[ts])) / k2
                comp += tbk[s] * ct.jj / k2
            f, dv, st = friction_force(v_free - vb, comp, fn, friction, prev_dv[s], stuck[s])
            stuck[s], prev_dv[s] = st, dv
            zn[zs] += (bk[s] * f) * c_.j
            if tor:
                yn_t[ts] += (tbk[s] * f) * ct.j
            out_slip[i, s] = dv
            out_bow[i, s] = f
        if st_on:  # the friction drives the stick: next sample's force
            f_tot = float(out_bow[i].sum())
            st_m = 0.0
            for (b_, a_), xs in zip(st_ba, st_x, strict=True):
                y_ = b_[0] * f_tot + b_[1] * xs[0] + b_[2] * xs[1] - a_[1] * xs[2] - a_[2] * xs[3]
                xs[1], xs[0], xs[3], xs[2] = xs[0], f_tot, xs[2], y_
                st_m += y_
            st_m *= stick.gain_per_n
            out_stick[i] = st_m
        # the fingers
        for m in range(nf):
            s = int(f_s[i, m])
            p = f_p[i, m]
            if s < 0 or p <= 0.0:
                fing_string[m] = -1
                continue
            g = grids[s]
            fg = fingers[s]
            if fing_string[m] != s:
                fing[m] = _Contact()
                pulp[m] = _Contact()
                if tor:
                    tfing[m] = _Contact()
                fing_string[m] = s
            c_ = fing[m] = _place(fing[m], g, f_x[i, m], fg.width_m, 0.002 * hk[s])
            r = fg.r_n_s_m * _smooth(p / fg.clamp_from)
            kk = fg.k_n_m * _smooth((p - fg.clamp_from) / (1 - fg.clamp_from))
            gg = bk[s] * c_.jj
            for sp in (s, s + nh) if vert else (s,):
                zs = slice(zoff[sp] + 1 + c_.i0, zoff[sp] + 1 + c_.i1)
                phi_free = hk[s] * float(c_.j @ zn[zs])
                phi_m = hk[s] * float(c_.j @ zp[zs])
                # phi+ = phi_free + gg F, F = -kk (phi+ + phi-) / 2 - r (phi+ - phi-) / (2 k)
                num = phi_free - gg * kk * phi_m / 2 + gg * r * phi_m / k2
                phi_n = num / (1 + gg * kk / 2 + gg * r / k2)
                zn[zs] += ((phi_n - phi_free) / c_.jj) * c_.j
            if fg.pulp_r_n_s_m > 0.0:
                x_p = f_x[i, m] - fg.pulp_offset_m
                cp_ = pulp[m] = _place(pulp[m], g, x_p, fg.pulp_width_m, 0.002 * hk[s])
                rp = fg.pulp_r_n_s_m * _smooth(p / fg.clamp_from)
                ggp = bk[s] * cp_.jj
                for sp in (s, s + nh) if vert else (s,):
                    zs = slice(zoff[sp] + 1 + cp_.i0, zoff[sp] + 1 + cp_.i1)
                    phi_free = hk[s] * float(cp_.j @ zn[zs])
                    phi_m = hk[s] * float(cp_.j @ zp[zs])
                    phi_n = (phi_free + ggp * rp * phi_m / k2) / (1 + ggp * rp / k2)
                    zn[zs] += ((phi_n - phi_free) / cp_.jj) * cp_.j
            if tor:  # the finger grips the surface too
                g = torsion[s]
                ct = tfing[m] = _place(tfing[m], g, f_x[i, m], fg.width_m, 0.002 * thk[s])
                ts = slice(toff[s] + 1 + ct.i0, toff[s] + 1 + ct.i1)
                gg = tbk[s] * ct.jj
                phi_free = thk[s] * float(ct.j @ yn_t[ts])
                phi_m = thk[s] * float(ct.j @ yp_t[ts])
                num = phi_free - gg * kk * phi_m / 2 + gg * r * phi_m / k2
                phi_n = num / (1 + gg * kk / 2 + gg * r / k2)
                yn_t[ts] += ((phi_n - phi_free) / ct.jj) * ct.j
        # the plucking fingers (after the stopping ones: a pluck on a stopped string)
        if plucking:
            for m in range(npk):
                s = int(p_s[i, m])
                press = p_p[i, m]
                if s < 0 or press <= 0.0:
                    pk_state[m] = 0
                    pk_string[m] = -1
                    pk_y[m] = p_y[i, m]
                    continue
                if pk_state[m] == 3:
                    pk_y[m] = p_y[i, m]
                    continue
                if pk_state[m] == 0:
                    pk_state[m] = 1
                g = grids[s]
                if pk_string[m] != s:
                    pk[m] = _Contact()
                    pk_string[m] = s
                c_ = pk[m] = _place(pk[m], g, p_x[i, m], pluck.width_m, 0.002 * hk[s])
                grip = _smooth(press)
                if pk_state[m] == 2:
                    grip *= 1.0 - _smooth(pk_slip[m] / slip_n)
                kk = pluck.k_n_m * grip
                r = pluck.r_n_s_m * grip
                y1 = p_y[i, m]
                ym0 = 0.5 * (y1 + pk_y[m])
                yv0 = (y1 - pk_y[m]) / k
                pk_y[m] = y1
                gg = bk[s] * c_.jj
                f2 = 0.0
                f_pk = 0.0
                for off, share in pols:
                    zs = slice(zoff[s + off] + 1 + c_.i0, zoff[s + off] + 1 + c_.i1)
                    ym, yv = share * ym0, share * yv0
                    phi_free = hk[s] * float(c_.j @ zn[zs])
                    phi_m = hk[s] * float(c_.j @ zp[zs])
                    # F = kk (y - (phi+ + phi-) / 2) + r (y' - (phi+ - phi-) / (2 k)), phi+ =
                    # phi_free + gg F
                    num = phi_free + gg * kk * (ym - phi_m / 2) + gg * r * (yv + phi_m / k2)
                    phi_n = num / (1 + gg * kk / 2 + gg * r / k2)
                    f_pol = (phi_n - phi_free) / gg if gg > 0 else 0.0
                    zn[zs] += ((phi_n - phi_free) / c_.jj) * c_.j
                    f2 += f_pol * f_pol
                    if off == 0:
                        f_pk = f_pol
                if vert:
                    f_pk = math.copysign(math.sqrt(f2), f_pk if f_pk else 1.0)
                out_pk[i, m] = f_pk
                if pk_state[m] == 1 and abs(f_pk) >= p_r[i, m]:
                    pk_state[m] = 2
                    pk_slip[m] = 0
                    releases.append((i, m))
                elif pk_state[m] == 2:
                    pk_slip[m] += 1
                    if pk_slip[m] >= slip_n:
                        pk_state[m] = 3
        # the strings' pull on the bridge and the bridge's step together: w+ = w_free +
        # y0 F, F = sum T (u_1+ - w+) / h (the end springs implicit)
        q *= lam
        w_free = float(np.real(cw @ q))
        u1 = zn[z1]
        if vert:
            # the vertical twins' ends at c w; the body driven by F_h + c F_v
            pull = float(ct_h @ u1)
            w_next = (w_free + y0 * pull) / (1 + y0 * k_end_c)
            f_br = pull - k_end_c * w_next
            np.multiply(beta, f_br, out=tmp)
            q += tmp
            zn[zw] = cvec * w_next
        else:
            w_next = (w_free + y0 * float(t_h @ u1)) / (1 + y0 * k_end)
            f_br = float(t_h @ u1) - k_end * w_next
            np.multiply(beta, f_br, out=tmp)
            q += tmp
            zn[zw] = w_next
        zp, z, zn = z, zn, zp
        if tor:
            yp_t, y_t, yn_t = y_t, yn_t, yp_t
        out_p[i] = float(np.real(cp @ q)) + dp * f_br
        out_f[i] = f_br
        for j, node in enumerate(probes):
            out_probe[i, j] = z[node]
    out = {
        "radiated": out_p,
        "bridge_n": out_f,
        "slip": out_slip,
        "bow_n": out_bow,
        "probe": out_probe,
    }
    if bm is not None and bm.thermal is not None:
        out["temperature_k"] = out_temp
    if bm is not None and bm.hair_waves is not None:
        out["hair_v_m_s"] = out_hair
    if st_on:
        out["stick"] = out_stick
    if plucking:
        out["pluck_n"] = out_pk
        out["pluck_release"] = np.array(releases, dtype=int).reshape(-1, 2)
    return out


class _Points:
    """One string's contact points across the bow's width: their spreading vectors (string,
    torsion), stick states, hair forces and temperatures (the kernel's lags)."""

    def __init__(self) -> None:
        self.x = -1.0
        self.n = 0
        self.c: list[_Contact] = []
        self.ct: list[_Contact] = []
        self.stuck: list[bool] = []
        self.prev_dv: list[float] = []
        self.f_prev: list[float] = []
        self.temp: list[np.ndarray] = []
        self.hbuf: list = []  # per point, the outgoing waves toward the frog and the tip
        self.hlp = np.zeros((0, 2))  # per point, each side's returning wave (its loss filter)
        self.hpos = [0, 0]

    def place(
        self, npt: int, x_m: float, width_m: float, g: fd.Grid, gt, npl: int, delays=None
    ) -> None:
        offsets = [0.0] if npt == 1 else list(np.linspace(-width_m / 2, width_m / 2, npt))
        self.c = [_place(_Contact(), g, x_m + o, 0.0, 0.0) for o in offsets]
        self.ct = [] if gt is None else [_place(_Contact(), gt, x_m + o, 0.0, 0.0) for o in offsets]
        if npt != self.n:  # a new set of points: carried states don't map
            self.stuck = [True] * npt
            self.prev_dv = [0.0] * npt
            self.f_prev = [0.0] * npt
            self.temp = [np.zeros(npl) for _ in range(npt)]
            if delays is not None:
                self.hbuf = [(np.zeros(delays[0]), np.zeros(delays[1])) for _ in range(npt)]
                self.hlp = np.zeros((npt, 2))
                self.hpos = [0, 0]
        self.n = npt
        self.x = x_m

    def lift(self) -> None:
        """The bow off the string: the hair relaxes; the contact keeps cooling only while it
        touches (a lifted bow's next contact starts from the hair's last temperature)."""
        self.stuck = [False] * self.n
        self.prev_dv = [0.0] * self.n
        self.f_prev = [0.0] * self.n

    def hair_reset(self) -> None:
        """The lifted hair at rest (its waves die away off the string)."""
        for a, b in self.hbuf:
            a.fill(0.0)
            b.fill(0.0)
        self.hlp.fill(0.0)


def _smooth(x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    return x * x * (3 - 2 * x)
