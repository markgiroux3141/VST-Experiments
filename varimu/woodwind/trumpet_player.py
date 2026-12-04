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
from . import trumpet_lab as lab
from .air import _Track
from .brass import FS_SIM


@dataclass(frozen=True)
class Habits:
    """A trumpeter's habits (seconds, cents, dB). Defaults: set by scripts/trumpet_player_bench.py
    (reports/woodwind/trumpet/player_bench/) against the measured targets (docs/TRUMPET_PLAN.md,
    TP5's table; URMP and PHENICX-Anechoic through varimu.performance.articulation)."""

    # The attack: the tongue opening over 12 ms (scripts/trumpet_join_bench.py, 2026-12-03, on
    # the door lip: the rise 13-14 ms, URMP 15 / PHENICX 10; with the stop below the joins' noise
    # between the harmonics -25 / -26 dB, 8 ms -24 / -25; design: calibrated)
    tongue_release_s: float = 0.012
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
    # A detached note within a line: the tongue's stop (sealed) before it opens again, at least
    # this long (0: only the sounding share's gap). 30 ms (scripts/trumpet_join_bench.py,
    # 2026-12-03; docs/TRUMPET_PLAN.md "The door lip adopted"): the joins' dip -24 dB, the dry
    # players' (PHENICX-Anechoic) -26 (URMP's booth fills theirs to -10 / -14); their noise between
    # the harmonics -25 / -26 dB (the 4 ms seal of before: -18 / -17; dry players -22, URMP -31).
    # A tongue's portato contact lasts 25.5 ms on the alto saxophone (Hofmann & Goebl 2014); no
    # trumpet measurement found (design: calibrated).
    stop_s: float = 0.030
    # ... and the pistons moving inside it, arriving this long before the tongue opens (None:
    # they start breath_on_s before it, under the old note: 8-16 kHz bursts +5 to +7 dB at the
    # joins, inside the stop +2 / +3; URMP +1.4-2.1). Their strokes are brass.VALVE_* (provisional:
    # no measured trumpet piston timing was found). Design: calibrated.
    valve_margin_s: float | None = 0.002
    # The lips' retune over a slur. 40 ms (was 65; scripts/trumpet_slur_study.py,
    # docs/TRUMPET_PLAN.md TP5 "Upward lip slurs"): with 65 ms an upward lip slur's new partial
    # spoke ~55 ms in and was still building through note_health's window (the ascending notes'
    # cycle sd 0.9-1.3 dB at p / mf, the descending 0.3-0.5); with 40 ms 0.2-0.33 against
    # 0.1-0.14, and the sound's slur, 10 -> 90 % as URMP's were measured, 31 ms on the lip slurs
    # (upward 35; was 43) with a 2.8 dB dip (was 2.0): URMP 36-41.5 ms median, q25-q75 26-66, the
    # dip 2.5-3.1. Valve slurs 14.5 ms (was 20). Design: calibrated.
    slur_s: float = 0.04
    # ... at most this share of the note it leaves. 0: always slur_s. On fast slurred runs a 65 ms
    # glide leaves the model's lips mistuned for most of a 0.12 s note, and with the steepening
    # that turned to hiss (8-24 kHz +7-16 dB on the study phrase; bench 2026-12-03). 0.33 was
    # URMP's sound (a slur after a note under 0.2 s takes a median 0.33 of it), but this is the
    # lips' move, and the horn's new partial speaks after it: at 0.33 the study phrase's lip trill
    # (0.08 s notes) switched up ~30 ms in and read 50-90 c flat over the note's middle; 0.2
    # (16 ms) lands it on six seeds (scripts/trumpet_slur_study.py, docs/TRUMPET_PLAN.md TP5
    # "Upward lip slurs"; 0.15 the same; design: calibrated).
    slur_share: float = 0.2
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
    # A tongued note within a line: how far the tongue closes in the gap (1: a full seal, the
    # air stopped; under 1: a legato "da" tongue that only dips the breath, the lips buzzing
    # on; URMP's lyrical parts are 45 % legato-tongued, docs/TRUMPET_PLAN.md TP5). A start
    # after a rest is always sealed.
    tongue_depth: float = 1.0
    # An upward slur across partials: the lips firmed this far past the new note's tension (cents
    # of the opening's resonance) over the slur, then settled back over slur_settle_s. On the door
    # lip a slur straight to the new tension can stay on the partial below (the E5 -> G5 slur at mf
    # hung 75 c over E5, scripts/trumpet_door_checks.py slurs). Provisional: model knowledge (a
    # player lips up past the note); no measurement found. Set by trumpet_door_checks.py.
    slur_overshoot_cents: float = 60.0  # 30 still hung at mf, 60 and 100 land at p / mf / f
    slur_settle_s: float = 0.04
    # The intonation: on the door lip the pitch follows the lips' tension, not the breath (the
    # breath's wander gives 0.2-0.6 c), so a player's note-to-note spread and slow wander are on
    # the tension: per note a normal draw (cents of the opening's resonance, sd) and a slow
    # wander under wander_hz (cents rms). Set by scripts/trumpet_player_bench.py against URMP's
    # 10-12 c spread and ~4 c wander.
    # (the bench, 2026-12-03: scatter 20 / 40 / 70 c -> a spread of 4.3 / 7.3 / 9.5 c; 50 c,
    # under the players' to keep each note well inside its steady window of about +-0.0125 in
    # ratio; wander 20 / 40 c -> 2.9 / 5.6 c: 30 c)
    lip_scatter_cents: float = 50.0
    lip_wander_cents: float = 30.0


