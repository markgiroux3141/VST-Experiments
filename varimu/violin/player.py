"""The violinist (docs/VIOLIN_PLAN.md, "The player"): key events -> the bow's and the left
hand's motions (``engine.Controls``).

A key is a note; the player chooses where to play it and moves the hands there:
- **Where:** the hand keeps its position while it can (first position, the fingers a
  tetrachord from a semitone or a whole tone above the nut), so a note's string and finger
  depend on where the hand came from; above the E string's first position the hand shifts
  up, the shifting finger sliding along the string with its pressure eased off (the audible
  portamento), and comes back down when a note is reachable lower.
- **The left hand:** a finger falls onto the string (``FINGER_CLOSE_S``) and lifts
  (``FINGER_OPEN_S``); fingers behind the playing one stay down on its string, as players
  keep them, so a lower note on the same string is a lift (a pull-off) and a higher one a
  fall (a hammer-on). Each finger has its own lateness and each move a jitter, as the
  woodwinds' fingers (varimu.woodwind.air).
- **The bow:** a key pressed from silence sets the bow on the string (force and speed rising
  together, the attack), a key pressed while another is held is slurred (the same stroke),
  and a detached note changes the bow's direction. A change of string tilts the bow across
  (``CROSS_S``, passing the strings between). The bow's own length is tracked: it changes
  direction by itself when a stroke runs out. Releasing the last key stops the bow and lifts
  it; the finger lifts ``FINGER_HOLD_S`` later.
- **Dynamics:** velocity sets the bow's speed, force and distance from the bridge together
  (players play louder by all three: ``DYNAMICS``).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy import signal

from varimu.woodwind.air import Event

from .engine import FS_SIM, Controls

OPEN_MIDI = (55, 62, 69, 76)  # G3 D4 A4 E5
N_FINGERS = 4

# -- the left hand: provisional, model knowledge (the woodwind fingers' order of magnitude,
# Almeida et al., JASA 126, 2009; see docs/VIOLIN_PLAN.md "Sources")
FINGER_CLOSE_S = 0.008
FINGER_OPEN_S = 0.010
FINGER_BIAS_S = 0.008
FINGER_JITTER_S = 0.003
FINGER_SPEED_SPREAD = 0.15
FINGER_HOLD_S = 0.15  # after the bow leaves, the finger stays down this long
SHIFT_S = 0.09  # a shift's slide: provisional
SHIFT_PRESS = 0.35  # the sliding finger's press (eased: it still damps, it no longer clamps)
# -- the bow: provisional, model knowledge
BOW_LENGTH_M = 0.65
CROSS_S = 0.04
# An attack raises the force with the speed (Guettler's attack diagram: full force before
# the bow accelerates locks a double slip in, measured: docs/VIOLIN_PLAN.md "VN1")
ATTACK_S = 0.05
CHANGE_S = 0.03  # a bow change: the speed through zero, then an attack in the new direction
CHANGE_FORCE = 0.5  # the force's dip at the turn, of the note's
STOP_S = 0.05
LIFT_S = 0.02
STRING_ANGLE = 1.0  # the bow's tilt between adjacent strings (units: strings)
STRING_HALF_WIDTH = 0.35  # a string takes the bow's force within this much tilt of it

# velocity 0 .. 1 -> (speed m/s, force N, distance from the bridge as a fraction of the
# speaking length); provisional (Schoonderwaldt's players' ranges, docs/VIOLIN_PLAN.md)
DYNAMICS = ((0.10, 0.15, 1 / 7.0), (0.45, 1.2, 1 / 13.0))


@dataclass(frozen=True)
class Place:
    string: int
    finger: int  # 0 open, 1..4
    offset: int  # semitones above the open string
    position: int  # the hand's position: semitones from the nut to the first finger, - 1


def finger_of(offset: int, base: int) -> int | None:
    """The finger for ``offset`` semitones with the first finger ``base`` semitones up:
    1 at base / base + 1, 2 at base + 2 / + 3, 3 at base + 4, 4 at base + 5 / + 6."""
    d = offset - base
    table = {0: 1, 1: 1, 2: 2, 3: 2, 4: 3, 5: 4, 6: 4}
    return table.get(d)


def place(midi: int, base: int, only: int | None = None) -> Place | None:
    """Where the hand at ``base`` plays ``midi`` (lowest string first; open strings in
    first position), or None."""
    for s in range(4) if only is None else (only,):
        d = midi - OPEN_MIDI[s]
        if d == 0 and base <= 2:
            return Place(s, 0, 0, base)
        if d > 0:
            f = finger_of(d, base)
            if f is not None and not (d == 7 and s < 3 and base <= 2):
                # first position: the unison with the next open string is played open
                return Place(s, f, d, base)
    return None


def choose(midi: int, base: int, only: int | None = None) -> Place | None:
    """Stay at ``base`` if the note is there; else the nearest position that has it (first
    position preferred), on the E string above its reach."""
    p = place(midi, base, only)
    if p is not None:
        return p
    for b in sorted(range(1, 25), key=lambda b: (abs(b - base), b)):
        p = place(midi, b, only)
        if p is not None:
            return p
    return None


def stop_m(length_m: float, offset: float) -> float:
    """The stopping point's distance from the bridge, equal temperament on the open length."""
    return length_m * 2.0 ** (-offset / 12.0)


