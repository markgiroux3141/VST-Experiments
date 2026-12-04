"""The trumpet's lips at soft dynamics (docs/fable/TRUMPET_SOFT_LIP_FABLE.md): the trumpet's lip
(``trumpet_lab.LIP``, "now") against the door lip (``lip_soft.DOOR``), each number of the
write-up from one of these steps:

    linear    the small-signal loop per note, tension and breath: thresholds, the frequency born,
              every growing mode (section 2's table)
    measure   the handoff's 4-40 Hz envelope measure against a cycle-synchronous one, on exactly
              periodic tones and on a beating / a steady cell of the trumpet's lip (section 1)
    breath    held notes over the breath with the lips untouched (steepening and bell): pitch,
              level, closure, steadiness, tone
    context   the handoff's soft check: three tongued notes from the player, the middle one down
              2 or 3 dB, per breath
    attack    the Ode's joins at mf and soft: dip, overshoot, flash
    level     the level against the breath at Fletcher & Tarnopolsky's point (1 m on axis,
              dB(A); their Fig. 1), written C4; and the bore's share of the soft notes' top
              (the same cells with the linear bore)
    tone      the held notes' harmonics and bands against Iowa pp / mf
    render    the Air's bars 1-6 at mf and soft, beside URMP's excerpt and the trumpet's lip's

    uv run --extra fast --extra listen python scripts/trumpet_soft_lip.py STEP [STEP ...]

-> reports/woodwind/trumpet/fable_soft/ (<step>.json; the renders' wav files at -20 LUFS).

Since 2026-12-03 the door lip is the trumpet's (``trumpet_lab.LIP``): "door" plays it on the
trumpet's horn and tension table (``trumpet_tension.table``), the breath given in multiples of
7 Pa/Hz x f through the breath map's inverse (``trumpet_lab.dynamic_of``); "now" is the old
two-dimensional lip (``trumpet_lab.LIP_2D`` on ``GEO_2D``), only at a stated ratio ("now@R": its
tables are gone). The write-up's numbers came from the steps as they were then.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.woodwind import lip_soft as ls  # noqa: E402
from varimu.woodwind import lips  # noqa: E402
from varimu.woodwind import trumpet as tr  # noqa: E402
from varimu.woodwind import trumpet_lab as lab  # noqa: E402
from varimu.woodwind import trumpet_player as tp  # noqa: E402
from varimu.woodwind import trumpet_tension as tension  # noqa: E402
from varimu.woodwind.brass import FS_SIM, hz  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "trumpet" / "fable_soft"
CORE = (60, 67, 72)  # concert C4, G4, C5
MORE = (55, 58, 60, 62, 65, 67, 70, 72, 74, 77)  # concert G3 .. F5
BREATHS = (1.0, 1.2, 1.4, 1.7, 2.0, 2.5, 3.2)  # x 7 Pa/Hz x f
SOFT, MP, MF = 1.5, 1.9, 2.5  # the door's soft, mp and mf breath in the player
WORKERS = 6


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


THREE = ("sounds", "steady", "in_tune")


def top_band(tones: dict) -> float:
    """The median 4-8 kHz share (dB re the whole) of held notes (trumpet_pieces_tone.held)."""
    return round(float(np.median([x.bands_db[2] for v in tones.values() for x in v])), 1)


def vel_db_of(m: int, over: float) -> tuple[float, float]:
    """The player's (velocity, dB) for a breath of ``over`` x 7 Pa/Hz x f on note m."""
    return lab.dynamic_of(m, over)


def save(name: str, obj) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.json").write_text(json.dumps(obj, indent=1, default=float), encoding="utf-8")


def geo_of(which: str) -> tr.Geometry:
    """The trumpet's horn for its lip ("now"), the door's (its slide re-tuned) for the door."""
    return lab.GEO_2D if which.startswith("now") else lab.GEO


def lip_and_ratio(which: str, m: int) -> tuple[lips.Lip, float]:
    """The lip and its tension for a concert note: "now" at its mf table's, "door" at its
    table's, "now@R" / "door@R" at the ratio R."""
    name, _, r = which.partition("@")
    lip = lab.LIP_2D if name == "now" else lab.LIP
    if r:
        return lip, float(r)
    if name == "now":
        raise ValueError("the two-dimensional lip's tables are gone: give its ratio (now@R)")
    return lip, tension.table()[m]["ratio"]


