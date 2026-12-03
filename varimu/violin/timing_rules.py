"""Rubato rules (VN5b, docs/VIOLIN_PLAN.md "Timing rules"): each note's length from the score's
structure, as a few weighted features of the KTH rule system's kind, fitted on a recording and
applied to any piece.

A performance's timing is the score's note values at one tempo times exp(deviation) per note, the
deviation (natural log of the IOI's ratio to its nominal) a sum of features x weights. The
features keep their sources' shapes and units: the KTH rules (Friberg 1991, Computer Music
Journal 15(2), "Generative rules for music performance", rules quoted from its pages 57-62 at
k = 1, msec turned into a share of the note's nominal length at the piece's tempo), the final
ritardando (Friberg & Sundberg 1999, JASA 105(3) 1469-1484, Eqs. 2 and 4: v(x) = [1 + (v_end^q
- 1) x]^(1/q), q 3, from at least 1.3 s before the last note), the phrase arch (Todd 1992, the
arch ``score.tempo_arch`` had), and the violin's own (a shift takes time). Each feature's weight
is then a KTH "k": 1 is the rule's default, set by its authors' listening; the weights fitted to
a player are his.

The features per note (``features``):
- ``contrast``: Durational Contrast (DDC 1): notes of 30-600 ms shortened by the breakpoints
  (30, 0), (200, -16.5), (400, -10.5), (600, 0) msec;
- ``leap``: Leap Tone Duration (GMI 1B), singular leaps only (preceded and followed by a
  repetition or a step): the leap's first tone +4.2 sqrt(N) msec, its target -4.2 sqrt(N)
  (ascending) or -2.4 sqrt(N) (descending), N the leap in semitones (at most 9 counted);
- ``uphill``: Faster Uphill (GMI 1C): -2 msec where the previous tone is lower and the next
  higher (and the first tone of an ascending series);
- ``charge``: Melodic Charge (DPC 2A): +(2/3) C_mel percent, C_mel the scale degree's charge
  (C 0, G 1, D 2, A 3, E 4, B 5, F# 6, Db 6.5, Ab 5.5, Eb 4.5, Bb 3.5, F 2.5 in C) re the
  prevailing chord's root; here re the passage's tonic (``Piece.keys``; provisional: the
  violin part carries no harmony);
- ``phrase_end``: Phrase (GMA 1): the last tone of a phrase +40 msec, of the piece +80 msec;
- ``group_end``: the last note of a slur of two or more notes followed by another stroke, the
  KTH Punctuation rule's lengthening of a group's last note (Friberg, Bresin, Fryden & Sundberg
  1998, JNMR 27(3): not read; its groups found from leaps and durations, here the score's
  slurs): 1 (the weight is the lengthening's log ratio);
- ``rall``: the score's rall.: the note's middle's place through the rall. bar, 0-1;
- ``final``: the final ritardando's log IOI ratio at v_end ``FINAL_V_END`` over the last phrase;
- ``arch``: the phrase arch's log duration at rubato 1: -(4 x (1 - x) - 2 / 3), x the note's
  middle's place in its phrase (beats);
- ``loud``: louder is faster: -(velocity - the piece's mean velocity) (the KTH Phrase Arch rule
  and Todd 1992 couple tempo and level; provisional as a note-level feature);
- ``shift``: the player's hand shifts into the next note (its own plan): 1 (the time borrowed for
  the slide);
- ``group_arch``, ``group_slope``: the phrase arch on the sub-phrase level (the KTH system
  applies its Phrase Arch rule on phrase and sub-phrase levels: Bresin & Friberg 2000, Computer
  Music Journal 24(4), Table 2; its ``:turn`` parameter skews the arch): within each slur of
  ``GROUP_MIN`` notes or more (the score's slurs as sub-phrases, provisional), the arch's shape
  -(4 x (1 - x) - 2 / 3) and a slope x - 1/2 over the group's beats (a skewed arch is their
  sum; a negative slope weight speeds up through the group), the group's last note excluded
  (``group_end`` has it);
- ``phrase_slope``: x - 1/2 over the phrase (the phrase arch's skew);
- ``run_body``, ``run_slope``, ``run_end``: a run (``RUN_MIN`` or more consecutive notes of one
  value under a beat in one slur: a tuplet, a slurred run of sixteenths) as the smallest
  sub-phrase: its notes before the last 1 (and x - 1/2 through them), its last 1 (the KTH
  Punctuation rule's lengthened last note and the sub-phrase arch's slow end; provisional: the
  runs from the score's values, not its beams);
- ``downbeat``: 1 on a bar's first note (a metrical accent's lengthening; provisional, the KTH
  system's metrical rules not read).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
RULES_FILE = ROOT / "config" / "violin" / "timing_rules.json"

FEATURES = (
    "contrast",
    "leap",
    "uphill",
    "charge",
    "phrase_end",
    "group_end",
    "rall",
    "final",
    "arch",
    "loud",
    "shift",
    "group_arch",
    "group_slope",
    "phrase_slope",
    "downbeat",
    "run_body",
    "run_slope",
    "run_end",
)
RUN_MIN = 3  # a run: this many equal short notes in one slur
GROUP_MIN = 3  # a slur of this many notes or more is a sub-phrase for the group features
# DDC 1's breakpoints (Friberg 1991 p. 60): DR msec -> delta DR msec at k = 1
CONTRAST_MS = ((30.0, 0.0), (200.0, -16.5), (400.0, -10.5), (600.0, 0.0))
# melodic charge by semitones above the root (Friberg 1991 p. 60: C G D A E B F# Db Ab Eb Bb F)
CHARGE = {0: 0, 7: 1, 2: 2, 9: 3, 4: 4, 11: 5, 6: 6, 1: 6.5, 8: 5.5, 3: 4.5, 10: 3.5, 5: 2.5}
FINAL_Q = 3.0  # Friberg & Sundberg 1999: q ~ 3 fits the mean ritardando and the runners
FINAL_V_END = 0.5  # the feature's reference final tempo (its weight scales it; provisional)
FINAL_MIN_S = 1.3  # the ritardando starts at the first onset 1.3 s (pre-ritard) before the last


@dataclass
class Note:
    bar: int
    index: int
    beat: float
    beats: float
    midi: int
    stroke: int
    flags: str
    vel: float
    phrase: int  # index into the piece's phrases, -1 outside them
    x: float  # the note's middle's place in its phrase, 0-1
    tonic: int  # the passage's tonic, a pitch class
    shift_next: bool = False


@dataclass
class TimingStyle:
    """A player's weights (``FEATURES`` -> weight) and the amount they are played at."""

    name: str
    weights: dict
    amount: float = 1.0
    final_v_end: float = FINAL_V_END
    # the random part (``variation``): its rms in log IOI and its spectral exponent (0 white,
    # 1 a 1/f series over the note index)
    noise_rms: float = 0.0
    noise_beta: float = 0.0
    source: str = ""
    extra: dict = field(default_factory=dict)


