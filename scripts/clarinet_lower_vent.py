"""The designed lower vent (hole 24) sized again under today's reed (docs/CLARINET_DEPTH_PLAN.md
"The squeak and written B4", 2026-12-03): Dalmont's embouchure with the roll and the players'
pascals left written B4 weak on the lower vent sized this morning under the 4 kPa reed (b 1.05 mm,
chimney 2.5 mm; ``clarinet_register_design.py --engine``). Per (radius, chimney): written B4 tongued
from silence at 2.3 / 2.5 / 3.3 / 4.6 kPa (level dB SPL, "!" = faulted by the whole-note audit) and
the tongued clarion B4 C#5 E5 F5 E5 C#5 B4 (quarter = 240) at p and mf, seeds 1-5 (notes not "ok"
on the phrase bench's measure, settle times, ms in a wrong regime). The geometry is pinned
(``clarinet.tune()``'s), nothing cached. Chosen: b 1.05 mm, chimney 6.0 mm
(``clarinet.LOWER_VENT`` "redesigned").

    uv run --extra fast python scripts/clarinet_lower_vent.py 1.05,1.25,1.5 5,6,7.5,9 [measured]

(a third argument: ``clarinet.GESTURES`` for the attacks, default "smooth").
"""

import sys
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import numpy as np  # noqa: E402
import reed_phrases as rp  # noqa: E402
from scipy import signal  # noqa: E402

from varimu.woodwind import air, audit, loudness  # noqa: E402
from varimu.woodwind import clarinet as cl  # noqa: E402

FS = air.FS_SIM
ORIG = cl.DESIGN_VENTS[24]


def setvent(b, t):
    cl.DESIGN_VENTS[24] = (24, 156.50, b, 7.53, t)
    cl.use_vents("designed")


def job(a):
    b, t, kind, arg, gestures = a
    cl.GESTURES = gestures
    setvent(b, t)
    geo = cl.Geometry(GEO)
    if kind == "b4":
        pa = arg
        midi = cl.midi_of("B4") - cl.WRITTEN_SHIFT
        ev = [air.Event(0.05, midi, True, 0.5), air.Event(1.05, midi, False)]
        ctl = cl.perform(ev, 1.2, law="linear")
        g = loudness.linear_gamma(0.5) * cl.REED_P_M_PA
        out = cl.simulate(geo, replace(ctl, mouth_pa=ctl.mouth_pa * pa / g))
        aa = audit.audit(out["radiated"], FS, [(midi, 0.05, 1.05)])[0]
        rad = out["radiated"][int(0.5 * FS) : int(1.0 * FS)]
        spl = 20 * np.log10(max(np.sqrt(np.mean(rad**2)), 1e-9) / 2e-5)
        return (b, t, "b4", pa, round(spl, 1), bool(audit.faults(aa)))
    dyn, seed = arg
    groups = [[(n, 0.25, "t") for n in ("B4", "C#5", "E5", "F5", "E5", "C#5", "B4")]]
    ev, notes, sw, secs = rp.schedule("clarinet", groups, rp.DYN["clarinet"][dyn])
    ctl = cl.perform(ev, secs, seed=seed)
    out = cl.simulate(geo, ctl)
    mp = signal.resample_poly(out["mouthpiece"], 1, 2)
    rows = rp.measure(mp, FS // 2, notes)
    return (
        b,
        t,
        "att",
        dyn,
        seed,
        [(r.get("settle_ms"), r.get("wrong_ms"), r["result"]) for r in rows],
    )


GEO = cl.tune(verbose=False).mp_short_m

if __name__ == "__main__":
    bs = [float(x) for x in sys.argv[1].split(",")]
    ts = [float(x) for x in sys.argv[2].split(",")]
    g = sys.argv[3] if len(sys.argv) > 3 else "smooth"
    jobs = []
    for b in bs:
        for t in ts:
            jobs += [(b, t, "b4", p, g) for p in (2300.0, 2500.0, 3300.0, 4600.0)]
            jobs += [(b, t, "att", (d, s), g) for d in ("p", "mf") for s in (1, 2, 3, 4, 5)]
    with Pool(12) as pool:
        res = pool.map(job, jobs)
    for b in bs:
        for t in ts:
            b4 = [r for r in res if r[:3] == (b, t, "b4")]
            att = [r for r in res if r[:3] == (b, t, "att")]
            settle = [x[0] for r in att for x in r[5] if x[0] == x[0]]
            late = sum(x[2] != "ok" for r in att for x in r[5])
            wrong = sum(x[1] for r in att for x in r[5])
            print(
                f"b {b:.2f} t {t:5.1f}: B4 "
                + " ".join(f"{r[3] / 1e3:.1f}k {r[4]:.0f}{'!' if r[5] else ''}" for r in b4)
                + f" | attacks not ok {late}/{len(att) * 7}, settle median {np.median(settle):.0f} "
                f"max {max(settle):.0f} ms, wrong {wrong} ms"
            )
