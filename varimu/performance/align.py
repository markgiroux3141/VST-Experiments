"""A recording aligned to its score, note by note (docs/FLUTE_PLAN.md "FL2").

- ``pitch_track``: YIN (de Cheveigne & Kawahara 2002) vectorized over frames by FFT: per frame
  the pitch (MIDI, NaN unvoiced), the aperiodicity (YIN's dip) and the level (dB);
- ``align``: a left-to-right path through the played notes (``score.Note``), one state per
  note plus silence at each end, by dynamic programming over the frames: a voiced frame costs
  its distance in semitones to the state's note (octave slips at a premium), an unvoiced or
  quiet frame a constant (breaths, rests, the room's tail); the repeats as played are the
  hypothesis with the least cost per frame;
- ``onsets``: each note's onset refined near the path's boundary: a pitch change at the
  frame where the track crosses the midpoint between the notes, a repeated pitch at the level's
  dip (the tongue).
"""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass

import numpy as np
from scipy import signal

from varimu.performance.score import Movement, Note


@dataclass
class Track:
    t_s: np.ndarray
    midi: np.ndarray  # NaN where unvoiced
    aperiodicity: np.ndarray
    level_db: np.ndarray
    hop_s: float


def pitch_track(
    x: np.ndarray,
    fs: float,
    fmin: float = 230.0,
    fmax: float = 2500.0,
    hop_s: float = 0.005,
    frame_s: float = 0.025,
    thresh: float = 0.2,
    quiet_db: float = 40.0,
) -> Track:
    """YIN per frame; a frame is voiced when its dip is under ``thresh`` and its level within
    ``quiet_db`` of the recording's 95th percentile."""
    x = np.asarray(x, dtype=float)
    if x.ndim > 1:
        x = x.mean(axis=1)
    # 22.05-24 kHz is plenty for a flute's fundamental.
    q = max(1, int(fs // 24000))
    if q > 1:
        x = signal.decimate(x, q, ftype="fir")
        fs = fs / q
    w = int(frame_s * fs)
    hop = int(hop_s * fs)
    lmax = int(math.ceil(fs / fmin)) + 1
    lmin = int(fs / fmax)
    n = max(0, (x.size - w - lmax) // hop)
    nfft = 1 << int(math.ceil(math.log2(2 * (w + lmax))))
    cm = np.ones((n, lmax + 1))
    e_a = np.zeros(n)
    for b0 in range(0, n, 2000):  # frames in batches (memory)
        rows = np.arange(b0, min(n, b0 + 2000))
        idx = rows[:, None] * hop + np.arange(w + lmax)[None, :]
        fr = x[idx]  # (batch, w + lmax)
        a = fr[:, :w]
        fa = np.fft.rfft(a, nfft)
        fb = np.fft.rfft(fr, nfft)
        corr = np.fft.irfft(np.conj(fa) * fb, nfft)[:, : lmax + 1]  # sum a[j] fr[j + tau]
        ea = np.sum(a * a, axis=1)
        c2 = np.cumsum(np.concatenate([np.zeros((rows.size, 1)), fr * fr], axis=1), axis=1)
        e_b = c2[:, w : w + lmax + 1] - c2[:, : lmax + 1]  # sum fr[j + tau]^2 over the window
        d = ea[:, None] + e_b - 2 * corr
        cs = np.cumsum(d[:, 1:], axis=1)
        cm[rows, 1:] = d[:, 1:] * np.arange(1, lmax + 1)[None, :] / np.maximum(cs, 1e-30)
        e_a[rows] = ea
    level = 10 * np.log10(np.maximum(e_a / w, 1e-20))
    ref = np.percentile(level, 95)
    midi = np.full(n, np.nan)
    aper = np.ones(n)
    for k in range(n):
        row = cm[k]
        cand = np.flatnonzero(row[lmin:lmax] < thresh)
        if not cand.size:
            continue
        t = lmin + cand[0]
        while t + 1 < lmax and row[t + 1] < row[t]:
            t += 1
        aper[k] = row[t]
        tt = float(t)
        if 1 <= t < lmax:
            den = row[t - 1] - 2 * row[t] + row[t + 1]
            tt = t + (0.5 * (row[t - 1] - row[t + 1]) / den if den != 0 else 0.0)
        if level[k] > ref - quiet_db:
            midi[k] = 69 + 12 * math.log2(fs / tt / 440.0)
    t_s = (np.arange(n) * hop + w / 2) / fs
    return Track(t_s, midi, aper, level, hop_s)


def tuning(track: Track) -> float:
    """The recording's offset from A 440 in semitones (the voiced frames' median deviation from
    the nearest semitone)."""
    m = track.midi[np.isfinite(track.midi)]
    dev = m - np.round(m)
    return float(np.median(dev))


UNVOICED_COST = 0.35
OCTAVE_COST = 0.6


def _costs(track: Track, notes: list[Note], tune: float) -> np.ndarray:
    """(frames, states) cost; state 0 and the last are silence."""
    m = track.midi - tune
    pitches = np.array([n.midi for n in notes], dtype=float)
    voiced = np.isfinite(m)
    mm = np.where(voiced, m, 0.0)[:, None]
    d = np.abs(mm - pitches[None, :])
    d = np.minimum(
        d, np.minimum(np.abs(mm - pitches - 12), np.abs(mm - pitches + 12)) + OCTAVE_COST
    )
    c = np.minimum(d, 2.5) ** 2
    c = np.where(voiced[:, None], c, UNVOICED_COST)
    sil = np.where(voiced, 4.0, 0.0)[:, None]
    return np.concatenate([sil, c, sil], axis=1)


MIN_SHARE = 0.3  # a note lasts at least this share of its written length at the mean tempo


def _path(cost: np.ndarray, min_frames: np.ndarray) -> tuple[float, np.ndarray]:
    """The least-cost left-to-right path from state 0 to the last, each state held at least
    ``min_frames`` (a chain of forced states, the last of which may stay); returns (cost, state
    per frame)."""
    nf, ns = cost.shape
    owner = np.repeat(np.arange(ns), min_frames)
    stay = np.zeros(owner.size, dtype=bool)
    stay[np.cumsum(min_frames) - 1] = True
    ne = owner.size
    acc = np.full(ne, np.inf)
    acc[0] = cost[0, 0]
    moved = np.zeros((nf, (ne + 7) // 8), dtype=np.uint8)
    for t in range(1, nf):
        adv = np.concatenate([[np.inf], acc[:-1]])
        held = np.where(stay, acc, np.inf)
        mv = adv < held
        acc = np.where(mv, adv, held) + cost[t, owner]
        moved[t] = np.packbits(mv)
    e = ne - 1
    states = np.empty(nf, dtype=int)
    for t in range(nf - 1, -1, -1):
        states[t] = owner[e]
        if (moved[t, e >> 3] >> (7 - (e & 7))) & 1:
            e -= 1
    return float(acc[-1]), states


@dataclass
class Alignment:
    repeats: tuple[bool, ...]
    notes: list[Note]
    start_frame: np.ndarray  # per note
    end_frame: np.ndarray  # exclusive
    cost_per_frame: float
    tune: float


def align(track: Track, movement: Movement, repeat_options=None) -> Alignment:
    """The best repeat hypothesis and its path."""
    tune = tuning(track)
    opts = repeat_options or list(itertools.product((False, True), repeat=movement.n_repeats))
    best = None
    for rep in opts:
        notes = movement.unfold(tuple(rep))
        c = _costs(track, notes, tune)
        # Each note held at least MIN_SHARE of its written length at the mean tempo.
        total, states = _path(c, _min_frames(track, notes))
        per = total / len(states)
        if best is None or per < best[0]:
            best = (per, tuple(rep), notes, states)
    per, rep, notes, states = best
    return _alignment(rep, notes, states, per, tune)


def align_notes(track: Track, notes: list[Note]) -> Alignment:
    """A fixed list of notes (no repeat hypotheses)."""
    tune = tuning(track)
    c = _costs(track, notes, tune)
    total, states = _path(c, _min_frames(track, notes))
    return _alignment((), notes, states, total / len(states), tune)


def _min_frames(track: Track, notes: list[Note]) -> np.ndarray:
    v = np.flatnonzero(np.isfinite(track.midi))
    span = (v[-1] - v[0]) if v.size else len(track.t_s)
    beats = float(notes[-1].onset + notes[-1].beats - notes[0].onset)
    per_beat = span / max(beats, 1e-9)
    mins = np.maximum(1, np.floor(MIN_SHARE * per_beat * np.array([float(n.beats) for n in notes])))
    return np.concatenate([[1], mins.astype(int), [1]])


def _alignment(rep, notes, states, per, tune) -> Alignment:
    ns = len(notes)
    start = np.zeros(ns, dtype=int)
    end = np.zeros(ns, dtype=int)
    for k in range(ns):
        f = np.flatnonzero(states == k + 1)
        start[k], end[k] = (f[0], f[-1] + 1) if f.size else (start[k - 1], start[k - 1])
    return Alignment(rep, notes, start, end, per, tune)


@dataclass
class Measured:
    """A note as played: onset / offset (s), its level (dB, the median of its sounding part),
    its pitch deviation (cents, median), its vibrato (cents rms and rate in Hz over its steady
    middle, NaN for notes under 0.25 s), and whether the path gave it any frame."""

    note: Note
    onset_s: float
    offset_s: float
    level_db: float
    cents: float
    vib_cents: float
    vib_hz: float
    vib_level_db: float
    found: bool


def measure(track: Track, al: Alignment) -> list[Measured]:
    m = track.midi - al.tune
    lvl = track.level_db
    hop = track.hop_s
    out: list[Measured] = []
    ns = len(al.notes)
    on = al.start_frame.astype(float).copy()
    for k in range(1, ns):
        a, b = al.notes[k - 1], al.notes[k]
        s0 = al.start_frame[k]
        # Earlier than after: a room's tail of the note before can hold the pitch ~0.1 s into a
        # quieter note (a leap down), so the path's boundary comes late, never early.
        lo = max(int(al.start_frame[k - 1] + 0.5 * (s0 - al.start_frame[k - 1])),
                 s0 - int(0.15 / hop), 0)  # fmt: skip
        hi = min(len(m), s0 + int(0.06 / hop))
        if a.midi == b.midi:
            # A repeated pitch: the path's boundary is arbitrary there, so the tongue's dip is
            # looked for around where the written lengths split the two notes' frames (+-40 %
            # of the shorter note).
            sa, eb = int(al.start_frame[k - 1]), int(al.end_frame[k])
            share = float(a.beats / (a.beats + b.beats))
            mid = sa + share * (eb - sa)
            half = 0.4 * min(share, 1 - share) * (eb - sa)
            lo, hi = int(mid - half), max(int(mid - half) + 3, int(mid + half))
        if a.midi == b.midi or not b.slurred:
            # The tongue: the level's dip near the boundary, the onset where it rises again
            # halfway back to the note's level.
            seg = lvl[lo:hi]
            if seg.size > 2:
                j = lo + int(np.argmin(seg))
                body = lvl[al.start_frame[k] : max(al.end_frame[k], al.start_frame[k] + 1)]
                tgt = 0.5 * (lvl[j] + np.median(body))
                r = np.flatnonzero(lvl[j:hi] >= tgt)
                on[k] = j + (r[0] if r.size else 0)
        else:
            mid = 0.5 * (a.midi + b.midi)
            seg = m[lo:hi]
            up = b.midi > a.midi
            cross = np.flatnonzero(np.isfinite(seg) & ((seg > mid) if up else (seg < mid)))
            if cross.size:
                on[k] = lo + cross[0]
    voiced = np.isfinite(m)
    for k in range(ns):
        # A note after a breath or a rest: its onset at its first sounding frame (the path hands
        # the silence before it to the note).
        s, e = int(al.start_frame[k]), int(al.end_frame[k])
        lo = max(int(on[k]), s) if e > s else int(on[k])
        sound = np.flatnonzero(voiced[lo:e])
        if sound.size and sound[0] > int(0.03 / hop):
            on[k] = lo + sound[0]
    for k, n in enumerate(al.notes):
        s, e = int(al.start_frame[k]), int(al.end_frame[k])
        found = e > s
        # The offset: the last sounding frame before the next onset (a room's tail lengthens it).
        nxt = int(on[k + 1]) if k + 1 < ns else e
        sound = np.flatnonzero(voiced[int(on[k]) : nxt])
        off = int(on[k]) + (sound[-1] + 1 if sound.size else 1)
        seg_m = m[s:e]
        seg_l = lvl[s:e]
        v = np.isfinite(seg_m)
        level = float(np.median(seg_l[v])) if v.any() else float("nan")
        cents = float(np.median((seg_m[v] - n.midi) * 100)) if v.any() else float("nan")
        vib_c = vib_hz = vib_l = float("nan")
        dur = (e - s) * hop
        if dur >= 0.25 and v.mean() > 0.9:
            a, b = s + int(0.08 / hop), e - int(0.05 / hop)
            mid = m[a:b]
            if b - a > int(0.15 / hop) and np.isfinite(mid).all():
                det = (
                    mid - np.polyval(np.polyfit(np.arange(mid.size), mid, 1), np.arange(mid.size))
                ) * 100
                vib_c = float(np.sqrt(np.mean(det**2)))
                ll = lvl[a:b] - np.polyval(
                    np.polyfit(np.arange(b - a), lvl[a:b], 1), np.arange(b - a)
                )
                vib_l = float(np.sqrt(np.mean(ll**2)))
                sp = np.abs(np.fft.rfft(det * np.hanning(det.size), 4096))
                fr = np.fft.rfftfreq(4096, hop)
                band = (fr > 2.5) & (fr < 9.0)
                vib_hz = float(fr[band][np.argmax(sp[band])])
        out.append(Measured(n, float(track.t_s[min(int(on[k]), len(m) - 1)]),
                            float(track.t_s[min(int(off), len(m) - 1)]), level, cents,
                            vib_c, vib_hz, vib_l, found))  # fmt: skip
    return out
