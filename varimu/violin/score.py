"""A violin part as notation (docs/VIOLIN_PLAN.md "Repertoire", "Articulations from notation"):
notes with their slurs, dynamics, tempo, rubato and articulation marks -> the player's key
events, strokes and spans (``player.perform``).

A ``Piece``'s ``score`` is ``[(bar, [(pitch, beats, stroke, flags), ...]), ...]``: notes sharing a
``stroke`` number share a bow stroke (a slur). ``flags`` is a string of marks separated by spaces
(the old one-letter flags may also run together: "t", "z", "+"):
- ``t`` tenuto (+0.05 velocity, full length);
- ``z`` pizzicato (the notes between the score's "pizz." and "arco"), ``+`` left-hand pizzicato;
- ``trem`` bowed tremolo, unmeasured (three slashes: as fast as the player strokes,
  ``player.TREMOLO_RATE``); ``trem:N`` measured, N strokes a beat (two slashes on a quarter: 4);
- ``tr`` a trill to the note a whole tone above, ``tr:PITCH`` to that note (the auxiliary; the
  score's accidental), at ``player.TRILL_RATE``; ``tr:PITCH:N`` N notes a beat (a measured trill);
- ``ftrem:PITCH`` a fingered tremolo with PITCH (the two notes alternating by the left hand, a
  third or more apart), unmeasured; ``ftrem:PITCH:N`` measured.
- ``.`` staccato, ``mart`` martelé, ``>`` accent;
- ``harm`` a natural harmonic sounding the written pitch (the player finds the string and node),
  ``aharm`` an artificial harmonic (stopped two octaves under, touched a fourth above);
- ``pont`` sul ponticello, ``tasto`` sul tasto, ``flaut`` flautando (per note: mark each note
  of a "sul pont." passage);
- ``spicc`` spiccato: the bow off the string but for one bounce per note (``player.bounced_bow``);
- ``ric`` ricochet: the notes of one slur are the free bounces of one throw
  (``player.ricochet_bow``).
- ``sul:G`` (``D``, ``A``, ``E``) a string indication: the note on that string (the articulation
  kind ``sul_G``; a bariolage's moving voice on the string under the open one).
- ``port`` a portamento: the note is reached by an expressive slide from the note before (the
  fingering made a shift on one string there if the hand can: ``varimu.violin.fingering``);
  ``noport`` none (a shift there is a plain one). A passage's default is ``Piece.slides``.
A pitch ``"Bb5/Db6"`` (low to high, up to four) is a double stop or chord
(``player.perform(chords=)``: adjacent strings, tuned pure, three or four notes rolled); the
schedule's note carries its top note.
``dynamics`` are (bar, beat, velocity) breakpoints, linear between (hairpins).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

# the marks the player takes as articulation kinds (``player.perform(articulations=)``)
MARK_KINDS = (
    (".", "staccato"),
    ("mart", "martele"),
    (">", "accent"),
    ("harm", "harmonic"),
    ("aharm", "artificial"),
    ("pont", "ponticello"),
    ("tasto", "tasto"),
    ("flaut", "flautando"),
    ("spicc", "spiccato"),
    ("ric", "ricochet"),
)
# An accent's velocity over its note's start, decaying over ACCENT_S (provisional).
ACCENT_VEL = 0.12
ACCENT_S = 0.15
_NAMES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def midi(name: str) -> int:
    pc = _NAMES[name[0]]
    acc = name[1:-1]
    pc += {"#": 1, "b": -1, "": 0, "##": 2, "bb": -2}[acc]
    return 12 * (int(name[-1]) + 1) + pc


def marks(flags: str) -> list[str]:
    """The marks in a note's flags (space-separated; old one-letter flags may run together)."""
    out = []
    for tok in flags.split():
        if all(c in "tz+" for c in tok):
            out.extend(tok)
        else:
            out.append(tok)
    return out


def mark(flags: str, name: str) -> list[str] | None:
    """The arguments of mark ``name`` (``["B5", "4"]`` for ``tr:B5:4``), [] for a bare mark,
    None when the note doesn't have it."""
    for m in marks(flags):
        parts = m.split(":")
        if parts[0] == name:
            return parts[1:]
    return None


