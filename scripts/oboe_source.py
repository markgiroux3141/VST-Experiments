# ruff: noqa: E501  (the source patch's code lines and the tables' prints)
"""The oboe's source: why the real oboe is darker and smoother (docs/OBOE_SOURCE_HANDOFF.md).

    uv run --extra fast --extra listen python scripts/oboe_source.py t1 [--notes A#3 B3 ...]
        -> reports/woodwind/oboe_source/t1.json

``t1`` (step 1, the low notes' noise between harmonics): the main oboe's A#3-E4 held at mf (2 s,
analysed 0.35-0.95 s as the radiation session's files and 1.0-1.7 s settled), with one thing
changed at a time: the breath's noise off, the fingers ideal, the attack's breath overshoot off,
the blades' contact (numerics) x4 / x0.25. Read on the radiated pressure (abeam, 1 m) and at the
staple's top: ``oboe_smoothness``'s between-harmonics energy, ``audit.aperiodic_db``, and the
spectrum between the harmonics (lines or a floor: its strongest peaks re the local floor, at which
multiples of f0). Iowa's low notes at pp / mf / ff on the same measures. Nothing in the engine
changes.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from varimu.woodwind import air, audit  # noqa: E402
from varimu.woodwind import double_reed as dr  # noqa: E402
from varimu.woodwind import oboe as ob  # noqa: E402
from varimu.woodwind import oboe_design as od  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "oboe_source"
FS = air.FS_SIM
DYN = {"pp": 0.0, "mp": 1 / 3, "mf": 2 / 3, "f": 0.85, "ff": 1.0}
WINDOWS = {"early": (0.35, 0.95), "late": (1.0, 1.7)}
LOW = ("A#3", "B3", "C4", "C#4", "D4", "D#4", "E4")

T1_VARIANTS = {
    "today": {},
    "no_breath_noise": {"BREATH_NOISE": 0.0},
    "ideal_fingers": {"_ideal": True},
    "no_overshoot": {"ATTACK_OVER_PA": 0.0},
    "deterministic": {"BREATH_NOISE": 0.0, "_ideal": True, "ATTACK_OVER_PA": 0.0},
    "contact_x4": {"CONTACT_STIFFNESS": 4 * dr.CONTACT_STIFFNESS},
    "contact_x0.25": {"CONTACT_STIFFNESS": 0.25 * dr.CONTACT_STIFFNESS},
}


def _r(v, nd: int = 1):
    if np.isscalar(v):
        return round(float(v), nd)
    return [round(float(x), nd) for x in v]


class constants:
    """Set ``double_reed`` module constants for a block (names starting '_' are skipped)."""

    def __init__(self, over: dict):
        self.over = {k: v for k, v in over.items() if not k.startswith("_")}

    def __enter__(self):
        self.keep = {k: getattr(dr, k) for k in self.over}
        for k, v in self.over.items():
            setattr(dr, k, v)

    def __exit__(self, *exc):
        for k, v in self.keep.items():
            setattr(dr, k, v)


def held_run(note: str, dyn: str, over: dict, seconds: float = 2.0, geo=None) -> dict:
    """A held note on the main oboe (or ``geo``), constants ``over`` set for the run."""
    geo = od.main_oboe() if geo is None else geo
    m = ob.midi_of(note)
    ev = [air.Event(0.05, m, True, DYN[dyn]), air.Event(seconds - 0.2, m, False)]
    with constants(over):
        ctl = od.perform(geo, ev, seconds, seed=1, ideal=bool(over.get("_ideal")))
        out = od.simulate(geo, ctl)
    return {"midi": m, "out": out, "ctl": ctl}


def between_lines(x: np.ndarray, fs: float, f0: float, n_lines: int = 4) -> dict:
    """The spectrum between the harmonics (below 12 f0): its total re the harmonics' (dB), its
    floor (the median between-bin re the harmonics' mean bin, dB) and its strongest peaks (each
    re the local median of the between-bins, dB, and its frequency / f0): a floor of noise, or
    lines (a second frequency, subharmonics)."""
    n = 1 << int(np.log2(min(x.size, int(0.7 * fs))))
    f, p = signal.welch(x - x.mean(), fs, nperseg=n)
    df = f[1] - f[0]
    w = max(4.0, 3 * df)
    harm = np.zeros(f.size, bool)
    for h in range(1, 13):
        harm |= np.abs(f - h * f0) < w
    band = (f > 0.4 * f0) & (f < 12 * f0)
    btw = band & ~harm
    tot = 10 * np.log10(p[btw].sum() / p[band & harm].sum())
    floor = 10 * np.log10(np.median(p[btw]) / np.mean(p[band & harm]))
    idx = np.flatnonzero(btw)
    pk, _ = signal.find_peaks(np.log10(p[idx] + 1e-300))
    lines = []
    if pk.size:
        cand = idx[pk]
        loc = np.array([np.median(p[idx[max(0, k - 40) : k + 40]]) for k in pk])
        prom = 10 * np.log10(p[cand] / loc)
        for k in np.argsort(-prom)[:n_lines]:
            lines.append({"f_over_f0": _r(f[cand[k]] / f0, 3), "above_floor_db": _r(prom[k])})
    # where the between-energy sits: per harmonic interval (h, h+1), dB re the harmonics' total
    per = []
    for h in range(0, 12):
        s = btw & (f > max(h, 0.4) * f0) & (f < (h + 1) * f0)
        per.append(10 * np.log10(max(p[s].sum(), 1e-300) / p[band & harm].sum()))
    return {"total_db": _r(tot), "floor_db": _r(floor), "lines": lines, "per_interval_db": _r(per)}


def measured_f0(x: np.ndarray, fs: float, guess_hz: float) -> float:
    """``oboe_radiation.measured_f0`` at any rate: the zero-padded spectrum's peaks near the guess's
    first harmonics, the median of their f / k."""
    n = x.size
    spec = np.abs(np.fft.rfft(np.hanning(n) * (x - x.mean()), 16 * n))
    f = np.fft.rfftfreq(16 * n, 1 / fs)
    best = []
    for k in (1, 2, 3, 4):
        sel = (f > k * guess_hz * 0.97) & (f < k * guess_hz * 1.03)
        best.append(f[sel][np.argmax(spec[sel])] / k)
    return float(np.median(best))


def phasors(x: np.ndarray, fs: float, f0_hz: float, n_h: int) -> np.ndarray:
    """``oboe_radiation.harmonic_phasors`` at any rate: least squares on a Hann-windowed stretch."""
    n = x.size
    tt = np.arange(n) / fs
    win = np.hanning(n)
    out = np.zeros(n_h, dtype=complex)
    for k in range(1, n_h + 1):
        out[k - 1] = 2 * np.sum(win * x * np.exp(-2j * math.pi * k * f0_hz * tt)) / np.sum(win)
    return out


def measures(x: np.ndarray, fs: float, f0_guess: float) -> dict:
    from oboe_smoothness import analyse_array

    f0 = measured_f0(x, fs, f0_guess)
    jag, shim, jit, btw, _med = analyse_array(x, fs, middle=1.0, f0_hint=f0)
    return {
        "f0_hz": _r(f0, 2),
        "between_db": _r(btw),
        "shimmer_db": _r(shim, 3),
        "jitter_c": _r(jit, 2),
        "aperiodic_db": _r(audit.aperiodic_db(x, fs, f0)),
        "lines": between_lines(x, fs, f0),
    }


def _t1_job(args) -> dict:
    note, var = args
    r = held_run(note, "mf", T1_VARIANTS[var])
    f0g = air.hz(r["midi"])
    row = {"note": note, "variant": var}
    for wn, (a, b) in WINDOWS.items():
        i0, i1 = int(a * FS), int(b * FS)
        for sig in ("radiated", "mouthpiece"):
            x = r["out"][sig][i0:i1]
            if np.max(np.abs(x)) < 1e-9:
                row[f"{wn}_{sig}"] = None
                continue
            row[f"{wn}_{sig}"] = measures(x, FS, f0g)
        s = r["out"]["reed"][i0:i1]
        row[f"{wn}_reed_closed_share"] = _r(np.mean(s < 0.02 * np.max(s)), 3)
    return row


def _iowa_rows(notes) -> list[dict]:
    from varimu.woodwind import reference as rf

    rows = []
    want = {ob.midi_of(n): n for n in notes}
    for dyn in ("pp", "mf", "ff"):
        for octave in rf.OBOE.octaves:
            for m, seg in rf.notes(dyn, octave, rf.OBOE).items():
                if m not in want:
                    continue
                t = rf.tone(seg, 44100.0, air.hz(m))
                if abs(1200 * math.log2(t.f0_hz / air.hz(m))) > 60:
                    continue  # a misnamed cut (pp C4-B4 has no C#4)
                mm = measures(seg, 44100.0, t.f0_hz)
                rows.append({"note": want[m], "dyn": dyn, **mm})
    return rows


def t1(a) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = [(n, v) for n in a.notes for v in T1_VARIANTS]
    with Pool(a.workers) as pool:
        rows = pool.map(_t1_job, jobs, chunksize=1)
    iowa = _iowa_rows(a.notes)
    (OUT / "t1.json").write_text(json.dumps({"model": rows, "iowa": iowa}, indent=1), "utf-8")
    print("between harmonics (smoothness def, dB) radiated early | late ; aperiodic late ; "
          "floor late ; top lines late (f/f0: dB over floor)")  # fmt: skip
    for r in rows:
        e, lt = r["early_radiated"], r["late_radiated"]
        if e is None or lt is None:
            print(f"{r['note']:4s} {r['variant']:15s} silent")
            continue
        ln = " ".join(f"{x['f_over_f0']}:{x['above_floor_db']}" for x in lt["lines"]["lines"][:3])
        print(f"{r['note']:4s} {r['variant']:15s} {e['between_db']:6.1f} | {lt['between_db']:6.1f}"
              f"  ap {lt['aperiodic_db']:6.1f}  floor {lt['lines']['floor_db']:6.1f}  {ln}"
              f"  closed {r['late_reed_closed_share']}")  # fmt: skip
    print("Iowa:")
    for r in iowa:
        ln = " ".join(f"{x['f_over_f0']}:{x['above_floor_db']}" for x in r["lines"]["lines"][:3])
        print(f"{r['note']:4s} {r['dyn']:3s} between {r['between_db']:6.1f}  ap {r['aperiodic_db']:6.1f}"
              f"  floor {r['lines']['floor_db']:6.1f}  shim {r['shimmer_db']}  jit {r['jitter_c']}  {ln}")  # fmt: skip


# --- step 2: hold the cell, sweep the breath -------------------------------------------------------

MF = 2 / 3
T2_NOTES = ("C4", "G4", "E5")
T2_FACTORS = (0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.35, 1.5, 1.7)  # x the note's mf breath
T2_SECONDS = 1.5
T2_WIN = (0.7, 1.3)
EDGES = (0, 700, 1500, 2500, 4000, 6000, 9000, 16000)


def band_shape(f_hz, level_db, edges=EDGES) -> np.ndarray:
    """``oboe_radiation._band_shape``: harmonic powers per band as a share of their total (dB)."""
    f, p = np.asarray(f_hz), 10 ** (np.asarray(level_db) / 10)
    p = p / p.sum()
    out = []
    for lo, hi in zip(edges[:-1], edges[1:], strict=True):
        sel = (f >= lo) & (f < hi)
        out.append(10 * np.log10(max(p[sel].sum(), 1e-12)) if sel.any() else np.nan)
    return np.array(out)


def cell(geo, m: int):
    """The note's mf embouchure as a ``depth.double.DoubleParams`` (the reed's volume with it)."""
    from varimu.woodwind.depth import double as dd

    return dd.DoubleParams(
        p_m_pa=geo.lip_pressure_at(m, MF), k_s=geo.stiffness_at(m),
        smooth=geo.smoothing_at(m, MF), f_hz=geo.embouchure_at(m, MF),
        damping_s=geo.damping_at(m, MF), volume_m3=geo.reed_volume_m3,
    )  # fmt: skip


def note_cone(geo, m: int, r, x0_x: float = 1.0):
    """The main oboe's fitted cone (``depth.double.oboe_cone``: half-angle, truncation x ``x0_x``) cut
    so its first resonance, with the reed's volume, is the note's."""
    from varimu.woodwind.depth import double as dd

    c = dd.oboe_cone(geo)
    x0, tan = c["apex_above_tip_m"] * x0_x, c["tan_half_angle"]
    length = c["length_m"]
    target = air.hz(m)
    for _ in range(6):
        bore = dd.cone(length, tan, x0)
        pk, _f, _z = dd.peaks(bore, r.volume_m3)
        f1 = pk[0][0]
        length = (length + x0) * f1 / target - x0
    return dd.cone(length, tan, x0), {"length_m": length, "f1_hz": f1}


def read_run(out: dict, m: int, p_mouth: float, p_m: float, s0: float, smooth: float) -> dict:
    from oboe_radiation import harmonic_phasors

    from varimu.woodwind import describe as ds
    from varimu.woodwind import reference as rf

    i0, i1 = int(T2_WIN[0] * FS), int(T2_WIN[1] * FS)
    rad = out["radiated"][i0:i1]
    mp = out["mouthpiece"][i0:i1]
    row = {"p_mouth_pa": round(p_mouth), "gamma": _r(p_mouth / p_m, 3),
           "level_db": _r(10 * np.log10(np.mean(rad**2) / 4e-10))}  # fmt: skip
    d = ds.describe(out["radiated"], FS, m, 0.05, T2_SECONDS - 0.2)
    body = [s for s in d["segments"] if s["t_s"] + s["dur_s"] > T2_WIN[0]]
    row["words"] = sorted({s["word"] for s in body})
    if np.max(np.abs(mp)) < 1.0:
        return row | {"silent": True}
    f0 = measured_f0(mp, FS, air.hz(m))
    row["cents"] = _r(1200 * math.log2(f0 / air.hz(m)))
    nh = int(16_000 // f0)
    fk = f0 * np.arange(1, nh + 1)
    hp = harmonic_phasors(mp, f0, nh)
    row["source_shape"] = _r(band_shape(fk, 20 * np.log10(np.abs(hp) + 1e-30)))
    t = rf.tone(rad, FS, f0)
    nr = min(rf.N_HARMONICS, nh)
    row["radiated_shape"] = _r(band_shape(fk[:nr], t.harmonics_db[:nr]))
    row["radiated_bands"] = _r(t.bands_db)
    hr = harmonic_phasors(rad, f0, nh)
    row["radiated_shape_all"] = _r(band_shape(fk, 20 * np.log10(np.abs(hr) + 1e-30)))
    se = out["reed"][i0:i1]
    se_rest = s0 * s0 / (s0 + smooth * s0)
    row["closed_share"] = _r(np.mean(se < 0.02 * se_rest), 3)
    row["overshoot"] = _r(np.max(se) / se_rest, 2)
    return row


def _t2_job(args) -> dict:
    kind, note, factor = args
    from varimu.woodwind.depth import double as dd

    geo = od.main_oboe()
    m = ob.midi_of(note)
    r = cell(geo, m)
    p_mf = geo.breath_at(m, MF)
    if kind == "today":  # the cells moving with the dynamic: factor is the velocity
        vel = factor
        p = geo.breath_at(m, vel)
        ev = [air.Event(0.05, m, True, vel), air.Event(T2_SECONDS - 0.2, m, False)]
        ctl = od.perform(geo, ev, T2_SECONDS, seed=1)
        out = od.simulate(geo, ctl)
        pm = geo.lip_pressure_at(m, vel)
        sm = geo.smoothing_at(m, vel)
        s0 = pm / geo.stiffness_at(m)
        return {"kind": kind, "note": note, "vel": vel} | read_run(out, m, p, pm, s0, sm)
    p = factor * p_mf
    if kind == "instrument":  # the mf cell held, the breath set
        ev = [air.Event(0.05, m, True, MF), air.Event(T2_SECONDS - 0.2, m, False)]
        ctl = od.perform(geo, ev, T2_SECONDS, seed=1, breath=lambda _m, _v: p)
        out = od.simulate(geo, ctl)
    else:  # the plain cone with the same reed, blown from silence (a 30 ms raised cosine)
        bore, _info = note_cone(geo, m, r)
        n = int(T2_SECONDS * FS)
        t = np.arange(n) / FS
        ramp = np.clip((t - 0.05) / 0.03, 0, 1)
        mouth = p * 0.5 * (1 - np.cos(math.pi * ramp))
        mouth[t > T2_SECONDS - 0.2] = 0.0
        out = dd.run(bore, mouth, r)
    return {"kind": kind, "note": note, "factor": factor} | read_run(
        out, m, p, r.p_m_pa, r.s0_m2, r.smooth
    )


def _iowa_t2(notes) -> list[dict]:
    from varimu.woodwind import reference as rf

    rows = []
    want = {ob.midi_of(n): n for n in notes}
    for dyn in ("pp", "mf", "ff"):
        for octave in rf.OBOE.octaves:
            for m, seg in rf.notes(dyn, octave, rf.OBOE).items():
                if m not in want:
                    continue
                t = rf.tone(seg, 44100.0, air.hz(m))
                if abs(1200 * math.log2(t.f0_hz / air.hz(m))) > 60:
                    continue
                f0 = measured_f0(seg, 44100.0, t.f0_hz)
                nr = int(16_000 // f0)
                fk = f0 * np.arange(1, nr + 1)
                hp = phasors(seg, 44100.0, f0, nr)
                rows.append({
                    "note": want[m], "dyn": dyn,
                    "level_db": _r(10 * np.log10(np.mean(seg**2))),
                    "radiated_shape_all": _r(band_shape(fk, 20 * np.log10(np.abs(hp) + 1e-30))),
                    "radiated_bands": _r(t.bands_db),
                })  # fmt: skip
    return rows


def t2(a) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = [(k, n, f) for k in ("instrument", "cone") for n in a.notes for f in T2_FACTORS]
    jobs += [("today", n, v) for n in a.notes for v in DYN.values()]
    with Pool(a.workers) as pool:
        rows = pool.map(_t2_job, jobs, chunksize=1)
    iowa = _iowa_t2(a.notes)
    (OUT / "t2.json").write_text(json.dumps({"model": rows, "iowa": iowa}, indent=1), "utf-8")
    hdr = "bands 0-.7 .7-1.5 1.5-2.5 2.5-4 4-6 6-9 9-16 kHz (share dB)"
    for note in a.notes:
        print(f"== {note}  {hdr}")
        for r in rows:
            if r["note"] != note:
                continue
            key = f"vel {r['vel']:.2f}" if r["kind"] == "today" else f"x{r['factor']:.2f}"
            if r.get("silent"):
                print(
                    f"  {r['kind']:10s} {key:9s} P {r['p_mouth_pa']:5d} g {r['gamma']:.3f} silent"
                )
                continue
            print(f"  {r['kind']:10s} {key:9s} P {r['p_mouth_pa']:5d} g {r['gamma']:.3f} "
                  f"{r['cents']:6.1f}c L {r['level_db']:5.1f} cl {r['closed_share']:.3f} "
                  f"ov {r['overshoot']:.2f} src {r['source_shape'][3:]} rad {r['radiated_shape_all'][3:]} "
                  f"{','.join(r['words'])}")  # fmt: skip
        for r in iowa:
            if r["note"] == note:
                print(
                    f"  iowa       {r['dyn']:9s} L {r['level_db']:6.1f} rad {r['radiated_shape_all'][3:]}"
                )
    summary = t2_summary(rows, iowa, a.notes)
    (OUT / "t2_summary.json").write_text(json.dumps(summary, indent=1), "utf-8")
    print(
        "the top (4-16 kHz share, dB): its slope per dB of breath where the note speaks, its change"
        " over Ob1's mf -> ff breath (held cell), today's mf -> ff and pp -> mf, Iowa's"
    )
    for note, d in summary.items():
        print(f"  {note}: " + "  ".join(f"{k} {v}" for k, v in d.items()))


def _top(shape) -> float:
    """The 4-16 kHz share (dB) from a band shape on EDGES."""
    v = np.array(shape[4:], dtype=float)
    v = v[np.isfinite(v)]
    return float(10 * np.log10(np.sum(10 ** (v / 10)))) if v.size else float("nan")


def _speaks(r) -> bool:
    return not r.get("silent") and r["words"] == ["note"] and abs(r["cents"]) < 60


def t2_summary(rows, iowa, notes) -> dict:
    out = {}
    for note in notes:
        geo = od.main_oboe()
        m = ob.midi_of(note)
        ff_over_mf = geo.breath_at(m, 1.0) / geo.breath_at(m, MF)
        d = {}
        for kind in ("instrument", "cone"):
            for sig in ("source_shape", "radiated_shape_all"):
                pts = [(20 * math.log10(r["p_mouth_pa"]), _top(r[sig])) for r in rows
                       if r["note"] == note and r["kind"] == kind and _speaks(r)]  # fmt: skip
                if len(pts) < 2:
                    continue
                x, y = np.array(pts).T
                slope = np.polyfit(x, y, 1)[0]
                d[f"{kind}_{sig[:3]}_slope_db_per_db"] = _r(slope, 2)
                d[f"{kind}_{sig[:3]}_mf_to_ff_breath_db"] = _r(
                    slope * 20 * math.log10(ff_over_mf), 2
                )
                d[f"{kind}_speaking_breath_range_db"] = _r(x.max() - x.min(), 1)
        today = {round(r["vel"], 2): r for r in rows if r["note"] == note and r["kind"] == "today"}
        for sig in ("source_shape", "radiated_shape_all"):
            if all(v in today and not today[v].get("silent") for v in (0.0, 0.67, 1.0)):
                d[f"today_{sig[:3]}_mf_to_ff_db"] = _r(
                    _top(today[1.0][sig]) - _top(today[0.67][sig])
                )
                d[f"today_{sig[:3]}_pp_to_mf_db"] = _r(
                    _top(today[0.67][sig]) - _top(today[0.0][sig])
                )
        io = {r["dyn"]: r for r in iowa if r["note"] == note}
        if "mf" in io and "ff" in io:
            d["iowa_rad_mf_to_ff_db"] = _r(
                _top(io["ff"]["radiated_shape_all"]) - _top(io["mf"]["radiated_shape_all"])
            )
        if "mf" in io and "pp" in io:
            d["iowa_rad_pp_to_mf_db"] = _r(
                _top(io["mf"]["radiated_shape_all"]) - _top(io["pp"]["radiated_shape_all"])
            )
        d["ob1_breath_mf_to_ff_db"] = _r(20 * math.log10(ff_over_mf), 2)
        out[note] = d
    return out


T2_LISTEN = (
    ("held_x0.9", "instrument", 0.9),
    ("held_x1.0_mf", "instrument", 1.0),
    ("held_x1.35", "instrument", 1.35),
    ("today_pp_cell", "today", 0.0),
    ("today_ff", "today", 1.0),
)


def _t2_listen_job(args):
    tag, kind, factor, note = args
    geo = od.main_oboe()
    m = ob.midi_of(note)
    if kind == "today":
        ev = [air.Event(0.05, m, True, factor), air.Event(T2_SECONDS - 0.2, m, False)]
        ctl = od.perform(geo, ev, T2_SECONDS, seed=1)
    else:
        p = factor * geo.breath_at(m, MF)
        ev = [air.Event(0.05, m, True, MF), air.Event(T2_SECONDS - 0.2, m, False)]
        ctl = od.perform(geo, ev, T2_SECONDS, seed=1, breath=lambda _m, _v: p)
    return tag, note, od.simulate(geo, ctl)["radiated"]


def t2_listen(a) -> None:
    """Loudness-matched (-20 LUFS) ~1 s files: the mf cell held at three breaths, today's pp cell
    (the heavy lips) and ff, against Iowa's mf and ff; dry, 1 m abeam."""
    from clarinet_depth import write_wav
    from scipy import signal as sg

    from varimu.woodwind import reference as rf

    lst = OUT / "t2_listen"
    jobs = [(t, k, f, n) for n in a.notes for t, k, f in T2_LISTEN]
    with Pool(a.workers) as pool:
        res = pool.map(_t2_listen_job, jobs, chunksize=1)
    for tag, note, x in res:
        nm = note.replace("#", "s")
        write_wav(lst / f"{nm}_{tag}.wav", x[int(0.35 * FS) : int(1.3 * FS)])
    for note in a.notes:
        m = ob.midi_of(note)
        nm = note.replace("#", "s")
        octave = next(k for k, v in rf.OBOE.octaves.items() if m in v)
        for dyn in ("mf", "ff"):
            seg = rf.notes(dyn, octave, rf.OBOE).get(m)
            if seg is not None:
                write_wav(lst / f"{nm}_iowa_{dyn}.wav", sg.resample_poly(seg, 320, 147))
    print(f"wrote {lst}")


