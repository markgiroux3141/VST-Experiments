# ruff: noqa: E501  (the tables' prints)
"""The oboe's darkness: the reed alone under an imposed staple pressure, then the lips (docs/OBOE_LIPS_HANDOFF.md).

    uv run --extra fast --extra listen python scripts/oboe_lips.py e0 [--notes A#3 E4 G4]
        -> reports/woodwind/oboe_lips/e0.json

E0, the source function: ``double_reed.simulate``'s reed lines, line for line with the played note's
per-sample embouchure, driven by an imposed mouth pressure and an imposed pressure at the staple's
top (the artificial mouth and diaphragm of Almeida et al.'s rig, in the limit of a diaphragm that
can't move). Positive controls: (a) driven with the played note's own staple pressure, the reed gives
back the played flow (within roundoff); (b) a periodic drive (the played staple pressure's Fourier
series at its f0) gives the played flow's harmonics. Then the flow's top (the 4-16 kHz share of its
harmonics' power) as the drive is changed: the imposed pressure low-passed (is the top made by the
reed or passed through from the tube?), its amplitude, the reed's opening. The flow's harmonics are
also carried to the listener through the played note's own path (radiated / flow per harmonic: the
bore is linear), a prediction of the radiated top that ignores the loop's feedback.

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

from oboe_source import EDGES, _r, _top, band_shape, measured_f0, phasors  # noqa: E402

from varimu.woodwind import air  # noqa: E402
from varimu.woodwind import double_reed as dr  # noqa: E402
from varimu.woodwind import oboe as ob  # noqa: E402
from varimu.woodwind import oboe_design as od  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "oboe_lips"
CACHE = ROOT / "cache" / "woodwind" / "oboe_lips"
FS = air.FS_SIM
MF = 2 / 3
SECONDS = 1.5
WIN = (0.7, 1.3)
NOTES = ("A#3", "E4", "G4")


# --- the played note ------------------------------------------------------------------------------


def played(note: str, vel: float = MF, noise: bool = False) -> dict:
    """The main oboe's held note through the Python reference (breath noise off unless ``noise``:
    E0 wants a periodic steady state), with the reed's per-sample arrays as ``simulate`` builds
    them. Cached in cache/woodwind/oboe_lips/."""
    geo = od.main_oboe()
    m = ob.midi_of(note)
    tag = f"{note.replace('#', 's')}_{vel:.3f}_{'n' if noise else 'q'}"
    path = CACHE / f"played_{tag}.npz"
    ev = [air.Event(0.05, m, True, vel), air.Event(SECONDS - 0.2, m, False)]
    keep = dr.BREATH_NOISE
    dr.BREATH_NOISE = keep if noise else 0.0
    try:
        ctl = od.perform(geo, ev, SECONDS, seed=1)
    finally:
        dr.BREATH_NOISE = keep
    arr = reed_arrays(geo, ctl)
    if path.exists():
        z = np.load(path)
        out = {k: z[k] for k in z.files}
    else:
        out = od.simulate(geo, ctl, engine="python")
        CACHE.mkdir(parents=True, exist_ok=True)
        np.savez(path, **out)
    return {"geo": geo, "midi": m, "ctl": ctl, "arr": arr, "out": out}


def reed_arrays(geo, ctl) -> dict:
    """The per-sample values ``double_reed.simulate``'s reed lines read (no player, no sides)."""
    n = ctl.mouth_pa.size
    reed = geo.reed()
    f_r = (
        ctl.reed_hz
        if getattr(ctl, "reed_hz", None) is not None
        else np.full(n, dr.REED_F_HZ if reed.f_hz is None else reed.f_hz)
    )
    damping = dr.REED_DAMPING_S if reed.damping_s is None else reed.damping_s
    damp = ctl.damping_s if getattr(ctl, "damping_s", None) is not None else np.full(n, damping)
    smooth = dr.SMOOTH_S if geo.smooth_s is None else geo.smooth_s
    sm = ctl.smooth_s if getattr(ctl, "smooth_s", None) is not None else np.full(n, smooth)
    ks = ctl.k_s_pa_m2 if getattr(ctl, "k_s_pa_m2", None) is not None else np.full(n, dr.K_S_PA_M2)
    ks = np.asarray(ks, float)
    pm = ctl.p_m_pa if getattr(ctl, "p_m_pa", None) is not None else np.full(n, reed.p_m_pa)
    return {
        "mouth": np.asarray(ctl.mouth_pa, float), "tongue": np.asarray(ctl.tongue, float),
        "w2": (2 * math.pi * np.asarray(f_r, float)) ** 2, "damping": np.asarray(damp, float),
        "smooth": np.asarray(sm, float), "ks": ks, "s0": np.asarray(pm, float) / ks,
    }  # fmt: skip


# --- the reed driven ------------------------------------------------------------------------------


