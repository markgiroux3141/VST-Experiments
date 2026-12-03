"""Listening takes for the timbre techniques (docs/VIOLIN_PLAN.md "Harmonics", "Sul ponticello, sul
tasto, flautando", "The mute", "Staccato's shoulder"): one phrase of our own (a D major line,
slurred in pairs, mf; no score's copyright) played ordinarily, sul tasto, sul ponticello,
flautando and con sordino; a line of natural harmonics then artificial ones; and the phrase in
staccato, each note its own bow, with the new stop (``player.STACCATO_*``) and the old (0.6 of the
note, 25 ms: ``staccato_before``).

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_timbre.py [--only NAME ...] [--workers 6]

-> reports/violin/timbre/takes/<name>{,_plate}.wav, .png, .json (at the fixed playback level)
"""

from __future__ import annotations

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "violin" / "timbre" / "takes"
PHRASE = ["D4", "F#4", "A4", "D5", "F#5", "E5", "D5", "C#5", "B4", "A4", "G4", "F#4", "E4", "D4"]
NATURAL = ["D5", "A5", "E6", "G5", "D6", "A6", "B6", "E7"]
ARTIFICIAL = ["G#5", "C#6", "F6", "A#6", "D7", "E7"]


def phrase(flags: str, pairs: bool = True):
    from varimu.violin import score

    beats = [1.0] * (len(PHRASE) - 1) + [2.0]
    notes = [
        (n, b, (k // 2) if pairs else k, flags)
        for k, (n, b) in enumerate(zip(PHRASE, beats, strict=True))
    ]
    bars, out, beat, bar = [], [], 0.0, 1
    for nt in notes:
        out.append(nt)
        beat += nt[1]
        if beat >= 4.0:
            bars.append((bar, out))
            out, beat, bar = [], 0.0, bar + 1
    if out:
        bars.append((bar, out))
    return score.Piece(bars, [(1, 0, 0.5), (bar + 1, 0, 0.5)], 84.0)


def harmonics_line():
    from varimu.violin import score

    rows, k = [], 0
    for names, mark in ((NATURAL, "harm"), (ARTIFICIAL, "aharm")):
        for i in range(0, len(names), 2):
            rows.append(
                (len(rows) + 1, [(n, 2.0, k + j, mark) for j, n in enumerate(names[i : i + 2])])
            )
            k += 2
    return score.Piece(rows, [(1, 0, 0.5), (len(rows) + 1, 0, 0.5)], 72.0)


TAKES = {
    "ordinary": (lambda: phrase(""), {}),
    "sul_tasto": (lambda: phrase("tasto"), {}),
    "sul_ponticello": (lambda: phrase("pont"), {}),
    "flautando": (lambda: phrase("flaut"), {}),
    "con_sordino": (lambda: phrase(""), {"mute": True}),
    "harmonics": (harmonics_line, {}),
    "staccato": (lambda: phrase(".", pairs=False), {}),
    "staccato_before": (
        lambda: phrase(".", pairs=False),
        {"set": {"STACCATO_SHARE": 0.6, "STACCATO_STOP_S": 0.025}},
    ),
}


def _take(name: str) -> str:
    sys.path.insert(0, str(ROOT / "scripts"))
    import violin_meditation as vm

    from varimu.violin import player
    from varimu.violin import violin as vn

    make, opts = TAKES[name]
    for k, v in opts.get("set", {}).items():
        setattr(player, k, v)
    pc = make()
    res = vm.play(pc, (1, 99), name, OUT, mute_kg=vn.MUTE_KG if opts.get("mute") else 0.0)
    return f"{name}: {res.get('helmholtz_share', res.get('summary', ''))}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", default=list(TAKES))
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(args.workers) as ex:
        for line in ex.map(_take, args.only):
            print(line)


if __name__ == "__main__":
    main()
