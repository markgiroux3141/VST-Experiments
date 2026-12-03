"""Articulations from notation (docs/VIOLIN_PLAN.md "Articulations from notation"): measured on
real players, then the model's notes measured the same way.

``mocap``: every bow stroke in the CNSM motion capture (``cnsm.bowing``'s contact along the hair,
120 Hz; a stroke between reversals of at least 4 mm): per band of stroke rate the stroke's
length, its place along the hair, its peak speed and peak acceleration -> ``mocap_strokes.json``.

``reference``: the Philharmonia violinist's tremolos (stroke rate, the level's swing per stroke)
and major trills (rate, the change's 20-80 % time, the two notes' level difference) ->
``reference.json`` (``varimu.violin.philharmonia``).

``notes``: the model's tremolo and trill notes on the reference's notes and dynamics (natural
variation, vibrato as the Méditation), the same measures, and the bowed string's motion: per
tremolo stroke (its middle, where the bow is above half its peak speed) S08's classes; per trill
note (its second half) one slip a period or not -> ``notes.json`` and ``notes/*.wav``.

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_articulations.py mocap|reference|notes
        [--workers 6] [--set NAME=VALUE ...] [--out DIR]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "violin" / "articulations"
DYN_VEL = {"pianissimo": 0.2, "piano": 0.3, "mezzo-piano": 0.4, "mezzo-forte": 0.5, "forte": 0.7}
DYN_VEL["fortissimo"] = 0.9
# the model's notes: (kind, note, dynamic) on the reference's notes
TREMOLO_NOTES = [
    ("G3", "mezzo-forte"),
    ("D4", "pianissimo"),
    ("D4", "mezzo-forte"),
    ("D4", "fortissimo"),
    ("G4", "pianissimo"),
    ("G4", "fortissimo"),
    ("A4", "pianissimo"),
    ("A4", "fortissimo"),
    ("D5", "pianissimo"),
    ("D5", "fortissimo"),
    ("E5", "fortissimo"),
    ("G5", "fortissimo"),
]
# the violinist's harmonics (``colour``: those sounding their names), at his mezzo-forte
NATURAL_NOTES = ["D5", "G5", "A5", "B5", "D6", "E6", "F#6", "G6", "A6", "B6", "D7", "E7"]
ARTIFICIAL_NOTES = ["G#5", "A#5", "C#6", "E6", "F6", "A6", "A#6", "E7"]
# the timbre kinds: the model's kind -> (its articulation, the violinist's technique, the (note,
# dynamic) pairs his samples have); each against the model's ordinary note there (``notes``)
TIMBRE = {
    "natural": ("harmonic", "natural-harmonic", [(n, "mezzo-forte") for n in NATURAL_NOTES]),
    "artificial": (
        "artificial",
        "artificial-harmonic",
        [(n, "mezzo-forte") for n in ARTIFICIAL_NOTES],
    ),
    "ponticello": (
        "ponticello",
        "arco-sul-ponticello",
        [
            ("G3", "piano"),
            ("G3", "mezzo-forte"),
            ("C#4", "piano"),
            ("F#4", "piano"),
            ("B4", "mezzo-forte"),
            ("D#5", "piano"),
            ("G5", "mezzo-forte"),
            ("D6", "piano"),
        ],
    ),
    "tasto": (
        "tasto",
        "arco-sul-tasto",
        [
            ("G3", "piano"),
            ("A#3", "piano"),
            ("D4", "piano"),
            ("F#4", "piano"),
            ("B4", "piano"),
            ("E5", "piano"),
            ("C6", "piano"),
        ],
    ),
}
TIMBRE["mute"] = (
    None,
    "con-sord",
    [
        ("G3", "forte"),
        ("A#3", "mezzo-piano"),
        ("D4", "forte"),
        ("F4", "mezzo-piano"),
        ("G4", "mezzo-piano"),
        ("B4", "forte"),
        ("C5", "mezzo-piano"),
        ("E5", "forte"),
        ("G#5", "mezzo-piano"),
        ("B5", "piano"),
        ("C#6", "piano"),
        ("D6", "mezzo-piano"),
        ("G6", "mezzo-piano"),
        ("A6", "piano"),
    ],
)
HARMONIC_KINDS = {k: v[0] for k, v in TIMBRE.items()}
TRILL_NOTES = ["D4", "G4", "A#4", "B4", "C5", "D#5", "E5", "A5", "B5", "D6"]
NOTE_S = 2.0
# repeated notes, each its own bow: the model's kind -> the violinist's technique, and the
# spacing of the violinist's phrases (``reference``'s medians)
STROKE_TECHNIQUES = {
    "staccato": "arco-staccato",
    "martele": "arco-martele",
    "detache": "arco-detache",
}
STROKE_IOI_S = {"staccato": 0.266, "martele": 0.537, "detache": 0.637}
STROKE_NOTES = ["A3", "A#3", "D4", "A4", "E5", "A5"]
LEAD_S = 0.3


def _f0(m: int) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


def mocap() -> dict:
    from scipy.signal import savgol_filter

    from varimu.violin import cnsm

    rows = []
    for folder, _phase, _violin, ex in cnsm.mocap_takes():
        try:
            b = cnsm.bowing(folder)
        except (KeyError, ValueError):
            continue
        t, s = b["t_s"], b["hair_mm"]
        ok = np.isfinite(s)
        if ok.mean() < 0.9:
            continue
        s = savgol_filter(np.interp(t, t[ok], s[ok]), 5, 2)
        dt = float(np.median(np.diff(t)))
        v = np.gradient(s, dt)
        a = np.gradient(v, dt)
        sg = np.sign(v)
        ext = [0, *(np.flatnonzero(sg[1:] * sg[:-1] < 0) + 1), s.size - 1]
        keep = [ext[0]]
        for k in ext[1:]:
            if abs(s[k] - s[keep[-1]]) >= 4.0:
                keep.append(k)
            elif len(keep) > 1 and abs(s[k] - s[keep[-2]]) > abs(s[keep[-1]] - s[keep[-2]]):
                keep[-1] = k
        hl = float(np.nanmedian(b["hair_length_mm"]))
        for i0, i1 in zip(keep[:-1], keep[1:], strict=True):
            dur = t[i1] - t[i0]
            if not 0 < dur <= 4:
                continue
            seg = slice(i0, i1 + 1)
            rows.append(
                {
                    "excerpt": ex,
                    "rate": 1 / dur,
                    "length_mm": abs(s[i1] - s[i0]),
                    "place": float(np.mean(s[seg])) / hl,
                    "vmax_m_s": float(np.max(np.abs(v[seg]))) / 1000,
                    "amax_m_s2": float(np.max(np.abs(a[seg]))) / 1000,
                }
            )
    bands = {}
    for lo, hi in ((0, 2), (2, 4), (4, 6), (6, 8), (8, 10), (10, 12), (12, 16)):
        sel = [r for r in rows if lo <= r["rate"] < hi]
        if len(sel) < 3:
            continue
        q = {
            k: [round(float(x), 3) for x in np.percentile([r[k] for r in sel], (25, 50, 75))]
            for k in ("length_mm", "place", "vmax_m_s", "amax_m_s2")
        }
        # a sine's peak speed from its rate and length: pi rate L / 2
        q["sine_vmax_m_s"] = round(
            float(np.median([np.pi * r["rate"] * r["length_mm"] / 2000 for r in sel])), 3
        )
        bands[f"{lo}-{hi}"] = {"n": len(sel), **q}
    fast = [r["amax_m_s2"] for r in rows if 4 <= r["rate"] < 16]
    res = {
        "strokes": len(rows),
        "bands": bands,
        "fast_4_16_amax_m_s2": [round(float(x), 2) for x in np.percentile(fast, (25, 50, 75))],
    }
    return res


def reference() -> dict:
    from varimu.violin import philharmonia as ph

    res: dict = {"tremolo": [], "trill": []}
    for s in ph.samples("arco-tremolo"):
        x, fs = ph.load(s)
        res["tremolo"].append(
            {"note": s.note, "length": s.length, "dynamic": s.dynamic, **ph.tremolo(x, fs)}
        )
    for s in ph.samples("arco-major-trill"):
        x, fs = ph.load(s)
        f0 = _f0(s.midi)
        res["trill"].append({"note": s.note, **ph.trill(x, fs, f0, f0 * 2 ** (2 / 12))})
    by = {}
    for r in res["tremolo"]:
        by.setdefault(r["dynamic"], []).append(r["rate_hz"])
    res["tremolo_rate_by_dynamic"] = {
        k: [round(float(x), 2) for x in np.percentile(v, (25, 50, 75))] for k, v in by.items()
    }
    sw = [r["swing_db"][1] for r in res["tremolo"]]
    res["tremolo_swing_db"] = [round(float(x), 2) for x in np.percentile(sw, (25, 50, 75))]
    clean = [r for r in res["trill"] if r.get("depth_db", 0) >= 20]
    res["trill_clean"] = {
        k: [round(float(x), 3) for x in np.percentile([r[k] for r in clean], (25, 50, 75))]
        for k in ("rate_hz", "transition_s", "depth_db")
    }
    res["trill_clean"]["n"] = len(clean)
    # each tremolo against the same violinist's ordinary note at its pitch and dynamic
    normal = {}
    for s in ph.samples("arco-normal"):
        rank = {"1": 0, "15": 1, "long": 2, "05": 3}.get(s.length, 9)
        key = (s.note, s.dynamic)
        if key not in normal or rank < normal[key][0]:
            normal[key] = (rank, s)
    res["articulated"] = {}
    for tech in STROKE_TECHNIQUES.values():
        rows = []
        for s in ph.samples(tech):
            if s.length != "phrase":
                continue
            x, fs = ph.load(s)
            r = ph.articulated(x, fs)
            if r["notes"]:
                r["envelope_db"] = ph.stroke_envelope(x, fs)
                rows.append(r)
        if rows:
            res["articulated"][tech] = {
                "phrases": len(rows),
                **{
                    k: [
                        round(float(v), 3)
                        for v in np.percentile([r[k] for r in rows], (25, 50, 75))
                    ]
                    for k in ("ioi_s", "attack_s", "fall10_s", "end_db")
                },
                "envelope_db": _median_env([r["envelope_db"] for r in rows]),
            }
    res["tremolo_vs_normal"] = []
    for r in res["tremolo"]:
        key = (r["note"], r["dynamic"])
        if key not in normal:
            continue
        f0 = _f0(normal[key][1].midi)
        x, fs = ph.load(normal[key][1])
        a = ph.spectrum(x, fs, f0)
        s = next(
            s
            for s in ph.samples("arco-tremolo")
            if (s.note, s.dynamic, s.length) == (r["note"], r["dynamic"], r["length"])
        )
        x, fs = ph.load(s)
        b = ph.spectrum(x, fs, f0)
        res["tremolo_vs_normal"].append(_spectral_diff(r["note"], r["dynamic"], b, a))
    return res


# the timbre techniques, each against the same violinist's ordinary note (``colour``)
COLOUR_TECHNIQUES = (
    "arco-sul-ponticello",
    "arco-sul-tasto",
    "con-sord",
    "natural-harmonic",
    "artificial-harmonic",
    "arco-punta-d'arco",
)
DYN_ORDER = ("pianissimo", "piano", "mezzo-piano", "mezzo-forte", "forte", "fortissimo")


def ordinary_notes() -> dict:
    """The violinist's ordinary (arco-normal) note per (note, dynamic): the 1 s one first."""
    from varimu.violin import philharmonia as ph

    normal = {}
    for s in ph.samples("arco-normal"):
        rank = {"1": 0, "15": 1, "long": 2, "05": 3}.get(s.length, 9)
        key = (s.note, s.dynamic)
        if key not in normal or rank < normal[key][0]:
            normal[key] = (rank, s)
    return {k: v[1] for k, v in normal.items()}


