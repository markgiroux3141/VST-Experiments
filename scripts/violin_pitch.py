"""The bowed pitch (docs/VIOLIN_PLAN.md "The bowed pitch"): the model's bowed notes read 8-19 c flat
at mf. Neither reference states its tuning, so the measure is relative, within one violin: a
bowed note against the same note plucked (Iowa recorded both, one violin, one microphone; the
Philharmonia violinist too), and a note's ff against its pp (the bow's flattening grows with the
force: McIntyre, Schumacher & Woodhouse 1981's "flattening effect").

Each note's pitch is the median of its YIN track (20 ms frames): a bowed note over its middle
(its active span less 0.15 s each end), a plucked one from 0.1 to 0.5 s after its onset (after
the attack's tension sharpening).

``iowa``, ``philharmonia``, ``model`` -> ``reports/violin/pitch/<what>.json``.

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_pitch.py iowa|philharmonia|model
        [--workers 6] [--open] [--kinds pp mf ff plucked] [--set NAME=VALUE ...] [--name N]
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
OUT = ROOT / "reports" / "violin" / "pitch"


def _hz(m: int) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


def track_cents(x: np.ndarray, fs: float, f_ref: float) -> float:
    """The median pitch (cents re ``f_ref``) of a segment's YIN track."""
    from varimu.woodwind.air import yin_track

    _t, f, _ = yin_track(x, fs, fmin=0.8 * f_ref, fmax=1.25 * f_ref, frame_s=0.02, hop_s=0.005)
    f = f[np.isfinite(f)]
    if f.size < 10:
        return float("nan")
    return float(1200 * np.log2(np.median(f) / f_ref))


def bowed_cents(x: np.ndarray, fs: float, f_ref: float) -> float:
    from varimu.violin import philharmonia as ph

    t, db = ph.envelope_db(x, fs)
    sl = ph.active(t, db)
    if sl.stop - sl.start < 200:
        return float("nan")
    i0, i1 = int(t[sl.start] * fs), int(t[sl.stop - 1] * fs)
    return track_cents(x[i0:i1], fs, f_ref)


def plucked_cents(seg: np.ndarray, fs: float, f_ref: float) -> float:
    """``seg`` from the pluck's onset."""
    return track_cents(seg[int(0.1 * fs) : int(0.5 * fs)], fs, f_ref)


def _summary(rows: list, key: str) -> dict:
    v = [r[key] for r in rows if r.get(key) is not None and np.isfinite(r[key])]
    if not v:
        return {"n": 0}
    return {"n": len(v), "q": [round(float(a), 1) for a in np.percentile(v, (25, 50, 75))]}


def iowa() -> dict:
    from varimu.violin import reference as r
    from varimu.woodwind import reference as wr

    bowed = {}
    for d in ("pp", "mf", "ff"):
        kind = r.string_set(d)
        bowed[d] = {}
        for key in kind.octaves:
            for m, seg in wr.notes(d, key, kind).items():
                c = bowed_cents(seg, 44100.0, _hz(m))
                if np.isfinite(c) and abs(c) < 50:
                    bowed[d][(key.split(".")[0][3:], m)] = c
    rows = []
    plucked = {}
    for d in ("pp", "mf", "ff"):
        for (s, m), seg in r.pizz_notes(d).items():
            plucked.setdefault((s, m), {})[d] = plucked_cents(seg, 44100.0, _hz(m))
    keys = sorted(set().union(*[set(b) for b in bowed.values()]))
    for s, m in keys:
        row = {"string": s, "midi": m}
        for d in ("pp", "mf", "ff"):
            c = bowed[d].get((s, m))
            row[f"bowed_{d}"] = None if c is None else round(c, 1)
        pl = plucked.get((s, m), {})
        vals = [v for v in pl.values() if np.isfinite(v)]
        row["plucked"] = round(float(np.median(vals)), 1) if vals else None
        rows.append(row)
    return _diffs(rows)


