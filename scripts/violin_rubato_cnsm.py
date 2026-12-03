"""VN5b's second player (docs/VIOLIN_PLAN.md "Timing rules"): the CNSM dataset's motion-capture
soloist, two of his five excerpts aligned to public-domain scores take by take (3 violins x 3
takes), so what he repeats (intention) and what varies (the random part) separate.

The excerpts (identified by pitch sequence against the scores; the paper names no works):
- Bach, Partita No. 2 BWV 1004, Allemanda, the upbeat to bar 4's first note: the Mutopia Project's
  edition (Mutopia-2010/02/03-1423, from the Bach-Gesellschaft 1879, Band 27.1, Creative Commons
  Attribution-ShareAlike 3.0; web: https://www.mutopiaproject.org/ftp/BachJS/BWV1004/bwv-1004_1/),
  pitches and rhythm from its MIDI, slurs from its .ly;
- Tchaikovsky, Violin Concerto Op. 35, i, the solo's entrance, bar 23 to bar 29's first note: the
  Mutopia Project's edition (Mutopia-2017/11/06-466, from Eulenburg 1920, Public Domain; web:
  https://www.mutopiaproject.org/ftp/TchaikovskyPI/O35/tchai_op35/), the solo's MIDI track and
  ``mvmt1/solo.ily``'s slurs; its grace notes and turns left out (the aligner's notes are 35 ms
  and more), the rest in bar 28 counted in the F#4 before it.
The other three (Mozart K. 219 i bars 40-45, Glazunov Op. 82 bars 1-7, Sibelius Op. 47 bars 4-18)
have no machine-readable public-domain score (Sibelius is not public domain in the EU until
2028): skipped. Sources in the ignored ``cache/violin/sources/cnsm_scores/``.

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_rubato_cnsm.py align | analyse

-> reports/violin/rubato/cnsm_{align,analysis}.json
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "violin" / "rubato"
ZIP = ROOT / "real instrument samples" / "violin-zenodo" / "dataset.zip"
sys.path.insert(0, str(ROOT / "scripts"))

T6 = 1 / 6  # a triplet sixteenth, in quarters
# (bar, pitch, quarters, stroke): notes sharing a stroke are slurred
EXCERPTS = {
    "Bach": {
        "tempo_bpm": 60.0,  # provisional: the takes' median is measured; this sets the features
        "keys": {0: 2},  # D minor (the tonic D)
        "phrases": ((0, 4),),
        "notes": [
            (0, "D4", 0.25, 1),
            (1, "D4", 0.75, 2), (1, "E4", 0.25, 3), (1, "F4", 0.25, 4), (1, "G4", 0.25, 5),
            (1, "A4", 0.25, 6), (1, "A#4", 0.25, 7), (1, "C#4", 0.25, 8), (1, "A#4", 0.25, 9),
            (1, "A4", 0.25, 9), (1, "G4", 0.25, 9), (1, "E5", 0.75, 10), (1, "G4", 0.25, 11),
            (2, "F4", 0.25, 12), (2, "C#4", 0.25, 12), (2, "D4", 0.25, 13), (2, "A3", 0.25, 13),
            (2, "A#3", 0.25, 14), (2, "D4", 0.25, 14), (2, "F4", 0.25, 15), (2, "G4", 0.25, 15),
            (2, "C#4", 0.25, 16), (2, "A3", 0.25, 17), (2, "C#4", 0.25, 18), (2, "E4", 0.25, 19),
            (2, "A4", T6, 20), (2, "G4", T6, 20), (2, "F4", T6, 20),
            (2, "G4", T6, 21), (2, "F4", T6, 21), (2, "E4", T6, 21),
            (3, "F4", 0.25, 22), (3, "D4", 0.25, 23), (3, "F4", 0.25, 24), (3, "A4", 0.25, 25),
            (3, "A#4", T6, 26), (3, "A4", T6, 26), (3, "G4", T6, 26),
            (3, "A4", T6, 27), (3, "G4", T6, 27), (3, "F4", T6, 27),
            (3, "E4", 0.25, 28), (3, "G4", 0.25, 29), (3, "A#4", 0.25, 30), (3, "D5", 0.25, 31),
            (3, "C5", T6, 32), (3, "A#4", T6, 32), (3, "A4", T6, 32),
            (3, "A#4", T6, 33), (3, "A4", T6, 33), (3, "G4", T6, 33),
            (4, "A4", 1.0, 34),
        ],
    },
    "Tchaikovsky": {
        "tempo_bpm": 85.0,  # the Mutopia MIDI's tempo here (705882 us a quarter; provisional)
        "keys": {0: 2},  # D major (bars 23-27 on its dominant A)
        "phrases": ((23, 27), (28, 29)),
        "notes": [
            (23, "A3", 0.5, 1), (23, "A#3", 1.5, 1), (23, "A3", 0.5, 2), (23, "C#4", 0.5, 2),
            (23, "E4", 0.5, 2),
            (24, "G4", 1 / 3, 2), (24, "A4", 1 / 3, 2), (24, "C#5", 1 / 3, 2),
            (24, "E5", 0.25, 2), (24, "G5", 0.25, 2), (24, "A5", 0.25, 2), (24, "C#6", 0.25, 2),
            (24, "E6", 0.5, 2), (24, "D6", 0.5, 3), (24, "C#6", 0.5, 3), (24, "A#5", 0.5, 3),
            (25, "A5", 0.5, 4), (25, "G#5", 0.5, 5), (25, "A5", 0.5, 5), (25, "A#5", 0.5, 5),
            (25, "B5", 1.0, 6), (25, "A5", 0.5, 7), (25, "G#5", 0.5, 7),
            (26, "C#5", 1.0, 7), (26, "D5", 0.5, 8), (26, "D#5", 0.5, 8), (26, "F#5", 1.0, 8),
            (26, "E5", 0.5, 9), (26, "C#5", 0.5, 9),
            (27, "A4", 0.5, 9), (27, "G#4", 0.5, 10), (27, "A4", 0.5, 10), (27, "A#4", 0.5, 10),
            (27, "B4", 0.5, 10), (27, "A4", 1.0, 11), (27, "G4", 0.5, 12),
            (28, "F#4", 1.0, 13), (28, "F#4", 2.0, 14),
            (28, "E4", 0.25, 15), (28, "D4", 0.25, 15), (28, "F#4", 0.25, 15), (28, "A4", 0.25, 15),
            (29, "E4", 1.5, 16),
        ],
    },
}  # fmt: skip


def takes(excerpt: str) -> list[dict]:
    with zipfile.ZipFile(ZIP) as z:
        rows = list(csv.DictReader(io.StringIO(z.read("mocap/dataset.csv").decode())))
    return [r for r in rows if r["excerpt"] == excerpt and r["folder"].startswith("Phase 1/")]


def _audio(folder: str):
    import soundfile as sf

    from varimu.violin import vibrato_rules as vr

    with zipfile.ZipFile(ZIP) as z:
        raw = z.read("mocap/" + folder + "/recording.wav")
    x, fs = sf.read(io.BytesIO(raw))
    if x.ndim > 1:  # the sound is on one channel, the other silent
        x = x[:, int(np.argmax(np.sqrt(np.mean(x * x, axis=0))))]
    return vr.denoise(x.astype(float), fs), float(fs)


def _align(job: tuple[str, dict]) -> dict:
    from varimu.violin import align, score

    excerpt, row = job
    ex = EXCERPTS[excerpt]
    x, fs = _audio(row["folder"])
    midis = [score.midi(n[1]) for n in ex["notes"]]
    sp = align.spectrogram(x, fs)
    # where he plays: the frames above the take's level floor
    lvl = sp.level_db
    on = np.flatnonzero(lvl > np.percentile(lvl, 95) - 35)
    t0, t1 = max(0.0, float(sp.t_s[on[0]]) - 0.3), float(sp.t_s[on[-1]]) + 0.3
    # the tuning from the note tracker's median pitch (scripts/violin_vibrato_rules.py measure):
    # align.tuning_cents's circular mean read these takes 15-50 c higher and, on five Tchaikovsky
    # takes, a semitone off
    tune = row["tracker_tuning_cents"]
    beats = [n[2] for n in ex["notes"]]
    if row.get("method", "durations") == "durations":
        spans, emit, times = align.align_durations(sp, midis, beats, tune, t0, t1)
    else:
        spans, emit, times = align.align(sp, midis, tune, t0, t1)
    spans = align.split_repeats(sp, spans, midis, beats)
    # an independent check: the note tracker's onsets (vibrato_rules.track_notes) of the same
    # pitch near each aligned onset
    agree = []
    for (a, _b), m in zip(spans, midis, strict=True):
        near = [
            abs(q["t0"] - a) for q in row["tracked"] if q["midi"] == m and abs(q["t0"] - a) < 0.15
        ]
        agree.append(min(near) if near else None)
    margins = []
    for j, (a, b) in enumerate(spans):
        k = np.flatnonzero((times >= a) & (times < b))
        margins.append(float(np.median(emit[j, k])) if k.size else None)
    return {
        "excerpt": excerpt,
        "folder": row["folder"],
        "violin": row["violin"],
        "take": row["take"],
        "tuning_cents": tune,
        "onsets_s": [a for a, _b in spans],
        "last_end_s": spans[-1][1],
        "margins": margins,
        "tracker_dt_s": agree,
        "method": row.get("method", "durations"),
    }


def cmd_align(args) -> None:
    tracked, tnotes = {}, {}
    for r in json.loads(
        (ROOT / "reports" / "violin" / "vibrato_rules" / "notes.json").read_bytes()
    ):
        if r["player"] == "cnsm":
            k = (r["excerpt"], r["violin"], r["take"])
            tracked[k] = r["tuning_cents"]
            tnotes.setdefault(k, []).append({"t0": r["t0"], "midi": r["midi"]})
    jobs = []
    for ex in args.only:
        for r in takes(ex):
            k = (ex, r["violin"], r["take"])
            jobs.append(
                (
                    ex,
                    {
                        **r,
                        "tracker_tuning_cents": tracked[k],
                        "tracked": tnotes[k],
                        "method": args.method,
                    },
                )
            )
    out = []
    with ProcessPoolExecutor(args.workers) as pool:
        for res in pool.map(_align, jobs):
            dt = [x for x in res["tracker_dt_s"] if x is not None]
            ok = sum(1 for x in dt if x <= 0.05) / len(res["tracker_dt_s"])
            print(
                res["folder"],
                f"tuning {res['tuning_cents']:+.1f} c, tracker within 50 ms {ok:.0%}",
                flush=True,
            )
            out.append(res)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / args.out).write_bytes(json.dumps(out, indent=1).encode("utf-8"))


def ioi_matrix(excerpt: str, rows: list[dict]):
    """Per take, each note's log IOI ratio (its IOI over its value, the take's mean out): (takes x
    notes before the last), the takes' rows, their tempos (bpm)."""
    beats = np.array([n[2] for n in EXCERPTS[excerpt]["notes"]])[:-1]
    sel = [r for r in rows if r["excerpt"] == excerpt]
    m, tempos = [], []
    for r in sel:
        on = np.array(r["onsets_s"])
        lr = np.log(np.diff(on) / beats)
        tempos.append(60.0 * np.exp(-lr.mean()))
        m.append(lr - lr.mean())
    return np.array(m), sel, np.array(tempos)


