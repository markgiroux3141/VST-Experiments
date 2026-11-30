"""A reed player's vibrato: the breath and the lips pulsed together, applied to a performance's
controls (``double_reed.ReedControls``) on the notes long enough to carry it.

The model's reed answers the breath mostly in level: on the dark designed oboe a +-10 % breath
moves the pitch 2-6 c peak to trough and the level 1-1.5 dB, where the preferred players of
Remley 1996 move it 27-38 c and 2.0-3.2 dB. The lips' place on the reed (its resonance) moves
the pitch with little level. Together, in phase (blowing harder with the lips drawn in), breath
+-12 % and lips +-14 % give 23-39 c and 2.1-3.2 dB on Remley's four notes (G4 26.7 c / 3.2 dB,
A4 23.0 / 2.1, C5 39.3 / 2.7, C6 38.4 / 2.9; F5, not measured there, 13 c). Measured on
``v0p0756_lips2_held_pp`` at mf (2026-11-30).

Sources:
- the rate, its irregularity, the extents and how much of a note carries vibrato: J. S. Remley,
  "The preferred oboe vibrato: an analysis of pitch modulation and intensity level
  modulation", PhD dissertation, University of North Texas, 1996 (web:
  https://digital.library.unt.edu/ark:/67531/metadc278116/): Table 2 (pitch range 27.3-38.2 c
  means, peak to trough), Table 4 (intensity 2.02-3.22 dB), Table 14 (periods 18.1-18.8 cs:
  5.3-5.5 Hz; all preferred players 5-6 Hz), Table 13 (period sd 2.8-3.2 cs), Table 8
  (vibrato present 61-86 % of a note; 85.7 % on the Mozart excerpt's C6);
- a flute's breath swing in vibrato for comparison, ~10 % at ~5 Hz: web:
  https://openresearch-repository.anu.edu.au/bitstream/1885/125582/1/ (ANU, "Acoustical
  correlates of flute performance technique");
- the split between breath and lips, the envelope's onset and ramp: design (calibrated here
  to Remley's outputs; provisional: model knowledge of how players start vibrato after the
  attack).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace

import numpy as np

from varimu.invented.common import rng

from .double_reed import FS_SIM, ReedControls


@dataclass(frozen=True)
class Vibrato:
    rate_hz: float = 5.4  # Remley Table 14
    rate_sd: float = 0.15  # each cycle's period, relative sd (Remley Table 13)
    breath: float = 0.12  # the mouth pressure's relative amplitude
    lips: float = 0.14  # the reed resonance's relative amplitude (where the lips sit), in phase
    depth: float = 1.0  # the amount: 1 = Remley's preferred players
    min_note_s: float = 0.4  # shorter notes get none
    onset: float = 0.2  # the vibrato starts this share of the note in (clipped below)
    ramp: float = 0.3  # and grows to full over this share
    onset_s: tuple[float, float] = (0.06, 0.25)
    ramp_s: tuple[float, float] = (0.10, 0.35)
    release_s: float = 0.05


def oscillator(n: int, vib: Vibrato, seed: int) -> np.ndarray:
    """sin of the player's vibrato phase: each cycle's period drawn around 1 / rate_hz, the
    phase linear within a cycle (continuous across cycles)."""
    g = rng(seed, "vibrato")
    t_end = n / FS_SIM
    periods = []
    total = 0.0
    while total < t_end + 1.0:
        p = (1.0 / vib.rate_hz) * max(0.5, 1.0 + vib.rate_sd * g.standard_normal())
        periods.append(p)
        total += p
    edges = np.concatenate([[0.0], np.cumsum(periods)]) - g.uniform(0, periods[0])
    t = np.arange(n) / FS_SIM
    phase = 2 * np.pi * np.interp(t, edges, np.arange(edges.size))
    return np.sin(phase)


def envelope(n: int, spans: Sequence[tuple[float, float]], vib: Vibrato) -> np.ndarray:
    """0 .. 1 per sample: each long enough note's vibrato easing in after its attack (a
    raised cosine) and out over release_s before its end."""
    t = np.arange(n) / FS_SIM
    env = np.zeros(n)
    for a, b in spans:
        dur = b - a
        if dur < vib.min_note_s:
            continue
        on = a + float(np.clip(vib.onset * dur, *vib.onset_s))
        ramp = float(np.clip(vib.ramp * dur, *vib.ramp_s))
        up = np.clip((t - on) / ramp, 0.0, 1.0)
        down = np.clip((b - t) / vib.release_s, 0.0, 1.0)
        e = 0.5 - 0.5 * np.cos(np.pi * np.minimum(up, down))
        env = np.maximum(env, np.where((t >= a) & (t <= b), e, 0.0))
    return env


def apply(
    ctl: ReedControls,
    spans: Sequence[tuple[float, float]],
    vib: Vibrato | None = None,
    seed: int = 1,
) -> ReedControls:
    """The controls with the vibrato on the notes ``spans`` (start, end in seconds): the mouth
    pressure and the reed's resonance pulsed together. The reed's resonance must be a control
    (an embouchure per note: ``oboe_design.perform`` always gives one)."""
    vib = Vibrato() if vib is None else vib
    if ctl.reed_hz is None:
        raise ValueError("vibrato needs the reed's resonance as a control (ReedControls.reed_hz)")
    n = ctl.mouth_pa.size
    s = vib.depth * envelope(n, spans, vib) * oscillator(n, vib, seed)
    return replace(
        ctl,
        mouth_pa=ctl.mouth_pa * (1.0 + vib.breath * s),
        reed_hz=ctl.reed_hz * (1.0 + vib.lips * s),
    )
