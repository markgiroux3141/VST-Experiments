"""URMP's lyrical trumpet parts played on the trumpet from their scores (docs/TRUMPET_PLAN.md,
TP5 "Pieces"), beside URMP's own recordings of the same parts.

The score (``Sco_*.mid`` through ``varimu.performance.midi``: concert pitch, checked against the
recordings' annotations; the written lengths from the onsets, the export's humanized lengths and
velocities dropped; the printed scores ``Sco_*.pdf`` have ties and no slurs, so every note is
tongued as written, except the written-out trills, ``rules.written_trills``) -> the
interpretation (``rules.interpret``: breaths, tempo arch, final ritard, drift, onset noise, the
phrase's dynamic; the flute's measured styles at the piece's tempo, ``rules.style_for``, the tempo
URMP's player's, measured) -> the trumpet's line (``trumpet_player.LineNote`` in concert pitch,
each note its written length before a rest; no vibrato, as ``Habits``: URMP's trumpeters hardly
use any) -> ``trumpet_player.controls`` with the lyrical habits (``trumpet_player.LYRICAL``) ->
the trumpet (the two-dimensional lip, the steepening, the bell's BEM radiation at Iowa's point),
one simulation per breath-to-breath phrase, in parallel.

The render and URMP's recording are measured by the same functions: ``articulation`` (attacks,
endings, transitions, wander, swell, intonation; each on its own notes: the render's played notes,
URMP's annotations) and ``align`` + ``analysis`` against the score (tempo, breaths, timing, the
dynamic). URMP's parts were recorded in a treated 9 x 6 ft booth (an AT2020 ~4 ft in front; Li
et al. 2018, Fig. 4), playing along to a guide: their timing follows the guide.

Writes reports/woodwind/trumpet_pieces/<piece>.wav and <piece>_plate.wav (-20 LUFS),
<piece>_urmp.wav (the recording, the same span, -20 LUFS), <piece>_excerpt.wav /
<piece>_excerpt_plate.wav / <piece>_urmp_excerpt.wav (the first bars, for a quick A / B), .png,
and <piece>.json (the interpretation, both measurements side by side).

    uv run --extra fast --extra listen python scripts/trumpet_pieces.py [--only air ...]
        [--seed 1] [--workers 6]
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.invented import common  # noqa: E402
from varimu.performance import align, analysis, midi, rules  # noqa: E402
from varimu.performance import articulation as art  # noqa: E402
from varimu.performance.score import Note  # noqa: E402
from varimu.woodwind import lips, study  # noqa: E402
from varimu.woodwind import trumpet as tr  # noqa: E402
from varimu.woodwind import trumpet_lab as lab  # noqa: E402
from varimu.woodwind import trumpet_player as tp  # noqa: E402
from varimu.woodwind import trumpet_tension as tension  # noqa: E402
from varimu.woodwind.brass import FS_SIM  # noqa: E402

URMP = ROOT / "real instrument samples" / "URMP trumpet" / "Dataset"
# a variant ($VARIMU_TRUMPET) renders beside, in reports/woodwind/trumpet/<variant>_door/
OUT = ROOT / "reports" / "woodwind" / (
    f"trumpet/{lab.VARIANT}_door" if lab.VARIANT else "trumpet_pieces"
)  # fmt: skip
NAME = OUT.name  # common.finish writes to OUT.parent / NAME, i.e. OUT
# piece: (URMP folder, the part's file tag, the score's track index, the excerpt's bars)
PIECES = {
    "air": ("07_GString_tpt_tbn", "1_tpt_07_GString", 1, (1, 6)),
    "jesu": ("09_Jesus_tpt_vn", "1_tpt_09_Jesus", 1, (1, 8)),
    "arioso": ("42_Arioso_tpt_tpt_hn_tbn_tba", "1_tpt_42_Arioso", 1, (1, 8)),
}
LOW, HIGH = tr.NOTES[0], tr.NOTES[-1]  # the trumpet's concert range (written F#3-C6)
PRE_S = 0.25  # each phrase's simulation starts this long before its first onset
TAIL_S = 0.6
HEAD_S = 0.5  # silence before the first note in the output
FMIN_HZ, FMAX_HZ = 140.0, 1500.0  # the pitch tracks' range (concert E3 = 165 Hz)
# The legato tongue's depth (``Habits.tongue_depth``): set on the bench (docs/TRUMPET_PLAN.md
# TP5, "Soft playing"); provisional until then.
LEGATO_TONGUE = 0.5
# The soft takes' velocity (trumpet_lab.DYNAMICS): "p", about the breath of the soft door takes
# the user heard (2026-12-03, Fable's 1.5 x 7 Pa/Hz x f; docs/TRUMPET_PLAN.md "The door lip
# adopted")
SOFT_VEL = lab.DYNAMICS["p"]
ANALYSIS_KEYS = (
    "s_per_quarter", "tempo_wander_pct", "tempo_arch_pct", "final_ritard_pct",
    "note_timing_robust_pct", "note_timing_lag1", "breaths", "breath_taken_s_median",
    "breath_gap_s_median", "phrase_s_median", "level_contour_rms_db", "level_note_rms_db",
    "level_arch_db", "level_end_vs_start_db", "vibrato_notes", "vibrato_cents_rms",
)  # fmt: skip
ART_KEYS = ("rise_ms", "rise3_ms", "release_ms", "wander_cents", "level_wander_db", "swell_db",
            "settle_from_cents", "settle_ms", "scoop_cents")  # fmt: skip


def score_notes(piece: str) -> tuple[list[Note], float]:
    """The part's notes (concert pitch, written lengths, written-out trills marked) and the
    bar's length in quarters."""
    folder, _part, track, _bars = PIECES[piece]
    smf = midi.read(next((URMP / folder).glob("Sco_*.mid")))
    notes = rules.written_trills(smf.notes_of(smf.tracks[track]))
    lo, hi = min(n.midi for n in notes), max(n.midi for n in notes)
    if lo < LOW or hi > HIGH:
        raise ValueError(f"{piece}: {lo}-{hi} outside the trumpet's {LOW}-{HIGH}")
    num, den = (smf.time_sigs or [(0, 4, 4)])[0][1:]
    return notes, 4 * num / den


