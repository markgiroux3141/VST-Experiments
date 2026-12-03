"""The embouchure search, played over the note before (docs/fable/HANDOFF_FLUTE_ADOPT.md step 3).

    uv run --extra fast --extra listen python scripts/flute_search.py [--notes 60 ...] [--reuse]
        [--name v9]

``flute_embouchure.py``'s search chose each cell from silence, held, on h1-h8 and four wide
bands, asking every note for a loud note's speech: it chose over-driven cells (the soft notes'
reedy tone, docs/fable/FLUTE_TONE_FABLE.md). Here each cell of the grid is played by the flute's
player (``flute_player.controls``: its tongue, fingers and vibrato) as the second note of two-note
phrases, as ``flute_register_floor.py`` plays them:

- **phrase A**, after a fourth below (a fourth above for C4-E4; outside the fundamental's
  +-15 % band, so its rise reads clean): the pitch, the level at 1 m, the tone
  (``flute_tone.note``: harmonics to 16 kHz, the above-3 kHz share, h5 and up over h2-h4, the
  noise between the harmonics in five bands, the octave below), and the speech (the
  fundamental's envelope from the note's start to 70 % of its held level, in periods);
- **phrase B**, D5 and up, after the same fingering an octave down: the octave below (the worst
  case the approved take showed, 11-14 notes with a faint one).

Each dynamic chooses its cells from the same rows (``COST``):
- the tone against its own reference (the median of Iowa non-vibrato, TinySOL and Philharmonia at
  that dynamic, measured the same way: reports/woodwind/fable/flute_tone/survey.json): h2-h8 re h1,
  the above-3 kHz share, h5 and up over h2-h4;
- a **level line**: LEVEL_C5_MPA at C5 rising LEVEL_SLOPE_DB per octave (the user chose the nearly
  level take; Goff -0.7, single notes +6), mf LEVEL_MF_DB over pp;
- a **hiss** term: the noise above 4 kHz over the reference's (without it the level line picks wide
  lip openings for the low notes, "very breathy");
- **speech by dynamic**: free up to SPEAK_FREE periods (real flutes 5 -> 70 %: about 50 at pp, 30 at
  mf, 20 at ff, reports/woodwind/fable/flute_tone/attacks.json), then a cost per period;
- the grid neighbours' security (``flute_embouchure.security``); a cell must be in register in both
  phrases, within IN_TUNE_C, with no octave below over SUB_MAX_DB.

The chosen cell's coverage (the window's radius) is then tuned to the note (TUNE_WINDOW, its cents
per mm kept). Writes reports/woodwind/flute/embouchure/search_<name>_rows.json and
search_<name>_pp.json / _mf.json (the searches' format: ``flute_play.py --emb search_<name>_pp``
plays them; ``flute_freeze.py --emb`` freezes one).
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy import signal

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import flute_embouchure as fe  # noqa: E402

from varimu.performance import rules  # noqa: E402
from varimu.woodwind import flute as fl  # noqa: E402
from varimu.woodwind import flute_player as fp  # noqa: E402
from varimu.woodwind import flute_tone as tone  # noqa: E402
from varimu.woodwind import jet  # noqa: E402
from varimu.woodwind.air import FS_SIM, hz  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
SURVEY = REPO / "reports" / "woodwind" / "fable" / "flute_tone" / "survey.json"
# The grid (HANDOFF step 3: wide enough for soft and loud; breath 0.6-2.2 x Fletcher's median,
# W / h down to 3). design: chosen.
GRID = {
    "p": (0.6, 0.8, 1.0, 1.2, 1.5, 1.8, 2.2),
    "w": (0.85, 1.0, 1.2),
    "wh": (3.0, 4.0, 6.0, 8.0, 10.0),
    "yh": (0.1, 0.2, 0.4, 0.7, 1.0),
}
PREV_S, NOTE_S = 0.45, 0.75
STEADY_FROM_S = 0.25  # the tone is read from this far into the note to its end
IN_TUNE_C = 30.0
SUB_MAX_DB = -25.0  # an octave below over this is heard (step 3's check)
# The cost (design: chosen; each term in dB of tone or an equivalent).
LEVEL_C5_MPA = 80.0  # fable_flute_search.level_chooser's first version
LEVEL_SLOPE_DB = 4.0  # per octave; the handoff: +4 to +6
LEVEL_MF_DB = 6.0  # mf over pp. Iowa's step is 10.6 dB: the jet can't reach it on breath (step 6)
LEVEL_WEIGHT = {"pp": 1.5, "mf": 0.75}  # cost per dB off the line
HISS_WEIGHT = 1.0  # cost per dB of noise above 4 kHz over the reference's
SPEAK_FREE = {"pp": 50.0, "mf": 30.0}  # periods (attacks.json's real medians)
SPEAK_WEIGHT = 0.1  # per period beyond (flute_embouchure's)
SECURITY_WEIGHT = 10.0
TUNE_WINDOW = (0.85, 0.95, 1.05, 1.15)  # x Dickens's 3.9 mm
WINDOW_LIMITS = (0.75, 1.15)
SOURCES = {"pp": ("iowa_nonvib_pp", "tinysol_pp", "philharmonia_pp"),
           "mf": ("iowa_nonvib_mf", "tinysol_mf", "philharmonia_mf")}  # fmt: skip
# "pp" plays the soft pieces (the Sarabande is p to mp), "mf" the louder ones.


def targets(dyn: str) -> dict[int, dict]:
    """Per MIDI note, the reference's median descriptors at a dynamic."""
    sv = json.loads(SURVEY.read_text(encoding="utf-8"))
    out = {}
    for m in range(59, 90):
        ds = [sv[s][str(m)] for s in SOURCES[dyn] if str(m) in sv.get(s, {})]
        if not ds:
            continue
        out[m] = {
            "h_db": np.median([d["h_db"][:8] for d in ds], axis=0).tolist(),
            "above_3k_db": float(np.median([d["above_3k_db"] for d in ds])),
            "upper_re_body_db": float(np.median([d["upper_re_body_db"] for d in ds])),
            "noise_db": np.median([d["noise_db"] for d in ds], axis=0).tolist(),
        }
    return out


