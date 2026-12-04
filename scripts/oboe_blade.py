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

    def add_lip_contact(self, d_from_tip_m: float, lip: dict, k_c: float, r_c: float) -> None:
        """The contact sweep's lip: one more DOF, the lip's bulk (Gazengel's mass M_L, tied to the teeth by
        K_L = 1 / c_L and R_L), joined to the blade's node ``d`` through the contact layer's spring ``k_c``
        (N/m) and damper ``r_c`` (N s/m). k_c -> infinity is ``add_lip`` (the lip lumped at the node), k_c
        -> 0 the free beam. The pressure acts on the blade only."""
        j = self.node_of(d_from_tip_m)
        n = self.K.shape[0]
        k, m, c = (np.zeros((n + 1, n + 1)) for _ in range(3))
        k[:n, :n], m[:n, :n], c[:n, :n] = self.K, self.M, self.C
        for a_, s_, g_ in ((k, k_c, 1.0 / lip["c_m_n"]), (c, r_c, lip["r_ns_m"])):
            a_[j, j] += s_
            a_[j, n] -= s_
            a_[n, j] -= s_
            a_[n, n] += s_ + g_
        m[n, n] = lip["m_kg"]
        self.K, self.M, self.C = k, m, c
        self.f = np.append(self.f, 0.0)
        self.lip_dof, self.contact_dof = n, j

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

    def __init__(self, lip: dict | None = None, contact_mm: float = 5.0, contact: dict | None = None,
                 m_tip_rule: str | None = None):  # fmt: skip
        """``contact``: {"k_n_m", "r_ns_m"} puts the lip behind the contact layer (``add_lip_contact``);
        None lumps it at the node (L-D). ``m_tip_rule`` (the blades' closing contact's damping mass):
        "first", the system's first mode (L-D's; with a soft contact layer that can be the lip's own
        mode on the teeth, whose tip motion is tiny), or "free", the free cane's first mode (10 mg).
        Default: "first" for L-D, "free" with a contact layer."""
        kap = fit_kappa()
        self.beam = Beam(kappa=kap)
        rule = m_tip_rule or ("first" if contact is None else "free")
        if rule == "free":
            fb = Beam(kappa=kap)
            _f, vec = Beam.modes(fb.K, fb.M)
            phi = vec[:, 0] / vec[fb.tip, 0]
            m_tip = float(phi @ fb.M @ phi)
        if lip is not None:
            if contact is None:
                self.beam.add_lip(contact_mm * 1e-3, lip)
            else:
                self.beam.add_lip_contact(
                    contact_mm * 1e-3, lip, contact["k_n_m"], contact["r_ns_m"]
                )
        b = self.beam
        self.c_tip = b.tip_static_m_pa()  # m / Pa
        k_tip = 1.0 / float(
            np.linalg.solve(b.K, np.eye(b.K.shape[0])[b.tip])[b.tip]
        )  # N/m at the tip
        if rule == "first":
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
    """'beam' (no lip), 'lip_<small|medium|high>_<mm>' (L-D, the lip lumped) or
    'c_<tension>_<mm>_k<N/m>_r<N s/m>' (the lip behind a contact layer), with an optional suffix
    '_mfirst' / '_mfree' (``Blade``'s ``m_tip_rule``)."""
    if name == "beam":
        return {"lip": None}
    parts = name.split("_")
    rule = None
    if parts[-1] in ("mfirst", "mfree"):
        rule = parts.pop()[1:]
    if parts[0] == "lip":
        _, tension, mm = parts
        return {"lip": GAZENGEL_LIP[tension], "contact_mm": float(mm), "m_tip_rule": rule}
    _, tension, mm, k, r = parts
    return {"lip": GAZENGEL_LIP[tension], "contact_mm": float(mm), "m_tip_rule": rule,
            "contact": {"k_n_m": float(k[1:]), "r_ns_m": float(r[1:])}}  # fmt: skip


def contact_name(tension: str, mm: float, k: float, r: float) -> str:
    return f"c_{tension}_{mm:g}_k{k:g}_r{r:g}"


