"""Pizzicato against the Iowa MIS violin's (docs/VIOLIN_PLAN.md "Pizzicato").

``iowa``: every Iowa pizz note measured (``reference.pluck_measure``: the broadband T20 / T60,
each harmonic's T60, the first 100 ms's harmonics and centroid, the peak's level) ->
``reports/violin/pizz/iowa.json``.

``notes``: the model's pizz notes on the same strings and notes (each string's open note, two
first-position notes and a higher one, ``NOTES``), plucked from a key by the player at pp / mf /
ff and held ``HOLD_S``, measured the same way; compared with Iowa's (decay ratios, harmonics,
levels: Iowa's pascals by ``violin_listen.IOWA_PA_PER_UNIT``) -> ``notes<suffix>.json``.

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_pizz.py iowa
    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_pizz.py notes [--set PIZZ_X_M=0.06 ...]

``listen``: listening takes at the fixed playback level (``varimu.violin.playback``) ->
``reports/violin/pizz/listen/``: the listening set's phrase plucked (``phrase_pizz``; its arco
take is ``reports/violin/listen/phrase.wav``), the open strings by the right and the left hand
in turn (``open_strings``), a D major scale at pp / mf / ff (``scale_dynamics``), arco and pizz
in turn (``arco_pizz``), and single notes beside the Iowa pizz on the same notes, the Iowa notes
matched to the model's level over their first 0.5 s (Iowa's pizz levels anchor nothing:
docs/VIOLIN_PLAN.md "Pizzicato").

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_pizz.py listen

``pulloff`` (docs/VIOLIN_PLAN.md "The pull-off"): stopped notes on fingers 1-3 (no octave
coincidence with an open string, ``PULL_NOTES``) plucked at mf by the right hand and as the left
hand's pull-off, each measured as ``notes`` does, and the bridge force's first harmonics (the first
50 ms after the release) left over right against the plucked string's theory: for a release at
force F at a fraction beta of the speaking length, mode n's amplitude is 2 F L sin(n pi beta) /
(T n^2 pi^2), so the ratio is (F_L / F_R) sin(n pi beta_L) / sin(n pi beta_R), beta read from the
controls -> ``pulloff<suffix>.json``.

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_pizz.py pulloff [--set ...]
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "violin" / "pizz"
sys.path.insert(0, str(ROOT / "scripts"))

DYNS = {"pp": 0.2, "mf": 0.5, "ff": 0.9}
# per string: the open note, two first-position notes, a higher one (Iowa has each)
NOTES = {
    "G": (55, 57, 60, 66),
    "D": (62, 64, 67, 73),
    "A": (69, 71, 74, 80),
    "E": (76, 78, 81, 88),
}
HOLD_S = 3.0
# stopped notes on fingers 1-3 in first position, none an open string's partial (string, midi)
PULL_NOTES = [
    ("G", 57),
    ("G", 59),
    ("G", 60),
    ("D", 64),
    ("D", 66),
    ("A", 71),
    ("A", 73),
    ("E", 78),
]
PULL_HARMONICS = 8
FS_IOWA = 44100.0


def _clean(d: dict) -> dict:
    out = {}
    for k, v in d.items():
        if isinstance(v, float) and not math.isfinite(v):
            out[k] = None
        elif isinstance(v, list):
            out[k] = [None if isinstance(x, float) and not math.isfinite(x) else x for x in v]
        else:
            out[k] = v
    return out


def iowa() -> dict:
    import violin_listen as vl

    from varimu.violin import reference as r

    res = {}
    for dyn in DYNS:
        for (s, m), x in r.pizz_notes(dyn).items():
            pl = r.pluck_measure(x, FS_IOWA, r.wr.hz(m))
            d = _clean(asdict(pl))
            d["early_harmonics_db"] = [round(float(v), 2) for v in d["early_harmonics_db"]]
            d["peak_pa"] = pl.peak_rms * vl.IOWA_PA_PER_UNIT
            res[f"{dyn}.{s}.{m}"] = d
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "iowa.json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    return res


def play_note(
    string: str, midi: int, dyn: str, sets: dict, seed: int = 1, left: bool = False
) -> dict:
    import dataclasses

    from varimu.violin import engine as en
    from varimu.violin import player
    from varimu.violin import reference as r
    from varimu.violin import violin as vn
    from varimu.woodwind.air import Event

    for k, v in sets.items():
        if k in ("FINGER_R", "FINGER_K", "FINGER_W"):  # the stop's damping, stiffness, width
            field = {"FINGER_R": "r_n_s_m", "FINGER_K": "k_n_m", "FINGER_W": "width_m"}[k]
            vn.FINGER = dataclasses.replace(vn.FINGER, **{field: v})
            continue
        if k.startswith("E_"):  # the E string's own stop (vn.FINGER_E, from FINGER when None)
            field = {
                "E_K": "k_n_m",
                "E_R": "r_n_s_m",
                "E_W": "width_m",
                "E_PULP_R": "pulp_r_n_s_m",
                "E_PULP_OFFSET": "pulp_offset_m",
            }[k]
            vn.FINGER_E = dataclasses.replace(vn.FINGER_E or vn.FINGER, **{field: v})
            continue
        if k.startswith("PULP_"):  # the pulp's damper: PULP_R (kg/s), PULP_OFFSET, PULP_WIDTH (m)
            field = {"PULP_R": "pulp_r_n_s_m", "PULP_OFFSET": "pulp_offset_m"}.get(
                k, "pulp_width_m"
            )
            vn.FINGER = dataclasses.replace(vn.FINGER, **{field: v})
            continue
        mod, name = (vn, k[3:]) if k.startswith("vn.") else (player, k)
        setattr(mod, name, v)
    vn.PLUCK = en.Pluck(vn.PLUCK.k_n_m, vn.PLUCK.r_n_s_m, vn.PLUCK.width_m, vn.PLUCK_SLIP_S)
    t0 = 0.3
    ev = [Event(t0, midi, True, DYNS[dyn]), Event(t0 + HOLD_S, midi, False)]
    ctl = vn.perform(
        ev,
        t0 + HOLD_S + 0.3,
        seed=seed,
        only_string="GDAE".index(string),
        pizz=None if left else [(0.0, t0 + HOLD_S + 1.0)],
        lh_pizz=[(0.0, t0 + HOLD_S + 1.0)] if left else None,
    )
    out = vn.simulate(ctl)
    fs = en.FS_SIM
    rel = out["pluck_release"]
    i_rel = int(rel[0, 0]) if len(rel) else int(t0 * fs)
    if len(rel):  # where the pluck let go, and the speaking length (the stop nearest the bridge)
        m_ = int(rel[0, 1])
        s_ = "GDAE".index(string)
        on = (ctl.finger_string[i_rel] == s_) & (ctl.finger_press[i_rel] > 0.5)
        l_s = float(ctl.finger_x_m[i_rel][on].min()) if np.any(on) else vn.LENGTH_M
        x_p = float(ctl.pluck_x_m[i_rel, m_])
        fb = out["bridge_n"][i_rel : i_rel + int(0.05 * fs)]
        f0 = r.wr.hz(midi) * vn.LENGTH_M / l_s / 2 ** ((midi - player.OPEN_MIDI[s_]) / 12)
        nfft = 1 << 18
        sp = np.abs(np.fft.rfft(fb * np.hanning(fb.size), nfft))
        ff = np.fft.rfftfreq(nfft, 1 / fs)
        hb = []
        for h in range(1, PULL_HARMONICS + 1):
            w = (ff > h * f0 * 0.97) & (ff < h * f0 * 1.03)
            hb.append(float(20 * np.log10(sp[w].max() + 1e-30)))
        extra = {
            "pluck_slot": m_,
            "speaking_m": round(l_s, 5),
            "pluck_x_m": round(x_p, 5),
            "beta": round(x_p / l_s, 4),
            "release_n": float(ctl.pluck_release_n[i_rel, m_]),
            "bridge_harmonics_db": [round(v, 2) for v in hb],
        }
    else:
        extra = {}
    y = out["radiated"][max(i_rel - int(0.01 * fs), 0) : int((t0 + HOLD_S) * fs)]
    x = vn.to_wav(y, int(FS_IOWA))
    pl = r.pluck_measure(x, FS_IOWA, r.wr.hz(midi))
    d = _clean(asdict(pl))
    d["early_harmonics_db"] = [round(float(v), 2) for v in d["early_harmonics_db"]]
    d["peak_pa"] = pl.peak_rms
    d["release_s"] = i_rel / fs - t0
    d["key"] = f"{dyn}.{string}.{midi}"
    d.update(extra)
    return d


def pulloff(sets: dict, workers: int, suffix: str) -> None:
    """Right hand against the left hand's pull-off (the module's docstring)."""
    jobs = [(s, m, "mf", sets, 1, left) for s, m in PULL_NOTES for left in (False, True)]
    with ProcessPoolExecutor(workers) as ex:
        res = list(ex.map(play_note, *zip(*jobs, strict=True)))
    OUT.mkdir(parents=True, exist_ok=True)
    raw = OUT / f"pulloff{suffix}_notes.json"
    raw.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")  # before the analysis
    rows = []
    for k, (s, m) in enumerate(PULL_NOTES):
        rh, lh = res[2 * k], res[2 * k + 1]
        n = np.arange(1, PULL_HARMONICS + 1)
        theory = 20 * np.log10(
            (lh["release_n"] / rh["release_n"])
            * np.abs(np.sin(n * np.pi * lh["beta"]))
            / np.abs(np.sin(n * np.pi * rh["beta"]))
        )
        got = np.array(lh["bridge_harmonics_db"]) - np.array(rh["bridge_harmonics_db"])
        rows.append(
            {
                "note": f"{s}.{m}",
                "left_slot": lh["pluck_slot"],
                "beta_right": rh["beta"],
                "beta_left": lh["beta"],
                "theory_db": [round(float(v), 2) for v in theory],
                "model_db": [round(float(v), 2) for v in got],
                "rms_db": round(float(np.sqrt(np.mean((got - theory) ** 2))), 2),
                "level_db": round(20 * math.log10(lh["peak_pa"] / rh["peak_pa"]), 2),
                "centroid": [rh["early_centroid_h"], lh["early_centroid_h"]],
                "t20_s": [rh["t20_s"], lh["t20_s"]],
                "t60_s": [rh["t60_s"], lh["t60_s"]],
            }
        )
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"pulloff{suffix}.json").write_text(
        json.dumps({"set": sets, "rows": rows, "notes": res}, indent=1) + "\n", encoding="utf-8"
    )
    for r_ in rows:
        print(
            f"{r_['note']:6s} slot {r_['left_slot']} "
            f"beta {r_['beta_right']:.3f}/{r_['beta_left']:.3f}"
            f" rms {r_['rms_db']} dB lvl {r_['level_db']:+.1f} cent {r_['centroid']} "
            f"t60 {r_['t60_s']}\n   theory {r_['theory_db']}\n   model  {r_['model_db']}"
        )


def compare(model: dict, ref: dict) -> dict:
    rows = []
    for key, m in model.items():
        r = ref.get(key)
        if r is None:
            continue
        row = {"key": key}
        for q in ("t20_s", "t60_s"):
            if m[q] and r[q]:
                row[q + "_ratio"] = round(m[q] / r[q], 3)
        h = [
            round(a / b, 3)
            for a, b in zip(m["harmonic_t60_s"][:3], r["harmonic_t60_s"][:3], strict=True)
            if a and b and math.isfinite(a) and math.isfinite(b)
        ]
        row["h123_t60_ratio"] = h
        row["harmonics_db_diff"] = [
            round(a - b, 1)
            for a, b in zip(m["early_harmonics_db"][:8], r["early_harmonics_db"][:8], strict=True)
        ]
        row["centroid_h"] = (round(m["early_centroid_h"], 2), round(r["early_centroid_h"], 2))
        row["level_db"] = round(20 * math.log10(m["peak_pa"] / r["peak_pa"]), 1)
        rows.append(row)

    def stat(q):
        v = [x[q] for x in rows if q in x]
        return {
            "median": round(float(np.median(v)), 3) if v else None,
            "within_30pct": round(float(np.mean([0.7 <= a <= 1.3 for a in v])), 2) if v else None,
            "n": len(v),
        }

    lv = [x["level_db"] for x in rows]
    summary = {
        "t60_ratio": stat("t60_s_ratio"),
        "t20_ratio": stat("t20_s_ratio"),
        "level_db_median": round(float(np.median(lv)), 1) if lv else None,
        "per_dyn_level_db": {
            d: round(float(np.median([x["level_db"] for x in rows if x["key"].startswith(d)])), 1)
            for d in DYNS
            if any(x["key"].startswith(d) for x in rows)
        },
        "harmonics_db_rms": round(
            float(np.sqrt(np.mean([v * v for x in rows for v in x["harmonics_db_diff"][1:]]))), 1
        )
        if rows
        else None,
    }
    return {"summary": summary, "rows": rows}


LISTEN_NOTES = (("D", 62), ("D", 64), ("A", 71), ("E", 81))  # single notes beside Iowa's (mf)


def _listen_events(take: str):
    from varimu.woodwind.air import Event

    if take == "phrase_pizz":
        import violin_listen as vl

        ev, dur = vl._phrase_events()
        return ev, dur, {"pizz": [(0.0, dur + 1)]}
    if take == "open_strings":  # G D A E: right hand, then left hand, each
        ev, t, rh, lh = [], 0.3, [], []
        for m in (55, 62, 69, 76):
            for hand in (rh, lh):
                ev += [Event(t, m, True, 0.5), Event(t + 1.1, m, False)]
                hand.append((t - 0.1, t + 0.5))
                t += 1.4
        return ev, t + 0.3, {"pizz": rh, "lh_pizz": lh}
    if take == "scale_dynamics":  # D4-D5 at pp, mf, ff
        ev, t = [], 0.3
        for vel in (0.2, 0.5, 0.9):
            for m in (62, 64, 66, 67, 69, 71, 73, 74):
                ev += [Event(t, m, True, vel), Event(t + 0.42, m, False)]
                t += 0.5
            t += 0.6
        return ev, t + 0.3, {"pizz": [(0.0, t + 1)]}
    if take == "arco_pizz":  # a bar arco, a bar pizz, twice (A major arpeggio)
        ev, t, spans = [], 0.3, []
        for rep in range(4):
            seq = (69, 73, 76, 81) if rep % 2 == 0 else (81, 76, 73, 69)
            t0 = t
            for m in seq:
                ev += [Event(t, m, True, 0.5), Event(t + 0.4, m, False)]
                t += 0.45
            if rep % 2 == 1:
                spans.append((t0 - 0.1, t))
            t += 0.15
        return ev, t + 0.8, {"pizz": spans}
    s, m = take.split("_")[1], int(take.split("_")[2])
    return (
        [Event(0.3, m, True, 0.5), Event(3.3, m, False)],
        3.6,
        {
            "pizz": [(0.0, 4.0)],
            "only_string": "GDAE".index(s),
        },
    )


def listen_take(take: str) -> dict:
    from varimu.invented import common
    from varimu.violin import engine as en
    from varimu.violin import playback
    from varimu.violin import violin as vn

    ev, dur, kw = _listen_events(take)
    ctl = vn.perform(sorted(ev, key=lambda e: (e.t_s, e.on)), dur, seed=1, **kw)
    out = vn.simulate(ctl)
    x = vn.to_wav(out["radiated"], common.FS)
    root = OUT / "listen"
    res = playback.finish(take, "take", x, root=root)
    d = root / take
    for suffix in ("", "_plate"):
        (d / f"take{suffix}.wav").replace(root / f"{take}{suffix}.wav")
    (d / "take.png").replace(root / f"{take}.png")
    for leftover in d.glob("*"):
        leftover.unlink()
    d.rmdir()
    rel = out["pluck_release"]
    res["releases_s"] = [round(int(i) / en.FS_SIM, 4) for i, _m in rel]
    res["pa_rms_first_0p5s"] = (
        float(
            np.sqrt(np.mean(out["radiated"][int(rel[0, 0]) : int(rel[0, 0]) + en.FS_SIM // 2] ** 2))
        )
        if len(rel)
        else None
    )
    return {**res, "take": take}


def listen_iowa(string: str, midi: int, model_pa_rms: float) -> dict:
    from scipy import signal

    from varimu.invented import common
    from varimu.violin import playback
    from varimu.violin import reference as r

    x = r.pizz_notes("mf")[(string, midi)]
    a = int(np.argmax(np.abs(x[: int(0.2 * FS_IOWA)])))
    rms = float(np.sqrt(np.mean(x[a : a + int(0.5 * FS_IOWA)] ** 2)))
    y = x[: int(3.3 * FS_IOWA)] * (model_pa_rms / rms)
    y = signal.resample_poly(y, common.FS, int(FS_IOWA))
    take = f"iowa_{string}_{midi}"
    root = OUT / "listen"
    res = playback.finish(take, "take", y, root=root)
    d = root / take
    for suffix in ("", "_plate"):
        (d / f"take{suffix}.wav").replace(root / f"{take}{suffix}.wav")
    (d / "take.png").replace(root / f"{take}.png")
    for leftover in d.glob("*"):
        leftover.unlink()
    d.rmdir()
    return {**res, "take": take, "matched_to_model_pa_rms": model_pa_rms}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["iowa", "notes", "listen", "pulloff"])
    ap.add_argument("--set", nargs="*", default=[], help="player or vn. constants, NAME=VALUE")
    ap.add_argument("--suffix", default="")
    ap.add_argument("--dyns", nargs="+", default=list(DYNS))
    ap.add_argument("--strings", nargs="+", default=list(NOTES))
    ap.add_argument("--stopped", action="store_true", help="stopped notes only")
    ap.add_argument(
        "--midis", nargs="*", type=int, default=None, help="these notes on each string, not NOTES"
    )
    ap.add_argument("--workers", type=int, default=int(os.environ.get("WORKERS", 7)))
    args = ap.parse_args()
    if args.what == "listen":
        takes = ["phrase_pizz", "open_strings", "scale_dynamics", "arco_pizz"]
        takes += [f"note_{s_}_{m}" for s_, m in LISTEN_NOTES]
        with ProcessPoolExecutor(args.workers) as ex:
            res = list(ex.map(listen_take, takes))
        by = {r_["take"]: r_ for r_ in res}
        for s_, m in LISTEN_NOTES:
            res.append(listen_iowa(s_, m, by[f"note_{s_}_{m}"]["pa_rms_first_0p5s"]))
        (OUT / "listen" / "listen.json").write_text(
            json.dumps(res, indent=1, default=str) + "\n", encoding="utf-8"
        )
        for r_ in res:
            print(r_["take"], {k: v for k, v in r_.items() if "spl" in k})
        return
    if args.what == "iowa":
        res = iowa()
        print(len(res), "Iowa pizz notes")
        return
    sets = {}
    for kv in args.set:
        k, v = kv.split("=")
        sets[k] = float(v)
    if args.what == "pulloff":
        pulloff(sets, args.workers, args.suffix)
        return
    jobs = [
        (s, m, d)
        for d in args.dyns
        for s in args.strings
        for m in (NOTES[s] if args.midis is None else args.midis)
        if not (args.stopped and m == NOTES[s][0])
        and m >= NOTES[s][0]
        and (args.midis is None or m < NOTES[s][0] + 13)
    ]
    with ProcessPoolExecutor(args.workers) as ex:
        rows = list(ex.map(play_note, *zip(*jobs, strict=True), [sets] * len(jobs)))
    model = {r["key"]: r for r in rows}
    ref_path = OUT / "iowa.json"
    ref = json.loads(ref_path.read_text(encoding="utf-8")) if ref_path.exists() else iowa()
    cmp = compare(model, ref)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"notes{args.suffix}.json").write_text(
        json.dumps({"set": sets, "model": model, **cmp}, indent=1) + "\n", encoding="utf-8"
    )
    print(json.dumps(cmp["summary"], indent=1))
    for row in cmp["rows"]:
        print(
            f"{row['key']:10s} t60 x{row.get('t60_s_ratio')} t20 x{row.get('t20_s_ratio')} "
            f"h123 {row['h123_t60_ratio']} lvl {row['level_db']:+.1f} "
            f"cent {row['centroid_h']} dH {row['harmonics_db_diff'][1:6]}"
        )


if __name__ == "__main__":
    main()
