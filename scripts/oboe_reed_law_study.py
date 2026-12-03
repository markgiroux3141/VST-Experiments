"""The oboe redesigned for one reed law (docs/fable/HANDOFF_REEDS_ADOPT.md step 3, Fable's plan;
docs/WOODWIND_PLAN.md "The reed law").

The main oboe plays every note on an embouchure cell of its own (where the lips sit, how hard
they press, how much lip covers the reed), found where the note speaks; the low notes' cells are
lightly damped reeds that start a mode near 4 x the note and land late or on the octave
(docs/fable/REEDS_FINDINGS.md R1). Fable's plan: one reed law for every note (a reed whose
resonance sits over the bore's cutoff with the lips' damping, Q ~1.4, the reed opening over 2 ms
after the tongue), the tube redesigned for it (the reed pulls less, so the notes move sharp), the
bell notes' second resonance aimed a little over 2 x the first with the reed on (~2.015: under
2.00 the octave wins re-attacks, over ~2.02 the held note warbles), and every candidate judged
on attacks and on a held note's periodicity at four dynamics and several seeds.

    uv run --extra fast --extra listen python scripts/oboe_reed_law_study.py survey --name NAME
        [--tube main | du:I=DV,... | cand:NAME] [--seeds 1 2] [--notes ...]
    uv run --extra fast --extra listen python scripts/oboe_reed_law_study.py converge --name NAME
        [--iters 6] [--harm2 25]
        -> reports/woodwind/oboe/reed_law/<NAME>.json (a survey) / <NAME>_config.json (a candidate
           in config/woodwind/oboe.json's form: play it with VARIMU_OBOE=<path>)

A cell: the note tongued three times (0.3 s apart, 0.255 s long) and a fourth held 1 s, at one
velocity and seed; each attack measured as the phrase bench does (``fable.reeds.settle``: ok =
settled within 50 ms in the note's own regime), the held note's pitch and off-harmonic energy over
its last 0.55 s (periodic under -10 dB, ``oboe.PERIODIC_DB``; in its register within 100 c).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.woodwind import air  # noqa: E402
from varimu.woodwind import double_reed as dr  # noqa: E402
from varimu.woodwind import oboe as ob  # noqa: E402
from varimu.woodwind import oboe_design as od  # noqa: E402
from varimu.woodwind.fable import reeds as fr  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "oboe" / "reed_law"
# Fable's best cell (REEDS_FINDINGS.md "After the user's listening"; fable_oboe_lowgrid.py's t8):
# 2.8 kHz, Q 1.4, 11.5 kPa, the closure's smoothing 0.1 x S0, the reed opening over 2 ms.
LAW = {"reed_hz": 2800.0, "damping_s": 12566.0, "p_m_pa": 11500.0, "smooth": 0.1, "open_s": 0.002}
VELS = {"pp": 0.0, "mp": 1 / 3, "mf": 2 / 3, "f": 1.0}
STARTS = (0.15, 0.45, 0.75)
LENGTH = 0.255
HOLD_S = 1.0
BELL_NOTES = ("A#3", "B3", "C4", "C#4", "D4")  # the second resonance's target applies here
# Left out of the fit's second-resonance term: near 2 kHz the resonance near 2 f comes and goes
# (A5's made the fit's Jacobian ~8500 per unit and least squares stopped at its first step).
H2_OFF = ("A5", "A#5", "B5", "C6")


def config() -> dict:
    return json.loads(od.MAIN_CONFIG.read_text(encoding="utf-8"))


def pm_map(grid: str | None) -> dict[int, float]:
    """Per note the lips' beating pressure from a ``pm-grid`` run: the pressure with the most
    attacks ok plus 3 x held notes ok over its dynamics (ties: nearest LAW's), 10 kPa where
    nothing worked. Empty: LAW's for every note."""
    if not grid:
        return {}
    rows = json.loads((OUT / f"{grid}.json").read_text(encoding="utf-8"))["rows"]
    out = {}
    for m in sorted({r["midi"] for r in rows}):
        score = {}
        for pm in PM_GRID:
            rs = [r for r in rows if r["midi"] == m and r["pm"] == pm]
            score[pm] = sum(a.get("result") == "ok" for r in rs for a in r["attacks"]) + 3 * sum(
                held_ok(r) for r in rs
            )
        top = max(score.values())
        out[m] = (
            10000.0
            if top == 0
            else min(
                (pm for pm in PM_GRID if score[pm] == top), key=lambda x: abs(x - LAW["p_m_pa"])
            )
        )
    return out


def cells_from(grids: list[str]) -> dict[int, tuple[float, float, float]]:
    """Per note the best (reed Hz, damping 1/s, lips' pressure Pa) over several ``pm-grid`` runs
    (each its own reed): the share of attacks ok plus 3 x the share of held notes ok, ties to
    the first grid and the pressure nearest LAW's."""
    best: dict[int, tuple[float, tuple]] = {}
    for gname in grids:
        d = json.loads((OUT / f"{gname}.json").read_text(encoding="utf-8"))
        lw = d["law"]
        for m in sorted({r["midi"] for r in d["rows"]}):
            for pm in sorted(PM_GRID, key=lambda x: abs(x - LAW["p_m_pa"])):
                rs = [r for r in d["rows"] if r["midi"] == m and r["pm"] == pm]
                if not rs:
                    continue
                na = sum(len(r["attacks"]) for r in rs)
                sc = sum(a.get("result") == "ok" for r in rs for a in r["attacks"]) / na + 3 * (
                    sum(held_ok(r) for r in rs) / len(rs)
                )
                if m not in best or sc > best[m][0] + 1e-9:
                    best[m] = (sc, (lw["reed_hz"], lw["damping_s"], pm))
    return {m: v[1] for m, v in best.items()}


def law(geo: od.Oboe, pms: dict) -> od.Oboe:
    """The reed law on a tube; ``pms`` per note: the lips' pressure (Pa), or (reed Hz, damping
    1/s, pressure) for a note on another reed (``cells_from``)."""
    g = od.reed_law(geo, **LAW)
    cell = {m: (v if isinstance(v, tuple) else (None, None, v)) for m, v in pms.items()}
    slots = tuple(
        (m, cell[m][0] or f, cell[m][2]) if m in cell else (m, f, pm) for m, f, pm in g.slots
    )
    lips = tuple((m, cell[m][1] or dmp, sm) if m in cell else (m, dmp, sm) for m, dmp, sm in g.lips)
    return od.replace(g, slots=slots, lips=lips)


def tube(spec: str, pms: dict[int, float] | None = None) -> od.Oboe:
    """The reed law on a tube: "main", "du:I=DV,I=DV" (the main tube's design variables moved)
    or "cand:NAME" (a converged candidate's config)."""
    base = od.main_oboe()
    if spec == "own":  # the main oboe as it is: its own cells, lips and tongue
        return base
    if spec.startswith("cand:"):
        d = json.loads((OUT / f"{spec[5:]}_config.json").read_text(encoding="utf-8"))
        cfg = od.main_oboe_from(d)  # the candidate's tube and per-note pressures, LAW's reed
        dmp = {m: x for m, x, _s in cfg.lips}
        own = {m: (f, dmp[m], pm) for m, f, pm in cfg.slots}
        g = law(od.from_vector(np.asarray(d["tube"]["u"], float), base), own | (pms or {}))
        return od.replace(g, pp_slots=cfg.pp_slots, ff_slots=cfg.ff_slots)
    u = np.asarray(config()["tube"]["u"], float)
    if spec.startswith("du:"):
        for item in spec[3:].split(","):
            i, dv = item.split("=")
            u[int(i)] = min(max(u[int(i)] + float(dv), -1.0), 1.0)
    return law(od.from_vector(u, base), pms or {})


def cell(job) -> dict:
    geo, m, vel, seed = job
    ev = []
    for t0 in STARTS:
        ev += [dr.Event(t0, m, True, vel), dr.Event(t0 + LENGTH, m, False)]
    t_hold = STARTS[-1] + 0.45
    ev += [dr.Event(t_hold, m, True, vel), dr.Event(t_hold + HOLD_S, m, False)]
    seconds = t_hold + HOLD_S + 0.2
    out = od.simulate(geo, od.perform(geo, ev, seconds, seed=seed))
    fs2 = air.FS_SIM // 2
    mp = signal.resample_poly(out["mouthpiece"], 1, 2)
    attacks = [fr.settle(mp, fs2, m, t0, t0 + LENGTH) for t0 in STARTS]
    f_et = air.hz(m)
    seg = out["mouthpiece"][
        int((t_hold + 0.35) * air.FS_SIM) : int((t_hold + HOLD_S - 0.1) * air.FS_SIM)
    ]
    f_h = air.pitch_hz(seg, air.FS_SIM, f_et)
    held = None
    if math.isfinite(f_h):
        held = {
            "cents": round(1200 * math.log2(f_h / f_et), 1),
            "off_db": round(float(ob.off_harmonic_db(seg, f_h)), 1),
        }
    rad = out["radiated"][
        int((t_hold + 0.35) * air.FS_SIM) : int((t_hold + HOLD_S - 0.1) * air.FS_SIM)
    ]
    spl = 20 * math.log10(max(float(np.sqrt(np.mean(rad**2))), 1e-9) / 2e-5)
    return {"note": ob.name_of(m), "midi": m, "vel": vel, "seed": seed, "attacks": attacks,
            "held": held, "held_spl_db": round(spl, 2)}  # fmt: skip


def held_ok(r: dict) -> bool:
    h = r["held"]
    return h is not None and h["off_db"] <= ob.PERIODIC_DB and abs(h["cents"]) <= 100


def summarize(rows: list[dict]) -> dict:
    att = [a for r in rows for a in r["attacks"]]
    out = {
        "attacks_ok": sum(a.get("result") == "ok" for a in att),
        "attacks_wrong": sum(a.get("result") in ("wrong", "silent") for a in att),
        "attacks": len(att),
        "held_ok": sum(held_ok(r) for r in rows),
        "held": len(rows),
        "held_fail": sorted(
            f"{r['note']}@{r['vel']:.2f}s{r['seed']}" for r in rows if not held_ok(r)
        ),
    }
    by = {}
    for r in rows:
        by.setdefault(r["note"], []).append(r)
    notes = {}
    for n, rs in by.items():
        cs = [r["held"]["cents"] for r in rs if held_ok(r)]
        mf = [r["held"]["cents"] for r in rs if held_ok(r) and abs(r["vel"] - VELS["mf"]) < 1e-6]
        lv = {d: [r["held_spl_db"] for r in rs if abs(r["vel"] - v) < 1e-6 and held_ok(r)]
              for d, v in VELS.items()}  # fmt: skip
        notes[n] = {
            "attacks_ok": sum(a.get("result") == "ok" for r in rs for a in r["attacks"]),
            "attacks": sum(len(r["attacks"]) for r in rs),
            "held_ok": sum(held_ok(r) for r in rs),
            "held": len(rs),
            "cents_mf": round(float(np.mean(mf)), 1) if mf else None,
            "cents_all": round(float(np.mean(cs)), 1) if cs else None,
            "f_minus_pp_db": round(float(np.mean(lv["f"]) - np.mean(lv["pp"])), 1)
            if lv["f"] and lv["pp"] else None,
        }  # fmt: skip
    out["notes"] = notes
    mf = [v["cents_mf"] for v in notes.values() if v["cents_mf"] is not None]
    out["rms_c_mf"] = round(float(np.sqrt(np.mean(np.square(mf)))), 1) if mf else None
    return out


def print_summary(name: str, s: dict) -> None:
    print(f"{name}: attacks {s['attacks_ok']}/{s['attacks']} ok, {s['attacks_wrong']} wrong; held "
          f"{s['held_ok']}/{s['held']}; mf rms {s['rms_c_mf']} c")  # fmt: skip
    for n, v in s["notes"].items():
        print(f"  {n:4s} attacks {v['attacks_ok']:2d}/{v['attacks']} held {v['held_ok']}/{v['held']} "
              f"mf {v['cents_mf']!s:>6} c  f-pp {v['f_minus_pp_db']!s:>5} dB")  # fmt: skip
    print("  held failing:", " ".join(s["held_fail"]))


PM_GRID = (6000.0, 8000.0, 10000.0, 11500.0, 13000.0, 15000.0, 18000.0, 22000.0)


def _with_pm(geo: od.Oboe, pm: float) -> od.Oboe:
    return od.replace(geo, slots=tuple((m, f, pm) for m, f, _ in geo.slots))


def _pm_cell(job) -> dict:
    geo, m, vel, seed, pm = job
    return cell((_with_pm(geo, pm), m, vel, seed)) | {"pm": pm}


def run_pm_grid(name: str, spec: str, seeds: list[int], notes: list[str] | None) -> None:
    """The lips' beating pressure per note and dynamic on the reed law: every note at every
    PM_GRID pressure and velocity (the reed's resonance, damping and opening fixed: LAW's, on
    every note, whatever reed a candidate gave it)."""
    geo = tube(spec)
    geo = od.replace(
        geo,
        slots=tuple((m, LAW["reed_hz"], pm) for m, _f, pm in geo.slots),
        lips=tuple((m, LAW["damping_s"], sm) for m, _d, sm in geo.lips),
        pp_slots=(),  # every dynamic on the gridded pressure (a candidate's pp / f cells off)
        ff_slots=(),
    )
    ms = [ob.midi_of(n) for n in notes] if notes else list(ob.NOTES) + [m for m, _ in geo.extra]
    jobs = [(geo, m, v, s, pm) for m in ms for v in VELS.values() for s in seeds for pm in PM_GRID]
    with Pool(12) as pool:
        rows = pool.map(_pm_cell, jobs, chunksize=2)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.json").write_text(
        json.dumps({"tube": spec, "law": dict(LAW), "rows": rows}, indent=1), encoding="utf-8"
    )
    for m in ms:
        line = []
        for pm in PM_GRID:
            rs = [r for r in rows if r["midi"] == m and r["pm"] == pm]
            ok = sum(a.get("result") == "ok" for r in rs for a in r["attacks"])
            hk = sum(held_ok(r) for r in rs)
            line.append(f"{pm / 1e3:4.1f}k {ok:2d}/{hk}")
        print(f"{ob.name_of(m):4s} " + "  ".join(line))


