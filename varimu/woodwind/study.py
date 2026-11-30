"""The experiments the woodwind scripts share (docs/WOODWIND_PLAN.md): one note reached from
different notes, the same slur in several takes, a phrase played by the fingers, by ideal
fingers and as crossfaded single-note samples. Writes into reports/woodwind/<name>/ through
``varimu.invented.common.finish`` (-20 LUFS, dry and through the EMT 140 plate)."""

from __future__ import annotations

import json
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy import signal

from varimu.invented import common

from .air import FS_SIM, Controls, Event, hz, yin_track

ROOT = common.REPO / "reports" / "woodwind"
PRESS_S = 0.7  # the target key's press in a transition
NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


def name(midi: int) -> str:
    return f"{NOTE_NAMES[midi % 12]}{midi // 12 - 1}"


@dataclass(frozen=True)
class Instrument:
    """What a study needs from an instrument: its player, its air and its holes' radii
    (for the plots); ``label`` names a concert MIDI note as the player knows it."""

    name: str
    perform: Callable[..., Controls]  # (events, seconds, seed=, ideal=) -> Controls
    simulate: Callable[[Controls], dict]
    hole_b_m: np.ndarray
    hole_names: Sequence[str]
    label: Callable[[int], str] = name
    # Each control's opening 0..1 per sample (n x hole_names) for the plots; None: the
    # holes' open area over their full area.
    openings: Callable[[Controls], np.ndarray] | None = None
    # The analysis' windows: YIN's frame (at least ~a period of the lowest note), the pitch
    # plot's span after the press, and the waveform plot's span before / after it (ms).
    yin_frame_s: float = 0.016
    plot_ms: float = 160.0
    wave_ms: tuple[float, float] = (15.0, 45.0)


def to48(x: np.ndarray) -> np.ndarray:
    return signal.resample_poly(x, common.FS, FS_SIM)


def transition(
    inst: Instrument,
    origin: int | None,
    target: int,
    ideal: bool = False,
    seed: int = 1,
    hold_s: float = 0.9,
    vel: float = 0.4,
) -> dict:
    """origin played from 0.05 s, then the target pressed legato at PRESS_S (origin None:
    the target tongued from silence at PRESS_S)."""
    ev = []
    if origin is not None:
        ev += [Event(0.05, origin, True, vel), Event(PRESS_S + 0.01, origin, False)]
    ev += [Event(PRESS_S, target, True, vel), Event(PRESS_S + hold_s, target, False)]
    seconds = PRESS_S + hold_s + 0.15
    ctl = inst.perform(ev, seconds, seed=seed, ideal=ideal)
    return inst.simulate(ctl) | {"ctl": ctl}


def analyse(out: dict, fmin: float, fmax: float, frame_s: float = 0.016) -> dict:
    """From the press on: the f0 track (cents re the steady target), the settle time (f0
    within +-10 c and level within 1 dB of the steady state for good), and within it the
    time with no pitch (YIN finds no period: the air column aperiodic) and the time with a
    pitch on its way (a glide)."""
    mp = signal.resample_poly(out["mouthpiece"], 1, 4)  # 24 kHz is plenty for f0
    fs = FS_SIM / 4
    t, f0, rms = yin_track(mp, fs, fmin=fmin, fmax=fmax, frame_s=frame_s, hop_s=0.001)
    steady = (t > PRESS_S + 0.6) & (t < PRESS_S + 0.85)
    f_ss = float(np.nanmedian(f0[steady]))
    r_ss = float(np.median(rms[steady]))
    cents = 1200 * np.log2(f0 / f_ss)
    level_db = 20 * np.log10(np.maximum(rms, 1e-9) / r_ss)
    after = t >= PRESS_S
    ok = (np.abs(cents) < 10) & (np.abs(level_db) < 1.0)
    idx = np.flatnonzero(after & (t < PRESS_S + 0.6))
    bad = [k for k in idx if not ok[k]]
    settle_ms = 1000 * (t[bad[-1]] - PRESS_S) if bad else 0.0
    win = after & (t <= PRESS_S + settle_ms / 1000)
    loud = level_db > -20  # a tongued attack's silence isn't "unpitched"
    unpitched = int(np.sum(win & loud & ~np.isfinite(f0)))
    glide = int(np.sum(win & np.isfinite(f0) & (np.abs(cents) >= 10)))
    return {
        "t": t - PRESS_S,
        "cents": cents,
        "level_db": level_db,
        "settle_ms": round(settle_ms, 1),
        "unpitched_ms": unpitched,
        "glide_ms": glide,
        "steady_hz": round(f_ss, 2),
    }


def _plt():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    return plt


