"""Upward lip slurs, cycle by cycle (docs/TRUMPET_HANDOFF.md, seventh session, task A;
docs/TRUMPET_PLAN.md TP5 "Upward lip slurs").

Three lines of the study phrase played alone by the player (``trumpet_player``) on the trumpet as it
plays (the wide door, its table, the steepening, the bell):

    trill   the fast lip trill, written C5 / E5 x 5 at 0.08 s, legato (12.5 notes a second)
    leap    the closing leaps, written C4 C5 F#3 G5 at 0.35 s, legato, the last held 1 s
    slurs   written C4 G4 C5 E5 G5 E5 C5 G4 C4 at 0.35 s, legato (trumpet_door_checks.py slurs)

Per note, from the cup's pressure band-passed around the note (0.75-1.3 f0, so a partial below or
above reads as itself): each cycle's period in cents re the note; the time from the written onset
until the cycles stay within 50 c (``lock_ms``; None when they never do); the median over the
check's middle (trumpet_phrase_check.py's d/3 to 5d/6); and the radiated sound's steadiness over
note_health's 0.2-0.8 window, with the cup's two strongest lines there (a beat between two
regimes shows as a second line near the old partial).

    uv run --no-sync python scripts/trumpet_slur_study.py [LINE ...] [--dyn mf] [--set K=V ...]
        [--name NAME] [--variant V]

``--set`` overrides ``trumpet_player.Habits`` fields; ``--variant`` picks a named player change
(below). -> reports/woodwind/trumpet/slur_study/<name>.json (+ .wav of the radiated sound at
-20 LUFS)
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import fields, replace
from pathlib import Path

import numpy as np
from scipy import signal

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.invented import common  # noqa: E402
from varimu.performance import articulation as art  # noqa: E402
from varimu.woodwind import lips, study  # noqa: E402
from varimu.woodwind import trumpet_lab as lab  # noqa: E402
from varimu.woodwind import trumpet_player as tp  # noqa: E402
from varimu.woodwind import trumpet_tension as tension  # noqa: E402
from varimu.woodwind.brass import FS_SIM, hz, pitch_hz  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "trumpet" / f"slur_study{lab.tag()}"
W = lab.written


def line_of(name: str, vel: float) -> list[tp.LineNote]:
    ph = study.Phrase(0.3)
    if name == "trill":
        ph.legato([W("C5"), W("E5")] * 5, 0.08, vel).hold_last(0.08)
    elif name == "trill_long":  # the trill closing on a held E5 (lands or not)
        ph.legato([W("C5"), W("E5")] * 5, 0.08, vel).hold_last(0.5)
    elif name == "leap":
        ph.legato([W("C4"), W("C5"), W("F#3"), W("G5")], 0.35, vel).hold_last(1.0)
    elif name == "slurs":
        seq = ["C4", "G4", "C5", "E5", "G5", "E5", "C5", "G4", "C4"]
        ph.legato([W(n) for n in seq], 0.35, vel).hold_last(0.7)
    elif name == "study":  # the whole study phrase, as trumpet_phrases.py renders it
        import importlib.util

        spec = importlib.util.spec_from_file_location("ph", ROOT / "scripts" / "trumpet_phrases.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        line = tp.from_phrase(mod.passages()["study"].notes)
        for n in line:
            n.vel = vel
        return line
    else:
        raise SystemExit(f"unknown line {name!r}")
    return tp.from_phrase(ph.notes)


def lip_offsets(line: list[tp.LineNote], habits: tp.Habits, seed: int) -> np.ndarray:
    """Each note's drawn lip offset (cents), as trumpet_player.controls draws it."""
    from varimu.invented.common import rng
    from varimu.woodwind import brass

    g = rng(seed, "trumpet player")
    g.uniform(0.0, brass.VALVE_BIAS_S, min(tension.chart().n_valves, 3))
    if habits.breath_scatter:
        g.normal(0.0, habits.breath_scatter, len(line))
    if not habits.lip_scatter_cents:
        return np.zeros(len(line))
    return g.normal(0.0, habits.lip_scatter_cents, len(line))


def cycles_cents(cup: np.ndarray, fs: float, f0: float) -> tuple[np.ndarray, np.ndarray]:
    """(each cycle's start time, its period in cents re f0) of ``cup`` band-passed 0.75-1.3 f0."""
    sos = signal.butter(4, (0.75 * f0, min(1.3 * f0, 0.45 * fs)), "bandpass", fs=fs, output="sos")
    y = signal.sosfiltfilt(sos, cup - cup.mean())
    k = np.flatnonzero((y[:-1] < 0) & (y[1:] >= 0)).astype(float)
    if k.size < 3:
        return np.zeros(0), np.zeros(0)
    # sub-sample crossing
    i = k.astype(int)
    k = k + y[i] / (y[i] - y[i + 1])
    per = np.diff(k) / fs
    return k[:-1] / fs, 1200 * np.log2(1 / per / f0)


