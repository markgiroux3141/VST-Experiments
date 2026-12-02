"""Listening takes for the articulations (docs/VIOLIN_PLAN.md "Articulations from notation"):
Vivaldi's Winter (Le quattro stagioni, Op. 8 No. 4, first movement, Allegro non molto), the solo
violin's part from the Mutopia Project's LilyPond edition (web:
https://www.mutopiaproject.org/ftp/VivaldiA/O8/winter/, "Performers' Facsimiles", typeset by John
Williams, Creative Commons Attribution-ShareAlike 3.0); the pitches read from the edition's own
MIDI (``winter-score.mid``, track "solo"), the marks from its ``winter1.ly``.

- ``trills``: bars 4-11, the solo with the tutti's repeated eighths, each trilled (``\\trill``):
  B-flat5 x 16, A-flat5, D-flat5, E-flat5, D5, E-flat5, D5 x 8; the auxiliaries the key's (F minor:
  C6, B-flat5, E-flat5, F5, E-flat5), slurred in pairs with dots as the edition has them (a
  portato: the bow stops on the string and goes on the same way); ``trills_separate`` each eighth
  its own bow. Baroque trills start on the auxiliary (``Piece.trill_start`` "upper").
- ``tremolo``: bars 47-56, "Piano", the solo's tremolo in 32nds (``des2:32``: measured, eight
  strokes a beat), its upper voice only (the double stops are docs/VIOLIN_HANDOFF.md item 3):
  E-flat6 D6 | D-flat6 G6 | G6 F6 | F6 E-flat6 | D-flat6 C6 | B-flat5 A-flat5 | G5 F5 | E5 F5 G5
  A-flat5 | B-flat5 A-flat5 G5 F5 | E5 (the repeated eighths of bars 54-55 tremolo on through).

The tempo, Allegro non molto at ``TEMPO_BPM``, and the dynamics of bars 4-11 (a crescendo from p
to f) are provisional (a performance's, not the edition's: it prints none there).

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_vivaldi.py trills|tremolo [--seed 1]
        [--set NAME=VALUE ...] [--name NAME]

-> reports/violin/articulations/takes/winter_<passage>{,_plate}.wav, .png, .json
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "violin" / "articulations" / "takes"
TEMPO_BPM = 88.0  # Allegro non molto: provisional

_AUX = {"Bb5": "C6", "Ab5": "Bb5", "Db5": "Eb5", "Eb5": "F5", "D5": "Eb5"}


def _trilled(bar: int, pitch: str, n: int, first_stroke: int, pairs: bool = True):
    """``n`` trilled eighths; ``pairs``: slurred two to a bow with dots (the edition's portato),
    else each its own bow."""
    marks = f"tr:{_AUX[pitch]}" + (" ." if pairs else "")
    return (
        bar,
        [(pitch, 0.5, first_stroke + (k // 2 if pairs else k), marks) for k in range(n)],
    )


def trills_piece(pairs: bool = True):
    from varimu.violin import score

    rows = [
        _trilled(4, "Bb5", 8, 100, pairs),
        _trilled(5, "Bb5", 8, 200, pairs),
        _trilled(6, "Ab5", 8, 300, pairs),
        _trilled(7, "Db5", 8, 400, pairs),
        _trilled(8, "Eb5", 8, 500, pairs),
        _trilled(9, "D5", 8, 600, pairs),
        _trilled(10, "Eb5", 8, 700, pairs),
        _trilled(11, "D5", 8, 800, pairs),
    ]
    dyn = [(4, 0, 0.3), (11, 4, 0.7)]
    return score.Piece(rows, dyn, TEMPO_BPM, sections={"all": (4, 11)}, trill_start="upper")


def tremolo_piece():
    from varimu.violin import score

    t = "trem:8"
    rows = [
        (47, [("Eb6", 2, 1, t), ("D6", 2, 2, t)]),
        (48, [("Db6", 2, 3, t), ("G6", 2, 4, t)]),
        (49, [("G6", 2, 5, t), ("F6", 2, 6, t)]),
        (50, [("F6", 2, 7, t), ("Eb6", 2, 8, t)]),
        (51, [("Db6", 2, 9, t), ("C6", 2, 10, t)]),
        (52, [("Bb5", 2, 11, t), ("Ab5", 2, 12, t)]),
        (53, [("G5", 2, 13, t), ("F5", 2, 14, t)]),
        (54, [("E5", 1, 15, t), ("F5", 1, 16, t), ("G5", 1, 17, t), ("Ab5", 1, 18, t)]),
        (55, [("Bb5", 1, 19, t), ("Ab5", 1, 20, t), ("G5", 1, 21, t), ("F5", 1, 22, t)]),
        (56, [("E5", 1, 23, t)]),
    ]
    dyn = [(47, 0, 0.3), (56, 4, 0.3)]
    return score.Piece(rows, dyn, TEMPO_BPM, sections={"all": (47, 56)})


def tremolo_double_piece():
    """Bars 47-56 with both voices (docs/VIOLIN_PLAN.md "Double stops and chords"): the edition's
    MIDI (track "solo") holds the lower voice under the upper and moves the two apart from bar 51
    (suspensions a beat off), so each beat where either voice moves is a new double stop (a pitch
    both share keeps its finger); bars 54-55's repeated eighths tremolo on over the held C5."""
    from varimu.violin import score

    t = "trem:8"
    pairs = [
        (47, [("C6/Eb6", 2), ("C6/D6", 2)]),
        (48, [("Bb5/Db6", 2), ("Bb5/G6", 2)]),
        (49, [("Ab5/G6", 2), ("Ab5/F6", 2)]),
        (50, [("G5/F6", 2), ("C6/Eb6", 2)]),
        (51, [("C6/Db6", 1), ("Bb5/Db6", 1), ("Bb5/C6", 1), ("Ab5/C6", 1)]),
        (52, [("Ab5/Bb5", 1), ("G5/Bb5", 1), ("G5/Ab5", 1), ("F5/Ab5", 1)]),
        (53, [("F5/G5", 1), ("Eb5/G5", 1), ("Eb5/F5", 1), ("Db5/F5", 1)]),
        (54, [("C5/E5", 1), ("C5/F5", 1), ("C5/G5", 1), ("C5/Ab5", 1)]),
        (55, [("C5/Bb5", 1), ("C5/Ab5", 1), ("C5/G5", 1), ("C5/F5", 1)]),
        (56, [("C5/E5", 1)]),
    ]
    rows, st = [], 0
    for bar, notes in pairs:
        row = []
        for name, beats in notes:
            st += 1
            row.append((name, beats, st, t))
        rows.append((bar, row))
    dyn = [(47, 0, 0.3), (56, 4, 0.3)]
    return score.Piece(rows, dyn, TEMPO_BPM, sections={"all": (47, 56)})


def portato_piece(bowing: str = "portato"):
    """Bars 19-22 (the tutti's staccato under slurs: a portato, ``winter1.ly``'s ``des8-. \\(
    des\\)-.`` and ``f-. \\( f-. f-. f\\)-.``): D-flat5 x 4, E5 x 4 in eighths, two to a bow, then
    F5 and fifteen F4 sixteenths four to a bow (the first F5 undotted), to bar 22's third beat; the
    pitches the edition's MIDI's. The edition prints no dynamic: f (a tutti's), provisional.
    ``bowing`` "detache" / "staccato": every note its own bow, without / with the dots (the
    controls for the portato's)."""
    from varimu.violin import score

    per = {"portato": (2, 4), "detache": (1, 1), "staccato": (1, 1)}[bowing]
    dot = "" if bowing == "detache" else "."
    rows = [(19, [(p, 0.5, 1 + k // per[0], dot) for k, p in enumerate(["Db5"] * 4 + ["E5"] * 4)])]
    fs = ["F5"] + ["F4"] * 15 + ["F4"] * 16 + ["F4"] * 8
    st = 10
    for bar in (20, 21, 22):
        k0 = 16 * (bar - 20)
        row = []
        for k in range(k0, min(k0 + 16, len(fs))):
            row.append((fs[k], 0.25, st + k // per[1], "" if k == 0 else dot))
        rows.append((bar, row))
    dyn = [(19, 0, 0.7), (22, 2, 0.7)]
    return score.Piece(rows, dyn, TEMPO_BPM, sections={"all": (19, 22)})


PASSAGES = {
    "portato": (portato_piece, (19, 22)),
    "portato_detache": (lambda: portato_piece("detache"), (19, 22)),
    "portato_staccato": (lambda: portato_piece("staccato"), (19, 22)),
    "trills": (trills_piece, (4, 11)),
    "trills_separate": (lambda: trills_piece(pairs=False), (4, 11)),
    "tremolo": (tremolo_piece, (47, 56)),
    "tremolo_double": (tremolo_double_piece, (47, 56)),
}


def main() -> None:
    sys.path.insert(0, str(ROOT / "scripts"))
    import violin_meditation as vm

    from varimu.violin import player

    ap = argparse.ArgumentParser()
    ap.add_argument("passage", choices=sorted(PASSAGES))
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--set", nargs="*", default=[])
    ap.add_argument("--name", default=None)
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()
    for kv in args.set:
        k, v = kv.split("=")
        setattr(player, k, float(v))
    make, bars = PASSAGES[args.passage]
    vm.play(
        make(),
        bars,
        args.name or f"winter_{args.passage}",
        Path(args.out),
        seed=args.seed,
        extra={
            "piece": f"Vivaldi, Winter (Op. 8 No. 4) I, solo violin bars {bars[0]}-{bars[1]}",
            "source": "mutopiaproject.org VivaldiA/O8/winter (CC BY-SA 3.0), its MIDI's pitches",
            "set": args.set,
        },
    )


if __name__ == "__main__":
    main()