def drive(
    arr: dict, down: np.ndarray, mouth: np.ndarray | None = None, lips: dict | None = None
) -> dict:
    """``double_reed.simulate``'s reed lines (main oboe: no sides, no swept flow), the staple's
    pressure imposed (kp0 -> 0). ``arr``: per-sample arrays (``reed_arrays``), each may be a scalar
    after ``steady``; ``lips``: the mechanisms under test (None: today's reed)."""
    n = down.size
    mouth = arr["mouth"] if mouth is None else mouth
    get = {k: (np.full(n, v) if np.isscalar(v) else v) for k, v in arr.items()}
    w2a, s0a, ksa, ga, sma, tga = (
        get[k] for k in ("w2", "s0", "ks", "damping", "smooth", "tongue")
    )
    dt = 1.0 / FS
    rho = air.RHO
    inv_sc2 = dr.C_P / (dr.S_C_M2 * dr.S_C_M2)
    floor = dr.RECOVERY_FLOOR
    cs = dr.CONTACT_STIFFNESS
    s = s_prev = float(s0a[0])
    dpc = 0.0
    out = {k: np.zeros(n) for k in ("S", "se", "q", "dpc")}
    lip = None if lips is None else Lips(lips, float(s0a[0]), float(w2a[0]), float(ksa[0]))
    for i in range(n):
        w2 = w2a[i]
        s0 = s0a[i]
        ks = ksa[i]
        tg = tga[i]
        w2_c = cs * w2
        g_c = 2 * math.sqrt(w2_c)
        force = -(w2 / ks) * dpc - w2 * (s - s0)
        g = ga[i]
        if s < 0:
            force -= w2_c * s
            g += g_c
        if tg > 0:
            force -= tg * w2_c * s
            g += tg * g_c
        if lip is not None:
            df, dg = lip.on_reed(s, s_prev, dt)
            force += df
            g += dg
        hg = 0.5 * g * dt
        if lip is None:
            s_new = (2 * s - (1 - hg) * s_prev + dt * dt * force) / (1 + hg)
        else:
            s_new = lip.solve(s, s_prev, force, hg, dt, dpc=dpc, s0=s0, ks=ks, tg=tg)
        s_prev, s = s, s_new
        if lip is not None:
            lip.after(s, s_prev, dt)
        d = mouth[i] - down[i]
        sm = sma[i]
        se = s * s / (s + sm * s0) if s > 0 else 0.0
        if lip is not None:
            se = lip.flow_area(se, s, s0)
        if se > 1e-13 and d != 0:
            inv_s2 = 1.0 / (se * se)
            gq = max(inv_s2 - inv_sc2, floor * inv_s2) if d > 0 else inv_s2
            qr = math.copysign(math.sqrt(2 * abs(d) / (rho * gq)), d)
            dpc = 0.5 * rho * qr * abs(qr) * inv_s2
        else:
            qr = 0.0
            dpc = d
        out["S"][i], out["se"][i], out["q"][i], out["dpc"][i] = s, max(se, 0.0), qr, dpc
    return out


SLIT_W_M = 5.5e-3  # the tip's slit width, Almeida et al. 2002 Fig. 11: 5.3-5.9 mm
TISSUE_RHO = 1050.0  # kg/m^3, soft tissue (model knowledge: muscle ~1060)
LIP_H_M = 8e-3  # lip thickness: Alkhalaf & Al-Sabbagh 2015 via arXiv:2404.05056 (8 mm)
LIP_E_RELAXED_PA = (
    33.7e3  # Luboz, Promayon & Payan 2014 (aspiration, lower lip) via arXiv:2404.05056
)
LIP_E_CONTRACTED_PA = (
    303e3  # arXiv:2404.05056's extrapolation (biceps' MVC ratio 9); an upper bound
)
LIP_Q = (
    0.46,
    1.8,
)  # flesh's quality factor: Velut, Vergez, Gilbert & Djahanbani 2017's review, via arXiv:2404.05056


class Lips:
    """The lips on the blades (E0 + lips). ``spec['kind']``:

    - "tissue": a two-degree-of-freedom blade + lip. The lip, a mass m_L = rho A_c h_lip / 3 (the
      tissue under the contact, a third moving: provisional), sits on the blade through the
      tissue's spring k_t = E A_c / h_lip and its loss c_t = sqrt(k_t m_L) / Q_lip, and on the
      face / teeth by a soft spring K_L (its own mode at f_L). In the reed's area coordinate (one
      blade's tip y, S = S0 - c_y y with c_y = pi W / 2 for an elliptical slit closed by two blades),
      with the blade's modal mass m_b (provisional) the only value that converts: the reed's own
      spring is reduced by the lip's static (series) stiffness so the static law, and so p_M and
      S0, stay today's; only the dynamics change.
    """

    def __init__(self, spec: dict, s0: float, w2: float, ks: float):
        self.kind = spec["kind"]
        self.s0 = s0
        if self.kind == "tissue":
            m_b = spec["m_b_kg"]
            a_c = spec["contact_m2"]
            h = spec.get("h_m", LIP_H_M)
            k_t = spec["E_pa"] * a_c / h
            m_l = TISSUE_RHO * a_c * h / 3
            c_t = math.sqrt(k_t * m_l) / spec["q_lip"]
            k_l = m_l * (2 * math.pi * spec.get("f_l_hz", 100.0)) ** 2
            k_ser = k_t * k_l / (k_t + k_l)
            self.a_ts = k_t / m_b  # 1/s^2, on the blade (area units cancel: both sides in S)
            self.a_ser = k_ser / m_b
            self.g_b = c_t / m_b
            self.a_tl = k_t / m_l
            self.a_ll = k_l / m_l
            self.g_l = c_t / m_l
            self.L = self.L_prev = 0.0  # the lip's displacement in area units (S - S0 sense)
            self.info = {"k_t_n_m": k_t, "m_l_g": 1e3 * m_l, "c_t_ns_m": c_t, "k_b_n_m": m_b * w2,
                         "g_add_1_s": self.g_b, "f_bt_hz": math.sqrt(w2 + self.a_ts - self.a_ser) / (2 * math.pi)}  # fmt: skip
        else:
            raise ValueError(self.kind)

    def on_reed(self, s, s_prev, dt):
        """Extra force (S units / s^2) on the blade from the springs, and the tissue's damping (1/s) on
        the blade's velocity; the damper's other end (the lip's velocity) enters in ``solve``."""
        if self.kind == "tissue":
            x = s - self.s0
            return self.a_ser * x - self.a_ts * (x - self.L), self.g_b
        return 0.0, 0.0

    def solve(self, s, s_prev, force, hg, dt, **_kw):
        """The blade's and the lip's new positions together (the reed's central-difference step, the
        tissue's damper between them implicit at both ends: a 2 x 2 linear solve). Returns s_new."""
        x = s - self.s0
        a_s = 2 * s - (1 - hg) * s_prev + dt * dt * force
        hl = 0.5 * self.g_l * dt
        f_l = -self.a_ll * self.L - self.a_tl * (self.L - x)
        a_l = 2 * self.L - (1 - hl) * self.L_prev + dt * dt * f_l
        beta, alpha = 0.5 * dt * self.g_b, 0.5 * dt * self.g_l
        # (1 + hg) s' = a_s + beta (L' - L_prev);  (1 + hl) L' = a_l + alpha (s' - s_prev)
        s_new = (a_s - beta * self.L_prev + beta * (a_l - alpha * s_prev) / (1 + hl)) / (
            (1 + hg) - beta * alpha / (1 + hl)
        )
        self.L_next = (a_l + alpha * (s_new - s_prev)) / (1 + hl)
        return s_new

    def after(self, s, s_prev, dt):
        if self.kind == "tissue":
            self.L_prev, self.L = self.L, self.L_next

    def flow_area(self, se, s, s0):
        return se