# --- linear -------------------------------------------------------------------------------


def step_linear() -> None:
    res = {}
    for which, ratios in (("now", (0.95, 1.05, 1.0875)), ("door", (1.05, 1.1, 1.15))):
        lip = lab.LIP_2D if which == "now" else lab.LIP
        for m in CORE:
            z = ls.impedance(m, geo=geo_of(which))
            pk = ls.peaks(z)
            near = min(pk, key=lambda p: abs(p[0] - hz(m)))
            for r in ratios:
                p, f, other = ls.threshold(lip, r * hz(m), z, hz(m))
                row = {
                    "peak_hz": near[0], "peak_cents": round(ls.cents(near[0], m), 1),
                    "threshold_k": round(p / hz(m), 2),
                    "born_cents": round(ls.cents(f, m), 1) if f == f else None,
                    "other_gain_at_threshold": round(other, 2), "breaths": {},
                }  # fmt: skip
                for over in (1.2, 1.7, 2.5):
                    ms, s = ls.modes(lip, r * hz(m), over * 7 * hz(m), z)
                    row["breaths"][over] = {
                        "a_eq_mm": round(s.a_eq * 1e3, 3), "area_mm2": round(s.area * 1e6, 2),
                        "modes": [
                            {"cents": round(ls.cents(x.f_hz, m)), "gain": round(x.gain, 2),
                             "load": round(x.load, 2), "lip_deg": round(x.lip_deg)}
                            for x in (ms or []) if x.gain > 0.7
                        ],
                    }  # fmt: skip
                res[f"{which} {m} r{r}"] = row
                txt = " | ".join(
                    f"{o}x S {b['area_mm2']} mm2: "
                    + " ".join(f"[{x['cents']:+d}c g{x['gain']} ld{x['load']} {x['lip_deg']:+d}d]"
                               for x in b["modes"])
                    for o, b in row["breaths"].items()
                )  # fmt: skip
                print(f"{which:4s} {m} r{r}: K {row['threshold_k']} born {row['born_cents']} c "
                      f"(peak {row['peak_cents']:+.0f} c) | {txt}", flush=True)  # fmt: skip
    save("linear", res)


# --- the steadiness measures --------------------------------------------------------------


def step_measure() -> None:
    res = {"periodic": {}, "cells": {}}
    t = np.arange(int(1.0 * FS_SIM)) / FS_SIM
    for slope in (-3.0, -6.0, -12.0):  # dB per harmonic
        for f0 in (261.6, 388.0, 392.0, 523.3):
            x = sum(10 ** (slope * (k - 1) / 20) * np.sin(2 * np.pi * k * f0 * t + 0.7 * k * k)
                    for k in range(1, 25))  # fmt: skip
            res["periodic"][f"{slope} dB/harmonic {f0} Hz"] = round(
                ls.envelope_mod_db(x, FS_SIM), 2
            )
    print("exactly periodic tones, the 4-40 Hz envelope measure (dB):", res["periodic"])
    for name, lip, m, r, over in (
        ("now G4 r1.05 1.7x (beats)", lab.LIP_2D, 67, 1.05, 1.7),
        ("now C4 r0.95 2.5x (mf)", lab.LIP_2D, 60, 0.95, 2.5),
        ("now G4 r0.95 2.5x (mf)", lab.LIP_2D, 67, 0.95, 2.5),
        ("door G4 r1.15 1.5x", ls.DOOR, 67, 1.15, 1.5),
        ("door C4 r1.1 2.5x", ls.DOOR, 60, 1.1, 2.5),
    ):
        h = ls.held(lip, m, r, over, seconds=3.0, nl=0.0, keep=True, geo=geo_of(name))
        out = h.pop("out")
        a = int(1.0 * FS_SIM)
        cup = out["mouthpiece"][a:]
        sp = np.abs(np.fft.rfft((cup - cup.mean()) * np.hanning(cup.size)))
        f = np.fft.rfftfreq(cup.size, 1 / FS_SIM)
        k0 = int(np.argmax(sp * (f > 100) * (f < 1500)))
        off = (f > 100) & (f < 1500) & (np.abs(f / f[k0] - np.round(f / f[k0])) * f[k0] > 15)
        k1 = int(np.argmax(sp * off))
        res["cells"][name] = {
            "envelope_4_40_db": h["mod_db"], "cycle_sd_db": h["cyc_sd_db"],
            "cycle_pp_db": h["cyc_pp_db"], "alternate_db": h["alt_db"], "cents": h["cents"],
            "strongest_other_line_hz": round(float(f[k1]), 1),
            "its_level_db": round(float(20 * np.log10(sp[k1] / sp[k0])), 1),
        }  # fmt: skip
        print(f"{name:28s} {res['cells'][name]}", flush=True)
    save("measure", res)


