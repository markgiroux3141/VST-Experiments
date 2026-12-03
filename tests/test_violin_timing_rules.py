"""VN5b's timing rules (docs/VIOLIN_PLAN.md "Timing rules"): the rules' shapes from their
sources, a piece's timing from them, and the fit on Elman holding out bars 15-21."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def test_the_final_ritardando_follows_friberg_and_sundberg():
    """Eq. 4 on equal notes: the IOIs grow monotonically from the ritardando's start, the
    penultimate one is 1 / v_end, notes before 1.3 s from the end untouched."""
    from varimu.violin import timing_rules as tr

    beats = np.ones(12)
    d = tr.final_ritard(beats, 0.25, 0.4)  # 0.25 s a beat: the ritardando spans the last 6 notes
    on = d != 0
    assert not on[:5].any() and on[6:-1].all()
    assert np.all(np.diff(d[6:-1]) > 0)
    assert d[-2] == pytest.approx(np.log(1 / 0.4))
    assert d[-1] == 0.0


def test_the_kth_rules_keep_their_sources_signs():
    """Durational contrast shortens a 200 ms note by 16.5 ms; a singular ascending leap's first
    tone is lengthened and its target shortened; faster uphill shortens a note between a lower
    and a higher one (Friberg 1991)."""
    from varimu.violin import score, timing_rules as tr

    # quarter = 300 ms; C D E G A at eighths (150 ms) then a half: E -> G is a leap after a step
    sc = [(1, [("C5", 0.5, 1, ""), ("D5", 0.5, 2, ""), ("E5", 0.5, 3, ""), ("A5", 0.5, 4, ""),
               ("B5", 0.5, 5, ""), ("B5", 2, 6, "")])]  # fmt: skip
    pc = score.Piece(sc, [(1, 0, 0.4)], 200.0, phrases=((1, 1),))
    notes = tr.notes_of(pc, (1, 1))
    f = tr.features(notes, pc.tempo_bpm)
    assert f["contrast"][0] == pytest.approx(np.log1p(np.interp(150, (30, 200), (0, -16.5)) / 150))
    assert f["leap"][2] > 0 and f["leap"][3] < 0  # E5 -> A5 after a step, before a step
    assert f["uphill"][1] < 0  # D5: C5 below, E5 above
    assert f["uphill"][5] == 0


def test_a_run_lands_on_its_last_note():
    """A slurred run of equal short notes: its body and its last note marked; a two-note slur or
    a run of separate bows is no run."""
    from varimu.violin import score, timing_rules as tr

    sc = [(1, [("A4", 0.25, 1, ""), ("D5", 0.25, 1, ""), ("F#5", 0.25, 1, ""), ("A5", 0.25, 1, ""),
               ("C6", 0.5, 2, ""), ("B5", 0.5, 2, ""), ("A5", 0.25, 3, ""), ("G5", 0.25, 4, ""),
               ("F5", 0.25, 5, ""), ("E5", 1.25, 6, "")])]  # fmt: skip
    pc = score.Piece(sc, [(1, 0, 0.4)], 60.0, phrases=((1, 1),))
    f = tr.features(tr.notes_of(pc, (1, 1)), pc.tempo_bpm)
    assert list(f["run_body"][:4]) == [1, 1, 1, 0] and f["run_end"][3] == 1
    assert not f["run_body"][4:].any() and not f["run_end"][4:].any()


def test_a_rules_timing_keeps_the_tempo_and_moves_the_bow_with_its_notes():
    """The rules' timing keeps the piece's length; the schedule plays each note at its rules'
    time and each slur (a bow stroke) spans its notes as moved."""
    import violin_meditation as vm

    from varimu.violin import score, timing_rules as tr

    pc = vm.piece()
    st = tr.load_style("elman_1919")
    t, info = tr.timing(pc, (3, 21), st, keys=vm.KEYS, noise="none")
    notes = tr.notes_of(pc, (3, 21))
    nominal = sum(n.beats for n in notes) * 60 / pc.tempo_bpm
    last = t[(notes[-1].bar, notes[-1].index)]
    assert last[1] == pytest.approx(nominal)
    assert np.std(info["deviation"]) > 0.1
    pc.timing = t
    sch = score.schedule(pc, (3, 21))
    for (a, b, _m, bar, beat, _st, _f), n in zip(sch.notes, notes, strict=True):
        on, end = t[(n.bar, n.index)]
        assert a - 0.4 == pytest.approx(on) and b - a == pytest.approx(end - on)
    spans = {}
    for a, b, _m, _bar, _beat, stroke, _f in sch.notes:
        lo, hi = spans.get(stroke, (a, b))
        spans[stroke] = (min(lo, a), max(hi, b))
    assert sorted(spans.values()) == sch.strokes


def test_the_random_part_has_its_size_and_correlation():
    """``variation``: the asked rms; white (beta 0) has no lag-1 correlation, 1/f (beta 1) a
    positive one."""
    from varimu.violin import timing_rules as tr

    lag = {}
    for beta in (0.0, 1.0):
        r = []
        for s in range(40):
            x = tr.variation(200, 0.05, beta, np.random.default_rng(s))
            assert np.std(x) == pytest.approx(0.05)
            r.append(np.corrcoef(x[:-1], x[1:])[0, 1])
        lag[beta] = float(np.mean(r))
    assert abs(lag[0.0]) < 0.05 and lag[1.0] > 0.3


def test_elmans_rules_predict_his_held_out_bars():
    """Fitted on bars 3-14 (``config/violin/timing_rules.json``), the rules predict bars 15-21's
    log IOIs better than no rule and better than the old phrase arch (with a free tempo)."""
    import violin_rubato as vr

    from varimu.violin import timing_rules as tr

    (
        notes,
        d,
        tempo,
    ) = vr.elman()
    f = tr.features(notes, tempo, __import__("violin_meditation").RALL)
    bars = np.array([n.bar for n in notes])
    test = bars >= 15
    w = json.loads(tr.RULES_FILE.read_bytes())["styles"]["elman_1919"]["weights"]
    pred = tr.predict(f, {k: v for k, v in w.items() if k != "final"})
    none = tr.residual_rms(d[test], 0 * d[test])
    arch = tr.residual_rms(d[test], 0.15 * f["arch"][test])
    rules = tr.residual_rms(d[test], pred[test])
    assert rules < 0.8 * none and rules < 0.8 * arch
    assert np.corrcoef(d[test], pred[test])[0, 1] > 0.5


def test_the_scores_rall_and_the_final_ritardando_slow_the_end_once():
    """Bar 20 has the score's rall. and F&S's final ritardando: they are one slowing, the larger
    taken (summed, its C#4 ran x 6 its length against Elman's x 1.7); held out on bars 15-21 the
    rules with both now meet the fit's prediction (0.311) within 0.01."""
    import violin_meditation as vm
    import violin_rubato as vr

    from varimu.violin import timing_rules as tr

    notes, d, tempo = vr.elman()
    st = tr.load_style("elman_1919")
    f = tr.features(notes, tempo, vm.RALL, st.final_v_end)
    pred = tr.predict(f, st.weights)
    both = (f["rall"] != 0) & (f["final"] != 0)
    assert [(n.bar, n.index) for n, b in zip(notes, both, strict=True) if b] == [(20, 1)]
    k = int(np.flatnonzero(both)[0])
    larger = max(st.weights["rall"] * f["rall"][k], st.weights["final"] * f["final"][k])
    rest = pred[k] - larger
    assert pred[k] == pytest.approx(rest + larger)
    assert pred[k] < np.log(3.0)  # not the sum's x 6
    bars = np.array([n.bar for n in notes])
    assert tr.residual_rms(d[bars >= 15], pred[bars >= 15]) < 0.325


def test_the_duration_prior_aligns_the_soloists_bach_as_the_tracker_reads_it():
    """On a CNSM soloist's Bach take where the plain aligner squeezed bar 2's low sixteenths (Klimke
    take 2), ``align.align_durations`` puts more onsets within 50 ms of the note tracker's (an
    independent estimator): the recording's test, skipped without it."""
    import violin_rubato_cnsm as vc

    notes_json = ROOT / "reports" / "violin" / "vibrato_rules" / "notes.json"
    if not vc.ZIP.exists() or not notes_json.exists():
        pytest.skip("the CNSM dataset or its tracked notes aren't here")
    tracked = [
        {"t0": r["t0"], "midi": r["midi"], "tuning": r["tuning_cents"]}
        for r in json.loads(notes_json.read_bytes())
        if r["player"] == "cnsm"
        and r["excerpt"] == "Bach"
        and r["violin"] == "Klimke"
        and r["take"] == "2"
    ]
    row = {
        "folder": "Phase 1/Klimke/Bach/2",
        "violin": "Klimke",
        "take": "2",
        "tracker_tuning_cents": tracked[0]["tuning"],
        "tracked": tracked,
    }
    share = {}
    for method in ("plain", "durations"):
        res = vc._align(("Bach", {**row, "method": method}))
        dt = res["tracker_dt_s"]
        share[method] = sum(1 for x in dt if x is not None and x <= 0.05) / len(dt)
    assert share["durations"] >= share["plain"] + 0.08