def _phrase(midi: int, prev: int, cell: dict, window_scale: float = 1.0) -> np.ndarray:
    main = fl.main_flute()
    pm = min(max(midi + prev, 60), 86)
    pc = main.cells[min(main.cells, key=lambda m: abs(m - pm))]
    c = {**cell, "window_r": fl.WINDOW_R_M * window_scale}
    cells = fp.Cells({pm: pc, midi: c} if pm != midi else {midi: c})
    phrase = [
        rules.Played(pm, 0.0, PREV_S, True, False, False, 0.0, 0),
        rules.Played(midi, PREV_S, NOTE_S, True, True, False, 0.0, 0),
    ]
    scales = [(pc["p"], 1.0), (cell["p"], 1.0)]
    ctl = fp.controls(phrase, cells, rules.STYLES["slow"], seed=midi * 7 + prev, turb=main.turb,
                      scales=scales)  # fmt: skip
    return jet.simulate(fl.pearl_pf661(), ctl, seed=1)["radiated"]


def _speak_periods(x: np.ndarray, midi: int) -> float:
    f0 = hz(midi)
    sos = signal.butter(2, (f0 * 0.85, f0 * 1.15), "bandpass", fs=FS_SIM, output="sos")
    env = np.abs(signal.hilbert(signal.sosfiltfilt(sos, x)))
    k = int(0.004 * FS_SIM)
    env = np.convolve(env, np.ones(k) / k, "same")
    a, b = int(PREV_S * FS_SIM), int((PREV_S + NOTE_S) * FS_SIM)
    held = float(np.median(env[a + int(STEADY_FROM_S * FS_SIM) : b]))
    up = np.flatnonzero(env[a:b] > 0.7 * held)
    return float(up[0] / FS_SIM * f0) if up.size else 400.0