# --- breath -------------------------------------------------------------------------------


def _breath(args):
    which, m, over = args
    lip, r = lip_and_ratio(which, m)
    return which, m, over, ls.held(lip, m, r, over, seconds=2.0, nl=1.0, geo=geo_of(which))


def step_breath(notes) -> None:
    jobs = [("door", m, o) for m in notes for o in BREATHS]
    with ProcessPoolExecutor(WORKERS) as ex:
        rows = list(ex.map(_breath, jobs, chunksize=1))
    res: dict = {}
    for which, m, over, r in rows:
        res.setdefault(which, {}).setdefault(str(m), {})[str(over)] = r
    print("breaths", BREATHS, "(. silent)")
    for which in res:
        for m in notes:
            cells = [res[which][str(m)][str(o)] for o in BREATHS]

            def col(key, fmt, idx=None, cells=cells):
                return " ".join(
                    "   ." if not c["speaks"]
                    else fmt.format(c[key] if idx is None else c[key][idx])
                    for c in cells
                )  # fmt: skip

            closed = " ".join(f"{100 * c.get('closed', 0):4.1f}" for c in cells)
            print(f"{which:4s} {m} r{lip_and_ratio(which, m)[1]}: cents[{col('cents', '{:+4.0f}')}]"
                  f" dB[{col('rad_db', '{:4.0f}')}] 4-8k[{col('bands_db', '{:4.0f}', 2)}]"
                  f" closed%[{closed}]"
                  f" cyc[{col('cyc_sd_db', '{:4.2f}')}] alt[{col('alt_db', '{:4.2f}')}]"
                  f" a[{col('a_max_mm', '{:4.1f}')}]")  # fmt: skip
    save("breath", res)


# --- context ------------------------------------------------------------------------------


def _context(args):
    which, m, over, dip_db = args
    lip, r = lip_and_ratio(which, m)
    v, db = vel_db_of(m, over) if not which.startswith("now") else (0.5, 0.0)
    line = [
        tp.LineNote(m, 0.15, 0.5, False, v, db),
        tp.LineNote(m, 0.85, 0.5, False, v, db + dip_db),
        tp.LineNote(m, 1.55, 0.7, False, v, db),
    ]
    chart = tension.chart({m: {"ratio": r}})
    ctl = tp.controls(line, chart, 2.5, tp.LYRICAL, seed=1)
    horn, net = lab.net_for(geo_of(which))
    out = lips.simulate(horn, ctl, lip, net, nl=1.0, radiation=lab.RAD)
    if not np.all(np.isfinite(out["radiated"])):
        return which, m, over, dip_db, None
    health = tension.note_health(out["radiated"], FS_SIM, [(n.onset_s, m, n.dur_s) for n in line])
    notes = []
    for n, h in zip(line, health, strict=True):
        r_ = ls.measure(out, m, n.onset_s + 0.2 * n.dur_s, n.onset_s + 0.8 * n.dur_s)
        notes.append({**r_, "on_pitch": h["on_pitch"], "level_db": round(h["level"], 1)})
    return which, m, over, dip_db, notes


def context_pass(notes: list[dict] | None, band_max: float) -> dict:
    """The handoff's line, steadiness by cycles: all three on pitch and steady, the last in tune
    within 15 c; with the tone (4-8 kHz at most ``band_max``) and the closure reported apart."""
    if notes is None or not all(n.get("speaks") for n in notes):
        return {"sounds": False, "steady": False, "in_tune": False, "dark": False, "closed": None}
    last = notes[-1]
    lv = [n["level_db"] for n in notes]
    return {
        "sounds": all(n["on_pitch"] >= 0.8 for n in notes) and max(lv) - min(lv) < 10.0,
        "steady": all(
            n["cyc_sd_db"] <= ls.STEADY_SD_DB and n["alt_db"] <= ls.STEADY_ALT_DB for n in notes
        ),  # fmt: skip
        "in_tune": abs(last["cents"]) <= 15.0,
        "dark": last["bands_db"][2] <= band_max,
        "closed": last["closed"],
        "dip_level_db": round(notes[1]["level_db"] - notes[2]["level_db"], 1),
    }


