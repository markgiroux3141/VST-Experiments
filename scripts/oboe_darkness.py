"""Why is a real oboe darker than ours? Probes for docs/fable/OBOE_DARKNESS_FINDINGS.md.

Nothing in the engine changes: every probe drives ``oboe_design.simulate`` (Rust) or
``depth.double.run`` through per-sample controls the engines already have. Results in
``reports/woodwind/oboe_darkness/`` (README.md there: the tables and the listening guide).

    uv run --extra fast --extra listen python scripts/oboe_darkness.py bands
    uv run --extra fast python scripts/oboe_darkness.py morph [--notes A#3 ...] [--tube strasser]
    uv run --extra fast python scripts/oboe_darkness.py frontier [--notes A#3 ...]
    uv run --extra fast --extra listen python scripts/oboe_darkness.py settled
    uv run --extra fast python scripts/oboe_darkness.py census [--note A#3] [--n 240]
    uv run --extra fast python scripts/oboe_darkness.py cone [--note A#3] [--sets sourced ...]
    uv run --extra fast python scripts/oboe_darkness.py closing
    uv run --extra fast --with pymupdf python scripts/oboe_darkness.py fig7
    uv run --extra fast --extra listen python scripts/oboe_darkness.py listen

- ``bands``: the main oboe's mf beside Iowa's pp / mf / ff, the harmonics' power per band (read
  per 64 ms frame) and the level: whose dynamic is the model's mf?
- ``morph``: continuation on the instrument. A held note starts on today's mf cell at Ob1's mf
  breath, then one embouchure value is moved slowly (4 s) while the note sounds, so a regime is
  found if it *exists*, whether or not an attack from silence reaches it. Read per 64 ms frame:
  pitch, level, the radiated and the staple's top (4-16 kHz share of the harmonics' power), the
  share of the period the reed is shut and the swing (the largest pressure difference across the
  reed / its closing pressure).
- ``frontier``: the same from the sounding note to a grid of end points (the slit, the closing
  pressure, the lips' damping, the reed's resonance, the breath held): per level step under
  today's, the darkest steady in-tune state.
- ``settled``: the frontier's states from a tongued attack (the embouchure moved once the note
  speaks), on three seeds, and with the breath raised by Ob1's ff / mf; listening files.
- ``census``: random physical reeds on plain cones of four harmonicities, the mouth pressure
  swept slowly up and back down: which regimes of the first register exist at all (beating, or
  with the reed never shutting), and how dark the loud ones get.
- ``cone``: staircases down in mouth pressure on a plain stretched cone for named sets of reeds
  (the measured free reed at a played reed's ~3 kHz; the lips' damping; the closure's smoothing):
  where each reed's first register folds, and its colour on the way.
- ``closing``: where in the period the energy above 4 kHz is made (the closing instant, the
  reopening, the open phase).
- ``fig7``: Almeida 2016's Fig. 7 (a YOB-441's measured input impedance, every key released, the
  reed off) digitized into data/datasheets/, and the main oboe's and the Strasser's tubes beside
  it.
- ``listen``: the model's mf beside the players' mf and ff; the embouchure tightened at the
  held breath (Grothe's law), stations.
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
sys.path.insert(0, str(ROOT / "scripts"))

from varimu.woodwind import air  # noqa: E402
from varimu.woodwind import oboe as ob  # noqa: E402
from varimu.woodwind import oboe_design as od  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "oboe_darkness"
FS = air.FS_SIM
MF = 2 / 3
WIN_S = 0.064
T_HOLD = 0.9  # today's cell held before the move starts
T_MOVE = 4.0
T_END = 0.5  # the end point held
EDGES = (0, 700, 1500, 2500, 4000, 6000, 9000, 16000)

# The paths: (label, what moves, factor at the end). All from today's mf cell at Ob1's mf breath.
PATHS = {
    "relax": "p_M x1 -> x3, the reed's stiffness held (the slit opens with p_M: the lips let go)",
    "stiffen": "p_M x1 -> x3, the rest opening held (k_s with p_M: a stiffer reed, same slit)",
    "pinch": "the rest opening x1 -> x1/3 at the same p_M (k_s x3: the lips close the slit)",
    "open": "the rest opening x1 -> x3 at the same p_M (k_s / 3)",
    "damp": "the lips' damping x1 -> x8",
    "breath": "the mouth pressure x1 -> x0.4",
    "tighten": "p_M x1 -> x0.35, the stiffness held (Grothe Sec. 4.3: p_M falls with the slit)",
    "tighten_damp": "tighten, with the lips' damping x1 -> x4",
    "reed3k": "the reed's resonance to 3 kHz (a played reed's ringing) and its damping to Q 1",
}
REED_PLAYED_HZ = 3000.0  # Almeida et al. 2002 Fig. 10: the played reed rings at ~3 kHz


def _r(v, nd: int = 1):
    if isinstance(v, (list, tuple, np.ndarray)):
        return [_r(x, nd) for x in v]
    return None if v is None or not np.isfinite(v) else round(float(v), nd)


def tube(name: str):
    return od.main_oboe() if name == "main" else _strasser_with_cells()


def _strasser_with_cells():
    """The measured Strasser's tube with the main oboe's embouchure (its cells were searched on the
    designed tube: a probe of the tube's part, not an instrument)."""
    from dataclasses import replace

    main, st = od.main_oboe(), od.strasser()
    return replace(
        main, profile_x_m=st.profile_x_m, profile_r_m=st.profile_r_m, hole_x_m=st.hole_x_m,
        hole_b_m=st.hole_b_m, name="strasser+cells",
    )  # fmt: skip


def held_ctl(geo, m: int, seconds: float, vel: float = MF):
    """A held note's controls with every embouchure array filled (so a probe can move any)."""
    ev = [air.Event(0.05, m, True, vel), air.Event(seconds - 0.1, m, False)]
    ctl = od.perform(geo, ev, seconds, seed=1)
    n = ctl.mouth_pa.size
    if ctl.reed_hz is None:
        ctl.reed_hz = np.full(n, geo.embouchure_at(m, vel))
    if ctl.p_m_pa is None:
        ctl.p_m_pa = np.full(n, geo.lip_pressure_at(m, vel))
    if ctl.damping_s is None:
        ctl.damping_s = np.full(n, geo.damping_at(m, vel))
    if ctl.smooth_s is None:
        ctl.smooth_s = np.full(n, geo.smoothing_at(m, vel))
    if ctl.k_s_pa_m2 is None:
        ctl.k_s_pa_m2 = np.full(n, geo.stiffness_at(m))
    for k in ("reed_hz", "p_m_pa", "damping_s", "smooth_s", "k_s_pa_m2", "mouth_pa"):
        setattr(ctl, k, np.array(getattr(ctl, k), dtype=float))
    return ctl


def ramp(n: int, t0: float, t1: float, end: float) -> np.ndarray:
    """A factor 1 -> ``end`` between t0 and t1 (s), geometric, held outside."""
    t = np.arange(n) / FS
    u = np.clip((t - t0) / (t1 - t0), 0.0, 1.0)
    return end**u


def apply_path(ctl, path: str, end: float | None = None) -> np.ndarray:
    """Moves the controls in place along ``path``; returns the factor per sample."""
    n = ctl.mouth_pa.size
    if path == "relax":
        f = ramp(n, T_HOLD, T_HOLD + T_MOVE, end or 3.0)
        ctl.p_m_pa *= f
    elif path == "stiffen":
        f = ramp(n, T_HOLD, T_HOLD + T_MOVE, end or 3.0)
        ctl.p_m_pa *= f
        ctl.k_s_pa_m2 *= f
    elif path == "pinch":
        f = ramp(n, T_HOLD, T_HOLD + T_MOVE, end or 3.0)
        ctl.k_s_pa_m2 *= f
    elif path == "open":
        f = ramp(n, T_HOLD, T_HOLD + T_MOVE, end or 3.0)
        ctl.k_s_pa_m2 /= f
    elif path == "damp":
        f = ramp(n, T_HOLD, T_HOLD + T_MOVE, end or 8.0)
        ctl.damping_s *= f
    elif path == "breath":
        f = ramp(n, T_HOLD, T_HOLD + T_MOVE, end or 0.4)
        ctl.mouth_pa *= f
    elif path in ("tighten", "tighten_damp"):
        f = ramp(n, T_HOLD, T_HOLD + T_MOVE, end or 0.35)
        ctl.p_m_pa *= f
        if path == "tighten_damp":
            ctl.damping_s *= ramp(n, T_HOLD, T_HOLD + T_MOVE, 4.0)
    elif path == "reed3k":
        k = int(T_HOLD * FS) - 1
        f = ramp(n, T_HOLD, T_HOLD + T_MOVE, REED_PLAYED_HZ / ctl.reed_hz[k])
        ctl.reed_hz *= f
        q1 = 2 * math.pi * REED_PLAYED_HZ  # the damping (1/s) at Q 1
        ctl.damping_s *= ramp(n, T_HOLD, T_HOLD + T_MOVE, q1 / ctl.damping_s[k])
    else:
        raise ValueError(path)
    return f


def frames(out: dict, ctl, m: int, factor: np.ndarray | None = None) -> list[dict]:
    """The run read per 64 ms frame (half overlap)."""
    from oboe_source import measured_f0, phasors

    n = int(WIN_S * FS)
    f_note = air.hz(m)
    rad, mp, se = out["radiated"], out["mouthpiece"], out["reed"]
    rows = []
    nh = int(16_000 // f_note)
    for a in range(0, rad.size - n, n // 2):
        sl = slice(a, a + n)
        t = (a + n / 2) / FS
        row = {"t_s": _r(t, 3)}
        if factor is not None:
            row["x"] = _r(float(factor[a + n // 2]), 3)
        lev = float(np.mean(rad[sl] ** 2))
        row["level_db"] = _r(10 * np.log10(lev / 4e-10 + 1e-30))
        if np.max(np.abs(mp[sl])) < 20.0:
            rows.append(row | {"silent": True})
            continue
        f0 = measured_f0(mp[sl], FS, f_note)
        row["cents"] = _r(1200 * math.log2(f0 / f_note))
        fk = f0 * np.arange(1, nh + 1)
        hr = np.abs(phasors(rad[sl], FS, f0, nh)) ** 2
        hs = np.abs(phasors(mp[sl], FS, f0, nh)) ** 2
        top = fk >= 4000
        nas = (fk >= 2000) & (fk < 3000)
        row["top_db"] = _r(10 * np.log10(hr[top].sum() / hr.sum()))
        row["b2_3k_db"] = _r(10 * np.log10(max(hr[nas].sum(), 1e-300) / hr.sum()))
        row["src_top_db"] = _r(10 * np.log10(hs[top].sum() / hs.sum()))
        row["h1_db"] = _r(10 * np.log10(hr[0] / hr.sum()))
        # how much of the frame's power the harmonic series carries (1: periodic on f0)
        row["periodic"] = _r(hr.sum() / 2 / max(lev, 1e-30) * 1.5, 2)  # Hann: x 1.5 on power
        pm = ctl.p_m_pa[sl]
        s0 = pm / ctl.k_s_pa_m2[sl]
        sm = ctl.smooth_s[sl]
        rest = s0 / (1 + sm)
        row["shut"] = _r(float(np.mean(se[sl] < 0.02 * rest)), 3)
        row["min_open"] = _r(float(np.min(se[sl] / rest)), 3)
        row["swing"] = _r(float(np.max((ctl.mouth_pa[sl] - mp[sl]) / pm)), 2)
        row["gamma"] = _r(float(np.mean(ctl.mouth_pa[sl] / pm)), 3)
        row["flow_ml_s"] = _r(float(np.mean(out["flow"][sl])) * 1e6, 1)
        rows.append(row)
    return rows


def _morph_job(args) -> dict:
    tube_name, note, path, end = args
    geo = tube(tube_name)
    m = ob.midi_of(note)
    seconds = T_HOLD + T_MOVE + T_END + 0.1
    ctl = held_ctl(geo, m, seconds)
    f = apply_path(ctl, path, end)
    out = od.simulate(geo, ctl)
    return {"tube": tube_name, "note": note, "path": path, "frames": frames(out, ctl, m, f)}


def _fmt(r: dict) -> str:
    if r.get("silent"):
        return f"  t {r['t_s']:5.2f} x {r.get('x', 1):5.2f}  silent  L {r['level_db']}"
    return (
        f"  t {r['t_s']:5.2f} x {r.get('x', 1):5.2f} g {r['gamma']:.3f} {r['cents']:7.1f} c "
        f"L {r['level_db']:5.1f} top {r['top_db']:6.1f} src {r['src_top_db']:6.1f} "
        f"2-3k {r['b2_3k_db']:6.1f} h1 {r['h1_db']:6.1f} shut {r['shut']:.3f} "
        f"min {r['min_open']:.2f} swing {r['swing']:.2f} q {r['flow_ml_s']:5.1f} "
        f"per {r['periodic']}"
    )


def morph(a) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = [(a.tube, n, p, None) for n in a.notes for p in a.paths]
    with Pool(a.workers) as pool:
        res = pool.map(_morph_job, jobs, chunksize=1)
    saved = [r | {"frames": r["frames"][::3]} for r in res]  # every third frame: ~0.1 s apart
    (OUT / f"morph_{a.tube}.json").write_text(json.dumps(saved), "utf-8")
    for r in res:
        print(f"== {r['tube']} {r['note']} {r['path']}: {PATHS[r['path']]}")
        fr = r["frames"]
        for row in fr[:: a.every]:
            if row["t_s"] > T_HOLD - 0.3:
                print(_fmt(row))


# --- the regime census on plain cones ----------------------------------------------------------

CENSUS = {  # the sampled ranges, each with what bounds it
    "p_m_pa": (8e3, 35e3),  # the embouchure grid's low end to the measured free reed (Almeida 2007)
    "s0_m2": (0.8e-6, 3.4e-6),  # the pinched cells to the measured free reed's 3.37 mm^2
    "f_hz": (1500.0, 4500.0),  # the cells' range; a played reed rings at ~3 kHz (Almeida 2002)
    "q": (0.3, 3.0),  # flesh's Q to the low cells' 3.4
    "smooth": (0.03, 1.0),  # under the fitted 0.0655 to the soft cells' 1.0
}
CENSUS_VOLUMES = (0.0, 0.02e-6, 0.04e-6, 0.0756e-6)  # the cone's f2 / f1 from ~2.017 to ~2.000
G_LO, G_HI, T_RAMP = 0.04, 0.75, 6.0


class _Arrays:
    """The controls ``frames`` reads, for a ``depth.double`` run."""

    def __init__(self, mouth, r):
        n = mouth.size
        self.mouth_pa = mouth
        self.p_m_pa = np.full(n, r.p_m_pa)
        self.k_s_pa_m2 = np.full(n, r.k_s)
        self.smooth_s = np.full(n, r.smooth)


def cone_for(note: str, volume_m3: float):
    """The main oboe's cone (half-angle, truncation) cut so its first resonance is the note's."""
    from varimu.woodwind.depth import double as dd

    c = dd.oboe_cone(od.main_oboe())
    x0, tan, length = c["apex_above_tip_m"], c["tan_half_angle"], c["length_m"]
    target = air.hz(ob.midi_of(note))
    for _ in range(6):
        pk, _f, _z = dd.peaks(dd.cone(length, tan, x0), volume_m3)
        length = (length + x0) * pk[0][0] / target - x0
    bore = dd.cone(length, tan, x0)
    pk, _f, _z = dd.peaks(bore, volume_m3)
    return bore, pk[1][0] / pk[0][0]


def _census_job(args) -> dict:
    from varimu.woodwind.depth import double as dd

    k, note, vol, pr = args
    bore, ratio = cone_for(note, vol)
    r = dd.DoubleParams(
        p_m_pa=pr["p_m_pa"], k_s=pr["p_m_pa"] / pr["s0_m2"], smooth=pr["smooth"],
        f_hz=pr["f_hz"], damping_s=2 * math.pi * pr["f_hz"] / pr["q"], volume_m3=vol,
    )  # fmt: skip
    n = int(T_RAMP * FS)
    up = np.linspace(G_LO, G_HI, n)
    mouth = np.concatenate([up, up[::-1]]) * r.p_m_pa
    out = dd.run(bore, mouth, r)
    m = ob.midi_of(note)
    fr = frames(out, _Arrays(mouth, r), m)[::2]
    first = [f for f in fr if not f.get("silent") and abs(f["cents"]) < 45 and f["periodic"] > 1.2
             and f["h1_db"] > -30]  # fmt: skip
    row = {"k": k, "note": note, "f2_f1": _r(ratio, 4), "params": pr, "n_first": len(first)}
    if not first:
        return row
    beat = [f for f in first if f["shut"] > 0.01]
    soft = [f for f in first if f["shut"] <= 0.01]
    loud = max(f["level_db"] for f in first)
    row["loud_db"] = loud
    row["beating"] = {"n": len(beat)} | (
        {}
        if not beat
        else {
            "gamma": [min(f["gamma"] for f in beat), max(f["gamma"] for f in beat)],
            "top_db": [min(f["top_db"] for f in beat), max(f["top_db"] for f in beat)],
            "swing_min": min(f["swing"] for f in beat),
        }
    )
    row["not_shutting"] = {"n": len(soft)} | (
        {}
        if not soft
        else {
            "gamma": [min(f["gamma"] for f in soft), max(f["gamma"] for f in soft)],
            "level_under_loud_db": [
                _r(loud - max(f["level_db"] for f in soft)),
                _r(loud - min(f["level_db"] for f in soft)),
            ],
            "top_db": [min(f["top_db"] for f in soft), max(f["top_db"] for f in soft)],
        }
    )
    # the players' mf: within 6 dB of the loudest frame, how dark does the first register get?
    near = [f for f in first if f["level_db"] > loud - 6]
    row["darkest_within_6db"] = min(f["top_db"] for f in near)
    row["brightest"] = max(f["top_db"] for f in first)
    return row


def census(a) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    g = np.random.default_rng([a.seed, 20261204])
    jobs = []
    for k in range(a.n):
        pr = {key: float(np.exp(g.uniform(math.log(lo), math.log(hi))))
              for key, (lo, hi) in CENSUS.items()}  # fmt: skip
        vol = CENSUS_VOLUMES[int(g.integers(len(CENSUS_VOLUMES)))]
        jobs.append((k, a.note, vol, pr))
    with Pool(a.workers) as pool:
        rows = pool.map(_census_job, jobs, chunksize=1)
    (OUT / f"census_{a.note.replace('#', 's')}.json").write_text(
        json.dumps(rows, indent=1), "utf-8"
    )
    spoke = [r for r in rows if r["n_first"] >= 4]
    soft = [r for r in spoke if r["not_shutting"]["n"] >= 3]
    print(
        f"{a.note}: {len(rows)} reeds, {len(spoke)} play the first register, "
        f"{len(soft)} of them with a stretch where the reed never shuts"
    )
    if spoke:
        span = np.array([r["brightest"] - r["darkest_within_6db"] for r in spoke])
        dark = np.array([r["darkest_within_6db"] for r in spoke])
        print(
            f"  the top within 6 dB of each reed's loudest frame: darkest {dark.min():.1f}, "
            f"median {np.median(dark):.1f}; brightest minus that, median {np.median(span):.1f} dB,"
            f" 90th pct {np.percentile(span, 90):.1f}"
        )
    for r in sorted(soft, key=lambda r: -r["not_shutting"]["n"])[:12]:
        p = r["params"]
        print(
            f"  f2/f1 {r['f2_f1']} pM {p['p_m_pa'] / 1e3:5.1f} kPa S0 {p['s0_m2'] * 1e6:.2f} "
            f"f {p['f_hz']:.0f} Q {p['q']:.2f} sm {p['smooth']:.2f}: not shutting "
            f"{r['not_shutting']}, beating {r['beating']}"
        )


# --- listening ---------------------------------------------------------------------------------

LISTEN_FF = ("A#3", "C4", "D4", "G4", "A4", "C5")
# The embouchure tightened at the held breath: Grothe 2014 Sec. 4.3 (the closing pressure
# proportional to the slit's height under the lip, "tight embouchures, with small slit heights, are
# required to play softly"), the lips' damping with it. (p_M x, damping x): stations on ``morph``'s
# path "tighten_damp", G4's levels about -2 / -6 / -10 dB.
SOFT_STATIONS = ((0.74, 1.5), (0.55, 2.2), (0.41, 3.2))
SOFT_NOTES = ("G4", "E5")


def _station(geo, m: int, pm_x: float, damp_x: float) -> np.ndarray:
    """A held note moved from today's mf cell to a station in 0.5 s, the breath held: its last
    second and the run's frames."""
    ctl = held_ctl(geo, m, 2.75)
    n = ctl.mouth_pa.size
    ctl.p_m_pa *= ramp(n, 0.9, 1.4, pm_x)
    ctl.damping_s *= ramp(n, 0.9, 1.4, damp_x)
    out = od.simulate(geo, ctl)
    return out["radiated"][int(1.6 * FS) : int(2.6 * FS)], frames(out, ctl, m)


def listen(a) -> None:
    from clarinet_depth import write_wav
    from oboe_blade import write_references

    geo = od.main_oboe()
    lst = OUT / "listen"
    rows = []
    for note in LISTEN_FF:
        m = ob.midi_of(note)
        out = od.simulate(geo, held_ctl(geo, m, 1.8))
        write_wav(lst / "ff" / f"{note.replace('#', 's')}_a_model_today_mf.wav",
                  out["radiated"][int(0.6 * FS) : int(1.6 * FS)])  # fmt: skip
    write_references(lst / "ff", LISTEN_FF, dyns=("mf", "ff"))
    for note in SOFT_NOTES:
        m = ob.midi_of(note)
        tag = note.replace("#", "s")
        x, fr = _station(geo, m, 1.0, 1.0)
        ref = np.mean([f["level_db"] for f in fr if 1.7 < f["t_s"] < 2.5])
        write_wav(lst / "soft" / f"{tag}_a_model_today_mf.wav", x)
        for k, (pm_x, damp_x) in enumerate(SOFT_STATIONS):
            x, fr = _station(geo, m, pm_x, damp_x)
            body = [f for f in fr if 1.7 < f["t_s"] < 2.5 and not f.get("silent")]
            if not body:
                rows.append({"note": note, "p_m_x": pm_x, "silent": True})
                continue
            row = {"note": note, "p_m_x": pm_x, "damping_x": damp_x,
                   "level_re_today_db": _r(np.mean([f["level_db"] for f in body]) - ref),
                   "top_db": _r(np.mean([f["top_db"] for f in body])),
                   "cents": _r(np.mean([f["cents"] for f in body])),
                   "shut": _r(np.mean([f["shut"] for f in body]), 3)}  # fmt: skip
            rows.append(row)
            write_wav(lst / "soft" / f"{tag}_{'bcd'[k]}_model_tightened_x{pm_x:.2f}.wav", x)
            print(row)
    write_references(lst / "soft", SOFT_NOTES, dyns=("mf", "ff"))
    (lst / "soft_stations.json").write_text(json.dumps(rows, indent=1), "utf-8")


# --- the bands: the model's mf beside the players' mf and ff -----------------------------------

BAND_NOTES = ("A#3", "C4", "D4", "E4", "G4", "A4", "C5", "E5")


def band_shares(x: np.ndarray, fs: float, f_note: float) -> dict:
    """The harmonics' power per EDGES band as a share of their total (dB), read per 64 ms frame at
    the frame's own f0 (``oboe_source.framewise_top``'s way), and the stretch's level (dB re 1)."""
    from oboe_source import measured_f0, phasors

    n = int(WIN_S * fs)
    nh = int(16_000 // f_note)
    acc = np.zeros(nh)
    for a in range(0, x.size - n, n // 2):
        seg = x[a : a + n]
        f0 = measured_f0(seg, fs, f_note)
        acc += np.abs(phasors(seg, fs, f0, nh)) ** 2
    fk = f_note * np.arange(1, nh + 1)
    tot = acc.sum()
    out = {}
    for lo, hi in zip(EDGES[:-1], EDGES[1:], strict=True):
        s = (fk >= lo) & (fk < hi)
        out[f"{lo}-{hi}"] = _r(10 * np.log10(max(acc[s].sum(), 1e-300) / tot)) if s.any() else None
    out["top"] = _r(10 * np.log10(acc[fk >= 4000].sum() / tot))
    out["level_db"] = _r(10 * np.log10(np.mean(x**2)))
    return out


def bands(a) -> None:
    from varimu.woodwind import reference as rf

    OUT.mkdir(parents=True, exist_ok=True)
    geo = od.main_oboe()
    res = {}
    for note in BAND_NOTES:
        m = ob.midi_of(note)
        out = od.simulate(geo, held_ctl(geo, m, 1.8))
        row = {
            "model_mf": band_shares(out["radiated"][int(0.6 * FS) : int(1.6 * FS)], FS, air.hz(m))
        }
        octave = next(k for k, v in rf.OBOE.octaves.items() if m in v)
        for dyn in ("pp", "mf", "ff"):
            seg = rf.notes(dyn, octave, rf.OBOE).get(m)
            if seg is not None:
                mid = seg[seg.size // 4 : 3 * seg.size // 4]
                row[f"iowa_{dyn}"] = band_shares(mid, 44100.0, air.hz(m))
        res[note] = row
        keys = [k for k in row["model_mf"] if k not in ("level_db",)]
        print(f"== {note}   " + "  ".join(k.rjust(9) for k in keys) + "   level")
        for who, d in row.items():
            print(f"  {who:9s} " + "  ".join(f"{d[k]:9.1f}" if d[k] is not None else "        -"
                                             for k in keys)
                  + f"   {d['level_db']:6.1f}")  # fmt: skip
    (OUT / "bands.json").write_text(json.dumps(res, indent=1), "utf-8")


# --- the frontier: how dark at what level, reached from the sounding note ---------------------

FRONTIER = {  # the end points: each x today's mf cell, the breath held (Ob1's mf)
    "ks": (
        1.0,
        1.5,
        2.2,
        3.0,
    ),  # the slit closed at the same closing pressure (the rest opening / x)
    "pm": (0.6, 0.8, 1.0, 1.3),  # the closing pressure, the stiffness held (Grothe: with the slit)
    "damp": (1.0, 2.0, 4.0),  # the lips' damping
    "fr": (0.8, 1.0, 1.25),  # the reed's resonance (where the lips sit)
}
# The low register's grid (``frontier --low``): the low cells hold the reed's resonance at 1.5-1.65
# kHz with Q ~3.4 (searched so a tongued note speaks); a played reed rings at ~3 kHz (Almeida et
# al. 2002) and lips damp it, so here the resonance goes up to x2 and the damping to x8.
FRONTIER_LOW = {
    "ks": (1.5, 2.2, 3.0),
    "pm": (0.8, 1.0, 1.3),
    "damp": (1.0, 2.0, 4.0, 8.0),
    "fr": (1.0, 1.4, 2.0),
}
PITCH_TOL_C = 15.0


def _frontier_job(args) -> dict:
    note, ks_x, pm_x, damp_x, fr_x = args
    geo = od.main_oboe()
    m = ob.midi_of(note)
    ctl = held_ctl(geo, m, 2.75)
    n = ctl.mouth_pa.size
    ctl.k_s_pa_m2 *= ramp(n, 0.9, 1.4, ks_x)
    ctl.p_m_pa *= ramp(n, 0.9, 1.4, pm_x)
    ctl.damping_s *= ramp(n, 0.9, 1.4, damp_x)
    ctl.reed_hz *= ramp(n, 0.9, 1.4, fr_x)
    out = od.simulate(geo, ctl)
    fr = frames(out, ctl, m)
    body = [f for f in fr if 1.7 < f["t_s"] < 2.5]
    row = {"note": note, "ks": ks_x, "pm": pm_x, "damp": damp_x, "fr": fr_x}
    if any(f.get("silent") for f in body):
        return row | {"speaks": False}
    lev = np.array([f["level_db"] for f in body])
    cents = np.array([f["cents"] for f in body])
    return row | {
        "speaks": True, "level_db": _r(lev.mean()), "level_sd_db": _r(lev.std(), 2),
        "cents": _r(cents.mean()), "cents_sd": _r(cents.std(), 2),
        "top_db": _r(np.mean([f["top_db"] for f in body])),
        "b2_3k_db": _r(np.mean([f["b2_3k_db"] for f in body])),
        "h1_db": _r(np.mean([f["h1_db"] for f in body])),
        "periodic": _r(min(f["periodic"] for f in body), 2),
        "shut": _r(np.mean([f["shut"] for f in body]), 3),
        "swing": _r(np.mean([f["swing"] for f in body]), 2),
    }  # fmt: skip


def frontier(a) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    grid = FRONTIER_LOW if a.low else FRONTIER
    jobs = [(n, ks, pm, d, f) for n in a.notes for ks in grid["ks"] for pm in grid["pm"]
            for d in grid["damp"] for f in grid["fr"]]  # fmt: skip
    if a.low:  # today's cell, the reference of every level step
        jobs += [(n, 1.0, 1.0, 1.0, 1.0) for n in a.notes]
    with Pool(a.workers) as pool:
        rows = pool.map(_frontier_job, jobs, chunksize=4)
    name = "frontier_low.json" if a.low else "frontier.json"
    (OUT / name).write_text(json.dumps(rows, indent=1), "utf-8")
    bins = ((1.0, -1.5), (-1.5, -3.0), (-3.0, -5.0), (-5.0, -8.0), (-8.0, -12.0))
    for note in a.notes:
        mine = [r for r in rows if r["note"] == note]
        today = next(
            r for r in mine if (r["ks"], r["pm"], r["damp"], r["fr"]) == (1.0, 1.0, 1.0, 1.0)
        )
        good = [r for r in mine if r["speaks"] and r["periodic"] > 1.3 and r["level_sd_db"] < 0.5
                and r["cents_sd"] < 4
                and abs(r["cents"]) < max(PITCH_TOL_C, abs(today["cents"]) + 5)
                and r["h1_db"] > -30]  # fmt: skip
        print(
            f"== {note}: today top {today['top_db']} 2-3k {today['b2_3k_db']} {today['cents']} c; "
            f"{sum(r['speaks'] for r in mine)} of {len(mine)} end points sound, {len(good)} are "
            f"steady notes in tune"
        )
        for hi, lo in bins:
            sel = [r for r in good if lo < r["level_db"] - today["level_db"] <= hi]
            if not sel:
                print(f"   level {hi:+.1f}..{lo:+.1f} dB: none")
                continue
            b = min(sel, key=lambda r: r["top_db"])
            print(
                f"   level {hi:+.1f}..{lo:+.1f} dB: darkest top {b['top_db']:6.1f} (2-3k "
                f"{b['b2_3k_db']:6.1f}, {b['cents']:+.0f} c, shut {b['shut']:.3f}, swing "
                f"{b['swing']:.2f}) at ks x{b['ks']} pM x{b['pm']} damp x{b['damp']} f_r x{b['fr']}"
                f"  [{len(sel)} states]"
            )


# --- the settled embouchure: the frontier's states, to hear and to check ----------------------

# Per note, end points off ``frontier``'s table (ks, pm, damp, fr: each x today's mf cell), chosen
# there as the darkest steady in-tune state of a level bin; nothing here is a default.
SETTLED = {
    "A#3": ((2.2, 0.8, 1.0, 0.8), (3.0, 0.8, 2.0, 1.0)),
    "C4": ((1.5, 1.0, 1.0, 1.0), (2.2, 1.3, 1.0, 1.0)),
    "D4": ((1.5, 1.0, 4.0, 1.25),),
    "E4": ((1.5, 1.0, 2.0, 1.0), (1.5, 1.0, 4.0, 1.0)),
    "G4": ((1.5, 1.0, 2.0, 1.0), (1.5, 0.8, 4.0, 1.25)),
    "A4": ((1.5, 1.0, 4.0, 1.25),),
    "C5": ((1.5, 1.0, 1.0, 0.8), (1.5, 1.0, 4.0, 1.25)),
    "E5": ((1.5, 1.0, 2.0, 1.0),),
}


def _settled_run(geo, m: int, x: tuple, breath_x: float = 1.0, seed: int = 1):
    """Today's mf note tongued as today, then the embouchure moved to ``x`` over 0.25 s from 0.15 s
    after the key (the note already sounding); the breath x ``breath_x`` from the move on."""
    ev = [air.Event(0.05, m, True, MF), air.Event(2.0, m, False)]
    ctl = od.perform(geo, ev, 2.1, seed=seed)
    n = ctl.mouth_pa.size
    for k, v in (("reed_hz", geo.embouchure_at(m, MF)), ("p_m_pa", geo.lip_pressure_at(m, MF)),
                 ("damping_s", geo.damping_at(m, MF)), ("smooth_s", geo.smoothing_at(m, MF)),
                 ("k_s_pa_m2", geo.stiffness_at(m))):  # fmt: skip
        cur = getattr(ctl, k)
        setattr(ctl, k, np.array(np.full(n, v) if cur is None else cur, dtype=float))
    ctl.mouth_pa = np.array(ctl.mouth_pa, dtype=float)
    t0, t1 = 0.20, 0.45
    ks, pm, damp, fr = x
    ctl.k_s_pa_m2 *= ramp(n, t0, t1, ks)
    ctl.p_m_pa *= ramp(n, t0, t1, pm)
    ctl.damping_s *= ramp(n, t0, t1, damp)
    ctl.reed_hz *= ramp(n, t0, t1, fr)
    ctl.mouth_pa *= ramp(n, t0, t1, breath_x)
    out = od.simulate(geo, ctl)
    return out, ctl


def _body(out, ctl, m: int) -> dict:
    fr = [f for f in frames(out, ctl, m) if 0.9 < f["t_s"] < 1.9]
    if any(f.get("silent") for f in fr):
        return {"speaks": False}
    return {"speaks": True, "level_db": _r(np.mean([f["level_db"] for f in fr])),
            "top_db": _r(np.mean([f["top_db"] for f in fr])),
            "b2_3k_db": _r(np.mean([f["b2_3k_db"] for f in fr])),
            "cents": _r(np.mean([f["cents"] for f in fr])),
            "cents_sd": _r(np.std([f["cents"] for f in fr]), 2),
            "periodic": _r(min(f["periodic"] for f in fr), 2),
            "shut": _r(np.mean([f["shut"] for f in fr]), 3),
            "swing": _r(np.mean([f["swing"] for f in fr]), 2)}  # fmt: skip


def settled(a) -> None:
    """Each SETTLED state from a tongued attack (the move after the note speaks), on three seeds,
    and with the breath raised by Ob1's ff / mf at the move (does it brighten as the players do?);
    listening files: the whole note (attack, move, a held second) and today's beside it."""
    from clarinet_depth import write_wav
    from oboe_blade import write_references

    geo = od.main_oboe()
    lst = OUT / "listen" / "settled"
    rows = []
    for note, states in SETTLED.items():
        m = ob.midi_of(note)
        tag = note.replace("#", "s")
        ff_x = geo.breath_at(m, 1.0) / geo.breath_at(m, MF)
        out, ctl = _settled_run(geo, m, (1.0, 1.0, 1.0, 1.0))
        today = _body(out, ctl, m)
        write_wav(
            lst / f"{tag}_a_model_today_mf.wav", out["radiated"][int(0.05 * FS) : int(1.9 * FS)]
        )
        rows.append({"note": note, "state": "today"} | today)
        print(f"== {note}  today: {today}")
        for k, x in enumerate(states):
            row = {"note": note, "state": dict(zip(("ks", "pm", "damp", "fr"), x, strict=True))}
            seeds = []
            for seed in (1, 2, 3):
                out, ctl = _settled_run(geo, m, x, seed=seed)
                seeds.append(_body(out, ctl, m))
                if seed == 1:
                    write_wav(lst / f"{tag}_{'bc'[k]}_model_settled.wav",
                              out["radiated"][int(0.05 * FS) : int(1.9 * FS)])  # fmt: skip
            row["seeds"] = seeds
            out, ctl = _settled_run(geo, m, x, breath_x=ff_x)
            row["breath_ff"] = {"breath_x": _r(ff_x, 3)} | _body(out, ctl, m)
            rows.append(row)
            s1 = seeds[0]
            if s1["speaks"]:
                print(f"   {x}: level {s1['level_db'] - today['level_db']:+.1f} dB top "
                      f"{s1['top_db']} 2-3k {s1['b2_3k_db']} {s1['cents']:+.0f} c swing "
                      f"{s1['swing']} | seeds' tops "
                      f"{[s.get('top_db') for s in seeds]} | breath x{ff_x:.2f}: "
                      f"{row['breath_ff']}")  # fmt: skip
            else:
                print(f"   {x}: silent after the move")
    write_references(lst, list(SETTLED), dyns=("mf", "ff"))
    (OUT / "settled.json").write_text(json.dumps(rows, indent=1), "utf-8")


# --- staircases on a plain cone ----------------------------------------------------------------

CONE_VOLUME_M3 = 0.02e-6  # a lump that leaves the cone stretched (f2 / f1 ~2.013: O3's window)
CONE_PRESSURES_PA = (14e3, 12e3, 10e3, 9e3, 8e3, 7e3, 6e3, 5.5e3, 5e3, 4.5e3, 4.2e3, 3.9e3, 3.6e3,
                     3.3e3, 3e3, 2.7e3, 2.4e3, 2.1e3, 1.8e3)  # fmt: skip
# Almeida et al. 2007 Fig. 13: the measured free reed's two fits (rising / falling pressure).
FREE_REEDS = {"free35": (35e3, 1.04e10), "free27": (27e3, 8.86e9)}


def cone_sets(volume_m3: float) -> dict[str, dict]:
    """The named sets of reeds for ``cone`` (each a ``depth.double.DoubleParams``)."""
    from varimu.woodwind import double_reed as dr
    from varimu.woodwind.depth import double as dd

    def reed(pm, ks, q, smooth=dr.MEASURED_SMOOTH_S, f=REED_PLAYED_HZ):
        return dd.DoubleParams(p_m_pa=pm, k_s=ks, smooth=smooth, f_hz=f,
                               damping_s=2 * math.pi * f / q, volume_m3=volume_m3)  # fmt: skip

    geo = od.main_oboe()
    m = ob.midi_of("A#3")
    cell = dd.DoubleParams(
        p_m_pa=geo.lip_pressure_at(m, MF), k_s=geo.stiffness_at(m), smooth=geo.smoothing_at(m, MF),
        f_hz=geo.embouchure_at(m, MF), damping_s=geo.damping_at(m, MF), volume_m3=volume_m3,
    )  # fmt: skip
    shrink = dr.K_S_PA_M2
    sourced = {
        "free35 3 kHz Q1": reed(*FREE_REEDS["free35"], 1.0),
        "free35 3 kHz Q3": reed(*FREE_REEDS["free35"], 3.0),
        "free27 3 kHz Q1": reed(*FREE_REEDS["free27"], 1.0),
        "shrink 20 kPa 3 kHz Q1": reed(20e3, shrink, 1.0),
        "shrink 13 kPa 3 kHz Q1": reed(13e3, shrink, 1.0),
        "today's A#3 cell": cell,
    }
    damping = {
        f"{lab} 3 kHz Q{q}": reed(pm, ks, q)
        for lab, (pm, ks) in (("free27", FREE_REEDS["free27"]), ("shrink 20 kPa", (20e3, shrink)))
        for q in (0.5, 0.3, 0.2, 0.12)
    }
    smoothing = {}
    for lab, (pm, ks) in (("free27", FREE_REEDS["free27"]), ("A#3 cell's slit", (13e3, cell.k_s))):
        for sm in (dr.MEASURED_SMOOTH_S, 0.3, 1.0, 3.0, 10.0):
            comp = (1 + dr.MEASURED_SMOOTH_S) / (1 + sm)  # the rest flow area held
            smoothing[f"{lab} 3 kHz Q1 smoothing {sm}"] = reed(pm, ks * comp, 1.0, smooth=sm)
    return {"sourced": sourced, "damping": damping, "smoothing": smoothing}


def _cone_job(args) -> dict:
    """One reed down the staircase: per pressure the last 0.25 s of a 0.5 s step."""
    from varimu.woodwind.depth import double as dd

    note, volume, name, r = args
    bore, ratio = cone_for(note, volume)
    ns, nh = int(0.03 * FS), int(0.5 * FS)
    u = 0.5 * (1 - np.cos(math.pi * np.arange(ns) / ns))
    parts, prev = [], 0.0
    for pa in CONE_PRESSURES_PA:
        parts += [prev + (pa - prev) * u, np.full(nh, pa)]
        prev = pa
    mouth = np.concatenate(parts)
    out = dd.run(bore, mouth, r)
    m = ob.midi_of(note)
    ctl = _Arrays(mouth, r)
    nr = int(0.25 * FS)
    steps = []
    for k, pa in enumerate(CONE_PRESSURES_PA):
        end = (k + 1) * (ns + nh)
        cut = {key: out[key][end - nr : end] for key in ("radiated", "mouthpiece", "reed", "flow")}
        sub = _Arrays(mouth[end - nr : end], r)
        fr = frames(cut, sub, m)
        row = {"p_mouth_pa": pa, "gamma": _r(pa / r.p_m_pa, 3)}
        if any(f.get("silent") for f in fr):
            steps.append(row | {"silent": True})
            continue
        keys = ("cents", "level_db", "top_db", "src_top_db", "h1_db", "shut", "swing", "periodic")
        row |= {key: _r(float(np.mean([f[key] for f in fr])), 3) for key in keys}
        row["first"] = bool(abs(row["cents"]) < 45 and row["periodic"] > 1.2 and row["h1_db"] > -30)
        steps.append(row)
    del ctl
    first = [s for s in steps if s.get("first")]
    return {"name": name, "note": note, "f2_f1": _r(ratio, 4), "steps": steps,
            "fold_pa": min((s["p_mouth_pa"] for s in first), default=None),
            "top_range_db": [min(s["top_db"] for s in first), max(s["top_db"] for s in first)]
            if first else None}  # fmt: skip


def cone(a) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    sets = cone_sets(CONE_VOLUME_M3)
    jobs = [
        (a.note, CONE_VOLUME_M3, f"{s}: {name}", r) for s in a.sets for name, r in sets[s].items()
    ]
    with Pool(a.workers) as pool:
        rows = pool.map(_cone_job, jobs, chunksize=1)
    tag = a.note.replace("#", "s")
    (OUT / f"cone_{tag}.json").write_text(json.dumps(rows, indent=1), "utf-8")
    print(f"{a.note}'s cone, f2 / f1 {rows[0]['f2_f1']}: the lowest pressure that holds the first "
          "register (kPa), the top over the first register's steps (dB)")  # fmt: skip
    for r in rows:
        fold = "-" if r["fold_pa"] is None else f"{r['fold_pa'] / 1e3:.1f}"
        top = (
            "-"
            if r["top_range_db"] is None
            else f"{r['top_range_db'][0]:.1f} .. {r['top_range_db'][1]:.1f}"
        )
        print(f"  {r['name']:48s} fold {fold:>5s}   top {top}")


# --- where the top is made ---------------------------------------------------------------------

CLOSING_NOTES = ("A#3", "C4", "D4", "G4", "C5", "E5")
EDGE_S = 0.00012  # +- around the closing / reopening instant


def closing(a) -> None:
    """The energy above 4 kHz of the flow and of the staple's pressure, by where in the period it
    falls: within EDGE_S of the reed's closing, of its reopening, while shut, while open."""
    from oboe_source import measured_f0
    from scipy import signal

    OUT.mkdir(parents=True, exist_ok=True)
    geo = od.main_oboe()
    sos = signal.butter(6, 4000 / (FS / 2), "highpass", output="sos")
    names = ("open", "closing", "reopening", "shut")
    res = {}
    for note in CLOSING_NOTES:
        m = ob.midi_of(note)
        ctl = held_ctl(geo, m, 1.6)
        out = od.simulate(geo, ctl)
        i0, i1 = int(0.9 * FS), int(1.4 * FS)
        rest = (ctl.p_m_pa[i0] / ctl.k_s_pa_m2[i0]) / (1 + ctl.smooth_s[i0])
        shut = out["reed"][i0:i1] < 0.02 * rest
        lab = np.zeros(i1 - i0, int)
        w = int(EDGE_S * FS)
        for i in np.flatnonzero(~shut[:-1] & shut[1:]):
            lab[max(0, i - w) : i + w] = 1
        for i in np.flatnonzero(shut[:-1] & ~shut[1:]):
            lab[max(0, i - w) : i + w] = 2
        lab[(lab == 0) & shut] = 3
        row = {"f0_hz": _r(measured_f0(out["mouthpiece"][i0:i1], FS, air.hz(m))),
               "shut_share": _r(float(shut.mean()), 3),
               "time_share": {n_: _r(float(np.mean(lab == j)), 3)
                              for j, n_ in enumerate(names)}}  # fmt: skip
        for key, sig in (("flow", out["flow"]), ("staple", out["mouthpiece"])):
            hp = signal.sosfiltfilt(sos, sig)[i0:i1]
            tot = float(np.sum(hp**2))
            row[key] = {
                n_: _r(float(np.sum(hp[lab == j] ** 2)) / tot, 3) for j, n_ in enumerate(names)
            }
        res[note] = row
        print(f"{note}: shut {row['shut_share']:.3f} of the period; above 4 kHz, the flow "
              f"{row['flow']}, the staple's pressure {row['staple']}")  # fmt: skip
    (OUT / "closing.json").write_text(json.dumps(res, indent=1), "utf-8")


# --- the tube against a measured oboe ----------------------------------------------------------

FIG7_PDF = (
    ROOT / "cache" / "woodwind" / "sources" / "oboe" / "almeida_2016_ismra85_nonstationary.pdf"
)
FIG7_CSV = ROOT / "data" / "datasheets" / "almeida_2016_fig7.csv"
FIG7_CLIP = (75, 265, 320, 345)  # the magnitude panel on page 9, PDF points
FIG7_AXES = {"f_hz": (0.0, 4000.0), "db": (20.0, -40.0)}  # the frame's left / right, top / bottom


def digitize_fig7() -> np.ndarray:
    """Almeida 2016 Fig. 7's measured curve (the blue line) -> FIG7_CSV and its provenance; returns
    (f_hz, dB re Z_c). Columns where the simulated (green) curve covers the blue one are left
    out."""
    import hashlib

    import fitz  # pymupdf

    page = fitz.open(FIG7_PDF)[8]
    pix = page.get_pixmap(matrix=fitz.Matrix(6, 6), clip=fitz.Rect(*FIG7_CLIP))
    im = (
        np.frombuffer(pix.samples, np.uint8)
        .reshape(pix.height, pix.width, pix.n)[..., :3]
        .astype(int)
    )
    r, g, b = im[..., 0], im[..., 1], im[..., 2]
    dark = (r < 90) & (g < 90) & (b < 90)
    rows = np.flatnonzero(dark.sum(axis=1) > 0.4 * pix.width)
    cols = np.flatnonzero(dark.sum(axis=0) > 0.4 * pix.height)
    y_top, y_bot, x_l, x_r = rows.min(), rows.max(), cols.min(), cols.max()
    blue = (b > 150) & (r < 110) & (g < 110)
    (f_lo, f_hi), (db_top, db_bot) = FIG7_AXES["f_hz"], FIG7_AXES["db"]
    pts = []
    for x in range(x_l + 2, x_r - 1):
        ys = np.flatnonzero(blue[y_top + 2 : y_bot - 1, x])
        if ys.size:
            y = ys.mean() + y_top + 2
            pts.append((f_lo + (x - x_l) / (x_r - x_l) * (f_hi - f_lo),
                        db_top + (y - y_top) / (y_bot - y_top) * (db_bot - db_top)))  # fmt: skip
    pts = np.array(pts)
    FIG7_CSV.write_text(
        "f_hz,z_db_re_zc" + chr(10) + chr(10).join(f"{f:.1f},{z:.2f}" for f, z in pts) + chr(10),
        "utf-8",
    )
    sha = hashlib.sha256(FIG7_PDF.read_bytes()).hexdigest()
    px_hz, px_db = (x_r - x_l) / (f_hi - f_lo), (y_bot - y_top) / (db_top - db_bot)
    prov = {
        "device": "a Yamaha YOB-441 oboe, every key released (the trill fingering for C#5), "
        "the reed off",
        "curve": "Fig. 7, top panel: the measured input impedance |Z_in / Z_c| (dB) against "
        "frequency, 0-4 kHz",
        "document": "Non-stationary tones in reed instruments: a sequence of stationary states? "
        "(ISMRA 2016, paper ISMRA2016-85)",
        "publisher": "A. Almeida (UNSW / Universite du Maine)",
        "date": 2016,
        "figure": "Fig. 7 (p. 9), the blue Measured line; the green Simulated line (their modal "
        "fit with a reed compliance added) is not digitized",
        "scan_source": f"user-supplied PDF (cache/woodwind/sources/oboe/, sha256 {sha})",
        "digitized_with": "scripts/oboe_darkness.py fig7 (the page rendered at 6x with pymupdf; "
        "the blue line, its centre per pixel column)",
        "digitized_by": "Claude (Fable 5.2)",
        "digitized_on": "2026-12-04",
        "axis_calibration": f"the plot's frame: 0-4000 Hz over {x_r - x_l} px ({px_hz:.3f} px/Hz), "
        f"+20 to -40 dB over {y_bot - y_top} px ({px_db:.2f} px/dB)",
        "estimated_error": "about +-0.5 dB and +-10 Hz (a 3 px line on a raster figure); the "
        "reference area of Z_c is not stated in the paper, so only the curve's shape is used",
        "files": ["almeida_2016_fig7.csv"],
        "notes": "columns f_hz, z_db_re_zc. Columns where the green line covers the blue one are "
        "missing, among them the first dip near 950 Hz (about -25 dB by eye). The measurement "
        "plane is not stated; the first peak (610 Hz) matches the model cut at the staple's top.",
    }
    text = chr(10).join(f"{k}: {json.dumps(v)}" for k, v in prov.items()) + chr(10)
    FIG7_CSV.with_name("almeida_2016.provenance.yaml").write_text(text, "utf-8")
    return pts


def _cut_at(bore, x0: float):
    """``bore`` from x0 on (the reed's channel off): the tube as an impedance head sees it."""
    x, r = np.asarray(bore.profile_x_m), np.asarray(bore.profile_r_m)
    r0 = float(np.interp(x0, x, r))
    keep = x > x0
    return air.Bore(bore.length_m - x0, (0.0, *(x[keep] - x0)), (r0, *r[keep]),
                    tuple(np.asarray(bore.hole_x_m) - x0), bore.hole_b_m,
                    bore.hole_t_m), r0  # fmt: skip


def _extrema(f: np.ndarray, z: np.ndarray) -> tuple[list, list]:
    from scipy.signal import find_peaks

    pk, _ = find_peaks(z, prominence=3.0)
    dp, _ = find_peaks(-z, prominence=3.0)
    return ([(round(float(f[i])), _r(z[i])) for i in pk if f[i] > 400],
            [(round(float(f[i])), _r(z[i])) for i in dp if f[i] > 400])  # fmt: skip


def fig7(a) -> None:
    """The measured curve beside the main oboe's tube and the Strasser's, the same fingering, cut
    at the staple's top, dB re the characteristic impedance there."""
    from varimu.woodwind import double_reed as dr
    from varimu.woodwind.fable import reeds as fr

    OUT.mkdir(parents=True, exist_ok=True)
    pts = digitize_fig7() if FIG7_PDF.exists() else np.loadtxt(FIG7_CSV, delimiter=",", skiprows=1)
    fm = np.arange(60.0, 3990.0, 4.0)
    zm = np.interp(fm, pts[:, 0], pts[:, 1])  # across the gaps: a straight line (the dip is lost)
    res = {"measured": dict(zip(("peaks", "dips"), _extrema(fm, zm), strict=True))}
    print("measured (Almeida 2016 Fig. 7): peaks", res["measured"]["peaks"])
    f = np.linspace(50.0, 4000.0, 4000)
    staple_top = ob.STAPLE_AT_M + 1e-4
    for name, geo in (("main", od.main_oboe()), ("strasser", od.strasser())):
        keys = geo.keys()
        h = dr.hole_heights(keys, np.zeros((1, keys.n_controls)))[0]
        area = air.hole_area(h[None, :], np.asarray(geo.hole_b_m))[0]
        bore, r0 = _cut_at(geo.bore(), staple_top)
        z = fr.tube_impedance(bore, area, 2j * math.pi * f, 0.0, hole_viscous=dr.HOLE_VISCOUS)
        zdb = 20 * np.log10(np.abs(z) / (air.RHO * air.C / (math.pi * r0 * r0)))
        res[name] = dict(zip(("peaks", "dips"), _extrema(f, zdb), strict=True))
        print(f"{name}: peaks {res[name]['peaks'][:9]}")
        print(f"   dips {res[name]['dips'][:6]}")
    (OUT / "fig7.json").write_text(json.dumps(res, indent=1), "utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("morph")
    p.add_argument("--notes", nargs="+", default=["A#3", "C4", "E4", "G4"])
    p.add_argument("--paths", nargs="+", default=list(PATHS))
    p.add_argument("--tube", default="main", choices=("main", "strasser"))
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--every", type=int, default=8)
    p.set_defaults(fn=morph)
    p = sub.add_parser("settled")
    p.set_defaults(fn=settled)
    p = sub.add_parser("frontier")
    p.add_argument("--notes", nargs="+", default=["A#3", "C4", "D4", "E4", "G4", "A4", "C5", "E5"])
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--low", action="store_true", help="the low register's grid (FRONTIER_LOW)")
    p.set_defaults(fn=frontier)
    p = sub.add_parser("bands")
    p.set_defaults(fn=bands)
    p = sub.add_parser("listen")
    p.set_defaults(fn=listen)
    p = sub.add_parser("cone")
    p.add_argument("--note", default="A#3")
    p.add_argument("--sets", nargs="+", default=["sourced", "damping", "smoothing"])
    p.add_argument("--workers", type=int, default=8)
    p.set_defaults(fn=cone)
    p = sub.add_parser("closing")
    p.set_defaults(fn=closing)
    p = sub.add_parser("fig7")
    p.set_defaults(fn=fig7)
    p = sub.add_parser("census")
    p.add_argument("--note", default="A#3")
    p.add_argument("--n", type=int, default=240)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--workers", type=int, default=8)
    p.set_defaults(fn=census)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