def _read(x: np.ndarray, midi: int) -> dict | None:
    y = signal.resample_poly(x, tone.FS, int(FS_SIM))
    d = tone.note(tone.stft(y), PREV_S + STEADY_FROM_S, PREV_S + NOTE_S, hz(midi))
    if d is None:
        return None
    a, b = int((PREV_S + STEADY_FROM_S) * FS_SIM), int((PREV_S + NOTE_S) * FS_SIM)
    d["rms_pa"] = float(np.sqrt(np.mean(x[a:b] ** 2)))
    return d


def run(job: dict) -> dict:
    midi = job["midi"]
    cell = {k: job[k] for k in GRID}
    row = dict(job)
    xa = _phrase(midi, -5 if midi - 5 >= 60 else 5, cell, job.get("window", 1.0))
    da = _read(xa, midi)
    if da is None or not np.isfinite(da.get("cents", np.nan)):
        return {**row, "speaks": False}
    row |= {k: da[k] for k in ("cents", "h_db", "above_3k_db", "upper_re_body_db", "noise_db",
                                "sub_db", "rms_pa")}  # fmt: skip
    row["h_db"] = [float(v) for v in da["h_db"][:8]]
    row["speak_periods"] = _speak_periods(xa, midi)
    row["sub_db_max"] = float(da["sub_db"])
    if midi >= 72:
        db_ = _read(_phrase(midi, -12, cell, job.get("window", 1.0)), midi)
        if db_ is None or not np.isfinite(db_.get("cents", np.nan)) or abs(db_["cents"]) > 50:
            return {**row, "speaks": False}
        row["sub_db_max"] = max(row["sub_db_max"], float(db_["sub_db"]))
    row["speaks"] = abs(row["cents"]) < 50 and row["sub_db_max"] < SUB_MAX_DB
    return row


def cost(r: dict, t: dict, dyn: str) -> dict:
    """A speaking row's cost against its target at a dynamic."""
    hd = float(np.sqrt(np.mean((np.asarray(r["h_db"][1:8]) - np.asarray(t["h_db"][1:8])) ** 2)))
    bright = abs(r["above_3k_db"] - t["above_3k_db"])
    upper = abs(r["upper_re_body_db"] - t["upper_re_body_db"])
    hiss = float(np.mean(np.asarray(r["noise_db"][3:]) - np.asarray(t["noise_db"][3:])))
    want = 20 * math.log10(LEVEL_C5_MPA * 1e-3) + LEVEL_SLOPE_DB * (r["midi"] - 72) / 12
    want += LEVEL_MF_DB if dyn == "mf" else 0.0
    level_off = 20 * math.log10(max(r["rms_pa"], 1e-9)) - want
    total = (hd + bright + 0.5 * upper + LEVEL_WEIGHT[dyn] * abs(level_off)
             + HISS_WEIGHT * max(0.0, hiss)
             + SPEAK_WEIGHT * max(0.0, r["speak_periods"] - SPEAK_FREE[dyn]))  # fmt: skip
    return {"harm_rms_db": hd, "bright_off_db": bright, "upper_off_db": upper, "hiss_db": hiss,
            "level_off_db": level_off, "cost_tone": total}  # fmt: skip


def choose(rows: list[dict], midi: int, t: dict, dyn: str) -> dict | None:
    mine = [r for r in rows if r["midi"] == midi]
    sec = fe.security(mine, GRID)
    keys = list(GRID)
    idx = {k: {v: i for i, v in enumerate(GRID[k])} for k in keys}
    best = None
    for r in mine:
        if not r["speaks"] or abs(r["cents"]) > IN_TUNE_C:
            continue
        c = cost(r, t, dyn)
        s = sec[tuple(idx[k][r[k]] for k in keys)]
        c["security"] = s
        c["cost"] = c["cost_tone"] + SECURITY_WEIGHT * (1 - s)
        if best is None or c["cost"] < best["cost"]:
            best = {**r, **c}
    return best


