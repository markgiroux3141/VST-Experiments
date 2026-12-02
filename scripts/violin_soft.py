"""Soft playing (docs/VIOLIN_SOFT_HANDOFF.md, docs/VIOLIN_PLAN.md "Soft playing"): what makes
the model's p as bright as a real ff, measured against real references.

- ``palette``: the model's sound palette on the instrument's bow, Schoonderwaldt's bowing
  machine experiment (thesis KTH 2009, Paper II, Figs 2.4-2.5: a violin D string on a rigid
  monochord, Helmholtz motion established, then the force moved to its target; the spectral
  centroid rose ~2.6x from 58 mN to 1.5 N, beta barely mattered, it fell slightly with bow
  speed): S08's D string, S08's protocol (``violin_schelleng``), over force x speed x beta;
  per Helmholtz case the bridge force's harmonics re 1 / n and its centroid.
- ``attacks``: Guettler diagrams at the forces and accelerations players use for soft
  attacks (Schoonderwaldt's thesis, Fig. 4.1: three violinists, stopped D string; soft attacks
  0.2-1.2 m/s^2 at 0.05-0.4 N, strong 3-10 m/s^2 at 0.5-2.8 N): from rest, force held while
  the bow accelerates uniformly (Guettler's attack) or force rising with the speed; which reach
  Helmholtz motion, and how soon.
- ``iowa``: the Iowa MIS violin's notes per dynamic: level, third octaves, onsets.

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_soft.py palette|attacks|iowa [--workers 14]

-> reports/violin/soft/<study>.json (+ .png)
"""

from __future__ import annotations

import argparse
import json
import math
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import violin_schelleng as vs

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "violin" / "soft"

# Schoonderwaldt's thesis Fig. 2.5 (read off the figure; Helmholtz cases, monochord D):
# bow force (N) -> spectral centroid (kHz), the mean over the plotted bow-bridge distances
PAPER2_CENTROID_KHZ = {0.058: 0.97, 0.100: 1.15, 0.419: 1.60, 1.025: 2.15, 1.466: 2.45}

PALETTE_BETAS = (0.06, 0.09, 0.13, 0.19)
PALETTE_SPEEDS = (0.05, 0.10, 0.20, 0.40)
PALETTE_FORCES = tuple(float(f) for f in np.geomspace(0.04, 2.0, 9))


def harmonics(x: np.ndarray, f0: float, fs: float, f_max: float = 12_000.0) -> np.ndarray:
    """Amplitudes of the harmonics of a periodic excerpt (Hann-windowed FFT, the peak within
    +-3 % of each n f0), n = 1 .. f_max / f0."""
    x = np.asarray(x, float) - np.mean(x)
    w = np.hanning(x.size)
    spec = np.abs(np.fft.rfft(x * w)) * 2 / np.sum(w)
    f = np.fft.rfftfreq(x.size, 1 / fs)
    out = []
    for n in range(1, int(f_max / f0) + 1):
        m = (f > n * f0 * 0.97) & (f < n * f0 * 1.03)
        out.append(spec[m].max() if np.any(m) else 0.0)
    return np.array(out)


def corner(a: np.ndarray, f0: float) -> dict:
    """The harmonics re the ideal sawtooth's 1 / n (normalized on n = 1..3), per band, and
    the amplitude-weighted and power-weighted centroids."""
    n = np.arange(1, a.size + 1)
    rel = 20 * np.log10(np.maximum(a * n, 1e-30) / np.mean(a[:3] * n[:3]))
    f = n * f0
    out = {}
    for lo, hi in ((1000, 2000), (2000, 4000), (4000, 8000), (8000, 12000)):
        m = (f >= lo) & (f < hi)
        out[f"re_saw_{lo // 1000}_{hi // 1000}k_db"] = float(np.mean(rel[m])) if np.any(m) else None
    out["centroid_amp_hz"] = float(np.sum(f * a) / np.sum(a))
    out["centroid_pow_hz"] = float(np.sum(f * a * a) / np.sum(a * a))
    return out


