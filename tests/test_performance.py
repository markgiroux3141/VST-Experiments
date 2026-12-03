"""The measured player's pieces (docs/FLUTE_PLAN.md "FL2"): the score reader, the alignment, the
interpretation's rules and the flute's player."""

from __future__ import annotations

import sys
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest

from varimu.performance import align, analysis, rules, score

ROOT = Path(__file__).resolve().parents[1]
LY = ROOT / "cache" / "woodwind" / "sources" / "flute" / "scores" / "mutopia_1528" / "bwv1013.ly"

SMALL = r"""
\time 3/4
\repeat volta 2 {
  \partial 8 e''8 |
  a'16( b'16 c''8) d''4 ~ d''8 r8 |
  e''2.\fermata |
}
\repeat volta 2 {
  f''4\prall e''4 d''4 |
}
\alternative { { c''2. | } { a'2. | } }
"""


def test_the_reader_reads_pitches_lengths_ties_slurs_and_the_upbeat():
    mv = score.read_lilypond(SMALL, "small")
    assert mv.time_sig == (3, 4) and mv.partial == Fraction(1, 2)
    assert [b.times for b in mv.blocks] == [2, 2]
    notes = mv.unfold((False, False))
    assert [n.midi for n in notes] == [76, 69, 71, 72, 74, 76, 77, 76, 74, 69]
    assert notes[0].bar == 0 and notes[1].bar == 1 and notes[1].beat == 0
    d = next(n for n in notes if n.midi == 74)
    assert d.beats == Fraction(3, 2)  # the tie merged
    assert [n.slurred for n in notes[1:4]] == [False, True, True]
    assert notes[5].rest_before == Fraction(1, 2) and "fermata" in notes[5].marks
    assert "prall" in notes[6].marks
    assert notes[-1].midi == 69  # without the repeat: the last alternative
    both = mv.unfold((True, True))
    assert [n.midi for n in both][-5:] == [77, 76, 74, 72, 69] or len(both) > len(notes)


@pytest.mark.skipif(not LY.exists(), reason="the Mutopia score isn't downloaded")
def test_the_sarabande_reads_as_the_passage_script_wrote_it():
    sys.path.insert(0, str(ROOT / "scripts"))
    import flute_sarabande as fs

    mv = score.lilypond_movements(LY.read_text(encoding="utf-8"))["sarabande"]
    mine = [(n.midi, float(n.beats)) for n in mv.unfold((False, False)) if n.bar <= 16]
    theirs = []
    for _, midi, beats, tied, _ in fs.parse(fs.SCORE, 16):
        if theirs and theirs[-1][2]:
            theirs[-1] = (midi, theirs[-1][1] + beats, tied)
        else:
            theirs.append((midi, beats, tied))
    assert mine == [(m, b) for m, b, _ in theirs]


def _synthetic(notes: list[score.Note], spq: float, fs: float, rng: np.random.Generator):
    """Sine notes at their written times (a tongue gap of 15 ms each), a breath after note 9."""
    t, onsets, chunks = 0.0, [], []
    for k, n in enumerate(notes):
        dur = float(n.beats) * spq * (1 + 0.1 * rng.standard_normal())
        onsets.append(t)
        f0 = 440 * 2 ** ((n.midi - 69) / 12)
        m = int(dur * fs)
        tt = np.arange(m) / fs
        x = np.sin(2 * np.pi * f0 * tt) + 0.3 * np.sin(4 * np.pi * f0 * tt)
        x[-int(0.015 * fs) :] = 0
        chunks.append(x)
        t += dur
        if k == 9:
            chunks.append(np.zeros(int(0.4 * fs)))
            t += 0.4
    x = np.concatenate([np.zeros(int(0.2 * fs))] + chunks + [np.zeros(int(0.3 * fs))])
    return x + 1e-4 * rng.standard_normal(x.size), np.array(onsets) + 0.2


def test_the_alignment_finds_onsets_on_a_known_recording():
    rng = np.random.default_rng(3)
    mv = score.read_lilypond(
        r"\time 4/4 c''8 d''8 e''8 e''8 g''4 a'8 b'8 c''4 c''8 b'8 a'2 e''4 f''4 e''2", "t"
    )
    notes = mv.unfold(())
    fs = 24000.0
    x, true = _synthetic(notes, 0.6, fs, rng)
    tr = align.pitch_track(x, fs)
    al = align.align_notes(tr, notes)
    ms = align.measure(tr, al)
    err = np.array([m.onset_s for m in ms]) - true
    assert np.median(np.abs(err - np.median(err))) < 0.01
    assert np.max(np.abs(err - np.median(err))) < 0.04
    # The breath after note 9 is found as one.
    rows = [{"onset_s": m.onset_s, "offset_s": m.offset_s} for m in ms]
    gaps = [rows[k + 1]["onset_s"] - rows[k]["offset_s"] for k in range(len(rows) - 1)]
    assert int(np.argmax(gaps)) == 9 and max(gaps) > 0.3


