# ruff: noqa: E501  (the tables' prints)
"""L-D: the oboe reed's blade as a beam, the lip as a heavy lossy load at its contact (docs/OBOE_DEPTH_PLAN.md
"The reed alone and the lips", L-D).

    uv run --extra fast --extra listen python scripts/oboe_blade.py d0
        -> reports/woodwind/oboe_lips/d0.json

D0, the blade alone: a tapered cane cantilever (Euler-Bernoulli elements), clamped at the tie, free at the tip,
pressed by a uniform pressure over its free length. One scalar fitted to one measured figure: the bending
stiffness factor ``kappa`` (the gouged cane's curved section and E's spread) so that the static tip response
gives Almeida, Vergez & Causse 2007's area stiffness k_s 1.04e10 Pa/m^2 (an elliptical slit closed by two
blades). Then its first mode is a prediction, against Almeida et al. 2002 Fig. 10's played reed (no lips),
which rings at ~3 kHz (``oboe_reed_physics.py``'s table).

D1, Gazengel et al. 2007's measured human lip (Table 1: mass 2-6.3 g, damping 5.8-29 N s/m, compliance 11-300
um/N per tension) attached at a contact node: the tip's response (opening per pressure) against Gazengel's lipped
single reed, two damped modes near 1.2 and 4 kHz, the first fading at high lip pressure.

D2, the blade + lip in the loop (``Blade``: the lips' hooks of ``oboe_lips.lip_simulate_src``, the beam stepped by
Newmark's average acceleration each sample): the A#3 cone and the instrument, the static law kept per note.

Nothing in the engine changes.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import oboe_lips as L  # noqa: E402

from varimu.woodwind import double_reed as dr  # noqa: E402

OUT = L.OUT
FS = L.FS

# --- the blade's sources -------------------------------------------------------------------------
CANE_RHO = (
    870.0  # kg/m^3: Arundo donax reed samples 779-963 (MDPI Materials 18, 2759, 2025, Table 1)
)
CANE_E_PA = (
    20e9  # longitudinal Young's modulus 15-25 GPa (the same Table 1); kappa absorbs the spread
)
BLADE_L_M = 25e-3  # the free cane from the tie to the tip: Vergez et al. 2003 Fig. 4 (an IRCAM oboe reed, the
#   cane 30 mm of which ~5 mm is tied onto the staple: provisional)
TIP_W_M = 7.2e-3  # the tip's inner width, Vergez et al. 2003 Fig. 4
TIE_W_M = 5.1e-3  # the tie-on width at the staple, G. Salter's shaper notes (web: grahamsalter.com, "5.1 mm")
SLIT_W_M = 7.2e-3  # the slit's width (an ellipse), Vergez's tip
# The scrape's thickness (mm) by distance from the tip: provisional, model knowledge (an American long scrape:
# tip ~0.1, heart ~0.35, back ~0.5, the unscraped bark ~0.6 = the gouge).
SCRAPE_MM = (
    (0.0, 0.10),
    (2.0, 0.12),
    (4.0, 0.33),
    (7.0, 0.38),
    (11.0, 0.50),
    (13.0, 0.60),
    (25.0, 0.60),
)
K_S_ALMEIDA = dr.K_S_PA_M2  # 1.04e10 Pa/m^2, measured (no lips)
F_RING_ALMEIDA_HZ = 3000.0  # Almeida 2002 Fig. 10, the played reed's ringing (free and "bitten")
CANE_ZETA = 0.02  # the cane's own damping ratio (wood's loss factor ~0.02-0.05: provisional, model knowledge)

# Gazengel, Guimezanes, Dalmont, Doc, Fagart & Leveille, ISMA 2007, Table 1 (the lip without the plate):
GAZENGEL_LIP = {
    "small": {"m_kg": 6.3e-3, "r_ns_m": 5.8, "c_m_n": 300e-6},
    "medium": {"m_kg": 2.0e-3, "r_ns_m": 13.0, "c_m_n": 55e-6},
    "high": {"m_kg": 2.0e-3, "r_ns_m": 29.0, "c_m_n": 11e-6},
}


def thickness_m(d_from_tip_m: np.ndarray) -> np.ndarray:
    d = np.asarray(SCRAPE_MM)
    return 1e-3 * np.interp(1e3 * d_from_tip_m, d[:, 0], d[:, 1])


def width_m(d_from_tip_m: np.ndarray) -> np.ndarray:
    return TIP_W_M + (TIE_W_M - TIP_W_M) * np.asarray(d_from_tip_m) / BLADE_L_M


class Beam:
    """A tapered Euler-Bernoulli cantilever, ``n`` elements from the tie (x = 0, clamped) to the tip (x = L);
    DOFs (w, theta) per free node. ``kappa`` scales EI."""

    def __init__(self, n: int = 25, kappa: float = 1.0, zeta: float = CANE_ZETA):
        self.n = n
        le = BLADE_L_M / n
        nd = 2 * (n + 1)
        k = np.zeros((nd, nd))
        m = np.zeros((nd, nd))
        f = np.zeros(nd)
        for e in range(n):
            xm = (e + 0.5) * le
            d = BLADE_L_M - xm
            h, w = float(thickness_m(d)), float(width_m(d))
            ei = kappa * CANE_E_PA * w * h**3 / 12
            ra = CANE_RHO * w * h
            ke = ei / le**3 * np.array([[12, 6 * le, -12, 6 * le], [6 * le, 4 * le**2, -6 * le, 2 * le**2],
                                        [-12, -6 * le, 12, -6 * le], [6 * le, 2 * le**2, -6 * le, 4 * le**2]])  # fmt: skip
            me = ra * le / 420 * np.array([[156, 22 * le, 54, -13 * le], [22 * le, 4 * le**2, 13 * le, -3 * le**2],
                                           [54, 13 * le, 156, -22 * le], [-13 * le, -3 * le**2, -22 * le, 4 * le**2]])  # fmt: skip
            fe = w * le * np.array([0.5, le / 12, 0.5, -le / 12])  # a uniform unit pressure
            ix = slice(2 * e, 2 * e + 4)
            k[ix, ix] += ke
            m[ix, ix] += me
            f[ix] += fe
        self.K, self.M, self.f = k[2:, 2:], m[2:, 2:], f[2:]  # the tie clamped
        self.tip = self.K.shape[0] - 2
        self.zeta = zeta
        self.C = np.zeros_like(self.K)
        self._rayleigh()

    def node_of(self, d_from_tip_m: float) -> int:
        """The free DOF index of the node nearest ``d`` from the tip."""
        j = round((BLADE_L_M - d_from_tip_m) / (BLADE_L_M / self.n))  # node 0 = tie
        return 2 * (j - 1)

    def _rayleigh(self) -> None:
        w = self.modes(self.K, self.M)[0][:2] * 2 * math.pi
        a = 2 * self.zeta * w[0] * w[1] / (w[0] + w[1])
        b = 2 * self.zeta / (w[0] + w[1])
        self.C = a * self.M + b * self.K

    @staticmethod
    def modes(k, m):
        from scipy.linalg import eigh

        ev, vec = eigh(k, m)
        return np.sqrt(np.maximum(ev, 0)) / (2 * math.pi), vec

    def add_lip(self, d_from_tip_m: float, lip: dict) -> None:
        j = self.node_of(d_from_tip_m)
        self.K[j, j] += 1.0 / lip["c_m_n"]
        self.M[j, j] += lip["m_kg"]
        self.C[j, j] += lip["r_ns_m"]
        self.lip_dof = j

    def tip_static_m_pa(self) -> float:
        return float(np.linalg.solve(self.K, self.f)[self.tip])

    def tip_response(self, f_hz: np.ndarray) -> np.ndarray:
        """The tip's displacement per unit pressure (m/Pa), complex."""
        out = []
        for fz in f_hz:
            w = 2 * math.pi * fz
            out.append(np.linalg.solve(self.K - w * w * self.M + 1j * w * self.C, self.f)[self.tip])
        return np.array(out)


