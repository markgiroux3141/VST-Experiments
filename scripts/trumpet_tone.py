"""The trumpet's tone against a real trumpet (docs/WOODWIND_PLAN.md, "The trumpet").

Blows ten notes across the partials steadily and measures them as the Iowa MIS Bach
180S37 recordings are measured (``varimu.woodwind.reference.tone``): harmonic levels
h1-h12 re the strongest, the energy share per band, the centroid in harmonics. Prints
per-note differences and a score (rms dB over harmonics and bands) against one dynamic.

    uv run python scripts/trumpet_tone.py [--dyn mf] [--vel 0.5] [--set NAME=VALUE ...]

``--set``: a brass.py constant for this run (an experiment). ``--ab``: also write
reports/woodwind/trumpet/vs_iowa_<dyn>.wav: each note real (Iowa, the middle of the held
note) then the model (as long, from 0.4 s into a tongued note), each at -20 LUFS.
``--real``: print the recordings' own figures per dynamic and stop.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from varimu.woodwind import brass  # noqa: E402
from varimu.woodwind import reference as ref  # noqa: E402
from varimu.woodwind import trumpet as tr  # noqa: E402

# Concert MIDI: written F#3 (1+2+3), Bb3 (1), C4, E4 (1+2), G4, Bb4 (1), C5, E5, G5, C6.
NOTES = (52, 56, 58, 62, 65, 68, 70, 74, 77, 82)
H = 12


def model_tones(geo: tr.Geometry, vel: float, sets: dict | None = None) -> dict[int, ref.Tone]:
    """``sets``: brass.py constants for this run (applied in each worker)."""
    rows = tr.pmap(_one, [(geo, m, vel, sets or {}) for m in NOTES], 5)
    return dict(zip(NOTES, rows, strict=True))


def apply_sets(sets: dict) -> None:
    for k, v in sets.items():
        setattr(brass, k, type(getattr(brass, k))(v))


def _one(args) -> ref.Tone:
    geo, m, vel, sets = args
    apply_sets(sets)
    o = tr.blow(geo, m, seconds=0.7, vel=vel)
    y = o["radiated"][int(0.35 * brass.FS_SIM) :]
    return ref.tone(y, brass.FS_SIM, brass.hz(m))


def score(model: dict[int, ref.Tone], real: dict[int, ref.Tone], verbose: bool) -> dict:
    dh, db = [], []
    for m in NOTES:
        a, b = model[m], real[m]
        h = np.clip(a.harmonics_db[:H] - b.harmonics_db[:H], -30, 30)
        d = a.bands_db - b.bands_db
        dh.append(h)
        db.append(d)
        if verbose:
            print(
                f"  {tr.name_of(m + 2):4s} h1-8 {a.harmonics_db[:8].round(0)} "
                f"real {b.harmonics_db[:8].round(0)}  bands {a.bands_db.round(0)} "
                f"real {b.bands_db.round(0)}  centroid {a.centroid_h:.2f} / {b.centroid_h:.2f}"
            )
    dh, db = np.array(dh), np.array(db)
    return {
        "harmonics_rms_db": round(float(np.sqrt(np.mean(dh**2))), 2),
        "bands_rms_db": round(float(np.sqrt(np.mean(db**2))), 2),
        "bands_mean_diff_db": db.mean(axis=0).round(1).tolist(),
        "centroid_ratio": round(
            float(np.mean([model[m].centroid_h / real[m].centroid_h for m in NOTES])), 2
        ),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dyn", default="mf", choices=["pp", "mf", "ff"])
    ap.add_argument("--vel", type=float, default=0.5)
    ap.add_argument("--set", nargs="*", default=[])
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--ab", action="store_true")
    ap.add_argument("--real", action="store_true")
    args = ap.parse_args()
    if args.real:
        for dyn in ("pp", "mf", "ff"):
            real = ref.reference_tones(dyn, ref.TRUMPET)
            print(dyn)
            for m in NOTES:
                t = real[m]
                print(
                    f"  {tr.name_of(m + 2):4s} h1-10 {t.harmonics_db[:10].round(0)} "
                    f"bands {t.bands_db.round(1)} centroid {t.centroid_h:.2f}"
                )
        return
    sets = {kv.split("=")[0]: float(kv.split("=")[1]) for kv in args.set}
    apply_sets(sets)
    geo = tr.instrument(verbose=False)
    real = ref.reference_tones(args.dyn, ref.TRUMPET)
    s = score(model_tones(geo, args.vel, sets), real, not args.quiet)
    print(json.dumps({"set": args.set, "vel": args.vel, "dyn": args.dyn} | s))
    if args.ab:
        write_ab(geo, args.dyn, args.vel)


def write_ab(geo: tr.Geometry, dyn: str, vel: float) -> None:
    import soundfile as sf
    from scipy import signal

    from varimu.invented import common

    fs = common.FS
    gap = np.zeros(int(0.25 * fs))
    parts = []
    real = {}
    for octave in ref.TRUMPET.octaves:
        real.update(ref.notes(dyn, octave, ref.TRUMPET))
    for m in NOTES:
        r = signal.resample_poly(real[m], fs, 44100)[: int(1.2 * fs)]
        ev = [brass.Event(0.02, m, True, vel), brass.Event(1.22, m, False)]
        y = tr.simulate(geo, tr.perform(geo, ev, 1.35))["radiated"]
        y = signal.resample_poly(y, fs, brass.FS_SIM)
        y = y[int(0.4 * fs) : int(0.4 * fs) + r.size]
        for z in (r, y):
            z = z * common.loudness_gain(z)
            fade = int(0.01 * fs)
            z[:fade] *= np.linspace(0, 1, fade)
            z[-fade:] *= np.linspace(1, 0, fade)
            parts += [z, gap]
        parts.append(gap)
    out = np.concatenate(parts)
    out *= min(1.0, 0.99 / np.max(np.abs(out)))
    path = common.REPO / "reports" / "woodwind" / "trumpet" / f"vs_iowa_{dyn}.wav"
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, out.astype(np.float32), fs, subtype="FLOAT")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
