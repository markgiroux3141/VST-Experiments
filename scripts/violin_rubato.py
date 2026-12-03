"""Rubato rules (VN5b, docs/VIOLIN_PLAN.md "Timing rules"): Elman's timing decomposed and the
KTH-kind rules (``varimu.violin.timing_rules``) fitted on bars 3-14, checked on bars 15-21.

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_rubato.py decompose | fit | check TAKE.wav ...

-> reports/violin/rubato/{decompose,fit}.json (and the printout)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "violin" / "rubato"
sys.path.insert(0, str(ROOT / "scripts"))

TRAIN = (3, 14)
TEST = (15, 21)
ADOPTED = ("run_body", "run_end", "rall", "loud")


def elman() -> tuple[list, np.ndarray, float]:
    """The Méditation's notes over bars 3-21 (``timing_rules.Note``), Elman's log IOI ratio per
    note (re his median tempo) and that tempo (bpm)."""
    import violin_meditation as vm

    from varimu.violin import timing_rules as tr

    d = json.loads((ROOT / "config" / "violin" / "timing" / "elman_1919.json").read_bytes())
    by = {(n["bar"], n["index"]): n for n in d["notes"]}
    pc = vm.piece()
    notes = tr.notes_of(pc, (3, 21), vm.KEYS)
    on = np.array([by[(n.bar, n.index)]["onset_s"] for n in notes])
    end = by[(notes[-1].bar, notes[-1].index)]["end_s"]
    ioi = np.r_[np.diff(on), end - on[-1]]
    beats = np.array([n.beats for n in notes])
    r = np.log(ioi / beats)
    tempo = 60.0 * np.exp(-np.median(r))
    return notes, r - np.median(r), float(tempo)


def player_shifts(pc, bars) -> set:
    """{(bar, index)} whose next note the player reaches by a shift of the hand (its own plan:
    ``player.perform`` alone, a few seconds)."""
    from varimu.violin import player, score
    from varimu.violin import violin as vn

    sch = score.schedule(pc, bars)
    _ctl, pl = player.perform(
        sch.events,
        sch.notes[-1][1] + 0.5,
        (vn.LENGTH_M,) * 4,
        seed=1,
        natural=True,
        strokes=sch.strokes,
    )
    pos = {round(t, 4): p for t, _m, p, _l in pl.notes}
    keys, out = [], set()
    for bar, content in pc.score:
        if bars[0] <= bar <= bars[1]:
            keys.extend((bar, i) for i in range(len(content)))
    places = [pos.get(round(n[0], 4)) for n in sch.notes]
    for k, (a, b) in enumerate(zip(places[:-1], places[1:], strict=True)):
        if a is not None and b is not None and a.position != b.position:
            out.add(keys[k])
    return out


def _setup():
    import violin_meditation as vm

    from varimu.violin import timing_rules as tr

    notes, d, tempo = elman()
    shifts = player_shifts(vm.piece(), (3, 21))
    for n in notes:
        n.shift_next = (n.bar, n.index) in shifts
    f = tr.features(notes, tempo, vm.RALL)
    bars = np.array([n.bar for n in notes])
    train = (bars >= TRAIN[0]) & (bars <= TRAIN[1])
    test = (bars >= TEST[0]) & (bars <= TEST[1])
    phr = np.array([n.phrase for n in notes])
    return notes, d, tempo, f, train, test, phr


def cmd_decompose(_args) -> None:
    """Elman's deviations split into the phrase level (each phrase's own tempo, its arch, the
    final ritardando and the rall.s) and the note level (what's left)."""
    from varimu.violin import timing_rules as tr

    notes, d, tempo, f, _train, _test, phr = _setup()
    tot = float(np.var(d))
    # phrase level: a mean per phrase, then each phrase's own quadratic arch over x
    x = np.array([n.x for n in notes])
    per_phrase = np.zeros_like(d)
    arch = np.zeros_like(d)
    for u in np.unique(phr):
        m = phr == u
        per_phrase[m] = d[m].mean()
        if m.sum() >= 4:
            a = np.column_stack([x[m] - x[m].mean(), (x[m] - x[m].mean()) ** 2])
            c, *_ = np.linalg.lstsq(a, d[m] - per_phrase[m], rcond=None)
            arch[m] = a @ c
    smooth = per_phrase + arch
    note = d - smooth
    rep = {
        "elman_tempo_bpm": tempo,
        "total_rms": float(np.sqrt(tot)),
        "phrase_means_rms": float(np.std(per_phrase)),
        "phrase_arch_rms": float(np.std(arch)),
        "phrase_level_share": float(np.var(smooth) / tot),
        "note_level_rms": float(np.std(note)),
        "note_level_share": float(np.var(note) / tot),
        "phrase_tempo_bpm": {
            f"{notes[np.flatnonzero(phr == u)[0]].bar}-{notes[np.flatnonzero(phr == u)[-1]].bar}": float(
                tempo * np.exp(-per_phrase[phr == u][0])
            )
            for u in np.unique(phr)
        },
        # each feature's correlation with the note level (what a note-level rule could explain)
        "note_level_r": {
            k: float(np.corrcoef(v, note)[0, 1]) if np.std(v) > 0 else None for k, v in f.items()
        },
    }
    # the note level's lag-1 correlation over the note index (is the residual smooth?)
    rep["note_level_lag1"] = float(np.corrcoef(note[:-1], note[1:])[0, 1])
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "decompose.json").write_bytes(json.dumps(rep, indent=1).encode("utf-8"))
    print(json.dumps(rep, indent=1))
    _ = tr