def step_context(notes, now_grid: bool) -> None:
    overs = (1.3, 1.5, 1.7, 2.0, 2.5)
    jobs = [("door", m, o, d) for m in notes for o in overs for d in (-2.0, -3.0)]
    if now_grid:  # the handoff's grid on the old lip, the core notes (its velocity mf)
        jobs += [(f"now@{r}", m, o, -2.0) for m in CORE for r in (1.0, 1.025, 1.05, 1.075)
                 for o in (1.5, 1.7, 1.9, 2.1)]  # fmt: skip
    with ProcessPoolExecutor(WORKERS) as ex:
        rows = list(ex.map(_context, jobs, chunksize=1))
    iowa_pp = lab.iowa("pp")
    res: dict = {}
    for which, m, over, dip, cells in rows:
        target = float(iowa_pp[m].bands_db[2]) + 4.0 if m in iowa_pp else -45.0
        verdict = context_pass(cells, target)
        res.setdefault(which, {}).setdefault(str(m), {})[f"{over}x dip{dip:+.0f}"] = {
            "verdict": verdict, "band_target_db": round(target, 1), "notes": cells,
        }  # fmt: skip
    for which, by in res.items():
        for m, cells in by.items():
            parts = []
            for k, c in cells.items():
                v = c["verdict"]
                code = "".join(
                    ch if v[key] else "-"
                    for ch, key in (
                        ("S", "sounds"),
                        ("s", "steady"),
                        ("t", "in_tune"),
                        ("d", "dark"),
                    )
                )
                extra = ""
                if c["notes"] and v["sounds"]:
                    last = c["notes"][-1]
                    extra = f" {last['cents']:+.0f}c {last['bands_db'][2]:.0f}dB"
                    extra += f" cl{100 * last['closed']:.0f}%"
                parts.append(f"{k}:{code}{extra}")
            print(f"{which:10s} {m}: " + " | ".join(parts), flush=True)
    summary = {}
    for which, by in res.items():
        tot = sum(len(c) for c in by.values())
        summary[which] = {
            "cells": tot,
            **{key: sum(c["verdict"][key] for cells in by.values() for c in cells.values())
               for key in ("sounds", "steady", "in_tune", "dark")},
            "all_four": sum(all(c["verdict"][k] for k in ("sounds", "steady", "in_tune", "dark"))
                            for cells in by.values() for c in cells.values()),
            "sound_steady_in_tune": sum(all(c["verdict"][k] for k in THREE)
                                        for cells in by.values() for c in cells.values()),
        }  # fmt: skip
        print(which, summary[which])
    save("context", {"summary": summary, "cells": res})


# --- attack -------------------------------------------------------------------------------


def _ode(args):
    which, dynamic, one_breath = args
    from varimu.performance import articulation as art
    from varimu.woodwind import study

    ph = _load("trumpet_phrases")
    line = tp.from_phrase(ph.passages()["ode"].notes)
    over = SOFT if dynamic == "soft" else MF
    chart, lip = tension.chart(), lab.LIP
    for n in line:
        n.vel, n.dyn_db = vel_db_of(n.midi, over)
    if one_breath:
        for n in line[1:]:
            n.slurred = True
    ctl = tp.controls(line, chart, tp.seconds_of(line), tp.LYRICAL, seed=1)
    horn, net = lab.net_for(geo_of(which))
    y = lips.simulate(horn, ctl, lip, net, nl=1.0, radiation=lab.RAD)["radiated"]
    return (
        which,
        dynamic,
        one_breath,
        study.to48(y),
        [art.NoteIn(n.onset_s, n.midi, n.dur_s) for n in line],
    )


