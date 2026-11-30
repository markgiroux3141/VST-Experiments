"""The tuba's tone against a real tuba (docs/WOODWIND_PLAN.md, "The tuba").

Blows ten notes across the partials steadily and measures them as the Iowa MIS recordings are
measured (``varimu.woodwind.reference.tone``): harmonic levels h1-h12 re the strongest, the
energy share per band, the centroid in harmonics. Prints per-note differences and a score (rms
dB over harmonics and bands) against one dynamic. The Iowa tuba is a Miraphone 1865U CC (the
model is a BBb fitted to a Besson BE994's impedance): a family reference, not the same horn.
Only Iowa notes whose measured f0 is within 50 c of the note are used (its lowest notes break up
in the recording: ``reference.TUBA``).

    uv run --extra listen python scripts/tuba_tone.py [--dyn mf] [--vel 0.5] [--set NAME=VALUE ...]

``--set``: a brass.py constant for this run (an experiment, through ``tuba.engine``). ``--ab``:
also write reports/woodwind/tuba/vs_iowa_<dyn>.wav: each note real (Iowa, the middle of the held
note) then the model (as long, from 0.5 s into a tongued note), each at -20 LUFS. ``--real``:
print the recordings' own figures per dynamic and stop.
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
from varimu.woodwind import tuba as tu  # noqa: E402

# F1 (4), Bb1, C2 (4, p3), F2, A2 (2), Bb2, D3, F3, Bb3, C4.
NOTES = (29, 34, 36, 41, 45, 46, 50, 53, 58, 60)
H = 12
VERIFY_CENTS = 50.0


def model_tones(geo: tu.Geometry, vel: float, sets: dict | None = None) -> dict[int, ref.Tone]:
    """``sets``: brass.py constants for this run (applied in each worker, inside the tuba's)."""
    rows = tu.pmap(_one, [(geo, m, vel, sets or {}) for m in NOTES], 5)
    return dict(zip(NOTES, rows, strict=True))


def _one(args) -> ref.Tone:
    geo, m, vel, sets = args
    o = tu.blow(geo, m, seconds=1.0, vel=vel, **sets)
    y = o["radiated"][int(0.5 * brass.FS_SIM) :]
    return ref.tone(y, brass.FS_SIM, brass.hz(m))


def score(model: dict[int, ref.Tone], real: dict[int, ref.Tone], verbose: bool) -> dict:
    dh, db = [], []
    used = [m for m in NOTES if m in real]
    for m in used:
        a, b = model[m], real[m]
        h = np.clip(a.harmonics_db[:H] - b.harmonics_db[:H], -30, 30)
        d = a.bands_db - b.bands_db
        dh.append(h)
        db.append(d)
        if verbose:
            print(
                f"  {tu.name_of(m):4s} h1-8 {a.harmonics_db[:8].round(0)} "
                f"real {b.harmonics_db[:8].round(0)}  bands {a.bands_db.round(0)} "
                f"real {b.bands_db.round(0)}  centroid {a.centroid_h:.2f} / {b.centroid_h:.2f}"
            )
    dh, db = np.array(dh), np.array(db)
    return {
        "notes": [tu.name_of(m) for m in used],
        "harmonics_rms_db": round(float(np.sqrt(np.mean(dh**2))), 2),
        "bands_rms_db": round(float(np.sqrt(np.mean(db**2))), 2),
        "bands_mean_diff_db": db.mean(axis=0).round(1).tolist(),
        "h1_mean_diff_db": round(float(np.mean(dh[:, 0])), 1),
        "centroid_ratio": round(
            float(np.mean([model[m].centroid_h / real[m].centroid_h for m in used])), 2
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
            real = ref.reference_tones(dyn, ref.TUBA, VERIFY_CENTS)
            print(dyn)
            for m in NOTES:
                if m not in real:
                    print(f"  {tu.name_of(m):4s} (not verified in the recording)")
                    continue
                t = real[m]
                print(
                    f"  {tu.name_of(m):4s} h1-10 {t.harmonics_db[:10].round(0)} "
                    f"bands {t.bands_db.round(1)} centroid {t.centroid_h:.2f}"
                )
        return
    sets = {kv.split("=")[0]: float(kv.split("=")[1]) for kv in args.set}
    geo = tu.instrument(verbose=False)
    real = ref.reference_tones(args.dyn, ref.TUBA, VERIFY_CENTS)
    s = score(model_tones(geo, args.vel, sets), real, not args.quiet)
    print(json.dumps({"set": args.set, "vel": args.vel, "dyn": args.dyn} | s))
    if args.ab:
        write_ab(geo, args.dyn, args.vel)


def write_ab(geo: tu.Geometry, dyn: str, vel: float) -> None:
    import soundfile as sf
    from scipy import signal

    from varimu.invented import common

    fs = common.FS
    gap = np.zeros(int(0.25 * fs))
    parts = []
    real = {}
    for octave in ref.TUBA.octaves:
        real.update(ref.notes(dyn, octave, ref.TUBA))
    verified = ref.reference_tones(dyn, ref.TUBA, VERIFY_CENTS)
    for m in NOTES:
        if m not in verified:
            continue
        r = signal.resample_poly(real[m], fs, 44100)[: int(1.2 * fs)]
        if r.size < int(0.5 * fs):  # a fragment of the recording's broken low notes
            continue
        ev = [brass.Event(0.02, m, True, vel), brass.Event(1.75, m, False)]
        y = tu.simulate(geo, tu.perform(geo, ev, 1.85))["radiated"]
        y = signal.resample_poly(y, fs, brass.FS_SIM)
        y = y[int(0.5 * fs) : int(0.5 * fs) + r.size]
        for z in (r, y):
            z = z * common.loudness_gain(z)
            fade = int(0.01 * fs)
            z[:fade] *= np.linspace(0, 1, fade)
            z[-fade:] *= np.linspace(1, 0, fade)
            parts += [z, gap]
        parts.append(gap)
    out = np.concatenate(parts)
    out *= min(1.0, 0.99 / np.max(np.abs(out)))
    path = common.REPO / "reports" / "woodwind" / "tuba" / f"vs_iowa_{dyn}.wav"
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, out.astype(np.float32), fs, subtype="FLOAT")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
