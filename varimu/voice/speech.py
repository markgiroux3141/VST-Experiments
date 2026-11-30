"""The speaker: phonemes to articulation (docs/VOICE_PLAN.md, "The speaker").

A phrase is a list of phonemes (IPA, one token each: vowels, diphthongs as one token "aɪ",
consonants). The speaker turns it into control tracks for ``sim.simulate``, the way Story's
TubeTalker does (Story 2005, 2013):

- **The vowel substrate** [q1, q2] moves smoothly from vowel target to vowel target, straight
  through the consonants between them (so a consonant is made on the vowels around it). A
  vowel holds its target over its middle; a diphthong glides between its two; [r], [l], [w],
  [j] pull the substrate toward their own vowels.
- **Consonants** are Story's superposition functions switched in and out by their magnitude
  (a raised cosine in, a hold, out): a stop closes in CLOSE_S and releases in RELEASE_S.
- **The velum** opens for a nasal (its Table I port area), early and slowly (VELUM_S).
- **The glottis**: its rest area is the modal one, abducted for voiceless sounds: through a
  voiceless fricative and [h]; for a voiceless stop it opens through the closure and peaks at
  the release, then closes over the aspiration (VOT_S).
- **Breath**: the lungs' pressure builds before the first sound, falls ~10 % over the phrase
  (declination) and goes after the last.
- **Pitch**: F0 from the speaker's habitual F0 with declination and a final fall, a slow
  random wander; turned into the folds' Q through a measured table (``f0_table``).

Timing values are provisional, model knowledge (orders of magnitude after Klatt, "Linguistic
uses of segmental duration in English", JASA 59, 1976, and Löfqvist's glottal abduction
studies), unless said.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy import signal

from . import sim, tract
from .tract import CONSONANT_Q, CONSONANTS, VOWEL_Q, Constriction

REPO = Path(__file__).resolve().parents[2]
CACHE = REPO / "cache" / "voice"

DIPHTHONGS = {
    "aɪ": ("ɑ", "i"),
    "aʊ": ("ɑ", "u"),
    "eɪ": ("e", "ɪ"),
    "oʊ": ("o", "ʊ"),
    "ɔɪ": ("ɔ", "i"),
}
R_COLORED = {"ɝ", "ɚ"}

# Durations (s), when a phoneme has none.
VOWEL_S = 0.16
DIPHTHONG_S = 0.24
STOP_S = 0.07  # the closure
NASAL_S = 0.07
FRICATIVE_S = 0.11
APPROX_S = 0.06
H_S = 0.08
# Gestures.
CLOSE_S = 0.025
RELEASE_S = 0.035  # the area then grows ~50-150 cm^2/s (Stevens 1998 ch. 7's order)
FRIC_RAMP_S = 0.03
APPROX_RAMP_S = 0.05
VELUM_S = 0.06
ABDUCT_S = 0.04
VOT_S = 0.06
BREATH_ON_S = 0.06
BREATH_OFF_S = 0.12
LEAD_S = 0.10  # silence before the phrase
TAIL_S = 0.15


@dataclass(frozen=True)
class Speaker:
    """A voice and how it speaks: habitual F0, lungs, the modal and abducted glottis."""

    name: str
    voice: sim.Voice
    f0_hz: float
    lung_pa: float = 800.0
    rest_cm2: float = 0.05  # each mass' rest area in modal voice (IF72's 0.05 cm^2)
    abducted_cm2: float = 0.4  # voiceless fricatives, [h], an aspirated release (at 0.25 the
    # folds still fluttered through [h], louder than the vowel)
    wander: float = 0.006  # F0's slow random wander, relative rms


# Habitual F0s: the Hillenbrand et al. (1995) talkers' means (reference.py, ``f0_means``).
MALE = Speaker("male", sim.Voice("male", tract.MALE, sim.MALE_FOLDS, 120_000, 0.0), 131.0)
# The female glottis: provisional, model knowledge. No posterior chink for now, though most
# women phonate with one (Hanson 1997, JASA 101): at 0.03 cm^2 its DC leak left her vowel 11.6
# dB under the male's and a final /d/'s release 8 dB over her vowel (it keeps filling the shut
# mouth); at 0.005 the release was still -5 dB; at 0 her vowel is -1.9 dB re the male's and the
# release -12 dB, inside Hillenbrand's women's -10 to -16 (2026-11-29; VOICE_PLAN.md "Open").
# The membranous rest area 0.02 cm^2: at IF72's 0.05 scaled by length (0.031) the
# shorter folds don't oscillate above Q ~0.9 at 800 Pa (2026-11-29); at 0.02 they phonate
# from Q 0.6 to 2 with closure, 220 Hz at Q ~0.92, 137 cm^3/s AC flow.
FEMALE = Speaker(
    "female",
    sim.Voice("female", tract.FEMALE, sim.FEMALE_FOLDS, 144_000, 0.0),
    220.0,
    rest_cm2=0.02,
    abducted_cm2=0.3,
)
SPEAKERS = {"male": MALE, "female": FEMALE}


@dataclass(frozen=True)
class Phone:
    """One phoneme with its duration (s); ``stress`` lengthens a vowel and lifts its F0."""

    sym: str
    dur_s: float
    stress: bool = False


def kind(sym: str) -> str:
    if sym in DIPHTHONGS:
        return "diphthong"
    if sym in VOWEL_Q or sym in R_COLORED:
        return "vowel"
    if sym in CONSONANTS:
        return CONSONANTS[sym].manner
    raise ValueError(f"unknown phoneme {sym!r}")


def default_dur(sym: str) -> float:
    return {
        "diphthong": DIPHTHONG_S,
        "vowel": VOWEL_S,
        "stop": STOP_S,
        "nasal": NASAL_S,
        "fricative": FRICATIVE_S,
        "approximant": APPROX_S,
        "glottal": H_S,
    }[kind(sym)]


def parse(text: str) -> list[Phone]:
    """'h ˈɛ l oʊ' -> phones; a token may carry ':seconds' ('i:0.3'), 'ˈ' marks stress."""
    out = []
    for tok in text.split():
        stress = tok.startswith("ˈ")
        tok = tok.lstrip("ˈ")
        dur = None
        if ":" in tok:
            tok, d = tok.split(":")
            dur = float(d)
        if dur is None:
            dur = default_dur(tok) * (1.3 if stress else 1.0)
        out.append(Phone(tok, dur, stress))
    return out


def _cos_step(t: np.ndarray, t0: float, t1: float) -> np.ndarray:
    """0 before t0, 1 after t1, a raised cosine between."""
    if t1 <= t0:
        return (t >= t0).astype(float)
    s = np.clip((t - t0) / (t1 - t0), 0.0, 1.0)
    return 0.5 - 0.5 * np.cos(np.pi * s)


def _pulse(t, a0, a1, b0, b1):
    """Up over [a0, a1], held, down over [b0, b1]."""
    return _cos_step(t, a0, a1) * (1.0 - _cos_step(t, b0, b1))


@dataclass
class Plan:
    """What the speaker does, at CONTROL_HZ: the tracks, plus each phone's interval."""

    t: np.ndarray
    q1: np.ndarray
    q2: np.ndarray
    acts: list[tuple[Constriction, np.ndarray]]
    port_cm2: np.ndarray
    rest_cm2: np.ndarray
    lung_pa: np.ndarray
    f0_hz: np.ndarray
    intervals: list[tuple[str, float, float]] = field(default_factory=list)


