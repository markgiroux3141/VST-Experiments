"""How far above its speaking threshold the clarinet plays soft notes, and what a margin buys
(docs/WOODWIND_PLAN.md, "The breath's margin", 2026-12-02).

The loudness law (``varimu.woodwind.loudness``) puts pp at the lowest breath at which a note was
heard to speak tongued in a held note (measured from 0.45 s on): 1.00-1.04x that threshold, where
players play piano at ~1.1-1.35x (Pamies-Vila et al. 2018). Here every note is tongued from
silence at pp / p / mf with the breath floored at ``k`` x the note's threshold (k 1.0 = today's
law), and measured as the Iowa notes are: the time from the first sound (-35 dB re steady) to a
steady pitch, the vented first resonance's level re the fundamental in the attack's windows, the
steady level. The Iowa pp / mf notes are measured the same way.

    uv run --extra fast python scripts/clarinet_margin_study.py [--k 1.0 1.1 1.2] [--workers 12]
        -> reports/woodwind/clarinet/margin.json
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.woodwind import air, loudness  # noqa: E402
from varimu.woodwind import clarinet as cl  # noqa: E402
from varimu.woodwind import reference as ref  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "clarinet" / "margin.json"
VELS = {"pp": 0.0, "p": 0.12, "mf": 0.25}
KEY_S = 0.05
HOLD_S = 0.75
WINDOWS_MS = ((0, 30), (30, 60), (60, 100))
_ORIG = loudness.clarinet_gamma


def threshold(midi: int) -> float:
    t = loudness.clarinet_table().get(midi)
    return float(t[0][0]) if t is not None else float("nan")


def floored(k: float):
    def gamma(midi: int, vel: float) -> float:
        g = _ORIG(midi, vel)
        g0 = threshold(midi)
        return max(g, k * g0) if math.isfinite(g0) else g

    return gamma


def envelope(x: np.ndarray, fs: float) -> tuple[np.ndarray, int]:
    hop = int(0.002 * fs)
    env = np.sqrt(np.convolve(x * x, np.ones(2 * hop) / (2 * hop), "same"))[::hop]
    return env, hop


def onset(x: np.ndarray, fs: float, steady: float) -> int:
    env, hop = envelope(x, fs)
    return int(np.argmax(env > steady * 10 ** (-35 / 20)) * hop)


def to_pitch_ms(x: np.ndarray, fs: float, f0: float, on: int) -> float:
    """From sample ``on``: the first of 20 YIN frames (1 ms hop) in a row within 30 c of the
    note's steady pitch (the last 100 frames' median); nan if never."""
    seg = x[on : on + int(0.6 * fs)]
    t, f, _ = air.yin_track(seg, fs, fmin=0.4 * f0, fmax=2.5 * f0, frame_s=0.012, hop_s=0.001)
    steady = np.nanmedian(f[-100:])
    if not np.isfinite(steady) or abs(1200 * math.log2(steady / f0)) > 80:
        return float("nan")
    ok = ~np.isnan(f)
    ok[ok] = np.abs(1200 * np.log2(f[ok] / steady)) < 30
    run = 0
    for i, v in enumerate(ok):
        run = run + 1 if v else 0
        if run >= 20:
            return float(1000 * t[i - 19])
    return float("nan")


def first_mode_db(x: np.ndarray, fs: float, f0: float, on: int) -> list[float]:
    out = []
    for a, b in WINDOWS_MS:
        seg = x[on + int(a * fs / 1000) : on + int(b * fs / 1000)]
        n = max(8192, 1 << int(np.ceil(np.log2(seg.size))))
        spec = np.abs(np.fft.rfft(seg * np.hanning(seg.size), n))
        f = np.fft.rfftfreq(n, 1 / fs)
        low = spec[(f > 0.3 * f0) & (f < 0.6 * f0)].max()
        fund = spec[(f > 0.9 * f0) & (f < 1.1 * f0)].max()
        out.append(round(float(20 * np.log10(low / max(fund, 1e-30))), 1))
    return out


def measure(x: np.ndarray, fs: float, f0: float, key: int | None) -> dict:
    env, hop = envelope(x, fs)
    tail = (
        env[int(0.4 * fs / hop) :]
        if key is not None
        else env[np.argmax(env > 0.3 * env.max()) :][:300]
    )
    steady = float(np.median(tail)) if tail.size else 0.0
    if steady <= 0:
        return {"speaks": False}
    on = onset(x, fs, steady)
    row = {
        "level_db": round(float(20 * np.log10(steady)), 2),
        "to_pitch_ms": round(to_pitch_ms(x, fs, f0, on), 1),
        "first_mode_db": first_mode_db(x, fs, f0, on),
    }
    if key is not None:
        row["sound_after_key_ms"] = round(1000 * (on - key) / fs, 1)
    row["speaks"] = bool(np.isfinite(row["to_pitch_ms"]))
    return row


def run(args) -> dict:
    midi, dyn, k = args
    loudness.clarinet_gamma = floored(k)
    geo = cl.tune(verbose=False)
    ev = [air.Event(KEY_S, midi, True, VELS[dyn]), air.Event(KEY_S + HOLD_S, midi, False)]
    ctl = cl.perform(ev, KEY_S + HOLD_S + 0.02, ideal=True)
    y = cl.simulate(geo, ctl)["radiated"]
    y = signal.resample_poly(y, 1, 2)
    fs = air.FS_SIM / 2
    g = loudness.clarinet_gamma(midi, VELS[dyn])
    row = {"midi": midi, "note": cl.name_of(midi + cl.WRITTEN_SHIFT), "dyn": dyn, "k": k}
    row["gamma"] = round(g, 4)
    row["x_threshold"] = round(g / threshold(midi), 3)
    row |= measure(y[: int((KEY_S + HOLD_S) * fs)], fs, air.hz(midi), int(KEY_S * fs))
    return row


def real(dyn: str) -> list[dict]:
    rows = []
    for octv in ("D3B3", "C4B4", "C5B5"):
        x, fs = sf.read(ref.IOWA / f"BbClar.{dyn}.{octv}.aiff")
        x = x.mean(axis=1) if x.ndim > 1 else x
        hop = int(0.01 * fs)
        env = np.sqrt(np.convolve(x * x, np.ones(hop) / hop, "same"))[::hop]
        on = 20 * np.log10(np.maximum(env, 1e-12) / env.max()) > -35
        runs, s = [], None
        for i, v in enumerate(np.append(on, False)):
            if v and s is None:
                s = i
            elif not v and s is not None:
                if (i - s) * 0.01 > 0.3:
                    runs.append((max(s - 5, 0) * hop, i * hop))
                s = None
        for m, (a, b) in zip(ref.OCTAVES[octv], runs, strict=False):
            if m < cl.LOWEST or m - cl.LOWEST > 40:
                continue
            row = {"midi": m, "note": cl.name_of(m + cl.WRITTEN_SHIFT), "dyn": dyn}
            rows.append(row | measure(x[a:b], fs, air.hz(m), None))
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--k", type=float, nargs="*", default=[1.0, 1.1, 1.2])
    ap.add_argument("--dyn", nargs="*", default=list(VELS))
    ap.add_argument("--workers", type=int, default=12)
    args = ap.parse_args()
    cl.tune(verbose=False)
    notes = sorted(loudness.clarinet_table())
    jobs = [(m, d, k) for k in args.k for d in args.dyn for m in notes]
    with ProcessPoolExecutor(args.workers) as pool:
        model = list(pool.map(run, jobs))
    out = {"model": model, "real": real("pp") + real("mf")}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")

    def med(rows, key):
        v = [r[key] for r in rows if r.get("speaks") and np.isfinite(r.get(key, np.nan))]
        return f"{np.median(v):6.1f}" if v else "   -  "

    def fm(rows, i):
        v = [r["first_mode_db"][i] for r in rows if r.get("speaks")]
        return f"{np.median(v):+6.1f}" if v else "   -  "

    for reg, lo, hi in (("chalumeau", 50, 67), ("throat", 67, 71), ("clarion", 71, 83)):
        print(f"\n{reg} (concert {lo}-{hi - 1}): median to-pitch ms, first mode 0-30 / 30-60 dB")
        for dyn in ("pp", "mf"):
            rr = [r for r in out["real"] if r["dyn"] == dyn and lo <= r["midi"] < hi]
            n_ok = sum(r["speaks"] for r in rr)
            print(
                f"  Iowa {dyn:3s}        {med(rr, 'to_pitch_ms')}  {fm(rr, 0)} {fm(rr, 1)}  "
                f"{n_ok}/{len(rr)}"
            )
        for k in args.k:
            for dyn in args.dyn:
                rr = [r for r in model if r["dyn"] == dyn and r["k"] == k and lo <= r["midi"] < hi]
                lv = [r["level_db"] for r in rr if r.get("speaks")]
                lvm = np.median(lv) if lv else float("nan")
                n_ok = sum(r["speaks"] for r in rr)
                print(
                    f"  k {k:.2f} {dyn:3s}   {med(rr, 'to_pitch_ms')}  {fm(rr, 0)} {fm(rr, 1)}  "
                    f"{n_ok}/{len(rr)}  level {lvm:6.1f} dB"
                )


if __name__ == "__main__":
    main()