def urmp_audio(piece: str) -> tuple[np.ndarray, int, list[art.NoteIn]]:
    import soundfile as sf

    folder, part, _t, _b = PIECES[piece]
    x, fs = sf.read(URMP / folder / f"AuSep_{part}.wav")
    rows = []
    for line in (URMP / folder / f"Notes_{part}.txt").read_text(encoding="utf-8").split("\n"):
        f = line.split()
        if len(f) == 3:
            t, hz, d = map(float, f)
            rows.append(art.NoteIn(t, 69 + 12 * math.log2(hz / 440.0), d))
    return x, fs, rows


def row(m: align.Measured) -> dict:
    """A measured note as analysis.analyse's row (scripts/flute_performance_measure.py's)."""
    return {
        "i": m.note.index, "midi": m.note.midi, "onset_q": float(m.note.onset),
        "beats": float(m.note.beats), "bar": m.note.bar, "beat": float(m.note.beat),
        "slurred": m.note.slurred, "marks": sorted(m.note.marks), "block": m.note.block,
        "rep": m.note.rep, "rest_before_q": float(m.note.rest_before),
        "onset_s": m.onset_s, "offset_s": m.offset_s, "level_db": m.level_db,
        "cents": m.cents, "vib_cents": m.vib_cents, "vib_hz": m.vib_hz,
        "vib_level_db": m.vib_level_db, "found": m.found,
    }  # fmt: skip


def aligned(x: np.ndarray, fs: float, notes: list[Note]) -> list[dict]:
    """A performance aligned to the score's notes, measured note by note."""
    track = align.pitch_track(x, fs, fmin=FMIN_HZ, fmax=FMAX_HZ)
    return [row(m) for m in align.measure(track, align.align_notes(track, notes))]


def line_of(played: list[rules.Played], habits: tp.Habits, dynamic: str = "mf",
            articulation: str = "written") -> list[tp.LineNote]:  # fmt: skip
    """The interpretation as the trumpet's line: a note before a written rest sounds its written
    share of the time to the next note (``rules.Played.dur_s`` runs to the next onset). ``dynamic``
    "soft": the velocity SOFT (the door lip's one tension per note plays every dynamic);
    ``articulation`` "breath": every note within a breath slurred (one continuous breath; a
    note after a rest is still tongued by the player)."""
    vel = SOFT_VEL if dynamic == "soft" else tension.VEL
    out = []
    for k, p in enumerate(played):
        dur = p.dur_s
        nxt = played[k + 1] if k + 1 < len(played) else None
        if nxt is not None and p.source is not None and nxt.source is not None:
            span = float(nxt.source.onset - p.source.onset)
            if nxt.source.rest_before > 0 and span > 0:
                dur = p.dur_s * float(p.source.beats) / span
        slurred = not p.tongued
        if articulation == "breath" and k > 0 and played[k - 1].phrase == p.phrase:
            slurred = True
        out.append(tp.LineNote(p.midi, p.onset_s, dur, slurred, vel, p.dyn_db))
    return out