def notes_of(piece, bars: tuple[int, int], keys: dict | None = None) -> list[Note]:
    """A piece's notes over ``bars`` in score order, with what the features read. ``keys``:
    {first bar: tonic pitch class} (the passage's key from that bar on; default C)."""
    from varimu.violin import score

    keys = keys or {0: 0}
    bpb = piece.beats_per_bar
    rows = []
    for bar, content in piece.score:
        if not bars[0] <= bar <= bars[1]:
            continue
        beat = 0.0
        for index, (name, beats, stroke, flags) in enumerate(content):
            mid = bar + (beat + 0.5 * beats) / bpb
            ph, x = -1, 0.5
            for k, (b0, b1) in enumerate(piece.phrases):
                if b0 <= bar <= b1:
                    ph = k
                    x = (mid - b0) / (b1 - b0 + 1)
                    break
            tonic = keys[max(b for b in keys if b <= bar)]
            ms = [score.midi(n) for n in name.split("/")]
            rows.append(
                Note(
                    bar,
                    index,
                    beat,
                    beats,
                    max(ms),
                    stroke,
                    flags,
                    score.velocity(piece, bar, beat),
                    ph,
                    x,
                    tonic,
                )
            )
            beat += beats
    return rows


def _contrast(dr_ms: float) -> float:
    xs, ys = zip(*CONTRAST_MS, strict=True)
    if dr_ms < xs[0] or dr_ms > xs[-1]:
        return 0.0
    return float(np.interp(dr_ms, xs, ys))


