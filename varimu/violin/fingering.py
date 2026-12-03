"""VN5c, the player's own fingering (docs/VIOLIN_PLAN.md "Fingering and slides"): where a violinist
plays each note of a phrase, chosen over the whole phrase rather than note by note.

``player.choose`` keeps the hand where it is and takes the lowest string that has the note: a
beginner's rule. A violinist plans a phrase: stays on one string through a figure (shifting rather
than crossing), avoids open strings where the note should sing, plays high on a lower string for
its colour, and shifts where the shift costs least (on an open string, in a rest, at a bow change).
The plan here is a Viterbi path over each note's places (string, hand position, finger:
``player.finger_of``) under costs per note and per change (``Style``). The costs' weights are
fitted to the CNSM soloist's strings, read note by note from his motion capture
(``scripts/violin_fingering.py cnsm``): fitted on his Tchaikovsky, tested on his Bach Allemanda.
Computational fingering of this kind (a cost per transition, a shortest path) follows Sayegh 1989
(guitar, "Fingering for string instruments with the optimum path paradigm", Computer Music Journal
13(3)) and Maezawa et al. 2012 / Nagata et al. 2014 (violin, an HMM over string, position and
finger); their cost tables aren't used (not read: provisional), the weights here are the soloist's.

``plan(notes, style)`` -> one ``player.Place`` per note (None for a chord, a harmonic: the player's
own logic places those).

Expressive slides (docs/VIOLIN_PLAN.md "Slides from the score"): a style with ``"slides": true``
slides at its plan's shifts on one string between connected notes a leap apart; the score's ``port``
/ ``noport`` marks and its passages (``score.Piece.slides``) say per note where a slide may go
(``wants_slide``). A ``port`` note is reached by a shift on one string if the hand can: the planner
pays ``FORCE_SLIDE`` for any other way there, and the note-by-note fingering is repaired around it
(``greedy``).
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import numpy as np

from .player import OPEN_MIDI, Place, finger_of, trill_finger

ROOT = Path(__file__).resolve().parents[2]
STYLES_PATH = ROOT / "config" / "violin" / "fingering.json"
MAX_BASE = 16  # the highest hand position considered (the first finger 17 semitones up)
REST_S = 0.05  # a gap longer than this between notes is a rest (the hand is free)
LEAP_SEMITONES = (
    3  # a leap: a third or more (Elman's slides are all a third or more: "Elman's slides")
)
# the planner's cost of reaching a ``port`` note any way but by a shift on one string (a constraint:
# it outweighs every other cost of a phrase)
FORCE_SLIDE = 1e3
# a ``port`` note's slide: the cost per semitone the hand's travel falls short of (or passes) the
# interval, so a marked slide glides most of the way (a finger sliding one position for a fourth
# is hardly heard); provisional: model knowledge (a portamento's finger travels the interval or
# near it, Flesch's B- and L-portamento; Elman's slides read 25-75 % of the whole interval in
# 69-93 ms, docs/VIOLIN_PLAN.md "Elman's slides")
PORT_TRAVEL = 0.3
# a repair's hand positions stay at or under this (above it only when no lower place slides): the
# note-by-note player keeps the hand where a repair leaves it, taking the lowest string with each
# note, so a repair in 14th position ran the Air's bars 12-16 up the D string (session 23);
# provisional: the planned fingerings of the Méditation and the Air reach 8
REPAIR_MAX_BASE = 10
# ``--slides``: "style" (the fingering style's rule, the score's marks and passages), "all" (a slide
# at every shift on one string between connected notes a leap apart, unless marked ``noport``: to
# hear every candidate), "none" (no slide anywhere, the marks' too)
SLIDE_MODES = ("style", "all", "none")


@dataclass(frozen=True)
class Style:
    """The costs a fingering pays (dimensionless; only their ratios matter). Defaults provisional
    (model knowledge: pedagogy's order of preference, Galamian 1962 / Flesch 1924 as commonly
    taught, not read), replaced by a fitted style from ``config/violin/fingering.json``."""

    shift: float = 1.0  # a change of hand position
    shift_dist: float = 0.1  # per semitone the hand moves
    shift_free: float = 0.25  # the shift's cost when the hand is free (an open string, a rest)
    cross: float = 0.5  # per string the bow crosses
    cross_slur: float = 0.0  # extra per string crossed inside a slur
    pos: float = 0.05  # per semitone of hand position above first, per note
    open: float = 0.3  # an open string (no vibrato, a different colour)
    open_long: float = 0.0  # per second of an open note
    ext: float = 0.1  # the low first finger (stretched back off the hand's frame)
    thin: float = (
        0.0  # per string above the G, per second of the note (a long note's warmer string)
    )
    # a shift on one string at a leap of LEAP_SEMITONES or more between connected notes (no rest): a
    # romantic player's preference for taking a leap by a slide rather than a crossing (negative: a
    # bonus; Elman's style, fitted to his slides)
    leap_slide: float = 0.0


def styles() -> dict:
    if not STYLES_PATH.exists():
        return {}
    return json.loads(STYLES_PATH.read_bytes())


def style(name: str | None) -> Style:
    """A named style from ``config/violin/fingering.json`` (``"default"`` its default), or the
    provisional defaults when there is none."""
    st = styles()
    if name is None:
        name = st.get("default")
    if not name:
        return Style()
    return replace(Style(), **st[name]["weights"])


@dataclass(frozen=True)
class Note:
    midi: int
    t0: float
    t1: float
    stroke: int | None = None  # notes sharing a stroke share a bow (a slur)
    only: int | None = None  # the score's string (``sul:G``)
    aux: int | None = None  # a trill's auxiliary (it needs a finger above on the same string)
    free: bool = False  # placed by the player's own logic (a chord, a harmonic)
    # the score's slide mark (``score.Schedule.slides``): True ``port``, False ``noport`` / an "off"
    # passage, "auto" an "on" passage, None the style's rule
    slide: bool | str | None = None


def candidates(n: Note) -> list[Place]:
    """Every place a single note can be played (open strings once per hand position: the hand may
    be anywhere while an open string sounds)."""
    out = []
    for s in range(4) if n.only is None else (n.only,):
        d = n.midi - OPEN_MIDI[s]
        if d < 0:
            continue
        for b in range(1, MAX_BASE + 1):
            if d == 0:
                out.append(Place(s, 0, 0, b))
                continue
            f = finger_of(d, b)
            if f is None:
                continue
            p = Place(s, f, d, b)
            if n.aux is not None and trill_finger(p, n.aux) is None:
                continue
            out.append(p)
    return out


def note_cost(p: Place, n: Note, st: Style) -> float:
    c = st.pos * (p.position - 1) + st.thin * p.string * (n.t1 - n.t0)
    if p.finger == 0:
        c += st.open + st.open_long * (n.t1 - n.t0)
    else:
        if p.offset - p.position == 0:  # the low first finger, stretched back off the frame
            c += st.ext
    return c


def move_cost(q: Place, p: Place, prev: Note, n: Note, st: Style) -> float:
    c = 0.0
    if q.position != p.position:
        k = st.shift + st.shift_dist * abs(p.position - q.position)
        free = q.finger == 0 or n.t0 - prev.t1 > REST_S
        c += k * (st.shift_free if free else 1.0)
    ds = abs(p.string - q.string)
    if ds:
        slur = n.stroke is not None and n.stroke == prev.stroke
        c += ds * (st.cross + (st.cross_slur if slur else 0.0))
    if is_slide(q, p, prev, n) and st.leap_slide:
        c += st.leap_slide
    return c


def can_slide(q: Place, p: Place, prev: Note, n: Note) -> bool:
    """A shift on one string between connected stopped notes, the hand moving the interval's way:
    where a slide can be heard (a shift against the interval glides away from the note before the
    new finger falls; none of the planned styles' slides did, session 23)."""
    return (
        q.string == p.string
        and (p.position - q.position) * (n.midi - prev.midi) > 0
        and q.finger > 0
        and p.finger > 0
        and n.t0 - prev.t1 <= REST_S
    )


def is_slide(q: Place, p: Place, prev: Note, n: Note) -> bool:
    """A shift on one string between connected stopped notes a leap apart (``leap_slide``)."""
    return can_slide(q, p, prev, n) and abs(n.midi - prev.midi) >= LEAP_SEMITONES


def wants_slide(
    q: Place | None, p: Place | None, prev: Note, n: Note, auto: bool, mode: str = "style"
) -> bool:
    """Whether the change prev -> n is played as an expressive slide: ``mode`` "none" never; a
    ``noport`` note (or an "off" passage) never; a ``port`` note wherever the hand shifts on one
    string (any interval); otherwise at a leap (``is_slide``) in an "on" passage, in mode "all", or
    when the style slides (``auto``)."""
    if mode == "none" or q is None or p is None or n.slide is False or prev.free or n.free:
        return False
    if n.slide is True:
        return can_slide(q, p, prev, n)
    if n.slide == "auto" or mode == "all" or auto:
        return is_slide(q, p, prev, n)
    return False


def plan(
    notes: list[Note], st: Style | None = None, start: Place | None = None
) -> list[Place | None]:
    """The cheapest fingering of ``notes`` (a Viterbi path). A ``free`` note (a chord, a harmonic)
    breaks the path: the notes either side are planned apart. ``start``: the hand before the first
    note (none: anywhere)."""
    st = st or Style()
    out: list[Place | None] = [None] * len(notes)
    seg: list[int] = []
    for i, n in enumerate(notes + [None]):
        if n is None or n.free:
            if seg:
                for j, p in zip(seg, _viterbi([notes[j] for j in seg], st, start), strict=True):
                    out[j] = p
            seg = []
        else:
            seg.append(i)
    return out


def _arrays(ps: list[Place]):
    return (
        np.array([p.string for p in ps]),
        np.array([p.finger for p in ps]),
        np.array([p.offset for p in ps]),
        np.array([p.position for p in ps]),
    )


def _note_costs(ps, arr, n: Note, st: Style) -> np.ndarray:
    s, f, off, b = arr
    c = st.pos * (b - 1) + st.thin * s * (n.t1 - n.t0)
    c = c + np.where(f == 0, st.open + st.open_long * (n.t1 - n.t0), 0.0)
    return c + np.where((f > 0) & (off - b == 0), st.ext, 0.0)


def _move_costs(qa, pa, prev: Note, n: Note, st: Style) -> np.ndarray:
    """[i_prev, i_new] the change's cost (``move_cost`` vectorized)."""
    qs, qf, _qo, qb = qa
    ps, _pf, _po, pb = pa
    db = np.abs(pb[None, :] - qb[:, None])
    rest = n.t0 - prev.t1 > REST_S
    free = (qf == 0)[:, None] | rest
    shift = np.where(
        db > 0, (st.shift + st.shift_dist * db) * np.where(free, st.shift_free, 1.0), 0.0
    )
    slur = n.stroke is not None and n.stroke == prev.stroke
    ds = np.abs(ps[None, :] - qs[:, None])
    out = shift + ds * (st.cross + (st.cross_slur if slur else 0.0))
    if n.slide is True and not rest:  # a ``port`` note: reached by a shift on one string
        iv = n.midi - prev.midi
        dpos = pb[None, :] - qb[:, None]
        slide = (dpos * iv > 0) & (ds == 0) & (qf > 0)[:, None] & (pa[1] > 0)[None, :]
        out = out + np.where(slide, PORT_TRAVEL * np.abs(iv - dpos), FORCE_SLIDE)
    if st.leap_slide and not rest and abs(n.midi - prev.midi) >= LEAP_SEMITONES:
        _pf = pa[1]
        slide = (db > 0) & (ds == 0) & (qf > 0)[:, None] & (_pf > 0)[None, :]
        out = out + np.where(slide, st.leap_slide, 0.0)
    return out


def _viterbi(notes: list[Note], st: Style, start: Place | None) -> list[Place]:
    cand = [candidates(n) for n in notes]
    for i, c in enumerate(cand):
        if not c:
            raise ValueError(f"note {i} (midi {notes[i].midi}) has no place")
    arrs = [_arrays(c) for c in cand]
    cost = _note_costs(cand[0], arrs[0], notes[0], st)
    if start is not None:
        cost = cost + _move_costs(_arrays([start]), arrs[0], notes[0], notes[0], st)[0]
    back = []
    for i in range(1, len(notes)):
        tot = cost[:, None] + _move_costs(arrs[i - 1], arrs[i], notes[i - 1], notes[i], st)
        k = np.argmin(tot, axis=0)
        back.append(k)
        cost = tot[k, np.arange(tot.shape[1])] + _note_costs(cand[i], arrs[i], notes[i], st)
    k = int(np.argmin(cost))
    path = [k]
    for bk in reversed(back):
        k = int(bk[k])
        path.append(k)
    path.reverse()
    return [cand[i][k] for i, k in enumerate(path)]


def schedule_notes(sch) -> list[Note]:
    """A ``score.Schedule``'s notes as the planner's (``sul:X`` marks, trills, chords and harmonics
    as the player reads them)."""
    from .score import mark

    trill_at = {round(a, 6): aux for a, _b, aux, *_ in sch.trills}
    chord_at = {round(c[0], 6) for c in sch.chords}
    marks = list(getattr(sch, "slides", None) or [None] * len(sch.notes))
    out = []
    for (a, b, m, _bar, _beat, st, flags), sl in zip(sch.notes, marks, strict=True):
        sul = mark(flags, "sul")
        harm = mark(flags, "harm") is not None or mark(flags, "aharm") is not None
        out.append(
            Note(
                midi=m,
                t0=a,
                t1=b,
                stroke=st,
                only="GDAE".index(sul[0]) if sul else None,
                aux=trill_at.get(round(a, 6)),
                free=round(a, 6) in chord_at or harm,
                slide=sl,
            )
        )
    return out


def as_dict(st: Style) -> dict:
    return asdict(st)


def slides_wanted(name: str | None) -> bool:
    """Whether a style plays its same-string shifts at leaps as expressive slides."""
    st = styles()
    if name is None:
        name = st.get("default")
    return bool(name and st[name].get("slides", False))


def slide_onsets(notes: list[Note], places: list, auto: bool, mode: str = "style") -> list[float]:
    """The onsets reached by an expressive slide (``wants_slide`` at each change)."""
    return [
        notes[i].t0
        for i in range(1, len(notes))
        if wants_slide(places[i - 1], places[i], notes[i - 1], notes[i], auto, mode)
    ]


def for_schedule(
    sch, name: str | None, mode: str = "style"
) -> tuple[list, list, list[Place | None]]:
    """``player.perform``'s ``fingering`` and ``slides`` for a ``score.Schedule`` in style
    ``name``: (onset, midi, place) per planned note, the onsets reached by an expressive slide
    (``wants_slide``: the style's rule, ``"slides": true``, under the score's marks and ``mode``),
    and the plan."""
    notes = schedule_notes(sch)
    places = plan(notes, style(name))
    fing = [(n.t0, n.midi, p) for n, p in zip(notes, places, strict=True) if p is not None]
    return fing, slide_onsets(notes, places, slides_wanted(name), mode), places


def repair(notes: list[Note], places: list, k: int, st: Style) -> tuple[Place, Place] | None:
    """Places for notes k - 1 and k on one string at two hand positions (a ``port`` note reached
    by a shift), the cheapest under ``st``'s costs from note k - 2's place; None when no string has
    both stopped (or note k - 1 is a chord or a harmonic)."""
    if k < 1:
        return None
    prev, n = notes[k - 1], notes[k]
    if prev.free or n.free or n.t0 - prev.t1 > REST_S:
        return None
    before = places[k - 2] if k >= 2 else None
    # a note before that is itself a ``port`` arrival keeps its place (re-placing it undid the
    # slide into it: the Méditation's bar 16 G5 -> E5 -> B4, both marked, session 23)
    keep = prev.slide is True and places[k - 1] is not None
    tries = [(cap, True) for cap in (REPAIR_MAX_BASE, MAX_BASE)] if keep else []
    tries += [(cap, False) for cap in (REPAIR_MAX_BASE, MAX_BASE)]
    for cap, kept in tries:
        best, best_c = None, np.inf
        for q in [places[k - 1]] if kept else candidates(prev):
            if q.finger == 0 or (q.position > cap and not kept):
                continue
            c0 = note_cost(q, prev, st)
            if before is not None:
                c0 += move_cost(before, q, notes[k - 2], prev, st)
            for p in candidates(n):
                if p.position > cap or not can_slide(q, p, prev, n):
                    continue
                c = c0 + move_cost(q, p, prev, n, st) + note_cost(p, n, st)
                c += PORT_TRAVEL * abs((n.midi - prev.midi) - (p.position - q.position))
                if c < best_c:
                    best, best_c = (q, p), c
        if best is not None:
            return best
    return None


def greedy(sch, run, mode: str = "style", repair_style: str = "cnsm_soloist"):
    """The note-by-note fingering (``player.choose``: ``perform`` without ``fingering``) with the
    score's ``port`` notes reached by a shift on one string. ``run(fingering)`` plays the controls
    and returns each note's place (aligned with ``sch.notes``: ``player.perform``'s plan). The
    earliest ``port`` note the hand doesn't reach on one string is repaired (it and the note before
    placed by ``repair`` in ``repair_style``'s costs, the notes after left to ``choose`` from
    there) and the fingering played again, until every ``port`` note slides or can't.
    -> (``perform``'s ``fingering``: only the repaired notes, the slides' onsets, the places, the
    repaired notes' indices)."""
    notes = schedule_notes(sch)
    fixed: list = []
    places = run(fixed)
    tried: set[int] = set()
    repaired: list[int] = []
    st = style(repair_style)

    def unmet(i: int) -> bool:
        q, p = places[i - 1], places[i]
        ok = q is not None and p is not None and can_slide(q, p, notes[i - 1], notes[i])
        return notes[i].slide is True and i not in tried and not ok

    while mode != "none":
        k = next((i for i in range(1, len(notes)) if unmet(i)), None)
        if k is None:
            break
        tried.add(k)
        pair = repair(notes, places, k, st)
        if pair is None:
            continue
        fixed = [f for f in fixed if f[0] < notes[k - 1].t0 - 1e-9]
        fixed += [
            (notes[k - 1].t0, notes[k - 1].midi, pair[0]),
            (notes[k].t0, notes[k].midi, pair[1]),
        ]
        repaired += [k - 1, k]
        places = run(fixed)
    return fixed, slide_onsets(notes, places, False, mode), places, sorted(set(repaired))


NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def note_name(m: int) -> str:
    return NOTE_NAMES[m % 12] + str(m // 12 - 1)


def slide_table(sch, slides: list[float], started: dict | None = None) -> list[dict]:
    """Each expressive slide for a listener: the note it reaches as (bar, n: its place in the bar
    from 1, as ``--slide BAR:N`` takes it), the interval, its onset in the take and (``started``:
    ``player.Plan.slides``) when the slide begins."""
    at = {round(t, 6) for t in slides}
    rows, k_in_bar, last_bar = [], 0, None
    for i, (a, _b, m, bar, beat, _st, _f) in enumerate(sch.notes):
        k_in_bar = k_in_bar + 1 if bar == last_bar else 1
        last_bar = bar
        if round(a, 6) in at and i > 0:
            pm = sch.notes[i - 1][2]
            row = {
                "bar": bar,
                "n": k_in_bar,
                "beat": round(beat, 3),
                "from": note_name(pm),
                "to": note_name(m),
                "semitones": m - pm,
                "onset_s": round(a, 3),
            }
            if started:
                s0 = next((v for k, v in started.items() if abs(k - a) < 1e-4), None)
                if s0 is not None:
                    row["start_s"] = round(s0, 3)
            rows.append(row)
    return rows
