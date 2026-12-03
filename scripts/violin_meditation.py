"""Repertoire: the opening of Massenet's Méditation from Thaïs on the violin, played from its
score's notation (docs/VIOLIN_PLAN.md, "Repertoire").

The violin's bars 3-15 (the theme, its restatement and the climb to the climax's F#6),
transcribed from Marsick's arrangement for violin and piano (the Russian edition, pages 1-2;
public domain: cantorion.org/music/723, "Licence: Public domain"), pitches read off the scan's
pixels against its staff lines. The notation kept: slurs as the bow's strokes (one stroke per
slur, a bow change at each, the bow's speed planned so a stroke fits the bow:
``player.perform(strokes=)``), ties merged, triplets / the quintuplet, tenuto marks (+0.05
velocity, full length), the dynamics and hairpins as velocity (``DYNAMICS``: p 0.3, pp 0.2,
più f 0.6, f 0.7, hairpins linear over their notes), Andante at ``TEMPO_BPM``, the rall. of bar
10 and a tempo at bar 11. Vibrato and the human variation on (``violin.perform``'s defaults).

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_meditation.py [--seed 1] [--bars 3 15]

-> reports/violin/repertoire/meditation{,_plate}.wav, .png, .json (each note's motion)
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "violin" / "repertoire"
TEMPO_BPM = 54.0  # Andante (provisional: a performance's tempo, not the score's)
T3 = 1 / 3  # a triplet eighth, in beats
Q5 = 1 / 5  # a quintuplet sixteenth

# (bar, [(pitch, beats, stroke, flags)]) - stroke: notes sharing a number share a bow stroke
# (a slur); flags: "t" tenuto, "z" pizzicato (the notes between the score's "pizz." and "arco"),
# "+" left-hand pizzicato (``pizz_spans``). Dynamics are (bar, beat, velocity) breakpoints below.
SCORE = [
    (
        3,
        [
            ("F#5", 2.5, 1, ""),
            ("D5", 0.5, 1, ""),
            ("A4", T3, 2, ""),
            ("D5", T3, 2, ""),
            ("F#5", T3, 2, ""),
        ],
    ),
    # B5: its head sits above the first ledger line (read as A5 until session 9)
    (4, [("B5", 2, 3, ""), ("C#6", 1, 4, ""), ("D6", 1, 4, "")]),
    (
        5,
        [
            ("D5", 1.5, 5, ""),
            ("E5", 0.5, 5, ""),
            ("F#5", Q5, 6, ""),
            ("G5", Q5, 6, ""),
            ("F#5", Q5, 6, ""),
            ("E5", Q5, 6, ""),
            ("F#5", Q5, 6, ""),
            ("A5", 0.5, 6, ""),
            ("A4", 0.5, 6, ""),
        ],
    ),
    (6, [("B4", 3, 7, ""), ("C#5", 0.5, 8, ""), ("D5", 0.5, 8, "")]),
    (
        7,
        [
            ("F#5", 0.5, 9, ""),
            ("E5", 0.5, 10, ""),
            ("G5", 2, 10, "t"),
            ("D#5", 0.5, 11, "t"),
            ("E5", 0.5, 11, "t"),
        ],
    ),
    (
        8,
        [
            ("F#5", 0.5, 12, "t"),
            ("G5", 0.5, 13, "t"),
            ("A5", 0.5, 14, "t"),
            ("B5", 0.5, 15, "t"),
            ("B5", 1, 16, "t"),
            ("B4", 1, 16, ""),
        ],
    ),
    (
        9,
        [
            ("C#5", 2, 17, ""),
            ("D5", 1, 18, ""),
            ("E5", 0.25, 19, ""),
            ("D5", 0.25, 19, ""),
            ("C#5", 0.25, 19, ""),
            ("D5", 0.25, 19, ""),
        ],
    ),
    (10, [("E5", 2, 20, ""), ("F5", 2, 21, "")]),  # F natural; rall.
    (
        11,
        [
            ("F#5", 2.5, 22, ""),
            ("D5", 0.5, 22, ""),
            ("A4", T3, 23, ""),
            ("D5", T3, 23, ""),
            ("F#5", T3, 23, ""),
        ],
    ),  # a tempo, pp
    # B5, with a cautionary natural (read as A5 until session 9)
    (12, [("B5", 2, 24, ""), ("C#6", 1, 25, ""), ("D6", 1, 25, "")]),
    (
        13,
        [
            ("F#5", 2.5, 26, ""),
            ("D5", 0.5, 26, ""),
            ("A4", 0.25, 27, ""),
            ("D5", 0.25, 27, ""),
            ("F#5", 0.25, 27, ""),
            ("A5", 0.25, 27, ""),
        ],
    ),
    (14, [("C6", 2, 28, ""), ("D6", 1, 29, "t"), ("E6", 1, 29, "t")]),  # C natural, più f
    # f: the climax; the F#6 tied to an eighth (2.5 beats), D#6, a B major triplet down. Bars 15-21
    # transcribed in session 20 (the scan's page 3: filled heads located by blob and mapped to the
    # staff lines of their own column, the hollow heads, accidentals and ambiguous beams read by
    # eye; checked against Elman's notes, docs/VIOLIN_PLAN.md "Bars 15-21")
    (
        15,
        [
            ("F#6", 2.5, 30, ""),
            ("D#6", 0.5, 30, ""),
            ("B5", T3, 31, ""),
            ("F#5", T3, 31, ""),
            ("D#5", T3, 31, ""),
        ],
    ),
    (
        16,
        [
            ("A5", 2 * T3, 32, ""),
            ("G5", T3, 33, ""),
            ("E5", T3, 33, ""),
            ("B4", T3, 33, ""),
            ("G4", T3, 33, ""),
            ("F#5", 2 * T3, 34, ""),
            ("E5", T3, 35, ""),
            ("B4", T3, 35, ""),
            ("G4", T3, 35, ""),
            ("E4", T3, 35, ""),
        ],
    ),
    (
        17,
        [
            ("D5", 2 * T3, 36, ""),  # a cautionary natural (bar 15's D#s); Elman plays D5
            ("A4", T3, 37, ""),
            ("F#4", T3, 37, ""),
            ("D4", T3, 37, ""),
            ("A3", T3, 37, ""),
            ("B3", 1, 38, ""),
            ("C#4", 0.5, 38, ""),
            ("D4", 0.5, 38, ""),
        ],
    ),  # p, a hairpin to bar 18's f
    (18, [("E4", 2, 39, ""), ("F#4", 1, 40, "t"), ("G4", 1, 40, "t")]),  # f, expressif
    (19, [("E4", 1, 41, "t"), ("F#4", 1, 41, "t"), ("B3", 1, 42, "t"), ("E4", 1, 42, "t")]),
    (20, [("D4", 2, 43, ""), ("C#4", 2, 44, "")]),  # p, rall.
    (21, [("D4", 4, 45, "")]),  # a tempo
]
# velocity breakpoints (bar, beat, velocity), linear between: p, the hairpins, pp, più f, f
DYNAMICS = [
    (3, 0, 0.3),
    (7, 0, 0.3),
    (8, 4, 0.5),
    (9, 0, 0.3),
    (9, 3, 0.32),
    (10, 2, 0.7),
    (11, 0, 0.2),
    (13, 0, 0.25),
    (13, 4, 0.6),
    (14, 0, 0.6),
    (15, 0, 0.72),
    (16, 4, 0.72),
    (17, 0, 0.3),
    (18, 0, 0.7),
    (19, 4, 0.7),
    (20, 0, 0.3),
]
# the excerpt's sections by bar (inclusive): the p theme, its hairpins, the pp restatement, the
# climb to the climax
SECTIONS = {
    "p": (3, 7),
    "hairpins": (8, 10),
    "pp": (11, 12),
    "climax": (13, 15),
    "descent": (16, 17),
    "close": (18, 21),
}
RALL = {10: 0.8, 20: 0.8}  # bar -> tempo factor at the bar's end (from 1 at its start)
# Rubato (docs/VIOLIN_PLAN.md "Legato, the dynamic and rubato"): a tempo arch over each phrase,
# slower at its ends and moving on in its middle (Todd, JASA 91, 1992, "The dynamics of
# dynamics"; the KTH rule system's Phrase arch, Friberg 1995): the local tempo 1 + RUBATO (4 x (1
# - x) - 2 / 3) at the phrase's position x (in beats), the phrase's mean tempo kept. The amount
# is provisional (model knowledge: phrase-level tempo deviations of ~10-20 % in measured
# performances); the phrases are the excerpt's sections.
PHRASES = ((3, 6), (7, 10), (11, 12), (13, 15), (16, 17), (18, 21))
RUBATO = 0.15
# Each note's dynamic moves while it sounds (``dynamic_curve``): the score's hairpins through the
# note, and a swell on long notes (a messa di voce, + SWELL_VEL at its middle; provisional).
SWELL_VEL = 0.06
VIBRATO_DEPTH = 1.0  # a recording's vibrato's swing x this (``--vibrato-depth``)
# Without a recording's per-note vibrato, every take's vibrato is the rules' (VN5a, the user's call
# 2026-12-02, replacing the CNSM player's constant sine: docs/VIOLIN_PLAN.md "Vibrato rules"): each
# note's swing from its features by ``varimu.violin.vibrato_rules`` in this style (a fitted
# player's, ``config/violin/vibrato_rules.json``), at RULES_DEPTH of that player's level (None:
# the style's default, Elman's 0.69); its long notes at an open string's pitch stopped. "" plays
# the old sine (``player``'s VIBRATO_HZ / VIBRATO_CENTS, grown in over 0.3 s, through shifts).
VIBRATO_RULES = "elman_1919"
RULES_DEPTH: float | None = None
# VN5c: the fingering planned over each phrase in this style (``varimu.violin.fingering``,
# ``config/violin/fingering.json``: "cnsm_soloist" the soloist's strings, "elman_1919" the same
# with Elman's expressive slides at its shifts); None: the player's note-by-note choice
# (``player.choose``)
FINGERING: str | None = None
# VN5d: each stroke's direction from the bowing plan (``varimu.violin.bowing``: downbeats down-bow,
# hooks where alternation would take one up); False: a take starts down and alternates
BOWING = False
# Expressive slides from the score (docs/VIOLIN_PLAN.md "Slides from the score"): ``--slides``
# "style" (the fingering style's rule under the score's ``port`` / ``noport`` marks and
# passages), "all" (every shift on one string between connected notes a leap apart: every
# candidate, to pick by ear), "none"; SLIDE_MARKS {(bar, n): "port" | "noport"} added to the
# score (``--slide BAR:N``, ``--no-slide BAR:N``, n the note's place in its bar from 1)
SLIDES = "style"
SLIDE_MARKS: dict = {}
# named sets of slides for ``--slide``: "elman" the eight places Elman slides in his 1919 record
# (``violin_elman.py slides``: 60 ms and over from 25 % to 75 % of the interval, bars 3-21; bar 5's
# A5 -> A4 octave left out, as there: no string has both notes stopped below 13th position)
SLIDE_SETS = {
    "elman": [(3, 3), (7, 3), (11, 3), (13, 1), (14, 1), (15, 2), (17, 5), (19, 3)],
}
# The score's own slide marks (session 24, the user's pick by ear from reports/violin/slides/:
# "Elman's eight only"): each note reached by an expressive slide (``port``), written into the
# score by ``piece`` as the Air writes its TRILLS; a ``--slide`` / ``--no-slide`` on the same note
# wins, ``--slides none`` plays none
PORTS = {bk: "port" for bk in SLIDE_SETS["elman"]}
# The command line's defaults (session 24, the user's: what the takes they liked used): Elman's
# timing rules without a random part (the Méditation's takes since session 23), the bowing plan's
# directions (the module's BOWING stays False, so other pieces calling ``play`` keep alternating)
TIMING_RULES = "elman_1919"
TIMING_NOISE = "none"
BOWING_PLAN = True
SWELL_MIN_S = 0.9
# the passage's tonic per bar for the timing rules' melodic charge (provisional: read from the
# violin's arpeggios; the piano's harmony isn't transcribed): D major to bar 14, B (V of E minor)
# in bar 15, E minor in 16, D in 17, E minor in 18-19, D from 20
KEYS = {0: 2, 15: 11, 16: 4, 17: 2, 18: 4, 20: 2}


def rules_timing(pc, bars, style: str, amount=None, noise="style", seed=1, keys=None) -> dict:
    """VN5b: ``pc.timing`` from the timing rules (``varimu.violin.timing_rules``) in ``style``
    (``config/violin/timing_rules.json``) at ``amount`` (None: the style's), with its random part
    (``noise``: "style", "white" or "none"); returns what went into it (for the take's JSON)."""
    from varimu.violin import timing_rules as tr

    st = tr.load_style(style, amount)
    pc.timing, info = tr.timing(pc, bars, st, keys=keys, seed=seed, noise=noise)
    return {
        "style": style,
        "amount": st.amount,
        "noise": noise,
        "noise_rms": st.noise_rms,
        "noise_beta": st.noise_beta,
        "seed": seed,
        "deviation": info["deviation"],
        "random": info["random"],
    }


def piece(timing: str | None = None, vibrato: str | None = None, ports: bool = True):
    """The excerpt as a ``score.Piece`` (the module's constants as they are now); ``timing``: a
    recording's own timing by name (``config/violin/timing/<name>.json``, e.g. "elman_1919" from
    ``scripts/violin_elman.py``) in place of the tempo, rall. and rubato; ``vibrato``: a
    recording's vibrato per note by name (``config/violin/vibrato/<name>.json``); ``ports``: the
    score's own slide marks (PORTS; False: the bare score, as the fingering studies read it)."""
    from varimu.violin import score

    pc = score.Piece(
        SCORE, DYNAMICS, TEMPO_BPM, RALL, PHRASES, RUBATO, SWELL_VEL, SWELL_MIN_S, SECTIONS
    )
    if timing:
        pc.timing = load_timing(timing)
    if vibrato:
        pc.vibrato = load_vibrato(vibrato)
    ports = {bk: m for bk, m in PORTS.items() if bk not in SLIDE_MARKS} if ports else {}
    return score.with_marks(pc, ports) if ports else pc


def load_vibrato(name: str) -> dict:
    """{(bar, index): (rate_hz, cents, rise_s), "default": (...)} from
    ``config/violin/vibrato/<name>.json``."""
    d = json.loads((ROOT / "config" / "violin" / "vibrato" / f"{name}.json").read_bytes())
    out = {
        (n["bar"], n["index"]): (n["rate_hz"], n["extent_cents"], n["onset_s"]) for n in d["notes"]
    }
    out["default"] = tuple(d["default"])
    return out


def load_timing(name: str) -> dict:
    """{(bar, index): (onset_s, end_s)} from ``config/violin/timing/<name>.json`` (the
    recording's seconds, its speed corrected)."""
    d = json.loads((ROOT / "config" / "violin" / "timing" / f"{name}.json").read_bytes())
    return {(n["bar"], n["index"]): (n["onset_s"], n["end_s"]) for n in d["notes"]}


def midi(name: str) -> int:
    from varimu.violin import score

    return score.midi(name)


def velocity(bar: int, beat: float) -> float:
    from varimu.violin import score

    return score.velocity(piece(), bar, beat)


def tempo_arch(bar: int, beat: float) -> float:
    """The phrase arch's local tempo factor at (bar, beat) (``RUBATO``)."""
    from varimu.violin import score

    return score.tempo_arch(piece(), bar, beat)


def dynamic_curve(notes, n: int, fs: float) -> np.ndarray:
    """``score.dynamic_curve`` for this piece."""
    from varimu.violin import score

    return score.dynamic_curve(piece(), notes, n, fs)


def schedule(bars: tuple[int, int], lead_s: float = 0.4):
    """Notes -> (events, strokes, notes as (t, end, midi, bar, beat, stroke, flags))."""
    from varimu.violin import score

    sch = score.schedule(piece(), bars, lead_s)
    return sch.events, sch.strokes, sch.notes


def pizz_spans(notes):
    from varimu.violin import score

    return score.pizz_spans(notes)


def _bow_change_dips(p: np.ndarray, strokes, fs: float) -> list[float]:
    w = int(0.02 * fs)
    env = np.sqrt(np.convolve(p * p, np.ones(w) / w, "same"))
    out = []
    for (a, _b), (c, _d) in zip(strokes[:-1], strokes[1:], strict=True):
        t = c  # the next stroke's start: the bow change
        if c - a < 0.4:
            continue
        i = int(t * fs)
        near = env[max(i - int(0.08 * fs), 0) : i + int(0.08 * fs)]
        q, r = int(0.4 * fs), int(0.15 * fs)
        around = np.concatenate([env[i - q : i - r], env[i + r : i + q]])
        if near.size and around.size:
            out.append(round(float(20 * np.log10(near.min() / np.median(around))), 2))
    return out


def _section_times(notes, sections=None) -> dict:
    out = {}
    for name, (b0, b1) in (SECTIONS if sections is None else sections).items():
        ns = [n for n in notes if b0 <= n[3] <= b1]
        if ns:
            out[name] = (ns[0][0], ns[-1][1])
    return out


def _motion(dv, vb, m, a, sch, ctl, fs, vl, dv_all) -> str:
    """A note's motion: S08's class of its sustain; a tremolo note's by its strokes (Helmholtz
    when most strokes are), a trilled note's by its trill notes (Helmholtz when 80 % of them have
    one slip a period: ``violin_articulations``)."""
    import violin_articulations as va

    from varimu.violin import player

    f0 = 440 * 2 ** ((m - 69) / 12)
    for t0, t1, kind in sch.articulations:
        # a harmonic's short segment under the ribbon: the averaged slip can't judge it (the notes
        # study judges its sound, ``philharmonia.harmonicity``: docs/VIOLIN_PLAN.md "Harmonics")
        if abs(t0 - a) < 1e-6 and kind in ("harmonic", "artificial"):
            return "harmonic"
        # a spiccato note: only its contact bows the string (``player.bounced_bow``); judged over
        # its force's peak half (from the first to the last sample at half the contact's peak
        # force or more: the landing's rise and the release's fall out, where the falling force
        # lets the string slide; session 13 judged the contact's last 60 %, release included)
        if abs(t0 - a) < 1e-6 and kind in ("spiccato", "ricochet"):
            i0, i1 = int(t0 * fs), int(t1 * fs)
            fsum = ctl.bow_force_n[i0:i1].sum(axis=1)
            if np.count_nonzero(fsum > 0) < int(0.01 * fs):
                return "off"
            half = np.flatnonzero(fsum >= 0.5 * fsum.max()) + i0
            lo, hi = int(half[0]), int(half[-1])
            if hi - lo < 3 * fs / f0:
                return "off"
            vb_c = float(np.median(np.abs(ctl.bow_v_m_s[lo:hi])))
            return vl.classify(dv_all[lo:hi], f0, vb_c, fs)
    for t0, t1, _r in sch.tremolo:
        if abs(t0 - a) < 1e-6:
            v = ctl.bow_v_m_s
            c = va.stroke_classes(dv_all, v, f0, int(t0 * fs), int(t1 * fs), fs)
            return "helmholtz" if c and c.count("helmholtz") > len(c) / 2 else "tremolo"
    for t0, t1, aux, rate, *how in sch.trills:
        if abs(t0 - a) < 1e-6:
            t1 = player.sounding_end(t0, t1, sch.articulations, sch.strokes)
            ok = va.trill_notes_ok(
                dv_all,
                ctl.bow_v_m_s,
                f0,
                440 * 2 ** ((aux - 69) / 12),
                t0,
                t1,
                player.TRILL_RATE if rate is None else rate,
                player.TRILL_END_S,
                bool(how) and how[0] == "upper",
                fs,
            )
            return "helmholtz" if ok and np.mean(ok) >= 0.8 else "trill-unsettled"
    return vl.classify(dv, f0, vb, fs)


def play(
    pc,
    bars: tuple[int, int],
    name: str,
    out_dir: Path,
    seed: int = 1,
    flat: bool = False,
    extra: dict | None = None,
    mute_kg: float = 0.0,
) -> dict:
    """A take of ``pc`` (a ``score.Piece``), bars ``bars``, with its analysis: ->
    ``out_dir/name{,_plate}.wav``, ``.png``, ``.json`` (each note's motion, the transients' shares,
    the bow-change dips, the sections' levels) and ``name_signals.npz`` (the radiated pressure at
    the engine's rate, the bow's speed). The score's tremolo and trills go to the player
    (``player.perform(tremolo=, trills=)``); ``mute_kg``: con sordino (``violin.simulate``)."""
    import sys

    sys.path.insert(0, str(ROOT / "scripts"))
    import violin_listen as vl
    import violin_multislip as vm

    from varimu.invented import common
    from varimu.violin import engine as en
    from varimu.violin import fingering as fg
    from varimu.violin import playback, player, score
    from varimu.violin import violin as vn

    if SLIDE_MARKS:
        pc = score.with_marks(pc, SLIDE_MARKS)
    sch = score.schedule(pc, bars)
    divided = []
    if BOWING:  # a slur longer than the bow divided at a downbeat (``bowing.divide_slurs``)
        from varimu.violin import bowing as bw

        sch, divided = bw.divide_slurs(sch)
    events, strokes, notes = sch.events, sch.strokes, sch.notes
    dur = notes[-1][1] + 0.8
    pizz, lh_pizz = score.pizz_spans(notes)
    n_ctl = int(dur * en.FS_SIM) + 2
    dyn = None if flat else score.dynamic_curve(pc, notes, n_ctl, en.FS_SIM)
    ornaments = {}
    if sch.tremolo:
        ornaments["tremolo"] = sch.tremolo
    if sch.trills:
        ornaments["trills"] = sch.trills
    if sch.articulations:
        ornaments["articulations"] = sch.articulations
    if sch.chords:
        ornaments["chords"] = sch.chords
    rules = None
    if sch.vibrato:
        # VIBRATO_DEPTH scales each note's swing (1 = the recording's)
        ornaments["vibrato_notes"] = [
            (t0, r, c * VIBRATO_DEPTH, *rest) for t0, r, c, *rest in sch.vibrato
        ]
    elif VIBRATO_RULES:
        from varimu.violin import vibrato_rules as vr

        style = vr.style(VIBRATO_RULES, RULES_DEPTH)
        starts = []
        for b0, _b1 in pc.phrases:
            k = next((j for j, nn in enumerate(notes) if nn[3] >= b0), None)
            if k:
                starts.append(notes[k][0])
        feats = vr.schedule_features(sch, starts or None)
        ornaments["vibrato_notes"] = vr.plan(feats, style)
        stops = vr.stopped_open_notes(notes, marked=sch.articulations)
        if stops:
            ornaments["articulations"] = list(sch.articulations) + stops
        rules = {
            "style": VIBRATO_RULES,
            "depth": style.depth,
            "level_c": style.level_c,
            "stopped_open": [(round(a, 3), k) for a, _b, k in stops],
        }
    bow_info = None
    if BOWING:
        from varimu.violin import bowing as bw

        bstrokes, _of_note = bw.schedule_strokes(sch)
        dirs = bw.plan(bstrokes)
        ornaments["bow_dirs"] = [(s.t0, d) for s, d in zip(bstrokes, dirs, strict=True)]
        bow_info = [[round(s.t0, 4), d] for s, d in zip(bstrokes, dirs, strict=True)]
    perform_kw = {
        "seed": seed,
        "natural": True,
        "vibrato": True,
        "strokes": strokes,
        **({"pizz": pizz, "lh_pizz": lh_pizz} if pizz or lh_pizz else {}),
        "dynamic": dyn,
    }

    def places_of(pl) -> list:
        at = {round(t, 6): q for t, _m, q, _l in pl.notes}
        return [at.get(round(a, 6)) for a, *_rest in notes]

    fing_info = None
    if FINGERING:
        fing, slides, places = fg.for_schedule(sch, FINGERING, SLIDES)
        ornaments["fingering"] = fing
        if slides:
            ornaments["slides"] = slides
        fing_info = {"style": FINGERING, "slides_mode": SLIDES}
    elif SLIDES == "all" or any(m is True or m == "auto" for m in sch.slides):
        # the note-by-note fingering read from a first pass of the controls (``player.perform``
        # takes seconds), repaired where a ``port`` note needs a shift on one string

        def run(fixed: list) -> list:
            kw = dict(ornaments, **({"fingering": fixed} if fixed else {}))
            return places_of(player.perform(events, dur, (vn.LENGTH_M,) * 4, **perform_kw, **kw)[1])

        fixed, slides, places, repaired = fg.greedy(sch, run, SLIDES)
        if fixed:
            ornaments["fingering"] = fixed
        if slides:
            ornaments["slides"] = slides
        fing_info = {"style": "greedy", "slides_mode": SLIDES, "repaired": repaired}
    if fing_info is not None:
        fing_info["slides"] = [round(t, 4) for t in ornaments.get("slides", [])]
        fing_info["places"] = [
            None if q is None else [q.string, q.finger, q.offset, q.position] for q in places
        ]
    ctl, plan = player.perform(events, dur, (vn.LENGTH_M,) * 4, **perform_kw, **ornaments)
    slide_rows = fg.slide_table(sch, ornaments.get("slides", []), plan.slides)
    out = vn.simulate(ctl, mute_kg=mute_kg)
    fs = en.FS_SIM
    motions = []
    placed = {round(t, 6): ps for t, ps in plan.chords}
    for (a, b, m, bar, beat, st, _f), (_t, _midi, p, _l) in zip(notes, plan.notes, strict=False):
        # a staccato / martelé note is judged up to its stroke's stop; a portato's dot played as a
        # louré (``player.PORTATO_MIN_SPEED`` > 0: the bow slows, it doesn't stop) sounds to its
        # end and is judged as a legato note (session 16 judged it as a staccato, over 48-120 ms
        # from its start: inside the change's transient, which legato's notes have too)
        b_full = b
        b = player.sounding_end(a, b, sch.articulations, sch.strokes)
        lo, hi = int((a + min(0.12, 0.4 * (b - a))) * fs), int(b * fs)
        if hi - lo < int(0.05 * fs) and b < b_full - 1e-6:
            # a short staccato / portato note (fast notes stopped early): its sounding part's last
            # 70 %, down to 20 ms (seven periods at F4)
            lo = int((a + 0.3 * (b - a)) * fs)
        # a crossing that leaves the note's string before its end (Elman's bar 5's A5, 35 ms early):
        # judged up to where its string's force falls under half its median, late in the window
        # (session 19: the string stopped slipping there and the note read raucous)
        fn = ctl.bow_force_n[lo:hi, p.string]
        if fn.size and np.median(fn) > 0:
            gone = np.flatnonzero(fn < 0.5 * np.median(fn))
            late = gone[gone > fn.size // 2]
            if late.size and late[0] >= int(0.05 * fs):
                hi = lo + int(late[0])
        if hi - lo < int(0.05 * fs) and not (b < b_full - 1e-6 and hi - lo >= int(0.02 * fs)):
            motions.append({"bar": bar, "beat": round(beat, 2), "midi": m, "motion": "short"})
            continue
        vb = float(np.median(np.abs(ctl.bow_v_m_s[lo:hi])))
        dv = out["slip"][lo:hi, p.string] * np.sign(ctl.bow_v_m_s[lo:hi])
        motions.append(
            {
                "bar": bar,
                "beat": round(beat, 2),
                "midi": m,
                "string": "GDAE"[p.string],
                "finger": p.finger,
                "stroke": st,
                "motion": _motion(
                    dv,
                    vb,
                    m,
                    a,
                    sch,
                    ctl,
                    fs,
                    vl,
                    out["slip"][:, p.string] * np.sign(ctl.bow_v_m_s + 1e-12),
                ),
                # the pre-Helmholtz transient from the note's start (scripts/violin_multislip.py)
                "settle_s": vm.settle_time(
                    out["slip"][int(a * fs) : hi, p.string]
                    * np.sign(ctl.bow_v_m_s[int(a * fs) : hi] + 1e-12),
                    440 * 2 ** ((m - 69) / 12),
                    ctl.bow_v_m_s[int(a * fs) : hi],
                    fs,
                ),
            }
        )
        ps = placed.get(round(a, 6))
        if ps is not None:
            # a chord's attack: each voice it holds from its own arrival (a rolled chord's upper
            # pair arrives after ``player.ROLL_S``; its lower pair, left, isn't judged), the worst
            # the chord's
            vs = []
            for q in ps:
                if len(ps) > 2 and q.string < ps[-2].string:
                    continue
                i_on = vm.voice_onset(ctl.bow_force_n[:, q.string], int(a * fs), lo, hi)
                vs.append(
                    vm.settle_time(
                        out["slip"][i_on:hi, q.string] * np.sign(ctl.bow_v_m_s[i_on:hi] + 1e-12),
                        440 * 2 ** ((player.OPEN_MIDI[q.string] + q.offset - 69) / 12),
                        ctl.bow_v_m_s[i_on:hi],
                        fs,
                    )
                )
            motions[-1]["voice_settle_s"] = vs
            motions[-1]["settle_s"] = float(np.max(vs)) if vs else motions[-1]["settle_s"]
    out_dir.mkdir(parents=True, exist_ok=True)
    x = vn.to_wav(out["radiated"], common.FS)
    # at the fixed playback level (soft passages play back soft: varimu.violin.playback)
    s = playback.finish(name, "take", x, root=out_dir)
    d = out_dir / name
    for suffix in ("", "_plate"):
        (d / f"take{suffix}.wav").replace(out_dir / f"{name}{suffix}.wav")
    (d / "take.png").replace(out_dir / f"{name}.png")
    for leftover in d.glob("*"):
        leftover.unlink()
    d.rmdir()
    timed = [n for n in motions if n["motion"] != "short"]
    summary = {
        **s,
        **(extra or {}),
        "bars": list(bars),
        "tempo_bpm": pc.tempo_bpm,
        "seed": seed,
        "helmholtz_share": float(np.mean([n["motion"] == "helmholtz" for n in timed])),
        # Guettler & Askenfelt (in Schoonderwaldt's thesis, 1.4): in professional playing 80-90 %
        # of attacks within the acceptance limits (here: settled within 90 ms), 20-50 % perfect
        "settled_90ms_share": float(np.mean([n["settle_s"] <= 0.09 for n in timed])),
        "settled_10ms_share": float(np.mean([n["settle_s"] <= 0.01 for n in timed])),
        "finger_k_n_m": vn.FINGER.k_n_m,
        "rubato": pc.rubato,
        "swell_vel": None if flat else pc.swell_vel,
        # legato: the radiated level's dip at each bow change between slurs (the quietest 20 ms
        # within 80 ms of it, re the median level 150-400 ms either side)
        "bow_change_dip_db": _bow_change_dips(out["radiated"], strokes, fs),
        "tremolo": sch.tremolo,
        "trills": sch.trills,
        "vibrato_rules": rules,
        "fingering": fing_info,
        "bow_dirs": bow_info,
        "divided_slurs": [list(k) for k in divided],
        "slides_started": {str(round(k, 4)): round(v, 4) for k, v in plan.slides.items()},
        # each expressive slide for the listener (``fingering.slide_table``): the note it reaches
        # (bar, n from 1, as ``--slide`` / ``--no-slide BAR:N`` take it), when it starts and lands
        "slides": slide_rows,
        "slide_marks": {f"{b}:{k}": m for (b, k), m in SLIDE_MARKS.items()},
        "notes": motions,
        # each note's time and place, for scripts/violin_soft.py's comparison with Iowa
        "note_times": [
            {"t": a, "end": b, "midi": m, "bar": bar, "string": "GDAE"[p.string]}
            for (a, b, m, bar, _beat, _st, _f), (_t, _m, p, _l) in zip(
                notes, plan.notes, strict=False
            )
        ],
        "section_spl_db": {
            sec: playback.spl_db(out["radiated"][int(lo * fs) : int(hi * fs)])
            for sec, (lo, hi) in _section_times(notes, pc.sections).items()
        },
    }
    (out_dir / f"{name}.json").write_text(
        json.dumps(summary, indent=1, ensure_ascii=False, default=str) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    np.savez_compressed(
        out_dir / f"{name}_signals.npz",
        radiated=out["radiated"].astype(np.float32),
        bow_v=ctl.bow_v_m_s.astype(np.float32),
    )
    print(name, "Helmholtz", round(summary["helmholtz_share"], 2), "of", len(timed), "notes")
    if summary["bow_change_dip_db"]:
        dips = np.percentile(summary["bow_change_dip_db"], (25, 50, 75))
        print("bow-change dip (dB, quartiles)", dips)
    print(
        "settled within 90 ms",
        round(summary["settled_90ms_share"], 2),
        "within 10 ms",
        round(summary["settled_10ms_share"], 2),
    )
    print(" ".join(f"{n['bar']}:{n['motion'][:1].upper()}" for n in motions))
    for r in slide_rows:
        print(
            f"slide bar {r['bar']}:{r['n']} {r['from']} -> {r['to']} ({r['semitones']:+d})"
            f" from {r.get('start_s', '?')} s, arrives {r['onset_s']} s"
        )
    return {**summary, "_out": out, "_ctl": ctl, "_plan": plan, "_schedule": sch}


def add_slide_args(ap) -> None:
    ap.add_argument(
        "--slides",
        default=SLIDES,
        choices=("style", "all", "none"),
        help="style (the fingering style's slides under the score's marks) | all (every shift on "
        "one string between connected notes a leap apart: the candidates) | none",
    )
    ap.add_argument(
        "--slide", nargs="*", default=[], help="BAR:N ... (or a set: elman) reached by a slide"
    )
    ap.add_argument(
        "--no-slide", nargs="*", default=[], help="BAR:N ... notes reached without (a 'noport')"
    )


def apply_slide_args(args) -> None:
    marks = {}
    for how, items in (("port", args.slide), ("noport", args.no_slide)):
        for it in items:
            for b, k in SLIDE_SETS.get(it) or [it.split(":")]:
                marks[(int(b), int(k))] = how
    globals().update(SLIDES=args.slides, SLIDE_MARKS=marks)


def main() -> None:
    from varimu.violin import player
    from varimu.violin import violin as vn

    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--bars", type=int, nargs=2, default=(3, 21))
    ap.add_argument("--name", default="meditation")
    ap.add_argument("--finger-k", type=float, default=0.0, help="the stop's stiffness (a study)")
    ap.add_argument("--set", nargs="*", default=[], help="player constants NAME=VALUE (a study)")
    ap.add_argument("--rubato", type=float, default=RUBATO, help="the phrase arch's amount")
    ap.add_argument("--swell", type=float, default=SWELL_VEL, help="the long notes' swell")
    ap.add_argument("--flat", action="store_true", help="each note at one dynamic (as before)")
    ap.add_argument("--timing", default=None, help="a recording's timing (elman_1919)")
    ap.add_argument(
        "--timing-rules",
        default=TIMING_RULES,
        help="VN5b: the timing rules in this style (elman_1919, the default; kth_defaults), or "
        "none (the phrase arch)",
    )
    ap.add_argument("--rubato-amount", type=float, default=None, help="the rules' amount")
    ap.add_argument("--timing-noise", default=TIMING_NOISE, help="style | white | none")
    ap.add_argument(
        "--vibrato",
        default="rules",
        help="rules (VN5a's, the default), sine (the CNSM player's constant sine, as before "
        "session "
        "20) or a recording's per note (elman_1919)",
    )
    ap.add_argument(
        "--style", default=VIBRATO_RULES, help="the rules' style (elman_1919, cnsm_soloist)"
    )
    ap.add_argument(
        "--vibrato-depth",
        type=float,
        default=None,
        help="a recording's per-note swing x this (default 1); with the rules, the style's level x "
        "this (default its own: Elman's 0.69)",
    )
    ap.add_argument(
        "--fingering",
        default=FINGERING,
        help="VN5c: greedy (the note-by-note fingering, the default) | cnsm_soloist (the "
        "planned fingering) | elman_1919 (planned, with Elman's slides)",
    )
    ap.add_argument(
        "--bowing",
        default="plan" if BOWING_PLAN else "none",
        help="VN5d: plan (the bowing plan's directions, the default) | none (start down, "
        "alternate)",
    )
    add_slide_args(ap)
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()
    apply_slide_args(args)
    per_note = args.vibrato not in ("rules", "sine")
    globals().update(
        RUBATO=args.rubato,
        SWELL_VEL=args.swell,
        VIBRATO_DEPTH=1.0 if args.vibrato_depth is None or not per_note else args.vibrato_depth,
        VIBRATO_RULES={"rules": args.style, "sine": ""}.get(args.vibrato, ""),
        RULES_DEPTH=args.vibrato_depth if args.vibrato == "rules" else None,
        FINGERING=None if args.fingering in (None, "none", "greedy") else args.fingering,
        BOWING=args.bowing == "plan",
    )
    for kv in args.set:
        k, v = kv.split("=")
        # a comma list is a tuple (STRING_FORCE=G,D,A,E)
        setattr(player, k, tuple(float(a) for a in v.split(",")) if "," in v else float(v))
    if args.finger_k:
        import dataclasses

        vn.FINGER = dataclasses.replace(vn.FINGER, k_n_m=args.finger_k)
    pc = piece(args.timing, args.vibrato if per_note else None)
    trules = None
    if args.timing_rules and args.timing_rules != "none":
        trules = rules_timing(
            pc,
            tuple(args.bars),
            args.timing_rules,
            args.rubato_amount,
            args.timing_noise,
            args.seed,
            KEYS,
        )
    play(
        pc,
        tuple(args.bars),
        args.name,
        Path(args.out),
        seed=args.seed,
        flat=args.flat,
        extra={
            "piece": "Massenet, Méditation (Thaïs), arr. Marsick, violin bars "
            f"{args.bars[0]}-{args.bars[1]}",
            "source": "cantorion.org/music/723 (public domain), transcribed",
            "set": args.set,
            "timing": args.timing,
            "timing_rules": trules,
            "vibrato": args.vibrato,
            "vibrato_depth": args.vibrato_depth,
            "score_ports": {f"{b}:{k}": m for (b, k), m in PORTS.items()},
        },
    )


if __name__ == "__main__":
    main()