def _diffs(rows: list) -> dict:
    for row in rows:
        p = row.get("plucked")
        for d in ("pp", "mf", "ff"):
            b = row.get(f"bowed_{d}")
            row[f"{d}_minus_plucked"] = None if b is None or p is None else round(b - p, 1)
        a, b = row.get("bowed_pp"), row.get("bowed_ff")
        row["ff_minus_pp"] = None if a is None or b is None else round(b - a, 1)
    out = {"rows": rows}
    for key in ("pp_minus_plucked", "mf_minus_plucked", "ff_minus_plucked", "ff_minus_pp"):
        out[key] = _summary(rows, key)
        out[key + "_open"] = _summary([r for r in rows if r.get("open")], key)
    return out


def philharmonia() -> dict:
    """The tone (``tone`` measures) is the YIN median of each file's middle; the plucked note is
    the violinist's pizz-normal at the same pitch (any dynamic)."""
    from varimu.violin import philharmonia as ph

    dmap = {"pianissimo": "pp", "mezzo-forte": "mf", "fortissimo": "ff", "piano": "p", "forte": "f"}
    by = {}
    for s in ph.samples("arco-normal"):
        if s.dynamic not in dmap or s.length in ("025", "phrase"):
            continue
        x, fs = ph.load(s)
        c = bowed_cents(x, fs, _hz(s.midi))
        by.setdefault(s.midi, {}).setdefault(dmap[s.dynamic], []).append(c)
    pl = {}
    for s in ph.samples("pizz-normal"):
        x, fs = ph.load(s)
        t, db = ph.envelope_db(x, fs)
        i0 = int(t[int(np.argmax(db > db.max() - 20))] * fs)
        c = plucked_cents(x[i0:], fs, _hz(s.midi))
        pl.setdefault(s.midi, []).append(c)
    rows = []
    for m in sorted(by):
        row = {"midi": m, "open": m in (55, 62, 69, 76)}
        for d in ("pp", "mf", "ff"):
            v = [a for a in by[m].get(d, []) if np.isfinite(a)]
            row[f"bowed_{d}"] = round(float(np.median(v)), 1) if v else None
        v = [a for a in pl.get(m, []) if np.isfinite(a)]
        row["plucked"] = round(float(np.median(v)), 1) if v else None
        rows.append(row)
    return _diffs(rows)


# the model's notes: (midi, string) on each string's open note and two stopped ones
MODEL_NOTES = [(55, 0), (62, 0), (62, 1), (67, 1), (69, 2), (74, 2), (76, 3), (81, 3), (84, 3)]
MODEL_VEL = {"pp": 0.2, "mf": 0.5, "ff": 0.9}


def apply_settings(settings) -> None:
    """NAME=VALUE sets a violin constant; thermal.NAME=VALUE one of varimu.violin.thermal's (the
    module reloaded first, its kernel's defaults rebound to the new constants: ``kernel``'s
    force and materials are default arguments). A value is a number, a name, or a comma list
    (a tuple of numbers: a material)."""
    import functools
    import importlib

    from varimu.violin import thermal as th
    from varimu.violin import violin as vn

    importlib.reload(th)
    touched = False
    for kv in settings:
        k, v = kv.split("=")
        if "," in v:
            val = tuple(float(a) for a in v.split(","))
        else:
            try:
                val = float(v)
            except ValueError:
                val = v
        if k.startswith("thermal."):
            setattr(th, k.split(".", 1)[1], val)
            touched = True
        else:
            setattr(vn, k, val)
    if touched:
        fn = th.kernel.__wrapped__
        fn.__defaults__ = (th.REFERENCE_FORCE_N, th.STRING, th.BOW, 30, 0.0)
        th.kernel = functools.cache(fn)


def _model_run(job) -> dict:
    m, s, kind, settings = job
    import importlib

    from varimu.violin import engine as en
    from varimu.violin import player
    from varimu.violin import violin as vn
    from varimu.woodwind.air import Event

    importlib.reload(player)
    importlib.reload(vn)  # pool workers keep module state: the studied constants fresh
    apply_settings(settings)
    t0, t1 = 0.2, 1.4
    vel = MODEL_VEL.get(kind, 0.5)
    kw = {"only_string": s}
    if kind == "plucked":
        kw["pizz"] = [(0.0, 3.0)]
    ev = [Event(t0, m, True, vel), Event(t1, m, False)]
    ctl = vn.perform(ev, t1 + 0.5, seed=1, natural=False, vibrato=False, **kw)
    x = vn.simulate(ctl)["radiated"]
    fs = en.FS_SIM
    if kind == "plucked":
        c = plucked_cents(x[int(t0 * fs) :], fs, _hz(m))
    else:
        c = track_cents(x[int((t0 + 0.4) * fs) : int((t1 - 0.05) * fs)], fs, _hz(m))
    return {"midi": m, "string": s, "kind": kind, "cents": round(c, 1)}