def _notes(bars: int = 12) -> list[score.Note]:
    body = " ".join(["a'8 b'8 c''8 d''8 e''4 | f''8 e''8 d''8 c''8 b'4 |"] * (bars // 2))
    return score.read_lilypond(r"\time 3/4 " + body + " a'2.", "t").unfold(())


def test_the_interpretation_is_reproducible_and_breathes_at_its_phrase_length():
    notes = _notes(24)
    st = rules.style_for(0.8)
    a = rules.interpret(notes, st, seed=4)
    b = rules.interpret(notes, st, seed=4)
    assert [p.onset_s for p in a] == [p.onset_s for p in b]
    c = rules.interpret(notes, st, seed=5)
    assert [p.onset_s for p in a] != [p.onset_s for p in c]
    breaths = sum(p.breath_after for p in a)
    total = a[-1].onset_s + a[-1].dur_s
    assert 0.4 < total / (breaths + 1) / st.phrase_s < 2.2
    assert all(q.onset_s >= p.onset_s for p, q in zip(a, a[1:], strict=False))


def test_the_rules_slow_the_end_and_shape_the_phrase():
    notes = _notes(16)
    st = rules.Style(0.6, 0.3, 0.5, 0.0, 0.0, 3.0, 0.0, 0.0, 0.3, 100.0, 6.0, 8.0)
    pl = rules.interpret(notes, st, seed=1, breaths=[])
    on = np.array([p.onset_s for p in pl])
    q = np.array([float(n.onset) for n in notes])
    spq = np.diff(on) / np.diff(q)
    assert spq[-1] > 1.25 * spq[len(spq) // 2]  # the final ritard and the phrase's end
    dyn = np.array([p.dyn_db for p in pl])
    assert dyn[len(dyn) // 2] > dyn[0] + 2 and dyn[len(dyn) // 2] > dyn[-1] + 2


def test_style_for_meets_the_anchors_and_stays_between_them():
    for name in ("slow", "fast"):
        s = rules.STYLES[name]
        t = rules.style_for(s.s_per_quarter)
        assert t.tempo_arch == pytest.approx(s.tempo_arch)
    mid = rules.style_for(0.7)
    lo, hi = sorted([rules.STYLES["fast"].tempo_arch, rules.STYLES["slow"].tempo_arch])
    assert lo < mid.tempo_arch < hi


def test_the_analysis_recovers_a_known_phrase_arch():
    notes = _notes(16)
    st = rules.Style(0.6, 0.3, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.5, 6.0, 6.0, 8.0)
    pl = rules.interpret(notes, st, seed=1)
    rows = [{"onset_s": p.onset_s, "offset_s": p.onset_s + p.dur_s,
             "onset_q": float(n.onset), "beats": float(n.beats), "beat": float(n.beat),
             "midi": n.midi,
             "level_db": 0.0, "marks": [], "vib_cents": float("nan"), "vib_hz": float("nan"),
             "vib_level_db": float("nan")} for p, n in zip(pl, notes, strict=True)]  # fmt: skip
    a = analysis.analyse(rows, 3)
    assert a["breaths"] == sum(p.breath_after for p in pl)
    assert 10 < a["tempo_arch_pct"] < 45


def test_the_flute_player_splits_a_dynamic_and_builds_controls():
    from varimu.woodwind import flute_player as fp

    p0, h0 = fp.dynamic_scales(0.0)
    p3, h3 = fp.dynamic_scales(3.0)
    assert p0 == pytest.approx(fp.BASE_P) and h0 == pytest.approx(1.0)
    assert p3 > p0 and h3 > h0
    assert fp.dynamic_scales(40.0)[0] == fp.P_RANGE[1]
    notes = _notes(2)
    st = rules.style_for(0.8)
    pl = rules.interpret(notes, st, seed=1, breaths=[])
    cell = {"p": 1.0, "w": 1.0, "wh": 7.0, "yh": 0.2, "window_r": 0.004, "face": 1.0}
    ctl = fp.controls(pl, fp.Cells({m: {**cell, "midi": m} for m in range(60, 87)}), st, 1, 0.003)
    n = ctl.mouth_pa.size
    assert ctl.hole_lift_m.shape[0] == n and np.all(np.isfinite(ctl.mouth_pa))
    assert ctl.mouth_pa.max() > 0 and ctl.mouth_pa[0] == 0


def test_the_player_never_blows_a_note_under_its_register_floor(monkeypatch):
    from varimu.woodwind import flute_player as fp

    monkeypatch.setattr(fp, "FLOORS", {81: ([0.7, 1.0, 1.2], [1.25, 1.1, 1.0])})
    p_soft, h_soft = fp.note_scales(81, -4.0)
    assert h_soft == fp.dynamic_scales(-4.0)[1]  # the lips still make it soft
    assert p_soft >= 1.1 and p_soft > fp.dynamic_scales(-4.0)[0]
    assert fp.note_scales(81, 3.0)[0] == fp.dynamic_scales(3.0)[0]  # above the floor: unchanged
    assert fp.note_scales(72, -4.0) == fp.dynamic_scales(-4.0)  # no floor: unchanged


def test_a_note_no_breath_holds_at_soft_lips_opens_them(monkeypatch):
    from varimu.woodwind import flute_player as fp

    nan = float("nan")
    monkeypatch.setattr(fp, "FLOORS", {85: ([0.7, 0.85, 1.0, 1.2], [nan, nan, 1.5, 1.25])})
    p, h = fp.note_scales(85, -4.0)
    assert h == 1.0 and p == pytest.approx(fp.FLOOR_MARGIN * 1.5)  # the lips open to hold it
    # Where the margin passes the breath's range, the lips open further instead.
    monkeypatch.setattr(fp, "FLOORS", {85: ([0.7, 0.85, 1.0, 1.2], [nan, nan, 2.1, 1.25])})
    p, h = fp.note_scales(85, -4.0)
    assert 1.0 < h <= 1.2 and p <= fp.P_RANGE[1]
    assert p >= fp.FLOOR_MARGIN * float(np.interp(h, [1.0, 1.2], [2.1, 1.25])) - 1e-9


def test_the_line_s_breath_follows_the_cells_smoothed():
    from varimu.woodwind import flute_player as fp

    cells = fp.Cells({m: {"p": 1.8 if m == 84 else 1.0} for m in range(80, 89)})
    assert cells.breath(84) == 1.0  # one note's breath doesn't pull the line
    cells = fp.Cells({m: {"p": 1.0 if m < 84 else 1.8} for m in range(80, 89)})
    assert cells.breath(80) == 1.0 and cells.breath(88) == 1.8


def test_a_dynamic_blends_the_soft_and_loud_cells():
    """HANDOFF_FLUTE_ADOPT.md step 4: a dynamic picks a blend of the two cell sets (each end its
    own cell and breath), not an equal scaling of breath and lips."""
    from varimu.woodwind import flute_player as fp

    soft = {
        m: {"p": 0.8, "w": 1.0, "wh": 8.0, "yh": 0.2, "window_r": 0.0038} for m in range(60, 87)
    }
    loud = {
        m: {"p": 1.6, "w": 1.2, "wh": 4.0, "yh": 0.4, "window_r": 0.0042} for m in range(60, 87)
    }
    b = fp.Blend(fp.Cells(soft), fp.Cells(loud), base=0.5)
    lo, hi = -fp.BLEND_SPAN_DB / fp.BLEND_GAIN / 2, fp.BLEND_SPAN_DB / fp.BLEND_GAIN / 2
    c, p = b.at(72, lo)
    assert p == pytest.approx(0.8) and c["wh"] == pytest.approx(8.0) and c["window_r"] == 0.0038
    c, p = b.at(72, hi)
    assert p == pytest.approx(1.6) and c["wh"] == pytest.approx(4.0) and c["yh"] == 0.4
    assert b.share(40.0) == 1.0 and b.share(-40.0) == 0.0
    c, p = b.at(72, 0.0)  # halfway: the lip opening blends in log
    h = c["w"] / c["wh"]
    assert h == pytest.approx(np.sqrt((1.0 / 8.0) * (1.2 / 4.0))) and p == pytest.approx(1.2)
    st = rules.style_for(0.8)
    pl = rules.interpret(_notes(2), st, seed=1, breaths=[])
    ctl = fp.controls(pl, b, st, 1, 0.003)
    assert np.all(np.isfinite(ctl.mouth_pa)) and ctl.mouth_pa.max() > 0


def _drive_row(x0: float = 1.0) -> dict:
    return {"x": [0.8, 1.2, 1.8, 2.7], "spl_db": [66.0, 70.0, 74.0, 78.0],
            "cents": [0.0, -2.0, -4.0, -6.0], "cents_per_window": 100.0, "x_ref": x0}  # fmt: skip


def test_the_drive_reads_a_line_in_db_and_its_tuned_drive():
    """A drive search's flute (scripts/flute_drive_search.py): the level line in dB SPL, a row's
    pitch re the drive its coverage was tuned at."""
    from varimu.woodwind import flute_player as fp

    d = fp.Drive({72: _drive_row(1.2)}, {"c5_db": 70.0, "slope_db": 5.0})
    x, k = d.at(72, 0.0)
    assert x == pytest.approx(1.2) and k == pytest.approx(0.0)  # on the line: the tuned drive
    x, k = d.at(72, 4.0 / fp.DRIVE_GAIN)  # +4 dB: 1.8, 2 c flat of the tuned drive
    assert x == pytest.approx(1.8) and k == pytest.approx(0.02)
    assert d.at(72, 40.0)[0] == pytest.approx(2.7)  # clipped to the holding drives
    # The main flute's rows (no x_ref, no line) read as before.
    old = {k: v for k, v in _drive_row().items() if k != "x_ref"}
    d0 = fp.Drive({72: old})
    assert d0.at(72, 0.0)[0] == pytest.approx(fp.DRIVE_C5)


def test_the_vibrato_swings_the_drive_with_the_breath(monkeypatch):
    from varimu.woodwind import flute_player as fp

    st = rules.style_for(1.6)
    pl = rules.interpret(_notes(2), st, seed=1, breaths=[])
    pl = [rules.Played(p.midi, p.onset_s, 1.2, False, True, False, 0.0, 0) for p in pl[:1]]
    cell = {"p": 1.0, "w": 1.0, "wh": 7.0, "yh": 0.2, "window_r": 0.004, "face": 1.0}
    cells = fp.Cells({m: {**cell, "midi": m} for m in range(60, 87)})
    drive = fp.Drive({m: _drive_row() for m in range(60, 87)}, {"c5_db": 70.0, "slope_db": 0.0})
    monkeypatch.setattr(fp, "VIB_DRIVE", 0.0)  # the breath alone (the main flute's is 0.12)
    a = fp.controls(pl, cells, st, 1, 0.003, drive=drive)
    monkeypatch.setattr(fp, "VIB_DRIVE", 0.1)
    b = fp.controls(pl, cells, st, 1, 0.003, drive=drive)
    assert np.array_equal(a.mouth_pa, b.mouth_pa)  # the breath's swing unchanged
    rel = b.drive / a.drive - 1
    assert 0.05 < rel.max() <= 0.1 + 1e-12 and rel.min() < -0.05
    mid = slice(int(0.45 * rel.size), int(0.75 * rel.size))  # inside the note, its vibrato on
    swing = a.mouth_pa[mid] / np.median(a.mouth_pa[mid]) - 1
    assert np.corrcoef(rel[mid], swing)[0, 1] > 0.9  # in phase with the breath


def test_a_candidate_flute_config_takes_the_main_one_s_place(monkeypatch, tmp_path):
    import json

    from varimu.woodwind import flute as fl

    cfg = json.loads(fl.MAIN_CONFIG.read_text(encoding="utf-8"))
    cfg["player"]["breath"] = "median"
    cfg["drive"]["line"] = {"c5_db": 70.0, "slope_db": 4.0}
    path = tmp_path / "flute.json"
    path.write_text(json.dumps(cfg), encoding="utf-8")
    assert fl.main_flute().breath == "cell" and fl.main_flute().drive_line["c5_db"] == 75.0
    monkeypatch.setenv(fl.CONFIG_ENV, str(path))
    fl.main_flute.cache_clear()
    try:
        m = fl.main_flute()
        assert m.breath == "median" and m.drive_line == {"c5_db": 70.0, "slope_db": 4.0}
    finally:
        monkeypatch.delenv(fl.CONFIG_ENV)
        fl.main_flute.cache_clear()
    assert fl.main_flute().breath == "cell"