def ks_of(beam: Beam) -> float:
    """Area stiffness (Pa/m^2): two blades closing an ellipse of width SLIT_W_M: dS = (pi / 4) W 2 dy."""
    return 1.0 / (math.pi / 2 * SLIT_W_M * beam.tip_static_m_pa())


def fit_kappa() -> float:
    """kappa so the free blade gives Almeida's k_s (k_s is linear in kappa)."""
    return K_S_ALMEIDA / ks_of(Beam(kappa=1.0))


def peaks_of(h: np.ndarray, f: np.ndarray) -> list:
    a = np.abs(h)
    k = [i for i in range(1, a.size - 1) if a[i] > a[i - 1] and a[i] > a[i + 1]]
    out = []
    for i in k:  # each peak's height re the static response and its -3 dB width (Q)
        half = a[i] / math.sqrt(2)
        lo = i
        while lo > 0 and a[lo] > half:
            lo -= 1
        hi = i
        while hi < a.size - 1 and a[hi] > half:
            hi += 1
        out.append({"f_hz": round(float(f[i])), "gain_db": round(float(20 * np.log10(a[i] / a[0])), 1),
                    "q": round(float(f[i] / max(f[hi] - f[lo], 1e-9)), 2)})  # fmt: skip
    return out


# --- D2: the blade in the loop -------------------------------------------------------------------