def _with_blade(name: str):
    sp = blade_spec(name)
    return Blade(sp["lip"], sp.get("contact_mm", 5.0), sp.get("contact"), sp.get("m_tip_rule"))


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
    for name in a.names:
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


# --- the contact sweep (docs/OBOE_CONTACT_SWEEP_HANDOFF.md) ---------------------------------------
#
# The lip behind a contact layer (``Beam.add_lip_contact``), swept inside physical ranges and kept only
# where every check against the real players passes, in the handoff's order:
#   c0  the mechanical screen (no loop): the lipped blade's tip response;
#   c1  the A#3 cone: speaks and holds the pitch;
#   c2  the instrument at mf, A#3-E5: notes, in tune, no capture; c3 the mf top inside the band;
#   c4  pp / ff: speaks, the top rises mf -> ff;  then the describer and the listening files.

# The ranges (the handoff's "Ranges"):
# k_c = E A_c / h_c: E 33.7-303 kPa (Luboz 2014; arXiv:2404.05056), A_c 2-10 mm along x the blade's ~6.5 mm,
#   h_c 0.5-8 mm (8 mm the whole lip, Alkhalaf 2015): 55-39,000 N/m. Swept 50-30,000 on a log grid.
C_K_N_M = tuple(float(f"{k:.3g}") for k in np.geomspace(50.0, 30_000.0, 10))
# r_c: flesh's loss (Q 0.46-1.8, Velut et al. 2017) or the shear wave's rho c_s A_c (0.045-0.67 N s/m with
#   c_s = sqrt(E / 3 rho) 3.3-9.8 m/s): a log grid over 0.02-2 N s/m.
C_R_NS_M = tuple(float(f"{r:.3g}") for r in np.geomspace(0.02, 2.0, 7))
# the contact's place: 2-10 mm from the tip (Grothe's bassoon lip at 10.75 mm; the oboe's unsourced).
C_PLACE_MM = (2.0, 3.0, 5.0, 7.0, 10.0)
C_TENSIONS = ("small", "medium", "high")  # Gazengel's Table 1

# The screen's thresholds (the handoff): no tip-response peak below ~600 Hz (the pitch-capture trap: the oboe
# plays to F6) and a damped mode left where reality has one: the played reed's ringing ~3 kHz (Almeida 2002
# Fig. 10, free and "bitten"), Gazengel's lipped single reed's ~4 kHz: a peak in 2.5-5.5 kHz. The 1-1.5 kHz
# mode (Gazengel's, fading at high lip pressure) is reported, not required.
SCREEN_LOW_HZ = 600.0
SCREEN_LOW_DB = -3.0  # a peak below SCREEN_LOW_HZ this high re the static response fails
SCREEN_RING_HZ = (2500.0, 5500.0)
SCREEN_MID_HZ = (900.0, 1600.0)

C_GAMMAS = (0.20, 0.25, 0.33, 0.45)
C_MUST_SPEAK = (0.33, 0.45)  # check 1: the note at these breaths (today speaks from 0.25)
C1_CENTS = 25.0  # check 1: within this of today's at every breath both speak
C2_CENTS = 15.0  # check 2: within this of the main oboe's, per note
C3_SLACK_DB = 3.0  # check 3: "± a few dB" around the Iowa-Philharmonia band
C4_RISE_DB = (
    6.0  # check 4: the median over the notes of the top's rise mf -> ff, and no note darker at ff.
)
#   Per note would reject the players themselves (Iowa D4 +3.2, E4 +2.1; Philharmonia C4 +2.9); their medians
#   +9.0 / +15.7 (c_band.json). Chosen before any model's c4 was run.
C_NOTES = D2_NOTES
CAPTURE_TOL = 0.006  # the strongest staple line within 10 c of a harmonic of f0
C_DYN = {"pp": 0.0, "mf": L.MF, "ff": 1.0}