def plan(sp: Speaker, phones: list[Phone], seed: int = 1, f0_scale: float = 1.0) -> Plan:
    t_total = LEAD_S + sum(p.dur_s for p in phones) + TAIL_S
    m = int(round(t_total * sim.CONTROL_HZ)) + 1
    t = np.arange(m) / sim.CONTROL_HZ
    # Intervals.
    intervals, t0 = [], LEAD_S
    for ph in phones:
        intervals.append((ph.sym, t0, t0 + ph.dur_s))
        t0 += ph.dur_s
    t_end = t0
    # The substrate's targets: (time, q1, q2).
    targets = []
    for ph, (_, a, b) in zip(phones, intervals, strict=True):
        k = kind(ph.sym)
        if k == "vowel":
            q = VOWEL_Q.get(ph.sym, VOWEL_Q["ə"]) if ph.sym not in R_COLORED else CONSONANT_Q["r"]
            targets += [(a + 0.3 * (b - a), *q), (a + 0.7 * (b - a), *q)]
        elif k == "diphthong":
            v1, v2 = DIPHTHONGS[ph.sym]
            targets += [(a + 0.2 * (b - a), *VOWEL_Q[v1]), (a + 0.9 * (b - a), *VOWEL_Q[v2])]
        elif ph.sym in CONSONANT_Q:
            targets.append((0.5 * (a + b), *CONSONANT_Q[ph.sym]))
    if not targets:
        targets = [(t_end / 2, 0.0, 0.0)]
    tt = np.array([x[0] for x in targets])
    # Between targets a smooth (cosine) path; held before the first and after the last.
    q1 = np.empty(m)
    q2 = np.empty(m)
    for arr, col in ((q1, 1), (q2, 2)):
        vals = np.array([x[col] for x in targets])
        idx = np.clip(np.searchsorted(tt, t) - 1, 0, len(tt) - 1)
        nxt = np.minimum(idx + 1, len(tt) - 1)
        span = np.maximum(tt[nxt] - tt[idx], 1e-9)
        s = np.clip((t - tt[idx]) / span, 0.0, 1.0)
        w = 0.5 - 0.5 * np.cos(np.pi * s)
        arr[:] = vals[idx] + (vals[nxt] - vals[idx]) * w
        arr[t < tt[0]] = vals[0]
    # Constrictions, the velum, the glottis.
    acts: list[tuple[Constriction, np.ndarray]] = []
    port = np.zeros(m)
    abduct = np.zeros(m)
    for ph, (_, a, b) in zip(phones, intervals, strict=True):
        k = kind(ph.sym)
        if ph.sym in R_COLORED:
            for c in CONSONANTS["r"].constrictions:
                acts.append(
                    (c, _pulse(t, a - APPROX_RAMP_S, a + 0.02, b - 0.02, b + APPROX_RAMP_S))
                )
            continue
        if k in ("vowel", "diphthong"):
            continue
        cons = CONSONANTS[ph.sym]
        if k == "stop" or k == "nasal":
            act = _pulse(t, a - CLOSE_S, a, b, b + RELEASE_S)
        elif k == "fricative":
            act = _pulse(t, a - FRIC_RAMP_S, a, b, b + FRIC_RAMP_S)
        else:
            act = _pulse(t, a - APPROX_RAMP_S, a, b, b + APPROX_RAMP_S)
        for c in cons.constrictions:
            acts.append((c, act))
        if cons.nasal_cm2 > 0:
            port = np.maximum(port, cons.nasal_cm2 * _pulse(t, a - VELUM_S, a, b, b + VELUM_S))
        if not cons.voiced:
            if k == "stop":  # open through the closure, peak at the release, close over VOT
                g = _pulse(t, a, b, b + 0.01, b + VOT_S)
            else:
                g = _pulse(
                    t, a - ABDUCT_S / 2, a + ABDUCT_S / 2, b - ABDUCT_S / 2, b + ABDUCT_S / 2
                )
            abduct = np.maximum(abduct, g)
    rest = sp.rest_cm2 + (sp.abducted_cm2 - sp.rest_cm2) * abduct
    # Breath: on before the first phone, declining, off after the last; a phrase-final
    # obstruent is made on the falling breath (else its closure holds the full lungs and the
    # release snaps: 2026-11-29, +19 dB over the vowel).
    t_off = t_end
    if kind(phones[-1].sym) in ("stop", "fricative"):
        t_off = intervals[-1][1]
    lung = sp.lung_pa * _pulse(t, LEAD_S - BREATH_ON_S, LEAD_S, t_off, t_off + BREATH_OFF_S)
    lung *= 1.0 - 0.1 * np.clip((t - LEAD_S) / max(t_end - LEAD_S, 1e-9), 0, 1)
    # Breathe out at the end: the folds part as the pressure goes.
    rest = rest + (sp.abducted_cm2 - rest) * _cos_step(t, t_end, t_end + BREATH_OFF_S)
    # Pitch: declination, a final fall, stress lifts, a slow wander.
    u = np.clip((t - LEAD_S) / max(t_end - LEAD_S, 1e-9), 0, 1)
    f0 = sp.f0_hz * f0_scale * (1.08 - 0.12 * u) * (1.0 - 0.1 * _cos_step(t, t_end - 0.25, t_end))
    for ph, (_, a, b) in zip(phones, intervals, strict=True):
        if ph.stress:
            f0 *= 1.0 + 0.1 * _pulse(t, a - 0.05, a + 0.05, b - 0.05, b + 0.05)
    g = np.random.default_rng([seed, 0xF0])
    wander = signal.sosfiltfilt(
        signal.butter(2, 4.0, fs=sim.CONTROL_HZ, output="sos"), g.standard_normal(m)
    )
    wander *= sp.wander / max(np.std(wander), 1e-12)
    f0 *= 1.0 + wander
    return Plan(t, q1, q2, acts, port, rest, lung, f0, intervals)


