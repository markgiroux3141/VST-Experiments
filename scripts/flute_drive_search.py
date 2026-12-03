"""The embouchure search on the drive axis (docs/FLUTE_PLAN.md "The drive search").

    uv run --extra fast --extra listen python scripts/flute_drive_search.py --measure
        [--notes 60 ...] [--name d1] [--workers 6]
    uv run --extra fast --extra listen python scripts/flute_drive_search.py --choose [--name d1]
        [--out PATH] [--tag _x] [--level-weight 1] [--keep-main-from 77] [--strouhal 32000]
        [--vibrato 0.08 0.12]

The candidate (2026-12-02): ``--choose --name d1 --keep-main-from 77 --strouhal 32000 --vibrato
0.08 0.12 --tag _cand``.

Since step 6 the dynamic is the jet's drive (``JetControls.drive``, ``flute_player.Drive``): a
note's drive is solved from a level line, so a cell's breath and lips set its colour and speech,
not its level. Step 3's search (``flute_search.py``) chose cells at drive 1; the main flute's
second octave (C#5-F#5, narrow lips) speaks in 140-190 ms at drive 1, so E5's short notes start
on the octave below (21 of the Bourree's 28 notes with a faint octave below, 6 of the
Sarabande's 8).

**--measure** plays every cell of GRID (breath, jet length, lip opening, aim) at every drive of
DRIVES as the second note of ``flute_search.py``'s two-note phrases (A: after a fourth below or
above; B, D5 and up: after the octave below), with the player's tongue, fingers and drive lag. It
reads the pitch, the level, the tone (``flute_tone.note``: harmonics to 16 kHz, the noise in five
bands, the octave below), the octave below over the note's first 0.2 s (``sub_early_db``: what a
short note of a quick piece is made of) and the speech (periods to 70 % of the held fundamental)
in both phrases. Rows: reports/woodwind/flute/embouchure/drive_<name>_rows.json (~2 h for d1).

**--choose** gives each note the cell a player would keep across the piece's dynamics. Each
cell's rows over the drive are interpolated in log drive within its longest run of holding
drives (``_run``); on the level line (LINE_C5_DB at C5, LINE_SLOPE_DB per octave: the main
flute's) the cell is read at three points, each at the drive that reaches its level (clipped at
the run's ends, LEVEL_WEIGHT per dB missed):
- **soft**, the line - SPAN_DB, against the pp reference (the median of Iowa non-vibrato,
  TinySOL and Philharmonia, ``flute_search.targets``), its speech free to 50 periods;
- **line**, the piece's level, speech free to 40;
- **loud**, the line + SPAN_DB, against the mf reference, speech free to 30.
A row holds when it keeps its register in both phrases, in tune, with no octave below over
SUB_MAX_DB held or SUB_EARLY_MAX_DB early. The cost: at soft and loud the tone (h2-h8 re h1, the
above-3 kHz share, half the upper harmonics' share over h2-h4) and the hiss over the reference's;
at each point the speech past its free periods and the early octave below; the security (grid
neighbours that hold, ``flute_embouchure.security``, at the bracketing drives). The chosen cell's
coverage is then tuned at the line's drive (TUNE_WINDOW) and its drive table (level and pitch
against the drive, cents per relative coverage, ``x_ref`` the tuned drive) read from its rows.
Writes a flute config (``config/woodwind/flute.json``'s format; its cells and drive, no floors:
the holding runs replace them) to reports/woodwind/flute/embouchure/flute_<name><tag>.json (or
``--out``), played by ``flute_play.py --flute PATH``; the points' readings to <stem>_choice.json.

**Found (d1, 2026-12-02).** C4-E5 get cells that reach the line's three levels, speak in 8-20
periods (D5-E5 28-66) and hold E5 off the octave below early (-27 to -33 dB). From F5 up no cell
leaps up an octave softly without starting on the octave below: a note held after a fourth holds
down to 54-60 dB, after the octave below only from 72-76 dB, 2-13 dB over the line, so the
choices there sit at one drive with no dynamic (level sd 0.5 dB in the Sarabande, +8.7 dB per
octave). Hence ``--keep-main-from 77``: the main flute's cells from F5 up.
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
import flute_search as fs  # noqa: E402

from varimu.performance import rules  # noqa: E402
from varimu.woodwind import flute as fl  # noqa: E402
from varimu.woodwind import flute_player as fp  # noqa: E402
from varimu.woodwind import flute_tone as tone  # noqa: E402
from varimu.woodwind import jet  # noqa: E402
from varimu.woodwind.air import FS_SIM, hz  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
# The grid. design: chosen (search v9's choices used aims 0.1-0.4 only and lips 3-10; the breath now
# sets the jet's speed, so its delay and regime, not the level).
GRID = {
    "p": (0.6, 0.8, 1.0, 1.3, 1.7, 2.2),
    "w": (0.85, 1.0, 1.2),
    "wh": (3.0, 4.0, 6.0, 8.0, 10.0),
    "yh": (0.1, 0.2, 0.4),
}
DRIVES = (0.8, 1.2, 1.8, 2.7)  # the jet's drive (x DELTA_D_SCALE): FLUTE_TONE_FABLE.md 8.2's range
CELL = tuple(GRID)
SUB_EARLY_S = 0.22  # the early octave below: the note's first 0.22 s (flute_notes reads 0.05 on)
SUB_EARLY_MAX_DB = -20.0  # design: chosen (the Bourree's E5s read -7 to -24 dB on the main flute)
SUB_MAX_DB = fs.SUB_MAX_DB
IN_TUNE_C = fs.IN_TUNE_C
# The level line (the main flute's: C5 at its drive 1.2 read 75 dB, flute_player.DRIVE_SLOPE_DB).
LINE_C5_DB = 75.0
LINE_SLOPE_DB = fp.DRIVE_SLOPE_DB
SPAN_DB = 4.0  # soft / loud either side (the interpretation's dynamic x 1.5 reaches about +-4 dB)
POINTS = {"soft": (-SPAN_DB, "pp", 50.0), "line": (0.0, None, 40.0), "loud": (SPAN_DB, "mf", 30.0)}
SPEAK_WEIGHT = 0.1  # per period past the free ones (flute_embouchure's)
LEVEL_WEIGHT = 1.0  # per dB a point's level lies past the cell's holding drives
SUB_WEIGHT = 0.5  # per dB of early octave below over -35 dB
SUB_FREE_DB = -35.0
SECURITY_WEIGHT = 10.0
TUNE_WINDOW = fs.TUNE_WINDOW
OUT = fe.OUT


class _PhraseDrive:
    """The drive per note of a search phrase: the cell's at the grid's value, the note before at
    the main flute's own (``flute_player.Drive`` at the piece's level)."""

    def __init__(self, midi: int, x: float):
        main = fl.main_flute()
        self.main = fp.Drive(main.drive) if main.drive else None
        self.midi, self.x = midi, x

    def at(self, midi: int, dyn_db: float) -> tuple[float, float]:
        if midi == self.midi:
            return self.x, 0.0
        return self.main.at(midi, 0.0) if self.main else (1.0, 0.0)


def phrase(midi: int, prev: int, cell: dict, x: float, window_scale: float = 1.0) -> np.ndarray:
    main = fl.main_flute()
    pm = min(max(midi + prev, 60), 86)
    pc = main.cells[min(main.cells, key=lambda m: abs(m - pm))]
    c = {**cell, "window_r": fl.WINDOW_R_M * window_scale}
    cells = fp.Cells({pm: pc, midi: c})
    notes = [
        rules.Played(pm, 0.0, fs.PREV_S, True, False, False, 0.0, 0),
        rules.Played(midi, fs.PREV_S, fs.NOTE_S, True, True, False, 0.0, 0),
    ]
    ctl = fp.controls(
        notes,
        cells,
        rules.STYLES["slow"],
        seed=midi * 7 + prev,
        turb=main.turb,
        scales=[(pc["p"], 1.0), (cell["p"], 1.0)],
        drive=_PhraseDrive(midi, x),
    )
    return jet.simulate(fl.pearl_pf661(), ctl, seed=1)["radiated"]


def read(x: np.ndarray, midi: int) -> dict | None:
    """``flute_search._read`` (the held part) plus the early octave below and the speech."""
    y = signal.resample_poly(x, tone.FS, int(FS_SIM))
    spec = tone.stft(y)
    t0, t1 = fs.PREV_S, fs.PREV_S + fs.NOTE_S
    d = tone.note(spec, t0 + fs.STEADY_FROM_S, t1, hz(midi))
    if d is None or not np.isfinite(d.get("cents", np.nan)):
        return None
    e = tone.note(spec, t0, t0 + SUB_EARLY_S, hz(midi))
    a, b = int((t0 + fs.STEADY_FROM_S) * FS_SIM), int(t1 * FS_SIM)
    return {
        "cents": float(d["cents"]),
        "h_db": [float(v) for v in d["h_db"][:8]],
        "above_3k_db": float(d["above_3k_db"]),
        "upper_re_body_db": float(d["upper_re_body_db"]),
        "noise_db": [float(v) for v in d["noise_db"]],
        "sub_db": float(d["sub_db"]),
        "sub_early_db": float(e["sub_db"]) if e else float(d["sub_db"]),
        "level_db": float(20 * math.log10(max(np.sqrt(np.mean(x[a:b] ** 2)), 1e-9) / 20e-6)),
        "speak_periods": fs._speak_periods(x, midi),
    }


def run(job: dict) -> dict:
    midi, x = job["midi"], job["x"]
    cell = {k: job[k] for k in CELL}
    row = dict(job)
    da = read(phrase(midi, -5 if midi - 5 >= 60 else 5, cell, x, job.get("window", 1.0)), midi)
    if da is None:
        return {**row, "speaks": False}
    row |= da
    ok = abs(da["cents"]) < 50 and da["sub_db"] < SUB_MAX_DB
    if midi >= 72:
        db_ = read(phrase(midi, -12, cell, x, job.get("window", 1.0)), midi)
        if db_ is None:
            return {**row, "speaks": False}
        row["b"] = {k: db_[k] for k in ("cents", "sub_db", "sub_early_db", "speak_periods")}
        ok = ok and abs(db_["cents"]) < 50 and db_["sub_db"] < SUB_MAX_DB
    row["speaks"] = bool(ok)
    return row


def measure(notes: list[int], name: str, workers: int) -> None:
    path = OUT / f"drive_{name}_rows.json"
    done = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    have = {(r["midi"], *(r[k] for k in CELL), r["x"]) for r in done}
    jobs = [
        {"midi": m, **dict(zip(CELL, v, strict=True)), "x": x}
        for m in notes
        for v in itertools.product(*GRID.values())
        for x in DRIVES
    ]
    jobs = [j for j in jobs if (j["midi"], *(j[k] for k in CELL), j["x"]) not in have]
    print(f"{len(jobs)} jobs ({len(done)} saved) on {workers} workers", flush=True)
    rows = list(done)
    with ProcessPoolExecutor(workers) as ex:
        # A note at a time, saved after each: an interrupted run resumes where it stopped.
        for m in notes:
            mine = [j for j in jobs if j["midi"] == m]
            if not mine:
                continue
            rows += list(ex.map(run, mine, chunksize=4))
            path.write_text(json.dumps(rows, indent=0), encoding="utf-8")
            ok = sum(r["speaks"] for r in rows if r["midi"] == m)
            print(f"{fl.name_of(m):4s} {ok} of {len(mine)} hold", flush=True)
    print(f"wrote {path}")


# --- choosing -----------------------------------------------------------------------------------


def _holds(r: dict) -> bool:
    if not r["speaks"] or abs(r["cents"]) > IN_TUNE_C:
        return False
    early = max(r["sub_early_db"], r.get("b", {}).get("sub_early_db", -99.0))
    return early < SUB_EARLY_MAX_DB


def line_db(midi: int) -> float:
    return LINE_C5_DB + LINE_SLOPE_DB * (midi - 72) / 12


def _interp(ra: dict, rb: dict, u: float, key: str) -> float | np.ndarray:
    a, b = ra[key], rb[key]
    if isinstance(a, list):
        return (1 - u) * np.asarray(a) + u * np.asarray(b)
    return (1 - u) * a + u * b


def _run(rows: list[dict]) -> list[dict]:
    """The longest run of consecutive drives (rows sorted by drive) that hold, levels rising."""
    best, cur = [], []
    for r in rows:
        if _holds(r) and (not cur or r["level_db"] > cur[-1]["level_db"]):
            cur.append(r)
        else:
            cur = [r] if _holds(r) else []
        if len(cur) > len(best):
            best = list(cur)
    return best


def at_level(rows: list[dict], want_db: float) -> dict | None:
    """A cell's descriptors at the drive where its level meets ``want_db``: log-drive
    interpolation within its longest run of holding drives (``_run``), clipped at the run's ends
    as the player clips (``short_db``: the level missed). None without two holding drives."""
    run = _run(rows)
    if len(run) < 2:
        return None
    lv = [r["level_db"] for r in run]
    short = 0.0
    if want_db < lv[0] or want_db > lv[-1]:
        short = want_db - lv[0] if want_db < lv[0] else want_db - lv[-1]
        want_db = min(max(want_db, lv[0]), lv[-1])
    for ra, rb in itertools.pairwise(run):
        lo, hi = ra["level_db"], rb["level_db"]
        if not lo <= want_db <= hi:
            continue
        u = (want_db - lo) / (hi - lo)
        out = {
            k: _interp(ra, rb, u, k)
            for k in (
                "cents",
                "h_db",
                "above_3k_db",
                "upper_re_body_db",
                "noise_db",
                "sub_early_db",
                "speak_periods",
            )
        }
        out["speak_b"] = _interp(ra.get("b", ra), rb.get("b", rb), u, "speak_periods")
        out["x"] = math.exp((1 - u) * math.log(ra["x"]) + u * math.log(rb["x"]))
        out["rows"] = (ra, rb)
        out["short_db"] = short
        return out
    return None


def tone_cost(d: dict, t: dict) -> dict:
    hd = float(np.sqrt(np.mean((np.asarray(d["h_db"][1:8]) - np.asarray(t["h_db"][1:8])) ** 2)))
    bright = abs(d["above_3k_db"] - t["above_3k_db"])
    upper = abs(d["upper_re_body_db"] - t["upper_re_body_db"])
    hiss = float(np.mean(np.asarray(d["noise_db"][3:]) - np.asarray(t["noise_db"][3:])))
    return {
        "harm": hd,
        "bright": bright,
        "upper": upper,
        "hiss": hiss,
        "cost": hd + bright + 0.5 * upper + max(0.0, hiss),
    }


def choose(rows: list[dict], midi: int, targets: dict[str, dict]) -> dict | None:
    mine = [r for r in rows if r["midi"] == midi]
    by_cell: dict[tuple, list[dict]] = {}
    for r in mine:
        by_cell.setdefault(tuple(r[k] for k in CELL), []).append(r)
    grid5 = {**GRID, "x": DRIVES}
    # Security on the grid with the drive as a fifth lever, a held row's flag being _holds'.
    sec = fe.security([{**r, "speaks": _holds(r)} for r in mine], grid5)
    idx = {k: {v: i for i, v in enumerate(grid5[k])} for k in grid5}
    best = None
    for cell, rs in by_cell.items():
        rs = sorted(rs, key=lambda r: r["x"])
        pts, total, used = {}, 0.0, []
        for name, (off, dyn, free) in POINTS.items():
            d = at_level(rs, line_db(midi) + off)
            if d is None:
                break
            c = {
                "x": d["x"],
                "speak": float(d["speak_periods"]),
                "speak_b": float(d["speak_b"]),
                "sub_early": float(d["sub_early_db"]),
                "short_db": d["short_db"],
            }
            cost = SPEAK_WEIGHT * max(0.0, max(c["speak"], c["speak_b"]) - free)
            cost += LEVEL_WEIGHT * abs(d["short_db"])
            cost += SUB_WEIGHT * max(0.0, c["sub_early"] - SUB_FREE_DB)
            if dyn:
                tc = tone_cost(d, targets[dyn])
                c |= tc
                cost += tc["cost"]
            c["cost"] = cost
            total += cost
            pts[name] = c
            used += [tuple(idx[k][r[k]] for k in grid5) for r in d["rows"]]
        else:
            s = float(np.mean([sec[u] for u in used]))
            total += SECURITY_WEIGHT * (1 - s)
            if best is None or total < best["cost"]:
                best = {
                    "midi": midi,
                    **dict(zip(CELL, cell, strict=True)),
                    "cost": total,
                    "security": s,
                    "points": pts,
                    "rows": rs,
                }
    return best


def tune(best: dict, workers: int) -> dict:
    """The coverage that puts the chosen cell on its note at the line's drive."""
    x = best["points"]["line"]["x"]
    jobs = [{**{k: best[k] for k in ("midi", *CELL)}, "x": x, "window": w} for w in TUNE_WINDOW]
    with ProcessPoolExecutor(min(workers, len(jobs))) as ex:
        rs = list(ex.map(run, jobs))
    ok = [(w, r["cents"]) for w, r in zip(TUNE_WINDOW, rs, strict=True) if "cents" in r]
    if len(ok) < 2:
        return {**best, "window": 1.0, "cents_per_mm": None}
    ws, cs = np.array(ok).T
    slope, icpt = np.polyfit(ws * fl.WINDOW_R_M * 1e3, cs, 1)
    w0 = float(np.clip(-icpt / slope / (fl.WINDOW_R_M * 1e3), *fs.WINDOW_LIMITS)) if slope else 1.0
    return {**best, "window": w0, "cents_per_mm": float(slope)}


