"""The trumpet's lip near its threshold (docs/TRUMPET_HANDOFF.md, seventh session, task B;
docs/TRUMPET_PLAN.md TP5 "The lip near its threshold"). Cheap checks before any lip change:

    sweep   a held note, the tongue open, the breath swept slowly up (0.12 -> 3 x 7 Pa/Hz x f over
            4 s, log) and back down: the cup's level at the note (band-passed 0.75-1.3 f0, 10 ms
            frames) against the breath. Onset on the way up and extinction on the way down (the
            level 30 dB under its value at 2 x), the level just above threshold and the slope over
            the first doubling (F&T: the sound "rises sharply from zero" above threshold, then
            ~15 dB per doubling): a jump and a lower extinction is subcritical (hysteresis), a
            continuous start at one pressure supercritical.
    cands   candidate lips (CANDS): the sweep (extinction, the level's rise over the first doubling
            above it), the breath at which each gives the trumpet's mf level in the cup's
            fundamental, and there a tongued note: its onset cycle by cycle
            (trumpet_onset_cycles.note_onset), its rise and ending (articulation), its steadiness;
            against URMP's players (reports/woodwind/trumpet/onset_cycles.json)
    sens    the linear threshold (lip_soft.threshold: the lowest mouth pressure at which a mode
            near the note grows) for the trumpet's lip and one-at-a-time changes of its values
            (the opening's Q, the swing's Q, the eye's width, the mass law, the lips' rest gap),
            at three notes.

    uv run --no-sync python scripts/trumpet_threshold_study.py [sweep] [sens] [--notes 58 70 82]

-> reports/woodwind/trumpet/threshold_study/<step>.json
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np
from scipy import signal

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.invented.common import rng  # noqa: E402
from varimu.woodwind import brass, lips  # noqa: E402
from varimu.woodwind import lip_soft as ls  # noqa: E402
from varimu.woodwind import trumpet as tr  # noqa: E402
from varimu.woodwind import trumpet_lab as lab  # noqa: E402
from varimu.woodwind import trumpet_player as tp  # noqa: E402
from varimu.woodwind import trumpet_tension as tension  # noqa: E402
from varimu.woodwind.brass import FS_SIM, hz  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "trumpet" / f"threshold_study{lab.tag()}"
K = brass.BREATH_K_PA_HZ  # 7 Pa/Hz
LO, HI, RAMP_S, HOLD_S = 0.12, 3.0, 4.0, 0.3


def sweep_controls(midi: int, ratio: float, lo=LO, hi=HI, ramp_s=RAMP_S, seed=1):
    """A held note: the tongue opens at 20 ms, the breath rises from lo to hi x 7 Pa/Hz x f
    over ramp_s (log), holds, and falls back over ramp_s; the breath's turbulence as the
    player's (brass.BREATH_NOISE, under 2 kHz), so the oscillation has something to grow from."""
    n = int((0.05 + 2 * ramp_s + HOLD_S + 0.1) * FS_SIM)
    t = np.arange(n) / FS_SIM
    t1, t2 = 0.05 + ramp_s, 0.05 + ramp_s + HOLD_S
    lg = np.where(
        t < 0.05, math.log(lo),
        np.where(t < t1, math.log(lo) + (math.log(hi) - math.log(lo)) * (t - 0.05) / ramp_s,
                 np.where(t < t2, math.log(hi),
                          math.log(hi) - (math.log(hi) - math.log(lo)) * (t - t2) / ramp_s)),
    )  # fmt: skip
    over = np.exp(lg)
    noise = signal.sosfilt(signal.butter(2, 2000 / (FS_SIM / 2), output="sos"),
                           rng(seed, "threshold sweep").standard_normal(n))  # fmt: skip
    noise /= np.sqrt(np.mean(noise**2))
    mouth = over * K * hz(midi) * (1 + brass.BREATH_NOISE * noise)
    mouth *= np.clip(t / 0.02, 0, 1)  # the breath's first 20 ms
    tongue = np.clip(1 - (t - 0.02) / 0.004, 0, 1)
    valves, _ = lab.note(lab.GEO, midi)
    ctl = brass.Controls(mouth, tongue, np.full(n, ratio * hz(midi)),
                         np.tile(np.asarray(valves, float), (n, 1)))  # fmt: skip
    return ctl, over, t1, t2


