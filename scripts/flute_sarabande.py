"""The flute in a phrase: Bach's Sarabande (Partita in A minor, BWV 1013), bars 1-16, played
as written on FL1's searched embouchures (docs/FLUTE_PLAN.md "A passage").

    uv run --extra listen python scripts/flute_sarabande.py [--vibrato] [--bars 16]

The score: the Mutopia Project's edition (piece 1528, public domain, typeset by its
maintainer from IMSLP; web: https://www.mutopiaproject.org/cgibin/piece-info.cgi?id=1528; the
LilyPond in cache/woodwind/sources/flute/scores/mutopia_1528/). It has no slurs (the urtext
marks almost none), so every note is softly tongued; the two \\prall marks are short trills
from the upper note. The tempo, the breaths and the closing broadening follow Scott Goff's
recording of the same bars (``real instrument samples/Commons flute solo/``, CC BY-SA 2.0):
eighths ~0.366 s (quarter ~82), breaths at the end of bar 4, after bar 8's C5 and inside bar
12's tied A4.

The player (a first sketch of FL2; provisional: model knowledge where not cited):
- each note's embouchure is its FL1 search cell (``embouchure/search_v4a.json``, the p take
  ``search_v4a_pp``; earlier v3 / v2): the pressure, jet length, lip opening, aim and
  lip coverage glide to the next note's over EMB_GLIDE_S, centred a little ahead of the note
  (players anticipate);
- the fingers: each hole's pad moves over FINGER_S (Almeida, Chow, Smith & Wolfe, JASA 126,
  2009, Table I: presses ~10 ms, releases ~16 ms);
- the tongue (a "d" that seals: jet.CHANNEL_STOP): the breath to TONGUE_FLOOR for
  TONGUE_HOLD_S, then rising over TONGUE_RISE_S (Ernoult's thesis 2016: players' rise 8-15 ms
  10-90 %);
- a breath: the pressure off, TONGUE_RISE_S back up from silence;
- vibrato (``--vibrato``): the breath pulsed ~5 Hz, +-10 % (Fletcher, JASA 57, 1975, s. V),
  on notes of 0.4 s or more, easing in after the attack (``vibrato.envelope``).

Each phrase (between breaths) is one simulation, the phrases in parallel. Writes
reports/woodwind/flute/sarabande/ (dry and through the EMT 140 plate, LUFS-matched, plus
Goff's same bars), README the listening guide.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import flute_embouchure as fe  # noqa: E402

from varimu.woodwind import flute as fl  # noqa: E402
from varimu.woodwind import jet  # noqa: E402
from varimu.woodwind import vibrato as vb  # noqa: E402
from varimu.woodwind.air import FS_SIM  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "woodwind" / "flute"
GOFF = (
    ROOT
    / "real instrument samples"
    / "Commons flute solo"
    / "Bach - Partita For Solo Flute - Modern Flute - 3. Sarabande.ogg"
)
GOFF_SPAN_S = (0.3, 42.8)  # bars 1-16 in Goff's take (pitch-tracked)

# Bars 1-16, the Mutopia LilyPond as written (\repeat's first time, no repeat played).
SCORE = """
a'8 b'8 c''8 e''8 gis'8 a'8 |
f'2 e'8 fis'8 |
gis'8 a'8 b'8 d''8 f''8 e''8 |
d''8 b'8 c''8 a'8 b'4 |
a'8 b'8 c''8 e''8 gis'8 a'8 |
f''4 e''4\\prall d''4 |
g'8 a'8 b'8 d''8 fis'8 g'8 |
e''4 d''4\\prall c''8 e''8 |
g''8 e''8 d''8 c''8 b'8 c''8 |
g'4 ~ g'16 a'16 b'16 c''16 d''16 e''16 f''8 |
g''16 f''16 e''16 g''16 f''16 e''16 d''16 f''16 e''16 d''16 c''16 e''16 |
a'4 ~ a'8 b'16 c''16 d''16 e''16 f''16 g''16 |
a''16 g''16 f''16 a''16 g''16 f''16 e''16 g''16 f''16 e''16 d''16 f''16 |
b''8 c'''16 d'''16 c'''16 b''16 a''16 g''16 f''16 e''16 f''16 d''16 |
e''8 d''16 c''16 g''8 a''8 e''8 d''16 c''16 |
c''2. |
"""
QUARTER_S = 60.0 / 82.0  # Goff
# Breaths (Goff's): (bar, beat within the bar where the note before ends early), the gap.
BREATHS = ((4, 3.0), (8, 2.5), (12, 1.5))
BREATH_S = 0.42
RIT_BARS = (15, 16)  # broadening: these bars x RIT
RIT = 1.18
FINGER_S = 0.012
EMB_GLIDE_S = 0.03
EMB_LEAD_S = 0.008
TONGUE_FLOOR = 0.0  # a sealing tongue (jet.CHANNEL_STOP restarts the jet's front; was 0.15)
TONGUE_HOLD_S = 0.010
TONGUE_RISE_S = 0.012
TONGUE_CLOSE_S = 0.004  # the tongue's closing, a raised cosine (a step clicked)
TRILL_NOTE_S = 0.075  # each trill note (Goff's quick F5-E5)
TRILL_NOTES = 3  # upper, main, upper; then the main note held


@dataclass
class Note:
    midi: int
    start_s: float
    dur_s: float
    tongued: bool  # a tongued attack (else slurred from the note before)


_STEPS = {"c": 0, "d": 2, "e": 4, "f": 5, "g": 7, "a": 9, "b": 11}


def parse(score: str, bars: int) -> list[tuple[int, int, float, bool, bool]]:
    """(bar, midi, beats, tied to the next, prall) for each LilyPond note."""
    out = []
    for b, line in enumerate(score.strip().split("|")[:bars], start=1):
        toks = line.split()
        for k, tok in enumerate(toks):
            if tok == "~":
                continue
            m = re.fullmatch(r"([a-g])((?:is|es)*)([',]*)(\d+)(\.?)(\\prall)?", tok.strip("[]"))
            if not m:
                raise ValueError(f"bar {b}: {tok}")
            step, acc, octs, dur, dot, prall = m.groups()
            midi = 48 + _STEPS[step] + 12 * (octs.count("'") - octs.count(","))
            midi += acc.count("is") - acc.count("es")
            beats = 4.0 / int(dur) * (1.5 if dot else 1.0)
            tied = k + 1 < len(toks) and toks[k + 1] == "~"
            out.append((b, midi, beats, tied, bool(prall)))
    return out


def notes(bars: int) -> list[list[Note]]:
    """The phrases (split at the breaths), each a list of notes in seconds from the phrase's
    start, the ties merged, the pralls written out."""
    phrases, cur, t, beat_in_bar, bar_prev = [], [], 0.0, 0.0, 1
    pending: Note | None = None
    for bar, midi, beats, tied, prall in parse(SCORE, bars):
        if bar != bar_prev:
            beat_in_bar, bar_prev = 0.0, bar
        scale = RIT if bar in RIT_BARS else 1.0
        dur = beats * QUARTER_S * scale
        if pending is not None and pending.midi == midi:  # a tie: lengthen
            pending.dur_s += dur
        else:
            if prall:
                for j in range(TRILL_NOTES):
                    up = midi + (1 if midi % 12 in (4, 11) else 2)  # E-F, B-C: a semitone
                    cur.append(Note(up if j % 2 == 0 else midi, t, TRILL_NOTE_S, j == 0))
                    t += TRILL_NOTE_S
                pending = Note(midi, t, dur - TRILL_NOTES * TRILL_NOTE_S, False)
            else:
                pending = Note(midi, t, dur, True)
            cur.append(pending)
        t += dur if not prall else dur - TRILL_NOTES * TRILL_NOTE_S
        beat_in_bar += beats
        if not tied:
            pending = None
        for bb, at in BREATHS:
            if bar == bb and abs(beat_in_bar - at) < 1e-9 and not tied:
                last = cur[-1]
                last.dur_s = max(last.dur_s - BREATH_S * 0.5, 0.08)
                t0 = cur[0].start_s
                for n in cur:
                    n.start_s -= t0
                phrases.append(cur)
                cur, t, pending = [], 0.0, None
    if cur:
        t0 = cur[0].start_s
        for n in cur:
            n.start_s -= t0
        phrases.append(cur)
    return phrases


# The searches the notes' embouchures come from (embouchure/<name>.json), the first holding a
# note wins; ``--emb`` sets it (e.g. the soft search for a p take).
# Since 2026-12-02 the user's choice, B: search v4a (the jet's front, alpha_i h 0.4); the p take
# plays ``--emb search_v4a_pp --tag _p``.
# Since the tone round (2026-12-02): search v7x (the jet's defaults moved with it: B_OVER_H 1.3, the
# flux noise; v4a's cells were searched at 0.75).
EMB_SOURCES: tuple[str, ...] = ("search_v8",)


def embouchures(sources: tuple[str, ...] | None = None) -> dict[int, dict]:
    out = {}
    names = [n for n in (sources or EMB_SOURCES) if (fe.OUT / f"{n}.json").exists()]
    if "search_v3" in names or "search_v3_mf" in names:  # v3 covers C4-D6 alone
        names = [n for n in names if n not in ("search_v2", "search_d6")]
    for name in names:
        path = fe.OUT / f"{name}.json"
        if not path.exists():
            continue
        res = json.loads(path.read_text(encoding="utf-8"))
        for v in res["notes"].values():
            if v:
                out[int(v["final"]["midi"])] = v["final"]
    return out


def source_global(sources: tuple[str, ...] | None = None) -> dict:
    """The jet constants the first existing search ran with (its JSON's "global"): the
    passage plays its notes as they were searched (a constant it lacks keeps jet's default)."""
    for name in sources or EMB_SOURCES:
        path = fe.OUT / f"{name}.json"
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8")).get("global", fe.GLOBAL)
    return fe.GLOBAL


def controls(
    phrase: list[Note], embs: dict[int, dict], vib: bool, seed: int, turb: float
) -> jet.JetControls:
    flute = fl.pearl_pf661()
    tail_s = 0.25
    n = int(round((phrase[-1].start_s + phrase[-1].dur_s + tail_s) * FS_SIM))
    t = np.arange(n) / FS_SIM
    keys = ("pressure_pa", "jet_w_m", "lip_h_m", "y0_m", "window_r_m", "face")
    per = []
    for note in phrase:
        cell = embs[min(embs, key=lambda m: abs(m - note.midi))]
        e = fe.emb_of(note.midi, cell)
        lifts = fl.lifts_of(fl.holes_of(fl.DICKENS_STRINGS[fl.CHART[note.midi][0]]), flute)
        per.append(([getattr(e, k) for k in keys], lifts))
    # Embouchure and fingers: piecewise constant per note, then glided (a moving average of
    # the step functions: linear ramps of the glide's width).
    starts = np.array([nt.start_s for nt in phrase])
    idx = np.clip(np.searchsorted(starts, t, side="right") - 1, 0, len(phrase) - 1)
    emb = np.array([p[0] for p in per])[idx]  # (n, keys)
    lifts = np.array([p[1] for p in per])[idx]

    def glide(x: np.ndarray, width_s: float, lead_s: float) -> np.ndarray:
        w = max(int(width_s * FS_SIM), 1)
        k = np.ones(w) / w
        pad = np.concatenate([np.repeat(x[:1], w, axis=0), x, np.repeat(x[-1:], w, axis=0)])
        y = np.stack([np.convolve(pad[:, j], k, "same") for j in range(x.shape[1])], axis=1)
        shift = int(lead_s * FS_SIM)
        return y[w + shift : w + shift + x.shape[0]] if shift else y[w : w + x.shape[0]]

    emb = glide(emb, EMB_GLIDE_S, EMB_LEAD_S)
    lifts = glide(lifts, FINGER_S, 0.0)
    # The breath: on from the first note to the last's end, a tongue at each tongued note.
    breath = np.zeros(n)
    end = phrase[-1].start_s + phrase[-1].dur_s
    on = (t >= 0) & (t < end)
    breath[on] = 1.0
    for j, note in enumerate(phrase):
        a = note.start_s
        if j == 0:
            rise = np.clip((t - a) / TONGUE_RISE_S, 0, 1)
            breath = np.where(t < a + TONGUE_RISE_S, np.minimum(breath, rise), breath)
        elif note.tongued:
            # Closing over TONGUE_CLOSE_S (a raised cosine: 0 there was a step), held, then
            # the rise.
            d = t - (a - TONGUE_HOLD_S - TONGUE_CLOSE_S)
            close = 0.5 + 0.5 * np.cos(np.pi * np.clip(d / max(TONGUE_CLOSE_S, 1e-9), 0, 1))
            d2 = t - a
            rise = np.clip(d2 / TONGUE_RISE_S, 0, 1)
            dip = np.where(
                d < TONGUE_CLOSE_S,
                np.where(d < 0, 1.0, TONGUE_FLOOR + (1 - TONGUE_FLOOR) * close),
                TONGUE_FLOOR + (1 - TONGUE_FLOOR) * rise,
            )
            breath = breath * dip
    # The release: the breath off over 20 ms at the phrase's end.
    rel = np.clip((end - t) / 0.02, 0, 1)
    breath = np.where(t > end - 0.02, breath * rel, breath)
    pressure = emb[:, 0] * breath
    if vib:
        v = vb.Vibrato(rate_hz=5.0, breath=0.10)
        spans = [(nt.start_s, nt.start_s + nt.dur_s) for nt in phrase]
        pressure = pressure * (1 + v.breath * vb.envelope(n, spans, v) * vb.oscillator(n, v, seed))
    return jet.JetControls(
        mouth_pa=pressure,
        jet_w_m=emb[:, 1],
        lip_h_m=emb[:, 2],
        y0_m=emb[:, 3],
        window_r_m=emb[:, 4],
        hole_lift_m=lifts,
        face=emb[:, 5],
        turbulence=np.full(n, turb),
    )


def _render(
    args: tuple[int, list[Note], bool, tuple[str, ...], float, dict],
) -> tuple[int, np.ndarray]:
    global TONGUE_FLOOR
    k, phrase, vib, sources, floor, over = args
    TONGUE_FLOOR = floor
    g = {**source_global(sources), **over}
    for c in fe.CONSTS:
        if c in g:
            setattr(jet, c, g[c])
    ctl = controls(phrase, embouchures(sources), vib, seed=k + 1, turb=float(g["turb"]))
    return k, jet.simulate(fl.pearl_pf661(), ctl, seed=k + 1)["radiated"]


def render(
    bars: int,
    vib: bool,
    sources: tuple[str, ...] = EMB_SOURCES,
    floor: float | None = None,
    over: dict | None = None,
) -> np.ndarray:
    """The passage; `over` sets jet constants over the source search's globals."""
    phrases = notes(bars)
    with ProcessPoolExecutor(min(len(phrases), fe.WORKERS)) as ex:
        f = TONGUE_FLOOR if floor is None else floor
        args = [(k, p, vib, sources, f, over or {}) for k, p in enumerate(phrases)]
        out = dict(ex.map(_render, args))
    gap = np.zeros(int((BREATH_S - 0.25) * FS_SIM))  # each phrase carries a 0.25 s tail
    parts = []
    for k in range(len(phrases)):
        parts += [out[k], gap]
    return np.concatenate(parts)


def main() -> None:
    import soundfile as sf
    from scipy import signal

    from varimu.invented import common

    ap = argparse.ArgumentParser()
    ap.add_argument("--vibrato", action="store_true")
    ap.add_argument("--bars", type=int, default=16)
    ap.add_argument("--emb", nargs="*", default=None, help="the searches to take embouchures from")
    ap.add_argument("--tag", default="", help="a suffix for the take's file names (e.g. _p)")
    ap.add_argument("--tongue-floor", type=float, default=None, help="the breath under the tongue")
    ap.add_argument("--set", nargs="*", default=[], help="jet constants K=V over the search's")
    a = ap.parse_args()
    phrases = notes(a.bars)
    sources = tuple(a.emb) if a.emb else EMB_SOURCES
    embs = embouchures(sources)
    missing = sorted({n.midi for p in phrases for n in p} - set(embs))
    print(f"{len(phrases)} phrases, {sum(len(p) for p in phrases)} notes; "
          f"no searched embouchure (nearest used): {[fl.name_of(m) for m in missing]}")  # fmt: skip
    x = render(a.bars, a.vibrato, sources, a.tongue_floor, fe.parse_set(a.set))
    y = signal.resample_poly(x, common.FS, int(FS_SIM))
    take = f"bars1-{a.bars}" + a.tag + ("_vibrato" if a.vibrato else "")
    common.finish("sarabande", take, y, root=OUT)
    g, gfs = sf.read(GOFF)
    g = g.mean(axis=1)[int(GOFF_SPAN_S[0] * gfs) : int(GOFF_SPAN_S[1] * gfs)]
    g = signal.resample_poly(g, common.FS, gfs)
    g = g * common.loudness_gain(g)
    g *= min(1.0, 0.99 / np.max(np.abs(g)))
    sf.write(
        OUT / "sarabande" / "goff_bars1-16.wav", g.astype(np.float32), common.FS, subtype="FLOAT"
    )
    print(f"wrote {OUT / 'sarabande'} ({x.size / FS_SIM:.1f} s)")


if __name__ == "__main__":
    main()
