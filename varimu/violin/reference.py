"""The real violin to compare with (docs/VIOLIN_PLAN.md, "Tone"): the University of Iowa MIS
violin (web: https://theremin.music.uiowa.edu/MISviolin.html), anechoic, a Neumann KM 84 at 5
feet, 16 bit / 44.1 kHz mono, arco, pp / mf / ff, each string's notes chromatically in its
own files (``Violin.arco.<dyn>.sul<S>.<from><to>.aiff``), concert pitch. Downloaded to the
untracked ``real instrument samples/Iowa MIS violin/``. The pages don't say whether the
notes have vibrato; ``vibrato_cents`` measures it.

Built on varimu.woodwind.reference (its note finder and tone measure).
"""

from __future__ import annotations

import re

import numpy as np

from varimu.woodwind import reference as wr

ROOT = wr.SAMPLES / "Iowa MIS violin"
PREFIX = "Violin.arco"
_NAMES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def midi_of(name: str) -> int:
    m = re.fullmatch(r"([A-G])(b|#)?(\d)", name)
    if m is None:
        raise ValueError(name)
    pc = _NAMES[m.group(1)] + {"b": -1, "#": 1, None: 0}[m.group(2)]
    return 12 * (int(m.group(3)) + 1) + pc


def files(dyn: str) -> dict[str, range]:
    """'sulG.G3B3' -> the MIDI notes in it, for one dynamic."""
    out = {}
    for p in sorted(ROOT.glob(f"{PREFIX}.{dyn}.sul*.aiff")):
        key = p.name[len(PREFIX) + len(dyn) + 2 : -len(".aiff")]
        rng = key.split(".", 1)[1]
        parts = re.findall(r"[A-G][b#]?\d", rng)
        lo = midi_of(parts[0])
        hi = midi_of(parts[-1])
        out[key] = range(lo, hi + 1)
    return out


def string_set(dyn: str) -> wr.Set:
    return wr.Set(ROOT, PREFIX, files(dyn))


def reference_tones(dyn: str, verify_cents: float = 50.0) -> dict[tuple[str, int], wr.Tone]:
    """(string, midi) -> the held note's tone, for the notes whose f0 checks."""
    kind = string_set(dyn)
    out = {}
    for key in kind.octaves:
        for m, seg in wr.notes(dyn, key, kind).items():
            t = wr.tone(seg, 44100.0, wr.hz(m))
            if abs(1200 * np.log2(t.f0_hz / wr.hz(m))) < verify_cents:
                out[(key.split(".")[0][3:], m)] = t
    return out


def vibrato_cents(x: np.ndarray, fs: float, f0: float) -> float:
    """The rms deviation of a held note's pitch track (cents), 20 ms frames."""
    from varimu.woodwind.air import yin_track

    _t, f, _ = yin_track(x, fs, fmin=0.7 * f0, fmax=1.4 * f0, frame_s=0.02, hop_s=0.005)
    f = f[np.isfinite(f)]
    if f.size < 10:
        return float("nan")
    c = 1200 * np.log2(f / np.median(f))
    return float(np.sqrt(np.mean(c * c)))