def _cv_select(f, d, train, phr, names, ridge):
    """Forward selection on the training bars by leave-one-phrase-out (the held-out phrase's
    rms with its own tempo)."""
    from varimu.violin import timing_rules as tr

    chosen, best = [], None
    groups = np.unique(phr[train])

    def cv(sel):
        if not sel:
            e = d[train] - d[train].mean()
            out = []
            for g in groups:
                m = phr[train] == g
                out.append(e[m] - e[m].mean())
            return float(np.sqrt(np.mean(np.concatenate(out) ** 2)))
        errs = []
        for g in groups:
            fit_m = train & (phr != g)
            ho = train & (phr == g)
            w = tr.fit({k: f[k][fit_m] for k in sel}, d[fit_m], sel, ridge)
            p = tr.predict({k: f[k][ho] for k in sel}, w)
            e = d[ho] - p
            errs.append(e - e.mean())
        return float(np.sqrt(np.mean(np.concatenate(errs) ** 2)))

    best = cv([])
    path = [([], best)]
    while True:
        cand = [(cv(chosen + [k]), k) for k in names if k not in chosen and np.std(f[k][train]) > 0]
        if not cand:
            break
        s, k = min(cand)
        if s >= best - 1e-4:
            break
        chosen.append(k)
        best = s
        path.append((list(chosen), s))
    return chosen, path