def step_attack() -> None:
    from varimu.invented import common
    from varimu.performance import articulation as art

    tt = _load("trumpet_pieces_tone")
    jobs = [("door", d, b) for d in ("mf", "soft") for b in (False, True)]
    with ProcessPoolExecutor(WORKERS) as ex:
        rows = list(ex.map(_ode, jobs))
    res = {}
    for which, dynamic, one_breath, y, notes in rows:
        t = tt.transitions(y, common.FS, notes)
        tones = tt.held(y, common.FS, notes)
        meas = art.measure(y, common.FS, notes)
        cents = [r.cents for r in meas if np.isfinite(r.cents)]
        key = f"{which}_{dynamic}_{'breath' if one_breath else 'sealed'}"
        res[key] = {
            **{k: v["median"] for k, v in t.items()},
            "band_4_8k_db": top_band(tones),
            "cents_sd": round(float(np.std(cents)), 1),
            "cents_mean": round(float(np.mean(cents)), 1),
            "rise_ms": art.summary(meas)["rise_ms"],
        }  # fmt: skip
        common.finish("fable_soft", f"ode_{key}", y, root=OUT.parent)
        r = res[key]
        print(f"{key:24s} dip {r['dip_db']:6.1f} overshoot {r['overshoot_db']:5.1f}"
              f" flash {r['flash_db']:5.1f} 4-8k {r['band_4_8k_db']:6.1f}"
              f" cents sd {r['cents_sd']:5.1f} mean {r['cents_mean']:+5.1f}", flush=True)  # fmt: skip  # noqa: E501
    save("attack", res)


# --- level --------------------------------------------------------------------------------

FT_PA = (2000.0, 3300.0, 4900.0, 6600.0)
FT_DBA = (82.0, 92.0, None, 103.0)  # Fletcher & Tarnopolsky 1999, Fig. 1, a low note (read)
LEVEL_LIPS = {
    "now": {},
    "door": {},
    "door, wider and freer": {"swing_open": 1.0, "smooth_m": 0.75e-3},
    "door, swing_open 0.5": {"swing_open": 0.5},
}


def a_weighted_db(x: np.ndarray, fs: float) -> float:
    sp = np.fft.rfft(x * np.hanning(x.size))
    f2 = np.maximum(np.fft.rfftfreq(x.size, 1 / fs), 1.0) ** 2
    ra = (
        12194.0**2
        * f2**2
        / ((f2 + 20.6**2) * np.sqrt((f2 + 107.7**2) * (f2 + 737.9**2)) * (f2 + 12194.0**2))
    )
    p = np.sum((np.abs(sp) * ra * 10 ** (2.0 / 20)) ** 2) / np.sum(np.hanning(x.size) ** 2)
    return float(10 * np.log10(2 * p / x.size / 20e-6**2))


def _level(args):
    from varimu.woodwind import radiation

    name, kw, pa = args
    m = lab.written("C4")
    which = "now" if name == "now" else "door"
    lip, r = lip_and_ratio(which, m)
    h = ls.held(replace(lip, **kw), m, r, pa / (7.0 * hz(m)), seconds=1.5, nl=1.0,
                rad=radiation.Radiation(point="ft_1m"), keep=True, geo=geo_of(which))  # fmt: skip
    x = h.pop("out")["radiated"][int(0.7 * FS_SIM) :]
    return name, pa, {"dba": round(a_weighted_db(x, FS_SIM), 1), "cents": h.get("cents"),
                      "a_max_mm": h.get("a_max_mm"), "steady": ls.steady(h)}  # fmt: skip


def _bore(args):
    m, over, nl = args
    lip, r = lip_and_ratio("door", m)
    h = ls.held(lip, m, r, over, seconds=1.5, nl=nl)
    return m, over, nl, h["bands_db"], h["rad_db"]


def step_level() -> None:
    jobs = [(k, kw, pa) for k, kw in LEVEL_LIPS.items() if k != "now" for pa in FT_PA]
    with ProcessPoolExecutor(WORKERS) as ex:
        rows = list(ex.map(_level, jobs, chunksize=1))
        bore = list(ex.map(_bore, [(m, o, nl) for m in (60, 67, 72, 77) for o in (1.4, 2.0)
                                   for nl in (0.0, 1.0)], chunksize=1))  # fmt: skip
    res = {"ft_pa": FT_PA, "ft_dba": FT_DBA, "lips": {}, "bore": {}}
    print("Fletcher & Tarnopolsky:", dict(zip(FT_PA, FT_DBA, strict=True)))
    for name in LEVEL_LIPS:
        res["lips"][name] = {str(pa): r for k, pa, r in rows if k == name}
        txt = " | ".join(f"{pa / 1e3:.1f} kPa {r['dba']} dB(A) {r['cents']} c a {r['a_max_mm']} mm"
                         for k, pa, r in rows if k == name)  # fmt: skip
        print(f"{name:22s} {txt}", flush=True)
    for m, over, nl, bands, db in bore:
        res["bore"][f"{m} {over}x nl{nl:.0f}"] = {"bands_db": bands, "rad_db": db}
        print(f"door {m} {over}x {'steepening' if nl else 'linear bore'}: {db} dB, bands {bands}")
    save("level", res)


