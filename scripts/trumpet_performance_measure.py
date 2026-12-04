"""What real trumpeters do, note by note (docs/TRUMPET_PLAN.md, "TP5. The player";
varimu/performance/articulation.py):

- **URMP** (`real instrument samples/URMP trumpet/`): every isolated trumpet part (its annotations
  give each note's onset, pitch and length), per part, per character (lyrical / articulated, the
  README's grouping) and pooled. Recorded in a hall: its tail fills gaps and lengthens endings
  (``room_decay_ms``). A recording used in two pieces (15 / 16 Surprise's parts 1-2) is counted
  once (by its audio's hash).
- **PHENICX-Anechoic** (`real instrument samples/PHENICX-Anechoic trumpet/`, non-commercial
  research use only): professional orchestral players, anechoic, so attacks and endings dry. The
  annotations list every trumpet part's notes together; each part's file keeps the notes its own
  pitch track plays (median within +-60 c of the note).

    uv run --extra listen python scripts/trumpet_performance_measure.py

-> reports/woodwind/trumpet/performance/ (summary.json; per part <name>.json).
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.performance import align  # noqa: E402
from varimu.performance import articulation as art  # noqa: E402

SAMPLES = ROOT / "real instrument samples"
URMP = SAMPLES / "URMP trumpet" / "Dataset"
PHENICX = SAMPLES / "PHENICX-Anechoic trumpet"
OUT = ROOT / "reports" / "woodwind" / "trumpet" / "performance"
LYRICAL = ("07_", "09_", "20_", "42_", "18_", "43_")  # the README's long lines (and the chorales)
NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


def urmp_notes(path: Path) -> list[art.NoteIn]:
    rows = []
    for line in path.read_text(encoding="utf-8").split("\n"):
        f = line.split()
        if len(f) == 3:
            t, hz, d = map(float, f)
            rows.append(art.NoteIn(t, 69 + 12 * math.log2(hz / 440.0), d))
    return rows


def _midi(name: str) -> int:
    pitch = name.rstrip("0123456789-")
    return (
        12 * (int(name[len(pitch) :]) + 1)
        + NAMES.index(pitch.replace("b", "").upper())
        - (1 if pitch.endswith("b") and len(pitch) > 1 else 0)
    )


def phenicx_notes(ann: Path, x: np.ndarray, fs: float) -> list[art.NoteIn]:
    """The part's own notes among all the trumpets' (by its pitch track)."""
    tr = align.pitch_track(x, fs, fmin=140.0, fmax=1500.0, hop_s=art.HOP_S)
    tune = align.tuning(tr)
    rows = []
    for line in ann.read_text(encoding="utf-8").split("\n"):
        f = line.strip().split(",")
        if len(f) != 3:
            continue
        on, off, name = float(f[0]), float(f[1]), f[2]
        m = _midi(name)
        sel = (tr.t_s > on + 0.25 * (off - on)) & (tr.t_s < on + 0.75 * (off - on))
        p = tr.midi[sel] - tune
        p = p[np.isfinite(p)]
        if p.size >= 3 and abs(np.median(p) - m) < 0.6:
            rows.append(art.NoteIn(on, m, off - on))
    rows.sort(key=lambda n: n.onset_s)
    return rows


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    pooled = {"lyrical": [], "articulated": [], "anechoic": []}
    parts = {}
    rooms = []
    seen = set()
    jobs = []
    for wav in sorted(URMP.glob("*/AuSep_*_tpt_*.wav")):
        piece = wav.parent.name
        group = "lyrical" if piece.startswith(LYRICAL) else "articulated"
        jobs.append(("urmp", wav, group))
    for wav in sorted((PHENICX / "audio").glob("*/trumpet*.wav")):
        jobs.append(("phenicx", wav, "anechoic"))
    for src, wav, group in jobs:
        digest = hashlib.sha256(wav.read_bytes()).hexdigest()
        if digest in seen:
            print(f"{wav.name}: the same recording as one already measured, skipped")
            continue
        seen.add(digest)
        x, fs = sf.read(wav)
        if src == "urmp":
            notes = urmp_notes(wav.with_name(wav.name.replace("AuSep_", "Notes_")[:-4] + ".txt"))
            name = wav.stem.replace("AuSep_", "")
        else:
            notes = phenicx_notes(PHENICX / "annotations" / wav.parent.name / "trumpet.txt", x, fs)
            name = f"phenicx_{wav.parent.name}_{wav.stem}"
        rows = art.measure(x, fs, notes)
        pooled[group] += rows
        s = art.summary(rows)
        s["group"] = group
        room = art.room_decay_ms(x, fs, notes)
        s["room_decay_ms"] = round(room, 1) if np.isfinite(room) else None
        if src == "urmp":
            rooms.append(room)
        parts[name] = s
        (OUT / f"{name}.json").write_text(json.dumps(art.as_rows(rows), indent=0), encoding="utf-8")
        med = {k: (s[k] or {}).get("median") for k in ("rise_ms", "release_ms", "settle_ms")}
        print(f"{name:34s} {group:11s} {len(notes):4d} notes {med}", flush=True)
    out = {
        "source": "URMP (Li et al. 2018) trumpet parts; PHENICX-Anechoic (Miron et al. 2016; "
        "Aalto, Patynen et al. 2008) trumpet parts; varimu.performance.articulation",
        "pooled": {g: art.summary(r) for g, r in pooled.items()},
        "urmp_room_decay_ms_median": round(float(np.nanmedian(rooms)), 1),
        "parts": parts,
    }
    (OUT / "summary.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    for g, s in out["pooled"].items():
        print(g, json.dumps(s))
    print("URMP's room decay (median of the parts' last notes):", out["urmp_room_decay_ms_median"])
    print(f"-> {OUT}")


if __name__ == "__main__":
    main()