# --- step 3's probes: lips and the slit's viscosity (the Python reference patched; no engine edit) --

# Defaults: off, today's reference exactly. DAMP_X: the lips' damping x (B1). LIP_*: a one-sided lip
# cushion (B2): once the slit is open past LIP_AT x its rest area, the lips push back at LIP_K x the
# reed's stiffness with LIP_G 1/s of damping (soft tissue doesn't pull the blades shut). VISC_K: the
# slit's Poiseuille resistance R_v = VISC_K / se^3 (12 mu l w^2 for a slit of length w along the
# tip, height se / w, through a length l), in series with Bernoulli; VISC_SHARE of its drop acts on
# the blades. SM_OVERRIDE (> 0): every note's closure smoothing set to it. KS_X: the reed's area
# stiffness x (the rest opening / KS_X, gamma held: a pinched or opened reed).
PROBE_DEFAULTS = {"DAMP_X": 1.0, "LIP_AT": 0.0, "LIP_K": 0.0, "LIP_G": 0.0, "VISC_K": 0.0,
                  "VISC_SHARE": 0.5, "SM_OVERRIDE": 0.0, "KS_X": 1.0}  # fmt: skip
MU_AIR = 1.81e-5  # Pa s at 20 C (any table)
SLIT_W_M = 5.5e-3  # the tip's slit, Almeida et al. 2002 Fig. 11: 5.3-5.9 mm


