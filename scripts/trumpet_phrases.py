"""Phrases on the trumpet with the one-mode lip and Fable's two-dimensional lip
(docs/TRUMPET_PLAN.md; docs/fable/TRUMPET_LIP_FABLE.md). The user: single notes are hard to
judge, phrases aren't.

1. Per lip, a player's lip tension per note (the flute's cells in miniature): the lips' ratio swept
   0.70-1.20 at one breath (OVER x 7 Pa/Hz x f); the chosen ratio is in tune within 20 c, has both
   ratio neighbours speaking (secure), and is closest to Iowa mf's radiated h1-h8 (else the ratio
   nearest in pitch). The player lips each note into tune, as a trumpeter does; the horn and its
   slide are unchanged. Cached in cache/woodwind/trumpet_phrases_<lip>_<key>.json.
2. Three passages, each played by both lips (the same player, valves, tongue and breath):
   - ``study``: the 2026-11-29 study's phrase (tongued fanfare, lip slurs on the open horn, a
     legato chromatic scale, a lip trill, a valve trill, leaps);
   - ``ode``: the Ode to Joy theme (Beethoven, Symphony No. 9), tongued, mostly stepwise on the
     valves;
   - ``bugle``: an open-horn call in the style of Taps (written G4 / C5 / E5 / G5, tongued).
3. The same passages as Iowa's mf notes crossfaded (the real tone on the same notes; the
   articulation is a sample player's, not a trumpeter's).

Writes reports/woodwind/trumpet_phrases/<passage>_<lip>.wav (dry and _plate, -20 LUFS) and
summary.json (the chosen ratios, their pitch and tone per note).

    uv run --extra fast --extra listen python scripts/trumpet_phrases.py [--only ode ...]
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from pathlib import Path

import numpy as np
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.invented import common  # noqa: E402
from varimu.woodwind import bell, brass, lips, study  # noqa: E402
from varimu.woodwind import reference as ref  # noqa: E402
from varimu.woodwind import trumpet as tr  # noqa: E402
from varimu.woodwind import trumpet_lab as lab  # noqa: E402
from varimu.woodwind import trumpet_player as tp  # noqa: E402
from varimu.woodwind.brass import hz  # noqa: E402

_spec = importlib.util.spec_from_file_location("lip2d", ROOT / "scripts" / "trumpet_lip2d_study.py")
lip2d = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lip2d)

LIPS: dict[str, lips.Lip] = {
    "one_mode": lips.Lip(mu=lab.GEO.lip_mu),
    "two_d": lab.LIP,
}  # both on the trumpet's bell (the BEM's radiation, TP6; adopted 2026-12-03)
RATIOS = tuple(round(0.70 + 0.025 * k, 3) for k in range(25))  # 0.70 .. 1.30
OVER = 2.5  # the breath, x 7 Pa/Hz x f (brass.BREATH_OVER maps velocity VEL to it)
VEL = (OVER - brass.BREATH_OVER[0]) / (brass.BREATH_OVER[1] - brass.BREATH_OVER[0])
IN_TUNE_C = 20.0
NAME = "trumpet_phrases"
CACHE = ROOT / "cache" / "woodwind"


def W(name: str) -> int:  # noqa: N802  (written -> concert MIDI)
    return tr.midi_of(name) - tr.WRITTEN_SHIFT


def _cell(args):
    name, m, r = args
    h = lab.blow(LIPS[name], m, r, OVER * 7.0 * hz(m), seconds=0.5, rad=lab.RAD)
    return m, r, h.speaks, h.cents, h.rad.harmonics_db[:8].tolist()


def slots(name: str, workers: int) -> dict[int, dict]:
    """Per concert note: the chosen ratio, its pitch and tone (cached on the lip and the code)."""
    srcs = b"".join(
        (ROOT / p).read_bytes()
        for p in (
            "varimu/woodwind/lips.py",
            "varimu/woodwind/trumpet_lab.py",
            "scripts/trumpet_phrases.py",
        )
    )
    tag = asdict(LIPS[name]) | {"rad": asdict(lab.RAD)}
    # the bell's code too (its BEM keys on its syntax tree)
    srcs += (ROOT / "varimu/woodwind/radiation.py").read_bytes() + bell.code_key().encode()
    key = hashlib.sha256(srcs + json.dumps(tag, sort_keys=True).encode()).hexdigest()
    path = CACHE / f"trumpet_phrases_{name}_{key[:12]}.json"
    if path.exists():
        return {int(k): v for k, v in json.loads(path.read_text(encoding="utf-8")).items()}
    jobs = [(name, m, r) for m in tr.NOTES for r in RATIOS]
    with ProcessPoolExecutor(workers) as ex:
        rows = list(ex.map(_cell, jobs, chunksize=4))
    real = lab.iowa("mf")
    out = {}
    for m in tr.NOTES:
        cells = [x for x in rows if x[0] == m]
        speaks = [x[2] for x in cells]
        best = None
        for k, (_m, r, ok, c, harm) in enumerate(cells):
            if not ok:
                continue
            secure = 0 < k < len(cells) - 1 and speaks[k - 1] and speaks[k + 1]
            if abs(c) <= IN_TUNE_C and m in real:
                tone = float(np.sqrt(np.mean((np.array(harm) - real[m].harmonics_db[:8]) ** 2)))
                cost = tone + (0.0 if secure else 5.0)
            else:
                cost = 100.0 + abs(c) + (0.0 if secure else 5.0)
            if best is None or cost < best[0]:
                best = (cost, r, c, secure)
        out[m] = (
            {"ratio": None}
            if best is None
            else {
                "ratio": best[1],
                "cents": round(best[2], 1),
                "secure": best[3],
                "cost": round(best[0], 2),
            }
        )
        print(f"  {name} written {tr.name_of(m + 2):4s}: {out[m]}", flush=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=1), encoding="utf-8")
    return out


def chart(table: dict[int, dict]) -> brass.Chart:
    def note(m: int):
        entry = tr.CHART.get(m + tr.WRITTEN_SHIFT)
        row = table.get(m)
        if entry is None or row is None or row["ratio"] is None:
            return None
        valves = np.zeros(tr.N_VALVES)
        for v in entry[0]:
            valves[v - 1] = 1.0
        return valves, row["ratio"] * hz(m)

    return brass.Chart(tr.N_VALVES, note, "trumpet valves")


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
    root = study.ROOT
    summary: dict = {"over": OVER, "velocity": round(VEL, 3), "lips": {}, "takes": []}
    tables = {}
    for name in LIPS:
        print(f"lip tensions for {name}:", flush=True)
        tables[name] = slots(name, args.workers)
        rows = [v for v in tables[name].values() if v["ratio"] is not None]
        cents = [v["cents"] for v in rows]
        summary["lips"][name] = {
            "lip": asdict(LIPS[name]),
            "notes_playing": len(rows),
            "of": len(tr.NOTES),
            "cents_rms": round(float(np.sqrt(np.mean(np.square(cents)))), 1),
            "per_note": {tr.name_of(m + 2): v for m, v in tables[name].items()},
        }
    horn, net = lab.net_for()
    phrases = passages()
    # (take suffix, lip, nonlinear bore, breath scale, player): the one-mode lip as before, the
    # trumpet's lip linear and with nonlinear propagation (TP3); the bugle call also at 1.4x the
    # breath (a forte: written G4-G5 ~8-17 kPa), where steepening shows most. At 2x the upper
    # notes reach 15-24 kPa, past where the bore's scheme holds (docs/TRUMPET_PLAN.md TP3).
    # player: "perform" (brass.perform) or "player" (trumpet_player, TP5: the measured habits).
    takes = [
        ("one_mode", "one_mode", 0.0, 1.0, "perform"),
        ("two_d", "two_d", 0.0, 1.0, "perform"),
        ("two_d_nl", "two_d", 1.0, 1.0, "perform"),
        ("two_d_player", "two_d", 0.0, 1.0, "player"),
        ("two_d_nl_player", "two_d", 1.0, 1.0, "player"),
    ]
    loud = [
        ("two_d_f", "two_d", 0.0, 1.4, "perform"),
        ("two_d_nl_f", "two_d", 1.0, 1.4, "perform"),
        ("two_d_nl_f_player", "two_d", 1.0, 1.4, "player"),
    ]
    for pname, phrase in phrases.items():
        if args.only and pname not in args.only:
            continue
        notes = phrase.notes
        seconds = notes[-1][0] + notes[-1][1] + 0.4
        ev = phrase.keys()
        for suffix, name, nl, scale, who in takes + (loud if pname == "bugle" else []):
            if who == "player":
                line = tp.from_phrase(notes)
                ctl = tp.controls(line, chart(tables[name]), seconds, seed=1)
            else:
                ctl = brass.perform(chart(tables[name]), ev, seconds, seed=1)
            ctl.mouth_pa = ctl.mouth_pa * scale
            y = lips.simulate(horn, ctl, LIPS[name], net, nl=nl, radiation=lab.RAD)["radiated"]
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
