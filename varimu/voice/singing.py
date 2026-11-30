"""The singer: a sung vowel and the ways of going between notes (docs/VOICE_PLAN.md, "Singing").

The same airway (``sim.py``) held on one vowel, played by a singer instead of a speaker. What a
singer controls is the folds' tension, the lungs' pressure and the glottis' adduction; the pitch
is whatever the folds make of them, so the intended F0 contour is turned into tension through a
table measured on the model over tension and pressure (``f0_grid``: F0 rises with both, and
singers raise their pressure with pitch).

**The intended F0** (in cents) follows Saitou, Unoki & Akagi, "Development of an F0 control model
based on F0 dynamic characteristics for singing-voice synthesis", Speech Communication 46, 2005
(Table 1, fitted to real singers' F0 contours; web: https://dspace02.jaist.ac.jp/dspace/
bitstream/10119/18075/1/specom-final_Saitou2005.pdf): the score's steps, plus *overshoot* (the
steps through a second-order system, Omega 0.0348 rad/ms, zeta 0.5422: ~13 % past the new note,
settling in ~150 ms), plus *preparation* (a deflection away from the new note just before it:
the same kind of system run backward in time, Omega 0.0292 rad/ms, zeta 0.6681), plus *vibrato*
(5.5 Hz, extent 5.2 % peak to peak, i.e. +-45 cents), plus *fine fluctuation* (white noise
low-passed at 10 Hz, 1st order; ~20 cents, their "1.2 % of F0").

**Intonation**: one rehearsal by default (``sing``'s ``rehearsals``): the phrase is sung once,
each note's pitch error heard and taken off its tension, then sung again; the table alone, measured
on steady tones, leaves the notes ~27 cents off in a moving phrase.

**Formant tuning** (vowel modification, on by default; ``tuned_vowels``): per note the singer
shades the vowel a little so no low harmonic sits on a formant, where the folds break.

**The techniques** (``TECHNIQUES``): how a singer goes from one note to the next.

- ``legato``: Saitou's model, all four fluctuations: a trained classical legato.
- ``straight``: the same without vibrato (early music, much pop).
- ``portamento``: a slide instead of a step, at 17 semitones/s, 120-400 ms, mostly before the
  new note (Schubert & Wolfe, "The rise of fixed pitch systems and the slide of continuous
  pitch", J. Interdisciplinary Music Studies 7, 2013: measured portamenti 80-490 ms at 2-25
  ST/s, their P2a 17 ST/s over 250 ms; swoops under ~300 ms after Leech-Wilkinson).
- ``scoop``: every note entered from below (150 cents under, rising over 120 ms): provisional,
  model knowledge (a pop and jazz habit).
- ``glottal``: each new note re-attacked through a glottal stop (the folds pressed together
  for 35 ms at the change, phonation stops and restarts): a marcato.
- ``aspirated``: each new note entered through a brief [h] (the glottis opened for 45 ms): the
  coloratura "ha-ha" run.
- ``staccato``: each note sung for 45 % of its length; between, the folds pressed shut and the
  breath dipped to 30 % (pressed alone, the folds kept creaking through the gaps): detached.

Breath: the lungs' pressure rises with the note (x 1.4 an octave around the phrase's middle:
provisional, model knowledge; Sundberg, "The Science of the Singing Voice" 1987, ch. 3: higher
notes and louder ones need more subglottal pressure), with a gentle phrase arch, and follows
the notes with a 60 ms lag. Timing values not cited above are provisional.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass

import numpy as np
from scipy import signal

from . import sim, speech, tract

TECHNIQUES = ("legato", "straight", "portamento", "scoop", "glottal", "aspirated", "staccato")

# Saitou et al. 2005, Table 1.
OVERSHOOT = (0.0348e3, 0.5422)  # (Omega rad/s, zeta)
PREPARATION = (0.0292e3, 0.6681)
VIBRATO_HZ = 5.5
VIBRATO_CENTS = 45.0  # half of 5.2 % peak to peak
VIBRATO_ONSET_S = 0.25  # vibrato grows in over the start of a note (provisional)
FINE_CENTS_RMS = 12.0  # ~20 cents amplitude (Saitou: 1.2 % of F0)
FINE_CUTOFF_HZ = 10.0
# Schubert & Wolfe 2013 (P2a).
PORTAMENTO_ST_PER_S = 17.0
PORTAMENTO_MIN_S, PORTAMENTO_MAX_S = 0.12, 0.40
PORTAMENTO_LEAD = 0.7  # the share of the slide before the new note
SCOOP_CENTS, SCOOP_S = 150.0, 0.12
GLOTTAL_STOP_S = 0.035
ASPIRATE_S = 0.045
STACCATO_SHARE = 0.45
STACCATO_PRESSED_CM2 = -0.10  # the gaps: the folds pressed firmly, and the breath dipped
STACCATO_BREATH = 0.3  # (x the lungs' pressure): at -0.03 alone the folds kept creaking
PRESSED_CM2 = -0.03  # the folds pressed together (a negative rest gap)
PRESSURE_PER_OCTAVE = 1.4
PRESSURE_LAG_S = 0.06

# The tension x pressure grid F0 is measured on (an /ɑ/).
GRID_Q = (0.4, 0.55, 0.75, 1.0, 1.3, 1.7, 2.2, 2.8, 3.5)
GRID_PA = (600.0, 1000.0, 1600.0)


@dataclass(frozen=True)
class Note:
    midi: float
    beats: float


@dataclass(frozen=True)
class Singer:
    speaker: speech.Speaker
    pressure_pa: float = 900.0  # at the phrase's middle note


def _grid_path(sp: speech.Speaker):
    return speech.CACHE / f"f0grid_{sp.name}_{speech._code_key(sp)}.json"


def _grid_point(args: tuple[str, float, float]) -> float:
    name, qv, pa = args
    sp = speech.SPEAKERS[name]
    m = int(0.42 * sim.CONTROL_HZ) + 1
    a = np.tile(tract.area_cm2(sp.voice.tract, *tract.VOWEL_Q["ɑ"]), (m, 1))
    lung = pa * np.minimum(np.arange(m) / 40.0, 1.0)
    ctl = sim.Controls(a, np.zeros(m), np.full(m, sp.rest_cm2), np.full(m, qv), lung)
    r = sim.simulate(sp.voice, ctl)
    fs = sp.voice.fs_sim
    seg = r["glottal_flow"][int(0.25 * fs) :]
    if np.ptp(seg) < 2e-6:  # not phonating
        return float("nan")
    return speech.measure_f0(seg, fs, lo=50.0, hi=1200.0)


def f0_grid(sp: speech.Speaker, workers: int = 1) -> np.ndarray:
    """F0 (Hz) over GRID_Q x GRID_PA on a held /ɑ/, nan where the folds don't phonate; cached."""
    path = _grid_path(sp)
    if path.exists():
        return np.array(json.loads(path.read_text())["f0"], dtype=float)
    jobs = [(sp.name, qv, pa) for qv in GRID_Q for pa in GRID_PA]
    if workers > 1:
        from concurrent.futures import ProcessPoolExecutor

        with ProcessPoolExecutor(max_workers=workers) as ex:
            vals = list(ex.map(_grid_point, jobs))
    else:
        vals = [_grid_point(j) for j in jobs]
    f0 = np.array(vals).reshape(len(GRID_Q), len(GRID_PA))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"q": GRID_Q, "pa": GRID_PA, "f0": f0.tolist()}, indent=1))
    return f0


