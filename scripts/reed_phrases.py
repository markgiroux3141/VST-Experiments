"""Phrases written to expose how the reeds get their notes out (docs/WOODWIND_PLAN.md, "Phrases
that test the attacks", 2026-12-02).

Each phrase isolates one thing a player can struggle with: a slur across the clarinet's break up
or down, a slurred leap, repeated tongued notes in one register, a soft entrance from silence, a
fast slurred scale, the oboe's low notes tongued at each dynamic. Every note is measured from its
key on the mouthpiece's pitch track (YIN, 1 ms hop):
- ``settle_ms``: the first of 20 frames in a row within 30 c of the note's own steady pitch (its
  last 40 %'s median; the note's equal-tempered pitch if that is > 60 c off, i.e. it never got
  there); nan if never;
- ``wrong_ms``: frames between the key and settling that are voiced and > 150 c off (another
  regime: the octave below, a twelfth, a squeak);
- ``cents``: the steady pitch re equal temperament; ``result``: ok / late (settle > 50 ms, the
  oboe's acceptance bar for a transition, also used for the clarinet) / wrong (steady > 60 c off) /
  silent.

    uv run --extra fast --extra listen python scripts/reed_phrases.py --inst clarinet|oboe
        [--only NAME ...] [--seeds 1 2] [--tag TAG] [--no-audio]
        -> reports/woodwind/phrases/<inst>/ (<phrase>_<dyn>[_<tag>].wav, measures.json)
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from varimu.invented import common  # noqa: E402
from varimu.woodwind import air  # noqa: E402
from varimu.woodwind import clarinet as cl  # noqa: E402
from varimu.woodwind import double_reed as dr  # noqa: E402
from varimu.woodwind import oboe as ob  # noqa: E402
from varimu.woodwind import oboe_design as od  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "phrases"
LATE_MS = 50.0
GAP_S = 0.35  # silence between a phrase's groups

# A phrase: (title, what to listen for, groups). A group is a list of notes played in a row;
# groups are separated by silence. A note: (written name, seconds, "s" slurred into the next /
# "t" tongued / "x" staccato (45 % length) / "w" a swell from pp to the dynamic and back).
# Velocities per dynamic are each instrument's own (``DYN``).
CLARINET = {
    "break_up_slurred": (
        "slurs up across the break (throat or chalumeau to clarion), each pair alone",
        "does the upper note pop out, or growl / sag in the octave below first?",
        [
            [("G4", 0.45, "s"), ("B4", 0.6, "t")],
            [("A4", 0.45, "s"), ("C5", 0.6, "t")],
            [("A#4", 0.45, "s"), ("D5", 0.6, "t")],
            [("G4", 0.45, "s"), ("E5", 0.6, "t")],
            [("F4", 0.45, "s"), ("C5", 0.6, "t")],
            [("E4", 0.45, "s"), ("B4", 0.6, "t")],
        ],
    ),
    "break_down_slurred": (
        "slurs down across the break, each pair alone",
        "does the lower note land cleanly, or squeak up a twelfth / stall?",
        [
            [("B4", 0.45, "s"), ("G4", 0.6, "t")],
            [("C5", 0.45, "s"), ("A4", 0.6, "t")],
            [("D5", 0.45, "s"), ("A#4", 0.6, "t")],
            [("E5", 0.45, "s"), ("G4", 0.6, "t")],
            [("C5", 0.45, "s"), ("F4", 0.6, "t")],
            [("B4", 0.45, "s"), ("E4", 0.6, "t")],
        ],
    ),
    "leaps_slurred": (
        "wide slurred leaps from the chalumeau into the clarion (the Adagio's kind)",
        "the upper note's arrival: immediate, or does it hang in the low register?",
        [
            [("E3", 0.5, "s"), ("B4", 0.7, "t")],
            [("G3", 0.5, "s"), ("D5", 0.7, "t")],
            [("C4", 0.5, "s"), ("G5", 0.7, "t")],
            [("D4", 0.5, "s"), ("A5", 0.7, "t")],
            [("F4", 0.5, "s"), ("C6", 0.7, "t")],
        ],
    ),
    "clarion_tongued_repeats": (
        "repeated tongued eighths on one clarion note (quarter = 120)",
        "each re-attack: clean, or a growl / a late start on each one?",
        [[(n, 0.25, "t")] * 4 for n in ("B4", "D5", "F5", "A5")],
    ),
    "clarion_tongued_scale": (
        "a tongued clarion scale up and down (eighths, quarter = 120)",
        "evenness: which notes start late or rough?",
        [
            [
                (n, 0.25, "t")
                for n in (
                    "B4",
                    "C5",
                    "D5",
                    "E5",
                    "F5",
                    "G5",
                    "A5",
                    "B5",
                    "C6",
                    "B5",
                    "A5",
                    "G5",
                    "F5",
                    "E5",
                    "D5",
                    "C5",
                    "B4",
                )
            ]
        ],
    ),
    "staccato_break": (
        "staccato eighths back and forth across the break",
        "short notes on either side: does each speak in its register?",
        [[(n, 0.25, "x") for n in ("G4", "B4", "A4", "C5", "A#4", "D5", "G4", "B4")]],
    ),
    "fast_slurred_break": (
        "a slurred 16th scale through the break and back (quarter = 120)",
        "a smooth run, or bumps / dropouts at A#4 -> B4 and back?",
        [
            [
                (n, 0.125, "s")
                for n in (
                    "E4",
                    "F4",
                    "G4",
                    "A4",
                    "A#4",
                    "B4",
                    "C5",
                    "D5",
                    "E5",
                    "D5",
                    "C5",
                    "B4",
                    "A#4",
                    "A4",
                    "G4",
                    "F4",
                )
            ]
            + [("E4", 0.4, "t")]
        ],
    ),
    "soft_entrances": (
        "clarion notes entering from silence, held",
        "how long until the note is there; any growl before it?",
        [[(n, 0.9, "t")] for n in ("B4", "D5", "F5", "A5", "C6")],
    ),
    "swell_entrances": (
        "clarion notes swelled from nothing (pp -> the dynamic -> pp)",
        "does the note appear at the start of the swell, or only halfway in?",
        [[(n, 1.6, "w")] for n in ("C5", "E5", "G5")],
    ),
    "chalumeau_control": (
        "the chalumeau tongued and slurred: the register that already works (the control)",
        "the baseline for 'easy' notes",
        [
            [(n, 0.25, "t") for n in ("E3", "G3", "C4", "E4", "C4", "G3", "E3")],
            [(n, 0.25, "s") for n in ("E3", "G3", "C4", "E4", "C4", "G3")] + [("E3", 0.4, "t")],
        ],
    ),
}
OBOE = {
    "low_tongued": (
        "the low notes tongued, each three times (quarter = 100)",
        "flutter or a burble after each tongue; how quickly the pitch steadies",
        [
            [(n, 0.3, "t")] * 3
            for n in ("A#3", "B3", "C4", "C#4", "D4", "D#4", "E4", "F4", "F#4", "G4")
        ],
    ),
    "low_held": (
        "the low notes tongued from silence and held",
        "the attack's first 200 ms, then the held tone: steady or warbling?",
        [[(n, 1.0, "t")] for n in ("A#3", "B3", "C4", "C#4", "D4", "E4", "G4")],
    ),
    "low_slurred_chromatic": (
        "a slurred chromatic scale through the low register, up and back",
        "a smooth line, or flutter on particular notes?",
        [
            [
                (n, 0.3, "s")
                for n in (
                    "A#3",
                    "B3",
                    "C4",
                    "C#4",
                    "D4",
                    "D#4",
                    "E4",
                    "F4",
                    "F#4",
                    "G4",
                    "F#4",
                    "F4",
                    "E4",
                    "D#4",
                    "D4",
                    "C#4",
                    "C4",
                    "B3",
                )
            ]
            + [("A#3", 0.6, "t")]
        ],
    ),
    "low_swells": (
        "swells on the low notes (pp -> the dynamic -> pp)",
        "does the tone hold through the swell, or flutter at the soft ends?",
        [[(n, 1.6, "w")] for n in ("B3", "C4", "C#4", "D4", "F4")],
    ),
    "octave_slurs": (
        "octave slurs up from the low register (the octave key)",
        "the upper note's arrival; any hang on the low one",
        [
            [(lo, 0.45, "s"), (hi, 0.6, "t")]
            for lo, hi in (("C4", "C5"), ("D4", "D5"), ("E4", "E5"), ("G4", "G5"), ("A4", "A5"))
        ],
    ),
    "mid_tongued_scale": (
        "a tongued scale A4 - A5 and back (the control: the register that mostly works)",
        "evenness of the attacks",
        [
            [
                (n, 0.25, "t")
                for n in (
                    "A4",
                    "B4",
                    "C#5",
                    "D5",
                    "E5",
                    "F#5",
                    "G#5",
                    "A5",
                    "G#5",
                    "F#5",
                    "E5",
                    "D5",
                    "C#5",
                    "B4",
                )
            ]
            + [("A4", 0.4, "t")]
        ],
    ),
}
DYN = {
    "clarinet": {"pp": 0.0, "p": 0.12, "mf": 0.25, "f": 0.6},
    "oboe": {"pp": 0.0, "mp": 1 / 3, "mf": 2 / 3, "f": 0.85},
}
PHRASE_DYNS = {
    "clarinet": ("p", "mf"),
    "oboe": ("pp", "mp", "mf", "f"),
}


def concert(inst: str, name: str) -> int:
    return cl.midi_of(name) - cl.WRITTEN_SHIFT if inst == "clarinet" else ob.midi_of(name)


def schedule(inst: str, groups, vel: float):
    """Events, the notes' (midi, t_key, t_end, kind) and the length, from the groups.
    Returns (events, notes, shaped) where shaped lists swells as (midi, t0, t1, vel)."""
    Ev = air.Event if inst == "clarinet" else dr.Event
    t = 0.15
    ev, notes, swells = [], [], []
    for grp in groups:
        for i, (name, dur, kind) in enumerate(grp):
            m = concert(inst, name)
            slur_on = i + 1 < len(grp) and kind == "s"
            length = {"x": 0.45, "t": 0.85, "w": 0.97}.get(kind, 1.0) * dur
            v0 = 0.0 if kind == "w" else vel
            ev.append(Ev(t, m, True, v0))
            if slur_on:
                ev.append(Ev(t + dur + 0.01, m, False))  # the next key is pressed first
            else:
                ev.append(Ev(t + length, m, False))
            notes.append((m, t, t + (dur if slur_on else length), kind))
            if kind == "w":
                swells.append((m, t, t + length, vel))
            t += dur
        t += GAP_S
    return ev, notes, swells, t + 0.2


def controls(inst: str, ev, seconds: float, seed: int, swells):
    if inst == "clarinet":
        ctl = cl.perform(ev, seconds, seed=seed)
        geo = cl.tune(verbose=False)
    else:
        geo = od.main_oboe()
        ctl = od.perform(geo, ev, seconds, seed=seed)
    if swells:
        from varimu.woodwind import dynamics as dy
        from varimu.woodwind import loudness

        shaped = [dy.curve(t0, t1, m, 0.0, marks=f"<>{round(100 * v)}") for m, t0, t1, v in swells]
        if inst == "clarinet":
            ctl = dy.apply(  # the clarinet's law (its swells were on "level" until 2026-12-03)
                ctl, shaped, loudness.clarinet_players_gamma, None, air.LEGATO_BREATH_S
            )
        else:
            emb = dy.oboe_embouchure(geo)
            ctl = dy.apply(ctl, shaped, geo.breath_at, emb, dr.LEGATO_BREATH_S, dr.EMBOUCHURE_S)
    return geo, ctl


def simulate(inst: str, geo, ctl):
    return cl.simulate(geo, ctl) if inst == "clarinet" else od.simulate(geo, ctl)


def measure(mp: np.ndarray, fs: float, notes) -> list[dict]:
    rows = []
    lo = min(air.hz(m) for m, *_ in notes)
    hi = max(air.hz(m) for m, *_ in notes)
    t, f, _ = air.yin_track(mp, fs, fmin=0.4 * lo, fmax=3.2 * hi, frame_s=0.012, hop_s=0.001)
    for m, t0, t1, kind in notes:
        sel = (t >= t0) & (t < t1)
        tt, ff = t[sel], f[sel]
        f_et = air.hz(m)
        n = ff.size
        tail = ff[int(0.6 * n) :]
        steady = float(np.nanmedian(tail)) if np.any(np.isfinite(tail)) else float("nan")
        row = {"midi": m, "t_s": round(t0, 3), "kind": kind}
        if not math.isfinite(steady):
            rows.append(row | {"result": "silent"})
            continue
        c = 1200 * math.log2(steady / f_et)
        row["cents"] = round(c, 1)
        target = steady if abs(c) <= 60 else f_et
        off = np.full(n, np.inf)
        ok = np.isfinite(ff)
        off[ok] = np.abs(1200 * np.log2(ff[ok] / target))
        good = off < 30
        settle = float("nan")
        run = 0
        for i, g in enumerate(good):
            run = run + 1 if g else 0
            if run >= 20:
                settle = 1000 * (tt[i - 19] - t0)
                break
        stop = int(settle) if math.isfinite(settle) else n
        row["settle_ms"] = round(settle, 1)
        row["wrong_ms"] = int(np.sum(ok[:stop] & (off[:stop] > 150)))
        if abs(c) > 60:
            row["result"] = "wrong"
        elif not math.isfinite(settle) or settle > LATE_MS:
            row["result"] = "late"
        else:
            row["result"] = "ok"
        rows.append(row)
    return rows


def render(job) -> dict:
    inst, phrase, dyn, seed, audio, tag, variant = job
    if inst == "clarinet" and variant:
        import clarinet_depth

        clarinet_depth.use_clarinet(variant)
    title, listen, groups = (CLARINET if inst == "clarinet" else OBOE)[phrase]
    ev, notes, swells, seconds = schedule(inst, groups, DYN[inst][dyn])
    geo, ctl = controls(inst, ev, seconds, seed, swells)
    out = simulate(inst, geo, ctl)
    fs2 = air.FS_SIM // 2
    mp = signal.resample_poly(out["mouthpiece"], 1, 2)
    rows = measure(mp, fs2, notes)
    for r in rows:
        r["note"] = (
            cl.name_of(r["midi"] + cl.WRITTEN_SHIFT)
            if inst == "clarinet"
            else ob.name_of(r["midi"])
        )
    take = f"{phrase}_{dyn}" + (f"_s{seed}" if seed != 1 else "") + (f"_{tag}" if tag else "")
    if audio:
        y = signal.resample_poly(out["radiated"], 1, 2)
        common.finish(inst, take, y, root=OUT)
    return {"take": take, "phrase": phrase, "dyn": dyn, "seed": seed, "notes": rows}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--inst", choices=("clarinet", "oboe"), required=True)
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--dyn", nargs="*", default=None)
    ap.add_argument("--seeds", type=int, nargs="*", default=[1, 2])
    ap.add_argument("--tag", default="")
    ap.add_argument("--no-audio", action="store_true")
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument(
        "--clarinet", default="", help="a clarinet_depth.CLARINETS variant (e.g. lv250, swept)"
    )
    args = ap.parse_args()
    phrases = CLARINET if args.inst == "clarinet" else OBOE
    names = args.only or list(phrases)
    dyns = args.dyn or PHRASE_DYNS[args.inst]
    if args.inst == "clarinet":
        if args.clarinet:
            import clarinet_depth

            clarinet_depth.use_clarinet(args.clarinet)
        cl.tune(verbose=False)
    jobs = [
        (args.inst, p, d, s, (not args.no_audio) and s == args.seeds[0], args.tag, args.clarinet)
        for p in names for d in dyns for s in args.seeds
    ]  # fmt: skip
    with Pool(min(args.workers, len(jobs))) as pool:
        res = pool.map(render, jobs)
    out_dir = OUT / args.inst
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"measures{'_' + args.tag if args.tag else ''}.json"
    old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    for r in res:
        old[r["take"]] = r
    path.write_text(json.dumps(old, indent=1), encoding="utf-8")
    for p in names:
        for d in dyns:
            rows = [n for r in res if r["phrase"] == p and r["dyn"] == d for n in r["notes"]]
            bad = [n for n in rows if n["result"] != "ok"]
            st = [n["settle_ms"] for n in rows if math.isfinite(n.get("settle_ms", math.nan))]
            med, worst = (np.median(st), max(st)) if st else (math.nan, math.nan)
            print(
                f"{p:26s} {d:3s} {len(rows) - len(bad):3d}/{len(rows):3d} ok, settle median "
                f"{med:5.1f} ms, worst {worst:6.1f}"
            )
            for n in bad:
                print(
                    f"    {n['note']:4s} t {n['t_s']:6.2f} {n['result']:6s} "
                    f"settle {n.get('settle_ms', '-')} wrong {n.get('wrong_ms', '-')} ms, "
                    f"{n.get('cents', '-')} c"
                )


if __name__ == "__main__":
    main()