# Lyrical playing: detached notes sound 0.97 of their spacing (URMP's lyrical parts, the same
# measure as Habits' 0.91; on the annotations, the lyrical parts not played as pieces here
# (Nocturne, Pavane, Chorale 1-2) sound 0.98 of their spacing, as do the Air, Jesu and Arioso
# themselves: 0.98; the articulated parts 0.93), the rest as Habits (the swell is already the
# lyrical parts'). For scripts/trumpet_pieces.py.
LYRICAL = Habits(sounding_share=0.97)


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
    # The three fingers' draws from the player's stream; a piston past them (the third slide's
    # kick, trumpet_lab.Kicked) from its own, so a line without a kicked note plays bit for bit
    # as on the three-valve horn and the other draws stay where they were.
    gk = rng(seed, "trumpet player kick")
    bias = g.uniform(0.0, brass.VALVE_BIAS_S, min(chart.n_valves, 3))
    if chart.n_valves > 3:
        bias = np.append(bias, gk.uniform(0.0, brass.VALVE_BIAS_S, chart.n_valves - 3))
    target = np.asarray(first[0], dtype=float).copy()
    scatter = 1 + (g.normal(0.0, h.breath_scatter, len(line)) if h.breath_scatter else 0.0)
    scatter = np.broadcast_to(scatter, (len(line),))
    lip_off = (
        2 ** (g.normal(0.0, h.lip_scatter_cents, len(line)) / 1200)
        if h.lip_scatter_cents
        else np.ones(len(line))
    )
    idx = {id(note): k for k, note in enumerate(line)}

    def pa(note: LineNote, db: float = 0.0) -> float:
        # the breath for the note's level: its velocity and dynamic (and a swell's dB) through
        # the trumpet's breath map (trumpet_lab.breath_pa: Fletcher & Tarnopolsky's levels)
        base = lab.breath_pa(note.midi, note.vel, note.dyn_db + db)
        return base * float(scatter[idx[id(note)]])

    def valves_to(t: float, valves: np.ndarray, arrive: bool = False) -> None:
        """The pistons toward ``valves``: each finger starting at ``t`` plus its lateness
        (``arrive``: timed so the fingers' mean stroke ends at ``t``, each finger's lateness
        about that mean)."""
        nonlocal target
        new = np.asarray(valves, dtype=float)
        for k in np.flatnonzero(new != target):
            press = new[k] > 0
            gg = g if k < 3 else gk
            late = bias[k] + brass.VALVE_JITTER_S * gg.standard_normal()
            base = brass.VALVE_PRESS_S if press else brass.VALVE_RELEASE_S
            dur = base * max(0.3, 1 + brass.VALVE_SPEED_SPREAD * gg.standard_normal())
            if arrive:
                start = t - dur + late - 0.5 * brass.VALVE_BIAS_S
            else:
                start = t + max(0.0, late)
            pistons[k].ramp(start, dur, new[k], "press" if press else "release")
        target = new

    sounding = False
    for k, note in enumerate(line):
        valves, f_nom = chart.note(note.midi)
        f_l = f_nom * float(lip_off[k])
        nxt = line[k + 1] if k + 1 < len(line) else None
        end = note.onset_s + note.dur_s
        rest_after = nxt is None or nxt.onset_s - end > REST_S
        t_on = note.onset_s - h.lead_s
        if note.slurred and sounding:
            # the slur: the lips retune as the valves move, the breath to the new note's
            valves_to(note.onset_s, valves)
            spacing = note.onset_s - line[k - 1].onset_s
            slur = min(h.slur_s, h.slur_share * spacing) if h.slur_share else h.slur_s
            up = note.midi > line[k - 1].midi
            # The lips find the new partial at its own tension (past it on an upward slur), then
            # settle where this note's intonation draw puts them, inside the partial's slot: the
            # draw (lip_scatter_cents, sd 50 c) taken into the slur itself took the lips out of
            # the partial's window (draws of +74 to +91 c: the partial above; -68 c under the
            # overshoot: the partial below), where a tongued note, already speaking, holds against
            # the same draws. The study phrase over six seeds: 38 of 384 notes off by 50 c before,
            # 3 with this and slur_share 0.2 (docs/TRUMPET_PLAN.md TP5 "Upward lip slurs")
            if h.slur_overshoot_cents and up:
                lips.ramp(note.onset_s, slur, f_nom * 2 ** (h.slur_overshoot_cents / 1200))
            else:
                lips.ramp(note.onset_s, slur, f_nom)
            lips.ramp(note.onset_s + slur, h.slur_settle_s, f_l)
            if h.slur_ease:
                breath.ramp(note.onset_s, 0.5 * slur, pa(note) * (1 - h.slur_ease))
                breath.ramp(note.onset_s + 0.5 * slur, slur, pa(note))
            else:
                breath.ramp(note.onset_s, h.legato_breath_s, pa(note))
        else:
            sealed = sounding and h.tongue_depth >= 1.0
            if sounding:  # a detached note in the line: the tongue seals in the gap
                prev = line[k - 1]
                gap_t = prev.onset_s + h.sounding_share * (note.onset_s - prev.onset_s)
                shut = min(gap_t, t_on - h.stop_s - h.tongue_close_s)
                tongue.ramp(shut, h.tongue_close_s, h.tongue_depth)
            # the breath toward the note's level (from breath_lead_s before the tongue opens:
            # built behind the sealed tongue when breath_lead_s >= breath_on_s), the release
            breath.ramp(t_on - h.breath_lead_s, h.breath_on_s, pa(note))
            if sealed and h.valve_margin_s is not None:
                # the pistons inside the tongue's stop: arriving valve_margin_s before it opens
                valves_to(t_on - h.valve_margin_s, valves, arrive=True)
            else:
                valves_to(t_on - h.breath_on_s, valves)
            if sounding and h.tongue_depth < 1.0:
                # a legato tongue: the lips buzz on, retuning to the new note as in a slur
                spacing = note.onset_s - line[k - 1].onset_s
                slur = min(h.slur_s, h.slur_share * spacing) if h.slur_share else h.slur_s
                lips.ramp(t_on, slur, f_l)
            else:
                lips.ramp(t_on - h.breath_on_s, 3e-4, f_l * 2 ** (h.onset_cents / 1200))
                lips.ramp(t_on, h.settle_s, f_l)
            tongue.ramp(t_on, h.tongue_release_s, 0.0, "release")
            sounding = True
        if h.swell_db and note.dur_s >= h.swell_min_s:
            # a messa di voce: the breath up toward the middle and back (after the onset ramps)
            mid = note.onset_s + 0.5 * note.dur_s
            breath.ramp(note.onset_s + 0.1 * note.dur_s, mid - note.onset_s - 0.1 * note.dur_s,
                        pa(note, h.swell_db))  # fmt: skip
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
    lip_hz = lips.a
    if h.lip_wander_cents:
        nl = int(seconds * WANDER_RATE_HZ) + 2
        w = signal.sosfiltfilt(
            signal.butter(2, h.wander_hz / (WANDER_RATE_HZ / 2), output="sos"),
            rng(seed, "trumpet player lip wander").standard_normal(nl),
        )
        w /= max(float(np.sqrt(np.mean(w**2))), 1e-30)
        w = np.interp(np.arange(n) / FS_SIM, np.arange(nl) / WANDER_RATE_HZ, w)
        lip_hz = lip_hz * 2 ** (h.lip_wander_cents * w / 1200)
    valves = np.stack([t.a for t in pistons], axis=1)
    return brass.Controls(mouth, tongue.a, lip_hz, valves)


def seconds_of(line: list[LineNote], tail_s: float = 0.4) -> float:
    return max(n.onset_s + n.dur_s for n in line) + tail_s