def q_for(sp: speech.Speaker, f0_hz: np.ndarray, pa: np.ndarray) -> np.ndarray:
    """The tension that gives f0 at pressure pa: log-log in Q at each grid pressure, then linear
    in pressure between them (held at the grid's ends)."""
    grid = f0_grid(sp)
    lq = np.log(np.asarray(GRID_Q))
    lf = np.log(np.asarray(f0_hz, dtype=float))
    per_p = []
    for k in range(len(GRID_PA)):
        col = grid[:, k]
        keep, last = [], 0.0  # the rising part only (a fold past its range drops an octave)
        for j, v in enumerate(col):
            if np.isfinite(v) and v > last * 1.02:
                keep.append(j)
                last = v
            elif np.isfinite(v) and v < last:
                break
        x, y = np.log(col[keep]), lq[keep]
        q = np.interp(lf, x, y)
        hi = lf > x[-1]
        q[hi] = y[-1] + (lf[hi] - x[-1]) * (y[-1] - y[-2]) / (x[-1] - x[-2])
        lo = lf < x[0]
        q[lo] = y[0] + (lf[lo] - x[0]) * (y[1] - y[0]) / (x[1] - x[0])
        per_p.append(q)
    per_p = np.array(per_p)  # (P, n)
    pa = np.clip(np.asarray(pa, dtype=float), GRID_PA[0], GRID_PA[-1])
    out = np.empty(lf.size)
    for i in range(lf.size):
        out[i] = np.interp(pa[i], GRID_PA, per_p[:, i])
    return np.exp(out)