def final_ritard(beats: np.ndarray, beat_s: float, v_end: float, q: float = FINAL_Q):
    """Friberg & Sundberg 1999's ritardando on a run of notes (their IOIs in beats): the log
    ratio of each note's IOI to its nominal, from the first onset ``FINAL_MIN_S`` (at the
    pre-ritard tempo) before the last note's onset to the last onset (x 0 -> 1, Eq. 4); the
    penultimate note's IOI normalized to 1 / v_end (their second normalization); the last note
    unchanged (its value usually longer: "no further prolongation")."""
    on = np.r_[0.0, np.cumsum(beats)[:-1]]
    last = on[-1]
    out = np.zeros(len(beats))
    starts = np.flatnonzero((last - on) * beat_s >= FINAL_MIN_S)
    if not starts.size or len(beats) < 3:
        return out
    i0 = int(starts[-1])
    span = last - on[i0]
    kq = v_end**q - 1.0

    def t(x):
        return q * ((1 + kq * x) ** ((q - 1) / q) - 1) / ((q - 1) * kq)

    for i in range(i0, len(beats) - 1):
        x1, x2 = (on[i] - on[i0]) / span, (on[i + 1] - on[i0]) / span
        ioi = (t(x2) - t(x1)) * span  # in pre-ritard beats
        out[i] = np.log(ioi / beats[i])
    pen = len(beats) - 2
    if pen >= i0:
        out[pen] = np.log(1.0 / v_end)
    return out


def features(notes: list[Note], tempo_bpm: float, rall: dict | None = None, v_end=FINAL_V_END):
    """{feature: per-note values} (``FEATURES``), each in log IOI ratio at weight 1."""
    n = len(notes)
    beat_s = 60.0 / tempo_bpm
    dr_ms = np.array([nt.beats * beat_s * 1000 for nt in notes])
    m = np.array([nt.midi for nt in notes])
    f = {k: np.zeros(n) for k in FEATURES}
    for i, nt in enumerate(notes):
        f["contrast"][i] = np.log1p(_contrast(dr_ms[i]) / dr_ms[i])
        # leaps (GMI 1B): singular, preceded and followed by a repetition or a step
        if 0 < i < n - 1:
            dn = m[i + 1] - m[i]
            before = abs(m[i] - m[i - 1]) <= 2
            after = i + 2 >= n or abs(m[i + 2] - m[i + 1]) <= 2
            if abs(dn) >= 3 and before and after:
                big = min(abs(dn), 9)
                f["leap"][i] += np.log1p(4.2 * np.sqrt(big) / dr_ms[i])
                to = (-4.2 if dn > 0 else -2.4) * np.sqrt(big)
                f["leap"][i + 1] += np.log1p(to / dr_ms[i + 1])
        # faster uphill (GMI 1C)
        # the previous tone lower and the next higher, or the first tone of an unbroken series of
        # (two or more) ascending intervals
        up_in = i > 0 and m[i - 1] < m[i]
        up_out = i < n - 1 and m[i + 1] > m[i]
        series = up_out and i < n - 2 and m[i + 2] > m[i + 1]
        if (up_in and up_out) or (not up_in and series):
            f["uphill"][i] = np.log1p(-2.0 / dr_ms[i])
        f["charge"][i] = np.log1p(2 / 3 * CHARGE[(m[i] - nt.tonic) % 12] / 100)
        nxt = notes[i + 1] if i < n - 1 else None
        if nxt is None:
            f["phrase_end"][i] = np.log1p(80.0 / dr_ms[i])
        elif nt.phrase != nxt.phrase:
            f["phrase_end"][i] = np.log1p(40.0 / dr_ms[i])
        same = [k for k in range(n) if notes[k].stroke == nt.stroke]
        if nxt is not None and len(same) >= 2 and i == same[-1] and nxt.stroke != nt.stroke:
            f["group_end"][i] = 1.0
        if rall and nt.bar in rall:
            f["rall"][i] = (nt.beat + 0.5 * nt.beats) / 4.0
        f["arch"][i] = -(4 * nt.x * (1 - nt.x) - 2 / 3) if nt.phrase >= 0 else 0.0
        f["shift"][i] = 1.0 if nt.shift_next else 0.0
    vel = np.array([nt.vel for nt in notes])
    f["loud"] = -(vel - vel.mean())
    for i, nt in enumerate(notes):
        if nt.phrase >= 0:
            f["phrase_slope"][i] = nt.x - 0.5
        if nt.beat == 0.0:
            f["downbeat"][i] = 1.0
    # runs: RUN_MIN or more consecutive notes of one value under a beat in one slur
    i = 0
    while i < n:
        j = i
        while (
            j + 1 < n
            and notes[j + 1].stroke == notes[i].stroke
            and abs(notes[j + 1].beats - notes[i].beats) < 1e-6
            and notes[i].beats < 1.0
        ):
            j += 1
        if j - i + 1 >= RUN_MIN:
            body = list(range(i, j))
            for k, q in enumerate(body):
                f["run_body"][q] = 1.0
                f["run_slope"][q] = (k + 0.5) / len(body) - 0.5
            f["run_end"][j] = 1.0
        i = j + 1
    # sub-phrases: each slur of GROUP_MIN notes or more, its last note left to group_end
    strokes: dict = {}
    for i, nt in enumerate(notes):
        strokes.setdefault(nt.stroke, []).append(i)
    for idx in strokes.values():
        if len(idx) < GROUP_MIN:
            continue
        b = np.array([notes[i].beats for i in idx])
        on = np.r_[0.0, np.cumsum(b)[:-1]]
        span = on[-1]  # the group's notes before the last, their middles over 0..1
        for j, i in enumerate(idx[:-1]):
            x = (on[j] + 0.5 * b[j]) / span
            f["group_arch"][i] = -(4 * x * (1 - x) - 2 / 3)
            f["group_slope"][i] = x - 0.5
    # the final ritardando over the last phrase's notes
    last_ph = notes[-1].phrase
    idx = [i for i, nt in enumerate(notes) if nt.phrase == last_ph]
    if idx:
        b = np.array([notes[i].beats for i in idx])
        f["final"][idx] = final_ritard(b, beat_s, v_end)
    return f


