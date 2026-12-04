"""Phrases on the trumpet, played by its player (docs/TRUMPET_PLAN.md, TP5: the habits measured
on URMP's and PHENICX's trumpeters, ``varimu.woodwind.trumpet_player``). The user: single notes
are hard to judge, phrases aren't.

1. Per note, a player's lip tension (``varimu.woodwind.trumpet_tension``, cached).
2. Three passages:
   - ``study``: the 2026-11-29 study's phrase (tongued fanfare, lip slurs on the open horn, a
     legato chromatic scale, a lip trill, a valve trill, leaps);
   - ``ode``: the Ode to Joy theme (Beethoven, Symphony No. 9), tongued, mostly stepwise on the
     valves;
   - ``bugle``: an open-horn call in the style of Taps (written G4 / C5 / E5 / G5, tongued).
   Each with the linear bore (``_two_d_player``) and the steepening (``_two_d_nl_player``); the
   bugle also as a forte (``_two_d_nl_f_player``).
3. The same passages as Iowa's mf notes crossfaded (the real tone on the same notes; the
   articulation is a sample player's, not a trumpeter's).

The old player (``brass.perform``) and its takes are gone since 2026-12-03 (the user, of the new
player: "sounding pretty good"; the better one becomes the default).

Writes reports/woodwind/trumpet_phrases/<passage>_<take>.wav, <take>_plate.wav (through the EMT
140, 30 % wet), both at -20 LUFS, and summary.json (the lip tensions, per note).

    uv run --extra fast --extra listen python scripts/trumpet_phrases.py [--only ode ...]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.invented import common  # noqa: E402
from varimu.woodwind import lips, study  # noqa: E402
from varimu.woodwind import reference as ref  # noqa: E402
from varimu.woodwind import trumpet as tr  # noqa: E402
from varimu.woodwind import trumpet_lab as lab  # noqa: E402
from varimu.woodwind import trumpet_player as tp  # noqa: E402
from varimu.woodwind import trumpet_tension as tension  # noqa: E402

VEL = tension.VEL
NAME = "trumpet_phrases"
# (take suffix, nonlinear bore, velocity): the trumpet (the door lip since 2026-12-03) with the
# linear bore and with nonlinear propagation (TP3), at mf; the bugle call also at f, where the
# steepening shows most.
TAKES = (("linear", 0.0, VEL), ("nl", 1.0, VEL))
LOUD = (("nl_f", 1.0, lab.DYNAMICS["f"]),)


def W(name: str) -> int:  # noqa: N802  (written -> concert MIDI)
    return tr.midi_of(name) - tr.WRITTEN_SHIFT


def require_plate() -> None:
    """The plate versions need the EMT 140's cached response (common.plate_response)."""
    if not common.plate_response().size:
        raise SystemExit(
            "no EMT 140 response in cache/drums/: run scripts/drum_study.py once (its "
            "plate_response(96000)) so the _plate versions can be written"
        )