def screen_one(spec: tuple) -> dict:
    tension, mm, k, r = spec
    b = Beam(kappa=fit_kappa())
    b.add_lip_contact(mm * 1e-3, GAZENGEL_LIP[tension], k, r)
    f = np.geomspace(50.0, 12_000.0, 2400)
    h = b.tip_response(np.concatenate([[0.0], f]))
    h0, h = h[0], h[1:]
    pk = peaks_of(np.concatenate([[h0], h]), np.concatenate([[0.0], f]))
    low = [p for p in pk if p["f_hz"] < SCREEN_LOW_HZ and p["gain_db"] >= SCREEN_LOW_DB]
    ring = [p for p in pk if SCREEN_RING_HZ[0] <= p["f_hz"] <= SCREEN_RING_HZ[1]]
    mid = [p for p in pk if SCREEN_MID_HZ[0] <= p["f_hz"] <= SCREEN_MID_HZ[1]]

    def at(fz):
        z = b.tip_response(np.array([fz]))[0] / h0
        return round(float(20 * np.log10(abs(z))), 1), round(float(-np.degrees(np.angle(z))), 1)

    free = Beam(kappa=fit_kappa()).tip_static_m_pa()
    g1k, _ = at(1000.0)
    g2k, _ = at(2000.0)
    _, lag = at(233.0)
    return {"name": contact_name(tension, mm, k, r), "tension": tension, "mm": mm, "k_n_m": k, "r_ns_m": r,
            "static_x": round(free / b.tip_static_m_pa(), 3), "peaks": pk, "lag_233_deg": lag,
            "gain_1k_db": g1k, "gain_2k_db": g2k, "low_peak": bool(low), "ring": bool(ring), "mid": bool(mid),
            "pass": (not low) and bool(ring)}  # fmt: skip