def controls(sp: Speaker, pl: Plan, seed: int = 1) -> sim.Controls:
    g = sp.voice.tract
    m = pl.t.size
    areas = np.empty((m, tract.N_SECTIONS))
    for i in range(m):
        cs = tuple((c, float(a[i])) for c, a in pl.acts if a[i] > 1e-4)
        areas[i] = tract.area_cm2(g, pl.q1[i], pl.q2[i], cs)
    qq = q_for_f0(sp, pl.f0_hz)
    return sim.Controls(areas, pl.port_cm2, pl.rest_cm2, qq, pl.lung_pa, seed=seed)


# --- F0 <-> Q ------------------------------------------------------------------------------
F0_TABLE_Q = (0.6, 0.8, 1.0, 1.25, 1.5, 1.8, 2.2, 2.7)


def _code_key(sp: Speaker) -> str:
    h = hashlib.sha256()
    for f in ("sim.py", "tract.py"):
        h.update((Path(__file__).parent / f).read_bytes().replace(b"\r\n", b"\n"))
    h.update(repr((sp.voice, sp.rest_cm2, sp.lung_pa)).encode())
    return h.hexdigest()[:16]


def measure_f0(x: np.ndarray, fs: float, lo: float = 50.0, hi: float = 600.0) -> float:
    """A steady excerpt's F0 by autocorrelation (parabolic peak)."""
    x = x - x.mean()
    r = np.correlate(x, x, "full")[x.size - 1 :]
    a, b = int(fs / hi), int(fs / lo)
    k = a + int(np.argmax(r[a:b]))
    if 0 < k < r.size - 1:
        y0, y1, y2 = r[k - 1], r[k], r[k + 1]
        k = k + 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2)
    return fs / k


