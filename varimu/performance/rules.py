"""A score's interpretation by rules that read its structure only (docs/FLUTE_PLAN.md "FL2:
the measured player"): instrument-neutral, any piece.

``interpret(notes, style, seed)`` turns ``score.Note``s into ``Played`` notes (onset and length
in seconds, a dynamic in dB re the piece's level, breaths, vibrato), by:

- **breaths** (``plan_breaths``): at the score's boundaries (rests, notes long against their
  neighbours, leaps, strong beats, section ends; after Cambouropoulos 2001's local boundary
  detection model), chosen by dynamic programming so the stretches between them stay near the
  style's ``phrase_s`` (never over ``MAX_PHRASE`` times it: the player's lungs); each breath
  takes ``breath_s`` of time;
- **the tempo**: the style's seconds per quarter, slowed toward each phrase's end (``tempo_arch``:
  the end re the middle, the start in tempo, a one-sided parabola: what the measured phrases
  show), a final ritard over the last ``FINAL_Q`` quarters (Friberg & Sundberg 1999's runner's
  deceleration, q = 2), and a smooth random wander (``tempo_drift``, ~2 bars' correlation);
- **single notes**: onset noise (``onset_jitter``, a share of the shorter neighbouring interval);
- **the dynamic**: an arch over each phrase (``level_arch_db``: the middle louder than the ends),
  a tilt (``level_tilt_db``: the end re the start) and per-note noise (``level_note_db``);
- **ornaments**: a prall / trill as notes from the upper one (``TRILL_NOTE_S`` each);
- **vibrato** on notes of ``vibrato_min_s`` and longer.

The amounts are measured (``STYLES``: Scott Goff's BWV 1013,
``scripts/flute_performance_measure.py`` -> reports/woodwind/flute/performance/), and
``style_for(s_per_quarter)`` interpolates between the slow and the fast anchors in log tempo:
a new piece takes the measured player's habits at its own tempo. Every random draw comes from
``seed``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from varimu.invented.common import rng
from varimu.performance.score import Note

FINAL_Q = 6.0  # the final ritard's span, quarters, ending at the last note's onset
MAX_PHRASE = 2.2  # the longest stretch between breaths, re the style's phrase_s
# The breath planner's weights: a stretch's distance from phrase_s, each breath's cost and what a
# boundary's strength takes off it (provisional: set against Goff's breaths in BWV 1013).
PHRASE_WEIGHT = 4.0
BREATH_COST = 1.0
STRENGTH_WEIGHT = 0.5
TRILL_NOTE_S = 0.075  # each trill note (Goff's quick F5-E5 in the Sarabande)
TRILL_NOTES = 3  # upper, main, upper; then the main note held


@dataclass(frozen=True)
class Style:
    """A player's habits (each a measured amount; ``source`` says where from)."""

    s_per_quarter: float
    tempo_arch: float  # a phrase's end slower than its middle, share of the tempo (log)
    final_ritard: float  # the last FINAL_Q quarters' end slower by this share
    tempo_drift: float  # the smooth random tempo's rms share
    onset_jitter: float  # onset noise rms, share of the shorter neighbouring interval
    level_arch_db: float  # a phrase's middle louder than its ends
    level_tilt_db: float  # a phrase's end re its start
    level_note_db: float  # per-note level noise rms
    breath_s: float  # the time a breath takes
    phrase_s: float  # the playing between breaths aimed at
    vibrato_hz: float
    vibrato_cents: float  # its pitch depth, rms
    vibrato_min_s: float = 0.25
    source: str = ""