def c0(a) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    grid = [
        (t, mm, k, r) for t in C_TENSIONS for mm in C_PLACE_MM for k in C_K_N_M for r in C_R_NS_M
    ]
    with Pool(a.workers) as pool:
        rows = pool.map(screen_one, grid, chunksize=8)
    (OUT / "c0.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    n = len(rows)
    print(f"c0: {n} contacts; low peak (< {SCREEN_LOW_HZ:.0f} Hz) {sum(r['low_peak'] for r in rows)}, "
          f"no 2.5-5.5 kHz mode {sum(not r['ring'] for r in rows)}; pass {sum(r['pass'] for r in rows)}")  # fmt: skip
    for t in C_TENSIONS:
        for mm in C_PLACE_MM:
            sel = [r for r in rows if r["tension"] == t and r["mm"] == mm]
            print(f"  {t:6s} {mm:4.0f} mm: pass {sum(r['pass'] for r in sel):3d} / {len(sel)};"
                  f" with a 0.9-1.6 kHz mode {sum(r['pass'] and r['mid'] for r in sel)}")  # fmt: skip
    print("pass map (rows k_c, columns r_c), per tension and place: P pass, L low peak, - no ring")
    for t in C_TENSIONS:
        for mm in C_PLACE_MM:
            print(f"  {t} {mm:g} mm")
            for k in C_K_N_M:
                line = ""
                for r in C_R_NS_M:
                    x = next(
                        q
                        for q in rows
                        if q["tension"] == t
                        and q["mm"] == mm
                        and q["k_n_m"] == k
                        and q["r_ns_m"] == r
                    )
                    line += "P" if x["pass"] else ("L" if x["low_peak"] else "-")
                print(f"    k {k:8.0f} {line}")


def staple_capture(mp: np.ndarray, f0: float) -> dict:
    """The staple pressure's strongest spectral peak in 0.5 f0 - 5 kHz and its ratio to f0: a capture is a
    strongest line off f0's harmonics (``measured_f0`` searches near the nominal and can misread one)."""
    n = mp.size
    spec = np.abs(np.fft.rfft(np.hanning(n) * (mp - mp.mean()), 4 * n))
    fr = np.fft.rfftfreq(4 * n, 1 / FS)
    sel = (fr > 0.5 * f0) & (fr < 5000.0)
    fp = float(fr[sel][np.argmax(spec[sel])])
    ratio = fp / f0
    h1 = spec[np.argmin(np.abs(fr - f0))]
    return {"peak_hz": round(fp, 1), "peak_over_f0": round(ratio, 3),
            "h1_re_peak_db": round(float(20 * np.log10(h1 / spec[sel].max() + 1e-30)), 1),
            "captured": bool(round(ratio) < 1 or abs(ratio / round(ratio) - 1) > CAPTURE_TOL)}  # fmt: skip


def _c1_job(args) -> dict:
    from oboe_source import measured_f0

    from varimu.woodwind import air
    from varimu.woodwind import describe as ds
    from varimu.woodwind import oboe as ob

    name, gamma = args
    out = (
        L.cone_held(gamma, None)
        if name == "today"
        else L.cone_held(gamma, None, lip_obj=_with_blade(name))
    )
    i0, i1 = int(0.7 * FS), int(1.3 * FS)
    mp = out["mouthpiece"][i0:i1]
    row = {"variant": name, "gamma": gamma}
    if not np.all(np.isfinite(mp)):
        return row | {"silent": True, "diverged": True}
    if np.std(mp) < 10.0:
        return row | {"silent": True}
    m = ob.midi_of("A#3")
    f1 = air.hz(m)
    f0 = measured_f0(mp, FS, f1)
    d = ds.describe(out["radiated"], FS, m, 0.05, 1.45)
    words = sorted({s["word"] for s in d["segments"] if s["t_s"] + s["dur_s"] > 0.7})
    hq = L.harm(out["flow"][i0:i1], f0)
    cap = staple_capture(mp, f0)
    row |= {"cents": L._r(1200 * math.log2(f0 / f1)), "flow_top": L.shape(hq, f0)["top_db"],
            "flow_h1_db": L._r(20 * np.log10(abs(hq[0]) + 1e-30)),
            "rad_top": L.shape(L.harm(out["radiated"][i0:i1], f0), f0)["top_db"],
            "shut": L._r(float(np.mean(out["reed"][i0:i1] < 0.02 * np.max(out["reed"][i0:i1]))), 3),
            "words": words, **cap}  # fmt: skip
    row["note"] = (
        (not cap["captured"])
        and cap["h1_re_peak_db"] > -30.0
        and not (set(words) & {"octave", "squeak", "unpitched"})
    )
    return row


def c1_verdict(rows: list, name: str) -> dict:
    today = {r["gamma"]: r for r in rows if r["variant"] == "today"}
    mine = {r["gamma"]: r for r in rows if r["variant"] == name}
    speaks = [g for g, r in mine.items() if not r.get("silent") and r.get("note")]
    off = {
        g: round(mine[g]["cents"] - today[g]["cents"], 1)
        for g in speaks
        if g in today and not today[g].get("silent")
    }
    ok = all(g in speaks for g in C_MUST_SPEAK) and all(abs(v) <= C1_CENTS for v in off.values())
    return {"variant": name, "speaks_at": sorted(speaks), "cents_re_today": off, "pass": ok}


def c1(a) -> None:
    sc = json.loads((OUT / "c0.json").read_text(encoding="utf-8"))
    names = a.variants or [r["name"] for r in sc if r["pass"] != a.rejected]
    if a.survivors_of:
        names = [
            v["variant"]
            for v in json.loads((OUT / f"c1{a.survivors_of}.json").read_text(encoding="utf-8"))[
                "verdicts"
            ]
            if v["pass"]
        ]
    if a.limit:
        names = names[: a.limit]
    gam = tuple(a.gammas) if a.gammas else C_GAMMAS
    jobs = [("today", g) for g in gam] + [(v, g) for v in names for g in gam]
    with Pool(a.workers) as pool:
        rows = pool.map(_c1_job, jobs, chunksize=1)
    for t in a.merge:  # rows of earlier stages (other breaths)
        rows += [
            r
            for r in json.loads((OUT / f"c1{t}.json").read_text(encoding="utf-8"))["rows"]
            if r["variant"] in names or r["variant"] == "today"
        ]
    verdicts = [c1_verdict(rows, v) for v in names]
    (OUT / f"c1{a.tag}.json").write_text(
        json.dumps({"rows": rows, "verdicts": verdicts}, indent=1), encoding="utf-8"
    )
    print(f"c1: {sum(v['pass'] for v in verdicts)} of {len(verdicts)} pass")
    for r in rows:
        if (
            r["variant"] == "today"
            or r["variant"] in [v["variant"] for v in verdicts if v["pass"]][:20]
        ):
            if r.get("silent"):
                print(f"  {r['variant']:30s} g {r['gamma']:.2f} silent")
            else:
                print(f"  {r['variant']:30s} g {r['gamma']:.2f} rad top {r['rad_top']:6.1f} flow top {r['flow_top']:6.1f} "
                      f"h1 {r['flow_h1_db']:6.1f} {r['cents']:+5.0f} c peak/f0 {r['peak_over_f0']} {r['words']}")  # fmt: skip


def band_reference(notes=C_NOTES) -> dict:
    """Iowa's and Philharmonia's top (``_nasal``) per note at pp / mf / ff (Philharmonia's piano / mezzo-forte
    / fortissimo), cut as ``oboe_source_probes``' Philharmonia table. Cached in c_band.json."""
    path = OUT / "c_band.json"
    if path.exists():
        got = json.loads(path.read_text(encoding="utf-8"))
        if all(n in got and "iowa_mf_fw" in got[n] for n in notes):
            return got
    import soundfile as sf
    from oboe_source import _iowa_nasal, _nasal, measured_f0

    from varimu.woodwind import air
    from varimu.woodwind import oboe as ob

    phil = ROOT / "real instrument samples" / "Philharmonia oboe" / "oboe"
    iowa = _iowa_nasal(list(notes))
    out = {}
    from oboe_source import framewise_top

    from varimu.woodwind import reference as rf

    for n in notes:
        row = {f"iowa_{d}": iowa.get((n, d), {}).get("top_db") for d in ("mf", "ff")}
        m = ob.midi_of(n)
        for d in ("pp", "mf", "ff"):  # framewise (oboe_source.framewise_top), the unbiased reading
            octave = next(k for k, v in rf.OBOE.octaves.items() if m in v)
            seg = rf.notes(d, octave, rf.OBOE).get(m)
            row[f"iowa_{d}_fw"] = (
                None if seg is None else framewise_top(seg, 44100.0, air.hz(m))["top_db"]
            )
        tag = n.replace("#", "s")
        for key, dyn in (("pp", "piano"), ("mf", "mezzo-forte"), ("ff", "fortissimo")):
            f = next((p for p in (phil / f"oboe_{tag}_{d}_{dyn}_normal.mp3" for d in ("15", "1", "05", "025"))
                      if p.exists()), None)  # fmt: skip
            row[f"phil_{key}"] = None
            if f is None:
                continue
            x, fs = sf.read(f)
            x = x.mean(axis=1) if x.ndim > 1 else x
            hop = int(0.01 * fs)
            e = np.sqrt(np.convolve(x * x, np.ones(hop) / hop, "same"))
            on = np.flatnonzero(e > e.max() * 10 ** (-15 / 20))
            q = (on[-1] - on[0]) // 4
            y = x[on[0] + q : on[-1] - q]
            f0 = measured_f0(y, fs, air.hz(ob.midi_of(n)))
            if abs(1200 * np.log2(f0 / air.hz(ob.midi_of(n)))) <= 60:
                row[f"phil_{key}"] = _nasal(y, fs, f0)["top_db"]
                row[f"phil_{key}_fw"] = framewise_top(y, fs, air.hz(ob.midi_of(n)))["top_db"]
        out[n] = row
    path.write_text(json.dumps(out, indent=1), encoding="utf-8")
    return out


def band_distance(top: float, ref: dict) -> float | None:
    """dB outside the mf band [min, max] of Iowa's and Philharmonia's (0 inside; + above = brighter)."""
    v = [x for x in (ref.get("iowa_mf"), ref.get("phil_mf")) if x is not None]
    if not v:
        return None
    lo, hi = min(v), max(v)
    return round(top - hi if top > hi else (top - lo if top < lo else 0.0), 1)


def _c2_job(args) -> dict:
    note, name, dyn = args
    vel = C_DYN[dyn]
    if name == "today":
        r = L.lip_run(note, None, vel=vel)
    else:
        r = L.lip_run(note, None, vel=vel, blade=True, lip_obj=_with_blade(name))
    out = r["out"]
    row = {"note": note, "variant": name, "dyn": dyn}
    i0, i1 = (int(t * FS) for t in L.WIN)
    if not np.all(np.isfinite(out["mouthpiece"])):
        return row | {"silent": True, "diverged": True}
    row |= L.read_note(out, r["midi"])
    if not row.get("silent"):
        from oboe_source import measured_f0

        from varimu.woodwind import air

        mp = out["mouthpiece"][i0:i1]
        row |= staple_capture(mp, measured_f0(mp, FS, air.hz(r["midi"])))
    return row


def c2_note_ok(row: dict, today: dict) -> bool:
    if row.get("silent") or today.get("silent"):
        return False
    return (
        (row["words"] == ["note"] or set(row["words"]) <= {"note", "slow"})
        and not row["captured"]
        and abs(row["cents"] - today["cents"]) <= C2_CENTS
    )


def c2(a) -> None:
    src = json.loads((OUT / f"c1{a.from_tag}.json").read_text(encoding="utf-8"))
    names = a.variants or [v["variant"] for v in src["verdicts"] if v["pass"]]
    if a.limit:
        names = names[: a.limit]
    jobs = [(n, v, "mf") for n in a.notes for v in ["today"] + names]
    with Pool(a.workers) as pool:
        rows = pool.map(_c2_job, jobs, chunksize=1)
    band = band_reference(a.notes)
    today = {r["note"]: r for r in rows if r["variant"] == "today"}
    verdicts = []
    for v in names:
        mine = {r["note"]: r for r in rows if r["variant"] == v}
        ok2 = {n: c2_note_ok(mine[n], today[n]) for n in a.notes}
        dist = {
            n: (band_distance(mine[n]["top_db"], band[n]) if not mine[n].get("silent") else None)
            for n in a.notes
        }
        ok3 = all(ok2.values()) and all(
            d is not None and abs(d) <= C3_SLACK_DB for d in dist.values()
        )
        verdicts.append(
            {
                "variant": v,
                "notes_ok": ok2,
                "pass2": all(ok2.values()),
                "band_db": dist,
                "pass3": ok3,
            }
        )
    (OUT / f"c2{a.tag}.json").write_text(json.dumps({"rows": rows, "verdicts": verdicts, "band": band}, indent=1),
                                         encoding="utf-8")  # fmt: skip
    print(f"c2: {sum(v['pass2'] for v in verdicts)} of {len(verdicts)} pass check 2; "
          f"{sum(v['pass3'] for v in verdicts)} pass check 3 too")  # fmt: skip
    for n in a.notes:
        b = band[n]
        print(f"\n{n}: band mf Iowa {b['iowa_mf']} Philharmonia {b['phil_mf']}")
        for r in rows:
            if r["note"] != n:
                continue
            if r.get("silent"):
                print(f"  {r['variant']:30s} silent")
            else:
                print(f"  {r['variant']:30s} top {r['top_db']:6.1f} 2-3k {r['b2_3k_db']:6.1f} {r['cents']:+5.0f} c "
                      f"peak/f0 {r['peak_over_f0']} {r['words']}")  # fmt: skip


def c4(a) -> None:
    src = json.loads((OUT / f"c2{a.from_tag}.json").read_text(encoding="utf-8"))
    key = "pass3" if not a.after2 else "pass2"
    names = a.variants or [v["variant"] for v in src["verdicts"] if v[key]]
    jobs = [(n, v, d) for n in a.notes for v in ["today"] + names for d in ("pp", "ff")]
    with Pool(a.workers) as pool:
        rows = pool.map(_c2_job, jobs, chunksize=1)
    mf = {(r["note"], r["variant"]): r for r in src["rows"]}
    band = band_reference(a.notes)
    verdicts = []
    for v in names:
        per = {}
        for n in a.notes:
            pp = next(r for r in rows if r["note"] == n and r["variant"] == v and r["dyn"] == "pp")
            ff = next(r for r in rows if r["note"] == n and r["variant"] == v and r["dyn"] == "ff")
            m_ = mf[(n, v)]
            speaks = (
                not pp.get("silent")
                and not ff.get("silent")
                and not ff.get("captured")
                and not pp.get("captured")
            )
            rise = (
                round(ff["top_db"] - m_["top_db"], 1) if speaks and not m_.get("silent") else None
            )
            per[n] = {
                "speaks": speaks,
                "rise_db": rise,
                "pp_words": pp.get("words"),
                "ff_words": ff.get("words"),
            }
        rises = [p["rise_db"] for p in per.values()]
        ok = all(p["speaks"] and p["rise_db"] is not None for p in per.values())
        med = float(np.median(rises)) if ok else None
        ok = ok and med >= C4_RISE_DB and min(rises) >= 0.0
        verdicts.append({"variant": v, "per_note": per, "median_rise_db": med, "pass4": ok})
    (OUT / f"c4{a.tag}.json").write_text(json.dumps({"rows": rows, "verdicts": verdicts, "band": band}, indent=1),
                                         encoding="utf-8")  # fmt: skip
    print(f"c4: {sum(v['pass4'] for v in verdicts)} of {len(verdicts)} pass")
    for v in verdicts:
        print(v["variant"], {n: (p["rise_db"], p["speaks"]) for n, p in v["per_note"].items()})


def _clisten_job(job):
    note, name, dyn = job
    if name == "today":
        r = L.lip_run(note, None, vel=C_DYN[dyn])
    else:
        r = L.lip_run(note, None, vel=C_DYN[dyn], blade=True, lip_obj=_with_blade(name))
    return note, name, dyn, r["out"]["radiated"]


def write_references(lst: Path, notes, dyns=("mf",)) -> None:
    """Iowa's and Philharmonia's notes as listening files (``clarinet_depth.write_wav``) into ``lst``:
    <note>_<dyn>_z_iowa.wav, <note>_<dyn>_z_philharmonia.wav (``oboe_lips.listen``'s cut)."""
    import soundfile as sf
    from clarinet_depth import write_wav
    from scipy import signal as sg

    from varimu.woodwind import oboe as ob
    from varimu.woodwind import reference as rf

    a = argparse.Namespace(notes=list(notes), dyns=list(dyns))
    phil = ROOT / "real instrument samples" / "Philharmonia oboe" / "oboe"
    for note in a.notes:
        tagp = note.replace("#", "s")
        m = ob.midi_of(note)
        for dyn, pdyn in (("mf", "mezzo-forte"), ("ff", "fortissimo")):
            if dyn not in a.dyns:
                continue
            octave = next(k for k, v in rf.OBOE.octaves.items() if m in v)
            seg = rf.notes(dyn, octave, rf.OBOE).get(m)
            if seg is not None:
                write_wav(lst / f"{tagp}_{dyn}_z_iowa.wav", sg.resample_poly(seg, 320, 147))
            f = next((p for p in (phil / f"oboe_{tagp}_{d}_{pdyn}_normal.mp3" for d in ("15", "1", "05", "025"))
                      if p.exists()), None)  # fmt: skip
            if f is not None:
                y, fs = sf.read(f)
                y = y.mean(axis=1) if y.ndim > 1 else y
                hop = int(0.01 * fs)
                e = np.sqrt(np.convolve(y * y, np.ones(hop) / hop, "same"))
                on = np.flatnonzero(e > e.max() * 10 ** (-15 / 20))
                q = (on[-1] - on[0]) // 4
                write_wav(
                    lst / f"{tagp}_{dyn}_z_philharmonia.wav",
                    sg.resample_poly(y[on[0] + q : on[-1] - q], FS, fs),
                )


def c_listen(a) -> None:
    """Short dry files at -20 LUFS (``clarinet_depth.write_wav``): each survivor beside today's main oboe,
    Iowa mf and Philharmonia mf (``oboe_lips.listen``'s cut), per note -> listen_contact/."""
    from clarinet_depth import write_wav

    lst = OUT / "listen_contact"
    jobs = [(n, v, d) for n in a.notes for v in ["today"] + a.variants for d in a.dyns]
    with Pool(a.workers) as pool:
        res = pool.map(_clisten_job, jobs, chunksize=1)
    tags = {v: (a.labels[i] if a.labels else v) for i, v in enumerate(a.variants)} | {
        "today": "a_today"
    }
    for note, name, dyn, x in res:
        write_wav(
            lst / f"{note.replace('#', 's')}_{dyn}_{tags[name]}.wav",
            x[int(0.35 * FS) : int(1.3 * FS)],
        )
    write_references(lst, a.notes, a.dyns)
    for g in a.cone:  # the A#3 cone at a held breath, today beside each variant
        for v in ["today"] + a.variants:
            out = (
                L.cone_held(g, None)
                if v == "today"
                else L.cone_held(g, None, lip_obj=_with_blade(v))
            )
            write_wav(
                lst / f"As3_cone_g{g:g}_{tags[v]}.wav",
                out["radiated"][int(0.35 * FS) : int(1.3 * FS)],
            )
    print(f"wrote {lst}")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("d0")
    pk = sub.add_parser("d2-check")
    pk.add_argument("--names", nargs="+", default=["beam", "lip_high_5", "lip_medium_5"])
    pl = sub.add_parser("c-listen")
    pl.add_argument("--variants", nargs="+", required=True)
    pl.add_argument("--labels", nargs="+", default=None)
    pl.add_argument("--notes", nargs="+", default=["A#3", "C4", "E4"])
    pl.add_argument("--dyns", nargs="+", default=["mf"])
    pl.add_argument("--cone", nargs="*", type=float, default=[])
    pl.add_argument("--workers", type=int, default=12)
    p0 = sub.add_parser("c0")
    p0.add_argument("--workers", type=int, default=12)
    for nm in ("c1", "c2", "c4"):
        p_ = sub.add_parser(nm)
        p_.add_argument("--variants", nargs="+", default=None)
        p_.add_argument("--limit", type=int, default=0)
        p_.add_argument("--tag", default="")
        p_.add_argument("--from-tag", default="")
        p_.add_argument("--workers", type=int, default=12)
        if nm == "c1":
            p_.add_argument("--gammas", nargs="+", type=float, default=None)
            p_.add_argument("--merge", nargs="*", default=[])
            p_.add_argument("--survivors-of", default=None)
            p_.add_argument(
                "--rejected", action="store_true", help="the contacts the screen rejected (a probe)"
            )
        if nm != "c1":
            p_.add_argument("--notes", nargs="+", default=list(C_NOTES))
        if nm == "c4":
            p_.add_argument(
                "--after2",
                action="store_true",
                help="run on check 2's survivors (when none pass 3)",
            )
    pc = sub.add_parser("d2-cone")
    pc.add_argument("--variants", nargs="+", default=list(D2_VARIANTS))
    pc.add_argument("--workers", type=int, default=8)
    pi = sub.add_parser("d2-inst")
    pi.add_argument("--notes", nargs="+", default=list(D2_NOTES))
    pi.add_argument("--variants", nargs="+", default=["beam", "lip_high_5", "lip_medium_5"])
    pi.add_argument("--tag", default="")
    pi.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    {"d0": d0, "d2-check": d2_check, "d2-cone": d2_cone, "d2-inst": d2_inst, "c0": c0, "c1": c1, "c2": c2,
     "c4": c4, "c-listen": c_listen}[a.cmd](a)  # fmt: skip


if __name__ == "__main__":
    main()
