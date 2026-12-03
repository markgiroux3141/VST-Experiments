"""Bach's Air from the Orchestral Suite No. 3, BWV 1068, its first violin: a piece neither vibrato
reference recorded, played with VN5a's rules alone (docs/VIOLIN_PLAN.md "Vibrato rules").

The Mutopia Project's edition (Mutopia-2008/10/28-242, web:
https://www.mutopiaproject.org/cgibin/piece-info.cgi?id=242, typeset by Jeff Covey from the
Bach-Gesellschaft edition, Creative Commons Attribution-ShareAlike 3.0): the pitches and rhythms
from its ``bach-air-violin1.mid`` (ties merged, the acciaccaturas as the MIDI realizes them), the
slurs from ``bach-air-notes.ly`` (``SLURS``), the trill in bar 19; both in the ignored
``cache/violin/sources/air242/`` (fetched with curl). Bars 1-6 and 8-19, no repeats (bar 7, the
second ending, is bar 6's notes).

The edition prints no tempo and no dynamics: a quarter at ``TEMPO_BPM`` and one dynamic,
``VELOCITY``, with the long notes' swell (provisional: a performance's). The vibrato: the rules'
default style (Elman's at the user's depth) x the CNSM soloist's own Bach factor (his Bach 0.76 of
his level, the narrowest of his five excerpts: ``config/violin/vibrato_rules.json``), unless
``--vibrato-depth`` is given.

    OPENBLAS_NUM_THREADS=1 uv run --with mido python scripts/violin_air.py [--seed 1] [--name air]
        [--bars 1 19] [--vibrato-depth F] [--style elman_1919]
        [--timing-rules STYLE [--rubato-amount A] [--timing-noise style|white|none]]

-> reports/violin/air/<name>{,_plate}.wav, .png, .json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "violin" / "air"
SRC = ROOT / "cache" / "violin" / "sources" / "air242"
sys.path.insert(0, str(ROOT / "scripts"))

TEMPO_BPM = 40.0  # provisional: recorded Airs ~35-55 a quarter
VELOCITY = 0.4  # provisional: mp throughout (the edition has no dynamics)
SKIP_BARS = (7,)  # the second ending repeats bar 6's notes
# the edition's slurs: (bar, first note's index in the bar, notes), indices of the MIDI's notes
SLURS = [
    (3, 2, 2), (3, 4, 2), (3, 6, 2),
    (4, 2, 2), (4, 4, 2), (4, 6, 2),
    (5, 1, 2), (5, 8, 2),
    (9, 6, 3),
    (11, 4, 3),
    (13, 3, 3),
    (14, 1, 2), (14, 4, 2),
    (15, 1, 2),
    (19, 4, 2),
]  # fmt: skip
TRILLS = [(19, 5)]  # bar 19's C#5 (``cis16^\trill``)
# phrases for the rules' phrase ends and the arch (provisional: the Air's cadences, bars 2 / 6 /
# 13 / 19)
PHRASES = ((1, 2), (3, 6), (8, 13), (14, 19))
KEYS = {0: 2}  # D major throughout, for the timing rules' melodic charge (provisional: no harmony)


def midi_notes() -> list[tuple[float, float, int]]:
    """(onset beats, length beats, MIDI note) of the edition's first violin."""
    import mido

    m = mido.MidiFile(SRC / "bach-air-violin1.mid")
    tpb = m.ticks_per_beat
    out = []
    for tr in m.tracks:
        t, on = 0, {}
        for msg in tr:
            t += msg.time
            if msg.type == "note_on" and msg.velocity > 0:
                on[msg.note] = t
            elif msg.type in ("note_off", "note_on") and msg.note in on:
                a = on.pop(msg.note)
                out.append((a / tpb, (t - a) / tpb, msg.note))
    return sorted(out)


def name_of(m: int) -> str:
    return ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"][m % 12] + str(
        m // 12 - 1
    )


def build_score() -> list:
    """The piece in ``score.Piece``'s format: each note its own stroke but the edition's slurs."""
    by_bar: dict[int, list] = {}
    for a, length, m in midi_notes():
        by_bar.setdefault(int(a // 4) + 1, []).append((m, length))
    slur = {}
    for bar, i0, n in SLURS:
        for k in range(n):
            slur[(bar, i0 + k)] = (bar, i0)
    score, stroke, last_slur = [], 0, None
    for bar in sorted(by_bar):
        if bar in SKIP_BARS:
            continue
        content = []
        for i, (m, length) in enumerate(by_bar[bar]):
            s = slur.get((bar, i))
            if s is None or s != last_slur:
                stroke += 1
            last_slur = s
            flags = "tr" if (bar, i) in TRILLS else ""
            content.append((name_of(m), length, stroke, flags))
        score.append((bar, content))
    return score


def main() -> None:
    import violin_meditation as vm

    from varimu.violin import score as sc
    from varimu.violin import vibrato_rules as vr

    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--name", default="air")
    ap.add_argument("--bars", type=int, nargs=2, default=(1, 19))
    ap.add_argument("--style", default="elman_1919")
    ap.add_argument("--vibrato-depth", type=float, default=None)
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument(
        "--timing-rules",
        default="elman_1919",
        help="VN5b: the timing rules in this style (elman_1919, kth_defaults) in place of the arch "
        "and the last bar's ritardando (the rules' final ritardando instead)",
    )
    ap.add_argument("--rubato-amount", type=float, default=None, help="the rules' amount")
    ap.add_argument("--timing-noise", default="white", help="style | white (the default) | none")
    ap.add_argument(
        "--fingering",
        default=None,
        help="VN5c: greedy (the note-by-note fingering, the default) | cnsm_soloist (the "
        "planned fingering) | elman_1919 (planned, with Elman's slides)",
    )
    ap.add_argument(
        "--bowing", default="plan", help="VN5d: plan (the bowing plan's directions) | none"
    )
    vm.add_slide_args(ap)
    args = ap.parse_args()
    vm.apply_slide_args(args)
    vm.FINGERING = None if args.fingering in (None, "none", "greedy") else args.fingering
    vm.BOWING = args.bowing == "plan"
    cfg = json.loads((ROOT / vr.RULES_FILE).read_bytes())
    bach = cfg["excerpt_factor_cnsm"]["Bach"]
    depth = args.vibrato_depth
    if depth is None:
        depth = cfg["default_depth"][args.style] * bach
    vm.VIBRATO_RULES, vm.RULES_DEPTH = args.style, depth
    pc = sc.Piece(
        build_score(),
        [(1, 0, VELOCITY), (19, 4, VELOCITY)],
        TEMPO_BPM,
        {19: 0.85},  # the last bar's ritardando (provisional)
        PHRASES,
        vm.RUBATO,
        vm.SWELL_VEL,
        vm.SWELL_MIN_S,
        {"a": (1, 6), "b": (8, 19)},
    )
    trules = None
    if args.timing_rules and args.timing_rules != "none":
        pc.rall = {}  # the edition marks none: the rules' final ritardando ends the piece
        trules = vm.rules_timing(
            pc,
            tuple(args.bars),
            args.timing_rules,
            args.rubato_amount,
            args.timing_noise,
            args.seed,
            KEYS,
        )
    vm.play(
        pc,
        tuple(args.bars),
        args.name,
        Path(args.out),
        seed=args.seed,
        extra={
            "piece": "J. S. Bach, Air, BWV 1068, violin I (Mutopia 242, CC BY-SA 3.0)",
            "vibrato_depth": depth,
            "vibrato_style": args.style,
            "bach_factor": bach,
            "timing_rules": trules,
        },
    )


if __name__ == "__main__":
    main()