def frames_db(x: np.ndarray, f0: float, hop_s: float = 0.01) -> np.ndarray:
    sos = signal.butter(4, (0.75 * f0, 1.3 * f0), "bandpass", fs=FS_SIM, output="sos")
    y = signal.sosfiltfilt(sos, x - x.mean())
    hop = int(hop_s * FS_SIM)
    m = y.size // hop
    return 10 * np.log10(np.maximum(np.mean(y[: m * hop].reshape(m, hop) ** 2, axis=1), 1e-12))


def _sweep(args):
    midi, ratio, lip_name = args[:3]
    lip = LIPS[lip_name] if lip_name in LIPS else replace(lab.LIP, **CANDS[lip_name])
    hi = args[3] if len(args) > 3 else HI
    ctl, over, t1, t2 = sweep_controls(midi, ratio, hi=hi)
    horn, net = lab.net_for()
    out = lips.simulate(horn, ctl, lip, net, nl=0.0, radiation=lab.RAD)
    db = frames_db(out["mouthpiece"], hz(midi))
    tf = (np.arange(db.size) + 0.5) * 0.01
    ov = np.interp(tf, np.arange(over.size) / FS_SIM, over)
    up = (tf > 0.08) & (tf < t1)
    down = (tf > t2) & (tf < t2 + RAMP_S)
    ref2 = float(np.median(db[up & (ov > 1.9) & (ov < 2.1)]))
    line = ref2 - 30.0
    iu = np.flatnonzero(up & (db > line))
    # onset: the first frame above the line that stays above it to the end of the ramp
    on = None
    for i in iu:
        if np.all(db[i:][up[i:]] > line):
            on = float(ov[i])
            break
    idn = np.flatnonzero(down & (db > line))
    off = float(ov[idn[-1]]) if idn.size else None

    def level_at(o, sel):
        k = np.flatnonzero(sel & (np.abs(np.log(ov / o)) < 0.03))
        return round(float(np.median(db[k])), 1) if k.size else None

    res = {"midi": midi, "ratio": ratio, "lip": lip_name, "ref_2x_db": round(ref2, 1),
           "onset_pa_hz": round(on * K, 2) if on else None,
           "extinction_pa_hz": round(off * K, 2) if off else None}  # fmt: skip
    if on:
        res["rise_first_doubling_db"] = {
            "up": (level_at(2 * on, up) or 0) - (level_at(1.05 * on, up) or 0),
        }
        res["level_re_2x"] = {f"{m}x_on": level_at(m * on, up) - ref2 if level_at(m * on, up)
                              is not None else None for m in (1.05, 1.2, 1.5, 2.0)}  # fmt: skip
    if off:
        res["level_re_2x_down"] = {f"{m}x_off": (level_at(m * off, down) - ref2)
                                   if level_at(m * off, down) is not None else None
                                   for m in (1.05, 1.2, 1.5, 2.0)}  # fmt: skip
    # the course, every 5 % of breath, up and down (dB re 2 x)
    grid = np.geomspace(LO, hi, 30)
    res["course_up"] = [(round(float(g * K), 2), level_at(g, up)) for g in grid]
    res["course_down"] = [(round(float(g * K), 2), level_at(g, down)) for g in grid]
    # the down ramp's level against the breath (x 7 Pa/Hz x f), every 50 ms
    res["down_curve"] = [(round(float(o), 4), round(float(v), 2))
                         for o, v in zip(ov[down][::5], db[down][::5], strict=True)]  # fmt: skip
    return res


LIPS = {"lip": lab.LIP, "door": lab.LIP_DOOR}

SENS = {
    "trumpet": {},
    "q x0.5": {"q": 2.0},
    "q x2": {"q": 8.0},
    "q_swing x0.5": {"q_swing": 0.85},
    "q_swing x2": {"q_swing": 3.4},
    "eye 1.5 mm (door)": {"smooth_m": 1.5e-3},
    "eye 0.4 mm": {"smooth_m": 0.4e-3},
    "swing_open 0.8 (door)": {"swing_open": 0.8},
    "mass x0.5": {"mu_hz": 339.0},
    "mass x2": {"mu_hz": 1356.0},
    "rest gap -0.1 mm": {"h_offset_m": -0.1e-3},
    "rest gap -0.3 mm": {"h_offset_m": -0.3e-3},
    "rest gap +0.1 mm": {"h_offset_m": 0.1e-3},
    "width x0.5": {"width_m": 5e-3},
    "width x2": {"width_m": 20e-3},
}


