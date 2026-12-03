"""A portato's separation (docs/VIOLIN_PLAN.md "Portato as a louré"): the level dip at each note
change, between the Philharmonia violinist's slurred phrases (``arco-legato``, no separation) and
his separately bowed held ones (``arco-tenuto``), against the model's portato (notes under a slur
with dots, ``player.PORTATO_MIN_SPEED`` the share of the speed the bow keeps between them: 0 it
stops, session 10's), its legato and its tenuto, on the same kind of line. No recording has a
louré itself (Galamian's: the notes separated by a swell and ebb of the bow, not stopped): the
violinist's legato and tenuto bracket it.

A note change in a recording is where its pitch track (YIN, 10 ms hops, median-filtered) moves by
more than half a semitone and holds; in the model, the score's note times. The dip: the lowest 10
ms level within 60 ms either side of the change, against the median level over the 60-160 ms
after it (dB, negative = a dip).

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_portato.py reference | model [--workers 6]

-> reports/violin/portato/{reference,model}.json
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "violin" / "portato"
sys.path.insert(0, str(ROOT / "scripts"))
SPEEDS = (0.0, 0.3, 0.6)


def dips(x: np.ndarray, fs: float, changes: list[float]) -> list[float]:
    from varimu.violin import philharmonia as ph

    t, db = ph.envelope_db(x, fs, win_s=0.01, hop_s=0.002)
    out = []
    for c in changes:
        near = (t > c - 0.06) & (t < c + 0.06)
        after = (t > c + 0.06) & (t < c + 0.16)
        if near.sum() < 5 or after.sum() < 5:
            continue
        out.append(round(float(db[near].min() - np.median(db[after])), 2))
    return out


def pitch_changes(x: np.ndarray, fs: float) -> list[float]:
    """Where the median-filtered pitch track moves by half a semitone and holds 60 ms."""
    from scipy.signal import medfilt

    from varimu.woodwind.air import yin_track

    t, f, _ = yin_track(x, fs, fmin=150.0, fmax=2500.0, frame_s=0.03, hop_s=0.01)
    ok = np.isfinite(f) & (f > 0)
    if ok.sum() < 20:
        return []
    m = np.full(f.size, np.nan)
    m[ok] = 12 * np.log2(f[ok] / 440.0)
    m = np.interp(np.arange(m.size), np.flatnonzero(ok), m[ok])
    m = medfilt(m, 7)
    out = []
    k = 0
    while k + 6 < m.size:
        if abs(m[k + 1] - m[k]) > 0.5 and abs(m[min(k + 7, m.size - 1)] - m[k]) > 0.5:
            out.append(float(t[k + 1]))
            k += 8
        else:
            k += 1
    return out


def reference() -> dict:
    from varimu.violin import philharmonia as ph

    res = {}
    for tech in ("arco-legato", "arco-tenuto"):
        d = []
        for s in ph.samples(tech):
            if s.dynamic not in ("mezzo-forte", "mezzo-piano"):
                continue
            x, fs = ph.load(s)
            d += dips(x, fs, pitch_changes(x, fs))
        res[tech] = d
    return res


# the line: violin_timbre.PHRASE (D major up and back), eighths at 100 bpm, in slurred fours
TEMPO_BPM = 100.0


def _piece(kind: str):
    from violin_timbre import PHRASE

    from varimu.violin import score

    line = PHRASE + PHRASE[-2::-1]
    rows, k = [], 0
    for b in range(0, len(line), 8):
        notes = []
        for n in line[b : b + 8]:
            stroke = k // 4 if kind in ("portato", "legato") else k
            flags = "." if kind == "portato" else ("t" if kind == "tenuto" else "")
            notes.append((n, 0.5, stroke, flags))
            k += 1
        rows.append((len(rows) + 1, notes))
    return score.Piece(rows, [(1, 0, 0.5), (len(rows) + 1, 0, 0.5)], TEMPO_BPM)


def _model(job) -> dict:
    kind, speed = job
    import violin_meditation as vm

    from varimu.violin import player

    player.PORTATO_MIN_SPEED = speed
    pc = _piece(kind)
    name = f"{kind}" + (f"_{speed:g}" if kind == "portato" else "")
    res = vm.play(pc, (1, len(pc.score)), name, OUT / "takes")
    x = np.load(OUT / "takes" / f"{name}_signals.npz")["radiated"]
    nt = res["note_times"] if "note_times" in res else []
    # the changes inside a stroke (a slur's) or between strokes (tenuto): every note's start but
    # the first
    changes = [n["t"] for n in nt[1:]]
    return {"kind": kind, "speed": speed, "dips_db": dips(x, 96_000.0, changes)}


def _q(v: list[float]) -> list:
    return [round(float(a), 1) for a in np.percentile(v, (25, 50, 75))] + [len(v)] if v else []


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("what", choices=["reference", "model"])
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--speeds", type=float, nargs="*", default=list(SPEEDS))
    ap.add_argument("--only-portato", action="store_true", help="model: no legato / tenuto")
    ap.add_argument("--name", default=None)
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if args.what == "reference":
        res = reference()
        summ = {k: _q(v) for k, v in res.items()}
    else:
        jobs = [("portato", s) for s in args.speeds]
        if not args.only_portato:
            jobs += [("legato", 0.0), ("tenuto", 0.0)]
        with ProcessPoolExecutor(args.workers) as ex:
            rows = list(ex.map(_model, jobs))
        res = {"rows": rows}
        summ = {f"{r['kind']}_{r['speed']:g}": _q(r["dips_db"]) for r in rows}
    res["summary"] = summ
    (OUT / f"{args.name or args.what}.json").write_bytes(json.dumps(res, indent=1).encode("utf-8"))
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
