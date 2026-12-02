"""The radiation's anchor dynamic and the dynamic range (docs/VIOLIN_SOFT_HANDOFF.md "Not done",
docs/VIOLIN_PLAN.md "Soft playing"): at which dynamic were the CNSM scales played, which the
radiation law is fitted to, and does the model's level follow its bowing as a real violin's?

- ``bowing``: the CNSM motion capture (the Test Violinist, every take): the bow's speed and
  distance from the bridge per excerpt, and for the scales v / beta, the ratio that sets the
  string's amplitude (Schoonderwaldt's KTH thesis 2009, Fig. 2.16: sound level 20 dB per decade
  of v / beta, R^2 0.90), against his players' per dynamic (Fig. 2.14). beta is relative to the
  vibrating length (his "0.03 (7 mm)": a stopped fourth, 246 mm): Phase 1's takes have audio,
  whose pitch gives each frame's stopped length (first position: the highest open string at or
  below the note).
- ``spectra``: the CNSM scales' third octaves (each violin, re 400-1300 Hz) against the Iowa
  violin's pp / mf / ff over the same notes (G3-G6, the chromatic files): where the scales sit
  on Iowa's brightness ladder (another violin in another room: an estimate).
- ``ladder``: the model's held notes per string (a fourth above each open string, Schoonderwaldt's
  note, and the open strings) at pp / mf / f / ff from keys, against Iowa's same notes and
  strings: third octaves 2.5-10 kHz re 400-1250 Hz and the level at 1 m (Iowa through its one
  constant, ``violin_listen.IOWA_PA_PER_UNIT``), and the model's v / beta per dynamic.

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_anchor.py bowing|spectra|ladder
        [--workers 14] [--tag NAME]   (VIOLIN_REUSE=1: the ladder from its cached runs)

-> reports/violin/soft/anchor_<study>[_<tag>].json
"""

from __future__ import annotations

import argparse
import json
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "violin" / "soft"

# Schoonderwaldt's thesis Fig. 2.14 (half notes, the D / A / E strings' mean, as
# player.DYNAMICS_POINTS): v (m/s), beta (re the vibrating length) -> v / beta (m/s)
FIG_2_14 = {"pp": (0.18, 0.18), "mf": (0.28, 0.12), "f": (0.30, 0.075)}
OPEN_MIDI = (55, 62, 69, 76)


def _vib_length_mm(midi: np.ndarray, open_mm: float) -> np.ndarray:
    """The stopped length in first position: the highest open string at or below the note."""
    out = np.full(midi.shape, np.nan)
    for o in OPEN_MIDI:
        k = midi >= o - 0.5
        out[k] = open_mm * 2.0 ** (-(midi[k] - o) / 12)
    return out


def bowing_take(folder: str) -> dict:
    from varimu.violin import cnsm
    from varimu.woodwind.air import yin_track

    b = cnsm.bowing(folder)
    t, x, v, gap = b["t_s"], b["x_mm"], b["v_mm_s"], b["gap_mm"]
    length = float(np.nanmedian(b["length_mm"]))
    ok = np.isfinite(v) & np.isfinite(x) & (np.abs(v) > 50)
    # the bow on the string: within 6 mm of the take's closest approaches (the markers' offset)
    if np.any(ok):
        ok &= gap < np.nanpercentile(gap[ok], 20) + 6
    res = {
        "folder": folder,
        "seconds": float(t[-1]),
        "length_mm": length,
        "bowing_share": float(ok.mean()),
        "x_mm_median": float(np.median(x[ok])) if ok.any() else None,
        "v_cm_s_median": float(np.median(np.abs(v[ok])) / 10) if ok.any() else None,
        "v_over_x_per_s_median": float(np.median(np.abs(v[ok]) / x[ok])) if ok.any() else None,
    }
    audio = cnsm.mocap_audio(folder)
    if audio is not None and ok.any():
        y, fs = audio
        tt, f0, _ = yin_track(y, fs, fmin=180.0, fmax=1800.0, frame_s=0.04, hop_s=1 / 120)
        voiced = np.isfinite(f0)
        midi = np.full(f0.shape, np.nan)
        midi[voiced] = 69 + 12 * np.log2(f0[voiced] / 440.0)
        lv = _vib_length_mm(midi, length)
        # the audio and the capture are taken to start together; the medians don't need a
        # tight alignment: v / beta from frames voiced and bowing at once
        n = min(lv.size, ok.size)
        both = ok[:n] & np.isfinite(lv[:n])
        vb = np.abs(v[:n][both]) * lv[:n][both] / x[:n][both] / 1000
        res.update(
            {
                "voiced_share": float(voiced.mean()),
                "midi_range": [float(np.nanpercentile(midi, 5)), float(np.nanpercentile(midi, 95))],
                "vibrating_mm_median": float(np.nanmedian(lv)),
                "beta_median": float(np.median(x[:n][both] / lv[:n][both])) if both.any() else None,
                "v_over_beta_m_s_median": float(np.median(vb)) if both.any() else None,
                "v_over_beta_m_s_p25_p75": np.percentile(vb, [25, 75]).tolist()
                if both.any()
                else None,
            }
        )
    return res


