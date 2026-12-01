"""The clarinet's input impedance against a real clarinet's, fingering by fingering: how the
register vent weakens and detunes the first resonance of the clarion fingerings
(docs/WOODWIND_PLAN.md, "Mozart's K. 622 on it").

The model: ``air.simulate``'s grid solved in the frequency domain (the nodes' volumes with the
closed chimneys, the cells' masses and wall losses, each open hole a mass into its radiation, the
bell's load), linear (the holes' jet loss is left out), as ``oboe_design.input_impedance`` does for
the oboe. Its mouthpiece is the bore shortened by the volume deficit (``clarinet.py``).

The reference: the UNSW clarinet impedance spectra (J. Wolfe, P. Dickens, J. Smith, UNSW Music
Acoustics; web: https://newt.phys.unsw.edu.au/music/clarinet/ , data file
https://www.phys.unsw.edu.au/music/clarinet/ImpedClarinet.xlsx: |Z| per fingering, small signal,
without the reed's compliance), exported to ``cache/woodwind/sources/unsw_clarinet/magnitude.csv``
(ignored). The site on the speaker key: "to destroy the fundamental resonance so that the
instrument will not 'drop down' to the lower register" (F5 page).

Compared per fingering (written names): the playing peak (the one nearest the note's frequency
times the ratio of the two instruments' playing peaks is not assumed: each instrument's own peak
nearest its own note), and the first peak's height re the playing peak in dB and its frequency re
the playing peak's / 3 (1.0 = harmonic with it; the vent raises it). The reed's compliance lowers
the measured peaks' frequencies in playing, so frequencies are compared as ratios only.

    uv run python scripts/clarinet_impedance_check.py [--register-r X] [--register-t X]
        -> a table on stdout
"""

from __future__ import annotations

import argparse
import csv
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.woodwind import air  # noqa: E402
from varimu.woodwind import clarinet as cl  # noqa: E402

UNSW = ROOT / "cache" / "woodwind" / "sources" / "unsw_clarinet" / "magnitude.csv"
NOTES = ("E3", "F#3", "E4", "A#4", "B4", "C#5", "E5", "F5", "A5", "B5", "C6")
FREQS = np.geomspace(100.0, 3000.0, 1600)
REG = next(k for k, r in enumerate(cl.HOLES) if r[0] == 24)


def model_impedance(
    pressed: np.ndarray,
    r_f: float = 1.0,
    t_f: float = 1.0,
    chimney_loss: float | None = None,
    dx_m: float = 0.0,
    geo: cl.Geometry | None = None,
) -> np.ndarray:
    """|Z| at the reed tip (Pa s / m^3) for one fingering (controls 0 / 1). ``chimney_loss``:
    the open chimneys' viscous loss factor (``air.HOLE_VISCOUS`` unless given; 0 = none), the
    engine's own law (``air.hole_loss_terms``). ``dx_m``: the register hole moved toward the bell
    by this much; ``geo``: the geometry (``clarinet.tune()`` unless given)."""
    bore = (geo or cl.tune(verbose=False)).bore()
    dt = 1.0 / air.FS_SIM
    dx = air.C * dt / air.COURANT
    n_cells = int(bore.length_m / dx)
    extra = bore.length_m - n_cells * dx
    nn = n_cells + 1
    x_node = np.arange(nn) * dx
    r_node = bore.radius(x_node)
    r_half = bore.radius(x_node[:-1] + dx / 2)
    s_node, s_half = math.pi * r_node**2, math.pi * r_half**2
    vol = s_node * dx
    vol[0] /= 2
    vol[-1] /= 2
    b = np.asarray(bore.hole_b_m, dtype=float).copy()
    t = np.asarray(bore.hole_t_m, dtype=float).copy()
    b[REG] *= r_f
    t[REG] *= t_f
    hole_s = math.pi * b * b
    x_h = np.asarray(bore.hole_x_m, dtype=float).copy()
    x_h[REG] += dx_m
    pos = x_h / dx
    j = np.floor(pos).astype(int)
    a = pos - j
    np.add.at(vol, j, (1 - a) * hole_s * t)
    np.add.at(vol, j + 1, a * hole_s * t)
    w = 2 * math.pi * FREQS[None, :]
    mass = air.RHO * dx / s_half
    scale = air.LOSS_REF_RADIUS_M / r_half
    alpha0, alpha_k = air.loss_terms()
    hp = sum(
        ak * (1j * w) / (1j * w + 2 * math.pi * fk)
        for ak, fk in zip(alpha_k, air.LOSS_CORNERS_HZ, strict=True)
    )
    z_cell = 1j * w * mass[:, None] + 2 * air.C * (scale * mass)[:, None] * (alpha0 + hp)
    y_cell = 1 / z_cell
    d = (1j * w * (vol / (air.RHO * air.C**2))[:, None]) + 0j
    d[:-1] += y_cell
    d[1:] += y_cell
    r_end = float(r_node[-1])
    s_end = math.pi * r_end**2
    l_bell = air.RHO * (0.61 * r_end + extra) / s_end
    d[-1] += 1 / (air.RHO * air.C / s_end) + 1 / (1j * w[0] * l_bell)
    o = -y_cell.copy()
    heights = air.hole_heights(cl.KEYWORK, pressed[None, :])[0]
    area = air.hole_area(heights, b)
    l_in = air.RHO * (t + air.HOLE_INNER_CORR * b) / hole_s
    r0_h, rk_h = air.hole_loss_terms(l_in, b, chimney_loss)
    for h in range(b.size):
        if area[h] <= 1e-12:
            continue
        l_out = air.RHO * air.HOLE_OUTER_CORR * b[h] / area[h]
        z_out = 1 / (area[h] / (air.RHO * air.C) + 1 / (1j * w[0] * l_out))
        r_h = r0_h[h] + sum(
            rk_h[k, h] * (1j * w[0]) / (1j * w[0] + 2 * math.pi * fk)
            for k, fk in enumerate(air.LOSS_CORNERS_HZ)
        )
        y_h = 1 / (1j * w[0] * l_in[h] + r_h + z_out)
        jj, aa = j[h], a[h]
        d[jj] += (1 - aa) ** 2 * y_h
        d[jj + 1] += aa * aa * y_h
        o[jj] += (1 - aa) * aa * y_h
    eff = d[-1]
    for k in range(nn - 2, -1, -1):
        eff = d[k] - o[k] ** 2 / eff
    return np.abs(1 / eff)