def visc_k(l_m: float) -> float:
    return 12 * MU_AIR * l_m * SLIT_W_M**2


def probe_simulate():
    """``double_reed.simulate``'s source with the probes' terms (PROBE_DEFAULTS: off) inserted."""
    import inspect

    nl = chr(10)
    src = inspect.getsource(dr.simulate)
    reps = [
        ("    ks_arr = K_S_PA_M2 if ks_ctl is None else np.asarray(ks_ctl, dtype=float)",
         "    ks_arr = K_S_PA_M2 if ks_ctl is None else np.asarray(ks_ctl, dtype=float)" + nl
         + "    ks_arr = ks_arr * KS_X"),
        ("        ks = K_S_PA_M2 if ks_ctl is None else ks_arr[i]",
         "        ks = ks_arr if ks_ctl is None else ks_arr[i]"),
        ("        g = damping if damp_ctl is None else damp_ctl[i]",
         "        g = (damping if damp_ctl is None else damp_ctl[i]) * DAMP_X"),
        ("        if s < 0:" + nl + "            force -= w2_c * s" + nl + "            g += g_c",
         "        if s < 0:" + nl + "            force -= w2_c * s" + nl + "            g += g_c" + nl
         + "        if LIP_K > 0 and s > LIP_AT * s0_tip:" + nl
         + "            force -= LIP_K * w2 * (s - LIP_AT * s0_tip)" + nl
         + "            g += LIP_G"),
        ("        sm = smooth if smooth_ctl is None else smooth_ctl[i]",
         "        sm = smooth if smooth_ctl is None else smooth_ctl[i]" + nl
         + "        sm = SM_OVERRIDE if SM_OVERRIDE > 0 else sm"),
        ("            qr = math.copysign(2 * abs(d) / (kp0 + math.sqrt(kp0 * kp0 + 4 * aa * abs(d))), d)"
         + nl + "            dpc = 0.5 * RHO * qr * abs(qr) * inv_s2",
         "            rv = VISC_K / (se * se * se) if VISC_K > 0 else 0.0" + nl
         + "            kk = kp0 + rv + kpm" + nl
         + "            qr = math.copysign(2 * abs(d) / (kk + math.sqrt(kk * kk + 4 * aa * abs(d))), d)"
         + nl + "            dpc = 0.5 * RHO * qr * abs(qr) * inv_s2 + VISC_SHARE * rv * qr"),
    ]  # fmt: skip
    reps += TRACT_REPS
    for a, b in reps:
        assert src.count(a) == 1, a
        src = src.replace(a, b)
    return src


