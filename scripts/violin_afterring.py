"""The open strings' after-ring (docs/VIOLIN_PLAN.md "The after-ring against Fletcher & Sanders",
"The after-ring, read again").

Fletcher & Sanders (JASA 41, 1967, p. 1539 and Fig. 15): a stopped note whose partials meet an open
string's keeps "a definite after-ring" from that open string; "negligible when the frequencies ...
are not close to those of the open string". Their tones are vibrato tones. Fig. 15 plots each of
the first five harmonics' level against time over 1 s from a fiducial time (the panels' left edge);
the bowed tone ends ~0.24 s after it (harmonics 3-5 fall vertically there). D on the G string's
fundamental: 3 dB under its maximum at 1/4 s (about the stop), 17 dB under at 1/2 s (~0.25 s after
the stop), then ~65 dB/s, past -32 dB (the chart's floor) ~0.45 s after the stop; A# on the G
string's falls ~350 dB/s. (Sessions 9-11 read "17 dB at 1/2 s after the bow stops": wrong.)

Modes:
- ``stop`` (session 11's): a note bowed on one string (``only_string``) for ``BOW_S``, the bow
  stopped on the string (a staccato stroke's stop: the resting bow damps the played string) with
  the finger held, and the note's partial band (+-3 %) in the radiated sound, per 50 ms, re its
  level over the 0.3 s before the stop. ``--lifted``: the bow lifted instead (its stop, then off
  the string), the finger held.
- ``coupling``: the same strokes with probes on the bridge, the open string's middle and the
  played string's speaking middle; the stop placed at ``--cents`` from the open string's own
  pitch (both measured in the engine: a first run at equal temperament, no intonation error);
  ``--vibrato``; per run the played and open strings' f0, the open string's steady amplitude per
  bridge displacement and per the played string's, and Fletcher & Sanders' measure (the
  fundamental band's 20 ms level re its maximum over the 0.5 s before the stop: at the stop, 0.25
  s after it, and the decay rate between 5 and 25 dB under the maximum).

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_afterring.py [stop] [--workers 6]
        [--set K=V ...]
    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_afterring.py coupling [--notes D4:0:1 ...]
        [--cents -10 -5 0 5 10] [--vibrato] [--set K=V ...] [--out DIR]

-> reports/violin/afterring/afterring.json (+ the notes' wavs), coupling.json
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
OUT = ROOT / "reports" / "violin" / "afterring"
LEAD_S = 0.3
BOW_S = 1.0
RING_S = 1.2
# (note, string, the partial an open string meets): Fletcher & Sanders' two cases (D on G: the open
# D at the fundamental; E on D: the open E at the 2nd harmonic), the open A and E as unisons, and a
# neighbour a semitone off for each (the same partial measured)
NOTES = [
    ("D4", 0, 1),
    ("D#4", 0, 1),
    ("E4", 1, 2),
    ("F4", 1, 2),
    ("A4", 1, 1),
    ("G#4", 1, 1),
    ("E5", 2, 1),
    ("D#5", 2, 1),
]


def _apply(settings: list[str]) -> None:
    """``K=V`` onto the player, or ``violin.K=V`` onto the violin (the modules reloaded first, so
    a pool worker starts from the defaults)."""
    import importlib

    from varimu.violin import player
    from varimu.violin import violin as vn

    importlib.reload(player)
    importlib.reload(vn)
    for kv in settings:
        k, v = kv.split("=")
        if k.startswith("violin."):
            setattr(vn, k.split(".", 1)[1], float(v))
        else:
            setattr(player, k, float(v))


def _run(job: tuple) -> dict:
    note, string, k_h, settings, seed, lifted = job
    import importlib

    from scipy import signal

    from varimu.violin import engine as en
    from varimu.violin import player, score
    from varimu.violin import violin as vn
    from varimu.woodwind.air import Event

    importlib.reload(player)
    for kv in settings:
        k, v = kv.split("=")
        setattr(player, k, float(v))
    m = score.midi(note)
    f0 = 440 * 2 ** ((m - 69) / 12)
    t0, t1 = LEAD_S, LEAD_S + BOW_S + RING_S
    player.STACCATO_SHARE = BOW_S / (t1 - t0)  # the bow stops on the string at t0 + BOW_S
    if lifted:  # the bow lifted at t0 + BOW_S instead, the finger held through the ring
        t1 = t0 + BOW_S
        player.FINGER_HOLD_S = RING_S
    ctl, plan = player.perform(
        [Event(t0, m, True, 0.5), Event(t1, m, False)],
        t0 + BOW_S + RING_S + 0.3,
        (vn.LENGTH_M,) * 4,
        seed=seed,
        natural=True,
        vibrato=False,
        only_string=string,
        articulations=None if lifted else [(t0, t1, "staccato")],
    )
    out = vn.simulate(ctl)
    fs = en.FS_SIM
    x = out["radiated"]
    fk = k_h * f0
    sos = signal.butter(4, [0.97 * fk, 1.03 * fk], "bandpass", fs=fs, output="sos")
    y = signal.sosfiltfilt(sos, x)
    t_stop = t0 + BOW_S + (player.STOP_S if lifted else 0.0)
    win = int(0.05 * fs)

    def lvl(a: float, b: float) -> float:
        i, j = int(a * fs), int(b * fs)
        return float(10 * np.log10(np.mean(y[i:j] ** 2) + 1e-30))

    ref = lvl(t_stop - 0.3, t_stop)
    curve = [round(lvl(t_stop + k * 0.05, t_stop + k * 0.05 + 0.05) - ref, 2) for k in range(22)]
    p = plan.notes[0][2]
    return {
        "note": note,
        "string": "GDAE"[p.string],
        "finger": p.finger,
        "partial": k_h,
        "db_at_0p5_s": round(lvl(t_stop + 0.475, t_stop + 0.525) - ref, 2),
        "curve_db_per_50ms": curve,
        "_wav": vn.to_wav(x, 48_000).astype(np.float32),
        "_win": win,
    }


def peak_hz(x: np.ndarray, fs: float, f_guess: float, rel: float = 0.03) -> tuple[float, float]:
    """The spectral peak near ``f_guess`` (Hann, zero-padded, parabolic on the log magnitude):
    (frequency, amplitude of the sine it is)."""
    n = x.size
    w = np.hanning(n)
    nfft = 1 << int(np.ceil(np.log2(n * 16)))
    sp = np.abs(np.fft.rfft(x * w, nfft))
    f = np.fft.rfftfreq(nfft, 1 / fs)
    band = np.flatnonzero((f > f_guess * (1 - rel)) & (f < f_guess * (1 + rel)))
    i = int(band[np.argmax(sp[band])])
    a, b, c = np.log(sp[i - 1 : i + 2] + 1e-300)
    d = 0.5 * (a - c) / (a - 2 * b + c)
    amp = float(np.exp(b - 0.25 * (a - c) * d)) * 2 / w.sum()
    return float(f[i] + d * (f[1] - f[0])), amp


def fs_measure(y: np.ndarray, fs: float, t_stop: float) -> dict:
    """Fletcher & Sanders' measure on a band-passed signal: its 20 ms level re its maximum over
    the 0.5 s before the stop; the curve from 0.3 s before to 1 s after the stop per 50 ms."""
    win = int(0.02 * fs)
    e = np.convolve(y**2, np.ones(win) / win, mode="same")
    lv = 10 * np.log10(e + 1e-30)
    i_s = int(t_stop * fs)
    ref = float(lv[i_s - int(0.5 * fs) : i_s].max())
    rel = lv - ref

    def at(dt: float) -> float:
        return round(float(rel[i_s + int(dt * fs)]), 2)

    after = rel[i_s:]
    # the decay rate between -5 and -25 dB re the maximum (the first crossings after the stop)
    i5 = np.flatnonzero(after < -5)
    i25 = np.flatnonzero(after < -25)
    rate = None
    if i5.size and i25.size and i25[0] > i5[0]:
        rate = round(20.0 / ((i25[0] - i5[0]) / fs), 1)
    return {
        "at_stop_db": at(0.0),
        "at_0p1_s_db": at(0.1),
        "at_0p25_s_db": at(0.25),
        "at_0p45_s_db": at(0.45),
        "decay_db_per_s_5_to_25": rate,
        "curve_db_per_50ms": [at(-0.3 + 0.05 * k) for k in range(27)],
    }


def _coupling_run(job: dict) -> dict:
    from scipy import signal

    _apply(job["settings"])
    from varimu.violin import body as bd
    from varimu.violin import engine as en
    from varimu.violin import player, score
    from varimu.violin import violin as vn
    from varimu.woodwind.air import Event

    note, string, k_h = job["note"], job["string"], job["partial"]
    m = score.midi(note)
    offset = m - player.OPEN_MIDI[string]
    f_nom = 440 * 2 ** ((m - 69) / 12)
    # the open string the partial meets, and the stop: equal temperament (base), or ``x_m``
    # the open string nearest the partial (a control note meets none: its nearest, for the probe)
    open_hz = [440 * 2 ** ((om - 69) / 12) for om in player.OPEN_MIDI]
    open_s = min(
        (s for s in range(4) if s != string), key=lambda s: abs(np.log(open_hz[s] / (k_h * f_nom)))
    )
    stops = None if job["x_m"] is None else {(string, offset): job["x_m"]}
    t0 = LEAD_S
    t_end = t0 + BOW_S + RING_S
    player.STACCATO_SHARE = BOW_S / (t_end - t0)
    lifted = job.get("lifted", False)
    if lifted:  # the bow lifted at t0 + BOW_S (its stop, then off), the finger held
        t_end = t0 + BOW_S
        player.FINGER_HOLD_S = RING_S
    if job["no_intonation"]:
        player.INTONATION_CENTS = 0.0
    ctl, plan = player.perform(
        [Event(t0, m, True, job["velocity"]), Event(t_end, m, False)],
        t0 + BOW_S + RING_S + 0.3,
        (vn.LENGTH_M,) * 4,
        seed=job["seed"],
        natural=True,
        vibrato=job["vibrato"],
        only_string=string,
        stops=stops,
        tensions_n=tuple(vn.tensions_n()),
        articulations=None if lifted else [(t0, t_end, "staccato")],
    )
    grids = vn.grids()
    zoff = np.concatenate([[0], np.cumsum([g.n for g in grids])])
    x_stop = job["x_m"] if job["x_m"] is not None else player.stop_m(vn.LENGTH_M, offset)
    i_play = int(round(0.5 * x_stop / grids[string].h))
    i_open = grids[open_s].n // 2
    probes = (int(zoff[0]), int(zoff[string] + i_play), int(zoff[open_s] + i_open))
    tor = vn.TORSION_ON
    out = en.simulate(
        grids,
        bd.with_mute(vn.body(None), 0.0, vn.MUTE_F_HZ, vn.MUTE_Q),
        vn.FRICTION,
        vn.FINGER,
        vn.BOW_WIDTH_M,
        ctl,
        probes=probes,
        torsion=vn.torsion_grids() if tor else None,
        bow_model=vn.bow_model(vn.BOW, vn.bowing_speed(ctl)),
    )
    fs = en.FS_SIM
    pr = out["probe"]
    t_stop = t0 + BOW_S + (player.STOP_S if lifted else 0.0)
    a, b = int((t_stop - 0.55) * fs), int((t_stop - 0.05) * fs)
    f_play, amp_play = peak_hz(pr[a:b, 1], fs, f_nom)
    _, amp_w = peak_hz(pr[a:b, 0], fs, f_play, 0.01)
    _, amp_open = peak_hz(pr[a:b, 2], fs, k_h * f_play, 0.01)
    c, d = int((t_stop + 0.15) * fs), int((t_stop + 1.15) * fs)
    f_open, _ = peak_hz(pr[c:d, 2], fs, open_hz[open_s])
    x = out["radiated"]
    fk = k_h * f_play
    sos = signal.butter(4, [0.97 * fk, 1.03 * fk], "bandpass", fs=fs, output="sos")
    y = signal.sosfiltfilt(sos, x)
    meas = fs_measure(y, fs, t_stop)
    # the open string's own ring, its probe's band at the open string's pitch
    yo = signal.sosfiltfilt(
        signal.butter(4, [0.97 * f_open, 1.03 * f_open], "bandpass", fs=fs, output="sos"),
        pr[:, 2],
    )
    ring = fs_measure(yo, fs, t_stop)
    cents = 1200 * np.log2(k_h * f_play / f_open)
    res = {
        "note": note,
        "string": "GDAE"[string],
        "open_string": "GDAE"[open_s],
        "partial": k_h,
        "vibrato": job["vibrato"],
        "x_m": round(float(x_stop), 6),
        "f_played_hz": round(f_play, 3),
        "f_open_hz": round(f_open, 3),
        "cents_off_open": round(float(cents), 2),
        "open_per_bridge": round(amp_open / amp_w, 1) if amp_w > 0 else None,
        "open_per_played_db": round(float(20 * np.log10(amp_open / amp_play)), 2),
        "radiated": meas,
        "open_probe": ring,
    }
    if job.get("wav"):
        res["_wav"] = vn.to_wav(x, 48_000).astype(np.float32)
    return res


def coupling(args) -> None:
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    notes = [(n.split(":")[0], int(n.split(":")[1]), int(n.split(":")[2])) for n in args.notes]
    base = dict(
        settings=args.set,
        seed=args.seed,
        vibrato=False,
        velocity=args.velocity,
        no_intonation=True,
        lifted=args.lifted,
        x_m=None,
    )
    # 1: equal temperament, no intonation error: where the stop sounds against the open string
    with ProcessPoolExecutor(args.workers) as ex:
        cal = list(
            ex.map(
                _coupling_run,
                [dict(base, note=n, string=s, partial=k) for n, s, k in notes],
            )
        )
    jobs = []
    for (n, s, k), r in zip(notes, cal, strict=True):
        # the stop that sounds in tune with the open string: the length scales as 1 / f
        # (a control note, far from any open string's partial, keeps its equal temperament)
        c_off = r["cents_off_open"] if abs(r["cents_off_open"]) < 50 else 0.0
        x0 = r["x_m"] * 2 ** (c_off / 1200)
        for c in args.cents:
            jobs.append(
                dict(
                    base,
                    note=n,
                    string=s,
                    partial=k,
                    vibrato=args.vibrato,
                    x_m=x0 * 2 ** (-c / 1200),
                    target_cents=c,
                    wav=args.wav,
                )
            )
    with ProcessPoolExecutor(args.workers) as ex:
        rows = list(ex.map(_coupling_run, jobs))
    import soundfile as sf

    from varimu.violin import playback

    for j, r in zip(jobs, rows, strict=True):
        r["target_cents"] = j["target_cents"]
        wav = r.pop("_wav", None)
        if wav is not None:
            tag = f"{r['note'].replace('#', 's')}_on_{r['string']}_{j['target_cents']:+g}c"
            tag += "_vib" if args.vibrato else ""
            tag += "_lifted" if args.lifted else ""
            sf.write(out / f"{tag}.wav", wav / playback.FULL_SCALE_PA, 48_000, subtype="FLOAT")
    res = {
        "fletcher_sanders": {
            "D on G": "fundamental -3 dB re its maximum at the stop, -17 dB ~0.25 s after, then "
            "~65 dB/s, past -32 dB ~0.45 s after (Fig. 15, vibrato tones)",
            "A# on G": "fundamental ~-25 dB within ~0.07 s of the stop (~350 dB/s)",
        },
        "settings": args.set,
        "vibrato": args.vibrato,
        "lifted": args.lifted,
        "calibration": cal,
        "rows": rows,
    }
    name = args.name or (
        "coupling" + ("_vib" if args.vibrato else "") + ("_lifted" if args.lifted else "") + ".json"
    )
    (out / name).write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    for r in cal:
        print(
            "ET:",
            r["note"],
            "on",
            r["string"],
            "plays",
            r["f_played_hz"],
            "open",
            r["f_open_hz"],
            "->",
            r["cents_off_open"],
            "c",
        )
    for r in rows:
        m = r["radiated"]
        print(
            f"{r['note']} on {r['string']} {r['target_cents']:+5.1f} c "
            f"({r['cents_off_open']:+6.2f}): "
            f"open/bridge {r['open_per_bridge']}, open re played {r['open_per_played_db']} dB | "
            f"stop {m['at_stop_db']} +0.1 {m['at_0p1_s_db']} +0.25 {m['at_0p25_s_db']} "
            f"+0.45 {m['at_0p45_s_db']} rate {m['decay_db_per_s_5_to_25']} | open probe rate "
            f"{r['open_probe']['decay_db_per_s_5_to_25']}"
        )


def main() -> None:
    import soundfile as sf

    from varimu.violin import playback

    ap = argparse.ArgumentParser()
    ap.add_argument("mode", nargs="?", default="stop", choices=["stop", "coupling"])
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--set", nargs="*", default=[])
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--lifted", action="store_true", help="the bow lifted, not resting")
    ap.add_argument("--notes", nargs="*", default=["D4:0:1", "A#3:0:1"])
    ap.add_argument("--cents", nargs="*", type=float, default=[0.0])
    ap.add_argument("--vibrato", action="store_true")
    ap.add_argument("--velocity", type=float, default=0.5)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--wav", action="store_true")
    ap.add_argument("--name", default=None)
    args = ap.parse_args()
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    if args.mode == "coupling":
        coupling(args)
        return
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    jobs = [(n, s, k, args.set, 1, args.lifted) for n, s, k in NOTES]
    with ProcessPoolExecutor(args.workers) as ex:
        rows = list(ex.map(_run, jobs))
    for r in rows:
        wav = r.pop("_wav")
        r.pop("_win")
        name = f"{r['note'].replace('#', 's')}_on_{r['string']}.wav"
        sf.write(out / name, wav / playback.FULL_SCALE_PA, 48_000, subtype="FLOAT")
    res = {
        "fletcher_sanders": "D on the G string: the fundamental 17 dB down 1/2 s after the bow",
        "rows": rows,
    }
    (out / "afterring.json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    for r in rows:
        print(
            r["note"],
            "on",
            r["string"],
            "at 0.5 s",
            r["db_at_0p5_s"],
            "dB",
            r["curve_db_per_50ms"][::2],
        )


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "scripts"))
    main()
