"""Why A4 / B4 on the D string multiple-slip at p in the Méditation (docs/VIOLIN_HANDOFF.md item 1,
docs/VIOLIN_PLAN.md "Multiple slipping at p").

``trace``: the Méditation's own controls (``violin_meditation.schedule``, a seed), simulated up
to the end of bar ``--until`` with the whole take's thermal kernel; per D-string note (and the
notes either side) the bow's state saved to ``reports/violin/multislip/trace_seed<N>.npz`` and
a summary (force, speed, beta, slips per period in 50 ms windows) to ``trace_seed<N>.json``.

``crossing``: the three cases in isolation (the hand in third position, the Méditation's
velocities, its human variation and vibrato), each crossing setting (``player.CROSS_*``) over
seeds: the time from the note until the D string's motion settles to one slip a period
(``settle_s``), against Guettler & Askenfelt's acceptance limit for a multiple-slipping
pre-Helmholtz transient (90 ms) -> ``crossing.json``.

``mocap``: string crossings in the CNSM motion capture (the Test Violinist, 120 Hz): the bow's
inclination about the strings (the strings' axis and plane from their bridge and nut markers,
the hair's line from its frog and tip markers), its four strings found as clusters, a crossing
where it passes between adjacent clusters; slurred (the bow's velocity keeps its sign within
+-80 ms) or at a bow change. Per crossing: its duration (20-80 % of the step) and the bow's speed
at it over the stroke's speed 100-200 ms either side -> ``mocap_crossings.json``.

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_multislip.py trace [--seeds 1 2]
    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_multislip.py crossing [--seeds 1 2 3]
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "violin" / "multislip"
sys.path.insert(0, str(ROOT / "scripts"))


def window_slips(dv: np.ndarray, f0: float, vb: np.ndarray, fs: float, win_s: float = 0.05):
    """Slips per period in consecutive windows (S08's slip: dv < -2 v_b, dv along the bow)."""
    period = fs / f0
    nwin = int(win_s * fs)
    out = []
    for a in range(0, dv.size - nwin + 1, nwin):
        seg = dv[a : a + nwin]
        v = max(float(np.median(np.abs(vb[a : a + nwin]))), 1e-3)
        slip = seg < -2 * v
        starts = np.flatnonzero(np.diff(slip.astype(int)) == 1)
        out.append(round(starts.size / (nwin / period), 2))
    return out


def trace(seed: int, until_bar: int) -> dict:
    import violin_listen as vl
    import violin_meditation as vm

    from varimu.violin import engine as en
    from varimu.violin import player
    from varimu.violin import violin as vn

    events, strokes, notes = vm.schedule((3, 15))
    dur = notes[-1][1] + 0.8
    ctl, plan = player.perform(
        events, dur, (vn.LENGTH_M,) * 4, seed=seed, natural=True, vibrato=True, strokes=strokes
    )
    fs = en.FS_SIM
    t_end = max(b for a, b, m, bar, *_ in notes if bar <= until_bar) + 0.05
    n = int(t_end * fs)
    speed = vn.bowing_speed(ctl)  # the whole take's, as the take's kernel
    cut = en.Controls(
        ctl.bow_v_m_s[:n],
        ctl.bow_force_n[:n],
        ctl.bow_x_m[:n],
        ctl.finger_string[:n],
        ctl.finger_x_m[:n],
        ctl.finger_press[:n],
        None if ctl.noise is None else ctl.noise[:n],
        None if ctl.rosin is None else ctl.rosin[:n],
    )
    out = en.simulate(
        vn.grids(),
        vn.body(),
        vn.FRICTION,
        vn.FINGER,
        vn.BOW_WIDTH_M,
        cut,
        bow_model=vn.bow_model(vn.BOW, speed),
    )
    # the speaking length per sample, for beta
    rows = []
    arrays = {}
    for k, ((a, b, m, bar, beat, st, _f), (_t, _m, p, legato)) in enumerate(
        zip(notes, plan.notes, strict=False)
    ):
        if bar > until_bar or p.string != 1:
            continue
        lo, hi = int((a - 0.15) * fs), int(min(b + 0.05, t_end) * fs)
        f0 = 440 * 2 ** ((m - 69) / 12)
        s = p.string
        dv = out["slip"][lo:hi, s] * np.sign(ctl.bow_v_m_s[lo:hi] + 1e-12)
        speaking = vn.LENGTH_M * 2.0 ** (-p.offset / 12) if p.finger else vn.LENGTH_M
        i0, i1 = int((a + min(0.12, 0.4 * (b - a))) * fs), int(b * fs)
        dv_n = out["slip"][i0:i1, s] * np.sign(ctl.bow_v_m_s[i0:i1])
        vbn = float(np.median(np.abs(ctl.bow_v_m_s[i0:i1])))
        prev = notes[k - 1] if k else None
        row = {
            "k": k,
            "bar": bar,
            "beat": round(beat, 2),
            "midi": m,
            "finger": p.finger,
            "offset": p.offset,
            "dur_s": round(b - a, 3),
            "legato": bool(legato),
            "from": None
            if prev is None
            else {"midi": prev[2], "string": "GDAE"[plan.notes[k - 1][2].string]},
            "stroke": st,
            "new_stroke": bool(k and notes[k - 1][5] != st),
            "motion": vl.classify(dv_n, f0, vbn, fs),
            "force_n": round(float(np.median(ctl.bow_force_n[i0:i1, s])), 4),
            "speed_m_s": round(vbn, 4),
            "beta": round(float(np.median(ctl.bow_x_m[i0:i1])) / speaking, 4),
            "temp_k": round(float(np.median(out["temperature_k"][i0:i1, s])), 2),
            "slips_per_period_50ms": window_slips(dv, f0, ctl.bow_v_m_s[lo:hi], fs),
        }
        rows.append(row)
        key = f"n{k}"
        arrays[key + "_slip"] = out["slip"][lo:hi].astype(np.float32)
        arrays[key + "_force"] = ctl.bow_force_n[lo:hi].astype(np.float32)
        arrays[key + "_v"] = ctl.bow_v_m_s[lo:hi].astype(np.float32)
        arrays[key + "_x"] = ctl.bow_x_m[lo:hi].astype(np.float32)
        arrays[key + "_temp"] = out["temperature_k"][lo:hi].astype(np.float32)
        arrays[key + "_bridge"] = out["bridge_n"][lo:hi].astype(np.float32)
        arrays[key + "_t0"] = np.array([lo / fs, a, b])
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUT / f"trace_seed{seed}.npz", **arrays)
    res = {"seed": seed, "until_bar": until_bar, "kernel_speed_m_s": speed, "notes": rows}
    (OUT / f"trace_seed{seed}.json").write_text(
        json.dumps(res, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    return res


# the Méditation's misses in isolation: (name, [(midi, seconds, velocity, stroke)]); the hand
# in third position (its D5 on the A string with the first finger)
CASES = {
    "bar5": [(81, 0.5, 0.3, 1), (69, 0.6, 0.3, 1)],  # A5 (E string) slurred to A4 (D string)
    "bar8": [(83, 0.5, 0.5, 1), (71, 0.6, 0.5, 1)],  # B5 slurred to B4
    "bar11": [(74, 0.5, 0.2, 1), (69, 0.6, 0.2, 2)],  # D5 (A string), a bow change to A4
}
# crossing settings: name -> player constants
SETTINGS = {
    "now": {},
    "cross20": {"CROSS_S": 0.02},
    "cross80": {"CROSS_S": 0.08},
    "lead20": {"CROSS_LEAD_S": 0.02},
    "lead40": {"CROSS_LEAD_S": 0.04},
    # the CNSM motion capture's slurred crossings: 92 ms from 20 to 80 % of the step (a cosine
    # ramp's 20-80 % is 0.41 of it: CROSS_S 0.22 s), the speed kept (mocap_crossings.json)
    "mocap": {"CROSS_S": 0.22, "CROSS_LEAD_S": 0.11},
    "mocap_nolead": {"CROSS_S": 0.22},
    "mocap_q1": {"CROSS_S": 0.18, "CROSS_LEAD_S": 0.09},
    "mocap_late": {"CROSS_S": 0.22, "CROSS_LEAD_S": 0.055},
    # the fingertip's pulp damping the stopped string beside the clamp (engine.Finger), as the
    # Iowa pizzicato's stopped decays need it
    "pulp1": {"PULP_R": 1.0},
    "pulp2": {"PULP_R": 2.0},
    "pulp2+mocap": {"PULP_R": 2.0, "CROSS_S": 0.22, "CROSS_LEAD_S": 0.11},
    # the pulp's loss over the fingertip's contact at the clamp's edge
    "edge1": {"PULP_R": 1.0, "PULP_OFFSET": 0.0, "PULP_WIDTH": 0.012},
    "edge3": {"PULP_R": 3.0, "PULP_OFFSET": 0.0, "PULP_WIDTH": 0.012},
    # the clamp's own damping (Desvages' 30 kg/s, "conjectured")
    "finger_r10": {"FINGER_R": 10.0},
    "finger_r3": {"FINGER_R": 3.0},
    # the stop's own compliance (docs/VIOLIN_PLAN.md "The finger's termination"): a softer
    # clamp absorbs more at low frequencies only, one termination, no second scatterer
    "finger_k1e5": {"FINGER_K": 1.0e5},
    "finger_k7e4": {"FINGER_K": 7.0e4},
    "finger_k5e4": {"FINGER_K": 5.0e4},
    "finger_k5e4_w4": {"FINGER_K": 5.0e4, "FINGER_W": 0.004},
    # S08 Table VI's finger (scripts/violin_finger.py q: tau ratio 0.655, S08 0.661)
    "finger_k1.1e5": {"FINGER_K": 1.1e5},
    "k1.1e5+change_soft": {"FINGER_K": 1.1e5, "CHANGE_ACCEL": 0.0},
    "k1.1e5+change1": {"FINGER_K": 1.1e5, "CHANGE_ACCEL": 1.0},
    "k1.1e5+mocap": {"FINGER_K": 1.1e5, "CROSS_S": 0.22, "CROSS_LEAD_S": 0.11},
    "force1.5": {"CROSS_FORCE": 1.5},
    "speed0.5": {"CROSS_SPEED": 0.5},
    # a bow change re-accelerating at the dynamic's attack (Fig. 4.1's force / acceleration
    # ratio) instead of CHANGE_ACCEL's 3 m/s^2 floor
    "change_soft": {"CHANGE_ACCEL": 0.0},
    "change1": {"CHANGE_ACCEL": 1.0},
    "soft+speed0.5": {"CHANGE_ACCEL": 0.0, "CROSS_SPEED": 0.5},
    "soft+speed0.3": {"CHANGE_ACCEL": 0.0, "CROSS_SPEED": 0.3},
}
LEAD_S = 0.4
_DEFAULTS: dict = {}  # a worker's module defaults, recorded before its first job changes them


def settle_time(dv: np.ndarray, f0: float, vb: np.ndarray, fs: float, win_s: float = 0.01):
    """From the start of ``dv`` (the note's time): the time after which every 20 ms span has
    one slip a period (0.8-1.2) to the end; nan if it never settles. The span holds at least 5.2
    periods (session 14): a regular slip train then counts 5 or 6 in it wherever it falls (0.96,
    1.15); at 2.2 periods (sessions 8-13) a 20 ms span held 3.92 of G3's, and as its phase drifted
    one span held 3 slips, 0.77, so the open G "never settled". From 260 Hz up (20 ms >= 5.2
    periods) unchanged."""
    period = fs / f0
    slip = dv < -2 * np.maximum(np.abs(vb), 1e-3)
    starts = np.flatnonzero(np.diff(slip.astype(int)) == 1)
    n = dv.size
    span = max(int(0.02 * fs), int(5.2 * period))
    step = int(win_s * fs)
    good = []
    for a in range(0, n - span + 1, step):
        k = np.count_nonzero((starts >= a) & (starts < a + span))
        good.append(0.8 <= k / (span / period) <= 1.2)
    good = np.array(good)
    if not good.size or not good[-1]:
        return float("nan")
    bad = np.flatnonzero(~good)
    return float(0.0 if not bad.size else (bad[-1] + 1) * step / fs)


def voice_onset(force: np.ndarray, i0: int, i_sus: int, i_end: int | None = None) -> int:
    """Where a chord's voice starts: the first sample from ``i0`` where its string's bow force
    reaches half its sustained force (the median over ``i_sus``-``i_end``); a rolled chord's
    upper voices start when the bow reaches them, not at the chord's time."""
    f = np.asarray(force)
    seg = f[i_sus:i_end]
    sus = float(np.median(seg)) if seg.size else 0.0
    if sus <= 0:
        return i0
    on = np.flatnonzero(f[i0:] >= 0.5 * sus)
    return i0 + int(on[0]) if on.size else i0


def crossing_run(case: str, setting: str, seed: int) -> dict:
    # a pool worker keeps module state between jobs: every studied constant from its default
    import dataclasses

    import violin_listen as vl

    from varimu.violin import engine as en
    from varimu.violin import player
    from varimu.violin import violin as vn
    from varimu.woodwind.air import Event

    names = {k for st in SETTINGS.values() for k in st if not k.startswith(("PULP_", "FINGER_"))}
    defaults = _DEFAULTS.setdefault("player", {k: getattr(player, k) for k in names})
    for k in names:
        setattr(player, k, SETTINGS[setting].get(k, defaults[k]))
    finger0 = _DEFAULTS.setdefault("finger", vn.FINGER)
    pulp = SETTINGS[setting].get("PULP_R")
    vn.FINGER = finger0 if pulp is None else dataclasses.replace(finger0, pulp_r_n_s_m=pulp)
    for key, field in (("FINGER_R", "r_n_s_m"), ("FINGER_K", "k_n_m"), ("FINGER_W", "width_m")):
        if key in SETTINGS[setting]:
            vn.FINGER = dataclasses.replace(vn.FINGER, **{field: SETTINGS[setting][key]})
    if "PULP_OFFSET" in SETTINGS[setting]:
        vn.FINGER = dataclasses.replace(
            vn.FINGER,
            pulp_offset_m=SETTINGS[setting]["PULP_OFFSET"],
            pulp_width_m=SETTINGS[setting]["PULP_WIDTH"],
        )
    notes = CASES[case]
    t = LEAD_S
    events, strokes, times = [], {}, []
    for m, dur, vel, st in notes:
        events.append(Event(t, m, True, vel))
        events.append(Event(t + dur + 0.01, m, False))
        lo, hi = strokes.get(st, (t, t + dur))
        strokes[st] = (min(lo, t), max(hi, t + dur))
        times.append((t, t + dur))
        t += dur
    events[-1] = Event(t, notes[-1][0], False)
    ctl, plan = player.perform(
        sorted(events, key=lambda e: (e.t_s, e.on)),
        t + 0.3,
        (vn.LENGTH_M,) * 4,
        seed=seed,
        natural=True,
        vibrato=True,
        strokes=sorted(strokes.values()),
        position=4,
    )
    out = vn.simulate(ctl)
    fs = en.FS_SIM
    a, b = times[-1]
    p = plan.notes[-1][2]
    m = notes[-1][0]
    f0 = 440 * 2 ** ((m - 69) / 12)
    i0, i1 = int(a * fs), int(b * fs)
    dv = out["slip"][i0:i1, p.string] * np.sign(ctl.bow_v_m_s[i0:i1] + 1e-12)
    vb = ctl.bow_v_m_s[i0:i1]
    j0 = int((a + min(0.12, 0.4 * (b - a))) * fs)
    motion = vl.classify(
        out["slip"][j0:i1, p.string] * np.sign(ctl.bow_v_m_s[j0:i1]),
        f0,
        float(np.median(np.abs(ctl.bow_v_m_s[j0:i1]))),
        fs,
    )
    # when the bow's force on the new string first passes 10 % of the note's
    fstr = ctl.bow_force_n[i0 - int(0.1 * fs) : i1, p.string]
    land = np.flatnonzero(fstr > 0.1 * np.median(ctl.bow_force_n[j0:i1, p.string]))
    land_s = float(land[0] / fs - 0.1) if land.size else float("nan")
    return {
        "case": case,
        "setting": setting,
        "seed": seed,
        "string": "GDAE"[p.string],
        "finger": p.finger,
        "settle_s": settle_time(dv, f0, vb, fs),
        "land_s": land_s,
        "motion": motion,
    }


MOCAP_EXCERPTS = ("Scale", "Bach", "Mozart", "Glazounov", "Tchaikovsky", "Sibelius")


def inclination(folder: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(t_s, the bow's inclination about the strings in degrees, the bow's speed along the hair
    in m/s) of one take."""
    from varimu.violin import cnsm

    t, m = cnsm.markers(folder)
    b = 0.5 * (m["GstringBridge"] + m["AstringBridge"])
    nut = 0.5 * (m["GstringNut"] + m["AstringNut"])
    u = nut - b
    u /= np.linalg.norm(u, axis=1)[:, None]
    a = m["AstringBridge"] - m["GstringBridge"]
    a -= np.sum(a * u, 1)[:, None] * u
    a /= np.linalg.norm(a, axis=1)[:, None]
    nrm = np.cross(u, a)
    h = m["HairTip"] - m["HairFrog"]
    h /= np.linalg.norm(h, axis=1)[:, None]
    theta = np.degrees(np.arctan2(np.sum(h * nrm, 1), np.sum(h * a, 1)))
    # about the take's own median, so a take near +-180 degrees doesn't wrap
    med = np.degrees(np.angle(np.nanmean(np.exp(1j * np.radians(theta)))))
    theta = (theta - med + 180.0) % 360.0 - 180.0
    v = cnsm.bowing(folder)["v_mm_s"] / 1000.0
    return t, theta, v


def _clusters(theta: np.ndarray, moving: np.ndarray) -> np.ndarray | None:
    """Four strings' inclinations: the peaks of the moving bow's inclination histogram."""
    x = theta[moving & np.isfinite(theta)]
    if x.size < 200:
        return None
    hist, edges = np.histogram(x, bins=np.arange(np.floor(x.min()), np.ceil(x.max()) + 1, 1.0))
    sm = np.convolve(hist, np.ones(5) / 5, "same")
    peaks = [
        i
        for i in range(2, sm.size - 2)
        if sm[i] == max(sm[i - 2 : i + 3]) and sm[i] > 0.02 * sm.max()
    ]
    if len(peaks) < 2:
        return None
    centres = sorted(0.5 * (edges[i] + edges[i + 1]) for i in peaks)
    # merge peaks closer than 6 degrees (one string's spread)
    out = [centres[0]]
    for c in centres[1:]:
        if c - out[-1] < 6.0:
            out[-1] = 0.5 * (out[-1] + c)
        else:
            out.append(c)
    return np.array(out)


def turnarounds(t: np.ndarray, v: np.ndarray, min_stroke_m_s: float = 0.08) -> list[dict]:
    """Bow changes in a bow-speed trace (m/s, signed along the hair): each reversal between
    strokes of at least ``min_stroke_m_s`` (the median speed 100-300 ms either side); its
    turnaround ``t50_s`` (the speed below half the strokes' from the last moment before to the
    first after) and ``t20_s`` (a fifth), and its acceleration out of the turn (the speed's slope
    from 0 to half the new stroke's)."""
    out = []
    sgn = np.sign(v)
    nz = np.flatnonzero(sgn)  # a bow at rest through the turn: the sign either side of it
    sgn = sgn[nz[np.clip(np.searchsorted(nz, np.arange(v.size), side="right") - 1, 0, None)]]
    zc = np.flatnonzero((sgn[1:] * sgn[:-1]) < 0)
    dt = float(np.median(np.diff(t)))
    for i in zc:
        pre = np.abs(v[(t > t[i] - 0.3) & (t < t[i] - 0.1)])
        post = np.abs(v[(t > t[i] + 0.1) & (t < t[i] + 0.3)])
        if pre.size < 3 or post.size < 3:
            continue
        vp, vq = float(np.median(pre)), float(np.median(post))
        if min(vp, vq) < min_stroke_m_s:
            continue
        row = {"t_s": round(float(t[i]), 3), "pre_m_s": round(vp, 3), "post_m_s": round(vq, 3)}
        for frac, key in ((0.5, "t50_s"), (0.2, "t20_s")):
            a = i
            while a > 0 and abs(v[a]) < frac * vp and t[i] - t[a] < 0.5:
                a -= 1
            b = i + 1
            while b < v.size - 1 and abs(v[b]) < frac * vq and t[b] - t[i] < 0.5:
                b += 1
            row[key] = round(float(t[b] - t[a]), 4)
        b = i + 1
        while b < v.size - 1 and abs(v[b]) < 0.5 * vq:
            b += 1
        row["accel_m_s2"] = round(0.5 * vq / max(float(t[b] - t[i]), dt), 2)
        out.append(row)
    return out


def _stats(rows: list[dict]) -> dict:
    out = {"n": len(rows)}
    for k in ("t50_s", "t20_s", "accel_m_s2"):
        v = [r[k] for r in rows]
        if v:
            out[k] = [round(float(q), 4) for q in np.percentile(v, (25, 50, 75))]
    return out


def bow_changes() -> dict:
    """Bow changes of the CNSM's Test Violinist (motion capture, ``cnsm.bowing``'s contact
    speed along the hair) per excerpt, against the model's bow changes in the Méditation's
    controls (seed 2) -> ``bowchanges.json``."""
    import violin_meditation as vm

    from varimu.violin import cnsm, player
    from varimu.violin import engine as en
    from varimu.violin import violin as vn

    res: dict = {"players": {}, "model": {}}
    for folder, _phase, _violin, ex in cnsm.mocap_takes():
        if ex not in MOCAP_EXCERPTS:
            continue
        try:
            b = cnsm.bowing(folder)
        except (KeyError, ValueError):
            continue
        v = b["v_mm_s"] / 1000.0
        ok = np.isfinite(v)
        if ok.mean() < 0.9:
            continue
        t = b["t_s"]
        v = np.interp(t, t[ok], v[ok])
        res["players"].setdefault(ex, []).extend(turnarounds(t, v))
    events, strokes, notes = vm.schedule((3, 15))
    ctl, _plan = player.perform(
        events,
        notes[-1][1] + 0.8,
        (vn.LENGTH_M,) * 4,
        seed=2,
        natural=True,
        vibrato=True,
        strokes=strokes,
    )
    step = 8  # 12 kHz is plenty for 10-100 ms turns
    t = np.arange(ctl.bow_v_m_s.size)[::step] / en.FS_SIM
    res["model"]["Meditation"] = turnarounds(t, ctl.bow_v_m_s[::step])
    summary = {
        "players": {k: _stats(v) for k, v in res["players"].items()},
        "players_all": _stats([r for v in res["players"].values() for r in v]),
        "model": {k: _stats(v) for k, v in res["model"].items()},
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "bowchanges.json").write_text(
        json.dumps({"summary": summary, **res}, indent=1) + "\n", encoding="utf-8"
    )
    return summary


def mocap_crossings() -> dict:
    from varimu.violin import cnsm

    rows = []
    for folder, _phase, _violin, ex in cnsm.mocap_takes():
        if ex not in MOCAP_EXCERPTS:
            continue
        try:
            t, theta, v = inclination(folder)
        except (KeyError, ValueError):
            continue
        ok = np.isfinite(theta) & np.isfinite(v)
        if ok.mean() < 0.9:
            continue
        theta = np.interp(t, t[ok], theta[ok])
        v = np.interp(t, t[ok], v[ok])
        dt = float(np.median(np.diff(t)))
        cen = _clusters(theta, np.abs(v) > 0.05)
        if cen is None or len(cen) < 2:
            continue
        mids = 0.5 * (cen[1:] + cen[:-1])
        for j, mid in enumerate(mids):
            above = theta > mid
            for i in np.flatnonzero(np.diff(above.astype(int)) != 0):
                lo, hi = cen[j], cen[j + 1]
                # the step: from within 25 % of one centre to within 25 % of the next
                w = int(round(0.25 / dt))
                seg = theta[max(i - w, 0) : i + w]
                if (
                    seg.size < 2 * w
                    or not (seg.min() < lo + 0.25 * (hi - lo))
                    or not (seg.max() > hi - 0.25 * (hi - lo))
                ):
                    continue
                f = (seg - lo) / (hi - lo)
                if theta[i + 1] < theta[i]:
                    f = 1 - f
                k20 = np.flatnonzero(f < 0.2)
                k80 = np.flatnonzero(f > 0.8)
                c = w
                a20 = k20[k20 < c]
                b80 = k80[k80 > c]
                if not a20.size or not b80.size:
                    continue
                dur = (b80[0] - a20[-1]) * dt
                n80 = int(round(0.08 / dt))
                near = v[max(i - n80, 0) : i + n80 + 1]
                slurred = bool(np.all(near > 0.02) or np.all(near < -0.02))
                n1, n2 = int(round(0.1 / dt)), int(round(0.2 / dt))
                around = np.concatenate([v[max(i - n2, 0) : max(i - n1, 0)], v[i + n1 : i + n2]])
                if around.size < 4:
                    continue
                ref = float(np.mean(np.abs(around)))
                n20 = max(int(round(0.02 / dt)), 1)
                at = float(np.min(np.abs(v[max(i - n20, 0) : i + n20 + 1])))
                rows.append(
                    {
                        "take": folder,
                        "excerpt": ex,
                        "t_s": round(float(t[i]), 3),
                        "strings": f"{j}-{j + 1}",
                        "slurred": slurred,
                        "duration_s": round(float(dur), 4),
                        "speed_m_s": round(at, 4),
                        "stroke_speed_m_s": round(ref, 4),
                        "speed_ratio": round(at / ref, 3) if ref > 0.05 else None,
                    }
                )
    sl = [r for r in rows if r["slurred"] and r["speed_ratio"] is not None]
    summary = {
        "crossings": len(rows),
        "slurred": len(sl),
        "slurred_speed_ratio_median": round(float(np.median([r["speed_ratio"] for r in sl])), 3)
        if sl
        else None,
        "slurred_speed_ratio_quartiles": [
            round(float(q), 3) for q in np.percentile([r["speed_ratio"] for r in sl], [25, 75])
        ]
        if sl
        else None,
        "slurred_duration_s_median": round(float(np.median([r["duration_s"] for r in sl])), 4)
        if sl
        else None,
        "slurred_duration_s_quartiles": [
            round(float(q), 4) for q in np.percentile([r["duration_s"] for r in sl], [25, 75])
        ]
        if sl
        else None,
        "all_duration_s_median": round(float(np.median([r["duration_s"] for r in rows])), 4)
        if rows
        else None,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "mocap_crossings.json").write_text(
        json.dumps({"summary": summary, "crossings": rows}, indent=1) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return summary


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["trace", "crossing", "mocap", "bowchange"])
    ap.add_argument("--seeds", type=int, nargs="+", default=[1, 2])
    ap.add_argument("--until", type=int, default=11)
    ap.add_argument("--settings", nargs="+", default=list(SETTINGS))
    ap.add_argument("--workers", type=int, default=7)
    args = ap.parse_args()
    if args.what == "mocap":
        print(json.dumps(mocap_crossings(), indent=1))
        return
    if args.what == "bowchange":
        print(json.dumps(bow_changes(), indent=1))
        return
    if args.what == "crossing":
        jobs = [(c, st, sd) for c in CASES for st in args.settings for sd in args.seeds]
        with ProcessPoolExecutor(args.workers) as ex:
            rows = list(ex.map(crossing_run, *zip(*jobs, strict=True)))
        OUT.mkdir(parents=True, exist_ok=True)
        path = OUT / "crossing.json"
        old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
        keep = [r for r in old if (r["case"], r["setting"], r["seed"]) not in set(jobs)]
        path.write_text(json.dumps(keep + rows, indent=1) + "\n", encoding="utf-8", newline="\n")
        for st in args.settings:
            line = []
            for c in CASES:
                rs = [r for r in rows if r["case"] == c and r["setting"] == st]
                ts = [r["settle_s"] for r in rs]
                line.append(
                    f"{c}: "
                    + " ".join("--" if t != t else f"{1000 * t:.0f}" for t in ts)
                    + " ("
                    + "".join(r["motion"][0].upper() for r in rs)
                    + ")"
                )
            print(f"{st:10s}", " | ".join(line))
        return
    if args.what == "trace":
        with ProcessPoolExecutor(len(args.seeds)) as ex:
            for res in ex.map(trace, args.seeds, [args.until] * len(args.seeds)):
                print("seed", res["seed"])
                for r in res["notes"]:
                    print(
                        f"  bar {r['bar']} b{r['beat']} {r['midi']} f{r['finger']} "
                        f"{r['motion']:10s} F {r['force_n']} v {r['speed_m_s']} "
                        f"beta {r['beta']} T {r['temp_k']} from {r['from']} "
                        f"new_stroke {r['new_stroke']} legato {r['legato']}"
                    )
                    print("     slips/period per 50 ms:", r["slips_per_period_50ms"])


if __name__ == "__main__":
    main()