# The player's airway (2026-12-04, the clarinet's ``tract.py``: Fritz & Wolfe 2005's model, in series
# with the reed), coupled into the double reed line for line as ``air.simulate`` couples it: the reed's
# flow leaves the mouth's node, the mouth's pressure (not the control) drives the slit, the lungs hold
# the control as the mean mouth pressure through the glottis. ``tract=None``: today's reference exactly.
_NL = chr(10)
TRACT_SETUP = _NL.join(
    [
        "    if tract is not None:  # the airway: the bore's scheme on the tract's areas",
        "        from varimu.woodwind.tract import wall_area_m2, wall_constants",
        "        at = np.asarray(tract.area_m2)",
        "        nt = at.size",
        "        vol_t = at * dx",
        "        vol_t[0] /= 2",
        "        vol_t[-1] /= 2",
        "        kpt = dt * RHO * C * C / vol_t",
        "        at_half = 0.5 * (at[1:] + at[:-1])",
        "        scale_t = LOSS_REF_RADIUS_M / np.sqrt(at_half / math.pi)",
        "        a0_t = COURANT * alpha0 * dx * scale_t",
        "        c0_t = (1 - a0_t) / (1 + a0_t)",
        "        c1_t = COURANT / (RHO * C / at_half * (1 + a0_t))",
        "        c2_t = 2 * COURANT * dx * alpha_k[:, None] * scale_t[None, :] / (1 + a0_t)[None, :]",
        "        wm, wr, wk = wall_constants()",
        "        wall_a = wall_area_m2(tract)",
        "        k_hold = 1 - math.exp(-2 * math.pi * tract.hold_hz * dt)",
        "        pt = np.zeros(nt)",
        "        qt = np.zeros(nt - 1)",
        "        mt = np.zeros((len(LOSS_CORNERS_HZ), nt - 1))",
        "        wv = np.zeros(nt)",
        "        wy = np.zeros(nt)",
        "        ug = ug_lp = 0.0",
        "        out_mouth = np.zeros(ctl.mouth_pa.size)",
    ]
)
TRACT_STEP = _NL.join(
    [
        "        if tract is not None:  # the airway's flows and walls from its pressures at step i",
        "            dqt = qt - mt",
        "            mt += km * dqt",
        "            qt *= c0_t",
        "            qt -= c1_t * (pt[1:] - pt[:-1])",
        "            qt -= (c2_t * dqt).sum(axis=0)",
        "            lg, rg = tract.glottis_l, tract.glottis_r",
        "            ug = (lg * ug / dt + pm_arr[i] - pt[0] + rg * ug_lp) / (lg / dt + rg)",
        "            ug_lp += k_hold * (ug - ug_lp)",
        "            wv = (wv + dt / wm * (pt - wk * wy)) / (1 + dt * wr / wm)",
        "            wy += dt * wv",
        "            u_wall = wall_a * wv",
    ]
)
TRACT_REPS = [
    ("    player_every: int = 480," + _NL + ") -> dict[str, np.ndarray]:",
     "    player_every: int = 480," + _NL + "    tract=None," + _NL + ") -> dict[str, np.ndarray]:"),
    ("    kp0 = float(kp[0])" + _NL, "    kp0 = float(kp[0])" + _NL + TRACT_SETUP + _NL),
    ("        # The reed, from the constriction's pressure difference at step i.",
     TRACT_STEP + _NL + "        # The reed, from the constriction's pressure difference at step i."),
    ("        d = pm - base" + _NL,
     _NL.join([
         "        if tract is None:",
         "            d = pm - base",
         "            kpm = 0.0",
         "        else:  # the mouth node loses the reed's flow, implicit too: pm' = A_m - B_m U",
         "            pt[0] += kpt[0] * (ug - qt[0] - u_wall[0])",
         "            pt[1:-1] -= kpt[1:-1] * (qt[1:] - qt[:-1] + u_wall[1:-1])",
         "            base_m = pt[-1] + kpt[-1] * (qt[-1] - u_wall[-1])",
         "            kpm = kpt[-1]",
         "            d = base_m - base",
     ]) + _NL),
    ("        p[0] = base + kp0 * qr" + _NL,
     "        p[0] = base + kp0 * qr" + _NL + "        if tract is not None:" + _NL
     + "            pt[-1] = base_m - kpm * qr" + _NL + "            out_mouth[i] = pt[-1]" + _NL),
    ('    return {"radiated": radiated, "mouthpiece": out_mp, "reed": out_s, "flow": out_q}',
     '    res = {"radiated": radiated, "mouthpiece": out_mp, "reed": out_s, "flow": out_q}' + _NL
     + '    if tract is not None:' + _NL + '        res["mouth"] = out_mouth' + _NL + '    return res'),
]  # fmt: skip


