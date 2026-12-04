# ruff: noqa: E501  (the tables' prints)
"""The oboe's source, the later probes (docs/OBOE_SOURCE_HANDOFF.md; docs/OBOE_DEPTH_PLAN.md "The source", "Why the low
end stays bright", "The player's airway, tried", "The low register's coupling and colour"). Built on
``scripts/oboe_source.py``'s helpers; nothing in the engine changes (the Python reference is patched in a namespace, or the
Rust loop runs the existing controls).

    uv run --extra fast --extra listen python scripts/oboe_source_probes.py NAME
        -> reports/woodwind/oboe_source/<the NAME's json>

- ``losses``: the bore's wall loss x1 / 1.5 / 2 / 3 on A#3, C4, E4, G4, E5 (the reference patched);
- ``tract``: the clarinet's vocal tract (Fritz & Wolfe 2005) in series with the double reed, three of Story's shapes, today's
  and the pinched embouchure -> ``t6_tract.json``;
- ``strasser-tube``: the main oboe's embouchures on the measured Strasser's tube, pinched x1-2 -> ``t8_strasser_tube.json``;
- ``cone-resonance``: A#3 on the plain cone (harmonic, stretched), the reed's resonance 1.4-3.2 kHz, damping, pinch ->
  ``t9_cone_reed_resonance.json``;
- ``staircase``: A#3 on three cones, the breath up and down slowly, six reeds: is there a non-beating register? ->
  ``t10_staircase.json``;
- ``cone-smoothing``: the closure's rounding 0.1-3 x S0 on the A#3 / E4 cones -> ``t11_cone_smoothing.json``;
- ``philharmonia``: the Philharmonia oboe's low notes (a second player) beside Iowa's, top and 2-3 kHz shares.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import math
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import oboe_source as s  # noqa: E402

from varimu.woodwind import air  # noqa: E402
from varimu.woodwind import double_reed as dr  # noqa: E402
from varimu.woodwind import oboe as ob  # noqa: E402
from varimu.woodwind import oboe_design as od  # noqa: E402

FS = s.FS


def _cone_mouth(geo, m: int) -> np.ndarray:
    """The mf breath from silence over a 30 ms raised cosine, off 0.2 s before the end."""
    n = int(s.T2_SECONDS * FS)
    t = np.arange(n) / FS
    p = geo.breath_at(m, s.MF)
    mouth = p * 0.5 * (1 - np.cos(math.pi * np.clip((t - 0.05) / 0.03, 0, 1)))
    mouth[t > s.T2_SECONDS - 0.2] = 0.0
    return mouth


# --- losses -----------------------------------------------------------------------------------------------------------


def _losses_job(args):
    note, lx = args
    geo = od.main_oboe()
    m = ob.midi_of(note)
    p = geo.breath_at(m, s.MF)
    ev = [air.Event(0.05, m, True, s.MF), air.Event(s.T2_SECONDS - 0.2, m, False)]
    ctl = od.perform(geo, ev, s.T2_SECONDS, seed=1)
    ns = dict(vars(dr)) | s.PROBE_DEFAULTS
    if geo.smooth_s is not None:
        ns["SMOOTH_S"] = geo.smooth_s
    a0, ak = air.loss_terms()
    ns["loss_terms"] = lambda: (a0 * lx, ak * lx)
    exec(compile(s.probe_simulate(), "<probe simulate>", "exec"), ns)
    out = ns["simulate"](geo.bore(), ctl, geo.reed())
    pm = geo.lip_pressure_at(m, s.MF)
    row = {"note": note, "lx": lx}
    row |= s.read_run(out, m, p, pm, pm / geo.stiffness_at(m), geo.smoothing_at(m, s.MF))
    if not row.get("silent") and row["words"] == ["note"]:
        i0, i1 = int(s.T2_WIN[0] * FS), int(s.T2_WIN[1] * FS)
        x = out["radiated"][i0:i1]
        row |= s._nasal(x, FS, s.measured_f0(x, FS, air.hz(m)))
    return row


def losses(a) -> None:
    notes = ("A#3", "C4", "E4", "G4", "E5")
    with Pool(a.workers) as pool:
        rows = pool.map(_losses_job, [(n, lx) for n in notes for lx in (1.0, 1.5, 2.0, 3.0)])
    (s.OUT / "losses.json").write_text(json.dumps({"model": rows}, indent=1), "utf-8")
    iowa = s._iowa_nasal(notes)
    for r in rows:
        io = iowa[(r["note"], "mf")]
        if "top_db" not in r:
            print(r["note"], r["lx"], "not a plain note", r["words"])
            continue
        print(
            f"{r['note']:4s} wall loss x{r['lx']}: top {r['top_db']:6.1f} 2-3k {r['b2_3k_db']:6.1f} {r['cents']:+5.0f}c L {r['level_db']}  (Iowa mf {io['top_db']} / {io['b2_3k_db']})"
        )


# --- the vocal tract --------------------------------------------------------------------------------------------------

TRACT_PINCH = {
    "A#3": (1.6, 0.8, 1.0),
    "C4": (1.6, 0.8, 1.0),
    "E4": (1.6, 0.7, 2.0),
    "G4": None,
    "E5": (1.6, 0.85, 2.0),
}


def _tract_job(args):
    from varimu.woodwind import tract as tr

    note, vowel, pinched = args
    t = None if vowel == "none" else tr.from_story(vowel)
    fn = None
    ks = 1.0
    if pinched:
        ks, fr, dm = TRACT_PINCH[note]

        def fn(geo, m):
            return s.pinched_ctl(geo, m, ks, fr, dm)

    r = s.run_probe_variant(note, s.MF, {}, tract=t, ctl_fn=fn)
    geo, m, out = r["geo"], r["midi"], r["out"]
    pm = geo.lip_pressure_at(m, s.MF)
    row = {"note": note, "vowel": vowel, "pinched": pinched}
    row |= s.read_run(
        out, m, r["p"], pm, pm / (geo.stiffness_at(m) * ks), geo.smoothing_at(m, s.MF)
    )
    if not row.get("silent") and row["words"] == ["note"]:
        i0, i1 = int(s.T2_WIN[0] * FS), int(s.T2_WIN[1] * FS)
        x = out["radiated"][i0:i1]
        row |= s._nasal(x, FS, s.measured_f0(x, FS, air.hz(m)))
    return row


def tract(a) -> None:
    jobs = [(n, v, pn) for n in TRACT_PINCH for v in ("none", "ɔ", "ə", "i") for pn in (False, True)
            if not (pn and TRACT_PINCH[n] is None)]  # fmt: skip
    with Pool(a.workers) as pool:
        rows = pool.map(_tract_job, jobs)
    iowa = s._iowa_nasal(list(TRACT_PINCH))
    (s.OUT / "t6_tract.json").write_text(
        json.dumps({"model": rows}, indent=1, ensure_ascii=False), "utf-8"
    )
    for r in rows:
        io = iowa[(r["note"], "mf")]
        tag = f"{r['note']:4s} {'pinched' if r['pinched'] else 'today  '} tract {r['vowel']:4s}"
        if "top_db" not in r:
            print(tag, "not a plain note:", r.get("words"))
            continue
        print(
            f"{tag} top {r['top_db']:6.1f} 2-3k {r['b2_3k_db']:6.1f} {r['cents']:+5.0f}c L {r['level_db']}  (Iowa mf {io['top_db']} / {io['b2_3k_db']})"
        )


# --- the measured Strasser's tube -------------------------------------------------------------------------------------

STRASSER_NOTES = ("A#3", "B3", "C4", "C#4", "D4", "E4", "G4")


def strasser_tube_geo():
    g = od.main_oboe()
    st = od.strasser()
    return dataclasses.replace(g, profile_x_m=st.profile_x_m, profile_r_m=st.profile_r_m,
                               hole_x_m=st.hole_x_m, hole_b_m=st.hole_b_m)  # fmt: skip


def _strasser_job(args):
    kind, note, ks, fr = args
    geo = od.main_oboe() if kind == "main" else strasser_tube_geo()
    m = ob.midi_of(note)
    out = od.simulate(geo, s.pinched_ctl(geo, m, ks, fr, 1.0))
    pm = geo.lip_pressure_at(m, s.MF)
    row = {"tube": kind, "note": note, "ks": ks, "fr": fr}
    row |= s.read_run(out, m, geo.breath_at(m, s.MF), pm, pm / (geo.stiffness_at(m) * ks),
                      geo.smoothing_at(m, s.MF))  # fmt: skip
    if not row.get("silent") and row["words"] == ["note"]:
        i0, i1 = int(s.T2_WIN[0] * FS), int(s.T2_WIN[1] * FS)
        x = out["radiated"][i0:i1]
        row |= s._nasal(x, FS, s.measured_f0(x, FS, air.hz(m)))
    return row


def strasser_tube(a) -> None:
    jobs = [(k, n, ks, fr) for k in ("main", "strasser") for n in STRASSER_NOTES for ks in (1.0, 1.3, 1.6, 2.0)
            for fr in (1.0, 0.8)]  # fmt: skip
    with Pool(a.workers) as pool:
        rows = pool.map(_strasser_job, jobs, chunksize=2)
    (s.OUT / "t8_strasser_tube.json").write_text(json.dumps({"model": rows}, indent=1), "utf-8")
    iowa = s._iowa_nasal(list(STRASSER_NOTES))
    for n in STRASSER_NOTES:
        io = iowa[(n, "mf")]
        print(f"== {n}  Iowa mf radiated top {io['top_db']} 2-3k {io['b2_3k_db']}")
        for k in ("main", "strasser"):
            cells = []
            for r in rows:
                if r["tube"] != k or r["note"] != n:
                    continue
                if "top_db" in r:
                    cells.append(
                        f"x{r['ks']}/{r['fr']}: {r['top_db']:.0f}/{r['b2_3k_db']:.0f} {r['cents']:+.0f}c"
                    )
                else:
                    cells.append(f"x{r['ks']}/{r['fr']}: {','.join(r.get('words') or ['silent'])}")
            print(f"  {k:8s} " + " | ".join(cells))


# --- A#3 on the plain cone: the reed's resonance ----------------------------------------------------------------------


def _cone_resonance_job(args):
    from varimu.woodwind.depth import double as dd

    x0_x, f_hz, dmp, ks = args
    geo = od.main_oboe()
    m = ob.midi_of("A#3")
    base = s.cell(geo, m)
    r = dataclasses.replace(base, k_s=base.k_s * ks, f_hz=f_hz, damping_s=base.damping_s * dmp)
    bore, _i = s.note_cone(geo, m, r, x0_x=x0_x)
    pk, _f, _z = dd.peaks(bore, r.volume_m3)
    out = dd.run(bore, _cone_mouth(geo, m), r)
    row = {
        "x0_x": x0_x,
        "f_hz": f_hz,
        "damp": dmp,
        "ks": ks,
        "f2_f1": round(pk[1][0] / pk[0][0], 4),
    }
    row |= s.read_run(out, m, geo.breath_at(m, s.MF), r.p_m_pa, r.s0_m2, r.smooth)
    if not row.get("silent") and row["words"] == ["note"]:
        row["src"] = [round(v, 1) for v in row["source_shape"][2:]]
    return row


def cone_resonance(a) -> None:
    jobs = [(x0, f, d, k) for x0 in (1.0, 1.2) for f in (1397.0, 2000.0, 2500.0, 3000.0, 3200.0)
            for d in (1.0, 2.0, 4.0) for k in (1.0, 2.0)]  # fmt: skip
    with Pool(a.workers) as pool:
        rows = pool.map(_cone_resonance_job, jobs, chunksize=2)
    (s.OUT / "t9_cone_reed_resonance.json").write_text(
        json.dumps({"model": rows}, indent=1), "utf-8"
    )
    print(
        "A#3 on the plain cone; source bands 1.5-2.5 / 2.5-4 / 4-6 / 6-9 / 9-16 kHz (share dB); the cell: 1397 Hz, damping 3000, opening 2.45 mm^2"
    )
    for r in rows:
        w = ",".join(r["words"]) if r.get("words") else "silent"
        tone = f"{r['src']} {r['cents']:+.0f}c" if "src" in r else ""
        print(
            f"f2/f1 {r['f2_f1']:.4f} reed {r['f_hz']:5.0f} Hz damp x{r['damp']} pinch x{r['ks']}: {w:14s} {tone}"
        )


# --- the breath staircase ---------------------------------------------------------------------------------------------

STAIR_GAMMAS = np.round(np.arange(0.12, 0.5001, 0.01), 3)
STAIR_REEDS = {"cell": (1397.0, 1.0, 1.0), "cell_pinch2": (1397.0, 1.0, 2.0), "r3k": (3000.0, 1.0, 1.0),
               "r3k_d2": (3000.0, 2.0, 1.0), "r2k_d2": (2000.0, 2.0, 1.0), "r3k_pinch1.5": (3000.0, 1.0, 1.5)}  # fmt: skip


def _staircase_job(args):
    from varimu.woodwind.depth import double as dd

    x0_x, rn = args
    f_hz, dmp, ks = STAIR_REEDS[rn]
    geo = od.main_oboe()
    m = ob.midi_of("A#3")
    base = s.cell(geo, m)
    r = dataclasses.replace(base, k_s=base.k_s * ks, f_hz=f_hz, damping_s=base.damping_s * dmp)
    bore, _i = s.note_cone(geo, m, r, x0_x=x0_x)
    pk, _f, _z = dd.peaks(bore, r.volume_m3)
    f1 = pk[0][0]
    st = dd.staircase(bore, r, STAIR_GAMMAS, f1, hold_s=0.5)
    mp = st["out"]["mouthpiece"]
    nh, ns, nr = int(0.5 * FS), int(0.01 * FS), int(0.25 * FS)
    seq = list(STAIR_GAMMAS) + list(STAIR_GAMMAS[::-1])
    steps = st["up"] + st["down"][::-1]
    rows = []
    for k, g in enumerate(seq):
        end = (k + 1) * (ns + nh)
        x = mp[end - nr : end]
        stp = steps[k]
        top = above = None
        if stp.regime == "first":
            f0 = s.measured_f0(x, FS, stp.f0_hz)
            nhh = int(16000 // f0)
            h = 20 * np.log10(np.abs(s.phasors(x, FS, f0, nhh)) + 1e-30)
            sh = s.band_shape(f0 * np.arange(1, nhh + 1), h)
            top = round(s._top(sh), 1)
            above = round(float(10 * np.log10(np.sum(10 ** (sh[2:] / 10)))), 1)
        rows.append({"dir": "up" if k < len(STAIR_GAMMAS) else "down", "gamma": float(g), "regime": stp.regime,
                     "a1": round(stp.a1, 4), "shut": round(stp.shut_share, 3), "top": top, "above_1k5": above})  # fmt: skip
    return {"x0_x": x0_x, "reed": rn, "f2_f1": round(pk[1][0] / f1, 4), "rows": rows}


def staircase(a) -> None:
    with Pool(a.workers) as pool:
        res = pool.map(_staircase_job, [(x, rn) for x in (1.0, 1.2, 1.4) for rn in STAIR_REEDS])
    (s.OUT / "t10_staircase.json").write_text(json.dumps(res, indent=1), "utf-8")

    def span(qs):
        if not qs:
            return "none"
        gs = sorted({q["gamma"] for q in qs})
        return (f"{gs[0]:.2f}-{gs[-1]:.2f} ({len(qs)} steps), top {min(q['top'] for q in qs):.0f} to "
                f"{max(q['top'] for q in qs):.0f}, a1 {min(q['a1'] for q in qs):.3f}-{max(q['a1'] for q in qs):.3f}")  # fmt: skip

    for r in res:
        first = [q for q in r["rows"] if q["regime"] == "first"]
        others = sorted({q["regime"] for q in r["rows"]} - {"first", "silent"})
        print(
            f"f2/f1 {r['f2_f1']:.4f} {r['reed']:13s} | first, not beating: {span([q for q in first if q['shut'] < 0.01])} | "
            f"first, beating: {span([q for q in first if q['shut'] >= 0.01])} | other regimes: {others}"
        )


# --- the closure's rounding on the cone -------------------------------------------------------------------------------


def _cone_smoothing_job(args):
    from varimu.woodwind.depth import double as dd

    note, x0_x, sm, f_hz, ks = args
    geo = od.main_oboe()
    m = ob.midi_of(note)
    base = s.cell(geo, m)
    r = dataclasses.replace(base, smooth=sm, k_s=base.k_s * ks, f_hz=f_hz or base.f_hz)
    bore, _i = s.note_cone(geo, m, r, x0_x=x0_x)
    pk, _f, _z = dd.peaks(bore, r.volume_m3)
    out = dd.run(bore, _cone_mouth(geo, m), r)
    row = {"note": note, "x0_x": x0_x, "smooth": sm, "f_hz": r.f_hz, "reed": "3k" if f_hz else "cell", "ks": ks,
           "f2_f1": round(pk[1][0] / pk[0][0], 4)}  # fmt: skip
    row |= s.read_run(out, m, geo.breath_at(m, s.MF), r.p_m_pa, r.s0_m2, r.smooth)
    if not row.get("silent") and row["words"] == ["note"]:
        i0, i1 = int(s.T2_WIN[0] * FS), int(s.T2_WIN[1] * FS)
        x = out["mouthpiece"][i0:i1]
        row["src_top"] = round(s._top(row["source_shape"]), 1)
        row["src_2_3k"] = s._nasal(x, FS, s.measured_f0(x, FS, air.hz(m)))["b2_3k_db"]
    return row


def cone_smoothing(a) -> None:
    reeds = ((None, 1.0), (3000.0, 1.0), (None, 1.6))
    jobs = [(n, x0, sm, f, ks) for n in ("A#3", "E4") for x0 in (1.0, 1.2) for sm in (0.1, 0.3, 0.6, 1.0, 2.0, 3.0)
            for f, ks in reeds]  # fmt: skip
    with Pool(a.workers) as pool:
        rows = pool.map(_cone_smoothing_job, jobs, chunksize=2)
    (s.OUT / "t11_cone_smoothing.json").write_text(json.dumps({"model": rows}, indent=1), "utf-8")
    print(
        "source at the staple's top: top (4-16 kHz) / 2-3 kHz share, dB; the cone cut to the note"
    )
    for n in ("A#3", "E4"):
        for x0 in (1.0, 1.2):
            for f, ks in reeds:
                rd = "3k" if f else "cell"
                rs = [
                    r
                    for r in rows
                    if r["note"] == n and r["x0_x"] == x0 and r["ks"] == ks and r["reed"] == rd
                ]
                lab = f"{n} f2/f1 {rs[0]['f2_f1']:.4f} reed {rd}{' pinch1.6' if ks != 1 else ''}"
                cells = [f"sm {r['smooth']}: " + (f"{r['src_top']:.0f}/{r['src_2_3k']:.0f} {r['cents']:+.0f}c"
                         if "src_top" in r else ",".join(r.get("words") or ["silent"])) for r in rs]  # fmt: skip
                print(f"{lab:36s} " + " | ".join(cells))


# --- a second player: the Philharmonia oboe ---------------------------------------------------------------------------

PHIL = ROOT / "real instrument samples" / "Philharmonia oboe" / "oboe"
PHIL_NOTES = ("A#3", "B3", "C4", "C#4", "D4", "D#4", "E4", "F4", "F#4", "G4", "G#4", "A4")


def philharmonia(a) -> None:
    import soundfile as sf

    def body(x, fs):
        hop = int(0.01 * fs)
        e = np.sqrt(np.convolve(x * x, np.ones(hop) / hop, "same"))
        on = np.flatnonzero(e > e.max() * 10 ** (-15 / 20))
        q = (on[-1] - on[0]) // 4
        return x[on[0] + q : on[-1] - q]

    iowa = s._iowa_nasal(list(PHIL_NOTES))
    out = {}
    print(
        "top = 4-16 kHz share / 2-3 kHz share (dB); Philharmonia piano / mezzo-forte / forte / fortissimo"
    )
    for n in PHIL_NOTES:
        tag = n.replace("#", "s")
        cells = []
        for dyn in ("piano", "mezzo-forte", "forte", "fortissimo"):
            f = next(
                (
                    p
                    for p in (PHIL / f"oboe_{tag}_{d}_{dyn}_normal.mp3" for d in ("15", "1", "05"))
                    if p.exists()
                ),
                None,
            )
            if f is None:
                cells.append(f"{dyn[:2]} -")
                continue
            x, fs = sf.read(f)
            y = body(x.mean(axis=1) if x.ndim > 1 else x, fs)
            f0 = s.measured_f0(y, fs, air.hz(ob.midi_of(n)))
            if abs(1200 * np.log2(f0 / air.hz(ob.midi_of(n)))) > 60:
                cells.append(f"{dyn[:2]} f0?")
                continue
            nz = s._nasal(y, fs, f0)
            out[f"{n} {dyn}"] = nz
            cells.append(f"{dyn[:2]} {nz['top_db']:6.1f}/{nz['b2_3k_db']:6.1f}")
        im, iff = iowa.get((n, "mf")), iowa.get((n, "ff"))
        print(
            f"{n:4s} "
            + " | ".join(cells)
            + f"  || Iowa mf {im['top_db']:6.1f}/{im['b2_3k_db']:6.1f} ff {iff['top_db']:6.1f}/{iff['b2_3k_db']:6.1f}"
        )
    (s.OUT / "philharmonia.json").write_text(json.dumps(out, indent=1), "utf-8")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("name", choices=["losses", "tract", "strasser-tube", "cone-resonance", "staircase",
                                     "cone-smoothing", "philharmonia"])  # fmt: skip
    ap.add_argument("--workers", type=int, default=13)
    a = ap.parse_args()
    {"losses": losses, "tract": tract, "strasser-tube": strasser_tube, "cone-resonance": cone_resonance,
     "staircase": staircase, "cone-smoothing": cone_smoothing, "philharmonia": philharmonia}[a.name](a)  # fmt: skip


if __name__ == "__main__":
    main()
