"""A score as notes with their place in the bar, and a LilyPond subset reader.

The reader covers what the Mutopia flute files use (docs/FLUTE_PLAN.md "FL2"): absolute pitches
(``a'``, ``cis''``, ``bes``), durations (omitted = the previous one, dots), rests, ties ``~``,
slurs ``( )``, beams (ignored), ``\\prall``, ``\\trill``, ``\\fermata``, ``\\breathe``, bars
``|``, ``\\time``, ``\\partial``, ``\\repeat volta N { }`` with ``\\alternative { {..} {..} }``,
and skips ``\\clef``, ``\\key``, ``\\bar``. No ``\\relative``, tuplets or chords (refused).

``read_lilypond(text, name)`` returns a ``Movement``: its blocks (plain or repeated, each a list
of ``Event``), ``Movement.unfold(repeats)`` the notes as played with the given repeats taken
(beats from the start, bar numbers, beat in the bar).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from fractions import Fraction

_STEPS = {"c": 0, "d": 2, "e": 4, "f": 5, "g": 7, "a": 9, "b": 11}
_NOTE = re.compile(r"^([a-g])((?:is|es|s)*)([',]*)(!|\?)?(\d+)?(\.*)(.*)$")
_REST = re.compile(r"^r(\d+)?(\.*)(.*)$")
_MARKS = ("prall", "trill", "fermata", "staccato", "accent", "tenuto", "mordent", "turn")


@dataclass
class Event:
    """A note or rest as written (``midi`` None for a rest); ``beats`` in quarter notes."""

    midi: int | None
    beats: Fraction
    tie: bool = False  # tied to the next note
    slur_start: bool = False
    slur_end: bool = False
    marks: frozenset[str] = frozenset()


@dataclass
class Block:
    """A plain stretch (``times`` 1) or a repeat (``times`` N) with its alternatives."""

    events: list[Event]
    times: int = 1
    alternatives: list[list[Event]] = field(default_factory=list)


@dataclass
class Note:
    """A note as played: ``onset`` / ``beats`` in quarters from the movement's start (ties
    merged), ``bar`` (1 = the first full bar; 0 an upbeat), ``beat`` within the bar (quarters),
    ``slurred`` (joined to the note before by a slur: no tongue), ``index`` in the played order,
    ``block`` / ``rep`` which block and which time through."""

    midi: int
    onset: Fraction
    beats: Fraction
    bar: int
    beat: Fraction
    slurred: bool
    marks: frozenset[str]
    index: int = 0
    block: int = 0
    rep: int = 0
    rest_before: Fraction = Fraction(0)  # a rest just before it (quarters)


@dataclass
class Movement:
    name: str
    time_sig: tuple[int, int]
    partial: Fraction  # the upbeat's length (quarters), 0 for none
    blocks: list[Block]

    @property
    def bar_beats(self) -> Fraction:
        n, d = self.time_sig
        return Fraction(4 * n, d)

    def plays(self, repeats: tuple[bool, ...] | None = None) -> list[tuple[int, int, list[Event]]]:
        """(block, rep, events) in played order; ``repeats[k]`` takes repeat block k's repeat
        (default all)."""
        out = []
        r = 0
        for b, blk in enumerate(self.blocks):
            if blk.times == 1:
                out.append((b, 0, blk.events))
                continue
            take = True if repeats is None else repeats[r]
            r += 1
            n = blk.times if take else 1
            for k in range(n):
                tail = []
                if blk.alternatives:
                    alt = blk.alternatives[min(k if take else len(blk.alternatives) - 1,
                                               len(blk.alternatives) - 1)]  # fmt: skip
                    tail = alt
                out.append((b, k, blk.events + tail))
        return out

    @property
    def n_repeats(self) -> int:
        return sum(1 for b in self.blocks if b.times > 1)

    def unfold(self, repeats: tuple[bool, ...] | None = None) -> list[Note]:
        notes: list[Note] = []
        t = Fraction(0)
        pending: Note | None = None
        in_slur = False
        rest = Fraction(0)
        for b, rep, events in self.plays(repeats):
            for e in events:
                if e.midi is None:
                    t += e.beats
                    rest += e.beats
                    pending = None
                    continue
                if pending is not None and pending.midi == e.midi:
                    pending.beats += e.beats
                    pending.marks = pending.marks | e.marks
                else:
                    bar, beat = self.place(t)
                    pending = Note(e.midi, t, e.beats, bar, beat, in_slur and bool(notes),
                                   e.marks, len(notes), b, rep, rest)  # fmt: skip
                    notes.append(pending)
                    rest = Fraction(0)
                if e.slur_start:
                    in_slur = True
                if e.slur_end:
                    in_slur = False
                t += e.beats
                if not e.tie:
                    pending = None
        return notes

    def place(self, t: Fraction) -> tuple[int, Fraction]:
        """(bar, beat in the bar) of a time in quarters from the start."""
        if t < self.partial:
            return 0, self.bar_beats - self.partial + t
        u = t - self.partial
        k = int(u // self.bar_beats)
        return k + 1, u - k * self.bar_beats


def _dur(digits: str | None, dots: str, prev: Fraction) -> Fraction:
    if digits is None:
        return prev
    base = Fraction(4, int(digits))
    out, add = base, base
    for _ in dots:
        add /= 2
        out += add
    return out


def _tokens(text: str) -> list[str]:
    text = re.sub(r"%[^\n]*", "", text)
    text = re.sub(r'"[^"]*"', "", text)
    text = text.replace("{", " { ").replace("}", " } ").replace("|", " | ").replace("~", " ~ ")
    text = re.sub(r"(?<=[\w'.,!?])\(", " ( ", text)
    text = re.sub(r"(?<=[\w'.,!?])\)", " ) ", text)
    return text.split()


def read_lilypond(text: str, name: str = "") -> Movement:
    """One movement's music (the braces' content, without ``\\score``)."""
    toks = _tokens(text)
    i = 0
    prev = Fraction(1)
    time_sig = (4, 4)
    partial = Fraction(0)

    def mark_last(seq: list[Event], **kw) -> None:
        for k in range(len(seq) - 1, -1, -1):
            if seq[k].midi is not None:
                for a, v in kw.items():
                    if a == "marks":
                        seq[k].marks = seq[k].marks | v
                    else:
                        setattr(seq[k], a, v)
                return

    pending_slur = [False]
    blocks: list[Block] = []

    def group(top: bool = False) -> list[Event]:
        """Events up to the matching close brace (the opening one consumed); at the top, up to
        the end, repeats split into blocks."""
        nonlocal i, prev, time_sig, partial
        seq: list[Event] = []
        while i < len(toks):
            tk = toks[i]
            i += 1
            if tk == "}":
                if top:
                    continue
                return seq
            if tk == "{":
                seq += group()
            elif tk in ("|", "[", "]") or tk.startswith("["):
                continue
            elif tk == "~":
                mark_last(seq, tie=True)
            elif tk == "(":
                mark_last(seq, slur_start=True)  # a slur starts on the note it follows
            elif tk == ")":
                mark_last(seq, slur_end=True)
            elif tk == "\\time":
                n, d = toks[i].split("/")
                time_sig = (int(n), int(d))
                i += 1
            elif tk == "\\partial":
                m = re.match(r"(\d+)(\.*)", toks[i])
                partial = _dur(m.group(1), m.group(2), prev)
                i += 1
            elif tk in ("\\clef", "\\bar"):
                i += 1
            elif tk == "\\key":
                i += 2
            elif tk == "\\repeat":
                if not top:
                    raise ValueError("nested \\repeat")
                if seq:
                    blocks.append(Block(seq))
                    seq = []
                times = int(toks[i + 1])
                i += 2
                assert toks[i] == "{"
                i += 1
                body = group()
                alts: list[list[Event]] = []
                if i < len(toks) and toks[i] == "\\alternative":
                    i += 2  # the alternatives' opening brace
                    while toks[i] == "{":
                        i += 1
                        alts.append(group())
                    assert toks[i] == "}"
                    i += 1
                blocks.append(Block(body, times, alts))
            elif tk.startswith("\\"):
                key = tk[1:]
                if key in _MARKS or key == "breathe":
                    mark_last(seq, marks=frozenset({key}))
                elif key in ("relative", "times", "tuplet"):
                    raise ValueError(f"unsupported: {tk}")
            else:
                ev = _event(tk, prev)
                if ev is None:
                    raise ValueError(f"{name}: unreadable token {tk!r}")
                prev = ev[1]
                e = ev[0]
                if pending_slur[0] and e.midi is not None:
                    e.slur_start = True
                    pending_slur[0] = False
                seq.append(e)
        if top and seq:
            blocks.append(Block(seq))
        return seq

    group(top=True)
    return Movement(name, time_sig, partial, blocks)


def _event(tk: str, prev: Fraction) -> tuple[Event, Fraction] | None:
    m = _REST.match(tk)
    if m and not _NOTE.match(tk):
        d = _dur(m.group(1), m.group(2), prev)
        return Event(None, d), d
    m = _NOTE.match(tk)
    if not m:
        return None
    step, acc, octs, _, digits, dots, rest = m.groups()
    midi = 48 + _STEPS[step] + 12 * (octs.count("'") - octs.count(","))
    midi += acc.count("is") - acc.count("es") - (1 if acc == "s" else 0)
    d = _dur(digits, dots, prev)
    marks = frozenset(k for k in _MARKS if f"\\{k}" in rest)
    e = Event(midi, d, tie="~" in rest, marks=marks)
    if "(" in rest:
        e.slur_start = True
    if ")" in rest:
        e.slur_end = True
    return e, d


def lilypond_movements(text: str) -> dict[str, Movement]:
    """The ``name = { ... }`` music definitions of a file, by name."""
    out = {}
    for m in re.finditer(r"^(\w+)\s*=\s*\{", text, re.M):
        start = m.end()
        depth, j = 1, start
        while depth:
            c = text[j]
            depth += c == "{"
            depth -= c == "}"
            j += 1
        out[m.group(1)] = read_lilypond(text[start : j - 1], m.group(1))
    return out


def transposed(notes: list[Note], semitones: int) -> list[Note]:
    return [replace(n, midi=n.midi + semitones) for n in notes]
