"""What a performer varies, measured from an aligned performance (docs/FLUTE_PLAN.md "FL2").

``analyse(rows, bar_q)`` takes ``scripts/flute_performance_measure.py``'s rows (one per note as
played: score position and the measured onset, offset, level, vibrato) and separates:

- **breaths**: where the sound stops > ``BREATH_GAP_S`` between notes: the time taken (the gap
  beyond what the local tempo gives the note before), the seconds of playing between them;
- **the tempo**: seconds per quarter from the onsets' intervals (breath intervals left out),
  smoothed over ``TEMPO_SPAN_Q``: its wander (rms of log tempo, %), and its shape over each
  breath-to-breath phrase (``arch``: the slowing at the phrase's ends re its middle, % of the
  tempo, a parabola fitted over the phrase's normalized position) and over the last bars (the
  final ritard);
- **the timing of single notes**: each interval's log ratio to the smooth tempo (%): its rms,
  its lag-1 correlation (negative = onset jitter around a steady clock), its mean by the
  position in the beat and by the written length (duration contrast);
- **the level**: each note's level re its pitch's mean in the piece (a room's and the
  instrument's per-pitch colour taken out), smoothed over the phrase (the dynamic contour:
  its range in dB and its arch over the phrase) and what is left per note (rms), with the
  metric accent (dB by position in the bar);
- **the vibrato**: rate, depth (cents rms, level dB rms) on the notes of 0.25 s and more.

Every number is the performer's in this room: level and articulation are reverberant (an
offset is the sound's end in the room, not the player's).
"""

from __future__ import annotations

import numpy as np

BREATH_GAP_S = 0.10
TEMPO_SPAN_Q = 2.0  # the smooth tempo's half-window, in quarters
ORNAMENTS = {"prall", "trill", "mordent", "turn", "trill_note"}  # trill_note: rules.written_trills


def _smooth(q: np.ndarray, y: np.ndarray, span: float) -> np.ndarray:
    """A Gaussian-weighted running mean over score time (sigma = span / 2)."""
    out = np.empty_like(y)
    for k in range(y.size):
        w = np.exp(-0.5 * ((q - q[k]) / (0.5 * span)) ** 2)
        w[~np.isfinite(y)] = 0
        out[k] = np.sum(w * np.nan_to_num(y)) / max(np.sum(w), 1e-12)
    return out


def phrases_of(breath_after: np.ndarray, n: int) -> list[tuple[int, int]]:
    """(first, last) note indices of the stretches between breaths."""
    cuts = [0] + [int(k) + 1 for k in np.flatnonzero(breath_after)] + [n]
    return [(a, b - 1) for a, b in zip(cuts[:-1], cuts[1:], strict=True) if b - a >= 4]


