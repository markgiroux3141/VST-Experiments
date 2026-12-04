"""Mozart's Clarinet Concerto in A, K. 622: passages played on the clarinet
(``varimu/woodwind/clarinet.py``, the measured Yamaha Y250) by its fingers, tongue and breath
(docs/WOODWIND_PLAN.md, "The clarinet"):
- I, bars 57-64: the solo's first theme (p);
- I, bars 134-140: the chalumeau's Alberti figures, then arpeggios across the break;
- II, bars 43-51: the Adagio's descent into the low register and the leaps back up;
- II, bars 92-98: the Adagio's close, a trill on the clarion's top and the cadence below.

    uv run --extra listen python scripts/clarinet_mozart_k622.py [--only TAKE ...]

**The instrument is a Bb clarinet, the part is for clarinet in A: it is played as written**
(the user's call, 2026-11-30: don't force one clarinet to play like the other). Written C5 is
fingered C5, so the fingerings are Mozart's and the music sounds a semitone high (Bb major /
Eb major instead of A major / D major). Transposed down a semitone, as a Bb player reads an A
part (the first renders), the part put easy passages across the Bb's break and squeaked there
(the README's "Diagnosis"). Passages were chosen inside what this clarinet plays: written E3
to A#5 (its written B5 / C6 don't speak yet).

The notes and articulation are read from the solo part "Solo Clarinet in A with articulation"
(worldofclarinet.com; the PDF is in the ignored ``cache/woodwind/sources/``): slurs, staccato
dots, ties, grace notes, trills, triplets and sextuplets as printed. Not printed, chosen as
period practice (provisional: model knowledge of Classical style):
- the tempi: Allegro at quarter = 120, Adagio at quarter = 50, easing into cadences;
- the dynamics (only bar 57's p is printed in these bars): a phrase arc as breath, followed
  through every note, and hairpins on the long notes (``varimu/woodwind/dynamics.py``): messa di
  voce on the held notes (the Adagio's G5 and A5 in bars 50-51 the largest), the phrase ends
  dying away (the Adagio's last F4 to almost nothing), a crescendo into bar 63;
- a trill's upper-note start (bar 92's ends in its printed turn); a grace note short, on the
  beat;
- the lengths: a slur's last note lifted (70 %), staccato 45 %, unmarked 80-88 % in the
  Allegro, 92 % in the Adagio (legato tonguing);
- the slur from bar 92's turn into bar 93's F5 (the turn's slur stops at the barline);
- no vibrato (Classical clarinet playing, and the German / Austrian school today).

Dynamics within a note (2026-12-01): the breath follows each note's dynamic, relative to
where the note started (the clarinet sets no embouchure per dynamic). ``*_flat`` takes hold
every note at the velocity it started with (as before 2026-12-01, without the old messa di
voce), for comparison.

How the articulation becomes physics (``air.perform``): a slurred note's key goes down before
the last one's comes up (the breath carries on, only the fingers move); every other note is
tongued (the tongue stops the reed at the release and lets go TONGUE_DELAY_S after the key),
its key pressed that much early so the attack lands on the beat.

Every note longer than 80 ms is checked by a pitch track of the mouthpiece (in tune within
50 c, else the regime it fell into). Writes reports/woodwind/mozart_k622/ (dry + plate, -20
LUFS, spectrograms; performance_<passage>.json the played notes; check.json; README the guide).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass
from fractions import Fraction
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.invented import common  # noqa: E402
from varimu.woodwind import (  # noqa: E402
    air,
    loudness,  # noqa: E402
    study,
)
from varimu.woodwind import clarinet as cl  # noqa: E402
from varimu.woodwind import dynamics as dy  # noqa: E402

NAME = "mozart_k622"
SOURCE = (
    "Mozart, Clarinet Concerto in A, K. 622, 'Solo Clarinet in A with articulation' "
    "(worldofclarinet.com; cache/woodwind/sources/Mozart_Clarinet_Concerto_Solo_part_"
    "Clarinet_in_A_with_articulation.pdf)"
)
# Written -> concert on the clarinet that plays it: the Bb's major second (an A clarinet's
# minor third, 3, would sound the concerto's pitch; set 3 to hear the Bb transposing, as the
# first renders did).
A_TO_CONCERT = cl.WRITTEN_SHIFT
H = Fraction(1, 2)  # a 32nd, in 16ths
T = Fraction(2, 3)  # a 16th triplet (or a sextuplet 16th), in 16ths

# The score as written for clarinet in A: per bar, (pitch or "r", length in 16ths, marks).
# Pitches carry their accidentals explicitly ("Bb4", "B3" = B natural). Marks: "(" a slur
# starts on the note, ")" it ends, "." staccato, "p" portato (dots under a slur: tongued, the
# tongue's contact PORTATO_TC_S), "~" tied to the next, "g" a short grace note
# (length 0: taken from the next note's time), "tr" a trill with a Nachschlag, "tr0" one
# ending into a written turn; a hairpin through the note (not printed: performance practice,
# ``dynamics.hairpin``): "<NN" a crescendo to velocity NN / 100, ">NN" a diminuendo to it,
# "<>NN" a messa di voce peaking at it.
I_57_64: list[list[tuple]] = [
    # 57 (p)
    [("G5", 8, "<>22"), ("E5", 6, "("), ("F5", 2, ")")],
    # 58
    [("A5", 2, "("), ("G5", 2, ")"), ("F5", 2, "."), ("E5", 2, "."), ("E5", 4, ""), ("r", 4, "")],
    # 59
    [("F5", 4, "("), ("D5", 2, ")"), ("r", 2, ""), ("F5", 4, "("), ("D5", 2, ")"), ("r", 2, "")],
    # 60
    [("C5", 8, "("), ("B4", 4, ")>06"), ("r", 4, "")],
    # 61
    [("C5", 8, "~<>22"), ("C5", 1, ""), ("B4", 1, ""), ("C5", 1, ""), ("B4", 1, ""),
     ("D5", 0, "g("), ("C5", 2, ""), ("B4", 1, ""), ("A4", 1, ")")],
    # 62
    [("G4", 2, "("), ("F5", 2, ")"), ("F5", 8, "(<30"), ("E5", 4, ")")],
    # 63
    [("D5", 1, "("), ("E5", 1, ""), ("F5", 1, ""), ("G5", 1, ""),
     ("G#5", 1, ""), ("A5", 1, ""), ("F5", 1, ""), ("D5", 1, ")"),
     ("C5", 4, ""), ("E5", 2, "("), ("D5", 2, ")")],
    # 64
    [("C5", 4, ">08"), ("r", 4, ""), ("r", 8, "")],
]  # fmt: skip


def _slurred(notes: list[str]) -> list[tuple]:
    """16ths under one slur."""
    return [
        (n, 1, "(" if k == 0 else ")" if k == len(notes) - 1 else "") for k, n in enumerate(notes)
    ]


ALBERTI_A = "G3 D4 B3 D4 A3 D4 C4 D4 A3 D4 B3 D4 F#3 D4 A3 D4".split()
I_134_140: list[list[tuple]] = [
    _slurred(ALBERTI_A),  # 134
    _slurred(ALBERTI_A),  # 135
    _slurred(ALBERTI_A),  # 136
    _slurred("G3 D4 B3 D4 F#3 D4 A3 D4 G3 D4 B3 D4 F#3 D4 A3 D4".split()),  # 137
    sum((_slurred(g.split()) for g in ("G3 B3 D4 G4", "B4 G4 D4 B3") * 2), []),  # 138
    sum((_slurred(g.split()) for g in ("C4 E4 G4 C5", "E5 C5 G4 E4") * 2), []),  # 139
    # 140: unmarked 16ths, then the cadence
    [*((n, 1, "") for n in "D4 G4 B4 D5 G5 D5 B4 G4".split()), ("D4", 4, ">25"), ("r", 4, "")],
]
II_43_51: list[list[tuple]] = [  # 3/4, F major as written (the A clarinet's D major)
    # 43
    [("C5", 6, "<>30"), ("C#5", 2, "("), ("D5", 2, ""), ("G5", 2, ")")],
    # 44
    [("F5", 3, "("), ("G5", H, ""), ("F5", H, ")"), ("E5", 4, ">12"), ("r", 4, "")],
    # 45 (F)
    [("G3", 4, "~<>24"), ("G3", 1, ""), ("A3", H, "("), ("B3", H, ")"), ("C4", 1, ""),
     ("B3", 1, ""),
     ("A3", 1, "("), ("G3", 1, ""), ("F4", 1, ""), ("E4", 1, ")")],
    # 46
    [("C#4", 4, "("), ("D4", 4, ")>08"), ("r", 4, "")],
    # 47
    [("E4", T, "("), ("D4", T, ""), ("C4", T, ""), ("D4", T, ""), ("E4", T, ""), ("F4", T, ")"),
     ("G4", T, "("), ("F4", T, ""), ("E4", T, ""), ("F4", T, ""), ("G4", T, ""), ("A4", T, ")"),
     ("Bb4", 1, ""), ("C5", 1, ""), ("D5", 1, ""), ("E4", 1, "")],
    # 48
    [("G4", 4, "("), ("F4", 4, ")>08"), ("r", 4, "")],
    # 49
    [("F4", 4, "~"), ("F4", H, ""), ("G4", H, "("), ("A4", H, ""), ("G4", H, ""), ("F4", H, ""),
     ("E4", H, ""), ("D4", H, ""), ("C4", H, ")"),
     ("B3", T, ""), ("A3", T, ""), ("G3", T, ""), ("F4", T, ""), ("E4", T, ""), ("D4", T, "")],
    # 50
    [("C4", 2, ""), ("r", 2, ""), ("G5", 8, "<>34")],
    # 51
    [("D4", 2, ""), ("r", 2, ""), ("A5", 8, "<>38")],
]  # fmt: skip
II_92_98: list[list[tuple]] = [
    # 92: G5 trilled (upper A5), its printed turn (two 32nd grace notes) taken from its time
    [("G5", 11, "tr0"), ("F5", H, "("), ("G5", H, "")],
    # 93
    [("F5", 4, ")"), ("r", 4, ""), ("F5", 1, "("), ("E5", 1, ")"),
     ("G5", T, "("), ("F5", T, ""), ("D5", T, ")")],
    # 94
    [("C5", 8, "(<>24"), ("B4", 2, ""), ("Bb4", 2, ")")],
    # 95
    [("A4", 4, ">08"), ("r", 4, ""), ("G3", T, "("), ("Bb3", T, ""), ("A3", T, ""),
     ("G3", T, ""), ("Bb3", T, ""), ("D4", T, ")")],
    # 96
    [("C4", 6, "<>18"), ("C4", 2, "("), ("D4", 2, ""), ("E4", 2, ")")],
    # 97
    [("F4", 4, ""), ("F4", 4, ""), ("F4", 4, "")],
    # 98
    [("F4", 8, ">04"), ("r", 4, "")],
]  # fmt: skip


# II, bars 1-8: the Adagio's theme (as written: F major), two slurred arches, then bars 5-7 as one
# line into the cadence; the tenuto lines on the slurs' last notes read as full length.
II_1_8: list[list[tuple]] = [
    [("C5", 4, "("), ("F5", 6, ""), ("A5", 2, ")")],  # 1
    [("A5", 2, "("), ("G5", 2, ")"), ("F5", 4, ""), ("r", 4, "")],  # 2
    [("C5", 6, "("), ("F5", 2, ""), ("A5", 2, ""), ("C6", 2, ")")],  # 3
    [("C6", 2, "("), ("Bb5", 2, ")"), ("A5", 4, ""), ("r", 4, "")],  # 4
    [("G5", 6, ""), ("C6", 2, "("), ("A5", 2, ""), ("C6", 2, ")")],  # 5
    [("G5", 6, ""), ("C6", 2, "("), ("D5", 2, ""), ("A5", 2, ")")],  # 6
    [("C5", 8, "<>20"), ("E5", 0, "g("), ("D5", 3, ""), ("C5", 1, ")")],  # 7
    [("C5", 4, ">07"), ("r", 4, ""), ("r", 4, "")],  # 8
]  # fmt: skip
# III, bars 0-8: the Rondo's theme (as written: C major, 6/8): repeated detached eighths, slurred
# 16th groups, a staccato eighth, bar 4's portato (dots under a slur: "p"), the leaps to C6.
III_0_8: list[list[tuple]] = [
    [("E5", 1, "("), ("F5", 1, ")")],  # 0 (the upbeat)
    [("G5", 2, ""), ("G5", 2, ""), ("G5", 2, ""), ("A5", 1, "("), ("G5", 1, ""), ("F#5", 1, ""),
     ("G5", 1, ""), ("A5", 1, ""), ("G5", 1, ")")],  # 1
    [("F5", 6, "("), ("E5", 2, ")"), ("r", 2, ""), ("C6", 1, "("), ("B5", 1, ")")],  # 2
    [("A5", 2, ""), ("A5", 2, ""), ("A5", 1, "("), ("G5", 1, ")"), ("F5", 2, "."),
     ("F5", 1, "("), ("E5", 1, ""), ("D5", 1, ""), ("C5", 1, ")")],  # 3
    [("B4", 2, "p"), ("C5", 2, "p"), ("C#5", 2, "p"), ("D5", 2, ""), ("r", 2, ""),
     ("E5", 1, "("), ("F5", 1, ")")],  # 4
    [("G5", 2, ""), ("G5", 2, ""), ("G5", 2, ""), ("A5", 1, "("), ("G5", 1, ""), ("F#5", 1, ""),
     ("G5", 1, ""), ("A5", 1, ""), ("G5", 1, ")")],  # 5
    [("B5", 6, "("), ("C6", 2, ")"), ("r", 2, ""), ("C6", 1, ""), ("B5", 1, "")],  # 6
    [("A5", 1, "("), ("G5", 1, ")"), ("F5", 1, ""), ("E5", 1, ""), ("D5", 1, ""), ("C5", 1, ""),
     ("B4", 1, "("), ("C5", 1, ")"), ("D5", 1, ""), ("E5", 1, ""), ("F5", 1, ""),
     ("B4", 1, "")],  # 7
    [("C5", 4, "("), ("E5", 2, ")"), ("C5", 4, ">16"), ("r", 2, "")],  # 8
]  # fmt: skip


@dataclass(frozen=True)
class Passage:
    first_bar: int
    bars: list[list[tuple]]
    tempo: dict[int, float]  # quarter notes per minute per bar
    arc: dict[int, tuple[float, float]]  # velocity at the bar's start and end
    detached_long: float = 0.88  # unmarked quarters and longer
    detached_short: float = 0.80  # unmarked 16ths and 8ths
    trill_note_s: tuple[float, float] = (0.075, 0.058)  # from this, accelerating to this


ALLEGRO, ADAGIO = 120, 50
RONDO = 150  # the Rondo's dotted quarter = 100 (provisional: model knowledge, common practice)
# Velocity -> breath (``loudness.clarinet_gamma``): the tone fit matched the Iowa clarinet's mf
# at ~0.25 and ff at ~0.85 (docs/WOODWIND_PLAN.md "Tone"); below mf, since 2026-12-01, levels
# linear in dB down to pp at 0 (~11 dB under mf, "Loudness"). Here p ~0.12 (~6 dB under mf),
# mp ~0.2, mf ~0.28, a crescendo to ~0.4.
PASSAGES = {
    "I_b57-64": Passage(
        57, I_57_64, {b: ALLEGRO for b in range(57, 64)} | {64: 114},
        {57: (0.12, 0.16), 58: (0.18, 0.12), 59: (0.12, 0.15), 60: (0.16, 0.10),
         61: (0.10, 0.16), 62: (0.18, 0.22), 63: (0.18, 0.24), 64: (0.14, 0.14)},
    ),
    "I_b134-140": Passage(
        134, I_134_140, {b: ALLEGRO for b in range(134, 140)} | {140: 116},
        {134: (0.24, 0.26), 135: (0.26, 0.28), 136: (0.26, 0.28), 137: (0.28, 0.30),
         138: (0.30, 0.36), 139: (0.36, 0.42), 140: (0.42, 0.34)},
    ),
    "II_b43-51": Passage(
        43, II_43_51, {b: ADAGIO for b in range(43, 50)} | {50: 48, 51: 46},
        {43: (0.16, 0.20), 44: (0.20, 0.14), 45: (0.12, 0.16), 46: (0.16, 0.12),
         47: (0.14, 0.22), 48: (0.20, 0.14), 49: (0.14, 0.20), 50: (0.16, 0.16),
         51: (0.18, 0.18)},
        detached_long=0.92, detached_short=0.92,
    ),
    "II_b1-8": Passage(
        1, II_1_8, {b: ADAGIO for b in range(1, 7)} | {7: 47, 8: 44},
        {1: (0.12, 0.17), 2: (0.16, 0.11), 3: (0.12, 0.19), 4: (0.18, 0.11),
         5: (0.14, 0.20), 6: (0.19, 0.16), 7: (0.16, 0.11), 8: (0.10, 0.09)},
        detached_long=0.92, detached_short=0.92,
    ),
    "III_b0-8": Passage(
        0, III_0_8, {b: RONDO for b in range(0, 8)} | {8: 140},
        {0: (0.22, 0.22), 1: (0.22, 0.26), 2: (0.26, 0.20), 3: (0.22, 0.26), 4: (0.26, 0.22),
         5: (0.24, 0.30), 6: (0.32, 0.26), 7: (0.28, 0.24), 8: (0.24, 0.18)},
    ),
    "II_b92-98": Passage(
        92, II_92_98, {b: ADAGIO for b in range(92, 96)} | {96: 48, 97: 45, 98: 40},
        {92: (0.22, 0.18), 93: (0.20, 0.16), 94: (0.16, 0.14), 95: (0.14, 0.12),
         96: (0.12, 0.12), 97: (0.12, 0.10), 98: (0.10, 0.10)},
        detached_long=0.92, detached_short=0.92, trill_note_s=(0.12, 0.075),
    ),
}  # fmt: skip
# Ending notes (2026-12-03, the user: "the notes cut off abruptly, noticeable in slow passages"):
# ``--release breath`` ends a note by the breath (``clarinet.breath_release``, Pamies-Vila et al.
# 2018's technique II, which players used at slow tempi) where an audible silence follows it in a
# slow passage (quarter <= 60): a silence of at least BREATH_GAP_S before the next note (their
# technique II's T_sil 196 (91) ms, less half a deviation): before a rest, after a slur's lifted
# last note, at the passage's end; a detached note's short legato-tongued gap keeps the tongue.
RELEASE = "tongue"
BREATH_GAP_S = 0.15
# Subtle swells (``--swells``; performance practice, not printed: a messa di voce on the long
# notes, the phrase's last note fading into its rest), as (bar, index in the bar) -> hairpin,
# joined to the note's own marks.
SWELLS = False
EXTRA_SWELLS = {
    "II_b1-8": {
        (1, 1): "<>19", (2, 2): ">10", (3, 0): "<>18", (4, 2): ">10", (5, 0): "<>22",
        (6, 0): "<>21",
    },
}  # fmt: skip
SLUR_LAST = 0.70
STACCATO = 0.45
# Portato: the tongue on the reed this long between the notes (Pamies-Vila, Hofmann &
# Chatziioannou 2018, Front. Psychol. 9:617, Table 1: T_c 37 (14) ms at every tempo and dynamic):
# the key is released T_c - air.TONGUE_DELAY_S before the next note.
PORTATO_TC_S = 0.037
GRACE_S = 0.07
TRILL_START_S = 0.11
NACHSCHLAG_S = 0.065
LETTERS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def written_a(name: str) -> int:
    """A written-for-A note name ("Bb4", "F#3") -> its written MIDI number."""
    acc = name[1:-1]
    return 12 * (int(name[-1]) + 1) + LETTERS[name[0]] + acc.count("#") - acc.count("b")


def concert(name: str) -> int:
    return written_a(name) - A_TO_CONCERT


@dataclass
class Played:
    t_s: float
    dur_s: float
    midi: int  # concert
    vel: float
    slurred_in: bool
    bar: int = 0
    written: str = ""  # as written for clarinet in A
    marks: str = ""  # the score's marks on the note (its hairpin)


def perform(key: str) -> list[Played]:
    """A passage as played notes: times from the tempo map, lengths from the articulation,
    grace notes and trills written out (scripts/oboe_mozart_k314.py's reading of a part)."""
    ps = PASSAGES[key]
    out: list[Played] = []
    t = 0.3
    in_slur = False
    after_trill = False
    tie_from: Played | None = None
    grace = None
    for bi, bar in enumerate(ps.bars):
        b = ps.first_bar + bi
        s16 = 60.0 / ps.tempo[b] / 4
        length = sum(Fraction(n) for _, n, _ in bar)
        pos = Fraction(0)
        v0, v1 = ps.arc[b]
        for idx, (pitch, n16, marks) in enumerate(bar):
            if SWELLS:
                marks += EXTRA_SWELLS.get(key, {}).get((b, idx), "")
            vel = v0 + (v1 - v0) * float(pos / length)
            starts, ends = "(" in marks, ")" in marks
            staccato = "." in marks
            portato = "p" in marks
            slurred_in = not portato and (
                in_slur or tie_from is not None or (after_trill and not staccato)
            )
            if starts:
                in_slur = True
            if pitch == "r":
                t += float(n16) * s16
                pos += n16
                continue
            m = concert(pitch)
            if "g" in marks:
                grace = (m, vel, slurred_in, pitch)
                in_slur = True
                continue
            value = float(n16) * s16
            if tie_from is not None:
                tie_from.dur_s += value * (1.0 if "~" in marks else ps.detached_short)
                tie_from = None if "~" not in marks else tie_from
                t += value
                pos += n16
                continue
            after_trill = False
            if "tr" in marks:
                out += trill(t, value, m, vel, slurred_in, "tr0" not in marks, b, pitch, ps)
                after_trill = True
            else:
                if portato:
                    frac = max(1.0 - (PORTATO_TC_S - air.TONGUE_DELAY_S) / value, 0.5)
                elif "~" in marks or (in_slur and not ends):
                    frac = 1.0
                elif in_slur and ends:
                    frac = SLUR_LAST
                elif staccato:
                    frac = STACCATO
                else:
                    frac = ps.detached_long if n16 >= 4 else ps.detached_short
                if grace is not None:
                    gm, gv, gs, gname = grace
                    out.append(Played(t, GRACE_S, gm, gv, gs, b, gname))
                    dur = max(value * frac - GRACE_S, 0.5 * (value - GRACE_S))
                    p = Played(t + GRACE_S, dur, m, vel, True, b, pitch, marks)
                    grace = None
                else:
                    accent = 0.03 if starts else 0.0
                    p = Played(t, value * frac, m, vel + accent, slurred_in, b, pitch, marks)
                out.append(p)
                if "~" in marks:
                    tie_from = p
            if ends:
                in_slur = False
            t += value
            pos += n16
    return out


def trill(
    t: float, value: float, m: int, vel: float, slurred_in: bool, nachschlag: bool,
    bar: int, pitch: str, ps: Passage,
) -> list[Played]:  # fmt: skip
    """The upper note first (held TRILL_START_S), then main and upper alternating,
    accelerating, ending on the main note; a Nachschlag unless the part writes its turn.
    The upper note a whole tone up (bar 92's G5-A5 in F major)."""
    up, down = m + 2, m - 2
    a_up = cl.name_of(written_a(pitch) + 2)
    end = t + value - (2 * NACHSCHLAG_S if nachschlag else 0.0)
    s0 = t + TRILL_START_S
    ds, s = [], s0
    while True:
        d = ps.trill_note_s[0] + (ps.trill_note_s[1] - ps.trill_note_s[0]) * (s - t) / value
        if s + d > end:
            break
        ds.append(d)
        s += d
    if len(ds) % 2 == 0 and ds:
        ds.pop()
    scale = (end - s0) / sum(ds)
    notes = [Played(t, TRILL_START_S, up, vel, slurred_in, bar, a_up)]
    s = s0
    for k, d in enumerate(ds):
        main = k % 2 == 0
        notes.append(
            Played(s, d * scale, m if main else up, vel, True, bar, pitch if main else a_up)
        )
        s += d * scale
    if nachschlag:
        notes.append(Played(end, NACHSCHLAG_S, down, vel, True, bar, ""))
        notes.append(Played(end + NACHSCHLAG_S, NACHSCHLAG_S, m, vel, True, bar, pitch))
    return notes


def events(played: list[Played]) -> list[air.Event]:
    """Keys from the played notes: a slurred note overlaps the one before by 10 ms; a
    tongued note's key goes down TONGUE_DELAY_S early (never before the last release)."""
    ev: list[air.Event] = []
    last_off = 0.0
    for k, p in enumerate(played):
        nxt = played[k + 1] if k + 1 < len(played) else None
        on = p.t_s if p.slurred_in else max(p.t_s - air.TONGUE_DELAY_S, last_off + 1e-3)
        off = p.t_s + p.dur_s
        if nxt is not None and nxt.slurred_in:
            off = nxt.t_s + 0.01
        ev += [air.Event(on, p.midi, True, p.vel), air.Event(off, p.midi, False)]
        last_off = off
    return ev


def bar_arc(key: str) -> list[tuple[float, float, float, float]]:
    """The phrase arc in time: (start, end, v_start, v_end) per bar (``perform``'s clock)."""
    ps = PASSAGES[key]
    out, t = [], 0.3
    for bi, bar in enumerate(ps.bars):
        b = ps.first_bar + bi
        dur = float(sum(Fraction(n) for _, n, _ in bar)) * 60.0 / ps.tempo[b] / 4
        out.append((t, t + dur, *ps.arc[b]))
        t += dur
    return out


def with_dynamics(ctl: air.Controls, played: list[Played], key: str, mode: str) -> air.Controls:
    """The breath following each note's dynamic (the arc through it, its hairpin); ``mode``
    "flat": none (each note at the velocity it started with)."""
    if mode == "flat":
        return ctl
    arc = dy.arc_knots(bar_arc(key))
    shapes = [dy.curve(p.t_s, p.t_s + p.dur_s, p.midi, p.vel, arc, p.marks) for p in played]
    # the breath law the clarinet plays by (these swells were on the old "level" law until the
    # third session of 2026-12-03; the clarinet's law has been "players" since that morning)
    law = loudness.clarinet_gamma if CLARINET == "before" else loudness.clarinet_players_gamma
    return dy.apply(ctl, shapes, law, None, air.LEGATO_BREATH_S)


def check(played: list[Played], mouthpiece: np.ndarray) -> list[dict]:
    """Each note longer than 80 ms: the median YIN pitch over its middle half (at 48 kHz),
    against its concert pitch. 'ok' within 50 c, 'twelfth' near 3 f0, 'octave' near 2 f0
    or f0 / 2, 'silent' under 5 % of the passage's median level, 'unpitched', else 'wrong'."""
    x = signal.resample_poly(mouthpiece, 1, 2)
    fs = air.FS_SIM / 2
    levels, rows = [], []
    for p in played:
        if p.dur_s < 0.08:
            continue
        i0, i1 = int((p.t_s + 0.25 * p.dur_s) * fs), int((p.t_s + 0.75 * p.dur_s) * fs)
        seg = x[i0 : max(i1, i0 + int(0.045 * fs))]
        _, f0, rms = air.yin_track(seg, fs, fmin=110, fmax=2700, frame_s=0.02, hop_s=0.005)
        f = float(np.nanmedian(f0)) if np.any(np.isfinite(f0)) else float("nan")
        lvl = float(np.sqrt(np.mean(seg * seg)))
        levels.append(lvl)
        rows.append({"bar": p.bar, "t_s": round(p.t_s, 3), "written_a": p.written,
                     "fingered_bb": cl.name_of(p.midi + cl.WRITTEN_SHIFT),
                     "concert": cl.name_of(p.midi), "hz": round(f, 1), "level": lvl})  # fmt: skip
    med = float(np.median(levels)) if levels else 1.0
    for r, p_ in zip(rows, [p for p in played if p.dur_s >= 0.08], strict=True):
        f, ref = r["hz"], air.hz(p_.midi)
        if r.pop("level") < 0.05 * med:
            r["result"] = "silent"
            continue
        if not np.isfinite(f):
            r["result"] = "unpitched"
            continue
        c = 1200 * math.log2(f / ref)
        r["cents"] = round(c, 1)
        near = {"ok": 0, "octave up": 1200, "octave down": -1200, "twelfth": 1902}
        r["result"] = next((k for k, v in near.items() if abs(c - v) < 50), "wrong")
    return rows


# "now" (the clarinet) or "before": this morning's (2026-12-03), before the roll, Dalmont's
# embouchure and the players' pascals (the 4 kPa reed, the "level" law), to hear the progress.
CLARINET = "now"


def use_clarinet(which: str) -> None:
    global CLARINET
    CLARINET = which
    if which == "before":
        cl.use_embouchure(4000.0, 0.4e-3, 12e-3, roll=False)
    else:
        cl.use_embouchure()


def breath_ends(played: list[Played], key: str) -> list[float] | str:
    """The key releases the breath ends (``RELEASE`` "breath", above), else "tongue"."""
    if RELEASE != "breath" or PASSAGES[key].tempo[PASSAGES[key].first_bar] > 60:
        return "tongue"
    ends = []
    for k, p in enumerate(played):
        nxt = played[k + 1] if k + 1 < len(played) else None
        if nxt is not None and nxt.slurred_in:
            continue  # slurred on: no silence after it
        off = p.t_s + p.dur_s  # its key's release (``events``)
        next_key = math.inf if nxt is None else nxt.t_s - air.TONGUE_DELAY_S
        if next_key - off >= BREATH_GAP_S:
            ends.append(off)
    return ends


def _render(args):
    global RELEASE, SWELLS
    take, seed, key, mode, which, RELEASE, SWELLS = args
    use_clarinet(which)
    geo = cl.tune(verbose=False)
    played = perform(key)
    missing = sorted({p.written for p in played if cl.fingering(p.midi) is None})
    if missing:
        raise ValueError(f"{key}: no fingering for written-for-A {missing}")
    ev = events(played)
    seconds = max(e.t_s for e in ev) + 0.6
    law = "level" if which == "before" else "players"
    rel = breath_ends(played, key)
    ctl = cl.perform(ev, seconds, seed=seed, law=law, releases=rel)
    ctl = with_dynamics(ctl, played, key, mode)
    out = cl.simulate(geo, ctl)
    from varimu.woodwind import audit  # the whole-note audit (breaks, wobble), not pitch alone

    notes = [(p.midi, p.t_s, p.t_s + p.dur_s) for p in played if p.dur_s > 0.08]
    summary = audit.summary(audit.audit(out["radiated"], air.FS_SIM, notes))
    rows = check(played, out["mouthpiece"])
    return take, key, study.to48(out["radiated"]), rows, seconds, summary


def _score(key: str) -> list[dict]:
    return [
        {"t_s": round(p.t_s, 4), "dur_s": round(p.dur_s, 4), "written_a": p.written,
         "fingered_bb": cl.name_of(p.midi + cl.WRITTEN_SHIFT), "concert": cl.name_of(p.midi),
         "vel": round(p.vel, 3), "slurred_in": p.slurred_in, "bar": p.bar,
         **({"marks": p.marks} if dy.hairpin(p.marks) else {})}
        for p in perform(key)
    ]  # fmt: skip


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--clarinet", default="now", choices=("now", "before"))
    ap.add_argument("--release", default="tongue", choices=("tongue", "breath"))
    ap.add_argument("--swells", action="store_true")
    args = ap.parse_args()
    use_clarinet(args.clarinet)
    cl.tune()  # once, before the workers (cached by the sources)
    tag = "" if args.clarinet == "now" else f"_{args.clarinet}"
    tag += ("_taper" if args.release == "breath" else "") + ("_swells" if args.swells else "")
    style = (args.release, args.swells)
    jobs = [
        (
            f"k622_{key}{'_take2' if seed == 2 else ''}{tag}",
            seed,
            key,
            "breath",
            args.clarinet,
            *style,
        )
        for key in PASSAGES
        for seed in (1, 2)
    ]
    jobs += [  # what the dynamics within notes add
        (f"k622_{key}_flat{tag}", 1, key, "flat", args.clarinet, *style)
        for key in ("I_b57-64", "II_b43-51", "II_b92-98")
    ]
    if args.only:
        jobs = [j for j in jobs if j[0] in args.only]
    with Pool(max(1, min(11, len(jobs)))) as p:
        res = p.map(_render, jobs)
    out = study.ROOT / NAME
    old = out / "check.json"
    checks = json.loads(old.read_text()) if old.exists() else {}
    takes = []
    audits_path = out / "audit.json"
    audits = json.loads(audits_path.read_text()) if audits_path.exists() else {}
    for take, _key, y, rows, seconds, summary in res:
        audits[take] = summary
        takes.append(common.finish(NAME, take, y, root=study.ROOT))
        checks[take] = rows
        bad = [r for r in rows if r["result"] != "ok"]
        print(f"{take}: {seconds:.1f} s, {len(rows) - len(bad)} of {len(rows)} in tune; audit "
              f"{summary['notes_faulted']} of {summary['audited']} faulted",
              flush=True)  # fmt: skip
        for r in bad:
            print(f"   bar {r['bar']} {r['written_a']} (Bb {r['fingered_bb']}): {r['result']}"
                  f" {r.get('cents', '')}", flush=True)  # fmt: skip
    (out / "check.json").write_text(json.dumps(checks, indent=1))
    audits_path.write_text(json.dumps(audits, indent=1))
    for key in PASSAGES:
        (out / f"performance_{key}.json").write_text(
            json.dumps({"source": SOURCE, "instrument": "clarinet.py (Bb), the A part "
                        "as written (a semitone high)", "passage": key, "notes": _score(key)},
                       indent=1)
        )  # fmt: skip
    print(f"done -> {out}", flush=True)


if __name__ == "__main__":
    main()
