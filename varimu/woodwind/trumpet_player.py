"""The trumpet's player: a line of notes turned into the breath, tongue, lips and pistons
(docs/TRUMPET_PLAN.md, "TP5. The player"; brass.py's ``perform`` is left alone).

What a trumpeter does that ``brass.perform`` doesn't, each measured on real players
(``scripts/trumpet_performance_measure.py``: URMP's trumpet parts, PHENICX-Anechoic's) and each
amount set by ``scripts/trumpet_player_bench.py`` so the rendered notes measure as theirs do
(``Habits``' comments say which target each one meets):

- **The attack**: the breath builds behind the sealed tongue, the tongue opens over
  ``tongue_release_s`` (``brass.perform``: 4 ms, an attack rising in 5 ms where players' rise in
  10-15 ms), ``lead_s`` ahead of the written onset so the note sounds on time;
- **the lips find the note**: a tongued note starts with the lips ``onset_cents`` off its tension
  and settling over ``settle_s`` (players come in a few cents flat and settle in ~50-65 ms; the
  model, with the lips set exactly, starts 11-36 c sharp);
- **the ending**: before a rest the breath falls over ``breath_release_s`` with the tongue open
  (players release over ~40-45 ms dry; ``brass.perform`` closes the tongue in 4 ms), the tongue
  sealing only after;
- **detached notes within a line**: each sounds ``sounding_share`` of its spacing, the tongue
  sealing in the gap (``brass.perform``: the gap the score's);
- **slurs**: the lips retune over ``slur_s``;
- **an unsteady player**: the breath wanders slowly (``breath_wander``, a low-passed noise under
  ``wander_hz``, relative) and each note's support is a little off (``breath_scatter``, drawn per
  note), so the pitch wanders and scatters as players' do (~4 c, ~10 c). On the breath, not the
  lips: the horn holds the pitch against the lips' tension (the bench: 20 c of lip-tension noise
  gave 0.3 c of pitch, a per-note lip offset of 15 c left the spread unchanged), and the pitch
  follows the breath (40-70 c over a crescendo, TRUMPET_HANDOFF.md);
- **long notes swell** by ``swell_db`` in the middle (a messa di voce, lyrical playing);
- **the pistons** as ``brass.perform`` moves them (a lateness per piston, jitter per move, each
  stroke's speed spread: its sources).

Every random draw comes from ``seed`` through ``varimu.invented.common.rng``.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import signal

from varimu.invented.common import rng

from . import brass
from .air import _Track
from .brass import FS_SIM


@dataclass(frozen=True)
class Habits:
    """A trumpeter's habits (seconds, cents, dB). Defaults: set by scripts/trumpet_player_bench.py
    (reports/woodwind/trumpet/player_bench/) against the measured targets (docs/TRUMPET_PLAN.md,
    TP5's table; URMP and PHENICX-Anechoic through varimu.performance.articulation)."""

    # The attack: -20 -> -6 dB in 8.7 ms at 8 ms (6.3-7.3 ms at 4-26 ms: the model's own growth
    # rate sets it), PHENICX's dry players 8.7 ms (design: calibrated)
    tongue_release_s: float = 0.008
    tongue_close_s: float = 0.004  # brass.perform's TONGUE_MOVE_S (provisional)
    # Each tongued note starts this early, so its -20 dB point falls on the written onset (the
    # model's sound starts ~20 ms after the release; design: calibrated, error 0 ms)
    lead_s: float = 0.02
    breath_on_s: float = 0.02  # brass.perform's BREATH_ON_S (the attack's rise ignores it)
    breath_lead_s: float = 0.02  # the breath built behind the tongue (rising with it: no change)
    # The lips start under the note and settle (players come in a few cents flat and settle in
    # ~50-65 ms). The model's horn locks the pitch at once whatever the lips: -30 c moves the
    # first 30 ms from +7 to +2 c, settle_s changes nothing (design: toward the measured)
    onset_cents: float = -30.0
    settle_s: float = 0.05
    # The ending's taper (players: ~47 ms dry). The model's lips stop abruptly at threshold, so
    # the measured ending stays ~20 ms for any taper 4-70 ms (a lip-model property, the plan's
    # TP5): kept at the players' figure (provisional)
    breath_release_s: float = 0.04
    sounding_share: float = 0.91  # URMP articulated: detached notes sound 0.91 of their spacing
    slur_s: float = 0.065  # the slur's pitch move 10 -> 90 %: 35 ms (URMP 35-40; calibrated)
    # ... at most this share of the note it leaves (URMP: a slur after a note under 0.2 s takes a
    # median 0.33 of it). 0: always slur_s. On fast slurred runs a 65 ms glide leaves the model's
    # lips mistuned for most of a 0.12 s note, and with the steepening that turned to hiss
    # (8-24 kHz +7-16 dB on the study phrase; bench 2026-12-03)
    slur_share: float = 0.33
    # The breath eased through a slur by this share and back over its length: players' slurs dip
    # 2.5-3 dB (URMP); the model's lips give none (they glide without a dip), and kept at full
    # pressure, upward slurs spiked the cup to 25-59 kPa (the steepening's hiss). 0.3 gives the
    # study phrase's slurs a 2.7 dB dip (players 2.5-3.1), the cup <= 23 kPa and its top back to
    # brass.perform's (8-24 kHz within 0.3 dB; design: calibrated). 0: none.
    slur_ease: float = 0.3
    legato_breath_s: float = brass.LEGATO_BREATH_S
    # The breath's slow wander: 10 % rms under 2.5 Hz gives the pitch 3.9 c rms and the level
    # 0.7 dB (URMP 3.8-4.0 c, 1.1-1.4 dB in their hall), but its peaks lift the nonlinear bore's
    # 8-16 kHz by ~5 dB on the study phrase, where the top is already too bright against Iowa: 5 %
    # (about 2 c, 0.35 dB; design: a compromise, half the players' wander)
    breath_wander: float = 0.05
    wander_hz: float = 2.5
    # Per-note support: not needed (the model's own spread across 12 notes, 15 c, is already
    # over players' 10-12 c)
    breath_scatter: float = 0.0
    swell_db: float = 0.8  # URMP lyrical: long notes +0.8 dB in the middle (articulated +0.2)
    swell_min_s: float = 0.6  # the analyzer's (articulation.SWELL_MIN_S)
    level_slope: float = 1.0  # the breath's share of a dynamic: 10^(dB / 20 / slope)


@dataclass
class LineNote:
    """A note of a line (concert MIDI): its onset and its written length (seconds), whether it
    is slurred from the note before, and a dynamic re the line's level (dB)."""

    midi: int
    onset_s: float
    dur_s: float
    slurred: bool = False
    vel: float = 0.5
    dyn_db: float = 0.0


def from_phrase(notes) -> list[LineNote]:
    """``study.Phrase.notes`` ((onset, length, midi, velocity, slurred into it)) as a line."""
    return [LineNote(int(m), float(s), float(d), bool(lg), float(v)) for s, d, m, v, lg in notes]


REST_S = 0.12  # a gap this long after a note's written end is a rest (the breath released)
WANDER_RATE_HZ = 200.0


def controls(
    line: list[LineNote], chart: brass.Chart, seconds: float, habits: Habits | None = None,
    seed: int = 1,
) -> brass.Controls:  # fmt: skip
    """The controls for the line (concert pitches; the chart gives each note's valves and lip
    tension, as for ``brass.perform``; ``habits`` default: ``Habits()``)."""
    h = habits or Habits()
    n = int(round(seconds * FS_SIM))
    g = rng(seed, "trumpet player")
    first = chart.note(line[0].midi)
    pistons = [_Track(n, float(first[0][k])) for k in range(chart.n_valves)]
    breath = _Track(n, 0.0)
    tongue = _Track(n, 1.0)
    lips = _Track(n, first[1])
    bias = g.uniform(0.0, brass.VALVE_BIAS_S, chart.n_valves)
    target = np.asarray(first[0], dtype=float).copy()
    scatter = 1 + (g.normal(0.0, h.breath_scatter, len(line)) if h.breath_scatter else 0.0)
    scatter = np.broadcast_to(scatter, (len(line),))
    idx = {id(note): k for k, note in enumerate(line)}

    def pa(note: LineNote) -> float:
        base = brass.breath_pa(note.midi, note.vel) * 10 ** (note.dyn_db / 20 / h.level_slope)
        return base * float(scatter[idx[id(note)]])

    def valves_to(t: float, valves: np.ndarray) -> None:
        nonlocal target
        new = np.asarray(valves, dtype=float)
        for k in np.flatnonzero(new != target):
            press = new[k] > 0
            delay = max(0.0, bias[k] + brass.VALVE_JITTER_S * g.standard_normal())
            base = brass.VALVE_PRESS_S if press else brass.VALVE_RELEASE_S
            dur = base * max(0.3, 1 + brass.VALVE_SPEED_SPREAD * g.standard_normal())
            pistons[k].ramp(t + delay, dur, new[k], "press" if press else "release")
        target = new

    sounding = False
    for k, note in enumerate(line):
        valves, f_l = chart.note(note.midi)
        nxt = line[k + 1] if k + 1 < len(line) else None
        end = note.onset_s + note.dur_s
        rest_after = nxt is None or nxt.onset_s - end > REST_S
        t_on = note.onset_s - h.lead_s
        if note.slurred and sounding:
            # the slur: the lips retune as the valves move, the breath to the new note's
            valves_to(note.onset_s, valves)
            spacing = note.onset_s - line[k - 1].onset_s
            slur = min(h.slur_s, h.slur_share * spacing) if h.slur_share else h.slur_s
            lips.ramp(note.onset_s, slur, f_l)
            if h.slur_ease:
                breath.ramp(note.onset_s, 0.5 * slur, pa(note) * (1 - h.slur_ease))
                breath.ramp(note.onset_s + 0.5 * slur, slur, pa(note))
            else:
                breath.ramp(note.onset_s, h.legato_breath_s, pa(note))
        else:
            if sounding:  # a detached note in the line: the tongue seals in the gap
                prev = line[k - 1]
                gap_t = prev.onset_s + h.sounding_share * (note.onset_s - prev.onset_s)
                tongue.ramp(min(gap_t, t_on - h.tongue_close_s), h.tongue_close_s, 1.0)
            # the breath toward the note's level (from breath_lead_s before the tongue opens:
            # built behind the sealed tongue when breath_lead_s >= breath_on_s), the release
            breath.ramp(t_on - h.breath_lead_s, h.breath_on_s, pa(note))
            valves_to(t_on - h.breath_on_s, valves)
            lips.ramp(t_on - h.breath_on_s, 3e-4, f_l * 2 ** (h.onset_cents / 1200))
            lips.ramp(t_on, h.settle_s, f_l)
            tongue.ramp(t_on, h.tongue_release_s, 0.0, "release")
            sounding = True
        if h.swell_db and note.dur_s >= h.swell_min_s:
            # a messa di voce: the breath up toward the middle and back (after the onset ramps)
            mid = note.onset_s + 0.5 * note.dur_s
            breath.ramp(note.onset_s + 0.1 * note.dur_s, mid - note.onset_s - 0.1 * note.dur_s,
                        pa(note) * 10 ** (h.swell_db / 20 / h.level_slope))  # fmt: skip
            breath.ramp(mid, 0.4 * note.dur_s, pa(note))
        if rest_after:
            # the ending: the breath released, the tongue sealing once it's down
            breath.ramp(end - h.breath_release_s, h.breath_release_s, 0.0)
            tongue.ramp(end + 0.01, h.tongue_close_s, 1.0)
            sounding = False
    mouth = breath.a
    noise = signal.sosfilt(
        signal.butter(2, 2000 / (FS_SIM / 2), output="sos"),
        rng(seed, "trumpet player breath").standard_normal(n),
    )
    noise /= max(float(np.sqrt(np.mean(noise**2))), 1e-30)
    mouth = mouth * (1 + brass.BREATH_NOISE * noise)
    if h.breath_wander:
        # drawn at WANDER_RATE_HZ and interpolated (a 1-2.5 Hz filter at the sample rate is
        # numerically degenerate: its zero-phase edges swamped the normalization, 2026-12-03)
        nl = int(seconds * WANDER_RATE_HZ) + 2
        w = signal.sosfiltfilt(
            signal.butter(2, h.wander_hz / (WANDER_RATE_HZ / 2), output="sos"),
            rng(seed, "trumpet player wander").standard_normal(nl),
        )
        w /= max(float(np.sqrt(np.mean(w**2))), 1e-30)
        w = np.interp(np.arange(n) / FS_SIM, np.arange(nl) / WANDER_RATE_HZ, w)
        mouth = mouth * np.maximum(1 + h.breath_wander * w, 0.0)
    valves = np.stack([t.a for t in pistons], axis=1)
    return brass.Controls(mouth, tongue.a, lips.a, valves)


def seconds_of(line: list[LineNote], tail_s: float = 0.4) -> float:
    return max(n.onset_s + n.dur_s for n in line) + tail_s
