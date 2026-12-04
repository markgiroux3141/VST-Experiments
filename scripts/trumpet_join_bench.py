"""The trumpet's note changes against URMP's (docs/TRUMPET_PLAN.md TP5, "Noisy joins" and "The
door lip adopted"): the player's coordination (the tongue's stop, the pistons inside it, the
attack's speed) set so the joins measure as real players' do.

Invented two-note lines, each isolating a kind of join (the user's rule: phrases that isolate the
symptom): concert F4 <-> G4 (open <-> 1+2), F4 <-> Bb4 (a partial, no valve), C4 <-> D4
(1+3 <-> 1+2, three fingers), four notes 0.45 s apart, tongued or slurred, at p and mf, on the
trumpet as it plays (door lip, steepening, bell). Per join:

- the energy between both notes' harmonics above 500 Hz, its peak over the join re the held
  note after it, and the 8-16 kHz band's peak over that band's own level in the held note
  (scripts/trumpet_diag/join_noise.py's measures; URMP's lyrical excerpts -32 / -33 dB, +1.4-1.6);
- the dip, overshoot and flash (scripts/trumpet_pieces_tone.transitions; URMP -10 to -14 dB,
  about 0, 0 to 2 dB);
- the share of the spacing the old note sounds on its pitch (10 ms pitch frames within 50 c;
  URMP's annotations: 0.97-0.98 in the lyrical parts);
- the attack's rise (varimu.performance.articulation; URMP 15 ms, PHENICX 10).

    uv run --extra fast --extra listen python scripts/trumpet_join_bench.py [--variants A B ...]
        [--urmp]

-> reports/woodwind/trumpet/join_bench/<variant>.json, summary.json, a .wav per line
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.performance import align  # noqa: E402
from varimu.performance import articulation as art  # noqa: E402
from varimu.woodwind import lips, study  # noqa: E402
from varimu.woodwind import trumpet_lab as lab  # noqa: E402
from varimu.woodwind import trumpet_player as tp  # noqa: E402
from varimu.woodwind import trumpet_tension as tension  # noqa: E402


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


jn = _load("jn", "trumpet_diag/join_noise.py")
tt = _load("tt", "trumpet_pieces_tone.py")
OUT = ROOT / "reports" / "woodwind" / "trumpet" / ("join_bench" + lab.tag())  # variants apart
FS = 48_000
PAIRS = {"valve": (65, 67), "partial": (65, 70), "valve3": (60, 62)}
DYNS = ("p", "mf")
ARTS = ("tongued", "slurred")
SPACING_S = 0.45

# The candidates: overrides of trumpet_player.LYRICAL (name -> dict), in the order run.
VARIANTS: dict[str, dict] = {
    "before": {},  # the player as it was (the pistons under the blown note, a ~4 ms seal)
    "stop25": {"stop_s": 0.025},
    "stop25_valves": {"stop_s": 0.025, "valve_margin_s": 0.002},
    "stop40_valves": {"stop_s": 0.040, "valve_margin_s": 0.002},
    "stop25_valves_r16": {"stop_s": 0.025, "valve_margin_s": 0.002, "tongue_release_s": 0.016},
    "stop40_valves_r16": {"stop_s": 0.040, "valve_margin_s": 0.002, "tongue_release_s": 0.016},
    "stop40_valves_r25": {"stop_s": 0.040, "valve_margin_s": 0.002, "tongue_release_s": 0.025},
    # round 2: the dip above is too deep (-19 to -33 dB against URMP's -10 to -14): shorter seals
    "stop8_valves_r16": {"stop_s": 0.008, "valve_margin_s": 0.002, "tongue_release_s": 0.016},
    "stop8_valves_r25": {"stop_s": 0.008, "valve_margin_s": 0.002, "tongue_release_s": 0.025},
    "stop12_valves_r25": {"stop_s": 0.012, "valve_margin_s": 0.002, "tongue_release_s": 0.025},
    "stop16_valves_r25": {"stop_s": 0.016, "valve_margin_s": 0.002, "tongue_release_s": 0.025},
    "stop0_valves_r25": {"stop_s": 0.0, "valve_margin_s": 0.002, "tongue_release_s": 0.025},
    "stop8_r25": {"stop_s": 0.008, "tongue_release_s": 0.025},
    # round 3: the dry players' (PHENICX-Anechoic) joins dip -26 dB, URMP's booth fills theirs
    "stop30_valves": {"stop_s": 0.030, "valve_margin_s": 0.002},
    "stop30_valves_r12": {"stop_s": 0.030, "valve_margin_s": 0.002, "tongue_release_s": 0.012},
    "stop35_valves_r12": {"stop_s": 0.035, "valve_margin_s": 0.002, "tongue_release_s": 0.012},
    "stop30_valves_r16": {"stop_s": 0.030, "valve_margin_s": 0.002, "tongue_release_s": 0.016},
}


def line(pair: str, slurred: bool, dyn: str) -> list[tp.LineNote]:
    a, b = PAIRS[pair]
    v = lab.DYNAMICS[dyn]
    out = []
    for k, m in enumerate((a, b, a, b)):
        dur = SPACING_S if k < 3 else 0.8
        out.append(tp.LineNote(m, 0.3 + k * SPACING_S, dur, slurred and k > 0, v))
    return out


def habits_of(over: dict) -> tp.Habits:
    return replace(tp.LYRICAL, **over)


def pitched_share(x: np.ndarray, fs: float, notes) -> list[float]:
    """Per join (note k-1 -> k): the share of their spacing in which note k-1 sounds on its pitch
    (10 ms frames within 50 c), counted from its onset."""
    trk = align.pitch_track(x, fs, fmin=140.0, fmax=1500.0, hop_s=0.01)
    out = []
    for k in range(1, len(notes)):
        on0, m0 = notes[k - 1][0], notes[k - 1][1]
        on1 = notes[k][0]
        sel = (trk.t_s >= on0) & (trk.t_s < on1)
        hit = np.abs(trk.midi[sel] - m0) < 0.5
        out.append(float(np.sum(hit)) * trk.hop_s / (on1 - on0))
    return out


def measure(y: np.ndarray, fs: float, notes: list[tuple[float, int, float]]) -> dict:
    joins = [(notes[k][0], jn.hz(notes[k - 1][1]), jn.hz(notes[k][1]))
             for k in range(1, len(notes))]  # fmt: skip
    jm = jn.join_measures(y, fs, joins)
    nin = [art.NoteIn(on, m, d) for on, m, d in notes]
    tr_ = tt.transitions(y, fs, nin)
    rise = art.summary(art.measure(y, fs, nin)).get("rise_ms") or {}
    return {
        "inharmonic_peak_db": float(np.median([j["inharmonic"]["peak_db"] for j in jm])),
        "burst_8_16k_db": float(np.median([j["band_8_16k"]["excess_db"] for j in jm])),
        "dip_db": tr_["dip_db"]["median"],
        "overshoot_db": tr_["overshoot_db"]["median"],
        "flash_db": tr_["flash_db"]["median"],
        "pitched_share": float(np.median(pitched_share(y, fs, notes))),
        "rise_ms": rise.get("median"),
    }


def _run(args):
    vname, pair, art_, dyn = args
    ln = line(pair, art_ == "slurred", dyn)
    ctl = tp.controls(ln, tension.chart(), tp.seconds_of(ln), habits_of(VARIANTS[vname]), seed=1)
    horn, net = lab.net_for()
    out = lips.simulate(horn, ctl, lab.LIP, net, nl=1.0, radiation=lab.RAD)
    y = study.to48(out["radiated"])
    notes = [(n.onset_s, n.midi, n.dur_s) for n in ln]
    if not np.all(np.isfinite(y)):
        return vname, pair, art_, dyn, None, y
    return vname, pair, art_, dyn, measure(y, FS, notes), y


KEYS = ("inharmonic_peak_db", "burst_8_16k_db", "dip_db", "overshoot_db", "flash_db",
        "pitched_share", "rise_ms")  # fmt: skip


def step_urmp() -> dict:
    """URMP's lyrical parts measured the same way: the pieces' excerpts' joins (their
    annotations' notes) and the pitched share from the annotations themselves."""

    pc = _load("pc", "trumpet_pieces.py")
    res = {}
    for piece in pc.PIECES:
        x, fs, ann = pc.urmp_audio(piece)
        notes = [(n.onset_s, int(round(n.midi)), n.dur_s) for n in ann]
        joined = [k for k in range(1, len(notes))
                  if notes[k][0] - (notes[k - 1][0] + notes[k - 1][2]) < 0.15
                  and notes[k][1] != notes[k - 1][1]]  # fmt: skip
        joins = [(notes[k][0], jn.hz(notes[k - 1][1]), jn.hz(notes[k][1])) for k in joined]
        jm = jn.join_measures(x, fs, joins)
        nin = [art.NoteIn(on, m, d) for on, m, d in notes]
        tr_ = tt.transitions(x, fs, nin)
        ann_share = [notes[k - 1][2] / (notes[k][0] - notes[k - 1][0]) for k in joined]
        track_share = pitched_share(x, fs, notes)
        res[piece] = {
            "joins": len(joins),
            "inharmonic_peak_db": float(np.median([j["inharmonic"]["peak_db"] for j in jm])),
            "burst_8_16k_db": float(np.median([j["band_8_16k"]["excess_db"] for j in jm])),
            "dip_db": tr_["dip_db"]["median"],
            "overshoot_db": tr_["overshoot_db"]["median"],
            "flash_db": tr_["flash_db"]["median"],
            "pitched_share_annotations": float(np.median(ann_share)),
            "pitched_share": float(np.median([track_share[k - 1] for k in joined])),
        }
        print(f"  URMP {piece}: " + ", ".join(f"{k} {v:.2f}" if isinstance(v, float) else
                                              f"{k} {v}" for k, v in res[piece].items()),
              flush=True)  # fmt: skip
    return res