def _sens(args):
    name, kw, midi, ratio = args
    lip = replace(lab.LIP, **kw)
    z = ls.impedance(midi)
    p, f, other = ls.threshold(lip, ratio * hz(midi), z, hz(midi))
    return name, midi, (round(p / hz(midi), 2) if np.isfinite(p) else None,
                        round(ls.cents(f, midi), 1) if np.isfinite(f) else None)  # fmt: skip


# Candidate lips for the threshold (one-at-a-time changes of the trumpet's, from the "sens" table):
# lips held shut at rest (F&T's own account of a threshold proportional to the note: "if it is
# assumed that the lips are initially held closed, then ... this pressure will be that which is
# needed to force the lips open against the lip tension"), a lossier opening (Newton, Campbell &
# Gilbert 2008: the inward resonance's Q 2-5 on players; the trumpet's 4), a heavier lip.
CANDS = {
    "trumpet": {},
    "gap -0.1": {"h_offset_m": -0.1e-3},
    "gap -0.2": {"h_offset_m": -0.2e-3},
    "gap -0.3": {"h_offset_m": -0.3e-3},
    "Q 2": {"q": 2.0},
    "Q 2, gap -0.1": {"q": 2.0, "h_offset_m": -0.1e-3},
    "mass x2": {"mu_hz": 1356.0},
    "mass x1.5": {"mu_hz": 1017.0},
    "mass x1.5, gap -0.2": {"mu_hz": 1017.0, "h_offset_m": -0.2e-3},
}
CAND_HI = 7.0  # the sweeps' top (x 7 Pa/Hz x f)
# Lips held shut with what gives a lip its level back per pascal: a wider mouth (the flow's width)
# or a narrower eye (the opening's area law opens sooner). Both provisional (model knowledge).
COMBOS = {
    "gap -0.3, width x1.4": {"h_offset_m": -0.3e-3, "width_m": 14e-3},
    "gap -0.3, eye 0.5 mm": {"h_offset_m": -0.3e-3, "smooth_m": 0.5e-3},
}
CANDS.update(COMBOS)
LEVEL_CANDS = ("trumpet", "gap -0.2", "gap -0.3", *COMBOS, "mass x1.5, gap -0.2")
LEVEL_NOTES = (60, 72, 77)  # F&T's C4, C5, F5 (sounding; their Fig. 1)
LEVEL_OVERS = (0.8, 1.2, 1.7, 2.5, 3.5, 5.0)


def _level(args):
    """dB(A) at F&T's point (1 m on axis) of a held note on a candidate at ``over``, the steepening
    on, as scripts/trumpet_door_fit.py's level step measures the trumpet."""
    name, midi, over = args
    import importlib.util

    spec = importlib.util.spec_from_file_location("df", ROOT / "scripts" / "trumpet_door_fit.py")
    df = importlib.util.module_from_spec(spec)
    sys.modules["df"] = df
    spec.loader.exec_module(df)
    lip = replace(lab.LIP, **CANDS[name])
    ratio = tension.table()[midi]["ratio"]
    pa = min(over * K * hz(midi), brass.BREATH_MAX_PA)
    h = ls.held(lip, midi, ratio, pa / (K * hz(midi)), seconds=1.5, nl=1.0, rad=df.FT_POINT,
                keep=True, bands=False)  # fmt: skip
    out = h.pop("out")
    x = out["radiated"][int(0.6 * FS_SIM) :]
    ok = h.get("speaks") and np.all(np.isfinite(x))
    return name, midi, over, (round(df.a_weighted_db(x, FS_SIM), 1) if ok else None), pa


