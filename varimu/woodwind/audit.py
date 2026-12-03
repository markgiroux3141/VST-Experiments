"""The whole-note audit (2026-12-03; docs/WOODWIND_PLAN.md "A player who listens"): what each note's
body does after its attack, read off the radiated sound, so a recording and a render are judged the
same way. The user's rule: judge whole notes, not attacks (the phrase bench, which scores settle
time and the last 40 %'s median pitch, called a much worse oboe better).

Per frame (``FRAME_S`` Hann windows every ``HOP_S``) the audit reads the note's harmonic series in
the spectrum, independent of any player's ear (the listening player's ear, ``feedback.LipListener``,
is a time-domain autocorrelation; this is the check on it):
- the series' fundamental refined within +-``SEARCH_C`` of the note (the harmonic sum's peak), its
  pitch in cents re the note;
- the energy off the series (``off_harmonic_db``, re on it): a quasi-periodic regime (two
  oscillations that don't lock: the model's "ring modulation") or noise reads high;
- which part of the series is there. An upper regime is periodic at a fraction of the note's period,
  so the harmonics it lacks are *absent*, not just weak: the octave has no odd harmonics of the
  note, the twelfth none outside multiples of 3. A note whose 4th harmonic leads its fundamental
  by 20 dB (the model's D4) still has them; that is what a first-dip pitch tracker (YIN) mistakes
  for an upper regime. ``ABSENT_DB``: a subset under this re the series is absent. Energy halfway
  between the harmonics (``below``): the octave below (period doubling).

Labels: "note" (pitch in cents), "octave", "double" (the double octave), "twelfth", "below", "lost"
(more energy off the series than on it: unpitched, a squeal, a warble). A frame more than ``OFF_C``
off the note is off too.

Per note (``audit_note``), over its body: after ``BODY_AFTER_S`` from the note's start to its end,
each frame's window inside the note, level-gated (frames within ``GATE_DB`` of the note's loudest;
a gap inside the note, under the gate
with sound on both sides, is a dropout and counts as off):
- off_pct: the body's frames off the note; breaks: runs of off frames at least ``MIN_BREAK_S`` long,
  each with its regime (``excursions``); glitches: shorter runs;
- wobble_c: the pitch's spread on the note (std); jitter_c: its fast part (re a ``SLOW_S`` running
  median: vibrato's ~5 Hz is in it, a slow drift isn't); cents_median;
- pulse_db: the level's fast fluctuation on the note (re a ``SLOW_S`` running mean: a beating regime
  pulses -4 to -11 dB at 4-12 Hz);
- off_harmonic_db: its median over the note's frames; range_c: the pitch's 5-95 % range on the note;
- aperiodic_db (``audit`` only, it needs the signal): the body's energy off the harmonics on a fine
  spectrum, the quasi-periodic warble a frame can't resolve;
- odd_db_p5, non3_db_p5: how near the note comes to its octave / twelfth while still on it (the odd
  harmonics' / the non-multiples of 3's share of the series, 5th percentile over its frames).
Anchors (2026-12-03): the Iowa oboe's A#3-E4 read 0 breaks and 1-3 c of wobble on the earlier
YIN-based audit; ``scripts/oboe_audit_check.py`` measures this one on Iowa and URMP.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

FRAME_S = 0.064
HOP_S = 0.01
SEARCH_C = 200.0
SEARCH_STEP_C = 2.0
F_MAX_HZ = 10_000.0
# A subset of the series is absent under this, as the ear hears it (the user's labels, 2026-12-03:
# law6's D4 in low_held_f_reedlaw heard as "completely flips to a higher octave" with its odd
# harmonics 18-28 dB under the series; real low notes: 0.07 % of 11,656 frames under -15). Up to
# LOW_TOP_MIDI (A4) only, where the labels are: above it the real oboe's odd harmonics are weaker
# (URMP's E5 / A5 read 22 false breaks at -15); there the earlier -25, unlabelled.
ABSENT_DB = -15.0
ABSENT_HIGH_DB = -25.0
LOW_TOP_MIDI = 69
# lost: off the series within LOST_DB of on it (the model's warble read +3-4; Iowa's pp frames 1 %
# over -5, its mf / ff none)
LOST_DB = -5.0
BELOW_DB = -15.0
TONAL = 4.0  # x the noise the halves' bands would hold
OFF_C = 150.0
BODY_AFTER_S = 0.06
GATE_DB = 25.0
MIN_BREAK_S = (
    0.05  # Iowa's breathy pp has 20-60 ms noisy moments; the model's breaks last 60-640 ms
)
SLOW_S = 0.15
# A note's faults (``faults``): outside what the real oboe's low notes do on this audit (Iowa pp /
# mf / ff and URMP's four takes, A#3-G4, 2026-12-03: the odd harmonics' share at worst -15.2 dB, the
# non-multiples of 3 -4.5, the pitch's range at most 21 c, 43 at Iowa's pp; no break of 50 ms)
NEAR_OCTAVE_DB = -15.5  # real low notes' 5th percentile at worst -14.8 (URMP's F#4 / G4)
NEAR_OCTAVE_HIGH_DB = -18.0  # above LOW_TOP_MIDI, as before
NEAR_TWELFTH_DB = -8.0
RANGE_C = 30.0
# a wrong start: the body's first frames this far off the note's own pitch for WRONG_START_S (the
# user, the same file: A#3 "starts a semitone lower than it should and then hits the note": ~-75 c
# for ~250 ms)
WRONG_START_C = 50.0
WRONG_START_S = 0.1
APERIODIC_DB = (
    -12.0
)  # the body's energy off the harmonics: real low notes at worst -13.7 (URMP's room)
FAULTS = ("break", "near_octave", "near_twelfth", "range", "wrong_start", "aperiodic")
LABELS = ("note", "octave", "double", "twelfth", "below", "lost")


def hz(midi: float) -> float:
    return 440.0 * 2 ** ((midi - 69) / 12)


@dataclass
class Track:
    """The frames' readings for one note's harmonic series."""

    midi: int
    t: np.ndarray  # frame centres, s
    level_db: np.ndarray  # frame rms, dB re 1
    label: np.ndarray  # str per frame (LABELS)
    cents: np.ndarray  # the series' pitch re the note (nan when not "note")
    off_harmonic_db: np.ndarray
    absent_db: (
        np.ndarray
    )  # (frames, 3): the odd / non-multiple-of-3 / 2-mod-4 subsets re the series
    below_db: np.ndarray


def _frames(x: np.ndarray, fs: float, t0: float, t1: float):
    w = int(round(FRAME_S * fs))
    hop = int(round(HOP_S * fs))
    a = max(0, int(t0 * fs) - w // 2)
    b = min(x.size - w, int(t1 * fs) - w // 2)
    starts = np.arange(a, max(a, b) + 1, hop)
    starts = starts[starts + w <= x.size]
    return starts, w


def track(x: np.ndarray, fs: float, midi: int, t0: float = 0.0, t1: float | None = None) -> Track:
    """Frames of ``x`` (mono) from t0 to t1, read for the note ``midi``'s series."""
    x = np.asarray(x, dtype=float)
    t1 = x.size / fs if t1 is None else t1
    starts, w = _frames(x, fs, t0, t1)
    f_n = hz(midi)
    nfft = 1 << int(np.ceil(np.log2(8 * w)))
    df = fs / nfft
    win = np.hanning(w)
    f_top = min(F_MAX_HZ, 0.45 * fs)
    nh = max(4, int(f_top / (f_n * 2 ** (SEARCH_C / 1200))))
    h = np.arange(1, nh + 1)
    grid_c = np.arange(-SEARCH_C, SEARCH_C + SEARCH_STEP_C / 2, SEARCH_STEP_C)
    f_grid = f_n * 2 ** (grid_c / 1200)
    half = min(0.3 * f_n, 2.5 / FRAME_S)  # a harmonic's band, Hz (the window's main lobe)
    n = starts.size
    out_label = np.empty(n, dtype=object)
    out_c = np.full(n, np.nan)
    out_off = np.full(n, np.nan)
    out_abs = np.full((n, 3), np.nan)
    out_below = np.full(n, np.nan)
    level = np.full(n, -300.0)
    seg = np.lib.stride_tricks.sliding_window_view(x, w)[starts] if n else np.zeros((0, w))
    for k in range(n):
        fr = seg[k] - seg[k].mean()
        rms = float(np.sqrt(np.mean(fr * fr)))
        level[k] = 20 * np.log10(max(rms, 1e-15))
        if rms <= 1e-12:
            out_label[k] = "lost"
            continue
        p = np.abs(np.fft.rfft(fr * win, nfft)) ** 2
        # the series' fundamental: the harmonic sum's peak on the grid, then parabolic
        idx = np.outer(f_grid, h) / df
        ok = idx < p.size - 1
        s = np.where(ok, np.interp(np.minimum(idx, p.size - 1), np.arange(p.size), p), 0).sum(1)
        j = int(np.argmax(s))
        c = grid_c[j]
        if 0 < j < s.size - 1:
            den = s[j - 1] - 2 * s[j] + s[j + 1]
            if den < 0:
                c += SEARCH_STEP_C * 0.5 * (s[j - 1] - s[j + 1]) / den
        f0 = f_n * 2 ** (c / 1200)
        # band energies (cumulative sums): each harmonic, the halves between, the whole band
        cs = np.concatenate([[0.0], np.cumsum(p)])

        def band(lo_hz, hi_hz, p=p, cs=cs):
            lo = np.clip(np.ceil(np.asarray(lo_hz) / df).astype(int), 0, p.size)
            hi = np.clip(np.floor(np.asarray(hi_hz) / df).astype(int) + 1, 0, p.size)
            return np.maximum(cs[hi] - cs[lo], 0.0)

        hk = h[h * f0 + half < f_top]
        e_h = band(hk * f0 - half, hk * f0 + half)
        e_mid = band((hk - 0.5) * f0 - half, (hk - 0.5) * f0 + half)
        e_all = float(band(0.4 * f_n, hk[-1] * f0 + half))
        e_ser = float(e_h.sum()) + 1e-300
        out_off[k] = 10 * np.log10(max(e_all - e_ser, 1e-300) / e_ser)
        sub = [e_h[hk % 2 == 1].sum(), e_h[hk % 3 != 0].sum(), e_h[hk % 4 == 2].sum()]
        out_abs[k] = 10 * np.log10(np.maximum(sub, 1e-300) / e_ser)
        # the halves between, re the series, only where they stand out of the noise between the
        # harmonics (breath noise at pp fills them evenly: the bands' share of that noise x TONAL)
        e_noise = max(e_all - e_ser - float(e_mid.sum()), 0.0)
        share = 2 * half / max(f0 - 4 * half, 2 * half)  # the halves' width re the rest between
        tonal = float(e_mid.sum()) > TONAL * share * e_noise
        out_below[k] = 10 * np.log10(max(float(e_mid.sum()), 1e-300) / e_ser) if tonal else -300.0
        absent = ABSENT_DB if midi <= LOW_TOP_MIDI else ABSENT_HIGH_DB
        if out_off[k] >= LOST_DB:
            out_label[k] = "lost"
        elif out_abs[k, 0] < absent:
            out_label[k] = "double" if out_abs[k, 2] < absent else "octave"
        elif out_abs[k, 1] < absent:
            out_label[k] = "twelfth"
        elif out_below[k] > BELOW_DB:
            out_label[k] = "below"
        else:
            out_label[k] = "note"
            out_c[k] = c
    t = (starts + w / 2) / fs
    return Track(midi, t, level, out_label, out_c, out_off, out_abs, out_below)


