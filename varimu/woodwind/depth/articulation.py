"""Articulation measured as clarinettists' was (docs/CLARINET_DEPTH_PLAN.md, the order's step 1).

Pàmies-Vilà, Hofmann & Chatziioannou 2018, "Analysis of tonguing and blowing actions during clarinet
performance" (Front. Psychol. 9:617; ``cache/woodwind/sources/clarinet/fpsyg-09-00617.pdf``): eleven
players, a German Bb clarinet, a soft synthetic reed, mouth and mouthpiece pressure (7.5 cm from the
tip) and the reed's bending, their Fig. 2's melody legato / portato / staccato x 60 / 120 bpm
x p / f.

``MELODY``: their Fig. 2 as printed (written pitch, G major, all eighths, a rest ending each bar):
G3 A3 B3 C4 D4 D4 D4 | D4 E4 F#4 G4 A4 A4 A4 | A4 F#4 A4 F#4 G4 G4 G4 | E4 C4 E4 C4 D4 D4 D4,
played once (their repeat sign not taken).

``measure`` reads a run with their definitions (Sec. 2.4):
- p̂_m, the blowing pressure: the mouth pressure's moving average over T1 = 5.6 ms (their lowest
  note's period);
- p̃, the mouthpiece pressure's envelope: an upper envelope over 2 T1 (here a running maximum over
  2 T1, then a moving average over 2 T1: their "low-pass upper-envelope filter" isn't specified
  further);
- per note: T_A from p̃'s first 5 % to its first 95 % of the note's peak, T_R from its last 95 % to
  its last 5 %; where p̃ doesn't fall under 5 % between notes (legato, usually portato), the minimum
  between them ends one note and starts the next (then no T_sil);
- T_sil, a note's end (5 %) to the next note's start (5 %);
- P_d, at each transition: the maximum of p̂_m over the note before (its 95 % span) less the minimum
  from there to the next note's first 95 %;
- T_c, the tongue's contact (here the tongue control >= 0.5: an input of the player, not measured),
  T_ce from the contact to the note's end, p̂_m;e the blowing pressure at the note's end;
- and from Sec. 3.3: p̃'s mean over the notes' plateaus (2.6 kPa forte, 1.7 piano measured) and its
  ratio to p̂_m (their ~0.63-0.65).

Our "mouthpiece" is the engine's node 0 (the reed's end of a bore shortened by the mouthpiece's
volume deficit), not 7.5 cm down: for the fundamental the two differ by < 3 %.

``performance`` builds the player's controls for a condition. Articulation is what the model's
player (``air.perform``) can be told, the keys' timing: legato keys overlap 10 ms
(``legato_phrase``; a repeated note can't be slurred, so it is tongued as in portato, and
legato's statistics are read on the slurred transitions only); portato and staccato release
each key before the next so the tongue's contact is their measured T_c (portato 37 ms;
staccato technique I, the tongue stopping the note: 347 ms slow, 115 ms fast). The tongue
rests on the reed from a key's release until ``air.TONGUE_DELAY_S`` after the next key, so
the gap is T_c less that. The breath: "ours" the clarinet's law (``clarinet.perform``,
velocities p 0.12 / f 0.6 as ``scripts/reed_phrases.py``), or "measured" their Table 1's mean
p̂_m held in pascals (the same ramps, ``air.perform``'s breath scaled; the attack's overshoot on
tongued notes as the clarinet's). Nothing in the model changes.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np
from scipy import ndimage

from .. import air

FS = air.FS_SIM
T1_S = 5.6e-3  # their T1, the lowest note's period
SPEAKS = 0.1  # a note speaks if its envelope's peak reaches this x its blowing pressure's

# Fig. 2, written: (name, eighths); the rests are an eighth each.
_BARS = (
    ("G3", "A3", "B3", "C4", "D4", "D4", "D4"),
    ("D4", "E4", "F#4", "G4", "A4", "A4", "A4"),
    ("A4", "F#4", "A4", "F#4", "G4", "G4", "G4"),
    ("E4", "C4", "E4", "C4", "D4", "D4", "D4"),
)
MELODY = tuple(_BARS)

ARTICULATIONS = ("legato", "portato", "staccato")
TEMPI = (60, 120)
DYNAMICS = ("p", "f")
OUR_VEL = {"p": 0.12, "f": 0.6}  # scripts/reed_phrases.py DYN["clarinet"]
PORTATO_TC_S = 0.037  # Table 1
STACCATO_TC_S = {60: 0.347, 120: 0.115}  # Table 1, technique I
# Table 1, technique II (slow only: the breath stops the note, the tongue touches the reed briefly
# before the next): "staccato_ii" in ``schedule``
STACCATO_II_TC_S = 0.064
LEGATO_OVERLAP_S = 0.01
START_S = 0.1
TAIL_S = 0.6


def measured_breath_pa(art: str, tempo: int, dyn: str) -> float:
    """Table 1's mean p̂_m (legato as portato, their asterisk)."""
    if dyn == "p":
        return 2700.0
    if tempo == 60:
        return 3800.0
    return 4200.0 if art == "staccato" else 4100.0


