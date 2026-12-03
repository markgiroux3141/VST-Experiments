"""The flute's tone, frame by frame: the model's passages beside real flutes
(docs/fable/FLUTE_TONE_FABLE.md).

    uv run --extra fast --extra listen python scripts/flute_tone_survey.py [--only NAME ...]
    uv run --extra fast --extra listen python scripts/flute_tone_survey.py --table

Every source is measured the same way (``varimu.woodwind.flute_tone``: steady frames pooled per
note), so a model passage, Goff's recording of the same piece and anechoic single notes compare
note by note. Writes reports/woodwind/flute/tone/survey.json; ``--table`` prints the
comparison from it.
"""

from __future__ import annotations

import argparse
import json
import os
import re
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

from varimu.woodwind import flute_tone as tone  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "reports" / "woodwind" / "flute" / "tone"
FABLE = REPO / "reports" / "woodwind" / "fable" / "flute_tone"  # the discovery's record
SAMPLES = REPO / "real instrument samples"
PLAYER = REPO / "reports" / "woodwind" / "flute" / "player"
COMMONS = SAMPLES / "Commons flute solo"
_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


def name_of(m: int) -> str:
    return f"{_NAMES[m % 12]}{m // 12 - 1}"


def _midi(name: str, octave: int) -> int:
    return 12 * (octave + 1) + _NAMES.index(name)


# Passages and scale files: every steady frame pooled per note.
PASSAGES = {
    "model_sarabande": PLAYER / "sarabande.wav",
    "model_bouree": PLAYER / "bouree.wav",
    "goff_sarabande": COMMONS / "Bach - Partita For Solo Flute - Modern Flute - 3. Sarabande.ogg",
    "goff_bouree": COMMONS / "Bach - Partita For Solo Flute - Modern Flute - 4. Bouree.ogg",
    "goff_allemande": COMMONS / "Bach - Partita For Solo Flute - Modern Flute - 1. Allemande.ogg",
    "syrinx": COMMONS / "Debussy - Syrinx.ogg",
}
IOWA = SAMPLES / "Iowa MIS flute"


def _iowa(kind: str, dyn: str) -> list[Path]:
    return sorted(IOWA.glob(f"Flute.{kind}.{dyn}.*.aiff"))


def measure_passage(path: str) -> dict:
    x = tone.load(path)
    return tone.by_note(tone.frames(x))


def measure_files(paths: list[str]) -> dict:
    """Several files' frames pooled per note (a set of scale files)."""
    out: dict[int, dict] = {}
    for p in paths:
        for m, d in tone.by_note(tone.frames(tone.load(p)), tuning=0.0).items():
            if m not in out or d["frames"] > out[m]["frames"]:
                out[m] = d
    return out


def measure_singles(items: list[tuple[int, str]]) -> dict:
    """One file per note: the note's own frames (the file's strongest note within a semitone)."""
    out: dict[int, dict] = {}
    for m, p in items:
        try:
            notes = tone.by_note(tone.frames(tone.load(p)), tuning=0.0)
        except Exception:  # noqa: BLE001  (an unreadable file is skipped)
            continue
        cand = [k for k in notes if abs(k - m) <= 1]
        if cand and m not in out:
            out[m] = notes[min(cand, key=lambda k: abs(k - m))]
    return out


def tinysol(dyn: str) -> list[tuple[int, str]]:
    out = []
    for f in sorted((SAMPLES / "TinySOL flute").glob(f"Fl-ord-*-{dyn}-*.wav")):
        mt = re.match(r"Fl-ord-([A-G]#?)(\d)-", f.name)
        if mt:
            out.append((_midi(mt.group(1), int(mt.group(2))), str(f)))
    return out


def philharmonia(dyn: str) -> list[tuple[int, str]]:
    out = []
    for f in sorted((SAMPLES / "Philharmonia flute" / "flute").glob("flute_*_normal.mp3")):
        mt = re.match(r"flute_([A-G]s?)(\d)_(1|15)_(\w[\w-]*)_normal", f.name)
        if mt and mt.group(4) == dyn:
            out.append((_midi(mt.group(1).replace("s", "#"), int(mt.group(2))), str(f)))
    return out