def _second_order(x: np.ndarray, omega: float, zeta: float, fs: float) -> np.ndarray:
    """x through omega^2 / (s^2 + 2 zeta omega s + omega^2) (bilinear), started at rest on x[0]."""
    b, a = signal.bilinear([omega * omega], [1.0, 2 * zeta * omega, omega * omega], fs)
    zi = signal.lfilter_zi(b, a) * x[0]
    return signal.lfilter(b, a, x, zi=zi)[0]


@dataclass
class Performance:
    t: np.ndarray  # control frames
    cents: np.ndarray  # intended F0, MIDI x 100
    lung_pa: np.ndarray
    rest_cm2: np.ndarray
    onsets_s: list[float]
    ends_s: list[float]
    sound_ends_s: list[float] | None = None  # where each note stops sounding (staccato)
    q1: np.ndarray | None = None  # the vowel per frame (formant tuning); None: the vowel's own
    q2: np.ndarray | None = None


LEAD_S, TAIL_S = 0.15, 0.35


def perform(
    singer: Singer,
    notes: list[Note],
    bpm: float,
    technique: str,
    seed: int = 1,
    tuning: bool = True,
    vowel: str = "ɑ",
) -> Performance:
    """``tuning``: the singer shades the vowel per note so no low harmonic sits on a formant
    (``tuned_vowels``); off, the vowel is held as is."""
    if technique not in TECHNIQUES:
        raise ValueError(f"unknown technique {technique!r}")
    sp = singer.speaker
    fs = sim.CONTROL_HZ
    beat = 60.0 / bpm
    onsets, ends, t0 = [], [], LEAD_S
    for n in notes:
        onsets.append(t0)
        t0 += n.beats * beat
        ends.append(t0)
    total = t0 + TAIL_S
    m = int(round(total * fs)) + 1
    t = np.arange(m) / fs
    idx = np.clip(np.searchsorted(np.array(onsets), t, side="right") - 1, 0, len(notes) - 1)
    mid = np.array([n.midi for n in notes])
    melody = mid[idx] * 100.0
    g = np.random.default_rng([seed, 0x5146])
    # The pitch path.
    if technique == "portamento":
        path = melody.copy()
        for k in range(1, len(notes)):
            jump = abs(mid[k] - mid[k - 1])
            if jump == 0:
                continue
            dur = float(np.clip(jump / PORTAMENTO_ST_PER_S, PORTAMENTO_MIN_S, PORTAMENTO_MAX_S))
            a = onsets[k] - PORTAMENTO_LEAD * dur
            s = np.clip((t - a) / dur, 0.0, 1.0)
            w = 0.5 - 0.5 * np.cos(np.pi * s)  # eased ends, the middle linear-ish
            sel = (t >= a) & (t < onsets[k] + (1 - PORTAMENTO_LEAD) * dur)
            path[sel] = (mid[k - 1] + (mid[k] - mid[k - 1]) * w[sel]) * 100.0
        cents = path
    else:
        os_ = _second_order(melody, *OVERSHOOT, fs)
        prep = _second_order(melody[::-1], *PREPARATION, fs)[::-1]
        cents = os_ + prep - melody
        if technique == "scoop":
            for k, on in enumerate(onsets):
                s = np.clip((t - on) / SCOOP_S, 0.0, 1.0)
                sel = (t >= on) & (t < on + SCOOP_S)
                cents[sel] = mid[k] * 100.0 - SCOOP_CENTS * (1 - np.sin(0.5 * np.pi * s[sel]))
    # Vibrato (grown in at each note), fine fluctuation.
    if technique not in ("straight", "staccato"):
        since = t - np.array(onsets)[idx]
        grow = np.clip(since / VIBRATO_ONSET_S, 0.0, 1.0) ** 2
        phase = 2 * np.pi * VIBRATO_HZ * t + g.uniform(0, 2 * np.pi)
        cents = cents + VIBRATO_CENTS * grow * np.sin(phase)
    fine = signal.lfilter(*signal.butter(1, FINE_CUTOFF_HZ, fs=fs), g.standard_normal(m))
    cents = cents + FINE_CENTS_RMS * fine / max(np.std(fine), 1e-12)
    # Breath: with pitch, an arch over the phrase, lagged; on before, off after.
    centre = 0.5 * (mid.max() + mid.min())
    p_note = singer.pressure_pa * PRESSURE_PER_OCTAVE ** ((mid[idx] - centre) / 12.0)
    u = np.clip((t - onsets[0]) / (ends[-1] - onsets[0]), 0, 1)
    p_note *= 0.9 + 0.15 * np.sin(np.pi * u)
    p_note = signal.lfilter(*signal.butter(1, 1 / (2 * np.pi * PRESSURE_LAG_S), fs=fs), p_note,
                            zi=[p_note[0]])[0]  # fmt: skip
    on = speech._cos_step(t, onsets[0] - 0.08, onsets[0])
    off = 1.0 - speech._cos_step(t, ends[-1], ends[-1] + 0.15)
    lung = p_note * on * off
    # The glottis.
    rest = np.full(m, sp.rest_cm2)
    for k in range(len(notes)):
        if technique == "glottal" and k > 0:
            rest = _hold(rest, t, onsets[k] - GLOTTAL_STOP_S / 2, GLOTTAL_STOP_S, PRESSED_CM2)
        elif technique == "aspirated" and k > 0:
            rest = _hold(rest, t, onsets[k] - ASPIRATE_S / 2, ASPIRATE_S, sp.abducted_cm2 * 0.5)
        elif technique == "staccato":
            dur = ends[k] - onsets[k]
            gap0 = onsets[k] + STACCATO_SHARE * dur
            rest = _hold(rest, t, gap0, ends[k] - gap0, STACCATO_PRESSED_CM2)
            if k < len(notes) - 1:
                w = speech._cos_step(t, gap0 - 0.015, gap0) * (
                    1 - speech._cos_step(t, ends[k] - 0.02, ends[k])
                )
                lung = lung * (1 - (1 - STACCATO_BREATH) * w)
    rest = rest + (sp.abducted_cm2 - rest) * speech._cos_step(t, ends[-1], ends[-1] + 0.15)
    q1 = q2 = None
    if tuning:
        shades = tuned_vowels(sp, [n.midi for n in notes], vowel)
        q1 = np.full(m, shades[0][0])
        q2 = np.full(m, shades[0][1])
        for k in range(1, len(notes)):  # each change over 80 ms around the note's start
            w = speech._cos_step(t, onsets[k] - 0.06, onsets[k] + 0.02)
            q1 = q1 + (shades[k][0] - shades[k - 1][0]) * w
            q2 = q2 + (shades[k][1] - shades[k - 1][1]) * w
    sound_ends = list(ends)
    if technique == "staccato":
        sound_ends = [on + STACCATO_SHARE * (en - on) for on, en in zip(onsets, ends, strict=True)]
    return Performance(t, cents, lung, rest, onsets, ends, sound_ends, q1, q2)