class Blade:
    """The beam (+ lip) as the reed, through ``oboe_lips``' hooks: ``solve`` steps the beam by Newmark's average
    acceleration under the constriction's pressure difference (a sample late, as the engine's reed) and returns
    the slit's area S = S0 - sigma (pi / 2) W y_tip, sigma set each step so the static law is the note's
    (S0 - dpc / k_s). The blades' contact (S < 0) and the tongue are a spring on the tip, CONTACT_STIFFNESS x the
    tip's static stiffness, critically damped on the first mode's tip mass, implicit (one factorization per
    contact factor, cached)."""

    def __init__(self, lip: dict | None = None, contact_mm: float = 5.0):
        self.beam = Beam(kappa=fit_kappa())
        if lip is not None:
            self.beam.add_lip(contact_mm * 1e-3, lip)
        b = self.beam
        self.c_tip = b.tip_static_m_pa()  # m / Pa
        k_tip = 1.0 / float(
            np.linalg.solve(b.K, np.eye(b.K.shape[0])[b.tip])[b.tip]
        )  # N/m at the tip
        _f, vec = Beam.modes(b.K, b.M)
        phi = vec[:, 0] / vec[b.tip, 0]
        m_tip = float(phi @ b.M @ phi)
        self.k_c = dr.CONTACT_STIFFNESS * k_tip
        self.c_c = 2 * math.sqrt(self.k_c * m_tip)
        self.n = b.K.shape[0]
        self.x = np.zeros(self.n)
        self.v = np.zeros(self.n)
        self.acc = np.zeros(self.n)
        self.dt = 1.0 / FS
        self._inv = {}
        self.last_c = 0.0
        self.s_next = None

    def _keff_inv(self, c: float) -> np.ndarray:
        key = round(c, 4)
        if key not in self._inv:
            b, dt = self.beam, self.dt
            k = b.K.copy()
            cm = b.C.copy()
            k[b.tip, b.tip] += c * self.k_c
            cm[b.tip, b.tip] += c * self.c_c
            self._inv[key] = (np.linalg.inv(k + 2 / dt * cm + 4 / dt**2 * b.M), cm)
        return self._inv[key]

    def on_reed(self, s, s_prev, dt):
        return 0.0, 0.0

    def solve(self, s, s_prev, force, hg, dt, dpc=0.0, s0=0.0, ks=1.0, tg=0.0) -> float:
        b = self.beam
        g = math.pi / 2 * SLIT_W_M
        sigma = 1.0 / (ks * g * self.c_tip)  # the static law: S = S0 - dpc / ks
        y_close = s0 / (sigma * g)  # the tip's displacement where S = 0
        c = (1.0 if s < 0 else 0.0) + tg
        inv, cm = self._keff_inv(c)
        f = dpc * b.f
        f[b.tip] += c * self.k_c * y_close  # the contact spring's rest at closure
        rhs = (
            f
            + b.M @ (4 / self.dt**2 * self.x + 4 / self.dt * self.v + self.acc)
            + cm @ (2 / self.dt * self.x + self.v)
        )
        xn = inv @ rhs
        vn = 2 / self.dt * (xn - self.x) - self.v
        self.acc = 4 / self.dt**2 * (xn - self.x) - 4 / self.dt * self.v - self.acc
        self.x, self.v = xn, vn
        return s0 - sigma * g * float(xn[b.tip])

    def after(self, s, s_prev, dt):
        pass

    def flow_area(self, se, s, s0):
        return se


def blade_spec(name: str) -> dict | None:
    """'beam' (no lip) or 'lip_<small|medium|high>_<mm>'."""
    if name == "beam":
        return {"lip": None}
    _, tension, mm = name.split("_")
    return {"lip": GAZENGEL_LIP[tension], "contact_mm": float(mm)}


def _with_blade(name: str):
    sp = blade_spec(name)
    return Blade(sp["lip"], sp.get("contact_mm", 5.0))