def dynamics(vel: float) -> tuple[float, float, float]:
    v = min(max(vel, 0.0), 1.0)
    lo, hi = DYNAMICS
    # speed and force geometrically, the distance linearly
    speed = lo[0] * (hi[0] / lo[0]) ** v
    force = lo[1] * (hi[1] / lo[1]) ** v
    beta = lo[2] + (hi[2] - lo[2]) * v
    return speed, force, beta


class _Track:
    def __init__(self, n: int, value: float) -> None:
        self.a = np.full(n, float(value))

    def ramp(self, t_s: float, dur_s: float, target: float, shape: str = "cos") -> None:
        i0 = min(max(int(round(t_s * FS_SIM)), 0), self.a.size - 1)
        start = self.a[i0]
        nd = max(int(round(dur_s * FS_SIM)), 1)
        s = np.arange(1, nd + 1) / nd
        w = s * s if shape == "press" else 0.5 - 0.5 * np.cos(np.pi * s)
        end = min(i0 + nd, self.a.size)
        self.a[i0:end] = start + (target - start) * w[: end - i0]
        self.a[end:] = target

    def set_from(self, t_s: float, value: float) -> None:
        i0 = min(max(int(round(t_s * FS_SIM)), 0), self.a.size)
        self.a[i0:] = value


def rng(seed: int, name: str) -> np.random.Generator:
    import zlib

    return np.random.default_rng([seed, zlib.crc32(name.encode())])


@dataclass
class Plan:
    """What the player did, for the analysis: per note (t, midi, place, legato)."""

    notes: list