@dataclass
class Piece:
    score: list
    dynamics: list
    tempo_bpm: float
    rall: dict = field(default_factory=dict)  # bar -> tempo factor at the bar's end
    phrases: tuple = ()
    rubato: float = 0.0
    swell_vel: float = 0.0
    swell_min_s: float = 0.9
    sections: dict = field(default_factory=dict)
    beats_per_bar: float = 4.0
    trill_start: str = "main"  # "upper": the Baroque trill, from the auxiliary
    # a recording's own timing: {(bar, index in the bar): (onset_s, end_s)} in the recording's
    # seconds (``varimu.violin.align``); where set, a note's start and length are the recording's
    # (shifted so the first timed note starts at ``lead_s``) and tempo, rall. and rubato are not
    # used for it
    timing: dict | None = None
    # a recording's own vibrato: {(bar, index): (rate_hz, half swing cents, rise_s)} and
    # {"default": (...)} for the notes not measured (``player.perform(vibrato_notes=)``)
    vibrato: dict | None = None
    # passages' expressive slides: (first bar, last bar, "on" | "off"): "on" slides at every shift
    # on one string between connected notes a leap apart (``fingering.LEAP_SEMITONES``), "off" at
    # none; a note's ``port`` / ``noport`` mark wins over its passage, a passage over the fingering
    # style's own rule
    slides: tuple = ()


@dataclass
class Schedule:
    events: list
    strokes: list
    notes: list  # (t, end, midi, bar, beat, stroke, flags)
    beats: list  # each note's length in beats
    tremolo: list  # (t0, t1, strokes a second or None)
    trills: list  # (t0, t1, auxiliary midi, notes a second or None, "main" | "upper")
    articulations: list = field(default_factory=list)  # (t0, t1, "staccato" | ...)
    chords: list = field(default_factory=list)  # (t0, t1, (midi, ...) low to high)
    vibrato: list = field(default_factory=list)  # (t0, rate_hz, cents, rise_s, t1) per note
    # per note, its slide mark: True (``port``), False (``noport``, or an "off" passage), "auto" (an
    # "on" passage), None (the fingering style's rule)
    slides: list = field(default_factory=list)


def velocity(piece: Piece, bar: int, beat: float) -> float:
    bpb = piece.beats_per_bar
    pts = [(b + bt / bpb, v) for b, bt, v in piece.dynamics]
    xs, vs = zip(*pts, strict=True)
    return float(np.interp(bar + beat / bpb, xs, vs))


def tempo_arch(piece: Piece, bar: int, beat: float) -> float:
    """The phrase arch's local tempo factor at (bar, beat) (``rubato``; Todd 1992's arch)."""
    for b0, b1 in piece.phrases:
        if b0 <= bar <= b1:
            x = ((bar - b0) * piece.beats_per_bar + beat) / ((b1 - b0 + 1) * piece.beats_per_bar)
            return 1.0 + piece.rubato * (4 * x * (1 - x) - 2 / 3)
    return 1.0


def schedule(piece: Piece, bars: tuple[int, int], lead_s: float = 0.4) -> Schedule:
    from varimu.woodwind.air import Event

    beat_s = 60.0 / piece.tempo_bpm
    bpb = piece.beats_per_bar
    t = lead_s
    timed = piece.timing or {}
    t_first = None
    notes, beats_of, chords, vib = [], [], [], []
    for bar, content in piece.score:
        if not bars[0] <= bar <= bars[1]:
            continue
        beat = 0.0
        for index, (name, beats, stroke, flags) in enumerate(content):
            if (bar, index) in timed:
                on_s, end_s = timed[(bar, index)]
                t_first = on_s if t_first is None else t_first
                t, dur = lead_s + on_s - t_first, end_s - on_s
            else:
                # a rall. slows the bar linearly to its factor
                f0 = 1.0 + (piece.rall.get(bar, 1.0) - 1.0) * beat / bpb
                f1 = 1.0 + (piece.rall.get(bar, 1.0) - 1.0) * (beat + beats) / bpb
                dur = (
                    beats * beat_s / (0.5 * (f0 + f1)) / tempo_arch(piece, bar, beat + 0.5 * beats)
                )
            ms = [midi(x) for x in name.split("/")]
            notes.append((t, t + dur, max(ms), bar, beat, stroke, flags))
            if piece.vibrato:
                v = piece.vibrato.get((bar, index), piece.vibrato.get("default"))
                if v is not None:
                    vib.append((t, *v, t + dur))
            if len(ms) > 1:
                chords.append((t, t + dur, tuple(sorted(ms))))
            beats_of.append(beats)
            t += dur
            beat += beats
    events = []
    chord_of = {c[0]: c[2] for c in chords}
    for i, (a, b, m, bar, beat, _st, flags) in enumerate(notes):
        vel = velocity(piece, bar, beat) + (0.05 if "t" in marks(flags) else 0.0)
        last = i == len(notes) - 1
        for mm in chord_of.get(a, (m,)):  # a chord: every note, the lowest first
            events.append(Event(a, mm, True, min(vel, 1.0)))
            events.append(Event(b + (0.0 if last else 0.01), mm, False))
    strokes = {}
    for a, b, _m, _bar, _beat, st, _f in notes:
        lo, hi = strokes.get(st, (a, b))
        strokes[st] = (min(lo, a), max(hi, b))
    tremolo, trills = [], []
    for (a, b, m, _bar, _beat, _st, flags), beats in zip(notes, beats_of, strict=True):
        per_beat = beats / max(b - a, 1e-9)  # beats a second here
        tm = mark(flags, "trem")
        if tm is not None:
            tremolo.append((a, b, float(tm[0]) * per_beat if tm else None))
        for name, default in (("tr", 2), ("ftrem", None)):
            tr = mark(flags, name)
            if tr is None:
                continue
            aux = midi(tr[0]) if tr else m + default
            rate = float(tr[1]) * per_beat if len(tr) > 1 else None
            trills.append((a, b, aux, rate, piece.trill_start))
    slide_of = []
    for _a, _b, _m, bar, _beat, _st, flags in notes:
        mk = None
        for b0, b1, how in piece.slides:
            if b0 <= bar <= b1:
                mk = {"on": "auto", "off": False}[how]
        if mark(flags, "port") is not None:
            mk = True
        elif mark(flags, "noport") is not None:
            mk = False
        slide_of.append(mk)
    arts = []
    for a, b, *_rest, flags in notes:
        for name, kind in MARK_KINDS:
            if mark(flags, name) is not None:
                arts.append((a, b, kind))
        sul = mark(flags, "sul")
        if sul:
            arts.append((a, b, f"sul_{sul[0]}"))
    return Schedule(
        sorted(events, key=lambda e: (e.t_s, e.on)),
        sorted(strokes.values()),
        notes,
        beats_of,
        tremolo,
        trills,
        arts,
        chords,
        vib,
        slide_of,
    )


