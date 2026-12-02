"""Real flute performances measured note by note against their scores (docs/FLUTE_PLAN.md
"FL2: the measured player").

Each recording is pitch-tracked, aligned to its score (``varimu.performance.align``: the
repeats as played found by the path) and measured per note: onset, offset, level, pitch,
vibrato. Writes reports/woodwind/flute/performance/<piece>.json and <piece>.png (the pitch track
with the aligned notes, to check the alignment by eye) and summary.json (what the performer
varies per movement: ``varimu.performance.analysis``).

    uv run --extra listen python scripts/flute_performance_measure.py [--only sarabande ...]
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from varimu.performance import align, analysis, score

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "woodwind" / "flute" / "performance"
REC = ROOT / "real instrument samples" / "Commons flute solo"
SCORES = ROOT / "cache" / "woodwind" / "sources" / "flute" / "scores"
# (score file, movement name in it, recording, performer)
PIECES = {
    "allemande": ("mutopia_1528/bwv1013.ly", "allemande",
                  "Bach - Partita For Solo Flute - Modern Flute - 1. Allemande.ogg", "Goff"),
    "corrente": ("mutopia_1528/bwv1013.ly", "corrente",
                 "Bach - Partita For Solo Flute - Modern Flute - 2. Courante.ogg", "Goff"),
    "sarabande": ("mutopia_1528/bwv1013.ly", "sarabande",
                  "Bach - Partita For Solo Flute - Modern Flute - 3. Sarabande.ogg", "Goff"),
    "bouree": ("mutopia_1528/bwv1013.ly", "bouree",
               "Bach - Partita For Solo Flute - Modern Flute - 4. Bouree.ogg", "Goff"),
}  # fmt: skip


def row(m: align.Measured) -> dict:
    """A measured note as a JSON row."""
    return (
        {
        "i": m.note.index, "midi": m.note.midi, "onset_q": float(m.note.onset),
        "beats": float(m.note.beats), "bar": m.note.bar, "beat": float(m.note.beat),
        "slurred": m.note.slurred, "marks": sorted(m.note.marks), "block": m.note.block,
        "rep": m.note.rep, "rest_before_q": float(m.note.rest_before),
        "onset_s": m.onset_s, "offset_s": m.offset_s, "level_db": m.level_db,
        "cents": m.cents, "vib_cents": m.vib_cents, "vib_hz": m.vib_hz,
        "vib_level_db": m.vib_level_db, "found": m.found,
    }
    )  # fmt: skip


def run(name: str) -> dict:
    import soundfile as sf

    sfile, mname, rec, who = PIECES[name]
    mv = score.lilypond_movements((SCORES / sfile).read_text(encoding="utf-8"))[mname]
    x, fs = sf.read(REC / rec)
    t0 = time.time()
    tr = align.pitch_track(x, fs)
    al = align.align(tr, mv)
    ms = align.measure(tr, al)
    lost = sum(not m.found for m in ms)
    print(f"{name}: {len(al.notes)} notes, repeats {al.repeats}, cost/frame "
          f"{al.cost_per_frame:.3f}, tuning {al.tune * 100:+.0f} c, "
          f"{lost} notes without frames ({time.time() - t0:.0f} s)")  # fmt: skip
    rows = [row(m) for m in ms]
    res = {"piece": name, "performer": who, "recording": rec, "repeats": al.repeats,
           "cost_per_frame": al.cost_per_frame, "tuning_semitones": al.tune,
           "time_sig": mv.time_sig, "notes": rows}  # fmt: skip
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.json").write_text(json.dumps(res, indent=0), encoding="utf-8")
    plot(name, tr, al, ms)
    return res


def plot(name: str, tr: align.Track, al: align.Alignment, ms: list[align.Measured]) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    span = tr.t_s[-1]
    rows = int(np.ceil(span / 30))
    fig, axs = plt.subplots(rows, 1, figsize=(16, 2.6 * rows), squeeze=False)
    for r in range(rows):
        ax = axs[r, 0]
        lo, hi = r * 30, (r + 1) * 30
        w = (tr.t_s >= lo) & (tr.t_s < hi)
        ax.plot(tr.t_s[w], tr.midi[w] - al.tune, ".", ms=1, color="0.4")
        for m in ms:
            if m.offset_s >= lo and m.onset_s < hi:
                ax.plot([m.onset_s, m.offset_s], [m.note.midi, m.note.midi],
                        color="C3" if m.note.slurred else "C0", lw=2)  # fmt: skip
        ax.set_xlim(lo, hi)
        ax.set_ylim(58, 92)
    fig.tight_layout()
    fig.savefig(OUT / f"{name}.png", dpi=70)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", default=list(PIECES))
    a = ap.parse_args()
    for name in a.only:
        run(name)
    # What the performer varies, per movement (``varimu.performance.analysis``), from every saved
    # measurement.
    summary = {}
    for f in sorted(OUT.glob("*.json")):
        if f.name == "summary.json":
            continue
        r = json.loads(f.read_text(encoding="utf-8"))
        bar_q = 4 * r["time_sig"][0] / r["time_sig"][1]
        summary[r["piece"]] = {"performer": r["performer"], "repeats": r["repeats"],
                               **analysis.analyse(r["notes"], bar_q)}  # fmt: skip
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
