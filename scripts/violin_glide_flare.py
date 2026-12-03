"""A slide through G5 (docs/VIOLIN_PLAN.md "The G5 slide flare"): does a real violin's sound burst
above 3 kHz as a slide's pitch passes the open G's 4th harmonic (G5, 783 Hz), as the model's does
(+10 dB, the Air with slides at 40.94 s)?

One measure on both: the sound's pitch frame by frame (YIN, 10 ms hop), its energy above 3 kHz in
2 ms frames over the median within +-50 ms (``violin_ticks``' excess), read along each glide (where
the pitch moves faster than ``GLIDE_ST_S``) by the pitch's distance from a coincidence (G5, and the
other open strings' harmonics, for a control). The reference: the Philharmonia violinist's arco
glissandi (``real instrument samples/Philharmonia strings/violin/*arco-glissando*``, 21 phrases,
mp3 at 44.1 kHz, a room); the model: any takes' ``_signals.npz``.

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_glide_flare.py reference
    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_glide_flare.py take STEM [STEM ...]

-> reports/violin/glide_flare/{reference,takes}.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.signal import butter, resample_poly, sosfiltfilt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "reports" / "violin" / "glide_flare"
G5_HZ = 440 * 2 ** (10 / 12)  # the open G's 4th harmonic, 783.99 Hz
OPEN_HZ = [196.0, 293.66, 440.0, 659.26]  # G3 D4 A4 E5
GLIDE_ST_S = 4.0  # semitones a second: a frame is gliding above this
NEAR_C = 30.0  # cents: a frame is at a coincidence within this
FS = 48_000.0  # both analysed at this rate


def yin(x: np.ndarray, fs: float, fmin=170.0, fmax=2500.0, hop_s=0.01, win_s=0.03, thr=0.15):
    """(times, f0 Hz or nan): YIN's cumulative-mean difference, its first dip under ``thr``,
    refined parabolically (de Cheveigné & Kawahara 2002)."""
    w, hop = int(win_s * fs), int(hop_s * fs)
    tmax = int(fs / fmin)
    n = (x.size - w - tmax) // hop
    if n <= 0:
        return np.zeros(0), np.zeros(0)
    idx = np.arange(n) * hop
    frames = np.stack([x[i : i + w + tmax] for i in idx])
    nf = 1 << int(np.ceil(np.log2(w + tmax)))
    a = np.fft.rfft(frames, nf)
    b = np.fft.rfft(frames[:, :w], nf)
    corr = np.fft.irfft(a * np.conj(b), nf)[:, : tmax + 1]
    e = np.cumsum(frames**2, axis=1)
    energy0 = e[:, w - 1]
    lag = np.arange(tmax + 1)
    shifted = e[:, w - 1 + lag] - np.concatenate([np.zeros((n, 1)), e[:, lag[1:] - 1]], axis=1)
    d = energy0[:, None] + shifted - 2 * corr
    d[:, 0] = 0
    cm = d[:, 1:] / (np.cumsum(d[:, 1:], axis=1) / np.arange(1, tmax + 1) + 1e-30)
    cm = np.concatenate([np.ones((n, 1)), cm], axis=1)
    tmin = int(fs / fmax)
    f0 = np.full(n, np.nan)
    for k in range(n):
        c = cm[k]
        below = np.flatnonzero(c[tmin:] < thr)
        if not below.size:
            continue
        j = tmin + below[0]
        while j + 1 < c.size and c[j + 1] < c[j]:
            j += 1
        if 1 <= j < c.size - 1:
            den = c[j - 1] - 2 * c[j] + c[j + 1]
            jj = j + (0.5 * (c[j - 1] - c[j + 1]) / den if den else 0.0)
        else:
            jj = j
        f0[k] = fs / jj
    return (idx + w / 2) / fs, f0


def hf_excess(x: np.ndarray, fs: float):
    """(times, excess dB, level dB): ``violin_ticks``' measure, the 3 kHz high-passed energy per
    2 ms over the median of the frames within +-50 ms."""
    h = sosfiltfilt(butter(4, 3000, "hp", fs=fs, output="sos"), x)
    fr = int(0.002 * fs)
    m = x.size // fr
    e = 10 * np.log10(np.mean(h[: m * fr].reshape(m, fr) ** 2, axis=1) + 1e-30)
    w = 25
    ref = np.array([np.median(e[max(0, i - w) : i + w + 1]) for i in range(m)])
    return (np.arange(m) + 0.5) * fr / fs, e - ref, e


def coincidences() -> dict[str, float]:
    """The open strings' harmonics a slide may pass (2nd-6th), by name."""
    names = "GDAE"
    out = {}
    for s, f in zip(names, OPEN_HZ, strict=True):
        for k in range(2, 7):
            if 500 < f * k < 2000:
                out[f"{s}x{k}"] = f * k
    return out