def run_survey(
    name: str, spec: str, seeds: list[int], notes: list[str] | None, grid: str | None = None
) -> dict:
    geo = tube(spec, cells_from(grid.split(",")) if grid and "," in grid else pm_map(grid))
    ms = [ob.midi_of(n) for n in notes] if notes else list(ob.NOTES) + [m for m, _ in geo.extra]
    jobs = [(geo, m, v, s) for m in ms for v in VELS.values() for s in seeds]
    with Pool(12) as pool:
        rows = pool.map(cell, jobs, chunksize=2)
    s = summarize(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.json").write_text(
        json.dumps({"tube": spec, "law": LAW, "summary": s, "rows": rows}, indent=1),
        encoding="utf-8",
    )
    print_summary(name, s)
    return s


def _mf(args):
    geo, m = args
    f, off = od.played(geo, m)
    return (None if not math.isfinite(f) else od.cents(f, air.hz(m))), off


def write_config(name: str, geo: od.Oboe, u: np.ndarray, targets: dict, log: list) -> Path:
    """The candidate in config/woodwind/oboe.json's form (main_oboe reads it via $VARIMU_OBOE)."""
    d = config()
    nm = ob.name_of
    d["name"] = f"reed_law_{name}"
    d["candidate"] = name
    d["source"] = ("design: optimized (scripts/oboe_reed_law_study.py converge, 2026-12-03) from the "
                   "main oboe's tube for one reed law (docs/WOODWIND_PLAN.md \"The reed law\")")  # fmt: skip
    d["frozen"] = "a candidate, not the main oboe"
    d["tube"] = {"u": [float(x) for x in u], "targets_c": {str(k): round(v, 2) for k, v in targets.items()},
                 "source": d["tube"]["source"]}  # fmt: skip
    d["embouchure"] = {"mf": {nm(m): [f, pm] for m, f, pm in geo.slots},
                       "pp": {nm(m): [f, pm] for m, f, pm in geo.pp_slots},
                       "source": f"the reed law {LAW}"}  # fmt: skip
    d["lips"] = {"per_note": {nm(m): [dmp, sm] for m, dmp, sm in geo.lips}, "own_lips": [],
                 "source": f"the reed law {LAW}"}  # fmt: skip
    d["ff"] = {"slots": {nm(m): [f, pm] for m, f, pm in geo.ff_slots}} if geo.ff_slots else {}
    d["soft"] = {}
    d["tongue_open_s"] = LAW["open_s"]
    d["law"] = dict(LAW)
    d["iterations"] = log
    path = OUT / f"{name}_config.json"
    path.write_text(json.dumps(d, indent=1), encoding="utf-8")
    return path


