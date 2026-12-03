"""VN5c, fingering and slides (docs/VIOLIN_PLAN.md "The finger table", "Fingering", "Expressive
slides")."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

from varimu.violin import fingering, player

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def _finger(name: str, string: int, base: int) -> int | None:
    from varimu.violin import score

    return player.finger_of(score.midi(name) - player.OPEN_MIDI[string], base)


def test_the_finger_table_is_a_violinists_in_first_and_third_position():
    # first position (base 1) on the A string: B 1, C# 2, D 3, E 4
    assert [_finger(n, 2, 1) for n in ("B4", "C#5", "D5", "E5")] == [1, 2, 3, 4]
    # third position (base 4) on the A string: D 1, E 2, F# 3, G 4 (session 21: F# and G both 4)
    assert [_finger(n, 2, 4) for n in ("D5", "E5", "F#5", "G5")] == [1, 2, 3, 4]
    # third position on the D string: G 1, A 2, B 3, C 4 (session 21: B 4)
    assert [_finger(n, 1, 4) for n in ("G4", "A4", "B4", "C5")] == [1, 2, 3, 4]
    # each finger's resting place sits inside its own reach
    for f, off in player.TETRA.items():
        assert player.finger_of(4 + off, 4) == f


def _meditation():
    import violin_fingering as vf

    sch = vf.meditation_schedule()
    return vf, sch, fingering.schedule_notes(sch)


def test_the_planned_fingering_plays_bar_5s_quintuplet_with_neighbouring_fingers():
    vf, sch, notes = _meditation()
    places = fingering.plan(notes, fingering.style("cnsm_soloist"))
    keys = vf.note_keys(sch)
    quint = [places[i] for i, k in enumerate(keys) if k[0] == 5 and 2 <= k[1] <= 6]
    # F#5 G5 F#5 E5 F#5 on one string, one hand position, the fingers 3 4 3 2 3
    assert len({(p.string, p.position) for p in quint}) == 1
    assert [p.finger for p in quint] == [3, 4, 3, 2, 3]
    # every long or slurred E5 is stopped (Elman stops them from the A string)
    chk = vf.elman_check(sch, places)
    assert all(chk["long_or_slurred_E5_stopped"])
    assert chk["shifts"] <= 12


def test_the_planner_holds_out_the_soloists_strings_better_than_the_note_by_note_player():
    import violin_fingering as vf

    path = vf.OUT / "cnsm_strings.json"
    if not path.exists():
        pytest.skip("run scripts/violin_fingering.py cnsm (needs the CNSM dataset)")
    ref = json.loads(path.read_bytes())
    notes = vf.cnsm_notes("Bach")  # the style was fitted on the Tchaikovsky: the Bach is held out
    planned = vf.agreement(fingering.plan(notes, fingering.style("cnsm_soloist")), ref["Bach"])
    greedy = vf.agreement(vf.greedy(notes), ref["Bach"])
    assert planned >= 0.78
    assert planned > greedy + 0.1


def _two_notes(slide: bool):
    from varimu.violin import violin as vn
    from varimu.woodwind.air import Event

    # D5 (A string, 3rd finger in first position) slurred to G5 on the A string, 3rd finger in
    # third position: a shift up a fourth on one string
    p0 = player.Place(2, 3, 5, 1)
    p1 = player.Place(2, 3, 10, 6)
    t0, t1 = 0.1, 0.6
    events = [
        Event(t0, 74, True, 0.5),
        Event(t1, 79, True, 0.5),
        Event(t1 + 0.01, 74, False),
        Event(1.2, 79, False),
    ]
    ctl, plan = player.perform(
        events,
        1.5,
        (vn.LENGTH_M,) * 4,
        seed=1,
        vibrato=False,
        strokes=[(t0, 1.2)],
        fingering=[(t0, 74, p0), (t1, 79, p1)],
        slides=[t1] if slide else None,
    )
    return ctl, plan, t1


def test_a_planned_fingering_is_played_and_an_expressive_slide_arrives_at_the_note():
    from varimu.violin.engine import FS_SIM

    ctl, plan, t1 = _two_notes(True)
    assert [p for _t, _m, p, _l in plan.notes] == [
        player.Place(2, 3, 5, 1),
        player.Place(2, 3, 10, 6),
    ]
    t_start = plan.slides[round(t1, 6)]
    assert t1 - player.SLIDE_LEAD * player.SLIDE_S - 1e-6 <= t_start < t1
    x = ctl.finger_x_m[:, 2]  # the third finger slides (it plays both notes)
    i0, i1 = int(t_start * FS_SIM), int((t_start + player.SLIDE_S) * FS_SIM)
    seg = x[i0 - 10 : i1 + 10]
    moved = np.flatnonzero(np.abs(np.diff(seg)) > 1e-9)
    # it moves over the whole slide (a raised cosine), not the plain shift's 63 ms
    assert (moved[-1] - moved[0]) / FS_SIM > 0.8 * player.SLIDE_S
    # its 25-75 % lasts a third of the slide (Elman's 69-90 ms)
    u = (seg - seg[0]) / (seg[-1] - seg[0])
    span = (np.flatnonzero(u >= 0.75)[0] - np.flatnonzero(u >= 0.25)[0]) / FS_SIM
    assert span == pytest.approx(player.SLIDE_S / 3, rel=0.1)
    ctl0, _plan0, _ = _two_notes(False)
    x0 = ctl0.finger_x_m[:, 2]
    moved0 = np.flatnonzero(np.abs(np.diff(x0)) > 1e-9)
    late = moved0[moved0 > int(0.3 * FS_SIM)]
    assert (late[-1] - late[0]) / FS_SIM < 0.1  # the plain shift, from the onset
    assert late[0] / FS_SIM >= t1 - 1e-3


def _slid(sch, slides) -> set[tuple[int, int]]:
    return {(r["bar"], r["n"]) for r in fingering.slide_table(sch, slides)}


def test_score_marks_forbid_and_force_slides_and_passages_set_their_default():
    import violin_meditation as vm

    from varimu.violin import score

    pc = vm.piece(ports=False)  # the bare score (its PORTS are the user's picks)
    sch = score.schedule(pc, (3, 21))
    _f, slides, _p = fingering.for_schedule(sch, "elman_1919")
    style_slides = _slid(sch, slides)
    assert style_slides == {(5, 8), (7, 4), (15, 2), (16, 3), (19, 4)}  # session 22's five
    # a ``noport`` mark takes one away, the fingering kept; ``port`` adds bar 3's D5 -> A4
    marked = score.with_marks(pc, {(16, 3): "noport", (3, 3): "port"})
    sch2 = score.schedule(marked, (3, 21))
    _f, slides2, places2 = fingering.for_schedule(sch2, "elman_1919")
    assert _slid(sch2, slides2) == style_slides - {(16, 3)} | {(3, 3)}
    notes2 = fingering.schedule_notes(sch2)
    k = next(i for i, n in enumerate(sch2.notes) if n[3] == 3 and n[2] == score.midi("A4"))
    q, p = places2[k - 1], places2[k]
    assert q.string == p.string and p.position < q.position  # a shift down the one string
    assert fingering.can_slide(q, p, notes2[k - 1], notes2[k])
    # a marked slide in a style that doesn't slide (the soloist's): only the marked one
    _f, slides3, _p = fingering.for_schedule(sch2, "cnsm_soloist")
    assert _slid(sch2, slides3) == {(3, 3)}
    # mode "none": none at all; "all": the style's leaps even for the soloist
    assert fingering.for_schedule(sch2, "elman_1919", "none")[1] == []
    assert _slid(sch, fingering.for_schedule(sch, "cnsm_soloist", "all")[1]) == style_slides
    # passages: "off" over bars 15-19 keeps bars 5 and 7; "on" gives the soloist's plan its leaps
    pc.slides = ((15, 19, "off"),)
    sch4 = score.schedule(pc, (3, 21))
    assert _slid(sch4, fingering.for_schedule(sch4, "elman_1919")[1]) == {(5, 8), (7, 4)}
    pc.slides = ((3, 10, "on"),)
    sch5 = score.schedule(pc, (3, 21))
    assert _slid(sch5, fingering.for_schedule(sch5, "cnsm_soloist")[1]) == {(5, 8), (7, 4)}


def test_a_marked_slide_repairs_the_note_by_note_fingering_and_slides_the_interval():
    from varimu.violin import score
    from varimu.violin import violin as vn

    # a slurred phrase whose note-by-note fingering crosses strings: D5 on the A string, then A4
    # (the open A); marked ``port``, the A4 is reached by a slide down the D string
    pc = score.Piece(
        [(1, [("B4", 1, 1, ""), ("D5", 1, 1, ""), ("A4", 1, 1, "port"), ("B4", 1, 1, "")])],
        [(1, 0, 0.5), (1, 4, 0.5)],
        90.0,
    )
    sch = score.schedule(pc, (1, 1))
    dur = sch.notes[-1][1] + 0.5

    def run(fixed):
        kw = {"fingering": fixed} if fixed else {}
        _c, pl = player.perform(sch.events, dur, (vn.LENGTH_M,) * 4, strokes=sch.strokes, **kw)
        at = {round(t, 6): q for t, _m, q, _l in pl.notes}
        return [at.get(round(a, 6)) for a, *_r in sch.notes]

    before = run([])
    assert before[2].finger == 0  # the open A
    fixed, slides, places, repaired = fingering.greedy(sch, run)
    assert repaired == [1, 2]
    assert _slid(sch, slides) == {(1, 3)}
    q, p = places[1], places[2]
    assert q.string == p.string == 1 and q.finger > 0 and p.finger > 0
    # the hand travels near the interval (a fourth down: 5 semitones)
    assert abs((p.position - q.position) - (-5)) <= 1
    # played: the expressive slide starts before the A4 and the B4 after it follows on its own
    _c, pl = player.perform(
        sch.events, dur, (vn.LENGTH_M,) * 4, strokes=sch.strokes, fingering=fixed, slides=slides
    )
    assert round(sch.notes[2][0], 6) in pl.slides
    assert [n[2] for n in pl.notes][:2] == [before[0], q]
    # two marked notes in a row: the second repair keeps the first's arrival (it used to undo it)
    pc2 = score.Piece(
        [(1, [("E4", 1, 1, ""), ("A4", 1, 1, "port"), ("D5", 1, 1, "port"), ("E5", 1, 1, "")])],
        [(1, 0, 0.5), (1, 4, 0.5)],
        90.0,
    )
    sch = score.schedule(pc2, (1, 1))
    _f, slides2, _p, _r = fingering.greedy(sch, run)
    assert _slid(sch, slides2) == {(1, 2), (1, 3)}


def test_the_bowing_plan_takes_the_soloists_bach_as_he_bows_it():
    import violin_bowing as vbw
    import violin_rubato_cnsm as rc

    from varimu.violin import bowing

    path = vbw.OUT / "cnsm.json"
    if not path.exists():
        pytest.skip("run scripts/violin_bowing.py cnsm (needs the CNSM dataset)")
    ref = json.loads(path.read_bytes())["Bach"]["notes"]
    notes = rc.EXCERPTS["Bach"]["notes"]
    t, bar, beat, order, first, span, idx = 0.0, None, 0.0, [], {}, {}, []
    for b_, _name, q, st in notes:
        if b_ != bar:
            bar, beat = b_, 0.0
        dur = q * 60 / 52.5
        if st not in first:
            first[st], span[st] = beat, [t, t + dur]
            order.append(st)
        span[st][1] = t + dur
        idx.append(order.index(st))
        t, beat = t + dur, beat + q
    # bar 0 is the pickup: its first beat isn't a downbeat
    db = {
        st: abs(first[st]) < 1e-6 and notes[[n[3] for n in notes].index(st)][0] > 0 for st in order
    }
    strokes = [bowing.Stroke(span[s][0], span[s][1], db[s]) for s in order]
    dirs = bowing.plan(strokes)
    his = [1 if v["down"] > v["of"] / 2 else -1 for v in ref]
    agree = np.mean([dirs[i] == h for i, h in zip(idx, his, strict=True)])
    assert (
        agree >= 0.9
    )  # the upbeat up-bow, the downbeats down (starting down and alternating: 0.06)
    assert dirs[0] == -1


def test_a_slur_longer_than_the_bow_is_divided_at_a_downbeat_as_the_soloist_divides_it():
    import violin_bowing as vbw
    import violin_rubato_cnsm as rc

    from varimu.violin import bowing, score

    path = vbw.OUT / "cnsm.json"
    if not path.exists():
        pytest.skip("run scripts/violin_bowing.py cnsm (needs the CNSM dataset)")
    ref = json.loads(path.read_bytes())["Tchaikovsky"]["notes"]
    ex = rc.EXCERPTS["Tchaikovsky"]
    bars: dict = {}
    for bar, name, q, st in ex["notes"]:
        bars.setdefault(bar, []).append((name, q, st, ""))
    pc = score.Piece(sorted(bars.items()), [(23, 0, 0.5), (29, 4, 0.5)], ex["tempo_bpm"])
    sch = score.schedule(pc, (23, 29))
    divided, cuts = bowing.divide_slurs(sch)
    # only the long slur of bars 23-24, at bar 24's downbeat (his 9 of 9); at p it fits the bow
    assert cuts == [(24, 0)]
    pc.dynamics = [(23, 0, 0.3), (29, 4, 0.3)]
    assert bowing.divide_slurs(score.schedule(pc, (23, 29)))[1] == []
    his = [1 if v["down"] > v["of"] / 2 else -1 for v in ref]
    agree = {}
    for name, s in (("whole", sch), ("divided", divided)):
        strokes, of_note = bowing.schedule_strokes(s)
        dirs = bowing.plan(strokes)
        agree[name] = np.mean([dirs[k] == h for k, h in zip(of_note, his, strict=True)])
    # with the downbeats inside slurs counted (``bowing.INNER_DOWNBEAT``): whole 0.65, divided 0.72
    # (session 22's plan, neither: 0.54)
    assert agree["divided"] >= 0.7 and agree["divided"] > agree["whole"]


def test_the_player_follows_the_bowing_plans_directions():
    from varimu.violin import violin as vn
    from varimu.violin.engine import FS_SIM
    from varimu.woodwind.air import Event

    events = [
        Event(0.1, 69, True, 0.5),
        Event(0.5, 69, False),
        Event(0.5, 71, True, 0.5),
        Event(1.0, 71, False),
    ]
    for dirs in ((-1, 1), (1, 1)):
        ctl, _plan = player.perform(
            events,
            1.3,
            (vn.LENGTH_M,) * 4,
            seed=1,
            strokes=[(0.1, 0.5), (0.5, 1.0)],
            bow_dirs=[(0.1, dirs[0]), (0.5, dirs[1])],
        )
        v = ctl.bow_v_m_s
        assert np.sign(np.median(v[int(0.25 * FS_SIM) : int(0.45 * FS_SIM)])) == dirs[0]
        assert np.sign(np.median(v[int(0.7 * FS_SIM) : int(0.95 * FS_SIM)])) == dirs[1]


def test_the_meditations_score_marks_the_users_picked_slides():
    import violin_meditation as vm

    from varimu.violin import score

    def marked(pc):
        sch = score.schedule(pc, (3, 21))
        bars = [n[3] for n in sch.notes]
        keys = [(b, bars[:i].count(b) + 1) for i, b in enumerate(bars)]
        return {k for k, m in zip(keys, sch.slides, strict=True) if m is True}

    # session 24: the user kept Elman's eight places ("Elman's eight only")
    assert marked(vm.piece()) == set(vm.SLIDE_SETS["elman"])
    assert marked(vm.piece(ports=False)) == set()


def test_the_portamento_measure_tells_a_glide_from_a_jump():
    import violin_glide_flare as gf

    fs = gf.FS
    t = np.arange(int(1.2 * fs)) / fs

    def tone(semis):  # a harmonic tone on a pitch track (semitones re A4)
        ph = 2 * np.pi * np.cumsum(440.0 * 2 ** (semis / 12)) / fs
        return sum(np.sin(k * ph) / k for k in range(1, 9))

    # D5 -> A4 at 0.6 s: a 5-semitone glide over 120 ms (25-75 % in 60 ms), or a jump
    glide = np.interp(t, [0.0, 0.54, 0.66, 1.2], [5.0, 5.0, 0.0, 0.0])
    jump = np.where(t < 0.6, 5.0, 0.0)
    notes = [(0.05, 0.6, 74), (0.6, 1.15, 69)]
    g = gf.changes(tone(glide), fs, notes)
    j = gf.changes(tone(jump), fs, notes)
    assert g[0]["kind"] == "slide" and 0.04 < g[0]["glide_s"] < 0.09
    assert j[0]["kind"] == "plain"