def step_levels(workers: int, only: list[str] | None = None) -> dict:
    import importlib.util

    spec = importlib.util.spec_from_file_location("df", ROOT / "scripts" / "trumpet_door_fit.py")
    df = importlib.util.module_from_spec(spec)
    sys.modules["df"] = df
    spec.loader.exec_module(df)
    ft = df.ft_curves()
    tab = tension.table()
    names = [n for n in LEVEL_CANDS if not only or n in only]
    jobs = [(n, m, o) for n in names for m in LEVEL_NOTES for o in LEVEL_OVERS]
    with ProcessPoolExecutor(workers) as ex:
        rows = list(ex.map(_level, jobs, chunksize=1))
    thr = {}
    for n in names:
        lip = replace(lab.LIP, **CANDS[n])
        for m in LEVEL_NOTES:
            p, _f, _o = ls.threshold(lip, tab[m]["ratio"] * hz(m), ls.impedance(m), hz(m))
            thr[(n, m)] = round(p / hz(m), 2) if np.isfinite(p) else None
    res: dict = {}
    for n, m, o, db, pa in rows:
        f = min(ft, key=lambda f: abs(f - hz(m)))
        pts = np.asarray(ft[f])
        gc = (float(np.interp(math.log(pa), np.log(pts[:, 0]), pts[:, 1]))
              if pts[0, 0] <= pa <= pts[-1, 0] else None)  # fmt: skip
        r = res.setdefault(n, {}).setdefault(m, {"threshold_pa_hz": thr[(n, m)], "cells": []})
        r["cells"].append({"over": o, "pa": round(pa), "dba": db,
                           "gc_dba": round(gc, 1) if gc is not None else None,
                           "minus_gc": round(db - gc, 1) if db is not None and gc is not None
                           else None})  # fmt: skip
    return res


def _note(args):
    """A tongued note (0.6 s, the player's attack and ending) at ``over`` x 7 Pa/Hz x f on a
    candidate lip at the trumpet's tension: its onset cycle by cycle, its rise and ending, its
    steadiness."""
    name, midi, over = args
    import importlib.util

    from varimu.performance import articulation as art
    from varimu.woodwind import study

    oc_path = ROOT / "scripts" / "trumpet_onset_cycles.py"
    spec = importlib.util.spec_from_file_location("oc", oc_path)
    oc = importlib.util.module_from_spec(spec)
    sys.modules["oc"] = oc
    spec.loader.exec_module(oc)
    lip = replace(lab.LIP, **CANDS[name])
    line = [tp.LineNote(midi, 0.3, 0.6, False, tension.VEL)]
    habits = replace(tp.Habits(), lip_scatter_cents=0.0, lip_wander_cents=0.0)
    ctl = tp.controls(line, tension.chart(), 1.3, habits, seed=1)
    ctl.mouth_pa = ctl.mouth_pa * (over * K * hz(midi) / lab.breath_pa(midi, tension.VEL))
    horn, net = lab.net_for()
    y = study.to48(lips.simulate(horn, ctl, lip, net, nl=1.0, radiation=lab.RAD)["radiated"])
    on = oc.note_onset(y, 48_000, 0.3, 0.6, midi)
    a = art.measure(y, 48_000, [art.NoteIn(0.3, midi, 0.6)])[0]
    h = tension.note_health(y, 48_000, [(0.3, midi, 0.6)])[0]
    return (
        name,
        midi,
        {
            "over": round(over, 3),
            "onset_cents": [round(v, 1) for v in on["cents"]] if on else None,
            "onset_level_db": [round(v, 1) for v in on["level"]] if on else None,
            "settle_ms": on["settle_ms"] if on else None,
            "pitch_c": on["nominal_c"] if on else None,
            "rise_ms": round(float(a.rise_ms), 1),
            "release_ms": round(float(a.release_ms), 1),
            "cyc_sd_db": h["cyc_sd_db"],
            "on_pitch": round(h["on_pitch"], 2),
        },
    )


