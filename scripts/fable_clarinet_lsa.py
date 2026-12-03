"""R3 / R3b (docs/fable/HANDOFF_REEDS.md): the clarinet's attack as a linear stability analysis.

Per written note: the tube's resonances on the engine's grid (``fable.reeds.tube_impedance``, the
holes' viscous loss on as ``air.HOLE_VISCOUS``), each one's passive decay (dB/s: Li, Almeida,
Smith & Wolfe 2016, JASA 139, 825, Table III measured C4 250, G4 320, C5 450, G5 540 dB/s from the
bore's bandwidths) and its growth rate with the reed on at a mouth pressure, for

- the model's reed (H0 0.4 mm, p_M 4 kPa, 2.5 kHz, 6000 1/s) at its breath (gamma 0.47-0.60);
- measured embouchures: Dalmont & Frappe's (JASA 122, 2007) artificial-mouth set as tabulated in
  Dalmont, Guillemain & Taillard, "Influence of the reed flow on the intonation of the clarinet",
  Table 1 (rest opening mm, beating pressure kPa): (0.41, 6.03), (0.49, 6.11), (0.68, 6.67), at
  the mouth pressures players use (Fuks & Sundberg 1996, Tables A1 / A2, clarion: pp 2.3-2.9, mf
  3.2-4.0, ff 4.2-5.1 kPa; Li et al. 2016: ~2.1 kPa minimal attack 250 dB/s, ~2.6 kPa normal 800
  dB/s, ~3.0 kPa accent 1300 dB/s).

    uv run --extra fast --extra listen python scripts/fable_clarinet_lsa.py
        -> reports/woodwind/fable/r3/lsa.json
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.woodwind import air  # noqa: E402
from varimu.woodwind import clarinet as cl  # noqa: E402
from varimu.woodwind.fable import reeds as fr  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "fable" / "r3"
NOTES = ("E3", "C4", "E4", "F4", "G4", "B4", "C5", "E5", "G5", "A5", "C6")
EMBOUCHURES = {  # name: (H0 m, p_M Pa)
    "model": (air.REED_OPENING_M, air.REED_CLOSING_PA),
    "D&F 0.41": (0.41e-3, 6.03e3),
    "D&F 0.49": (0.49e-3, 6.11e3),
    "D&F 0.68": (0.68e-3, 6.67e3),
}


def areas(midi: int) -> np.ndarray:
    pressed = cl.fingering(midi)[None, :]
    h = air.hole_heights(cl.KEYWORK, pressed)
    return air.hole_area(h, np.asarray(cl.HOLE_B))[0]


def main() -> None:
    geo = cl.tune(verbose=False)
    bore = geo.bore()
    zc = air.RHO * air.C / (math.pi * float(bore.radius(np.array([0.0]))[0]) ** 2)
    res = {}
    for name in NOTES:
        m = cl.midi_of(name) - cl.WRITTEN_SHIFT
        f0 = air.hz(m)
        ar = areas(m)

        def z_of_s(s, ar=ar):
            return fr.tube_impedance(bore, ar, s, hole_viscous=air.HOLE_VISCOUS)

        passive = fr.modes(z_of_s, fr.SingleReedPoint(mouth_pa=1e-9), 0.25 * f0, 3.6 * f0)
        row = {
            "f0": f0,
            "passive": [(md.f_tube_hz, md.z_peak / zc, md.growth_db_s) for md in passive],
        }
        print(
            f"{name} ({f0:.0f} Hz): "
            + "  ".join(
                f"{md.f_tube_hz:6.0f} Hz Z/Zc {md.z_peak / zc:4.1f} decay {md.growth_db_s:5.0f}"
                for md in passive[:4]
            )
        )
        row["reed"] = {}
        for emb, (h0, pm) in EMBOUCHURES.items():
            zeta = zc * air.REED_WIDTH_M * h0 * math.sqrt(2 / (air.RHO * pm))
            for p_mouth in (
                (0.47 * pm, 0.50 * pm, 0.60 * pm)
                if emb == "model"
                else (2.1e3, 2.6e3, 3.0e3, 3.6e3, 4.2e3)
            ):
                pt = fr.SingleReedPoint(mouth_pa=p_mouth, p_m_pa=pm, opening_m=h0)
                mds = fr.modes(z_of_s, pt, 0.25 * f0, 3.6 * f0)
                # the note's own mode: the coupled mode nearest f0
                own = min(mds, key=lambda md: abs(math.log(md.f_hz / f0)))
                others = [md for md in mds if md is not own]
                rival = max(others, key=lambda md: md.growth_db_s) if others else None
                row["reed"][f"{emb} {p_mouth:.0f}"] = {
                    "zeta": zeta,
                    "gamma": p_mouth / pm,
                    "own_db_s": own.growth_db_s,
                    "rival_hz": None if rival is None else rival.f_hz,
                    "rival_db_s": None if rival is None else rival.growth_db_s,
                }
                print(
                    f"    {emb:9s} zeta {zeta:.2f} p {p_mouth / 1e3:4.2f} kPa gamma {p_mouth / pm:.2f}: "
                    f"own {own.growth_db_s:6.0f} dB/s"
                    + (
                        ""
                        if rival is None
                        else f"   rival {rival.f_hz:6.0f} Hz ({rival.f_hz / f0:4.2f} f0) {rival.growth_db_s:6.0f} dB/s"
                    )
                )
        res[name] = row
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "lsa.json").write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
