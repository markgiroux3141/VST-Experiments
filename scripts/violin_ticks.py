"""Ticks in a take (docs/VIOLIN_PLAN.md "The louré's ticks"): short bursts of the sound above 3 kHz
over their local level, each with its time from the nearest onset and the bow's speed there.

The take's radiated sound (``<take>_signals.npz``) high-passed at 3 kHz, its energy in 2 ms frames,
over the median of the frames within +-50 ms; a burst is a local maximum at least ``--db`` over it,
within 50 dB of the take's loudest frame. Spiccato and tremolo takes burst at every stroke by
nature.

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_ticks.py TAKE [TAKE ...] [--db 6]

(TAKE e.g. reports/violin/portato/takes/portato_0.8)
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfiltfilt

FS = 96_000.0


def bursts(stem: Path, db: float = 6.0) -> list[dict]:
    """The take's bursts: time (s), excess over the local median (dB), the band's level (dB re
    the take's full scale units), the bow's speed (m/s) and the time from the nearest onset (s)."""
    d = np.load(str(stem) + "_signals.npz")
    j = json.loads(Path(str(stem) + ".json").read_text(encoding="utf-8"))
    x = d["radiated"].astype(float)
    v = d["bow_v"].astype(float)
    h = sosfiltfilt(butter(4, 3000, "hp", fs=FS, output="sos"), x)
    fr = int(0.002 * FS)
    m = x.size // fr
    e = 10 * np.log10(np.mean(h[: m * fr].reshape(m, fr) ** 2, axis=1) + 1e-30)
    w = 25
    ref = np.array([np.median(e[max(0, i - w) : i + w + 1]) for i in range(m)])
    ex = e - ref
    t = (np.arange(m) + 0.5) * fr / FS
    on = np.array([n["t"] for n in j.get("note_times", [])], float)
    vf = v[: m * fr].reshape(m, fr).mean(axis=1)
    out = []
    for i in range(1, m - 1):
        if ex[i] > db and ex[i] >= ex[i - 1] and ex[i] >= ex[i + 1] and e[i] > e.max() - 50:
            k = int(np.argmin(np.abs(on - t[i]))) if on.size else None
            out.append(
                {
                    "t_s": round(float(t[i]), 4),
                    "excess_db": round(float(ex[i]), 1),
                    "level_db": round(float(e[i]), 1),
                    "bow_v_m_s": round(float(vf[i]), 3),
                    "from_onset_s": None if k is None else round(float(t[i] - on[k]), 4),
                }
            )
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("takes", nargs="+", help="take stems (without _signals.npz / .json)")
    ap.add_argument("--db", type=float, default=6.0)
    args = ap.parse_args()
    for s in args.takes:
        b = bursts(Path(s), args.db)
        print(f"== {Path(s).name}: {len(b)} bursts > {args.db:g} dB")
        for r in b:
            print(
                f"  t {r['t_s']:7.3f} s  +{r['excess_db']:5.1f} dB  level {r['level_db']:6.1f}"
                f"  bow {r['bow_v_m_s']:+.3f} m/s  from onset {r['from_onset_s']:+.3f} s"
            )


if __name__ == "__main__":
    main()
