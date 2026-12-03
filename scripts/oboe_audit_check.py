"""The whole-note audit and the listening player's ear checked on labelled audio (2026-12-03;
docs/WOODWIND_PLAN.md "A player who listens"): real oboes (Iowa MIS: every note at pp / mf / ff;
URMP's oboe parts: notes in pieces, hand-annotated) should read clean; the reed-law candidate's
phrase renders, which the user heard break ("way worse, the notes break and squeak":
``low_held_f_reedlaw`` the example), should not; the main oboe's beside them.

The ear (``feedback.LipListener.hear``) is asked about the same frames (its 30 ms window centred on
each audit frame, the sound resampled to the engine's rate) and its answers set against the audit's
labels (a confusion table): it should call "note" where the audit does and not elsewhere.

    uv run --extra fast --extra listen python scripts/oboe_audit_check.py [--only iowa urmp renders]
        -> reports/woodwind/oboe/audit/check.json (per take: the summary, the notes, the ear's
           table)
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from varimu.woodwind import air  # noqa: E402
from varimu.woodwind import audit as au  # noqa: E402
from varimu.woodwind import feedback as fb  # noqa: E402
from varimu.woodwind import reference as ref  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "oboe" / "audit"
URMP = ref.SAMPLES / "URMP_woodwinds" / "Dataset"
URMP_TAKES = (
    "11_Maria_ob_vc",
    "28_Fugue_fl_ob_cl_bn",
    "29_Fugue_fl_fl_ob_cl",
    "40_Miserere_fl_fl_ob_cl_bn",
)
PHRASES = ROOT / "reports" / "woodwind" / "phrases" / "oboe"


def read(path: Path) -> tuple[np.ndarray, int]:
    import soundfile as sf

    x, fs = sf.read(path)
    return (x.mean(axis=1) if x.ndim > 1 else x), fs


def iowa_notes(x: np.ndarray, fs: int, octave: str) -> list[tuple[int, float, float]]:
    """reference.notes' runs (above -35 dB re the file's peak, > 0.3 s), whole."""
    hop = int(0.01 * fs)
    env = np.sqrt(np.convolve(x * x, np.ones(hop) / hop, "same"))[::hop]
    on = 20 * np.log10(np.maximum(env, 1e-12) / env.max()) > -35
    runs, start = [], None
    for i, v in enumerate(np.append(on, False)):
        if v and start is None:
            start = i
        elif not v and start is not None:
            if (i - start) * 0.01 > 0.3:
                runs.append((start * 0.01, i * 0.01))
            start = None
    # each run named by its own pitch (the file's chromatic order can skip a note: Iowa's pp C4-B4
    # has no C#4 above the gate, so reference.notes' order names D4 C#4 and so on): the candidate
    # whose series the run's middle plays on the note, nearest in tune, in ascending order
    cands = list(ref.OBOE.octaves[octave])
    named = {}
    last = cands[0] - 1
    for a, b in runs:
        mid = 0.5 * (a + b)
        best = None
        for m in range(last + 1, cands[-1] + 2):  # an ascending scale
            tr = au.track(x, fs, m, mid - 0.1, mid + 0.1)
            c = tr.cents[tr.label == "note"]
            if c.size >= 0.6 * tr.label.size and abs(np.median(c)) < 60:
                if best is None or abs(np.median(c)) < best[1]:
                    best = (m, abs(np.median(c)))
        if best and best[0] in cands:
            named[best[0]] = (a, b)
            last = best[0]
    return [(m, *named[m]) for m in sorted(named)]


def urmp_notes(take: str) -> list[tuple[int, float, float]]:
    d = URMP / take
    rows = np.loadtxt(next(d.glob("Notes_*_ob_*.txt")))
    return [(int(round(69 + 12 * np.log2(f / 440))), on, on + dur) for on, f, dur in rows]


def render_notes(phrase: str, dyn: str) -> list[tuple[int, float, float]]:
    import reed_phrases as rp

    groups = rp.OBOE[phrase][2]
    _ev, notes, _sw, _s = rp.schedule("oboe", groups, rp.DYN["oboe"][dyn])
    return [(m, t0, t1) for m, t0, t1, _k in notes]


def ear_table(x: np.ndarray, fs: int, notes, rows) -> dict:
    """The ear's state on each audited frame against the audit's label."""
    y = signal.resample_poly(x, air.FS_SIM, fs) if fs != air.FS_SIM else x
    table = Counter()
    for (m, t0, t1), r in zip(notes, rows, strict=True):
        if not r.get("frames"):
            continue
        tr = au.track(x, fs, m, t0, t1)
        ear = fb.LipListener(m, 0.0, 1e9)
        peak = tr.level_db[(tr.t >= t0) & (tr.t <= t1)].max()
        for t, lab, c, lv in zip(tr.t, tr.label, tr.cents, tr.level_db, strict=True):
            if t < t0 + au.BODY_AFTER_S or t > t1 - au.FRAME_S / 2 or lv < peak - au.GATE_DB:
                continue
            on = lab == "note" and abs(c) <= au.OFF_C
            truth = "note" if on else str(lab)
            state, _c = ear.hear(y, int((t + 0.015) * air.FS_SIM))
            table[f"{truth}->{state}"] += 1
    return dict(sorted(table.items()))


def job(item) -> dict:
    kind, name, path, notes = item
    x, fs = read(path)
    if kind == "iowa":
        notes = iowa_notes(x, fs, name.split(".")[1])
    rows = au.audit(x, fs, notes)
    return {
        "kind": kind, "take": name, "summary": au.summary(rows), "notes": rows,
        "ear": ear_table(x, fs, notes, rows),
    }  # fmt: skip


def items(only) -> list:
    out = []
    if "iowa" in only:
        for dyn in ("pp", "mf", "ff"):
            for octave in ("Bb3B3", "C4B4", "C5B5"):
                p = ref.IOWA_OBOE / f"Oboe.{dyn}.{octave}.aiff"
                out.append(("iowa", f"{dyn}.{octave}", p, None))
    if "urmp" in only:
        for take in URMP_TAKES:
            p = next((URMP / take).glob("AuSep_*_ob_*.wav"))
            out.append(("urmp", take, p, urmp_notes(take)))
    if "renders" in only:
        for phrase in (
            "low_held",
            "low_tongued",
            "low_swells",
            "low_slurred_chromatic",
            "octave_slurs",
        ):
            for dyn in ("pp", "mp", "mf", "f"):
                for tag in ("", "_reedlaw"):
                    p = PHRASES / f"{phrase}_{dyn}{tag}.wav"
                    if p.exists():
                        kind = "law6" if tag else "main"
                        out.append((kind, f"{phrase}_{dyn}", p, render_notes(phrase, dyn)))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", nargs="*", default=["iowa", "urmp", "renders"])
    ap.add_argument("--workers", type=int, default=12)
    a = ap.parse_args()
    with Pool(a.workers) as p:
        res = p.map(job, items(a.only))
    OUT.mkdir(parents=True, exist_ok=True)
    name = "check.json" if len(a.only) == 3 else f"check_{'_'.join(a.only)}.json"
    (OUT / name).write_text(json.dumps(res, indent=1), encoding="utf-8")
    for r in res:
        s = r["summary"]
        print(
            f"{r['kind']:5s} {r['take']:30s} notes {s.get('audited')}/{s['notes']}, broken "
            f"{s.get('notes_broken')}, breaks {s.get('breaks')}, off {s.get('off_pct')} %, wobble "
            f"{s.get('wobble_c')} c, jitter {s.get('jitter_c')} c, pulse {s.get('pulse_db')} dB, "
            f"offharm {s.get('off_harmonic_db')} dB"
        )
    for kind in ("iowa", "urmp", "main", "law6"):
        tot = Counter()
        for r in res:
            if r["kind"] == kind:
                tot.update(r["ear"])
        if tot:
            print(kind, "ear:", dict(sorted(tot.items())))


if __name__ == "__main__":
    main()
