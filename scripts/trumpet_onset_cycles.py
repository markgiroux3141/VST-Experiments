"""A tongued note's first 60 ms cycle by cycle, the model against URMP's players
(docs/TRUMPET_HANDOFF.md, seventh session, task B: "is the model's onset really on pitch, or does
the analyzer miss it?").

The articulation measure (``varimu.performance.articulation``: 25 ms YIN frames every 5 ms) can't
see inside an attack's first cycles. Here each note is measured the same way on a recording and a
render: the sound band-passed 0.75-1.3 f0 around the note's own steady pitch (the median period
over its middle), the note's acoustic start where that band first reaches -20 dB re the middle's
level after its minimum in the gap, and from there every cycle's period in cents re the steady
pitch, binned every 5 ms to 60 ms, with the level (dB re the middle) in the same bins; settled:
the time until the cycles stay within 10 c (articulation.SETTLE_CENTS) to the end of the note's
first 30 %.

Notes: tongued notes after a gap (at least 40 ms from the note before's end) of 0.25 s or more.
URMP: the three lyrical parts the pieces play (their annotations' onsets and pitches); the model:
the Ode to Joy (trumpet_phrases.py, every note tongued with a gap) at mf, seeds 1-3, as the player
plays it now.

    uv run --no-sync python scripts/trumpet_onset_cycles.py

-> reports/woodwind/trumpet/onset_cycles.json
"""

from __future__ import annotations

import importlib.util
import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy import signal

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.woodwind import lips, study  # noqa: E402
from varimu.woodwind import trumpet_lab as lab  # noqa: E402
from varimu.woodwind import trumpet_player as tp  # noqa: E402
from varimu.woodwind import trumpet_tension as tension  # noqa: E402
from varimu.woodwind.brass import hz  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "trumpet" / f"onset_cycles{lab.tag()}.json"
BINS_S = np.arange(0.0, 0.06, 0.005)
GAP_S, MIN_DUR_S = 0.04, 0.25


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def note_onset(x: np.ndarray, fs: float, on_s: float, dur_s: float, midi: int) -> dict | None:
    f_nom = hz(midi)
    a = max(int((on_s - 0.06) * fs), 0)
    b = min(int((on_s + dur_s) * fs), x.size)
    seg = x[a:b] - np.mean(x[a:b])
    sos = signal.butter(4, (0.75 * f_nom, 1.3 * f_nom), "bandpass", fs=fs, output="sos")
    y = signal.sosfiltfilt(sos, seg)
    k = np.flatnonzero((y[:-1] < 0) & (y[1:] >= 0)).astype(float)
    if k.size < 20:
        return None
    i = k.astype(int)
    k = k + y[i] / (y[i] - y[i + 1])
    t = k[:-1] / fs + a / fs
    per = np.diff(k) / fs
    mid = (t > on_s + 0.3 * dur_s) & (t < on_s + 0.8 * dur_s)
    if mid.sum() < 10:
        return None
    f_st = 1 / np.median(per[mid])
    c = 1200 * np.log2((1 / per) / f_st)
    # the level in 2 ms frames, the start at -20 dB re the middle
    hop = int(0.002 * fs)
    m = y.size // hop
    lv = 10 * np.log10(np.maximum(np.mean(y[: m * hop].reshape(m, hop) ** 2, axis=1), 1e-30))
    tl = a / fs + (np.arange(m) + 0.5) * hop / fs
    ref = float(np.median(lv[(tl > on_s + 0.3 * dur_s) & (tl < on_s + 0.8 * dur_s)]))
    # the gap: the level's minimum between the note before and the onset (the band also passes a
    # neighbouring note's tail, so the start is searched from there)
    win = np.flatnonzero((tl > on_s - 0.06) & (tl < on_s + 0.04))
    if not win.size:
        return None
    gmin = win[np.argmin(lv[win])]
    up = np.flatnonzero((lv > ref - 20) & (np.arange(m) > gmin))
    if not up.size:
        return None
    t0 = float(tl[up[0]])
    if t0 > on_s + 0.08:  # nothing near the annotated onset
        return None
    cb, lb = [], []
    for b0 in BINS_S:
        s = (t >= t0 + b0) & (t < t0 + b0 + 0.005)
        cb.append(float(np.median(c[s])) if s.any() else float("nan"))
        s2 = (tl >= t0 + b0) & (tl < t0 + b0 + 0.005)
        lb.append(float(np.mean(lv[s2]) - ref) if s2.any() else float("nan"))
    # settled: the time from the start until the cycles stay within 10 c of the steady pitch
    # (articulation.SETTLE_CENTS)
    after = t >= t0
    bad = np.flatnonzero(after & (t < on_s + 0.3 * dur_s) & (np.abs(c) > 10))
    settle = float(t[bad[-1]] - t0) if bad.size else 0.0
    return {"cents": cb, "level": lb, "settle_ms": round(1e3 * settle, 1),
            "nominal_c": round(1200 * math.log2(f_st / f_nom), 1)}  # fmt: skip


