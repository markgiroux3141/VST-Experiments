"""A note described in the words a listener uses (2026-12-03; docs/OBOE_DEPTH_PLAN.md "Reading the
ear"): squeak, octave, warble (flutter), in-between, note, slow. The user's guidance: a general
way of telling flutter, a squeak and a weird in-between note, good enough to iterate on alone; not
an exact match of their labels; the ear is the final check.

Built on the user's labels of the oboe depth listening set (``reports/woodwind/oboe_depth/listen/
user_labels.json``) and checked held out on real oboes (Iowa MIS, anechoic like a render's radiated
pressure, should read as plain notes) and on ``low_held_f_reedlaw`` (labelled earlier);
``scripts/sound_describe.py`` runs both. The words:
- **squeak**: an upper oscillation heard as high: a multiple of the note scoring over the note in
  Hermes' (1988) subharmonic summation (the cone's 5th-harmonic regime, held 5 s: "squeaks for a
  while"), an upper regime held under ``SQUEAK_MAX_S`` (the reed's first oscillation on a high
  resonance at the onset), or an onset ``ONSET_SQUEAK_S`` or longer, mostly unpitched or rough,
  whose roughness is tonal ("a slight squeak then hits the right note"; a real soft onset's breath
  isn't).
- **octave** / **twelfth** / **double**: an upper regime held (``audit.track``'s labels, or the
  pitch model's 2x): "an octave too high", "a higher tone". On the depth cone the ear didn't
  separate the octave from the in-between tone.
- **warble** (flutter): the series beating with an oscillation that doesn't lock (quasi-periodic):
  over ``BEAT_WIN_S`` windows, energy between the harmonics over ``BEAT_OFF_DB`` re on them that is
  tonal (its 99th percentile ``BEAT_TONAL_DB`` over its median: breath noise is flat, Iowa pp 12-20
  dB, the warbles heard 21-39), the bands widened by the slow pitch's range (a glide isn't beating);
  or the level rippling at a few Hz away from the onset and release.
- **in-between**: on the note, but its fundamental ``IN_BETWEEN_DB`` or more under its 2nd harmonic:
  the pitch sits between the note and its octave ("an intermediate tone", "a ring-mod tone"). Iowa's
  anechoic low notes keep h1 within 9 dB of h2; a room recording (URMP) doesn't, so the word holds
  for dry renders, and up to A4 (``audit.LOW_TOP_MIDI``; above it a real oboe's fundamental is
  weak).
  It is relative: the same profile was heard as "the tone" right after a real octave.
- **off-pitch** (with a context, ``tuning_c``): on the note's series but held over ``OFF_PITCH_C``
  from where the same note plays elsewhere in the take: another regime a semitone off ("the
  second note warbles": A#3 re-attacked 45 ms after the one before lands 80 c flat and sinks to
  -120, 2026-12-03; "starts a semitone lower than it should").
- **note**: periodic on the note with its fundamental present (breath noise allowed).
- **slow** (``late_s``): the onset, less any squeak in it, ``SLOW_S`` or longer before the note
  speaks (on the note, within ``SPEAK_C`` of its body's pitch, its level settled, for ``STEADY_S``):
  slower than a real player's mf / ff. Only after silence. The user heard 0.08-0.11 s as slow next
  to faster neighbours: ``speaks_s`` is reported for that comparison.
The read stops at the release (the level ``RELEASE_DB`` under the body's): a decay into breath noise
isn't a squeak. Robust (the body): squeak, octave, warble, in-between. Hints (the onset): the onset
squeak and slow; Iowa's own onsets read them on 8 of 35 low notes (breathy pp onsets, short tongued
transients).
"""

from __future__ import annotations

import numpy as np

from . import audit

