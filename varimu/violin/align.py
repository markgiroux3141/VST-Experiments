"""A recording's own timing, aligned note by note to a score (docs/VIOLIN_PLAN.md "Elman's
timing").

The violin's pitch salience per frame (a harmonic sum on a log-magnitude STFT, each note's
pitch taken at its best within +-``VIB_CENTS`` for the vibrato), each score note's salience over
the frame's best of every semitone, and a left-to-right Viterbi through the notes in order
(each note at least ``MIN_FRAMES`` long): -> each note's onset in the recording. A note repeated
at the same pitch (a new bow on the same note) is split at the deepest level dip inside the pair's
span. The recording's speed is corrected from its tuning (``tuning_cents``: a 78's transfer at the
wrong speed moves pitch and time together).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

N_FFT = 4096
HOP = 256
HARMONICS = (1, 2, 3, 4)
# an acoustic recording's band: harmonics above it aren't counted (provisional: model knowledge,
# acoustic recording of ~1910-1925 ~ 100 Hz - 4 kHz; above it a high note keeps only its
# fundamental and the frame's best goes to a sub-octave)
BAND_HZ = 4000.0
# a note's emission: its comb's similarity under the frame's best pitch's, per SIM_SCALE
# (``align``); the entry and exit states (before the first note, after the last) score EMPTY a frame
FMIN_HZ = 150.0
COMB_CENTS = 30.0  # a comb tooth's width
SIM_SCALE = 0.05
EMPTY = -1.5
SNAP_S = 0.05  # a repeated note's split: the deepest level dip this near the score's proportion
VIB_CENTS = 45.0  # a note's salience: its best within this of nominal (Elman's vibrato is wide)
MIN_FRAMES = 6  # ~35 ms at 44.1 kHz / 256: no note shorter
GRID = np.arange(52, 97)  # E3..C7, the candidates a frame's best is taken over
# the octave test (``similarity``): a bowed note's 3rd harmonic is within ~10-15 dB of its 2nd;
# a candidate whose 3rd sits more than ODD_GAP (log-magnitude units, ~8.7 dB each) under its 2nd
# is its upper octave sounding (with, under it, the accompaniment's bare fundamental: Elman's bar
# 4 D6 over the piano's D5 read as D5), and loses ODD_W of similarity per unit past the gap.
# Only where the 3rd harmonic is well inside the band (ODD_MAX_HZ): nearer the band's edge the
# horn's roll-off, not the note, sets it. (provisional: model knowledge, violin spectra; checked
# on the recording's bars 4-5, docs/VIOLIN_PLAN.md "Elman's timing")
ODD_GAP = 2.0
ODD_W = 0.05
ODD_MAX_HZ = 2500.0


@dataclass
class Spectrogram:
    t_s: np.ndarray
    freqs: np.ndarray
    logmag: np.ndarray  # frames x bins
    level_db: np.ndarray


def spectrogram(x: np.ndarray, fs: float, n_fft: int = N_FFT, hop: int = HOP) -> Spectrogram:
    """Log-magnitude STFT (``n_fft`` Hann windows every ``hop`` samples) and each frame's level."""
    win = np.hanning(n_fft)
    n = 1 + (len(x) - n_fft) // hop
    idx = np.arange(n_fft)[None, :] + hop * np.arange(n)[:, None]
    frames = x[idx] * win
    mag = np.abs(np.fft.rfft(frames, axis=1))
    ref = np.percentile(mag.max(axis=1), 95)
    logmag = np.log1p(mag / ref * 1000.0)
    level = 10 * np.log10(np.mean(frames**2, axis=1) + 1e-20)
    t = (np.arange(n) * hop + n_fft / 2) / fs
    return Spectrogram(t, np.fft.rfftfreq(n_fft, 1 / fs), logmag, level)