def steady(arr: dict, i0: int, i1: int) -> dict:
    """The arrays' means over the held stretch (the embouchure is constant there)."""
    out = {}
    for k, v in arr.items():
        seg = v[i0:i1]
        if np.ptp(seg) > 1e-9 * max(abs(seg.mean()), 1e-30):
            raise ValueError(f"{k} moves in the held stretch")
        out[k] = float(seg.mean())
    return out


def periodic(
    x: np.ndarray, f0: float, n_h: int, t_s: np.ndarray, keep_hz: float | None = None
) -> np.ndarray:
    """``x``'s Fourier series at f0 (harmonics up to n_h; those above ``keep_hz`` dropped) on ``t_s``."""
    a = phasors(x, FS, f0, n_h)
    y = np.full(t_s.size, float(x.mean()))
    for k in range(1, n_h + 1):
        if keep_hz is not None and k * f0 > keep_hz:
            break
        y += np.real(a[k - 1] * np.exp(2j * math.pi * k * f0 * t_s))
    return y


# --- reading --------------------------------------------------------------------------------------


def harm(x: np.ndarray, f0: float, f_hi: float = 16_000.0) -> np.ndarray:
    return phasors(x, FS, f0, int(f_hi // f0))


def shape(h: np.ndarray, f0: float) -> dict:
    fk = f0 * np.arange(1, h.size + 1)
    db = 20 * np.log10(np.abs(h) + 1e-30)
    sh = band_shape(fk, db, EDGES)
    return {"top_db": _r(_top(sh)), "shape": _r(sh), "h1_db": _r(db[0])}


def opening(se: np.ndarray, s0: float, smooth: float) -> dict:
    rest = s0 * s0 / (s0 + smooth * s0)
    return {"shut": _r(np.mean(se < 0.02 * rest), 3), "overshoot": _r(np.max(se) / rest, 2)}


def path_of(out: dict, f0: float, i0: int, i1: int) -> np.ndarray:
    """The played note's flow -> radiated transfer per harmonic (the bore is linear)."""
    return harm(out["radiated"][i0:i1], f0) / harm(out["flow"][i0:i1], f0)


def radiated_top(hq: np.ndarray, path: np.ndarray, f0: float) -> float:
    return _top(
        band_shape(f0 * np.arange(1, hq.size + 1), 20 * np.log10(np.abs(hq * path) + 1e-30), EDGES)
    )


# --- E0 -------------------------------------------------------------------------------------------

E0_SECONDS = 0.6
E0_READ = (0.3, 0.6)


def e0_variant(p: dict, f0: float, a0: dict, name: str, down_x: float = 1.0, keep_hz=None,
               ks_x: float = 1.0, mouth_x: float = 1.0, lips=None) -> dict:  # fmt: skip
    i0, i1 = (int(t * FS) for t in WIN)
    mp = p["out"]["mouthpiece"][i0:i1]
    t = np.arange(int(E0_SECONDS * FS)) / FS
    down = periodic(mp, f0, int(40_000 // f0), t, keep_hz)
    down = mp.mean() + down_x * (down - mp.mean())
    a = dict(a0)
    a["ks"] = a0["ks"] * ks_x
    a["s0"] = a0["s0"] / ks_x
    mouth = np.full(t.size, a0["mouth"] * mouth_x)
    r = drive(a, down, mouth, lips)
    j0, j1 = (int(x * FS) for x in E0_READ)
    hq = harm(r["q"][j0:j1], f0)
    row = {"variant": name} | shape(hq, f0) | opening(r["se"][j0:j1], a["s0"], a["smooth"])
    row["rad_top_db"] = _r(radiated_top(hq, p["path"], f0))
    # what carries the top: the slit's flow area alone, and sqrt of the pressure across the reed
    row["se_top_db"] = shape(harm(r["se"][j0:j1], f0), f0)["top_db"]
    d = np.maximum(mouth - down, 0.0)
    row["sqrt_dp_top_db"] = shape(harm(np.sqrt(d[j0:j1]), f0), f0)["top_db"]
    row["q_mean_l_s"] = _r(1e3 * r["q"][j0:j1].mean(), 4)
    return row, r


def _e0_note(note: str) -> dict:
    p = played(note)
    out, arr = p["out"], p["arr"]
    i0, i1 = (int(t * FS) for t in WIN)
    f0 = measured_f0(out["mouthpiece"][i0:i1], FS, air.hz(p["midi"]))
    p["path"] = path_of(out, f0, i0, i1)
    res = {"note": note, "f0_hz": _r(f0, 2)}
    # (a) closed loop: the reed driven by its own staple pressure gives back its flow
    r = drive(arr, out["mouthpiece"])
    dq = r["q"] - out["flow"]
    res["control_a"] = {
        "max_abs_dq_rel": float(np.max(np.abs(dq)) / np.max(np.abs(out["flow"]))),
        "max_abs_dse_rel": float(np.max(np.abs(r["se"] - out["reed"])) / np.max(out["reed"])),
    }
    # the played note's own figures
    hq = harm(out["flow"][i0:i1], f0)
    a0 = steady(arr, i0, i1)
    res["played"] = shape(hq, f0) | opening(out["reed"][i0:i1], a0["s0"], a0["smooth"])
    res["played"]["staple_top_db"] = shape(harm(out["mouthpiece"][i0:i1], f0), f0)["top_db"]
    res["played"]["rad_top_db"] = _r(
        _top(
            band_shape(
                f0 * np.arange(1, hq.size + 1),
                20 * np.log10(np.abs(harm(out["radiated"][i0:i1], f0)) + 1e-30),
                EDGES,
            )
        )
    )
    res["played"]["rad_top_via_path_db"] = _r(radiated_top(hq, p["path"], f0))
    res["played"]["se_top_db"] = shape(harm(out["reed"][i0:i1], f0), f0)["top_db"]
    res["played"]["q_mean_l_s"] = _r(1e3 * out["flow"][i0:i1].mean(), 4)
    res["cell"] = {k: _r(v, 4) if k != "s0" else _r(v * 1e6, 4) for k, v in a0.items()} | {
        "f_r_hz": _r(math.sqrt(a0["w2"]) / (2 * math.pi))
    }
    rows = []
    for name, kw in E0_VARIANTS:
        row, _ = e0_variant(p, f0, a0, name, **kw)
        rows.append(row)
    res["rows"] = rows
    return res


E0_VARIANTS = [
    ("periodic", {}),
    ("down_lp_8k", {"keep_hz": 8000}),
    ("down_lp_4k", {"keep_hz": 4000}),
    ("down_lp_3k", {"keep_hz": 3000}),
    ("down_lp_2k", {"keep_hz": 2000}),
    ("down_x0.5", {"down_x": 0.5}),
    ("down_x0.8", {"down_x": 0.8}),
    ("down_x1.2", {"down_x": 1.2}),
    ("opened_ks0.6", {"ks_x": 0.6}),
    ("pinched_ks1.6", {"ks_x": 1.6}),
    ("pinched_ks3.0", {"ks_x": 3.0}),
    ("pinched_ks1.6_lp_4k", {"ks_x": 1.6, "keep_hz": 4000}),
]


def e0(a) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with Pool(min(a.workers, len(a.notes))) as pool:
        res = pool.map(_e0_note, a.notes)
    (OUT / "e0.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    for r in res:
        pl = r["played"]
        print(
            f"\n{r['note']} f0 {r['f0_hz']}  control (a): dq {r['control_a']['max_abs_dq_rel']:.2e} dse {r['control_a']['max_abs_dse_rel']:.2e}"
        )
        print(f"  cell {r['cell']}")
        print(
            f"  played: flow top {pl['top_db']}  h1 {pl['h1_db']}  staple top {pl['staple_top_db']}  rad top {pl['rad_top_db']} (via path {pl['rad_top_via_path_db']})  se top {pl['se_top_db']}  shut {pl['shut']} over {pl['overshoot']} qmean {pl['q_mean_l_s']}"
        )
        for row in r["rows"]:
            print(
                f"  {row['variant']:22s} flow top {row['top_db']:7.1f}  h1 {row['h1_db']:7.1f}  rad {row['rad_top_db']:7.1f}  se top {row['se_top_db']:7.1f}  sqrt(dp) top {row['sqrt_dp_top_db']:7.1f}  shut {row['shut']}  over {row['overshoot']}  qmean {row['q_mean_l_s']}"
            )


CONTACT_M2 = 5e-3 * 7e-3  # the lips on the blades: ~5 mm along x the blade's ~7 mm (provisional)
BLADE_KG = (3e-6, 10e-6, 30e-6)  # the blade tip's modal mass (provisional: cane ~0.1-0.3 mm thick)


def lips_variants() -> list:
    v = [("today", {})]
    for x in (2, 4, 8, 16):
        v.append((f"damp_x{x}", {"_damp_x": x}))
    for m_b in BLADE_KG:
        for e_pa, en in ((LIP_E_RELAXED_PA, "relaxed"), (LIP_E_CONTRACTED_PA, "contracted")):
            for q in LIP_Q:
                v.append((f"tissue_mb{1e6 * m_b:.0f}mg_{en}_Q{q}", {"lips": {
                    "kind": "tissue", "m_b_kg": m_b, "contact_m2": CONTACT_M2, "E_pa": e_pa, "q_lip": q}}))  # fmt: skip
    return v


def _lips_note(note: str) -> dict:
    p = played(note)
    out, arr = p["out"], p["arr"]
    i0, i1 = (int(t * FS) for t in WIN)
    f0 = measured_f0(out["mouthpiece"][i0:i1], FS, air.hz(p["midi"]))
    p["path"] = path_of(out, f0, i0, i1)
    a0 = steady(arr, i0, i1)
    rows = []
    for name, kw in lips_variants():
        a = dict(a0)
        a["damping"] = a0["damping"] * kw.get("_damp_x", 1.0)
        lips = kw.get("lips")
        row, r = e0_variant(p, f0, a, name, lips=lips)
        if lips:
            row["lip"] = {
                k: _r(v, 3) for k, v in Lips(lips, a0["s0"], a0["w2"], a0["ks"]).info.items()
            }
        j0, j1 = (int(x * FS) for x in E0_READ)
        row["rise_ms"] = _r(rise_ms(r["se"][j0:j1]), 3)
        rows.append(row)
    return {"note": note, "f0_hz": _r(f0, 2), "f_r_hz": _r(math.sqrt(a0["w2"]) / (2 * math.pi)),
            "g_1_s": a0["damping"], "rows": rows}  # fmt: skip


def rise_ms(se: np.ndarray) -> float:
    """The reopening's median 20 -> 80 % time (of the stretch's maximum)."""
    mx = np.max(se)
    hi, lo = se > 0.8 * mx, se > 0.2 * mx
    out = []
    for k in np.where(np.diff(lo.astype(int)) == 1)[0]:
        j = k
        while j < se.size - 1 and not hi[j]:
            j += 1
        if j < se.size - 1:
            out.append((j - k) / FS * 1e3)
    return float(np.median(out)) if out else float("nan")


def e0_lips(a) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with Pool(min(a.workers, len(a.notes))) as pool:
        res = pool.map(_lips_note, a.notes)
    (OUT / "e0_lips.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    for r in res:
        print(f"\n{r['note']} f0 {r['f0_hz']} reed {r['f_r_hz']} Hz g {r['g_1_s']}")
        for row in r["rows"]:
            lip = row.get("lip", {})
            extra = (
                f"  g+{lip.get('g_add_1_s', 0):8.0f} f_bt {lip.get('f_bt_hz', 0):6.0f} m_L {lip.get('m_l_g', 0):.3f}g k_t {lip.get('k_t_n_m', 0):.0f}"
                if lip
                else ""
            )
            print(
                f"  {row['variant']:34s} top {row['top_db']:7.1f}  h1 {row['h1_db']:7.1f}  rad {row['rad_top_db']:7.1f}  rise {row['rise_ms']:.3f}  shut {row['shut']}  over {row['overshoot']}{extra}"
            )


def _amp_note(note: str) -> list:
    """The swing across the reed scaled (its AC part x0.2-1.2), as played or smoothed (harmonics <=
    1.5 kHz): the flow's top from today's dynamic reed and from the massless reed (the static law)."""
    from varimu.woodwind.depth import double as dd

    p = played(note)
    out = p["out"]
    i0, i1 = (int(t * FS) for t in WIN)
    f0 = measured_f0(out["mouthpiece"][i0:i1], FS, air.hz(p["midi"]))
    a0 = steady(p["arr"], i0, i1)
    pm = a0["s0"] * a0["ks"]
    r = dd.DoubleParams(p_m_pa=pm, k_s=a0["ks"], smooth=a0["smooth"])
    mp = out["mouthpiece"][i0:i1]
    t = np.arange(int(E0_SECONDS * FS)) / FS
    j0, j1 = (int(x * FS) for x in E0_READ)
    rows = [{"note": note, "keep": "played (static law on the played pressure)", "x": 1.0,
             "dpmax_over_pm": _r((a0["mouth"] - mp).max() / pm, 2),
             "top_dyn": shape(harm(out["flow"][i0:i1], f0), f0)["top_db"],
             "top_static": shape(harm(dd.flow_at(a0["mouth"] - mp, r), f0), f0)["top_db"]}]  # fmt: skip
    for keep in (None, 1500.0):
        base = periodic(mp, f0, int(40_000 // f0), t, keep)
        for x in (0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1.0, 1.2):
            down = mp.mean() + x * (base - mp.mean())
            d = a0["mouth"] - down
            rd = drive(a0, down, np.full(t.size, a0["mouth"]))
            rows.append({"note": note, "keep": keep, "x": x, "dpmax_over_pm": _r(d.max() / pm, 2),
                         "top_dyn": shape(harm(rd["q"][j0:j1], f0), f0)["top_db"],
                         "top_static": shape(harm(dd.flow_at(d[j0:j1], r), f0), f0)["top_db"],
                         "down_top": shape(harm(down[j0:j1], f0), f0)["top_db"],
                         "shut_dyn": opening(rd["se"][j0:j1], a0["s0"], a0["smooth"])["shut"]})  # fmt: skip
    return rows


def e0_amplitude(a) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with Pool(min(a.workers, len(a.notes))) as pool:
        res = pool.map(_amp_note, a.notes)
    (OUT / "e0_amplitude.json").write_text(
        json.dumps({r[0]["note"]: r for r in res}, indent=1), encoding="utf-8"
    )
    for rows in res:
        for row in rows:
            print(row)


# --- E1: the loop on the A#3 cone inside the harmonicity window --------------------------------------


def lip_simulate_src() -> str:
    """``double_reed.simulate``'s source with the lips' hooks (``LIP``: a ``Lips`` or None) in its reed
    lines; None reproduces the reference."""
    import inspect

    nl = chr(10)
    src = inspect.getsource(dr.simulate)
    reps = [
        ("        if tg > 0:" + nl + "            force -= tg * w2_c * s" + nl + "            g += tg * g_c",
         "        if tg > 0:" + nl + "            force -= tg * w2_c * s" + nl + "            g += tg * g_c" + nl
         + "        if LIP is not None:" + nl + "            df_, dg_ = LIP.on_reed(s, s_prev, dt)" + nl
         + "            force += df_" + nl + "            g += dg_"),
        ("        s_new = (2 * s - (1 - hg) * s_prev + dt * dt * force) / (1 + hg)" + nl,
         "        s_new = (2 * s - (1 - hg) * s_prev + dt * dt * force) / (1 + hg) if LIP is None else LIP.solve(s, s_prev, force, hg, dt, dpc=dpc, s0=s0_tip, ks=ks, tg=tg)" + nl),
        ("        s_prev, s = s, s_new" + nl,
         "        s_prev, s = s, s_new" + nl + "        if LIP is not None:" + nl + "            LIP.after(s, s_prev, dt)" + nl),
    ]  # fmt: skip
    for a_, b_ in reps:
        assert src.count(a_) == 1, a_
        src = src.replace(a_, b_)
    return src


E1_GAMMAS = np.round(np.arange(0.12, 0.5001, 0.01), 3)
E1_HOLD_S = 0.5
E1_VARIANTS = {
    "today": {},
    "damp_x4": {"_damp_x": 4.0},
    "tissue_mb3_relaxed_Q0.46": {"lips": {"kind": "tissue", "m_b_kg": 3e-6, "contact_m2": CONTACT_M2, "E_pa": LIP_E_RELAXED_PA, "q_lip": 0.46}},
    "tissue_mb3_contracted_Q0.46": {"lips": {"kind": "tissue", "m_b_kg": 3e-6, "contact_m2": CONTACT_M2, "E_pa": LIP_E_CONTRACTED_PA, "q_lip": 0.46}},
    "tissue_mb3_contracted_Q1.8": {"lips": {"kind": "tissue", "m_b_kg": 3e-6, "contact_m2": CONTACT_M2, "E_pa": LIP_E_CONTRACTED_PA, "q_lip": 1.8}},
    "tissue_mb10_contracted_Q0.46": {"lips": {"kind": "tissue", "m_b_kg": 10e-6, "contact_m2": CONTACT_M2, "E_pa": LIP_E_CONTRACTED_PA, "q_lip": 0.46}},
}  # fmt: skip


def _e1_job(args) -> dict:
    import dataclasses

    from oboe_source import cell, note_cone

    from varimu.woodwind.depth import double as dd
    from varimu.woodwind.depth import measures as ms

    name, engine = args[:2]
    gammas = args[2] if len(args) > 2 else E1_GAMMAS
    hold_s = args[3] if len(args) > 3 else E1_HOLD_S
    kw = E1_VARIANTS[name] if name in E1_VARIANTS else sweep_variant(name)
    geo = od.main_oboe()
    m = ob.midi_of("A#3")
    r = cell(geo, m)
    r = dataclasses.replace(r, damping_s=r.damping_s * kw.get("_damp_x", 1.0))
    bore, _i = note_cone(geo, m, r, x0_x=1.2)
    pk, _f, _z = dd.peaks(bore, r.volume_m3)
    f1 = pk[0][0]
    seq = list(gammas) + list(gammas[::-1])
    nh, ns = int(hold_s * FS), int(0.01 * FS)
    parts = [ms._cos_ramp(ns, 0.0, seq[0] * r.p_m_pa), np.full(nh, seq[0] * r.p_m_pa)]
    for g0, g1 in zip(seq, seq[1:], strict=False):
        parts += [ms._cos_ramp(ns, g0 * r.p_m_pa, g1 * r.p_m_pa), np.full(nh, g1 * r.p_m_pa)]
    mouth = np.concatenate(parts)
    n = mouth.size
    ctl = dr.ReedControls(mouth, np.zeros(n), np.zeros((n, 0)))
    reed = dr.Reed(p_m_pa=r.p_m_pa, volume_m3=r.volume_m3, f_hz=r.f_hz, damping_s=r.damping_s)
    with dd.engine_double(r):
        if engine == "rust":
            out = dd.reed_rust.simulate_double(bore, ctl, reed)
        else:
            ns_ = dict(vars(dr))
            lips = kw.get("lips")
            ns_["LIP"] = (
                None if lips is None else Lips(lips, r.s0_m2, (2 * math.pi * r.f_hz) ** 2, r.k_s)
            )
            exec(compile(lip_simulate_src(), "<lip simulate>", "exec"), ns_)
            out = ns_["simulate"](bore, ctl, reed)
    nr = int(0.25 * FS)
    rows = []
    for k, g in enumerate(seq):
        end = (k + 1) * (ns + nh)
        sl = slice(end - nr, end)
        st = ms.steady(out["mouthpiece"][sl], out["reed"][sl], float(g), r.p_m_pa, f1, r.f_hz)
        row = {"dir": "up" if k < len(gammas) else "down", "gamma": float(g), "regime": st.regime,
               "a1": round(st.a1, 4), "shut": round(st.shut_share, 3)}  # fmt: skip
        if st.regime == "first":
            f0 = measured_f0(out["mouthpiece"][sl], FS, st.f0_hz)
            hq = harm(out["flow"][sl], f0)
            row["flow_top"] = shape(hq, f0)["top_db"]
            row["flow_h1_db"] = _r(20 * np.log10(abs(hq[0])))
            row["p_top"] = shape(harm(out["mouthpiece"][sl], f0), f0)["top_db"]
            row["dp_max_over_pm"] = _r(np.max(mouth[sl] - out["mouthpiece"][sl]) / r.p_m_pa, 2)
            row["cents"] = _r(1200 * math.log2(f0 / f1))
        rows.append(row)
    return {"variant": name, "engine": engine, "f2_f1": round(pk[1][0] / f1, 4), "rows": rows,
            "mp_first": out["mouthpiece"][: int(0.02 * FS)].tolist() if engine else None}  # fmt: skip


def sweep_variant(name: str) -> dict:
    """'mb<mg>_<relaxed|contracted>_Q<q>' -> the tissue lip."""
    mb, en, q = name.split("_")
    e_pa = LIP_E_RELAXED_PA if en == "relaxed" else LIP_E_CONTRACTED_PA
    return {"lips": {"kind": "tissue", "m_b_kg": float(mb[2:]) * 1e-6, "contact_m2": CONTACT_M2,
                     "E_pa": e_pa, "q_lip": float(q[1:])}}  # fmt: skip


E1S_GAMMAS = np.round(np.arange(0.10, 0.5001, 0.02), 3)


def e1_sweep(a) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    names = [
        f"mb{m}_{e}_Q{q}" for m in a.mb for e in ("relaxed", "contracted") for q in (0.46, 1.0, 1.8)
    ]
    jobs = [("today", "rust", E1S_GAMMAS, 0.4)] + [(n, "python", E1S_GAMMAS, 0.4) for n in names]
    with Pool(a.workers) as pool:
        res = pool.map(_e1_job, jobs, chunksize=1)
    for r in res:
        r.pop("mp_first", None)
    (OUT / "e1_sweep.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(e1_table(res))


def e1_table(res) -> str:
    """Per variant: the first register's range (up / down), the flow's top near threshold, at
    today's h1 levels -95 / -91.5 / -88.5 dB (interpolated on the up branch), its range, the pitch."""
    lines = []
    for r in res:
        up = [
            x
            for x in r["rows"]
            if x["dir"] == "up" and x["regime"] == "first" and x.get("flow_top", -200) > -110
        ]
        dn = [
            x
            for x in r["rows"]
            if x["dir"] == "down" and x["regime"] == "first" and x.get("flow_top", -200) > -110
        ]
        if not up:
            lines.append(
                f"{r['variant']:26s} no first register up ({sorted({x['regime'] for x in r['rows']})})"
            )
            continue
        h1 = np.array([x["flow_h1_db"] for x in up])
        top = np.array([x["flow_top"] for x in up])
        o = np.argsort(h1)
        at = [
            float(np.interp(v, h1[o], top[o], left=np.nan, right=np.nan))
            for v in (-95.0, -91.5, -88.5)
        ]
        lines.append(
            f"{r['variant']:26s} up {up[0]['gamma']:.2f}-{up[-1]['gamma']:.2f} down from {dn[0]['gamma'] if dn else float('nan'):.2f}"
            f"  top first {up[0]['flow_top']:6.1f} last {up[-1]['flow_top']:6.1f}  at h1 -95/-91.5/-88.5: {at[0]:6.1f} {at[1]:6.1f} {at[2]:6.1f}"
            f"  cents {up[0]['cents']:+.0f}..{up[-1]['cents']:+.0f}  shut {up[0]['shut']:.2f}-{up[-1]['shut']:.2f}"
        )
    return chr(10).join(lines)


# --- E2: the instrument ----------------------------------------------------------------------------

E2_NOTES = ("A#3", "C4", "D4", "E4", "G4", "A4", "C5", "E5")
E2_SECONDS = 1.5


# E1's blade (A#3's mf cell: the reed tested on the cone) for every note, with ``blade=True``: the
# per-note resonance, damping and smoothing (patches standing in for the lips) replaced, each note
# keeping only its static embouchure (p_M, the opening).
BLADE = {"reed_hz": 1607.0, "damping_s": 3000.0, "smooth_s": 0.1}


def lip_run(note: str, lips: dict | None, vel: float = MF, seconds: float = E2_SECONDS,
            blade: bool = False, lip_obj=None) -> dict:  # fmt: skip
    """A held note on the main oboe through the reference with the lips' hooks (None: the
    reference itself), the note's own embouchure (``blade``: E1's blade, see BLADE); ``lip_obj``: a
    ready hook object (``oboe_blade.Blade``) in place of ``lips``."""
    geo = od.main_oboe()
    m = ob.midi_of(note)
    ev = [air.Event(0.05, m, True, vel), air.Event(seconds - 0.2, m, False)]
    ctl = od.perform(geo, ev, seconds, seed=1)
    if blade:
        n = ctl.mouth_pa.size
        for k, v in BLADE.items():
            setattr(ctl, k, np.full(n, v))
    arr = reed_arrays(geo, ctl)
    i0 = int(0.5 * FS)
    keep = dr.SMOOTH_S, dr.HOLE_VISCOUS
    if geo.smooth_s is not None:
        dr.SMOOTH_S = geo.smooth_s
    if geo.hole_viscous is not None:
        dr.HOLE_VISCOUS = geo.hole_viscous
    try:
        ns_ = dict(vars(dr))
        ns_["LIP"] = (
            lip_obj
            if lip_obj is not None
            else None
            if lips is None
            else Lips(lips, float(arr["s0"][i0]), float(arr["w2"][i0]), float(arr["ks"][i0]))
        )
        exec(compile(lip_simulate_src(), "<lip simulate>", "exec"), ns_)
        out = ns_["simulate"](geo.bore(), ctl, geo.reed())
    finally:
        dr.SMOOTH_S, dr.HOLE_VISCOUS = keep
    return {"geo": geo, "midi": m, "ctl": ctl, "out": out}


def read_note(out: dict, m: int, seconds: float = E2_SECONDS) -> dict:
    from oboe_source import _nasal

    from varimu.woodwind import describe as ds

    i0, i1 = (int(t * FS) for t in WIN)
    rad = out["radiated"][i0:i1]
    d = ds.describe(out["radiated"], FS, m, 0.05, seconds - 0.2)
    body = [s for s in d["segments"] if s["t_s"] + s["dur_s"] > WIN[0]]
    row = {
        "words": sorted({s["word"] for s in body}),
        "level_db": _r(10 * np.log10(np.mean(rad**2) / 4e-10)),
    }
    if np.max(np.abs(out["mouthpiece"][i0:i1])) < 1.0:
        return row | {"silent": True}
    f0 = measured_f0(rad, FS, air.hz(m))
    row["cents"] = _r(1200 * math.log2(f0 / air.hz(m)))
    row |= _nasal(rad, FS, f0)
    row["flow_top"] = shape(harm(out["flow"][i0:i1], f0), f0)["top_db"]
    return row


def _e2_job(args) -> dict:
    note, name = args
    blade = name.endswith("+blade")
    base = name.removesuffix("+blade")
    lips = None if base in ("today", "none") else sweep_variant(base)["lips"]
    r = lip_run(note, lips, blade=blade)
    return {"note": note, "variant": name} | read_note(r["out"], r["midi"])


def e2(a) -> None:
    from oboe_source import _iowa_nasal

    OUT.mkdir(parents=True, exist_ok=True)
    # positive control: the hooks with no lip are the reference (and the Rust loop within 1e-9)
    if a.control:
        geo = od.main_oboe()
        r = lip_run("E4", None, seconds=0.3)
        ref = od.simulate(geo, r["ctl"], engine="python")
        rust = od.simulate(geo, r["ctl"], engine="rust")
        print(
            "control: hooks (no lip) vs reference max |dp|",
            float(np.max(np.abs(r["out"]["mouthpiece"] - ref["mouthpiece"]))),
            "; vs Rust",
            float(np.max(np.abs(r["out"]["mouthpiece"] - rust["mouthpiece"]))),
        )
    jobs = [(n, v) for n in a.notes for v in ["today"] + a.variants]
    with Pool(a.workers) as pool:
        rows = pool.map(_e2_job, jobs, chunksize=1)
    iowa = _iowa_nasal(a.notes)
    phil = json.loads(
        (ROOT / "reports/woodwind/oboe_source/philharmonia.json").read_text(encoding="utf-8")
    )
    ref = {n: {"iowa_mf": iowa.get((n, "mf"), {}).get("top_db"), "iowa_ff": iowa.get((n, "ff"), {}).get("top_db"),
               "phil_mf": phil.get(f"{n} mezzo-forte", {}).get("top_db"), "phil_ff": phil.get(f"{n} fortissimo", {}).get("top_db")}
           for n in a.notes}  # fmt: skip
    (OUT / f"e2{a.tag}.json").write_text(
        json.dumps({"rows": rows, "reference": ref}, indent=1), encoding="utf-8"
    )
    for n in a.notes:
        rf = ref[n]
        print(
            f"\n{n}: Iowa mf {rf['iowa_mf']} ff {rf['iowa_ff']}; Philharmonia mf {rf['phil_mf']} ff {rf['phil_ff']}"
        )
        for row in rows:
            if row["note"] == n:
                if row.get("silent"):
                    print(f"  {row['variant']:26s} silent")
                    continue
                print(
                    f"  {row['variant']:26s} top {row['top_db']:6.1f}  2-3k {row['b2_3k_db']:6.1f}  flow top {row['flow_top']:6.1f}  level {row['level_db']:5.1f}  cents {row['cents']:+5.0f}  {row['words']}"
                )


# --- listening -------------------------------------------------------------------------------------

LISTEN_LIP = "mb3_contracted_Q0.46"


def cone_held(gamma: float, lips: dict | None, seconds: float = 1.5, lip_obj=None) -> dict:
    """A#3's mf reed on E1's cone, the breath held at gamma (ramped in over 20 ms)."""
    from oboe_source import cell, note_cone

    from varimu.woodwind.depth import double as dd
    from varimu.woodwind.depth import measures as ms

    geo = od.main_oboe()
    m = ob.midi_of("A#3")
    r = cell(geo, m)
    bore, _i = note_cone(geo, m, r, x0_x=1.2)
    n, nr = int(seconds * FS), int(0.02 * FS)
    mouth = np.full(n, gamma * r.p_m_pa)
    mouth[:nr] = ms._cos_ramp(nr, 0.0, gamma * r.p_m_pa)
    ctl = dr.ReedControls(mouth, np.zeros(n), np.zeros((n, 0)))
    reed = dr.Reed(p_m_pa=r.p_m_pa, volume_m3=r.volume_m3, f_hz=r.f_hz, damping_s=r.damping_s)
    with dd.engine_double(r):
        ns_ = dict(vars(dr))
        ns_["LIP"] = (
            lip_obj
            if lip_obj is not None
            else None
            if lips is None
            else Lips(lips, r.s0_m2, (2 * math.pi * r.f_hz) ** 2, r.k_s)
        )
        exec(compile(lip_simulate_src(), "<lip simulate>", "exec"), ns_)
        return ns_["simulate"](bore, ctl, reed)


def _listen_job(job):
    kind, note, tag, arg = job
    lips = sweep_variant(LISTEN_LIP)["lips"] if "lip" in tag else None
    if kind == "cone":
        out = cone_held(arg, lips)
    else:
        out = lip_run(note, lips, blade="lip" in tag)["out"]
    return note, tag, out["radiated"]


LISTEN_JOBS = [
    ("cone", "A#3", "cone_a_today_gamma0.33", 0.33),
    ("cone", "A#3", "cone_b_lip_gamma0.33", 0.33),
    ("cone", "A#3", "cone_c_lip_gamma0.15", 0.15),
    ("inst", "C4", "a_today", None),
    ("inst", "C4", "b_lip_blade", None),
    ("inst", "D4", "b_lip_blade_pitch_captured_275Hz", None),
]


def listen(a) -> None:
    import soundfile as sf
    from clarinet_depth import write_wav
    from scipy import signal as sg

    from varimu.woodwind import reference as rf

    lst = OUT / "listen"
    with Pool(a.workers) as pool:
        res = pool.map(_listen_job, LISTEN_JOBS, chunksize=1)
    for note, tag, x in res:
        write_wav(lst / f"{note.replace('#', 's')}_{tag}.wav", x[int(0.35 * FS) : int(1.3 * FS)])
    for note in ("A#3", "C4", "D4"):
        m = ob.midi_of(note)
        octave = next(k for k, v in rf.OBOE.octaves.items() if m in v)
        seg = rf.notes("mf", octave, rf.OBOE).get(m)
        if seg is not None:
            write_wav(
                lst / f"{note.replace('#', 's')}_z_iowa_mf.wav", sg.resample_poly(seg, 320, 147)
            )
        tagp = note.replace("#", "s")
        phil = ROOT / "real instrument samples" / "Philharmonia oboe" / "oboe"
        f = next(
            (
                p
                for p in (
                    phil / f"oboe_{tagp}_{d}_mezzo-forte_normal.mp3" for d in ("15", "1", "05")
                )
                if p.exists()
            ),
            None,
        )
        if f is not None:
            y, fs = sf.read(f)
            y = y.mean(axis=1) if y.ndim > 1 else y
            hop = int(0.01 * fs)
            e = np.sqrt(np.convolve(y * y, np.ones(hop) / hop, "same"))
            on = np.flatnonzero(e > e.max() * 10 ** (-15 / 20))
            q = (on[-1] - on[0]) // 4
            write_wav(
                lst / f"{tagp}_z_philharmonia_mf.wav",
                sg.resample_poly(y[on[0] + q : on[-1] - q], FS, fs),
            )
    print(f"wrote {lst}")


def e1(a) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = [("today", "rust")] + [(v, "python") for v in a.variants]
    with Pool(min(a.workers, len(jobs))) as pool:
        res = pool.map(_e1_job, jobs)
    mp = {(r["variant"], r["engine"]): np.array(r.pop("mp_first")) for r in res}
    if ("today", "python") in mp:
        d = np.max(np.abs(mp[("today", "python")] - mp[("today", "rust")]))
        print(f"control: Python patched (LIP None) vs Rust, first 20 ms: max |dp| {d:.2e} Pa")
    (OUT / "e1.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    for r in res:
        print(f"\n{r['variant']} ({r['engine']}) f2/f1 {r['f2_f1']}")
        for row in r["rows"]:
            if row["regime"] == "first":
                print(
                    f"  {row['dir']:4s} g {row['gamma']:.2f}  a1 {row['a1']:.3f} shut {row['shut']:.3f} dp/pM {row['dp_max_over_pm']:.2f}  flow top {row['flow_top']:6.1f} h1 {row['flow_h1_db']:6.1f}  p top {row['p_top']:6.1f}"
                )
            elif row["regime"] != "silent":
                print(f"  {row['dir']:4s} g {row['gamma']:.2f}  {row['regime']}")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p0 = sub.add_parser("e0")
    p0.add_argument("--notes", nargs="+", default=list(NOTES))
    p0.add_argument("--workers", type=int, default=6)
    p1 = sub.add_parser("e0-lips")
    p1.add_argument("--notes", nargs="+", default=list(NOTES))
    p1.add_argument("--workers", type=int, default=6)
    pa = sub.add_parser("e0-amplitude")
    pa.add_argument("--notes", nargs="+", default=list(NOTES))
    pa.add_argument("--workers", type=int, default=3)
    p2 = sub.add_parser("e1")
    p2.add_argument("--variants", nargs="+", default=list(E1_VARIANTS))
    p2.add_argument("--workers", type=int, default=7)
    p3 = sub.add_parser("e1-sweep")
    p3.add_argument("--mb", nargs="+", default=["1.5", "2", "3", "5", "7"])
    p3.add_argument("--workers", type=int, default=7)
    p4 = sub.add_parser("e2")
    p4.add_argument("--notes", nargs="+", default=list(E2_NOTES))
    p4.add_argument("--variants", nargs="+", default=["mb3_contracted_Q0.46", "mb3_relaxed_Q0.46"])
    p4.add_argument("--tag", default="")
    p4.add_argument("--control", action="store_true")
    p4.add_argument("--workers", type=int, default=7)
    p5 = sub.add_parser("listen")
    p5.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    {
        "e0": e0,
        "e0-lips": e0_lips,
        "e0-amplitude": e0_amplitude,
        "e1": e1,
        "e1-sweep": e1_sweep,
        "e2": e2,
        "listen": listen,
    }[a.cmd](a)


if __name__ == "__main__":
    main()