def glide_frames(x: np.ndarray, fs: float, t0=None, t1=None) -> list[dict]:
    """Every gliding 10 ms frame: its pitch, the nearest coincidence and its distance (cents), the
    largest HF excess within it."""
    t, f0 = yin(x, fs)
    th, ex, lev = hf_excess(x, fs)
    loud = lev > np.max(lev) - 50
    semis = 12 * np.log2(f0 / 440.0)
    rate = np.gradient(semis, t) if t.size > 2 else np.zeros_like(t)
    co = coincidences()
    out = []
    for k in range(1, t.size - 1):
        if not np.isfinite(semis[k - 1 : k + 2]).all() or abs(rate[k]) < GLIDE_ST_S:
            continue
        if t0 is not None and not t0 <= t[k] <= t1:
            continue
        sel = (th >= t[k] - 0.005) & (th < t[k] + 0.005) & loud
        if not sel.any():
            continue
        cents = {nm: 1200 * np.log2(f0[k] / f) for nm, f in co.items()}
        near = min(cents, key=lambda nm: abs(cents[nm]))
        out.append(
            {
                "t_s": round(float(t[k]), 3),
                "f0_hz": round(float(f0[k]), 1),
                "rate_st_s": round(float(rate[k]), 1),
                "near": near,
                "cents": round(float(cents[near]), 1),
                "g5_cents": round(float(1200 * np.log2(f0[k] / G5_HZ)), 1),
                "excess_db": round(float(ex[sel].max()), 1),
            }
        )
    return out


def summarize(frames: list[dict]) -> dict:
    def stats(sel):
        e = np.array([f["excess_db"] for f in sel])
        if not e.size:
            return {"frames": 0}
        return {
            "frames": int(e.size),
            "median_db": round(float(np.median(e)), 1),
            "p90_db": round(float(np.percentile(e, 90)), 1),
            "max_db": round(float(e.max()), 1),
            "share_over_6db": round(float(np.mean(e > 6)), 3),
        }

    at_g5 = [f for f in frames if abs(f["g5_cents"]) <= NEAR_C]
    at_other = [f for f in frames if abs(f["cents"]) <= NEAR_C and f["near"] != "Gx4"]
    away = [f for f in frames if abs(f["cents"]) > 2 * NEAR_C]
    return {"at_G5": stats(at_g5), "at_other_coincidences": stats(at_other), "away": stats(away)}


def reference() -> dict:
    from varimu.violin import philharmonia as ph

    out, every = {}, []
    for smp in ph.samples(technique="arco-glissando"):
        f = smp.path
        x, fs = ph.load(smp)
        x = resample_poly(x, int(FS), int(fs)) if fs != FS else x
        fr = glide_frames(x, FS)
        every += [dict(r, file=f.name) for r in fr]
        lo = min((r["f0_hz"] for r in fr), default=None)
        hi = max((r["f0_hz"] for r in fr), default=None)
        out[f.name] = {
            "glide_frames": len(fr),
            "f0_range_hz": [lo, hi],
            "crosses_g5": bool(fr) and lo < G5_HZ < hi,
            **summarize(fr),
            "near_g5": [r for r in fr if abs(r["g5_cents"]) <= NEAR_C],
        }
    out["_all"] = summarize(every)
    return out


def take(stem: Path, t0=None, t1=None) -> dict:
    sig = np.load(str(stem) + "_signals.npz")
    x = sig["radiated"].astype(float)
    x = resample_poly(x, 1, 2)  # the engine's 96 kHz -> 48 kHz
    fr = glide_frames(x, FS, t0, t1)
    return {
        **summarize(fr),
        "near_g5": [r for r in fr if abs(r["g5_cents"]) <= NEAR_C],
        "bursts_over_6db": [r for r in fr if r["excess_db"] > 6],
    }