def with_marks(piece: Piece, marks: dict) -> Piece:
    """A copy of ``piece`` with ``marks`` added: {(bar, n): "port" | ...}, n the note's place in its
    bar counted from 1 (a slide picked by ear, ``--slide BAR:N``)."""
    import copy

    out = copy.deepcopy(piece)
    for (bar, k), m in marks.items():
        for i, (b, content) in enumerate(out.score):
            if b == bar:
                name, beats, stroke, flags = content[k - 1]
                content[k - 1] = (name, beats, stroke, (flags + " " + m).strip())
                out.score[i] = (b, content)
                break
        else:
            raise ValueError(f"no bar {bar}")
    return out


def dynamic_curve(piece: Piece, notes, n: int, fs: float) -> np.ndarray:
    """A velocity per sample while each note sounds (0 between): the score's dynamics
    (hairpins included) at the note's moving position, its tenuto, and a swell (``swell_vel``)
    over notes of ``swell_min_s`` or longer."""
    bpb = piece.beats_per_bar
    xs, vs = zip(*[(b + bt / bpb, v) for b, bt, v in piece.dynamics], strict=True)
    out = np.zeros(n)
    for i, (a, b, _m, bar, beat, _st, flags) in enumerate(notes):
        x0 = bar + beat / bpb
        x1 = notes[i + 1][3] + notes[i + 1][4] / bpb if i + 1 < len(notes) else x0 + 0.6
        i0, i1 = int(a * fs), min(int(b * fs), n)
        if i1 <= i0:
            continue
        u = (np.arange(i0, i1) / fs - a) / (b - a)
        v = np.interp(x0 + u * (x1 - x0), xs, vs) + (0.05 if "t" in marks(flags) else 0.0)
        if b - a >= piece.swell_min_s:
            v = v + piece.swell_vel * np.sin(np.pi * u)
        if mark(flags, ">") is not None:  # an accent: louder at its start, dying away
            v = v + ACCENT_VEL * np.exp(-(np.arange(i0, i1) / fs - a) / ACCENT_S)
        out[i0:i1] = np.minimum(v, 1.0)
    return out


def pizz_spans(notes) -> tuple[list[tuple[float, float]], list[tuple[float, float]]]:
    """The score's "pizz." ... "arco" (mark "z") and left-hand "+" notes as the player's spans
    (``player.perform(pizz=, lh_pizz=)``): consecutive marked notes merged, each span from its
    first note's start to its last note's end."""

    def spans(flag: str) -> list[tuple[float, float]]:
        out: list[tuple[float, float]] = []
        for a, b, *_rest, flags in notes:
            if flag not in marks(flags):
                continue
            if out and abs(out[-1][1] - a) < 0.02:
                out[-1] = (out[-1][0], b)
            else:
                out.append((a - 0.001, b))
        return out

    return spans("z"), spans("+")