# Table 1 [mean, sd] (ms or kPa); keys (articulation, tempo, dynamic); staccato = technique I.
# T_c, T_sil, T_ce of staccato are given per tempo; T_R of portato for all conditions.
TABLE1 = {
    ("portato", 60, "p"): {
        "T_c": (37, 14),
        "mean_pm": (2.7, 0.3),
        "T_A": (48, 18),
        "T_R": (44, 26),
    },
    ("portato", 60, "f"): {
        "T_c": (37, 14),
        "mean_pm": (3.8, 0.6),
        "T_A": (40, 18),
        "T_R": (44, 26),
    },
    ("portato", 120, "p"): {
        "T_c": (37, 14),
        "mean_pm": (2.7, 0.3),
        "T_A": (46, 16),
        "T_R": (44, 26),
    },
    ("portato", 120, "f"): {
        "T_c": (37, 14),
        "mean_pm": (4.1, 0.6),
        "T_A": (33, 10),
        "T_R": (44, 26),
    },
    ("staccato", 60, "p"): {
        "T_c": (347, 27),
        "T_sil": (302, 43),
        "mean_pm": (2.7, 0.3),
        "P_d": (1.2, 0.4),
        "T_ce": (53, 18),
        "pm_e": (2.3, 0.6),
        "T_A": (38, 19),
        "T_R": (110, 21),
    },
    ("staccato", 60, "f"): {
        "T_c": (347, 27),
        "T_sil": (302, 43),
        "mean_pm": (3.8, 0.6),
        "P_d": (2.2, 1.0),
        "T_ce": (53, 18),
        "pm_e": (3.4, 0.9),
        "T_A": (32, 8),
        "T_R": (110, 21),
    },
    ("staccato", 120, "p"): {
        "T_c": (115, 31),
        "T_sil": (84, 37),
        "mean_pm": (2.7, 0.3),
        "P_d": (1.1, 0.5),
        "T_ce": (53, 18),
        "pm_e": (2.3, 0.6),
        "T_A": (33, 10),
        "T_R": (82, 20),
    },
    ("staccato", 120, "f"): {
        "T_c": (115, 31),
        "T_sil": (84, 37),
        "mean_pm": (4.2, 0.6),
        "P_d": (0.8, 0.5),
        "T_ce": (53, 18),
        "pm_e": (3.4, 0.9),
        "T_A": (29, 8),
        "T_R": (82, 20),
    },
    ("legato", 60, "p"): {"mean_pm": (2.7, 0.3)},
    ("legato", 60, "f"): {"mean_pm": (3.8, 0.6)},
    ("legato", 120, "p"): {"mean_pm": (2.7, 0.3)},
    ("legato", 120, "f"): {"mean_pm": (4.1, 0.6)},
}
# Sec. 3.3: the mouthpiece envelope's mean over all conditions, kPa (mean, sd).
ENVELOPE_KPA = {"f": (2.6, 0.4), "p": (1.7, 0.2)}