def nearest_ordinary(normal: dict, note: str, dyn: str):
    """The ordinary note at ``note`` and ``dyn``, else at the nearest dynamic (None if none)."""
    if (note, dyn) in normal:
        return normal[(note, dyn)], dyn
    i = DYN_ORDER.index(dyn) if dyn in DYN_ORDER else 3
    for d in sorted(DYN_ORDER, key=lambda d: abs(DYN_ORDER.index(d) - i)):
        if (note, d) in normal:
            return normal[(note, d)], d
    return None, None


def colour_row(x, fs, f0: float, ref=None) -> dict:
    """A held note's colour: its spectrum (``philharmonia.spectrum``), third-octave bands, and
    against an ordinary note ``ref`` = (x, fs) at the same pitch: the harmonics', floor's,
    centroid's and bands' differences."""
    from varimu.violin import philharmonia as ph

    a = ph.spectrum(x, fs, f0)
    if not a:
        return {}
    row = {
        "spectrum": a,
        "thirds": ph.thirds(x, fs),
        "centroid_f0": round(a["centroid_hz"] / f0, 3),
    }
    if ref is not None:
        b = ph.spectrum(*ref, f0)
        if b:
            row.update(_spectral_diff("", "", a, b))
            tb = ph.thirds(*ref)
            row["thirds_diff_db"] = {k: round(row["thirds"][k] - tb[k], 2) for k in tb}
            row.pop("trem", None)
    return row


