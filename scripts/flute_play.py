"""A piece played by the measured player (docs/FLUTE_PLAN.md "FL2: the measured player").

The score (a LilyPond movement, ``varimu.performance.score``) -> the interpretation
(``varimu.performance.rules``: breaths, tempo, dynamics, ornaments, vibrato; the style measured
on Goff's BWV 1013 at the piece's tempo) -> the flute's player (``varimu.woodwind.flute_player``)
-> the jet, one simulation per phrase in parallel. The render is then measured exactly as the
real performances were (``flute_performance_measure.py``'s pipeline) and compared with them.

    uv run --extra listen python scripts/flute_play.py --piece sarabande [--bars 1 16]
        [--tone now|b] [--emb SEARCHES] [--tempo 0.82] [--seed 1] [--tag _b] [--no-vibrato]

Writes reports/woodwind/flute/player/<piece><tag>.wav (dry, 1 m at 45 deg), _plate.wav (the EMT
140), .png, and <piece><tag>.json (the interpretation and the measured comparison).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import flute_embouchure as fe  # noqa: E402
import flute_performance_measure as fpm  # noqa: E402

from varimu.performance import align, analysis, rules, score  # noqa: E402
from varimu.woodwind import flute as fl  # noqa: E402
from varimu.woodwind import flute_player as fp  # noqa: E402
from varimu.woodwind import jet  # noqa: E402
from varimu.woodwind.air import FS_SIM  # noqa: E402

OUT = fpm.OUT.parent / "player"
# The embouchure cells: search v7x (2026-12-02: the lip-jet profile 1.3, the aim to 1.0 h and the
# breath to 2.2 x, chosen on the resolved harmonics h1-h5; its "global" sets B_OVER_H 1.3).
# Before: v5 for C5-D6 over v4a (the user's "B").
# Since the jet's saturation and pulsed noise (same day): search v8, the same grid and weights.
EMB = "search_v8"
# Tone profiles (2026-12-02): the flute as it is ("now": the tone round's jet, search v8, the breath
# line from the cells) and as it was before the tone round ("b": the user's chosen "B" with the
# player and the register floors; the user heard the tone round as worse "in a lot of places").
# Each sets the jet's constants over the search's, the cells, the breath line, its own floors.
FLOORS_DIR = Path(__file__).resolve().parents[1] / "reports" / "woodwind" / "flute" / "player"
TONES = {
    "now": {"emb": "search_v8", "jet": {}, "breath_from_cells": True, "p_max": 2.2,
            "floors": "register_floor.json"},
    "b": {"emb": "search_v5,search_v4a",
          "jet": {"B_OVER_H": 0.75, "JET_NOISE": 0.0, "ETA_SAT": 0.0, "JET_NOISE_PULSED": False},
          "breath_from_cells": False, "p_max": 1.5, "floors": "register_floor_b.json"},
}  # fmt: skip


def apply_tone(name: str) -> str:
    """Sets a tone profile in this process (module state: pool workers call it too); returns its
    cells."""
    t = TONES[name]
    for k, v in t["jet"].items():
        setattr(jet, k, v)
    fp.BREATH_FROM_CELLS = t["breath_from_cells"]
    fp.P_RANGE = (fp.P_RANGE[0], t["p_max"])
    path = FLOORS_DIR / t["floors"]
    if path.exists():
        fp.use_floors(path)
    return t["emb"]


def load_cells(names: str) -> tuple[fp.Cells, dict]:
    """Cells from comma-separated searches, the first holding a note wins; the jet's constants
    from the first (the searches must share them)."""
    cells: dict[int, dict] = {}
    glob = None
    for name in names.split(","):
        res = json.loads((fe.OUT / f"{name}.json").read_text(encoding="utf-8"))
        glob = glob if glob is not None else res.get("global", fe.GLOBAL)
        for v in res["notes"].values():
            if v and int(v["final"]["midi"]) not in cells:
                cells[int(v["final"]["midi"])] = v["final"]
    return fp.Cells(cells), glob


def _phrase(args) -> tuple[int, np.ndarray]:
    k, phrase, emb, style, seed, vib, tone = args
    cells, glob = load_cells(emb)
    for c in fe.CONSTS:
        if c in glob:
            setattr(jet, c, glob[c])
    apply_tone(tone)
    ctl = fp.controls(phrase, cells, style, seed + k, float(glob.get("turb", 0.003)), vib)
    return k, jet.simulate(fl.pearl_pf661(), ctl, seed=seed + k)["radiated"]


def score_notes(piece: str, bars: tuple[int, int] | None) -> list[score.Note]:
    sfile, mname, _, _ = fpm.PIECES[piece]
    mv = score.lilypond_movements((fpm.SCORES / sfile).read_text(encoding="utf-8"))[mname]
    notes = mv.unfold(tuple([False] * mv.n_repeats))
    if bars:
        notes = [n for n in notes if bars[0] <= max(n.bar, 1) <= bars[1]]
    return notes


def play(notes, style, emb, seed, vib, tone="now") -> tuple[np.ndarray, list[rules.Played]]:
    played = rules.interpret(notes, style, seed)
    phrases: dict[int, list[rules.Played]] = {}
    for p in played:
        phrases.setdefault(p.phrase, []).append(p)
    keys = sorted(phrases)
    with ProcessPoolExecutor(min(len(keys), fe.WORKERS)) as ex:
        jobs = [(k, phrases[k], emb, style, seed, vib, tone) for k in keys]
        out = dict(ex.map(_phrase, jobs))
    end = played[-1].onset_s + played[-1].dur_s + fp.TAIL_S + 0.1
    x = np.zeros(int(end * FS_SIM) + 1)
    for k in keys:
        i0 = int(round(phrases[k][0].onset_s * FS_SIM))
        seg = out[k][: x.size - i0]
        x[i0 : i0 + seg.size] += seg
    return x, played


def compare(x: np.ndarray, notes: list[score.Note], bar_q: float, ref_rows: list[dict]) -> dict:
    """The render measured as the recordings were, beside the recording's same notes."""
    tr = align.pitch_track(x, FS_SIM)
    al = align.align_notes(tr, notes)
    ms = align.measure(tr, al)
    rows = [fpm.row(m) for m in ms]
    mine = analysis.analyse(rows, bar_q)
    theirs = analysis.analyse(ref_rows, bar_q) if ref_rows else {}
    return {"model": mine, "reference": theirs}