def peaks(f: np.ndarray, m: np.ndarray) -> list[tuple[float, float]]:
    k = np.flatnonzero((m[1:-1] > m[:-2]) & (m[1:-1] >= m[2:])) + 1
    k = k[m[k] >= 0.05 * m.max()]
    return [(float(f[i]), float(m[i])) for i in k]


def unsw() -> tuple[np.ndarray, dict[str, np.ndarray]]:
    with UNSW.open() as fh:
        rows = list(csv.reader(fh))
    head = rows[0]
    data = np.array([[float(v) for v in r] for r in rows[1:]])
    return data[:, 0], {name: data[:, i] for i, name in enumerate(head) if i}


def compare(f: np.ndarray, m: np.ndarray, written: str) -> dict | None:
    """The playing peak (nearest the note's frequency, from 0.8x to 1.25x) and the first peak."""
    note_hz = air.hz(cl.midi_of(written) - cl.WRITTEN_SHIFT)
    pk = [p for p in peaks(f, m) if p[0] > 0.3 * note_hz]
    near = [p for p in pk if 0.8 * note_hz < p[0] < 1.25 * note_hz]
    if not near:
        return None
    play = max(near, key=lambda p: p[1])
    first = pk[0]
    out = {"play_hz": play[0], "first_hz": first[0]}
    if first is play:
        out |= {"first_db": 0.0, "first_ratio": None}
    else:
        out |= {
            "first_db": 20 * math.log10(first[1] / play[1]),
            "first_ratio": first[0] / (play[0] / 3),
        }
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--register-r", type=float, default=1.0, help="the register hole's radius x")
    ap.add_argument("--register-t", type=float, default=1.0, help="its chimney x")
    ap.add_argument(
        "--chimney-loss", type=float, default=None, help="air.HOLE_VISCOUS unless given"
    )
    args = ap.parse_args()
    cl.use_vents("y250", "open")  # the measured instrument against a measured clarinet
    for w, base in (("B5", "E4"), ("C6", "F4")):
        cl.CHART[cl.midi_of(w)] = cl.CHALUMEAU[base] + ("Reg",)
    fu, real = unsw()
    sel = (fu >= 100) & (fu <= 3000)
    print("written   real: first peak re playing (dB, f / (f_play/3))    model: the same")
    for w in NOTES:
        r = compare(fu[sel], real[w][sel], w)
        pressed = cl.fingering(cl.midi_of(w) - cl.WRITTEN_SHIFT)
        mm = compare(
            FREQS, model_impedance(pressed, args.register_r, args.register_t, args.chimney_loss), w
        )

        def fmt(x):
            if x is None:
                return "no playing peak".ljust(30)
            if x["first_ratio"] is None:
                return f"plays its first peak ({x['play_hz']:.0f} Hz)".ljust(30)
            db, ratio, hz = x["first_db"], x["first_ratio"], x["first_hz"]
            return f"{db:+6.1f} dB  x{ratio:.2f}  ({hz:.0f} Hz)".ljust(30)

        print(f"{w:6s}    {fmt(r)}   {fmt(mm)}")


if __name__ == "__main__":
    main()