def bowing(workers: int) -> dict:
    from varimu.violin import cnsm

    takes = cnsm.mocap_takes()
    with ProcessPoolExecutor(workers) as ex:
        res = list(ex.map(bowing_take, [f for f, *_ in takes]))
    by = {}
    for (_f, phase, violin, ex), r in zip(takes, res, strict=True):
        by.setdefault(f"{phase}/{violin}", {}).setdefault(ex, []).append(r)
    ladder = {k: v / b for k, (v, b) in FIG_2_14.items()}
    summary = {"fig_2_14_v_over_beta_m_s": ladder, "sessions": by}
    scales = [r for v in by.values() for r in v.get("Scale", []) if r.get("v_over_beta_m_s_median")]
    summary["scale_v_over_beta_m_s"] = [r["v_over_beta_m_s_median"] for r in scales]
    for k, sess in by.items():
        print(k)
        for ex, rs in sorted(sess.items()):
            line = "   ".join(
                f"x {r['x_mm_median']:.0f} mm v {r['v_cm_s_median']:.0f} cm/s"
                + (
                    f" v/beta {r['v_over_beta_m_s_median']:.2f} m/s (beta {r['beta_median']:.3f})"
                    if r.get("v_over_beta_m_s_median")
                    else f" v/x {r['v_over_x_per_s_median']:.1f}/s"
                )
                for r in rs
                if r["x_mm_median"] is not None
            )
            print(f"  {ex:16s} {line}")
    print("Fig. 2.14 v/beta (m/s):", {k: round(v, 2) for k, v in ladder.items()})
    return summary


THIRDS = (2500, 3150, 4000, 5000, 6300, 8000, 10000)


def spectra(_workers: int) -> dict:
    import sys

    sys.path.insert(0, str(ROOT / "scripts"))
    import soundfile as sf
    import violin_radiation_fit as rf

    from varimu.violin import cnsm
    from varimu.violin import reference as ref

    bands = rf.BANDS_HZ
    out = {"bands_hz": bands.round(1).tolist()}
    for violin in cnsm.VIOLINS:
        m, s, n = rf.cnsm_ltas(violin)
        out[f"cnsm_{violin}"] = {
            "db": m.round(2).tolist(),
            "spread_db": s.round(2).tolist(),
            "n": n,
        }
    for dyn in ("pp", "mf", "ff"):
        acc = []
        for p in sorted(ref.ROOT.glob(f"{ref.PREFIX}.{dyn}.sul*.aiff")):
            x, fs = sf.read(p)
            acc.append(rf.recording_ltas(x if x.ndim == 1 else x.mean(axis=1), fs))
        out[f"iowa_{dyn}"] = {"db": np.mean(acc, axis=0).round(2).tolist(), "n": len(acc)}
    idx = [int(np.argmin(np.abs(bands - c))) for c in THIRDS]
    print("third octaves re 400-1300 Hz:", THIRDS)
    for k, v in out.items():
        if k == "bands_hz":
            continue
        print(f"  {k:16s} " + " ".join(f"{v['db'][i]:6.1f}" for i in idx))
    # where each CNSM violin sits on Iowa's ladder: a dynamic index 0 pp, 1 mf, 2 ff per band
    # (linear in dB between Iowa's levels), and the mean over 4-10 kHz
    hi = [i for i, c in zip(idx, THIRDS, strict=True) if c >= 4000]
    lad = np.array([[out[f"iowa_{d}"]["db"][i] for i in hi] for d in ("pp", "mf", "ff")])
    for violin in cnsm.VIOLINS:
        y = np.array([out[f"cnsm_{violin}"]["db"][i] for i in hi])
        pos = []
        for j in range(len(hi)):
            col = lad[:, j]
            pos.append(
                float(np.interp(y[j], col, [0, 1, 2])) if np.all(np.diff(col) > 0) else np.nan
            )
        out[f"cnsm_{violin}"]["iowa_dynamic_index_4_10k"] = pos
        print(f"  {violin}: Iowa dynamic index (0 pp, 1 mf, 2 ff) at 4-10 kHz", np.round(pos, 2))
    return out