WARBLE_RIPPLE_DB = 0.6  # the level's > 4 Hz ripple, rms dB over RIPPLE_WIN_S (clean notes <= 0.2)
RIPPLE_WIN_S = 0.3
RIPPLE_HP_S = 0.1  # the level re its +-0.1 s mean
EDGE_S = 0.3  # the ripple isn't read this close to the onset or the release
SLIDE_DB_S = 15.0  # nor where the level slides faster than this
BEAT_WIN_S = 0.3  # the beating's windows (Welch, 4 segments), every BEAT_HOP_S
BEAT_HOP_S = 0.05
BEAT_MIN_S = 0.15  # a window may shrink to this inside a short note
NOTE_START_S = 0.06  # the beating isn't read in a stretch's first 60 ms (a slur's transition)
BEAT_OFF_DB = (
    -25.0
)  # between the harmonics re on them: clean renders -35 to -37, Iowa pp -28 to -37
BEAT_TONAL_DB = 20.0  # p99 / median between the harmonics: noise 12-20, the warbles heard 21-39
ROUGH_OFF_DB = -28.0  # a frame this rough (64 ms) in an onset counts toward an onset squeak
SHS_RATIO = 1.0  # a multiple of the note scoring over the note in the pitch model: heard there
SHS_K = 6  # multiples tried (2 = the octave ... 6)
SHS_FLOOR_DB = 50.0  # harmonics counted in dB above the frame's strongest minus this
SHS_WEIGHT = 0.84  # Hermes (1988): each next harmonic of a candidate weighted by this
N_HARMONICS = 24
OFF_PITCH_C = (
    60.0  # a note's body held this far from its own pitch: another regime ("a semitone low")
)
IN_BETWEEN_DB = -10.0  # h1 re h2: heard notes -3 to +1, the in-between tones -14 to -20, Iowa >= -9
SQUEAK_MAX_S = 0.3
MIN_SQUEAK_S = 0.05  # shorter excursions are the attack's own transient (the tongue's release)
MIN_UNPITCHED_SQUEAK_S = 0.08  # an unpitched burst: ff_free's 60 ms at a hard attack wasn't heard
MIN_RUN_S = 0.03
STEADY_S = 0.1
SPEAK_C = 30.0  # speaks: within this of the body's pitch, the level within SPEAK_DB of the body's,
SPEAK_DB = 10.0  # no longer rising faster than ONSET_SLIDE_DB_S, not rough, for STEADY_S
ONSET_SLIDE_DB_S = 60.0
SLOW_S = (
    0.15  # speaking later than real players: Iowa's mf / ff low notes 0.05-0.10 s (its breathy pp
)
#               0.12-0.44); the renders heard as slow (0.08-0.11) were slow next to their neighbours
ONSET_SQUEAK_S = 0.1  # an onset this long, mostly unpitched / rough: "a slight squeak"
MIN_WARBLE_S = 0.15  # a beating heard as a warble lasts at least this (shorter: a transient)
SOUNDING_DB = 35.0  # frames within this of the stretch's loudest are sounding
RELEASE_DB = 10.0
SILENCE_BEFORE_S = 0.02  # an onset needs this much silence read before it (start the stretch early;
#                          a note read from its own onset, or slurred in, has no onset of its own)

WORDS = ("squeak", "octave", "double", "twelfth", "below", "unpitched", "warble", "off_pitch",
         "in_between",
         "note",
         "onset", "attack", "transient", "release", "silent")  # fmt: skip
UPPER = ("octave", "double", "twelfth", "high")


def _mean(v: np.ndarray, n: int) -> np.ndarray:
    k = np.ones(2 * n + 1) / (2 * n + 1)
    return np.convolve(np.pad(v, n, mode="edge"), k, mode="valid")


def _runs(words) -> list[list]:
    out: list[list] = []
    for i, wd in enumerate(words):
        if out and out[-1][0] == wd:
            out[-1][2] = i + 1
        else:
            out.append([wd, i, i + 1])
    return out


def _harmonics(x, fs, tr: audit.Track, n_h: int = 12) -> np.ndarray:
    """Per frame, the first ``n_h`` harmonics' band energies (dB) on the frame's tracked pitch."""
    w = int(round(audit.FRAME_S * fs))
    win = np.hanning(w)
    nfft = 1 << int(np.ceil(np.log2(8 * w)))
    df = fs / nfft
    out = np.full((tr.t.size, n_h), np.nan)
    f_n = audit.hz(tr.midi)
    for k, tc in enumerate(tr.t):
        a = int(round(tc * fs)) - w // 2
        if a < 0 or a + w > x.size:
            continue
        c = tr.cents[k] if np.isfinite(tr.cents[k]) else 0.0
        f0 = f_n * 2 ** (c / 1200)
        p = np.abs(np.fft.rfft((x[a : a + w] - x[a : a + w].mean()) * win, nfft)) ** 2
        half = min(0.3 * f0, 2.5 / audit.FRAME_S)
        for h in range(1, n_h + 1):
            lo = int(np.ceil((h * f0 - half) / df))
            hi = int(np.floor((h * f0 + half) / df)) + 1
            out[k, h - 1] = 10 * np.log10(float(p[max(lo, 0) : min(hi, p.size)].sum()) + 1e-300)
    return out