def _hold(rest: np.ndarray, t: np.ndarray, t0: float, dur: float, value: float, ramp=0.012):
    """The rest area moved to value over [t0, t0 + dur], with raised-cosine ramps."""
    w = speech._cos_step(t, t0 - ramp, t0) * (1 - speech._cos_step(t, t0 + dur, t0 + dur + ramp))
    return rest + (value - rest) * w


def controls(
    singer: Singer, perf: Performance, vowel: str = "ɑ", seed: int = 1, correction=None
) -> sim.Controls:
    """``correction``: cents added to the intent before it becomes tension (a rehearsal's)."""
    sp = singer.speaker
    m = perf.t.size
    if perf.q1 is None:
        a = np.tile(tract.area_cm2(sp.voice.tract, *tract.VOWEL_Q[vowel]), (m, 1))
    else:
        g = sp.voice.tract
        a = np.array([tract.area_cm2(g, x, y) for x, y in zip(perf.q1, perf.q2, strict=True)])
    cents = perf.cents if correction is None else perf.cents + correction
    f0 = 440.0 * 2.0 ** ((cents / 100.0 - 69.0) / 12.0)
    q = q_for(sp, f0, np.maximum(perf.lung_pa, GRID_PA[0]))
    return sim.Controls(a, np.zeros(m), perf.rest_cm2, q, perf.lung_pa, seed=seed)


