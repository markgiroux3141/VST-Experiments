"""R1 (docs/fable/REEDS_FINDINGS.md): where does the oboe's first register exist? A low note is
started on the main oboe's embouchure, then (0.4-0.5 s) the reed is morphed to another (its
resonance, beating pressure and damping) and held: if the note is still there at 0.9-1.2 s the
first register is a stable regime at that reed, whatever an attack would find.

    uv run --extra fast --extra listen python scripts/fable_oboe_morph.py "A#3,C4"
        -> reports/woodwind/fable/r1/morph.json
"""

import itertools
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from varimu.woodwind import air
from varimu.woodwind import double_reed as dr
from varimu.woodwind import oboe as ob
from varimu.woodwind import oboe_design as od
from varimu.woodwind.fable import reeds as fr

FS = dr.FS_SIM


def job(a):
    name, vel, hz, pm, damp, sm = a
    geo = od.main_oboe()
    m = ob.midi_of(name)
    ev = [dr.Event(0.05, m, True, vel), dr.Event(1.25, m, False)]
    ctl = od.perform(geo, ev, 1.3, seed=1)
    n = ctl.mouth_pa.size
    t = np.arange(n) / FS
    w = np.clip((t - 0.4) / 0.1, 0, 1)
    w = 0.5 - 0.5 * np.cos(np.pi * w)
    ctl.reed_hz = ctl.reed_hz * (hz / ctl.reed_hz) ** w
    ctl.p_m_pa = ctl.p_m_pa + w * (pm - ctl.p_m_pa)
    d0 = ctl.damping_s if ctl.damping_s is not None else np.full(n, geo.damping_at(m, vel))
    s0 = ctl.smooth_s if ctl.smooth_s is not None else np.full(n, geo.smoothing_at(m, vel))
    ctl.damping_s = d0 + w * (damp - d0)
    ctl.smooth_s = s0 + w * (sm - s0)
    out = fr.run_double(geo, ctl)
    mp = out["mouthpiece"]
    seg = mp[int(0.9 * FS) : int(1.2 * FS)]
    f0 = air.hz(m)
    tt, ff, _ = air.yin_track(
        seg[::2], FS / 2, fmin=0.4 * f0, fmax=3.2 * f0, frame_s=0.02, hop_s=0.01
    )
    f = np.nanmedian(ff) if np.any(np.isfinite(ff)) else np.nan
    c = 1200 * np.log2(f / f0) if np.isfinite(f) else np.nan
    spread = np.nanstd(1200 * np.log2(ff / f)) if np.isfinite(f) else np.nan
    _, env = fr.harmonic_envelopes(seg, FS, f if np.isfinite(f) else f0, 8, 0.08, 0.04)
    a_ = np.sqrt(np.mean(env**2, axis=0))
    rad = out["radiated"][int(0.9 * FS) : int(1.2 * FS)]
    return (
        name,
        vel,
        hz,
        pm,
        damp,
        sm,
        c,
        spread,
        a_[0],
        20 * np.log10(a_ / a_[0]),
        10 * np.log10(np.mean(rad**2)),
        float(np.mean(out["flow"][int(0.9 * FS) : int(1.2 * FS)])),
    )


if __name__ == "__main__":
    notes = (sys.argv[1] if len(sys.argv) > 1 else "A#3,C4").split(",")
    grid = list(
        itertools.product(
            notes,
            (2 / 3,),
            (2500.0, 3500.0, 5000.0),
            (5e3, 6e3, 7e3, 8e3, 9e3, 10e3, 11e3, 13e3),
            (9000.0, 20000.0),
            (0.1,),
        )
    )
    with Pool(6) as p:
        res = p.map(job, grid)
    out = [
        {
            "note": r[0],
            "vel": r[1],
            "reed_hz": r[2],
            "p_m_pa": r[3],
            "damping_s": r[4],
            "smooth": r[5],
            "cents": None if not np.isfinite(r[6]) else round(float(r[6]), 1),
            "h1_pa": round(float(r[8])),
            "h_db": [round(float(v), 1) for v in r[9]],
            "radiated_db": round(float(r[10]), 1),
            "flow_l_s": round(1e3 * r[11], 4),
        }
        for r in res
    ]
    path = ROOT / "reports" / "woodwind" / "fable" / "r1" / "morph.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=1), encoding="utf-8")
    for r in res:
        print(
            f"{r[0]:4s} {r[2]:5.0f} Hz pM {r[3] / 1e3:4.1f} g {r[4]:6.0f}: {r[6]:+8.1f} c  sd {r[7]:5.1f}  h1 {r[8]:6.0f} Pa  h2-6 "
            + " ".join(f"{v:5.1f}" for v in r[9][1:6])
            + f"  rad {r[10]:5.1f} dB  flow {r[11] * 1e3:.3f} l/s"
        )