def _palette_run(beta: float, speed: float, force: float, f_att: float, ramp: float) -> dict:
    from varimu.violin import engine as en
    from varimu.violin import violin as vn

    fs = en.FS_SIM
    n = int((vs.T_ATTACK_S + vs.T_TRANS_S + vs.T_STEADY_S) * fs)
    t = np.arange(n) / fs
    # the attack at 10 cm/s scaled to this speed (Schelleng's limits scale with v)
    fa = f_att * speed / vs.SPEED_M_S
    x = np.clip((t - vs.T_ATTACK_S) / vs.T_TRANS_S, 0, 1)
    w = 0.5 - 0.5 * np.cos(np.pi * x)
    contour = np.exp((1 - w) * math.log(fa) + w * math.log(force)) * np.clip(t / ramp, 0, 1)
    grids, _ = vs._grids(False)
    fsn = np.zeros((n, 4))
    fsn[:, 1] = contour
    ctl = en.Controls(
        speed * np.clip(t / ramp, 0, 1),
        fsn,
        np.full(n, beta * vn.LENGTH_M),
        np.full((n, 1), -1),
        np.zeros((n, 1)),
        np.zeros((n, 1)),
    )
    rosin = float(os.environ.get("VIOLIN_ROSIN", "0"))
    if rosin:
        from varimu.violin import player

        ctl.rosin = player.rosin_noise(n, 1, rosin)
    out = en.simulate(
        grids,
        vn.body(1),
        vn.FRICTION,
        vn.FINGER,
        vn.BOW_WIDTH_M,
        ctl,
        bow_model=vn.bow_model(os.environ.get("VIOLIN_BOW") or vn.BOW, speed),
    )
    k = int(vs.CLASSIFY_S * fs)
    dv = out["slip"][-k:, 1]
    slip = dv < -2 * speed
    starts = np.flatnonzero(np.diff(slip.astype(int)) == 1)
    f0 = vn.OPEN_HZ[1]
    period = fs / f0
    per = starts.size / (dv.size / period)
    iv = np.diff(starts) / period if starts.size > 2 else np.array([0.0])
    helm = abs(per - 1) < 0.05 and np.mean(np.abs(iv - 1) < 0.1) > 0.95
    res = {
        "beta": beta,
        "speed_m_s": speed,
        "force_n": force,
        "helmholtz": bool(helm),
        "slips_per_period": round(per, 3),
    }
    if helm:
        # f0 from the slips (the flattening effect)
        f0_obs = fs / float(np.mean(np.diff(starts)))
        res["f0_hz"] = f0_obs
        res.update(corner(harmonics(out["bridge_n"][-k:], f0_obs, fs), f0_obs))
        res["radiated_rms_pa"] = float(np.sqrt(np.mean(out["radiated"][-k:] ** 2)))
    return res


def palette(workers: int) -> None:
    att = json.loads((ROOT / "reports/violin/schelleng/s08_stoppani_full/summary.json").read_text())
    att = {float(b): v for b, v in att["attack_forces_n"].items()}
    jobs = [
        (b, v, f, *att[b])
        for b in PALETTE_BETAS
        for v in PALETTE_SPEEDS
        for f in PALETTE_FORCES
        # inside S08's region scaled to this speed, with a margin
        if 0.5 * vs.C_LOWER_N * v / vs.SPEED_M_S / b**2
        < f
        < 1.5 * vs.C_UPPER_N * v / vs.SPEED_M_S / b
    ]
    print(len(jobs), "runs")
    with ProcessPoolExecutor(workers) as ex:
        res = list(ex.map(_palette_run, *zip(*jobs, strict=True)))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "palette.json").write_text(
        json.dumps({"runs": res}, indent=1, default=float) + "\n", encoding="utf-8"
    )
    for r in res:
        if r["helmholtz"]:
            print(
                f"b {r['beta']:.2f} v {r['speed_m_s']:.2f} F {r['force_n']:.3f}"
                f"  cA {r['centroid_amp_hz']:.0f} cP {r['centroid_pow_hz']:.0f}"
                f"  2-4k {r['re_saw_2_4k_db']:.1f} 4-8k {r['re_saw_4_8k_db']:.1f}"
                f" 8-12k {r['re_saw_8_12k_db']:.1f}"
            )
        else:
            print(f"b {r['beta']:.2f} v {r['speed_m_s']:.2f} F {r['force_n']:.3f}  not Helmholtz")


