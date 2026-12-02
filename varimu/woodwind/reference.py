"""Real clarinet notes to compare the model with (docs/WOODWIND_PLAN.md, "Tone").

The University of Iowa Electronic Music Studios' Musical Instrument Samples
(web: https://theremin.music.uiowa.edu/MISBbclarinet.html): a Bb clarinet in an anechoic
chamber, one Neumann KM 84, 16 bit / 44.1 kHz mono, chromatic scales note by note at pp,
mf and ff, named in concert pitch. Downloaded to the untracked
``real instrument samples/Iowa MIS Bb clarinet/`` (BbClar.<dyn>.<D3B3|C4B4|C5B5>.aiff).

``tone`` measures one held note the same way for a recording and for the model.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy import signal

from .air import hz

SAMPLES = Path(__file__).resolve().parents[2] / "real instrument samples"
IOWA = SAMPLES / "Iowa MIS Bb clarinet"
OCTAVES = {"D3B3": range(50, 60), "C4B4": range(60, 72), "C5B5": range(72, 84)}
# The trumpet (web: https://theremin.music.uiowa.edu/MISBbtrumpet.html): a Bach 180S37
# Stradivarius (1987), anechoic, a KM 84 at 5 feet, 16 bit / 44.1 kHz, non-vibrato,
# chromatic, concert pitch; the top file is C6-Eb6 at pp and ff, C6-D6 at mf.
IOWA_TRUMPET = SAMPLES / "Iowa MIS Bb trumpet"
TRUMPET_OCTAVES = {"E3B3": range(52, 60), "C4B4": range(60, 72), "C5B5": range(72, 84)}


@dataclass(frozen=True)
class Set:
    """One Iowa instrument's files: ``<root>/<prefix>.<dyn>.<octave>.aiff``."""

    root: Path
    prefix: str
    octaves: dict
    # The band the note finder's envelope is read in (None: the whole signal). The tuba's
    # recordings have a hiss floor (mostly above 5 kHz) only 25-32 dB under the notes.
    envelope_band_hz: tuple[float, float] | None = None
    # Pair the runs with the notes from the file's end when fewer runs than notes are found
    # (the tuba's lowest notes break into fragments; its top notes cut cleanly).
    align_end: bool = False


# The oboe (web: https://theremin.music.uiowa.edu/MISoboe.html): a Howarth S5, full
# conservatoire with a third octave key, played by Kira Wharton (1997), anechoic, a KM 84 at
# 5 feet, 16 bit / 44.1 kHz, chromatic, concert pitch; Bb3-B3, then octaves, C6-Ab6 on top.
IOWA_OBOE = SAMPLES / "Iowa MIS oboe"
OBOE_OCTAVES = {
    "Bb3B3": range(58, 60),
    "C4B4": range(60, 72),
    "C5B5": range(72, 84),
    "C6Ab6": range(84, 93),
}

# The tuba (web: https://theremin.music.uiowa.edu/MIStuba.html): a Miraphone 1865U CC tuba
# (5 rotary valves), played by David Spies (2003), anechoic, an Earthworks mic at 5 feet,
# downsampled to 16 bit / 44.1 kHz, chromatic, concert pitch; C1-B1, C2-B2, C3-C4.
IOWA_TUBA = SAMPLES / "Iowa MIS tuba"
TUBA_OCTAVES = {"C1B1": range(24, 36), "C2B2": range(36, 48), "C3C4": range(48, 61)}

# The flute (web: https://theremin.music.uiowa.edu/MISflute.html): a concert C flute (model not
# stated, a B foot: the scales start on B3), played by Sonja Feig (2000), anechoic, a KM 84,
# 16 bit / 44.1 kHz, chromatic, concert pitch, with and without vibrato.
IOWA_FLUTE = SAMPLES / "Iowa MIS flute"
FLUTE_OCTAVES = {"B3B4": range(59, 72), "C5B5": range(72, 84), "C6B6": range(84, 96)}

CLARINET = Set(IOWA, "BbClar", OCTAVES)
FLUTE = Set(IOWA_FLUTE, "Flute.nonvib", FLUTE_OCTAVES)
TUBA = Set(IOWA_TUBA, "Tuba", TUBA_OCTAVES, envelope_band_hz=(20.0, 1500.0), align_end=True)
TRUMPET = Set(IOWA_TRUMPET, "Trumpet.novib", TRUMPET_OCTAVES)
OBOE = Set(IOWA_OBOE, "Oboe", OBOE_OCTAVES)
BANDS_HZ = ((50, 1500), (1500, 4000), (4000, 8000), (8000, 16000))
N_HARMONICS = 20