def matrix(f: dict, names=FEATURES) -> np.ndarray:
    return np.column_stack([f[k] for k in names])


def predict(f: dict, weights: dict) -> np.ndarray:
    """The weighted sum of the features; where a note has both the score's rall. and the final
    ritardando, the larger of the two (they are one written slowing at the piece's end: summed, the
    Méditation's bar 20 C#4 was x 6 its length against Elman's x 1.7; the larger holds out his bars
    15-21 at 0.317 log rms, the sum 0.371, docs/VIOLIN_PLAN.md "Bar 20's double ending")."""
    n = len(next(iter(f.values())))
    out = np.zeros(n)
    for k, w in weights.items():
        if k not in ("rall", "final"):
            out = out + w * f[k]
    r = weights.get("rall", 0.0) * f["rall"] if "rall" in weights else np.zeros(n)
    fin = weights.get("final", 0.0) * f["final"] if "final" in weights else np.zeros(n)
    both = (r != 0) & (fin != 0)
    return out + np.where(both, np.where(np.abs(r) >= np.abs(fin), r, fin), r + fin)


def fit(f: dict, d: np.ndarray, names, ridge: float = 0.0) -> dict:
    """Least squares of the log deviations ``d`` on the named features plus a free tempo
    (intercept, removed), ``ridge`` x the identity on the weights (features centred)."""
    x = matrix(f, names)
    xc = x - x.mean(0)
    dc = d - d.mean()
    a = xc.T @ xc + ridge * np.eye(len(names))
    # a feature constant over the notes (none of them in its rule's reach) gets no weight
    w = np.linalg.lstsq(a, xc.T @ dc, rcond=None)[0]
    return dict(zip(names, (float(v) for v in w), strict=True))


def residual_rms(d: np.ndarray, pred: np.ndarray, groups=None) -> float:
    """rms of the deviations' misfit with a free tempo (over all notes, or per group)."""
    e = d - pred
    if groups is None:
        return float(np.sqrt(np.mean((e - e.mean()) ** 2)))
    g = np.asarray(groups)
    out = np.zeros_like(e)
    for u in np.unique(g):
        out[g == u] = e[g == u] - e[g == u].mean()
    return float(np.sqrt(np.mean(out**2)))