def salience(sp: Spectrogram, midi: float, tuning_cents: float, vib_cents: float = VIB_CENTS):
    """Each frame's harmonic-sum salience at ``midi`` (+ tuning), its best over the vibrato's
    span."""
    best = None
    for c in np.arange(-vib_cents, vib_cents + 1e-9, 10.0):
        f0 = 440.0 * 2 ** ((midi - 69 + (tuning_cents + c) / 100) / 12)
        v = sum(
            _interp_rows(sp, k * f0) / np.sqrt(k)
            for k in HARMONICS
            if k * f0 < min(BAND_HZ, sp.freqs[-1]) or k == 1
        )
        best = v if best is None else np.maximum(best, v)
    return best


def _interp_rows(sp: Spectrogram, f: float) -> np.ndarray:
    j = f / (sp.freqs[1] - sp.freqs[0])
    j0 = int(np.floor(j))
    a = j - j0
    return (1 - a) * sp.logmag[:, j0] + a * sp.logmag[:, j0 + 1]


def tuning_cents(sp: Spectrogram, frames=None, midis=None) -> float:
    """The recording's tuning re A440: the circular mean of each frame's best pitch's cents
    offset (5 c steps), over frames loud enough to hold the violin. The mean is only known modulo
    a semitone; with ``midis`` (the score's notes) the semitone is the one whose pitches hold the
    most salience (an offset near +-50 c otherwise reads a semitone off)."""
    s = slice(None) if frames is None else frames
    loud = sp.level_db[s] > np.percentile(sp.level_db[s], 40)
    cents = np.arange(-50, 50, 5.0)
    sal = np.stack(
        [np.max([salience(sp, m, c, vib_cents=0.0)[s] for m in GRID], axis=0) for c in cents]
    )  # cents x frames
    best = cents[np.argmax(sal, axis=0)][loud]
    angles = np.exp(2j * np.pi * best / 100.0)
    t = float(np.angle(angles.mean()) * 100 / (2 * np.pi))
    if midis is None:
        return t
    pcs = sorted(set(midis))

    def held(c: float) -> float:
        v = np.max([salience(sp, m, c)[s] for m in pcs], axis=0)
        return float(v[loud].mean())

    return max((t - 100.0, t, t + 100.0), key=held)


def similarity(sp: Spectrogram, midis, tuning: float, frames: np.ndarray) -> dict:
    """Each frame's cosine similarity with a harmonic comb per pitch (bumps of ``COMB_CENTS`` at
    k f0, k up to ``BAND_HZ``, weights 1 / sqrt(k)), its best over the vibrato's span (+-
    ``VIB_CENTS``), on the log magnitude above its frame's median: a note an octave below what
    sounds puts comb teeth where nothing is, an octave above leaves the odd harmonics unexplained.
    -> {midi: similarity per frame}."""
    df = sp.freqs[1] - sp.freqs[0]
    band = (sp.freqs >= FMIN_HZ) & (sp.freqs <= BAND_HZ)
    f = sp.freqs[band]
    x = sp.logmag[np.ix_(frames, np.flatnonzero(band))]
    x = np.maximum(x - np.median(x, axis=1, keepdims=True), 0.0)
    raw = x.copy()  # above the median, unnormalized: the octave test's levels
    x /= np.linalg.norm(x, axis=1, keepdims=True) + 1e-12
    out = {}
    cents = np.arange(-VIB_CENTS, VIB_CENTS + 1e-9, 10.0)
    for m in midis:
        cols = []
        for c in cents:
            f0 = 440.0 * 2 ** ((m - 69 + (tuning + c) / 100) / 12)
            t = np.zeros_like(f)
            k = 1
            while k * f0 <= BAND_HZ or k == 1:
                fk = k * f0
                w = max(fk * (2 ** (COMB_CENTS / 1200) - 1), 1.5 * df)
                t += np.exp(-0.5 * ((f - fk) / w) ** 2) / np.sqrt(k)
                k += 1
            cols.append(t / (np.linalg.norm(t) + 1e-12))
        out[m] = np.max(x @ np.stack(cols, axis=1), axis=1)
        f0 = 440.0 * 2 ** ((m - 69 + tuning / 100) / 12)
        if 3 * f0 <= ODD_MAX_HZ and 2 * f0 >= FMIN_HZ:
            gap = _level(raw, f, 2 * f0, df) - _level(raw, f, 3 * f0, df)
            out[m] = out[m] - ODD_W * np.maximum(gap - ODD_GAP, 0.0)
    return out


