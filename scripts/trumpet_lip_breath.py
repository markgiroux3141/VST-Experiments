"""How the lips' tone follows the breath, and what the horn alone allows
(docs/fable/TRUMPET_LIP_FABLE.md).

1. The breath series: written C4 and C5 on the one-mode lip and the two-dimensional prototype
   at a fixed lip tension, the breath from threshold up (over = p_mouth / (7 Pa/Hz x f)): the
   cup's h1-h6 beside Benade's measured internal spectra per dynamic, the level at 1 m beside
   Fletcher & Tarnopolsky's Fig. 1, the lips' opening, the radiated h1-h8 against Iowa pp and mf.
2. The horn's floor: the radiated h1-h8 against Iowa mf for a flow of equal harmonics (the
   most pulse-like a lip could make) and for Benade's measured loud cup, both through this
   horn's impedance and transfer. No lip can do better than these on this horn.

    uv run --extra fast --extra listen python scripts/trumpet_lip_breath.py

-> reports/woodwind/trumpet/fable/breath.json and tables on stdout.
"""

from __future__ import annotations

import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from trumpet_lip2d_study import BENADE, K_PA_HZ, OPTIONS, H, rms  # noqa: E402

from varimu.woodwind import lip_analysis as la  # noqa: E402
from varimu.woodwind import trumpet as tr  # noqa: E402
from varimu.woodwind import trumpet_lab as lab  # noqa: E402
from varimu.woodwind.brass import hz  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "reports" / "woodwind" / "trumpet" / "fable"
OVERS = (1.0, 1.25, 1.5, 2.0, 3.0, 4.0, 6.0)
SERIES = (  # (lip, written note, lip ratio)
    ("one_mode", "C4", 0.85),
    ("fable_w10", "C4", 0.85),
    ("one_mode", "C5", 0.85),
    ("fable_w10", "C5", 0.90),
)


def cell(args):
    name, note, ratio, over = args
    m = lab.written(note)
    pm = over * K_PA_HZ * hz(m)
    h = lab.blow(OPTIONS[name], m, ratio, pm, keep=True)
    cup = h.out["mouthpiece"][int(0.3 * 96000) :]
    c = h.cup.harmonics_db[:6]
    return {
        "lip": name,
        "note": note,
        "ratio": ratio,
        "over": over,
        "pm": pm,
        "speaks": h.speaks,
        "cents": h.cents,
        "spl": 20 * math.log10(max(h.rad_rms_pa, 1e-12) / 2e-5),
        "h_peak_mm": h.h_peak_mm,
        "open": h.open_share,
        "cup_min": float(cup.min() / pm),
        "cup_rms_over_pm": h.cup_rms_pa / pm,
        "cup": (c - c[0]).tolist(),
        "rad": h.rad.harmonics_db[:H].tolist(),
    }


def floor() -> dict:
    """Per note: the radiated h1-h8 vs Iowa mf for equal flow harmonics and for Benade's loud
    cup, through the horn (its impedance and cup -> 1 m transfer at the note's harmonics)."""
    horn, net = lab.net_for()
    real = lab.iowa("mf")
    out = {}
    for nt in ("C4", "G4", "C5", "G5"):
        m = lab.written(nt)
        valves, _ = tr.note(lab.GEO, m)
        z, t = la.horn_response(horn, valves, hz(m) * np.arange(1, H + 1), net)
        target = real[m].harmonics_db[:H]
        zdb = 20 * np.log10(np.abs(z))
        tdb = 20 * np.log10(np.abs(t))
        flat = zdb + tdb
        row = {
            "z_db_re_h1": (zdb - zdb[0]).tolist(),
            "transfer_db_re_h1": (tdb - tdb[0]).tolist(),
            "equal_flow_rms_db": rms(flat - flat.max(), target),
        }
        if nt in BENADE:
            b = np.asarray(BENADE[nt]["loud"], dtype=float)
            n = b.size
            rad = b + tdb[:n]
            row["benade_cup_rms_db"] = rms(rad - rad.max(), target[:n] - target[:n].max())
            row["benade_harmonics"] = n
        out[nt] = row
    return out


def main() -> None:
    np.set_printoptions(precision=0, suppress=True, linewidth=200)
    pp, mf = lab.iowa("pp"), lab.iowa("mf")
    jobs = [(nm, nt, r, o) for nm, nt, r in SERIES for o in OVERS]
    with ProcessPoolExecutor(6) as ex:
        rows = list(ex.map(cell, jobs))
    for nm, nt, r in SERIES:
        m = lab.written(nt)
        print(
            f"== {nm} {nt} ratio {r}   Benade's cup: "
            + "  ".join(f"{k} {np.asarray(v[:6])}" for k, v in BENADE[nt].items())
        )
        for row in (x for x in rows if x["lip"] == nm and x["note"] == nt):
            row["rad_vs_iowa_pp"] = rms(row["rad"], pp[m].harmonics_db[:H])
            row["rad_vs_iowa_mf"] = rms(row["rad"], mf[m].harmonics_db[:H])
            print(
                f"  over {row['over']:4.2f} ({row['pm'] / 1e3:4.1f} kPa) sp{int(row['speaks'])} "
                f"{row['cents']:+4.0f} c  {row['spl']:5.1f} dB  h {row['h_peak_mm']:.2f} mm "
                f"open {row['open']:.2f} min {row['cup_min']:5.1f} p_m  "
                f"cup {np.asarray(row['cup'])}  vs Iowa pp {row['rad_vs_iowa_pp']:4.1f} "
                f"mf {row['rad_vs_iowa_mf']:4.1f}"
            )
    fl = floor()
    print("== the horn's floor (radiated h1-h8 rms vs Iowa mf, dB)")
    for nt, row in fl.items():
        b = row.get("benade_cup_rms_db")
        print(
            f"  {nt}: equal flow harmonics {row['equal_flow_rms_db']:.1f}"
            + (f"; Benade's loud cup (h1-h{row['benade_harmonics']}) {b:.1f}" if b else "")
            + f"   |Z| re h1 {np.asarray(row['z_db_re_h1'])}"
        )
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "breath.json").write_text(
        json.dumps({"series": rows, "floor": fl}, indent=1), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
