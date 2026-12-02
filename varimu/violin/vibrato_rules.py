"""Where a violinist vibrates and how much (docs/VIOLIN_PLAN.md VN5a, "Vibrato rules").

Measured on two players (Elman's 1919 Méditation, aligned to its score by ``align``; the CNSM
dataset's Test Violinist, a professional soloist, in its motion-capture repertoire excerpts, notes
found by pitch here), as a note's swing against its features: its length, register, string, open
or stopped, dynamic, the notes around it (fast passagework) and its place in the phrase. The rules
fitted on them (``plan``) give every note of a new score its rate and half swing from those
features alone; the hand's shape under each note is ``player.perform(vibrato_notes=)``'s.

Measurement:
- ``note_swing``: a note's vibrato as one sine at a rate on a grid plus a linear trend, least
  squares over its middle (from ``SKIP_START_S`` after its onset to ``SKIP_END_S`` before its end):
  half the swing in cents and the rate; it reads from about one cycle (``align.vibrato`` needs 2.5);
- ``track_notes``: a solo recording's notes without a score (the comb similarity of ``align`` over
  every semitone, frame by frame, runs of one semitone split at level dips);
- ``note_features``: each note's features from the notes alone.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from varimu.violin import align

# a note's middle, the part read for its vibrato: from SKIP_START_S after its onset (the slide's or
# the note change's end; ``violin_elman.py vibrato``'s 60 ms) to SKIP_END_S before its end
SKIP_START_S = 0.06
SKIP_END_S = 0.03
# under this (~1 cycle at 6.5 Hz; synthetic: unbiased from 0.2 s) a note's swing isn't read
MIN_SPAN_S = 0.15
RATES_HZ = np.arange(4.5, 8.51, 0.25)


WINDOW_S = 0.3  # one fit per window along a note (two cycles: a long note's rate and swing drift)


def _fit(tt: np.ndarray, cents: np.ndarray, rates_hz) -> tuple[float, float, float]:
    """One window: a + b t + A sin + B cos at each rate; the best -> (half swing, rate, rms)."""
    tt = tt - tt.mean()
    best = None
    for f in rates_hz:
        w = 2 * np.pi * f * tt
        m = np.stack([np.ones_like(tt), tt, np.sin(w), np.cos(w)], axis=1)
        coef, *_ = np.linalg.lstsq(m, cents, rcond=None)
        r = cents - m @ coef
        e = float(np.mean(r * r))
        if best is None or e < best[0]:
            best = (e, float(f), float(np.hypot(coef[2], coef[3])))
    return best[2], best[1], float(np.sqrt(best[0]))


def note_swing(t: np.ndarray, cents: np.ndarray, rates_hz=RATES_HZ) -> dict | None:
    """A note's vibrato from its pitch curve (``align.pitch_track``): in windows of ``WINDOW_S``
    (hop half that; one window on a shorter curve), a + b t + A sin + B cos by least squares at the
    rate of the grid that fits best. -> the windows' median half swing (cents, sqrt(A^2 + B^2)),
    rate (Hz) and residual rms (cents: the track's noise and what one sine misses), the centre
    (cents, the median) and the span read (s). None under ``MIN_SPAN_S`` or 6 frames. (One sine over
    a whole long note left a residual growing with its swing: its rate and swing drift.)"""
    if t.size < 6 or t[-1] - t[0] < MIN_SPAN_S:
        return None
    span = float(t[-1] - t[0])
    if span <= WINDOW_S * 1.25:
        starts = [t[0]]
        width = span + 1e-9
    else:
        k = int((span - WINDOW_S) / (WINDOW_S / 2)) + 1
        starts = list(np.linspace(t[0], t[-1] - WINDOW_S, k + 1))
        width = WINDOW_S
    fits = []
    for a in starts:
        m = (t >= a - 1e-9) & (t <= a + width + 1e-9)
        if m.sum() >= 6:
            fits.append(_fit(t[m], cents[m], rates_hz))
    f = np.array(fits)
    return {
        "swing_cents": float(np.median(f[:, 0])),
        "rate_hz": float(np.median(f[:, 1])),
        "resid_cents": float(np.median(f[:, 2])),
        "centre_cents": float(np.median(cents)),
        "span_s": span,
        "windows": len(fits),
    }


CURVE_HZ = 4000.0  # the harmonics summed (an acoustic recording's band)
CURVE_GRID_C = 2.0
CURVE_RANGE_C = 80.0
CURVE_PAD = 4


def pitch_curve(x, fs, midi: int, tuning: float, t0_s: float, t1_s: float):
    """(t_s, cents re ``midi`` + ``tuning``): per frame (``align.TRACK_N`` windows every
    ``align.TRACK_HOP``) the harmonic sum of the log magnitude (weights 1 / sqrt(k), harmonics below
    ``CURVE_HZ``) on a ``CURVE_GRID_C`` grid within +-``CURVE_RANGE_C``, its peak (parabolic).

    Chosen over two others (docs/VIOLIN_PLAN.md "Vibrato rules"): on synthetic tones and on the
    model's takes all three read the finger's swing (a depth-0.6 take: 18.9 c each, the finger's
    ~20), on Elman they agree within 6 % (the strongest harmonic 24.0 c, this 25.1, YIN 28.4); on
    the CNSM soloist they disagree (6.6 / 7.1 / 12.0 c, note by note r 0.3-0.4): his narrow vibrato
    is at the scale of what the room and the sympathetic strings do to the pitch curve (a
    sympathetic open D beat on D5 as a ~22 Hz, +-8 c ripple; YIN reads such beats as period jitter,
    the strongest harmonic alone follows one harmonic's resonances). The harmonic sum averages
    them."""
    n_win, hop = align.TRACK_N, align.TRACK_HOP
    f0 = 440.0 * 2 ** ((midi - 69 + tuning / 100) / 12)
    i0 = max(int(t0_s * fs) - n_win // 2, 0)
    i1 = min(int(t1_s * fs) + n_win // 2, len(x))
    seg = np.asarray(x[i0:i1], float)
    n = 1 + (len(seg) - n_win) // hop
    if n < 3:
        return np.zeros(0), np.zeros(0)
    idx = np.arange(n_win)[None, :] + hop * np.arange(n)[:, None]
    n_fft = CURVE_PAD * n_win  # zero-padded: linear interpolation between bins scalloped G3
    mag = np.log(np.abs(np.fft.rfft(seg[idx] * np.hanning(n_win), n_fft, axis=1)) + 1e-9)
    df = fs / n_fft
    grid = np.arange(-CURVE_RANGE_C, CURVE_RANGE_C + 1e-9, CURVE_GRID_C)
    sal = np.zeros((n, grid.size))
    for k in range(1, 40):
        if k * f0 * 2 ** (CURVE_RANGE_C / 1200) >= min(CURVE_HZ, fs / 2 - 2 * df):
            break
        j = k * f0 * 2 ** (grid / 1200) / df
        j0 = np.floor(j).astype(int)
        a = j - j0
        sal += ((1 - a) * mag[:, j0] + a * mag[:, j0 + 1]) / np.sqrt(k)
    jj = np.clip(np.argmax(sal, axis=1), 1, grid.size - 2)
    r = np.arange(n)
    a, b, c = sal[r, jj - 1], sal[r, jj], sal[r, jj + 1]
    den = a - 2 * b + c
    off = 0.5 * (a - c) / np.where(np.abs(den) > 1e-12, den, 1e-12)
    cents = grid[jj] + CURVE_GRID_C * np.clip(off, -0.5, 0.5)
    t = (i0 + n_win / 2 + hop * r) / fs
    keep = (t >= t0_s) & (t <= t1_s)
    return t[keep], cents[keep]


def swing_of(x, fs, midi: int, tuning: float, t0_s: float, t1_s: float) -> dict | None:
    """``note_swing`` over a note's middle in a recording (times in the recording's seconds), on
    its ``pitch_curve``."""
    a, b = t0_s + SKIP_START_S, t1_s - SKIP_END_S
    if b - a < MIN_SPAN_S:
        return None
    t, c = pitch_curve(x, fs, midi, tuning, a, b)
    return note_swing(t, c)


# The note tracker (``track_notes``): a 2048-sample window (46 ms at 44.1 kHz; the aligner's 4096
# blurs notes of 8 a second) every 256; a frame is voiced above GATE_DB re the take's 95th
# percentile level and SIM_MIN of comb similarity; a note is a run of one best semitone (a 5-frame
# median) of at least MIN_NOTE_S, split where its level dips SPLIT_DB under both sides (a bow
# change on a repeated note; the CNSM soloist's vibrato swings the level 5-10 dB, so shallower dips
# are left whole) at least SPLIT_EDGE_S from its ends. The tuning: a first pass at A440, then the
# notes' median pitches (each note of 0.3 s or more, by length; the circular mean of frames read a
# take at +20 c as +36, and the +-45 c search gave a G#5 to G5). (provisional: chosen on the
# excerpts' pitch tracks, docs/VIOLIN_PLAN.md "Vibrato rules")
TRACK_FFT = 2048
TRACK_HOP = 256
GATE_DB = -32.0
SIM_MIN = 0.35
MIN_NOTE_S = 0.06
SPLIT_DB = 9.0
SPLIT_EDGE_S = 0.1
GRID = np.arange(55, 97)  # G3..C7


def track_notes(x: np.ndarray, fs: float, tuning: float | None = None) -> tuple[list, float]:
    """A solo recording's notes -> ([{t0, t1, midi, level_db}], tuning cents re A440)."""
    if tuning is None:
        notes, _ = track_notes(x, fs, 0.0)
        c, w = [], []
        for n in notes:
            if n["t1"] - n["t0"] >= 0.3:
                t, cc = align.pitch_track(x, fs, n["midi"], 0.0, n["t0"] + 0.05, n["t1"] - 0.05)
                if t.size:
                    c.append(float(np.median(cc)))
                    w.append(n["t1"] - n["t0"])
        if not c:
            return notes, 0.0
        o = np.argsort(c)
        cw = np.cumsum(np.array(w)[o])
        tuning = float(np.array(c)[o][np.searchsorted(cw, 0.5 * cw[-1])])
        if abs(tuning) < 5.0:
            return notes, tuning
    sp = align.spectrogram(x, fs, TRACK_FFT, TRACK_HOP)
    frames = np.arange(sp.t_s.size)
    sim = align.similarity(sp, GRID, tuning, frames)
    s = np.stack([sim[m] for m in GRID], axis=1)
    best = GRID[np.argmax(s, axis=1)]
    score = np.max(s, axis=1)
    ref = np.percentile(sp.level_db, 95)
    voiced = (sp.level_db > ref + GATE_DB) & (score > SIM_MIN)
    lab = np.where(voiced, best, 0)
    k = 2
    pad = np.concatenate([np.full(k, lab[0]), lab, np.full(k, lab[-1])])
    lab = np.array([int(np.median(pad[i : i + 2 * k + 1])) for i in range(lab.size)])
    dt = sp.t_s[1] - sp.t_s[0]
    runs, i = [], 0
    while i < lab.size:
        j = i
        while j + 1 < lab.size and lab[j + 1] == lab[i]:
            j += 1
        if lab[i] > 0 and (j - i + 1) * dt >= MIN_NOTE_S:
            runs.append((i, j, int(lab[i])))
        i = j + 1
    lev = np.convolve(sp.level_db, np.ones(5) / 5, "same")
    edge = int(round(SPLIT_EDGE_S / dt))
    w = int(round(0.15 / dt))
    notes = []
    for i, j, m in runs:
        cuts = [i]
        for q in range(i + edge, j - edge):
            lo = lev[q]
            if lo != lev[max(q - 2, i) : q + 3].min():
                continue
            left = lev[max(q - w, i) : q].max()
            right = lev[q + 1 : min(q + w, j) + 1].max()
            if left - lo >= SPLIT_DB and right - lo >= SPLIT_DB and q - cuts[-1] > edge:
                cuts.append(q)
        cuts.append(j + 1)
        for a, b in zip(cuts[:-1], cuts[1:], strict=True):
            notes.append(
                {
                    "t0": float(sp.t_s[a] - dt / 2),
                    "t1": float(sp.t_s[b - 1] + dt / 2),
                    "midi": m,
                    "level_db": float(np.median(sp.level_db[a:b]) - ref),
                }
            )
    return notes, float(tuning)


def denoise(x: np.ndarray, fs: float, over: float = 2.0, quiet: float = 10.0) -> np.ndarray:
    """``x`` less its stationary background: each STFT bin's magnitude less ``over`` x its median
    over the ``quiet`` % quietest frames (floored at a tenth of the bin's own), the phase kept. The
    CNSM motion-capture recordings carry the cameras' 120 Hz harmonic series (12 OptiTrack cameras
    at 120 Hz) at ~-25 dB re a pp note; under one, the lines at 1560, 3120, 3960 Hz voted for G5
    over the G#5 that sounded."""
    from scipy import signal

    f, t, z = signal.stft(x, fs, nperseg=4096, noverlap=3072)
    mag = np.abs(z)
    level = mag.sum(axis=0)
    q = level <= np.percentile(level, quiet)
    bg = np.median(mag[:, q], axis=1, keepdims=True)
    clean = np.maximum(mag - over * bg, 0.1 * mag)
    _, y = signal.istft(z * clean / np.maximum(mag, 1e-30), fs, nperseg=4096, noverlap=3072)
    return y[: x.size]


OPEN_MIDI = (55, 62, 69, 76)  # G3 D4 A4 E5
PHRASE_GAP_S = 0.25  # a silence this long ends a phrase (provisional: model knowledge)
FAST_WINDOW_S = 1.0  # the local note rate: onsets within +-this / 2


def note_features(notes: list, gaps: list | None = None) -> list[dict]:
    """Each note's features from the notes alone (``notes``: dicts with t0, t1, midi and
    optionally level_db, string, open): length, register, the gap before and after, the local note
    rate (onsets a second over ``FAST_WINDOW_S``), the neighbours' lengths, its place in the phrase
    (phrases end at a silence of ``PHRASE_GAP_S``, or at ``gaps``' times), whether it is the
    phrase's highest note, its last, and its level re the phrase's loudest."""
    out = []
    on = np.array([n["t0"] for n in notes])
    # phrases
    ph, start = [], 0
    for k in range(1, len(notes) + 1):
        if k == len(notes) or notes[k]["t0"] - notes[k - 1]["t1"] >= PHRASE_GAP_S:
            ph.append((start, k))
            start = k
    if gaps:
        cut = sorted(set(int(np.searchsorted(on, g)) for g in gaps) | {0, len(notes)})
        ph = list(zip(cut[:-1], cut[1:], strict=True))
    for a, b in ph:
        top = max(notes[k]["midi"] for k in range(a, b))
        loud = max(notes[k].get("level_db", 0.0) for k in range(a, b))
        span = notes[b - 1]["t1"] - notes[a]["t0"]
        for k in range(a, b):
            n = notes[k]
            length = n["t1"] - n["t0"]
            near = np.sum(np.abs(on - (n["t0"] + 0.5 * length)) <= FAST_WINDOW_S / 2)
            prev_len = notes[k - 1]["t1"] - notes[k - 1]["t0"] if k > 0 else None
            next_len = notes[k + 1]["t1"] - notes[k + 1]["t0"] if k + 1 < len(notes) else None
            out.append(
                {
                    **n,
                    "length_s": length,
                    "gap_before_s": n["t0"] - notes[k - 1]["t1"] if k > 0 else None,
                    "gap_after_s": notes[k + 1]["t0"] - n["t1"] if k + 1 < len(notes) else None,
                    "note_rate_hz": float(near / FAST_WINDOW_S),
                    "prev_len_s": prev_len,
                    "next_len_s": next_len,
                    "phrase_pos": (n["t0"] + 0.5 * length - notes[a]["t0"]) / max(span, 1e-9),
                    "phrase_peak": n["midi"] == top,
                    "phrase_last": k == b - 1,
                    "level_re_phrase_db": n.get("level_db", 0.0) - loud,
                    "open_pitch": n["midi"] in OPEN_MIDI,
                }
            )
    return out


# ---- the forward model: what the measure reads of a note's vibrato -------------------------------


def hand_envelope(t: np.ndarray, length_s: float, arrive_s: float) -> np.ndarray:
    """The hand's depth (0..1) over a note's time ``t`` (s from its onset), as
    ``player.perform(vibrato_notes=)`` shapes it: 0 until the hand lands at ``arrive_s``, grown in
    as 1 - (1 - VIBRATO_ARRIVE) exp(-t / VIBRATO_GROW_S), narrowed linearly to VIBRATO_END over the
    note's last VIBRATO_END_S (notes longer than twice that from the arrival)."""
    from varimu.violin import player

    tau = np.maximum(t - arrive_s, 0.0)
    a = np.where(
        t >= arrive_s, 1.0 - (1.0 - player.VIBRATO_ARRIVE) * np.exp(-tau / player.VIBRATO_GROW_S), 0
    )
    if length_s - arrive_s > 2 * player.VIBRATO_END_S:
        j0 = length_s - player.VIBRATO_END_S
        k = np.clip((t - j0) / player.VIBRATO_END_S, 0.0, 1.0)
        a = a * (1.0 - (1.0 - player.VIBRATO_END) * k)
    return a


def reading_gain(length_s: float, arrive_s: float = 0.0, rate_hz: float = 6.6) -> float | None:
    """What ``note_swing`` reads of a unit target swing on a note of ``length_s`` whose hand lands
    at ``arrive_s`` (its middle, ``SKIP_START_S`` .. -``SKIP_END_S``, at the pitch track's frame
    rate), the mean over four phases; None where the note is too short to read."""
    hop = align.TRACK_HOP / 44100.0
    t = np.arange(SKIP_START_S, length_s - SKIP_END_S, hop)
    if t.size < 6 or t[-1] - t[0] < MIN_SPAN_S:
        return None
    env = hand_envelope(t, length_s, arrive_s)
    vals = []
    for ph in (0.0, 0.5 * np.pi, np.pi, 1.5 * np.pi):
        s = note_swing(t, env * np.sin(2 * np.pi * rate_hz * t + ph))
        vals.append(s["swing_cents"])
    return float(np.mean(vals))


# ---- the rule ------------------------------------------------------------------------------------


@dataclass
class VibratoStyle:
    """A player's vibrato as rules. Each stopped note's target half swing (cents, at full depth,
    before the hand's arrival and end shapes it) is ``depth`` x ``level_c``
    x exp(``dyn`` (velocity - ``VEL_REF``)) (wider at louder dynamics)
    x 10^(``phrase_end_db`` / 20) on a phrase's last note
    x 1 / (1 + (note rate / ``fast_half_hz``)^2) (fitted off on both players: the hand's growth
    explains their short notes),
    and 0 in passagework (a note shorter than ``fast_none_s`` at ``fast_none_hz`` notes a second or
    more); its rate ``rate_hz``. Fitted per player (``scripts/violin_vibrato_rules.py fit`` ->
    ``config/violin/vibrato_rules.json``); ``depth`` the style's intensity relative to that player
    (docs/VIOLIN_PLAN.md "Vibrato rules")."""

    level_c: float
    rate_hz: float
    dyn: float = 0.0
    phrase_end_db: float = 0.0
    fast_half_hz: float = 99.0
    depth: float = 1.0
    name: str = ""
    # passagework (provisional: model knowledge, string pedagogy; neither reference's notes under
    # 0.24 s can be read: the shortest read, 0.25-0.35 s, are vibrated by both players)
    fast_none_hz: float = 6.0
    fast_none_s: float = 0.2


VEL_REF = 0.4  # the dynamic the level is quoted at (between p 0.3 and f 0.7)


def target_swing(style: VibratoStyle, f: dict) -> float:
    """A note's target half swing (cents) from its features (``note_features``)."""
    if f["note_rate_hz"] >= style.fast_none_hz and f["length_s"] < style.fast_none_s:
        return 0.0
    fast = 1.0  # 99 and up: off (as fitted on both players)
    if style.fast_half_hz < 99:
        fast = 1.0 / (1.0 + (f["note_rate_hz"] / style.fast_half_hz) ** 2)
    end = 10 ** (style.phrase_end_db / 20) if f.get("phrase_last") else 1.0
    dyn = float(np.exp(style.dyn * (f.get("velocity", VEL_REF) - VEL_REF)))
    return style.depth * style.level_c * fast * end * dyn


def schedule_features(sch, phrase_starts_s=None) -> list[dict]:
    """``note_features`` of a ``score.Schedule``'s notes, each with its score velocity (the
    schedule's note-on velocity) and time; ``phrase_starts_s``: phrase boundaries (else
    silences)."""
    vel = {}
    for e in sch.events:
        if e.on and round(e.t_s, 6) not in vel:
            vel[round(e.t_s, 6)] = e.vel
    notes = [
        {
            "t0": a,
            "t1": b,
            "midi": m,
            "bar": bar,
            "beat": beat,
            "velocity": vel.get(round(a, 6), 0.5),
        }
        for a, b, m, bar, beat, _st, _f in sch.notes
    ]
    return note_features(notes, gaps=phrase_starts_s)


def plan(features: list[dict], style: VibratoStyle) -> list[tuple]:
    """Every note's (onset_s, rate_hz, half swing cents, rise_s 0, end_s) by the rules: the input
    of ``player.perform(vibrato_notes=)``, whose hand shapes it (and leaves open strings still)."""
    return [(f["t0"], style.rate_hz, target_swing(style, f), 0.0, f["t1"]) for f in features]


# A note at an open string's pitch is played stopped on the string below (so it can vibrate) when
# it is held OPEN_STOP_S or longer, or when it shares a slur with the note before it and that note
# lies on the string below (first position: no crossing to an open string inside a slur, a fourth
# finger instead). A violinist's habit (provisional: model knowledge); on Elman's recording (bars
# 3-21) it gives his choices: his bar 10 E5 (1.8 s), his bar 20-21 D4s (2.2-3.1 s), bar 17's D4
# (slurred from C#4 on the G string) and his E5s slurred from D5 / D#5 vibrate, his arpeggios' A4s
# (after D5 on the A string) don't; two short E5s he stops (bar 7 after F#5, bar 9 at a new bow)
# the rule leaves open.
OPEN_STOP_S = 0.8
OPEN_MIDI_LOWER = {62: ("G", 55), 69: ("D", 62), 76: ("A", 69)}  # D4, A4, E5: the string below


def stopped_open_notes(notes, min_s: float = OPEN_STOP_S, marked=()) -> list[tuple]:
    """String marks (t0, t1, "sul_X") for a schedule's notes at an open string's pitch that a
    violinist stops (``notes``: (t0, t1, midi[, bar, beat, stroke, flags]); see ``OPEN_STOP_S``),
    unless the score marks a string there (``marked``: the schedule's articulations)."""
    have = {round(a, 6) for a, _b, k in marked if k.startswith("sul_")}
    out = []
    for i, (a, b, m, *rest) in enumerate(notes):
        if m not in OPEN_MIDI_LOWER or round(a, 6) in have:
            continue
        name, low = OPEN_MIDI_LOWER[m]
        slurred = False
        if i > 0 and len(rest) >= 3 and len(notes[i - 1]) >= 6:
            pm, pst = notes[i - 1][2], notes[i - 1][5]
            slurred = pst == rest[2] and low < pm < m
        if b - a >= min_s or slurred:
            out.append((a, b, f"sul_{name}"))
    return out


RULES_FILE = "config/violin/vibrato_rules.json"


def style(name: str = "elman_1919", depth: float | None = None) -> VibratoStyle:
    """A fitted style from ``config/violin/vibrato_rules.json`` at ``depth`` (default: the file's
    ``default_depth``, the intensity the user chose: 0.69 of Elman's swing)."""
    import json
    from pathlib import Path

    d = json.loads((Path(__file__).resolve().parents[2] / RULES_FILE).read_bytes())
    st = d["styles"][name]
    keys = VibratoStyle.__dataclass_fields__
    out = VibratoStyle(**{k: v for k, v in st.items() if k in keys})
    out.depth = d["default_depth"].get(name, 1.0) if depth is None else depth
    return out