@dataclass(frozen=True)
class Note:
    written: str
    on_s: float
    off_s: float
    tongued: bool  # the player tongues it (from silence)
    after_rest: bool = False  # the first of a bar (a rest before it)


def schedule(art: str, tempo: int) -> list[Note]:
    eighth = 30.0 / tempo
    notes: list[Note] = []
    t = START_S
    if art == "portato":
        gap = PORTATO_TC_S - air.TONGUE_DELAY_S
    elif art == "staccato":
        gap = STACCATO_TC_S[tempo] - air.TONGUE_DELAY_S
    elif art == "staccato_ii":
        gap = STACCATO_II_TC_S - air.TONGUE_DELAY_S
    else:
        gap = PORTATO_TC_S - air.TONGUE_DELAY_S  # a repeated note in legato: tongued
    for bar in MELODY:
        for k, w in enumerate(bar):
            last = k == len(bar) - 1
            nxt = None if last else bar[k + 1]
            prev = notes[-1] if notes and k > 0 else None
            tongued = k == 0 or art != "legato" or (prev is not None and prev.written == w)
            if art == "legato" and nxt is not None and nxt != w:
                off = t + eighth + LEGATO_OVERLAP_S
            elif last:
                off = t + eighth  # the rest follows: the note runs into it as a breath
                if art != "legato":
                    off = t + eighth - gap
            else:
                off = t + eighth - gap
            notes.append(Note(w, t, off, tongued, k == 0))
            t += eighth
        t += eighth  # the rest
    return notes


def events(notes: list[Note], vel: float) -> list[air.Event]:
    from .. import clarinet as cl

    ev = []
    for n in notes:
        m = cl.midi_of(n.written) - cl.WRITTEN_SHIFT
        ev += [air.Event(n.on_s, m, True, vel), air.Event(n.off_s, m, False)]
    return sorted(ev, key=lambda e: (e.t_s, e.on))


def performance(
    art: str,
    tempo: int,
    dyn: str,
    breath: str,
    seed: int = 1,
    gestures: str | None = None,
    releases: str | None = None,
):
    """(controls, notes, seconds) for a condition; ``breath`` "ours" (the clarinet's default law),
    "level" / "players" (that law of ``clarinet.perform``), or "measured" (Table 1 in pascals);
    ``gestures`` the breath between tongued notes (``clarinet.GESTURES`` unless given)."""
    from .. import clarinet as cl
    from .. import loudness

    notes = schedule(art, tempo)
    seconds = notes[-1].off_s + TAIL_S
    if breath in ("ours", "level", "players"):
        ev = events(notes, OUR_VEL[dyn])
        law = {} if breath == "ours" else {"law": breath}  # ours: the clarinet's default law
        ctl = cl.perform(ev, seconds, seed=seed, gestures=gestures, releases=releases, **law)
    elif breath == "measured":
        vel = 0.5
        ev = events(notes, vel)
        ctl = cl._perform(cl.KEYWORK, cl.HOLE_B, ev, seconds, seed)
        target = measured_breath_pa(art, tempo, dyn)
        ctl = replace(
            ctl, mouth_pa=ctl.mouth_pa * target / (loudness.linear_gamma(vel) * air.REED_CLOSING_PA)
        )
        onsets = cl.tongued_onsets(ev)
        if (cl.GESTURES if gestures is None else gestures) == "measured":
            g = target / air.REED_CLOSING_PA  # the same p_M as air.perform's above
            ctl, onsets = cl.gesture_breath(ctl, ev, seconds, lambda _m, _v: g)
        ctl = cl.attack_overshoot(ctl, onsets)
    else:
        raise ValueError(breath)
    return ctl, notes, seconds


# --- their measures ---------------------------------------------------------------------------