def _phrase(args) -> tuple[int, float, np.ndarray]:
    k, notes, seed, habits, dynamic = args
    t0 = notes[0].onset_s - PRE_S
    local = [tp.LineNote(n.midi, n.onset_s - t0, n.dur_s, n.slurred, n.vel, n.dyn_db)
             for n in notes]  # fmt: skip
    local[0].slurred = False
    seconds = tp.seconds_of(local, TAIL_S)
    chart = tension.chart()
    ctl = tp.controls(local, chart, seconds, habits, seed=1000 * seed + k)
    horn, net = lab.net_for()
    y = lips.simulate(horn, ctl, lab.LIP, net, nl=1.0, radiation=lab.RAD)["radiated"]
    return k, t0, y


def render(line: list[tp.LineNote], phrase_of: list[int], habits: tp.Habits, seed: int,
           workers: int, dynamic: str = "mf") -> np.ndarray:  # fmt: skip
    groups: dict[int, list[tp.LineNote]] = {}
    for n, p in zip(line, phrase_of, strict=True):
        groups.setdefault(p, []).append(n)
    jobs = [(k, groups[k], seed, habits, dynamic) for k in sorted(groups)]
    end = max(n.onset_s + n.dur_s for n in line) + HEAD_S + TAIL_S + 0.5
    x = np.zeros(int(end * FS_SIM) + 1)
    with ProcessPoolExecutor(min(workers, len(jobs))) as ex:
        for k, t0, y in ex.map(_phrase, jobs):
            i0 = int(round((t0 + HEAD_S) * FS_SIM))
            seg = y[: x.size - i0]
            x[i0 : i0 + seg.size] += seg
            print(f"    phrase {k}: {len(groups[k])} notes", flush=True)
    return x


def write_reference(take: str, x: np.ndarray) -> None:
    """A recording at -20 LUFS (dry: it has its booth), as finish writes the dry file."""
    import soundfile as sf

    y = x * common.loudness_gain(x)
    peak = float(np.max(np.abs(y)))
    if peak > 0.99:
        y *= 0.99 / peak
    sf.write(OUT / f"{take}.wav", y.astype(np.float32), common.FS, subtype="FLOAT")


def stats(d: dict, keys) -> dict:
    return {k: (round(v, 3) if isinstance(v, float) else v) for k, v in d.items() if k in keys}


def art_summary(x: np.ndarray, fs: float, notes: list[art.NoteIn]) -> dict:
    s = art.summary(art.measure(x, fs, notes))
    out = {k: (s[k] or {}).get("median") for k in ART_KEYS}
    out["transitions"] = s["transitions"]
    out["cents_sd"] = s["cents_sd"]
    out["level_sd_db"] = s["level_sd_db"]
    return out


def bar_span(rows: list[dict], bars: tuple[int, int]) -> tuple[float, float]:
    """(start, end) seconds of bars A..B in an aligned performance (to the next bar's onset)."""
    on = [r["onset_s"] for r in rows if bars[0] <= max(r["bar"], 1) <= bars[1]]
    nxt = [r["onset_s"] for r in rows if r["bar"] > bars[1]]
    end = nxt[0] if nxt else max(r["offset_s"] for r in rows)
    return on[0], end


