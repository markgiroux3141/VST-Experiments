"""Brass on the woodwind engine: lips, a branched bore and valves (docs/WOODWIND_PLAN.md,
"The trumpet").

The air is ``air.py``'s scheme (plane waves on a staggered grid at Courant 0.9, the
visco-thermal sqrt(f) wall losses, the bell's radiation load), generalized from one bore
to a small network of tubes: a main bore and, per valve, a loop joined to it at two
junction nodes. One coupled system per sample at 96 kHz:

- **Tubes**: each cell's acoustic mass rho int dx / S(x) and each node's volume
  int S(x) dx are integrated over the profile (not sampled at the grid's points), so a
  4 mm grid still holds the mouthpiece cup's volume and the throat's mass.
- **Valves** (piston valves): a valve spans [entry, exit] of the main bore. Up, the air
  goes straight through the piston (the main bore's cells between the junctions, its
  windway); down, through the loop. The piston's ports are circles of the bore's
  diameter in the casing and in the piston; pressing the piston slides the straight
  ports apart and the loop's ports together, so their open areas are two circles'
  overlap, and halfway down both paths are partly open (half-valving). Each port is
  its path's end cell, with the orifice's own mass rho (l + 0.85 r_A)(1 / A - 1 / S) and
  Borda-Carnot's loss rho / 2 (1 / A - 1 / S)^2 U |U| on the jet's expansion, implicit.
  (After Bilbao, "Modelling of brass instrument valves", DAFx 2011: the valve as a
  junction whose two paths' areas follow the piston.)
- **Lips**: the "elementary" outward-striking valve (Elliott & Bowsher 1982; the
  equations and values of Matteoli et al., arXiv:2112.08751, 2022, Table 1, "mostly
  taken from Velut et al. 2017"): h'' + (w_l / Q_l) h' + w_l^2 (h - H) = (p_m - p) / mu,
  U = w h+ sqrt(2 |p_m - p| / rho) sgn(p_m - p), solved implicitly with the mouthpiece's
  first node. The mouth pressure pushes the lips open. Their rest opening follows the
  lip tension, H = k / f_l (Elliott & Bowsher's measurements as Matteoli et al. fit them).
  No contact force: when h < 0 the lips are shut and no air flows (an impact as an
  impulse made buzz on the clarinet's reed).
- **Tongue**: a tongued note starts with the tongue sealing the lips from behind, the
  breath building; releasing it lets the mouth pressure reach the lips.
- **Sound**: the bell's outflow as a monopole at 1 m (rho / 4 pi dU/dt), with the bell's
  on-axis gain (``BELL_AXIS_GAIN``).

The player (``perform``): monophonic, last-note priority, like the woodwinds'. A note is
a valve combination plus a lip tension (the lips' resonance f_l) and a breath. Legato
keeps the breath; the valves that differ move (each piston with its own lateness and a
jitter and speed per move) while the lips retune to the new note's tension over
``LIP_SLUR_S``. From silence the note is tongued.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
from scipy import signal

from varimu.invented.common import rng

from .air import (  # noqa: F401  (re-exported)
    COURANT,
    FS_SIM,
    LOSS_CORNERS_HZ,
    LOSS_REF_RADIUS_M,
    RHO,
    C,
    Event,
    _Track,
    hz,
    loss_terms,
    pitch_hz,
    yin_track,
)

# The lips: Matteoli, Gilbert, Vergez, Dalmont, Maugeais, Terrien & Ablitzer, "Minimal
# blowing pressure allowing periodic oscillations in a model of bass brass instruments"
# (arXiv:2112.08751, 2022), Table 1, "mostly taken from Velut et al. 2017": w, Q_l, 1 / mu,
# and k in H = k / f_l (their fit of Elliott & Bowsher's measured rest openings). Their
# instrument is a bass trombone; a trumpet player's lips are smaller (provisional: kept).
LIP_WIDTH_M = 1.2e-2  # w
LIP_Q = 7.0  # Q_l
LIP_MU = 1 / 1.1e-1  # mu, kg/m^2 (Table 1 gives 1 / mu = 1.1e-1 m^2/kg)
LIP_K_M_HZ = 7.4e-2  # H = k / f_l
LIP_H_MAX_M = 1.0e-3  # cap on H at low tension (provisional: Fletcher & Tarnopolsky's ~1 mm)
# The lips' open area near closure (Matteoli et al.: S = w h is "only partially validated"
# by Bromage et al. 2010's measured openings; S ~ h^2 fits the low regimes better). 0: w h.
LIP_SMOOTH_M = 3e-4  # (fitted: the Iowa mf's 1.5-8 kHz bands; docs "The trumpet")

# The valve ports: provisional, model knowledge (a piston valve's ports are cut at the
# bore's diameter; a trumpet piston travels ~17-18 mm).
VALVE_STROKE_M = 18e-3
VALVE_ORIFICE_M = 1e-3  # a port's own length (the piston's wall)

# The pistons under the fingers: provisional, model knowledge (a valve press takes ~10 ms,
# its spring returns it a little slower; fingers in one change differ by up to ~10 ms,
# after Almeida et al. JASA 126, 2009, on flute keys).
VALVE_PRESS_S = 0.012
VALVE_RELEASE_S = 0.018
VALVE_BIAS_S = 10e-3
VALVE_JITTER_S = 3e-3
VALVE_SPEED_SPREAD = 0.15

# Breath: Fletcher & Tarnopolsky, "Blowing pressure, power, and spectrum in trumpet
# playing" (JASA 105, 1999): a note's threshold mouth pressure is ~K f, K = 7 Pa/Hz for
# their professional (4-8 for the others); players blow up to ~25 kPa.
BREATH_K_PA_HZ = 7.0
BREATH_MAX_PA = 25_000.0
BREATH_OVER = (1.25, 3.0)  # p_mouth / (K f) at velocity 0 and 1 (tone fit: docs)
BREATH_NOISE = 0.003  # relative rms below 2 kHz (the clarinet's fit)
BREATH_ON_S = 0.02  # a tongued note: the breath builds behind the tongue
LEGATO_BREATH_S = 0.03
TONGUE_DELAY_S = 0.015
TONGUE_MOVE_S = 0.004
BREATH_HOLD_S = 0.25
BREATH_OFF_S = 0.08
LIP_SLUR_S = 0.02  # the lips' retuning in a slur (provisional, model knowledge)

BELL_AXIS_GAIN = True  # on axis a bell's radiation rises from a monopole's toward a
# baffled piston's (2x the monopole on axis at ka >> 1): a first-order shelf at ka = 1.


# --- geometry ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Profile:
    """A tube's radius, linear between (x_m, r_m) points from its own start (x = 0)."""

    x_m: tuple[float, ...]
    r_m: tuple[float, ...]

    @property
    def length_m(self) -> float:
        return self.x_m[-1]

    def radius(self, x: np.ndarray) -> np.ndarray:
        return np.interp(x, self.x_m, self.r_m)

    def volume(self, a: float, b: float) -> float:
        """int S dx over [a, b] (fine Simpson)."""
        if b <= a:
            return 0.0
        x = np.linspace(a, b, 65)
        return float(_simpson(math.pi * self.radius(x) ** 2, x))

    def inertance_len(self, a: float, b: float) -> float:
        """int dx / S over [a, b]: a section's acoustic mass is rho times this."""
        if b <= a:
            return 0.0
        x = np.linspace(a, b, 65)
        return float(_simpson(1.0 / (math.pi * self.radius(x) ** 2), x))


