"""The Sarabande take measured per note (docs/FLUTE_PLAN.md "A passage").

    uv run --extra listen python scripts/flute_passage_check.py [--take bars1-16_p] [--dyn pp]

For a rendered take of ``flute_sarabande.py`` (its dry WAV in reports/woodwind/flute/sarabande/,
the notes' timing from ``flute_sarabande.notes()``, the phrases laid end to end as ``render``
lays them):

- per note: the pitch (YIN's median over the note's middle, ``air.yin_track``) against the
  note, and the level (dB re the take's median note);
- per register: the time for the fundamental's envelope (+-15 % around the note) to reach 70 %
  of its held level from the note's start, and its wobble there (sd / mean) (the search's
  ``speech``, measured in the passage);
- per register: h1-h6 re h1 from the take's pitch-tracked steady runs, the same for Goff's
  recording of the same bars (pitch-tracked the same way), and the reference median
  (``flute_embouchure.consensus``, --dyn);
- the 6-16 kHz bursts at the note changes (10 ms either side, 2 ms smoothing) over the two
  notes' mid-note 6-16 kHz level.

Writes reports/woodwind/flute/sarabande/check_<take>.json.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
from pathlib import Path

import numpy as np
from scipy import signal

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import flute_embouchure as fe  # noqa: E402
import flute_sarabande as fs_  # noqa: E402

from varimu.woodwind import flute as fl  # noqa: E402
from varimu.woodwind.air import FS_SIM, hz, yin_track  # noqa: E402

DIR = fs_.OUT / "sarabande"
FS = 48_000  # the takes' rate (varimu.invented.common.FS)
REGISTERS = (("C4-B4", 60, 71), ("C5-F#5", 72, 78), ("G5-B5", 79, 83), ("C6-D6", 84, 86))
N_H = 6


def register(midi: int) -> str | None:
    for name, lo, hi in REGISTERS:
        if lo <= midi <= hi:
            return name
    return None


def timeline(bars: int = 16) -> list[fs_.Note]:
    """Every note with its start in the take (s), the phrases laid end to end as render's."""
    out = []
    t0 = 0.0
    for phrase in fs_.notes(bars):
        for n in phrase:
            out.append(fs_.Note(n.midi, t0 + n.start_s, n.dur_s, n.tongued))
        n_k = int(round((phrase[-1].start_s + phrase[-1].dur_s + 0.25) * FS_SIM))
        gap = int((fs_.BREATH_S - 0.25) * FS_SIM)
        t0 += (n_k + gap) / FS_SIM
    return out


def harmonics(seg: np.ndarray, fs: float, f0: float) -> np.ndarray:
    """h1..N_H (dB re h1) of a steady segment at a known f0: the peak within +-3 % of h f0."""
    seg = (seg - seg.mean()) * np.hanning(seg.size)
    nfft = 1 << max(14, int(math.ceil(math.log2(seg.size))) + 2)
    sp = np.abs(np.fft.rfft(seg, nfft)) ** 2
    fr = np.fft.rfftfreq(nfft, 1 / fs)
    lv = []
    for h in range(1, N_H + 1):
        w = (fr > 0.97 * h * f0) & (fr < 1.03 * h * f0)
        lv.append(sp[w].max() if np.any(w) else 1e-30)
    lv = 10 * np.log10(np.maximum(lv, 1e-30))
    return lv - lv[0]


def runs(x: np.ndarray, fs: float, min_s: float = 0.08) -> list[tuple[int, float, float]]:
    """Steady pitch-tracked runs: (midi, start s, end s) where YIN stays within 30 c of one
    semitone for min_s or more (the middle of each run, trimmed 20 ms either side)."""
    t, f0, rms = yin_track(x, fs, fmin=220.0, fmax=1400.0)
    loud = rms > 0.05 * np.nanmax(rms)
    m = np.where(np.isfinite(f0) & loud, 69 + 12 * np.log2(np.where(np.isfinite(f0), f0, 1) / 440),
                 np.nan)  # fmt: skip
    near = np.round(m)
    ok = np.abs(m - near) < 0.3
    out, start = [], None
    for i in range(len(t) + 1):
        good = i < len(t) and ok[i] and (start is None or near[i] == near[start])
        if good and start is None:
            start = i
        elif not good and start is not None:
            a, b = t[start] + 0.02, t[i - 1] - 0.02
            if b - a >= min_s:
                out.append((int(near[start]), float(a), float(b)))
            start = i if (i < len(t) and ok[i]) else None
    return out