def run_converge(
    name: str, iters: int, harm2: float, start: str, grid: str | None, keep_last: bool = False
) -> None:
    """The tube tuned with the reed law held, as ``oboe_design_study.py --converge`` tunes with
    each note's cell held: per iteration every note at mf, its error moves its target (0.8 x,
    clipped to 40 c), the tube refitted from the last; the bell notes' second resonance aimed at
    ``harm2`` c over 2 f (passive: the reed pulls it ~14 c flat, so +25 c is ~2.015 with the reed
    on). Keeps the iteration with the smallest mf rms (a silent note costs 5 c)."""
    d = config()
    u = np.asarray(d["tube"]["u"], float)
    if start.startswith("du:"):
        for item in start[3:].split(","):
            i, dv = item.split("=")
            u[int(i)] = min(max(u[int(i)] + float(dv), -1.0), 1.0)
    pms = cells_from(grid.split(",")) if grid and "," in grid else pm_map(grid)
    if start.startswith("cand:"):
        u = np.asarray(
            json.loads((OUT / f"{start[5:]}_config.json").read_text())["tube"]["u"], float
        )
    h2 = {ob.midi_of(n): harm2 for n in BELL_NOTES} | {ob.midi_of(n): None for n in H2_OFF}
    base = law(od.main_oboe(), pms)
    geo = law(od.from_vector(u, od.main_oboe()), pms)
    if start.startswith("cand:") and not grid:  # its cells (pp / ff included) on its tube
        geo = tube(start)
        base = od.replace(base, slots=geo.slots, lips=geo.lips, pp_slots=geo.pp_slots,
                          ff_slots=geo.ff_slots)  # fmt: skip
    # The targets: where the start tube's played resonances are (each found near the main
    # oboe's target), so the first fit holds the tube until the played errors move them.
    main_t = {int(k): float(v) for k, v in d["tube"]["targets_c"].items()}
    pas0 = od.passive(geo, main_t)
    targets = {
        m: (pas0[m].played_c if pas0[m].played_c is not None else main_t[m]) for m in ob.NOTES
    }
    log, best = [], None
    t0 = time.perf_counter()
    for it in range(iters + 1):
        if it > 0:
            g, u = od.design(base, targets, u0=u, verbose=False, harm2_c=h2, sub=True)
            geo = g  # the base's reed law, extra chart and opening carried
        res = ob.pmap(_mf, [(geo, m) for m in ob.NOTES], 14)
        cs = {m: c for m, (c, _) in zip(ob.NOTES, res, strict=True)}
        played = [c for c in cs.values() if c is not None]
        rms = float(np.sqrt(np.mean(np.square(played)))) if played else float("nan")
        pas = od.passive(geo, targets)
        rec = {"iter": it, "rms_c_mf": round(rms, 1), "speaks_mf": len(played),
               "sub_3half": {ob.name_of(m): round(pas[m].sub_3half, 2) for m in ob.NOTES
                             if pas[m].sub_3half is not None},
               "cents": {ob.name_of(m): (None if c is None else round(c, 1)) for m, c in cs.items()},
               "harm2_c": {n: round(pas[ob.midi_of(n)].harm2_c or float("nan"), 1) for n in BELL_NOTES},
               "seconds": round(time.perf_counter() - t0)}  # fmt: skip
        log.append(rec)
        print(f"{name} iter {it}: {len(played)}/{len(ob.NOTES)} speak at mf, rms {rms:.1f} c, "
              f"bell h2 {rec['harm2_c']} ({rec['seconds']} s)", flush=True)  # fmt: skip
        score = rms + 5.0 * (len(ob.NOTES) - len(played))
        if best is None or score < best[0] or keep_last:
            best = (score, it, geo, u.copy(), dict(targets))
        # Anchored at the tube's own resonances (where the last fit put them), not at the last
        # targets: a target the tube can't reach would otherwise wind up (2026-12-03: E4's went to
        # +105 c over a passive +18 while the fit stood still).
        for m, c in cs.items():
            if c is not None and pas[m].played_c is not None:
                targets[m] = pas[m].played_c - 0.8 * float(np.clip(c, -40.0, 40.0))
    _, it, geo, u, targets = best
    print(f"{name}: keeping iteration {it}", flush=True)
    path = write_config(name, geo, u, targets, log)
    print(f"wrote {path}")