# --- tone ---------------------------------------------------------------------------------


def step_tone() -> None:
    path = OUT / "breath.json"
    if not path.exists():
        raise SystemExit("run the breath step first")
    br = json.loads(path.read_text(encoding="utf-8"))
    iowa = {d: lab.iowa(d) for d in ("pp", "mf", "ff")}
    res = {}
    for which, by in br.items():
        for m, cells in by.items():
            mi = int(m)
            for over, c in cells.items():
                if not c.get("speaks"):
                    continue
                row = {"rad_db": c["rad_db"], "bands_db": c["bands_db"], "h_db": c["rad_h_db"]}
                for d, tones in iowa.items():
                    if mi in tones:
                        h = np.array(c["rad_h_db"][:8]) - tones[mi].harmonics_db[:8]
                        row[f"h1_8_rms_vs_{d}"] = round(float(np.sqrt(np.mean(h * h))), 1)
                        row[f"band_4_8k_minus_{d}"] = round(
                            float(c["bands_db"][2] - tones[mi].bands_db[2]), 1
                        )
                res[f"{which} {m} {over}x"] = row
    for m in sorted({int(k.split()[1]) for k in res}):
        tgt = " ".join(f"Iowa {d}: 4-8k {iowa[d][m].bands_db[2]:.0f}" for d in iowa if m in iowa[d])
        print(f"note {m}  ({tgt})")
        for which in ("now", "door"):
            for over in BREATHS:
                r = res.get(f"{which} {m} {over}x")
                if r is None:
                    continue
                rms = " ".join(f"{d} {r.get(f'h1_8_rms_vs_{d}')}" for d in ("pp", "mf", "ff"))
                print(f"   {which:4s} {over}x {r['rad_db']:5.1f} dB 4-8k {r['bands_db'][2]:6.1f}"
                      f" | h1-8 rms vs {rms} | h {[round(v) for v in r['h_db'][:8]]}")  # fmt: skip
    save("tone", {"cells": res, "iowa": {
        d: {str(m): {"bands_db": t.bands_db.tolist(), "h_db": t.harmonics_db[:10].tolist()}
            for m, t in tones.items()} for d, tones in iowa.items()}})  # fmt: skip


# --- render -------------------------------------------------------------------------------


def _air_phrase(args):
    k, notes, seed, habits = args
    pc = _load("trumpet_pieces")
    t0 = notes[0].onset_s - pc.PRE_S
    local = [
        tp.LineNote(n.midi, n.onset_s - t0, n.dur_s, n.slurred, n.vel, n.dyn_db) for n in notes
    ]
    local[0].slurred = False
    seconds = tp.seconds_of(local, pc.TAIL_S)
    ctl = tp.controls(local, tension.chart(), seconds, habits, seed=1000 * seed + k)
    horn, net = lab.net_for()
    out = lips.simulate(horn, ctl, lab.LIP, net, nl=1.0, radiation=lab.RAD)
    return k, t0, out["radiated"], out["mouthpiece"]