def main() -> None:
    from scipy import signal

    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", nargs="*", choices=list(PIECES))
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--dynamic", choices=("mf", "soft"), default="mf")
    ap.add_argument("--articulation", choices=("written", "legato", "breath"), default="written")
    ap.add_argument("--tongue-depth", type=float, default=LEGATO_TONGUE,
                    help="the legato tongue's depth (--articulation legato)")  # fmt: skip
    a = ap.parse_args()
    tag = ("" if a.dynamic == "mf" else f"_{a.dynamic}") + (
        "" if a.articulation == "written" else f"_{a.articulation}"
    )
    if not common.plate_response().size:
        raise SystemExit("no EMT 140 response in cache/drums/: run scripts/drum_study.py once")
    OUT.mkdir(parents=True, exist_ok=True)
    habits = tp.LYRICAL
    if a.articulation == "legato":
        habits = replace(habits, tongue_depth=a.tongue_depth)
    for piece in PIECES:
        if a.only and piece not in a.only:
            continue
        t_start = time.time()
        notes, bar_q = score_notes(piece)
        x_ref, fs_ref, ann = urmp_audio(piece)
        ref_rows = aligned(x_ref, fs_ref, notes)
        ref_an = analysis.analyse(ref_rows, bar_q)
        style = rules.style_for(ref_an["s_per_quarter"])
        played = rules.interpret(notes, style, a.seed)
        line = line_of(played, habits, a.dynamic, a.articulation)
        print(f"{piece}: {len(notes)} notes, {style.s_per_quarter:.3f} s per quarter (URMP's), "
              f"{sum(p.breath_after for p in played)} breaths", flush=True)  # fmt: skip
        x = render(line, [p.phrase for p in played], habits, a.seed, a.workers, a.dynamic)
        y = study.to48(x)
        fs = common.FS
        common.finish(NAME, piece + tag, y, root=OUT.parent)
        # the same measurements on both
        mine_rows = aligned(y, fs, notes)
        mine_an = analysis.analyse(mine_rows, bar_q)
        mine_notes = [art.NoteIn(n.onset_s + HEAD_S, n.midi, n.dur_s) for n in line]
        res = {
            "piece": piece,
            "dynamic": a.dynamic,
            "variant": {"articulation": a.articulation, "tongue_depth": habits.tongue_depth},
            "score": PIECES[piece][0],
            "notes": len(notes),
            "trill_notes": sum("trill_note" in n.marks for n in notes),
            "bar_q": bar_q,
            "style": {
                k: (round(v, 4) if isinstance(v, float) else v) for k, v in vars(style).items()
            },  # fmt: skip
            "habits": vars(habits),
            "seed": a.seed,
            "breaths_after": [i for i, p in enumerate(played) if p.breath_after],
            "seconds": round(y.size / fs, 2),
            "analysis": {
                "model": stats(mine_an, ANALYSIS_KEYS),
                "urmp": stats(ref_an, ANALYSIS_KEYS),
            },  # fmt: skip
            "articulation": {
                "model": art_summary(y, fs, mine_notes),
                "urmp": art_summary(x_ref, fs_ref, ann),
            },  # fmt: skip
            "lost_notes": {
                "model": sum(not r["found"] for r in mine_rows),
                "urmp": sum(not r["found"] for r in ref_rows),
            },  # fmt: skip
        }
        # URMP's recording over the same span (its first note to its last note's end), and the
        # excerpts: the first bars of both
        r0, r1 = ref_rows[0]["onset_s"] - 0.5, ref_rows[-1]["offset_s"] + 1.5
        ref48 = signal.resample_poly(x_ref, fs, fs_ref) if fs_ref != fs else x_ref
        write_reference(f"{piece}_urmp", ref48[int(r0 * fs) : int(r1 * fs)])
        bars = PIECES[piece][3]
        m0, m1 = bar_span(mine_rows, bars)
        u0, u1 = bar_span(ref_rows, bars)
        cut = y[int(max(m0 - 0.4, 0) * fs) : int((m1 + 0.6) * fs)]
        common.finish(NAME, f"{piece}{tag}_excerpt", cut, root=OUT.parent)
        write_reference(
            f"{piece}_urmp_excerpt", ref48[int(max(u0 - 0.4, 0) * fs) : int((u1 + 0.6) * fs)]
        )
        res["excerpt"] = {"bars": bars, "model_s": [round(m0, 2), round(m1, 2)],
                          "urmp_s": [round(u0, 2), round(u1, 2)]}  # fmt: skip
        res["compute_s"] = round(time.time() - t_start, 1)
        out_json = json.dumps(res, indent=1, default=str)
        (OUT / f"{piece}{tag}.json").write_text(out_json, encoding="utf-8")
        print(f"  {piece}{tag}: {res['seconds']} s rendered in {res['compute_s']} s")
        for k in ANALYSIS_KEYS:
            print(f"    {k:26s} model {res['analysis']['model'].get(k)!s:>10}  "
                  f"URMP {res['analysis']['urmp'].get(k)!s:>10}")  # fmt: skip
        for k in (*ART_KEYS, "transitions", "cents_sd", "level_sd_db"):
            print(f"    {k:26s} model {res['articulation']['model'].get(k)!s:>10}  "
                  f"URMP {res['articulation']['urmp'].get(k)!s:>10}")  # fmt: skip
    print(f"-> {OUT}")


if __name__ == "__main__":
    main()
