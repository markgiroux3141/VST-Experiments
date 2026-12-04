"""The held notes' steadiness, cycle by cycle (``trumpet_tension.note_health``: the cycles cut at
the sound's own upward zero crossings under 1.6 f0, their level's spread faster than 4 Hz and the
alternate cycles' difference; docs/fable/TRUMPET_SOFT_LIP_FABLE.md, section 1.1), on URMP's three
lyrical parts (their annotations' notes) and on the pieces' renders (the notes as played), side by
side: the measure's reading on real players, which the renders' pass line needs.

    uv run --no-sync python scripts/trumpet_steadiness.py [--renders TAG ...]

-> reports/woodwind/trumpet_pieces/steadiness.json
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.woodwind import trumpet_tension as tension  # noqa: E402

MIN_S = 0.25  # notes this long or longer (their middle 60 % holds >= 8 cycles from concert E3)


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def summary(rows: list[dict]) -> dict:
    sd = np.array([r["cyc_sd_db"] for r in rows], dtype=float)
    alt = np.array([r["alt_db"] for r in rows], dtype=float)
    ok = np.isfinite(sd)
    return {
        "notes": len(rows),
        "measured": int(ok.sum()),
        "steady_share": round(
            float(np.mean([r["steady"] for r in rows if np.isfinite(r["cyc_sd_db"])])), 3
        )
        if ok.any()
        else None,  # fmt: skip
        "cyc_sd_db": [round(float(np.nanpercentile(sd, q)), 3) for q in (25, 50, 75, 90)],
        "alt_db": [round(float(np.nanpercentile(alt, q)), 3) for q in (25, 50, 75, 90)],
        "on_pitch_median": round(float(np.median([r["on_pitch"] for r in rows])), 3),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--renders", nargs="*", default=[], help="pieces' tags ('' = mf, _soft)")
    a = ap.parse_args()
    pc = _load("pc", "trumpet_pieces.py")
    tt = _load("tt", "trumpet_pieces_tone.py")
    out_path = pc.OUT / "steadiness.json"
    res = json.loads(out_path.read_text(encoding="utf-8")) if out_path.exists() else {}
    for piece in pc.PIECES:
        x, fs, ann = pc.urmp_audio(piece)
        notes = [(n.onset_s, int(round(n.midi)), n.dur_s) for n in ann if n.dur_s >= MIN_S]
        res.setdefault(piece, {})["urmp"] = summary(tension.note_health(x, fs, notes))
        for tag in a.renders:
            path = pc.OUT / f"{piece}{tag}.wav"
            if not path.exists():
                continue
            y, fy = sf.read(path)
            mine = [(n.onset_s, int(round(n.midi)), n.dur_s) for n in tt.model_notes(piece, tag)
                    if n.dur_s >= MIN_S]  # fmt: skip
            res[piece][f"model{tag or '_mf'}"] = summary(tension.note_health(y, fy, mine))
        for k, v in res[piece].items():
            print(f"{piece:7s} {k:12s} {v}", flush=True)
    out_path.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(f"-> {out_path}")


if __name__ == "__main__":
    main()