def colour() -> dict:
    """The Philharmonia violinist's timbre techniques against his ordinary notes."""
    from varimu.violin import philharmonia as ph

    normal = ordinary_notes()
    res: dict = {}
    for tech in COLOUR_TECHNIQUES:
        rows = []
        for s in ph.samples(tech):
            if s.length == "phrase" and tech != "arco-punta-d'arco":
                continue
            x, fs = ph.load(s)
            f0 = _f0(s.midi)
            row = {"note": s.note, "length": s.length, "dynamic": s.dynamic}
            row["pitch_cents"] = round(1200 * np.log2(ph.pitch_hz(x, fs, f0) / f0), 1)
            ref_s, ref_dyn = nearest_ordinary(normal, s.note, s.dynamic)
            ref = ph.load(ref_s) if ref_s is not None else None
            c = colour_row(x, fs, f0, ref)
            if not c:
                continue
            h = c["spectrum"]["harm_db"]
            # a file sounding off its name (an octave up): its fundamental under its harmonics
            row["named_pitch"] = bool(h[0] > max(h) - 15 and abs(row["pitch_cents"]) < 50)
            row["ref_dynamic"] = ref_dyn
            row["harmonicity"] = ph.harmonicity(x, fs, f0)
            rows.append({**row, **c})
        res[tech] = {"rows": rows, "summary": colour_summary(rows)}
    return res


