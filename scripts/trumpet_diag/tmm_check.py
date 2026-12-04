"""The trumpet's passive horn, our network vs an exact transfer-matrix model
(docs/TRUMPET_PLAN.md, "Diagnosis"; ~2 min).

TMM: 0.5 mm cylinders with Zwikker-Kosten's exact visco-thermal losses (Bessel functions),
the same radiation load as brass.py (L || R) and, separately, Levine & Schwinger's unflanged
radiation (Silva et al. 2009's fit). Compares |Z_in| peaks (frequency, height) and the
transfer p(1 m, monopole) / p_cup at the harmonics of the open notes.
"""

import math
import sys
from pathlib import Path

import numpy as np
from scipy import special

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from varimu.woodwind import brass, impedance  # noqa: E402

RHO, C = brass.RHO, brass.C
MU = 1.81e-5  # air viscosity at 20 C, Pa s
GAMMA = 1.4
PR = 0.71  # Prandtl
K_TH = MU * 1005 / PR  # thermal conductivity, W/m/K (cp 1005)

from varimu.woodwind import trumpet_lab  # noqa: E402

geo = trumpet_lab.GEO
horn = geo.horn()


def F(x):
    return 2 * special.jve(1, x) / (x * special.jve(0, x))


def tmm_chain(f, prof, dx=5e-4):
    """Product of cylinder matrices over the profile (cup -> bell), per frequency."""
    L = prof.length_m
    n = int(math.ceil(L / dx))
    xs = np.linspace(0, L, n + 1)
    rmid = prof.radius(0.5 * (xs[1:] + xs[:-1]))
    lens = np.diff(xs)
    w = 2 * math.pi * f
    kv = np.sqrt(-1j * w * RHO / MU)
    kt = np.sqrt(-1j * w * RHO * 1005 / K_TH)
    M = np.zeros((f.size, 2, 2), complex)
    M[:, 0, 0] = M[:, 1, 1] = 1
    for r, seg in zip(rmid, lens, strict=True):
        S = math.pi * r * r
        zv = 1j * w * RHO / (S * (1 - F(kv * r)))
        yt = 1j * w * S / (RHO * C * C) * (1 + (GAMMA - 1) * F(kt * r))
        zc = np.sqrt(zv / yt)
        g = np.sqrt(zv * yt) * seg
        ch, sh = np.cosh(g), np.sinh(g)
        T = np.empty((f.size, 2, 2), complex)
        T[:, 0, 0] = ch
        T[:, 0, 1] = zc * sh
        T[:, 1, 0] = sh / zc
        T[:, 1, 1] = ch
        M = M @ T
    return M


def z_rad_model(f, r):
    w = 2 * math.pi * f
    s = math.pi * r * r
    L = RHO * 0.61 * r / s
    R = RHO * C / s
    return 1j * w * L * R / (R + 1j * w * L)


def z_rad_unflanged(f, r):
    """Silva, Guillemain, Kergomard, Mallaroni & Norris 2009 (JSV) fit of Levine-Schwinger."""
    ka = 2 * math.pi * f / C * r
    s = math.pi * r * r
    # |R| and end correction (their eqs. for the unflanged pipe)
    absR = (1 + 0.2 * ka - 0.084 * ka**2) / (1 + 0.2 * ka + (0.5 - 0.084) * ka**2)
    lc = r * 0.6133 * (1 + 0.044 * ka**2) / (1 + 0.19 * ka**2) - r * 0.02 * np.sin(2 * ka) ** 2
    R = -absR * np.exp(-2j * ka * lc / r)
    return RHO * C / s * (1 + R) / (1 - R)


def run(prof, zr):
    f = np.arange(30.0, 3000.0, 0.5)
    M = tmm_chain(f, prof)
    r_end = float(prof.radius(np.array([prof.length_m]))[0])
    Zl = zr(f, r_end)
    # [p_in, U_in] = M [p_out, U_out], p_out = Zl U_out
    p_in = M[:, 0, 0] * Zl + M[:, 0, 1]
    u_in = M[:, 1, 0] * Zl + M[:, 1, 1]
    zin = p_in / u_in
    # transfer: p(1 m) monopole = rho j w U_out / (4 pi), per unit cup pressure
    tf = RHO * 1j * 2 * math.pi * f / (4 * math.pi) / p_in
    return f, zin, tf


def peaks(f, z):
    r = impedance.resonances_hz(f, z)
    m = np.abs(z)
    hts = [20 * np.log10(np.interp(x, f, m)) for x in r]
    return r, np.array(hts)


if __name__ == "__main__":
    f = np.arange(30.0, 3000.0, 0.5)
    prof = horn.main
    f1, z_ex, tf_ex = run(prof, z_rad_model)
    _, z_ls, tf_ls = run(prof, z_rad_unflanged)
    z_net = impedance.input_impedance(horn, np.zeros(3), f)
    np.set_printoptions(precision=1, suppress=True, linewidth=220)
    for name, z in (("network", z_net), ("TMM exact losses", z_ex), ("TMM + unflanged", z_ls)):
        r, h = peaks(f, z)
        print(f"{name:18s} peaks Hz {r[:10]}")
        print(f"{'':18s} dB      {h[:10] - 120}")
    # Transfer at the harmonics of written C4 (concert Bb3 233 Hz) and G4 (349 Hz)
    for f0 in (233.08, 349.23, 466.16, 698.46):
        hs = f0 * np.arange(1, 9)
        a = 20 * np.log10(np.abs(np.interp(hs, f, tf_ex)))
        b = 20 * np.log10(np.abs(np.interp(hs, f, tf_ls)))
        print(f"f0 {f0:6.1f}: transfer re h1, model rad: {a - a[0]}")
        print(f"{'':10s}  unflanged rad:          {b - b[0]}")
