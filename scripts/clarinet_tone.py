"""The clarinet's tone against real clarinets (docs/WOODWIND_PLAN.md, "Tone").

Blows nine notes across the three registers steadily and measures them as the Iowa MIS
recordings are measured (``varimu.woodwind.reference.tone``): harmonic levels h1-h12 re
the strongest, the energy share per band, the centroid in harmonics. Prints per-note
differences and a score (rms dB over harmonics and bands) against one dynamic.

    uv run python scripts/clarinet_tone.py [--dyn mf] [--gamma 0.45] [--set NAME=VALUE ...]

``--gamma``: the blowing pressure / p_M for every note (else velocity 0.5 through
air.BREATH_GAMMA). ``--set``: an air.py constant for this run (an experiment).
``--ab``: also write reports/woodwind/clarinet/vs_iowa_<dyn>.wav: each note real (Iowa,
the middle of the held note) then the model (as long, from 0.4 s into a tongued note),
every segment at -20 LUFS (needs the listen extra).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from varimu.woodwind import air  # noqa: E402
from varimu.woodwind import clarinet as cl  # noqa: E402
from varimu.woodwind import reference as ref  # noqa: E402

NOTES = (50, 55, 60, 64, 67, 69, 72, 76, 79)  # concert: written E3 A3 D4 F#4 A4 B4 D5 F#5 A5
H = 12


def model_tones(geo: cl.Geometry, vel: float, law: str = "players") -> dict[int, ref.Tone]:
    out = {}
    for m in NOTES:
        o = cl.blow(geo, m, seconds=0.6, vel=vel, law=law)
        y = o["radiated"][int(0.3 * air.FS_SIM) :]
        out[m] = ref.tone(y, air.FS_SIM, air.hz(m))
    return out


def score(model: dict[int, ref.Tone], real: dict[int, ref.Tone], verbose: bool) -> dict:
    dh, db = [], []
    for m in NOTES:
        a, b = model[m], real[m]
        h = a.harmonics_db[:H] - b.harmonics_db[:H]
        h = np.clip(h, -30, 30)  # a missing harmonic shouldn't dominate
        d = a.bands_db - b.bands_db
        dh.append(h)
        db.append(d)
        if verbose:
            print(
                f"  {cl.name_of(m + 2):4s} h1-8 {a.harmonics_db[:8].round(0)} "
                f"real {b.harmonics_db[:8].round(0)}  bands {a.bands_db.round(0)} "
                f"real {b.bands_db.round(0)}  centroid {a.centroid_h:.2f} / {b.centroid_h:.2f}"
            )
    dh, db = np.array(dh), np.array(db)
    return {
        "harmonics_rms_db": round(float(np.sqrt(np.mean(dh**2))), 2),
        "bands_rms_db": round(float(np.sqrt(np.mean(db**2))), 2),
        "bands_mean_diff_db": db.mean(axis=0).round(1).tolist(),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dyn", default="mf", choices=["pp", "mf", "ff"])
    ap.add_argument("--gamma", type=float)
    ap.add_argument("--vel", type=float, default=0.5)
    ap.add_argument("--set", nargs="*", default=[])
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--ab", action="store_true")
    ap.add_argument("--vents", default="designed", help="clarinet.use_vents: designed | y250")
    ap.add_argument("--throat", default="rh_down", help="clarinet.THROAT: rh_down | open")
    args = ap.parse_args()
    cl.use_vents(args.vents, args.throat)
    for kv in args.set:
        k, v = kv.split("=")
        setattr(air, k, type(getattr(air, k))(float(v)))
    law = "players"
    if args.gamma is not None:  # air.perform's own law at that gamma
        air.BREATH_GAMMA = (args.gamma, args.gamma)
        law = "linear"
    geo = cl.tune(verbose=False)
    real = ref.reference_tones(args.dyn)
    s = score(model_tones(geo, args.vel, law), real, not args.quiet)
    print(json.dumps({"set": args.set, "gamma": args.gamma, "dyn": args.dyn} | s))
    if args.ab:
        write_ab(geo, args.dyn, args.vel)


def write_ab(geo: cl.Geometry, dyn: str, vel: float) -> None:
    import soundfile as sf
    from scipy import signal

    from varimu.invented import common

    fs = common.FS
    gap = np.zeros(int(0.25 * fs))
    parts = []
    real = {}
    for octave in ref.OCTAVES:
        real.update(ref.notes(dyn, octave))
    for m in NOTES:
        r = signal.resample_poly(real[m], fs, 44100)[: int(1.2 * fs)]
        ev = [cl.Event(0.02, m, True, vel), cl.Event(1.22, m, False)]
        y = cl.simulate(geo, cl.perform(ev, 1.35))["radiated"]
        y = signal.resample_poly(y, fs, air.FS_SIM)
        y = y[int(0.4 * fs) : int(0.4 * fs) + r.size]  # steady, as the real excerpt
        for z in (r, y):
            z = z * common.loudness_gain(z)
            fade = int(0.01 * fs)
            z[:fade] *= np.linspace(0, 1, fade)
            z[-fade:] *= np.linspace(1, 0, fade)
            parts += [z, gap]
        parts.append(gap)
    out = np.concatenate(parts)
    out *= min(1.0, 0.99 / np.max(np.abs(out)))
    path = common.REPO / "reports" / "woodwind" / "clarinet" / f"vs_iowa_{dyn}.wav"
    sf.write(path, out.astype(np.float32), fs, subtype="FLOAT")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