def plot_waveforms(inst: Instrument, runs: list[tuple[str, dict]], path: Path, what: str) -> None:
    """The mouthpiece pressure around the press, with each moving hole's open fraction."""
    plt = _plt()
    fig, axes = plt.subplots(len(runs), 1, figsize=(10, 1.6 * len(runs)), sharex=True)
    before_s, after_s = inst.wave_ms[0] / 1000, inst.wave_ms[1] / 1000
    i0, i1 = int((PRESS_S - before_s) * FS_SIM), int((PRESS_S + after_s) * FS_SIM)
    t_ms = 1000 * (np.arange(i0, i1) / FS_SIM - PRESS_S)
    full = np.pi * inst.hole_b_m**2
    for ax, (label, out) in zip(np.atleast_1d(axes), runs, strict=True):
        ax.plot(t_ms, out["mouthpiece"][i0:i1] / 1000, "k", lw=0.8)
        ax.set_ylabel("kPa", fontsize=8)
        ax.set_title(label, fontsize=9, loc="left")
        tw = ax.twinx()
        if inst.openings is not None:
            area = inst.openings(out["ctl"])[i0:i1]
        else:
            area = out["ctl"].hole_area_m2[i0:i1] / full
        for k in range(area.shape[1]):
            if np.ptp(area[:, k]) > 0:
                tw.plot(t_ms, area[:, k], lw=1.2, alpha=0.8, label=inst.hole_names[k])
        tw.set_ylim(-0.05, 1.6)
        tw.set_yticks([0, 1])
        tw.set_ylabel("down" if inst.openings is not None else "open", fontsize=8)
        if tw.get_legend_handles_labels()[0]:
            tw.legend(fontsize=6, loc="upper right", ncol=6)
    np.atleast_1d(axes)[-1].set_xlabel(f"ms after the {what} key is pressed")
    fig.tight_layout()
    fig.savefig(path, dpi=100)
    plt.close(fig)


def run_transitions(
    inst: Instrument,
    target: int,
    cases: Sequence[tuple[str, int | None, bool]],
    takes: list[dict],
    tag: str,
    vel: float = 0.4,
) -> dict:
    """``cases``: (label, origin or None, ideal). Writes <tag>.wav (the cases in order,
    each from 0.35 s before the press; <tag>.png its spectrogram), <tag>_pitch.png (pitch
    and level) and <tag>_waveforms.png."""
    plt = _plt()
    notes = [target] + [o for _, o, _ in cases if o is not None]
    fmin = 0.7 * min(hz(m) for m in notes)
    fmax = 1.5 * max(hz(m) for m in notes)
    what = inst.label(target)
    results, audio, runs = {}, [], []
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
    for label, origin, ideal in cases:
        out = transition(inst, origin, target, ideal, vel=vel)
        a = analyse(out, fmin, fmax, inst.yin_frame_s)
        keys = ("settle_ms", "unpitched_ms", "glide_ms", "steady_hz")
        results[label] = {k: a[k] for k in keys}
        runs.append((label, out))
        print(f"  {label}: " + ", ".join(f"{k} {a[k]}" for k in keys), flush=True)
        style = "--" if ideal else "-"
        ax1.plot(1000 * a["t"], a["cents"], style, label=label, lw=1.2)
        ax2.plot(1000 * a["t"], a["level_db"], style, label=label, lw=1.2)
        y = to48(out["radiated"])
        audio.append(y[int((PRESS_S - 0.35) * common.FS) :])
        audio.append(np.zeros(int(0.45 * common.FS)))
    span = [1200 * math.log2(hz(o) / hz(target)) for _, o, _ in cases if o is not None]
    ax1.set_ylim(min([0, *span]) - 300, max([0, *span]) + 300)
    ax1.set_ylabel(f"f0, cents re {what}")
    ax1.axhline(0, color="k", lw=0.5)
    ax2.set_ylim(-30, 8)
    ax2.set_ylabel("level, dB re steady")
    ax2.set_xlabel(f"ms after the {what} key is pressed")
    ax2.set_xlim(-40, inst.plot_ms)
    ax1.legend(fontsize=8, loc="best")
    ax1.set_title(f"Reaching {what}: the mouthpiece pressure's pitch and level")
    fig.tight_layout()
    out_dir = ROOT / inst.name
    out_dir.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_dir / f"{tag}_pitch.png", dpi=100)
    plt.close(fig)
    plot_waveforms(inst, runs, out_dir / f"{tag}_waveforms.png", what)
    takes.append(
        common.finish(
            inst.name,
            tag,
            np.concatenate(audio),
            {"order": [c[0] for c in cases]},
            root=ROOT,
        )
    )
    return results