def model(workers: int, settings=(), only_open=False, kinds=("pp", "mf", "ff", "plucked")) -> dict:
    notes = [(m, s) for m, s in MODEL_NOTES if not only_open or m == (55, 62, 69, 76)[s]]
    jobs = [(m, s, k, list(settings)) for m, s in notes for k in kinds]
    with ProcessPoolExecutor(workers) as ex:
        res = list(ex.map(_model_run, jobs))
    rows = []
    for m, s in notes:
        row = {"midi": m, "string": "GDAE"[s], "open": m == (55, 62, 69, 76)[s]}
        for r in res:
            if r["midi"] == m and r["string"] == s:
                key = "plucked" if r["kind"] == "plucked" else f"bowed_{r['kind']}"
                row[key] = r["cents"]
        rows.append(row)
    return _diffs(rows)


def sweep(workers: int, variants: list[str], kinds=("mf",)) -> dict:
    """The open strings bowed under each variant (``NAME:SET[+SET...]``, SET as ``--set``'s; a
    bare NAME is today's code), against the same strings plucked once (the pluck doesn't touch
    the bow): bowed - plucked per variant and dynamic (docs/VIOLIN_PLAN.md "The thermal law's
    hysteresis")."""
    opens = [(55, 0), (62, 1), (69, 2), (76, 3)]
    parsed = []
    for v in variants:
        name, _, sets = v.partition(":")
        parsed.append((name, [s for s in sets.split("+") if s]))
    jobs = [(m, s, "plucked", []) for m, s in opens]
    jobs += [(m, s, k, sets) for _n, sets in parsed for k in kinds for m, s in opens]
    with ProcessPoolExecutor(workers) as ex:
        res = list(ex.map(_model_run, jobs))
    plucked = {r["midi"]: r["cents"] for r in res[: len(opens)]}
    out = {"plucked": plucked, "variants": {}}
    i = len(opens)
    for name, sets in parsed:
        row = {"set": sets}
        for k in kinds:
            d = {}
            for m, _s in opens:
                d[m] = round(res[i]["cents"] - plucked[m], 1)
                i += 1
            row[k] = d
            row[f"{k}_median"] = round(float(np.median(list(d.values()))), 1)
        out["variants"][name] = row
        print(name, {k: row[f"{k}_median"] for k in kinds}, {k: row[k] for k in kinds}, flush=True)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("what", choices=["iowa", "philharmonia", "model", "sweep"])
    ap.add_argument("--variant", nargs="+", default=[], help="sweep: NAME:SET[+SET...]")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--set", nargs="*", default=[], help="model: violin constants NAME=VALUE")
    ap.add_argument("--open", action="store_true", help="model: open strings only")
    ap.add_argument("--kinds", nargs="+", default=["pp", "mf", "ff", "plucked"])
    ap.add_argument("--name", default=None, help="model: the output's name (default model)")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if args.what == "sweep":
        res = sweep(args.workers, args.variant, tuple(args.kinds))
        name = args.name or "sweep"
        (OUT / f"{name}.json").write_bytes(json.dumps(res, indent=1).encode("utf-8"))
        return
    res = {"iowa": iowa, "philharmonia": philharmonia}.get(args.what)
    res = res() if res else model(args.workers, args.set, args.open, tuple(args.kinds))
    if args.what == "iowa":
        for row in res["rows"]:
            row["open"] = row["midi"] == {"G": 55, "D": 62, "A": 69, "E": 76}[row["string"]]
        res.update(_diffs(res["rows"]))
    if args.set:
        res["set"] = args.set
    name = args.name or args.what
    (OUT / f"{name}.json").write_bytes(json.dumps(res, indent=1).encode("utf-8"))
    print(json.dumps({k: v for k, v in res.items() if k != "rows"}, indent=1))


if __name__ == "__main__":
    main()
