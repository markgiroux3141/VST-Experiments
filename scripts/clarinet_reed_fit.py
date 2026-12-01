"""The reed's lip-loaded resonance and damping against real clarinets (docs/WOODWIND_PLAN.md,
"The clarion's attacks"): both are provisional (``air.REED_F_HZ``, ``air.REED_DAMPING_S``; the
damping raised to 9000 1/s by the tone fit), and both shape which of two competing resonances
the reed drives. Scored per grid point against three references:
- the tone: the Iowa MIS mf notes' band energies (``scripts/clarinet_tone.py``'s score);
- the clarion attacks: the vented first resonance's level re the fundamental in the first
  100 ms (``scripts/clarinet_attack_modes.py``), rms dB from the Iowa notes over C#5 / F5 / A5;
- the top: whether written B5 and C6 (E4 / F4 fingerings + the register key) play their note.

    uv run python scripts/clarinet_reed_fit.py -> a table on stdout,
        reports/woodwind/clarinet/reed_fit.json
"""

from __future__ import annotations

import json
import math
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

OUT = ROOT / "reports" / "woodwind" / "clarinet" / "reed_fit.json"
F_HZ = (1500.0, 2000.0, 2500.0, 3000.0)
DAMPING = (3000.0, 4500.0, 6000.0, 9000.0)
ATTACK_NOTES = ("C#5", "F5", "A5")
WINDOWS = 3  # 0-30, 30-60, 60-100 ms
VEL = 0.25


def point(args: tuple[float, float]) -> dict:
    import clarinet_attack_modes as cam
    import clarinet_tone as ct

    from varimu.woodwind import air
    from varimu.woodwind import clarinet as cl
    from varimu.woodwind import reference as ref

    f_hz, damping = args
    air.REED_F_HZ, air.REED_DAMPING_S = f_hz, damping
    for w, base in (("B5", "E4"), ("C6", "F4")):
        cl.CHART[cl.midi_of(w)] = cl.CHALUMEAU[base] + ("Reg",)
    geo = cl.tune(verbose=False)
    tone = ct.score(ct.model_tones(geo, VEL), ref.reference_tones("mf"), False)
    real = cam.real_notes("mf")
    diffs = []
    for w in ATTACK_NOTES:
        m = cl.midi_of(w) - cl.WRITTEN_SHIFT
        x, fs = real[m]
        r = cam.first_mode_db(x, fs, air.hz(m))[:WINDOWS]
        y = cl.blow(geo, m, 0.6, VEL)["radiated"]
        md = cam.first_mode_db(signal.resample_poly(y, 1, 2), 48000, air.hz(m))[:WINDOWS]
        diffs += [a - b for a, b in zip(md, r, strict=True)]
    top = {}
    for w in ("B5", "C6"):
        m = cl.midi_of(w) - cl.WRITTEN_SHIFT
        x = cl.blow(geo, m, 0.5, VEL)["mouthpiece"][int(0.3 * air.FS_SIM) : int(0.5 * air.FS_SIM)]
        _, f0, _ = air.yin_track(x[::2], air.FS_SIM / 2, fmin=110, fmax=3000, frame_s=0.01)
        top[w] = round(1200 * math.log2(float(np.nanmedian(f0)) / air.hz(m)))
    return {"reed_f_hz": f_hz, "damping": damping, "q": round(2 * math.pi * f_hz / damping, 2),
            "tone_bands_rms_db": tone["bands_rms_db"],
            "tone_bands_mean_db": tone["bands_mean_diff_db"],
            "attack_excess_mean_db": round(float(np.mean(diffs)), 1),
            "attack_excess_rms_db": round(float(np.sqrt(np.mean(np.square(diffs)))), 1),
            "top_cents": top}  # fmt: skip


def main() -> None:
    from varimu.woodwind import clarinet as cl

    cl.tune()
    grid = [(f, d) for f in F_HZ for d in DAMPING]
    with Pool(8, maxtasksperchild=1) as p:
        rows = p.map(point, grid)
    print(
        "reed Hz  damping    Q   tone bands rms (1.5-4/4-8/>8 kHz mean)   attack excess   B5 / C6 c"
    )
    for r in rows:
        bm = r["tone_bands_mean_db"]
        top = r["top_cents"]
        head = f"{r['reed_f_hz']:7.0f} {r['damping']:8.0f} {r['q']:5.2f}"
        tone = f"{r['tone_bands_rms_db']:5.2f} ({bm[1]:+.1f} / {bm[2]:+.1f} / {bm[3]:+.1f})"
        att = f"{r['attack_excess_mean_db']:+6.1f} dB"
        print(f"{head}   {tone}        {att}     {top['B5']:+6d} / {top['C6']:+6d}")
    print(
        "attack excess: the model's first resonance re the fundamental minus the real one's, "
        "mean over 3 notes x 0-100 ms (0 = like the Iowa clarinet)"
    )
    OUT.write_text(json.dumps(rows, indent=1))


if __name__ == "__main__":
    main()