def analyse(rows: list[dict], bar_q: float) -> dict:
    on = np.array([r["onset_s"] for r in rows])
    off = np.array([r["offset_s"] for r in rows])
    q = np.array([r["onset_q"] for r in rows])
    beats = np.array([r["beats"] for r in rows])
    beat = np.array([r["beat"] for r in rows])
    midi = np.array([r["midi"] for r in rows])
    lvl = np.array([r["level_db"] for r in rows])
    n = len(rows)
    ioi = np.diff(on)
    dq = np.diff(q)
    gap = on[1:] - off[:-1]
    breath = gap > BREATH_GAP_S
    spq = ioi / np.maximum(dq, 1e-9)  # seconds per quarter of each interval
    lspq = np.log(np.maximum(spq, 1e-6))
    # Alignment slips: intervals off the running median by more than a factor 2.
    med = np.array([np.median(lspq[max(0, k - 8) : k + 9]) for k in range(n - 1)])
    orn = np.array([bool(set(r["marks"]) & ORNAMENTS) for r in rows])
    # Ornamented notes' onsets are the ornament's (a trill from the upper note), not the note's.
    ok = (np.abs(lspq - med) < np.log(2.0)) & ~breath & (dq > 0) & ~orn[:-1] & ~orn[1:]
    y = np.where(ok, lspq, np.nan)
    smooth = _smooth(q[:-1], y, TEMPO_SPAN_Q)
    resid = np.where(ok, lspq - smooth, np.nan) * 100  # % of the interval
    r_ok = resid[np.isfinite(resid)]
    lag1 = float(np.corrcoef(r_ok[:-1], r_ok[1:])[0, 1]) if r_ok.size > 3 else float("nan")
    # Breaths: the time taken beyond the tempo's share for the note before.
    taken = ioi - dq * np.exp(smooth)
    phr = phrases_of(breath, n)
    play_s = [on[b] - on[a] for a, b in phr]
    # The tempo's shape over a phrase: log tempo vs position (0-1), a parabola; its ends' slowing.
    xs, ys, ls = [], [], []
    rel = lvl - np.array([np.nanmean(lvl[midi == m]) for m in midi])
    for a, b in phr:
        k = np.arange(a, min(b, n - 1))
        if k.size < 4:
            continue
        x = (q[k] - q[a]) / max(q[b] - q[a], 1e-9)
        xs.append(x)
        ys.append(smooth[k] - np.mean(smooth[k]))
        kk = np.arange(a, b + 1)
        ls.append(((q[kk] - q[a]) / max(q[b] - q[a], 1e-9), rel[kk] - np.nanmean(rel[kk])))
    x_all = np.concatenate(xs)
    y_all = np.concatenate(ys)
    c = np.polyfit(x_all - 0.5, y_all, 2)
    arch_tempo = float((np.polyval(c, 0.5) - np.polyval(c, 0.0)) * 100)  # end re middle, %
    end_tempo = float((np.polyval(c, 0.5) - np.polyval(c, -0.5)) * 100)  # end re start
    lx = np.concatenate([a for a, _ in ls])
    ly = np.concatenate([b for _, b in ls])
    fin = np.isfinite(ly)
    cl = np.polyfit(lx[fin] - 0.5, ly[fin], 2)
    arch_level = float(np.polyval(cl, 0.0) - np.polyval(cl, 0.5))  # middle re end, dB
    rise_level = float(np.polyval(cl, 0.5) - np.polyval(cl, -0.5))  # end re start, dB
    # The level per note: re its pitch, then re the phrase's smooth contour.
    contour = _smooth(q, rel, 2 * bar_q)
    note_lvl = rel - contour
    by_beat = {}
    for b0 in sorted(set(np.round(beat, 3))):
        sel = np.isclose(beat, b0) & np.isfinite(note_lvl)
        if sel.sum() >= 8:
            by_beat[f"{b0:g}"] = round(float(np.mean(note_lvl[sel])), 2)
    timing_by_frac = {}
    frac = np.round(beat[:-1] % 1, 3)
    for f0 in sorted(set(frac)):
        sel = (frac == f0) & np.isfinite(resid)
        if sel.sum() >= 10:
            timing_by_frac[f"{f0:g}"] = round(float(np.mean(resid[sel])), 1)
    by_len = {}
    for d in sorted(set(beats[:-1])):
        sel = (beats[:-1] == d) & np.isfinite(resid)
        if sel.sum() >= 8:
            by_len[f"{d:g}"] = round(float(np.mean(resid[sel])), 1)
    # The final ritard: the smooth tempo's last bar re the median.
    last = q[:-1] >= q[-1] - 2 * bar_q
    final = float((np.median(smooth[last]) - np.median(smooth)) * 100)
    vib = np.array([[r["vib_cents"], r["vib_hz"], r["vib_level_db"]] for r in rows
                    if r["vib_cents"] == r["vib_cents"] and r["vib_cents"] < 60])  # fmt: skip
    return {
        "notes": n,
        "s_per_quarter": float(np.exp(np.median(smooth))),
        "tempo_wander_pct": float(np.nanstd(smooth) * 100),
        "tempo_arch_pct": arch_tempo,  # the phrase's ends slower than its middle by this much
        "tempo_end_vs_start_pct": end_tempo,
        "final_ritard_pct": final,
        "note_timing_rms_pct": float(np.sqrt(np.mean(r_ok**2))),
        "note_timing_robust_pct": float(1.4826 * np.median(np.abs(r_ok - np.median(r_ok)))),
        "note_timing_lag1": lag1,
        "timing_by_beat_fraction_pct": timing_by_frac,
        "timing_by_written_length_pct": by_len,
        "slips": int(np.sum(~ok & ~breath)),
        "breaths": int(breath.sum()),
        "breath_taken_s_median": float(np.median(taken[breath])) if breath.any() else 0.0,
        "breath_gap_s_median": float(np.median(gap[breath])) if breath.any() else 0.0,
        "phrase_s_median": float(np.median(play_s)) if play_s else 0.0,
        "phrase_s_range": [float(np.min(play_s)), float(np.max(play_s))] if play_s else [],
        "breath_at_beat": [round(float(beat[k + 1]), 3) for k in np.flatnonzero(breath)],
        "level_rel_pitch_rms_db": float(np.nanstd(rel)),
        "level_contour_rms_db": float(np.nanstd(contour)),
        "level_note_rms_db": float(np.nanstd(note_lvl)),
        "level_arch_db": arch_level,  # the phrase's middle louder than its ends by this much
        "level_end_vs_start_db": rise_level,
        "level_by_beat_db": by_beat,
        "vibrato_notes": int(vib.shape[0]),
        "vibrato_cents_rms": float(np.median(vib[:, 0])) if vib.size else float("nan"),
        "vibrato_hz": float(np.median(vib[:, 1])) if vib.size else float("nan"),
        "vibrato_level_db_rms": float(np.median(vib[:, 2])) if vib.size else float("nan"),
    }
