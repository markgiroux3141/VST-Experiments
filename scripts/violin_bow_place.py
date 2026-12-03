"""The bow's place along the stick (docs/VIOLIN_PLAN.md "The bow's place"): what the contact's place
on the hair, frog to tip, does to a real violinist's sound, measured before anything is built.

``cnsm``: the CNSM soloist's Phase 1 takes (motion capture with audio; the audio ~0.18 s behind
the markers, ``violin_fingering.audio_lag_frames`` per take). Per 120 Hz frame: his place on the
hair (0 frog, 1 tip), bow speed, bow-bridge distance, the sound's level and brightness (the band
above 2 kHz re 0.4-1.25 kHz, by energy). Two readings:
- held stretches (inside a tracked note, 0.15 s from its ends, 0.12 s from a bow change, bow
  speed over 0.08 m/s): level and brightness against place, each note's own mean removed, speed
  (log) and bow-bridge distance regressed out alongside (least squares);
- bow changes (the bow's speed through zero inside a note): the level's dip (the quietest 20 ms
  within 80 ms of it re the median 150-400 ms either side, ``violin_meditation``'s measure) and
  the HF burst there (``violin_ticks``' measure), split by place: frog (< 0.25), tip (> 0.75).

``take STEM ...``: the same two readings on model takes (their ``_signals.npz`` and the place the
player planned, ``hair_place_m`` in the signals when present).

    OPENBLAS_NUM_THREADS=2 uv run python scripts/violin_bow_place.py cnsm [--excerpts ...]

-> reports/violin/bow_place/cnsm.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
OUT = ROOT / "reports" / "violin" / "bow_place"
EXCERPTS = ("Long_note", "Scale", "Bach", "Tchaikovsky", "Mozart", "Glazounov", "Sibelius")
EDGE_S = 0.15  # from a note's ends
CHANGE_GUARD_S = 0.12  # from a bow change
MIN_SPEED = 0.08  # m/s
# the audio's lag behind the markers: session 22's 0.18 s (the level following the bow's speed in
# all 18 repertoire takes, checked against the string crossings); per take it fails on long notes,
# where the level hardly follows the speed (it ran to the search's ends, +-0.5 s)
AUDIO_LAG_S = 0.18
SOUNDING_DB = 30.0  # a change is read while the sound is within this of the take's loud frames
FROG, TIP = 0.25, 0.75


def frame_features(x: np.ndarray, fs: float, times: np.ndarray, win_s: float = 0.03):
    """(level dB, brightness dB) of ``x`` around each time: the rms, and the band above 2 kHz
    over the 0.4-1.25 kHz band's energy (Hann window of ``win_s``)."""
    w = int(win_s * fs)
    win = np.hanning(w)
    f = np.fft.rfftfreq(w, 1 / fs)
    mid = (f >= 400) & (f < 1250)
    hi = f >= 2000
    lev, bri = np.full(times.size, np.nan), np.full(times.size, np.nan)
    for k, t in enumerate(times):
        i = int(t * fs) - w // 2
        if i < 0 or i + w > x.size:
            continue
        seg = x[i : i + w] * win
        p = np.abs(np.fft.rfft(seg)) ** 2
        lev[k] = 10 * np.log10(np.mean(seg**2) + 1e-20)
        bri[k] = 10 * np.log10((p[hi].sum() + 1e-20) / (p[mid].sum() + 1e-20))
    return lev, bri


def regress_within_notes(rows: list[dict], key: str) -> dict:
    """``key`` (dB) against place, log speed and bow-bridge distance, each note's mean removed:
    the slopes (dB per unit place frog -> tip, per doubling of speed, per mm)."""
    ids = np.array([r["note"] for r in rows])
    y = np.array([r[key] for r in rows])
    X = np.array([[r["pos"], np.log2(r["speed"]), r["x_mm"]] for r in rows])
    ok = np.isfinite(y) & np.isfinite(X).all(1)
    ids, y, X = ids[ok], y[ok], X[ok]
    for u in np.unique(ids):
        m = ids == u
        y[m] -= y[m].mean()
        X[m] -= X[m].mean(0)
    coef, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ coef
    # the slopes' standard errors (ordinary least squares, frames treated as independent: an
    # underestimate, frames 8 ms apart are correlated)
    s2 = resid @ resid / max(len(y) - 3 - len(np.unique(ids)), 1)
    se = np.sqrt(np.diag(s2 * np.linalg.inv(X.T @ X)))
    return {
        "frames": int(len(y)),
        "notes": int(len(np.unique(ids))),
        "per_place_db": round(float(coef[0]), 2),
        "per_place_se": round(float(se[0]), 2),
        "per_speed_doubling_db": round(float(coef[1]), 2),
        "per_mm_db": round(float(coef[2]), 3),
        "place_range": [
            round(float(np.percentile(X[:, 0], 5)), 2),
            round(float(np.percentile(X[:, 0], 95)), 2),
        ],
    }


def change_dips(x, fs, change_times, places) -> list[dict]:
    """Each bow change's level dip and HF burst (``violin_glide_flare.hf_excess``)."""
    import violin_glide_flare as gf

    th, ex, _ = gf.hf_excess(x, fs)
    fr = int(0.02 * fs)
    out = []
    for t, p in zip(change_times, places, strict=True):
        i0, i1 = int((t - 0.4) * fs), int((t + 0.4) * fs)
        if i0 < 0 or i1 > x.size:
            continue

        def lev(a, b):
            seg = x[int(a * fs) : int(b * fs)]
            n = len(seg) // fr
            return 10 * np.log10(np.mean(seg[: n * fr].reshape(n, fr) ** 2, 1) + 1e-20)

        ref = np.median(np.concatenate([lev(t - 0.4, t - 0.15), lev(t + 0.15, t + 0.4)]))
        dip = float(lev(t - 0.08, t + 0.08).min() - ref)
        sel = (th >= t - 0.05) & (th <= t + 0.05)
        out.append(
            {
                "t_s": round(float(t), 3),
                "place": round(float(p), 3),
                "dip_db": round(dip, 1),
                "hf_burst_db": round(float(ex[sel].max()), 1) if sel.any() else None,
            }
        )
    return out