def _simpson(y: np.ndarray, x: np.ndarray) -> float:
    h = (x[-1] - x[0]) / (x.size - 1)
    return h / 3 * (y[0] + y[-1] + 4 * y[1:-1:2].sum() + 2 * y[2:-1:2].sum())


@dataclass(frozen=True)
class Valve:
    """A piston valve on the main bore: its junctions at entry_m and exit_m (positions on
    the main bore: the straight path is the main bore between them), its loop a tube
    joining them (the windways through the piston, the slide), ports of port_r_m."""

    name: str
    entry_m: float
    exit_m: float
    loop: Profile
    port_r_m: float


@dataclass(frozen=True)
class Horn:
    main: Profile
    valves: tuple[Valve, ...] = ()


# --- controls ---------------------------------------------------------------------------


@dataclass
class Controls:
    """Per-sample inputs at FS_SIM: the mouth pressure (Pa), the tongue (0 free .. 1
    sealing the lips), the lips' resonance (Hz) and each piston's travel (0 up .. 1 down,
    n x valves)."""

    mouth_pa: np.ndarray
    tongue: np.ndarray
    lip_hz: np.ndarray
    valves: np.ndarray = field(default_factory=lambda: np.zeros((0, 0)))


def overlap_area(d_m: np.ndarray, r_m: float) -> np.ndarray:
    """Two circles of radius r with centres d apart: their common area."""
    d = np.clip(np.abs(np.asarray(d_m, dtype=float)), 0.0, 2 * r_m)
    return 2 * r_m * r_m * np.arccos(d / (2 * r_m)) - 0.5 * d * np.sqrt(4 * r_m * r_m - d * d)