def f0_table(sp: Speaker) -> tuple[np.ndarray, np.ndarray]:
    """(Q, F0) on a held schwa at the speaker's lung pressure, cached in cache/voice/."""
    path = CACHE / f"f0_{sp.name}_{_code_key(sp)}.json"
    if path.exists():
        d = json.loads(path.read_text())
        return np.array(d["q"]), np.array(d["f0"])
    f0s = []
    m = int(0.45 * sim.CONTROL_HZ) + 1
    a = np.tile(tract.area_cm2(sp.voice.tract, 0.0, 0.0), (m, 1))
    lung = sp.lung_pa * np.minimum(np.arange(m) / 40.0, 1.0)
    for qv in F0_TABLE_Q:
        ctl = sim.Controls(a, np.zeros(m), np.full(m, sp.rest_cm2), np.full(m, qv), lung)
        r = sim.simulate(sp.voice, ctl)
        fs = sp.voice.fs_sim
        seg = r["glottal_flow"][int(0.25 * fs) :]
        f0s.append(measure_f0(seg, fs) if np.ptp(seg) > 1e-6 else float("nan"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"q": list(F0_TABLE_Q), "f0": f0s}, indent=1))
    return np.array(F0_TABLE_Q), np.array(f0s)


def q_for_f0(sp: Speaker, f0_hz: np.ndarray) -> np.ndarray:
    qs, f0s = f0_table(sp)
    ok = np.isfinite(f0s)
    qs, f0s = qs[ok], f0s[ok]
    order = np.argsort(f0s)
    # log-log interpolation, extrapolated linearly in the logs at the ends
    lf, lq = np.log(f0s[order]), np.log(qs[order])
    x = np.log(np.asarray(f0_hz))
    y = np.interp(x, lf, lq)
    lo, hi = x < lf[0], x > lf[-1]
    y[lo] = lq[0] + (x[lo] - lf[0]) * (lq[1] - lq[0]) / (lf[1] - lf[0])
    y[hi] = lq[-1] + (x[hi] - lf[-1]) * (lq[-1] - lq[-2]) / (lf[-1] - lf[-2])
    return np.exp(y)


def say(sp: Speaker, text: str | list[Phone], seed: int = 1, f0_scale: float = 1.0) -> dict:
    """Speaks a phrase. Returns the simulation's outputs plus 'plan', 'fs' and 'audio48' (the
    radiated pressure at 48 kHz)."""
    phones = parse(text) if isinstance(text, str) else text
    pl = plan(sp, phones, seed=seed, f0_scale=f0_scale)
    ctl = controls(sp, pl, seed=seed)
    r = sim.simulate(sp.voice, ctl)
    fs = sp.voice.fs_sim
    gcd = math.gcd(48_000, fs)
    r["audio48"] = signal.resample_poly(r["radiated"], 48_000 // gcd, fs // gcd)
    r["plan"] = pl
    r["fs"] = fs
    return r
