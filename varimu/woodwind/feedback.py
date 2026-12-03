"""A player who listens and corrects (2026-12-03, research; docs/WOODWIND_PLAN.md "A player who
listens"). The user's idea: a real player hears and feels the note and, when it starts to slip,
corrects within a reaction time; the model's player is open loop.

``LipListener`` is a player function for ``double_reed.simulate(..., player=)`` (the Python
reference: the Rust loop can't be steered mid-note). Every call (5 ms) it hears the last
``window_s`` of the staple's pressure and reads what the note is doing:
- periodic at the note's period (its normalized autocorrelation at the period over PERIODIC) and
  not at half of it: on the note, with its pitch (the lag refined) re the note;
- periodic at a half, a third or a quarter of the period: an upper regime (octave, twelfth);
- neither: lost (a warble, a squeal, silence).
It acts on what it heard ``latency_s`` ago (hearing to the lips: provisional, model knowledge,
a few tens of ms for a felt slip, ~100 ms for heard pitch), moving only the lips' beating pressure
p_M (the reed's rest opening s0 = p_M / k_s) by a factor of the note's own, within ``limits`` and
at most ``max_rate`` a second (lips move in tens to hundreds of ms):
- on the note: a proportional-integral hold of the pitch (sharp -> more pressure, which plays
  flatter in this model: -2 c per kPa on D4, -7 on A#3, the sweeps of 2026-12-03);
- off it (octave or lost): relax toward more pressure (the low notes go to their octave with too
  little, ``scripts/oboe_sweep_listen.py``'s D4_lips), and back toward the note's own after.
Everything it did is in ``log`` (time, what it heard, the factor), for the study and the plots.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .air import FS_SIM, hz


@dataclass
class LipListener:
    midi: int
    t_listen_s: float  # when it starts listening (after the attack)
    t_stop_s: float  # when it stops (the release)
    window_s: float = 0.03
    latency_s: float = 0.06
    kp_per_c: float = 0.004  # factor per s per cent off (proportional, as a rate)
    ki_per_c: float = 0.0  # factor per s^2 per cent (integral)
    relax_per_s: float = 0.6  # the factor's rise per s while off the note
    return_per_s: float = 0.15  # the pull back to the note's own once on it
    limits: tuple[float, float] = (0.75, 1.4)
    max_rate: float = 1.5  # |d factor / dt|, 1/s
    periodic: float = 0.8
    # an upper regime when periodic at a fraction of the period within this of the note's own: 0.06
    # hears the octave on 98 % of the frames whose odd harmonics are under the audit's -15 dB, with
    # 0.13 % false calls on Iowa / URMP's low notes (was 0.02: 78 %)
    upper_margin: float = 0.06
    upper_margin_high: float = (
        0.02  # above A4 (the audit's LOW_TOP_MIDI): 0.06 false-called real E5s
    )
    log: list = field(default_factory=list)
    _base: np.ndarray | None = None
    _factor: float = 1.0
    _heard: list = field(default_factory=list)
    _integ: float = 0.0
    _t_last: float = 0.0

    def __call__(self, i: int, mp: np.ndarray, knobs: dict) -> None:
        t = i / FS_SIM
        if self._base is None:
            self._base = knobs["s0"].copy()
            self._t_last = t
        dt = t - self._t_last
        self._t_last = t
        if t < self.t_listen_s or t > self.t_stop_s:
            return
        self._heard.append((t, *self.hear(mp, i)))
        # act on what was heard latency ago
        past = [h for h in self._heard if h[0] <= t - self.latency_s]
        if not past:
            return
        _th, state, cents = past[-1]
        f0 = self._factor
        if state == "note":
            self._integ += cents * dt
            rate = self.kp_per_c * cents + self.ki_per_c * self._integ
            rate -= self.return_per_s * (self._factor - 1.0)
        else:
            rate = self.relax_per_s
        rate = float(np.clip(rate, -self.max_rate, self.max_rate))
        self._factor = float(np.clip(self._factor + rate * dt, *self.limits))
        if self._factor != f0:
            knobs["s0"][i:] = self._base[i:] * self._factor
        self.log.append(
            (round(t, 4), state, None if cents is None else round(cents, 1), round(self._factor, 4))
        )

    def hear(self, mp: np.ndarray, i: int) -> tuple[str, float | None]:
        n = int(self.window_s * FS_SIM)
        if i < n + 2:
            return "lost", None
        x = mp[i - n : i] - np.mean(mp[i - n : i])
        e = float(np.dot(x, x))
        if e <= 0:
            return "lost", None
        period = FS_SIM / hz(self.midi)

        def r(lag: float) -> float:
            k = int(round(lag))
            if k < 2 or k >= n // 2:
                return -1.0
            a, b = x[:-k], x[k:]
            return float(np.dot(a, b) / np.sqrt(np.dot(a, a) * np.dot(b, b) + 1e-30))

        # the note's period refined within +-60 c
        lags = period * 2 ** (np.linspace(-60, 60, 25) / 1200)
        rs = [r(lag) for lag in lags]
        k = int(np.argmax(rs))
        r_note = rs[k]
        # periodic at a half, a third or a quarter of the period: an upper regime (the octave, the
        # twelfth, the double octave), which is periodic at the note's period too
        for k_up, name in ((2, "octave"), (3, "twelfth"), (4, "octave")):
            r_up = max(r(period / k_up * 2 ** (c / 1200)) for c in (-60, -30, 0, 30, 60))
            if r_up > self.periodic and r_up >= r_note - (
                self.upper_margin if self.midi <= 69 else self.upper_margin_high
            ):
                return name, None
        if r_note > self.periodic:
            cents = 1200 * np.log2(period / lags[k])  # a shorter period is sharp
            return "note", float(cents)
        return "lost", None


# --- the player as a physiology (2026-12-03, second pass) -------------------------------------
#
# What a player senses, moves and how fast; all provisional, model knowledge unless cited:
# - the ear: pitch heard at the staple's sound (the ``hear`` reading), acted on after EAR_S.
#   Singers' pitch-shift reflex answers in 100-150 ms (Burnett et al., JASA 103, 1998); EAR_S its
#   middle.
# - feel: the reed's vibration at the lips, the regime it is in (the same reading, as felt), acted
#   on after FEEL_S (perioral reflexes: tens of ms; provisional);
# - three muscles, each a first-order lag toward its command with a rate limit:
#   bite (the lips' force on the blades: the reed's rest opening, p_M = k_s S0, x (1 - bite)),
#   cushion (how much lip is on the reed: its damping x (1 + CUSHION_DAMPING c) and its resonance
#   x (1 - CUSHION_HZ c) together: more lip, more mass and loss), breath (the mouth pressure
#   x (1 + b));
# - the muscles never hold still: a slow wander (an Ornstein-Uhlenbeck process, WANDER_S) and a
#   6-10 Hz physiological tremor on each (``humanize``), the same in an open-loop and a listening
#   run of one seed.
EAR_S = 0.12
FEEL_S = 0.04
LIP_TAU_S = 0.06
BREATH_TAU_S = 0.12
LIP_RATE = 1.5  # |d bite / dt|, |d cushion / dt|, 1/s
BREATH_RATE = 1.0
CUSHION_DAMPING = 1.5
CUSHION_HZ = 0.25
WANDER_S = 0.8
WANDER = {"bite": 0.015, "cushion": 0.02, "breath": 0.01}  # rms, as fractions
TREMOR = {"bite": 0.003, "cushion": 0.003, "breath": 0.002}
TREMOR_HZ = (6.0, 10.0)
HOP = 480  # the hook's period at FS_SIM (5 ms)


def hear(mp: np.ndarray, i: int, midi: int, window_s: float = 0.03, periodic: float = 0.8):
    """``LipListener.hear`` as a function: ("note", cents), or ("octave" | "twelfth" | "lost",
    None)."""
    return LipListener(midi, 0.0, 1e9, window_s=window_s, periodic=periodic).hear(mp, i)


def fluctuation(n: int, seed: int, name: str, wander: float, tremor: float) -> np.ndarray:
    """A muscle's own motion at FS_SIM: a slow OU wander plus a band-limited tremor (fractions)."""
    import zlib

    from scipy import signal

    g = np.random.default_rng([seed, zlib.crc32(name.encode())])
    m = n // HOP + 2
    dt = HOP / FS_SIM
    a = np.exp(-dt / WANDER_S)
    w = np.zeros(m)
    e = g.standard_normal(m) * wander * np.sqrt(1 - a * a)
    w[0] = g.standard_normal() * wander
    for k in range(1, m):
        w[k] = a * w[k - 1] + e[k]
    slow = np.interp(np.arange(n) / HOP, np.arange(m), w)
    sos = signal.butter(2, TREMOR_HZ, "bandpass", fs=FS_SIM, output="sos")
    tr = signal.sosfilt(sos, g.standard_normal(n))
    tr *= tremor / max(float(np.std(tr)), 1e-30)
    return slow + tr