ATTACK_BETAS = (1 / 8.4, 1 / 5.5)  # two of Fig. 4.1's panels
ATTACK_ACCELS = (0.25, 0.5, 1.0, 2.0, 4.0, 8.0)  # m/s^2
ATTACK_FORCES = (0.04, 0.07, 0.12, 0.2, 0.35, 0.6, 1.0)
ATTACK_SPEED = 0.15  # m/s: Fig. 2.14's pp / mf whole and half notes, 12-30 cm/s
ACCEPT_S = 0.09  # Guettler & Askenfelt 1997's acceptance limit for multiple slipping (50 ms
# for prolonged periods), via Schoonderwaldt's thesis section 1.4


def onset_analysis(dv: np.ndarray, vb: np.ndarray, f0: float, fs: float) -> dict:
    """The first slip, and when Helmholtz motion starts for good: from the first slip after
    which every slip comes one period after the last (+-10 %) with none between."""
    slip = dv < -2 * np.maximum(np.abs(vb), 1e-3)
    starts = np.flatnonzero(np.diff(slip.astype(int)) == 1)
    if starts.size < 4:
        return {"first_slip_s": None, "helmholtz_from_s": None, "transient_s": None}
    period = fs / f0
    ok = np.abs(np.diff(starts) / period - 1) < 0.1
    # the last bad interval: Helmholtz motion from the slip after it
    bad = np.flatnonzero(~ok)
    k = 0 if bad.size == 0 else int(bad[-1]) + 1
    if k >= starts.size - 3:
        return {"first_slip_s": starts[0] / fs, "helmholtz_from_s": None, "transient_s": None}
    return {
        "first_slip_s": starts[0] / fs,
        "helmholtz_from_s": starts[k] / fs,
        "transient_s": (starts[k] - starts[0]) / fs,
    }


def _attack_run(beta: float, accel: float, force: float, profile: str, jitter: int) -> dict:
    from varimu.violin import engine as en
    from varimu.violin import player
    from varimu.violin import violin as vn

    fs = en.FS_SIM
    t_ramp = ATTACK_SPEED / accel
    n = int((t_ramp + 0.45) * fs)
    t = np.arange(n) / fs
    speed = np.minimum(accel * t, ATTACK_SPEED)
    f = force * (1 + 0.002 * jitter)
    if profile == "held":  # Guettler's attack: the force on, then the bow accelerates
        contour = f * np.clip(t / 0.002, 0, 1)
    else:  # the force rising with the speed
        contour = f * np.clip(t / t_ramp, 0, 1)
    x_stop = player.stop_m(vn.LENGTH_M, 5)  # G4 on the D string, third finger
    fsn = np.zeros((n, 4))
    fsn[:, 1] = contour
    ctl = en.Controls(
        speed,
        fsn,
        np.full(n, beta * x_stop),
        np.full((n, 1), 1),
        np.full((n, 1), x_stop),
        np.ones((n, 1)),
    )
    out = en.simulate(
        vn.grids(),
        vn.body(1),
        vn.FRICTION,
        vn.FINGER,
        vn.BOW_WIDTH_M,
        ctl,
        bow_model=vn.bow_model(os.environ.get("VIOLIN_BOW") or vn.BOW, ATTACK_SPEED),
    )
    f0 = 440 * 2 ** ((67 - 69) / 12)
    res = {
        "beta": beta,
        "accel_m_s2": accel,
        "force_n": force,
        "profile": profile,
        "jitter": jitter,
    }
    res.update(onset_analysis(out["slip"][:, 1], speed, f0, fs))
    tr = res["transient_s"]
    res["accepted"] = bool(tr is not None and tr < ACCEPT_S)
    return res