def step_renders(tag: str) -> dict:
    """The pieces' renders (scripts/trumpet_pieces.py, ``tag``: "" mf, "_soft") measured as URMP's
    parts are, on the notes as played."""
    import soundfile as sf

    pc = _load("pc", "trumpet_pieces.py")
    res = {}
    for piece in pc.PIECES:
        path = pc.OUT / f"{piece}{tag}.wav"
        if not path.exists():
            continue
        x, fs = sf.read(path)
        notes = [(n.onset_s, int(round(n.midi)), n.dur_s) for n in tt.model_notes(piece, tag)]
        joined = [k for k in range(1, len(notes))
                  if notes[k][0] - (notes[k - 1][0] + notes[k - 1][2]) < 0.15
                  and notes[k][1] != notes[k - 1][1]]  # fmt: skip
        joins = [(notes[k][0], jn.hz(notes[k - 1][1]), jn.hz(notes[k][1])) for k in joined]
        jm = jn.join_measures(x, fs, joins)
        tr_ = tt.transitions(x, fs, [art.NoteIn(on, m, d) for on, m, d in notes])
        share = pitched_share(x, fs, notes)
        res[piece] = {
            "joins": len(joins),
            "inharmonic_peak_db": float(np.nanmedian([j["inharmonic"]["peak_db"] for j in jm])),
            "burst_8_16k_db": float(np.nanmedian([j["band_8_16k"]["excess_db"] for j in jm])),
            "dip_db": tr_["dip_db"]["median"],
            "overshoot_db": tr_["overshoot_db"]["median"],
            "flash_db": tr_["flash_db"]["median"],
            "pitched_share": float(np.median([share[k - 1] for k in joined])),
        }
        print(f"  render {piece}{tag}: " + ", ".join(f"{k} {v:.2f}" for k, v in res[piece].items()),
              flush=True)  # fmt: skip
    return res


