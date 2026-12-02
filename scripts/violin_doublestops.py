"""Double stops and chords (docs/VIOLIN_PLAN.md "Double stops and chords").

No recording in the reference sets has double stops, so ``held`` checks what physics and a player's
practice can: a double stop held at mf (``player.perform(chords=)``) and each of its notes alone,
each string's motion by S08's classifier on its own slip (``violin_listen.classify``: both strings
must be in Helmholtz motion), each voice's sounding pitch from its string (the probe-free way: the
string's slip spectrum's peak) and the interval against the pure one (``player.JUST_CENTS``), and
each voice's level in the sound (its fundamental band) against the same note alone.

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_doublestops.py held [--set K=V ...]
        [--vibrato] [--out DIR] [--name NAME]

-> reports/violin/doublestops/held.json (+ the wavs)

``take``: listening takes at the fixed playback level through ``violin_meditation.play``, each
chord's every voice judged on its own string (a tremolo voice by its strokes, as ``play`` judges
tremolo notes): ``winter`` Vivaldi's Winter bars 47-56 with both voices
(``violin_vivaldi.tremolo_double_piece``; its upper voice alone is session 10's
``articulations/takes/winter_tremolo``), ``cadence`` a cadence of our own in G (not from a score:
held double stops, then rolled three- and four-note chords, each its own down-bow at f).

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_doublestops.py take winter|cadence
        [--seed 1]

-> reports/violin/doublestops/takes/<name>{,_plate}.wav, .json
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
OUT = ROOT / "reports" / "violin" / "doublestops"
sys.path.insert(0, str(ROOT / "scripts"))
LEAD_S = 0.3
HOLD_S = 1.5
# (low, high): open fifths, a flat-finger fifth, thirds and sixths in first position, an octave,
# a seventh, and Winter's high sixths and third (bars 48-50)
PAIRS = [
    ("G3", "D4"),
    ("D4", "A4"),
    ("E4", "B4"),
    ("Bb4", "D5"),
    ("F#4", "D5"),
    ("A4", "C#5"),
    ("D4", "D5"),
    ("A4", "G5"),
    ("Bb5", "Db6"),
    ("Ab5", "F6"),
    ("C6", "Eb6"),
]


def _run(job: dict) -> dict:
    import importlib

    from violin_listen import classify
    from violin_multislip import settle_time, voice_onset

    from varimu.violin import engine as en
    from varimu.violin import player, score
    from varimu.violin import violin as vn
    from varimu.woodwind.air import Event

    importlib.reload(player)
    for kv in job["settings"]:
        k, v = kv.split("=")
        setattr(player, k, float(v))
    ms = tuple(score.midi(n) for n in job["notes"])
    t0, t1 = LEAD_S, LEAD_S + HOLD_S
    events = []
    for m in ms:
        events += [Event(t0, m, True, job.get("vel", 0.5)), Event(t1, m, False)]
    events.sort(key=lambda e: (e.t_s, e.on))
    chords = [(t0, t1, tuple(sorted(ms)))] if len(ms) > 1 else None
    kw = {}
    if job.get("string") is not None:  # a note alone: on its chord's string, in its position
        kw = {"only_string": job["string"], "position": job["position"]}
    ctl, plan = player.perform(
        events,
        t1 + 0.4,
        (vn.LENGTH_M,) * 4,
        seed=job["seed"],
        natural=True,
        vibrato=job["vibrato"],
        tensions_n=tuple(vn.tensions_n()),
        chords=chords,
        **kw,
    )
    out = vn.simulate(ctl)
    fs = en.FS_SIM
    a, b = int((t0 + 0.3) * fs), int((t1 - 0.05) * fs)
    vb = float(np.median(np.abs(ctl.bow_v_m_s[a:b])))
    sgn = np.sign(ctl.bow_v_m_s[a:b])
    places = player.chord_places(ms, 1) if len(ms) > 1 else [plan.notes[0][2]]
    res = {"notes": job["notes"], "voices": []}
    x = out["radiated"]
    for m, p in zip(sorted(ms), places, strict=True):
        f_nom = 440 * 2 ** ((m - 69) / 12)
        dv = out["slip"][a:b, p.string] * sgn
        # the voice's pitch: the string's slip spectrum's peak near the note
        seg = out["slip"][a:b, p.string]
        nfft = 1 << 20
        sp = np.abs(np.fft.rfft((seg - seg.mean()) * np.hanning(seg.size), nfft))
        f = np.fft.rfftfreq(nfft, 1 / fs)
        w = (f > f_nom * 0.97) & (f < f_nom * 1.03)
        f0 = float(f[w][np.argmax(sp[w])])
        from scipy import signal

        sos = signal.butter(4, [0.97 * f0, 1.03 * f0], "bandpass", fs=fs, output="sos")
        lvl = 10 * np.log10(np.mean(signal.sosfiltfilt(sos, x)[a:b] ** 2) + 1e-30)
        force = float(np.median(ctl.bow_force_n[a:b, p.string]))
        # the attack: the pre-Helmholtz transient from the voice's own arrival (``voice_onset``)
        i_on = voice_onset(ctl.bow_force_n[:, p.string], int(t0 * fs), a, b)
        i_hi = int(t1 * fs)
        sgn_all = np.sign(ctl.bow_v_m_s[i_on:i_hi] + 1e-12)
        settle = settle_time(
            out["slip"][i_on:i_hi, p.string] * sgn_all, f0, ctl.bow_v_m_s[i_on:i_hi], fs
        )
        res["voices"].append(
            {
                "midi": m,
                "string": "GDAE"[p.string],
                "finger": p.finger,
                "f0_hz": round(f0, 3),
                "motion": classify(dv, f0, vb, fs),
                "level_db": round(float(lvl), 2),
                "force_n": round(force, 4),
                "settle_s": settle,
            }
        )
    if len(ms) > 1:
        v = res["voices"]
        iv = sorted(ms)[-1] - sorted(ms)[0]
        res["interval_cents"] = round(1200 * float(np.log2(v[-1]["f0_hz"] / v[0]["f0_hz"])), 2)
        res["just_cents"] = round(100 * iv + player.JUST_CENTS[iv % 12], 2)
    res["_wav"] = vn.to_wav(x, 48_000).astype(np.float32)
    return res


def held(args) -> None:
    import soundfile as sf

    from varimu.violin import playback as pb
    from varimu.violin import player, score

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    base = {"settings": args.set, "seed": args.seed, "vibrato": args.vibrato, "vel": args.vel}
    jobs = []
    for lo, hi in PAIRS:
        ps = player.chord_places((score.midi(lo), score.midi(hi)), 1)
        jobs.append({**base, "notes": (lo, hi)})
        for n, p in zip((lo, hi), ps, strict=True):  # each note alone, on its chord's string
            jobs.append({**base, "notes": (n,), "string": p.string, "position": p.position})
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    with ProcessPoolExecutor(args.workers) as ex:
        rows = list(ex.map(_run, jobs))
    tag = ("_vib" if args.vibrato else "") + (f"_v{args.vel:g}" if args.vel != 0.5 else "")
    for r in rows:
        wav = r.pop("_wav")
        if len(r["notes"]) > 1:
            name = "_".join(n.replace("#", "s") for n in r["notes"]) + tag + ".wav"
            sf.write(out / name, wav / pb.FULL_SCALE_PA, 48_000, subtype="FLOAT")
    summary = []
    for k in range(len(PAIRS)):
        d, s1, s2 = rows[3 * k], rows[3 * k + 1], rows[3 * k + 2]
        row = {
            "pair": "/".join(d["notes"]),
            "motions": [v["motion"] for v in d["voices"]],
            "alone": [s1["voices"][0]["motion"], s2["voices"][0]["motion"]],
            "fingers": [(v["string"], v["finger"]) for v in d["voices"]],
            "interval_cents": d["interval_cents"],
            "just_cents": d["just_cents"],
            "level_re_alone_db": [
                round(d["voices"][0]["level_db"] - s1["voices"][0]["level_db"], 2),
                round(d["voices"][1]["level_db"] - s2["voices"][0]["level_db"], 2),
            ],
            "settle_s": [v["settle_s"] for v in d["voices"]],
            "settle_alone_s": [s1["voices"][0]["settle_s"], s2["voices"][0]["settle_s"]],
            "force_re_alone": [
                round(d["voices"][0]["force_n"] / max(s1["voices"][0]["force_n"], 1e-9), 3),
                round(d["voices"][1]["force_n"] / max(s2["voices"][0]["force_n"], 1e-9), 3),
            ],
        }
        summary.append(row)
        print(
            f"{row['pair']:9s} {row['fingers']} {row['motions']} (alone {row['alone']}) "
            f"interval {row['interval_cents']} (just {row['just_cents']}) "
            f"level re alone {row['level_re_alone_db']} force x {row['force_re_alone']} "
            f"settle {row['settle_s']} (alone {row['settle_alone_s']})"
        )
    hm = np.mean([m == "helmholtz" for r in summary for m in r["motions"]])
    print("Helmholtz share of the voices:", round(float(hm), 3))
    for key in ("settle_s", "settle_alone_s"):
        st = np.array([x for r in summary for x in r[key]], dtype=float)
        print(
            key,
            "median",
            round(float(np.nanmedian(st)), 3),
            "within 90 ms",
            round(float(np.mean(st <= 0.09)), 2),
        )
    name = args.name or f"held{tag}"
    (out / f"{name}.json").write_text(
        json.dumps({"set": args.set, "summary": summary, "rows": rows}, indent=1) + "\n",
        encoding="utf-8",
    )


def cadence_piece():
    """A cadence in G of our own (not a score): two held double stops, then rolled chords."""
    from varimu.violin import score

    rows = [
        (1, [("G3/D4", 2, 1, ""), ("B3/G4", 2, 2, "")]),
        (2, [("D4/A4/F#5", 2, 3, ""), ("G3/D4/B4/G5", 2, 4, "")]),
        (3, [("C4/G4/E5", 2, 5, ""), ("D4/A4/F#5", 2, 6, "")]),
        (4, [("G3/D4/B4/G5", 4, 7, "t")]),
    ]
    dyn = [(1, 0, 0.7), (4, 4, 0.7)]
    return score.Piece(rows, dyn, 60.0, sections={"all": (1, 4)})


def changes_piece(voice: str = "chord", vel: float = 0.7):
    """The eleven ``PAIRS`` as detached chords at ``vel``, each played twice (down-bow, up-bow), a
    beat each at 60 bpm, so every chord after the first starts at a bow change; ``voice`` "low" /
    "high" plays only that note of each pair (the same line as single notes)."""
    from varimu.violin import score

    cells = []
    for lo, hi in PAIRS:
        name = {"chord": f"{lo}/{hi}", "low": lo, "high": hi}[voice]
        cells += [name, name]
    rows = []
    for k in range(0, len(cells), 4):
        bar = k // 4 + 1
        rows.append((bar, [(c, 1, k + j + 1, "") for j, c in enumerate(cells[k : k + 4])]))
    last = rows[-1][0]
    return score.Piece(rows, [(1, 0, vel), (last, 4, vel)], 60.0, sections={"all": (1, last)})


def _changes_job(job: tuple) -> dict:
    import violin_meditation as vm

    from varimu.violin import player

    voice, vel, seed, out, settings = job
    for kv in settings:  # e.g. CHORD_BETA_ON=low (pool workers: set per job)
        k, v = kv.split("=")
        setattr(player, k, type(getattr(player, k))(v))
    pc = changes_piece(voice, vel)
    res = vm.play(pc, (1, pc.score[-1][0]), f"changes_{voice}", Path(out), seed=seed)
    return {
        "voice": voice,
        "notes": [
            {
                "midi": n["midi"],
                "string": n.get("string"),
                "motion": n["motion"],
                "settle_s": n.get("settle_s"),
                "voice_settle_s": n.get("voice_settle_s"),
            }
            for n in res["notes"]
        ],
    }


def changes(args) -> None:
    """Chords' attacks at a bow change (``changes_piece``): each chord's voices from their own
    arrival (``violin_meditation.play``'s ``voice_settle_s``) against the same notes alone."""
    out = Path(args.out) / "changes"
    out.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    jobs = [(v, args.vel, args.seed, str(out), args.set) for v in ("chord", "low", "high")]
    with ProcessPoolExecutor(3) as ex:
        rows = {r["voice"]: r for r in ex.map(_changes_job, jobs)}
    ch = rows["chord"]["notes"]
    lo = [n["settle_s"] for n in rows["low"]["notes"]]
    hi = [n["settle_s"] for n in rows["high"]["notes"]]
    vlo = [n["voice_settle_s"][0] for n in ch]
    vhi = [n["voice_settle_s"][-1] for n in ch]
    summary = {}
    for key, st in (("chord_low", vlo), ("chord_high", vhi), ("alone_low", lo), ("alone_high", hi)):
        a = np.array(st, dtype=float)
        summary[key] = {
            "median_s": round(float(np.nanmedian(a)), 3),
            "within_90ms": round(float(np.mean(a <= 0.09)), 2),
            # a pair's first chord (from another chord) and its repeat (the same chord, up-bow)
            "first_vs_repeat_s": [
                round(float(np.nanmedian(a[0::2])), 3),
                round(float(np.nanmedian(a[1::2])), 3),
            ],
        }
        print(key, summary[key])
    for k in range(len(ch)):
        print(
            f"{'/'.join(PAIRS[k // 2]):9s} {'down' if k % 2 == 0 else 'up  '} "
            f"chord {ch[k]['voice_settle_s']} {ch[k]['motion']}  alone {lo[k]} {hi[k]}"
        )
    (out / f"{args.name or 'changes'}_v{args.vel:g}.json").write_text(
        json.dumps({"vel": args.vel, "summary": summary, "rows": rows}, indent=1) + "\n",
        encoding="utf-8",
    )


def take(which: str, seed: int, out: Path) -> None:
    import violin_articulations as va
    import violin_meditation as vm
    import violin_vivaldi as vv

    from varimu.violin import engine as en

    piece, bars, name = {
        "winter": (vv.tremolo_double_piece(), (47, 56), "winter_tremolo_double"),
        "cadence": (cadence_piece(), (1, 4), "cadence"),
    }[which]
    res = vm.play(piece, bars, name, out, seed=seed, extra={"chords": True})
    ctl, sch, o = res["_ctl"], res["_schedule"], res["_out"]
    fs = en.FS_SIM
    trem = {round(a, 6): (a, b) for a, b, _r in sch.tremolo}
    rows = []
    placed = {round(t, 6): ps for t, ps in res["_plan"].chords}
    for a, b, ms in sch.chords:
        ps = placed[round(a, 6)]  # as the player placed it (held notes kept: ``CHORD_KEEP``)
        voices = []
        for m, p in zip(ms, ps, strict=True):
            f0 = 440 * 2 ** ((m - 69) / 12)
            dv = o["slip"][:, p.string] * np.sign(ctl.bow_v_m_s + 1e-12)
            if round(a, 6) in trem:
                c = va.stroke_classes(dv, ctl.bow_v_m_s, f0, int(a * fs), int(b * fs), fs)
                share = c.count("helmholtz") / len(c) if c else 0.0
                voices.append({"midi": m, "string": "GDAE"[p.string], "helmholtz_strokes": share})
            else:
                from violin_listen import classify

                lo, hi = int((a + 0.15) * fs), int(b * fs)
                vb = float(np.median(np.abs(ctl.bow_v_m_s[lo:hi])))
                # a rolled chord's lower pair is left after ROLL_S: only the voices it ends on
                held = len(ms) <= 2 or p.string >= ps[-2].string
                voices.append(
                    {
                        "midi": m,
                        "string": "GDAE"[p.string],
                        "motion": classify(dv[lo:hi], f0, vb, fs) if held else "rolled",
                    }
                )
        rows.append({"t": round(a, 3), "chord": ms, "voices": voices})
    ok = [
        v.get("helmholtz_strokes", 1.0 if v.get("motion") == "helmholtz" else 0.0)
        for r in rows
        for v in r["voices"]
        if v.get("motion") != "rolled"
    ]
    summary = {"chords": len(rows), "voices_helmholtz_mean": round(float(np.mean(ok)), 3)}
    print(name, summary, {k: res[k] for k in res if not k.startswith("_") and "spl" in k})
    for r in rows:
        print(r["t"], r["chord"], r["voices"])
    (out / f"{name}_voices.json").write_text(
        json.dumps({"summary": summary, "rows": rows}, indent=1) + "\n", encoding="utf-8"
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["held", "take", "changes"])
    ap.add_argument("which", nargs="?", default="winter")
    ap.add_argument("--set", nargs="*", default=[])
    ap.add_argument("--vibrato", action="store_true")
    ap.add_argument("--vel", type=float, default=0.5)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--name", default=None)
    args = ap.parse_args()
    if args.mode == "take":
        take(args.which, args.seed, Path(args.out) / "takes")
        return
    if args.mode == "changes":
        changes(args)
        return
    held(args)


if __name__ == "__main__":
    main()