def colour_summary(rows: list) -> dict:
    ok = [r for r in rows if r.get("named_pitch", True)]
    out: dict = {"n": len(ok)}
    if not ok:
        return out
    out["centroid_f0"] = [
        round(float(v), 3) for v in np.percentile([r["centroid_f0"] for r in ok], (25, 50, 75))
    ]
    out["floor_db"] = round(float(np.median([r["spectrum"]["floor_db"] for r in ok])), 2)
    hs = [r["harmonicity"] for r in ok if "harmonicity" in r]
    if hs:
        out["harmonic_share"] = round(float(np.median([h["share"] for h in hs])), 3)
        out["speaks"] = round(float(np.mean([h["speaks"] for h in hs])), 3)
    out["harm_db"] = [
        round(float(v), 2) for v in np.median([r["spectrum"]["harm_db"] for r in ok], axis=0)
    ]
    pr = [r for r in ok if "harm_diff_db" in r]
    if pr:
        out["pairs"] = len(pr)
        out["harm_diff_db"] = [
            round(float(v), 2) for v in np.median([r["harm_diff_db"] for r in pr], axis=0)
        ]
        out["floor_diff_db"] = round(float(np.median([r["floor_diff_db"] for r in pr])), 2)
        out["centroid_ratio"] = [
            round(float(v), 3)
            for v in np.percentile([r["centroid_ratio"] for r in pr], (25, 50, 75))
        ]
        bands = pr[0]["thirds_diff_db"].keys()
        out["thirds_diff_db"] = {
            k: round(float(np.median([r["thirds_diff_db"][k] for r in pr])), 2) for k in bands
        }
    return out


def _median_env(envs: list) -> list:
    envs = [e for e in envs if e]
    if not envs:
        return []
    n = min(len(e) for e in envs)
    with np.errstate(all="ignore"):
        m = np.nanmedian(np.array([e[:n] for e in envs], dtype=float), axis=0)
    return [round(float(v), 2) for v in m]


def _spectral_diff(note: str, dyn: str, trem: dict, normal: dict) -> dict:
    """A tremolo's spectrum against an ordinary note's (harmonics re their sum, the floor)."""
    return {
        "note": note,
        "dynamic": dyn,
        "harm_diff_db": [
            round(a - b, 2) for a, b in zip(trem["harm_db"], normal["harm_db"], strict=True)
        ],
        "floor_diff_db": round(trem["floor_db"] - normal["floor_db"], 2),
        "centroid_ratio": round(trem["centroid_hz"] / normal["centroid_hz"], 3),
        "trem": trem,
        "normal": normal,
    }