REHEARSAL_SPAN = (0.3, 0.8)  # the share of each note's sounding part a rehearsal listens to
REHEARSAL_RAMP_S = 0.04


def sing(
    singer: Singer,
    notes: list[Note],
    bpm: float,
    technique: str,
    seed: int = 1,
    rehearsals: int = 1,
    tuning: bool = True,
) -> dict:
    """Sings the phrase. ``rehearsals``: passes sung first and listened to: each note's pitch
    error (the median over the middle of its sounding part, REHEARSAL_SPAN) is taken off its
    tension for the next, as a singer re-tunes each note by ear (a smoothed error over the whole
    take smeared staccato's onsets and gaps into the notes). The returned take is the last."""
    perf = perform(singer, notes, bpm, technique, seed, tuning=tuning)
    fs = singer.speaker.voice.fs_sim
    corr = np.zeros(perf.t.size)
    for _ in range(rehearsals):
        r = sim.simulate(singer.speaker.voice, controls(singer, perf, seed=seed, correction=corr))
        real = realized_cents(r["glottal_flow"], fs, perf.t)
        steps = []
        for on, se in zip(perf.onsets_s, perf.sound_ends_s, strict=True):
            a, b = on + REHEARSAL_SPAN[0] * (se - on), on + REHEARSAL_SPAN[1] * (se - on)
            sel = (perf.t >= a) & (perf.t < b) & np.isfinite(real)
            e = real[sel] - perf.cents[sel]
            e = e[np.abs(e) < 400.0]  # a break or an onset glitch isn't the note
            steps.append(float(np.median(e)) if e.size > 5 else 0.0)
        step = np.full(perf.t.size, steps[0])
        for k in range(1, len(steps)):
            on = perf.onsets_s[k]
            w = speech._cos_step(perf.t, on - REHEARSAL_RAMP_S / 2, on + REHEARSAL_RAMP_S / 2)
            step = step + (steps[k] - steps[k - 1]) * w
        corr -= step
    r = sim.simulate(singer.speaker.voice, controls(singer, perf, seed=seed, correction=corr))
    r["correction_cents"] = corr
    gcd = math.gcd(48_000, fs)
    r["audio48"] = signal.resample_poly(r["radiated"], 48_000 // gcd, fs // gcd)
    r["perf"] = perf
    r["fs"] = fs
    return r


def realized_cents(flow: np.ndarray, fs: float, t_ctrl: np.ndarray) -> np.ndarray:
    """The F0 the folds actually made (MIDI x 100) at the control frames, from the glottal
    flow's cycle lengths (rising crossings of its running mean); nan where silent."""
    x = flow - signal.sosfiltfilt(signal.butter(2, 40.0, fs=fs, output="sos"), flow)
    up = np.where((x[:-1] < 0) & (x[1:] >= 0))[0]
    if up.size < 3:
        return np.full(t_ctrl.size, np.nan)
    tc = (up + x[up] / (x[up] - x[up + 1])) / fs  # sub-sample crossings
    per = np.diff(tc)
    mid = 0.5 * (tc[1:] + tc[:-1])
    f = 1.0 / per
    ok = (f > 50) & (f < 1500)
    cents = 100 * (69 + 12 * np.log2(f[ok] / 440.0))
    out = np.interp(t_ctrl, mid[ok], cents, left=np.nan, right=np.nan)
    gap = np.interp(t_ctrl, mid[ok], np.r_[0, np.diff(mid[ok])], left=1, right=1)
    out[gap > 0.03] = np.nan
    return out


# --- formant tuning ------------------------------------------------------------------------
# Vowel modification (Sundberg, "The Science of the Singing Voice" 1987, ch. 6; Joliveau, Smith
# & Wolfe, JASA 116, 2004). On the model the folds can't hold some pitches on a given vowel:
# where a low harmonic meets a formant they lock just below it or jump past it (a voice break;
# Titze, "Nonlinear source-filter coupling in phonation: theory", JASA 123, 2008). In the
# phrase, 2026-11-29: the female D4 sang 100 cents flat (275 Hz, twice), her C5 165 flat, the
# male B3 100 flat, through a rehearsal. Predicting the bands from the formants failed (the open
# glottis moves them; they have hysteresis), so the singer learns them: for each vowel shade a
# slow glide up and one down on the coupled model (``stability_map``), and each note is sung on
# the least-changed shade that holds it with room for the vibrato.
SHADES = tuple((d1, d2) for d1 in (0.0, -0.75, 0.75) for d2 in (0.0, -0.75, 0.75))
MAP_RANGE = {"male": (45.0, 64.0), "female": (57.0, 76.0)}  # MIDI, the glides' span
MAP_SECONDS = 4.0
MAP_PA = 1000.0
STABLE_CENTS = 30.0  # the folds within this of the glide's intent count as holding the pitch
MARGIN_CENTS = 50.0  # a note needs the band +- this to be held (vibrato +-45 c)


def _glide(args: tuple[str, str, float, float, bool]) -> list[float]:
    name, vowel, d1, d2, up = args
    sp = speech.SPEAKERS[name]
    lo, hi = MAP_RANGE[name]
    m = int((MAP_SECONDS + 0.4) * sim.CONTROL_HZ) + 1
    t = np.arange(m) / sim.CONTROL_HZ
    u = np.clip((t - 0.2) / MAP_SECONDS, 0.0, 1.0)
    midi = lo + (hi - lo) * (u if up else 1.0 - u)
    f0 = 440.0 * 2 ** ((midi - 69.0) / 12.0)
    pa = MAP_PA * np.minimum(t / 0.08, 1.0)
    q = q_for(sp, f0, np.full(m, MAP_PA))
    q10, q20 = tract.VOWEL_Q[vowel]
    a = np.tile(tract.area_cm2(sp.voice.tract, q10 + d1, q20 + d2), (m, 1))
    r = sim.simulate(sp.voice, sim.Controls(a, np.zeros(m), np.full(m, sp.rest_cm2), q, pa))
    real = realized_cents(r["glottal_flow"], sp.voice.fs_sim, t)
    dev = np.abs(real - 100 * midi)
    ok = (dev < STABLE_CENTS) & (t > 0.3) & (t < MAP_SECONDS + 0.1)
    grid = np.arange(lo * 100, hi * 100 + 1, 10.0)
    held = np.zeros(grid.size, dtype=bool)
    for j, c in enumerate(grid):
        near = np.abs(100 * midi - c) < 5.0
        held[j] = bool(near.any() and ok[near].mean() > 0.5)
    return held.tolist()


def stability_map(sp: speech.Speaker, vowel: str = "ɑ", workers: int = 1) -> dict:
    """{'grid': cents, 'held': {shade index: bool per grid point}}: where each shade of the vowel
    holds the pitch on the way up and on the way down; cached in cache/voice/."""
    path = speech.CACHE / f"stability_{sp.name}_{vowel}_{speech._code_key(sp)}.json"
    if path.exists():
        return json.loads(path.read_text())
    jobs = [(sp.name, vowel, d1, d2, up) for d1, d2 in SHADES for up in (True, False)]
    if workers > 1:
        from concurrent.futures import ProcessPoolExecutor

        with ProcessPoolExecutor(max_workers=workers) as ex:
            res = list(ex.map(_glide, jobs))
    else:
        res = [_glide(j) for j in jobs]
    lo, hi = MAP_RANGE[sp.name]
    out = {
        "grid": np.arange(lo * 100, hi * 100 + 1, 10.0).tolist(),
        "shades": [list(x) for x in SHADES],
        "held": [np.logical_and(res[2 * k], res[2 * k + 1]).tolist() for k in range(len(SHADES))],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out))
    return out


def tuned_vowels(
    sp: speech.Speaker, midis: list[float], vowel: str = "ɑ"
) -> list[tuple[float, float]]:
    """Per note the vowel [q1, q2] the singer sings it on: the least-changed shade whose band
    around the note (+- MARGIN_CENTS) holds; failing all, the one holding most of it."""
    smap = stability_map(sp, vowel)
    grid = np.asarray(smap["grid"])
    held = np.asarray(smap["held"], dtype=bool)
    q10, q20 = tract.VOWEL_Q[vowel]
    out = []
    for midi in midis:
        band = np.abs(grid - 100 * midi) <= MARGIN_CENTS
        best = None
        for k, (d1, d2) in enumerate(smap["shades"]):
            share = held[k, band].mean() if band.any() else 1.0
            cost = (1.0 - share) * 10 + d1 * d1 + d2 * d2
            if best is None or cost < best[0]:
                best = (cost, d1, d2)
        out.append((q10 + best[1], q20 + best[2]))
    return out
