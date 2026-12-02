"""Takes at a fixed playback level (docs/VIOLIN_PLAN.md, "Soft playing"): the violin allowed
to be quiet.

The model's sound is the pressure 1 m from the body in pascals. Every take is written with one
gain, ``FULL_SCALE_PA``: 0 dBFS is that pressure's peak, so a pp passage plays back as much
quieter than a ff one as the instrument makes it (no per-take loudness normalization:
``varimu.invented.common.finish`` normalizes every sketch to -20 LUFS, which played the
Méditation's p as loud as a loud take). The plate's send is fixed too: the EMT 140's response
is energy-normalized (``common.plate_response``) and added at ``common.PLATE_WET`` of the dry
signal's amplitude, whatever the take's level.

``FULL_SCALE_PA`` 2 Pa: 0 dBFS = 100 dB SPL peak at 1 m (97 dB SPL rms for a sine; a violin
played ff at 1 m is ~90-95 dB SPL, model knowledge: provisional). A take's level in dB SPL at
1 m is its rms in dBFS + ``SPL_AT_0DBFS_RMS``. Listen with the system's volume set once (e.g.
so the Iowa ff reference sounds like a violin played loudly at arm's length) and never changed
between takes.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy import signal

FULL_SCALE_PA = 2.0
P_REF_PA = 20e-6
SPL_AT_0DBFS_RMS = 20 * np.log10(FULL_SCALE_PA / P_REF_PA)  # 100 dB: a full-scale dc / square


def spl_db(p_pa: np.ndarray) -> float:
    """The rms sound pressure level of ``p_pa`` (Pa), dB SPL."""
    return float(20 * np.log10(max(np.sqrt(np.mean(np.square(p_pa))), 1e-30) / P_REF_PA))


def short_spl_db(p_pa: np.ndarray, fs: float, window_s: float = 0.4) -> np.ndarray:
    """The level over ``window_s`` windows (no overlap), dB SPL."""
    k = int(window_s * fs)
    m = p_pa.size // k
    x = np.asarray(p_pa[: m * k]).reshape(m, k)
    return 20 * np.log10(np.maximum(np.sqrt(np.mean(x * x, axis=1)), 1e-30) / P_REF_PA)


def finish(name: str, take: str, p_pa: np.ndarray, root: Path, fs: int | None = None) -> dict:
    """Writes ``root/<name>/<take>.wav`` (dry) and ``<take>_plate.wav`` at the fixed playback
    level, and ``<take>.png`` (a spectrogram on a fixed colour scale), from the pressure
    ``p_pa`` at 1 m sampled at ``fs`` (``common.FS``). Returns the levels (dB SPL at 1 m)."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import soundfile as sf

    from varimu.invented import common

    fs = common.FS if fs is None else fs
    out = root / name
    out.mkdir(parents=True, exist_ok=True)
    p = np.asarray(p_pa, dtype=float)
    if not np.all(np.isfinite(p)):
        raise ValueError(f"{name}/{take}: non-finite samples")
    p = signal.sosfilt(signal.butter(2, 20 / (fs / 2), "highpass", output="sos"), p)
    fade = int(0.02 * fs)
    p[-fade:] *= np.linspace(1, 0, fade)
    files = {"": p}
    h = common.plate_response()
    if h.size:
        wet = signal.fftconvolve(p, h)[: p.size + int(2.5 * fs)]
        files["_plate"] = np.pad(p, (0, wet.size - p.size)) + common.PLATE_WET * wet
    levels = short_spl_db(p, fs)
    summary = {
        "take": take,
        "seconds": p.size / fs,
        "playback": f"0 dBFS = {FULL_SCALE_PA} Pa peak at 1 m (fixed for every take)",
        "spl_db_rms": spl_db(p),
        "spl_db_peak": float(20 * np.log10(np.max(np.abs(p)) / P_REF_PA)),
        "spl_db_0p4s_max": float(levels.max()) if levels.size else None,
        "spl_db_0p4s_median": float(np.median(levels)) if levels.size else None,
    }
    for suffix, y in files.items():
        y = y / FULL_SCALE_PA
        peak = float(np.max(np.abs(y)))
        summary[f"peak_dbfs{suffix or '_dry'}"] = 20 * np.log10(max(peak, 1e-12))
        if peak > 0.999:
            raise ValueError(
                f"{name}/{take}{suffix}: {peak:.2f} of full scale; raise FULL_SCALE_PA"
            )
        sf.write(out / f"{take}{suffix}.wav", y.astype(np.float32), fs, subtype="FLOAT")
    f, t, s = signal.spectrogram(p / FULL_SCALE_PA, fs, nperseg=2048, noverlap=1536)
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.pcolormesh(t, f, 10 * np.log10(s + 1e-16), vmin=-150, vmax=-50, shading="auto")
    ax.set_ylim(0, 12000)
    ax.set_xlabel("s")
    ax.set_ylabel("Hz")
    ax.set_title(f"{name}: {take} (fixed scale: dB re full scale = {FULL_SCALE_PA} Pa)")
    fig.tight_layout()
    fig.savefig(out / f"{take}.png", dpi=90)
    plt.close(fig)
    return summary