def register_tone(x: np.ndarray, fs: float) -> dict[str, list[float]]:
    """Median h1-h6 re h1 per register over a take's steady runs."""
    per: dict[str, list[np.ndarray]] = {}
    for midi, a, b in runs(x, fs):
        reg = register(midi)
        if reg:
            seg = x[int(a * fs) : int(b * fs)]
            per.setdefault(reg, []).append(harmonics(seg, fs, hz(midi)))
    return {r: np.round(np.median(v, axis=0), 1).tolist() for r, v in per.items()}


def check(take: str, dyn: str) -> dict:
    import soundfile as sf

    x, sr = sf.read(DIR / f"{take}.wav")
    assert sr == FS
    notes = timeline()
    t, f0, _ = yin_track(x, FS, fmin=220.0, fmax=1400.0)
    sos_hf = signal.butter(4, (6000, 16000), "bandpass", fs=FS, output="sos")
    hf = signal.sosfiltfilt(sos_hf, x) ** 2
    k2 = int(0.002 * FS)
    hf_s = np.convolve(hf, np.ones(k2) / k2, "same")
    rows = []
    for n in notes:
        a, b = n.start_s, n.start_s + n.dur_s
        mid = (t > a + 0.3 * n.dur_s) & (t < a + 0.9 * n.dur_s)
        fm = np.nanmedian(f0[mid]) if np.any(mid & np.isfinite(f0)) else float("nan")
        cents = 1200 * math.log2(fm / hz(n.midi)) if np.isfinite(fm) else float("nan")
        seg = x[int((a + 0.3 * n.dur_s) * FS) : int((a + 0.9 * n.dur_s) * FS)]
        level_db = 20 * math.log10(max(float(np.sqrt(np.mean(seg * seg))), 1e-12))
        # Speech: the fundamental's envelope from the note's start to 70 % of its held level.
        fc = hz(n.midi)
        sos = signal.butter(2, (fc * 0.85, fc * 1.15), "bandpass", fs=FS, output="sos")
        lo, hi = int(max(a - 0.05, 0) * FS), int(min(b + 0.02, x.size / FS) * FS)
        env = np.abs(signal.hilbert(signal.sosfiltfilt(sos, x[lo:hi])))
        k4 = int(0.004 * FS)
        env = np.convolve(env, np.ones(k4) / k4, "same")
        i0 = int((a - lo / FS) * FS)
        held = env[i0 + int(0.4 * n.dur_s * FS) : i0 + int(0.9 * n.dur_s * FS)]
        level = float(np.median(held)) if held.size else float("nan")
        up = np.flatnonzero(env[i0:] > 0.7 * level)
        speak_ms = float(up[0] / FS * 1e3) if up.size else float("nan")
        wobble = float(np.std(held) / max(np.mean(held), 1e-30)) if held.size else float("nan")
        hf_mid = float(np.mean(hf[int((a + 0.3 * n.dur_s) * FS) : int((a + 0.9 * n.dur_s) * FS)]))
        rows.append({"midi": n.midi, "name": fl.name_of(n.midi), "start_s": a, "dur_s": n.dur_s,
                     "tongued": n.tongued, "cents": cents, "level_db": level_db,
                     "speak_ms": speak_ms, "wobble": wobble, "hf_mid": hf_mid})  # fmt: skip
    med = float(np.median([r["level_db"] for r in rows]))
    for r in rows:
        r["level_db"] -= med
    bursts = []
    for j in range(1, len(rows)):
        p, q = rows[j - 1], rows[j]
        if q["start_s"] - (p["start_s"] + p["dur_s"]) > 0.05:  # a breath, not a change
            continue
        c = int(q["start_s"] * FS)
        w = int(0.010 * FS)
        peak = float(np.max(hf_s[max(c - w, 0) : c + w]))
        base = math.sqrt(max(p["hf_mid"], 1e-30) * max(q["hf_mid"], 1e-30))
        bursts.append({"at": q["name"], "start_s": q["start_s"],
                       "db": 10 * math.log10(max(peak, 1e-30) / base)})  # fmt: skip
    reg = {}
    for name, _, _ in REGISTERS:
        sub = [r for r in rows if register(r["midi"]) == name and r["dur_s"] >= 0.12]
        if sub:
            reg[name] = {
                "notes": len(sub),
                "speak_ms": float(np.nanmedian([r["speak_ms"] for r in sub])),
                "wobble": float(np.nanmedian([r["wobble"] for r in sub])),
                "level_db": float(np.median([r["level_db"] for r in sub])),
            }
    # Tone per register: the take, Goff's same bars, the reference median.
    tone = {"model": register_tone(x, FS)}
    goff_cache = DIR / "check_goff_tone.json"
    if goff_cache.exists():
        tone["goff"] = json.loads(goff_cache.read_text(encoding="utf-8"))
    else:
        g, gfs = sf.read(DIR / "goff_bars1-16.wav")
        tone["goff"] = register_tone(g if g.ndim == 1 else g.mean(axis=1), gfs)
        goff_cache.write_text(json.dumps(tone["goff"]), encoding="utf-8")
    cons = fe.consensus(dyn)
    tone[f"consensus_{dyn}"] = {}
    for name, lo, hi in REGISTERS:
        hs = [np.subtract(cons[m]["h_db"][:N_H], cons[m]["h_db"][0]) for m in range(lo, hi + 1)
              if m in cons]  # fmt: skip
        if hs:
            tone[f"consensus_{dyn}"][name] = np.round(np.median(hs, axis=0), 1).tolist()
    in_tune = [r for r in rows if r["dur_s"] >= 0.1 and abs(r["cents"]) < 40]
    out = {
        "take": take,
        "notes": rows,
        "in_tune_40c": f"{len(in_tune)} of {sum(r['dur_s'] >= 0.1 for r in rows)}",
        "cents_rms": float(np.sqrt(np.nanmean([r["cents"] ** 2 for r in in_tune]))),
        "registers": reg,
        "tone": tone,
        "bursts_db_median": float(np.median([b["db"] for b in bursts])),
        "bursts_over_15db": int(sum(b["db"] > 15 for b in bursts)),
        "bursts": bursts,
        "worst_bursts": sorted(bursts, key=lambda b: -b["db"])[:5],
    }
    (DIR / f"check_{take}.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    return out


def report(out: dict) -> None:
    print(f"== {out['take']}: {out['in_tune_40c']} notes within 40 c, rms {out['cents_rms']:.1f} c")
    for name, r in out["registers"].items():
        print(f"  {name:7s} {r['notes']:3d} notes: speaks {r['speak_ms']:5.1f} ms, wobble "
              f"{r['wobble'] * 100:4.1f} %, level {r['level_db']:+5.1f} dB")  # fmt: skip
    print("  h1-h6 re h1 per register:")
    for name, _, _ in REGISTERS:
        parts = [f"{src[:9]:9s} {np.round(t[name][1:], 1).tolist()}" for src, t in
                 out["tone"].items() if name in t]  # fmt: skip
        print(f"    {name:7s} " + " | ".join(parts))
    print(
        f"  bursts at note changes: median {out['bursts_db_median']:+.1f} dB, "
        f"{out['bursts_over_15db']} over +15 dB of {len(out['bursts'])}; worst "
        + ", ".join(f"{b['at']} {b['start_s']:.2f} s {b['db']:+.1f}" for b in out["worst_bursts"])
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--take", nargs="*", default=["bars1-16", "bars1-16_p"])
    ap.add_argument("--dyn", default=None, help="the consensus dynamic (default pp for _p)")
    a = ap.parse_args()
    for take in a.take:
        report(check(take, a.dyn or ("pp" if "_p" in take else "mf")))


if __name__ == "__main__":
    main()