def step_phenicx() -> dict:
    """PHENICX-Anechoic's professionals (dry: the joins as the instrument makes them, no booth
    filling the gaps; non-commercial data, aggregates only): the same measures, per part."""
    import soundfile as sf

    pm = _load("pm", "trumpet_performance_measure.py")
    rows = []
    for wav in sorted((pm.PHENICX / "audio").glob("*/trumpet*.wav")):
        x, fs = sf.read(wav)
        if x.ndim > 1:
            x = x.mean(axis=1)
        ann = pm.phenicx_notes(pm.PHENICX / "annotations" / wav.parent.name / "trumpet.txt", x, fs)
        notes = [(n.onset_s, int(round(n.midi)), n.dur_s) for n in ann]
        joined = [k for k in range(1, len(notes))
                  if notes[k][0] - (notes[k - 1][0] + notes[k - 1][2]) < 0.15
                  and notes[k][1] != notes[k - 1][1]]  # fmt: skip
        if len(joined) < 3:
            continue
        joins = [(notes[k][0], jn.hz(notes[k - 1][1]), jn.hz(notes[k][1])) for k in joined]
        jm = jn.join_measures(x, fs, joins)
        tr_ = tt.transitions(x, fs, [art.NoteIn(on, m, d) for on, m, d in notes])
        share = pitched_share(x, fs, notes)
        rows.append(
            {
                "joins": len(joins),
                "inharmonic_peak_db": float(np.nanmedian([j["inharmonic"]["peak_db"] for j in jm])),
                "burst_8_16k_db": float(np.nanmedian([j["band_8_16k"]["excess_db"] for j in jm])),
                "dip_db": tr_["dip_db"]["median"],
                "flash_db": tr_["flash_db"]["median"],
                "pitched_share": float(np.median([share[k - 1] for k in joined])),
            }
        )
    res = {
        k: round(float(np.median([r[k] for r in rows])), 2)
        for k in ("inharmonic_peak_db", "burst_8_16k_db", "dip_db", "flash_db", "pitched_share")
    }
    res["parts"] = len(rows)
    res["joins"] = int(sum(r["joins"] for r in rows))
    print("  PHENICX (median of parts):", res, flush=True)
    return res