def two_lines(cup: np.ndarray, fs: float) -> list[tuple[float, float]]:
    """The cup's two strongest spectral peaks 100-1600 Hz (Hz, dB re the strongest)."""
    n = cup.size
    sp = np.abs(np.fft.rfft((cup - cup.mean()) * np.hanning(n), 8 * n))
    f = np.fft.rfftfreq(8 * n, 1 / fs)
    sel = (f >= 100) & (f <= 1600)
    s, fs_ = sp[sel], f[sel]
    pk, _ = signal.find_peaks(s)
    if not pk.size:
        return []
    top = pk[np.argsort(s[pk])[::-1][:2]]
    ref = s[top[0]]
    return [(round(float(fs_[j]), 1), round(float(20 * np.log10(s[j] / ref)), 1)) for j in top]


def analyse(out: dict, line: list[tp.LineNote], offs: np.ndarray) -> list[dict]:
    cup = out["mouthpiece"]
    rad = study.to48(out["radiated"])
    health = tension.note_health(rad, 48_000, [(n.onset_s, n.midi, n.dur_s) for n in line])
    # the slur's pitch move 10 -> 90 % on the sound, as URMP's were measured
    arts = art.measure(rad, 48_000, [art.NoteIn(n.onset_s, n.midi, n.dur_s) for n in line])
    rows = []
    for k, (n, h) in enumerate(zip(line, health, strict=True)):
        f0 = hz(n.midi)
        a, b = int((n.onset_s - 0.02) * FS_SIM), int((n.onset_s + n.dur_s) * FS_SIM)
        t, c = cycles_cents(cup[a:b], FS_SIM, f0)
        t = t + n.onset_s - 0.02
        inside = t <= n.onset_s + n.dur_s - 0.005
        t, c = t[inside], c[inside]
        good = np.abs(c) < 50
        lock = None
        for j in range(t.size):
            if t[j] >= n.onset_s - 0.005 and good[j:].all():
                lock = round(1e3 * (t[j] - n.onset_s), 1)
                break
        mid = (t >= n.onset_s + n.dur_s / 3) & (t <= n.onset_s + 5 * n.dur_s / 6)
        w0 = int((n.onset_s + 0.2 * n.dur_s) * FS_SIM)
        w1 = int((n.onset_s + 0.8 * n.dur_s) * FS_SIM)
        # 5 ms bins of the cycles' cents (the pitch's course through the note)
        bins = []
        for t0 in np.arange(n.onset_s - 0.01, n.onset_s + n.dur_s, 0.005):
            s = (t >= t0) & (t < t0 + 0.005)
            bins.append(round(float(np.median(c[s])), 0) if s.any() else None)
        # trumpet_phrase_check.py's reading: the radiated sound's d/3 .. 5d/6, pitch_hz near it
        ra, rb = int(n.onset_s * 48_000), int((n.onset_s + n.dur_s) * 48_000)
        seg = rad[ra + (rb - ra) // 3 : rb - (rb - ra) // 6]
        fchk = pitch_hz(seg, 48_000, f0) if seg.size > 48_000 // 50 else float("nan")
        chk = 1200 * math.log2(fchk / f0) if np.isfinite(fchk) and fchk > 0 else float("nan")
        # the radiated sound's cycles (its lock, against the cup's: the horn's delay)
        tr_, cr = cycles_cents(rad[int((n.onset_s - 0.02) * 48_000) : rb], 48_000, f0)
        tr_ = tr_ + n.onset_s - 0.02
        keep = tr_ <= n.onset_s + n.dur_s - 0.005
        tr_, cr = tr_[keep], cr[keep]
        rlock = None
        for j in range(tr_.size):
            if tr_[j] >= n.onset_s - 0.005 and (np.abs(cr[j:]) < 50).all():
                rlock = round(1e3 * (tr_[j] - n.onset_s), 1)
                break
        # the level at the start of note_health's window (its first 20 ms) re its middle
        wa = int((n.onset_s + 0.2 * n.dur_s) * 48_000)
        wb = int((n.onset_s + 0.8 * n.dur_s) * 48_000)
        w20 = int(0.02 * 48_000)
        start_db = (10 * np.log10(np.mean(rad[wa : wa + w20] ** 2) / np.mean(rad[wa:wb] ** 2))
                    if wb - wa > 2 * w20 else float("nan"))  # fmt: skip
        rows.append({
            "k": k,
            "start_db": round(float(start_db), 1),
            "chk_cents": round(chk, 1),
            "slur_ms": round(float(arts[k].slur_ms), 1),
            "rad_lock_ms": rlock,
            "midi": n.midi,
            "up": bool(k and n.midi > line[k - 1].midi),
            "slurred": n.slurred,
            "t": round(n.onset_s, 2),
            "lip_off_c": round(float(offs[k]), 0),
            "lock_ms": lock,
            "mid_cents": round(float(np.median(c[mid])), 1) if mid.any() else None,
            "cyc_sd_db": h["cyc_sd_db"],
            "on_pitch": round(h["on_pitch"], 2),
            "steady": h["steady"],
            "lines": two_lines(cup[w0:w1], FS_SIM) if w1 - w0 > 2000 else [],
            "course_5ms": bins,
        })  # fmt: skip
    return rows


def _run(args):
    lname, dyn, habits, seed = args
    line = line_of(lname, lab.DYNAMICS[dyn])
    ctl = tp.controls(line, tension.chart(), tp.seconds_of(line), habits, seed=seed)
    horn, net = lab.net_for()
    out = lips.simulate(horn, ctl, lab.LIP, net, nl=1.0, radiation=lab.RAD)
    if not np.all(np.isfinite(out["radiated"])):
        return f"{lname}_{dyn}_s{seed}", None, None
    rows = analyse(out, line, lip_offsets(line, habits, seed))
    keep = {"lip_hz": ctl.lip_hz[:: FS_SIM // 1000], "mouth_pa": ctl.mouth_pa[:: FS_SIM // 1000]}
    return f"{lname}_{dyn}_s{seed}", rows, (study.to48(out["radiated"]), keep)


def parse_set(items: list[str]) -> dict:
    names = {f.name: f.type for f in fields(tp.Habits)}
    kw = {}
    for it in items:
        k, v = it.split("=", 1)
        if k not in names:
            raise SystemExit(f"--set {k}: not a Habits field")
        kw[k] = None if v == "None" else float(v)
    return kw


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("lines", nargs="*", default=["trill", "leap", "slurs"])
    ap.add_argument("--dyn", nargs="*", default=["mf"])
    ap.add_argument("--set", nargs="*", default=[])
    ap.add_argument("--name", default="now")
    ap.add_argument("--seeds", type=int, nargs="*", default=[1])
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    habits = replace(tp.Habits(), **parse_set(a.set))
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = [(ln, d, habits, sd) for ln in a.lines for d in a.dyn for sd in a.seeds]
    with ProcessPoolExecutor(min(a.workers, len(jobs))) as ex:
        res = list(ex.map(_run, jobs, chunksize=1))
    report: dict = {"set": a.set}
    for key, rows, extra in res:
        if rows is None:
            report[key] = {"diverged": True}
            print(key, "diverged")
            continue
        y, _keep = extra
        common.finish("slur_study", f"{a.name}_{key}", y, root=OUT.parent)
        miss = [r for r in rows if not abs(r["chk_cents"]) < 50]
        up = [r["cyc_sd_db"] for r in rows if r["up"] and np.isfinite(r["cyc_sd_db"])]
        down = [r["cyc_sd_db"] for r in rows if r["k"] and not r["up"]
                and np.isfinite(r["cyc_sd_db"])]  # fmt: skip
        summ = {
            "notes": len(rows),
            "missed_50c": len(miss),
            "unsteady": sum(not r["steady"] for r in rows if np.isfinite(r["cyc_sd_db"])),
            "up_sd_db": round(float(np.median(up)), 2) if up else None,
            "down_sd_db": round(float(np.median(down)), 2) if down else None,
            "up_start_db": round(float(np.median([r["start_db"] for r in rows if r["up"]])), 1)
            if any(r["up"] for r in rows)
            else None,
            "down_start_db": round(
                float(np.median([r["start_db"] for r in rows if r["k"] and not r["up"]])), 1
            )
            if len(rows) > 1
            else None,
            "up_lock_ms": [r["lock_ms"] for r in rows if r["up"]],
            "missed": [(r["k"], r["midi"], r["chk_cents"]) for r in miss],
            "slur_ms_short_up": [
                r["slur_ms"]
                for r in rows
                if r["up"] and r["slurred"] and r["k"] and r["t"] - rows[r["k"] - 1]["t"] < 0.2
            ],
        }
        report[key] = {"summary": summ, "notes": rows}
        print(f"{a.name} {key}: {summ}", flush=True)
        if not a.quiet:
            for r in rows:
                print(f"   {r['k']:2d} t {r['t']} {r['midi']} {'up' if r['up'] else '  '} "
                      f"off {r['lip_off_c']} chk {r['chk_cents']} slur {r['slur_ms']} "
                      f"rlock {r['rad_lock_ms']} lock "
                      f"{r['lock_ms']} mid {r['mid_cents']} sd {r['cyc_sd_db']} "
                      f"lines {r['lines']}")  # fmt: skip
    (OUT / f"{a.name}.json").write_text(json.dumps(report, indent=1, default=float),
                                        encoding="utf-8")  # fmt: skip


if __name__ == "__main__":
    main()