def _level(raw: np.ndarray, f: np.ndarray, fk: float, df: float) -> np.ndarray:
    """Each frame's highest level within +-VIB_CENTS of ``fk`` (its vibrato's reach)."""
    lo, hi = fk * 2 ** (-VIB_CENTS / 1200), fk * 2 ** (VIB_CENTS / 1200)
    m = (f >= lo - df) & (f <= hi + df)
    return raw[:, m].max(axis=1)


def align(sp: Spectrogram, midis: list[int], tuning: float, t0_s: float, t1_s: float):
    """Viterbi of ``midis`` (in order) over the frames between ``t0_s`` and ``t1_s``, between
    an entry and an exit state: -> each note's (onset_s, end_s), its emission rows (the note's
    similarity over the best of ``GRID``'s, per ``SIM_SCALE``), the frames' times."""
    f = (sp.t_s >= t0_s) & (sp.t_s <= t1_s)
    fi = np.flatnonzero(f)
    sim = similarity(sp, sorted(set(GRID) | set(midis)), tuning, fi)
    best = np.max([sim[m] for m in GRID], axis=0)
    rows = np.stack([(sim[m] - best) / SIM_SCALE for m in midis])
    empty = np.full((1, fi.size), EMPTY)
    emit = np.concatenate([empty, rows, empty])
    n_notes, n_fr = emit.shape
    # states: (note, frames into it up to MIN_FRAMES)
    neg = -1e18
    dur = MIN_FRAMES
    score = np.full((n_notes, dur), neg)
    score[0, 0] = emit[0, 0]
    back = np.zeros((n_fr, n_notes, dur, 2), dtype=np.int32)
    for t in range(1, n_fr):
        new = np.full_like(score, neg)
        # within a note's first MIN_FRAMES: advance the counter
        new[:, 1:] = score[:, :-1]
        back[t, :, 1:, 0] = np.arange(n_notes)[:, None]
        back[t, :, 1:, 1] = np.arange(dur - 1)[None, :]
        # past MIN_FRAMES: stay
        stay = score[:, dur - 1]
        cand_stay = np.maximum(new[:, dur - 1], stay)
        use_stay = stay > new[:, dur - 1]
        new[:, dur - 1] = cand_stay
        back[t, use_stay, dur - 1, 0] = np.flatnonzero(use_stay)
        back[t, use_stay, dur - 1, 1] = dur - 1
        # a new note from the previous one's settled state
        enter = np.full(n_notes, neg)
        enter[1:] = stay[:-1]
        new[:, 0] = enter
        back[t, 1:, 0, 0] = np.arange(n_notes - 1)
        back[t, 1:, 0, 1] = dur - 1
        new += emit[:, t][:, None]
        score = new
    # end in the last note, settled
    state = (n_notes - 1, dur - 1)
    path = np.zeros(n_fr, dtype=np.int32)
    for t in range(n_fr - 1, -1, -1):
        path[t] = state[0]
        if t > 0:
            state = tuple(back[t, state[0], state[1]])
    times = sp.t_s[fi]
    on = [float(times[np.flatnonzero(path == k)[0]]) for k in range(1, n_notes)]
    return list(zip(on[:-1], on[1:], strict=True)), emit[1:-1], times


