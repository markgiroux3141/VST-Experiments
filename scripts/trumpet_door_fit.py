"""The door lip adopted (docs/fable/TRUMPET_SOFT_LIP_FABLE.md, section 7 from step 3;
docs/TRUMPET_PLAN.md "The door lip adopted"): the fits that make it the trumpet's.

    level   the door's level at Fletcher & Tarnopolsky's point (1 m on axis, dB(A)) against the
            breath, every note, at its tension, the steepening on; with the pitch and the
            steadiness of each cell (which breaths the note holds)
    map     the breath's mapping: velocity 0 / 1 = GC's pianissimo / fortissimo on F&T's Fig. 1
            (each curve's first / last point, data/datasheets/fletcher_tarnopolsky_1999_fig1.csv),
            the level in between along GC's curve at equal steps of log pressure, interpolated
            across GC's notes in log f; the door's breath for that level from ``level``
    slide   the main slide on the played pitch (trumpet.tune_slide's criterion on the door): the
            open notes' pitch at the middle of their steady tension windows, mean zero
    table   the tension per note (lip_soft.table on a finer grid) at the mapping's pp / mf / ff
    write   freeze slide, mapping and table into config/woodwind/trumpet.json (--check: compare)

    uv run --extra fast --extra listen python scripts/trumpet_door_fit.py STEP [STEP ...]

-> reports/woodwind/trumpet/door_fit/<step>.json
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.woodwind import lip_soft as ls  # noqa: E402
from varimu.woodwind import radiation  # noqa: E402
from varimu.woodwind import trumpet as tr  # noqa: E402
from varimu.woodwind import trumpet_lab as lab  # noqa: E402
from varimu.woodwind.brass import BREATH_MAX_PA, FS_SIM, hz  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "trumpet" / ("door_fit" + lab.tag())
FT_CSV = ROOT / "data" / "datasheets" / "fletcher_tarnopolsky_1999_fig1.csv"
WORKERS = 6
LEVEL_OVERS = (0.8, 1.0, 1.2, 1.4, 1.7, 2.0, 2.5, 3.2, 4.0, 5.0, 6.3, 8.0)  # x 7 Pa/Hz x f
FT_POINT = radiation.Radiation(point="ft_1m")
VELS = tuple(round(0.05 * k, 2) for k in range(21))


def save(name: str, obj) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.json").write_text(json.dumps(obj, indent=1, default=float), encoding="utf-8")


def load(name: str):
    return json.loads((OUT / f"{name}.json").read_text(encoding="utf-8"))


def a_weighted_db(x: np.ndarray, fs: float) -> float:
    """dB(A) re 20 uPa of a stretch (IEC 61672's A curve, +2.0 dB at 1 kHz normalized)."""
    sp = np.fft.rfft(x * np.hanning(x.size))
    f2 = np.maximum(np.fft.rfftfreq(x.size, 1 / fs), 1.0) ** 2
    ra = (
        12194.0**2
        * f2**2
        / ((f2 + 20.6**2) * np.sqrt((f2 + 107.7**2) * (f2 + 737.9**2)) * (f2 + 12194.0**2))
    )
    p = np.sum((np.abs(sp) * ra * 10 ** (2.0 / 20)) ** 2) / np.sum(np.hanning(x.size) ** 2)
    return float(10 * np.log10(2 * p / x.size / 20e-6**2))


# --- level --------------------------------------------------------------------------------


def _level(args):
    m, ratio, over, geo = args
    pa = min(over * 7.0 * hz(m), BREATH_MAX_PA)
    h = ls.held(lab.LIP, m, ratio, pa / (7.0 * hz(m)), seconds=1.5, nl=1.0, rad=FT_POINT,
                keep=True, bands=False, geo=geo)  # fmt: skip
    out = h.pop("out")
    x = out["radiated"][int(0.6 * FS_SIM) :]
    row = {"over": round(pa / (7.0 * hz(m)), 3), "pa": round(pa), **h}
    row["dba"] = round(a_weighted_db(x, FS_SIM), 2) if np.all(np.isfinite(x)) else None
    row["steady"] = ls.steady(h, tune_c=40.0)
    return m, over, row


def step_level(tab: dict, geo=None, name: str = "level") -> dict:
    geo = geo or lab.GEO
    jobs = [(m, tab[m]["ratio"], o, geo) for m in tr.NOTES if tab[m]["ratio"] for o in LEVEL_OVERS]
    with ProcessPoolExecutor(WORKERS) as ex:
        rows = list(ex.map(_level, jobs, chunksize=1))
    res: dict = {}
    for m, o, r in rows:
        res.setdefault(str(m), {})[str(o)] = r
    for m in tr.NOTES:
        cells = res.get(str(m))
        if not cells:
            continue
        txt = " ".join(
            "  ." if not c.get("speaks") else f"{c['dba']:5.1f}{'' if c['steady'] else '*'}"
            for c in (cells[str(o)] for o in LEVEL_OVERS)
        )
        cts = " ".join(
            "  ." if not c.get("speaks") else f"{c['cents']:+4.0f}"
            for c in (cells[str(o)] for o in LEVEL_OVERS)
        )
        print(f"  {m} r{tab[m]['ratio']}: dB(A) {txt} | c {cts}", flush=True)
    save(name, {"overs": LEVEL_OVERS, "notes": res})
    return res


# --- map ----------------------------------------------------------------------------------


def ft_curves() -> dict[float, list[tuple[float, float]]]:
    """F&T's Fig. 1: per note frequency, (pressure Pa, dB(A)) by pressure, made monotone."""
    by: dict[float, list] = {}
    with FT_CSV.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            by.setdefault(float(r["f_hz"]), []).append((float(r["p_pa"]), float(r["spl_dba"])))
    for f, pts in by.items():
        pts.sort()
        best = -1e9
        mono = []
        for p, lv in pts:
            best = max(best, lv)
            mono.append((p, best))
        by[f] = mono
    return dict(sorted(by.items()))


def ft_level(f: float, vel: float) -> float:
    """GC's level at velocity ``vel`` on a note of frequency f: on each of his notes his
    pianissimo's level (the curve's first point) plus ``vel`` of his range to his fortissimo (its
    last), even in level, as a keyboard's velocity is in dB; across notes linear in log f
    (clamped at his lowest and highest notes). (Equal steps of log pressure along his curve put
    mf 18-24 dB over pp, his curves rising steeply above threshold; Iowa's trumpeter's mf is
    8.7 dB over pp: trumpet_lab.DYNAMICS.)"""
    cur = ft_curves()
    fs = np.array(list(cur))
    lv = [pts[0][1] + vel * (pts[-1][1] - pts[0][1]) for pts in cur.values()]
    return float(np.interp(math.log(f), np.log(fs), lv))


def door_curve(cells: dict) -> tuple[np.ndarray, np.ndarray]:
    """(over, dB(A)) of the steady cells, monotone (each level the highest so far, so a breath is
    found for every level up to the door's loudest steady one)."""
    pts = sorted((c["over"], c["dba"]) for c in cells.values() if c.get("speaks") and c["steady"])
    keep = []
    for o, d in pts:  # strictly rising (0.1 dB), so a level has one breath
        if not keep or d > keep[-1][1] + 0.1:
            keep.append((o, d))
    return np.array([o for o, _ in keep]), np.array([d for _, d in keep])


def step_map(level: dict | None = None) -> dict:
    level = level or load("level")["notes"]
    res = {}
    for m in tr.NOTES:
        cells = level.get(str(m))
        if not cells:
            continue
        over, db = door_curve(cells)
        targets = [ft_level(hz(m), v) for v in VELS]
        overs = []
        for t in targets:
            if t <= db[0]:  # quieter than the door's softest steady cell: that cell (the door
                o = over[0]  # plays no softer steadily; under ~1.0x the top doubles its period)
            elif t >= db[-1]:
                o = over[-1]
            else:
                o = float(np.exp(np.interp(t, db, np.log(over))))
            overs.append(round(o, 4))
        res[str(m)] = {
            "target_dba": [round(t, 1) for t in targets],
            "over": overs,
            "reached": bool(targets[-1] <= db[-1] + 0.5),
            "door_max_dba": round(float(db[-1]), 1),
            "ft_range_db": round(targets[-1] - targets[0], 1),
        }
        mf = lab.DYNAMICS["mf"]
        t_mf, o_mf = np.interp(mf, VELS, targets), np.interp(mf, VELS, overs)
        print(f"  {m}: pp {targets[0]:.1f} dB(A) {overs[0]:.2f}x | mf {t_mf:.1f} {o_mf:.2f}x"
              f" | ff {targets[-1]:.1f} {overs[-1]:.2f}x "
              f"(door's loudest steady {db[-1]:.1f})", flush=True)  # fmt: skip
    save("map", {"vels": VELS, "notes": res})
    return res


# --- the tension per note, the slide -------------------------------------------------------

RYS = tuple(round(0.95 + 0.025 * k, 4) for k in range(17))  # 0.95 .. 1.35 (lip_soft's from 1.0)
FINE = 0.00625  # the fine pass's step around the coarse pick (a quarter of the coarse step)
TABLE_VELS = (0.0, lab.DYNAMICS["mf"], 1.0)  # pp, mf, ff: one tension holds all three
# the bore as the pieces play it: the steepening (on the linear bore the mf pitch reads 3-10 c
# sharper, the level step against Fable's table)
NL = 1.0


def overs_of(mp: dict, m: int) -> tuple[float, ...]:
    """The door's breath (x 7 Pa/Hz x f) at TABLE_VELS on note m, from the map."""
    row = mp[str(m)]
    return tuple(float(np.interp(v, VELS, row["over"])) for v in TABLE_VELS)


def _cell(args):
    m, ry, overs, geo, nl = args
    return m, ry, [ls.held(lab.LIP, m, ry, o, seconds=1.0, bands=False, geo=geo, nl=nl)
                   for o in overs]  # fmt: skip


def cells(notes, rys_of, mp: dict, geo, nl: float = NL) -> dict:
    jobs = [(m, ry, overs_of(mp, m), geo, nl) for m in notes for ry in rys_of(m)]
    with ProcessPoolExecutor(WORKERS) as ex:
        rows = list(ex.map(_cell, jobs, chunksize=2))
    out: dict = {}
    for m, ry, r in rows:
        out.setdefault(m, {})[ry] = r
    return out


def ok(r: list[dict]) -> bool:
    return all(ls.steady(x) for x in r)


def windows(by: dict[float, list[dict]]) -> list[tuple[float, float]]:
    """The runs of consecutive coarse ratios steady at every breath: (first, last)."""
    out, start, prev = [], None, None
    for ry in sorted(by):
        if ok(by[ry]):
            start = ry if start is None else start
            prev = ry
        elif start is not None:
            out.append((start, prev))
            start = None
    if start is not None:
        out.append((start, prev))
    return out


def window_pitch(by: dict[float, list[dict]]) -> tuple[float, float] | None:
    """The middle of the longest steady window and the mf pitch there (interpolated)."""
    ws = windows(by)
    if not ws:
        return None
    a, b = max(ws, key=lambda w: w[1] - w[0])
    mid = 0.5 * (a + b)
    rs = [ry for ry in sorted(by) if a <= ry <= b]
    c = [by[ry][1]["cents"] for ry in rs]
    return mid, float(np.interp(mid, rs, c))


def step_slide(mp: dict) -> float:
    """The slide (re GEO_2D's) at which the open notes' mf pitch at the middle of their steady
    windows averages zero: the secant method, as trumpet.tune_slide."""
    opens = [lab.written(w) for w in tr.OPEN_NOTES]
    hist = []

    def err(move: float) -> float:
        geo = replace(lab.GEO_2D, slide_m=lab.GEO_2D.slide_m + move)
        by = cells(opens, lambda _m: RYS, mp, geo)
        got = {m: window_pitch(by[m]) for m in opens}
        c = [g[1] for g in got.values() if g]
        e = float(np.mean(c)) if c else float("nan")
        notes = {
            str(m): None if g is None else {"mid_ratio": round(g[0], 4), "cents": round(g[1], 1)}
            for m, g in got.items()
        }
        hist.append({"move_mm": round(move * 1e3, 3), "mean_cents": round(e, 2), "notes": notes})
        print(f"  slide move {move * 1e3:+.2f} mm: mean {e:+.1f} c, {notes}", flush=True)
        return e

    start = lab.VARIANTS[lab.VARIANT][1] if lab.VARIANT else lab.SLIDE_DOOR_M
    xa, xb = start, start - 2e-3
    fa = err(xa)
    for _ in range(5):
        fb = err(xb)
        if abs(fb) < 1.0 or fb == fa:
            break
        step = max(-6e-3, min(6e-3, -fb * (xb - xa) / (fb - fa)))
        xa, xb, fa = xb, xb + step, fb
    save("slide", {"slide_move_m": xb, "history": hist})
    return xb


def soft_ok(r: list[dict]) -> bool:
    """Steady at pp and mf (the breaths a lyrical line lives at)."""
    return all(ls.steady(x) for x in r[:2])


FF_MISS_C = 15.0  # the cost of a tension whose ff isn't steady (its ff then stops lower: map)
# The margin a tension keeps from the nearest coarse cell not steady at pp and mf (cents of the
# opening's resonance), each cent short of it costing a cent of pitch: the player moves the lips
# about the table's tension (trumpet_player.Habits: an intonation draw per note, sd 50 c, a 30 c
# wander, the attack 30 c low), so a tension at the edge of its window doubles in a line where
# its tongued cells from silence were steady (concert C4 at 1.0375, 64 c from a doubled cell:
# 4 of 17 notes in Jesu soft; docs/TRUMPET_PLAN.md TP5 "The third slide"). 1.5 x the draw's sd
# (design: calibrated).
MARGIN_C = 75.0


def margin_c(ry: float, by: dict[float, list[dict]]) -> float:
    """Cents from ``ry`` to the nearest coarse cell of ``by`` not steady at pp and mf."""
    bad = [x for x in by if not soft_ok(by[x])]
    return min((abs(1200 * math.log2(ry / x)) for x in bad), default=1e9)


def step_table(mp: dict, geo=None, notes=None) -> dict:
    """Per note the tension, lip_soft.table's rule on the coarse grid: steady at pp and mf,
    closest to pitch at mf and half that weight at pp, ff steady too or FF_MISS_C more, MARGIN_C
    from an unsteady cell or the shortfall more, its coarse
    neighbours steady at pp and mf (``secure``) or 30 more; then a fine pass at FINE steps out to
    the coarse neighbours, kept only inside a steady run. ``notes``: refit these only, the rest
    kept from the last table."""
    geo = geo or lab.GEO
    notes = tuple(notes or tr.NOTES)
    coarse = cells(notes, lambda _m: RYS, mp, geo)

    def cost(r, secure, ry, by):
        return (abs(r[1]["cents"]) + 0.5 * abs(r[0]["cents"]) + (0.0 if secure else 30.0)
                + (0.0 if ls.steady(r[2]) else FF_MISS_C)
                + max(0.0, MARGIN_C - margin_c(ry, by)))  # fmt: skip

    pick = {}
    for m in notes:
        by = coarse[m]
        rs = sorted(by)
        best = None
        for k, ry in enumerate(rs):
            if not soft_ok(by[ry]):
                continue
            secure = 0 < k < len(rs) - 1 and soft_ok(by[rs[k - 1]]) and soft_ok(by[rs[k + 1]])
            c = cost(by[ry], secure, ry, by)
            if best is None or c < best[0]:
                best = (c, ry, secure)
        pick[m] = best

    def fine_rys(m):
        if pick[m] is None:
            return ()
        ry = pick[m][1]
        return tuple(round(ry + FINE * j, 5) for j in (-3, -2, -1, 1, 2, 3))

    fine = cells(notes, fine_rys, mp, geo)
    try:
        old = load("table")
    except FileNotFoundError:
        old = {"notes": {}, "coarse": {}}
    res = dict(old["notes"])
    for m in notes:
        if pick[m] is None:
            res[str(m)] = {"ratio": None}
            print(f"  {m}: none", flush=True)
            continue
        _c, ry0, secure = pick[m]
        by = {**coarse[m], **fine.get(m, {})}
        rs = sorted(by)
        cands = []
        for ry in rs:
            if not soft_ok(by[ry]) or abs(ry - ry0) > 0.025 + 1e-9:
                continue
            lo = [x for x in rs if x < ry]
            hi = [x for x in rs if x > ry]
            inside = bool(lo and hi and soft_ok(by[lo[-1]]) and soft_ok(by[hi[0]]))
            if inside or ry == ry0:
                cands.append((cost(by[ry], secure, ry, by), ry))
        _c, ry = min(cands)
        r = by[ry]
        res[str(m)] = {"ratio": ry, "cents_pp": r[0]["cents"], "cents": r[1]["cents"],
                       "cents_ff": r[2]["cents"], "ff_steady": ls.steady(r[2]),
                       "secure": secure, "coarse": ry0,
                       "overs": [round(o, 3) for o in overs_of(mp, m)]}  # fmt: skip
        print(f"  {tr.name_of(m + 2):4s} {m}: {res[str(m)]}", flush=True)
    c = [v["cents"] for v in res.values() if v.get("ratio")]
    print(f"  mf pitch rms {np.sqrt(np.mean(np.square(c))):.1f} c, mean {np.mean(c):+.1f}, "
          f"worst {max(c, key=abs):+.1f}; notes {len(c)} of {len(res)}")  # fmt: skip
    coarse_cells = dict(old.get("coarse", {}))
    for m in coarse:
        coarse_cells[str(m)] = {
            str(ry): [[x.get("cents"), x.get("cyc_sd_db"), x.get("alt_db")] for x in r]
            for ry, r in coarse[m].items()
        }
    save("table", {"notes": dict(sorted(res.items(), key=lambda kv: int(kv[0]))),
                   "coarse": coarse_cells})  # fmt: skip
    return res


def step_write(check: bool) -> None:
    mp = load("map")
    lv = load("level")["notes"]
    tab = load("table")["notes"]
    breath = {}
    for m, row in mp["notes"].items():
        over, db = door_curve(lv[m])
        breath[m] = {"vels": mp["vels"], "target_dba": row["target_dba"],
                     "door_over": [round(float(x), 4) for x in over],
                     "door_dba": [round(float(x), 2) for x in db]}  # fmt: skip
    cfg = {
        "about": "the trumpet's tables on the door lip (scripts/trumpet_door_fit.py; "
        "docs/TRUMPET_PLAN.md, The door lip adopted)",
        "lip": asdict(lab.LIP),
        "slide_m": lab.GEO.slide_m,
        "kick_m": getattr(lab.GEO, "kick_m", 0.0),  # the third slide's kick (trumpet_lab.Kicked)
        "table": {m: {k: v for k, v in r.items() if k != "overs"} for m, r in tab.items()},
        "breath": breath,
    }
    txt = json.dumps(cfg, indent=1)
    if check:
        same = lab.CONFIG.exists() and lab.CONFIG.read_text(encoding="utf-8") == txt
        print("config/woodwind/trumpet.json", "is current" if same else "IS STALE")
        raise SystemExit(0 if same else 1)
    lab.CONFIG.parent.mkdir(parents=True, exist_ok=True)
    lab.CONFIG.write_text(txt, encoding="utf-8")
    print(f"-> {lab.CONFIG}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("steps", nargs="+", choices=("level", "map", "slide", "table", "write"))
    ap.add_argument("--check", action="store_true", help="write: compare instead")
    ap.add_argument("--name", default="level", help="level: the result's name")
    ap.add_argument("--notes", nargs="*", type=int, help="table: refit these concert notes only")
    a = ap.parse_args()
    for step in a.steps:
        print(f"== {step}", flush=True)
        if step == "level":
            radiation.bem(FT_POINT)  # the BEM once, before the workers
            try:
                tab = {int(k): v for k, v in load("table")["notes"].items()}
            except FileNotFoundError:  # the first pass: Fable's table (0.025 steps)
                tab = ls.table(WORKERS, verbose=False)
            step_level(tab, name=a.name)
        elif step == "map":
            step_map()
        elif step == "slide":
            step_slide(load("map")["notes"])
        elif step == "table":
            step_table(load("map")["notes"], notes=a.notes)
        elif step == "write":
            step_write(a.check)


if __name__ == "__main__":
    main()