def main() -> None:
    import soundfile as sf

    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--variants", nargs="*", choices=list(VARIANTS))
    ap.add_argument("--urmp", action="store_true", help="also measure URMP's parts")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--renders", nargs="*", help="measure the pieces' renders with these tags")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "summary.json"
    summary = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if a.urmp:
        summary["urmp"] = step_urmp()
        summary["phenicx"] = step_phenicx()
    for tag in a.renders or []:
        summary[f"render{tag or '_mf'}"] = step_renders(tag)
    names = list(VARIANTS) if a.variants is None else a.variants  # --variants alone: none
    jobs = [(v, p, ar, d) for v in names for p in PAIRS for ar in ARTS for d in DYNS]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_run, jobs, chunksize=1))
    for vname in names:
        got = {f"{p} {ar} {d}": r for v, p, ar, d, r, _y in rows if v == vname}
        for v, p, ar, d, _r, y in rows:
            if v == vname and p == "valve" and d == "mf":
                yy = y / (np.max(np.abs(y)) + 1e-12) * 0.5 if np.all(np.isfinite(y)) else y * 0
                sf.write(OUT / f"{vname}_{p}_{ar}_{d}.wav", yy.astype(np.float32), FS)
        med = {}
        for ar in ARTS:
            for k in KEYS:
                vals = [r[k] for key, r in got.items() if r and ar in key and r[k] is not None]
                med[f"{ar} {k}"] = round(float(np.median(vals)), 2) if vals else None
        summary[vname] = {"habits": VARIANTS[vname], "median": med, "cells": got}
        print(f"{vname:22s} " + " | ".join(
            f"{ar[:4]}: inh {med[f'{ar} inharmonic_peak_db']} burst "
            f"{med[f'{ar} burst_8_16k_db']} dip {med[f'{ar} dip_db']} over "
            f"{med[f'{ar} overshoot_db']} flash {med[f'{ar} flash_db']} share "
            f"{med[f'{ar} pitched_share']} rise {med[f'{ar} rise_ms']}" for ar in ARTS),
            flush=True)  # fmt: skip
        for key, r in got.items():
            if r is None:
                print(f"    {key}: diverged")
            else:
                print(f"    {key:22s} " + " ".join(f"{k.split('_')[0]} {r[k]:.1f}" for k in KEYS
                                                   if r[k] is not None), flush=True)  # fmt: skip
    summary["_base"] = asdict(tp.LYRICAL)
    path.write_text(json.dumps(summary, indent=1, default=float), encoding="utf-8")


if __name__ == "__main__":
    main()