# Measured on Scott Goff's BWV 1013 (Wikimedia Commons, CC BY-SA 2.0; 2026-12-02,
# ``varimu.performance.analysis`` on reports/woodwind/flute/performance/<movement>.json).
# SLOW: the Sarabande (quarter 0.82 s). FAST: the Allemande's and Corrente's means (quarters
# 0.53-0.61 s); the Bourree is held out as the test of a piece the rules haven't seen. The final
# ritard is the end's slowing, twice the measured mean over the last two bars (the curve's mean;
# fast: the Corrente's, the Allemande ends on a fermata the alignment can't time). The onset
# noise is set so a render measures as Goff does (12.8 % against 14.2 % in the Sarabande's bars
# 1-16; the measurement's own floor ~4 %), per-note level noise provisional (Goff's 2.7 dB is
# mostly the room's). The slow style's final ritard is set so the Sarabande's interpretation
# measures toward Goff's (an end of 1.0: the whole piece 19.6 % over the last two bars against
# 22.0 %); its phrase arch is Goff's measured 0.28 (the whole piece then measures 15 % against
# his 27.6 %, bars 1-16 25 % against 13.5 %: his first half is straighter than his second, which
# one rule can't follow).
STYLES = {
    "slow": Style(0.82, 0.28, 1.0, 0.05, 0.10, 3.2, -2.2, 1.0, 0.64, 8.2, 5.7, 8.0,
                  source="measured: Goff, BWV 1013 Sarabande"),
    "fast": Style(0.57, 0.05, 0.25, 0.04, 0.10, 0.55, 0.47, 1.0, 0.28, 5.0, 6.6, 11.0,
                  source="measured: Goff, BWV 1013 Allemande / Corrente"),
}  # fmt: skip


def style_for(s_per_quarter: float) -> Style:
    """The measured habits at a tempo: the slow and fast anchors interpolated in log tempo
    (clamped at the anchors), the tempo itself as given."""
    lo, hi = STYLES["fast"], STYLES["slow"]
    x = (math.log(s_per_quarter) - math.log(lo.s_per_quarter)) / (
        math.log(hi.s_per_quarter) - math.log(lo.s_per_quarter)
    )
    x = min(max(x, 0.0), 1.0)
    vals = {}
    for f in Style.__dataclass_fields__:
        a, b = getattr(lo, f), getattr(hi, f)
        vals[f] = a + (b - a) * x if isinstance(a, float) else a
    vals["s_per_quarter"] = s_per_quarter
    vals["source"] = f"interpolated (x {x:.2f}) between {lo.source} and {hi.source}"
    return Style(**vals)


@dataclass
class Played:
    """A note as the interpretation plays it."""

    midi: int
    onset_s: float
    dur_s: float  # until the next note's onset, or the breath's start
    tongued: bool
    vibrato: bool
    breath_after: bool
    dyn_db: float  # re the piece's level
    phrase: int
    source: Note | None = None  # the score's note (an ornament's sub-notes share it)


def boundary_strength(notes: list[Note]) -> np.ndarray:
    """Per gap after note k (k < n - 1): how much a phrase may end there (rests, a long note
    against its neighbours, a leap, the next note on a downbeat, a section's end)."""
    n = len(notes)
    s = np.zeros(max(n - 1, 0))
    ioi = np.array([float(notes[k + 1].onset - notes[k].onset) for k in range(n - 1)])
    for k in range(n - 1):
        a, b = notes[k], notes[k + 1]
        s[k] += 3.0 * min(float(b.rest_before), 1.0)
        prev = ioi[k - 1] if k > 0 else ioi[k]
        nxt = ioi[k + 1] if k + 1 < n - 1 else ioi[k]
        ratio = ioi[k] / max(0.5 * (prev + nxt), 1e-9)
        if ratio > 1.2:
            s[k] += 1.5 * math.log2(ratio)
        leap = abs(b.midi - a.midi)
        if leap >= 5:
            s[k] += 0.08 * leap
        if b.beat == 0:
            s[k] += 0.6
        elif float(b.beat) % 1 == 0:
            s[k] += 0.25
        if b.block != a.block or b.rep != a.rep:
            s[k] += 3.0
    return s


