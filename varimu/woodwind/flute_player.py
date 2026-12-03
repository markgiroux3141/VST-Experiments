"""The flute's player: an interpretation (``varimu.performance.rules.Played``) turned into the
jet's controls (docs/FLUTE_PLAN.md "FL2: the measured player").

Per phrase (the notes between two breaths, one simulation each), the player:
- blows each note from its embouchure cell (a search's ``final``: jet length, lip opening, aim,
  lip coverage, the face) at a **breath on one curve for the whole line**: the cells' breaths
  smoothed over neighbouring notes (``Cells.breath``) times Fletcher's median pressure (which
  rises with the note's frequency), times the
  interpretation's dynamic, split between the breath and the lip opening (``dynamic_scales``),
  the breath clipped to the searches' grid 0.8-1.5. The
  searched cells' own pressures (0.8 / 1.0 / 1.2 / 1.5 x, chosen per note) are not used: they
  made neighbours jump (bar 14's D6 +8 dB over B5 / A5 at 0.8 x, a weaker regime);
- moves the embouchure to each note over ``EMB_GLIDE_S``, a little ahead (``EMB_LEAD_S``);
- moves each finger on its own clock: a lateness per control drawn once (``FINGER_BIAS_S``),
  jitter per move, the move's own duration spread (``air.FINGER_*``'s values, Almeida et al.
  2009 on the clarinet; provisional for the flute);
- tongues each tongued note with a seal held ``TONGUE_HOLD_S`` and a rise ``TONGUE_RISE_S``, each
  drawn per note within +-``TONGUE_SPREAD`` (Ernoult's thesis 2016: players' rises 8-15 ms);
- breathes vibrato into the notes the interpretation marks (``Vibrato``: rate and breath depth,
  the breath share calibrated so the measured pitch depth meets the style's).
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from scipy import signal

from varimu.invented.common import rng
from varimu.performance.rules import Played, Style
from varimu.woodwind import flute as fl
from varimu.woodwind import jet
from varimu.woodwind import vibrato as vb
from varimu.woodwind.air import FINGER_BIAS_S, FINGER_JITTER_S, FINGER_SPEED_SPREAD, FS_SIM

BASE_P = 1.15  # a line's breath without cells to follow, x Fletcher's median (provisional)
# The line's breath per note: the cells' searched breaths, the median over BREATH_SPAN semitones
# either side (2026-12-02: the tone round's cells get their octave harmonic partly from 1.8-2.2 x
# on the high notes, which one BASE_P for all notes threw away; the median keeps neighbours
# within ~0.3 x of each other, where the cells alone jumped 0.8 -> 1.5, bar 14's loud D6).
BREATH_SPAN = 2
BREATH_FROM_CELLS = True  # False: every note at BASE_P (before 2026-12-02's tone round)
P_RANGE = (0.8, 2.2)  # the searches' grid
# A dynamic of D dB is blown as the breath and the lip opening each scaled by
# 10^(D / 20 / LEVEL_SLOPE / 2): the model's level follows each as ~0.45 of its change in dB
# (held notes G4-A5 on search_v4a's cells, 2026-12-02: p 0.8 -> 1.5 x +2.0-2.6 dB, h x 1.25
# +0.7-1.0 dB, both +2.1-2.4 dB; pitch +10-20 c at p x 1.3). Fletcher 1975's players open
# the lips as they blow louder. The model's range is about half a player's (FL3).
LEVEL_SLOPE = 0.45
H_RANGE = (0.7, 1.6)  # the lip opening's scale, re the cell's
EMB_GLIDE_S = 0.03
EMB_LEAD_S = 0.008
FINGER_S = 0.012  # a pad's travel (Almeida, Chow, Smith & Wolfe 2009: 10-16 ms)
TONGUE_HOLD_S = 0.010
TONGUE_RISE_S = 0.012
TONGUE_CLOSE_S = 0.004
TONGUE_SPREAD = 0.25  # each tongue's hold and rise within +- this share (provisional)
# The vibrato's breath swing: Fletcher's +-10 % gives the model 2.1 c rms of pitch and 0.2 dB
# of level in the Sarabande (Goff: 7.2 c, 0.9 dB), so the swing is scaled to the style's pitch
# depth (design: calibrated to Goff's measured vibrato, the model's p-sensitivity being low).
VIB_BREATH = 0.10  # the main flute's own split replaces it below (its config's player.vibrato)
VIB_CENTS_AT = 2.1  # the pitch depth (cents rms) VIB_BREATH gives
VIB_MAX = 0.35
# The vibrato on the jet's drive as well (the drive's mode only), in phase with the breath: the
# lips' aperture yielding to the breath's swing (Fletcher 1975: the lip opening follows the
# pressure). On the drive the model's partials move with the jet's flux and the pitch hardly does
# (FLUTE_TONE_FABLE.md 8.2), where the breath alone moves the pitch (the main Sarabande: 5.9 c,
# h1 / h2 / h3 0.51 / 1.81 / 1.16 dB; Goff 5.3 c, 0.90 / 1.68 / 1.78). 0: the breath alone.
VIB_DRIVE = 0.0
# The main flute's split (since 2026-12-02's drive search: breath 0.08, drive 0.12, calibrated on
# the Sarabande to Goff's: 5.8 c, h1 / h2 / h3 0.82 / 1.90 / 2.05 dB).
_VIB = fl.main_flute().vibrato or {}
VIB_BREATH = _VIB.get("breath", VIB_BREATH)
VIB_DRIVE = _VIB.get("drive", VIB_DRIVE)
TAIL_S = 0.25


@dataclass
class Cells:
    """Embouchure cells per MIDI note (a search's ``final`` dicts)."""

    by_midi: dict[int, dict]

    def breath(self, midi: int) -> float:
        """The line's breath for a note (x Fletcher's median): the cells' searched breaths, the
        median over BREATH_SPAN semitones either side (BASE_P where the cells carry none)."""
        if not BREATH_FROM_CELLS:
            return BASE_P
        ps = [c["p"] for m, c in self.by_midi.items() if abs(m - midi) <= BREATH_SPAN and "p" in c]
        return float(np.median(ps)) if ps else BASE_P

    def of(self, midi: int) -> dict:
        return self.by_midi[min(self.by_midi, key=lambda m: abs(m - midi))]


# A dynamic as a blend of two cell sets (HANDOFF_FLUTE_ADOPT.md step 4; the oboe's pp / mf
# pattern): each note's soft (pp) and loud (mf) cells, searched with their own level lines and
# tuned on their own coverage (``scripts/flute_search.py``), mixed by a share. A note's share is
# the piece's base share plus its dynamic over BLEND_SPAN_DB (the searched cells' mf step,
# flute_search.LEVEL_MF_DB) stretched by BLEND_GAIN (the interpretation's notes vary 1.4 dB sd on
# the approved take, Goff's 3.1). Breath, jet length, lip opening (in log), aim and coverage all
# blend, so the pitch holds as the breath changes (each end tuned at its own breath). This
# replaces ``dynamic_scales``' equal scaling of breath and lips, the mechanism of the soft notes'
# over-driven tone (narrow lips: the jet swings past the edge).
BLEND_SPAN_DB = 6.0
BLEND_GAIN = 2.0  # design: chosen (toward Goff's spread)


@dataclass
class Blend:
    """Two cell sets and a piece's base share (0 = the soft set, 1 = the loud)."""

    soft: Cells
    loud: Cells
    base: float = 0.35

    def share(self, dyn_db: float) -> float:
        return float(np.clip(self.base + BLEND_GAIN * dyn_db / BLEND_SPAN_DB, 0.0, 1.0))

    def at(self, midi: int, dyn_db: float) -> tuple[dict, float]:
        """The blended cell and its breath (x Fletcher's median) for a note at a dynamic."""
        s = self.share(dyn_db)
        a, b = self.soft.of(midi), self.loud.of(midi)
        pa, pb = self.soft.breath(midi), self.loud.breath(midi)
        ha, hb = a["w"] / a["wh"], b["w"] / b["wh"]
        w = (1 - s) * a["w"] + s * b["w"]
        h = math.exp((1 - s) * math.log(ha) + s * math.log(hb))
        c = {
            "w": w,
            "wh": w / h,
            "yh": (1 - s) * a.get("yh", fl.Y0_OVER_H) + s * b.get("yh", fl.Y0_OVER_H),
            "window_r": (1 - s) * a.get("window_r", fl.WINDOW_R_M)
            + s * b.get("window_r", fl.WINDOW_R_M),
        }
        return c, (1 - s) * pa + s * pb

    def breath(self, midi: int) -> float:
        return self.at(midi, 0.0)[1]

    def of(self, midi: int) -> dict:
        return self.at(midi, 0.0)[0]


# The dynamic on the jet's drive (HANDOFF_FLUTE_ADOPT.md step 6; docs/fable/FLUTE_TONE_FABLE.md
# section 8; the user preferred the prototype take ``sarabande_ern_width``, 2026-12-02). The cells'
# breath and lip opening stay; the dynamic scales the jet's source (``JetControls.drive``: how much
# of the hole's width the jet covers). Each note's drive is solved from a level line through its
# measured level against the drive (the main flute's ``drive`` table, from
# ``fable_flute_width.py --pitch-table``): DRIVE_C5 at C5, DRIVE_SLOPE_DB per octave (the prototype
# held one base drive for every note and its balance rose +7.7 dB per octave), the note's dynamic
# stretched by DRIVE_GAIN dB per dB. The coverage holds the pitch as the drive moves (each note's
# cents against the drive and its cents per relative coverage). design: chosen.
# 1.2 and +5 leave the low notes room to play louder (at 1.4 / +4 C4-E4 sat at the table's 2.8
# at the piece's level) and keep C5's soft end over 0.8, where second-octave notes stop speaking.
DRIVE_C5 = 1.2  # the drive at C5 at the piece's level (the prototype's WIDTH_BASE was 1.4)
DRIVE_SLOPE_DB = 5.0  # the level line per octave (the handoff: +4 to +6; Goff -0.7)
DRIVE_GAIN = 1.5  # dB of level per dB of the interpretation's dynamic (its notes 1.4 dB sd)
COVERAGE_LIMITS = (0.75, 1.15)  # the window's radius, x Dickens's 3.9 mm (the searches')
# The jet's coverage regrows as the tongue releases (the lip slit opening across): the drive's
# excess over 1 follows the tongue's envelope through a one-pole lag. At full drive from the
# tongue's release, the jet front's arrival kick (linear in the drive, while the steady tone
# saturates) clicked at 8 tongued low notes 15-25 dB over the notes' 6-16 kHz level (the
# approved take: none). design: chosen.
DRIVE_LAG_S = 0.015


@dataclass
class Drive:
    """Per MIDI note, the level (dB SPL) and pitch (cents) against the drive, and the cents per
    relative change of the uncovered window."""

    table: dict[int, dict]
    # The level line in dB SPL ({"c5_db", "slope_db"}: a drive search's flute); None: C5 at
    # DRIVE_C5's level in the table, DRIVE_SLOPE_DB per octave.
    line: dict | None = None

    def _row(self, midi: int) -> dict:
        return self.table[min(self.table, key=lambda m: abs(m - midi))]

    def level_at(self, midi: int, x: float) -> float:
        r = self._row(midi)
        return float(np.interp(math.log(x), np.log(r["x"]), r["spl_db"]))

    def at(self, midi: int, dyn_db: float) -> tuple[float, float]:
        """(drive, relative coverage change) for a note at a dynamic. A row's pitch is re its
        ``x_ref`` (the drive its coverage was tuned at; 1 when absent)."""
        r = self._row(midi)
        if self.line:
            ref, slope = self.line["c5_db"], self.line["slope_db"]
        else:
            ref, slope = self.level_at(72, DRIVE_C5), DRIVE_SLOPE_DB
        want = ref + slope * (midi - 72) / 12 + DRIVE_GAIN * dyn_db
        lv, xs = np.asarray(r["spl_db"]), np.log(r["x"])
        order = np.argsort(lv)
        x = float(np.exp(np.interp(want, lv[order], xs[order])))  # clipped to the table's range
        x0 = math.log(r.get("x_ref", 1.0))
        off = float(np.interp(math.log(x), xs, r["cents"]) - np.interp(x0, xs, r["cents"]))
        k = -off / r["cents_per_window"] if r.get("cents_per_window") else 0.0
        return x, k


def cell_embouchure(midi: int, c: dict, p: float) -> fl.Embouchure:
    """A cell's embouchure at breath ``p`` x Fletcher's median (``flute_embouchure.emb_of``'s
    reading of a cell)."""
    med = fl.median_embouchure(midi)
    w = med.jet_w_m * c.get("w", 1.0)
    h = w / c.get("wh", fl.W_OVER_H)
    return fl.Embouchure(
        med.pressure_pa * p,
        w,
        h,
        c.get("yh", fl.Y0_OVER_H) * h,
        c.get("window_r", med.window_r_m),
        med.face * c.get("face", 1.0),
    )


def dynamic_scales(dyn_db: float, base: float = BASE_P) -> tuple[float, float]:
    """(breath x Fletcher's median, lip opening x the cell's) for a dynamic in dB."""
    s = 10 ** (dyn_db / 20 / LEVEL_SLOPE / 2)
    return float(np.clip(base * s, *P_RANGE)), float(np.clip(s, *H_RANGE))


# Each second-octave note's register floor (``scripts/flute_register_floor.py``): the least breath
# (x Fletcher's median) at which it holds its register when started over the note before, per lip
# opening (x the cell's), vibrato on. Without it soft phrase ends (breath 0.8, lips 0.7) let G#5 /
# A5 fall to the octave below (the Sarabande at 75.6 s, the user: "like an oboe"). The main
# flute's are frozen in config/woodwind/flute.json (``flute.main_flute``).
def _load_floors(path: Path) -> dict[int, tuple[list[float], list[float]]]:
    d = json.loads(path.read_text(encoding="utf-8"))
    return {int(m): (v["h"], v["p_floor"]) for m, v in d["notes"].items()}


FLOORS = dict(fl.main_flute().floors)
# The line's breath in the drive's mode: "median" (``Cells.breath`` raised to the register floors)
# or "cell" (each note's own cell's breath; a drive search's flute, ``MainFlute.breath``).
BREATH = fl.main_flute().breath


def use_floors(path: Path) -> None:
    """The register floors from a measurement's file (``flute_register_floor.py``'s), for
    studies."""
    global FLOORS
    FLOORS = _load_floors(path)


FLOOR_MARGIN = 1.1  # the breath over a note's measured floor (provisional)


def note_scales(midi: int, dyn_db: float, base: float = BASE_P) -> tuple[float, float]:
    """The breath and lip opening for a note at a dynamic: ``dynamic_scales``, the breath raised
    to the note's register floor at that lip opening (softness then comes from the lips)."""
    ps, hs = dynamic_scales(dyn_db, base)
    if midi in FLOORS:
        h, pf = (np.asarray(v, float) for v in FLOORS[midi])
        ok = np.isfinite(pf)
        if ok.any():
            # Where no breath holds the note at this lip opening (soft high notes), the lips
            # open to the narrowest opening that holds: a high note can't be played as softly.
            # The breath keeps FLOOR_MARGIN over the floor (the floors were measured after four
            # kinds of note before; a D5 -> C6 leap at the floor itself fell, the Sarabande at
            # 83.1 s); where that passes the breath's range the lips open further instead.
            hs = float(max(hs, h[ok].min()))
            for hh in np.linspace(hs, h[ok].max(), 25):
                floor = FLOOR_MARGIN * float(np.interp(hh, h[ok], pf[ok]))
                if floor <= P_RANGE[1]:
                    break
            hs = float(hh)
            ps = float(min(max(ps, floor), P_RANGE[1]))
    return ps, hs


def controls(phrase: list[Played], cells: Cells | Blend, style: Style, seed: int, turb: float,
             vibrato: bool = True, scales: list[tuple[float, float]] | None = None,
             drive: Drive | None = None) -> jet.JetControls:  # fmt: skip
    """One phrase's controls, its first onset at t = 0 (``scales``: each note's (breath, lip
    opening) in place of ``note_scales``, for studies)."""
    flute = fl.pearl_pf661()
    g = rng(seed, "flute player")
    t0 = phrase[0].onset_s
    end = phrase[-1].onset_s + phrase[-1].dur_s - t0
    n = int(round((end + TAIL_S) * FS_SIM))
    t = np.arange(n) / FS_SIM
    starts = np.array([p.onset_s - t0 for p in phrase])
    idx = np.clip(np.searchsorted(starts, t, side="right") - 1, 0, len(phrase) - 1)
    keys = ("pressure_pa", "jet_w_m", "lip_h_m", "y0_m", "window_r_m", "face")
    embs, fingers = [], []
    for k, p in enumerate(phrase):
        if scales:
            (ps, hs), c = scales[k], cells.of(p.midi)
        elif isinstance(cells, Blend):
            (c, ps), hs = cells.at(p.midi, p.dyn_db), 1.0
        elif drive is not None:  # the cell's breath (over its floor) and lips; the drive below
            c, hs = cells.of(p.midi), 1.0
            if BREATH == "cell":
                ps = float(c["p"])
            else:
                ps = note_scales(p.midi, 0.0, cells.breath(p.midi))[0]
        else:
            ps, hs = note_scales(p.midi, p.dyn_db, cells.breath(p.midi))
            c = cells.of(p.midi)
        e = cell_embouchure(p.midi, c, ps)
        e = replace(e, lip_h_m=e.lip_h_m * hs, y0_m=e.y0_m * hs)  # the aim keeps its y0 / h
        embs.append([getattr(e, k) for k in keys])
        fingers.append(fl.lifts_of(fl.holes_of(fl.DICKENS_STRINGS[fl.CHART[p.midi][0]]), flute))
    emb = _glide(np.array(embs)[idx], EMB_GLIDE_S, EMB_LEAD_S)
    lifts = _fingers(np.array(fingers), starts, n, g)
    # The breath: on through the phrase, a tongue at each tongued note after the first.
    breath = np.ones(n)
    a0 = 0.0
    rise = TONGUE_RISE_S * (1 + TONGUE_SPREAD * g.uniform(-1, 1))
    breath = np.where(t < a0 + rise, np.minimum(breath, np.clip(t / rise, 0, 1)), breath)
    for k, p in enumerate(phrase[1:], start=1):
        if not p.tongued:
            continue
        hold = TONGUE_HOLD_S * (1 + TONGUE_SPREAD * g.uniform(-1, 1))
        rise = TONGUE_RISE_S * (1 + TONGUE_SPREAD * g.uniform(-1, 1))
        a = starts[k]
        d = t - (a - hold - TONGUE_CLOSE_S)
        close = 0.5 + 0.5 * np.cos(np.pi * np.clip(d / TONGUE_CLOSE_S, 0, 1))
        r = np.clip((t - a) / rise, 0, 1)
        dip = np.where(d < TONGUE_CLOSE_S, np.where(d < 0, 1.0, close), r)
        breath = breath * dip
    rel = np.clip((end - t) / 0.02, 0, 1)
    breath = np.where(t > end - 0.02, breath * rel, breath)
    pressure = emb[:, 0] * breath
    tongue = breath.copy()  # the tongue's (and the phrase end's) envelope, before the vibrato
    wave = None  # the vibrato's swing per sample (envelope x oscillator), -1 .. 1
    if vibrato:
        v = vb.Vibrato(
            rate_hz=style.vibrato_hz,
            breath=min(VIB_MAX, VIB_BREATH * style.vibrato_cents / VIB_CENTS_AT),
            min_note_s=style.vibrato_min_s,
        )
        spans = [(p.onset_s - t0, p.onset_s - t0 + p.dur_s) for p in phrase if p.vibrato]
        if spans:
            env, osc = vb.envelope(n, spans, v), vb.oscillator(n, v, seed)
            pressure = pressure * (1 + v.breath * env * osc)  # (as before: bit for bit)
            wave = env * osc
    window = emb[:, 4]
    jd = None
    if drive is not None:
        xk = np.array([drive.at(p.midi, p.dyn_db) for p in phrase])
        both = _glide(xk[idx], EMB_GLIDE_S, EMB_LEAD_S)
        a_lag = math.exp(-1.0 / (DRIVE_LAG_S * FS_SIM))
        lagged = signal.lfilter([1 - a_lag], [1, -a_lag], tongue, zi=[a_lag * tongue[0]])[0]
        jd = 1.0 + (both[:, 0] - 1.0) * np.minimum(lagged, tongue)
        if wave is not None and VIB_DRIVE:
            jd = jd * (1 + VIB_DRIVE * wave)
        lo, hi = (fl.WINDOW_R_M * v for v in COVERAGE_LIMITS)
        window = np.clip(window * (1 + both[:, 1]), lo, hi)
    return jet.JetControls(
        mouth_pa=pressure, jet_w_m=emb[:, 1], lip_h_m=emb[:, 2], y0_m=emb[:, 3],
        window_r_m=window, hole_lift_m=lifts, face=emb[:, 5], turbulence=np.full(n, turb),
        drive=jd,
    )  # fmt: skip


def _glide(x: np.ndarray, width_s: float, lead_s: float) -> np.ndarray:
    """A moving average of the step functions (linear ramps of the glide's width), led."""
    w = max(int(width_s * FS_SIM), 1)
    pad = np.concatenate([np.repeat(x[:1], w, axis=0), x, np.repeat(x[-1:], w, axis=0)])
    # np.convolve(pad, ones(w) / w, "same") by a running sum (linear time, the same window).
    # "same" mode: output i is the mean of pad[i - w // 2 : i - w // 2 + w] (zeros outside).
    c = np.concatenate([np.zeros((1, x.shape[1])), np.cumsum(pad, axis=0)])
    i = np.arange(pad.shape[0])
    lo = np.clip(i - w // 2, 0, pad.shape[0])
    hi = np.clip(i - w // 2 + w, 0, pad.shape[0])
    y = (c[hi] - c[lo]) / w
    shift = int(lead_s * FS_SIM)
    return y[w + shift : w + shift + x.shape[0]]


def _fingers(
    per_note: np.ndarray, starts: np.ndarray, n: int, g: np.random.Generator
) -> np.ndarray:
    """Each pad's height over time: at each change a linear move of FINGER_S x (1 +- spread),
    starting at the note's onset plus the pad's own lateness and a jitter (the first note's
    fingering set before the breath)."""
    holes = per_note.shape[1]
    bias = g.uniform(0.0, FINGER_BIAS_S, holes) - 0.5 * FINGER_BIAS_S  # centred on the onset
    out = np.tile(per_note[0], (n, 1)).astype(float)
    for h in range(holes):
        col = out[:, h]
        for k in range(1, len(starts)):
            a, b = per_note[k - 1, h], per_note[k, h]
            if a == b:
                continue
            t_on = starts[k] + bias[h] + FINGER_JITTER_S * g.standard_normal()
            dur = FINGER_S * max(0.3, 1 + FINGER_SPEED_SPREAD * g.standard_normal())
            i0 = max(int(round(t_on * FS_SIM)), 0)
            i1 = min(max(int(round((t_on + dur) * FS_SIM)), i0 + 1), n)
            ramp = np.linspace(a, b, i1 - i0, endpoint=False) if i1 > i0 else np.array([])
            col[i0:i1] = ramp
            col[i1:] = b
    return out