def port_areas(travel: np.ndarray, r_m: float) -> tuple[np.ndarray, np.ndarray]:
    """(straight, loop) open areas of a piston at travel 0..1: the straight ports slide
    apart by the travel, the loop's ports come together over the last of it."""
    s = np.asarray(travel) * VALVE_STROKE_M
    return overlap_area(s, r_m), overlap_area(VALVE_STROKE_M - s, r_m)


# --- the network ------------------------------------------------------------------------


@dataclass
class Network:
    """The discretized horn: nodes (volume) and cells (mass, losses) as index arrays."""

    n_nodes: int
    left: np.ndarray  # per cell: its upstream node
    right: np.ndarray
    mass: np.ndarray  # rho int dx / S
    area: np.ndarray  # the cell's mean section (from its mass), m^2
    radius: np.ndarray
    volume: np.ndarray  # per node
    end_node: int  # the bell's
    extra_m: float  # the main bore past its last node (onto the bell's end correction)
    end_r_m: float
    ports: list[tuple[int, int, str]]  # (cell, valve index, "straight" | "loop")


def build(horn: Horn) -> Network:
    dx = C / FS_SIM / COURANT
    main = horn.main
    n_main = int(main.length_m / dx)
    extra = main.length_m - n_main * dx
    left: list[int] = []
    right: list[int] = []
    mass: list[float] = []
    lens: list[float] = []
    volume = [0.0] * (n_main + 1)
    ports: list[tuple[int, int, str]] = []

    def add_tube(prof: Profile, nodes: list[int], dxs: float) -> list[int]:
        cells = []
        for j in range(len(nodes) - 1):
            a, b = j * dxs, (j + 1) * dxs
            cells.append(len(left))
            left.append(nodes[j])
            right.append(nodes[j + 1])
            mass.append(RHO * prof.inertance_len(a, b))
            lens.append(dxs)
            volume[nodes[j]] += prof.volume(a, a + dxs / 2)
            volume[nodes[j + 1]] += prof.volume(a + dxs / 2, b)
        return cells

    add_tube(main, list(range(n_main + 1)), dx)
    for k, v in enumerate(horn.valves):
        ja = int(round(v.entry_m / dx))
        jb = int(round(v.exit_m / dx))
        if not 0 < ja < jb - 1 < n_main:
            raise ValueError(f"valve {v.name} outside the main bore")
        n_loop = max(int(v.loop.length_m / dx), 3)
        nodes = [ja] + list(range(len(volume), len(volume) + n_loop - 1)) + [jb]
        volume += [0.0] * (n_loop - 1)
        # dx_loop >= dx: the loop's Courant number stays <= 0.9
        cells = add_tube(v.loop, nodes, v.loop.length_m / n_loop)
        # The port cells' half volumes stay on the junctions (the piston's casing): moved
        # onto their own paths, the junctions kept half a cell's air for three cells' flow
        # and the grid went unstable. A sealed loop so keeps half a cell at each junction
        # (a 1e-4 change in the open horn's impedance).
        ports += [(ja, k, "straight"), (jb - 1, k, "straight")]
        ports += [(cells[0], k, "loop"), (cells[-1], k, "loop")]
    mass_a = np.asarray(mass)
    area = RHO * np.asarray(lens) / mass_a  # the section its mass sees over its length
    return Network(
        n_nodes=len(volume),
        left=np.asarray(left),
        right=np.asarray(right),
        mass=mass_a,
        area=area,
        radius=np.sqrt(area / math.pi),
        volume=np.asarray(volume),
        end_node=n_main,
        extra_m=extra,
        end_r_m=float(main.radius(np.array([main.length_m]))[0]),
        ports=ports,
    )