def cmd_fit(args) -> None:
    import violin_meditation as vm

    from varimu.violin import timing_rules as tr

    notes, d, tempo, f, train, test, phr = _setup()
    names = list(tr.FEATURES)

    def score_on(mask, pred):
        return {
            "rms": tr.residual_rms(d[mask], pred[mask]),
            "rms_per_phrase_tempo": tr.residual_rms(d[mask], pred[mask], phr[mask]),
            "r": float(np.corrcoef(d[mask], pred[mask])[0, 1]) if np.std(pred[mask]) > 0 else None,
        }

    rows = {}
    zero = np.zeros_like(d)
    rows["score tempo (none)"] = zero
    # today's arch (RUBATO 0.15) and the score's rall. (RALL 0.8 at the bar's end)
    today = vm.RUBATO * f["arch"] + np.log(1 / (1 + (0.8 - 1) * f["rall"]))
    rows["today: arch 0.15 + rall 0.8"] = today
    kth_names = ["contrast", "leap", "uphill", "charge", "phrase_end"]
    rows["KTH defaults (k = 1) + today"] = tr.predict(f, {k: 1.0 for k in kth_names}) + today
    kp = kth_names + ["arch", "rall"]
    w_kth = tr.fit({k: f[k][train] for k in kp}, d[train], kp, args.ridge)
    rows["KTH note rules + arch + rall fitted"] = tr.predict(f, w_kth)
    w_all = tr.fit({k: v[train] for k, v in f.items()}, d[train], names, args.ridge)
    rows["all features fitted"] = tr.predict(f, w_all)
    chosen, path = _cv_select(f, d, train, phr, names, args.ridge)
    w_sel = tr.fit({k: f[k][train] for k in chosen}, d[train], chosen, args.ridge) if chosen else {}
    rows["selected (leave-one-phrase-out)"] = tr.predict(f, w_sel)
    # the adopted model, fixed before the held-out test (docs/VIOLIN_PLAN.md "Timing rules"): the
    # runs' rushed body and held last note, the score's rall., louder is faster
    adopted = list(ADOPTED)
    w_ad = tr.fit({k: f[k][train] for k in adopted}, d[train], adopted, args.ridge)
    rows["adopted: run body / end, rall, loud"] = tr.predict(f, w_ad)
    w_ada = tr.fit(
        {k: f[k][train] for k in adopted + ["arch"]}, d[train], adopted + ["arch"], args.ridge
    )
    rows["adopted + arch"] = tr.predict(f, w_ada)
    rng = np.random.default_rng([1, 20261202])
    idx = np.flatnonzero(train)
    boot = np.array(
        [
            [tr.fit({k: f[k][b] for k in adopted}, d[b], adopted, args.ridge)[k] for k in adopted]
            for b in (rng.choice(idx, idx.size) for _ in range(400))
        ]
    )
    ci = {
        k: (float(np.percentile(boot[:, j], 5)), float(np.percentile(boot[:, j], 95)))
        for j, k in enumerate(adopted)
    }
    phrase_only = [k for k in ("arch", "rall", "final") if k in names]
    w_ph = tr.fit({k: f[k][train] for k in phrase_only}, d[train], phrase_only, args.ridge)
    rows["phrase level only (arch, rall, final) fitted"] = tr.predict(f, w_ph)
    note_only = [k for k in chosen if k not in phrase_only]
    rep = {
        "tempo_bpm": tempo,
        "weights_all": w_all,
        "selected": chosen,
        "selection_path": path,
        "weights_selected": w_sel,
        "weights_phrase_only": w_ph,
        "weights_kth": w_kth,
        "adopted": adopted,
        "weights_adopted": w_ad,
        "weights_adopted_ci90": ci,
        "weights_adopted_with_arch": w_ada,
        "note_level_selected": note_only,
        "rows": {
            k: {"train": score_on(train, v), "test": score_on(test, v)} for k, v in rows.items()
        },
        "per_note": [
            {
                "bar": n.bar,
                "index": n.index,
                "midi": n.midi,
                "beats": n.beats,
                "elman": float(d[i]),
                "selected": float(rows["selected (leave-one-phrase-out)"][i]),
                "today": float(today[i]),
            }
            for i, n in enumerate(notes)
        ],
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "fit.json").write_bytes(json.dumps(rep, indent=1).encode("utf-8"))
    _write_styles(w_ad, ci, rep["rows"], tempo)
    print(f"Elman's median tempo {tempo:.1f} bpm; selection path:")
    for sel, s in path:
        print(f"  {sel}: cv rms {s:.3f}")
    print("weights (selected):", {k: round(v, 3) for k, v in w_sel.items()})
    print("weights (all):", {k: round(v, 3) for k, v in w_all.items()})
    print("weights (KTH + phrase):", {k: round(v, 3) for k, v in w_kth.items()})
    print(
        "weights (adopted):",
        {k: round(v, 3) for k, v in w_ad.items()},
        "90 % CI",
        {k: tuple(round(x, 2) for x in v) for k, v in ci.items()},
    )
    print(f"{'':48s} train rms / per-phrase / r   test rms / per-phrase / r")
    for k, v in rep["rows"].items():
        a, b = v["train"], v["test"]
        print(
            f"{k:48s} {a['rms']:.3f} / {a['rms_per_phrase_tempo']:.3f} / {a['r'] or 0:.2f}"
            f"   {b['rms']:.3f} / {b['rms_per_phrase_tempo']:.3f} / {b['r'] or 0:.2f}"
        )


