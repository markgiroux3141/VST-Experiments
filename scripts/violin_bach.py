"""Bach's Preludio from the Partita No. 3 in E major, BWV 1006, as listening takes
(docs/VIOLIN_PLAN.md "Off-the-string strokes in a piece": spiccato in a piece, the user's choice of
score). The Mutopia Project's LilyPond edition (web:
https://www.mutopiaproject.org/ftp/BachJS/BWV1006/bwv-1006_1/, typeset by Hajo Dezelski from the
Bach-Gesellschaft edition 1879, Creative Commons Attribution-ShareAlike 3.0); the pitches read from
the edition's own MIDI (``bwv-1006_1.mid``, both voices merged: the bariolage's voices alternate, so
the line stays one note at a time up to bar 133), the slurs and dynamics from its
``bwv-1006_1.ly`` (bar 2's four slurred notes; "piano" / "forte" at bars 5, 7, 11, 13). Both in the
ignored ``cache/violin/sources/bach1006/`` (fetched with curl).

The edition prints no bowing beyond its slurs. The strokes are the player's: ``spicc`` on every note
of a passage (the Preludio's running sixteenths are commonly played off the string), ``detache`` the
same notes on the string, each its own bow, for A/B. The tempo ``TEMPO_BPM`` and the terrace
dynamics' velocities are provisional (a performance's: the edition gives only p / f).

- ``opening``: bars 1-12 (the opening's E major runs and its echo, p at 5 and 11, f at 7);
- ``bariolage``: bars 13-16 (the open E against the moving voice on the A string, crossing every
  note). The edition writes it as two voices (``melodyOne``'s repeated e, ``melodyTwo``'s moving
  line, alternating sixteenths from bar 13's second beat): the repeated E is the open string and
  the moving voice is stopped on the A string, the bariolage's convention (model knowledge; the
  edition prints no string marks), so those notes carry ``sul:E`` / ``sul:A``;
- ``bariolage3``: bars 17-28 (three voices across three strings, the open E in the middle of
  each beat: ``string_mark``).

    OPENBLAS_NUM_THREADS=1 uv run --with mido python scripts/violin_bach.py PASSAGE [...]
        [--stroke spicc | detache] [--seed 1] [--tempo 120] [--name NAME]

-> reports/violin/bach/<name>{,_plate}.wav, .png, .json
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "violin" / "bach"
SRC = ROOT / "cache" / "violin" / "sources" / "bach1006"
sys.path.insert(0, str(ROOT / "scripts"))

# provisional: a quarter at 120, sixteenths 8 a second (recorded Preludios ~100-150)
TEMPO_BPM = 120.0
F, P = 0.7, 0.4  # the edition's forte / piano as velocities: provisional
# the edition's dynamics (bar, mark): its first bars are unmarked, played forte
DYNAMICS = [(1, F), (5, P), (7, F), (11, P), (13, F)]
# the edition's slurs in these bars: (bar, first note index in the bar, notes)
SLURS = [(2, 1, 4)]
PASSAGES = {"opening": (1, 12), "bariolage": (13, 16), "bariolage3": (17, 28)}


def string_mark(bar: int, j: int) -> str:
    """The bariolage's string for the bar's j-th sixteenth, else none.

    Bars 13-16 (from bar 13's second beat): the moving voice on the A string (the even
    sixteenths), the open E on the odd. Bars 17-28, the three-string bariolage: each beat's upper
    voice (the 1st and 3rd sixteenths) on the A string, the repeated E5 (the 2nd) the open E, the
    falling bass (the 4th, D#5 down to F#4) on the D string: the bow rocking A-E-A-D. Practised by
    "playing just the notes on the D and A strings, as double-stops, just leaving out that open E"
    (web: https://www.violinist.com/blog/laurie/20219/28905, the three-string bariolage "that
    begins in m. 17"); bars 26-27's upper E5 on the A string against the open E is the unison
    bariolage. Bar 17's 4th sixteenth is E5 again (the bass enters in bar 18): the open E."""
    if 13 <= bar <= 16 and (bar > 13 or j >= 4):
        return "sul:A" if j % 2 == 0 else "sul:E"
    if 17 <= bar <= 28:
        if j % 4 == 1 or (bar == 17 and j % 4 == 3):
            return "sul:E"
        return "sul:D" if j % 4 == 3 else "sul:A"
    return ""


_PC = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


def notes() -> list[tuple[float, float, int]]:
    """(beat, beats, midi) of every note, from the edition's MIDI (a quarter a beat)."""
    import mido

    m = mido.MidiFile(SRC / "bwv-1006_1.mid")
    tpb = m.ticks_per_beat
    t, on, out = 0, {}, []
    for msg in mido.merge_tracks(m.tracks):
        t += msg.time
        if msg.type == "note_on" and msg.velocity > 0:
            on[msg.note] = t
        elif msg.type in ("note_off", "note_on") and msg.note in on:
            a = on.pop(msg.note)
            out.append((a / tpb, (t - a) / tpb, msg.note))
    return sorted(out)


def name(m: int) -> str:
    return f"{_PC[m % 12]}{m // 12 - 1}"


def piece(bars: tuple[int, int], stroke: str, tempo: float = TEMPO_BPM):
    """The bars as a ``score.Piece``: each note its own bow (``stroke`` "spicc": off the string),
    the edition's slurs on the string."""
    from varimu.violin import score

    b0, b1 = bars
    rows: dict[int, list] = {}
    for beat, beats, m in notes():
        bar = int(beat // 3) + 1
        if b0 <= bar <= b1:
            rows.setdefault(bar, []).append((beat, beats, m))
    out, sid = [], 0
    for bar in sorted(rows):
        line = rows[bar]
        row = []
        # a rest before the bar's first note (bar 1's eighth rest) as a held gap: the schedule
        # starts each bar at its first note, so the rest goes in as the previous note's length
        slur = next(((i, k) for b, i, k in SLURS if b == bar), None)
        for j, (beat, _beats, m) in enumerate(line):
            nxt = line[j + 1][0] if j + 1 < len(line) else 3 * bar
            length = nxt - beat
            in_slur = slur is not None and slur[0] <= j < slur[0] + slur[1]
            if not (in_slur and j > slur[0]):
                sid += 1
            flags = "" if in_slur or stroke != "spicc" else "spicc"
            flags = " ".join(f for f in (flags, string_mark(bar, j)) if f)
            row.append((name(m), length, sid, flags))
        out.append((bar, row))
    dyn = []
    for bar, v in DYNAMICS:  # terraced: a step at each mark
        if bar > b1:
            break
        if dyn:
            dyn.append((bar - 1, 2.95, dyn[-1][2]))
        dyn.append((bar, 0.0, v))
    dyn.append((max(b1, dyn[-1][0]) + 1, 0.0, dyn[-1][2]))
    return score.Piece(out, dyn, tempo, beats_per_bar=3.0, sections={"all": bars})


def main() -> None:
    import violin_meditation as vm

    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("passages", nargs="+", choices=list(PASSAGES))
    ap.add_argument("--stroke", choices=("spicc", "detache"), default="spicc")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--tempo", type=float, default=TEMPO_BPM)
    ap.add_argument("--name", default=None)
    ap.add_argument("--set", nargs="*", default=[], help="player constants NAME=VALUE (a study)")
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()
    from varimu.violin import player

    for kv in args.set:
        k, v = kv.split("=")
        # a comma list is a tuple (STRING_FORCE=G,D,A,E)
        setattr(player, k, tuple(float(a) for a in v.split(",")) if "," in v else float(v))
    args.out.mkdir(parents=True, exist_ok=True)
    for p in args.passages:
        bars = PASSAGES[p]
        pc = piece(bars, args.stroke, args.tempo)
        nm = args.name or f"{p}_{args.stroke}"
        res = vm.play(pc, bars, nm, args.out, seed=args.seed)
        keep = ("helmholtz_share", "settled_90ms_share", "spl_db")
        motions: dict = {}
        for nt in res["notes"]:
            motions[nt["motion"]] = motions.get(nt["motion"], 0) + 1
        print(nm, {k: res.get(k) for k in keep if k in res}, motions, flush=True)


if __name__ == "__main__":
    main()
