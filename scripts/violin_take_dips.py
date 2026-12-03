"""A take's notes judged by their sound (docs/VIOLIN_HANDOFF.md "Rules": a stroke's start by its
sound): the odd / even harmonic dip per note (``violin_detache.odd_even_profile``, each note's own
f0, onset to the next), pooled per take: median, quartiles and the share over 10 dB (the
Philharmonia violinist's spiccato at 3.9 a second 12.4 dB, 64 % over 10; his staccato 5.5 / 27 %;
his détaché 4.0 / 16 %). Reads a take's ``<name>.json`` (``note_times``) and
``<name>_signals.npz`` (the radiated pressure) as ``violin_meditation.play`` writes them.

    uv run python scripts/violin_take_dips.py TAKE.json [...] [--by-string]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def take_dips(path: Path) -> list[dict]:
    from violin_detache import odd_even_profile

    meta = json.loads(path.read_bytes().decode("utf-8"))
    x = np.load(path.with_name(path.stem + "_signals.npz"))["radiated"]
    fs = 96_000.0
    nt = meta["note_times"]
    out = []
    for k, n in enumerate(nt):
        b = nt[k + 1]["t"] if k + 1 < len(nt) else n["end"] + 0.1
        f0 = 440.0 * 2 ** ((n["midi"] - 69) / 12)
        rows = odd_even_profile(x, fs, f0, [n["t"], b])
        if rows:
            out.append({"midi": n["midi"], "string": n.get("string"), "dip_db": rows[0]["dip_db"]})
    return out


def summary(rows: list[dict]) -> dict:
    d = np.array([r["dip_db"] for r in rows])
    if not d.size:
        return {}
    q = np.percentile(d, (25, 50, 75)).round(1).tolist()
    return {"dip_db_q": q, "over_10_db": round(float(np.mean(d > 10)), 2), "notes": int(d.size)}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("takes", nargs="+", type=Path)
    ap.add_argument("--by-string", action="store_true")
    args = ap.parse_args()
    for p in args.takes:
        rows = take_dips(p)
        line = {"take": p.stem, **summary(rows)}
        if args.by_string:
            line["by_string"] = {
                s: summary([r for r in rows if r["string"] == s])
                for s in sorted({r["string"] for r in rows if r["string"]})
            }
        print(json.dumps(line))


if __name__ == "__main__":
    main()
