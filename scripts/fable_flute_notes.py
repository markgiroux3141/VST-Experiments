"""A played passage note by note beside Goff's recording of the same notes
(docs/fable/FLUTE_TONE_FABLE.md "A metric that tracks the ear").

    uv run --extra fast --extra listen python scripts/fable_flute_notes.py --piece bouree
        [--take NAME=WAV ...] [--at 24.5 25.5]

The model's notes are where the interpretation put them (``rules.interpret``, the take's seed:
the renders' own timeline), Goff's where the alignment found them
(reports/woodwind/flute/performance/<piece>.json). Each note of 0.13 s and longer is read at
its own pitch (``tone.note``): harmonics to 16 kHz, the noise between them, the half-harmonics
(the octave below under the note). Writes reports/woodwind/fable/flute_tone/notes_<piece>.json
and prints the registers' medians and, with ``--at``, the model's notes in a time span.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import fable_flute_survey as sv  # noqa: E402
import flute_performance_measure as fpm  # noqa: E402
import flute_play as fplay  # noqa: E402

from varimu.performance import analysis, rules  # noqa: E402
from varimu.woodwind.air import hz  # noqa: E402
from varimu.woodwind.fable import tone  # noqa: E402

OUT = sv.OUT
KEYS = ("t1", "t2", "t3", "odd_even_db", "above_3k_db", "above_5k_db", "upper_re_body_db",
        "noise_total_db", "sub_db", "level_db")  # fmt: skip


def timeline(piece: str, seed: int = 1) -> list[rules.Played]:
    """The player's notes as ``flute_play`` places them (the same seed and style)."""
    notes = fplay.score_notes(piece, None)
    ref = json.loads((fpm.OUT / f"{piece}.json").read_text(encoding="utf-8"))
    bar_q = 4 * ref["time_sig"][0] / ref["time_sig"][1]
    tempo = analysis.analyse(ref["notes"], bar_q)["s_per_quarter"]
    return rules.interpret(notes, rules.style_for(tempo), seed)


def model_notes(wav: Path, played: list[rules.Played]) -> list[dict]:
    spec = tone.stft(tone.load(wav))
    out = []
    for k, p in enumerate(played):
        d = tone.note(spec, p.onset_s, p.onset_s + p.dur_s, hz(p.midi))
        if d is None:
            continue
        out.append(
            {
                "k": k,
                "i": int(p.source.index) if p.source else -1,
                "midi": int(p.midi),
                "t_s": float(p.onset_s),
                "dur_s": float(p.dur_s),
                "dyn_db": float(p.dyn_db),
                "tongued": bool(p.tongued),
                "vibrato": bool(p.vibrato),
                **d,
            }
        )
    return out


def goff_notes(piece: str) -> list[dict]:
    ref = json.loads((fpm.OUT / f"{piece}.json").read_text(encoding="utf-8"))
    spec = tone.stft(tone.load(fpm.REC / fpm.PIECES[piece][2]))
    tune = float(ref.get("tuning_semitones", 0.0))
    out = []
    for r in ref["notes"]:
        if not r["found"]:
            continue
        d = tone.note(spec, r["onset_s"], r["offset_s"], hz(r["midi"]) * 2 ** (tune / 12))
        if d is None:
            continue
        out.append({"i": r["i"], "rep": r["rep"], "midi": r["midi"], "t_s": r["onset_s"],
                    "dur_s": r["offset_s"] - r["onset_s"], **d})  # fmt: skip
    return out


def medians(rows: list[dict], lo: int, hi: int) -> dict:
    sub = [r for r in rows if lo <= r["midi"] <= hi]
    if not sub:
        return {}
    out = {k: float(np.median([r[k] for r in sub])) for k in KEYS}
    out["n"] = len(sub)
    out["h_db"] = np.round(np.median([r["h_db"][:10] for r in sub], axis=0), 1).tolist()
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--piece", default="bouree", choices=("sarabande", "bouree"))
    ap.add_argument("--take", nargs="*", default=None, help="NAME=WAV (default: the player's)")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--at", type=float, nargs=2, default=None)
    a = ap.parse_args()
    takes = dict(t.split("=", 1) for t in a.take) if a.take else {
        "now": str(sv.PLAYER / f"{a.piece}.wav"),
        **({"b": str(sv.PLAYER / "sarabande_b.wav")} if a.piece == "sarabande" else {}),
    }  # fmt: skip
    played = timeline(a.piece, a.seed)
    res = {"goff": goff_notes(a.piece)}
    for name, wav in takes.items():
        res[name] = model_notes(Path(wav), played)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"notes_{a.piece}.json").write_text(json.dumps(res, indent=0), encoding="utf-8")
    for rname, lo, hi in sv.REGISTERS:
        print(f"\n=== {rname} ===")
        print(f"{'take':8s}  n " + " ".join(f"{k[:10]:>10s}" for k in KEYS))
        for name, rows in res.items():
            m = medians(rows, lo, hi)
            if m:
                print(f"{name:8s} {m['n']:3d} " + " ".join(f"{m[k]:10.2f}" for k in KEYS))
                print(f"{'':13s}h1-h10 " + " ".join(f"{v:6.1f}" for v in m["h_db"]))
    if a.at:
        for name, rows in res.items():
            if name == "goff":
                continue
            print(f"\n{name}: notes sounding {a.at[0]}-{a.at[1]} s")
            for r in rows:
                if r["t_s"] + r["dur_s"] > a.at[0] and r["t_s"] < a.at[1]:
                    print(f"  {r['t_s']:6.2f} s {sv.name_of(r['midi']):4s} {r['dur_s']:.2f} s dyn "
                          f"{r['dyn_db']:+.1f} {r['cents']:+4.0f} c sub {r['sub_db']:6.1f} "
                          f"t1 {r['t1']:.2f} >3k {r['above_3k_db']:6.1f} up/body "
                          f"{r['upper_re_body_db']:6.1f} noise {r['noise_total_db']:6.1f} "
                          f"h {np.round(r['h_db'][:8]).astype(int).tolist()}")  # fmt: skip


if __name__ == "__main__":
    main()