@dataclass
class Tone:
    harmonics_db: np.ndarray  # levels re the strongest, N_HARMONICS
    bands_db: np.ndarray  # energy share per BANDS_HZ band, dB re the total
    centroid_h: float  # the spectral centroid in harmonic numbers (up to 16 kHz)
    f0_hz: float


def tone(x: np.ndarray, fs: float, f0_guess: float) -> Tone:
    """A held note's spectrum: Welch over the excerpt, harmonics as the peak power within
    +-3 % of each h f0 (f0 refined on the fundamental's peak)."""
    x = np.asarray(x, dtype=float) - np.mean(x)
    nper = min(1 << 15, 1 << int(np.log2(x.size)))
    f, p = signal.welch(x, fs, nperseg=nper, window="hann")
    m = (f > 0.9 * f0_guess) & (f < 1.1 * f0_guess)
    f0 = float(f[m][np.argmax(p[m])]) if np.any(m) else f0_guess
    levels = []
    for h in range(1, N_HARMONICS + 1):
        w = (f > h * f0 * 0.97) & (f < h * f0 * 1.03)
        levels.append(p[w].max() if np.any(w) and h * f0 < fs / 2 else 1e-30)
    levels = 10 * np.log10(np.maximum(levels, 1e-30))
    total = p[(f >= BANDS_HZ[0][0]) & (f < BANDS_HZ[-1][1])].sum()
    share = [p[(f >= lo) & (f < hi)].sum() / max(total, 1e-300) for lo, hi in BANDS_HZ]
    bands = 10 * np.log10(np.maximum(share, 1e-12))
    w = (f >= 50) & (f < 16000)
    centroid = float(np.sum(f[w] * p[w]) / np.sum(p[w]) / f0)
    return Tone(levels - levels.max(), np.array(bands), centroid, f0)


def notes(dyn: str, octave: str, kind: Set = CLARINET) -> dict[int, np.ndarray]:
    """One Iowa scale cut into its notes (concert MIDI -> the middle half of each note's
    sounding part, at the file's rate 44.1 kHz). Notes are runs above -35 dB re the file's
    peak envelope lasting > 0.3 s, assigned in chromatic order."""
    import soundfile as sf

    x, fs = sf.read(kind.root / f"{kind.prefix}.{dyn}.{octave}.aiff")
    if x.ndim > 1:
        x = x.mean(axis=1)
    hop = int(0.01 * fs)
    e = x
    if kind.envelope_band_hz is not None:
        sos = signal.butter(4, kind.envelope_band_hz, "bandpass", fs=fs, output="sos")
        e = signal.sosfiltfilt(sos, x)
    env = np.sqrt(np.convolve(e * e, np.ones(hop) / hop, "same"))[::hop]
    on = 20 * np.log10(np.maximum(env, 1e-12) / env.max()) > -35
    runs, start = [], None
    for i, v in enumerate(np.append(on, False)):
        if v and start is None:
            start = i
        elif not v and start is not None:
            if (i - start) * 0.01 > 0.3:
                runs.append((start * hop, i * hop))
            start = None
    midis = list(kind.octaves[octave])
    if kind.align_end and len(runs) < len(midis):
        midis = midis[len(midis) - len(runs) :]
    out = {}
    for m, (a, b) in zip(midis, runs, strict=False):
        q = (b - a) // 4
        out[m] = x[a + q : b - q]
    return out


def reference_tones(
    dyn: str, kind: Set = CLARINET, verify_cents: float | None = None
) -> dict[int, Tone]:
    """Every note's tone; ``verify_cents``: only notes whose measured f0 is within that of
    the note's (a cut that went wrong, or a note played out of its slot, is left out)."""
    out = {}
    for octave in kind.octaves:
        for m, seg in notes(dyn, octave, kind).items():
            t = tone(seg, 44100.0, hz(m))
            if verify_cents is None or abs(1200 * np.log2(t.f0_hz / hz(m))) < verify_cents:
                out[m] = t
    return out