def simulate(
    horn: Horn, ctl: Controls, net: Network | None = None, lip_mu: float | None = None
) -> dict[str, np.ndarray]:
    """Runs the horn over the controls (``lip_mu``: the lips' mass per area, default
    LIP_MU). Returns 'radiated' (Pa at 1 m on the bell's axis),
    'mouthpiece' (Pa, the cup) and 'lips' (the lips' opening h+, m), all at FS_SIM."""
    net = net or build(horn)
    dt = 1.0 / FS_SIM
    nn = net.n_nodes
    nc = net.left.size
    left, right = net.left, net.right
    kp = dt * RHO * C * C / net.volume
    # Cells: trapezoidal wall loss on the constant part, explicit on the high-passed parts.
    scale = LOSS_REF_RADIUS_M / net.radius
    alpha0, alpha_k = loss_terms()
    a0 = alpha0 * scale * C * dt
    c0 = (1 - a0) / (1 + a0)
    c1 = dt / (net.mass * (1 + a0))
    km = np.array([[1 - math.exp(-2 * math.pi * fk * dt)] for fk in LOSS_CORNERS_HZ])
    c2 = 2 * alpha_k[:, None] * scale[None, :] * C * dt / (1 + a0)[None, :]
    # Ports: per sample, each port cell's open area from its piston.
    pc = np.array([p[0] for p in net.ports], dtype=int)
    n_t = ctl.mouth_pa.size
    port_a = np.zeros((n_t, len(net.ports)))
    for j, (_cell, k, kind) in enumerate(net.ports):
        s, lp = port_areas(ctl.valves[:, k], _valve_r(horn, k))
        port_a[:, j] = s if kind == "straight" else lp
    s_cell = net.area[pc]
    a_open = np.minimum(np.maximum(port_a, 0.0), s_cell[None, :])
    inv = 1.0 / np.maximum(a_open, 1e-12) - 1.0 / s_cell[None, :]  # shut: zeroed below
    r_a = np.sqrt(a_open / math.pi)
    port_mass = net.mass[pc][None, :] + RHO * (VALVE_ORIFICE_M + 0.85 * r_a) * inv
    port_k = 0.5 * RHO * inv * inv
    shut = a_open <= 1e-12
    # Bell.
    r_end = net.end_r_m
    s_end = math.pi * r_end**2
    l_bell = RHO * (0.61 * r_end + net.extra_m) / s_end
    r_bell = RHO * C / s_end
    beta = dt / (2 * l_bell)
    e = net.end_node
    kpn = kp[e]
    den_n = 1 + kpn * beta / 2 + kpn / r_bell
    # Lips.
    mu = LIP_MU if lip_mu is None else lip_mu
    gflow = LIP_WIDTH_M * math.sqrt(2 / RHO)
    kp0 = float(kp[0])

    p = np.zeros(nn)
    q = np.zeros(nc)
    m = np.zeros((len(LOSS_CORNERS_HZ), nc))
    u_bell = 0.0
    h = h_prev = None
    out_bell = np.zeros(n_t)
    out_mp = np.zeros(n_t)
    out_h = np.zeros(n_t)
    pm_arr, tg_arr, fl_arr = ctl.mouth_pa, ctl.tongue, ctl.lip_hz
    bincount = np.bincount
    for i in range(n_t):
        fl = fl_arr[i]
        w = 2 * math.pi * fl
        hrest = min(LIP_K_M_HZ / max(fl, 1.0), LIP_H_MAX_M)
        if h is None:
            h = h_prev = hrest
        # Flows from the pressures at step i.
        dp = p[right] - p[left]
        dq = q - m
        m += km * dq
        q_new = c0 * q - c1 * dp - (c2 * dq).sum(axis=0)
        qp = q[pc]
        pm_i = port_mass[i]
        qn = (pm_i * qp - dt * dp[pc]) / (pm_i + dt * port_k[i] * np.abs(qp))
        qn[shut[i]] = 0.0
        q_new[pc] = qn
        q = q_new
        # The lips, from the pressure difference at step i.
        p0 = p[0]
        pm = pm_arr[i] * (1.0 - tg_arr[i])
        force = (pm - p0) / mu - w * w * (h - hrest)
        hg = 0.5 * (w / LIP_Q) * dt
        h_new = (2 * h - (1 - hg) * h_prev + dt * dt * force) / (1 + hg)
        h_prev, h = h, h_new
        # Pressures to step i + 1.
        pn0 = p[e]
        div = bincount(right, q, nn) - bincount(left, q, nn)
        p += kp * div
        pn1 = (p[e] - kpn * (u_bell + beta * pn0 / 2)) / den_n
        u_bell_new = u_bell + beta * (pn0 + pn1)
        out_bell[i] = 0.5 * (u_bell + u_bell_new) + pn1 / r_bell
        u_bell = u_bell_new
        p[e] = pn1
        # The cup with the lips' flow, implicit: p0' = base + kp0 U.
        base = p[0]
        d = pm - base
        hh = h if h > 0 else 0.0
        if LIP_SMOOTH_M > 0:  # the opening's area w h^2 / (h + h_s): smooth at closure
            hh = hh * hh / (hh + LIP_SMOOTH_M)
        if hh > 1e-9 and d != 0.0:
            gg = gflow * hh
            u_lip = math.copysign(
                2 * abs(d) / (kp0 + math.sqrt(kp0 * kp0 + 4 * abs(d) / (gg * gg))), d
            )
        else:
            u_lip = 0.0
        p[0] = base + kp0 * u_lip
        out_mp[i] = p[0]
        out_h[i] = hh
    radiated = RHO / (4 * math.pi) * np.gradient(out_bell, dt)
    if BELL_AXIS_GAIN:
        wc = C / r_end  # ka = 1
        b, a = signal.bilinear([2 / wc, 1], [1 / wc, 1], FS_SIM)
        radiated = signal.lfilter(b, a, radiated)
    return {"radiated": radiated, "mouthpiece": out_mp, "lips": out_h}


