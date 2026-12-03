"""Sweeps for the ear (2026-12-03, the user's idea): one note held while one value moves slowly up
and back down, so the user can mark by ear where it sounds best (the Sweep Ear Test page). The
main oboe as it is (its own cell for the note), one control overridden per sample:
- ``lips``: the lips' beating pressure p_M (Pa; how hard they press: the reed's rest opening);
- ``breath``: the mouth pressure, x the note's own (Ob1's) breath;
- ``reed``: the reed's resonance (Hz; where the lips sit on the reed);
- ``damping``: the lips' damping (1/s).

    uv run --extra fast --extra listen python scripts/oboe_sweep_listen.py [--only NAME ...]
        -> reports/woodwind/oboe/sweeps/<name>.wav (48 kHz, 16 bit, the whole file at -20 LUFS: levels
           inside it are true), <name>.png (the spectrogram, 0-6 kHz, edge to edge in time),
           manifest.json (every sweep: note, what moves, the value every 50 ms, and the audit's
           measures every 50 ms: pitch re the note, the regime, the level)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.invented import common  # noqa: E402
from varimu.woodwind import air  # noqa: E402
from varimu.woodwind import double_reed as dr  # noqa: E402
from varimu.woodwind import oboe as ob  # noqa: E402
from varimu.woodwind import oboe_design as od  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "oboe" / "sweeps"
RAMP_S = 12.0  # each way
LEAD_S = 1.0  # held at the start value before the ramp
FS_OUT = 48000
# name: (note, what moves, start, peak, unit, velocity)
SWEEPS = {
    "D4_lips": ("D4", "lips", 7000.0, 17000.0, "Pa", 2 / 3),
    "As3_lips": ("A#3", "lips", 7000.0, 17000.0, "Pa", 2 / 3),
    "C4_lips": ("C4", "lips", 7000.0, 17000.0, "Pa", 2 / 3),
    "D4_breath": ("D4", "breath", 0.6, 1.6, "x the note's breath", 2 / 3),
    "As3_breath": ("A#3", "breath", 0.6, 1.6, "x the note's breath", 2 / 3),
    "D4_reed": ("D4", "reed", 1200.0, 3600.0, "Hz", 2 / 3),
}


def ramp(n: int, a: float, b: float) -> np.ndarray:
    """a for LEAD_S, a -> b over RAMP_S, b -> a over RAMP_S, a for LEAD_S (raised-cosine ends)."""
    t = np.arange(n) / air.FS_SIM
    x = np.clip((t - LEAD_S) / RAMP_S, 0, 2)
    up = np.where(x <= 1, x, 2 - x)
    return a + (b - a) * up


def render(name: str) -> dict:
    note, what, a, b, unit, vel = SWEEPS[name]
    geo = od.main_oboe()
    m = ob.midi_of(note)
    seconds = 2 * LEAD_S + 2 * RAMP_S
    ev = [dr.Event(0.02, m, True, vel), dr.Event(seconds - 0.3, m, False)]
    ctl = od.perform(geo, ev, seconds, seed=1)
    n = ctl.mouth_pa.size
    v = ramp(n, a, b)
    if what == "lips":
        ctl.p_m_pa = v
    elif what == "breath":
        ctl.mouth_pa = ctl.mouth_pa * v
    elif what == "reed":
        ctl.reed_hz = v
    elif what == "damping":
        ctl.damping_s = v
    out = od.simulate(geo, ctl)
    y = signal.resample_poly(out["radiated"], FS_OUT, air.FS_SIM)
    y = y * common.loudness_gain(y)
    y *= min(1.0, 0.98 / max(float(np.max(np.abs(y))), 1e-12))
    OUT.mkdir(parents=True, exist_ok=True)
    sf.write(OUT / f"{name}.wav", y.astype(np.float32), FS_OUT, subtype="PCM_16")
    spectrogram(y, OUT / f"{name}.png")
    # the value and the audit every 50 ms
    hop = 0.05
    ts = np.arange(0, len(y) / FS_OUT, hop)
    val = np.interp(ts, np.arange(n) / air.FS_SIM, v)
    mp = signal.resample_poly(out["mouthpiece"], 1, 2)
    fs2 = air.FS_SIM // 2
    t, f, _ = air.yin_track(
        mp, fs2, fmin=0.4 * air.hz(m), fmax=3.2 * air.hz(m), frame_s=0.02, hop_s=0.005
    )
    cents = 1200 * np.log2(f / air.hz(m))
    c50 = [None if not np.isfinite(x) else round(float(x), 1) for x in np.interp(ts, t, cents)]
    env = np.sqrt(np.convolve(y * y, np.ones(2400) / 2400, "same"))
    lv = 20 * np.log10(np.maximum(env[(ts * FS_OUT).astype(int).clip(0, len(y) - 1)], 1e-9))
    return {
        "name": name, "note": note, "what": what, "unit": unit, "start": a, "peak": b,
        "velocity": vel, "seconds": round(len(y) / FS_OUT, 3), "lead_s": LEAD_S, "ramp_s": RAMP_S,
        "hop_s": hop, "value": [round(float(x), 4) for x in val],
        "cents": c50, "level_db": [round(float(x), 1) for x in lv],
        "wav": f"{name}.wav", "png": f"{name}.png",
    }  # fmt: skip


def spectrogram(y: np.ndarray, path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    f, t, s = signal.spectrogram(y, FS_OUT, nperseg=2048, noverlap=2048 - 480, scaling="spectrum")
    keep = f <= 6000
    db = 10 * np.log10(np.maximum(s[keep], 1e-14))
    db = np.clip(db, db.max() - 80, None)
    fig = plt.figure(figsize=(16, 3), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.imshow(db, origin="lower", aspect="auto", cmap="magma",
              extent=(0, len(y) / FS_OUT, 0, 6000), interpolation="nearest")  # fmt: skip
    ax.set_axis_off()
    fig.savefig(path, dpi=100)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    names = a.only or list(SWEEPS)
    from multiprocessing import Pool

    with Pool(min(6, len(names))) as p:
        res = p.map(render, names)
    path = OUT / "manifest.json"
    old = {s["name"]: s for s in json.loads(path.read_text())["sweeps"]} if path.exists() else {}
    for r in res:
        old[r["name"]] = r
    order = [k for k in SWEEPS if k in old] + [k for k in old if k not in SWEEPS]
    path.write_text(
        json.dumps({"instrument": "the main oboe (config/woodwind/oboe.json)",
                    "sweeps": [old[k] for k in order]}),
        encoding="utf-8",
    )  # fmt: skip
    for r in res:
        c = [x for x in r["cents"] if x is not None]
        print(
            f"{r['name']}: {r['seconds']} s, cents off > 150 in {100 * np.mean(np.abs(c) > 150):.0f} % of frames"
        )


if __name__ == "__main__":
    main()