def main() -> None:
    from scipy import signal

    from varimu.invented import common

    ap = argparse.ArgumentParser()
    ap.add_argument("--piece", default="sarabande", choices=list(fpm.PIECES))
    ap.add_argument("--bars", type=int, nargs=2, default=None)
    ap.add_argument("--tone", default="now", choices=sorted(TONES), help="the tone profile")
    ap.add_argument("--emb", default=None, help="searches, comma-separated (default: the tone's)")
    ap.add_argument("--tempo", type=float, default=None, help="s per quarter (default Goff's)")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--tag", default="")
    ap.add_argument("--no-vibrato", action="store_true")
    a = ap.parse_args()
    notes = score_notes(a.piece, tuple(a.bars) if a.bars else None)
    ref = json.loads((fpm.OUT / f"{a.piece}.json").read_text(encoding="utf-8"))
    bar_q = 4 * ref["time_sig"][0] / ref["time_sig"][1]
    tempo = a.tempo or analysis.analyse(ref["notes"], bar_q)["s_per_quarter"]
    style = rules.style_for(tempo)
    emb = a.emb or apply_tone(a.tone)
    apply_tone(a.tone)
    x, played = play(notes, style, emb, a.seed, not a.no_vibrato, a.tone)
    # Goff's same notes (his first time through, the bars asked for).
    ref_rows = [
        r
        for r in ref["notes"]
        if r["rep"] == 0 and (not a.bars or a.bars[0] <= max(r["bar"], 1) <= a.bars[1])
    ]
    cmp_ = compare(x, notes, bar_q, ref_rows if len(ref_rows) == len(notes) else [])
    name = a.piece + (f"_bars{a.bars[0]}-{a.bars[1]}" if a.bars else "") + a.tag
    y = signal.resample_poly(x, common.FS, int(FS_SIM))
    OUT.mkdir(parents=True, exist_ok=True)
    common.finish("player", name, y, root=OUT.parent)
    res = {
        "piece": a.piece, "bars": a.bars, "emb": emb, "tone": a.tone, "seed": a.seed,
        "style": vars(style),
        "breaths_after": [i for i, p in enumerate(played) if p.breath_after],
        "seconds": x.size / FS_SIM, **cmp_,
    }  # fmt: skip
    (OUT / f"{name}.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    keys = ["s_per_quarter", "tempo_arch_pct", "final_ritard_pct", "note_timing_robust_pct",
            "breaths", "phrase_s_median", "level_contour_rms_db", "level_note_rms_db",
            "level_arch_db", "vibrato_cents_rms", "vibrato_hz", "vibrato_level_db_rms"]  # fmt: skip
    print(f"{name}: {x.size / FS_SIM:.1f} s, {len(played)} played notes")
    for k in keys:
        m, r = cmp_["model"].get(k), cmp_["reference"].get(k)
        fm = lambda v: f"{v:8.2f}" if isinstance(v, float) else f"{v!s:>8}"  # noqa: E731
        print(f"  {k:26s} model {fm(m)}  Goff {fm(r) if r is not None else '      -'}")


if __name__ == "__main__":
    main()