def _valve_r(horn: Horn, k: int) -> float:
    return horn.valves[k].port_r_m


# --- the player -------------------------------------------------------------------------


@dataclass(frozen=True)
class Chart:
    """How notes reach the instrument: notes(midi) -> (valves pressed 0 / 1 per valve, the
    lips' resonance in Hz), or None for a note it can't play."""

    n_valves: int
    note: Callable[[int], tuple[np.ndarray, float] | None]
    rng_name: str


def breath_pa(midi: int, vel: float) -> float:
    lo, hi = BREATH_OVER
    over = lo + (hi - lo) * min(max(vel, 0.0), 1.0)
    return min(BREATH_K_PA_HZ * hz(midi) * over, BREATH_MAX_PA)


def perform(
    chart: Chart,
    events: list[Event],
    seconds: float,
    seed: int = 1,
    ideal: bool = False,
    start_midi: int | None = None,
) -> Controls:
    """The player's breath, tongue, lips and pistons for the key events (monophonic,
    last-note priority). ``ideal``: every piston moves at once in 0.3 ms and the lips
    retune at once (the control experiment). ``start_midi``: the fingering the hand rests
    on before the first note (default: the first note's)."""
    n = int(round(seconds * FS_SIM))
    playable = [e for e in events if chart.note(e.midi) is not None]
    first = next((e.midi for e in playable if e.on), None)
    rest_note = chart.note(start_midi if start_midi is not None else first) if first else None
    rest_v = np.zeros(chart.n_valves) if rest_note is None else rest_note[0]
    rest_f = 200.0 if rest_note is None else rest_note[1]
    pistons = [_Track(n, float(rest_v[k])) for k in range(chart.n_valves)]
    lips = _Track(n, rest_f)
    breath = _Track(n, 0.0)
    tongue = _Track(n, 1.0)
    g = rng(seed, chart.rng_name)
    bias = g.uniform(0.0, VALVE_BIAS_S, chart.n_valves)
    target = np.asarray(rest_v, dtype=float).copy()
    held: list[int] = []
    sounding = False

    def move_to(t: float, midi: int, slur: bool) -> None:
        nonlocal target
        valves, f_l = chart.note(midi)
        new = np.asarray(valves, dtype=float)
        for k in np.flatnonzero(new != target):
            press = new[k] > 0
            if ideal:
                delay, dur = 0.0, 3e-4
            else:
                delay = max(0.0, bias[k] + VALVE_JITTER_S * g.standard_normal())
                base = VALVE_PRESS_S if press else VALVE_RELEASE_S
                dur = base * max(0.3, 1 + VALVE_SPEED_SPREAD * g.standard_normal())
            pistons[k].ramp(t + delay, dur, new[k], "press" if press else "release")
        target = new
        if ideal or not slur:
            lips.ramp(t, 3e-4, f_l)
        else:
            lips.ramp(t, LIP_SLUR_S, f_l)

    vel_of: dict[int, float] = {}
    for e in sorted(playable, key=lambda e: (e.t_s, e.on)):
        if e.on:
            vel_of[e.midi] = e.vel
            held = [x for x in held if x != e.midi] + [e.midi]
            move_to(e.t_s, e.midi, sounding)
            if sounding:
                breath.ramp(e.t_s, LEGATO_BREATH_S, breath_pa(e.midi, e.vel))
            else:
                breath.ramp(e.t_s, BREATH_ON_S, breath_pa(e.midi, e.vel))
                tongue.ramp(e.t_s + TONGUE_DELAY_S, TONGUE_MOVE_S, 0.0)
                sounding = True
        else:
            was = held[-1] if held else None
            held = [x for x in held if x != e.midi]
            if e.midi != was:
                continue
            if held:
                move_to(e.t_s, held[-1], True)
                breath.ramp(e.t_s, LEGATO_BREATH_S, breath_pa(held[-1], vel_of[held[-1]]))
            else:
                tongue.ramp(e.t_s, TONGUE_MOVE_S, 1.0)
                breath.ramp(e.t_s + BREATH_HOLD_S, BREATH_OFF_S, 0.0)
                sounding = False
    noise = signal.sosfilt(
        signal.butter(2, 2000 / (FS_SIM / 2), output="sos"),
        rng(seed, chart.rng_name + " breath").standard_normal(n),
    )
    noise /= max(float(np.sqrt(np.mean(noise**2))), 1e-30)
    mouth = breath.a * (1 + BREATH_NOISE * noise)
    valves = np.stack([tr.a for tr in pistons], axis=1)
    return Controls(mouth, tongue.a, lips.a, valves)