def d0(a) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    kap = fit_kappa()
    b = Beam(kappa=kap)
    fr, _v = Beam.modes(b.K, b.M)
    mass_g = 1e3 * sum(CANE_RHO * float(width_m(d)) * float(thickness_m(d)) * BLADE_L_M / b.n
                       for d in BLADE_L_M - (np.arange(b.n) + 0.5) * BLADE_L_M / b.n)  # fmt: skip
    res = {"kappa": round(kap, 3), "ks_check": ks_of(b), "free_modes_hz": [round(x) for x in fr[:4]],
           "blade_mass_mg": round(1e3 * mass_g, 2), "f_ring_almeida_hz": F_RING_ALMEIDA_HZ}  # fmt: skip
    # the tip's modal mass for the first mode (normalized to the tip's unit displacement)
    _f, vec = Beam.modes(b.K, b.M)
    phi = vec[:, 0] / vec[b.tip, 0]
    res["mode1_tip_modal_mass_mg"] = round(1e6 * float(phi @ b.M @ phi), 2)
    print(json.dumps(res, indent=1))
    f = np.geomspace(50, 12000, 3000)
    rows = {"free": peaks_of(b.tip_response(f), f)}
    for d_mm in (3.0, 5.0, 8.0):
        for name, lip in GAZENGEL_LIP.items():
            bl = Beam(kappa=kap)
            bl.add_lip(d_mm * 1e-3, lip)
            rows[f"lip_{name}_at_{d_mm:g}mm"] = {"static_x": round(b.tip_static_m_pa() / bl.tip_static_m_pa(), 2),
                                                 "peaks": peaks_of(bl.tip_response(f), f)}  # fmt: skip
    res["tip_response"] = rows
    for k, v in rows.items():
        print(k, v)
    (OUT / "d0.json").write_text(json.dumps(res, indent=1), encoding="utf-8")


