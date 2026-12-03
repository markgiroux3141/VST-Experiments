"""The bore's steepening (lips.simulate's ``nl``, varimu/woodwind/steepen.py) on the trumpet:
the checks before ears (docs/TRUMPET_HANDOFF.md, task 1; docs/TRUMPET_PLAN.md, TP3).

- ``--soft``: no damping of the top. Written C4 / G4 / C5 / G5 held at a soft breath (~1.4x
  threshold: ``SOFT_PA``), linear and nonlinear: the 4-8, 8-16 and 16-24 kHz bands at 1 m re the
  total (the steepening should only add, a little, at a soft breath).
- ``--loud``: stable and finite on every note of the phrase table (31 notes, written F#3-C6) at
  breaths up to 25 kPa (Fletcher & Tarnopolsky's player reached 25 kPa on high notes).

    uv run --extra fast --extra listen python scripts/trumpet_nl_check.py [--soft] [--loud]

-> reports/woodwind/trumpet/nl_check/ (soft.json, loud.json). On the trumpet's bell
(``trumpet_lab.RAD``: the BEM's radiation at Iowa's point).
"""

from __future__ import annotations

import argparse
import glob
import json
import math
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.woodwind import brass, lips, radiation  # noqa: E402
from varimu.woodwind import trumpet as tr  # noqa: E402
from varimu.woodwind import trumpet_lab as lab  # noqa: E402
from varimu.woodwind.brass import FS_SIM, Event, hz  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "trumpet" / "nl_check"
BANDS_HZ = ((4000, 8000), (8000, 16000), (16000, 24000))
# Soft but speaking: ~1.4x each note's threshold (7.3 / 7.3 / 7.5 / 8.7 Pa/Hz, TRUMPET_PLAN.md)
SOFT_PA = {"C4": 2500.0, "G4": 3600.0, "C5": 5000.0, "G5": 8500.0}


def ratio_table() -> dict[int, float]:
    # the two_d lip's own tables (not another lip's, e.g. two_d_x15), the newest
    paths = sorted(
        (
            q
            for q in glob.glob(str(ROOT / "cache" / "woodwind" / "trumpet_phrases_two_d_*.json"))
            if re.fullmatch(r"trumpet_phrases_two_d_[0-9a-f]{12}\.json", Path(q).name)
        ),
        key=lambda q: Path(q).stat().st_mtime,
    )
    d = json.loads(Path(paths[-1]).read_text(encoding="utf-8"))
    return {int(k): v["ratio"] for k, v in d.items() if v["ratio"] is not None}


def held(midi: int, ratio: float, p_pa: float, nl: float, seconds: float = 0.6) -> dict:
    valves, _ = tr.note(lab.GEO, midi)
    chart = brass.Chart(tr.N_VALVES, lambda _m: (valves, ratio * hz(midi)), "nl check")
    ev = [Event(0.01, midi, True, 0.5), Event(seconds + 1.0, midi, False)]
    ctl = brass.perform(chart, ev, seconds, ideal=True)
    ctl.mouth_pa = ctl.mouth_pa / max(float(ctl.mouth_pa.max()), 1e-9) * p_pa
    horn, net = lab.net_for()
    return lips.simulate(horn, ctl, lab.LIP, net, nl=nl, radiation=lab.RAD)


def bands(y: np.ndarray) -> list[float]:
    f, pw = signal.welch(y, FS_SIM, nperseg=1 << 13)
    tot = float(np.sum(pw))
    return [
        10 * math.log10(max(float(np.sum(pw[(f >= lo) & (f < hi)])), 1e-30) / tot)
        for lo, hi in BANDS_HZ
    ]


def soft_cell(args):
    name, ratio, p_pa, nl = args
    out = held(lab.written(name), ratio, p_pa, nl)
    y = out["radiated"][int(0.3 * FS_SIM) :]
    return name, nl, bands(y), float(np.std(y))


def loud_cell(args):
    midi, ratio, p_pa = args
    out = held(midi, ratio, p_pa, 1.0, seconds=0.5)
    mp = out["mouthpiece"]
    finite = bool(np.all(np.isfinite(mp)) and np.all(np.isfinite(out["radiated"])))
    f = brass.pitch_hz(mp[int(0.25 * FS_SIM) :], FS_SIM, hz(midi)) if finite else float("nan")
    return {
        "midi": midi,
        "p_kpa": p_pa / 1e3,
        "finite": finite,
        "cup_peak_kpa": float(np.max(np.abs(mp))) / 1e3 if finite else float("nan"),
        "cents": 1200 * math.log2(f / hz(midi)) if np.isfinite(f) else float("nan"),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--soft", action="store_true")
    ap.add_argument("--loud", action="store_true")
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    radiation.bem(lab.RAD)  # the BEM once, before the workers
    if not (a.soft or a.loud):
        a.soft = a.loud = True
    ratios = ratio_table()
    OUT.mkdir(parents=True, exist_ok=True)
    if a.soft:
        jobs = []
        for name, p in SOFT_PA.items():
            for nl in (0.0, 1.0):
                jobs.append((name, ratios[lab.written(name)], p, nl))
        with ProcessPoolExecutor(a.workers) as ex:
            rows = list(ex.map(soft_cell, jobs))
        res = {}
        for name, nl, b, rms in rows:
            res.setdefault(name, {})["nl" if nl else "linear"] = {
                "bands_db": [round(x, 2) for x in b],
                "rms_pa": round(rms, 3),
            }
        for name, r in res.items():
            pairs = zip(r["nl"]["bands_db"], r["linear"]["bands_db"], strict=True)
            d = [round(x - y, 2) for x, y in pairs]
            r["nl_minus_linear_db"] = d
            print(f"{name}: linear {r['linear']['bands_db']}, nl {r['nl']['bands_db']}, diff {d}")
        (OUT / "soft.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    if a.loud:
        jobs = [(m, r, p) for m, r in sorted(ratios.items()) for p in (12e3, 25e3)]
        with ProcessPoolExecutor(a.workers) as ex:
            rows = list(ex.map(loud_cell, jobs))
        bad = [r for r in rows if not r["finite"]]
        for r in rows:
            print(
                f"{r['midi']} {r['p_kpa']:.0f} kPa: finite {r['finite']}, cup peak "
                f"{r['cup_peak_kpa']:.1f} kPa, {r['cents']:+.0f} c"
            )
        print(f"{len(rows) - len(bad)} of {len(rows)} finite")
        (OUT / "loud.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
