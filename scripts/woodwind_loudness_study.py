"""Loudness of the reeds (docs/WOODWIND_PLAN.md "Loudness"): how far the oboe's and the
clarinet's radiated level can move from pp to ff, against the Iowa MIS recordings.

    OPENBLAS_NUM_THREADS=1 uv run --extra listen python scripts/woodwind_loudness_study.py iowa
    OPENBLAS_NUM_THREADS=1 uv run --extra listen python scripts/woodwind_loudness_study.py ramp \
        --inst oboe [--notes D4 G4 C5] [--set pm=0.8 damp=2000 ...] [--tag NAME]

``iowa``: every recorded note's rms level at pp / mf / ff (the middle half of its sounding
part, the file's gain the same for the three dynamics: their peaks differ, none normalized).

``ramp``: a note held while the mouth pressure rises slowly from ``lo`` to ``hi`` and falls
back (``RAMP_S`` each way), the embouchure held: the bifurcation diagram, level against
pressure, on the way up and down. Where it starts (up), where it stops (down), how loud it is
just above its threshold (a direct onset grows from nothing, an inverse one jumps to a
finite level and holds below the onset on the way down) and the span it gives above.

Settings (``--set``), one run per combination:
- both: ``lo`` / ``hi`` the ramp's ends (x the note's mf breath on the oboe; gamma on the
  clarinet), ``damp`` the reed's damping (1/s), ``vel`` the velocity that sets the note's
  embouchure (the oboe; default mf);
- oboe: ``pm`` the lips' beating pressure x the cell's, ``rf`` the reed's resonance x the
  cell's, ``smooth`` the closure's smoothing (x S0), ``cp`` the staple's recovery C_P,
  ``vol`` the reed volume x;
- clarinet: ``h`` the reed's opening x (its stiffness kept, so p_M scales too: the lip's
  force), ``rf`` the reed's resonance (Hz).

Writes reports/woodwind/loudness/<inst>_<tag>.json and .png.
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
import sys
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from varimu.woodwind import air, study  # noqa: E402
from varimu.woodwind import clarinet as cl  # noqa: E402
from varimu.woodwind import double_reed as dr  # noqa: E402
from varimu.woodwind import oboe as ob  # noqa: E402
from varimu.woodwind import oboe_design as od  # noqa: E402
from varimu.woodwind import reference as ref  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "loudness"
ON_S = 0.05
RAMP_S = 2.5  # each way
TAIL_S = 0.2
WIN_S = 0.05
DEFAULT_NOTES = {
    "oboe": ("A#3", "D4", "G4", "C5", "G5", "C6"),
    "clarinet": ("E3", "A3", "C4", "G4", "D5", "A5"),
}
DEFAULTS = {
    "oboe": {"lo": 0.3, "hi": 1.6},
    "clarinet": {"lo": 0.25, "hi": 0.75},
}


# --- the recordings ------------------------------------------------------------------------


def iowa() -> dict:
    out = {}
    for name, kind in (("clarinet", ref.CLARINET), ("oboe", ref.OBOE)):
        lv: dict[int, dict] = {}
        for dyn in ("pp", "mf", "ff"):
            for octave in kind.octaves:
                for m, seg in ref.notes(dyn, octave, kind).items():
                    lv.setdefault(m, {})[dyn] = round(
                        float(20 * np.log10(np.sqrt(np.mean(seg**2)))), 2
                    )
        full = {m: d for m, d in lv.items() if len(d) == 3}
        # Notes whose pp cut failed (a run cut short or another note) read 25-40 dB down.
        good = {m: d for m, d in full.items() if d["ff"] - d["pp"] < 25}
        diffs = {
            k: float(np.median([d[b] - d[a] for d in good.values()]))
            for k, (a, b) in {"mf-pp": ("pp", "mf"), "ff-mf": ("mf", "ff"),
                              "ff-pp": ("pp", "ff")}.items()
        }  # fmt: skip
        out[name] = {"notes": {study.name(m): d for m, d in sorted(full.items())},
                     "median_db": diffs, "left_out": sorted(set(full) - set(good))}  # fmt: skip
        print(name, {k: round(v, 1) for k, v in diffs.items()}, "left out", out[name]["left_out"])
    return out


# --- a ramp --------------------------------------------------------------------------------


def ramp_curve(n: int, lo: float, hi: float) -> np.ndarray:
    """lo -> hi -> lo, linear, over the held part (ON_S .. ON_S + 2 RAMP_S)."""
    fs = air.FS_SIM
    t = np.arange(n) / fs
    up = np.clip((t - ON_S) / RAMP_S, 0, 1)
    down = np.clip((t - ON_S - RAMP_S) / RAMP_S, 0, 1)
    return lo + (hi - lo) * (up - down)


def run_oboe(name: str, s: dict) -> dict:
    """``var`` breath: the mouth pressure ramps (x the note's mf breath), the lips held;
    ``var`` pm: the lips' beating pressure ramps (x the cell's) at the breath ``k`` x mf,
    the note tongued with the instrument's attack at the ramp's first value."""
    geo = od.main_oboe()
    midi = ob.midi_of(name)
    seconds = ON_S + 2 * RAMP_S + TAIL_S
    vel = s.get("vel", od.MF_VEL)
    ev = [dr.Event(ON_S, midi, True, vel), dr.Event(seconds, midi, False)]
    ctl = od.perform(geo, ev, seconds + 0.05, ideal=True)
    base = ob.breath_pa(midi, od.MF_VEL)
    r = ramp_curve(ctl.mouth_pa.size, s["lo"], s["hi"])
    pre = np.arange(r.size) < int(ON_S * air.FS_SIM)
    if s.get("var", "breath") == "breath":
        changes = {"mouth_pa": np.where(pre, ctl.mouth_pa, base * r)}
        lips = np.full(r.size, s.get("pm", 1.0))
        unit = "x mf breath"
    else:
        steady = ob.breath_pa(midi, vel)
        changes = {"mouth_pa": ctl.mouth_pa * (base * s.get("k", 1.0) / steady)}
        lips = r * s.get("pm", 1.0)
        unit = "x the cell's beating pressure"
    changes["p_m_pa"] = ctl.p_m_pa * lips
    if "rf" in s:
        changes["reed_hz"] = ctl.reed_hz * s["rf"]
    if "damp" in s:
        changes["damping_s"] = np.full(r.size, s["damp"])
    if "smooth" in s:
        changes["smooth_s"] = np.full(r.size, s["smooth"])
    ctl = replace(ctl, **changes)
    keep = dr.C_P
    if "cp" in s:
        dr.C_P = s["cp"]
    g = geo if "vol" not in s else replace(geo, reed_volume_m3=geo.reed_volume_m3 * s["vol"])
    try:
        out = od.simulate(g, ctl)
    finally:
        dr.C_P = keep
    return measure(out, midi, r, unit)


def run_clarinet(name: str, s: dict) -> dict:
    geo = cl.tune(verbose=False)
    midi = _concert(name)
    seconds = ON_S + 2 * RAMP_S + TAIL_S
    ev = [air.Event(ON_S, midi, True, 0.5), air.Event(seconds, midi, False)]
    ctl = cl.perform(ev, seconds + 0.05, ideal=True, law="linear")
    k = ramp_curve(ctl.mouth_pa.size, s["lo"], s["hi"])
    # the clarinet's own reed (clarinet.air_reed sets it on air for its runs)
    keep = cl.REED_H0_M, cl.REED_P_M_PA, cl.REED_DAMPING_S, cl.REED_F_HZ
    h = s.get("h", 1.0)
    pm = keep[1] * h
    mouth = np.where(np.arange(k.size) < int(ON_S * air.FS_SIM), ctl.mouth_pa * h, pm * k)
    ctl = replace(ctl, mouth_pa=mouth)
    cl.REED_H0_M, cl.REED_P_M_PA = keep[0] * h, pm
    cl.REED_DAMPING_S = s.get("damp", keep[2])
    cl.REED_F_HZ = s.get("rf", keep[3])
    try:
        out = cl.simulate(geo, ctl)
    finally:
        cl.REED_H0_M, cl.REED_P_M_PA, cl.REED_DAMPING_S, cl.REED_F_HZ = keep
    return measure(out, midi, k, "gamma")


def _concert(name: str) -> int:
    """A concert note name -> MIDI (C4 = 60)."""
    letters = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
    sharp = 1 if "#" in name else 0
    return 12 * (int(name[-1]) + 1) + letters[name[0]] + sharp


def measure(out: dict, midi: int, k: np.ndarray, unit: str) -> dict:
    fs = air.FS_SIM
    mp, rad = out["mouthpiece"], out["radiated"]
    f_ref = air.hz(midi)
    rows = []
    t = ON_S + 0.05
    while t + WIN_S <= ON_S + 2 * RAMP_S:
        i0, i1 = int(t * fs), int((t + WIN_S) * fs)
        seg = mp[i0:i1]
        ac = float(np.sqrt(np.mean((seg - seg.mean()) ** 2)))
        level = float(20 * np.log10(max(np.sqrt(np.mean(rad[i0:i1] ** 2)), 1e-9) / 2e-5))
        row = {
            "t_s": round(t, 3),
            "up": bool(t + WIN_S / 2 < ON_S + RAMP_S),
            "k": round(float(k[(i0 + i1) // 2]), 4),
            "spl_db": round(level, 2),
            "ac_pa": round(ac, 1),
        }
        if ac < 100.0 or not np.isfinite(level):
            row["result"] = "silent"
        else:
            f = air.pitch_hz(seg, fs, f_ref)
            c = 1200 * math.log2(f / f_ref) if np.isfinite(f) and f > 0 else float("nan")
            row["cents"] = round(c, 1) if np.isfinite(c) else None
            row["result"] = "ok" if np.isfinite(c) and abs(c) < 60 else "wrong pitch"
        rows.append(row)
        t += WIN_S
    return {"midi": midi, "unit": unit, "windows": rows} | summarize(rows)


def summarize(rows: list[dict]) -> dict:
    up = [r for r in rows if r["up"]]
    down = [r for r in rows if not r["up"]]
    ok_up = [r for r in up if r["result"] == "ok"]
    ok_down = [r for r in down if r["result"] == "ok"]
    res: dict = {}
    if ok_up:
        res["onset_k"] = ok_up[0]["k"]
        res["onset_spl_db"] = ok_up[0]["spl_db"]
        res["max_spl_db"] = max(r["spl_db"] for r in ok_up + ok_down)
    if ok_down:
        last = ok_down[-1]
        res["offset_k"] = last["k"]
        res["offset_spl_db"] = last["spl_db"]
        res["min_spl_db"] = min(r["spl_db"] for r in ok_down)
    if ok_up and ok_down:
        res["span_db"] = round(res["max_spl_db"] - res["min_spl_db"], 1)
        res["hysteresis_k"] = round(res["onset_k"] - res["offset_k"], 3)
    return res


# --- steady notes --------------------------------------------------------------------------

STEADY_S = 1.1  # a tongued note held this long; measured over 0.45 s .. the end


def steady(args) -> dict:
    """One tongued note at a fixed breath: ``k`` x the mf breath (the oboe, its embouchure at
    velocity ``vel``) or gamma ``k`` (the clarinet). Speaks? Its level and pitch."""
    inst, name, k, vel, extra = args
    fs = air.FS_SIM
    if inst == "oboe":  # extra: ks (the reed's area stiffness x: the lips' support, the
        # beating pressure kept, so the opening S0 = p_M / k_s shrinks), pm, damp, smooth, rf
        geo = od.main_oboe()
        midi = ob.midi_of(name)
        ev = [dr.Event(0.02, midi, True, vel), dr.Event(STEADY_S, midi, False)]
        ctl = od.perform(geo, ev, STEADY_S + 0.05, ideal=True)
        mf_breath = ob.breath_pa(midi, od.MF_VEL)
        scale = k if extra.get("rel") else k * mf_breath / ob.breath_pa(midi, vel)
        ch = {"mouth_pa": ctl.mouth_pa * scale, "p_m_pa": ctl.p_m_pa * extra.get("pm", 1.0)}
        if "damp" in extra:
            ch["damping_s"] = np.full(ctl.mouth_pa.size, extra["damp"])
        if "smooth" in extra:
            ch["smooth_s"] = np.full(ctl.mouth_pa.size, extra["smooth"])
        if "rf" in extra:
            ch["reed_hz"] = ctl.reed_hz * extra["rf"]
        keep = dr.K_S_PA_M2
        dr.K_S_PA_M2 = keep * extra.get("ks", 1.0)
        try:
            out = od.simulate(geo, replace(ctl, **ch))
        finally:
            dr.K_S_PA_M2 = keep
    else:  # vel: the reed's opening x (the lip's force, its stiffness kept)
        if extra.get("clarinet"):  # a clarinet_depth.CLARINETS variant (module state per worker)
            import clarinet_depth

            clarinet_depth.use_clarinet(extra["clarinet"])
        geo = cl.tune(verbose=False)
        midi = _concert(name)
        ev = [air.Event(0.02, midi, True, 0.5), air.Event(STEADY_S, midi, False)]
        # the law the scale below assumes (clarinet.perform's default is the players' since
        # 2026-12-03); the clarinet's own reed (clarinet.air_reed sets it on air for its runs)
        ctl = cl.perform(ev, STEADY_S + 0.05, ideal=True, law="linear")
        lo, hi = air.BREATH_GAMMA
        keep = cl.REED_H0_M, cl.REED_P_M_PA
        cl.REED_H0_M, cl.REED_P_M_PA = keep[0] * vel, keep[1] * vel
        try:
            scale = vel * k / (lo + 0.5 * (hi - lo))
            out = cl.simulate(geo, replace(ctl, mouth_pa=ctl.mouth_pa * scale))
        finally:
            cl.REED_H0_M, cl.REED_P_M_PA = keep
    i0, i1 = int(0.45 * fs), int((STEADY_S - 0.02) * fs)
    rad = out["radiated"][i0:i1]
    spl = float(20 * np.log10(max(np.sqrt(np.mean(rad**2)), 1e-9) / 2e-5))
    f = ob.sounding({"mouthpiece": out["mouthpiece"]}, midi, 0.45, STEADY_S - 0.02, 50.0)
    row = {"inst": inst, "note": name, "k": k, "vel": vel, "spl_db": round(spl, 2)} | extra
    row["ok"] = bool(np.isfinite(f))
    if row["ok"]:
        row["cents"] = round(1200 * math.log2(f / air.hz(midi)), 1)
        t = ref.tone(rad, fs, f)
        row["centroid_h"] = round(t.centroid_h, 2)
    if (
        inst == "clarinet"
    ):  # the whole-note audit: a note barely holding on is in tune but not clean
        from varimu.woodwind import audit

        a = audit.audit(out["radiated"], fs, [(midi, 0.02, STEADY_S)])[0]
        row["faults"] = audit.faults(a)
        row["clean"] = row["ok"] and not row["faults"]
    return row


def kicked(args) -> dict:
    """The oboe's soft attack: the breath builds to ``k0`` (x mf) behind the tongue, holds
    ``hold_s`` past the tongue's release, then falls to ``k`` over ``fall_s`` (raised cosine).
    Speaks? The sustained level, and the onset's bump (the 10 ms envelope's peak in the first
    0.3 s over the sustain) as on the Iowa notes."""
    name, k, k0, hold_s, fall_s = args
    fs = air.FS_SIM
    geo = od.main_oboe()
    midi = ob.midi_of(name)
    t_on = 0.02
    ev = [dr.Event(t_on, midi, True, 0.0), dr.Event(STEADY_S, midi, False)]
    ctl = od.perform(geo, ev, STEADY_S + 0.05, ideal=True)
    base = ob.breath_pa(midi, od.MF_VEL)
    t = np.arange(ctl.mouth_pa.size) / fs
    t1 = t_on + dr.TONGUE_DELAY_S + hold_s
    build = np.clip((t - t_on) / dr.BREATH_ON_S, 0, 1)
    w = np.clip((t - t1) / max(fall_s, 1e-6), 0, 1)
    shape = k0 + (k - k0) * 0.5 * (1 - np.cos(math.pi * w))
    off = t >= STEADY_S
    mouth = np.where(off, ctl.mouth_pa, base * build * shape)
    out = od.simulate(geo, replace(ctl, mouth_pa=mouth))
    rad = out["radiated"]
    hop = int(0.005 * fs)
    env = np.sqrt(np.convolve(rad * rad, np.ones(2 * hop) / (2 * hop), "same"))[::hop]
    db = 20 * np.log10(np.maximum(env, 1e-9) / 2e-5)
    i_on = int(t_on / 0.005)
    sus = float(np.median(db[int(0.6 / 0.005) : int((STEADY_S - 0.02) / 0.005)]))
    head = db[i_on : i_on + 60]
    f = ob.sounding({"mouthpiece": out["mouthpiece"]}, midi, 0.45, STEADY_S - 0.02, 50.0)
    rise = int(np.argmax(head > sus - 3) - np.argmax(head > sus - 20)) * 5
    return {"note": name, "k": k, "k0": k0, "hold_s": hold_s, "fall_s": fall_s,
            "ok": bool(np.isfinite(f)), "spl_db": round(sus, 1),
            "bump_db": round(float(head.max() - sus), 1), "rise_ms": rise}  # fmt: skip


# 0.36 .. 0.60 by 0.01, then to 1.25 by 0.05 (since 2026-12-03: the players' pressures reach
# ~1.2 x p_M)
CLARINET_GRID = tuple(round(0.36 + 0.01 * i, 2) for i in range(25)) + tuple(
    round(0.65 + 0.05 * i, 2) for i in range(13)
)


def write_clarinet_table(workers: int, variant: str = "") -> None:
    """Every clarinet note tongued at each gamma of CLARINET_GRID: where it speaks (in tune
    within 50 c, periodic) and its steady level -> config/woodwind/clarinet_loudness.json
    (read by ``varimu.woodwind.loudness``)."""
    names = [study.name(m) for m in cl.NOTES if cl.fingering(m) is not None]
    if variant:
        import clarinet_depth

        clarinet_depth.use_clarinet(variant)
        cl.tune(verbose=False)
    extra = {"clarinet": variant} if variant else {}
    jobs = [("clarinet", n, g, 1.0, extra) for n in names for g in CLARINET_GRID]
    with Pool(min(workers, len(jobs))) as p:
        rows = p.map(steady, jobs)
    notes = {}
    for n in names:
        rs = sorted((r for r in rows if r["note"] == n), key=lambda r: r["k"])
        ok = [r["ok"] and r.get("clean", True) for r in rs]
        # From the lowest gamma above which every grid point speaks, cleanly by the whole-note audit
        # (since 2026-12-03: at Dalmont's embouchure a note in tune at its threshold was aperiodic).
        first = next((i for i in range(len(rs)) if all(ok[i:])), None)
        if first is None:
            continue
        keep = rs[first:]
        notes[str(_concert(n))] = {
            "name": n,
            "gamma": [r["k"] for r in keep],
            "level_db": [r["spl_db"] for r in keep],
            "cents": [r["cents"] for r in keep],
        }
        print(n, keep[0]["k"], [round(r["spl_db"], 1) for r in keep])
    out = {
        "source": "design: measured on the model (scripts/woodwind_loudness_study.py table): "
        "each note tongued from silence at a fixed gamma (x p_M), 1.1 s, its radiated rms "
        "0.45 s .. the end; a note's grid starts where it speaks, in tune and with no fault of "
        "the whole-note audit (varimu/woodwind/audit.py), at every gamma above",
        "reed": [cl.REED_F_HZ, cl.REED_DAMPING_S],
        "grid": list(CLARINET_GRID),
        "notes": notes,
    }
    path = ROOT / "config" / "woodwind" / cl.loudness_table_name()  # one per reed
    path.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("wrote", path)


OBOE_PP_DB = -10.8  # the Iowa oboe's pp re mf, median (``iowa``)
OBOE_PP_CENTS = 20.0  # a soft embouchure's pitch, at most this far from the note
# Notes this pick leaves alone: the low register got new cells the same day (docs/WOODWIND_PLAN.md
# "The low register's warble") and its soft entries were searched again on them with the attack's
# settling required; this script's data is from the old cells.
OBOE_SOFT_SKIP = ("A#3", "B3", "C4", "C#4", "D4", "D#4", "E4", "F4", "F#4", "G4")


def pick_oboe_soft(tag: str) -> None:
    """The soft embouchure per note from ``steady --vel 0 --set rel=1 ...`` (``--tag``'s
    JSON) and the notes' mf levels (``oboe_steady_mf_ref.json``): of the settings that speak
    within OBOE_PP_CENTS, the one nearest OBOE_PP_DB under mf from above (else the quietest),
    if it is at least 1 dB under the stock pp; written as config/woodwind/oboe.json's
    ``soft`` block (read by ``oboe_design.main_oboe``)."""
    geo = od.main_oboe()
    mf = {r["note"]: r for r in json.loads((OUT / "oboe_steady_mf_ref.json").read_text())}
    rows = json.loads((OUT / f"oboe_steady_{tag}.json").read_text())
    old = json.loads(od.MAIN_CONFIG.read_text()).get("soft", {})
    kept = {k: {n: v for n, v in old.get(k, {}).items() if n in OBOE_SOFT_SKIP}
            for k in ("slots", "lips", "breath", "measured")}  # fmt: skip
    slots, lips, breath, report = (kept["slots"], kept["lips"], kept["breath"], kept["measured"])
    for n, r0 in mf.items():
        rs = [r for r in rows if r["note"] == n]
        stock = next((r for r in rs if r["k"] == 1.0 and r.get("damp") == 6000.0
                      and r.get("pm", 1.0) == 1.0), None)  # fmt: skip
        ok = [r for r in rs if r["ok"] and abs(r["cents"]) <= OBOE_PP_CENTS]
        if not r0["ok"] or not ok:
            continue
        target = r0["spl_db"] + OBOE_PP_DB
        above = [r for r in ok if r["spl_db"] >= target - 0.5]
        best = min(above or ok, key=lambda r: r["spl_db"])
        ref_db = stock["spl_db"] if stock and stock["ok"] else r0["spl_db"]
        if best["spl_db"] > ref_db - 1.0 or n in OBOE_SOFT_SKIP:
            continue
        m = ob.midi_of(n)
        slots[n] = [geo.embouchure_at(m, 0.0), round(geo.lip_pressure_at(m, 0.0) * best["pm"], 1)]
        lips[n] = [best["damp"], best["smooth"]]
        breath[n] = best["k"]
        report[n] = {"under_mf_db": round(r0["spl_db"] - best["spl_db"], 1),
                     "cents": best["cents"]}  # fmt: skip
        print(n, slots[n], lips[n], breath[n], report[n])
    d = json.loads(od.MAIN_CONFIG.read_text())
    d["soft"] = {
        "slots": slots,
        "lips": lips,
        "breath": breath,
        "measured": report,
        "source": "design: the soft embouchure search (scripts/woodwind_loudness_study.py "
        "steady --vel 0 --set rel=1 damp=.. smooth=1.0 pm=.. then oboe-soft, 2026-12-01): per "
        "note tongued at Ob1's pp breath x 0.7-1.0, the lips' damping and beating pressure "
        f"varied; the setting nearest {OBOE_PP_DB} dB under the note's mf (the Iowa oboe's "
        f"median) that speaks within {OBOE_PP_CENTS:.0f} c, if 1 dB under the stock pp",
    }
    od.MAIN_CONFIG.write_text(json.dumps(d, indent=1), encoding="utf-8")
    print(len(slots), "notes; median under mf",
          float(np.median([r["under_mf_db"] for r in report.values()])))  # fmt: skip


def job(args) -> dict:
    inst, name, s = args
    r = run_oboe(name, s) if inst == "oboe" else run_clarinet(name, s)
    return {"inst": inst, "note": name, "set": s} | r


def plot(results: list[dict], path: Path) -> None:
    plt = study._plt()
    notes = list(dict.fromkeys(r["note"] for r in results))
    sets = list(dict.fromkeys(json.dumps(r["set"], sort_keys=True) for r in results))
    fig, axes = plt.subplots(1, len(notes), figsize=(3.6 * len(notes), 4), squeeze=False)
    for ax, note in zip(axes[0], notes, strict=True):
        for j, sj in enumerate(sets):
            for r in results:
                if r["note"] != note or json.dumps(r["set"], sort_keys=True) != sj:
                    continue
                for up, ls in ((True, "-"), (False, "--")):
                    w = [x for x in r["windows"] if x["up"] == up]
                    spl = [x["spl_db"] if x["result"] == "ok" else np.nan for x in w]
                    ax.plot([x["k"] for x in w], spl, ls, color=f"C{j}",
                            label=sj if up and note == notes[0] else None)  # fmt: skip
        ax.set_title(note)
        ax.set_xlabel(results[0]["unit"])
        ax.grid(alpha=0.3)
    axes[0][0].set_ylabel("SPL at 1 m (dB), solid up, dashed down")
    fig.legend(loc="lower center", fontsize=7, ncol=3)
    fig.tight_layout(rect=(0, 0.12, 1, 1))
    fig.savefig(path, dpi=110)


def parse_sets(items: list[str]) -> list[dict]:
    axes = []
    for it in items:
        k, v = it.split("=")
        axes.append([(k, float(x)) for x in v.split(",")])
    return [dict(c) for c in itertools.product(*axes)] if axes else [{}]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=("iowa", "ramp", "steady", "kick", "table", "oboe-soft"))
    ap.add_argument("--k0", nargs="*", type=float, default=[1.0])
    ap.add_argument("--hold", nargs="*", type=float, default=[0.0])
    ap.add_argument("--fall", nargs="*", type=float, default=[0.05])
    ap.add_argument("--k", nargs="*", type=float, help="steady: breaths (x mf, or gamma)")
    ap.add_argument("--vel", nargs="*", type=float, default=[2 / 3],
                    help="steady: the oboe's cells' velocity (the clarinet: H0 x)")  # fmt: skip
    ap.add_argument("--inst", choices=("oboe", "clarinet"), default="oboe")
    ap.add_argument("--notes", nargs="*")
    ap.add_argument("--set", nargs="*", default=[])
    ap.add_argument("--tag", default="stock")
    ap.add_argument("--var", default="breath", help="what ramps: breath, or pm (the oboe's lips)")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--clarinet", default="", help="table: a clarinet_depth.CLARINETS variant")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if a.what == "iowa":
        (OUT / "iowa.json").write_text(json.dumps(iowa(), indent=1), encoding="utf-8")
        return
    if a.inst == "clarinet":
        cl.tune()
    if a.what == "oboe-soft":
        pick_oboe_soft(a.tag)
        return
    if a.what == "table":
        write_clarinet_table(a.workers, a.clarinet)
        return
    if a.what == "kick":
        jobs = [(n, k, k0, h, f) for n in (a.notes or DEFAULT_NOTES["oboe"]) for k in a.k
                for k0 in a.k0 for h in a.hold for f in a.fall]  # fmt: skip
        with Pool(min(a.workers, len(jobs))) as p:
            rows = p.map(kicked, jobs)
        for r in rows:
            print(r)
        (OUT / f"oboe_kick_{a.tag}.json").write_text(json.dumps(rows, indent=0), encoding="utf-8")
        return
    if a.what == "steady":
        jobs = [(a.inst, n, k, v, x) for n in (a.notes or DEFAULT_NOTES[a.inst])
                for k in a.k for v in a.vel for x in parse_sets(a.set)]  # fmt: skip
        with Pool(min(a.workers, len(jobs))) as p:
            rows = p.map(steady, jobs)
        for r in rows:
            print(r)
        path = OUT / f"{a.inst}_steady_{a.tag}.json"
        path.write_text(json.dumps(rows, indent=0), encoding="utf-8")
        return
    sets = [DEFAULTS[a.inst] | {"var": a.var} | s for s in parse_sets(a.set)]
    jobs = [(a.inst, n, s) for s in sets for n in (a.notes or DEFAULT_NOTES[a.inst])]
    with Pool(min(a.workers, len(jobs))) as p:
        results = p.map(job, jobs)
    for r in results:
        brief = {k: r.get(k) for k in ("onset_k", "onset_spl_db", "offset_k", "offset_spl_db",
                                       "max_spl_db", "span_db", "hysteresis_k")}  # fmt: skip
        print(r["note"], r["set"], brief)
    stem = f"{a.inst}_{a.tag}"
    (OUT / f"{stem}.json").write_text(json.dumps(results), encoding="utf-8")
    plot(results, OUT / f"{stem}.png")


if __name__ == "__main__":
    main()