def step_cands(notes: list[int], workers: int, only: list[str] | None = None) -> dict:
    tab = tension.table()
    names = [n for n in CANDS if not only or n == "trumpet" or n in only]
    jobs = [(m, tab[m]["ratio"], n, CAND_HI) for n in names for m in notes]
    with ProcessPoolExecutor(workers) as ex:
        sw = list(ex.map(_sweep, jobs, chunksize=1))
    by = {(r["lip"], r["midi"]): r for r in sw}
    res: dict = {}
    note_jobs = []
    for m in notes:
        mf_over = lab.breath_pa(m, tension.VEL) / (K * hz(m))
        cur = np.asarray(by[("trumpet", m)]["down_curve"])
        o, d = cur[::-1, 0], cur[::-1, 1]  # rising breath
        # the trumpet's cup level (its fundamental's band) at its mf breath, on the way down
        l_mf = float(np.interp(math.log(mf_over), np.log(o), d))
        for n in names:
            c = np.asarray(by[(n, m)]["down_curve"])
            oo, dd = c[::-1, 0], c[::-1, 1]
            k = np.flatnonzero(dd >= l_mf)
            over = float(oo[k[0]]) if k.size else None  # the candidate's breath for that level
            ext = by[(n, m)]["extinction_pa_hz"]
            slope = None
            if ext:  # the level's rise over the first doubling from 1.2 x extinction (down ramp)
                e = ext / K
                l1 = float(np.interp(math.log(1.2 * e), np.log(oo), dd))
                l2 = float(np.interp(math.log(2.4 * e), np.log(oo), dd))
                slope = round(l2 - l1, 1)
            res.setdefault(n, {})[m] = {
                "extinction_pa_hz": ext,
                "onset_pa_hz": by[(n, m)]["onset_pa_hz"],
                "slope_db_per_doubling": slope,
                "mf_over": round(over, 3) if over else None,
                "mf_over_re_threshold": round(over / (ext / K), 2) if over and ext else None,
            }
            if over:
                note_jobs.append((n, m, over))
    with ProcessPoolExecutor(workers) as ex:
        for n, m, r in ex.map(_note, note_jobs, chunksize=1):
            res[n][m].update(r)
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("steps", nargs="*", default=["sweep", "sens"])
    ap.add_argument("--notes", type=int, nargs="*", default=[58, 70, 82])
    ap.add_argument("--lips", nargs="*", default=["lip"])
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--cands", nargs="*", help="cands: only these (and the trumpet)")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    tab = tension.table()
    if "sweep" in a.steps:
        jobs = [(m, tab[m]["ratio"], ln) for m in a.notes for ln in a.lips]
        with ProcessPoolExecutor(min(a.workers, len(jobs))) as ex:
            res = list(ex.map(_sweep, jobs, chunksize=1))
        for r in res:
            print(f"sweep {r['lip']} {tr.name_of(r['midi'] + 2)} (concert {r['midi']}): onset "
                  f"{r['onset_pa_hz']} Pa/Hz, extinction {r['extinction_pa_hz']}, first doubling "
                  f"{r.get('rise_first_doubling_db')}, up {r.get('level_re_2x')}, down "
                  f"{r.get('level_re_2x_down')}")  # fmt: skip
        (OUT / "sweep.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    if "sens" in a.steps:
        jobs = [(n, kw, m, tab[m]["ratio"]) for n, kw in SENS.items() for m in a.notes]
        with ProcessPoolExecutor(a.workers) as ex:
            res = list(ex.map(_sens, jobs, chunksize=1))
        table: dict = {}
        for n, m, v in res:
            table.setdefault(n, {})[m] = v
        print("linear threshold, Pa/Hz (cents of the growing mode):")
        for n, row in table.items():
            print(f"  {n:24s} " + "  ".join(f"{m}: {row[m]}" for m in a.notes))
        (OUT / "sens.json").write_text(json.dumps(table, indent=1), encoding="utf-8")
    if "cands" in a.steps:
        res = step_cands(a.notes, a.workers, a.cands)
        for n, row in res.items():
            for m, r in row.items():
                print(f"{n:14s} {m}: ext {r['extinction_pa_hz']} Pa/Hz, slope "
                      f"{r['slope_db_per_doubling']} dB/2x, mf at {r.get('mf_over')} x "
                      f"({r.get('mf_over_re_threshold')} x thr), rise {r.get('rise_ms')}, "
                      f"release {r.get('release_ms')}, settle {r.get('settle_ms')} ms, pitch "
                      f"{r.get('pitch_c')} c, sd {r.get('cyc_sd_db')}")  # fmt: skip
                if r.get("onset_cents"):
                    print(f"{'':19s}onset c {r['onset_cents']}")
                    print(f"{'':19s}level   {r['onset_level_db']}")
        (OUT / "cands.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    if "levels" in a.steps:
        res = step_levels(a.workers, a.cands)
        print("dB(A) at 1 m on axis minus GC's at the same pressure (F&T Fig. 1); threshold Pa/Hz")
        for n, row in res.items():
            for m, r in row.items():
                cells = " ".join(f"{c['over']}x:{c['minus_gc']}" for c in r["cells"])
                print(f"  {n:22s} {m}: thr {r['threshold_pa_hz']}  {cells}")
        (OUT / "levels.json").write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
