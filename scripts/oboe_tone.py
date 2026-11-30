"""The oboe's tone against a real oboe (docs/WOODWIND_PLAN.md, "The oboe").

Blows nine notes across the range steadily and measures them as the Iowa MIS Howarth S5
recordings are measured (``varimu.woodwind.reference.tone``): harmonic levels h1-h12 re the
strongest, the energy share per band, the centroid in harmonics. Prints per-note
differences and a score (rms dB over harmonics and bands) against one dynamic.

    uv run python scripts/oboe_tone.py [--dyn mf] [--vel 0.67] [--pm PA ...] [--set NAME=VALUE ...]

``--pm``: the embouchure's beating pressure(s) to score (a scan; default the fitted one).
``--set``: a double_reed.py constant for this run (an experiment). ``--ab``: also write
reports/woodwind/oboe/vs_iowa_<dyn>.wav: each note real (Iowa, the middle of the held note)
then the model (as long, from 0.4 s into a tongued note), each at -20 LUFS.
``--real``: print the recordings' own figures per dynamic and stop. The Iowa pp scale's
C4-B4 file cuts three notes a semitone off (a short blip); mf and ff cut cleanly.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from varimu.woodwind import double_reed as dr  # noqa: E402
from varimu.woodwind import oboe as ob  # noqa: E402
from varimu.woodwind import reference as ref  # noqa: E402

NOTES = (58, 62, 65, 69, 72, 76, 79, 81, 84)  # Bb3 D4 F4 A4 C5 E5 G5 A5 C6
H = 12


_DEFAULTS = {k: v for k, v in vars(dr).items() if k.isupper() and isinstance(v, float | int)}


def apply_sets(sets: dict) -> None:
    """double_reed.py's constants for this run, from its defaults (a pool worker keeps the
    module between jobs)."""
    for k, v in _DEFAULTS.items():
        setattr(dr, k, v)
    for k, v in sets.items():
        setattr(dr, k, type(getattr(dr, k))(v))


def _one(args) -> ref.Tone | None:
    geo, m, vel, sets = args
    apply_sets(sets)
    o = ob.blow(geo, m, seconds=0.7, vel=vel)
    y = o["radiated"][int(0.35 * dr.FS_SIM) :]
    if np.sqrt(np.mean(y**2)) < 1e-4:
        return None
    return ref.tone(y, dr.FS_SIM, dr.hz(m))


def model_tones(geo: ob.Geometry, vel: float, sets: dict | None = None) -> dict:
    rows = ob.pmap(_one, [(geo, m, vel, sets or {}) for m in NOTES], 7)
    return dict(zip(NOTES, rows, strict=True))


def score(model: dict, real: dict, verbose: bool) -> dict:
    dh, db, silent = [], [], []
    for m in NOTES:
        a, b = model[m], real[m]
        if a is None:
            silent.append(ob.name_of(m))
            continue
        dh.append(np.clip(a.harmonics_db[:H] - b.harmonics_db[:H], -30, 30))
        db.append(a.bands_db - b.bands_db)
        if verbose:
            print(
                f"  {ob.name_of(m):4s} h1-8 {a.harmonics_db[:8].round(0)} "
                f"real {b.harmonics_db[:8].round(0)}  bands {a.bands_db.round(0)} "
                f"real {b.bands_db.round(0)}  centroid {a.centroid_h:.2f} / {b.centroid_h:.2f}"
            )
    dh, db = np.array(dh), np.array(db)
    ok = [m for m in NOTES if model[m] is not None]
    return {
        "silent": silent,
        "harmonics_rms_db": round(float(np.sqrt(np.mean(dh**2))), 2),
        "bands_rms_db": round(float(np.sqrt(np.mean(db**2))), 2),
        "bands_mean_diff_db": db.mean(axis=0).round(1).tolist(),
        "centroid_ratio": round(
            float(np.mean([model[m].centroid_h / real[m].centroid_h for m in ok])), 2
        ),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dyn", default="mf", choices=["pp", "mf", "ff"])
    ap.add_argument("--vel", type=float, default=2 / 3)
    ap.add_argument("--pm", type=float, nargs="*")
    ap.add_argument("--volume", type=float, help="the reed's volume, m^3 (default: tuned)")
    ap.add_argument("--set", nargs="*", default=[])
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--ab", action="store_true")
    ap.add_argument("--real", action="store_true")
    args = ap.parse_args()
    if args.real:
        for dyn in ("mf", "ff"):
            real = ref.reference_tones(dyn, ref.OBOE)
            print(dyn)
            for m in NOTES:
                t = real[m]
                print(
                    f"  {ob.name_of(m):4s} h1-10 {t.harmonics_db[:10].round(0)} "
                    f"bands {t.bands_db.round(1)} centroid {t.centroid_h:.2f}"
                )
        return
    sets = {kv.split("=")[0]: float(kv.split("=")[1]) for kv in args.set}
    apply_sets(sets)
    geo = ob.Geometry() if args.pm or args.volume else ob.instrument(verbose=False)
    if args.volume:
        geo = replace(geo, reed_volume_m3=args.volume)
    real = ref.reference_tones(args.dyn, ref.OBOE)
    for pm in args.pm or [geo.p_m_pa]:
        g = replace(geo, p_m_pa=pm)
        s = score(model_tones(g, args.vel, sets), real, not args.quiet)
        print(json.dumps({"p_m_pa": pm, "set": args.set, "vel": args.vel, "dyn": args.dyn} | s))
    if args.ab:
        write_ab(geo, args.dyn, args.vel)


def write_ab(geo: ob.Geometry, dyn: str, vel: float) -> None:
    import soundfile as sf
    from scipy import signal

    from varimu.invented import common

    fs = common.FS
    gap = np.zeros(int(0.25 * fs))
    parts = []
    real = {}
    for octave in ref.OBOE.octaves:
        real.update(ref.notes(dyn, octave, ref.OBOE))
    for m in NOTES:
        r = signal.resample_poly(real[m], fs, 44100)[: int(1.2 * fs)]
        ev = [dr.Event(0.02, m, True, vel), dr.Event(1.22, m, False)]
        y = ob.simulate(geo, ob.perform(geo, ev, 1.35))["radiated"]
        y = signal.resample_poly(y, fs, dr.FS_SIM)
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
    path = common.REPO / "reports" / "woodwind" / "oboe" / f"vs_iowa_{dyn}.wav"
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, out.astype(np.float32), fs, subtype="FLOAT")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
