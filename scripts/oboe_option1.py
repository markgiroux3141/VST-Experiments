"""Option 1 of docs/OBOE_DEPTH_PLAN.md, worked through: the reed more open under the lips per note
(``Oboe.reed_opens``), the pitch pulled back with the lips (or the tube re-fitted), every step
screened the same way before the user listens.

    uv run --extra fast --extra listen python scripts/oboe_option1.py screen --name NAME
        [--config PATH] [--open M2] [--seeds 1 2] [--notes A#3 ...]
        -> reports/woodwind/oboe/option1/<NAME>.json

``screen``: every note of the chart (the third octave included) tongued from silence, held 1 s, at
pp / mp / mf / f / ff and each seed; per take the whole-note audit's faults (``audit.faults``) and
the listener's words on the note's body (``describe``: squeak, octave, warble, in-between); per
note its pitch at mf, its level per dynamic (mf - pp, ff - mf against Iowa's medians 10.8 / 2.5
dB) and its tone against Iowa's at mf and ff (``reference.tone``'s bands, the notes Iowa names
within 60 c).
``--config``: an oboe config in config/woodwind/oboe.json's form (default the main oboe);
``--open``: its reed's rest opening under the lips (m^2; ``Oboe.reed_open_m2``).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.woodwind import air, audit  # noqa: E402
from varimu.woodwind import describe as ds  # noqa: E402
from varimu.woodwind import oboe as ob  # noqa: E402
from varimu.woodwind import oboe_design as od  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "oboe" / "option1"
FS = air.FS_SIM
DYN = {"pp": 0.0, "mp": 1 / 3, "mf": 2 / 3, "f": 0.85, "ff": 1.0}
IOWA_STEPS_DB = {"mf_pp": 10.8, "ff_mf": 2.5}  # docs/WOODWIND_PLAN.md "Loudness": Iowa's medians
BODY_FAULTS = ("squeak", "octave", "double", "twelfth", "warble", "in_between", "off_pitch")
LOW_TOP = 69  # A4: the low register's top (audit.LOW_TOP_MIDI)


def oboe_from(config: dict, open_m2: float | None) -> od.Oboe:
    geo = od.main_oboe_from(config)
    return geo if open_m2 is None else replace(geo, reed_open_m2=open_m2)


def _take(args) -> dict:
    from varimu.woodwind import reference as ref

    config, open_m2, m, dyn, seed = args[:5]
    geo = oboe_from(config, open_m2)
    if len(args) > 5 and args[5]:  # per-note openings (m^2) on top of the config's
        mine = dict(args[5])
        geo = replace(geo, reed_opens=tuple(
            sorted({**dict(geo.reed_opens), **mine}.items())))  # fmt: skip
    ev = [air.Event(0.05, m, True, DYN[dyn]), air.Event(1.05, m, False)]
    ctl = od.perform(geo, ev, 1.25, seed=seed)
    out = od.simulate(geo, ctl)
    x = out["radiated"]
    a = audit.audit(x, FS, [(m, 0.05, 1.05)])[0]
    d = ds.describe(x, FS, m, 0.0, 1.25)
    words = [s["word"] for s in d["segments"]
             if s["dur_s"] >= 0.1 or s["word"] == "squeak"]  # fmt: skip
    i0, i1 = int(0.5 * FS), int(1.0 * FS)
    rms = float(np.sqrt(np.mean(x[i0:i1] ** 2)))
    row = {
        "midi": m, "note": ob.name_of(m), "dyn": dyn, "seed": seed,
        "faults": audit.faults(a), "cents": a.get("cents_median"), "breaks": a.get("breaks"),
        "words": words, "reading": ds.sentence(d), "speaks_s": d["speaks_s"],
        "spl_db": round(20 * float(np.log10(max(rms, 1e-9) / 2e-5)), 2),
        "flow_l_s": round(float(np.mean(out["flow"][i0:i1])) * 1e3, 4),
    }  # fmt: skip
    if dyn in ("mf", "ff") and seed == 1:
        t = ref.tone(x[int(0.5 * FS) : int(1.0 * FS)], FS, air.hz(m))
        row["bands_db"] = [round(float(v), 2) for v in t.bands_db]
    return row


def summarize(rows: list[dict]) -> dict:
    from varimu.woodwind import reference as ref

    iowa = {dy: ref.reference_tones(dy, ref.OBOE, verify_cents=60) for dy in ("mf", "ff")}
    notes = sorted({r["midi"] for r in rows})
    out: dict = {}
    for name, sel in (("low", lambda m: m <= LOW_TOP), ("high", lambda m: m > LOW_TOP)):
        rs = [r for r in rows if sel(r["midi"])]
        if not rs:
            continue
        faulted = [r for r in rs if r["faults"]]
        body = Counter(w for r in rs for w in set(r["words"]) if w in BODY_FAULTS)
        mf = [r for r in rs if r["dyn"] == "mf" and r["seed"] == 1]
        cents = [r["cents"] for r in mf if r["cents"] is not None]
        steps = {"mf_pp": [], "ff_mf": []}
        for m in {r["midi"] for r in rs}:
            lv = {
                dy: np.median([r["spl_db"] for r in rs if r["midi"] == m and r["dyn"] == dy])
                for dy in DYN
            }
            steps["mf_pp"].append(lv["mf"] - lv["pp"])
            steps["ff_mf"].append(lv["ff"] - lv["mf"])
        tone = {}
        for dy in ("mf", "ff"):
            diffs = [
                np.asarray(r["bands_db"]) - iowa[dy][r["midi"]].bands_db
                for r in rs
                if r["dyn"] == dy and "bands_db" in r and r["midi"] in iowa[dy]
            ]
            if diffs:
                dd = np.asarray(diffs)
                tone[dy] = {
                    "bands_rms_db": round(float(np.sqrt(np.mean(dd**2))), 2),
                    "mean_per_band_db": [round(float(v), 1) for v in dd.mean(0)],
                }
        out[name] = {
            "takes": len(rs),
            "faulted": len(faulted),
            "faults": dict(Counter(f for r in faulted for f in r["faults"])),
            "body_words": dict(body),
            "mf_speak": f"{len(cents)} of {len(mf)}",
            "mf_rms_c": round(float(np.sqrt(np.mean(np.square(cents)))), 1) if cents else None,
            "mf_mean_c": round(float(np.mean(cents)), 1) if cents else None,
            "mf_pp_db": round(float(np.median(steps["mf_pp"])), 1),
            "ff_mf_db": round(float(np.median(steps["ff_mf"])), 1),
            "tone_vs_iowa": tone,
        }
    out["notes"] = len(notes)
    return out


def screen(a) -> None:
    config = (
        json.loads(Path(a.config).read_text(encoding="utf-8"))
        if a.config
        else json.loads(od.MAIN_CONFIG.read_text(encoding="utf-8"))
    )
    geo = oboe_from(config, a.open)
    notes = [ob.midi_of(n) for n in a.notes] if a.notes else (
        list(ob.NOTES) + [m for m, _ in geo.extra])  # fmt: skip
    jobs = [(config, a.open, m, dy, s) for m in notes for dy in DYN for s in a.seeds]
    with Pool(a.workers) as pool:
        rows = pool.map(_take, jobs, chunksize=2)
    summ = summarize(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{a.name}.json"
    res = {"name": a.name, "config": a.config, "open_m2": a.open, "summary": summ, "rows": rows}
    path.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(summ, indent=1))
    for r in rows:
        if r["faults"] or any(w in BODY_FAULTS for w in r["words"]):
            print(f"  {r['note']:4s} {r['dyn']:2s} s{r['seed']}  {r['faults']}  {r['reading']}")
    print(f"wrote {path}")


FACTORS = (0.8, 1.0, 1.2, 1.4, 1.6, 1.8, 2.0)


def bad(r: dict) -> bool:
    return bool(r["faults"]) or any(w in BODY_FAULTS for w in r["words"])


def opening(a) -> None:
    """Each note's rest opening under the lips swept (x its opening today: its mf beating pressure
    / double_reed.K_S_PA_M2), its embouchure cells held: the takes faulted (audit) or with a fault
    word on the body (describe) over pp-ff x the seeds, and its pitch at mf. Picks per note the
    factor with the fewest bad takes (ties: nearest today's)."""
    import varimu.woodwind.double_reed as dr

    config = (
        json.loads(Path(a.config).read_text(encoding="utf-8"))
        if a.config
        else json.loads(od.MAIN_CONFIG.read_text(encoding="utf-8"))
    )
    geo = oboe_from(config, None)
    notes = [ob.midi_of(n) for n in a.notes] if a.notes else (
        list(ob.NOTES) + [m for m, _ in geo.extra])  # fmt: skip
    today = {m: (geo.opening(m) or geo.lip_pressure_at(m, od.MF_VEL) / dr.K_S_PA_M2) for m in notes}
    jobs, keys = [], []
    for m in notes:
        for f in a.factors:
            for dy in DYN:
                for s_ in a.seeds:
                    jobs.append((config, None, m, dy, s_, ((m, today[m] * f),)))
                    keys.append((m, f))
    with Pool(a.workers) as pool:
        rows = pool.map(_take, jobs, chunksize=2)
    table: dict = {}
    for (m, f), r in zip(keys, rows, strict=True):
        r["factor"] = f
        table.setdefault(m, {}).setdefault(f, []).append(r)
    pick, out = {}, {}
    for m in notes:
        line = {}
        for f in a.factors:
            rs = table[m][f]
            mf = [r["cents"] for r in rs if r["dyn"] == "mf" and r["seed"] == a.seeds[0]][0]
            lv = {dy: np.median([r["spl_db"] for r in rs if r["dyn"] == dy]) for dy in DYN}
            line[f] = {"bad": sum(bad(r) for r in rs), "of": len(rs),
                       "words": dict(Counter(w for r in rs for w in set(r["words"])
                                             if w in BODY_FAULTS)),
                       "faults": dict(Counter(x for r in rs for x in r["faults"])),
                       "cents_mf": mf,
                       "mf_pp_db": round(float(lv["mf"] - lv["pp"]), 1)}  # fmt: skip
        best = min(a.factors, key=lambda f: (line[f]["bad"], abs(f - 1.0)))
        pick[ob.name_of(m)] = {"factor": best, "open_mm2": round(today[m] * best * 1e6, 3),
                               "today_mm2": round(today[m] * 1e6, 3)}  # fmt: skip
        out[ob.name_of(m)] = line

        def cell(f, line=line):
            c = line[f]["cents_mf"]
            return f"{f}:{line[f]['bad']:2d}/{c if c is None else round(c)}"

        cells = "  ".join(cell(f) for f in a.factors)
        print(
            f"{ob.name_of(m):4s} today {today[m] * 1e6:4.2f} mm2  {cells}  -> x{best}", flush=True
        )
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{a.name}.json"
    res = {"name": a.name, "config": a.config, "factors": list(a.factors), "pick": pick,
           "table": out}  # fmt: skip
    path.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(f"wrote {path}")


def _mf(args):
    geo, m = args
    f, _off = od.played(geo, m)
    return None if not np.isfinite(f) else od.cents(f, air.hz(m))


def converge(a) -> None:
    """The tube re-tuned with every note's embouchure and reed opening held (the reed-law study's
    loop on a config): per iteration each note at mf, its error moves its target (0.8 x, clipped to
    40 c) from where the tube's played resonance is, the tube refitted with the main oboe's fit
    (the second resonance at the octave). Keeps the iteration with the smallest mf rms (a silent
    note costs 5 c) and writes it as a config: <NAME>_config.json."""
    import time

    cfg = json.loads(Path(a.config).read_text(encoding="utf-8"))
    base = od.main_oboe_from(cfg)
    u = np.asarray(cfg["tube"]["u"], float)
    targets = {int(k): float(v) for k, v in cfg["tube"]["targets_c"].items()}
    geo = base
    # Only these notes' targets move (``--notes``; default the notes with an opening of their
    # own); the others are held where the start tube's played resonances are, so the fit doesn't
    # move notes whose embouchures were searched on this tube.
    moving = {ob.midi_of(n) for n in a.notes} if a.notes else {m for m, _ in base.reed_opens}
    pas0 = od.passive(geo, targets)
    for m in ob.NOTES:
        if m not in moving and pas0[m].played_c is not None:
            targets[m] = pas0[m].played_c
    best, log = None, []
    t0 = time.perf_counter()
    for it in range(a.iters + 1):
        if it > 0:
            geo, u = od.design(base, targets, u0=u, verbose=False)
        res = ob.pmap(_mf, [(geo, m) for m in ob.NOTES], a.workers)
        cs = dict(zip(ob.NOTES, res, strict=True))
        played = [c for c in cs.values() if c is not None]
        rms = float(np.sqrt(np.mean(np.square(played)))) if played else float("nan")
        mov = [c for m, c in cs.items() if m in moving and c is not None]
        rms_mov = float(np.sqrt(np.mean(np.square(mov)))) if mov else float("nan")
        log.append({"iter": it, "rms_c_moving": round(rms_mov, 1), "rms_c_mf": round(rms, 1),
                    "speaks_mf": len(played),
                    "cents": {ob.name_of(m): (None if c is None else round(c, 1))
                              for m, c in cs.items()},
                    "seconds": round(time.perf_counter() - t0)})  # fmt: skip
        print(f"iter {it}: {len(played)}/{len(ob.NOTES)} speak at mf, rms {rms:.1f} c (the moved "
              f"notes {rms_mov:.1f} c), mean "
              f"{np.mean(played):+.1f} c ({log[-1]['seconds']} s)", flush=True)  # fmt: skip
        score = rms + 5.0 * (len(ob.NOTES) - len(played))
        if best is None or score < best[0]:
            best = (score, it, u.copy(), dict(targets))
        pas = od.passive(geo, targets)
        for m, c in cs.items():
            if m in moving and c is not None and pas[m].played_c is not None:
                targets[m] = pas[m].played_c - 0.8 * float(np.clip(c, -40.0, 40.0))
    _, it, u, targets = best
    print(f"keeping iteration {it}", flush=True)
    cfg["name"] = a.name
    cfg["frozen"] = "a candidate, not the main oboe"
    cfg["tube"] = {
        "u": [float(x) for x in u],
        "targets_c": {str(k): round(v, 2) for k, v in targets.items()},
        "source": "design: optimized (scripts/oboe_option1.py converge, 2026-12-03) from "
        f"{a.config}'s tube, each note's embouchure and reed opening held",
    }
    cfg["iterations"] = log
    path = OUT / f"{a.name}_config.json"
    path.write_text(json.dumps(cfg, indent=1), encoding="utf-8")
    print(f"wrote {path}")


def _played_with(args):
    cfg, name, ratio = args
    cfg = scale_lips(cfg, {name: ratio})
    geo = od.main_oboe_from(cfg)
    m = ob.midi_of(name)
    f, _off = od.played(geo, m)
    return None if not np.isfinite(f) else od.cents(f, air.hz(m))


def scale_lips(cfg: dict, ratios: dict[str, float]) -> dict:
    """A copy of ``cfg`` with each named note's reed resonance (where the lips sit: its mf, pp,
    soft and ff cells) multiplied by its ratio."""
    out = json.loads(json.dumps(cfg))
    for name, k in ratios.items():
        blocks = (out["embouchure"]["mf"], out["embouchure"]["pp"],
                  out.get("ff", {}).get("slots", {}),
                  out.get("soft", {}).get("slots", {}))  # fmt: skip
        for block in blocks:
            if name in block:
                block[name] = [block[name][0] * k, block[name][1]]
    return out


def lips(a) -> None:
    """The opened notes tuned with the lips (the player's intonation: the reed's resonance, ~+1 c
    per % on the main oboe, docs/WOODWIND_PLAN.md "The second pass"): per note the pitch at mf
    at today's place and 5 % up, the ratio that cancels its error (within +-``--max`` %), checked.
    Writes <NAME>_config.json."""
    cfg = json.loads(Path(a.config).read_text(encoding="utf-8"))
    names = a.notes or list(cfg["reed"].get("opens", {}))
    with Pool(a.workers) as pool:
        c0 = pool.map(_played_with, [(cfg, n, 1.0) for n in names])
        c1 = pool.map(_played_with, [(cfg, n, 1.05) for n in names])
    ratios = {}
    for n, a0, a1 in zip(names, c0, c1, strict=True):
        if a0 is None or a1 is None or abs(a1 - a0) < 1.0:
            print(f"{n}: no slope ({a0}, {a1}), left", flush=True)
            continue
        if abs(a0) < a.within:  # in tune enough: the lips stay (A4's 2.8 c moved cost its f / ff)
            continue
        slope = (a1 - a0) / np.log(1.05)  # cents per unit of ln(ratio)
        lr = float(np.clip(-a0 / slope, np.log(1 - a.max / 100), np.log(1 + a.max / 100)))
        ratios[n] = float(np.exp(lr))
    new = scale_lips(cfg, ratios)
    with Pool(a.workers) as pool:
        c2 = pool.map(_played_with, [(new, n, 1.0) for n in ratios])
    for (n, k), a2 in zip(ratios.items(), c2, strict=True):
        a0 = c0[names.index(n)]
        print(f"{n}: {a0:+.1f} c -> lips x{k:.3f} -> {a2 if a2 is None else round(a2, 1)} c",
              flush=True)  # fmt: skip
    new["name"] = a.name
    new["lips_tuned"] = {n: round(k, 4) for n, k in ratios.items()}
    path = OUT / f"{a.name}_config.json"
    path.write_text(json.dumps(new, indent=1), encoding="utf-8")
    print(f"wrote {path}")


PHRASES_DIR = ROOT / "reports" / "woodwind" / "phrases" / "oboe"


def _phrase_take(args) -> list[dict]:
    import soundfile as sf

    sys.path.insert(0, str(ROOT / "scripts"))
    import reed_phrases as rp

    phrase, dyn, seed, tag = args
    take = f"{phrase}_{dyn}" + (f"_s{seed}" if seed != 1 else "") + f"_{tag}"
    path = PHRASES_DIR / f"{take}.wav"
    if not path.exists():
        return []
    x, fs = sf.read(path)
    groups = rp.OBOE[phrase][2]
    _ev, notes, _sw, _s = rp.schedule("oboe", groups, rp.DYN["oboe"][dyn])
    rows = []
    prev_end = -1.0
    audits = [audit.audit(x, fs, [(m, t0, t1)])[0] for m, t0, t1, _k in notes]
    for (m, t0, t1, kind), a in zip(notes, audits, strict=True):
        # the note's pitch in this take: the median of the same note's attacks (its context)
        same = [b["cents_median"] for (mm, *_), b in zip(notes, audits, strict=True)
                if mm == m and b.get("cents_median") is not None]  # fmt: skip
        tuning = float(np.median(same)) if len(same) >= 2 else None
        fresh = t0 - prev_end > 0.05  # from silence: read from before the onset
        d = ds.describe(x, fs, m, max(0.0, t0 - 0.1) if fresh else t0, t1, tuning_c=tuning)
        words = [w["word"] for w in d["segments"] if w["dur_s"] >= 0.1 or w["word"] == "squeak"]
        rows.append({"take": take, "phrase": phrase, "dyn": dyn, "seed": seed, "midi": m,
                     "note": ob.name_of(m), "t0_s": round(t0, 3), "kind": kind,
                     "faults": audit.faults(a), "words": words,
                     "reading": ds.sentence(d)})  # fmt: skip
        prev_end = t1
    return rows


def phrases(a) -> None:
    """The phrase bench's renders (``reed_phrases.py --inst oboe --tag TAG``, with
    $VARIMU_OBOE for a candidate) read note by note: the audit's faults and the body's words."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import reed_phrases as rp

    res = {}
    for tag in a.tags:
        jobs = [(p, d, s_, tag) for p in rp.OBOE for d in rp.PHRASE_DYNS["oboe"] for s_ in a.seeds]
        with Pool(a.workers) as pool:
            rows = [r for rs in pool.map(_phrase_take, jobs) for r in rs]
        bad_rows = [r for r in rows if bad(r)]
        per = {}
        for p in rp.OBOE:
            rs = [r for r in rows if r["phrase"] == p]
            per[p] = f"{sum(bad(r) for r in rs)} of {len(rs)}"
        res[tag] = {"notes": len(rows), "bad": len(bad_rows), "per_phrase": per,
                    "faults": dict(Counter(f for r in rows for f in r["faults"])),
                    "words": dict(Counter(w for r in rows for w in set(r["words"])
                                          if w in BODY_FAULTS)), "rows": rows}  # fmt: skip
        print(
            f"{tag}: {len(bad_rows)} of {len(rows)} notes bad; {per}; faults "
            f"{res[tag]['faults']}; words {res[tag]['words']}",
            flush=True,
        )
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"phrases_{'_'.join(a.tags)}.json"
    path.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(f"wrote {path}")


def _retongue(args) -> dict:
    sys.path.insert(0, str(ROOT / "scripts"))
    import reed_phrases as rp

    config, name, factor, dyn, seed, n_att = args
    geo = od.main_oboe_from(config)
    m = ob.midi_of(name)
    base = geo.opening(m) or geo.lip_pressure_at(m, od.MF_VEL) / od.dr.K_S_PA_M2
    geo = replace(geo, reed_opens=tuple(sorted({**dict(geo.reed_opens), m: base * factor}.items())))
    ev, notes, _sw, seconds = rp.schedule("oboe", [[(name, 0.3, "t")] * n_att], rp.DYN["oboe"][dyn])
    out = od.simulate(geo, od.perform(geo, ev, seconds, seed=seed))
    x = out["radiated"]
    auds = [audit.audit(x, FS, [(mm, t0, t1)])[0] for mm, t0, t1, _k in notes]
    cs = [a.get("cents_median") for a in auds]
    fin = [c for c in cs if c is not None]
    tuning = float(np.median(fin)) if len(fin) >= 2 else None
    atts = []
    prev = -1.0
    for (mm, t0, t1, _k), a in zip(notes, auds, strict=True):
        d = ds.describe(x, FS, mm, max(0.0, t0 - 0.1) if t0 - prev > 0.05 else t0, t1,
                        tuning_c=tuning)  # fmt: skip
        words = [w["word"] for w in d["segments"] if w["dur_s"] >= 0.1 or w["word"] == "squeak"]
        atts.append({"cents": a.get("cents_median"), "faults": audit.faults(a), "words": words})
        prev = t1
    return {"factor": factor, "dyn": dyn, "seed": seed, "attacks": atts}


def retongue(a) -> None:
    """One note tongued ``--attacks`` times (the phrase bench's low_tongued figure: 0.3 s apart,
    0.255 s long) with its opening x each factor, at each dynamic and seed: each attack's pitch and
    words (off-pitch against the attacks' median)."""
    cfg = json.loads(Path(a.config).read_text(encoding="utf-8")) if a.config else json.loads(
        od.MAIN_CONFIG.read_text(encoding="utf-8"))  # fmt: skip
    dyns = a.dyns
    jobs = [(cfg, a.note, f, dy, s_, a.attacks) for f in a.factors for dy in dyns for s_ in a.seeds]
    with Pool(a.workers) as pool:
        rows = pool.map(_retongue, jobs)
    for f in a.factors:
        rs = [r for r in rows if r["factor"] == f]
        nbad = sum(bad(x) for r in rs for x in r["attacks"])
        cents = [
            [None if x["cents"] is None else round(x["cents"]) for x in r["attacks"]] for r in rs
        ]
        print(f"x{f}: {nbad} of {sum(len(r['attacks']) for r in rs)} attacks bad; cents {cents}",
              flush=True)  # fmt: skip
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"retongue_{a.name}.json"
    path.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print(f"wrote {path}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="mode", required=True)
    s = sub.add_parser("screen")
    s.add_argument("--name", required=True)
    s.add_argument("--config")
    s.add_argument("--open", type=float)
    s.add_argument("--seeds", type=int, nargs="+", default=[1, 2])
    s.add_argument("--notes", nargs="*")
    o = sub.add_parser("opening")
    o.add_argument("--name", required=True)
    o.add_argument("--config")
    o.add_argument("--factors", type=float, nargs="+", default=list(FACTORS))
    o.add_argument("--seeds", type=int, nargs="+", default=[1, 2])
    o.add_argument("--notes", nargs="*")
    c = sub.add_parser("converge")
    c.add_argument("--name", required=True)
    c.add_argument("--config", required=True)
    c.add_argument("--iters", type=int, default=6)
    c.add_argument("--notes", nargs="*", help="the notes whose targets move (default: the opened)")
    li = sub.add_parser("lips")
    li.add_argument("--name", required=True)
    li.add_argument("--config", required=True)
    li.add_argument("--notes", nargs="*")
    li.add_argument("--max", type=float, default=15.0)
    li.add_argument("--within", type=float, default=5.0, help="cents: closer is left alone")
    ph = sub.add_parser("phrases")
    ph.add_argument("--tags", nargs="+", required=True)
    ph.add_argument("--seeds", type=int, nargs="+", default=[1, 2])
    rt = sub.add_parser("retongue")
    rt.add_argument("--name", required=True)
    rt.add_argument("--note", required=True)
    rt.add_argument("--config")
    rt.add_argument("--factors", type=float, nargs="+", default=[1.0])
    rt.add_argument("--dyns", nargs="+", default=["pp", "mp", "mf", "f"])
    rt.add_argument("--seeds", type=int, nargs="+", default=[1, 2])
    rt.add_argument("--attacks", type=int, default=3)
    for p in (s, o, c, li, ph, rt):
        p.add_argument("--workers", type=int, default=14)
    a = ap.parse_args()
    if a.mode == "screen":
        screen(a)
    elif a.mode == "opening":
        opening(a)
    elif a.mode == "converge":
        converge(a)
    elif a.mode == "lips":
        lips(a)
    elif a.mode == "phrases":
        phrases(a)
    elif a.mode == "retongue":
        retongue(a)


if __name__ == "__main__":
    main()