# Portamento (session 24, the handoff's item 4: a real fast portamento with its top octaves). One
# measure on the CNSM soloist and the takes: at each change between connected notes a leap apart
# (CHANGE_MIN semitones or more, a gap under CHANGE_GAP_S), the pitch across it by the harmonic sum
# (``align.glide_track``, the tracker Elman's slides were read with: YIN loses a slide's fast end)
# and its 25-75 % glide time; a slide takes SLIDE_MIN_S or more (Elman's criterion,
# ``violin_elman.py slides``), a plain change less. Read on each: the HF excess (``hf_excess``)
# over the slide's 25-75 % (its fastest part) and its speed there (the half interval over it);
# a plain change's within +-PLAIN_WIN_S of its onset.
CHANGE_MIN = 2
CHANGE_GAP_S = 0.05
SLIDE_MIN_S = 0.06
PLAIN_WIN_S = 0.02


def _glide_window(t, semis, interval):
    """(t25, t75, peak st/s) as ``align.glide_time`` reads it (a 15 ms median), or None."""
    if t.size < 5:
        return None
    dt = t[1] - t[0]
    w = max(int(round(0.015 / dt)), 1)
    y = np.array([np.median(semis[max(i - w, 0) : i + w + 1]) for i in range(semis.size)])
    u = y / interval
    above = np.flatnonzero(u >= 0.75)
    if above.size == 0:
        return None
    i75 = int(above[0])
    below = np.flatnonzero(u[:i75] <= 0.25)
    if below.size == 0:
        return None
    i25 = int(below[-1])
    v = np.abs(np.diff(y[i25 : i75 + 1])) / dt
    return float(t[i25]), float(t[i75]), float(v.max()) if v.size else 0.0


def changes(x, fs, notes, tuning=0.0) -> list[dict]:
    """``notes``: [(t0, t1, midi)] in time order; each leap between connected notes, measured."""
    from varimu.violin import align

    th, ex, _lev = hf_excess(x, fs)

    def excess(a, b):
        sel = (th >= a) & (th <= b)
        return round(float(ex[sel].max()), 1) if sel.any() else None

    out = []
    for (a0, a1, ma), (b0, b1, mb) in zip(notes, notes[1:], strict=False):
        if abs(mb - ma) < CHANGE_MIN or b0 - a1 > CHANGE_GAP_S:
            continue
        t, semis = align.glide_track(
            x, fs, int(ma), int(mb), tuning, max(a0 + 0.02, b0 - 0.3), min(b1 - 0.01, b0 + 0.25)
        )
        gw = _glide_window(t, semis, mb - ma)
        row = {"t_s": round(float(b0), 3), "from": int(ma), "to": int(mb), "interval": int(mb - ma)}
        if gw is not None and gw[1] - gw[0] >= SLIDE_MIN_S:
            row.update(
                kind="slide",
                glide_s=round(gw[1] - gw[0], 3),
                t25_s=round(gw[0], 3),
                speed_st_s=round(0.5 * abs(mb - ma) / (gw[1] - gw[0]), 1),
                excess_db=excess(gw[0], gw[1]),
            )
        else:
            row.update(
                kind="plain",
                glide_s=None if gw is None else round(gw[1] - gw[0], 3),
                excess_db=excess(b0 - PLAIN_WIN_S, b0 + PLAIN_WIN_S),
            )
        out.append(row)
    return out


def _changes_summary(rows) -> dict:
    def st(vals):
        v = np.array([x for x in vals if x is not None])
        if not v.size:
            return {"n": 0}
        return {
            "n": int(v.size),
            "median": round(float(np.median(v)), 1),
            "p90": round(float(np.percentile(v, 90)), 1),
            "max": round(float(v.max()), 1),
        }

    sl = [r for r in rows if r["kind"] == "slide"]
    return {
        "slides_excess_db": st([r["excess_db"] for r in sl]),
        "fast_slides_excess_db": st([r["excess_db"] for r in sl if r["speed_st_s"] >= 30]),
        "slides_glide_s": st([r["glide_s"] for r in sl]),
        "slides_speed_st_s": st([r["speed_st_s"] for r in sl]),
        "plain_excess_db": st([r["excess_db"] for r in rows if r["kind"] == "plain"]),
    }