def _vn_defaults() -> dict:
    import ast

    src = (ROOT / "varimu" / "violin" / "violin.py").read_text(encoding="utf-8")
    out = {}
    for node in ast.parse(src).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            t = node.targets[0]
            if isinstance(t, ast.Name) and t.id in (
                "MUTE_KG",
                "MUTE_F_HZ",
                "MUTE_Q",
                "ROSIN_SLIP_V_M_S",
                "ROSIN_SLIP_EXP",
            ):
                out[t.id] = ast.literal_eval(node.value)
    return out


_VN_DEFAULTS = _vn_defaults()


def _apply(settings: list[str]) -> None:
    """``NAME=VALUE`` sets a player constant, ``violin.NAME=VALUE`` an instrument's."""
    from varimu.violin import player
    from varimu.violin import violin as vn

    # pool workers keep module state: the studied instrument constants back to their files'
    for k, v in _VN_DEFAULTS.items():
        setattr(vn, k, v)
    for kv in settings:
        k, v = kv.split("=")
        if k.startswith("violin."):
            try:
                val = float(v)
            except ValueError:
                val = v  # a name (violin.BOW=ribbon)
            setattr(vn, k.split(".", 1)[1], val)
        else:
            setattr(player, k, float(v))


def stroke_classes(dv: np.ndarray, v: np.ndarray, f0: float, i0: int, i1: int, fs: float):
    """S08's class of each tremolo stroke between reversals of the bow's speed ``v`` in [i0, i1)
    (its middle, where the bow is above half its peak speed)."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import violin_listen as vl

    sg = np.sign(v[i0:i1])
    rev = i0 + np.flatnonzero(sg[1:] * sg[:-1] < 0)
    classes = []
    for a, b in zip(rev[:-1], rev[1:], strict=True):
        seg = np.abs(v[a:b])
        mid = np.flatnonzero(seg > 0.5 * seg.max()) + a
        if mid.size < int(0.01 * fs):
            continue
        lo, hi = mid[0], mid[-1]
        classes.append(vl.classify(dv[lo:hi], f0, float(np.median(np.abs(v[lo:hi]))), fs))
    return classes


def trill_notes_ok(dv, v, f0, f_aux, t0, t1, rate, end_s, upper, fs) -> list[bool]:
    """Per note of a trill over [t0, t1] (``rate`` notes a second, starting on the main note or
    the auxiliary, ``upper``; the last within ``end_s`` of t1 left out): does its second half have
    one slip a period (0.8-1.2) of the note it sounds."""
    k, ok = 0, []
    while t0 + (k + 1) / rate <= t1 - end_s:
        a = int((t0 + (k + 0.5) / rate) * fs)
        b = int((t0 + (k + 1) / rate) * fs)
        f = f_aux if (k % 2 == 0) == upper else f0
        slip = dv[a:b] < -2 * np.maximum(np.abs(v[a:b]), 1e-3)
        starts = np.flatnonzero(np.diff(slip.astype(int)) == 1)
        ok.append(bool(0.8 <= starts.size / ((b - a) * f / fs) <= 1.2))
        k += 1
    return ok


def _note_run(job: tuple) -> dict:
    """One model note: ("tremolo", note, dynamic) or ("trill", note, dynamic)."""
    kind, note, dyn, settings, seed = job
    import importlib

    from varimu.violin import engine as en
    from varimu.violin import philharmonia as ph
    from varimu.violin import player, score
    from varimu.violin import violin as vn
    from varimu.woodwind.air import Event

    importlib.reload(player)  # pool workers keep module state: every studied constant fresh
    _apply(settings)
    sys.path.insert(0, str(ROOT / "scripts"))
    import violin_listen as vl

    m = score.midi(note)
    vel = DYN_VEL[dyn]
    t0, t1 = LEAD_S, LEAD_S + NOTE_S
    events = [Event(t0, m, True, vel), Event(t1, m, False)]
    kw = {}
    if kind in STROKE_TECHNIQUES:
        ioi = STROKE_IOI_S[kind]
        starts = [LEAD_S + k * ioi for k in range(5)]
        events = []
        for a in starts:
            events += [Event(a, m, True, vel), Event(a + ioi + 0.01, m, False)]
        t1 = starts[-1] + ioi
        kw["strokes"] = [(a, a + ioi) for a in starts]
        if kind != "detache":
            kw["articulations"] = [(a, a + ioi, kind) for a in starts]
    if HARMONIC_KINDS.get(kind):
        kw["articulations"] = [(t0, t1, HARMONIC_KINDS[kind])]
    if kind == "tremolo":
        kw["tremolo"] = [(t0, t1, None)]
    elif kind == "trill":
        kw["trills"] = [(t0, t1, m + 2, None)]
    ctl, plan = player.perform(
        events, t1 + 0.6, (vn.LENGTH_M,) * 4, seed=seed, natural=True, vibrato=True, **kw
    )
    out = vn.simulate(ctl, mute_kg=vn.MUTE_KG if kind == "mute" else 0.0)
    fs = en.FS_SIM
    p = plan.notes[0][2]
    x = out["radiated"]
    dv = out["slip"][:, p.string] * np.sign(ctl.bow_v_m_s + 1e-12)
    res = {
        "kind": kind,
        "note": note,
        "dynamic": dyn,
        "string": "GDAE"[p.string],
        "finger": p.finger,
        "seed": seed,
        "set": settings,
    }
    if "stick" in out:  # the stick's modulation of the bow force over the note (relative rms)
        st = out["stick"][int(t0 * fs) : int(t1 * fs)]
        res["stick_rms"] = round(float(np.sqrt(np.mean(st**2))), 4)
    if kind == "tremolo":
        res.update(ph.tremolo(x, fs))
        v = ctl.bow_v_m_s
        i0, i1 = int(t0 * fs), int(t1 * fs)
        classes = stroke_classes(dv, v, _f0(m), i0, i1, fs)
        res["strokes"] = len(classes)
        res["stroke_helmholtz_share"] = float(np.mean([c == "helmholtz" for c in classes]))
        res["stroke_classes"] = {c: classes.count(c) for c in set(classes)}
        res["peak_speed_m_s"] = round(float(np.max(np.abs(v[i0:i1]))), 3)
        res["spectrum"] = ph.spectrum(x, fs, _f0(m))
    elif kind in STROKE_TECHNIQUES:
        res.update(ph.articulated(x, fs))
        res["envelope_db"] = ph.stroke_envelope(x, fs)
    elif kind == "normal" or kind in HARMONIC_KINDS:
        res["spectrum"] = ph.spectrum(x, fs, _f0(m))
        res["thirds"] = ph.thirds(x, fs)
        res["harmonicity"] = ph.harmonicity(x, fs, _f0(m))
        lo, hi = int((t0 + 0.12) * fs), int(t1 * fs)
        vb = float(np.median(np.abs(ctl.bow_v_m_s[lo:hi])))
        res["motion"] = vl.classify(dv[lo:hi], _f0(m), vb, fs)
        if kind == "natural" and player.natural_harmonic(m):
            res["n"] = player.natural_harmonic(m)[1]
            res["string"] = "GDAE"[player.natural_harmonic(m)[0]]
    else:
        f0 = _f0(m)
        res.update(ph.trill(x, fs, f0, f0 * 2 ** (2 / 12)))
        ok = trill_notes_ok(
            dv,
            ctl.bow_v_m_s,
            f0,
            f0 * 2 ** (2 / 12),
            t0,
            t1,
            player.TRILL_RATE,
            player.TRILL_END_S,
            False,
            fs,
        )
        res["trill_notes"] = len(ok)
        res["trill_note_one_slip_share"] = float(np.mean(ok)) if ok else float("nan")
    return {**res, "_wav": vn.to_wav(x, 48_000).astype(np.float32)}


def notes(workers: int, settings: list[str], out: Path, seeds: list[int], kinds, only=None) -> dict:
    import soundfile as sf

    from varimu.violin import playback, score

    jobs = []
    for kind in ("tremolo", "normal"):
        if kind in kinds:
            jobs += [(kind, nt, d, settings, s) for nt, d in TREMOLO_NOTES for s in seeds]
    for kind in STROKE_TECHNIQUES:
        if kind in kinds:
            jobs += [(kind, nt, "forte", settings, s) for nt in STROKE_NOTES for s in seeds]
    for kind, (_art, _tech, pairs) in TIMBRE.items():
        if kind in kinds:
            for nt, dyn in pairs:
                jobs += [(kind, nt, dyn, settings, s) for s in seeds]
                jobs += [("normal", nt, dyn, settings, s) for s in seeds]
    jobs = list({repr(j): j for j in jobs}.values())
    if only:
        jobs = [j for j in jobs if j[1] in only]
    if "trill" in kinds:
        jobs += [("trill", nt, "mezzo-piano", settings, s) for nt in TRILL_NOTES for s in seeds]
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    with ProcessPoolExecutor(workers) as ex:
        rows = list(ex.map(_note_run, jobs))
    (out / "notes").mkdir(parents=True, exist_ok=True)
    for r in rows:
        wav = r.pop("_wav")
        name = f"{r['kind']}_{r['note'].replace('#', 's')}_{r['dynamic']}_s{r['seed']}.wav"
        # at the fixed playback level (0 dBFS = playback.FULL_SCALE_PA at 1 m)
        sf.write(out / "notes" / name, wav / playback.FULL_SCALE_PA, 48_000, subtype="FLOAT")
    trem = [r for r in rows if r["kind"] == "tremolo"]
    tr = [r for r in rows if r["kind"] == "trill"]
    summary: dict = {}
    norm = {(r["note"], r["dynamic"], r["seed"]): r for r in rows if r["kind"] == "normal"}
    ref_path = out / "reference.json"
    if not ref_path.exists():
        ref_path = OUT / "reference.json"
    ref = json.loads(ref_path.read_text(encoding="utf-8")) if ref_path.exists() else {}
    ref_by = {}
    for d in ref.get("tremolo_vs_normal", []):
        ref_by.setdefault((d["note"], d["dynamic"]), []).append(d)
    pairs = []
    for r in trem:
        key = (r["note"], r["dynamic"], r["seed"])
        if key not in norm:
            continue
        mod = _spectral_diff(r["note"], r["dynamic"], r["spectrum"], norm[key]["spectrum"])
        real = ref_by.get((r["note"], r["dynamic"]), [])
        row = {"note": r["note"], "dynamic": r["dynamic"], "model": mod}
        if real:
            hd = np.mean([d["harm_diff_db"] for d in real], axis=0)
            row["real_harm_diff_db"] = [round(float(v), 2) for v in hd]
            row["real_floor_diff_db"] = round(float(np.mean([d["floor_diff_db"] for d in real])), 2)
            row["real_centroid_ratio"] = round(
                float(np.mean([d["centroid_ratio"] for d in real])), 3
            )
            row["harm_diff_err_db"] = round(
                float(np.sqrt(np.mean((np.array(mod["harm_diff_db"][:8]) - hd[:8]) ** 2))), 2
            )
        pairs.append(row)
    if pairs:
        with_real = [p for p in pairs if "real_harm_diff_db" in p]
        summary["tremolo_vs_normal"] = {
            "model_h1_diff_db": round(
                float(np.median([p["model"]["harm_diff_db"][0] for p in pairs])), 2
            ),
            "real_h1_diff_db": round(
                float(np.median([p["real_harm_diff_db"][0] for p in with_real])), 2
            )
            if with_real
            else None,
            "model_floor_diff_db": round(
                float(np.median([p["model"]["floor_diff_db"] for p in pairs])), 2
            ),
            "real_floor_diff_db": round(
                float(np.median([p["real_floor_diff_db"] for p in with_real])), 2
            )
            if with_real
            else None,
            "model_centroid_ratio": round(
                float(np.median([p["model"]["centroid_ratio"] for p in pairs])), 3
            ),
            "real_centroid_ratio": round(
                float(np.median([p["real_centroid_ratio"] for p in with_real])), 3
            )
            if with_real
            else None,
            "harm_diff_err_db_median": round(
                float(np.median([p["harm_diff_err_db"] for p in with_real])), 2
            )
            if with_real
            else None,
        }

    col_path = out / "colour.json"
    if not col_path.exists():
        col_path = OUT / "colour.json"
    col = json.loads(col_path.read_text(encoding="utf-8")) if col_path.exists() else {}
    for kind, (_art, tech, _pairs) in TIMBRE.items():
        hr = [r for r in rows if r["kind"] == kind]
        if not hr:
            continue
        diffs = []
        for r in hr:
            key = (r["note"], r["dynamic"], r["seed"])
            if key in norm and r["spectrum"] and norm[key]["spectrum"]:
                d = _spectral_diff(r["note"], r["dynamic"], r["spectrum"], norm[key]["spectrum"])
                d["thirds_diff_db"] = {
                    k: round(r["thirds"][k] - norm[key]["thirds"][k], 2) for k in r["thirds"]
                }
                d.pop("trem", None)
                diffs.append(d)
        model = (
            colour_summary(
                [
                    {
                        "harmonicity": r["harmonicity"],
                        "spectrum": r["spectrum"],
                        "centroid_f0": r["spectrum"]["centroid_hz"] / _f0(score.midi(r["note"])),
                        **d,
                    }
                    for r, d in zip(hr, diffs, strict=False)
                ]
            )
            if diffs
            else {}
        )
        summary[kind] = {
            "model": model,
            "real": col.get(tech, {}).get("summary"),
            "helmholtz": round(float(np.mean([r["motion"] == "helmholtz" for r in hr])), 3),
            "motions": [f"{r['note']} {r['string']}{r.get('n', '')} {r['motion']}" for r in hr],
        }

    def q(rs, key, nd=2):
        v = [r[key] if not isinstance(r[key], list) else r[key][1] for r in rs]
        return [round(float(x), nd) for x in np.percentile(v, (25, 50, 75))] if v else None

    for kind, tech in STROKE_TECHNIQUES.items():
        rs = [r for r in rows if r["kind"] == kind and r.get("notes")]
        if rs:
            summary[kind] = {k: q(rs, k, 3) for k in ("ioi_s", "attack_s", "fall10_s", "end_db")}
            summary[kind]["real"] = ref.get("articulated", {}).get(tech)
            env = _median_env([r.get("envelope_db") for r in rs])
            summary[kind]["envelope_db"] = env
            real_env = (summary[kind]["real"] or {}).get("envelope_db") or []
            k = min(len(env), len(real_env))
            if k:
                # from the attack on (an onset can start in silence): both clipped at -30 dB
                d = np.maximum(np.array(env[:k]), -30) - np.maximum(np.array(real_env[:k]), -30)
                summary[kind]["envelope_err_db"] = round(float(np.sqrt(np.nanmean(d**2))), 2)
    if trem:
        summary["tremolo_rate_hz"] = q(trem, "rate_hz")
        summary["tremolo_swing_db"] = q(trem, "swing_db")
        summary["tremolo_stroke_helmholtz"] = round(
            float(np.mean([r["stroke_helmholtz_share"] for r in trem])), 3
        )
    if tr:
        summary["trill_rate_hz"] = q(tr, "rate_hz")
        summary["trill_transition_s"] = q(tr, "transition_s", 4)
        summary["trill_depth_db"] = q(tr, "depth_db")
        summary["trill_note_one_slip"] = round(
            float(np.mean([r["trill_note_one_slip_share"] for r in tr])), 3
        )
    return {"summary": summary, "pairs": pairs, "rows": rows}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("mocap", "reference", "notes", "colour"))
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--set", nargs="*", default=[])
    ap.add_argument("--seeds", type=int, nargs="*", default=[1])
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--kinds", nargs="*", default=["tremolo", "normal", "trill"])
    ap.add_argument("--notes", nargs="*", default=None, help="only these notes")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if args.mode == "mocap":
        res = mocap()
    elif args.mode == "reference":
        res = reference()
    elif args.mode == "colour":
        res = colour()
    else:
        res = notes(args.workers, args.set, out, args.seeds, args.kinds, args.notes)
    name = {
        "mocap": "mocap_strokes",
        "reference": "reference",
        "notes": "notes",
        "colour": "colour",
    }[args.mode]
    (out / f"{name}.json").write_text(
        json.dumps(res, indent=1, default=str) + "\n", encoding="utf-8", newline="\n"
    )
    print(
        json.dumps(
            res.get(
                "summary",
                {
                    k: (v["summary"] if isinstance(v, dict) and "summary" in v else v)
                    for k, v in res.items()
                    if k != "rows"
                },
            ),
            indent=1,
            default=str,
        )[:4000]
    )


if __name__ == "__main__":
    main()