def variation(n: int, rms: float, beta: float, rng: np.random.Generator) -> np.ndarray:
    """A random part over ``n`` notes: Gaussian, power ~ 1 / f^beta over the note index (0 white,
    1 Hennig et al. 2011's long-range correlated), scaled to ``rms``."""
    if n == 0 or rms <= 0:
        return np.zeros(n)
    m = 1
    while m < 2 * n:
        m *= 2
    fr = np.fft.rfftfreq(m)
    amp = np.zeros_like(fr)
    amp[1:] = fr[1:] ** (-beta / 2)
    z = amp * (rng.standard_normal(fr.size) + 1j * rng.standard_normal(fr.size))
    x = np.fft.irfft(z, m)[:n]
    x = x - x.mean()
    return rms * x / max(float(np.std(x)), 1e-12)


def onset_variation(n: int, rms: float, beta: float, rng: np.random.Generator) -> np.ndarray:
    """A random part over ``n`` IOIs as the first difference of onset deviations with power ~
    1 / f^beta over the note index (the CNSM soloist's: 1/f-like in the onsets, near white in the
    IOIs, docs/VIOLIN_PLAN.md "Timing rules"), scaled to ``rms`` in log IOI."""
    if n == 0 or rms <= 0:
        return np.zeros(n)
    r = np.diff(variation(n + 1, 1.0, beta, rng))
    r = r - r.mean()
    return rms * r / max(float(np.std(r)), 1e-12)


def load_style(name: str, amount: float | None = None) -> TimingStyle:
    d = json.loads(RULES_FILE.read_bytes())["styles"][name]
    st = TimingStyle(
        name,
        d["weights"],
        d.get("amount", 1.0),
        d.get("final_v_end", FINAL_V_END),
        d.get("noise_rms", 0.0),
        d.get("noise_beta", 0.0),
        d.get("source", ""),
        {"noise_domain": d.get("noise_domain", "ioi")},
    )
    if amount is not None:
        st.amount = amount
    return st


def timing(
    piece,
    bars: tuple[int, int],
    style: TimingStyle,
    keys: dict | None = None,
    shifts: set | None = None,
    seed: int | None = None,
    noise: str = "style",
) -> tuple[dict, dict]:
    """A ``score.Piece.timing`` for ``piece`` from the rules: {(bar, index): (onset_s, end_s)},
    and what went into it. The nominal lengths are the score's at ``piece.tempo_bpm`` (the rall.
    and arch are features now, not the schedule's); each note's IOI x exp(amount x the
    features' weighted sum + the random part); the mean tempo kept. ``shifts``: {(bar, index)}
    whose hand shifts into the next note (the player's plan); ``noise``: "style" (the style's
    random part: in its ``noise_domain``, "onset" = ``onset_variation``), "white" (white log IOIs
    at the style's rms), "none". The amount scales the rules, not the random part."""
    notes = notes_of(piece, bars, keys)
    for nt in notes:
        nt.shift_next = bool(shifts) and (nt.bar, nt.index) in shifts
    f = features(notes, piece.tempo_bpm, piece.rall, style.final_v_end)
    dev = style.amount * predict(f, style.weights)
    rnd = np.zeros(len(notes))
    if noise != "none" and style.noise_rms > 0:
        rng = np.random.default_rng([seed or 0, 20261202])
        if noise == "style" and style.extra.get("noise_domain") == "onset":
            rnd = onset_variation(len(notes), style.noise_rms, style.noise_beta, rng)
        else:
            beta = style.noise_beta if noise == "style" else 0.0
            rnd = variation(len(notes), style.noise_rms, beta, rng)
    total = dev + rnd
    nominal = np.array([nt.beats * 60.0 / piece.tempo_bpm for nt in notes])
    ioi = nominal * np.exp(total)
    ioi *= nominal.sum() / ioi.sum()  # the mean tempo kept
    on = np.r_[0.0, np.cumsum(ioi)[:-1]]
    out = {(nt.bar, nt.index): (float(a), float(a + b)) for nt, a, b in zip(notes, on, ioi)}
    info = {
        "deviation": dev.tolist(),
        "random": rnd.tolist(),
        "features": {k: v.tolist() for k, v in f.items()},
    }
    return out, info