def tune(best: dict, workers: int) -> dict:
    """The coverage that puts the chosen cell on its note (cents linear in the window's radius)."""
    jobs = [{**{k: best[k] for k in ("midi", *GRID)}, "window": w} for w in TUNE_WINDOW]
    with ProcessPoolExecutor(min(workers, len(jobs))) as ex:
        rs = list(ex.map(run, jobs))
    ok = [(w, r["cents"]) for w, r in zip(TUNE_WINDOW, rs, strict=True) if r.get("speaks")]
    if len(ok) < 2:
        return {**best, "window": 1.0, "cents_per_mm": None}
    ws, cs = np.array(ok).T
    slope, icpt = np.polyfit(ws * fl.WINDOW_R_M * 1e3, cs, 1)
    w0 = float(np.clip(-icpt / slope / (fl.WINDOW_R_M * 1e3), *WINDOW_LIMITS)) if slope else 1.0
    return {**best, "window": w0, "cents_per_mm": float(slope)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="v9")
    ap.add_argument("--notes", type=int, nargs="*", default=list(range(60, 87)))
    ap.add_argument("--dyn", nargs="*", default=["pp", "mf"])
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--reuse", action="store_true", help="choose again from the saved rows")
    a = ap.parse_args()
    fl.main_flute().apply_jet()
    rows_path = fe.OUT / f"search_{a.name}_rows.json"
    if a.reuse:
        rows = json.loads(rows_path.read_text(encoding="utf-8"))
    else:
        jobs = [{"midi": m, **dict(zip(GRID, v, strict=True))}
                for m in a.notes for v in itertools.product(*GRID.values())]  # fmt: skip
        print(f"{len(jobs)} cells on {a.workers} workers")
        with ProcessPoolExecutor(a.workers) as ex:
            rows = list(ex.map(run, jobs, chunksize=4))
        rows_path.write_text(json.dumps(rows, indent=0), encoding="utf-8")
    glob = {**fl.main_flute().jet, "turb": fl.main_flute().turb}
    for dyn in a.dyn:
        tg = targets(dyn)
        notes = {}
        print(f"\n--- {dyn} ---")
        for m in a.notes:
            t = tg.get(m) or tg[min(tg, key=lambda k: abs(k - m))]
            best = choose(rows, m, t, dyn)
            if best is None:
                print(f"{fl.name_of(m):4s} no cell")
                notes[fl.name_of(m)] = None
                continue
            best = tune(best, a.workers)
            final = {**best, "window_r": fl.WINDOW_R_M * best["window"], **glob}
            notes[fl.name_of(m)] = {"final": final}
            print(f"{fl.name_of(m):4s} p {best['p']:.1f} w {best['w']:.2f} wh {best['wh']:.0f} "
                  f"yh {best['yh']:.1f} win {best['window']:.2f}  {best['cents']:+4.0f} c "
                  f"level {best['level_off_db']:+5.1f} dB  harm {best['harm_rms_db']:4.1f} "
                  f">3k {best['above_3k_db']:6.1f} (off {best['bright_off_db']:4.1f})  hiss "
                  f"{best['hiss_db']:+5.1f}  speak {best['speak_periods']:4.0f} per  sub "
                  f"{best['sub_db_max']:6.1f}  sec {best['security']:.2f}")  # fmt: skip
        note = f"scripts/flute_search.py (HANDOFF_FLUTE_ADOPT.md step 3), dynamic {dyn}"
        out = {"global": glob, "grid": GRID, "target": f"reference-{dyn}", "notes": notes,
               "note": note}  # fmt: skip
        path = fe.OUT / f"search_{a.name}_{dyn}.json"
        path.write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")
        print(f"wrote {path}")


if __name__ == "__main__":
    main()
