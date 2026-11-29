"""The minimal experiment for woodwinds played by their fingers (docs/WOODWIND_PLAN.md).

1. One note (A3) reached from different notes, legato, and tongued from silence; the same
   with every finger moving at once and instantly (the control). Measured from the
   mouthpiece pressure: how long until the note settles, how long it has no pitch, how
   long it glides.
2. The same transition (D3 -> A3) in five takes (seeds): how much it varies.
3. A phrase (legato scales, leaps, a trill, detached notes, an octave slur) played three
   ways: by the fingers, by ideal fingers, and as crossfaded single-note samples (what a
   sample-based instrument does).

Writes reports/woodwind/chalumeau/ (WAVs at -20 LUFS dry and through the EMT 140 plate,
spectrograms, transitions_to_A3.png and _waveforms.png, summary.json). ~6 minutes.

    uv run --extra listen python scripts/chalumeau_transitions.py [--only transitions|takes|phrase]
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from varimu.woodwind import chalumeau as ch  # noqa: E402
from varimu.woodwind import study  # noqa: E402


def instrument() -> study.Instrument:
    geo = ch.tune()
    return study.Instrument(
        name="chalumeau",
        perform=ch.perform,
        simulate=lambda ctl: ch.simulate(geo, ctl),
        hole_b_m=np.full(ch.N_HOLES, ch.HOLE_RADIUS_M),
        hole_names=[f"hole {k}" for k in range(ch.N_HOLES)],
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", nargs="*", choices=["transitions", "takes", "phrase"])
    args = ap.parse_args()
    only = set(args.only or ["transitions", "takes", "phrase"])
    t0 = time.perf_counter()
    inst = instrument()
    geo = ch.tune(verbose=False)
    summary: dict = {"geometry": {"bore_m": geo.bore_m, "holes_m": list(geo.holes_m)}}
    takes: list[dict] = []
    if "transitions" in only:
        print("transitions into A3:", flush=True)
        summary["transitions_to_A3"] = study.run_transitions(
            inst,
            57,
            [
                ("from D3 (4 fingers lift)", 50, False),
                ("from G3 (1 finger lifts)", 55, False),
                ("from B3 (1 finger falls)", 59, False),
                ("from D4 (3 fingers fall)", 62, False),
                ("tongued from silence", None, False),
                ("from D3, ideal fingers", 50, True),
                ("from D4, ideal fingers", 62, True),
            ],
            takes,
            "transitions_to_A3",
        )
    if "takes" in only:
        print("D3 -> A3, five takes:", flush=True)
        summary["D3_to_A3_takes"] = study.run_takes(inst, 50, 57, takes, "D3_to_A3_five_takes")
    if "phrase" in only:
        print("the phrase:", flush=True)
        up = list(ch.SCALE)
        phrase = (
            study.Phrase()
            .legato(up + up[-2::-1], 0.22)
            .rest(0.25)
            .legato([50, 57, 62, 57, 50], 0.35)
            .rest(0.25)
            .legato([55, 57] * 6, 0.075)
            .rest(0.25)
            .detached([57, 54, 50], 0.22, 0.1)
            .rest(0.2)
            .legato([50, 62], 0.4, 0.75)
            .hold_last(1.0)
        )
        summary["phrase"] = study.run_phrase(inst, phrase, takes)
    summary["compute_s"] = round(time.perf_counter() - t0, 1)
    path = study.write_summary(inst, summary, takes, merge=bool(args.only))
    print(f"done in {summary['compute_s']} s -> {path.parent}")


if __name__ == "__main__":
    main()
