"""The brass engine with a configurable lip, and its fast port (docs/TRUMPET_PLAN.md, TP1).

``brass.simulate``'s horn and loop (``brass.py`` is left alone: the tuba's and the old trumpet's
fits key on its source), with the lips as a ``Lip`` of parameters. ``Lip()`` with the trumpet's
mass is brass.py's lip, and ``simulate(..., engine="python")`` then reproduces
``brass.simulate`` bit for bit. The options, each off by default:

- ``h_offset_m``: added to the rest opening H = min(k / f_l, H_max). Negative: the lips pressed
  together at rest, as a brass player's are (blown apart each cycle).
- ``area_exp``: the opening's area w h (h / (h + h_s))^(e - 1): 2 is brass.py's w h^2 / (h + h_s),
  1 is w h, 1.5 Fletcher & Tarnopolsky's S ~ x^1.5 (JASA 105, 1999, eq. 3) far from closure.
- ``contact_k``, ``contact_q``: when the lips overlap (h < 0) a contact spring contact_k w_l^2
  and its damping (Q contact_q), so a closed lip is pushed back open.
- ``stiff_m``: the tissue's stiffening as the lips move from rest, the spring
  w_l^2 x (1 + (x / stiff_m)^2) for x = h - H (F&T: the opening saturates near 1 mm).
- ``swept_m``: the flow the lips' own motion sweeps into the cup, w l dh/dt (l the lips' depth
  along the flow; outward-striking lips move into the cup as they open).

``nl`` (``simulate``): nonlinear propagation in the horn (0: the linear horn, bit for bit; 1:
physical). Each step the travelling waves in the bore's nonlinear region steepen by their own
amplitude, a simple wave travelling at c + beta v (beta = (gamma + 1) / 2): ``steepen.py`` (the
split: the linear grid unchanged, a conservative shock-capturing Burgers step on the
characteristic variables). Wavefronts steepen in the long cylinder and loud notes gain their top
(Hirschberg et al., JASA 99, 1996; Fletcher & Tarnopolsky 1999). The region: cells of radius in
NL_RADIUS_M (the leadpipe, cylinder, loops and flare to 20 mm) outside the valves' port cells, which keep their
own (Borda-Carnot) law. docs/TRUMPET_PLAN.md, TP3.

``radiation`` (``simulate``): the bell's radiation from its 3D solution (``radiation.py``,
``bell.py``; docs/TRUMPET_PLAN.md, TP6): the horn cut inside the flare, the end node loaded by
the BEM's admittance as a passive state space, and 'radiated' the pressure at the stated listening
point. None: brass.py's bell (L || R, a monopole with the on-axis shelf), bit for bit.

``engine``: "rust" (circuitsim's ``brass_run``, the default once built) or "python" (the
reference; ``tests/test_trumpet_lips.py`` checks the two agree).
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass

import numpy as np
from scipy import signal

from . import brass, steepen
from .air import AIR_VISCOSITY
from .brass import FS_SIM, LOSS_CORNERS_HZ, LOSS_REF_RADIUS_M, RHO, C, loss_terms

ENGINE = "rust"
_DEBUG = False  # the Python loop stops at the first step whose pressures leave +-1 MPa
# Where the waves steepen: cells whose section's radius is in this range (the leadpipe, the
# cylinder, the valve loops and the flare to 20 mm: on the trumpet 1.0 m of the 1.37 m main bore
# to 8 mm, 1.3 m to 20 mm). The mouthpiece's throat carries the lips' mean jet (tens of m/s,
# which separates and doesn't recover: not a travelling wave) and stays linear; past 20 mm the
# bore's first transverse mode (1.84 c / 2 pi r) falls under ~5 kHz and the plane wave the 1D
# steepening assumes no longer holds at the top (the amplitude there is small anyway). Extending
# the region from 8 to 20 mm (2026-12-03) took written C4's 20 dB bandwidth at 7.8 kPa from 3.5
# to 6.8 kHz, toward Fletcher & Tarnopolsky's ~14 (their Fig. 9).
NL_RADIUS_M = (4.5e-3, 20.0e-3)


@dataclass(frozen=True)
class Lip:
    mu: float = brass.LIP_MU  # mass per area, kg/m^2
    q: float = brass.LIP_Q
    width_m: float = brass.LIP_WIDTH_M
    k_m_hz: float = brass.LIP_K_M_HZ  # rest opening H = k / f_l ...
    h_max_m: float = brass.LIP_H_MAX_M  # ... capped here
    smooth_m: float = brass.LIP_SMOOTH_M  # h_s in the area law
    h_offset_m: float = 0.0
    area_exp: float = 2.0
    contact_k: float = 0.0
    contact_q: float = 1.0
    swept_m: float = 0.0
    stiff_m: float = 0.0
    # The two-dimensional lip (swing_len_m > 0; docs/fable/TRUMPET_LIP_FABLE.md).
    mu_hz: float = 0.0  # > 0: the mass per area is mu_hz / f_l (kg/m^2 x Hz), not mu
    swing_len_m: float = 0.0  # L: the lip's length from its joint to its tip
    thick_m: float = 0.0  # d: the channel's length along the flow (the lip's thickness)
    x_rest_m: float = 0.0  # the tip's rest position downstream of the joint
    swing_ratio: float = 1.0  # the swing's resonance over the opening's (f_l)
    q_swing: float = 0.0  # the swing's Q (0: q)
    q_closed: float = 0.0  # the opening's Q while the lips touch (0: unchanged)
    chan_closed: float = 1.0  # the channel pressure's share of its force while they touch
    swing_sweep_m: float = 0.0  # the swing's swept flow, width x this x dx/dt
    # The air in the lip channel (both 0: the quasi-static Bernoulli jet, bit for bit). The
    # unsteady Bernoulli equation along the channel, the jet's velocity v = U / S a state:
    #   dp = rho / 2 v |v| + rho chan_inert_m dv/dt + chan_viscous 12 mu thick_m / hh^2 v,
    # the second term the inertia of the air between the lips (Boutin, Fletcher, Smith & Wolfe,
    # JASA 137, 2015: negligible at a trombone note's fundamental, "larger at higher frequency";
    # Elliott & Bowsher, JSV 83, 1982), the third Poiseuille friction along the channel, which
    # takes over as the lips close (Hirschberg et al., Acustica 70, 1990, as air.py's reed).
    chan_inert_m: float = 0.0  # the channel's effective length for its air's inertia
    chan_viscous: float = 0.0  # x the Poiseuille loss over thick_m (1: plane slit flow)
    # The swing opens the aperture (docs/fable/TRUMPET_SOFT_LIP_FABLE.md): the channel's height is
    # a = h + swing_open (x - x_rest), lips that part as they swing downstream (Helmholtz's
    # outward-striking door), so the swing is a resonance of the aperture itself, as measured on
    # players (Newton, Campbell & Gilbert, JASA 123, 2008: the opening's dominant resonance is
    # outward striking and well below the note, a weaker inward one above it). The area law, the
    # contact (its force on the swing too, x swing_open: the same geometry) and the channel's
    # force then go by a; 'h' in the outputs is a. 0: the opening alone, bit for bit.
    swing_open: float = 0.0
    # The share kept of Adachi & Sato's lever (p_m - p) x on the opening (1: theirs). With
    # swing_open the swing reaches the aperture directly; the lever's part grows with the breath
    # and carries the pitch with it.
    lever: float = 1.0


def setup(horn: brass.Horn, ctl: brass.Controls, net: brass.Network) -> dict:
    """Everything the loop needs, as brass.simulate computes it (arrays and scalars)."""
    dt = 1.0 / FS_SIM
    scale = LOSS_REF_RADIUS_M / net.radius
    alpha0, alpha_k = loss_terms()
    a0 = alpha0 * scale * C * dt
    c0 = (1 - a0) / (1 + a0)
    c1 = dt / (net.mass * (1 + a0))
    km = np.array([[1 - math.exp(-2 * math.pi * fk * dt)] for fk in LOSS_CORNERS_HZ])
    c2 = 2 * alpha_k[:, None] * scale[None, :] * C * dt / (1 + a0)[None, :]
    pc = np.array([p[0] for p in net.ports], dtype=int)
    n_t = ctl.mouth_pa.size
    port_a = np.zeros((n_t, len(net.ports)))
    for j, (_cell, k, kind) in enumerate(net.ports):
        s, lp = brass.port_areas(ctl.valves[:, k], horn.valves[k].port_r_m)
        port_a[:, j] = s if kind == "straight" else lp
    s_cell = net.area[pc]
    a_open = np.minimum(np.maximum(port_a, 0.0), s_cell[None, :])
    inv = 1.0 / np.maximum(a_open, 1e-12) - 1.0 / s_cell[None, :]
    r_a = np.sqrt(a_open / math.pi)
    port_mass = net.mass[pc][None, :] + RHO * (brass.VALVE_ORIFICE_M + 0.85 * r_a) * inv
    port_k = 0.5 * RHO * inv * inv
    shut = a_open <= 1e-12
    r_end = net.end_r_m
    s_end = math.pi * r_end**2
    l_bell = RHO * (0.61 * r_end + net.extra_m) / s_end
    r_bell = RHO * C / s_end
    beta = dt / (2 * l_bell)
    kp = dt * RHO * C * C / net.volume
    kpn = kp[net.end_node]
    cell_len = net.area * net.mass / RHO
    degree = np.bincount(net.left, minlength=net.n_nodes) + np.bincount(
        net.right, minlength=net.n_nodes
    )
    nl_cell = (net.radius >= NL_RADIUS_M[0]) & (net.radius <= NL_RADIUS_M[1])
    nl_cell[pc] = False
    return {
        "nl_layout": steepen.layout(net.left, net.right, net.area, cell_len, nl_cell, net.n_nodes),
        "cell_len": cell_len,
        "degree": degree,
        "dt": dt,
        "kp": kp,
        "c0": c0,
        "c1": c1,
        "c2": c2,
        "km": km,
        "pc": pc,
        "port_mass": port_mass,
        "port_k": port_k,
        "shut": shut,
        "r_end": r_end,
        "r_bell": r_bell,
        "beta": beta,
        "kpn": kpn,
        "den_n": 1 + kpn * beta / 2 + kpn / r_bell,
    }


def simulate(
    horn: brass.Horn,
    ctl: brass.Controls,
    lip: Lip,
    net: brass.Network | None = None,
    engine: str | None = None,
    nl: float = 0.0,
    radiation=None,
) -> dict[str, np.ndarray]:
    """Runs the horn. Returns 'radiated' (Pa at 1 m on the bell's axis; with ``radiation``, at
    its listening point), 'mouthpiece' (Pa, the cup), 'lips' (the opening h+ as the area law
    sees it, m), 'h' (the lips' displacement, m), 'flow' (the lips' flow into the cup, m^3/s)
    and 'bell' (the flow out of the end node, m^3/s), all at FS_SIM. With ``radiation`` (a
    ``radiation.Radiation``) the horn is cut at its bell and ``net`` is ignored."""
    engine = engine or ENGINE
    if engine not in ("rust", "python"):
        raise ValueError(f"engine {engine!r}: 'rust' or 'python'")
    prep = None
    if radiation is not None:
        from . import radiation as rad_mod

        prep = rad_mod.prepare(horn, radiation)
        horn, net = prep.horn, prep.net
    net = net or brass.build(horn)
    s = setup(horn, ctl, net)
    s["nl"] = float(nl)
    if prep is not None:
        s["load"] = prep.discrete
    if engine == "rust":
        out = _run_rust(net, ctl, lip, s)
    else:
        out = _run_python(net, ctl, lip, s)
    out_bell = out["bell"]
    if prep is not None:
        out["radiated"] = prep.radiate(out_bell)
        return out
    radiated = RHO / (4 * math.pi) * np.gradient(out_bell, s["dt"])
    if brass.BELL_AXIS_GAIN:
        wc = C / s["r_end"]
        b, a = signal.bilinear([2 / wc, 1], [1 / wc, 1], FS_SIM)
        radiated = signal.lfilter(b, a, radiated)
    out["radiated"] = radiated
    return out


def _run_python(net: brass.Network, ctl: brass.Controls, lip: Lip, s: dict) -> dict:
    dt = s["dt"]
    nn = net.n_nodes
    nc = net.left.size
    left, right = net.left, net.right
    kp, c0, c1, c2, km, pc = s["kp"], s["c0"], s["c1"], s["c2"], s["km"], s["pc"]
    port_mass, port_k, shut = s["port_mass"], s["port_k"], s["shut"]
    r_bell, beta, kpn, den_n = s["r_bell"], s["beta"], s["kpn"], s["den_n"]
    e = net.end_node
    mu = lip.mu
    gflow = lip.width_m * math.sqrt(2 / RHO)
    kp0 = float(kp[0])
    exp2 = lip.area_exp == 2.0
    ex1 = lip.area_exp - 1.0
    hs = lip.smooth_m
    sw = lip.width_m * lip.swept_m / dt
    two = lip.swing_len_m > 0.0
    swx = lip.width_m * lip.swing_sweep_m / dt
    qx = lip.q_swing if lip.q_swing > 0.0 else lip.q
    g_open = lip.swing_open if two else 0.0
    x = x_prev = lip.x_rest_m
    unsteady = lip.chan_inert_m > 0.0 or lip.chan_viscous > 0.0
    inert = RHO * lip.chan_inert_m / dt
    visc = lip.chan_viscous * 12 * AIR_VISCOSITY * lip.thick_m
    v_jet = 0.0
    nl = s.get("nl", 0.0)
    steep = steepen.Steepener(s["nl_layout"], nl, dt) if nl != 0.0 else None
    load = s.get("load")
    if load is not None:  # the bell's fitted admittance (radiation.Load.discrete)
        ld_m, ld_n, ld_cm, ld_g = load["m"], load["n"], load["cm"], load["g"]
        xl = np.zeros(ld_n.size)

    n_t = ctl.mouth_pa.size
    p = np.zeros(nn)
    q = np.zeros(nc)
    m = np.zeros((len(LOSS_CORNERS_HZ), nc))
    u_bell = 0.0
    h = h_prev = None
    out_bell = np.zeros(n_t)
    out_mp = np.zeros(n_t)
    out_h = np.zeros(n_t)
    out_x = np.zeros(n_t)
    out_u = np.zeros(n_t)
    out_s = np.zeros(n_t)
    pm_arr, tg_arr, fl_arr = ctl.mouth_pa, ctl.tongue, ctl.lip_hz
    bincount = np.bincount
    for i in range(n_t):
        fl = fl_arr[i]
        w = 2 * math.pi * fl
        hrest = min(lip.k_m_hz / max(fl, 1.0), lip.h_max_m)
        if lip.h_offset_m != 0.0:
            hrest = hrest + lip.h_offset_m
        if h is None:
            h = h_prev = hrest
        dp = p[right] - p[left]
        dq = q - m
        m += km * dq
        q_new = c0 * q - c1 * dp - (c2 * dq).sum(axis=0)
        qp = q[pc]
        pm_i = port_mass[i]
        qn = (pm_i * qp - dt * dp[pc]) / (pm_i + dt * port_k[i] * np.abs(qp))
        qn[shut[i]] = 0.0
        q_new[pc] = qn
        if steep is not None:  # the waves' steepening (p at step i, q_new at i + 1/2)
            steep.apply(p, q_new)
        q = q_new
        p0 = p[0]
        pm = pm_arr[i] * (1.0 - tg_arr[i])
        if lip.mu_hz > 0.0:
            mu = lip.mu_hz / max(fl, 1.0)
        # The aperture at step i: the opening, and what the swing opens (swing_open).
        ap = h if g_open == 0.0 else h + g_open * (x - lip.x_rest_m)
        if two:
            # The swing (along the flow): the mouth-minus-cup pressure on the lip's face.
            wx = w * lip.swing_ratio
            gx = 0.5 * (wx / qx) * dt
            fx = (pm - p0) / mu - wx * wx * (x - lip.x_rest_m)
            if g_open != 0.0 and lip.contact_k > 0.0 and ap < 0.0:
                # the contact through the same geometry (its damping on each coordinate's own
                # velocity: the cross terms are left out)
                fx -= g_open * lip.contact_k * w * w * ap
                gx += 0.5 * g_open * g_open * (w * math.sqrt(lip.contact_k) / lip.contact_q) * dt
            x_new = (2 * x - (1 - gx) * x_prev + dt * dt * fx) / (1 + gx)
            # The opening (two lips): that pressure's lever as the tip swings past the joint,
            # and the channel's pressure on the lips' facing sides.
            pch = p0 if ap > 0.0 else lip.chan_closed * p0
            force = 2 * ((pm - p0) * x * lip.lever + lip.thick_m * pch) / (lip.swing_len_m * mu)
            force -= w * w * (h - hrest)
            x_prev, x = x, x_new
        else:
            force = (pm - p0) / mu - w * w * (h - hrest)
        hg = 0.5 * (w / lip.q) * dt
        if lip.q_closed > 0.0 and ap < 0.0:
            hg = 0.5 * (w / lip.q_closed) * dt
        if lip.stiff_m > 0.0:
            xs = (h - hrest) / lip.stiff_m
            force -= w * w * (h - hrest) * xs * xs
        if lip.contact_k > 0.0 and ap < 0.0:
            force -= lip.contact_k * w * w * ap
            hg += 0.5 * (w * math.sqrt(lip.contact_k) / lip.contact_q) * dt
        h_new = (2 * h - (1 - hg) * h_prev + dt * dt * force) / (1 + hg)
        h_prev, h = h, h_new
        # ... and at step i + 1, for the flow
        ap = h if g_open == 0.0 else h + g_open * (x - lip.x_rest_m)
        pn0 = p[e]
        div = bincount(right, q, nn) - bincount(left, q, nn)
        p += kp * div
        if load is None:
            pn1 = (p[e] - kpn * (u_bell + beta * pn0 / 2)) / den_n
            u_bell_new = u_bell + beta * (pn0 + pn1)
            out_bell[i] = 0.5 * (u_bell + u_bell_new) + pn1 / r_bell
            u_bell = u_bell_new
        else:  # U^{n+1/2} = u0 + g p^{n+1}, solved with the node; then the load's states
            u0 = float(ld_cm @ xl) + ld_g * pn0
            pn1 = (p[e] - kpn * u0) / (1 + kpn * ld_g)
            out_bell[i] = u0 + ld_g * pn1
            xl = ld_m @ xl + ld_n * (pn0 + pn1)
        p[e] = pn1
        base = p[0]
        if sw != 0.0:
            base = base + kp0 * sw * (h - h_prev)
        if swx != 0.0:
            base = base + kp0 * swx * (x - x_prev)
        d = pm - base
        hh = ap if ap > 0 else 0.0
        if exp2:
            if hs > 0:
                hh = hh * hh / (hh + hs)
        elif hh > 0.0:
            hh = hh * (hh / (hh + hs)) ** ex1
        if unsteady:
            # a v|v| + b v = c for the jet's velocity (a = rho / 2), implicit
            if hh > 1e-9:
                sa = lip.width_m * hh
                b = kp0 * sa + inert + visc / (hh * hh)
                c = d + inert * v_jet
                v_jet = math.copysign(2 * abs(c) / (b + math.sqrt(b * b + 2 * RHO * abs(c))), c)
                u_lip = sa * v_jet
            else:
                v_jet = 0.0
                u_lip = 0.0
        elif hh > 1e-9 and d != 0.0:
            gg = gflow * hh
            u_lip = math.copysign(
                2 * abs(d) / (kp0 + math.sqrt(kp0 * kp0 + 4 * abs(d) / (gg * gg))), d
            )
        else:
            u_lip = 0.0
        p[0] = base + kp0 * u_lip
        out_mp[i] = p[0]
        if _DEBUG and not (np.all(np.isfinite(p)) and np.max(np.abs(p)) < 1e6):
            vc = q / net.area
            jp, jv = int(np.nanargmax(np.abs(p))), int(np.nanargmax(np.abs(vc)))
            raise FloatingPointError(
                f"step {i}: |p| max {np.nanmax(np.abs(p)):.3g} at node {jp}"
                f" (r {net.radius[min(jp, nc - 1)] * 1e3:.2f} mm), "
                f"|v| max {np.nanmax(np.abs(vc)):.3g} m/s at cell {jv}"
            )
        out_h[i] = hh
        out_x[i] = ap
        out_u[i] = u_lip
        out_s[i] = x
    return {
        "bell": out_bell,
        "mouthpiece": out_mp,
        "lips": out_h,
        "h": out_x,
        "flow": out_u,
        "swing": out_s,
    }


def model_json(net: brass.Network, lip: Lip, s: dict) -> str:
    """The loop's constants for circuitsim's ``brass_run`` (``brass::BrassModel``)."""
    return json.dumps(
        {
            "dt": s["dt"],
            "nn": int(net.n_nodes),
            "left": net.left.tolist(),
            "right": net.right.tolist(),
            "kp": s["kp"].tolist(),
            "c0": s["c0"].tolist(),
            "c1": s["c1"].tolist(),
            "c2": s["c2"].ravel().tolist(),
            "km": s["km"].ravel().tolist(),
            "pc": s["pc"].tolist(),
            "end": int(net.end_node),
            "r_bell": s["r_bell"],
            "beta": s["beta"],
            "kpn": float(s["kpn"]),
            "den_n": float(s["den_n"]),
            "lip": asdict(lip),
            "nl": s.get("nl", 0.0),
            "steep": steepen_json(s),
            **({"load": _load_json(s["load"])} if s.get("load") is not None else {}),
        }
    )


def _load_json(load: dict) -> dict:
    """The bell's discrete load for ``brass::EndLoad`` (m as its nonzeros)."""
    m = np.asarray(load["m"])
    mi, mj = np.nonzero(m)  # block diagonal (one block per branch): its nonzeros only
    return {
        "mi": mi.tolist(),
        "mj": mj.tolist(),
        "mv": m[mi, mj].tolist(),
        "n": np.asarray(load["n"]).tolist(),
        "cm": np.asarray(load["cm"]).tolist(),
        "g": float(load["g"]),
    }