def passages() -> dict[str, study.Phrase]:
    fanfare = [W(n) for n in ("C4", "E4", "G4", "C5", "G4", "C5")]
    slurs = [W(n) for n in ("C4", "G4", "C5", "E5", "G5", "E5", "C5", "G4", "C4")]
    scale = [W(n) for n in ("C4", "C#4", "D4", "D#4", "E4", "F4", "F#4", "G4",
                            "G#4", "A4", "A#4", "B4", "C5")]  # fmt: skip
    st = (
        study.Phrase()
        .detached(fanfare, 0.16, 0.06, VEL)
        .rest(0.2)
        .legato(slurs, 0.2, VEL)
        .rest(0.25)
        .legato(scale + scale[-2::-1], 0.12, VEL)
        .rest(0.25)
        .legato([W("C5"), W("E5")] * 5, 0.08, VEL)
        .rest(0.2)
        .legato([W("E5"), W("F5")] * 5, 0.08, VEL)
        .rest(0.2)
        .legato([W("C4"), W("C5"), W("F#3"), W("G5")], 0.35, VEL)
        .hold_last(1.0)
    )
    # Ode to Joy, written in C (concert Bb), a crotchet 0.42 s, notes tongued with a short gap.
    q = 0.42
    ode_notes = [
        ("E4", 1), ("E4", 1), ("F4", 1), ("G4", 1), ("G4", 1), ("F4", 1), ("E4", 1), ("D4", 1),
        ("C4", 1), ("C4", 1), ("D4", 1), ("E4", 1), ("E4", 1.5), ("D4", 0.5), ("D4", 2),
        ("E4", 1), ("E4", 1), ("F4", 1), ("G4", 1), ("G4", 1), ("F4", 1), ("E4", 1), ("D4", 1),
        ("C4", 1), ("C4", 1), ("D4", 1), ("E4", 1), ("D4", 1.5), ("C4", 0.5), ("C4", 2),
    ]  # fmt: skip
    ode = study.Phrase()
    for n, beats in ode_notes:
        ode.detached([W(n)], beats * q - 0.04, 0.04, VEL)
    # An open-horn call in the style of Taps (short-short-long groups), every note tongued.
    groups = [
        ("G4", "G4", "C5"), ("G4", "C5", "E5"), ("G4", "C5", "E5"), ("G4", "C5", "E5"),
        ("C5", "E5", "G5"), ("E5", "C5", "G4"), ("G4", "G4", "C5"),
    ]  # fmt: skip
    bugle = study.Phrase()
    for k, (a, b, c) in enumerate(groups):
        long = 1.6 if k in (0, 1, 4, 6) else 0.6
        bugle.detached([W(a)], 0.42, 0.03, VEL).detached([W(b)], 0.13, 0.03, VEL)
        bugle.detached([W(c)], long, 0.35 if long > 1 else 0.08, VEL)
    return {"study": st, "ode": ode, "bugle": bugle}


def iowa_phrase(phrase: study.Phrase) -> np.ndarray:
    """Iowa's mf notes crossfaded in the phrase's places (the middle of each recorded note)."""
    cut = {}
    for octave in ref.TRUMPET.octaves:
        cut.update(ref.notes("mf", octave, ref.TRUMPET))
    notes = phrase.notes
    seconds = notes[-1][0] + notes[-1][1] + 0.4
    n = int(seconds * common.FS)
    out = np.zeros(n + common.FS)
    xf = int(0.012 * common.FS)
    for s, d, m, _v, _lg in notes:
        y = signal.resample_poly(cut[m], 160, 147)
        seg = y[: int((d + 0.012) * common.FS)].copy()
        seg[:xf] *= np.linspace(0, 1, xf)
        seg[-xf:] *= np.linspace(1, 0, xf)
        k = int(s * common.FS)
        out[k : k + seg.size] += seg
    return out[:n]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", nargs="*", choices=["study", "ode", "bugle"])
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    require_plate()
    root = study.ROOT
    print("lip tensions:", flush=True)
    table = tension.table()
    rows = [v for v in table.values() if v["ratio"] is not None]
    cents = [v["cents"] for v in rows]
    summary: dict = {
        "velocity": round(VEL, 3),
        "lip": {
            "notes_playing": len(rows),
            "of": len(tr.NOTES),
            "cents_rms": round(float(np.sqrt(np.mean(np.square(cents)))), 1),
            "per_note": {tr.name_of(m + 2): v for m, v in table.items()},
        },
        "takes": [],
    }
    horn, net = lab.net_for()
    chart = tension.chart(table)
    for pname, phrase in passages().items():
        if args.only and pname not in args.only:
            continue
        notes = phrase.notes
        seconds = notes[-1][0] + notes[-1][1] + 0.4
        for suffix, nl, vel in TAKES + (LOUD if pname == "bugle" else ()):
            line = tp.from_phrase(notes)
            for n in line:
                n.vel = vel
            ctl = tp.controls(line, chart, seconds, seed=1)
            y = lips.simulate(horn, ctl, lab.LIP, net, nl=nl, radiation=lab.RAD)["radiated"]
            take = f"{pname}_{suffix}"
            summary["takes"].append(common.finish(NAME, take, study.to48(y), root=root))
            print(f"  {take}", flush=True)
        summary["takes"].append(
            common.finish(NAME, f"{pname}_iowa_samples", iowa_phrase(phrase), root=root)
        )
    path = root / NAME / "summary.json"
    path.write_text(json.dumps(summary, indent=1, default=lambda x: None), encoding="utf-8")
    print(f"-> {path.parent}")


if __name__ == "__main__":
    main()
