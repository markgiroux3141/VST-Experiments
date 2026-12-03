"""A piece played by the measured player (docs/FLUTE_PLAN.md "FL2: the measured player").

The score (a LilyPond movement, ``varimu.performance.score``) -> the interpretation
(``varimu.performance.rules``: breaths, tempo, dynamics, ornaments, vibrato; the style measured
on Goff's BWV 1013 at the piece's tempo) -> the flute's player (``varimu.woodwind.flute_player``)
-> the jet, one simulation per phrase in parallel. The render is then measured exactly as the
real performances were (``flute_performance_measure.py``'s pipeline) and compared with them.

    uv run --extra listen python scripts/flute_play.py --piece sarabande [--bars 1 16]
        [--emb SEARCHES] [--flute PATH] [--tempo 0.82] [--seed 1] [--tag _x] [--no-vibrato]
        [--set VIB_DRIVE=0.05 ...]

The flute is the main flute (config/woodwind/flute.json) unless ``--emb`` names searches, or
``--flute PATH`` names a candidate flute's config (``flute_drive_search.py --choose``'s).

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
# The flute played: the main flute (config/woodwind/flute.json, ``flute.main_flute``), since
# 2026-12-02 Claude Fable 5.2's approved take sarabande_ern_level2 (docs/fable/FLUTE_TONE_FABLE.md):
# the jet's measured growth, its cells and register floors. The tone round's flute ("now", search
# v8) and the one before it ("b", search v5 over v4a) are gone (the user: the new one is "superior
# in every way"). ``--emb`` plays a search's cells on its own jet constants instead, for studies.


def use_main() -> tuple[fp.Cells, dict]:
    """The main flute in this process (module state: pool workers call it too): the jet's
    constants, the player's breath line and floors; returns its cells and its "global" (the jet's
    constants and the turbulence, a search's way)."""
    main = fl.main_flute()
    main.apply_jet()
    fp.BREATH_FROM_CELLS = main.breath_from_cells
    fp.P_RANGE = main.p_range
    fp.FLOORS = dict(main.floors)
    fp.BREATH = main.breath
    if main.vibrato:  # the flute's own vibrato split (else flute_player's defaults)
        fp.VIB_BREATH = main.vibrato.get("breath", fp.VIB_BREATH)
        fp.VIB_DRIVE = main.vibrato.get("drive", fp.VIB_DRIVE)
    return fp.Cells(dict(main.cells)), {**main.jet, "turb": main.turb}


# A piece's base dynamic, as the soft / loud blend's share (``flute_player.Blend``; HANDOFF step
# 4: "a piece has a base dynamic"). design: read from the pieces' character (the Sarabande p to
# mp, the Bourree a dance, mf).
PIECE_BASE = {"sarabande": 0.35, "bouree": 0.7}


def cells_for(emb: str | None) -> tuple[fp.Cells | fp.Blend, dict]:
    """The main flute (``emb`` None), else a search's cells with its jet constants set over the
    main flute's; ``blend:SOFT:LOUD:BASE`` blends two searches' cells by dynamic."""
    cells, glob = use_main()
    if emb and emb.startswith("blend:"):
        _, soft, loud, base = emb.split(":")
        a, glob = load_cells(soft)
        b, _ = load_cells(loud)
        for c in fe.CONSTS:
            if c in glob:
                setattr(jet, c, glob[c])
        return fp.Blend(a, b, float(base)), glob
    if emb:
        cells, glob = load_cells(emb)
        for c in fe.CONSTS:
            if c in glob:
                setattr(jet, c, glob[c])
    return cells, glob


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
    k, phrase, emb, style, seed, vib, sets = args
    cells, glob = cells_for(emb)
    for name, value in sets.items():  # ``--set``: the player's constants, ``jet.NAME`` the jet's
        mod, key = (jet, name[4:]) if name.startswith("jet.") else (fp, name)
        if not hasattr(mod, key):
            raise AttributeError(f"--set {name}: no such constant")
        setattr(mod, key, value)
    main = fl.main_flute()
    drive = fp.Drive(main.drive, main.drive_line) if emb is None and main.drive else None
    ctl = fp.controls(phrase, cells, style, seed + k, float(glob.get("turb", 0.003)), vib,
                      drive=drive)  # fmt: skip
    return k, jet.simulate(fl.pearl_pf661(), ctl, seed=seed + k)["radiated"]


def score_notes(piece: str, bars: tuple[int, int] | None) -> list[score.Note]:
    sfile, mname, _, _ = fpm.PIECES[piece]
    mv = score.lilypond_movements((fpm.SCORES / sfile).read_text(encoding="utf-8"))[mname]
    notes = mv.unfold(tuple([False] * mv.n_repeats))
    if bars:
        notes = [n for n in notes if bars[0] <= max(n.bar, 1) <= bars[1]]
    return notes


def play(notes, style, emb, seed, vib, sets=None) -> tuple[np.ndarray, list[rules.Played]]:
    played = rules.interpret(notes, style, seed)
    phrases: dict[int, list[rules.Played]] = {}
    for p in played:
        phrases.setdefault(p.phrase, []).append(p)
    keys = sorted(phrases)
    with ProcessPoolExecutor(min(len(keys), fe.WORKERS)) as ex:
        jobs = [(k, phrases[k], emb, style, seed, vib, sets or {}) for k in keys]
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
    ap.add_argument(
        "--emb", default=None, help="searches, comma-separated (default: the main flute's cells)"
    )
    ap.add_argument(
        "--blend",
        nargs=2,
        default=None,
        metavar=("SOFT", "LOUD"),
        help="two searches blended by the notes' dynamics (flute_player.Blend)",
    )
    ap.add_argument("--base", type=float, default=None,
                    help="the blend's base share (default: PIECE_BASE's)")  # fmt: skip
    ap.add_argument("--tempo", type=float, default=None, help="s per quarter (default Goff's)")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--tag", default="")
    ap.add_argument(
        "--flute", type=Path, default=None, help="a candidate flute config (for the main one's)"
    )
    ap.add_argument("--no-vibrato", action="store_true")
    ap.add_argument("--set", nargs="*", default=[], metavar="NAME=VALUE",
                    help="flute_player constants for this render (VIB_DRIVE=0.05), jet.NAME "
                         "the jet's (jet.JET_NOISE_STROUHAL=32000)")  # fmt: skip
    a = ap.parse_args()
    if a.flute:  # pool workers inherit the environment
        os.environ[fl.CONFIG_ENV] = str(a.flute.resolve())
        fl.main_flute.cache_clear()
    notes = score_notes(a.piece, tuple(a.bars) if a.bars else None)
    ref = json.loads((fpm.OUT / f"{a.piece}.json").read_text(encoding="utf-8"))
    bar_q = 4 * ref["time_sig"][0] / ref["time_sig"][1]
    tempo = a.tempo or analysis.analyse(ref["notes"], bar_q)["s_per_quarter"]
    style = rules.style_for(tempo)
    emb = a.emb
    if a.blend:
        base = a.base if a.base is not None else PIECE_BASE.get(a.piece, 0.5)
        emb = f"blend:{a.blend[0]}:{a.blend[1]}:{base}"
    sets = {k: float(v) for k, v in (s.split("=", 1) for s in a.set)}
    x, played = play(notes, style, emb, a.seed, not a.no_vibrato, sets)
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
        "piece": a.piece, "bars": a.bars, "emb": emb or f"main ({fl.config_path()})",
        "seed": a.seed, "set": sets,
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
