"""The string driving the bow's stick modes (docs/VIOLIN_PLAN.md "The stick's modes").

``probe``: the stick's modulation of the bow force (relative rms over the note, ``engine.Stick``)
on a few of the violinist's weak-tone notes (sul ponticello, a natural harmonic) and the same
pitches' ordinary notes, per coupling gain (``violin.STICK_GAIN_PER_N``): does irregular slipping
drive the stick harder than Helmholtz motion? The open-loop bound (``player.STICK_NOISE`` on the
techniques only) needed ~0.3 to reach the violinist's noise between harmonics.

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_stick.py probe [--gains 0.3 1 3]

-> reports/violin/stick/probe.json
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "violin" / "stick"
sys.path.insert(0, str(ROOT / "scripts"))

PROBE = [
    ("ponticello", "G3", "piano"),
    ("normal", "G3", "piano"),
    ("ponticello", "B4", "mezzo-forte"),
    ("normal", "B4", "mezzo-forte"),
    ("natural", "E6", "mezzo-forte"),
    ("normal", "E6", "mezzo-forte"),
]


def _run(job):
    kind, note, dyn, gain = job
    import violin_articulations as va

    r = va._note_run((kind, note, dyn, [f"violin.STICK_GAIN_PER_N={gain}"], 1))
    r.pop("_wav", None)
    return {
        "kind": kind,
        "note": note,
        "dynamic": dyn,
        "gain": gain,
        "stick_rms": r.get("stick_rms"),
        "motion": r.get("motion"),
    }


def probe(gains: list[float], workers: int) -> list[dict]:
    jobs = [(k, n, d, g) for g in gains for k, n, d in PROBE]
    with ProcessPoolExecutor(workers) as ex:
        res = list(ex.map(_run, jobs))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "probe.json").write_bytes((json.dumps(res, indent=1) + "\n").encode("utf-8"))
    for r in res:
        print(r)
    return res


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["probe"])
    ap.add_argument("--gains", type=float, nargs="+", default=[0.3, 1.0, 3.0])
    ap.add_argument("--workers", type=int, default=7)
    args = ap.parse_args()
    probe(args.gains, args.workers)


if __name__ == "__main__":
    main()