def attacks(workers: int) -> None:
    jobs = [
        (b, a, f, p, j)
        for b in ATTACK_BETAS
        for a in ATTACK_ACCELS
        for f in ATTACK_FORCES
        for p in ("held", "rising")
        for j in (0, 1)
    ]
    print(len(jobs), "runs")
    with ProcessPoolExecutor(workers) as ex:
        res = list(ex.map(_attack_run, *zip(*jobs, strict=True)))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "attacks.json").write_text(
        json.dumps({"runs": res}, indent=1, default=float) + "\n", encoding="utf-8"
    )
    for p in ("held", "rising"):
        for b in ATTACK_BETAS:
            print(f"\n{p}, beta 1/{1 / b:.1f}: transient ms (x: never Helmholtz)")
            print("rows force (N), columns acceleration (m/s^2)")
            print("      " + " ".join(f"{a:6.2f}" for a in ATTACK_ACCELS))
            for f in ATTACK_FORCES:
                cells = []
                for a in ATTACK_ACCELS:
                    rr = [
                        r
                        for r in res
                        if r["profile"] == p
                        and r["beta"] == b
                        and r["accel_m_s2"] == a
                        and r["force_n"] == f
                    ]
                    cells.append(
                        "/".join(
                            "x" if r["transient_s"] is None else str(round(1e3 * r["transient_s"]))
                            for r in rr
                        )
                    )
                print(f"{f:5.2f} " + " ".join(f"{c:>6}" for c in cells))


THIRDS_HZ = (
    400,
    500,
    630,
    800,
    1000,
    1250,
    1600,
    2000,
    2500,
    3150,
    4000,
    5000,
    6300,
    8000,
    10000,
    12500,
)
REF_THIRDS_HZ = THIRDS_HZ[:6]  # the reference: the third octaves 400-1250 Hz


def thirds_db(psd_f: np.ndarray, psd: np.ndarray) -> dict:
    """Third-octave band levels re the mean of the 400-1250 Hz bands (dB)."""
    out = {}
    for c in THIRDS_HZ:
        m = (psd_f >= c / 2 ** (1 / 6)) & (psd_f < c * 2 ** (1 / 6))
        out[c] = 10 * np.log10(max(float(psd[m].sum()), 1e-30))
    r = np.mean([out[c] for c in REF_THIRDS_HZ])
    return {c: out[c] - r for c in THIRDS_HZ}


def _iowa_segments(dyn: str) -> dict:
    """(string letter, midi) -> the held middle half of each Iowa note (44.1 kHz)."""
    from varimu.violin import reference as ref
    from varimu.woodwind import reference as wr

    kind = ref.string_set(dyn)
    out = {}
    for key in kind.octaves:
        for m, seg in wr.notes(dyn, key, kind).items():
            out[(key.split(".")[0][3:], m)] = seg
    return out


def matched_spectrum(notes: list[tuple[str, int, float]], dyn: str) -> tuple[dict, float, int]:
    """Iowa's ``dyn`` third octaves over the notes (string, midi, seconds), each note's PSD
    weighted by its time (the same string where Iowa has it, else any string), and the level
    (dBFS rms, time-weighted) and the number of notes found."""
    from scipy import signal

    segs = _iowa_segments(dyn)
    acc, w_sum, lev, found = None, 0.0, 0.0, 0
    for s, m, dur in notes:
        seg = segs.get((s, m))
        if seg is None:
            seg = next((v for (_s2, m2), v in segs.items() if m2 == m), None)
        if seg is None:
            continue
        f, p = signal.welch(seg - seg.mean(), 44100.0, nperseg=4096)
        acc = p * dur if acc is None else acc + p * dur
        lev += dur * float(np.mean(seg * seg))
        w_sum += dur
        found += 1
    return thirds_db(f, acc / w_sum), 10 * np.log10(lev / w_sum), found