def _write_styles(w_ad: dict, ci: dict, rows: dict, tempo: float) -> None:
    """``config/violin/timing_rules.json``: Elman's fitted style and the KTH defaults (the general
    reference), keeping any measured random part already there."""
    from varimu.violin import timing_rules as tr

    old = json.loads(tr.RULES_FILE.read_bytes()) if tr.RULES_FILE.exists() else {"styles": {}}
    styles = old.get("styles", {})
    el = styles.get("elman_1919", {})
    el.update(
        {
            # the final ritardando can't be fitted on bars 3-14: Friberg & Sundberg's (general: the
            # runners' curve matched the mean of measured performances) at weight 1
            "weights": {**w_ad, "final": 1.0},
            "weights_ci90": ci,
            "final_v_end": 0.4,
            "source": "fitted to Elman's 1919 Méditation bars 3-14 (config/violin/timing/elman_1919.json, "
            f"his median tempo {tempo:.1f} bpm) by scripts/violin_rubato.py fit; held out bars 15-21: "
            f"{rows['adopted: run body / end, rall, loud']['test']['rms']:.3f} log rms against "
            f"{rows['score tempo (none)']['test']['rms']:.3f} without rules; final_v_end Friberg & "
            "Sundberg 1999 Table III's Bach WIP (the final ritardando isn't in bars 3-14)",
        }
    )
    styles["elman_1919"] = el
    kth = styles.get("kth_defaults", {})
    kth.update(
        {
            "weights": {
                "contrast": 1.0,
                "leap": 1.0,
                "uphill": 1.0,
                "charge": 1.0,
                "phrase_end": 1.0,
                "arch": 0.15,
                "rall": float(np.log(1 / 0.8)),
                "final": 1.0,
            },
            "final_v_end": 0.4,
            "source": "the KTH rules at k = 1 (Friberg 1991), the phrase arch at 0.15 and rall. 0.8 as "
            "the takes had them, Friberg & Sundberg 1999's final ritardando (q 3, v_end 0.4)",
        }
    )
    styles["kth_defaults"] = kth
    out = {**old, "styles": styles}
    text = json.dumps(out, indent=1, ensure_ascii=False) + chr(10)
    tr.RULES_FILE.write_bytes(text.encode("utf-8"))
    print(f"-> {tr.RULES_FILE.relative_to(ROOT)}")


def take_iois(wav: Path, bars=(3, 21)) -> tuple[list, np.ndarray, np.ndarray]:
    """A take's notes aligned by the aligner Elman was aligned by (``align.align`` on the score's
    pitches, between the take's first and last scheduled notes): (score notes, aligned onsets,
    the take's scheduled onsets from its JSON)."""
    import soundfile as sf
    import violin_elman as ve

    from varimu.violin import align

    x, fs = sf.read(wav)
    x = x if x.ndim == 1 else x.mean(axis=1)
    meta = json.loads(wav.with_suffix(".json").read_bytes())
    nt = meta["note_times"]
    sp = align.spectrogram(x.astype(float), float(fs))
    notes = ve.score_notes(bars)
    midis = [n[5] for n in notes]
    t0, t1 = nt[0]["t"] - 0.3, nt[-1]["end"] + 0.6
    f = (sp.t_s >= t0) & (sp.t_s <= t1)
    tune = align.tuning_cents(sp, f, midis)
    spans, _emit, _times = align.align(sp, midis, tune, t0, t1)
    spans = align.split_repeats(sp, spans, midis, [n[3] for n in notes])
    on = np.array([a for a, _b in spans] + [spans[-1][1]])
    sched = np.array([n["t"] for n in nt] + [nt[-1]["end"]])
    return notes, on, sched


