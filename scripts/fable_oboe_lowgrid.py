"""R1 (docs/fable/HANDOFF_REEDS.md): the oboe's low attacks over the reed's physical parameters.

Each cell plays one note tongued three times (``reed_phrases.py``'s ``low_tongued`` group: 0.3 s
apart, 0.255 s long) with one embouchure (the reed's resonance, its beating pressure with the
lips on, the lips' damping and the closure's smoothing) and measures every attack as the phrase
bench does (settle, ms in a wrong regime, steady cents), plus the steady tone (h1-h8 at the
staple, dB re h1) and the linear stability analysis's growth rates at the steady breath.

    uv run --extra fast --extra listen python scripts/fable_oboe_lowgrid.py --name NAME
        [--notes A#3 B3 ...] [--vels 0 0.667 1] [--hz ...] [--pm ...] [--damp ...] [--smooth ...]
        [--volume CM3 ...] [--hole-viscous F] [--over PA] [--breath-scale K ...]
        -> reports/woodwind/fable/r1/<NAME>.json
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
import sys
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.woodwind import air  # noqa: E402
from varimu.woodwind import double_reed as dr  # noqa: E402
from varimu.woodwind import oboe as ob  # noqa: E402
from varimu.woodwind import oboe_design as od  # noqa: E402
from varimu.woodwind.fable import reeds as fr  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "fable" / "r1"
STARTS = (0.15, 0.45, 0.75)
LENGTH = 0.255


def variant(geo, m: int, hz: float, pm: float, damp: float, smooth: float, volume: float | None):
    """The main oboe with one embouchure for note m at every dynamic."""
    g = replace(
        geo,
        slots=((m, hz, pm),),
        lips=((m, damp, smooth),),
        pp_slots=(), ff_slots=(), ff_lips=(), pp_lips=(), pp_breath=(),
    )  # fmt: skip
    return g if volume is None else replace(g, reed_volume_m3=volume)


def cell(job) -> dict:
    (
        name,
        vel,
        hz,
        pm,
        damp,
        smooth,
        volume,
        hole_viscous,
        over,
        kb,
        tongue_ms,
        q_reed,
        open_ms,
        du,
        hold,
    ) = job
    if q_reed is not None:
        damp = 2 * math.pi * hz / q_reed
    geo0 = od.main_oboe()
    if du:  # the design's variables moved (i:dv ...): another tube under the same player
        u = np.asarray(json.loads(od.MAIN_CONFIG.read_text(encoding="utf-8"))["tube"]["u"], float)
        for item in du.split(","):
            i, dv = item.split(":")
            u[int(i)] = min(max(u[int(i)] + float(dv), -1.0), 1.0)
        geo0 = od.from_vector(u, geo0)
    m = ob.midi_of(name)
    geo = variant(geo0, m, hz, pm, damp, smooth, volume)
    ev = []
    for t0 in STARTS:
        ev += [dr.Event(t0, m, True, vel), dr.Event(t0 + LENGTH, m, False)]
    seconds = STARTS[-1] + 0.45
    t_hold = seconds  # a fourth, held note (--hold): is the regime periodic once it has settled?
    if hold:
        ev += [dr.Event(t_hold, m, True, vel), dr.Event(t_hold + hold, m, False)]
        seconds = t_hold + hold + 0.2

    def breath(mm, v):
        return kb * geo.breath_at(mm, v)

    keep = dr.ATTACK_OVER_PA, dr.TONGUE_MOVE_S
    dr.ATTACK_OVER_PA = keep[0] if over is None else over
    dr.TONGUE_MOVE_S = keep[1] if tongue_ms is None else tongue_ms * 1e-3
    try:
        ctl = od.perform(geo, ev, seconds, seed=1, breath=breath)
    finally:
        dr.ATTACK_OVER_PA, dr.TONGUE_MOVE_S = keep
    if open_ms is not None:
        # The reed following the tongue: the opening's share rises linearly over open_ms from the
        # release (the engine's tongue is a spring 20 tg x the reed's: share = 1 / (1 + 20 tg)).
        t = np.arange(ctl.tongue.size) / air.FS_SIM
        for t0, length in [(t0, LENGTH) for t0 in STARTS] + ([(t_hold, hold)] if hold else []):
            t_rel = t0 + dr.TONGUE_DELAY_S
            sel = (t >= t_rel) & (t < t0 + length)
            share = np.clip((t[sel] - t_rel) / (open_ms * 1e-3), 1e-3, 1.0)
            ctl.tongue[sel] = np.minimum(1.0, (1 / share - 1) / dr.CONTACT_STIFFNESS)
    out = fr.run_double(geo, ctl, hole_viscous=hole_viscous)
    fs2 = air.FS_SIM // 2
    mp = signal.resample_poly(out["mouthpiece"], 1, 2)
    rows = [fr.settle(mp, fs2, m, t0, t0 + LENGTH) for t0 in STARTS]
    # The steady tone of the last note: h1-h8 at the staple and the radiated level.
    f_et = air.hz(m)
    c = next((r["cents"] for r in reversed(rows) if r.get("result") in ("ok", "late")), None)
    tone = None
    if c is not None:
        f0 = f_et * 2 ** (c / 1200)
        i0, i1 = int((STARTS[-1] + 0.12) * air.FS_SIM), int((STARTS[-1] + LENGTH) * air.FS_SIM)
        _, env = fr.harmonic_envelopes(out["mouthpiece"][i0:i1], air.FS_SIM, f0, 8, 0.06, 0.02)
        a = np.sqrt(np.mean(env**2, axis=0))
        rad = out["radiated"][i0:i1]
        tone = {
            "h_db": [round(20 * math.log10(max(x, 1e-9) / max(a[0], 1e-9)), 1) for x in a],
            "h1_pa": round(float(a[0]), 1),
            "radiated_db": round(10 * math.log10(max(float(np.mean(rad**2)), 1e-30)), 1),
            # periodic under -10 dB (oboe.PERIODIC_DB); a warble reads over 0 (the user heard the
            # first variant's C4 warble at +7: an attack that settles is not a note that holds)
            "off_db": round(float(ob.off_harmonic_db(out["mouthpiece"][i0:i1], f0)), 1),
        }
    held = None
    if hold:
        seg = out["mouthpiece"][int((t_hold + 0.35) * air.FS_SIM) : int((t_hold + hold - 0.1) * air.FS_SIM)]
        f_h = air.pitch_hz(seg, air.FS_SIM, f_et)
        if math.isfinite(f_h):
            held = {
                "cents": round(1200 * math.log2(f_h / f_et), 1),
                "off_db": round(float(ob.off_harmonic_db(seg, f_h)), 1),
            }
    pt = fr.oboe_point(geo, m, vel, mouth_pa=breath(m, vel))
    kw = {"hole_viscous": hole_viscous} if hole_viscous else {}
    area = fr.oboe_areas(geo, m)
    bore = geo.bore()
    mds = fr.modes(
        lambda s: fr.tube_impedance(bore, area, s, geo.reed_volume_m3, **kw),
        pt,
        0.6 * f_et,
        5.5 * f_et,
    )
    return {
        "note": name, "vel": vel, "hz": hz, "pm": pm, "damp": round(damp), "smooth": smooth,
        "tongue_ms": tongue_ms if open_ms is None else f"o{open_ms:g}", "du": du,
        "volume": volume, "hole_viscous": hole_viscous, "over": over, "breath_scale": kb,
        "breath_pa": round(breath(m, vel)), "attacks": rows, "tone": tone,
        "lsa": [(round(md.f_hz, 1), round(md.growth_db_s)) for md in mds[:5]],
        "held": held,
    }  # fmt: skip


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--name", required=True)
    ap.add_argument("--notes", nargs="*", default=["A#3", "B3", "C4"])
    ap.add_argument("--vels", type=float, nargs="*", default=[0.0, 2 / 3, 1.0])
    ap.add_argument("--hz", type=float, nargs="*", default=[2500.0])
    ap.add_argument("--pm", type=float, nargs="*", default=[7000.0])
    ap.add_argument("--damp", type=float, nargs="*", default=[9000.0])
    ap.add_argument("--smooth", type=float, nargs="*", default=[0.1])
    ap.add_argument("--volume", type=float, nargs="*", default=[None], help="cm^3")
    ap.add_argument("--hole-viscous", type=float, nargs="*", default=[0.0])
    ap.add_argument("--over", type=float, nargs="*", default=[None])
    ap.add_argument("--breath-scale", type=float, nargs="*", default=[1.0])
    ap.add_argument("--tongue", type=float, nargs="*", default=[None], help="the release, ms")
    ap.add_argument("--open", type=float, nargs="*", default=[None], help="reed opens linearly, ms")
    ap.add_argument("--hold", type=float, default=0.0, help="a fourth note held this long, s")
    ap.add_argument("--du", nargs="*", default=[""], help="design variables moved: i:dv,i:dv")
    ap.add_argument("--q", type=float, nargs="*", default=[None], help="the reed's Q (sets damp)")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--quiet", action="store_true", help="print the summary only")
    args = ap.parse_args()
    vols = [None if v is None else v * 1e-6 for v in args.volume]
    jobs = list(
        itertools.product(
            args.notes, args.vels, args.hz, args.pm, args.damp, args.smooth, vols,
            args.hole_viscous, args.over, args.breath_scale, args.tongue, args.q, args.open, args.du,
            [args.hold],
        )
    )  # fmt: skip
    with Pool(min(args.workers, 6, len(jobs))) as pool:
        res = pool.map(cell, jobs, chunksize=4)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{args.name}.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    summary(res)
    for r in [] if args.quiet else res:
        a = r["attacks"]
        txt = " | ".join(
            f"{x.get('result', '?'):6s} {x.get('settle_ms', float('nan')):6.1f} ms w{x.get('wrong_ms', 0):3d} "
            f"{x.get('cents', float('nan')):+7.1f} c"
            for x in a
        )
        lsa = " ".join(f"{g:5d}" for _, g in r["lsa"])
        tone = (
            ""
            if r["tone"] is None
            else " h2-4 " + " ".join(f"{v:5.1f}" for v in r["tone"]["h_db"][1:4])
        )
        vol = "" if r["volume"] is None else f" V {r['volume'] * 1e6:.3f}"
        print(
            f"{r['note']:4s} v{r['vel']:.2f} {r['hz']:5.0f} Hz pM {r['pm'] / 1e3:4.1f} g {r['damp']:6.0f} "
            f"sm {r['smooth']:.2f}{vol} hv {r['hole_viscous']:.0f} kb {r['breath_scale']:.2f} "
            f"tg {r['tongue_ms']}: {txt} || lsa {lsa}{tone}"
            + ("" if r["tone"] is None else f" h1 {r['tone']['h1_pa']:.0f} Pa")
        )


def summary(res: list[dict]) -> None:
    """Per setting (everything but the note and the velocity): attacks ok (settled within 50 ms
    in the note's own regime and sounding: h1 over 1 kPa at the staple) of all, wrong, the
    median settle and the mean steady cents."""
    groups: dict[tuple, list[dict]] = {}
    for r in res:
        k = (r["hz"], r["damp"], r["pm"], r["smooth"], r["volume"], r["hole_viscous"], r["over"],
             r["breath_scale"], r["tongue_ms"], r.get("du", ""))  # fmt: skip
        groups.setdefault(k, []).append(r)
    print(
        "   hz   damp    pM   sm  vol  hv  over   kb   tg :  ok/all wrong  settle  cents  held notes not periodic, failing"
    )
    for k, rs in sorted(groups.items(), key=lambda kv: str(kv[0])):
        att = [(r, a) for r in rs for a in r["attacks"]]
        loud = {id(r): r["tone"] is not None and r["tone"]["h1_pa"] > 1000 for r in rs}
        ok = [a for r, a in att if a.get("result") == "ok" and loud[id(r)]]
        # Not periodic (oboe.PERIODIC_DB) or off its register: on the held note when there is one.
        if any(r.get("held") for r in rs) or any("held" in r and r["held"] is None for r in rs):
            warble = sum(
                r["held"] is None or r["held"]["off_db"] > -10 or abs(r["held"]["cents"]) > 100
                for r in rs
            )
        else:
            warble = sum(r["tone"] is not None and r["tone"].get("off_db", -99) > -10 for r in rs)
        wrong = [a for _, a in att if a.get("result") == "wrong"]
        st = [a["settle_ms"] for _, a in att if math.isfinite(a.get("settle_ms", math.nan))]
        cs = [a["cents"] for a in ok]
        bad = sorted({f"{r['note']}@{r['vel']:.2f}" for r, a in att if a not in ok})
        vol = "  -" if k[4] is None else f"{k[4] * 1e6:.3f}"
        print(
            f"{k[0]:6.0f} {k[1]:6.0f} {k[2] / 1e3:5.1f} {k[3]:4.2f} {vol} {k[5]:3.0f} {k[6]!s:>5} {k[7]:4.2f} "
            f"{k[8]!s:>4} : {len(ok):3d}/{len(att):3d} {len(wrong):4d} "
            f"{(np.median(st) if st else math.nan):7.1f} {(np.mean(cs) if cs else math.nan):+6.1f}  "
            + f"warble {warble}/{len(rs)}  "
            + " ".join(bad[:9])
            + (f"  du {k[9]}" if k[9] else "")
        )


if __name__ == "__main__":
    main()