def blowing(mouth_pa: np.ndarray) -> np.ndarray:
    return ndimage.uniform_filter1d(mouth_pa, int(round(T1_S * FS)), mode="nearest")


def envelope(mp_pa: np.ndarray) -> np.ndarray:
    w = int(round(2 * T1_S * FS))
    up = ndimage.maximum_filter1d(mp_pa, w, mode="nearest")
    return np.maximum(ndimage.uniform_filter1d(up, w, mode="nearest"), 0.0)


def _first(mask: np.ndarray) -> int | None:
    k = np.flatnonzero(mask)
    return int(k[0]) if k.size else None


def _last(mask: np.ndarray) -> int | None:
    k = np.flatnonzero(mask)
    return int(k[-1]) if k.size else None


def measure(out: dict, ctl, notes: list[Note]) -> dict:
    """Per note and per transition, by Pàmies-Vilà et al.'s definitions (module docstring)."""
    pm = blowing(ctl.mouth_pa)
    env = envelope(out["mouthpiece"])
    reed = out["reed"]
    tongue = ctl.tongue
    n = env.size
    on = [int(round(x.on_s * FS)) for x in notes]
    off = [int(round(x.off_s * FS)) for x in notes]
    # boundaries: p̃'s minimum around each next key
    bnd = [max(on[0] - int(0.05 * FS), 0)]
    for k in range(len(notes) - 1):
        a = min(off[k], on[k + 1]) - int(0.03 * FS)
        b = on[k + 1] + int(0.04 * FS)
        bnd.append(a + int(np.argmin(env[a:b])))
    bnd.append(min(off[-1] + int(0.4 * FS), n - 1))
    rows = []
    for k, x in enumerate(notes):
        s, e = bnd[k], bnd[k + 1]
        seg = env[s:e]
        peak = float(seg.max())
        i5 = _first(seg >= 0.05 * peak)
        i95 = _first(seg >= 0.95 * peak)
        j95 = _last(seg >= 0.95 * peak)
        j5 = _last(seg >= 0.05 * peak)
        start_sil = seg[0] < 0.05 * peak
        end_sil = seg[-1] < 0.05 * peak
        t_start = s + (i5 if start_sil else 0)
        t_end = s + (j5 if end_sil else len(seg) - 1)
        plateau = slice(s + i95, s + j95 + 1)
        # the same times against the note's steady level (the median of p̃ where it is over half
        # its peak), for notes whose peak is an attack's transient
        steady = float(np.median(seg[seg >= 0.5 * peak]))
        a95 = _first(seg >= 0.95 * steady)
        b95 = _last(seg >= 0.95 * steady)
        rows.append(
            {
                "written": x.written, "tongued": x.tongued, "after_rest": x.after_rest,
                "speaks": bool(peak > SPEAKS * float(pm[s:e].max())),
                "peak_kpa": peak / 1e3,
                "start_s": t_start / FS, "end_s": t_end / FS,
                "start_silent": bool(start_sil), "end_silent": bool(end_sil),
                "T_A_ms": (s + i95 - t_start) * 1e3 / FS,
                "T_R_ms": (t_end - (s + j95)) * 1e3 / FS,
                "peak_over_steady": peak / steady,
                "T_A_steady_ms": (s + a95 - t_start) * 1e3 / FS,
                "T_R_steady_ms": (t_end - (s + b95)) * 1e3 / FS,
                "env_mean_kpa": float(env[plateau].mean()) / 1e3,
                "pm_mean_kpa": float(pm[plateau].mean()) / 1e3,
                "pm_max_kpa": float(pm[plateau].max()) / 1e3,
                "shut_share": float(np.mean(reed[plateau] <= 0)),
                "i95": s + i95, "j95": s + j95,
            }
        )  # fmt: skip
    trans = []
    for k in range(len(notes) - 1):
        a, b = rows[k], rows[k + 1]
        lo = int(round(a["j95"]))
        hi = int(round(b["i95"]))
        p_max = a["pm_max_kpa"]
        p_min = float(pm[lo : max(hi, lo + 1)].min()) / 1e3
        t_on = _first(tongue[off[k] - int(0.01 * FS) : on[k + 1] + int(0.05 * FS)] >= 0.5)
        tc = tce = None
        if t_on is not None:
            t_on += off[k] - int(0.01 * FS)
            t_off = _first(tongue[t_on:] < 0.5)
            tc = (t_off if t_off is not None else n - t_on) * 1e3 / FS
            tce = (a["end_s"] - t_on / FS) * 1e3
        silent = a["end_silent"] and b["start_silent"]
        trans.append(
            {
                "from": a["written"], "to": b["written"],
                "slurred": not b["tongued"], "repeat": a["written"] == b["written"],
                "across_rest": b["after_rest"], "speak": a["speaks"] and b["speaks"],
                "P_d_kpa": p_max - p_min,
                "T_sil_ms": (b["start_s"] - a["end_s"]) * 1e3 if silent else None,
                "T_c_ms": tc, "T_ce_ms": tce,
                "pm_e_kpa": float(pm[int(round(a["end_s"] * FS))]) / 1e3,
            }
        )  # fmt: skip
    for r in rows:
        r.pop("i95")
        r.pop("j95")
    first, last = notes[0].on_s, rows[-1]["end_s"]
    sl = slice(int(first * FS), int(last * FS))
    return {
        "notes": rows,
        "transitions": trans,
        "mean_pm_kpa": float(pm[sl].mean()) / 1e3,
    }