def run_takes(
    inst: Instrument, origin: int, target: int, takes: list[dict], tag: str, n: int = 5
) -> dict:
    """One slur n times: the fingers' draws change per take."""
    fmin = 0.7 * min(hz(origin), hz(target))
    fmax = 1.5 * max(hz(origin), hz(target))
    settle, unpitched, audio = [], [], []
    for seed in range(1, n + 1):
        out = transition(inst, origin, target, seed=seed)
        a = analyse(out, fmin, fmax, inst.yin_frame_s)
        settle.append(a["settle_ms"])
        unpitched.append(a["unpitched_ms"])
        print(f"  seed {seed}: settle {a['settle_ms']} ms, unpitched {a['unpitched_ms']} ms")
        y = to48(out["radiated"])
        audio.append(y[int((PRESS_S - 0.3) * common.FS) : int((PRESS_S + 0.6) * common.FS)])
        audio.append(np.zeros(int(0.35 * common.FS)))
    takes.append(common.finish(inst.name, tag, np.concatenate(audio), root=ROOT))
    return {"settle_ms": settle, "unpitched_ms": unpitched}


Note = tuple[float, float, int, float, bool]  # start, dur, midi, vel, legato-entered


class Phrase:
    """A phrase written as legato runs and detached notes."""

    def __init__(self, start_s: float = 0.2) -> None:
        self.notes: list[Note] = []
        self.t = start_s

    def legato(self, seq: Sequence[int], dur: float, vel: float = 0.4) -> Phrase:
        for k, m in enumerate(seq):
            self.notes.append((self.t, dur, m, vel, k > 0))
            self.t += dur
        return self

    def detached(self, seq: Sequence[int], dur: float, gap: float, vel: float = 0.4) -> Phrase:
        for m in seq:
            self.notes.append((self.t, dur, m, vel, False))
            self.t += dur + gap
        return self

    def rest(self, s: float) -> Phrase:
        self.t += s
        return self

    def hold_last(self, dur: float) -> Phrase:
        s, _, m, v, lg = self.notes[-1]
        self.notes[-1] = (s, dur, m, v, lg)
        self.t = s + dur
        return self

    def keys(self) -> list[Event]:
        ev = []
        for k, (s, d, m, v, _) in enumerate(self.notes):
            nxt = self.notes[k + 1] if k + 1 < len(self.notes) else None
            overlap = 0.01 if nxt is not None and nxt[4] else 0.0
            ev += [Event(s, m, True, v), Event(s + d + overlap, m, False)]
        return ev


def run_phrase(inst: Instrument, phrase: Phrase, takes: list[dict], tag: str = "phrase") -> dict:
    """The phrase played by the fingers (two takes), by ideal fingers, and as crossfaded
    samples: each pitch recorded once from the same model, tongued (its attack) and held; a
    legato entry crossfades 15 ms into the held part (from 0.4 s in), as a sample player
    does."""
    import time

    notes = phrase.notes
    seconds = notes[-1][0] + notes[-1][1] + 0.4
    ev = phrase.keys()
    timing = {}
    for take, kw in (
        (f"{tag}_fingers", {"seed": 1}),
        (f"{tag}_fingers_take2", {"seed": 2}),
        (f"{tag}_ideal_fingers", {"seed": 1, "ideal": True}),
    ):
        t0 = time.perf_counter()
        y = inst.simulate(inst.perform(ev, seconds, **kw))["radiated"]
        timing[take] = round((time.perf_counter() - t0) / seconds, 2)
        takes.append(common.finish(inst.name, take, to48(y), root=ROOT))
        print(f"  {take}: {timing[take]}x real time", flush=True)
    n = int(seconds * common.FS)
    out = np.zeros(n + common.FS)
    xf = int(0.015 * common.FS)
    samples = {}
    for m in sorted({x[2] for x in notes}):
        ev1 = [Event(0.05, m, True, 0.4), Event(1.95, m, False)]
        samples[m] = to48(inst.simulate(inst.perform(ev1, 2.2, seed=1))["radiated"])
    for s, d, m, _v, lg in notes:
        y = samples[m]
        y = y[int(0.4 * common.FS) :] if lg else y[int(0.05 * common.FS) :]
        seg = y[: int((d + 0.015) * common.FS)].copy()
        if lg:
            seg[:xf] *= np.linspace(0, 1, xf)
        seg[-xf:] *= np.linspace(1, 0, xf)
        k = int(s * common.FS)
        out[k : k + seg.size] += seg
    takes.append(common.finish(inst.name, f"{tag}_crossfaded_samples", out[:n], root=ROOT))
    return {"real_time_factor": timing, "notes": len(notes), "seconds": round(seconds, 2)}


def write_summary(inst: Instrument, summary: dict, takes: list[dict], merge: bool) -> Path:
    """reports/woodwind/<name>/summary.json; ``merge`` keeps the parts not rerun."""
    path = ROOT / inst.name / "summary.json"
    summary = dict(summary, takes=takes)
    if merge and path.exists():
        prev = json.loads(path.read_text())
        prev.update({k: v for k, v in summary.items() if k != "takes"})
        rerun = {x["take"] for x in takes}
        prev["takes"] = [t for t in prev.get("takes", []) if t["take"] not in rerun] + takes
        summary = prev
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(summary, indent=2, default=lambda x: None) + "\n")
    return path
