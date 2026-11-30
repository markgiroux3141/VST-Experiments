"""The K. 314 phrase's performer (scripts/oboe_mozart_k314.py): the score's articulation as
keys, without rendering."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import oboe_mozart_k314 as k  # noqa: E402

from varimu.woodwind import double_reed as dr  # noqa: E402
from varimu.woodwind import oboe as ob  # noqa: E402
from varimu.woodwind import oboe_design as od  # noqa: E402


def test_every_bar_adds_up_and_every_note_is_in_range():
    for bar in k.BARS:
        assert sum(n for _, n, _ in bar) == 16
    played = k.perform()
    assert all(p.midi in ob.NOTES for p in played)


def test_slurs_overlap_and_tongued_notes_lead_by_the_tongue():
    played = k.perform()
    ev = k.events(played)
    ons = [e for e in ev if e.on]
    offs = [e for e in ev if not e.on]
    for i, p in enumerate(played[1:], start=1):
        if p.slurred_in:
            assert offs[i - 1].t_s > ons[i].t_s  # legato: the key before still down
        else:
            assert ons[i].t_s <= p.t_s - dr.TONGUE_DELAY_S + 1e-9 or ons[i].t_s > offs[i - 1].t_s


def test_the_trill_ends_on_the_downbeat_and_resolves_legato():
    played = k.perform()
    c5 = ob.midi_of("C5")
    last = played[-1]
    assert last.midi == c5 and last.slurred_in
    turn = played[-3:-1]
    assert [p.midi for p in turn] == [c5, ob.midi_of("D5")]
    assert abs(turn[-1].t_s + turn[-1].dur_s - last.t_s) < 1e-9
    trill = [p for p in played if p.midi == ob.midi_of("E5") and p.t_s > 15.0]
    assert len(trill) >= 5  # the upper note alternates with D5


def test_the_grace_note_is_on_the_beat_and_slurs_into_the_tied_c6():
    played = k.perform()
    c6 = [p for p in played if p.midi == ob.midi_of("C6")]
    grace = next(p for p in played if p.dur_s == k.GRACE_S)
    tied = c6[1]  # bar 42's (bar 39's is the first)
    assert tied.slurred_in and abs(tied.t_s - grace.t_s - k.GRACE_S) < 1e-9
    q = 60.0 / k.TEMPO[42]
    assert tied.dur_s > q  # held through its tie (a quarter and part of an eighth)


def test_every_passage_adds_up_and_plays_inside_the_extended_range():
    allowed = set(ob.NOTES) | {ob.midi_of(n) for n in od.THIRD_OCTAVE}
    for name, (_first, bars) in k.PASSAGES.items():
        for bar in bars:
            assert sum(n for _, n, _ in bar) == 16
        played = k.perform(passage=name)
        assert all(p.midi in allowed for p in played)
    assert any(p.midi == ob.midi_of("D6") for p in k.perform(passage="82-90"))


def test_an_appoggiatura_takes_half_its_note_and_a_staccato_after_a_trill_is_tongued():
    played = k.perform(passage="82-90")
    b89 = [p for p in played if p.bar == 89]
    app, b4 = b89[1], b89[2]  # D5, then the appoggiatura C5 and its B4
    assert app.midi == ob.midi_of("C5") and b4.midi == ob.midi_of("B4") and b4.slurred_in
    assert abs(app.dur_s - (b4.t_s - app.t_s)) < 1e-9 and app.dur_s > k.GRACE_S
    first_90 = next(p for p in played if p.bar == 90)
    assert first_90.midi == ob.midi_of("D4") and not first_90.slurred_in