# VN5b: a semi-Markov alignment, each note's length under a soft prior (``align_durations``)
DUR_SD = 0.6  # the prior's sd in log length (provisional: the soloist's phrase-level rubato ~0.7)
DUR_W = 4.0  # the prior's weight, in the emission rows' units (provisional: breaks ties only)
DUR_MAX = 4.0  # each note's lengths searched up to exp(DUR_MAX x DUR_SD) x its expected


def align_durations(
    sp: Spectrogram,
    midis: list[int],
    beats: list[float],
    tuning: float,
    t0_s: float,
    t1_s: float,
    beat_s: float | None = None,
):
    """``align`` with each note's length under a log-normal prior about its value at the take's
    mean tempo (``beat_s``; default: the span between t0 and t1 over the score's beats): a note
    whose own evidence is weak (a run of low sixteenths) keeps a length near its value instead of
    being squeezed to ``MIN_FRAMES`` beside a neighbour that takes the time. Leading and trailing
    frames are free (entry / exit, ``EMPTY`` per frame). -> as ``align``."""
    f = (sp.t_s >= t0_s) & (sp.t_s <= t1_s)
    fi = np.flatnonzero(f)
    sim = similarity(sp, sorted(set(GRID) | set(midis)), tuning, fi)
    best = np.max([sim[m] for m in GRID], axis=0)
    rows = np.stack([(sim[m] - best) / SIM_SCALE for m in midis])
    n, nf = rows.shape
    hop_s = float(np.median(np.diff(sp.t_s)))
    if beat_s is None:
        beat_s = (t1_s - t0_s) / float(np.sum(beats))
    exp_f = np.maximum(np.array(beats) * beat_s / hop_s, MIN_FRAMES)
    cum = np.concatenate([np.zeros((n, 1)), np.cumsum(rows, axis=1)], axis=1)  # n x nf+1
    cum_e = np.concatenate([[0.0], np.cumsum(np.full(nf, EMPTY))])
    neg = -1e18
    # end[j, t]: the best score with note j ending at frame t (exclusive); back: its length
    end = np.full((n, nf + 1), neg)
    back = np.zeros((n, nf + 1), dtype=np.int32)
    tt = np.arange(nf + 1)
    for j in range(n):
        dmax = min(int(np.ceil(exp_f[j] * np.exp(DUR_MAX * DUR_SD))), nf)
        prev = cum_e if j == 0 else end[j - 1]
        for dur in range(MIN_FRAMES, dmax + 1):
            prior = -DUR_W * 0.5 * (np.log(dur / exp_f[j]) / DUR_SD) ** 2
            s = tt[dur:] - dur
            sc = prev[s] + cum[j, dur:] - cum[j, s] + prior
            better = sc > end[j, dur:]
            end[j, dur:][better] = sc[better]
            back[j, dur:][better] = dur
    total = end[n - 1] + (cum_e[nf] - cum_e)
    t_end = int(np.argmax(total))
    t, ons = t_end, []
    for j in range(n - 1, -1, -1):
        t = t - int(back[j, t])
        ons.append(t)
    ons = ons[::-1]
    times = sp.t_s[fi]
    on_s = [float(times[min(i, nf - 1)]) for i in ons]
    end_s = float(times[min(t_end, nf - 1)])
    return list(zip(on_s, on_s[1:] + [end_s], strict=True)), rows, times


def split_repeats(sp: Spectrogram, spans: list, midis: list[int], beats: list[float]) -> list:
    """Two neighbouring notes at the same pitch: the boundary at the score's proportion of the
    pair's span (``beats``), snapped to the level's deepest dip within ``SNAP_S`` (a vibrato's level
    swings hide a bow change: the split is approximate)."""
    out = [list(s) for s in spans]
    for k in range(len(midis) - 1):
        if midis[k] != midis[k + 1]:
            continue
        a, b = out[k][0], out[k + 1][1]
        mid = a + (b - a) * beats[k] / (beats[k] + beats[k + 1])
        lo, hi = mid - SNAP_S, mid + SNAP_S
        f = np.flatnonzero((sp.t_s >= lo) & (sp.t_s <= hi))
        if f.size:
            t = float(sp.t_s[f[np.argmin(sp.level_db[f])]])
            out[k][1] = t
            out[k + 1][0] = t
    return [tuple(s) for s in out]