def portamento_reference(excerpts=("Glazounov", "Sibelius")) -> dict:
    """The CNSM soloist's Phase 1 takes (one channel, 44.1 kHz, the top octaves there) at his
    tracked notes (``reports/violin/vibrato_rules/notes.json``), by excerpt and take."""
    from varimu.violin import cnsm

    tracked = json.loads((ROOT / "reports/violin/vibrato_rules/notes.json").read_bytes())
    out = {}
    for exn in excerpts:
        every = []
        for folder, phase, _v, _e in cnsm.mocap_takes(exn):
            if phase != "Phase 1":
                continue
            take_no = folder.split("/")[-1]
            violin = folder.split("/")[2]
            ns = sorted(
                (
                    n
                    for n in tracked
                    if n.get("excerpt") == exn
                    and n.get("violin") == violin
                    and str(n.get("take")) == take_no
                    and str(n.get("phase")) == "1"
                ),
                key=lambda n: n["t0"],
            )
            au = cnsm.mocap_audio(folder)
            if au is None or not ns:
                continue
            x, fs = au
            x = resample_poly(x, int(FS) // 300, int(fs) // 300) if fs != FS else x
            rows = changes(
                x, FS, [(n["t0"], n["t1"], n["midi"]) for n in ns], ns[0]["tuning_cents"]
            )
            key = "/".join(folder.split("/")[2:])
            out[key] = {**_changes_summary(rows), "changes": rows}
            every += [dict(r, take=key) for r in rows]
        out[f"_{exn}"] = _changes_summary(every)
    return out


def portamento_takes(stems) -> dict:
    out = {}
    for s in stems:
        sig = np.load(str(s) + "_signals.npz")
        x = resample_poly(sig["radiated"].astype(float), 1, 2)
        nt = json.loads(Path(str(s) + ".json").read_bytes())["note_times"]
        rows = changes(x, FS, [(n["t"], n["end"], n["midi"]) for n in nt])
        out[Path(s).name] = {**_changes_summary(rows), "changes": rows}
    return out


# probes: one expressive slide on the A string between two notes (MIDI, place offset, finger,
# hand position), slurred or with a bow change at its arrival
PROBES = {
    # through G5, the Air's bar 8 as planned: A5 4th finger, the hand 5 down, C5 on the 2nd
    "A5-C5": ((81, 12, 4, 6), (72, 3, 2, 1)),
    # the same hand travel under G5: F5 -> C5 on the 2nd finger
    "F5-C5": ((77, 8, 2, 6), (72, 3, 2, 1)),
    # above G5: C6 -> A5 on the 2nd, the hand 3 down
    "C6-A5": ((84, 15, 2, 13), (81, 12, 2, 10)),
    # through G5, the Air's bar 5 as planned: A5 4th, the hand 3 down, D5 on the 2nd
    "A5-D5": ((81, 12, 4, 6), (74, 5, 2, 3)),
}


def probe(
    name: str,
    slurred: bool,
    seed: int,
    vel: float = 0.4,
    slide: bool = True,
    width_m=None,
    sets: tuple = (),
) -> dict:
    """One probe's take (``PROBES``): the HF excess at each 2 ms near the slide, its pitch.
    ``width_m``: the finger's contact width for this job (a study; the default reset first, pool
    workers keep module state)."""
    import dataclasses

    from varimu.violin import player
    from varimu.violin import violin as vn

    vn.FINGER = dataclasses.replace(vn.FINGER, width_m=0.008 if width_m is None else width_m)
    for k, v in STUDIED.items():  # every studied player constant from its default, then this job's
        setattr(player, k, v)
    for k, v in sets:
        setattr(player, k, v)
    from varimu.violin.engine import FS_SIM
    from varimu.woodwind.air import Event

    (m0, o0, f0_, b0), (m1, o1, f1_, b1) = PROBES[name]
    p0, p1 = player.Place(2, f0_, o0, b0), player.Place(2, f1_, o1, b1)
    t0, t1, t2 = 0.2, 1.2, 2.0
    events = [
        Event(t0, m0, True, vel),
        Event(t1, m1, True, vel),
        Event(t1 + 0.01, m0, False),
        Event(t2, m1, False),
    ]
    strokes = [(t0, t2)] if slurred else [(t0, t1), (t1, t2)]
    ctl, plan = player.perform(
        events,
        t2 + 0.5,
        (vn.LENGTH_M,) * 4,
        seed=seed,
        natural=True,
        vibrato=True,
        strokes=strokes,
        fingering=[(t0, m0, p0), (t1, m1, p1)],
        slides=[t1] if slide else None,
    )
    out = vn.simulate(ctl)
    x = resample_poly(out["radiated"].astype(float), int(FS), int(FS_SIM))
    th, ex, lev = hf_excess(x, FS)
    t, f0 = yin(x, FS)
    win = (th > t1 - 0.35) & (th < t1 + 0.15)
    k = int(np.flatnonzero(win)[np.argmax(ex[win])])
    j = int(np.argmin(np.abs(t - th[k])))
    return {
        "probe": name,
        "finger_width_m": vn.FINGER.width_m,
        "sets": dict(sets),
        "slurred": slurred,
        "slide": slide,
        "seed": seed,
        "max_excess_db": round(float(ex[k]), 1),
        "at_s_from_arrival": round(float(th[k] - t1), 4),
        "f0_there_hz": None if not np.isfinite(f0[j]) else round(float(f0[j]), 1),
        "slide_start_s": None if not plan.slides else round(next(iter(plan.slides.values())), 4),
    }


# the player constants a probe may set (``--set``), at their defaults
STUDIED = {"SLIDE_S": 0.24, "SLIDE_LEAD": 0.5, "SLIDE_PRESS": 0.35, "BOW_X_GLIDE_S": 0.05}


def _probe_job(a):
    return probe(*a)


def _sets(text: str) -> tuple:
    return tuple((k, float(v)) for k, v in (kv.split("=") for kv in text.split(",") if kv))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("reference")
    tk = sub.add_parser("take")
    tk.add_argument("stems", nargs="+")
    pr = sub.add_parser("probe")
    pr.add_argument("--seeds", type=int, nargs="*", default=[1, 2])
    pr.add_argument("--only", nargs="*", default=None)
    pr.add_argument("--widths", type=float, nargs="*", default=[None])
    pr.add_argument("--bowing", nargs="*", default=["slur", "change"])
    pr.add_argument("--name", default="probes")
    pr.add_argument("--set", nargs="*", default=[""], help="variants: K=V,K=V (player constants)")
    po = sub.add_parser("portamento")
    po.add_argument("--takes", nargs="*", default=[], help="take stems (else the CNSM soloist)")
    po.add_argument("--name", default=None)
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if args.cmd == "portamento":
        res = portamento_takes(args.takes) if args.takes else portamento_reference()
        name = args.name or ("portamento_takes" if args.takes else "portamento_reference")
        (OUT / f"{name}.json").write_text(
            json.dumps(res, indent=1) + "\n", encoding="utf-8", newline="\n"
        )
        for k, v in res.items():
            print(k, {kk: v[kk] for kk in v if kk != "changes"})
        return
    if args.cmd == "probe":
        from concurrent.futures import ProcessPoolExecutor

        jobs = [
            (nm, bw == "slur", sd, 0.4, sl, w, _sets(st))
            for nm in args.only or PROBES
            for bw in args.bowing
            for sl in (True, False)
            for sd in args.seeds
            for w in args.widths
            for st in args.set
        ]
        with ProcessPoolExecutor(4) as ex:
            res = list(ex.map(_probe_job, jobs))
        for r in res:
            print(r)
        (OUT / f"{args.name}.json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
        return
    if args.cmd == "reference":
        res = reference()
        name = "reference.json"
    else:
        res = {Path(s).name: take(Path(s)) for s in args.stems}
        name = "takes.json"
    (OUT / name).write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8", newline="\n")
    for k, v in res.items():
        if k == "_all":
            print("ALL", {kk: v[kk] for kk in ("at_G5", "at_other_coincidences", "away")})
            continue
        print(k, v.get("f0_range_hz"), v.get("crosses_g5"), v["at_G5"], v["away"])


if __name__ == "__main__":
    main()