def cmd_air(args) -> None:
    """The Air's takes: each one's aligned log IOIs against its own schedule (does the timing it
    was given survive the player?) and against the arch take's (how far the versions moved)."""
    import soundfile as sf
    import violin_air as va

    from varimu.violin import align, score
    from varimu.violin import timing_rules as tr

    sc = [(bar, c) for bar, c in va.build_score()]
    flat = [(bar, n) for bar, c in sc for n in c]
    midis = [max(score.midi(x) for x in n[0].split("/")) for _b, n in flat]
    beats = np.array([n[1] for _b, n in flat])
    out = {}
    for w in args.take:
        wav = Path(w)
        x, fs = sf.read(wav)
        x = x if x.ndim == 1 else x.mean(axis=1)
        nt = json.loads(wav.with_suffix(".json").read_bytes())["note_times"]
        sp = align.spectrogram(x.astype(float), float(fs))
        t0, t1 = nt[0]["t"] - 0.3, nt[-1]["end"] + 0.6
        spans, _e, _t = align.align_durations(sp, midis, list(beats), 0.0, t0, t1)
        spans = align.split_repeats(sp, spans, midis, list(beats))
        on = np.array([a for a, _b in spans])
        sched = np.array([n["t"] for n in nt])
        r_take = np.log(np.diff(on) / beats[:-1])
        r_sched = np.log(np.diff(sched) / beats[:-1])
        out[wav.name] = {
            "aligned_vs_scheduled_rms": tr.residual_rms(r_sched, r_take),
            "scheduled_rms": float(np.std(r_sched)),
            "aligned_rms": float(np.std(r_take)),
            "scheduled_lag1": float(np.corrcoef(r_sched[:-1], r_sched[1:])[0, 1]),
            "length_s": float(sched[-1] - sched[0]),
        }
        print(wav.name, {k: round(v, 3) for k, v in out[wav.name].items()})
    (OUT / "air_check.json").write_bytes(json.dumps(out, indent=1).encode("utf-8"))


def cmd_check(args) -> None:
    """Each take's aligned IOIs against Elman's (log ratios, a free tempo), bars 3-14 and the
    held-out 15-21, by the one measure (the aligner on both)."""
    from varimu.violin import timing_rules as tr

    d = json.loads((ROOT / "config" / "violin" / "timing" / "elman_1919.json").read_bytes())
    el = {(n["bar"], n["index"]): n for n in d["notes"]}
    rep = {}
    for w in args.take:
        wav = Path(w)
        notes, on, sched = take_iois(wav)
        beats = np.array([n[3] for n in notes])
        bars = np.array([n[0] for n in notes])
        e_on = np.array([el[(n[0], n[1])]["onset_s"] for n in notes] + [d["notes"][-1]["end_s"]])
        r_take = np.log(np.diff(on) / beats)
        r_sched = np.log(np.diff(sched) / beats)
        r_el = np.log(np.diff(e_on) / beats)
        row = {}
        # the last note's "IOI" is its sounding length (the aligner's exit): left out
        for lab, (b0, b1) in (("bars 3-14", TRAIN), ("bars 15-21", TEST)):
            m = (bars >= b0) & (bars <= b1)
            m[-1] = False
            row[lab] = {
                "take_vs_elman_rms": tr.residual_rms(r_el[m], r_take[m]),
                "take_vs_elman_r": float(np.corrcoef(r_el[m], r_take[m])[0, 1]),
                "flat_vs_elman_rms": tr.residual_rms(r_el[m], 0 * r_el[m]),
                "aligned_vs_scheduled_rms": tr.residual_rms(r_sched[m], r_take[m]),
                "take_rms": float(np.std(r_take[m])),
                "elman_rms": float(np.std(r_el[m])),
            }
        rep[wav.name] = row
        print(wav.name)
        for lab, v in row.items():
            print(f"  {lab}: " + ", ".join(f"{k} {x:.3f}" for k, x in v.items()))
    (OUT / "check.json").write_bytes(json.dumps(rep, indent=1).encode("utf-8"))


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("decompose")
    p = sub.add_parser("fit")
    p.add_argument("--ridge", type=float, default=0.0)
    c = sub.add_parser("check")
    c.add_argument("take", nargs="+", help="violin_meditation.py takes (bars 3-21), JSON beside")
    c = sub.add_parser("air")
    c.add_argument("take", nargs="+", help="violin_air.py takes, JSON beside")
    args = ap.parse_args()
    {"decompose": cmd_decompose, "fit": cmd_fit, "check": cmd_check, "air": cmd_air}[args.cmd](args)


if __name__ == "__main__":
    main()
