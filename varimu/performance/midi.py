"""A standard MIDI file reader (SMF formats 0 and 1; no library is installed): tracks, their
notes, the tempo map and the time signatures, and a track's notes as ``score.Note``s.

Covers what a notation program exports: variable-length delta times, running status, note on /
off (a note on at velocity 0 is an off), every other channel message skipped by its length, meta
events (track name 0x03, instrument 0x04, tempo 0x51, time signature 0x58, key signature 0x59,
end of track 0x2F; the rest skipped), SysEx (0xF0 / 0xF7, skipped). Division in ticks per
quarter only (SMPTE division refused).

``read(path)`` -> ``Smf``; ``Smf.notes_of(track)`` the track's notes in quarters
(``score.Note``: onset and length from the ticks, bar and beat from the time signatures, the rest
before each note; ``slurred`` and ``marks`` empty: a MIDI file carries no slurs, so they come from
the printed score, ``with_slurs``). Overlapping notes of one pitch end at the next one's onset; a
track with chords is refused (``notes_of`` is for a single line).
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field, replace
from fractions import Fraction
from pathlib import Path

from varimu.performance.score import Note

_DATA_LEN = {0x8: 2, 0x9: 2, 0xA: 2, 0xB: 2, 0xC: 1, 0xD: 1, 0xE: 2}


@dataclass
class MidiNote:
    start: int  # ticks
    end: int
    pitch: int
    velocity: int
    channel: int


@dataclass
class Track:
    name: str = ""
    instrument: str = ""
    program: int | None = None
    notes: list[MidiNote] = field(default_factory=list)


@dataclass
class Smf:
    format: int
    division: int  # ticks per quarter
    tracks: list[Track]
    tempos: list[tuple[int, float]]  # (tick, microseconds per quarter)
    time_sigs: list[tuple[int, int, int]]  # (tick, numerator, denominator)
    key_sigs: list[tuple[int, int, int]]  # (tick, sharps (- flats), 0 major / 1 minor)

    def track(self, name_part: str) -> Track:
        """The one track whose name contains ``name_part`` (case-insensitive)."""
        hits = [t for t in self.tracks if name_part.lower() in t.name.lower()]
        if len(hits) != 1:
            raise KeyError(
                f"{name_part!r}: {len(hits)} tracks among {[t.name for t in self.tracks]}"
            )
        return hits[0]

    def seconds(self, tick: int) -> float:
        """A tick's time in seconds through the tempo map (120 bpm before the first tempo)."""
        t, last_tick, us = 0.0, 0, 500_000.0
        for tk, tempo in self.tempos:
            if tk >= tick:
                break
            t += (tk - last_tick) * us / self.division * 1e-6
            last_tick, us = tk, tempo
        return t + (tick - last_tick) * us / self.division * 1e-6

    def place(self, tick: int) -> tuple[int, Fraction]:
        """(bar, beat in quarters) of a tick: bar 1 starts at tick 0 (the exporter writes an
        upbeat as a bar with rests), the time signatures as written."""
        sigs = self.time_sigs or [(0, 4, 4)]
        bar, start = 1, 0
        for k, (_tk, num, den) in enumerate(sigs):
            bar_ticks = self.division * 4 * num // den
            nxt = sigs[k + 1][0] if k + 1 < len(sigs) else None
            if nxt is not None and tick >= nxt:
                bar += (nxt - start) // bar_ticks
                start = nxt
                continue
            n = (tick - start) // bar_ticks
            return bar + n, Fraction(tick - start - n * bar_ticks, self.division)
        raise AssertionError("unreachable")

    def notes_of(self, track: Track, grid_q: Fraction = Fraction(1, 8)) -> list[Note]:
        """A single line's notes as ``score.Note``s (quarters from tick 0), at their written
        lengths: a notation program's playback export overlaps legato notes and shortens the
        others by a few percent (URMP's scores: -86 to +97 ticks of 960), so a note lasts to
        the next onset unless the gap is at least ``grid_q``; before a rest its end is rounded
        up to ``grid_q`` (an eighth played 454 of 480 ticks -> 480, a dotted quarter 1365 ->
        1440). The velocities are the export's, not the score's, and are dropped."""
        ns = sorted(track.notes, key=lambda n: (n.start, n.pitch))
        for a, b in zip(ns[:-1], ns[1:], strict=True):
            if b.start == a.start:
                raise ValueError(f"{track.name}: a chord at tick {a.start} (not a single line)")
        g = int(grid_q * self.division)
        out: list[Note] = []
        prev_end = 0
        for k, n in enumerate(ns):
            end = -(-n.end // g) * g  # rounded up to the grid
            if k + 1 < len(ns):
                nxt = ns[k + 1].start
                end = nxt if nxt - n.end < g else min(end, nxt)
            bar, beat = self.place(n.start)
            rest = Fraction(max(n.start - prev_end, 0), self.division) if k else Fraction(0)
            out.append(
                Note(
                    n.pitch,
                    Fraction(n.start, self.division),
                    Fraction(end - n.start, self.division),
                    bar,
                    beat,
                    False,
                    frozenset(),
                    k,
                    0,
                    0,
                    rest,
                )  # fmt: skip
            )
            prev_end = end
        return out


def _vlq(data: bytes, i: int) -> tuple[int, int]:
    v = 0
    while True:
        b = data[i]
        i += 1
        v = (v << 7) | (b & 0x7F)
        if not b & 0x80:
            return v, i


def read(path: Path | str) -> Smf:
    data = Path(path).read_bytes()
    if data[:4] != b"MThd":
        raise ValueError(f"{path}: not a standard MIDI file")
    hlen = struct.unpack(">I", data[4:8])[0]
    fmt, ntrk, div = struct.unpack(">HHh", data[8:14])
    if div < 0:
        raise ValueError(f"{path}: SMPTE division not supported")
    i = 8 + hlen
    tracks: list[Track] = []
    tempos: list[tuple[int, float]] = []
    sigs: list[tuple[int, int, int]] = []
    keys: list[tuple[int, int, int]] = []
    for _ in range(ntrk):
        while data[i : i + 4] != b"MTrk":  # skip alien chunks
            i += 8 + struct.unpack(">I", data[i + 4 : i + 8])[0]
        ln = struct.unpack(">I", data[i + 4 : i + 8])[0]
        j, end = i + 8, i + 8 + ln
        i = end
        tr = Track()
        tick = 0
        status = 0
        on: dict[tuple[int, int], list[tuple[int, int]]] = {}
        while j < end:
            dt, j = _vlq(data, j)
            tick += dt
            b = data[j]
            if b == 0xFF:
                kind = data[j + 1]
                n, j = _vlq(data, j + 2)
                body = data[j : j + n]
                j += n
                if kind == 0x03:
                    tr.name = body.decode("latin-1").strip()
                elif kind == 0x04:
                    tr.instrument = body.decode("latin-1").strip()
                elif kind == 0x51:
                    tempos.append((tick, float(int.from_bytes(body, "big"))))
                elif kind == 0x58:
                    sigs.append((tick, body[0], 2 ** body[1]))
                elif kind == 0x59:
                    keys.append((tick, int.from_bytes(body[:1], "big", signed=True), body[1]))
                elif kind == 0x2F:
                    break
                continue
            if b in (0xF0, 0xF7):
                n, j = _vlq(data, j + 1)
                j += n
                continue
            if b & 0x80:
                status = b
                j += 1
            elif not status:
                raise ValueError(f"{path}: running status without a status byte")
            hi, ch = status >> 4, status & 0x0F
            d = data[j : j + _DATA_LEN[hi]]
            j += _DATA_LEN[hi]
            if hi == 0x9 and d[1] > 0:
                on.setdefault((ch, d[0]), []).append((tick, d[1]))
            elif hi == 0x8 or (hi == 0x9 and d[1] == 0):
                stack = on.get((ch, d[0]))
                if stack:
                    t0, vel = stack.pop(0)
                    tr.notes.append(MidiNote(t0, tick, d[0], vel, ch))
            elif hi == 0xC:
                tr.program = d[0]
        tracks.append(tr)
    tempos.sort()
    sigs.sort()
    # one entry per tick (the last written wins)
    sigs = list({t: (t, n, d) for t, n, d in sigs}.values())
    return Smf(fmt, div, tracks, tempos, sigs, sorted(keys))


def with_slurs(notes: list[Note], slurs: list[tuple[int, int]]) -> list[Note]:
    """The notes with slurs from the printed score: each (first, last) note index (0-based,
    inclusive) a slur over those notes, so the notes after the first are ``slurred`` (no tongue).
    Ties are already merged by the MIDI export (one note), so a tie isn't a slur here."""
    out = [replace(n, slurred=False) for n in notes]
    for a, b in slurs:
        if not 0 <= a < b < len(out):
            raise ValueError(f"slur ({a}, {b}) outside the {len(out)} notes")
        for k in range(a + 1, b + 1):
            out[k] = replace(out[k], slurred=True)
    return out
