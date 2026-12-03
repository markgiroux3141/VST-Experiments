"""Mozart's Oboe Concerto in C, K. 314, first movement, passages played on the main oboe
(``oboe_design.main_oboe()``) by its fingers, tongue and breath (docs/WOODWIND_PLAN.md, "The
designed oboe"):
- bars 39-47, the solo's first phrase inside the chart's range (Bb3-C6);
- bars 32-47, the solo's entrance (the run, the C6 held four bars, the turn up to D6) into it;
- bars 82-90, the second solo's climb, D6 four times.
D6 plays the main oboe's third octave (``oboe_design.THIRD_OCTAVE``).

    uv run --extra listen python scripts/oboe_mozart_k314.py [--only TAKE ...] [--dir NAME]

The notes and articulation are read from the solo oboe part typeset by "Notenschreiber"
(IMSLP #33631, 2009, CC BY-SA 3.0; web: https://imslp.org/wiki/Special:ImagefromIndex/33631):
slurs, staccato dots, grace notes, ties, trills, triplets and the fp accents as printed. Not
printed, performance practice (provisional: model knowledge of Classical style):
- the tempo, Allegro aperto at quarter = 120, easing into cadences;
- a trill's upper-note start and its Nachschlag (where the part writes none);
- a short grace note on the beat; an eighth-note appoggiatura takes half its note;
- the lengths: a slur's last note lifted (70 %), staccato 45 %, unmarked 80-88 %;
- the dynamics (the part prints only fp here): a phrase arc (velocity 0.45-0.8), followed
  through every note, and hairpins on the long notes (``varimu/woodwind/dynamics.py``): the
  entrance's held C6 a crescendo over its four bars (0.45 to 0.85), messa di voce on the tied
  G5 of bars 37-38 and bar 88's E5, the phrase ends dying away (bars 38, 47), a crescendo up to
  bar 83's D6; the fp a forte that falls to the piano at once.

Dynamics within a note (2026-12-01): the breath and the embouchure (the main oboe's pp / mf /
ff cells and lips, blended: ``oboe_design.Oboe.*_at``) follow each note's dynamic, relative to
where the note started. ``--mode breath`` moves the breath only (the lips stay where the note
began), ``--mode flat`` holds every note at the velocity it started with (as before
2026-12-01, without the old messa di voce): takes ``*_breath`` / ``*_flat``.

How the articulation becomes physics: a slurred note's key goes down before the last one's
comes up (the player keeps the breath; only the fingers move: ``double_reed.perform``'s
legato); every other note is tongued (the tongue stops the reed at the release and lets go
after ``TONGUE_DELAY_S``), its key pressed that much early so the attack lands on the beat.
Vibrato (``varimu/woodwind/vibrato.py``) on the notes of 0.4 s and longer.

Writes reports/woodwind/mozart_k314/ (dry + plate, -20 LUFS, spectrograms; README the guide;
performance*.json the played notes).
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from fractions import Fraction
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from varimu.invented import common  # noqa: E402
from varimu.woodwind import double_reed as dr  # noqa: E402
from varimu.woodwind import dynamics as dy  # noqa: E402
from varimu.woodwind import oboe as ob  # noqa: E402
from varimu.woodwind import oboe_design as od  # noqa: E402
from varimu.woodwind import study, vibrato  # noqa: E402

NAME = "mozart_k314"
SOURCE = (
    "IMSLP #33631 (Mozart K. 314, oboe solo part, typeset by Notenschreiber 2009, CC BY-SA 3.0; "
    "web: https://imslp.org/wiki/Special:ImagefromIndex/33631)"
)
T3 = Fraction(4, 3)  # a triplet eighth, in 16ths
HALF = Fraction(1, 2)  # a 32nd

# The score: per bar, (pitch or "r", length in 16ths, marks). Marks: "(" a slur starts on the
# note, ")" it ends, "." staccato, "~" tied to the next, "g" a short grace note and "ga" an
# appoggiatura (length 0: taken from the next note's time), "tr" a trill with a Nachschlag,
# "tr0" one ending into a written turn, "fp" forte-piano (the note accented); a hairpin
# through the note (not printed: performance practice, ``dynamics.hairpin``): "<NN" a crescendo
# to velocity NN / 100, ">NN" a diminuendo to it, "<>NN" a messa di voce peaking at it.
BARS_32_38: list[list[tuple]] = [
    # 32
    [("r", 2, ""), ("C5", 2, ""), ("C5", 3, "tr0"), ("B4", HALF, "("), ("C5", HALF, ")"),
     ("B4", 1, "."), ("C5", 1, "."), ("D5", 1, "."), ("E5", 1, "."),
     ("F5", 1, "."), ("G5", 1, "."), ("A5", 1, "."), ("B5", 1, ".")],
    # 33-36: C6 held, tied into bar 37
    [("C6", 16, "~<85")], *[[("C6", 16, "~")] for _ in range(3)],
    # 37
    [("C6", 2, ""), ("B5", 1, "("), ("C6", 1, ")"), ("D6", 1, "("), ("C6", 1, ")"),
     ("B5", 1, "."), ("A5", 1, "."), ("G5", 4, ""), ("G5", 4, "~<>80")],
    # 38
    [("G5", 6, ""), ("A5", 1, "("), ("F#5", 1, ")"), ("G5", 4, ">50"), ("r", 4, "")],
]  # fmt: skip
BARS: list[list[tuple]] = [  # bars 39-47
    # 39
    [("C6", 4, ""), ("B5", 1, "("), ("A5", 1, ""), ("G5", 1, ""), ("F5", 1, ")"),
     ("F5", 4, ""), ("F5", 4, "")],
    # 40
    [("F5", 1, "("), ("E5", 1, ""), ("D#5", 1, ""), ("E5", 1, ")"), ("E5", 4, ""),
     ("r", 4, ""), ("r", 2, ""), ("E5", 2, ".")],
    # 41
    [("G#5", 1, "("), ("A5", 1, ")"), ("G#5", 1, "("), ("A5", 1, ")"),
     ("G5", 1, ""), ("F5", 1, ""), ("E5", 1, ""), ("D5", 1, ""),
     ("C#5", 2, "."), ("D5", 2, "."), ("E5", 2, "."), ("F5", 2, ".")],
    # 42
    [("F#5", 1, "("), ("G5", 1, ""), ("A5", 1, ""), ("G5", 1, ")"),
     ("F5", 1, "("), ("E5", 1, ")"), ("D5", 1, "."), ("C5", 1, "."),
     ("C5", 0, "g("), ("C6", 4, ")~"), ("C6", 2, ""), ("r", 1, ""), ("G5", 1, "")],
    # 43
    [("F5", 1, "("), ("G5", 1, ")"), ("A5", 1, "."), ("G5", 1, "."),
     ("F5", 1, "("), ("E5", 1, ")"), ("D5", 1, "."), ("C5", 1, "."),
     ("B4", 1, "("), ("C5", 1, ")"), ("D5", 1, "."), ("C5", 1, "."),
     ("B4", 1, "("), ("A4", 1, ")"), ("G4", 1, "."), ("F4", 1, ".")],
    # 44, 45 (the same bar twice)
    *[
        [("E4", 1, "("), ("G4", 1, ")"), ("C5", 1, "."), ("G4", 1, "."),
         ("F4", 1, "("), ("G4", 1, ")"), ("B4", 1, "."), ("G4", 1, "."),
         ("E4", 1, "("), ("G4", 1, ")"), ("C5", 1, "."), ("G4", 1, "."),
         ("D4", 1, "("), ("G4", 1, ")"), ("B4", 1, "."), ("G4", 1, ".")]
        for _ in range(2)
    ],
    # 46
    [("E4", 1, "("), ("G4", 1, ")"), ("C5", 1, "."), ("E5", 1, "."),
     ("G5", 2, ""), ("r", 1, ""), ("C5", 1, ""), ("D5", 8, "tr")],
    # 47
    [("C5", 4, ">45"), ("r", 4, ""), ("r", 8, "")],
]  # fmt: skip
BARS_82_90: list[list[tuple]] = [
    # 82
    [("G5", 2, "(fp"), ("E5", 2, ")"), ("C5", 6, ""), ("D5", 1, "("), ("C5", 1, ")"),
     ("B4", 2, "."), ("C5", 2, ".")],
    # 83
    [("D5", 2, ""), ("E5", 1, "."), ("F#5", 1, "."), ("G5", 1, "."), ("A5", 1, "."),
     ("B5", 1, "."), ("C6", 1, "."), ("D6", 6, "(<82"), ("F#5", 2, ")")],
    # 84
    [("A5", 2, "("), ("G5", 2, ")"), ("r", 2, ""), ("B5", 2, "."),
     ("G#5", 2, "("), ("A5", 2, ")"), ("r", 2, ""), ("C6", 2, ".")],
    # 85
    [("A#5", 2, "("), ("B5", 2, ")"), ("r", 2, ""), ("D5", 2, "("), ("D6", 2, ")"),
     ("D6", 4, ""), ("F#5", 2, "")],
    # 86
    [("A5", 1, "("), ("G5", 1, ")"), ("F#5", 1, "."), ("G5", 1, "."),
     ("F#5", 1, "("), ("G5", 1, ")"), ("A5", 1, "."), ("B5", 1, "."),
     ("B5", 1, "("), ("A5", 1, ")"), ("G#5", 1, "."), ("A5", 1, "."),
     ("G5", 1, "("), ("A5", 1, ")"), ("B5", 1, "."), ("C6", 1, ".")],
    # 87
    [("B5", 1, "("), ("A5", 1, ")"), ("G5", 1, "."), ("A5", 1, "."),
     ("G5", 1, "("), ("F#5", 1, ")"), ("E5", 1, "."), ("F#5", 1, "."),
     ("E5", 1, "("), ("D5", 1, ")"), ("C5", 1, "."), ("D5", 1, "."),
     ("C5", 1, "("), ("B4", 1, ")"), ("A4", 1, "."), ("B4", 1, ".")],
    # 88
    [("A4", 1, "("), ("B4", 1, ""), ("C5", 1, ""), ("D5", 1, ")"), ("E5", 8, "<>80"),
     ("D5", 0, "g("), ("C5", 2, ")"), ("B4", 1, "("), ("A4", 1, ")")],
    # 89
    [("D5", 4, ""), ("C5", 0, "ga("), ("B4", 2, ")"), ("A4", 1, "("), ("G4", 1, ")"),
     ("A4", 8, "tr")],
    # 90
    [("D4", T3, "."), ("G4", T3, "."), ("B4", T3, "."), ("D5", T3, "."), ("G5", T3, "."),
     ("B5", T3, "."), ("D6", 4, "fp"), ("r", 4, "")],
]  # fmt: skip
FIRST_BAR = 39
PASSAGES = {"39-47": (39, BARS), "32-47": (32, BARS_32_38 + BARS), "82-90": (82, BARS_82_90)}
# Quarter notes per minute per bar (cadences ease).
TEMPO = {b: 120 for b in range(32, 91)} | {45: 119, 46: 115, 47: 110, 89: 116}
# The phrase arc as velocity (breath), per bar: (start, end), interpolated along the bar.
ARC = {
    32: (0.60, 0.70), 33: (0.45, 0.45), 34: (0.45, 0.45), 35: (0.45, 0.45), 36: (0.45, 0.45),
    37: (0.72, 0.66), 38: (0.64, 0.60),
    39: (0.74, 0.60), 40: (0.60, 0.60), 41: (0.62, 0.70), 42: (0.70, 0.66),
    43: (0.66, 0.58), 44: (0.56, 0.58), 45: (0.58, 0.68), 46: (0.68, 0.72), 47: (0.62, 0.62),
    82: (0.56, 0.58), 83: (0.58, 0.74), 84: (0.68, 0.70), 85: (0.68, 0.74), 86: (0.64, 0.68),
    87: (0.66, 0.58), 88: (0.58, 0.64), 89: (0.62, 0.58), 90: (0.60, 0.72),
}  # fmt: skip
FP_VEL = 0.80
SLUR_LAST = 0.70  # a slur's last note sounds this share of its value (lifted)
STACCATO = 0.45
DETACHED_SHORT = 0.80  # unmarked 16ths and 8ths
DETACHED_LONG = 0.88  # unmarked quarters and longer
GRACE_S = 0.07  # on the beat, short
TRILL_START_S = 0.11  # the upper note held a little at the trill's start
TRILL_NOTE_S = (0.075, 0.058)  # each alternation: from this, accelerating to this
NACHSCHLAG_S = 0.065


@dataclass
class Played:
    t_s: float  # where it should sound (the beat)
    dur_s: float  # how long it sounds
    midi: int
    vel: float
    slurred_in: bool  # reached legato from the note before
    bar: int = 0
    marks: str = ""  # the score's marks on the note (its hairpin, fp)


def perform(deadpan: bool = False, passage: str = "39-47") -> list[Played]:
    """A passage as played notes: times from the tempo map, lengths from the articulation,
    the grace notes and trills written out. ``deadpan``: every note tongued at 85 % of its
    value, one velocity, the trills and graces kept (what the articulation adds)."""
    first, bars = PASSAGES[passage]
    out: list[Played] = []
    t = 0.3
    in_slur = False
    after_trill = False  # a trill's resolution is reached legato from its Nachschlag
    tie_from: Played | None = None
    grace = None  # a pending grace note: (midi, vel, slurred_in, appoggiatura)
    for bi, bar in enumerate(bars):
        b = first + bi
        s16 = 60.0 / TEMPO[b] / 4
        pos = Fraction(0)
        v0, v1 = ARC[b]
        for pitch, n16, marks in bar:
            vel = 0.65 if deadpan else v0 + (v1 - v0) * float(pos) / 16
            if "fp" in marks and not deadpan:
                vel = FP_VEL
            starts, ends = "(" in marks, ")" in marks
            staccato = "." in marks
            slurred_in = (
                in_slur or tie_from is not None or (after_trill and not staccato)
            ) and not deadpan
            if starts:
                in_slur = True
            if pitch == "r":
                t += float(n16) * s16
                pos += n16
                continue
            m = ob.midi_of(pitch)
            if "g" in marks:  # a grace note: played with the next note's time, slurred in
                grace = (m, vel, slurred_in, "ga" in marks)
                in_slur = True
                continue
            value = float(n16) * s16
            if tie_from is not None:  # a tied note lengthens the one it is tied from
                tie_from.dur_s += value * (1.0 if "~" in marks else DETACHED_SHORT)
                tie_from = None if "~" not in marks else tie_from
                t += value
                pos += n16
                continue
            after_trill = False
            if "tr" in marks:
                out += trill(t, value, m, vel, slurred_in, nachschlag="tr0" not in marks, bar=b)
                after_trill = True
            else:
                if deadpan:
                    frac = 0.85
                elif "~" in marks:  # held into its tie; the tie's end is the release
                    frac = 1.0
                elif in_slur and not ends:
                    frac = 1.0
                elif in_slur and ends:
                    frac = SLUR_LAST
                elif staccato:
                    frac = STACCATO
                else:
                    frac = DETACHED_LONG if n16 >= 4 else DETACHED_SHORT
                if grace is not None:  # the grace takes the beat: this note after it, legato
                    gm, gv, gs, long = grace
                    gd = value / 2 if long else GRACE_S
                    out.append(Played(t, gd, gm, gv, gs, b))
                    dur = max(value * frac - gd, 0.5 * (value - gd))
                    p = Played(t + gd, dur, m, vel, True, b, marks)
                    grace = None
                else:
                    accent = 0.03 if (starts and not deadpan and "fp" not in marks) else 0.0
                    p = Played(t, value * frac, m, min(vel + accent, FP_VEL), slurred_in, b, marks)
                out.append(p)
                if "~" in marks:
                    tie_from = p
            if ends:
                in_slur = False
            t += value
            pos += n16
    return out


def trill(
    t: float, value: float, m: int, vel: float, slurred_in: bool, nachschlag: bool = True,
    bar: int = 0,
) -> list[Played]:  # fmt: skip
    """A trill as fingers: the upper note first (held TRILL_START_S), the main and upper
    notes alternating (accelerating from TRILL_NOTE_S[0] to [1], ending on the main note),
    then the Nachschlag (the note below, the main note) ending on the value's end, unless the
    part writes its own turn after it (``nachschlag`` False); slurred throughout."""
    up, down = m + 2, m - 2  # a whole tone above and below: the passages' trills (C5 D5 A4)
    end = t + value - (2 * NACHSCHLAG_S if nachschlag else 0.0)
    s0 = t + TRILL_START_S
    ds, s = [], s0
    while True:
        d = TRILL_NOTE_S[0] + (TRILL_NOTE_S[1] - TRILL_NOTE_S[0]) * (s - t) / value
        if s + d > end:
            break
        ds.append(d)
        s += d
    if len(ds) % 2 == 0 and ds:  # alternation index 0 is the main note: end on it
        ds.pop()
    if not ds:
        ds = [end - s0]
    scale = (end - s0) / sum(ds)  # stretched to meet the end
    notes = [Played(t, TRILL_START_S, up, vel, slurred_in, bar)]
    s = s0
    for k, d in enumerate(ds):
        notes.append(Played(s, d * scale, m if k % 2 == 0 else up, vel, True, bar))
        s += d * scale
    if nachschlag:
        notes.append(Played(end, NACHSCHLAG_S, down, vel, True, bar))
        notes.append(Played(end + NACHSCHLAG_S, NACHSCHLAG_S, m, vel, True, bar))
    return notes


def events(played: list[Played]) -> list[dr.Event]:
    """Keys from the played notes: a slurred note overlaps the one before by 10 ms (legato);
    a tongued note's key goes down TONGUE_DELAY_S early, so the tongue lets go on the beat
    (never before the note before has been released)."""
    ev: list[dr.Event] = []
    last_off = 0.0
    for k, p in enumerate(played):
        nxt = played[k + 1] if k + 1 < len(played) else None
        on = p.t_s if p.slurred_in else max(p.t_s - dr.TONGUE_DELAY_S, last_off + 1e-3)
        off = p.t_s + p.dur_s
        if nxt is not None and nxt.slurred_in:
            off = nxt.t_s + 0.01
        ev += [dr.Event(on, p.midi, True, p.vel), dr.Event(off, p.midi, False)]
        last_off = off
    return ev


def bar_arc(passage: str) -> list[tuple[float, float, float, float]]:
    """The phrase arc in time: (start, end, v_start, v_end) per bar (``perform``'s clock)."""
    first, bars = PASSAGES[passage]
    out, t = [], 0.3
    for bi, bar in enumerate(bars):
        b = first + bi
        dur = float(sum(Fraction(n) for _, n, _ in bar)) * 60.0 / TEMPO[b] / 4
        out.append((t, t + dur, *ARC[b]))
        t += dur
    return out


def shapes(played: list[Played], passage: str) -> list[dy.Shaped]:
    """Each note's dynamic: the arc through it, its hairpin, an fp's fall."""
    arc = dy.arc_knots(bar_arc(passage))
    return [
        dy.curve(p.t_s, p.t_s + p.dur_s, p.midi, p.vel, arc, p.marks, fp="fp" in p.marks)
        for p in played
    ]


def with_dynamics(ctl, played: list[Played], passage: str, mode: str, geo):
    """The controls with each note's dynamic: ``mode`` "lips" the breath and the embouchure,
    "breath" the breath only, "flat" none (each note at the velocity it started with)."""
    if mode == "flat":
        return ctl
    emb = dy.oboe_embouchure(geo) if mode == "lips" else None
    return dy.apply(ctl, shapes(played, passage), geo.breath_at, emb, dr.LEGATO_BREATH_S,
                    dr.EMBOUCHURE_S)  # fmt: skip


LONG_NOTES = ("G4", "C5", "C6")  # Remley's notes in the model's range, for the vibrato demo
LONG_S = 2.0


def _geometry():
    import oboe_design_study as ods

    return ods.instrument(od.main_oboe())


def _render(args):
    take, seed, passage, mode = args
    deadpan, ideal, vib = False, False, True
    inst = _geometry()
    played = perform(deadpan, passage)
    ev = events(played)
    seconds = max(e.t_s for e in ev) + 0.6
    ctl = inst.perform(ev, seconds, seed=seed, ideal=ideal)
    if not deadpan:
        ctl = with_dynamics(ctl, played, passage, mode, od.main_oboe())
    if vib:  # on the long notes (vibrato.Vibrato.min_note_s): the trill's notes are short
        spans = [(p.t_s, p.t_s + p.dur_s) for p in played]
        ctl = vibrato.apply(ctl, spans, vibrato.Vibrato(), seed)
    y = inst.simulate(ctl)["radiated"]
    return take, study.to48(y), len(played), seconds


def _long_notes(args):
    """G4, C5, C6 held LONG_S each, tongued, first without vibrato, then with (Remley's
    preferred players' amount), at mf."""
    take, seed = args
    inst = _geometry()
    ev, spans, t = [], [], 0.3
    for name in LONG_NOTES:
        for with_vib in (False, True):
            m = ob.midi_of(name)
            ev += [dr.Event(t, m, True, 2 / 3), dr.Event(t + LONG_S, m, False)]
            if with_vib:
                spans.append((t, t + LONG_S))
            t += LONG_S + 0.6
    ctl = inst.perform(ev, t, seed=seed)
    ctl = vibrato.apply(ctl, spans, vibrato.Vibrato(), seed)
    y = inst.simulate(ctl)["radiated"]
    return take, study.to48(y), len(ev) // 2, t


def _score(passage: str) -> list[dict]:
    return [
        {"t_s": round(p.t_s, 4), "dur_s": round(p.dur_s, 4), "note": ob.name_of(p.midi),
         "vel": round(p.vel, 3), "slurred_in": p.slurred_in, "bar": p.bar,
         **({"marks": p.marks} if dy.hairpin(p.marks) or "fp" in p.marks else {})}
        for p in perform(passage=passage)
    ]  # fmt: skip


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--dir", default=NAME, help="the output folder under reports/woodwind/")
    args = ap.parse_args()
    jobs = [  # (take, seed, passage, mode): the main oboe, vibrato on the long notes
        (f"k314_b{passage}{'_take2' if seed == 2 else ''}", seed, passage, "lips")
        for passage in ("32-47", "39-47", "82-90")
        for seed in (1, 2)
    ]
    jobs += [  # what the dynamics within notes add, and what the lips add to the breath
        (f"k314_b{passage}_{mode}", 1, passage, mode)
        for passage in ("32-47", "82-90")
        for mode in ("breath", "flat")
    ]
    longs = [("long_notes_vibrato", 1)]
    if args.only:
        jobs = [j for j in jobs if j[0] in args.only]
        longs = [j for j in longs if j[0] in args.only]
    with Pool(max(1, min(11, len(jobs) + len(longs)))) as p:
        res = p.map(_render, jobs) + p.map(_long_notes, longs)
    out = study.ROOT / args.dir
    old = out / "performance.json"
    takes = {t["take"]: t for t in json.loads(old.read_text())["takes"]} if old.exists() else {}
    for take, y, n, seconds in res:
        takes[take] = common.finish(args.dir, take, y, root=study.ROOT)
        print(f"{take}: {n} notes, {seconds:.1f} s", flush=True)
    meta = {"source": SOURCE, "instrument": "oboe_design.main_oboe() (config/woodwind/oboe.json)",
            "vibrato": vars(vibrato.Vibrato())}  # fmt: skip
    (out / "performance.json").write_text(
        json.dumps(meta | {"passage": "39-47", "notes": _score("39-47"),
                           "takes": list(takes.values())}, indent=1)
    )  # fmt: skip
    for passage in ("32-47", "82-90"):
        (out / f"performance_{passage}.json").write_text(
            json.dumps(meta | {"passage": passage, "notes": _score(passage)}, indent=1)
        )
    print(f"done -> {out}", flush=True)


if __name__ == "__main__":
    main()
