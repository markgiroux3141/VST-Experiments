"""Attacks and joins on a lyrical line (docs/TRUMPET_PLAN.md TP5, "Soft playing"): the user heard
the pieces' note changes as "very loud and almost snappy". Measured
(``scripts/trumpet_pieces_tone.py``): each attack overshoots the note's level by 1-2 dB and the
bore's steepening turns that into a 2-8 kHz flash 3-4 dB brighter than the note (URMP's players:
overshoot ~0, flash 0-2 dB; their joins dip 10-14 dB in the Air / Arioso).

The Ode to Joy (trumpet_phrases.py's: every note tongued, 0.04 s gaps) at mf and soft (since
2026-12-03 the door lip's one tension per note, soft the velocity ``trumpet_pieces.SOFT_VEL``),
played with:
- ``sealed``: the tongue seals each gap, the breath built behind it (``Habits()``, the pieces'
  default);
- ``rising``: the breath rises with the tongue instead of behind it (``breath_lead_s`` 0);
- ``legato_X``: a legato tongue of depth X (``Habits.tongue_depth``; the lips buzz on);
- ``breath``: one continuous breath, every note slurred.

Per variant: the joins' dip, overshoot and flash (medians), the notes in tune, the 4-8 kHz band.

    uv run --no-sync python scripts/trumpet_attack_bench.py

-> reports/woodwind/trumpet/attack_bench/ (summary.json, the takes as wav at -20 LUFS).
"""

from __future__ import annotations

import importlib.util
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.invented import common  # noqa: E402
from varimu.performance import articulation as art  # noqa: E402
from varimu.woodwind import lips, study  # noqa: E402
from varimu.woodwind import trumpet_lab as lab  # noqa: E402
from varimu.woodwind import trumpet_player as tp  # noqa: E402
from varimu.woodwind import trumpet_tension as tension  # noqa: E402


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


OUT = ROOT / "reports" / "woodwind" / "trumpet" / "attack_bench"
VARIANTS = {
    "sealed": {},
    "rising": {"breath_lead_s": 0.0},
    "legato_0.7": {"tongue_depth": 0.7},
    "legato_0.5": {"tongue_depth": 0.5},
    "legato_0.3": {"tongue_depth": 0.3},
    "breath": {},
}


def take(args):
    name, dynamic = args
    ph = _load("ph", "trumpet_phrases.py")
    notes = ph.passages()["ode"].notes
    line = tp.from_phrase(notes)
    pc = _load("pc", "trumpet_pieces.py")
    for n in line:
        n.vel = pc.SOFT_VEL if dynamic == "soft" else tension.VEL
    if name == "breath":
        for n in line[1:]:
            n.slurred = True
    habits = replace(tp.LYRICAL, **VARIANTS[name])
    seconds = tp.seconds_of(line)
    ctl = tp.controls(line, tension.chart(), seconds, habits, seed=1)
    horn, net = lab.net_for()
    y = lips.simulate(horn, ctl, lab.LIP, net, nl=1.0, radiation=lab.RAD)["radiated"]
    return name, dynamic, study.to48(y), [art.NoteIn(n.onset_s, n.midi, n.dur_s) for n in line]


def main() -> None:
    tt = _load("tt", "trumpet_pieces_tone.py")
    jobs = [(v, d) for d in ("mf", "soft") for v in VARIANTS]
    with ProcessPoolExecutor(6) as ex:
        rows = list(ex.map(take, jobs))
    OUT.mkdir(parents=True, exist_ok=True)
    res = {}
    fs = common.FS
    for name, dynamic, y, notes in rows:
        t = tt.transitions(y, fs, notes)
        tones = tt.held(y, fs, notes)
        band = float(np.median([x.bands_db[2] for v in tones.values() for x in v]))
        meas = art.measure(y, fs, notes)
        cents = [r.cents for r in meas if np.isfinite(r.cents)]
        res[f"{dynamic}_{name}"] = {
            **{k: v["median"] for k, v in t.items()},
            "band_4_8k_db": round(band, 1),
            "cents_sd": round(float(np.std(cents)), 1),
            "transitions": art.summary(meas)["transitions"],
        }
        common.finish("attack_bench", f"ode_{dynamic}_{name}", y, root=OUT.parent)
        r = res[f"{dynamic}_{name}"]
        keys = ("dip_db", "overshoot_db", "flash_db", "band_4_8k_db", "cents_sd")
        nums = " ".join(f"{k} {r[k]:6.1f}" for k in keys)
        print(f"{dynamic:4s} {name:11s} {nums}  {r['transitions']}")
    (OUT / "summary.json").write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
