"""R3's demonstration (docs/fable/REEDS_FINDINGS.md): the clarinet's tongued clarion phrases of the
phrase bench on the main clarinet and with a **player's attack** built from the measurements:

- the breath overshoots behind the tongue: x (1 + OVER) from the key until 30 ms after the
  tongue's release, back to the note's breath over 60 ms (Fuks & Sundberg, KTH TMH-QPSR 3/1996:
  pre-tone pressure patterns, the peak 3-7 cm H2O over the steady pressure on the oboe's G4; Li,
  Almeida, Smith & Wolfe 2016, JASA 139, 825: accented attacks at ~3.0 kPa against ~2.6 normal).
  OVER 0.15 puts the bench's mf (gamma 0.50) at 0.58 for the attack: the linear stability
  analysis's growth 480-790 dB/s on E5-A5 (``scripts/fable_clarinet_lsa.py``) against the Iowa
  clarion's 470-730 and Li et al.'s ~800 dB/s;
- the tongue leaves the reed free within 0.5 ms (the engine's 4 ms raised cosine seeds the note at
  -28 dB re its steady level; a clean release at -22 dB: ``reports/woodwind/fable/r3/``).

Nothing in ``air.py`` changes: the controls ``clarinet.perform`` returns are reshaped. Measures:
the bench's own (settle, wrong ms), plus per tongued note ``t10_ms``: from the key until the
note's fundamental at the mouthpiece stays within 10 dB of its steady level.

    uv run --extra fast --extra listen python scripts/fable_clarinet_attack_demo.py [--no-audio]
        -> reports/woodwind/fable/r3/ (<phrase>_<dyn>_<main|attack>.wav, demo_measures.json)
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import reed_phrases as rp  # noqa: E402

from varimu.invented import common  # noqa: E402
from varimu.woodwind import air  # noqa: E402
from varimu.woodwind import clarinet as cl  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "fable"
PHRASES = ("clarion_tongued_scale", "clarion_tongued_repeats", "staccato_break", "soft_entrances")
OVER = 0.15  # the attack's overshoot, x the note's breath (see the docstring)
OVER_HOLD_S = 0.030
OVER_FALL_S = 0.060
OPEN_S = 0.0005


def tongued(groups) -> list[bool]:
    """Per note of the schedule: tongued (first of a group, or after a note not slurred on)."""
    out = []
    for grp in groups:
        for i, _ in enumerate(grp):
            out.append(i == 0 or grp[i - 1][2] != "s")
    return out


def attack(ctl, notes, flags, fast_release: bool = True) -> None:
    """Reshapes the controls for the tongued notes: the breath's overshoot, and (``fast_release``)
    the reed free within OPEN_S. The user heard the fast release as a pop on every note
    (2026-12-03, docs/fable/REEDS_FINDINGS.md): ``fast_release=False`` is the one to adopt."""
    t = np.arange(ctl.mouth_pa.size) / air.FS_SIM
    for (_m, t0, t1, _kind), tg in zip(notes, flags, strict=True):
        if not tg:
            continue
        t_rel = t0 + air.TONGUE_DELAY_S
        x = (t - (t_rel + OVER_HOLD_S)) / OVER_FALL_S
        bump = np.where(
            t < t0, 0.0, np.where(x < 0, 1.0, 0.5 + 0.5 * np.cos(np.pi * np.clip(x, 0, 1)))
        )
        ctl.mouth_pa *= 1 + OVER * bump
        if not fast_release:
            continue
        sel = (t >= t_rel) & (t < t1)
        share = np.clip((t[sel] - t_rel) / OPEN_S, 1e-3, 1.0)
        ctl.tongue[sel] = np.minimum(
            ctl.tongue[sel], np.minimum(1.0, (1 / share - 1) / air.LAY_STIFFNESS)
        )


def t10(mp: np.ndarray, fs: float, midi: int, cents: float, t0: float, t1: float) -> float:
    f = air.hz(midi) * 2 ** (cents / 1200)
    w = int(0.006 * fs)
    hop = int(0.001 * fs)
    win = np.hanning(w)
    basis = np.exp(-2j * np.pi * f * np.arange(w) / fs) * win
    i0, i1 = int(t0 * fs), int(t1 * fs)
    lv = np.array([abs(basis @ mp[s : s + w]) for s in range(i0, i1 - w, hop)])
    if lv.size < 20:
        return float("nan")
    steady = float(np.median(lv[int(0.6 * lv.size) :]))
    ok = lv > steady * 10 ** (-10 / 20)
    run = 0
    for i, g in enumerate(ok):
        run = run + 1 if g else 0
        if run >= 5:
            return float(i - 4 + 3)  # ms from the key (the window's centre)
    return float("nan")


def render(job) -> dict:
    which, phrase, dyn, seed, audio = job
    _title, _listen, groups = rp.CLARINET[phrase]
    ev, notes, _swells, seconds = rp.schedule("clarinet", groups, rp.DYN["clarinet"][dyn])
    geo = cl.tune(verbose=False)
    ctl = cl.perform(ev, seconds, seed=seed)
    flags = tongued(groups)
    if which == "attack":
        attack(ctl, notes, flags)
    out = cl.simulate(geo, ctl)
    fs2 = air.FS_SIM // 2
    mp = signal.resample_poly(out["mouthpiece"], 1, 2)
    rows = rp.measure(mp, fs2, notes)
    for r, (m, t0, t1, _k), tg in zip(rows, notes, flags, strict=True):
        r["note"] = cl.name_of(m + cl.WRITTEN_SHIFT)
        r["tongued"] = tg
        if tg and r.get("result") in ("ok", "late"):
            r["t10_ms"] = t10(mp, fs2, m, r["cents"], t0, t1)
    take = f"{phrase}_{dyn}_{which}" + (f"_s{seed}" if seed != 1 else "")
    if audio:
        common.finish("r3", take, signal.resample_poly(out["radiated"], 1, 2), root=OUT)
    return {"take": take, "which": which, "phrase": phrase, "dyn": dyn, "seed": seed, "notes": rows}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--no-audio", action="store_true")
    ap.add_argument("--seeds", type=int, nargs="*", default=[1, 2])
    args = ap.parse_args()
    cl.tune(verbose=False)
    jobs = [
        (w, p, d, s, (not args.no_audio) and s == args.seeds[0])
        for w in ("main", "attack") for p in PHRASES for d in rp.PHRASE_DYNS["clarinet"]
        for s in args.seeds
    ]  # fmt: skip
    with Pool(6) as pool:
        res = pool.map(render, jobs)
    (OUT / "r3").mkdir(parents=True, exist_ok=True)
    (OUT / "r3" / "demo_measures.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    for p in PHRASES:
        for d in rp.PHRASE_DYNS["clarinet"]:
            txt = []
            for w in ("main", "attack"):
                rows = [n for r in res if (r["which"], r["phrase"], r["dyn"]) == (w, p, d)
                        for n in r["notes"] if n["tongued"]]  # fmt: skip
                st = [n["settle_ms"] for n in rows if math.isfinite(n.get("settle_ms", math.nan))]
                tt = [n["t10_ms"] for n in rows if math.isfinite(n.get("t10_ms", math.nan))]
                bad = sum(n["result"] != "ok" for n in rows)
                txt.append(
                    f"{w}: settle {np.median(st):5.1f} (worst {max(st):5.1f}) ms, -10 dB at "
                    f"{np.median(tt):5.1f} (worst {max(tt):5.1f}) ms, {bad} of {len(rows)} not ok"
                )
            print(f"{p:24s} {d:3s} " + " | ".join(txt))


if __name__ == "__main__":
    main()