def run_probe_variant(note: str, vel: float, over: dict, breath_x: float = 1.0,
                      volume_x: float = 1.0, seconds: float = T2_SECONDS, tract=None,
                      ctl_fn=None) -> dict:  # fmt: skip
    """A held note on the main oboe through the patched Python reference; the mf cell when
    ``vel`` is MF, the note's own cell otherwise; the breath x ``breath_x`` of the cell's."""
    geo = od.main_oboe()
    m = ob.midi_of(note)
    p = breath_x * geo.breath_at(m, vel)
    ev = [air.Event(0.05, m, True, vel), air.Event(seconds - 0.2, m, False)]
    ctl = od.perform(geo, ev, seconds, seed=1, breath=lambda _m, _v: p)
    if ctl_fn is not None:  # e.g. the pinched embouchure (``pinched_ctl``)
        ctl = ctl_fn(geo, m)
    ns = dict(vars(dr)) | PROBE_DEFAULTS | {k: v for k, v in over.items() if not k.startswith("_")}
    if geo.smooth_s is not None:
        ns["SMOOTH_S"] = geo.smooth_s
    exec(compile(probe_simulate(), "<probe simulate>", "exec"), ns)
    reed = geo.reed()
    reed = dr.Reed(
        p_m_pa=reed.p_m_pa, volume_m3=reed.volume_m3 * volume_x, damping_s=reed.damping_s
    )
    out = ns["simulate"](geo.bore(), ctl, reed, tract=tract)
    return {"geo": geo, "midi": m, "out": out, "p": p}


T3_NOTES = ("C4", "G4", "E5")
T3_VARIANTS = {
    "today": {},
    # B1: the lips' damping alone, toward the bitten reed's overshoot
    "damp_x2": {"DAMP_X": 2.0},
    "damp_x4": {"DAMP_X": 4.0},
    "damp_x8": {"DAMP_X": 8.0},
    # B2: a one-sided lip cushion on the opening
    "lip_0.7_k1_g10k": {"LIP_AT": 0.7, "LIP_K": 1.0, "LIP_G": 1e4},
    "lip_0.5_k2_g30k": {"LIP_AT": 0.5, "LIP_K": 2.0, "LIP_G": 3e4},
    # C: the slit's viscosity, l the viscous length (provisional: 1-4 mm of the tip's lay)
    "visc_l1": {"VISC_K": visc_k(1e-3)},
    "visc_l2": {"VISC_K": visc_k(2e-3)},
    "visc_l4": {"VISC_K": visc_k(4e-3)},
    # the patches out: the measured closure's smoothing, then the lumped volume too
    "smooth_meas": {"SM_OVERRIDE": dr.MEASURED_SMOOTH_S},
    "smooth_meas_visc_l2": {"SM_OVERRIDE": dr.MEASURED_SMOOTH_S, "VISC_K": visc_k(2e-3)},
    "smooth_meas_vol0": {"SM_OVERRIDE": dr.MEASURED_SMOOTH_S, "_volume_x": 0.0},
    "smooth_meas_vol0_visc_l2": {
        "SM_OVERRIDE": dr.MEASURED_SMOOTH_S,
        "_volume_x": 0.0,
        "VISC_K": visc_k(2e-3),
    },  # fmt: skip
    # a pinched / opened reed at the same gamma, Bernoulli alone and with viscosity
    "pinch_ks1.6": {"KS_X": 1.6},
    "open_ks0.6": {"KS_X": 0.6},
    "pinch_ks1.6_visc_l2": {"KS_X": 1.6, "VISC_K": visc_k(2e-3)},
    "open_ks0.6_visc_l2": {"KS_X": 0.6, "VISC_K": visc_k(2e-3)},
}
for _k in (
    1.3,
    1.6,
    2.2,
    3.0,
):  # the opening's grid (t3 --variants ks*), with and without the cushion
    T3_VARIANTS[f"ks{_k}"] = {"KS_X": _k}
    T3_VARIANTS[f"ks{_k}_lip"] = {"KS_X": _k, "LIP_AT": 0.7, "LIP_K": 1.0, "LIP_G": 1e4}
for _k in (0.6, 0.8):
    T3_VARIANTS[f"ks{_k}"] = {"KS_X": _k}


def _t3_job(args) -> dict:
    import oboe_reed_physics as rp

    note, var, vel = args
    over = T3_VARIANTS[var]
    r = run_probe_variant(note, vel, over, volume_x=over.get("_volume_x", 1.0))
    geo, m, out = r["geo"], r["midi"], r["out"]
    pm = geo.lip_pressure_at(m, vel)
    s0 = pm / (geo.stiffness_at(m) * over.get("KS_X", 1.0))
    sm = over.get("SM_OVERRIDE") or geo.smoothing_at(m, vel)
    row = {"note": note, "variant": var, "vel": vel} | read_run(out, m, r["p"], pm, s0, sm)
    if not row.get("silent"):
        i0, i1 = int(T2_WIN[0] * FS), int(T2_WIN[1] * FS)
        try:
            f = rp.opening_figures(np.arange(i1 - i0) / FS, out["reed"][i0:i1])
            row["opening"] = {k: _r(v, 4) for k, v in f.items()}
        except (IndexError, ValueError):
            row["opening"] = None
    return row


def t3(a) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    vels = {"mf": MF, "ff": 1.0}
    jobs = [(n, v, vels[d]) for n in a.notes for v in a.variants for d in a.dyns]
    with Pool(a.workers) as pool:
        rows = pool.map(_t3_job, jobs, chunksize=1)
    iowa = {(r["note"], r["dyn"]): r for r in _iowa_t2(a.notes)}
    (OUT / f"t3{a.tag}.json").write_text(json.dumps({"model": rows}, indent=1), "utf-8")
    print("top = 4-16 kHz share (dB); src at the staple's top, rad at 1 m abeam; ov / ring / shut: "
          "the opening's overshoot, ringing (Hz), shut share (opening_figures)")  # fmt: skip
    for r in rows:
        dyn = "mf" if r["vel"] == MF else "ff"
        io = iowa.get((r["note"], dyn))
        if r.get("silent"):
            print(f"{r['note']:3s} {dyn} {r['variant']:26s} silent {r['words']}")
            continue
        op = r.get("opening") or {}
        rt = _top(r["radiated_shape_all"])
        print(f"{r['note']:3s} {dyn} {r['variant']:26s} {r['cents']:6.1f}c L {r['level_db']:5.1f} "
              f"top src {_top(r['source_shape']):6.1f} rad {rt:6.1f} (Iowa {_top(io['radiated_shape_all']) if io else float('nan'):6.1f}) "
              f"ov {op.get('overshoot', float('nan')):5.2f} ring {op.get('ring_hz', float('nan')):5.0f} "
              f"shut {op.get('shut_share', float('nan')):5.3f}  {','.join(r['words'])}")  # fmt: skip


