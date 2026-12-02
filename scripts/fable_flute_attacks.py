"""How fast real flutes speak, measured as the model's speech is
(docs/fable/FLUTE_TONE_FABLE.md "Experiments": the speech target).

    uv run --extra fast --extra listen python scripts/fable_flute_attacks.py

The searches cost a cell's speech beyond 25 periods (``flute_embouchure.SPEAK_FREE_CYCLES``,
after Grobben's 20-25 cycles for a staccato), which pushed the jet's growth up (ALPHA_I_H 0.3 ->
0.4) and the cells to W / h 10. Here the fundamental's rise is read off single recorded notes
(TinySOL ordinario pp / mf / ff, Philharmonia "normal" notes) the same way: the fundamental's
envelope (+-15 %, 4 ms smoothing) from 5 % to 70 % of its held level, in ms and in periods. The
5 % start makes it independent of where a recording's silence ends; the model's notes are read
the same way (the "b" cells and, if present, the measured-growth cells).

Writes reports/woodwind/fable/flute_tone/attacks.json and prints medians per register.
"""

from __future__ import annotations

import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy import signal

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import fable_flute_survey as sv  # noqa: E402

from varimu.woodwind.air import FS_SIM, hz  # noqa: E402
from varimu.woodwind.fable import jetx, tone  # noqa: E402

OUT = sv.OUT
REGISTERS = (("C4-B4", 60, 71), ("C5-F#5", 72, 78), ("G5-B5", 79, 83), ("C6-E6", 84, 88))


def rise(x: np.ndarray, fs: float, midi: int) -> dict | None:
    """The fundamental's 5 % -> 70 % rise: ms and periods (None when no clean attack)."""
    f0 = hz(midi)
    sos = signal.butter(2, (f0 * 0.85, f0 * 1.15), "bandpass", fs=fs, output="sos")
    env = np.abs(signal.hilbert(signal.sosfiltfilt(sos, x)))
    k = max(int(0.004 * fs), 1)
    env = np.convolve(env, np.ones(k) / k, "same")
    on = np.flatnonzero(env > 0.5 * env.max())
    if on.size < int(0.15 * fs):
        return None
    a, b = on[0], on[-1]
    q = (b - a) // 4
    held = float(np.median(env[a + q : b - q]))
    up = np.flatnonzero(env > 0.7 * held)
    if not up.size or up[0] == 0:
        return None
    t70 = up[0]
    below = np.flatnonzero(env[:t70] < 0.05 * held)
    if not below.size:
        return None  # the recording starts inside the note
    t5 = below[-1]
    ms = (t70 - t5) / fs * 1e3
    return {"ms": float(ms), "periods": float(ms * 1e-3 * f0)}


def _real(item: tuple[str, int, str]) -> tuple[str, int, dict | None]:
    name, m, path = item
    try:
        x = tone.load(path)
    except Exception:  # noqa: BLE001
        return name, m, None
    return name, m, rise(x, tone.FS, m)


def _model(job: tuple[str, int, dict, dict]) -> tuple[str, int, dict | None]:
    name, m, cell, consts = job
    out = jetx.held(m, cell, seconds=0.9, **consts)
    return name, m, rise(out["radiated"], FS_SIM, m)


def main() -> None:
    items = []
    for dyn in ("pp", "mf", "ff"):
        items += [(f"tinysol_{dyn}", m, p) for m, p in sv.tinysol(dyn)]
    for dyn, word in (("pp", "pianissimo"), ("mf", "mezzo-forte"), ("ff", "forte")):
        items += [(f"philharmonia_{dyn}", m, p) for m, p in sv.philharmonia(word)]
    items = [it for it in items if 60 <= it[1] <= 88]
    jobs = []
    for name, emb, consts in (("model_b", "search_v5,search_v4a", jetx.TONE_B),
                              ("model_now", "search_v8", jetx.TONE_NOW)):  # fmt: skip
        jobs += [(name, m, c, consts) for m, c in jetx.cells(emb).items()]
    ern = {**jetx.TONE_B, "ALPHA_I_H": 0.195, "DELTA_D_SCALE": 2.25}
    for tag in ("pp", "mf", "pp_level"):
        path = OUT / f"search_ern_{tag}.json"
        if path.exists():
            res = json.loads(path.read_text(encoding="utf-8"))
            for v in res["notes"].values():
                if v:
                    f = v["final"]
                    jobs.append((f"model_ern_{tag}", int(f["midi"]),
                                 {k: f[k] for k in jetx.CELL_KEYS if k in f}, ern))  # fmt: skip
    rows: dict[str, dict[int, dict]] = {}
    with ProcessPoolExecutor(6) as ex:
        for name, m, r in list(ex.map(_real, items, chunksize=4)) + list(ex.map(_model, jobs)):
            if r is not None:
                rows.setdefault(name, {})[m] = r
    (OUT / "attacks.json").write_text(json.dumps(rows, indent=0), encoding="utf-8")
    print("the fundamental's 5 % -> 70 % rise: median ms (periods), notes")
    print(f"{'source':18s} " + " ".join(f"{r[0]:>20s}" for r in REGISTERS))
    for name, notes in rows.items():
        cols = []
        for _, lo, hi in REGISTERS:
            v = [d for m, d in notes.items() if lo <= m <= hi]
            if not v:
                cols.append("-")
                continue
            ms = np.median([d["ms"] for d in v])
            per = np.median([d["periods"] for d in v])
            cols.append(f"{ms:5.0f} ({per:4.0f}) n{len(v):2d}")
        print(f"{name:18s} " + " ".join(f"{c:>20s}" for c in cols))


if __name__ == "__main__":
    main()