def gapped(notes: list[tuple[float, int, float]]) -> list[tuple[float, int, float]]:
    out = []
    for j, (on, m, d) in enumerate(notes):
        prev_end = notes[j - 1][0] + notes[j - 1][2] if j else -1.0
        if on - prev_end >= GAP_S and d >= MIN_DUR_S:
            out.append((on, m, d))
    return out


def _urmp(piece: str):
    pieces = _load("trumpet_pieces", "trumpet_pieces.py")
    x, fs, notes = pieces.urmp_audio(piece)
    x = np.asarray(x, float)
    if x.ndim > 1:
        x = x.mean(axis=1)
    nn = gapped([(n.onset_s, n.midi, n.dur_s) for n in notes])
    return f"urmp_{piece}", [r for on, m, d in nn if (r := note_onset(x, fs, on, d, m))]


def _model(seed: int):
    ph = _load("trumpet_phrases", "trumpet_phrases.py")
    line = tp.from_phrase(ph.passages()["ode"].notes)
    for n in line:
        n.vel = tension.VEL
    ctl = tp.controls(line, tension.chart(), tp.seconds_of(line), tp.Habits(), seed=seed)
    horn, net = lab.net_for()
    y = study.to48(lips.simulate(horn, ctl, lab.LIP, net, nl=1.0, radiation=lab.RAD)["radiated"])
    nn = gapped([(n.onset_s, n.midi, n.dur_s) for n in line])
    return f"model_s{seed}", [r for on, m, d in nn if (r := note_onset(y, 48_000, on, d, m))]


def _job(arg):
    kind, v = arg
    return _urmp(v) if kind == "urmp" else _model(v)


def summary(rows: list[dict]) -> dict:
    c = np.array([r["cents"] for r in rows])
    lv = np.array([r["level"] for r in rows])
    return {
        "notes": len(rows),
        "bins_ms": [round(1e3 * b) for b in BINS_S],
        "cents_median": [round(float(v), 1) for v in np.nanmedian(c, axis=0)],
        "cents_q25": [round(float(v), 1) for v in np.nanpercentile(c, 25, axis=0)],
        "cents_q75": [round(float(v), 1) for v in np.nanpercentile(c, 75, axis=0)],
        "level_median_db": [round(float(v), 1) for v in np.nanmedian(lv, axis=0)],
        "settle_ms_median": round(float(np.median([r["settle_ms"] for r in rows])), 1),
        "settle_ms_q25_q75": [
            round(float(v), 1) for v in np.percentile([r["settle_ms"] for r in rows], [25, 75])
        ],  # fmt: skip
    }


def main() -> None:
    jobs = [("urmp", p) for p in ("air", "jesu", "arioso")] + [("model", s) for s in (1, 2, 3)]
    with ProcessPoolExecutor(3) as ex:
        res = dict(ex.map(_job, jobs))
    out = {k: summary(v) for k, v in res.items()}
    out["urmp"] = summary([r for k, v in res.items() if k.startswith("urmp") for r in v])
    out["model"] = summary([r for k, v in res.items() if k.startswith("model") for r in v])
    for k in ("urmp", "model"):
        s = out[k]
        print(
            f"{k}: {s['notes']} notes, settle {s['settle_ms_median']} ms {s['settle_ms_q25_q75']}"
        )
        print("   ms      ", s["bins_ms"])
        print("   cents   ", s["cents_median"])
        print("   q25     ", s["cents_q25"])
        print("   q75     ", s["cents_q75"])
        print("   level dB", s["level_median_db"])
    OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
