"""varimu.performance.midi (the SMF reader) and rules.written_trills, on a file built here."""

from __future__ import annotations

import struct
from fractions import Fraction

import pytest

from varimu.performance import midi, rules

DIV = 960


def _vlq(v: int) -> bytes:
    out = [v & 0x7F]
    v >>= 7
    while v:
        out.append(0x80 | (v & 0x7F))
        v >>= 7
    return bytes(reversed(out))


def _track(events: list[tuple[int, bytes]]) -> bytes:
    """(absolute tick, event bytes) -> an MTrk chunk."""
    body, last = b"", 0
    for t, ev in sorted(events, key=lambda e: e[0]):
        body += _vlq(t - last) + ev
        last = t
    body += _vlq(0) + b"\xff\x2f\x00"
    return b"MTrk" + struct.pack(">I", len(body)) + body


def _file(tmp_path, notes: list[tuple[int, int, int]]) -> midi.Smf:
    """A format-1 file: a conductor track (tempo, 3/4) and one line (start, end, pitch) written
    with running status and note-offs as note-ons at velocity 0."""
    tempo = b"\xff\x51\x03" + (600_000).to_bytes(3, "big")
    conductor = _track([(0, b"\xff\x03\x04Test"), (0, tempo), (0, b"\xff\x58\x04\x03\x02\x18\x08")])
    evs = [(0, b"\xff\x03\x07Trumpet"), (0, b"\xc0\x38")]
    for s, e, p in notes:
        evs.append((s, bytes([0x90, p, 90])))
        evs.append((e, bytes([0x90, p, 0])))
    # running status: drop repeated 0x90 status bytes after sorting
    evs.sort(key=lambda e: (e[0], e[1][2:3] != b"\x00"))  # offs before ons at one tick
    body, last, status = b"", 0, None
    for t, ev in evs:
        if ev[0] == 0x90 and status == 0x90:
            ev = ev[1:]
        elif ev[0] & 0x80 and ev[0] != 0xFF:
            status = ev[0]
        body += _vlq(t - last) + ev
        last = t
    body += _vlq(0) + b"\xff\x2f\x00"
    line = b"MTrk" + struct.pack(">I", len(body)) + body
    head = b"MThd" + struct.pack(">IHHh", 6, 1, 2, DIV)
    path = tmp_path / "t.mid"
    path.write_bytes(head + conductor + line)
    return midi.read(path)


def test_reads_the_file_and_its_written_lengths(tmp_path):
    q = DIV
    notes = [
        (0, q - 8, 67),  # legato, a little short: lasts to the next onset
        (q, 2 * q + 20, 69),  # overlaps the next: cut at its onset
        (2 * q, 2 * q + 454, 71),  # an eighth played short, then an eighth rest
        (3 * q, 6 * q - 75, 72),  # a dotted half played short, last
    ]
    smf = _file(tmp_path, notes)
    assert smf.format == 1 and smf.division == DIV
    assert smf.tempos == [(0, 600_000.0)] and smf.time_sigs == [(0, 3, 4)]
    tr = smf.track("trumpet")
    assert tr.program == 0x38 and [n.pitch for n in tr.notes] == [67, 69, 71, 72]
    ns = smf.notes_of(tr)
    assert [n.beats for n in ns] == [1, 1, Fraction(1, 2), 3]
    assert ns[3].rest_before == Fraction(1, 2) and ns[2].rest_before == 0
    assert [(n.bar, n.beat) for n in ns] == [(1, 0), (1, 1), (1, 2), (2, 0)]
    assert smf.seconds(3 * q) == pytest.approx(1.8)


def test_a_chord_is_refused(tmp_path):
    smf = _file(tmp_path, [(0, DIV, 60), (0, DIV, 64)])
    with pytest.raises(ValueError, match="chord"):
        smf.notes_of(smf.tracks[1])


def test_written_trills_are_slurred_and_marked(tmp_path):
    q, s = DIV, DIV // 8  # 32nds
    trill = [(q + k * s, q + (k + 1) * s, 69 if k % 2 == 0 else 71) for k in range(8)]
    smf = _file(tmp_path, [(0, q, 67), *trill, (2 * q, 3 * q, 67)])
    ns = rules.written_trills(smf.notes_of(smf.tracks[1]))
    marked = [k for k, n in enumerate(ns) if "trill_note" in n.marks]
    assert marked == list(range(1, 9))
    assert [n.slurred for n in ns] == [False, False] + [True] * 7 + [False]
    # four alternating notes are a turn, not a trill
    ns = rules.written_trills(
        smf.notes_of(_file(tmp_path, [(0, q, 67), *trill[:4], (2 * q, 3 * q, 67)]).tracks[1])
    )
    assert not any("trill_note" in n.marks for n in ns)
