"""The oboe's third octave (C#6-F6): the main oboe's top notes played, and the search that
found them.

    uv run --extra listen python scripts/oboe_high_notes.py            # render the main oboe's top
    uv run --extra listen python scripts/oboe_high_notes.py --search   # redo the fingering search

``--search`` puts every one of the Woodwind Fingering Guide's third-octave "Basic" fingerings
(web: http://www.wfg.woodwind.org/oboe/ob_bas_3.html; legend ob_fing.html: 0 = the
half-hole, I = the thumb's octave key) on the design candidate CANDIDATE's tube, unchanged,
and searches each one's embouchure (the 40 cells) at mf with the reed's own lips and the dark
lips: reports/woodwind/oboe/design/high_notes.json (what ``oboe_design_study.py --freeze``
reads). As this model's controls (``oboe.CONTROLS``; the inferred keywork of ``oboe.py``):
  C#6  -23|1-- C          L2 L3 R1 C
  D6   023|--- C          HH L2 L3 C
  D6   023|-2- C          HH L2 L3 R2 C            ("good intonation")
  D#6  023|-23 Eb         HH L2 L3 R2 R3 Eb
  D#6  023B|-23           HH L2 L3 B R2 R3
  E6   I 023 G# Eb|-23    Oct1 HH L2 L3 G# Eb R2 R3
  E6   I 02-|---          Oct1 HH L2
  F6   I 02- G# Eb|-23    Oct1 HH L2 G# Eb R2 R3
The render plays the main oboe (``oboe_design.main_oboe()``: one fingering per note,
``oboe_design.THIRD_OCTAVE``) from A5 to F6, each note held: reports/woodwind/oboe/
high_notes.wav.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from varimu.invented import common  # noqa: E402
from varimu.woodwind import double_reed as dr  # noqa: E402
from varimu.woodwind import oboe as ob  # noqa: E402
from varimu.woodwind import oboe_design as od  # noqa: E402
from varimu.woodwind import study  # noqa: E402

CANDIDATE = "v0p0756_lips2_held_pp"  # the dark reed (the user's choice), for --search
H = ("HH", "L2", "L3")
FINGERINGS = [  # (label, note, controls)
    ("C#6 -23|1-- C", "C#6", ("L2", "L3", "R1", "C")),
    ("D6 023|--- C", "D6", H + ("C",)),
    ("D6 023|-2- C", "D6", H + ("R2", "C")),
    ("D#6 023|-23 Eb", "D#6", H + ("R2", "R3", "Eb")),
    ("D#6 023B|-23", "D#6", H + ("B", "R2", "R3")),
    ("E6 I 023 G# Eb|-23", "E6", ("Oct1",) + H + ("G#", "Eb", "R2", "R3")),
    ("E6 I 02-|---", "E6", ("Oct1", "HH", "L2")),
    ("F6 I 02- G# Eb|-23", "F6", ("Oct1", "HH", "L2", "G#", "Eb", "R2", "R3")),
]
LIPS = {"own": None, "dark": (6000.0, 0.5)}
TOP = ("A5", "A#5", "B5", "C6", "C#6", "D6", "D#6", "E6", "F6")
HOLD_S = 1.2


def with_fingering(geo: od.Oboe, note: str, controls: tuple) -> od.Oboe:
    return replace(geo, extra=((ob.midi_of(note), controls),))


def passive(geo: od.Oboe, note: str) -> dict:
    """The tube alone: the resonance nearest the note (cents) and its |Z| re the strongest."""
    m = ob.midi_of(note)
    f = np.geomspace(300.0, 3400.0, 1500)
    z = od.input_impedance(geo, f, geo.keys().fingering(m)[None, :])[0]
    pk = od.peaks(z, f, floor=0.02)
    near = od.nearest(pk, dr.hz(m), 400.0)
    top = max(p[1] for p in pk)
    return {
        "resonance_c": None if near is None else round(od.cents(near[0], dr.hz(m)), 1),
        "resonance_rel": None if near is None else round(near[1] / top, 2),
        "peaks_hz": [round(p[0]) for p in pk[:8]],
    }


def _cell(args):
    geo, m, f, pm, lip = args
    g = replace(geo, reed_hz=f, p_m_pa=pm, slots=(), pp_slots=(), lips=((m, *lip),) if lip else ())
    hz, off = od.played(g, m)
    if not np.isfinite(hz):
        return None
    return round(od.cents(hz, dr.hz(m)), 1), round(off, 1)


def search() -> None:
    import oboe_design_study as ods

    rec = json.loads((ods.OUT / "rounds.json").read_text())[CANDIDATE][-1]
    geo0 = ods.geometry_of(rec)
    variants = [(lab, note, with_fingering(geo0, note, c)) for lab, note, c in FINGERINGS]
    results = {lab: {"note": note, "passive": passive(g, note)} for lab, note, g in variants}
    jobs, keys = [], []
    for lab, note, g in variants:
        m = ob.midi_of(note)
        for ln, lip in LIPS.items():
            for pm in ob.SLOT_PM:
                for f in ob.SLOT_HZ:
                    jobs.append((g, m, f, pm, lip))
                    keys.append((lab, ln, f, pm))
    with Pool(14) as p:
        res = p.map(_cell, jobs)
    for (lab, ln, f, pm), r in zip(keys, res, strict=True):
        d = results[lab].setdefault(ln, {"cells": [], "best": None})
        if r is None:
            continue
        c, off = r
        d["cells"].append([f, pm, c, off])
        clean = off <= od.ACCEPT["periodic_mf_db"] and abs(c) < 150
        if clean and (d["best"] is None or abs(c) < abs(d["best"][2])):
            d["best"] = [f, pm, c, off]
    for lab, d in results.items():
        line = f"{lab}: tube {d['passive']['resonance_c']} c"
        for ln in LIPS:
            n_clean = sum(1 for _, _, c, off in d[ln]["cells"] if off <= -18 and abs(c) < 150)
            line += f"; {ln} lips: {n_clean} clean cells, best {d[ln]['best']}"
        print(line, flush=True)
    path = ods.OUT / "high_notes.json"
    path.write_text(json.dumps({"candidate": CANDIDATE, "fingerings": results}, indent=1))
    print(f"wrote {path}", flush=True)


def _hold(args):
    geo, m = args
    ev = [dr.Event(0.05, m, True, 2 / 3), dr.Event(0.05 + HOLD_S, m, False)]
    out = od.simulate(geo, od.perform(geo, ev, HOLD_S + 0.4))
    return study.to48(out["radiated"])


def render() -> None:
    geo = od.main_oboe()
    with Pool(len(TOP)) as p:
        audio = p.map(_hold, [(geo, ob.midi_of(n)) for n in TOP])
    gap = np.zeros(int(0.35 * common.FS))
    y = np.concatenate([np.concatenate([a, gap]) for a in audio])
    order = [n + (f" {od.THIRD_OCTAVE[n][0]}" if n in od.THIRD_OCTAVE else "") for n in TOP]
    common.finish("oboe", "high_notes", y, {"order": order}, root=study.ROOT)
    print("high_notes:", order, flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--search", action="store_true", help="redo the fingering search")
    args = ap.parse_args()
    search() if args.search else render()


if __name__ == "__main__":
    main()
