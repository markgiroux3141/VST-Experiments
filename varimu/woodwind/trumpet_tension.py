"""A trumpeter's lip tension per note, and the checks a played note is held to
(docs/TRUMPET_PLAN.md, "The door lip adopted").

Since 2026-12-03 the trumpet plays the door lip (``trumpet_lab.LIP``) with **one tension per note
for every dynamic**: the ratio of the opening's resonance to the note at which a tongued note is
steady and on its partial at the breath's pp, mf and ff (``trumpet_lab.breath_pa``) and closest to
pitch at mf (``lip_soft.table``'s rule on a finer grid, ``scripts/trumpet_door_fit.py table``),
frozen in config/woodwind/trumpet.json with the slide and the breath's mapping
(``trumpet_door_fit.py write``). The old two tables (an mf tension per note on the
two-dimensional lip, and a soft table of breath and tension cells) are gone: on the door the
note's pitch holds from soft to f at one tension.

``chart(table)`` gives ``brass.Chart`` for ``trumpet_player.controls``; ``note_health`` measures a
rendered or recorded note's level, pitch and steadiness (cycle by cycle, ``lip_soft.steadiness``,
in place of the 2 ms frames' 4-40 Hz envelope, which read a steady bright note as modulated and a
67 Hz beat as steady: docs/fable/TRUMPET_SOFT_LIP_FABLE.md, section 1.1).
"""

from __future__ import annotations

import numpy as np

from . import brass
from . import trumpet as tr
from . import trumpet_lab as lab
from .brass import hz

VEL = lab.DYNAMICS["mf"]  # the phrases' and pieces' mf velocity (trumpet_lab.breath_pa)
IN_TUNE_C = 15.0


def table(workers: int = 6, verbose: bool = False) -> dict[int, dict]:
    """Per concert note: the tension ratio (the opening's resonance over the note) and its pitch
    at pp / mf / ff, frozen in config/woodwind/trumpet.json (``workers`` / ``verbose``: unused,
    kept for the callers of the old cached table)."""
    return {int(k): v for k, v in lab.config()["table"].items()}


def chart(tab: dict[int, dict] | None = None) -> brass.Chart:
    """The trumpet's fingering chart (its valves) and each note's lip tension."""
    tab = table() if tab is None else tab

    def note(m: int):
        entry = tr.CHART.get(m + tr.WRITTEN_SHIFT)
        row = tab.get(m)
        if entry is None or row is None or row.get("ratio") is None:
            return None
        valves = np.zeros(tr.N_VALVES)
        for v in entry[0]:
            valves[v - 1] = 1.0
        return valves, row["ratio"] * hz(m)

    return brass.Chart(tr.N_VALVES, note, "trumpet valves")


# A played note's checks (the same on a render and on a recording): sounding on its pitch (a
# share of 10 ms frames within 50 c over its middle 60 %), and steady (the cycles' level, cut at
# the sound's own upward zero crossings under 1.6 f0: lip_soft.steadiness). The line is URMP's
# players' (scripts/trumpet_steadiness.py, notes of 0.25 s or more: cycle sd median 0.18-0.27 dB,
# q90 0.67 / 0.71 dB on Jesu / Arioso, 1.9 on the Air's trills; alternate cycles q90 0.05-0.10):
# a simulated held note in no room is steadier (lip_soft.STEADY_SD_DB 0.25, the table's line).
ON_PITCH = 0.8
STEADY_SD_DB = 0.7
STEADY_ALT_DB = 0.3


def note_health(x: np.ndarray, fs: float, notes) -> list[dict]:
    """Per (onset_s, midi, dur_s): the level (dB, the median of 10 ms frames), the share of 10 ms
    frames within 50 c of the note, the steadiness over the note's middle 60 % (``cyc_sd_db``,
    ``cyc_pp_db``, ``per_sd_c``, ``alt_db``; nan on a note too short for 8 cycles) and
    ``steady``."""
    from varimu.performance import align

    from . import lip_soft as ls

    track = align.pitch_track(x, fs, fmin=140.0, fmax=1500.0, hop_s=0.01)
    hop = int(0.01 * fs)
    out = []
    for on, m, d in notes:
        a, b = on + 0.2 * d, on + 0.8 * d
        seg = np.asarray(x[int(a * fs) : int(b * fs)], dtype=float)
        n = seg.size // hop
        lv = (
            10 * np.log10(np.maximum(np.mean(seg[: n * hop].reshape(n, hop) ** 2, axis=1), 1e-24))
            if n
            else np.array([-240.0])
        )
        sel = (track.t_s >= a) & (track.t_s <= b)
        pm = track.midi[sel]
        st = ls.steadiness(seg, seg, fs, hz(m)) if seg.size > 8 * fs / hz(m) else {}
        row = {
            "level": float(np.median(lv)),
            "on_pitch": float(np.mean(np.abs(pm - m) < 0.5)) if pm.size else 0.0,
            "cyc_sd_db": st.get("cyc_sd_db", float("nan")),
            "cyc_pp_db": st.get("cyc_pp_db", float("nan")),
            "per_sd_c": st.get("per_sd_c", float("nan")),
            "alt_db": st.get("alt_db", float("nan")),
        }
        # nan compares False: a note too short to tell is not counted steady
        row["steady"] = bool(row["cyc_sd_db"] <= STEADY_SD_DB and row["alt_db"] <= STEADY_ALT_DB)
        out.append(row)
    return out