def _summ(vals):
    v = np.array([a for a in vals if a is not None and np.isfinite(a)])
    if not v.size:
        return {"n": 0}
    return {
        "n": int(v.size),
        "median": round(float(np.median(v)), 1),
        "q25": round(float(np.percentile(v, 25)), 1),
        "q75": round(float(np.percentile(v, 75)), 1),
    }


def cnsm_take(folder: str, notes: list[dict]) -> dict:
    import violin_fingering as vf

    from varimu.violin import cnsm

    bw = cnsm.bowing(folder)
    t = bw["t_s"]
    v = bw["v_mm_s"] / 1000.0
    pos = bw["hair_mm"] / np.nanmedian(bw["hair_length_mm"])
    xm = bw["x_mm"]
    ok = np.isfinite(v) & np.isfinite(pos) & np.isfinite(xm)
    v, pos, xm = (np.interp(t, t[ok], a[ok]) for a in (v, pos, xm))
    x, fs = cnsm.mocap_audio(folder)
    lag, corr = vf.audio_lag_frames(t, v, x, fs)
    lag_s = AUDIO_LAG_S
    ta = t + lag_s  # each marker frame's time in the audio
    lev, bri = frame_features(x, fs, ta)
    # bow changes: the speed through zero (smoothed over 50 ms)
    k = max(int(round(0.05 / np.median(np.diff(t)))), 1)
    vs = np.convolve(v, np.ones(k) / k, mode="same")
    zc = np.flatnonzero(np.sign(vs[1:]) != np.sign(vs[:-1]))
    changes = ta[zc]
    rows = []
    in_note = np.zeros(t.size, bool)
    for j, n in enumerate(notes):
        a, b = n["t0"] + EDGE_S, n["t1"] - EDGE_S
        m = (ta >= n["t0"]) & (ta <= n["t1"])
        in_note |= m
        if b <= a:
            continue
        sel = (ta >= a) & (ta <= b) & (np.abs(v) > MIN_SPEED)
        if changes.size:
            near = np.min(np.abs(ta[:, None] - changes[None, :]), axis=1) < CHANGE_GUARD_S
            sel &= ~near
        for i in np.flatnonzero(sel):
            rows.append(
                {
                    "note": j,
                    "pos": float(pos[i]),
                    "speed": float(abs(v[i])),
                    "x_mm": float(xm[i]),
                    "level": float(lev[i]),
                    "bright": float(bri[i]),
                }
            )
    loud = np.nanpercentile(lev, 95) - SOUNDING_DB
    zin = [z for z in zc if in_note[z] and lev[z] > loud]
    dips = change_dips(x, fs, ta[zin], pos[zin])
    return {
        "folder": folder,
        "audio_lag_s": round(lag_s, 3),
        "lag_corr": round(corr, 2),
        "rows": rows,
        "changes": dips,
    }


def cmd_cnsm(args) -> None:
    from varimu.violin import cnsm

    tracked = json.loads((ROOT / "reports/violin/vibrato_rules/notes.json").read_bytes())
    out = {}
    for ex in args.excerpts:
        allrows, alld, takes = [], [], []
        for folder, phase, violin, _e in cnsm.mocap_takes(ex):
            if phase != "Phase 1":
                continue
            tk = folder.split("/")[-1]
            ns = sorted(
                (
                    n
                    for n in tracked
                    if n.get("excerpt") == ex
                    and n.get("violin") == violin
                    and str(n.get("take")) == tk
                    and str(n.get("phase")) == "1"
                ),
                key=lambda n: n["t0"],
            )
            if not ns or cnsm.mocap_audio(folder) is None:
                continue
            r = cnsm_take(folder, ns)
            off = len({(row["note"]) for row in allrows}) + 10_000 * len(takes)
            allrows += [dict(row, note=row["note"] + off) for row in r["rows"]]
            alld += r["changes"]
            takes.append(
                {"folder": folder, "audio_lag_s": r["audio_lag_s"], "lag_corr": r["lag_corr"]}
            )
            print(
                ex,
                folder.split("/", 2)[2],
                "lag",
                r["audio_lag_s"],
                len(r["rows"]),
                "frames",
                len(r["changes"]),
                "changes",
                flush=True,
            )
        if not allrows:
            continue
        frog = [d for d in alld if d["place"] < FROG]
        tip = [d for d in alld if d["place"] > TIP]
        out[ex] = {
            "takes": takes,
            "level": regress_within_notes(allrows, "level"),
            "brightness": regress_within_notes(allrows, "bright"),
            "changes_frog": {
                "dip_db": _summ([d["dip_db"] for d in frog]),
                "hf_burst_db": _summ([d["hf_burst_db"] for d in frog]),
            },
            "changes_tip": {
                "dip_db": _summ([d["dip_db"] for d in tip]),
                "hf_burst_db": _summ([d["hf_burst_db"] for d in tip]),
            },
        }
        print(ex, json.dumps({k: v for k, v in out[ex].items() if k != "takes"}), flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "cnsm.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("cnsm")
    c.add_argument("--excerpts", nargs="*", default=list(EXCERPTS))
    args = ap.parse_args()
    if args.cmd == "cnsm":
        cmd_cnsm(args)


if __name__ == "__main__":
    main()