def drive_table(best: dict) -> dict:
    """The chosen cell's level and pitch against the drive (its holding rows), for
    ``flute_player.Drive``; pitch re the drive the coverage was tuned at (``x_ref``)."""
    rs = _run(best["rows"])  # the drives the chooser read (the player clips to them)
    w_mm = fl.WINDOW_R_M * 1e3 * best["window"]
    return {
        "x": [r["x"] for r in rs],
        "spl_db": [r["level_db"] for r in rs],
        "cents": [r["cents"] for r in rs],
        "speak_periods": [r["speak_periods"] for r in rs],
        "cents_per_window": (best["cents_per_mm"] or 0.0) * w_mm,
        "x_ref": best["points"]["line"]["x"],
    }


def choose_all(
    name: str,
    out: Path,
    workers: int,
    notes: list[int],
    keep_main_from: int | None = None,
    strouhal: float | None = None,
    vibrato: tuple[float, float] | None = None,
) -> None:
    """Chooses every note's cell and writes the flute: ``keep_main_from`` keeps the main flute's
    cells and drive rows from that MIDI note up (the search's F5-D6 can't play softly: no cell
    leaps up an octave quietly without starting on the octave below, so their choices sit 2-13 dB
    over the line with no dynamic); ``strouhal`` sets ``jet.JET_NOISE_STROUHAL``; ``vibrato`` the
    player's (VIB_BREATH, VIB_DRIVE)."""
    rows = json.loads((OUT / f"drive_{name}_rows.json").read_text(encoding="utf-8"))
    main = fl.main_flute()
    tg = {dyn: fs.targets(dyn) for dyn in ("pp", "mf")}
    cells, drive, report = {}, {}, {}
    for m in notes:
        t = {d: v.get(m) or v[min(v, key=lambda k: abs(k - m))] for d, v in tg.items()}
        nm = fl.name_of(m)
        best = None if keep_main_from is not None and m >= keep_main_from else choose(rows, m, t)
        if best is None:
            print(f"{nm:4s} the main flute's cell", flush=True)
            cells[nm] = {k: v for k, v in main.cells[m].items() if k != "midi"}
            drive[nm] = main.drive[m]
            continue
        best = tune(best, workers)
        cells[nm] = {
            **{k: best[k] for k in CELL},
            "window_r": fl.WINDOW_R_M * best["window"],
            "cents_per_mm": best["cents_per_mm"],
            "cost": best["cost"],
            "security": best["security"],
        }
        drive[nm] = drive_table(best)
        report[nm] = best["points"]
        p = best["points"]
        print(
            f"{nm:4s} p {best['p']:.1f} w {best['w']:.2f} wh {best['wh']:.0f} yh {best['yh']:.1f} "
            f"win {best['window']:.2f}  x {p['soft']['x']:.2f}/{p['line']['x']:.2f}/"
            f"{p['loud']['x']:.2f}  speak {p['soft']['speak']:3.0f}/{p['line']['speak']:3.0f}/"
            f"{p['loud']['speak']:3.0f}  harm {p['soft']['harm']:4.1f}/{p['loud']['harm']:4.1f}"
            f"  >3k off {p['soft']['bright']:4.1f}/{p['loud']['bright']:4.1f}  hiss "
            f"{p['soft']['hiss']:+5.1f}/{p['loud']['hiss']:+5.1f}  early sub "
            f"{max(v['sub_early'] for v in p.values()):6.1f}  sec {best['security']:.2f}",
            flush=True,
        )
    cfg = json.loads(fl.MAIN_CONFIG.read_text(encoding="utf-8"))
    src = f"scripts/flute_drive_search.py --choose --name {name}"
    cfg["candidate"] = f"drive search {name}, LEVEL_WEIGHT {LEVEL_WEIGHT}"
    cfg["frozen"] = None
    cfg["cells"] = {
        "source": f"design: searched ({src}: rows drive_{name}_rows.json)",
        "target": "the pp / mf references at the level line -/+ 4 dB",
        "notes": cells,
    }
    cfg["drive"] = {
        "source": f"measured: the chosen cells' search rows ({src})",
        "line": {"c5_db": LINE_C5_DB, "slope_db": LINE_SLOPE_DB},
        "notes": drive,
    }
    cfg["floors"] = {
        "source": "none: each drive's rows hold their register (the bracketing)",
        "notes": {},
    }
    cfg["player"] = {
        **cfg["player"],
        "breath": "cell",
        "source": "each note's own cell's breath (the drive sets the level)",
    }
    if keep_main_from is not None:
        cfg["cells"]["source"] += (
            f"; from {fl.name_of(keep_main_from)} up the main flute's "
            f"cells and drive rows (--keep-main-from)"
        )
        cfg["candidate"] += f", the main flute's from {fl.name_of(keep_main_from)}"
    if strouhal:
        cfg["jet"]["constants"]["JET_NOISE_STROUHAL"] = strouhal
        cfg["jet"]["source"]["JET_NOISE_STROUHAL"] = (
            "the flux noise's corner on the jet's Uj / h (jet.py's comment); 32,000 / s the median "
            "Uj / h of the notes JET_NOISE was fitted on (scripts/flute_noise_strouhal.py)"
        )
    if vibrato:
        cfg["player"]["vibrato"] = {
            "breath": vibrato[0],
            "drive": vibrato[1],
            "source": (
                "design: calibrated on the Sarabande to Goff's vibrato (pitch 5.3 c, h1 / h2 / h3 "
                "0.90 / 1.68 / 1.78 dB rms; the take 5.8 c, 0.82 / 1.90 / 2.05)"
            ),
        }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(cfg, indent=1, default=float), encoding="utf-8")
    (out.parent / f"{out.stem}_choice.json").write_text(
        json.dumps(report, indent=1, default=float), encoding="utf-8"
    )
    print(f"wrote {out}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="d1")
    ap.add_argument("--notes", type=int, nargs="*", default=list(range(60, 87)))
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--measure", action="store_true")
    ap.add_argument("--choose", action="store_true")
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--level-weight", type=float, default=None, help="LEVEL_WEIGHT for --choose")
    ap.add_argument("--tag", default="", help="appended to the chosen flute's file name")
    ap.add_argument(
        "--keep-main-from",
        type=int,
        default=None,
        metavar="MIDI",
        help="the main flute's cells from this note up",
    )
    ap.add_argument("--strouhal", type=float, default=None, help="jet.JET_NOISE_STROUHAL")
    ap.add_argument("--vibrato", type=float, nargs=2, default=None, metavar=("BREATH", "DRIVE"))
    a = ap.parse_args()
    fl.main_flute().apply_jet()
    if a.measure:
        measure(a.notes, a.name, a.workers)
    if a.choose:
        global LEVEL_WEIGHT
        if a.level_weight is not None:
            LEVEL_WEIGHT = a.level_weight
        out = a.out or OUT / f"flute_{a.name}{a.tag}.json"
        choose_all(
            a.name,
            out,
            a.workers,
            a.notes,
            a.keep_main_from,
            a.strouhal,
            tuple(a.vibrato) if a.vibrato else None,
        )


if __name__ == "__main__":
    main()
