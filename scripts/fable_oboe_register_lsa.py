"""R2 (docs/fable/HANDOFF_REEDS.md): the oboe's second register as a linear stability analysis.

Per note (the half-hole notes C#5-D#5, the octave-key notes E5-A5) at pp and mf: the note's own
mode and the modes under it (the first register's resonance that the vent leaves: an octave below
on the half-hole notes, about a fifth below on the octave-key notes), each one's |Z| and growth
rate at the breath, **without and with the viscous loss of the open holes' chimneys**
(``air.HOLE_VISCOUS``'s law, which ``double_reed.py`` lacks): the vents are the instrument's
narrowest holes (the half-hole's perforation 1 mm across, the octave holes 2.6 mm), where a
boundary layer matters most.

    uv run --extra fast --extra listen python scripts/fable_oboe_register_lsa.py
        -> reports/woodwind/fable/r2/register_lsa.json
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.woodwind import air  # noqa: E402
from varimu.woodwind import oboe as ob  # noqa: E402
from varimu.woodwind import oboe_design as od  # noqa: E402
from varimu.woodwind.fable import reeds as fr  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "fable" / "r2"
NOTES = ("C#5", "D5", "D#5", "E5", "F#5", "G5", "G#5", "A5")


def main() -> None:
    geo = od.main_oboe()
    bore = geo.bore()
    res = []
    for name in NOTES:
        m = ob.midi_of(name)
        f0 = air.hz(m)
        area = fr.oboe_areas(geo, m)
        for vel, dyn in ((0.0, "pp"), (2 / 3, "mf")):
            pt = fr.oboe_point(geo, m, vel)
            line = [f"{name:4s} {dyn}"]
            for hv in (0.0, 1.0):
                mds = fr.modes(
                    lambda s, hv=hv: fr.tube_impedance(bore, area, s, geo.reed_volume_m3, hole_viscous=hv),
                    pt, 0.35 * f0, 1.3 * f0,
                )  # fmt: skip
                own = min(mds, key=lambda md: abs(math.log(md.f_tube_hz / f0)))
                under = [md for md in mds if md.f_tube_hz < 0.85 * own.f_tube_hz]
                low = max(under, key=lambda md: md.growth_db_s) if under else None
                res.append({
                    "note": name, "dyn": dyn, "hole_viscous": hv, "own_hz": own.f_tube_hz,
                    "own_z_mohm": own.z_peak / 1e6, "own_db_s": own.growth_db_s,
                    "low_hz": None if low is None else low.f_tube_hz,
                    "low_z_mohm": None if low is None else low.z_peak / 1e6,
                    "low_db_s": None if low is None else low.growth_db_s,
                })  # fmt: skip
                line.append(
                    f"hv {hv:.0f}: own {own.z_peak / 1e6:5.0f} MOhm {own.growth_db_s:6.0f} dB/s"
                    + (
                        ""
                        if low is None
                        else f", under it {low.f_tube_hz / f0:4.2f} f0 {low.z_peak / 1e6:5.0f} MOhm {low.growth_db_s:6.0f} dB/s"
                    )
                )
            print(" | ".join(line))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "register_lsa.json").write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