def d2_check(a) -> None:
    """The Blade's stepping against the beam it steps: the static law on a slow pressure ramp (S = S0 -
    dpc / ks) and the steady sinusoidal response against ``Beam.tip_response``."""
    s0, ks = 1.25e-6, dr.K_S_PA_M2
    for name in ("beam", "lip_high_5", "lip_medium_5"):
        bl = _with_blade(name)
        n = int(0.4 * FS)
        dp = np.linspace(0, 0.8 * s0 * ks, n)
        s = s0
        out = np.zeros(n)
        for i in range(n):
            s = bl.solve(s, s, 0.0, 0.0, 1 / FS, dpc=dp[i], s0=s0, ks=ks)
            out[i] = s
        static_err = float(np.max(np.abs(out[-1000:] - (s0 - dp[-1000:] / ks))) / s0)
        rows = []
        for f in (233.0, 1000.0, 3000.0):
            bl = _with_blade(name)
            t = np.arange(int(0.25 * FS)) / FS
            amp = 0.05 * s0 * ks
            y = np.zeros(t.size)
            s = s0
            for i in range(t.size):
                s = bl.solve(
                    s, s, 0.0, 0.0, 1 / FS, dpc=amp * math.sin(2 * math.pi * f * t[i]), s0=s0, ks=ks
                )
                y[i] = s - s0
            seg = y[t.size // 2 :]
            tt = t[t.size // 2 :]
            z = 2 * np.mean(seg * np.exp(-2j * math.pi * f * tt))
            got = abs(z) / (amp / ks)
            h = bl.beam.tip_response(np.array([0.0, f]))
            rows.append(
                f"{f:.0f} Hz stepped {20 * math.log10(got):+.2f} dB direct {20 * math.log10(abs(h[1]) / abs(h[0])):+.2f}"
            )
        print(f"{name:14s} static error {static_err:.1e} of S0; " + "; ".join(rows))


D2_GAMMAS = (0.15, 0.20, 0.25, 0.33, 0.45)
D2_VARIANTS = (
    "beam",
    "lip_high_3",
    "lip_high_5",
    "lip_high_8",
    "lip_medium_3",
    "lip_medium_5",
    "lip_medium_8",
    "lip_small_5",
)


def _d2_cone_job(args) -> dict:
    from oboe_source import measured_f0

    from varimu.woodwind import air
    from varimu.woodwind import oboe as ob

    name, gamma = args
    out = L.cone_held(gamma, None, lip_obj=_with_blade(name))
    i0, i1 = int(0.7 * FS), int(1.3 * FS)
    mp = out["mouthpiece"][i0:i1]
    row = {"variant": name, "gamma": gamma}
    if np.std(mp) < 10.0:
        return row | {"silent": True}
    f1 = air.hz(ob.midi_of("A#3"))
    f0 = measured_f0(mp, FS, f1)
    hq = L.harm(out["flow"][i0:i1], f0)
    row |= {"cents": L._r(1200 * math.log2(f0 / f1)), "flow_top": L.shape(hq, f0)["top_db"],
            "flow_h1_db": L._r(20 * np.log10(abs(hq[0]))), "p_top": L.shape(L.harm(mp, f0), f0)["top_db"],
            "rad_top": L.shape(L.harm(out["radiated"][i0:i1], f0), f0)["top_db"],
            "shut": L._r(float(np.mean(out["reed"][i0:i1] < 0.02 * np.max(out["reed"][i0:i1]))), 3)}  # fmt: skip
    return row


def d2_cone(a) -> None:
    jobs = [("today", g) for g in D2_GAMMAS] + [(v, g) for v in a.variants for g in D2_GAMMAS]
    with Pool(a.workers) as pool:
        rows = pool.map(_d2_cone_today_or_blade, jobs, chunksize=1)
    (OUT / "d2_cone.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    for r in rows:
        if r.get("silent"):
            print(f"{r['variant']:14s} g {r['gamma']:.2f}  silent")
        else:
            print(
                f"{r['variant']:14s} g {r['gamma']:.2f}  flow top {r['flow_top']:6.1f} h1 {r['flow_h1_db']:6.1f}  rad top {r['rad_top']:6.1f}  p top {r['p_top']:6.1f}  shut {r['shut']:.3f}  {r['cents']:+5.0f} c"
            )


def _d2_cone_today_or_blade(args):
    if args[0] != "today":
        return _d2_cone_job(args)
    from oboe_source import measured_f0

    from varimu.woodwind import air
    from varimu.woodwind import oboe as ob

    out = L.cone_held(args[1], None)
    i0, i1 = int(0.7 * FS), int(1.3 * FS)
    mp = out["mouthpiece"][i0:i1]
    if np.std(mp) < 10.0:
        return {"variant": "today", "gamma": args[1], "silent": True}
    f1 = air.hz(ob.midi_of("A#3"))
    f0 = measured_f0(mp, FS, f1)
    hq = L.harm(out["flow"][i0:i1], f0)
    return {"variant": "today", "gamma": args[1], "cents": L._r(1200 * math.log2(f0 / f1)),
            "flow_top": L.shape(hq, f0)["top_db"], "flow_h1_db": L._r(20 * np.log10(abs(hq[0]))),
            "p_top": L.shape(L.harm(mp, f0), f0)["top_db"], "rad_top": L.shape(L.harm(out["radiated"][i0:i1], f0), f0)["top_db"],
            "shut": L._r(float(np.mean(out["reed"][i0:i1] < 0.02 * np.max(out["reed"][i0:i1]))), 3)}  # fmt: skip


D2_NOTES = ("A#3", "C4", "D4", "E4", "G4", "A4", "C5", "E5")


def _d2_inst_job(args) -> dict:
    note, name = args
    if name == "today":
        r = L.lip_run(note, None)
    else:
        r = L.lip_run(note, None, blade=True, lip_obj=_with_blade(name))
    return {"note": note, "variant": name} | L.read_note(r["out"], r["midi"])


def d2_inst(a) -> None:
    from oboe_source import _iowa_nasal

    jobs = [(n, v) for n in a.notes for v in ["today"] + a.variants]
    with Pool(a.workers) as pool:
        rows = pool.map(_d2_inst_job, jobs, chunksize=1)
    iowa = _iowa_nasal(a.notes)
    phil = json.loads(
        (ROOT / "reports/woodwind/oboe_source/philharmonia.json").read_text(encoding="utf-8")
    )
    (OUT / f"d2_inst{a.tag}.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    for n in a.notes:
        im = iowa.get((n, "mf"), {}).get("top_db")
        pm = phil.get(f"{n} mezzo-forte", {}).get("top_db")
        print(f"\n{n}: Iowa mf top {im}; Philharmonia mf {pm}")
        for r in rows:
            if r["note"] != n:
                continue
            if r.get("silent"):
                print(f"  {r['variant']:14s} silent")
            else:
                print(
                    f"  {r['variant']:14s} top {r['top_db']:6.1f}  2-3k {r['b2_3k_db']:6.1f}  flow top {r['flow_top']:6.1f}  level {r['level_db']:5.1f}  {r['cents']:+5.0f} c  {r['words']}"
                )


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("d0")
    sub.add_parser("d2-check")
    pc = sub.add_parser("d2-cone")
    pc.add_argument("--variants", nargs="+", default=list(D2_VARIANTS))
    pc.add_argument("--workers", type=int, default=8)
    pi = sub.add_parser("d2-inst")
    pi.add_argument("--notes", nargs="+", default=list(D2_NOTES))
    pi.add_argument("--variants", nargs="+", default=["beam", "lip_high_5", "lip_medium_5"])
    pi.add_argument("--tag", default="")
    pi.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    {"d0": d0, "d2-check": d2_check, "d2-cone": d2_cone, "d2-inst": d2_inst}[a.cmd](a)


if __name__ == "__main__":
    main()