def _running(v: np.ndarray, n: int, fn) -> np.ndarray:
    out = np.empty_like(v)
    for i in range(v.size):
        out[i] = fn(v[max(0, i - n // 2) : i + n // 2 + 1])
    return out


def audit_note(tr: Track, t0: float, t1: float) -> dict:
    """The note from t0 (its start: key or onset) to t1 (its end), from its Track."""
    # frames wholly inside the note (a window reaching past t1 hears the next note)
    sel = (tr.t >= t0 + BODY_AFTER_S) & (tr.t <= t1 - FRAME_S / 2)
    res: dict = {"midi": tr.midi, "t0_s": round(t0, 3), "t1_s": round(t1, 3)}
    if not sel.any():
        return res | {"frames": 0}
    lv = tr.level_db[sel]
    peak = float(tr.level_db[(tr.t >= t0) & (tr.t <= t1)].max())
    loud = lv > peak - GATE_DB
    if not loud.any():
        return res | {"frames": 0}
    # inside the note: from its first to its last loud frame; quiet frames between are dropouts
    i0, i1 = np.flatnonzero(loud)[[0, -1]]
    lab = tr.label[sel][i0 : i1 + 1].astype(str)
    lab = np.where(loud[i0 : i1 + 1], lab, "silent")
    c = tr.cents[sel][i0 : i1 + 1]
    t = tr.t[sel][i0 : i1 + 1]
    on = (lab == "note") & (np.abs(np.nan_to_num(c, nan=1e9)) <= OFF_C)
    off = ~on
    # runs of off frames
    excursions, glitches = [], 0
    k = 0
    min_frames = max(2, int(round(MIN_BREAK_S / HOP_S)))
    while k < off.size:
        if not off[k]:
            k += 1
            continue
        e = k
        while e < off.size and off[e]:
            e += 1
        if e - k >= min_frames:
            names, counts = np.unique(lab[k:e], return_counts=True)
            what = str(names[np.argmax(counts)])
            if what == "note":
                cm = float(np.nanmedian(c[k:e]))
                what = f"{cm:+.0f} c"
            excursions.append(
                {"t_s": round(float(t[k]), 3), "dur_s": round((e - k) * HOP_S, 3), "regime": what}
            )
        else:
            glitches += 1
        k = e
    res |= {
        "frames": int(off.size),
        "off_pct": round(100 * float(off.mean()), 1),
        "breaks": len(excursions),
        "glitches": glitches,
        "excursions": excursions,
        "off_harmonic_db": round(float(np.nanmedian(tr.off_harmonic_db[sel][i0 : i1 + 1])), 1),
    }
    if on.sum() >= 5:
        cc = c[on]
        slow = max(3, int(round(SLOW_S / HOP_S)))
        lvo = lv[i0 : i1 + 1][on]
        res |= {
            "cents_median": round(float(np.median(cc)), 1),
            "wobble_c": round(float(np.std(cc)), 1),
            "jitter_c": round(float(np.std(cc - _running(cc, slow, np.median))), 1),
            "pulse_db": round(float(np.std(lvo - _running(lvo, slow, np.mean))), 2),
            "range_c": round(float(np.percentile(cc, 95) - np.percentile(cc, 5)), 1),
        }
        # how long the body starts off its own pitch (a scoop from a semitone away)
        first = np.abs(np.nan_to_num(c - np.median(cc), nan=1e9)) > WRONG_START_C
        k = int(np.argmin(first)) if not first.all() else first.size
        res["wrong_start_s"] = round(k * HOP_S, 3)
        # how near the note comes to its upper regimes while still on it: the odd harmonics' and
        # the non-multiples of 3's share of the series (5th percentile over the note's frames; an
        # upper regime has them absent, under ABSENT_DB)
        ab = tr.absent_db[sel][i0 : i1 + 1][on]
        res |= {
            "odd_db_p5": round(float(np.percentile(ab[:, 0], 5)), 1),
            "non3_db_p5": round(float(np.percentile(ab[:, 1], 5)), 1),
        }
    return res


def faults(row: dict) -> list[str]:
    """What a note does that the real oboe's low notes don't: "break" (a run off the note),
    "near_octave" / "near_twelfth" (its odd / non-multiple-of-3 harmonics nearly gone), "range"
    (its pitch wandering, a slow settle after the attack included), "aperiodic" (a warble)."""
    out = []
    if row.get("breaks"):
        out.append("break")
    near = NEAR_OCTAVE_DB if row.get("midi", 0) <= LOW_TOP_MIDI else NEAR_OCTAVE_HIGH_DB
    if row.get("odd_db_p5") is not None and row["odd_db_p5"] < near:
        out.append("near_octave")
    if row.get("non3_db_p5") is not None and row["non3_db_p5"] < NEAR_TWELFTH_DB:
        out.append("near_twelfth")
    if row.get("range_c") is not None and row["range_c"] > RANGE_C:
        out.append("range")
    if row.get("wrong_start_s") is not None and row["wrong_start_s"] >= WRONG_START_S:
        out.append("wrong_start")
    if row.get("aperiodic_db") is not None and row["aperiodic_db"] > APERIODIC_DB:
        out.append("aperiodic")
    return out


def aperiodic_db(x: np.ndarray, fs: float, f0: float, spread_c: float = 0.0) -> float:
    """The energy off the harmonics of f0 re on them, below 12 f0, from a Welch spectrum as fine as
    the segment allows (``oboe.off_harmonic_db``'s measure, at any rate): the quasi-periodic regime
    (partials a few Hz apart, the model's "ring modulation"; R1's variant C4 read +7 to +8 dB held
    1 s, the main oboe -34) that a FRAME_S frame can't resolve. Each harmonic's band widens with the
    note's own pitch spread (``spread_c``), so a vibrato or a drift isn't counted."""
    from scipy import signal

    n = 1 << int(np.log2(max(x.size, 64)))
    n = min(n, 1 << int(np.log2(0.7 * fs)))
    f, p = signal.welch(x - x.mean(), fs, nperseg=n)
    harm = np.zeros(f.size, dtype=bool)
    for h in range(1, 13):
        # a vibrato's sidebands reach its excursion plus its rate: twice the excursion (spread_c
        # is its 5-95 % range, twice the depth); a beating series' pitch barely moves, and its
        # partials drift h x its offset away
        w = max(4.0, 1.5 * fs / n) + 2 * h * f0 * (2 ** (spread_c / 2400) - 1)
        harm |= np.abs(f - h * f0) < w
    band = (f > 0.4 * f0) & (f < 12 * f0)
    return float(
        10 * np.log10(max(p[band & ~harm].sum(), 1e-300) / max(p[band & harm].sum(), 1e-300))
    )


def audit(x: np.ndarray, fs: float, notes) -> list[dict]:
    """Every note of a take: ``notes`` as (midi, t0, t1); each read on its own series, plus its
    body's ``aperiodic_db`` (on its median pitch, over the frames' span)."""
    rows = []
    for midi, t0, t1, *_ in notes:
        tr = track(x, fs, int(midi), t0, t1)
        r = audit_note(tr, t0, t1)
        if r.get("cents_median") is not None:
            a = int((t0 + BODY_AFTER_S) * fs)
            b = int(t1 * fs)
            f0 = hz(midi) * 2 ** (r["cents_median"] / 1200)
            r["aperiodic_db"] = round(aperiodic_db(x[a:b], fs, f0, r["range_c"]), 1)
        rows.append(r)
    return rows


def summary(rows: list[dict]) -> dict:
    """A take's totals: notes, notes with a break, breaks, off share, median wobble / jitter."""
    body = [r for r in rows if r.get("frames")]
    if not body:
        return {"notes": len(rows), "audited": 0}

    def med(key):
        v = [r[key] for r in body if r.get(key) is not None]
        return round(float(np.median(v)), 2) if v else None

    fr = np.array([r["frames"] for r in body])
    offp = np.array([r["off_pct"] for r in body])
    return {
        "notes": len(rows),
        "audited": len(body),
        "notes_broken": sum(r["breaks"] > 0 for r in body),
        "notes_faulted": sum(bool(faults(r)) for r in body),
        "faults": {k: sum(k in faults(r) for r in body) for k in FAULTS},
        "breaks": sum(r["breaks"] for r in body),
        "off_pct": round(float(np.sum(fr * offp) / fr.sum()), 1),
        "wobble_c": med("wobble_c"),
        "jitter_c": med("jitter_c"),
        "pulse_db": med("pulse_db"),
        "off_harmonic_db": med("off_harmonic_db"),
        "range_c": med("range_c"),
        "odd_db_p5": med("odd_db_p5"),
        "aperiodic_db": med("aperiodic_db"),
    }