LADDER_NOTES = {"G": (55, 60), "D": (62, 67), "A": (69, 74), "E": (76, 81)}
LADDER_VELOCITIES = {"pp": 0.2, "mf": 0.5, "f": 0.7, "ff": 0.9}
HOLD = (0.2, 3.2)  # key down, key up (s)


def _ladder_run(args: tuple[str, int, str, float, int]) -> dict:
    import sys

    sys.path.insert(0, str(ROOT / "scripts"))
    import violin_listen as vl
    from scipy import signal

    from varimu.invented import common
    from varimu.violin import engine as en
    from varimu.violin import player
    from varimu.violin import violin as vn
    from varimu.violin.playback import spl_db
    from varimu.woodwind.air import Event

    string, midi, dyn, vel, seed = args
    ev = [Event(HOLD[0], midi, True, vel), Event(HOLD[1], midi, False)]
    ctl, plan = player.perform(ev, HOLD[1] + 0.6, (vn.LENGTH_M,) * 4, seed=seed, vibrato=False)
    out = vn.simulate(ctl)
    fs = en.FS_SIM
    a, b = int(1.4 * fs), int(3.0 * fs)
    p = out["radiated"][a:b]
    s = plan.notes[0][2].string
    vb = float(np.median(np.abs(ctl.bow_v_m_s[a:b])))
    regime = vl.classify(
        out["slip"][a:b, s] * np.sign(ctl.bow_v_m_s[a:b]), 440 * 2 ** ((midi - 69) / 12), vb, fs
    )
    beta = float(np.median(ctl.bow_x_m[a:b])) / player.stop_m(vn.LENGTH_M, midi - OPEN_MIDI[s])
    y = signal.resample_poly(p, common.FS, fs)
    return {
        "pressure_48k": y,
        "string": string,
        "played_string": "GDAE"[s],
        "midi": midi,
        "dynamic": dyn,
        "velocity": vel,
        "seed": seed,
        "motion": regime,
        "speed_m_s": vb,
        "force_n": float(np.median(ctl.bow_force_n[a:b, s])),
        "beta": beta,
        "v_over_beta_m_s": vb / beta,
        "spl_db": spl_db(p),
    }


LADDER_THIRDS_HZ = (2500, 3150, 4000, 5000, 6300, 8000, 10000)


def thirds_re_energy(x: np.ndarray, fs: float) -> dict:
    """Third-octave levels re the summed power in 400-1250 Hz (dB). A held note's line spectrum
    leaves some of those bands empty between harmonics, where a mean of band dB (violin_soft's
    ``thirds_db``) sinks with the depth of the valleys: the model's are far deeper than a
    recording's floor."""
    from scipy import signal

    f, p = signal.welch(x - x.mean(), fs, nperseg=4096)
    ref = p[(f >= 400 / 2 ** (1 / 6)) & (f < 1250 * 2 ** (1 / 6))].sum()
    out = {}
    for c in LADDER_THIRDS_HZ:
        m = (f >= c / 2 ** (1 / 6)) & (f < c * 2 ** (1 / 6))
        out[c] = float(10 * np.log10(max(p[m].sum(), 1e-30) / ref))
    return out


