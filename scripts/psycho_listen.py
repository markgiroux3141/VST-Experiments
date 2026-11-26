"""Blind pair tests for docs/PSYCHOACOUSTIC_DEVICES.md's PA4 and PA2 (headphones or speakers).

--test pa4: each trial plays the dry excerpt and one treated variant, both matched by a hearing
  model's loudness, in random order. Press 1 or 2 for the one that sounds like the LOUDER
  PERFORMANCE: closer, played or sung harder, a bigger sound in the room. Not which is turned
  up (they are matched): which was louder where it was recorded.
--test pa2: each trial plays the same excerpt through the ladder release and the single-pole
  release with the same mean gain reduction and LUFS, in random order. Press 1 or 2 for the
  one whose level moves LESS (less pumping, breathing, ducking).

R plays the pair again, Q stops (the answers so far are kept). Answers go to
data/judgments/psycho/<test>-<time>.json (never committed); the summary is printed at the end.

    uv run --extra listen --extra psycho --with sounddevice python scripts/psycho_listen.py \\
        --test pa4|pa2 [--repeats 2] [--seconds 4]

Run scripts/pa4_loudness_signature.py / pa2_masked_release.py first (they write the audio).
PA4's treatments assume playback at ~65 dB SPL: set the volume during the level check to a
quiet, comfortable level, about a conversation, and leave it there.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
AUDIO = ROOT / "reports" / "psychoacoustic"
TESTS = {
    "pa4": {
        "reference": "dry",
        "variants": ["contour", "reflex", "ear", "compressor", "saturation", "bright"],
        "clips": ["drums", "mix", "vocal", "bass"],
        "question": "which is the LOUDER PERFORMANCE (closer / played harder)?",
    },
    "pa2": {
        "reference": "exp_matched",
        "variants": ["ladder"],
        "clips": ["kick_pad", "drums", "mix", "vocal", "bass"],
        "question": "which PUMPS LESS (its level moves less)?",
    },
}


def key() -> str:
    try:
        import msvcrt

        while True:
            c = msvcrt.getwch().lower()
            if c in "12rq":
                return c
    except ImportError:
        return (input("> ").strip().lower() or "r")[0]


def load(test: str, clip: str, variant: str, seconds: float, out_fs: int) -> np.ndarray:
    import soundfile as sf
    from scipy.signal import resample_poly

    y, fs = sf.read(AUDIO / test / "audio" / clip / f"{variant}.wav", dtype="float32")
    y = y[: int(seconds * fs)].copy()
    fade = int(0.03 * fs)
    y[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
    if out_fs != fs:
        from fractions import Fraction

        q = Fraction(out_fs, fs).limit_denominator(1000)
        y = resample_poly(y, q.numerator, q.denominator).astype(np.float32)
    return y


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--test", choices=list(TESTS), required=True)
    ap.add_argument("--repeats", type=int, default=2)
    ap.add_argument("--seconds", type=float, default=4.0)
    ap.add_argument("--seed", type=int, default=None)
    args = ap.parse_args(argv)
    import sounddevice as sd

    spec = TESTS[args.test]
    out_fs = int(sd.query_devices(kind="output")["default_samplerate"])
    clips = [c for c in spec["clips"] if (AUDIO / args.test / "audio" / c).exists()]
    if not clips:
        sys.exit(f"no audio in {AUDIO / args.test / 'audio'}: run the test's script first")
    sounds = {
        (c, v): load(args.test, c, v, args.seconds, out_fs)
        for c in clips
        for v in [spec["reference"], *spec["variants"]]
    }
    gap = np.zeros(int(0.5 * out_fs), dtype=np.float32)
    seed = args.seed if args.seed is not None else int(time.time())
    rng = np.random.default_rng(seed)
    trials = [
        (c, v, bool(rng.integers(2)))
        for c in clips
        for v in spec["variants"]
        for _ in range(args.repeats)
    ]
    rng.shuffle(trials)

    print(f"\nlevel check: {clips[0]}, reference. Set a quiet, comfortable volume and leave it.")
    sd.play(sounds[clips[0], spec["reference"]], out_fs, blocking=True)
    print(f"\n{len(trials)} trials: {spec['question']}  1 / 2, R again, Q stop.\n")
    answers = []
    for i, (clip, v, variant_first) in enumerate(trials):
        a, b = (v, spec["reference"]) if variant_first else (spec["reference"], v)
        pair = np.concatenate([sounds[clip, a], gap, sounds[clip, b]])
        while True:
            print(f"[{i + 1}/{len(trials)}] ", end="", flush=True)
            sd.play(pair, out_fs, blocking=True)
            c = key()
            if c != "r":
                break
            print("again")
        if c == "q":
            print("stopped")
            break
        chose = a if c == "1" else b
        print(c)
        answers.append(
            {"clip": clip, "variant": v, "first": a, "chose": chose, "chose_variant": chose == v}
        )
    out = ROOT / "data" / "judgments" / "psycho"
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{args.test}-{time.strftime('%Y%m%d-%H%M%S')}.json"
    path.write_text(
        json.dumps(
            {"test": args.test, "seed": seed, "seconds": args.seconds, "answers": answers}, indent=1
        )
    )
    print(f"\nsaved {path}\n")
    summarize(answers, spec)


def summarize(answers: list[dict], spec: dict) -> None:
    from scipy.stats import binomtest

    ref = spec["reference"]
    print(f"how often the variant was chosen over {ref} (50% = no difference; p two-sided)")
    for v in spec["variants"]:
        a = [r for r in answers if r["variant"] == v]
        if not a:
            continue
        k = sum(r["chose_variant"] for r in a)
        p = binomtest(k, len(a)).pvalue
        per_clip = []
        for c in spec["clips"]:
            rc = [r for r in a if r["clip"] == c]
            if rc:
                per_clip.append(f"{c} {sum(r['chose_variant'] for r in rc)}/{len(rc)}")
        per = ", ".join(per_clip)
        print(f"  {v:12s} {k:2d}/{len(a):<2d} {k / len(a):4.0%}  p {p:.3f}   ({per})")


if __name__ == "__main__":
    main()