def plan_breaths(notes: list[Note], style: Style, rel_tempo: np.ndarray | None = None) -> list[int]:
    """The notes after which the player breathes: the boundaries' strength against the
    stretches' lengths' distance from ``phrase_s`` (dynamic programming)."""
    n = len(notes)
    if n < 2:
        return []
    spq = style.s_per_quarter * (rel_tempo if rel_tempo is not None else np.ones(n))
    t = np.concatenate([[0.0], np.cumsum([float(notes[k + 1].onset - notes[k].onset) * spq[k]
                                          for k in range(n - 1)])])  # fmt: skip
    end = t[-1] + float(notes[-1].beats) * spq[-1]
    strength = boundary_strength(notes)
    # Candidates: gaps with some strength (else every gap would be one).
    cand = [k for k in range(n - 1) if strength[k] >= 0.6]
    pts = [-1] + cand + [n - 1]
    tt = [0.0] + [t[k + 1] for k in cand] + [end]
    best = [math.inf] * len(pts)
    back = [-1] * len(pts)
    best[0] = 0.0
    for j in range(1, len(pts)):
        for i in range(j - 1, -1, -1):
            dur = tt[j] - tt[i]
            if dur > MAX_PHRASE * style.phrase_s:
                break
            c = best[i] + PHRASE_WEIGHT * ((dur - style.phrase_s) / style.phrase_s) ** 2
            if j < len(pts) - 1:
                c += BREATH_COST - STRENGTH_WEIGHT * strength[pts[j]]
            if c < best[j]:
                best[j], back[j] = c, i
    out, j = [], len(pts) - 1
    while back[j] > 0:
        j = back[j]
        out.append(pts[j])
    return sorted(out)


def _final_ritard(x: np.ndarray, w: float, q: float = 2.0) -> np.ndarray:
    """Friberg & Sundberg 1999: tempo v(x) = (1 + (w^q - 1) x)^(1/q), x in [0, 1]."""
    return (1 + (w**q - 1) * np.clip(x, 0, 1)) ** (1 / q)


def interpret(notes: list[Note], style: Style, seed: int = 1,
              breaths: list[int] | None = None) -> list[Played]:  # fmt: skip
    """The score's notes as played (ornaments written out)."""
    n = len(notes)
    g = rng(seed, "interpret")
    q = np.array([float(x.onset) for x in notes])
    end_q = q[-1] + float(notes[-1].beats)
    br = sorted(breaths if breaths is not None else plan_breaths(notes, style))
    cuts = [0] + [b + 1 for b in br] + [n]
    phrase_of = np.zeros(n, dtype=int)
    u = np.zeros(n)  # position in its phrase, 0-1 (score time)
    for p, (a, b) in enumerate(zip(cuts[:-1], cuts[1:], strict=True)):
        phrase_of[a:b] = p
        q0, q1 = q[a], (q[b] if b < n else end_q)
        u[a:b] = (q[a:b] - q0) / max(q1 - q0, 1e-9)
    # The tempo per note: seconds per quarter (log), arch + final ritard + drift.
    lt = style.tempo_arch * np.maximum(0.0, 2 * u - 1) ** 2
    # The final ritard over the FINAL_Q quarters into the last note's onset (Friberg &
    # Sundberg's runner stops there; a span to the piece's end spent half of it in a long last
    # note, where no interval shows it).
    xf = (q - (q[-1] - FINAL_Q)) / FINAL_Q
    w = 1 / (1 + style.final_ritard)
    lt = lt - np.log(np.where(xf > 0, _final_ritard(xf, w), 1.0))
    # Drift: white noise smoothed over ~2 bars (a Gaussian in score time), scaled to its rms.
    raw = g.standard_normal(n)
    sig = 4.0
    kern = np.exp(-0.5 * ((q[:, None] - q[None, :]) / sig) ** 2)
    # Each smoothed sample has variance sum(k^2): unit variance by that (not by the sample's
    # spread, which a short piece makes ~0).
    drift = (kern @ raw) / np.sqrt(np.sum(kern**2, axis=1)) * style.tempo_drift
    spq = style.s_per_quarter * np.exp(lt + drift)
    # Onsets: the tempo integrated over the score, breaths inserted. A breath in a written rest
    # takes only the time the rest doesn't give it (a player breathes in the rest; 2026-12-03,
    # for URMP's trumpet parts; BWV 1013's played movements have no rests, so nothing moved).
    onset = np.zeros(n)
    added = np.zeros(n)  # the time a breath after note k adds
    t = 0.0
    for k in range(n):
        onset[k] = t
        if k + 1 < n:
            t += float(notes[k + 1].onset - notes[k].onset) * spq[k]
            if k in br:
                rest_s = float(notes[k + 1].rest_before) * spq[k]
                added[k] = max(0.0, style.breath_s - rest_s)
                t += added[k]
    # Onset noise (the first note and those after breaths keep theirs: anchors).
    ioi = np.diff(onset)
    for k in range(1, n):
        if (k - 1) in br:
            continue
        short = min(ioi[k - 1], ioi[k] if k < n - 1 else ioi[k - 1])
        onset[k] += style.onset_jitter * short * float(np.clip(g.standard_normal(), -2.5, 2.5))
    onset = np.maximum.accumulate(onset)
    # The dynamic.
    arch = style.level_arch_db * (1 - (2 * u - 1) ** 2) - style.level_arch_db * 2 / 3
    tilt = style.level_tilt_db * (u - 0.5)
    dyn = arch + tilt + style.level_note_db * g.standard_normal(n)
    out: list[Played] = []
    for k, nt in enumerate(notes):
        nxt = onset[k + 1] if k + 1 < n else onset[k] + float(nt.beats) * spq[k]
        dur = nxt - onset[k]
        if k in br:
            dur -= added[k]
        dur = max(dur, 0.04)
        common = dict(dyn_db=float(dyn[k]), phrase=int(phrase_of[k]), source=nt)
        if nt.marks & {"prall", "trill"}:
            up = nt.midi + (1 if nt.midi % 12 in (4, 11) else 2)  # E-F, B-C: a semitone
            ts = onset[k]
            k_n = (
                TRILL_NOTES
                if "prall" in nt.marks
                else max(TRILL_NOTES, int(dur / TRILL_NOTE_S) - 1)
            )
            for j in range(k_n):
                out.append(
                    Played(
                        up if j % 2 == 0 else nt.midi,
                        ts,
                        TRILL_NOTE_S,
                        j == 0 and not nt.slurred,
                        False,
                        False,
                        **common,
                    )
                )
                ts += TRILL_NOTE_S
            rest = max(dur - k_n * TRILL_NOTE_S, 0.04)
            out.append(
                Played(nt.midi, ts, rest, False, rest >= style.vibrato_min_s, k in br, **common)
            )
        else:
            out.append(Played(nt.midi, float(onset[k]), float(dur), not nt.slurred or k == 0,
                              dur >= style.vibrato_min_s, k in br, **common))  # fmt: skip
    return out