def _stat(v) -> list | None:
    v = [x for x in v if x is not None and np.isfinite(x)]
    if not v:
        return None
    return [round(float(np.mean(v)), 3), round(float(np.std(v)), 3), len(v)]


def summarize(m: dict, art: str) -> dict:
    """Condition means (mean, sd, count) of what Table 1 reports, over the notes that speak and
    the transitions between two that do, leaving out those across a bar's rest (their phrase
    ends). Legato: the slurred transitions only (T_A of the note after each, from the minimum;
    T_R of the note before)."""
    notes, trans = m["notes"], m["transitions"]
    keep = [
        k
        for k, t in enumerate(trans)
        if t["speak"] and not t["across_rest"] and (art != "legato" or t["slurred"])
    ]
    spoken = [x for x in notes if x["speaks"]]
    tr = [trans[k] for k in keep]
    return {
        "mean_pm": round(m["mean_pm_kpa"], 3),
        "speaking": f"{len(spoken)} / {len(notes)}",
        "env_mean": _stat([x["env_mean_kpa"] for x in spoken]),
        "env_over_pm": _stat([x["env_mean_kpa"] / x["pm_mean_kpa"] for x in spoken]),
        "shut_share": _stat([x["shut_share"] for x in spoken]),
        "T_A": _stat([notes[k + 1]["T_A_ms"] for k in keep]),
        "T_R": _stat([notes[k]["T_R_ms"] for k in keep]),
        "T_A_steady": _stat([notes[k + 1]["T_A_steady_ms"] for k in keep]),
        "T_R_steady": _stat([notes[k]["T_R_steady_ms"] for k in keep]),
        "peak_over_steady": _stat([x["peak_over_steady"] for x in spoken]),
        "T_sil": _stat([t["T_sil_ms"] for t in tr]),
        "silent_share": round(float(np.mean([t["T_sil_ms"] is not None for t in tr])), 3),
        "P_d": _stat([t["P_d_kpa"] for t in tr]),
        "T_c": _stat([t["T_c_ms"] for t in tr]),
        "T_ce": _stat([t["T_ce_ms"] for t in tr]),
        "pm_e": _stat([t["pm_e_kpa"] for t in tr]),
    }


def gamma_of(pa: float) -> float:
    return pa / air.REED_CLOSING_PA


def kpa(x: float) -> str:
    return f"{x:.2f}" if math.isfinite(x) else "-"
