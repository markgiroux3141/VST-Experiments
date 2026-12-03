"""The oboe's low register where it breaks, and a player who listens (2026-12-03, research;
docs/WOODWIND_PLAN.md "A player who listens"). The user: held notes alone mostly hold; they broke
inside phrases and swells. So the cases are short invented phrases that isolate the symptoms (held,
swelled, crescendo / decrescendo, a slurred line with skips, tongued repeats) at four dynamics and
several finger / breath seeds, every note judged by the whole-note audit (``varimu.woodwind.audit``:
breaks, near-regime, pitch range; on the radiated sound, as the real oboes are judged).

    uv run --extra fast --extra listen python scripts/oboe_player_study.py open [--oboe main law6]
        [--seeds 1 2 3 4]       # open loop (Rust) -> reports/woodwind/oboe/player/open.json
    uv run --extra fast --extra listen python scripts/oboe_player_study.py players [--only P ...]
        [--strategies ...]      # open loop vs listening strategies on the Python reference
                                # -> players.json, audio/<phrase>_<dyn>_s<seed>_<strategy>.wav
                                #    (loudness-matched)
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from varimu.woodwind import air  # noqa: E402
from varimu.woodwind import audit as au  # noqa: E402
from varimu.woodwind import double_reed as dr  # noqa: E402
from varimu.woodwind import feedback as fb  # noqa: E402
from varimu.woodwind import oboe as ob  # noqa: E402
from varimu.woodwind import oboe_design as od  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "oboe" / "player"
OBOES = {
    "main": None,
    "law6": ROOT / "reports" / "woodwind" / "oboe" / "reed_law" / "law6_config.json",
}
LOW = ("A#3", "B3", "C4", "C#4", "D4", "D#4", "E4")
# kinds: t tongued, s slurred into the next, w swell (pp -> the dynamic -> pp), c crescendo from pp
# to the dynamic, d decrescendo from it to pp
PHRASES = {
    "held": [[(n, 1.2, "t")] for n in LOW],
    "swells": [[(n, 1.6, "w")] for n in LOW],
    "cresc": [[(n, 1.5, "c")] for n in ("A#3", "C4", "C#4", "D4", "E4")],
    "decresc": [[(n, 1.5, "d")] for n in ("A#3", "C4", "C#4", "D4", "E4")],
    "line": [
        [(n, 0.35, "s") for n in ("D4", "C#4", "B3", "A#3", "C4", "D#4", "E4", "C#4")]
        + [("D4", 1.0, "t")]
    ],
    "skips": [
        [
            ("A#3", 0.5, "s"),
            ("F4", 0.5, "s"),
            ("C#4", 0.5, "s"),
            ("G4", 0.5, "s"),
            ("D4", 0.5, "s"),
            ("A#3", 0.8, "t"),
        ]
    ],  # fmt: skip
    "repeats": [[(n, 0.35, "t")] * 4 for n in ("A#3", "C#4", "D4")],
}
# The listening set (``listen``): short phrases where the main oboe's low notes break, each played
# open loop, with the muscles' own motion, and by the listening player (rescue): (phrase, dynamic)
LISTEN = {
    "listen_C4_held": ([[("B3", 1.0, "t")], [("C4", 1.4, "t")]], "mp"),
    "listen_C4_swell": ([[("B3", 1.6, "w")], [("C4", 1.6, "w")]], "mf"),
    "listen_C4_cresc": ([[("A#3", 1.5, "c")], [("C4", 1.6, "c")]], "mf"),
}
PHRASES |= {k: v[0] for k, v in LISTEN.items()}
DYN = {"pp": 0.0, "mp": 1 / 3, "mf": 2 / 3, "f": 0.85}
GAP_S = 0.35


def use_oboe(name: str) -> None:
    cfg = OBOES[name]
    if cfg:
        os.environ["VARIMU_OBOE"] = str(cfg)
    else:
        os.environ.pop("VARIMU_OBOE", None)


def schedule(groups, vel: float):
    """Events, notes (midi, t0, t1, kind) and the shaped dynamics (``dynamics.curve``)."""
    from varimu.woodwind import dynamics as dy

    t = 0.15
    ev, notes, shaped = [], [], []
    for grp in groups:
        for i, (name, dur, kind) in enumerate(grp):
            m = ob.midi_of(name)
            slur_on = i + 1 < len(grp) and kind == "s"
            length = {"t": 0.85, "w": 0.97, "c": 0.97, "d": 0.97}.get(kind, 1.0) * dur
            v0 = 0.0 if kind in ("w", "c") else vel
            ev.append(dr.Event(t, m, True, v0))
            ev.append(
                dr.Event(t + dur + 0.01, m, False) if slur_on else dr.Event(t + length, m, False)
            )
            t1 = t + (dur if slur_on else length)
            notes.append((m, t, t1, kind))
            marks = {"w": f"<>{round(100 * vel)}", "c": f"<{round(100 * vel)}", "d": ">0"}.get(kind)
            if marks:
                shaped.append(dy.curve(t, t1, m, v0, marks=marks))
            t += dur
        t += GAP_S
    return ev, notes, shaped, t + 0.25


def controls(phrase: str, dyn: str, seed: int):
    from varimu.woodwind import dynamics as dy

    geo = od.main_oboe()
    ev, notes, shaped, seconds = schedule(PHRASES[phrase], DYN[dyn])
    ctl = od.perform(geo, ev, seconds, seed=seed)
    if shaped:
        emb = dy.oboe_embouchure(geo)
        ctl = dy.apply(ctl, shaped, geo.breath_at, emb, dr.LEGATO_BREATH_S, dr.EMBOUCHURE_S)
    return geo, ctl, notes


def judge(out: dict, notes) -> list[dict]:
    fs = 48_000
    y = signal.resample_poly(out["radiated"], fs, air.FS_SIM)
    rows = au.audit(y, fs, [(m, t0, t1) for m, t0, t1, _k in notes])
    for r, (_m, _t0, _t1, k) in zip(rows, notes, strict=True):
        r["kind"] = k
        r["note"] = ob.name_of(r["midi"])
        r["faults"] = au.faults(r)
    return rows


def open_job(job) -> dict:
    oboe, phrase, dyn, seed = job
    use_oboe(oboe)
    geo, ctl, notes = controls(phrase, dyn, seed)
    rows = judge(od.simulate(geo, ctl, engine="rust"), notes)
    return {"oboe": oboe, "phrase": phrase, "dyn": dyn, "seed": seed, "notes": rows}


# What each of the model's levers does to a held note (the player's rehearsal: which way rescues):
# one lever scaled from the start, the rest the note's own
LEVERS = {
    "lips": ("p_m_pa", (0.8, 0.9, 1.0, 1.1, 1.2)),
    "reed": ("reed_hz", (0.9, 0.95, 1.0, 1.05, 1.1)),
    "damping": ("damping_s", (0.7, 0.85, 1.0, 1.2, 1.4)),
    "breath": ("mouth_pa", (0.8, 0.9, 1.0, 1.1, 1.2)),
}
LEVER_NOTES = ("A#3", "C4", "C#4", "D4")


def lever_job(job) -> dict:
    note, dyn, lever, factor, seed = job
    use_oboe("main")
    geo = od.main_oboe()
    m = ob.midi_of(note)
    t0, t1 = 0.15, 1.65
    ev = [dr.Event(t0, m, True, DYN[dyn]), dr.Event(t1, m, False)]
    ctl = od.perform(geo, ev, t1 + 0.3, seed=seed)
    field = LEVERS[lever][0]
    setattr(ctl, field, getattr(ctl, field) * factor)
    row = judge(od.simulate(geo, ctl, engine="rust"), [(m, t0, t1, "t")])[0]
    return {"note": note, "dyn": dyn, "lever": lever, "factor": factor, "seed": seed} | row


def _ramp(n: int, i0: int, i1: int) -> np.ndarray:
    """0 before i0, a raised-cosine rise to 1 at i1, 1 after."""
    u = np.clip((np.arange(n) - i0) / max(i1 - i0, 1), 0.0, 1.0)
    return 0.5 - 0.5 * np.cos(np.pi * u)


def rescue_job(job) -> dict:
    """A broken note (C4 at mp, on its octave from the attack) and one maneuver after the break:
    a lever moved over 100 ms from ``t_move`` and held ("stay"), or held 200 ms and brought back
    over 200 ms ("pulse"). Judged on the last 0.6 s (after the maneuver)."""
    note, dyn, lever, factor, mode, seed = job
    use_oboe("main")
    geo = od.main_oboe()
    m = ob.midi_of(note)
    t0, t1, t_move = 0.15, 2.15, 0.45
    ev = [dr.Event(t0, m, True, DYN[dyn]), dr.Event(t1, m, False)]
    ctl = od.perform(geo, ev, t1 + 0.3, seed=seed)
    field = LEVERS[lever][0]
    x = getattr(ctl, field)
    n = x.size
    i = int(t_move * air.FS_SIM)
    w = _ramp(n, i, i + int(0.1 * air.FS_SIM))
    if mode == "pulse":
        j = i + int(0.3 * air.FS_SIM)
        w = w * (1 - _ramp(n, j, j + int(0.2 * air.FS_SIM)))
    setattr(ctl, field, x * (1 + (factor - 1) * w))
    row = judge(od.simulate(geo, ctl, engine="rust"), [(m, t1 - 0.66, t1, "t")])[0]
    return {
        "note": note,
        "dyn": dyn,
        "lever": lever,
        "factor": factor,
        "mode": mode,
        "seed": seed,
    } | row


# Strategies: the open-loop player as built ("open"), its muscles' own motion ("fluct",
# ``feedback.humanize``), and on top of that a player who listens: the ear holding the pitch by the
# bite ("pitch"), feel relaxing the bite on a slip ("rescue"), both ("both"). The first two on the
# Rust engine, the listening ones on the Python reference (within 1e-9 of it).
STRATEGIES = ("open", "fluct", "pitch", "rescue", "both")


def simulate_with(geo, ctl, player=None) -> dict:
    if player is None:
        return od.simulate(geo, ctl, engine="rust")
    keep = dr.SMOOTH_S, dr.HOLE_VISCOUS
    if geo.smooth_s is not None:
        dr.SMOOTH_S = geo.smooth_s
    if geo.hole_viscous is not None:
        dr.HOLE_VISCOUS = geo.hole_viscous
    try:
        return dr.simulate(geo.bore(), ctl, geo.reed(), player=player, player_every=fb.HOP)
    finally:
        dr.SMOOTH_S, dr.HOLE_VISCOUS = keep


def player_job(job) -> dict:
    oboe, phrase, dyn, seed, strategy, audio = job
    from varimu.invented import common

    use_oboe(oboe)
    geo, ctl, notes = controls(phrase, dyn, seed)
    if strategy != "open":
        ctl = fb.humanize(ctl, seed)
    player = None
    if strategy in ("pitch", "rescue", "both"):
        player = fb.Player(
            [(m, t0, t1) for m, t0, t1, _k in notes],
            pitch=strategy in ("pitch", "both"),
            rescue=strategy in ("rescue", "both"),
        )
    out = simulate_with(geo, ctl, player)
    rows = judge(out, notes)
    take = f"{phrase}_{dyn}_s{seed}_{strategy}" + ("" if oboe == "main" else f"_{oboe}")
    if audio:
        y = signal.resample_poly(out["radiated"], 1, 2)
        common.finish("listen" if phrase in LISTEN else "audio", take, y, root=OUT)
    res = {"oboe": oboe, "phrase": phrase, "dyn": dyn, "seed": seed, "strategy": strategy,
           "take": take, "notes": rows}  # fmt: skip
    if player is not None:
        res["rescues"] = player.rescues
        bites = [x[3] for x in player.log]
        res["bite_range"] = [min(bites), max(bites)] if bites else None
    return res


def report_players(res: list[dict]) -> None:
    keys = sorted({(r["oboe"], r["phrase"], r["dyn"]) for r in res})
    print(f"{'':28s}" + "".join(f"{s:>22s}" for s in STRATEGIES))
    tot = {s: Counter() for s in STRATEGIES}
    for k in keys:
        cells = []
        for s in STRATEGIES:
            rr = [r for r in res if (r["oboe"], r["phrase"], r["dyn"]) == k and r["strategy"] == s]
            c = Counter()
            for r in rr:
                for n in r["notes"]:
                    if n.get("frames"):
                        c["notes"] += 1
                        c["faulted"] += bool(n["faults"])
                        c["breaks"] += n.get("breaks", 0)
                        c["off"] += n["off_pct"] * n["frames"] / 100
                        c["frames"] += n["frames"]
                tot[s].update(c)
            cells.append(
                f"{c['faulted']:3d}/{c['notes']:3d} b{c['breaks']:2d} "
                f"off{100 * c['off'] / max(c['frames'], 1):4.1f}%"
                if rr
                else ""
            )
        print(f"{k[0]:5s} {k[1]:9s} {k[2]:3s}       " + "".join(f"{x:>22s}" for x in cells))
    totals = [f"{c['faulted']}/{c['notes']} b{c['breaks']}" for c in tot.values()]
    print("total" + " " * 23 + "".join(f"{x:>22s}" for x in totals))


def report_open(res: list[dict]) -> None:
    for oboe in sorted({r["oboe"] for r in res}):
        print(f"== {oboe}")
        by_phrase = {}
        by_note = {}
        for r in res:
            if r["oboe"] != oboe:
                continue
            for n in r["notes"]:
                if not n.get("frames"):
                    continue
                k = (r["phrase"], r["dyn"])
                c = by_phrase.setdefault(k, Counter())
                c["notes"] += 1
                c["faulted"] += bool(n["faults"])
                c.update(n["faults"])
                b = by_note.setdefault(n["note"], Counter())
                b["notes"] += 1
                b["faulted"] += bool(n["faults"])
                b.update(n["faults"])
        for k, c in sorted(by_phrase.items()):
            print(f"  {k[0]:8s} {k[1]:2s}: {c['faulted']:3d} / {c['notes']:3d} faulted  "
                  + " ".join(f"{f} {c[f]}" for f in au.FAULTS if c[f]))  # fmt: skip
        for note, c in sorted(by_note.items(), key=lambda kv: ob.midi_of(kv[0])):
            print(f"  {note:4s}: {c['faulted']:3d} / {c['notes']:3d} faulted  "
                  + " ".join(f"{f} {c[f]}" for f in au.FAULTS if c[f]))  # fmt: skip


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("mode", choices=("open", "levers", "rescue", "players", "listen"))
    ap.add_argument("--oboe", nargs="*", default=["main", "law6"])
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--dyn", nargs="*", default=list(DYN))
    ap.add_argument("--seeds", type=int, nargs="*", default=[1, 2, 3, 4])
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--strategies", nargs="*", default=None)
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    phrases = a.only or [k for k in PHRASES if k not in LISTEN]
    OUT.mkdir(parents=True, exist_ok=True)
    if a.mode == "open":
        jobs = [(o, p, d, s) for o in a.oboe for p in phrases for d in a.dyn for s in a.seeds]
        with Pool(a.workers) as pool:
            res = pool.map(open_job, jobs)
        (OUT / "open.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
        report_open(res)
    elif a.mode == "rescue":
        cases = [("C4", "mp"), ("C4", "pp")]
        jobs = [
            (n, d, lv, f, mode, 1)
            for n, d in cases for lv in LEVERS for f in (0.7, 0.8, 0.9, 1.1, 1.2, 1.3)
            for mode in ("stay", "pulse")
        ] + [(n, d, "lips", 1.0, "stay", 1) for n, d in cases]  # fmt: skip
        with Pool(a.workers) as pool:
            res = pool.map(rescue_job, jobs)
        (OUT / "rescue.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
        for r in res:
            print(f"{r['note']} {r['dyn']} {r['lever']:7s} x{r['factor']:.1f} {r['mode']:5s}: off "
                  f"{r.get('off_pct')} % {r.get('cents_median')} c "
                  f"{[e['regime'] for e in r.get('excursions', [])]}")  # fmt: skip
    elif a.mode == "listen":
        jobs = [
            ("main", k, d, 1, st, True) for k, (_g, d) in LISTEN.items()
            for st in ("open", "fluct", "rescue")
        ]  # fmt: skip
        with Pool(a.workers) as pool:
            res = pool.map(player_job, jobs, chunksize=1)
        (OUT / "listen.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
        for r in res:
            ex = [
                (n["note"], [(e["regime"], e["dur_s"]) for e in n.get("excursions", [])])
                for n in r["notes"]
            ]
            print(f"{r['take']:34s} rescues {r.get('rescues')}: {ex}")
    elif a.mode == "players":
        jobs = [
            (o, p, d, sd, st, sd == a.seeds[0])
            for o in a.oboe for p in phrases for d in a.dyn for sd in a.seeds
            for st in (a.strategies or STRATEGIES)
        ]  # fmt: skip
        # the slow (Python) jobs first, so the pool's tail is the quick ones
        jobs.sort(key=lambda j: j[4] in ("open", "fluct"))
        with Pool(a.workers) as pool:
            res = pool.map(player_job, jobs, chunksize=1)
        name = f"players{'_' + a.tag if a.tag else ''}.json"
        (OUT / name).write_text(json.dumps(res, indent=1), encoding="utf-8")
        report_players(res)
    elif a.mode == "levers":
        jobs = [
            (n, d, lv, f, s)
            for n in LEVER_NOTES for d in ("mp", "mf") for lv, (_k, fs) in LEVERS.items()
            for f in fs for s in a.seeds[:2]
        ]  # fmt: skip
        with Pool(a.workers) as pool:
            res = pool.map(lever_job, jobs)
        (OUT / "levers.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
        for n in LEVER_NOTES:
            for d in ("mp", "mf"):
                for lv, (_k, fs) in LEVERS.items():
                    cells = []
                    for f in fs:
                        rr = [
                            r
                            for r in res
                            if (r["note"], r["dyn"], r["lever"], r["factor"]) == (n, d, lv, f)
                        ]
                        brk = sum(r.get("breaks", 0) for r in rr)
                        odd = np.mean([r.get("odd_db_p5", np.nan) or np.nan for r in rr])
                        cm = np.mean([r.get("cents_median", np.nan) or np.nan for r in rr])
                        rg = np.mean([r.get("range_c", np.nan) or np.nan for r in rr])
                        cells.append(f"x{f}: b{brk} odd{odd:5.1f} {cm:+5.1f}c r{rg:4.0f}")
                    print(f"{n:4s} {d} {lv:7s} | " + " | ".join(cells))


if __name__ == "__main__":
    main()