def _pitch_scores(hd: np.ndarray) -> np.ndarray:
    """Per frame, Hermes' (1988) subharmonic summation for the note's multiples 1..``SHS_K``: each
    candidate's harmonics summed in dB above a floor, weighted ``SHS_WEIGHT`` ** (n - 1), re the
    note's own (column 0 is 1). The cone's 5th-harmonic regime scores 1.6-1.75 at 5, the octaves
    1.15-1.42 at 2, the notes heard as consistent <= 0.93 everywhere (2026-12-03)."""
    lv = np.nan_to_num(np.clip(hd - (np.nanmax(hd, 1, keepdims=True) - SHS_FLOOR_DB), 0, None))
    n_h = hd.shape[1]
    sc = []
    for k in range(1, SHS_K + 1):
        idx = np.arange(k, n_h + 1, k)
        sc.append((lv[:, idx - 1] * SHS_WEIGHT ** np.arange(idx.size)).sum(1))
    sc = np.array(sc).T
    return sc / np.maximum(sc[:, :1], 1e-12)


def beating(x: np.ndarray, fs: float, f0_hz: float, spread_c: float = 0.0) -> tuple[float, float]:
    """One window: the energy between the first 12 harmonics of f0 re on them (dB), and how tonal it
    is (its 99th percentile re its median, dB), on a Welch spectrum of 4 segments. Each harmonic's
    band widens by the window's pitch range ``spread_c`` (``audit.aperiodic_db``'s rule), so a glide
    after the attack isn't read as beating."""
    from scipy import signal

    n = 1 << int(np.log2(max(x.size // 2, 64)))
    f, p = signal.welch(x - x.mean(), fs, nperseg=n, noverlap=3 * n // 4)
    half = max(2.5 * fs / n, 0.06 * f0_hz)
    sel = (f > 0.5 * f0_hz) & (f < min(12 * f0_hz, 0.45 * fs))
    harm = np.zeros(f.size, dtype=bool)
    for h in range(1, 13):
        harm |= np.abs(f - h * f0_hz) < half + 2 * h * f0_hz * (2 ** (spread_c / 2400) - 1)
    q, e = p[sel & ~harm] + 1e-300, p[sel & harm] + 1e-300
    if q.size < 8:
        return -300.0, 0.0
    return 10 * np.log10(q.sum() / e.sum()), 10 * np.log10(np.percentile(q, 99) / np.median(q))


def describe(
    x: np.ndarray,
    fs: float,
    midi: int,
    t0: float = 0.0,
    t1: float | None = None,
    tuning_c: float | None = None,
) -> dict:
    """The stretch t0-t1 of ``x`` (mono), read for the note ``midi``: the segments (word, start,
    duration, what was measured), ``speaks_s`` / ``late_s`` and the frames' readings. ``tuning_c``:
    the pitch the note has elsewhere in its context (cents re equal temperament: the same note's
    other attacks in a phrase); None: no off-pitch reading (alone, the ear judges a note's
    steadiness, not its tuning: an A#3 82 c flat on its own was heard as "consistent")."""
    x = np.asarray(x, dtype=float)
    t1 = x.size / fs if t1 is None else t1
    tr = audit.track(x, fs, int(midi), t0, t1)
    n = tr.t.size
    hop = audit.HOP_S
    lv = tr.level_db
    sounding = lv > lv.max() - SOUNDING_DB
    snd = np.flatnonzero(sounding)
    empty = {
        "midi": int(midi),
        "t0_s": t0,
        "t1_s": t1,
        "segments": [],
        "speaks_s": None,
        "late_s": None,
    }
    if snd.size < 3:
        return empty | {"frames": {}}
    # the note is the sounding run holding the stretch's loudest frame (a previous note's tail read
    # before it, across a gap, isn't its onset)
    peak = int(np.argmax(lv))
    first = peak
    while first > 0 and sounding[first - 1]:
        first -= 1
    mid = slice(first + (snd[-1] - first) // 3, first + 2 * (snd[-1] - first) // 3 + 1)
    l_body = float(np.median(lv[mid]))
    last = int(np.flatnonzero(lv >= l_body - RELEASE_DB)[-1])  # the release starts after this
    c_body = float(np.nanmedian(tr.cents[mid])) if np.isfinite(tr.cents[mid]).any() else 0.0
    # the first sound, from the samples (10 ms rms over the stretch's peak - SOUNDING_DB)
    a0, a1 = int(round(t0 * fs)), int(round(t1 * fs))
    h10 = max(1, int(0.01 * fs))
    seg_x = x[a0:a1]
    env = np.sqrt(np.convolve(seg_x**2, np.ones(h10) / h10, "same")) + 1e-15
    env_db = 20 * np.log10(env)
    i_from = max(0, int(round((tr.t[first] - audit.FRAME_S / 2 - t0) * fs)))
    on_t = t0 + (i_from + float(np.argmax(env_db[i_from:] > env_db.max() - SOUNDING_DB))) / fs
    rise = np.gradient(_mean(lv, 2), hop)
    attack_end = next((k for k in range(first, last + 1)
                       if lv[k] >= l_body - SPEAK_DB and rise[k] < ONSET_SLIDE_DB_S),
                      first)  # fmt: skip
    # the level's ripple, away from the onset, the release and slides
    lvs = np.where(sounding, lv, lv.max() - SOUNDING_DB)
    m = max(1, int(round(0.5 * RIPPLE_WIN_S / hop)))
    fast = lvs - _mean(lvs, int(round(RIPPLE_HP_S / hop)))
    ripple = np.sqrt(_mean(fast**2, m))
    edge = np.abs(np.gradient(_mean(lvs, m), hop)) > SLIDE_DB_S
    e = int(round(EDGE_S / hop))
    edge[: first + e] = True
    edge[max(0, last - e + 1) :] = True
    # beating over windows inside the note (onset to release)
    beat = np.zeros(n, dtype=bool)
    beat_off = np.full(n, np.nan)
    beat_tonal = np.full(n, np.nan)
    # the pitch's slow part (running median over 0.1 s): a glide widens the bands, a beating's fast
    # wobble must not
    c_slow = np.array([np.nanmedian(w) if np.isfinite(w).any() else np.nan
                       for w in (tr.cents[max(0, k - 5) : k + 6] for k in range(n))])  # fmt: skip
    wn = min(int(round(BEAT_WIN_S / hop)), max(1, last - attack_end + 1))
    step = max(1, int(round(BEAT_HOP_S / hop)))
    for a in range(attack_end, last - wn + 2, step):
        cs = c_slow[a : a + wn]
        fin = cs[np.isfinite(cs)]
        c = float(np.median(fin)) if fin.size else c_body
        spread = float(fin.max() - fin.min()) if fin.size > 3 else 0.0
        f0 = audit.hz(midi) * 2 ** (c / 1200)
        # inside the note: from NOTE_START_S after the stretch's start (a slurred note's window
        # mustn't hear the note before it), at least BEAT_MIN_S long
        s0 = max(int(round((tr.t[a] - audit.FRAME_S / 2) * fs)),
                 int(round((t0 + NOTE_START_S) * fs)))  # fmt: skip
        s1 = min(int(round((tr.t[a + wn - 1] + audit.FRAME_S / 2) * fs)), int(round(t1 * fs)))
        if s1 - s0 < int(BEAT_MIN_S * fs):
            continue
        off, ton = beating(x[max(0, s0) : s1], fs, f0, spread)
        sl = slice(a + wn // 2 - step // 2, a + wn // 2 + (step + 1) // 2)
        if a == attack_end:
            sl = slice(a, a + wn // 2 + (step + 1) // 2)
        if a + step > last - wn + 1:
            sl = slice(sl.start, a + wn)
        beat_off[sl], beat_tonal[sl] = off, ton
        beat[sl] = off > BEAT_OFF_DB and ton > BEAT_TONAL_DB
    hd = _harmonics(x, fs, tr, N_HARMONICS)
    h12 = hd[:, 0] - hd[:, 1]
    shs = _pitch_scores(hd)
    top_k = np.argmax(shs[:, 1:], axis=1) + 2
    top_r = shs[np.arange(n), top_k - 1]
    words, rough = [], np.zeros(n, dtype=bool)
    for k in range(n):
        lab = str(tr.label[k])
        rough[k] = lab == "lost" or tr.off_harmonic_db[k] > ROUGH_OFF_DB
        if not sounding[k] or k < first:
            wd = "silent"
        elif k > last:
            wd = "release"
        elif lab == "lost":
            wd = "unpitched"
        elif lab in ("octave", "double", "twelfth", "below"):
            wd = lab
        elif beat[k] or (not edge[k] and ripple[k] > WARBLE_RIPPLE_DB):
            wd = "warble"
        elif top_r[k] > SHS_RATIO:
            wd = "octave" if top_k[k] == 2 else "high"
        elif (
            tuning_c is not None
            and np.isfinite(tr.cents[k])
            and abs(tr.cents[k] - tuning_c) > OFF_PITCH_C
        ):
            wd = "off_pitch"
        elif midi <= audit.LOW_TOP_MIDI and np.isfinite(h12[k]) and h12[k] < IN_BETWEEN_DB:
            wd = "in_between"
        else:
            wd = "note"
        words.append(wd)
    sm = list(words)  # majority over 5 frames
    for k in range(n):
        vals, cnt = np.unique(words[max(0, k - 2) : k + 3], return_counts=True)
        if cnt.max() >= 3:
            sm[k] = str(vals[np.argmax(cnt)])
    # when it speaks; the frames before (but an upper regime's) are the onset, named by what's in it
    speaks = late = onset_tonal = None
    steady = int(round(STEADY_S / hop))
    ok = (
        np.isin(np.array(words), ("note", "in_between"))
        & (np.abs(np.nan_to_num(tr.cents, nan=1e9) - c_body) <= SPEAK_C)
        & (rise < ONSET_SLIDE_DB_S)
        & (lv >= l_body - SPEAK_DB)
    )
    silent_before = (
        first > 0 and not sounding[max(0, first - int(round(SILENCE_BEFORE_S / hop))) : first].any()
    )
    for k in range(first, last - steady + 2):
        if ok[k : k + steady].all():
            speaks = round(max(0.0, float(tr.t[k] - on_t)), 3)
            regime = sum(sm[j] in UPPER for j in range(first, k))
            late = round(max(0.0, speaks - regime * hop), 3) if silent_before else None
            body = [j for j in range(first, k) if sm[j] not in UPPER]
            n_rough = sum(rough[j] or words[j] == "warble" for j in body)
            mostly = n_rough > 0.6 * max(1, len(body))
            pitched = sum(rough[j] and str(tr.label[j]) != "lost" for j in body) > len(body) / 2
            dur_on = max(
                0.0, speaks - regime * hop
            )  # named by its length; "slow" needs silence before
            # rough with what? a tonal roughness is a second oscillation, a flat one breath (Iowa's
            # soft onsets: not named)
            s0, s1 = int(round(on_t * fs)), int(round((on_t + speaks) * fs))
            onset_tonal = None
            if s1 - s0 >= int(0.05 * fs):
                off_o, ton_o = beating(x[s0:s1], fs, audit.hz(midi) * 2 ** (c_body / 1200))
                onset_tonal = round(ton_o, 1)
                mostly = mostly and ton_o > BEAT_TONAL_DB
            if mostly and pitched and dur_on >= MIN_WARBLE_S:
                name = "warble"
            elif mostly and dur_on >= ONSET_SQUEAK_S:
                name = "onset_squeak"
            else:
                name = "onset"
            for j in body:
                sm[j] = name
            break
    # runs; runs under MIN_RUN_S absorbed into the one before
    min_run = max(1, int(round(MIN_RUN_S / hop)))
    merged: list[list] = []
    for r in _runs(sm):
        if merged and (r[2] - r[1] < min_run or r[0] == merged[-1][0]):
            merged[-1][2] = r[2]
        else:
            merged.append(list(r))
    out: list[dict] = []
    for wd, a, b in merged:
        dur = (b - a) * hop
        detail = None
        if wd == "high":
            wd, detail = "squeak", f"h{int(np.median(top_k[a:b]))}"
        elif wd == "onset_squeak":
            wd, detail = "squeak", "onset"
        elif wd in ("octave", "double", "twelfth", "unpitched", "below") and dur < SQUEAK_MAX_S:
            least = MIN_UNPITCHED_SQUEAK_S if wd == "unpitched" else MIN_SQUEAK_S
            wd, detail = ("squeak" if dur >= least else "attack"), wd
        elif wd == "warble" and dur < MIN_WARBLE_S:
            wd = "transient"
        sel = slice(a, b)
        seg = {
            "word": wd,
            "t_s": round(float(tr.t[a]), 3),
            "dur_s": round(dur, 3),
            "off_harmonic_db": round(float(np.median(tr.off_harmonic_db[sel])), 1),
            "ripple_db": round(float(np.median(ripple[sel])), 2),
            "pitch_score": round(float(np.median(top_r[sel])), 2),
        }
        if np.isfinite(tr.cents[sel]).any():
            seg["cents"] = round(float(np.nanmedian(tr.cents[sel])), 1)
        if np.isfinite(h12[sel]).any():
            seg["h1_re_h2_db"] = round(float(np.nanmedian(h12[sel])), 1)
        if np.isfinite(beat_off[sel]).any():
            seg["beat_off_db"] = round(float(np.nanmedian(beat_off[sel])), 1)
            seg["beat_tonal_db"] = round(float(np.nanmedian(beat_tonal[sel])), 1)
        if detail:
            seg["regime"] = detail
        if out and out[-1]["word"] == seg["word"] and out[-1].get("regime") == seg.get("regime"):
            out[-1]["dur_s"] = round(out[-1]["dur_s"] + seg["dur_s"], 3)
        else:
            out.append(seg)
    return {
        "midi": int(midi),
        "t0_s": t0,
        "t1_s": t1,
        "segments": [s for s in out if s["word"] not in ("silent", "release")],
        "speaks_s": speaks,
        "late_s": late,
        "onset_tonal_db": onset_tonal,
        "frames": {"t": tr.t, "word": np.array(words), "level_db": lv, "cents": tr.cents,
                   "off_harmonic_db": tr.off_harmonic_db, "ripple_db": ripple, "h1_re_h2_db": h12,
                   "pitch_score": top_r, "pitch_multiple": top_k, "beat_off_db": beat_off,
                   "beat_tonal_db": beat_tonal},
    }  # fmt: skip


def is_slow(d: dict) -> bool:
    """Slow to speak, unless the onset held a squeak or was a warble (the ear names those)."""
    if d.get("late_s") is None or d["late_s"] < SLOW_S or not d["segments"]:
        return False
    t_sp = d["segments"][0]["t_s"] + (d["speaks_s"] or 0.0)
    return not any(s["word"] in ("squeak", "warble") and s["t_s"] < t_sp for s in d["segments"])


def sentence(d: dict, min_s: float = 0.1) -> str:
    """The segments as a listener's sentence: "squeak [double] (0.05 s), note (7.27 s)"; segments
    shorter than ``min_s`` left out unless a squeak, and the onset / transients."""
    parts = []
    for s in d["segments"]:
        if (s["dur_s"] < min_s and s["word"] != "squeak") or s["word"] in (
            "attack",
            "transient",
            "onset",
        ):
            continue
        w = s["word"].replace("_", "-")
        if s["word"] == "squeak":
            w += f" [{s['regime']}]"
        if s["word"] == "off_pitch":
            w += f" [{s['cents']:+.0f} c]"
        parts.append(f"{w} ({s['dur_s']:.2f} s)")
    if is_slow(d):
        parts.insert(0, f"slow (speaks after {d['speaks_s']:.2f} s):")
    return ", ".join(parts)