T3_LISTEN = (  # (note, variant, file tag): each alone, -20 LUFS, dry, 1 m abeam
    ("G4", "today", "a_today"),
    ("G4", "lip_0.7_k1_g10k", "b_lip_cushion_bitten_overshoot"),
    ("C4", "ks0.6", "a_opened_x0.6"),
    ("C4", "today", "b_today"),
    ("C4", "ks1.6", "c_pinched_x1.6"),
    ("C4", "ks3.0", "d_pinched_x3.0"),
    ("E5", "today", "a_today"),
    ("E5", "ks1.6_lip", "b_pinched_x1.6_lip_cushion"),
)


def _t3_listen_job(args):
    note, var, tag = args
    over = T3_VARIANTS[var]
    r = run_probe_variant(note, MF, over, volume_x=over.get("_volume_x", 1.0))
    return note, tag, r["out"]["radiated"]


def t3_listen(a) -> None:
    from clarinet_depth import write_wav
    from scipy import signal as sg

    from varimu.woodwind import reference as rf

    lst = OUT / "t3_listen"
    with Pool(a.workers) as pool:
        res = pool.map(_t3_listen_job, T3_LISTEN, chunksize=1)
    for note, tag, x in res:
        write_wav(lst / f"{note.replace('#', 's')}_{tag}.wav", x[int(0.35 * FS) : int(1.3 * FS)])
    for note in sorted({n for n, _v, _t in T3_LISTEN}):
        m = ob.midi_of(note)
        octave = next(k for k, v in rf.OBOE.octaves.items() if m in v)
        for dyn in ("mf", "ff"):
            seg = rf.notes(dyn, octave, rf.OBOE).get(m)
            if seg is not None:
                write_wav(lst / f"{note}_z_iowa_{dyn}.wav", sg.resample_poly(seg, 320, 147))
    print(f"wrote {lst}")


# --- S-A's feasibility: can a pinched reed speak, and on which embouchure? (Rust, no engine edit) ---

T4_NOTES = ("C4", "D4", "G4", "E5")
T4_KS = (1.0, 1.6, 2.2, 3.0)
T4_FR = (0.7, 0.85, 1.0, 1.2, 1.4)  # x the cell's reed resonance (where the lips sit)
T4_DAMP = (0.5, 1.0, 2.0)  # x the cell's lips' damping
NASAL_EDGES = (0, 500, 1000, 1500, 2000, 3000, 4000, 6000, 16000)


def pinched_ctl(geo, m: int, ks_x: float, fr_x: float, damp_x: float, vel: float = MF):
    """``od.perform``'s held note with the reed's stiffness x ks_x (its rest opening / ks_x, gamma
    held), its resonance x fr_x and the lips' damping x damp_x, every sample."""
    ev = [air.Event(0.05, m, True, vel), air.Event(T2_SECONDS - 0.2, m, False)]
    ctl = od.perform(geo, ev, T2_SECONDS, seed=1)
    n = ctl.mouth_pa.size
    ctl.k_s_pa_m2 = np.full(n, geo.stiffness_at(m) * ks_x)
    hz_ = ctl.reed_hz if ctl.reed_hz is not None else np.full(n, geo.embouchure_at(m, vel))
    ctl.reed_hz = np.asarray(hz_, float) * fr_x
    d = ctl.damping_s if ctl.damping_s is not None else np.full(n, geo.damping_at(m, vel))
    ctl.damping_s = np.asarray(d, float) * damp_x
    return ctl