def steepen_json(s: dict) -> dict:
    """The steepening's layout and constants for ``brass::Steep``."""
    lay: steepen.Layout = s["nl_layout"]
    st = steepen.Steepener(lay, s.get("nl", 0.0), s["dt"])
    return {
        **lay.as_json(),
        "a": st.a,
        "mean_a": st.mean_a,
        "cfl_max": steepen.CFL_MAX,
        "mp_alpha": steepen.MP_ALPHA,
        "mp_eps": steepen.MP_EPS,
        **steepen.guard_json(),
    }


def _run_rust(net: brass.Network, ctl: brass.Controls, lip: Lip, s: dict) -> dict:
    from varimu.sim import fast

    fast.check_build()
    import circuitsim

    per = np.concatenate([ctl.mouth_pa, ctl.tongue, ctl.lip_hz]).astype(float)
    pm = np.ascontiguousarray(s["port_mass"], dtype=float).ravel()
    pk = np.ascontiguousarray(s["port_k"], dtype=float).ravel()
    sh = np.ascontiguousarray(s["shut"], dtype=np.uint8).ravel()
    bell, mp, hh, x, u, sx = circuitsim.brass_run(model_json(net, lip, s), per, pm, pk, sh)
    return {"bell": bell, "mouthpiece": mp, "lips": hh, "h": x, "flow": u, "swing": sx}