def spectral_beta(r: np.ndarray) -> float:
    """The exponent beta of power ~ 1 / f^beta over the note index, from the takes' periodograms
    (each row mean-free, Hann-windowed), averaged, fitted in log-log over all bins but DC."""
    n = r.shape[1]
    w = np.hanning(n)
    p = np.mean([np.abs(np.fft.rfft((x - x.mean()) * w)) ** 2 for x in r], axis=0)
    fr = np.fft.rfftfreq(n)
    k = slice(1, None)
    return float(-np.polyfit(np.log(fr[k]), np.log(p[k]), 1)[0])


def cmd_analyse(args) -> None:
    import violin_rubato as vrb  # noqa: F401  (the Méditation's measure floor below)

    from varimu.violin import score
    from varimu.violin import timing_rules as tr

    rows = json.loads((OUT / "cnsm_align.json").read_bytes())
    rep = {}
    for excerpt in args.only:
        m, sel, tempos = ioi_matrix(excerpt, rows)
        # trusted IOIs: both onsets within 50 ms of the tracker's in every take
        ok_on = np.array([[x is not None and x <= 0.05 for x in r["tracker_dt_s"]] for r in sel])
        ok = np.all(ok_on[:, :-1] & ok_on[:, 1:], axis=0)[: m.shape[1]]
        intention = m.mean(0)
        rnd = m - intention
        # the violin's share: each violin's mean over its takes re the intention
        vio = np.array([r["violin"] for r in sel])
        by_v = {v: rnd[vio == v].mean(0) for v in np.unique(vio)}
        within = np.array([rnd[i] - by_v[vio[i]] for i in range(len(sel))])
        lag1 = float(np.mean([np.corrcoef(x[:-1], x[1:])[0, 1] for x in rnd]))
        # the onsets' deviations (seconds): each take's onsets about its own straight line
        on_dev = []
        for r in sel:
            on = np.array(r["onsets_s"])
            nominal = np.r_[0.0, np.cumsum([n[2] for n in EXCERPTS[excerpt]["notes"]])[:-1]]
            c = np.polyfit(nominal, on, 1)
            on_dev.append(on - np.polyval(c, nominal))
        on_dev = np.array(on_dev)
        on_rnd = on_dev - on_dev.mean(0)
        # the intention's consistency: split-half (takes 1-2 vs 3 within each violin is too few:
        # odd vs even rows)
        half = float(np.corrcoef(m[0::2].mean(0), m[1::2].mean(0))[0, 1])
        # features of the intention
        ex = EXCERPTS[excerpt]
        content: dict = {}
        for bar, name, beats, stroke in ex["notes"]:
            content.setdefault(bar, []).append((name, beats, stroke, ""))
        pc = score.Piece(
            sorted(content.items()), [(min(content), 0, 0.4)], float(np.median(tempos))
        )
        pc.phrases = ex["phrases"]
        notes = tr.notes_of(pc, (min(content), max(content)), ex["keys"])[:-1]
        f = tr.features(notes, pc.tempo_bpm)
        fit_names = ["run_body", "run_end", "group_end", "arch", "contrast", "leap", "uphill"]
        fit_names = [k for k in fit_names if np.std(f[k]) > 0]
        w = tr.fit(f, intention, fit_names)
        pred = tr.predict(f, w)
        el = json.loads(tr.RULES_FILE.read_bytes())["styles"]["elman_1919"]["weights"]
        el_pred = tr.predict(f, {k: v for k, v in el.items() if k in f and k != "final"})
        # unslurred groups of four sixteenths (Bach): does the group's last note land?
        beats = np.array([n.beats for n in notes])
        strokes = np.array([n.stroke for n in notes])
        sep_last, sep_body = [], []
        i = 0
        while i < len(notes):
            j = i
            while (
                j + 1 < len(notes)
                and abs(beats[j + 1] - beats[i]) < 1e-6
                and strokes[j + 1] != strokes[j]
                and beats[i] < 1
            ):
                j += 1
            if j - i + 1 >= 3:
                sep_body.extend(intention[i:j])
                sep_last.append(intention[j])
            i = j + 1
        rt = rnd[:, ok] - rnd[:, ok].mean(1, keepdims=True)
        rep[excerpt] = {
            "takes": [f"{r['violin']} {r['take']}" for r in sel],
            "trusted_iois": int(ok.sum()),
            "iois": int(ok.size),
            "random_rms_trusted": float(np.sqrt(np.mean(rt**2))),
            "random_lag1_trusted": float(np.mean([np.corrcoef(x[:-1], x[1:])[0, 1] for x in rt])),
            "intention_rms_trusted": float(np.std(intention[ok])),
            "tempo_bpm": tempos.tolist(),
            "tempo_cv": float(np.std(tempos) / np.mean(tempos)),
            "intention_rms": float(np.std(intention)),
            "random_rms": float(np.sqrt(np.mean(rnd**2))),
            "random_rms_between_violins": float(
                np.sqrt(np.mean(np.array(list(by_v.values())) ** 2))
            ),
            "random_rms_within_violin": float(np.sqrt(np.mean(within**2))),
            "random_lag1": lag1,
            "random_beta": spectral_beta(rnd),
            "onset_random_ms": float(1000 * np.sqrt(np.mean(on_rnd**2))),
            "onset_random_beta": spectral_beta(on_rnd),
            "intention_split_half_r": half,
            "rules_fit": w,
            "rules_fit_r": float(np.corrcoef(intention, pred)[0, 1]),
            "elman_rules_r": float(np.corrcoef(intention, el_pred)[0, 1])
            if np.std(el_pred) > 0
            else None,
            "run_end_mean": float(intention[f["run_end"] > 0].mean())
            if (f["run_end"] > 0).any()
            else None,
            "run_body_mean": float(intention[f["run_body"] > 0].mean())
            if (f["run_body"] > 0).any()
            else None,
            "separate_group_last_mean": float(np.mean(sep_last)) if sep_last else None,
            "separate_group_body_mean": float(np.mean(sep_body)) if sep_body else None,
            "intention": intention.tolist(),
            "random": rnd.tolist(),
            "margins_median": float(
                np.median([x for r in sel for x in r["margins"] if x is not None])
            ),
        }
        print(
            excerpt,
            json.dumps(
                {k: v for k, v in rep[excerpt].items() if k not in ("intention", "random")},
                indent=1,
            ),
        )
    (OUT / "cnsm_analysis.json").write_bytes(json.dumps(rep, indent=1).encode("utf-8"))


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("align")
    a.add_argument("--only", nargs="*", default=list(EXCERPTS))
    a.add_argument("--workers", type=int, default=6)
    a.add_argument(
        "--method", default="durations", help="durations (align_durations) | plain (align)"
    )
    a.add_argument("--out", default="cnsm_align.json")
    b = sub.add_parser("analyse")
    b.add_argument("--only", nargs="*", default=list(EXCERPTS))
    args = ap.parse_args()
    {"align": cmd_align, "analyse": cmd_analyse}[args.cmd](args)


if __name__ == "__main__":
    main()