def jobs() -> dict[str, tuple]:
    j: dict[str, tuple] = {k: (measure_passage, str(v)) for k, v in PASSAGES.items()}
    for kind in ("nonvib", "vib"):
        for dyn in ("pp", "mf", "ff"):
            j[f"iowa_{kind}_{dyn}"] = (measure_files, [str(p) for p in _iowa(kind, dyn)])
    for dyn in ("pp", "mf", "ff"):
        j[f"tinysol_{dyn}"] = (measure_singles, tinysol(dyn))
    for dyn, word in (("pp", "pianissimo"), ("mf", "mezzo-forte"), ("ff", "forte")):
        j[f"philharmonia_{dyn}"] = (measure_singles, philharmonia(word))
    return j


def _run(item: tuple) -> tuple[str, dict]:
    name, (fn, arg) = item
    return name, fn(arg)


# --- the table -----------------------------------------------------------------------------

REGISTERS = (("C4-B4", 60, 71), ("C5-F#5", 72, 78), ("G5-B5", 79, 83), ("C6-E6", 84, 88))
KEYS = (
    "t1", "t2", "t3", "centroid_h", "odd_even_db", "above_2k_db", "above_3k_db", "above_5k_db",
    "upper_re_body_db", "noise_total_db", "jitter_c", "vib_c", "shimmer_h1_db", "shimmer_up_db",
    "vib_h1_db", "vib_up_db", "bright_per_c",
)  # fmt: skip


def pooled(notes: dict, lo: int, hi: int, key: str) -> float:
    """The median over a register's notes (weighting each note alike)."""
    v = [d[key] for m, d in notes.items() if lo <= int(m) <= hi and key in d]
    return float(np.median(v)) if v else float("nan")


def pooled_h(notes: dict, lo: int, hi: int, n: int = 12) -> list[float]:
    rows = [d["h_db"][:n] for m, d in notes.items() if lo <= int(m) <= hi]
    return np.round(np.median(rows, axis=0), 1).tolist() if rows else []


def table(res: dict, sources: list[str] | None = None) -> None:
    sources = sources or list(res)
    for rname, lo, hi in REGISTERS:
        print(f"\n=== {rname} ===")
        print(f"{'source':24s} n  " + " ".join(f"{k[:9]:>9s}" for k in KEYS))
        for s in sources:
            notes = res.get(s, {})
            n = sum(1 for m in notes if lo <= int(m) <= hi)
            if not n:
                continue
            print(f"{s:24s} {n:2d} " + " ".join(f"{pooled(notes, lo, hi, k):9.2f}" for k in KEYS))
        print("  harmonics h1..h12 re h1 (median over the register's notes):")
        for s in sources:
            h = pooled_h(res.get(s, {}), lo, hi)
            if h:
                print(f"  {s:24s} " + " ".join(f"{v:6.1f}" for v in h))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--table", action="store_true")
    ap.add_argument("--extra", nargs="*", default=[], help="NAME=PATH passages to add")
    a = ap.parse_args()
    path = OUT / "survey.json"
    res = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if not a.table:
        todo = jobs()
        for item in a.extra:
            k, v = item.split("=", 1)
            todo[k] = (measure_passage, v)
        if a.only is not None:
            todo = {
                k: v
                for k, v in todo.items()
                if k in a.only or k in [e.split("=")[0] for e in a.extra]
            }
        with ProcessPoolExecutor(6) as ex:
            for name, notes in ex.map(_run, todo.items()):
                res[name] = {str(m): d for m, d in notes.items()}
                print(f"{name}: {len(notes)} notes")
        OUT.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(res, indent=0), encoding="utf-8")
    table(res)


if __name__ == "__main__":
    main()
