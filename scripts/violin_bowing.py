"""VN5d, bowing (docs/VIOLIN_PLAN.md "Bowing"): which way the bow moves on each note, and how much
of it each note takes.

``cnsm``: the CNSM soloist's bowing note by note from the motion capture (his Bach BWV 1004
Allemanda and Tchaikovsky Op. 35 bars 23-29, 9 takes each, aligned by ``violin_rubato_cnsm.py
align``; the audio ~0.18 s behind the markers, ``violin_fingering.audio_lag_frames``): per note the
bow's direction (the sign of the contact's speed along the hair, ``cnsm.bowing``: + toward the tip,
a down-bow), the contact's place on the hair at its start and end (0 the frog, 1 the tip), per
stroke (the score's slurs) the bow it takes -> ``reports/violin/bowing/cnsm.json``.

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_bowing.py cnsm
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "violin" / "bowing"
sys.path.insert(0, str(ROOT / "scripts"))


def _take(row: dict, notes: list) -> dict:
    import violin_fingering as vf

    from varimu.violin import cnsm

    folder = "mocap/" + row["folder"]
    bw = cnsm.bowing(folder)
    t = bw["t_s"]
    v = bw["v_mm_s"] / 1000.0
    pos = bw["hair_mm"] / np.nanmedian(bw["hair_length_mm"])
    ok = np.isfinite(v) & np.isfinite(pos)
    v = np.interp(t, t[ok], v[ok])
    pos = np.interp(t, t[ok], pos[ok])
    x, fs = cnsm.mocap_audio(folder)
    lag, _corr = vf.audio_lag_frames(t, v, x, fs)
    lag_s = lag * float(np.median(np.diff(t)))
    onsets = list(row["onsets_s"]) + [row["last_end_s"]]
    dirs, p0, p1, speed = [], [], [], []
    for j in range(len(notes)):
        a, b = onsets[j] - lag_s, onsets[j + 1] - lag_s
        lo, hi = a + 0.25 * (b - a), a + 0.75 * (b - a)
        k = (t >= lo) & (t <= hi)
        if k.sum() < 1:
            k = np.abs(t - 0.5 * (a + b)) <= 0.01
        vm = float(np.median(v[k]))
        dirs.append(1 if vm > 0 else -1)
        speed.append(abs(vm))
        p0.append(float(np.interp(a, t, pos)))
        p1.append(float(np.interp(b, t, pos)))
    return {
        "folder": row["folder"],
        "audio_lag_s": round(lag_s, 4),
        "dirs": dirs,
        "pos_start": [round(q, 3) for q in p0],
        "pos_end": [round(q, 3) for q in p1],
        "speed_m_s": [round(q, 3) for q in speed],
    }


def cmd_cnsm(args) -> None:
    import violin_rubato_cnsm as rc

    rows = json.loads((ROOT / "reports" / "violin" / "rubato" / "cnsm_align.json").read_bytes())
    out = {}
    for excerpt in ("Bach", "Tchaikovsky"):
        notes = rc.EXCERPTS[excerpt]["notes"]
        takes = [_take(r, notes) for r in rows if r["excerpt"] == excerpt]
        n = len(notes)
        votes = []
        beat = 0.0
        bar = notes[0][0]
        for j, (b_, name, q, stroke) in enumerate(notes):
            if b_ != bar:
                bar, beat = b_, 0.0
            d = [tk["dirs"][j] for tk in takes]
            down = sum(1 for x in d if x > 0)
            votes.append(
                {
                    "bar": b_,
                    "beat": round(beat, 3),
                    "note": name,
                    "stroke": stroke,
                    "down": down,
                    "of": len(d),
                    "pos_start": float(np.median([tk["pos_start"][j] for tk in takes])),
                    "pos_end": float(np.median([tk["pos_end"][j] for tk in takes])),
                }
            )
            beat += q
        # strokes: does the bow change exactly where the score's slurs change? (within a slur one
        # direction; at a new slur the other)
        same_in_slur, change_at_slur = [], []
        for tk in takes:
            for j in range(1, n):
                same = tk["dirs"][j] == tk["dirs"][j - 1]
                if notes[j][3] == notes[j - 1][3]:
                    same_in_slur.append(same)
                else:
                    change_at_slur.append(not same)
        downbeats = [vv for vv in votes if vv["beat"] == 0.0]
        out[excerpt] = {
            "slurred_pairs_same_direction": float(np.mean(same_in_slur)),
            "new_slur_changes_direction": float(np.mean(change_at_slur)),
            "downbeats": [(vv["bar"], vv["note"], vv["down"], vv["of"]) for vv in downbeats],
            "notes": votes,
            "takes": takes,
        }
        print(
            excerpt,
            "within a slur same direction",
            round(out[excerpt]["slurred_pairs_same_direction"], 3),
            "| a new slur changes",
            round(out[excerpt]["new_slur_changes_direction"], 3),
        )
        print(" downbeats (bar, note, down-bows of 9):", out[excerpt]["downbeats"])
        print(
            " ",
            " ".join(
                f"{vv['note']}{'v' if vv['down'] <= vv['of'] // 2 else 'n'}{vv['down']}"
                for vv in votes
            ),
        )
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "cnsm.json").write_text(json.dumps(out, indent=1) + chr(10), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("cnsm")
    args = ap.parse_args()
    {"cnsm": cmd_cnsm}[args.cmd](args)


if __name__ == "__main__":
    main()