# A note's pitch curve and vibrato (docs/VIOLIN_PLAN.md "Elman's vibrato"): the note's strongest
# harmonic inside the band, tracked per TRACK_HOP in TRACK_N windows (parabolic peaks on the log
# magnitude), its cents re the note's nominal pitch.
TRACK_N = 2048
TRACK_HOP = 128


def pitch_track(x: np.ndarray, fs: float, midi: int, tuning: float, t0_s: float, t1_s: float):
    """(t_s, cents re ``midi`` + ``tuning``) over [t0_s, t1_s]: each frame's peak within +-80 c of
    the note's harmonic with the most energy below ``BAND_HZ``."""
    f0 = 440.0 * 2 ** ((midi - 69 + tuning / 100) / 12)
    i0 = max(int(t0_s * fs) - TRACK_N // 2, 0)
    i1 = min(int(t1_s * fs) + TRACK_N // 2, len(x))
    seg = x[i0:i1]
    n = 1 + (len(seg) - TRACK_N) // TRACK_HOP
    if n < 3:
        return np.zeros(0), np.zeros(0)
    idx = np.arange(TRACK_N)[None, :] + TRACK_HOP * np.arange(n)[:, None]
    mag = np.abs(np.fft.rfft(seg[idx] * np.hanning(TRACK_N), axis=1))
    df = fs / TRACK_N
    ks = [k for k in range(1, 9) if k * f0 * 2 ** (80 / 1200) < BAND_HZ] or [1]
    energy = [mag[:, int(round(k * f0 / df))].sum() for k in ks]
    k = ks[int(np.argmax(energy))]
    lo = int(np.floor(k * f0 * 2 ** (-80 / 1200) / df))
    hi = int(np.ceil(k * f0 * 2 ** (80 / 1200) / df))
    band = np.log(mag[:, lo : hi + 1] + 1e-12)
    j = np.argmax(band, axis=1)
    j = np.clip(j, 1, band.shape[1] - 2)
    r = np.arange(n)
    a, b, c = band[r, j - 1], band[r, j], band[r, j + 1]
    off = 0.5 * (a - c) / np.where(np.abs(a - 2 * b + c) > 1e-12, a - 2 * b + c, 1e-12)
    f = (lo + j + np.clip(off, -0.5, 0.5)) * df / k
    t = (i0 + TRACK_N / 2 + TRACK_HOP * r) / fs
    keep = (t >= t0_s) & (t <= t1_s)
    return t[keep], 1200 * np.log2(f[keep] / f0)


def vibrato(t: np.ndarray, cents: np.ndarray) -> dict | None:
    """A pitch curve's vibrato: rate (Hz, from the mean period between maxima), extent (cents,
    half the median peak-to-trough swing), centre (median cents) and onset (s from the curve's
    start to the first swing of half the median extent). None under 2.5 cycles."""
    if t.size < 8:
        return None
    dt = t[1] - t[0]
    w = max(int(round(0.04 / dt)), 1)  # a 40 ms trend: the slides and the note's drift out
    trend = np.convolve(cents, np.ones(4 * w) / (4 * w), "same")
    y = cents - trend
    s = np.sign(np.diff(y))
    ext = np.flatnonzero(s[1:] != s[:-1]) + 1  # local maxima and minima
    # keep alternating extrema at least 50 ms apart (a 10 Hz ceiling)
    keep = []
    for i in ext:
        if keep and (t[i] - t[keep[-1]] < 0.05 or np.sign(y[i]) == np.sign(y[keep[-1]])):
            if abs(y[i]) > abs(y[keep[-1]]) and np.sign(y[i]) == np.sign(y[keep[-1]]):
                keep[-1] = i
            continue
        keep.append(i)
    if len(keep) < 6:
        return None
    swings = np.abs(np.diff(y[keep]))
    maxima = [i for i in keep if y[i] > 0]
    rate = (len(maxima) - 1) / (t[maxima[-1]] - t[maxima[0]]) if len(maxima) > 2 else None
    half = 0.5 * float(np.median(swings))
    first = next((k for k, sw in enumerate(swings) if 0.5 * sw >= 0.5 * half), 0)
    return {
        "rate_hz": None if rate is None else float(rate),
        "extent_cents": half,
        "centre_cents": float(np.median(cents)),
        "onset_s": float(t[keep[first]] - t[0]),
    }


def glide_track(x, fs, midi_a: int, midi_b: int, tuning: float, t0_s: float, t1_s: float):
    """(t_s, pitch in semitones re ``midi_a``) across a note change: each frame's best of the
    band-limited harmonic sum (``salience`` without its vibrato span) on a 10 c grid from 80 c
    beyond the lower note to 80 c beyond the higher, in ``TRACK_N`` windows (a slide's
    fundamental alone is weak beside the notes either side of it on an acoustic recording)."""
    i0 = max(int(t0_s * fs) - TRACK_N // 2, 0)
    i1 = min(int(t1_s * fs) + TRACK_N // 2, len(x))
    seg = x[i0:i1]
    n = 1 + (len(seg) - TRACK_N) // TRACK_HOP
    idx = np.arange(TRACK_N)[None, :] + TRACK_HOP * np.arange(n)[:, None]
    frames = seg[idx] * np.hanning(TRACK_N)
    mag = np.abs(np.fft.rfft(frames, axis=1))
    ref = np.percentile(mag.max(axis=1), 95) + 1e-12
    sp = Spectrogram(
        (i0 + TRACK_N / 2 + TRACK_HOP * np.arange(n)) / fs,
        np.fft.rfftfreq(TRACK_N, 1 / fs),
        np.log1p(mag / ref * 1000.0),
        np.zeros(n),
    )
    lo_m, hi_m = min(midi_a, midi_b), max(midi_a, midi_b)
    grid = np.arange(lo_m - 0.8, hi_m + 0.8 + 1e-9, 0.1)
    sal = np.stack([salience(sp, m, tuning, vib_cents=0.0) for m in grid], axis=1)
    j = np.clip(np.argmax(sal, axis=1), 1, grid.size - 2)
    r = np.arange(n)
    a, b, c = sal[r, j - 1], sal[r, j], sal[r, j + 1]
    off = 0.5 * (a - c) / np.where(np.abs(a - 2 * b + c) > 1e-12, a - 2 * b + c, 1e-12)
    semis = grid[j] + 0.1 * np.clip(off, -0.5, 0.5) - midi_a
    keep = (sp.t_s >= t0_s) & (sp.t_s <= t1_s)
    return sp.t_s[keep], semis[keep]


def glide_time(t: np.ndarray, semis: np.ndarray, interval: float) -> float | None:
    """The time a note change's pitch takes from 25 % to 75 % of the interval (the last crossing
    of 25 % before the first of 75 %, on a 15 ms median); None if it never crosses both."""
    if t.size < 5:
        return None
    w = max(int(round(0.015 / (t[1] - t[0]))), 1)
    y = np.array([np.median(semis[max(i - w, 0) : i + w + 1]) for i in range(semis.size)])
    u = y / interval  # 0 at the first note, 1 at the second
    above = np.flatnonzero(u >= 0.75)
    if above.size == 0:
        return None
    i75 = int(above[0])
    below = np.flatnonzero(u[:i75] <= 0.25)
    if below.size == 0:
        return None
    return float(t[i75] - t[int(below[-1])])