def humanize(ctl, seed: int):
    """The controls with the three muscles' own motion (``fluctuation``): bite on p_m_pa, cushion on
    damping_s and reed_hz together, breath on mouth_pa. Returns a new ReedControls."""
    from dataclasses import replace

    n = ctl.mouth_pa.size
    f = {k: fluctuation(n, seed, f"muscle {k}", WANDER[k], TREMOR[k]) for k in WANDER}
    ch = {"mouth_pa": ctl.mouth_pa * (1 + f["breath"])}
    if ctl.p_m_pa is not None:
        ch["p_m_pa"] = ctl.p_m_pa * (1 - f["bite"])
    if ctl.damping_s is not None:
        ch["damping_s"] = ctl.damping_s * (1 + CUSHION_DAMPING * f["cushion"])
    if ctl.reed_hz is not None:
        ch["reed_hz"] = ctl.reed_hz * (1 - CUSHION_HZ * f["cushion"])
    return replace(ctl, **ch)


@dataclass
class Player:
    """A listening player for ``double_reed.simulate(..., player=, player_every=HOP)``.

    ``notes``: (midi, t0, t1) of the phrase; the player listens to each from ``listen_after_s``
    after its start to its end. ``pitch``: hold the heard pitch at ``target_c`` (re the note) by the
    bite (flat -> bite; more bite plays sharper here as on real oboes), an integral rate
    ``pitch_gain`` (bite per s per 100 c) within ``bite_limits``. ``rescue``: when the reed is felt
    in another regime than the note's (octave, twelfth, lost) for ``rescue_hold_s``, relax: open the
    bite and cushion the reed (``rescue_bite``, ``rescue_cushion``) for ``rescue_s``, then back (the
    maneuver found on the main oboe's broken C4: open the reed 10-30 % for 300 ms and back,
    scripts/oboe_player_study.py rescue). Its log: (t, felt, cents, bite, cushion)."""

    notes: list
    pitch: bool = True
    rescue: bool = True
    target_c: float = 0.0
    pitch_gain: float = 0.6
    bite_limits: tuple[float, float] = (-0.3, 0.08)
    rescue_bite: float = -0.2
    rescue_cushion: float = 0.0  # with 0.15 (damping x1.22) a rescued C4 went silent
    rescue_s: float = 0.3
    listen_after_s: float = 0.08
    rescue_hold_s: float = 0.015
    log: list = field(default_factory=list)
    rescues: int = 0
    _base: dict | None = None
    _state: dict = field(default_factory=lambda: {"bite": 0.0, "cushion": 0.0, "breath": 0.0})
    _bite_cmd: float = 0.0
    _heard: list = field(default_factory=list)
    _rescue_until: float = -1.0
    _off_since: float | None = None
    _note: int | None = None

    def _current(self, t: float):
        for m, t0, t1 in self.notes:
            if t0 + self.listen_after_s <= t <= t1:
                return m
        return None

    def __call__(self, i: int, mp: np.ndarray, knobs: dict) -> None:
        t = i / FS_SIM
        dt = HOP / FS_SIM
        if self._base is None:
            self._base = {k: v.copy() for k, v in knobs.items()}
        m = self._current(t)
        if m != self._note:  # a new note: the hold starts again from the note's own embouchure
            self._note = m
            self._heard = []
            self._off_since = None
            self._bite_cmd = 0.0
        if m is not None:
            self._heard.append((t, *hear(mp, i, m)))
            felt = [h for h in self._heard if h[0] <= t - FEEL_S]
            heard = [h for h in self._heard if h[0] <= t - EAR_S]
            if self.rescue and felt:
                if felt[-1][1] != "note":
                    if self._off_since is None:
                        self._off_since = t
                    ready = t > self._rescue_until + self.rescue_s
                    if t - self._off_since >= self.rescue_hold_s and ready:
                        self._rescue_until = t + self.rescue_s
                        self.rescues += 1
                else:
                    self._off_since = None
            settled = t > self._rescue_until + self.rescue_s
            if self.pitch and heard and heard[-1][1] == "note" and settled:
                err = heard[-1][2] - self.target_c  # sharp > 0: less bite
                self._bite_cmd -= self.pitch_gain * err / 100 * dt
                self._bite_cmd = float(np.clip(self._bite_cmd, *self.bite_limits))
        in_rescue = t <= self._rescue_until
        cmds = {
            "bite": self.rescue_bite if in_rescue else self._bite_cmd,
            "cushion": self.rescue_cushion if in_rescue else 0.0,
            "breath": 0.0,
        }
        prev = dict(self._state)
        for k, tau, rate in (
            ("bite", LIP_TAU_S, LIP_RATE),
            ("cushion", LIP_TAU_S, LIP_RATE),
            ("breath", BREATH_TAU_S, BREATH_RATE),
        ):
            step = (cmds[k] - self._state[k]) * (1 - np.exp(-dt / tau))
            self._state[k] += float(np.clip(step, -rate * dt, rate * dt))
        if self._state != prev:  # a ramp over the next hop, then held
            n = knobs["s0"].size
            j = min(i + HOP, n)
            ramp = np.linspace(0.0, 1.0, j - i, endpoint=False)

            def write(key, f_prev, f_new):
                tail = np.empty(n - i)
                tail[: j - i] = f_prev + (f_new - f_prev) * ramp
                tail[j - i :] = f_new
                knobs[key][i:] = self._base[key][i:] * tail

            b0, b1 = prev["bite"], self._state["bite"]
            c0, c1 = prev["cushion"], self._state["cushion"]
            write("s0", 1 - b0, 1 - b1)
            write("damping", 1 + CUSHION_DAMPING * c0, 1 + CUSHION_DAMPING * c1)
            write("w2", (1 - CUSHION_HZ * c0) ** 2, (1 - CUSHION_HZ * c1) ** 2)
            write("mouth", 1 + prev["breath"], 1 + self._state["breath"])
        if m is not None:
            last = self._heard[-1]
            cents = None if last[2] is None else round(last[2], 1)
            self.log.append(
                (round(t, 4), last[1], cents, round(self._state["bite"], 4),
                 round(self._state["cushion"], 4))
            )  # fmt: skip