def perform(
    events: list[Event],
    seconds: float,
    lengths_m: tuple[float, ...],
    seed: int = 1,
    ideal: bool = False,
    vibrato: bool = False,
    stops: dict | None = None,
    only_string: int | None = None,
) -> tuple[Controls, Plan]:
    """The controls for the key events (monophonic, last-note priority). ``ideal``: fingers
    move at once (0.3 ms) and the bow crosses in 1 ms (the control). ``stops``: (string,
    offset) -> the stopping point's distance from the bridge (a tuned table; default equal
    temperament on the open length). ``only_string``: every note on that string (sul G ...)."""
    n = int(round(seconds * FS_SIM))
    g = rng(seed, "violin fingers")
    bias = g.uniform(0.0, FINGER_BIAS_S, N_FINGERS)
    f_string = [_Track(n, -1) for _ in range(N_FINGERS)]
    f_x = [_Track(n, 0.0) for _ in range(N_FINGERS)]
    f_press = [_Track(n, 0.0) for _ in range(N_FINGERS)]
    speed = _Track(n, 0.0)  # signed
    force = _Track(n, 0.0)
    tilt = _Track(n, 0.0)  # the bow's angle, in strings (0 G .. 3 E)
    beta = _Track(n, 1 / 9.0)
    speaking = _Track(n, lengths_m[0])  # the bowed string's speaking length (for beta)
    plan = Plan([])

    def x_of(p: Place) -> float:
        if stops is not None and (p.string, p.offset) in stops:
            return stops[(p.string, p.offset)]
        return stop_m(lengths_m[p.string], p.offset)

    finger_at: list[tuple[int, float, bool]] = [(-1, 0.0, False)] * N_FINGERS  # string, x, down

    def timing(k: int, press: bool) -> tuple[float, float]:
        if ideal:
            return 0.0, 3e-4
        delay = max(0.0, bias[k] + FINGER_JITTER_S * g.standard_normal())
        base = FINGER_CLOSE_S if press else FINGER_OPEN_S
        return delay, base * max(0.3, 1 + FINGER_SPEED_SPREAD * g.standard_normal())

    def lift(t: float, k: int) -> None:
        s, x, down = finger_at[k]
        if down:
            d, dur = timing(k, False)
            f_press[k].ramp(t + d, dur, 0.0, "release")
            finger_at[k] = (s, x, False)

    def put(t: float, k: int, s: int, x: float, shift: bool) -> None:
        s0, x0, down = finger_at[k]
        d, dur = timing(k, True)
        if shift and down and s0 == s:
            # slide: ease the pressure, slide, press again
            sd = 0.3 * SHIFT_S if ideal else SHIFT_S
            f_press[k].ramp(t, 0.25 * sd, SHIFT_PRESS)
            f_x[k].ramp(t + 0.15 * sd, 0.7 * sd, x)
            f_press[k].ramp(t + 0.85 * sd, 0.15 * sd, 1.0, "press")
        elif down and s0 == s and abs(x0 - x) < 1e-6:
            return
        else:
            if down:
                lift(t, k)
                t = t + d + (3e-4 if ideal else FINGER_OPEN_S)
                d, dur = timing(k, True)
            f_string[k].set_from(t + d, s)
            f_x[k].set_from(t + d, x)
            f_press[k].ramp(t + d, dur, 1.0, "press")
        finger_at[k] = (s, x, True)

    def left_hand(t: float, p: Place, prev: Place | None) -> None:
        """Fingers 1..p.finger down on p's string (the ones behind at their places in the
        hand's frame), the rest lifted. A change of position on the same string is a shift
        guided by the last note's finger (it slides to its place in the new frame, then the
        new finger falls); on another string the hand moves with the fingers up."""
        moved = prev is not None and prev.position != p.position
        guide = moved and prev.finger > 0 and prev.string == p.string and p.finger > 0
        t_land = t
        if moved:
            t_land = t + (0.3 if ideal else 1.0) * SHIFT_S * (0.85 if guide else 1.0)
        if guide:
            k = prev.finger - 1
            off = p.offset if prev.finger == p.finger else p.position + TETRA[prev.finger]
            put(t, k, p.string, x_of(Place(p.string, prev.finger, off, p.position)), True)
        for k in range(N_FINGERS):
            f = k + 1
            if guide and f == prev.finger:
                if f > p.finger:
                    lift(t_land, k)  # it guided the shift; the new finger is below it
                continue
            if p.finger > 0 and f <= p.finger:
                off = p.offset if f == p.finger else p.position + TETRA[f]
                xk = x_of(Place(p.string, f, off, p.position))
                s0, x0, down = finger_at[k]
                if f < p.finger and down and s0 == p.string and not moved:
                    continue  # already down behind
                put(t_land if moved else t, k, p.string, xk, False)
            else:
                lift(t, k)

    state = {"dir": 1.0, "used": 0.0, "t": 0.0, "speed": 0.0, "place": None, "base": 1}
    held: list[int] = []
    vel_of: dict[int, float] = {}
    sounding = False

    def bow_used_until(t: float) -> float:
        return state["used"] + abs(state["speed"]) * (t - state["t"])

    def bow_to(t: float, vel: float, string: int, legato: bool) -> None:
        sp, fo, be = dynamics(vel)
        cross = 1e-3 if ideal else CROSS_S
        if legato:
            state["used"] = bow_used_until(t)
            if state["used"] > BOW_LENGTH_M - 0.05:  # out of bow: change here
                bow_change(t)
                force.ramp(t, CHANGE_S / 2, CHANGE_FORCE * fo)
                speed.ramp(t + CHANGE_S / 2, ATTACK_S, state["dir"] * sp)
                force.ramp(t + CHANGE_S / 2, ATTACK_S, fo)
            else:
                speed.ramp(t, 0.03, state["dir"] * sp)
                force.ramp(t, 0.03, fo)
            if abs(tilt.a[min(int(t * FS_SIM), n - 1)] - string) > 1e-6:
                tilt.ramp(t, cross, string)
        else:
            if sounding:
                bow_change(t)
                force.ramp(t, CHANGE_S / 2, CHANGE_FORCE * force.a[min(int(t * FS_SIM), n - 1)])
                speed.ramp(t + CHANGE_S / 2, ATTACK_S, state["dir"] * sp)
                force.ramp(t + CHANGE_S / 2, ATTACK_S, fo)
                tilt.ramp(t, min(cross, CHANGE_S), string)
            else:
                state["dir"], state["used"] = 1.0, 0.0
                tilt.set_from(t, string)
                force.ramp(t, ATTACK_S, fo)
                speed.ramp(t, ATTACK_S, sp)
        beta.ramp(t, 0.05, be)
        state["t"], state["speed"] = t, sp

    def bow_change(t: float) -> None:
        state["dir"] = -state["dir"]
        state["used"] = 0.0
        speed.ramp(t, CHANGE_S / 2, 0.0)

    for e in sorted(events, key=lambda e: (e.t_s, e.on)):
        if e.on:
            vel_of[e.midi] = e.vel
            held = [h for h in held if h != e.midi] + [e.midi]
            prev = state["place"]
            p = choose(e.midi, state["base"], only_string)
            if p is None:
                continue
            state["base"] = p.position
            left_hand(e.t_s, p, prev)
            bow_to(e.t_s, e.vel, p.string, legato=sounding)
            speaking.set_from(e.t_s, x_of(p) if p.finger else lengths_m[p.string])
            plan.notes.append((e.t_s, e.midi, p, sounding))
            state["place"] = p
            sounding = True
        else:
            was = held[-1] if held else None
            held = [h for h in held if h != e.midi]
            if e.midi != was:
                continue
            if held:
                prev = state["place"]
                p = choose(held[-1], state["base"], only_string)
                if p is None:
                    continue
                state["base"] = p.position
                left_hand(e.t_s, p, prev)
                bow_to(e.t_s, vel_of[held[-1]], p.string, legato=True)
                speaking.set_from(e.t_s, x_of(p) if p.finger else lengths_m[p.string])
                state["place"] = p
            else:
                speed.ramp(e.t_s, STOP_S, 0.0)
                force.ramp(e.t_s + STOP_S, LIFT_S, 0.0)
                for k in range(N_FINGERS):
                    lift(e.t_s + STOP_S + FINGER_HOLD_S, k)
                sounding = False
                state["place"] = None
    # the bow's force per string from its tilt
    strings = np.arange(4)
    share = np.clip(
        1 - np.abs(tilt.a[:, None] - strings[None, :]) / (STRING_ANGLE * 2 * STRING_HALF_WIDTH),
        0,
        None,
    )
    share = np.where(share > 0.5, 1.0, share / 0.5)  # full force near the string, then tapering
    share = share * share * (3 - 2 * share)
    bow_force = force.a[:, None] * share
    x_bow = beta.a * speaking.a
    fx = np.stack([tr.a for tr in f_x], axis=1)
    if vibrato:
        fx = fx * (1 + _vibrato(n, seed))
    noise = signal.sosfilt(
        signal.butter(2, 40 / (FS_SIM / 2), output="sos"),
        rng(seed, "violin bow").standard_normal(n),
    )
    noise *= BOW_NOISE / max(float(np.sqrt(np.mean(noise**2))), 1e-30)
    ctl = Controls(
        speed.a,
        bow_force,
        x_bow,
        np.stack([tr.a for tr in f_string], axis=1).astype(int),
        fx,
        np.stack([tr.a for tr in f_press], axis=1),
        noise,
    )
    return ctl, plan


BOW_NOISE = 0.02  # the arm's force tremor below 40 Hz, relative rms: provisional
VIBRATO_HZ = 5.5  # provisional, model knowledge (players ~5-7 Hz)
VIBRATO_CENTS = 20.0  # half the swing; provisional


def _vibrato(n: int, seed: int) -> np.ndarray:
    """The rolling finger's relative position (all fingers alike): a sine of VIBRATO_HZ,
    its rate drifting a few %."""
    g = rng(seed, "violin vibrato")
    drift = signal.sosfilt(signal.butter(1, 2 / (FS_SIM / 2), output="sos"), g.standard_normal(n))
    drift *= 0.04 / max(float(np.std(drift)), 1e-30)
    phase = 2 * math.pi * np.cumsum(VIBRATO_HZ * (1 + drift)) / FS_SIM
    return (2.0 ** (VIBRATO_CENTS / 1200 * np.sin(phase)) - 1.0) * -1.0


TETRA = {1: 0, 2: 2, 3: 4, 4: 5}  # a finger's place above the first finger, in semitones