def ladder(workers: int, tag: str = "") -> dict:
    import sys

    sys.path.insert(0, str(ROOT / "scripts"))
    import violin_listen as vl
    import violin_soft as vsoft

    from varimu.invented import common

    jobs = [
        (s, m, d, v, 1)
        for s, notes in LADDER_NOTES.items()
        for m in notes
        for d, v in LADDER_VELOCITIES.items()
    ]
    cache = ROOT / "cache" / "violin" / f"anchor_ladder_{tag or 'run'}.npz"
    if cache.exists() and os.environ.get("VIOLIN_REUSE"):
        z = np.load(cache, allow_pickle=True)
        runs = list(z["runs"])
    else:
        print(len(jobs), "runs")
        with ProcessPoolExecutor(workers) as ex:
            runs = list(ex.map(_ladder_run, jobs))
        cache.parent.mkdir(parents=True, exist_ok=True)
        np.savez(cache, runs=np.array(runs, dtype=object))
    for r in runs:
        r["thirds"] = thirds_re_energy(r["pressure_48k"], common.FS)
    iowa = {}
    want = {(k, n) for k, ns in LADDER_NOTES.items() for n in ns}
    for dyn in ("pp", "mf", "ff"):
        for (s, m), seg in vsoft._iowa_segments(dyn).items():
            if (s, m) in want:
                rms = float(np.sqrt(np.mean(seg * seg))) * vl.IOWA_PA_PER_UNIT
                iowa[f"{s}{m}_{dyn}"] = {
                    "thirds": thirds_re_energy(seg, 44100.0),
                    "spl_db": float(20 * np.log10(rms / 20e-6)),
                }
    bands = (2500, 4000, 5000, 6300, 8000, 10000)
    print("per note: model (velocity) vs Iowa, third octaves re 400-1250 Hz; SPL at 1 m")
    for s, notes in LADDER_NOTES.items():
        for m in notes:
            for d in LADDER_VELOCITIES:
                r = next(r for r in runs if r["midi"] == m and r["dynamic"] == d)
                print(
                    f"  {s} {m} {d:2s} model {r['spl_db']:5.1f} dB  v/b {r['v_over_beta_m_s']:.2f}"
                    f"  F {r['force_n']:.2f} {r['motion'][:4]} ({r['played_string']}) "
                    + " ".join(f"{r['thirds'][c]:6.1f}" for c in bands)
                )
                k = f"{s}{m}_{d}"
                if k in iowa:
                    print(
                        f"  {s} {m} {d:2s} Iowa  {iowa[k]['spl_db']:5.1f} dB"
                        + " " * 25
                        + " ".join(f"{iowa[k]['thirds'][c]:6.1f}" for c in bands)
                    )
    # summaries: model - Iowa at 5-10 kHz per dynamic (the model's f and ff against Iowa's ff),
    # per string and over all notes, and the level ranges
    summ = {}
    hi = (5000, 6300, 8000, 10000)
    for d_model, d_iowa in (("pp", "pp"), ("mf", "mf"), ("f", "ff"), ("ff", "ff")):
        per_string, every = {}, []
        for s, notes in LADDER_NOTES.items():
            for m in notes:
                k = f"{s}{m}_{d_iowa}"
                r = next(r for r in runs if r["midi"] == m and r["dynamic"] == d_model)
                if k in iowa:
                    d = [r["thirds"][c] - iowa[k]["thirds"][c] for c in hi]
                    per_string.setdefault(s, []).append(d)
                    every.append(d)
        key = f"model_{d_model}_minus_iowa_{d_iowa}_5_10k_db"
        summ[key] = np.mean(every, axis=0).round(2).tolist()
        summ[key + "_per_string"] = {s: round(float(np.mean(v)), 2) for s, v in per_string.items()}
    lv = {d: np.mean([r["spl_db"] for r in runs if r["dynamic"] == d]) for d in LADDER_VELOCITIES}
    li = {
        d: np.mean([v["spl_db"] for k, v in iowa.items() if k.endswith("_" + d)])
        for d in ("pp", "mf", "ff")
    }
    summ["model_spl_db_mean"] = {k: round(float(v), 2) for k, v in lv.items()}
    summ["iowa_spl_db_mean"] = {k: round(float(v), 2) for k, v in li.items()}
    summ["model_v_over_beta_m_s_mean"] = {
        d: round(float(np.mean([r["v_over_beta_m_s"] for r in runs if r["dynamic"] == d])), 3)
        for d in LADDER_VELOCITIES
    }
    summ["helmholtz_share"] = float(np.mean([r["motion"] == "helmholtz" for r in runs]))
    print(json.dumps(summ, indent=1))
    for r in runs:
        r.pop("pressure_48k", None)
    return {"runs": runs, "iowa": iowa, "summary": summ}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("study", choices=("bowing", "spectra", "ladder"))
    ap.add_argument("--workers", type=int, default=14)
    ap.add_argument("--tag", default="")
    args = ap.parse_args()
    if args.study == "ladder":
        res = ladder(args.workers, args.tag)
    else:
        res = {"bowing": bowing, "spectra": spectra}[args.study](args.workers)
    OUT.mkdir(parents=True, exist_ok=True)
    name = f"anchor_{args.study}" + (f"_{args.tag}" if args.tag else "")
    (OUT / f"{name}.json").write_bytes(
        (json.dumps(res, indent=1, default=float) + "\n").encode("utf-8")
    )


if __name__ == "__main__":
    main()
