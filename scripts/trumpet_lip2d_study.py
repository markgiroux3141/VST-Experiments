"""The two-dimensional lip on the trumpet (docs/fable/TRUMPET_LIP_FABLE.md).

Each lip variant on written C4 / G4 / C5 / G5, swept over the lips' tension ratio (f_lip over
the note) and the breath (over = p_mouth / (7 Pa/Hz x f), Fletcher & Tarnopolsky's professional's
threshold line). Per cell: does the note's own partial speak, its pitch, the cup's and the
radiated harmonics, the lips' peak opening, open share and swing, the level at 1 m. Per note and
variant it then reports

- the cell closest to Iowa mf's radiated h1-h8 among those that speak within 50 c (the first
  study's measure, ``scripts/trumpet_lip_study.py``), and
- the cup against Benade's *measured* internal spectra of a modern Bb trumpet (Benade 1973,
  Figs. 13a, 13b, 14a; read off the plots to about +-1 dB): the loud curve against the cell above.

    uv run --extra fast --extra listen python scripts/trumpet_lip2d_study.py [--only NAME ...]
        [--workers 6] [--notes C4 G4 ...]

-> reports/woodwind/trumpet/fable/study_<name>.json and a table on stdout.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from varimu.woodwind import lips  # noqa: E402
from varimu.woodwind import trumpet_lab as lab  # noqa: E402
from varimu.woodwind.brass import FS_SIM, hz  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "reports" / "woodwind" / "trumpet" / "fable"
NOTES = ("C4", "G4", "C5", "G5")
RATIOS = tuple(round(0.85 + 0.05 * k, 2) for k in range(8))  # 0.85 .. 1.20
OVERS = (1.0, 1.5, 2.0, 3.0, 4.0)
K_PA_HZ = 7.0
H = 8

# Benade, "Trumpet acoustics" (1973), the internal (mouthpiece) partials of a Selmer Bb trumpet
# played by C. Schlueter, dB re the fundamental, read off Figs. 13a (written C4), 13b (C5), 14a
# (G5) to about +-1 dB. "loud": the top curve (fff / ff); "mid": the curve marked mp (C4, C5) or
# p (G5); "soft": the curve marked p (C4) or the lowest (C5, G5).
BENADE = {
    "C4": {
        "loud": [0, -1.5, -2, -4.5, -7, -8.5, -9, -11.5],
        "mid": [0, -1.5, -3, -6, -8.5, -13, -17.5, -23.5],
        "soft": [0, -4.5, -11, -15.5, -17.5, -20],
    },
    "C5": {
        "loud": [0, -5.5, -11, -18.5, -26],
        "mid": [0, -5.5, -12, -18.5, -28.5],
        "soft": [0, -11, -17],
    },
    "G5": {"loud": [0, -12, -22.5, -26], "mid": [0, -13, -24.5, -24.5], "soft": [0, -10.5, -25]},
}

MU = lab.GEO.lip_mu


def adachi(**kw) -> lips.Lip:
    """Adachi & Sato's two-dimensional trumpet lip (ATR TR-H-177, the preprint of JASA 99, 1200,
    1996, Table I): b 7 mm, d 2 mm, the joint 4 mm above the tip, the tip 1 mm downstream at
    rest, Q 3 (0.5 closed), m = 1.5 / ((2 pi)^2 f_lip) kg and k = 1.5 f_lip N/m for the pair, so
    per face area (m / 2) / (b L) = 678 / f_lip kg/m^2; closed lips: 3 k more on each lip's y,
    six times the opening's spring. The rest opening is theirs to tune per note (-0.2..4 mm as
    an opening)."""
    base = dict(
        mu_hz=678.0,
        q=3.0,
        width_m=7e-3,
        k_m_hz=0.0,
        h_offset_m=2e-4,
        smooth_m=0.0,
        area_exp=1.0,
        swing_len_m=4e-3,
        thick_m=2e-3,
        x_rest_m=1e-3,
        q_closed=0.5,
        contact_k=6.0,
        contact_q=1e9,
    )
    base.update(kw)
    return lips.Lip(**base)


OPTIONS: dict[str, lips.Lip] = {
    "one_mode": lips.Lip(mu=MU),
    "adachi": adachi(),
    "adachi_sweep": adachi(swing_sweep_m=4e-3),
    "adachi_h0": adachi(h_offset_m=0.0),
    "adachi_pressed": adachi(h_offset_m=-2e-4),
    "adachi_stiff1": adachi(stiff_m=1e-3),
    "adachi_stiff1_sweep": adachi(stiff_m=1e-3, swing_sweep_m=4e-3),
    "adachi_nochan": adachi(thick_m=0.0),
    "adachi_free": adachi(chan_closed=0.0),
}
# Contact variants: the collision's spring (x the opening's) and its own damping ratio 1 / (2 q).
for _k in (30.0, 100.0, 300.0):
    for _q in (0.5, 1.0, 3.0):
        for _c in (0.0, 1.0):
            OPTIONS[f"c{_k:.0f}_q{_q}_ch{_c:.0f}"] = adachi(
                contact_k=_k, contact_q=_q, q_closed=0.0, chan_closed=_c
            )


def bounce(**kw) -> lips.Lip:
    """Adachi & Sato's lip with a stiff, lossy collision in place of their soft one, and no
    channel force while the lips touch (there is no channel then)."""
    base = dict(contact_k=100.0, contact_q=3.0, q_closed=0.0, chan_closed=0.0)
    base.update(kw)
    return adachi(**base)


OPTIONS.update(
    {
        "bounce": bounce(),
        "bounce_mu1.5": bounce(mu_hz=1017.0),
        "bounce_mu2": bounce(mu_hz=1356.0),
        "bounce_w10": bounce(width_m=10e-3),
        "bounce_stiff2": bounce(stiff_m=2e-3),
        "bounce_sweep": bounce(swing_sweep_m=4e-3),
        "bounce_h0": bounce(h_offset_m=0.0),
        "bounce_pressed": bounce(h_offset_m=-2e-4),
        "bounce_q2": bounce(q=2.0),
        "bounce_q5": bounce(q=5.0),
        # The write-up's prototype: with the swing's swept flow (Adachi & Sato's Eq. 6).
        "fable": bounce(swing_sweep_m=4e-3),
        "fable_w10": bounce(swing_sweep_m=4e-3, width_m=10e-3),
    }
)
# Newton, Campbell & Gilbert 2008's measured layout (the Opus session, 2026-12-02): the outward
# (swing) resonance at ~0.5-0.7 of the note, the opening's above it; run with --ratios up to 1.4.
for _sr in (0.5, 0.6, 0.7):
    for _qs in (1.5, 2.5):
        OPTIONS[f"newton_s{_sr}_q{_qs}"] = bounce(
            swing_sweep_m=4e-3, width_m=10e-3, swing_ratio=_sr, q_swing=_qs
        )


def cell(args):
    name, note, ratio, over = args
    m = lab.written(note)
    pm = over * K_PA_HZ * hz(m)
    h = lab.blow(OPTIONS[name], m, ratio, pm, keep=True)
    a = int(0.3 * FS_SIM)
    o = h.out
    cup = o["mouthpiece"][a:]
    sx = o["swing"][a:]
    row = {
        "note": note,
        "ratio": ratio,
        "over": over,
        "pm": pm,
        "speaks": h.speaks,
        "cents": h.cents,
        "open": h.open_share,
        "h_peak_mm": h.h_peak_mm,
        "x_mm": [float(sx.min() * 1e3), float(sx.max() * 1e3)],
        "cup_max": float(cup.max() / pm),
        "cup_min": float(cup.min() / pm),
        "spl": 20 * math.log10(max(h.rad_rms_pa, 1e-12) / 2e-5),
        "flow_lps": float(o["flow"][a:].mean() * 1e3),
        "cup": h.cup.harmonics_db[:H].tolist(),
        "rad": h.rad.harmonics_db[:H].tolist(),
        "bands": h.rad.bands_db.tolist(),
    }
    return name, row


def rms(a, b) -> float:
    n = min(len(a), len(b))
    a, b = np.asarray(a[:n]), np.asarray(b[:n])
    return float(np.sqrt(np.mean((a - b) ** 2)))


def cup_db(row) -> np.ndarray:
    c = np.asarray(row["cup"])
    return c - c[0]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--notes", nargs="*", default=list(NOTES))
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--all-cells", action="store_true", help="print every cell")
    ap.add_argument("--ratios", nargs=3, type=float, metavar=("FROM", "TO", "STEP"))
    args = ap.parse_args()
    names = args.only or list(OPTIONS)
    real = lab.iowa("mf")
    ratios = RATIOS
    if args.ratios:
        a, b, st = args.ratios
        ratios = tuple(round(a + st * k, 3) for k in range(int(round((b - a) / st)) + 1))
    jobs = [(nm, nt, r, o) for nm in names for nt in args.notes for r in ratios for o in OVERS]
    with ProcessPoolExecutor(args.workers) as ex:
        res = list(ex.map(cell, jobs, chunksize=4))
    OUT.mkdir(parents=True, exist_ok=True)
    np.set_printoptions(precision=0, suppress=True, linewidth=220)
    for nm in names:
        rows = [r for n2, r in res if n2 == nm]
        summ = {}
        print(f"== {nm}")
        for nt in args.notes:
            m = lab.written(nt)
            target = real[m].harmonics_db[:H]
            ok = [r for r in rows if r["note"] == nt and r["speaks"] and abs(r["cents"]) < 50]
            if args.all_cells:
                for r in (r for r in rows if r["note"] == nt):
                    print(
                        f"   {nt} r{r['ratio']:.2f} o{r['over']:.1f} sp{int(r['speaks'])} "
                        f"{r['cents']:+5.0f}c open {r['open']:.2f} h {r['h_peak_mm']:.2f} "
                        f"x {r['x_mm'][0]:+.1f}..{r['x_mm'][1]:.1f} min {r['cup_min']:5.1f} "
                        f"SPL {r['spl']:5.1f} cup {cup_db(r)}"
                    )
            if not ok:
                summ[nt] = {"speaks": False}
                print(f"  {nt}: nothing speaks in tune")
                continue
            best = min(ok, key=lambda r: rms(r["rad"], target))
            ben = BENADE.get(nt)
            # The cup against Benade's loud curve, at the best cell and at the cell closest to it.
            bcell = min(ok, key=lambda r: rms(cup_db(r), ben["loud"])) if ben else None
            summ[nt] = {
                "iowa_cell": best,
                "rad_rms_db": rms(best["rad"], target),
                "iowa_h1_8": target.tolist(),
                "benade_cell": bcell,
                "cup_rms_vs_benade_loud": rms(cup_db(bcell), ben["loud"]) if ben else None,
                "lowest_over": min(r["over"] for r in rows if r["note"] == nt and r["speaks"]),
            }
            print(
                f"  {nt}: rad vs Iowa mf {summ[nt]['rad_rms_db']:4.1f} dB at r{best['ratio']:.2f} "
                f"o{best['over']:.1f} ({best['cents']:+.0f} c, open {best['open']:.2f}, "
                f"h {best['h_peak_mm']:.2f} mm, x {best['x_mm'][0]:+.1f}..{best['x_mm'][1]:.1f}, "
                f"SPL {best['spl']:.0f}, lowest over {summ[nt]['lowest_over']}) cup {cup_db(best)}"
            )
            print(f"      rad {np.asarray(best['rad'])}  Iowa {target}")
            if ben:
                print(
                    f"      cup vs Benade loud {summ[nt]['cup_rms_vs_benade_loud']:4.1f} dB at "
                    f"r{bcell['ratio']:.2f} o{bcell['over']:.1f} ({bcell['cents']:+.0f} c, "
                    f"h {bcell['h_peak_mm']:.2f} mm): {cup_db(bcell)}"
                )
        got = [v["rad_rms_db"] for v in summ.values() if "rad_rms_db" in v]
        mean = float(np.mean(got)) if got else None
        print(f"  mean rad rms vs Iowa mf: {mean}")
        (OUT / f"study_{nm}.json").write_text(
            json.dumps({"mean_rad_rms_db": mean, "notes": summ, "cells": rows}, indent=1),
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()