def run_dyn(name: str, src: str, grids: list[str]) -> None:
    """The reed law's dynamic: each note's pp at the lowest grid pressure under its mf one at
    which it plays at pp (every seed's held note clean, 2 of 3 attacks ok), its f at the highest
    over it that plays at f, on the note's own reed (``Oboe.pp_slots`` / ``ff_slots``: blended
    in under mp and over mf). The lips' pressure is the oboist's dynamic (Fuks & Sundberg 1996:
    the breath hardly changes with it on the oboe)."""
    d = json.loads((OUT / f"{src}_config.json").read_text(encoding="utf-8"))
    geo = tube(f"cand:{src}")
    rows = []
    for g in grids:
        gd = json.loads((OUT / f"{g}.json").read_text(encoding="utf-8"))
        rows += [r | {"reed_hz": gd["law"]["reed_hz"]} for r in gd["rows"]]

    def plays(m, f_r, pm, vel):
        rs = [r for r in rows if r["midi"] == m and r["reed_hz"] == f_r and r["pm"] == pm
              and abs(r["vel"] - vel) < 1e-6]  # fmt: skip
        return bool(rs) and all(
            held_ok(r) and sum(a.get("result") == "ok" for a in r["attacks"]) >= 2 for r in rs
        )

    pp, ff = [], []
    for m, f_r, pm in geo.slots:
        lower = [p for p in PM_GRID if p < pm and plays(m, f_r, p, VELS["pp"])]
        upper = [p for p in PM_GRID if p > pm and plays(m, f_r, p, VELS["f"])]
        if lower:
            pp.append((m, f_r, min(lower)))
        if upper:
            ff.append((m, f_r, max(upper)))
    geo = od.replace(geo, pp_slots=tuple(pp), ff_slots=tuple(ff))
    u = np.asarray(d["tube"]["u"], float)
    targets = {int(k): v for k, v in d["tube"]["targets_c"].items()}
    path = write_config(name, geo, u, targets, d.get("iterations", []))
    print(f"pp cells {len(pp)}, ff cells {len(ff)} -> {path}")
    for m, f_r, pm in geo.slots:
        a = next((x[2] for x in pp if x[0] == m), None)
        b = next((x[2] for x in ff if x[0] == m), None)
        print(f"  {ob.name_of(m):4s} {f_r:.0f} Hz  pp {a}  mf {pm}  f {b}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("what", choices=("survey", "converge", "pm-grid", "dyn"))
    ap.add_argument("--name", required=True)
    ap.add_argument("--tube", default="main")
    ap.add_argument("--seeds", type=int, nargs="*", default=[1, 2])
    ap.add_argument("--notes", nargs="*")
    ap.add_argument("--iters", type=int, default=6)
    ap.add_argument("--harm2", type=float, default=25.0)
    ap.add_argument("--start", default="main", help="converge: main or du:I=DV,...")
    ap.add_argument("--pm-grid", help="survey / converge: lips' pressures per note from this grid")
    ap.add_argument("--keep-last", action="store_true", help="converge: keep the last iteration")
    ap.add_argument("--law", nargs="*", default=[], help="LAW's keys for this run: K=V")
    a = ap.parse_args()
    for kv in a.law:
        k, v = kv.split("=")
        LAW[k] = float(v)
    if a.what == "survey":
        run_survey(a.name, a.tube, a.seeds, a.notes, a.pm_grid)
    elif a.what == "dyn":
        run_dyn(a.name, a.start.removeprefix("cand:"), a.pm_grid.split(","))
    elif a.what == "pm-grid":
        run_pm_grid(a.name, a.tube, a.seeds, a.notes)
    else:
        run_converge(a.name, a.iters, a.harm2, a.start, a.pm_grid, a.keep_last)


if __name__ == "__main__":
    main()