def take_sections(take_json: Path, wav: Path, sections: dict) -> dict:
    """A Méditation take's third octaves and levels per section (bars, inclusive), against
    Iowa's pp / mf / ff on the same notes."""
    import soundfile as sf
    from scipy import signal

    from varimu.violin import playback

    raw = take_json.read_bytes()
    try:
        d = json.loads(raw.decode("utf-8"))
    except UnicodeDecodeError:  # takes written before the UTF-8 rule
        d = json.loads(raw.decode("cp1252"))
    x, fs = sf.read(wav)
    p = x * playback.FULL_SCALE_PA if d.get("playback") else x
    times = d.get("note_times") or _note_times(d["seed"])
    out = {}
    for name, (b0, b1) in sections.items():
        notes = [n for n in times if b0 <= n["bar"] <= b1]
        a, b = notes[0]["t"], notes[-1]["end"]
        seg = p[int(a * fs) : int(b * fs)]
        f, pp = signal.welch(seg - seg.mean(), fs, nperseg=4096)
        res = {"model": thirds_db(f, pp), "model_spl_db": playback.spl_db(seg)}
        spec = [(n["string"], n["midi"], n["end"] - n["t"]) for n in notes if "string" in n]
        for dyn in ("pp", "mf", "ff"):
            th, lev, found = matched_spectrum(spec, dyn)
            res[f"iowa_{dyn}"] = th
            res[f"iowa_{dyn}_dbfs"] = lev
            res["iowa_notes_found"] = found
        out[name] = res
    return out


def _note_times(seed: int) -> list[dict]:
    """A take's notes from the score (for takes written before they were stored): the
    player's choice of string doesn't depend on the dynamics."""
    import violin_meditation as vm

    from varimu.violin import player
    from varimu.violin import violin as vn

    events, strokes, notes = vm.schedule((3, 15))
    _, plan = player.perform(
        events, notes[-1][1] + 0.8, (vn.LENGTH_M,) * 4, seed=seed, strokes=strokes
    )
    return [
        {"t": a, "end": b, "midi": m, "bar": bar, "string": "GDAE"[pl.string]}
        for (a, b, m, bar, *_), (_t, _m, pl, _l) in zip(notes, plan.notes, strict=False)
    ]


def compare(take: str) -> None:
    """A Méditation take (reports/violin/repertoire/<take>.json / .wav) per section against
    Iowa's pp / mf / ff on the same notes: the third octaves 2.5-10 kHz re 400-1250 Hz, the
    levels."""
    import violin_meditation as vm

    base = ROOT / "reports" / "violin" / "repertoire" / take
    res = take_sections(base.with_suffix(".json"), base.with_suffix(".wav"), vm.SECTIONS)
    OUT.mkdir(parents=True, exist_ok=True)
    name = take.replace("/", "_")
    (OUT / f"compare_{name}.json").write_text(
        json.dumps(res, indent=1, default=float) + "\n", encoding="utf-8"
    )
    bands = (2500, 4000, 5000, 6300, 8000, 10000)
    print(take, "(third octaves re 400-1250 Hz; levels: model dB SPL at 1 m, Iowa dBFS)")
    for sec, r in res.items():
        print(
            f"  {sec}: model {r['model_spl_db']:.1f} dB SPL; Iowa pp / mf / ff "
            f"{r['iowa_pp_dbfs']:.1f} / {r['iowa_mf_dbfs']:.1f} / {r['iowa_ff_dbfs']:.1f} dBFS"
            f" ({r['iowa_notes_found']} notes)"
        )
        for k in ("model", "iowa_pp", "iowa_mf", "iowa_ff"):
            print(f"    {k:8s} " + " ".join(f"{r[k][c]:6.1f}" for c in bands))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("study", choices=("palette", "attacks", "compare"))
    ap.add_argument("--take", default="meditation")
    ap.add_argument("--workers", type=int, default=14)
    ap.add_argument("--bow", default="full")
    ap.add_argument("--rosin", type=float, default=0.0)
    args = ap.parse_args()
    os.environ["VIOLIN_BOW"] = args.bow
    os.environ["VIOLIN_ROSIN"] = str(args.rosin)
    if args.study == "compare":
        compare(args.take)
    else:
        {"palette": palette, "attacks": attacks}[args.study](args.workers)


if __name__ == "__main__":
    main()