def framewise_top(x: np.ndarray, fs: float, f0_guess: float, win_s: float = 0.064) -> dict:
    """``_nasal``'s top (and 2-3 kHz share) with f0 measured per 64 ms frame (half overlap) and the
    harmonics' power averaged over frames. ``_nasal`` reads every harmonic at one f0 over the whole
    stretch, which underreads a real player's top: harmonic k wanders k times the pitch's 1-4 c (found
    2026-12-04: Philharmonia's A#3 -71.0 fixed, -55.9 framewise, -52.6 by its PSD; models unchanged).
    Also the frames' pitch spread (cents, sd)."""
    n = int(win_s * fs)
    acc, f0s = None, []
    for a in range(0, x.size - n, n // 2):
        seg = x[a : a + n]
        f0 = measured_f0(seg, fs, f0_guess)
        f0s.append(f0)
        h = np.abs(phasors(seg, fs, f0, int(16_000 // f0_guess))) ** 2
        acc = h if acc is None else acc + h
    db = 10 * np.log10(acc + 1e-300)
    fk = f0_guess * np.arange(1, db.size + 1)
    f0s = np.array(f0s)
    return {"top_db": _r(_top(band_shape(fk, db))), "b2_3k_db": _r(band_shape(fk, db, NASAL_EDGES)[4]),
            "jitter_c": _r(float(np.std(1200 * np.log2(f0s / np.median(f0s)))))}  # fmt: skip


def _nasal(x: np.ndarray, fs: float, f0: float) -> dict:
    from oboe_smoothness import analyse_array

    nh = int(16_000 // f0)
    h = 20 * np.log10(np.abs(phasors(x, fs, f0, nh)) + 1e-30)
    sh = band_shape(f0 * np.arange(1, nh + 1), h, NASAL_EDGES)
    jag = analyse_array(x, fs, middle=1.0, f0_hint=f0)[0]
    return {"b2_3k_db": _r(sh[4]), "top_db": _r(_top(band_shape(f0 * np.arange(1, nh + 1), h))),
            "jag_db": _r(jag)}  # fmt: skip


def _t4_job(args) -> dict:
    note, ks_x, fr_x, damp_x = args
    geo = od.main_oboe()
    m = ob.midi_of(note)
    ctl = pinched_ctl(geo, m, ks_x, fr_x, damp_x)
    out = od.simulate(geo, ctl)
    pm = geo.lip_pressure_at(m, MF)
    s0 = pm / (geo.stiffness_at(m) * ks_x)
    row = {"note": note, "ks": ks_x, "fr": fr_x, "damp": damp_x}
    row |= read_run(out, m, geo.breath_at(m, MF), pm, s0, geo.smoothing_at(m, MF))
    if not row.get("silent") and row["words"] == ["note"]:
        i0, i1 = int(T2_WIN[0] * FS), int(T2_WIN[1] * FS)
        x = out["radiated"][i0:i1]
        row |= _nasal(x, FS, measured_f0(x, FS, air.hz(m)))
    return row


def _iowa_nasal(notes) -> dict:
    from varimu.woodwind import reference as rf

    out = {}
    want = {ob.midi_of(n): n for n in notes}
    for dyn in ("mf", "ff"):
        for octave in rf.OBOE.octaves:
            for m, seg in rf.notes(dyn, octave, rf.OBOE).items():
                if m in want:
                    f0 = measured_f0(seg, 44100.0, air.hz(m))
                    out[(want[m], dyn)] = _nasal(seg, 44100.0, f0)
    return out


def t4(a) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = [(n, k, f, d) for n in a.notes for k in T4_KS for f in T4_FR for d in T4_DAMP]
    with Pool(a.workers) as pool:
        rows = pool.map(_t4_job, jobs, chunksize=2)
    iowa = _iowa_nasal(a.notes)
    (OUT / "t4.json").write_text(
        json.dumps(
            {"model": rows, "iowa": {f"{k[0]} {k[1]}": v for k, v in iowa.items()}}, indent=1
        ),
        "utf-8",
    )
    print(
        "per note and pinch: cells that speak as a plain note (of 15), and the three closest to Iowa mf"
    )
    print("(distance: |top - Iowa's| + |2-3 kHz - Iowa's|, radiated; cents; jaggedness)")
    for note in a.notes:
        io, iff = iowa.get((note, "mf")), iowa.get((note, "ff"))
        print(f"== {note}  Iowa mf top {io['top_db']} 2-3k {io['b2_3k_db']} jag {io['jag_db']} | "
              f"ff top {iff['top_db']} 2-3k {iff['b2_3k_db']} jag {iff['jag_db']}")  # fmt: skip
        for ks in T4_KS:
            ok = [r for r in rows if r["note"] == note and r["ks"] == ks and "top_db" in r]
            for r in ok:
                r["_dist"] = abs(r["top_db"] - io["top_db"]) + abs(r["b2_3k_db"] - io["b2_3k_db"])
            best = sorted(ok, key=lambda r: r["_dist"])[:3]
            desc = "; ".join(
                f"fr x{r['fr']} d x{r['damp']}: top {r['top_db']} 2-3k {r['b2_3k_db']} jag {r['jag_db']} "
                f"{r['cents']:+.0f}c L {r['level_db']}"
                for r in best
            )
            print(f"  ks x{ks}: {len(ok):2d}/15 speak  {desc}")


T4_LISTEN = (  # (note, ks, fr, damp, tag): Rust, no engine edit; -20 LUFS each, dry, 1 m abeam
    ("C4", 1.6, 1.0, 1.0, "a_pinched_x1.6"),
    ("C4", 1.6, 0.7, 1.0, "b_pinched_x1.6_resonance_x0.7_48c_flat"),
    ("E5", 1.0, 1.0, 1.0, "a_today"),
    ("E5", 1.6, 0.85, 2.0, "b_pinched_x1.6_resonance_x0.85_damping_x2"),
)


def t4_listen(a) -> None:
    from clarinet_depth import write_wav
    from scipy import signal as sg

    from varimu.woodwind import reference as rf

    lst = OUT / "t4_listen"
    geo = od.main_oboe()
    for note, ks, fr, dmp, tag in T4_LISTEN:
        m = ob.midi_of(note)
        x = od.simulate(geo, pinched_ctl(geo, m, ks, fr, dmp))["radiated"]
        write_wav(lst / f"{note}_{tag}.wav", x[int(0.35 * FS) : int(1.3 * FS)])
    for note in ("C4", "E5"):
        m = ob.midi_of(note)
        octave = next(k for k, v in rf.OBOE.octaves.items() if m in v)
        seg = rf.notes("mf", octave, rf.OBOE).get(m)
        write_wav(lst / f"{note}_z_iowa_mf.wav", sg.resample_poly(seg, 320, 147))
    print(f"wrote {lst}")


# --- the low register: a lower reed resonance with the pinch, the pitch given back by the reed's volume --

T5_NOTES = ("A#3", "B3", "C4", "C#4", "D4", "D#4", "E4", "F4", "G4")
T5_KS = (1.0, 1.3, 1.6)
T5_FR = (0.6, 0.7, 0.8, 1.0)
T5_DAMP = (1.0, 2.0)
T5_VOL = (1.0, 0.75, 0.5)  # x the reed's lumped volume (the one value tuned on pitch)
PITCH_TOL_C = 15.0


def _t5_job(args) -> dict:
    import dataclasses

    note, ks, fr, dmp, vol = args
    geo = od.main_oboe()
    geo = dataclasses.replace(geo, reed_volume_m3=geo.reed_volume_m3 * vol)
    m = ob.midi_of(note)
    out = od.simulate(geo, pinched_ctl(geo, m, ks, fr, dmp))
    pm = geo.lip_pressure_at(m, MF)
    row = {"note": note, "ks": ks, "fr": fr, "damp": dmp, "vol": vol}
    row |= read_run(out, m, geo.breath_at(m, MF), pm, pm / (geo.stiffness_at(m) * ks),
                    geo.smoothing_at(m, MF))  # fmt: skip
    if not row.get("silent") and row["words"] == ["note"]:
        i0, i1 = int(T2_WIN[0] * FS), int(T2_WIN[1] * FS)
        x = out["radiated"][i0:i1]
        row |= _nasal(x, FS, measured_f0(x, FS, air.hz(m)))
    return row


def t5(a) -> None:
    import itertools

    OUT.mkdir(parents=True, exist_ok=True)
    grid = list(itertools.product(T5_KS, T5_FR, T5_DAMP, T5_VOL))
    jobs = [(n, *g) for n in a.notes for g in grid]
    with Pool(a.workers) as pool:
        rows = pool.map(_t5_job, jobs, chunksize=4)
    iowa = _iowa_nasal(a.notes)
    (OUT / "t5.json").write_text(
        json.dumps(
            {"model": rows, "iowa": {f"{k[0]} {k[1]}": v for k, v in iowa.items()}}, indent=1
        ),
        "utf-8",
    )
    today = {
        r["note"]: r
        for r in rows
        if (r["ks"], r["fr"], r["damp"], r["vol"]) == (1.0, 1.0, 1.0, 1.0)
    }

    def ok(r) -> bool:
        t = today[r["note"]]
        return "top_db" in r and "cents" in t and abs(r["cents"] - t["cents"]) <= PITCH_TOL_C

    def dist(r) -> float:
        io = iowa[(r["note"], "mf")]
        return abs(r["top_db"] - io["top_db"]) + abs(r["b2_3k_db"] - io["b2_3k_db"])

    print(f"per note: today, and the best setting within {PITCH_TOL_C:.0f} c of today's pitch "
          "(distance to Iowa mf = |top| + |2-3 kHz| differences, radiated)")  # fmt: skip
    for n in a.notes:
        io = iowa[(n, "mf")]
        t = today[n]
        good = sorted((r for r in rows if r["note"] == n and ok(r)), key=dist)
        tt = f"top {t.get('top_db')} 2-3k {t.get('b2_3k_db')} {t.get('cents', float('nan')):+.0f}c"
        bt = "none"
        if good:
            b = good[0]
            bt = (f"ks x{b['ks']} fr x{b['fr']} d x{b['damp']} v x{b['vol']}: top {b['top_db']} "
                  f"2-3k {b['b2_3k_db']} {b['cents']:+.0f}c L {b['level_db']} (dist {dist(b):.1f})")  # fmt: skip
        print(f"  {n:4s} Iowa mf top {io['top_db']} 2-3k {io['b2_3k_db']} | today {tt} "
              f"(dist {dist(t) if 'top_db' in t else float('nan'):.1f}) | {len(good):2d} ok | best {bt}")  # fmt: skip
    print(
        "one setting for every note: how many notes it plays within tolerance, mean distance (best 8)"
    )
    score = []
    for g in grid:
        rs = [r for r in rows if (r["ks"], r["fr"], r["damp"], r["vol"]) == g]
        good = [r for r in rs if ok(r)]
        score.append((len(good), -np.mean([dist(r) for r in good]) if good else -99, g, good))
    for k, md, g, good in sorted(score, reverse=True)[:8]:
        print(f"  ks x{g[0]} fr x{g[1]} d x{g[2]} v x{g[3]}: {k}/{len(a.notes)} notes, mean dist {-md:.1f}, "
              f"mean top {np.mean([r['top_db'] for r in good]):.1f}, 2-3k {np.mean([r['b2_3k_db'] for r in good]):.1f}")  # fmt: skip
    io_top = np.mean([iowa[(n, "mf")]["top_db"] for n in a.notes])
    io_b = np.mean([iowa[(n, "mf")]["b2_3k_db"] for n in a.notes])
    print(f"  Iowa mf mean top {io_top:.1f}, 2-3k {io_b:.1f}")


def t5_listen(a) -> None:
    """Per note (``a.notes``): today, the t5 setting closest to Iowa mf within PITCH_TOL_C of today's
    pitch, and Iowa mf; -20 LUFS each, dry, 1 m abeam (Rust, no engine edit)."""
    import dataclasses

    from clarinet_depth import write_wav
    from scipy import signal as sg

    from varimu.woodwind import reference as rf

    d = json.loads((OUT / "t5.json").read_text("utf-8"))
    iowa = d["iowa"]
    lst = OUT / "t5_listen"
    base = od.main_oboe()
    for n in a.notes:
        rows = [r for r in d["model"] if r["note"] == n]
        t = next(r for r in rows if (r["ks"], r["fr"], r["damp"], r["vol"]) == (1.0, 1.0, 1.0, 1.0))
        io = iowa[f"{n} mf"]
        good = [r for r in rows if "top_db" in r and abs(r["cents"] - t["cents"]) <= PITCH_TOL_C]
        b = min(
            good,
            key=lambda r: abs(r["top_db"] - io["top_db"]) + abs(r["b2_3k_db"] - io["b2_3k_db"]),
        )
        m = ob.midi_of(n)
        nm = n.replace("#", "s")
        for tag, r in (("a_today", t), ("b_pinched", b)):
            geo = dataclasses.replace(base, reed_volume_m3=base.reed_volume_m3 * r["vol"])
            x = od.simulate(geo, pinched_ctl(geo, m, r["ks"], r["fr"], r["damp"]))["radiated"]
            name = (
                tag
                if tag == "a_today"
                else (f"b_pinched_x{r['ks']}_res_x{r['fr']}_damp_x{r['damp']}_vol_x{r['vol']}")
            )
            write_wav(lst / f"{nm}_{name}.wav", x[int(0.35 * FS) : int(1.3 * FS)])
        octave = next(k for k, v in rf.OBOE.octaves.items() if m in v)
        seg = rf.notes("mf", octave, rf.OBOE).get(m)
        write_wav(lst / f"{nm}_z_iowa_mf.wav", sg.resample_poly(seg, 320, 147))
    print(f"wrote {lst}")


# --- the low register's coupling on a plain cone: the pinched reed against the tube's harmonicity ---

T7_NOTE = "A#3"
T7_VOL = (
    0.0,
    0.33,
    0.66,
    1.0,
    1.33,
)  # (a) x the main oboe's reed volume, the cone's truncation fixed
T7_X0 = (
    0.7,
    0.85,
    1.0,
    1.2,
    1.4,
    1.7,
    2.0,
    2.4,
)  # (b) x the fitted truncation, the reed's volume fixed
T7_KS = (1.0, 1.3, 1.6, 2.0)
T7_FR = (1.0, 0.8)


def _t7_job(args) -> dict:
    import dataclasses

    from varimu.woodwind.depth import double as dd

    knob, val, ks, fr, note = args
    geo = od.main_oboe()
    m = ob.midi_of(note)
    base = cell(geo, m)
    vol = base.volume_m3 * (val if knob == "vol" else 1.0)
    r = dataclasses.replace(base, k_s=base.k_s * ks, f_hz=base.f_hz * fr, volume_m3=vol)
    bore, info = note_cone(geo, m, r, x0_x=val if knob == "x0" else 1.0)
    pk, _f, _z = dd.peaks(bore, r.volume_m3)
    n = int(T2_SECONDS * FS)
    t = np.arange(n) / FS
    p = geo.breath_at(m, MF)
    ramp = np.clip((t - 0.05) / 0.03, 0, 1)
    mouth = p * 0.5 * (1 - np.cos(math.pi * ramp))
    mouth[t > T2_SECONDS - 0.2] = 0.0
    out = dd.run(bore, mouth, r)
    row = {"knob": knob, "val": val, "ks": ks, "fr": fr, "note": note,
           "f2_over_f1": _r(pk[1][0] / pk[0][0], 4), "f3_over_f1": _r(pk[2][0] / pk[0][0], 4),
           "length_m": _r(info["length_m"], 4)}  # fmt: skip
    row |= read_run(out, m, p, r.p_m_pa, r.s0_m2, r.smooth)
    if not row.get("silent") and row["words"] == ["note"]:
        i0, i1 = int(T2_WIN[0] * FS), int(T2_WIN[1] * FS)
        x = out["mouthpiece"][i0:i1]
        nz = _nasal(x, FS, measured_f0(x, FS, air.hz(m)))
        row |= {"src_top_db": _r(_top(row["source_shape"])), "src_2_3k_db": nz["b2_3k_db"]}
    return row


def t7(a) -> None:
    import itertools

    jobs = [("vol", v, k, f, a.note) for v, k, f in itertools.product(T7_VOL, T7_KS, T7_FR)]
    jobs += [("x0", v, k, f, a.note) for v, k, f in itertools.product(T7_X0, T7_KS, T7_FR)]
    with Pool(a.workers) as pool:
        rows = pool.map(_t7_job, jobs, chunksize=2)
    (OUT / f"t7_{a.note.replace('#', 's')}.json").write_text(
        json.dumps({"model": rows}, indent=1), "utf-8"
    )
    print(f"{a.note} on the plain cone (cut to the note), blown at the mf breath from silence: the source at the "
          "staple's top (top = 4-16 kHz share, dB), the regime words")  # fmt: skip
    for knob in ("vol", "x0"):
        print(f"== {'(a) the reed volume x' if knob == 'vol' else '(b) the truncation x'}")
        for val in T7_VOL if knob == "vol" else T7_X0:
            rs = [r for r in rows if r["knob"] == knob and r["val"] == val]
            h = rs[0]["f2_over_f1"]
            cells = []
            for r in rs:
                w = ",".join(r["words"]) if r.get("words") else "silent"
                tone = (
                    f" {r['src_top_db']:.0f}/{r['src_2_3k_db']:.0f} {r['cents']:+.0f}c"
                    if "src_top_db" in r
                    else ""
                )
                cells.append(f"ks{r['ks']}/fr{r['fr']}: {w}{tone}")
            print(
                f"  x{val:<4} f2/f1 {h:.4f} f3/f1 {rs[0]['f3_over_f1']:.4f} | " + " | ".join(cells)
            )


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("t1")
    p.add_argument("--notes", nargs="+", default=list(LOW))
    p.add_argument("--workers", type=int, default=12)
    p.set_defaults(fn=t1)
    p = sub.add_parser("t2")
    p.add_argument("--notes", nargs="+", default=list(T2_NOTES))
    p.add_argument("--workers", type=int, default=12)
    p.set_defaults(fn=t2)
    p = sub.add_parser("t2-listen")
    p.add_argument("--notes", nargs="+", default=["C4", "G4"])
    p.add_argument("--workers", type=int, default=10)
    p.set_defaults(fn=t2_listen)
    p = sub.add_parser("t3")
    p.add_argument("--notes", nargs="+", default=list(T3_NOTES))
    p.add_argument("--variants", nargs="+", default=list(T3_VARIANTS))
    p.add_argument("--dyns", nargs="+", default=["mf"])
    p.add_argument("--tag", default="")
    p.add_argument("--workers", type=int, default=13)
    p.set_defaults(fn=t3)
    p = sub.add_parser("t3-listen")
    p.add_argument("--workers", type=int, default=8)
    p.set_defaults(fn=t3_listen)
    p = sub.add_parser("t4")
    p.add_argument("--notes", nargs="+", default=list(T4_NOTES))
    p.add_argument("--workers", type=int, default=13)
    p.set_defaults(fn=t4)
    p = sub.add_parser("t5")
    p.add_argument("--notes", nargs="+", default=list(T5_NOTES))
    p.add_argument("--workers", type=int, default=13)
    p.set_defaults(fn=t5)
    p = sub.add_parser("t5-listen")
    p.add_argument("--notes", nargs="+", default=["A#3", "C4", "D4", "D#4", "E4"])
    p.set_defaults(fn=t5_listen)
    p = sub.add_parser("t7")
    p.add_argument("--note", default=T7_NOTE)
    p.add_argument("--workers", type=int, default=13)
    p.set_defaults(fn=t7)
    p = sub.add_parser("t4-listen")
    p.set_defaults(fn=t4_listen)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
