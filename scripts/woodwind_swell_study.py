"""Dynamics within a note (``varimu/woodwind/dynamics.py``): every note of the main oboe and the
clarinet held 4 s through a messa di voce from pp to ff and back, to see whether the reed keeps
speaking while the breath (and on the oboe the lips) move under it.

    OPENBLAS_NUM_THREADS=1 uv run --extra listen python scripts/woodwind_swell_study.py
        [--only oboe clarinet]

Variants:
- oboe ``breath``: the breath follows the swell, the lips stay where the note's pp set them;
- oboe ``lips``: the breath and the embouchure (pp / mf / ff cells and lips, blended,
  ``oboe_design.Oboe.*_at``) follow it;
- clarinet ``breath`` (the clarinet sets no embouchure per dynamic).

Per 0.2 s window of each note: the velocity there, whether it speaks (``oboe.sounding``'s
criteria: the staple's / mouthpiece's AC over 500 Pa rms, pitch within 50 c, periodic), its
pitch (cents) and the radiated level (dB). Writes reports/woodwind/swells/ (summary.json,
a map of every note, listening files of a few notes).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.invented import common  # noqa: E402
from varimu.woodwind import (  # noqa: E402
    air,
    loudness,  # noqa: E402
    study,
)
from varimu.woodwind import clarinet as cl  # noqa: E402
from varimu.woodwind import double_reed as dr  # noqa: E402
from varimu.woodwind import dynamics as dy  # noqa: E402
from varimu.woodwind import oboe as ob  # noqa: E402
from varimu.woodwind import oboe_design as od  # noqa: E402

NAME = "swells"
ON_S, HOLD_S, TAIL_S = 0.05, 4.0, 0.3
WIN_S = 0.2
# The swell: pp (velocity 0) to ff (1) and back on the oboe; the clarinet from its pp (0) to
# its ff (~0.85: the tone fit's, WOODWIND_PLAN.md "Tone"; mf ~0.25).
SWELL = {"oboe": (0.0, 1.0), "clarinet": (0.0, 0.85)}
LISTEN = {
    "oboe": ("D4", "G4", "C5", "A5", "C6", "D6"),
    "clarinet": ("D3", "G3", "C4", "A4", "D5", "F5"),
}


def oboe_notes(geo) -> list[int]:
    kw = geo.keys()
    ms = sorted(set(ob.NOTES) | {m for m, _ in geo.extra})
    return [m for m in ms if kw.fingering(m) is not None]


def clarinet_notes() -> list[int]:
    return [m for m in cl.NOTES if cl.fingering(m) is not None]


def run(args) -> dict:
    inst, variant, midi = args
    lo, hi = SWELL[inst]
    seconds = ON_S + HOLD_S + TAIL_S
    t1 = ON_S + HOLD_S
    shaped = dy.curve(ON_S, t1, midi, lo, marks=f"<>{round(100 * hi)}")
    if inst == "oboe":
        geo = od.main_oboe()
        ev = [dr.Event(ON_S, midi, True, lo), dr.Event(t1, midi, False)]
        ctl = od.perform(geo, ev, seconds, ideal=True)
        emb = dy.oboe_embouchure(geo) if variant == "lips" else None
        ctl = dy.apply(ctl, [shaped], geo.breath_at, emb, dr.LEGATO_BREATH_S, dr.EMBOUCHURE_S)
        out = od.simulate(geo, ctl)
    else:
        geo = cl.tune(verbose=False)
        ev = [air.Event(ON_S, midi, True, lo), air.Event(t1, midi, False)]
        ctl = cl.perform(ev, seconds, ideal=True)
        ctl = dy.apply(ctl, [shaped], loudness.clarinet_breath_pa, None, air.LEGATO_BREATH_S)
        out = cl.simulate(geo, ctl)
    return {"inst": inst, "variant": variant, "midi": midi} | measure(out, shaped, midi)


def measure(out: dict, shaped: dy.Shaped, midi: int) -> dict:
    fs = air.FS_SIM
    mp, rad = out["mouthpiece"], out["radiated"]
    f_ref = air.hz(midi)
    rows = []
    t = shaped.t0_s + 0.15
    while t + WIN_S <= shaped.t1_s - 0.05:
        i0, i1 = int(t * fs), int((t + WIN_S) * fs)
        seg = mp[i0:i1]
        ac = seg - seg.mean()
        v = float(np.interp(t + WIN_S / 2, shaped.knots_t, shaped.knots_v))
        level = float(20 * np.log10(max(np.sqrt(np.mean(rad[i0:i1] ** 2)), 1e-12)))
        row = {"t_s": round(t, 2), "vel": round(v, 3), "level_db": round(level, 2)}
        if np.sqrt(np.mean(ac**2)) < 500.0:
            row["result"] = "silent"
        else:
            f = air.pitch_hz(seg, fs, f_ref)
            c = 1200 * math.log2(f / f_ref) if np.isfinite(f) and f > 0 else float("nan")
            off = ob.off_harmonic_db(seg, f) if np.isfinite(c) else float("nan")
            row |= {"cents": round(c, 1), "off_db": round(off, 1)}
            if not np.isfinite(c) or abs(c) > 50:
                row["result"] = "wrong pitch"
            elif off > ob.PERIODIC_DB:
                row["result"] = "aperiodic"
            else:
                row["result"] = "ok"
        rows.append(row)
        t += WIN_S / 2
    ok = [r for r in rows if r["result"] == "ok"]
    cs = [r["cents"] for r in ok]
    lv = [r["level_db"] for r in ok]
    bad = [r for r in rows if r["result"] != "ok"]
    return {
        "ok_share": round(len(ok) / max(len(rows), 1), 3),
        "pitch_span_c": round(max(cs) - min(cs), 1) if cs else None,
        "level_span_db": round(max(lv) - min(lv), 1) if lv else None,
        "fails_at_vel": sorted({r["vel"] for r in bad}),
        "first_fail": bad[0] if bad else None,
        "windows": rows,
        "audio": out["radiated"],
    }


def plot(results: list[dict], path: Path) -> None:
    plt = study._plt()
    groups = sorted({(r["inst"], r["variant"]) for r in results})
    fig, axes = plt.subplots(1, len(groups), figsize=(5 * len(groups), 9), squeeze=False)
    colors = {"ok": 0, "aperiodic": 1, "wrong pitch": 2, "silent": 3}
    from matplotlib.colors import ListedColormap

    cmap = ListedColormap(["#2a9d8f", "#e9c46a", "#e76f51", "#264653"])
    for ax, (inst, var) in zip(axes[0], groups, strict=True):
        rs = sorted((r for r in results if (r["inst"], r["variant"]) == (inst, var)),
                    key=lambda r: r["midi"])  # fmt: skip
        grid = np.array([[colors[w["result"]] for w in r["windows"]] for r in rs])
        ax.imshow(grid, aspect="auto", cmap=cmap, vmin=0, vmax=3, interpolation="nearest")
        ax.set_yticks(range(len(rs)), [study.name(r["midi"]) for r in rs], fontsize=7)
        ts = [w["t_s"] for w in rs[0]["windows"]]
        ticks = range(0, len(ts), max(1, len(ts) // 6))
        ax.set_xticks(list(ticks), [f"{rs[0]['windows'][k]['vel']:.2f}" for k in ticks])
        ax.set_xlabel("velocity (pp -> ff -> pp)")
        ax.set_title(f"{inst}: {var}\n(green ok, yellow aperiodic, red wrong pitch, dark silent)",
                     fontsize=9)  # fmt: skip
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", nargs="*", default=["oboe", "clarinet"])
    args = ap.parse_args()
    jobs = []
    if "oboe" in args.only:
        geo = od.main_oboe()
        jobs += [("oboe", var, m) for var in ("lips", "breath") for m in oboe_notes(geo)]
    if "clarinet" in args.only:
        cl.tune()
        jobs += [("clarinet", "breath", m) for m in clarinet_notes()]
    with Pool(8) as p:
        results = p.map(run, jobs, chunksize=1)
    out = study.ROOT / NAME
    out.mkdir(parents=True, exist_ok=True)
    old = out / "summary.json"
    summary = json.loads(old.read_text()) if old.exists() else {}
    for inst in {r["inst"] for r in results}:
        summary.pop(inst, None)
    for r in results:
        rec = {k: v for k, v in r.items() if k not in ("audio", "inst", "variant", "midi")}
        rec["windows"] = [{k: w[k] for k in ("vel", "result", "cents", "level_db") if k in w}
                          for w in r["windows"]]  # fmt: skip
        summary.setdefault(r["inst"], {}).setdefault(r["variant"], {})[study.name(r["midi"])] = rec
    for inst, by_var in summary.items():
        for var, notes in by_var.items():
            full = sum(1 for v in notes.values() if v["ok_share"] == 1.0)
            spans = [v["pitch_span_c"] for v in notes.values() if v["pitch_span_c"] is not None]
            levels = [v["level_span_db"] for v in notes.values() if v["level_span_db"] is not None]
            print(f"{inst} {var}: {full} of {len(notes)} speak throughout; pitch span median "
                  f"{np.median(spans):.0f} c; level span median {np.median(levels):.1f} dB",
                  flush=True)  # fmt: skip
            for n, v in notes.items():
                if v["ok_share"] < 1.0:
                    ff = v["first_fail"]
                    print(f"   {n}: {v['ok_share']:.0%} ok; first fails at vel {ff['vel']} "
                          f"({ff['result']})", flush=True)  # fmt: skip
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    plot(results, out / "swell_map.png")
    for inst in {r["inst"] for r in results}:
        for var in {r["variant"] for r in results if r["inst"] == inst}:
            sel = [r for r in results if (r["inst"], r["variant"]) == (inst, var)
                   and study.name(r["midi"]) in LISTEN[inst]]  # fmt: skip
            sel.sort(key=lambda r: r["midi"])
            gap = np.zeros(int(0.4 * air.FS_SIM))
            y = np.concatenate([np.r_[r["audio"], gap] for r in sel])
            common.finish(NAME, f"{inst}_{var}", study.to48(y), root=study.ROOT)
    print(f"done -> {out}", flush=True)


if __name__ == "__main__":
    main()
