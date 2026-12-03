"""A played passage note by note beside Goff's recording of the same notes
(docs/fable/FLUTE_TONE_FABLE.md "A metric that tracks the ear").

    uv run --extra fast --extra listen python scripts/flute_notes.py --piece bouree
        [--take NAME=WAV ...] [--at 24.5 25.5]

The model's notes are where the interpretation put them (``rules.interpret``, the take's seed:
the renders' own timeline), Goff's where the alignment found them
(reports/woodwind/flute/performance/<piece>.json). Each note of 0.13 s and longer is read at
its own pitch (``tone.note``): harmonics to 16 kHz, the noise between them, the half-harmonics
(the octave below under the note), and the 6-16 kHz burst at each note change (10 ms either
side, 2 ms smoothing, over the two notes' mid-note level: the keys' clicks; folded in from the old
``flute_passage_check.py``). Writes reports/woodwind/flute/tone/notes_<piece>.json and prints the
registers' medians, each take's summary (``summary``: the main check of HANDOFF_FLUTE_ADOPT.md)
and, with ``--at``, the model's notes in a time span.

The summary: harmonics above 3 kHz per register (median dB re all harmonics); level against pitch
(dB per octave, notes of 0.2 s and longer); brightness against level (dB of the above-3 kHz share
per dB of level, within each pitch); the level's spread within a pitch (dB sd); tuning (cents sd,
the worst note); notes with a faint octave below (``sub_db`` over -25 dB); the median burst and
the bursts over 15 dB.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np
from scipy import signal

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import flute_performance_measure as fpm  # noqa: E402
import flute_play as fplay  # noqa: E402
import flute_tone_survey as sv  # noqa: E402

from varimu.performance import analysis, rules  # noqa: E402
from varimu.woodwind import flute_tone as tone  # noqa: E402
from varimu.woodwind.air import hz  # noqa: E402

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


SUB_FAINT_DB = -25.0  # a note's octave below counts as heard over this (step 3's check)
BURST_BAND_HZ = (6000.0, 16000.0)


def bursts(wav: Path, rows: list[dict]) -> list[dict]:
    """The 6-16 kHz level at each change between consecutive notes (peak within 10 ms, 2 ms
    smoothing) over the geometric mean of the two notes' levels at 30-90 % of their length, dB."""
    x = tone.load(wav)
    fs = tone.FS
    sos = signal.butter(4, BURST_BAND_HZ, "bandpass", fs=fs, output="sos")
    hf = signal.sosfiltfilt(sos, x) ** 2
    k = max(int(0.002 * fs), 1)
    hf_s = np.convolve(hf, np.ones(k) / k, "same")

    def mid(r):
        a, b = int((r["t_s"] + 0.3 * r["dur_s"]) * fs), int((r["t_s"] + 0.9 * r["dur_s"]) * fs)
        return float(np.mean(hf[a:b])) if b > a else 1e-30

    out = []
    w = int(0.010 * fs)
    for p, q in zip(rows, rows[1:], strict=False):
        c = int(q["t_s"] * fs)
        if c + w >= hf_s.size:
            break
        peak = float(np.max(hf_s[max(c - w, 0) : c + w]))
        base = float(np.sqrt(max(mid(p), 1e-30) * max(mid(q), 1e-30)))
        out.append({"t_s": q["t_s"], "midi": q["midi"], "db": float(10 * np.log10(peak / base))})
    return out


def summary(rows: list[dict], burst_rows: list[dict] | None = None) -> dict:
    """A take's figures (the module's docstring)."""
    regs = [
        float(np.median([r["above_3k_db"] for r in rows if lo <= r["midi"] <= hi] or [np.nan]))
        for _, lo, hi in sv.REGISTERS
    ]
    lv = [r for r in rows if r["dur_s"] >= 0.2]
    lp = float(np.polyfit([r["midi"] / 12 for r in lv], [r["level_db"] for r in lv], 1)[0])
    dl, db_, sds = [], [], []
    for m in {r["midi"] for r in rows}:
        sub = [r for r in rows if r["midi"] == m]
        if len(sub) < 2:
            continue
        lev = np.array([r["level_db"] for r in sub])
        bri = np.array([r["above_3k_db"] for r in sub])
        dl += list(lev - lev.mean())
        db_ += list(bri - bri.mean())
        sds.append(float(lev.std()))
    cents = np.array([r["cents"] for r in rows if np.isfinite(r["cents"])])
    out = {
        "above_3k_db": regs,
        "level_per_octave_db": lp,
        "brightness_per_level_db": float(np.polyfit(dl, db_, 1)[0]) if dl else float("nan"),
        "level_sd_db": float(np.median(sds)) if sds else float("nan"),
        "cents_sd": float(cents.std()),
        "cents_worst": float(np.abs(cents).max()),
        "octave_below": int(sum(r["sub_db"] > SUB_FAINT_DB for r in rows)),
        "notes": len(rows),
    }
    if burst_rows:
        b = np.array([r["db"] for r in burst_rows])
        out |= {"burst_median_db": float(np.median(b)), "bursts_over_15db": int((b > 15).sum())}
    return out


def print_summary(name: str, s: dict) -> None:
    print(
        f"{name:10s} >3k {' / '.join(f'{v:.0f}' for v in s['above_3k_db'])} dB  level/oct "
        f"{s['level_per_octave_db']:+.1f}  bright/level {s['brightness_per_level_db']:+.2f}  "
        f"level sd {s['level_sd_db']:.1f}  tuning {s['cents_sd']:.1f} c (worst "
        f"{s['cents_worst']:.0f})  octave below {s['octave_below']} of {s['notes']}"
        + (
            f"  bursts {s['burst_median_db']:+.1f} dB, {s['bursts_over_15db']} over 15"
            if "burst_median_db" in s
            else ""
        )
    )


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
        "main": str(sv.PLAYER / f"{a.piece}.wav"),
    }  # fmt: skip
    played = timeline(a.piece, a.seed)
    res = {"goff": goff_notes(a.piece)}
    summ = {"goff": summary(res["goff"])}
    for name, wav in takes.items():
        res[name] = model_notes(Path(wav), played)
        summ[name] = summary(res[name], bursts(Path(wav), res[name]))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"notes_{a.piece}.json").write_text(json.dumps(res, indent=0), encoding="utf-8")
    (OUT / f"notes_{a.piece}_summary.json").write_text(json.dumps(summ, indent=1), encoding="utf-8")
    for rname, lo, hi in sv.REGISTERS:
        print(f"\n=== {rname} ===")
        print(f"{'take':8s}  n " + " ".join(f"{k[:10]:>10s}" for k in KEYS))
        for name, rows in res.items():
            m = medians(rows, lo, hi)
            if m:
                print(f"{name:8s} {m['n']:3d} " + " ".join(f"{m[k]:10.2f}" for k in KEYS))
                print(f"{'':13s}h1-h10 " + " ".join(f"{v:6.1f}" for v in m["h_db"]))
    print()
    for name, s in summ.items():
        print_summary(name, s)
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
