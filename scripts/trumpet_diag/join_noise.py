"""Why the trumpet's note changes are noisy (2026-12-03, the user: "very noisy, almost clicky; in
the reference audio they're almost inaudible").

Two-note lines on the door lip (lip_soft.DOOR), tongued or slurred, with and without a valve
change, soft and mf; each join measured for noise between the harmonics and for high-frequency
bursts, against the held note after it. The same measure on URMP's Air excerpt and the door's.

    uv run --no-sync python scripts/trumpet_diag/join_noise.py sim     # the joins, ~2 min
    uv run --no-sync python scripts/trumpet_diag/join_noise.py pieces  # URMP and the renders
"""

from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

from varimu.woodwind import brass, lips, study
from varimu.woodwind import trumpet_lab as lab
from varimu.woodwind import trumpet_player as tp
from varimu.woodwind import trumpet_tension as tension

OUT = Path("reports/woodwind/trumpet/join_noise")
FS = 48000
PAIRS = {"valve": (65, 67), "partial": (65, 70)}  # concert F4 -> G4 (open -> 1+2); F4 -> Bb4
# the breaths (x 7 Pa/Hz x f) as the 2026-12-03 measurements had them; played since through the
# breath map's inverse (trumpet_lab.dynamic_of)
BREATHS = {"soft": 1.5, "mf": 2.5}
SPACING_S = 0.6


def line(pair, slurred: bool, over: float) -> list[tp.LineNote]:
    a, b = PAIRS[pair]
    ms = [a, b, a, b]
    out = []
    for k, m in enumerate(ms):
        dur = SPACING_S if k < 3 else 0.9
        v, db = lab.dynamic_of(m, over)
        out.append(tp.LineNote(m, 0.3 + k * SPACING_S, dur, slurred and k > 0, v, db))
    return out


def _run(args):
    pair, art, dyn, mute = args
    notes = line(pair, art == "slurred", BREATHS[dyn])
    habits = tp.LYRICAL
    if art == "legato":
        habits = replace(habits, tongue_depth=0.5)
    if "onset0" in mute:
        habits = replace(habits, onset_cents=0.0)
    if "soft_attack" in mute:  # a slower tongue release and a breath that builds with it
        habits = replace(habits, tongue_release_s=0.025, breath_lead_s=0.0, breath_on_s=0.03)
    if "gap" in mute:  # a longer silence between tongued notes (0.9 of the spacing sounds)
        habits = replace(habits, sounding_share=0.9)
    ctl = tp.controls(notes, tension.chart(), tp.seconds_of(notes), habits, seed=1)
    if "together" in mute:
        ctl = valves_together(ctl, notes)
    if mute == "tongue_open":  # the tongue never closes (the breath alone shapes the joins)
        ctl = brass.Controls(ctl.mouth_pa, np.zeros_like(ctl.tongue), ctl.lip_hz, ctl.valves)
    horn, net = lab.net_for()
    nl = 0.0 if "nl0" in mute else 1.0
    out = lips.simulate(horn, ctl, lab.LIP, net, nl=nl, radiation=lab.RAD)
    return (pair, art, dyn, mute), {
        "x": study.to48(out["radiated"]),
        "cup": out["mouthpiece"],
        "flow": out["flow"],
        "ap": out["h"],
        "mouth": ctl.mouth_pa * (1 - ctl.tongue),
        "tongue": ctl.tongue,
        "valves": ctl.valves,
        "notes": [(n.midi, n.onset_s) for n in notes],
    }


def valves_together(ctl, notes, stroke_s: float = 0.005):
    """Every valve moves at once, in stroke_s, starting where the tongue has sealed before the
    note (a slurred note: stroke_s before its onset)."""
    from varimu.woodwind.brass import FS_SIM

    v = np.array(ctl.valves, dtype=float)
    tg = np.asarray(ctl.tongue)
    n = v.shape[0]
    t = np.arange(n) / FS_SIM
    for k in range(1, len(notes)):
        on = notes[k].onset_s
        lo, hi = int((on - 0.12) * FS_SIM), int((on + 0.03) * FS_SIM)
        sealed = np.nonzero(tg[lo:hi] > 0.9)[0]
        start = (lo + sealed[0]) / FS_SIM if sealed.size else on - stroke_s
        old = v[lo].copy()
        new = v[hi].copy()
        seg = (t >= on - 0.12) & (t < on + 0.03)
        a = np.clip((t[seg] - start) / stroke_s, 0.0, 1.0)
        v[seg] = old[None, :] + (new - old)[None, :] * a[:, None]
    return brass.Controls(ctl.mouth_pa, ctl.tongue, ctl.lip_hz, v)