def step_render(seed: int = 1) -> None:
    import shutil

    from varimu.invented import common
    from varimu.performance import analysis, rules
    from varimu.woodwind import study

    pc = _load("trumpet_pieces")
    piece, bars = "air", pc.PIECES["air"][3]
    notes, bar_q = pc.score_notes(piece)
    x_ref, fs_ref, _ann = pc.urmp_audio(piece)
    ref_an = analysis.analyse(pc.aligned(x_ref, fs_ref, notes), bar_q)
    style = rules.style_for(ref_an["s_per_quarter"])
    played = rules.interpret(notes, style, seed)
    habits = tp.LYRICAL
    res = {}
    for dynamic, over in (("mf", MF), ("mp", MP), ("soft", SOFT)):
        line = pc.line_of(played, habits, "mf", "written")
        for n in line:
            v, db = vel_db_of(n.midi, over)
            n.vel, n.dyn_db = v, n.dyn_db + db
        # the phrases up to the first note of the bar after the excerpt
        in_bars = [
            k for k, p in enumerate(played) if p.source is not None and p.source.bar <= bars[1]
        ]
        after = [k for k, p in enumerate(played) if p.source is not None and p.source.bar > bars[1]]
        last_phrase = played[after[0]].phrase if after else played[-1].phrase
        groups: dict[int, list] = {}
        for n, p in zip(line, played, strict=True):
            if p.phrase <= last_phrase:
                groups.setdefault(p.phrase, []).append(n)
        jobs = [(k, groups[k], seed, habits) for k in sorted(groups)]
        end = (
            max(n.onset_s + n.dur_s for g in groups.values() for n in g)
            + pc.HEAD_S
            + pc.TAIL_S
            + 0.5
        )
        x = np.zeros(int(end * FS_SIM) + 1)
        with ProcessPoolExecutor(min(WORKERS, len(jobs))) as ex:
            for _k, t0, y, _cup in ex.map(_air_phrase, jobs):
                i0 = int(round((t0 + pc.HEAD_S) * FS_SIM))
                seg = y[: x.size - i0]
                x[i0 : i0 + seg.size] += seg
        y48 = study.to48(x)
        fs = common.FS
        m0 = line[in_bars[0]].onset_s + pc.HEAD_S
        m1 = (line[after[0]].onset_s if after else line[-1].onset_s + line[-1].dur_s) + pc.HEAD_S
        cut = y48[int(max(m0 - 0.4, 0) * fs) : int((m1 + 0.6) * fs)]
        common.finish("fable_soft", f"air_{dynamic}_door_excerpt", cut, root=OUT.parent)
        # the excerpt's notes measured: health per note, the held notes' tone, the joins
        tt = _load("trumpet_pieces_tone")
        from varimu.performance import articulation as art

        t_cut = pc.HEAD_S - max(m0 - 0.4, 0)
        ex_notes = [art.NoteIn(line[k].onset_s + t_cut, line[k].midi, line[k].dur_s)
                    for k in in_bars]  # fmt: skip
        health = tension.note_health(cut, fs, [(n.onset_s, n.midi, n.dur_s) for n in ex_notes])
        lv = np.array([h["level"] for h in health])
        tones = tt.held(cut, fs, ex_notes)
        meas = art.measure(cut, fs, ex_notes)
        cents = [r.cents for r in meas if np.isfinite(r.cents)]
        res[dynamic] = {
            "notes": len(ex_notes),
            "silent": int(np.sum(lv < np.median(lv) - 20)),
            "not_on_pitch": int(sum(h["on_pitch"] < 0.8 for h in health)),
            "unsteady": int(sum(not h["steady"] for h in health)),
            "cycle_sd_median_db": round(float(np.nanmedian([h["cyc_sd_db"] for h in health])), 3),
            "band_4_8k_db": top_band(tones),
            "cents_sd": round(float(np.std(cents)), 1),
            "cents_mean": round(float(np.mean(cents)), 1),
            **{k: v["median"] for k, v in tt.transitions(cut, fs, ex_notes).items()},
        }  # fmt: skip
        print(dynamic, res[dynamic], flush=True)
    # the references beside them: URMP's excerpt and the trumpet's lip's two takes
    src = ROOT / "reports" / "woodwind" / "trumpet_pieces"
    for name in ("air_urmp_excerpt.wav", "air_excerpt.wav", "air_soft_excerpt.wav"):
        if (src / name).exists():
            to = name.replace("air_excerpt", "air_mf_now_excerpt")
            shutil.copyfile(
                src / name, OUT / to.replace("air_soft_excerpt", "air_soft_now_excerpt")
            )
    save("render", res)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("steps", nargs="+",
                    choices=("linear", "measure", "breath", "context", "attack", "level", "tone",
                             "render"))  # fmt: skip
    ap.add_argument("--notes", choices=("core", "more"), default="more")
    ap.add_argument("--no-now", action="store_true", help="context: skip the trumpet's lip's grid")
    a = ap.parse_args()
    notes = CORE if a.notes == "core" else MORE
    for step in a.steps:
        print(f"== {step}", flush=True)
        if step == "linear":
            step_linear()
        elif step == "measure":
            step_measure()
        elif step == "breath":
            step_breath(notes)
        elif step == "context":
            step_context(notes, not a.no_now)
        elif step == "attack":
            step_attack()
        elif step == "level":
            step_level()
        elif step == "tone":
            step_tone()
        elif step == "render":
            step_render()


if __name__ == "__main__":
    main()