TRILL_MAX_Q = 0.2  # a written-out trill's notes: shorter than this (quarters; 32nds, triplets)
TRILL_MIN_NOTES = 6


def written_trills(notes: list[Note]) -> list[Note]:
    """A trill spelled out in short notes (``TRILL_MIN_NOTES`` or more, each under
    ``TRILL_MAX_Q``, alternating between two pitches) marked as the ornament it is: the notes
    after the first slurred, as ``interpret`` plays a marked trill, and marked ``trill_note``
    (``analysis`` leaves ornaments out of the timing; ``interpret`` doesn't expand them again).
    Found in URMP's scores (Jesu bar 59, Arioso bar 12), whose MIDI also times the trill as
    played (accelerating and slowing)."""
    out = list(notes)
    n, k = len(notes), 0
    while k < n:
        j = k
        while (j + 1 < n and float(notes[j].beats) < TRILL_MAX_Q
               and float(notes[j + 1].beats) < TRILL_MAX_Q
               and (j == k or notes[j + 1].midi == notes[j - 1].midi)
               and notes[j + 1].midi != notes[j].midi):  # fmt: skip
            j += 1
        if j - k + 1 >= TRILL_MIN_NOTES:
            for i in range(k, j + 1):
                out[i] = replace(out[i], slurred=i > k or out[i].slurred,
                                 marks=out[i].marks | {"trill_note"})  # fmt: skip
            k = j + 1
        else:
            k += 1
    return out


def with_tempo(style: Style, s_per_quarter: float) -> Style:
    return replace(style, s_per_quarter=s_per_quarter)