def hz(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


def spectra(x: np.ndarray, fs: float, hop_s: float = 0.002, win_s: float = 0.02):
    n = int(win_s * fs)
    hop = int(hop_s * fs)
    f, t, z = signal.stft(
        x, fs, window="hann", nperseg=n, noverlap=n - hop, boundary=None, padded=False
    )
    return f, t, np.abs(z) ** 2


def harmonic_mask(f: np.ndarray, f0s: list[float]) -> np.ndarray:
    mask = np.zeros(f.size, bool)
    df = f[1] - f[0]
    for f0 in f0s:
        k = np.arange(1, int(f[-1] / f0) + 1)
        for fk in k * f0:
            mask |= np.abs(f - fk) <= max(2.5 * df, 0.03 * f0)
    return mask


def join_measures(x: np.ndarray, fs: float, joins: list[tuple[float, float, float]]) -> list[dict]:
    """joins: (time of the change, f0 before, f0 after). Per join: the inharmonic energy above
    500 Hz and the 2-8 kHz / 8-16 kHz bands, peak over the join (-40 ... +60 ms) in dB re the held
    note after it (its 150-450 ms), and the same quantity's own level in that held note."""
    f, t, p = spectra(x, fs)
    hi = f >= 500
    b28 = (f >= 2000) & (f < 8000)
    b816 = (f >= 8000) & (f < 16000)
    res = []
    for tj, fa, fb in joins:
        mask = harmonic_mask(f, [fa, fb])
        inh = (p[hi & ~mask]).sum(axis=0)
        tot = p.sum(axis=0)
        e28 = p[b28].sum(axis=0)
        e816 = p[b816].sum(axis=0)
        held = (t >= tj + 0.15) & (t < tj + 0.45)
        win = (t >= tj - 0.04) & (t < tj + 0.06)
        ref = np.median(tot[held])
        row = {"t_s": round(tj, 3)}
        for name, e in (("inharmonic", inh), ("band_2_8k", e28), ("band_8_16k", e816)):
            peak = 10 * np.log10(e[win].max() / ref)
            own = 10 * np.log10(np.median(e[held]) / ref)
            row[name] = {
                "peak_db": round(peak, 1),
                "held_db": round(own, 1),
                "excess_db": round(peak - own, 1),
                "at_ms": round(1e3 * (t[win][np.argmax(e[win])] - tj), 1),
            }
        res.append(row)
    return res


def step_sim() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = [
        (pair, art, dyn, "")
        for pair in PAIRS
        for art in ("tongued", "slurred", "legato")
        for dyn in BREATHS
    ] + [(pair, "tongued", dyn, "tongue_open") for pair in PAIRS for dyn in BREATHS]
    summary = {}
    with ProcessPoolExecutor(6) as ex:
        for key, r in ex.map(_run, jobs):
            name = "_".join(k for k in key if k)
            notes = r["notes"]
            joins = [(on, hz(notes[k - 1][0]), hz(m)) for k, (m, on) in enumerate(notes) if k > 0]
            meas = join_measures(r["x"], FS, joins)
            summary[name] = meas
            y = r["x"] / (np.max(np.abs(r["x"])) + 1e-12) * 0.5
            sf.write(OUT / f"{name}.wav", y.astype(np.float32), FS)
            np.savez_compressed(
                OUT / f"{name}.npz",
                cup=r["cup"],
                flow=r["flow"],
                ap=r["ap"],
                mouth=r["mouth"],
                tongue=r["tongue"],
                valves=r["valves"],
            )
            med = {
                q: float(np.median([m[q]["excess_db"] for m in meas]))
                for q in ("inharmonic", "band_2_8k", "band_8_16k")
            }
            print(name, {q: round(v, 1) for q, v in med.items()}, flush=True)
    (OUT / "sim.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")


def joins_of(x: np.ndarray, fs: float) -> list[tuple[float, float, float]]:
    """Note changes from the pitch track: a stable pitch for >= 60 ms, then another >= 60 ms
    a semitone or more away; the change's time is the first frame of the new pitch."""
    from varimu.performance import align

    tr = align.pitch_track(x, fs, fmin=140, fmax=1500)
    hop = tr.hop_s
    need = int(round(0.06 / hop))
    semis = np.round(tr.midi) - 69
    segs = []
    k = 0
    while k < semis.size:
        if np.isnan(semis[k]):
            k += 1
            continue
        j = k
        while j + 1 < semis.size and semis[j + 1] == semis[k]:
            j += 1
        if j - k + 1 >= need:
            segs.append((tr.t_s[k], tr.t_s[j], semis[k]))
        k = j + 1
    joins = []
    for (_s0, e0, a), (s1, _e1, b) in zip(segs, segs[1:], strict=False):
        if a != b and s1 - e0 < 0.15:
            joins.append((s1, 440 * 2 ** (a / 12), 440 * 2 ** (b / 12)))
    return joins


def step_probe() -> None:
    """Which part of a tongued join makes the noise: the bore's steepening (nl0), the lips
    starting off their note (onset0), a gentler attack (soft_attack)."""
    jobs = [
        (pair, "tongued", dyn, mute)
        for pair, dyn in (("partial", "mf"), ("valve", "soft"), ("valve", "mf"))
        for mute in ("nl0", "onset0", "nl0_onset0", "soft_attack")
    ]
    if len(sys.argv) > 2 and sys.argv[2] == "valves":
        jobs = [
            (pair, art, dyn, mute)
            for pair, dyn in (("valve", "soft"), ("valve", "mf"), ("partial", "mf"))
            for art, mute in (
                ("tongued", "together"),
                ("tongued", "gap"),
                ("tongued", "together_gap"),
                ("slurred", "together"),
            )
        ]
    summary = {}
    with ProcessPoolExecutor(6) as ex:
        for key, r in ex.map(_run, jobs):
            name = "_".join(k for k in key if k)
            notes = r["notes"]
            joins = [(on, hz(notes[k - 1][0]), hz(m)) for k, (m, on) in enumerate(notes) if k > 0]
            meas = join_measures(r["x"], FS, joins)
            summary[name] = meas
            y = r["x"] / (np.max(np.abs(r["x"])) + 1e-12) * 0.5
            sf.write(OUT / f"{name}.wav", y.astype(np.float32), FS)
            f = {
                q: float(np.median([m[q]["peak_db"] for m in meas]))
                for q in ("inharmonic", "band_8_16k")
            }
            print(name, {q: round(v, 1) for q, v in f.items()}, flush=True)
    (OUT / "probe.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")


def step_pieces() -> None:
    files = {
        "urmp": "reports/woodwind/trumpet_pieces/air_urmp_excerpt.wav",
        "door_soft": "reports/woodwind/trumpet/fable_soft/air_soft_door_excerpt.wav",
        "door_mf": "reports/woodwind/trumpet/fable_soft/air_mf_door_excerpt.wav",
        "now_mf": "reports/woodwind/trumpet/fable_soft/air_mf_now_excerpt.wav",
    }
    for name in ("arioso", "jesu"):
        files[f"{name}_urmp"] = f"reports/woodwind/trumpet_pieces/{name}_urmp_excerpt.wav"
        files[f"{name}_now_mf"] = f"reports/woodwind/trumpet_pieces/{name}_excerpt.wav"
    out = {}
    for name, path in files.items():
        x, fs = sf.read(path)
        if x.ndim > 1:
            x = x.mean(axis=1)
        joins = joins_of(x, fs)
        meas = join_measures(x, fs, joins)
        med = {
            q: float(np.median([m[q]["excess_db"] for m in meas]))
            for q in ("inharmonic", "band_2_8k", "band_8_16k")
        }
        q90 = {
            q: float(np.percentile([m[q]["excess_db"] for m in meas], 90))
            for q in ("inharmonic", "band_2_8k", "band_8_16k")
        }
        inh_peak = float(np.median([m["inharmonic"]["peak_db"] for m in meas]))
        out[name] = {
            "joins": len(joins),
            "median_excess_db": med,
            "q90_excess_db": q90,
            "inharmonic_peak_re_note_db": inh_peak,
            "per_join": meas,
        }
        print(
            name,
            len(joins),
            {q: round(v, 1) for q, v in med.items()},
            "q90",
            {q: round(v, 1) for q, v in q90.items()},
            "inh peak",
            round(inh_peak, 1),
        )
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "pieces.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    {"sim": step_sim, "pieces": step_pieces, "probe": step_probe}[sys.argv[1]]()
