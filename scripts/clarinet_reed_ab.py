"""Listening files for the reed's choice (docs/WOODWIND_PLAN.md, "The reed decides the top"):
the clarinet as it is (hole loss adopted) with three reeds, each a lip-loaded resonance and a
damping (``air.REED_F_HZ``, ``air.REED_DAMPING_S``; scripts/clarinet_reed_fit.py scored them):
- A_today: 2500 Hz, 9000 1/s (Q 1.75), the tone fit's firm lip: written B5 / C6 don't speak;
- B_softer_lip: 2500 Hz, 6000 1/s (Q 2.6): B5 speaks, C6 doesn't, the tone about the same;
- C_lower_reed: 2000 Hz, 4500 1/s (Q 2.8): B5 and C6 speak, ~6 dB brighter at 4-8 kHz.

Per reed:
- ``k622_I_b57-64_<reed>`` and ``k622_II_b43-51_<reed>``: the K. 622 passages
  (scripts/clarinet_mozart_k622.py, take 1, the part as written);
- ``top_phrase_<reed>``: written G5 A5 A#5 B5 C6 tongued, then E5 up to C6 and back slurred
  (B5 / C6 fingered E4 / F4 + the register key, not in the chart yet);
- ``tone_vs_iowa_<reed>``: nine notes' steady parts, the Iowa MIS clarinet (mf) first, then the
  model (as ``clarinet_tone.py --ab``);
- ``attacks_vs_iowa_<reed>``: five clarion notes from silence, the Iowa note's first 0.7 s, then
  the model's tongued note's: the attack the user heard as strange.
And ``k622_I_b57-64_A_today_tract``: the first passage with the vocal tract (``tract.py``, schwa).

Every file at -20 LUFS (the A/B files per segment); the passages also with the EMT 140 plate.

    uv run --extra listen python scripts/clarinet_reed_ab.py [--only NAME ...]
        -> reports/woodwind/clarinet_reed_ab/
"""

from __future__ import annotations

import argparse
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

NAME = "clarinet_reed_ab"
REEDS = {
    "A_today": (2500.0, 9000.0),
    "B_softer_lip": (2500.0, 6000.0),
    "C_lower_reed": (2000.0, 4500.0),
}
TOP_TONGUED = ("G5", "A5", "A#5", "B5", "C6")
TOP_SLUR = ("E5", "F5", "G5", "A5", "B5", "C6", "B5", "A5", "G5", "F5", "E5")
ATTACK_NOTES = ("B4", "C#5", "E5", "F5", "A5")


def _setup(reed: str):
    from varimu.woodwind import air
    from varimu.woodwind import clarinet as cl

    air.REED_F_HZ, air.REED_DAMPING_S = REEDS[reed]
    for w, base in (("B5", "E4"), ("C6", "F4")):
        cl.CHART[cl.midi_of(w)] = cl.CHALUMEAU[base] + ("Reg",)
    return air, cl, cl.tune(verbose=False)


def _segments(parts: list[np.ndarray]) -> np.ndarray:
    from varimu.invented import common

    gap = np.zeros(int(0.3 * common.FS))
    out = []
    for k, z in enumerate(parts):
        z = z * common.loudness_gain(z)
        fade = int(0.01 * common.FS)
        z[:fade] *= np.linspace(0, 1, fade)
        z[-fade:] *= np.linspace(1, 0, fade)
        out += [z, gap] + ([gap] if k % 2 else [])
    y = np.concatenate(out)
    return y * min(1.0, 0.99 / np.max(np.abs(y)))


def job(args: tuple[str, str]) -> tuple[str, str, np.ndarray]:
    kind, reed = args
    air, cl, geo = _setup(reed)
    from scipy import signal

    from varimu.invented import common
    from varimu.woodwind import study

    if kind.startswith("k622"):
        import clarinet_mozart_k622 as k

        key = kind.split(":")[1]
        played = k.perform(key)
        ev = k.events(played)
        seconds = max(e.t_s for e in ev) + 0.6
        ctl = k.swell(cl.perform(ev, seconds, seed=1), played, k.PASSAGES[key])
        tract = None
        if kind.endswith(":tract"):
            from varimu.woodwind import tract as tr

            tract = tr.from_story("ə")
        y = cl.simulate(geo, ctl, tract)["radiated"]
        return "passage", f"k622_{key}_{reed}" + ("_tract" if tract else ""), study.to48(y)
    if kind == "top":
        ev, t = [], 0.3
        for w in TOP_TONGUED:
            m = cl.midi_of(w) - cl.WRITTEN_SHIFT
            ev += [air.Event(t, m, True, 0.3), air.Event(t + 0.55, m, False)]
            t += 0.8
        t += 0.4
        notes = [(cl.midi_of(w) - cl.WRITTEN_SHIFT, 0.3) for w in TOP_SLUR]
        notes[-1] = (notes[-1][0], 0.8)
        ev += air.legato_phrase(notes, start_s=t, vel=0.3)
        seconds = t + sum(d for _, d in notes) + 0.6
        y = cl.simulate(geo, cl.perform(ev, seconds, seed=1))["radiated"]
        return "passage", f"top_phrase_{reed}", study.to48(y)
    if kind == "tone":
        import clarinet_tone as ct

        from varimu.woodwind import reference as ref

        real = {}
        for octave in ref.OCTAVES:
            real.update(ref.notes("mf", octave))
        parts = []
        for m in ct.NOTES:
            r = signal.resample_poly(real[m], common.FS, 44100)[: int(1.2 * common.FS)]
            ev = [air.Event(0.02, m, True, 0.25), air.Event(1.22, m, False)]
            y = signal.resample_poly(cl.simulate(geo, cl.perform(ev, 1.35))["radiated"], 1, 2)
            parts += [r, y[int(0.4 * common.FS) : int(0.4 * common.FS) + r.size]]
        return "ab", f"tone_vs_iowa_{reed}", _segments(parts)
    import clarinet_attack_modes as cam

    real = cam.real_notes("mf")
    parts = []
    for w in ATTACK_NOTES:
        m = cl.midi_of(w) - cl.WRITTEN_SHIFT
        x, fs = real[m]
        r = signal.resample_poly(x, common.FS, int(fs))[: int(0.7 * common.FS)]
        y = signal.resample_poly(cl.blow(geo, m, 0.75, 0.25)["radiated"], 1, 2)
        parts += [r, y[: int(0.7 * common.FS)]]
    return "ab", f"attacks_vs_iowa_{reed}", _segments(parts)


def main() -> None:
    import soundfile as sf

    from varimu.invented import common
    from varimu.woodwind import clarinet as cl
    from varimu.woodwind import study

    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", nargs="*", default=None)
    args = ap.parse_args()
    cl.tune()
    jobs = [
        (k, r) for r in REEDS for k in ("k622:II_b43-51", "k622:I_b57-64", "top", "tone", "attack")
    ]
    jobs.append(("k622:I_b57-64:tract", "A_today"))
    with Pool(8, maxtasksperchild=1) as p:
        res = p.map(job, jobs)
    out = study.ROOT / NAME
    out.mkdir(parents=True, exist_ok=True)
    for kind, name, y in res:
        if args.only and name not in args.only:
            continue
        if kind == "passage":
            common.finish(NAME, name, y, root=study.ROOT)
        else:
            sf.write(out / f"{name}.wav", y.astype(np.float32), common.FS, subtype="FLOAT")
        print(f"wrote {name}", flush=True)


if __name__ == "__main__":
    main()
