"""The CNSM dataset's measured violins (docs/VIOLIN_PLAN.md, "The body").

Pauget Ballesteros, Lalitte, Lostanlen & Fritz, "Violin 'Playing-In': Disentangling Physical
Change from Player Adaptation via Physical Measurements" (arXiv 2605.18305, Acta Acustica
2026); data on Zenodo (doi 10.5281/zenodo.18696785, CC BY 4.0), fetched by the user into the
untracked ``real instrument samples/violin-zenodo/dataset.zip`` and read here from the zip.
Loader code: web: https://github.com/hugo-paugesteros/CNSM-dataset.

Three violins, Klimke 2012 (the paper's test violin, played ~6 months between phase 1 and
phase 2, its strings changed after), Levaggi 2012 and Stoppani 2018 (the controls). The
bridge admittance (paper section 2.4.1): "Excitation was applied to the bridge on the G-string
side, and velocity was measured at the E-string side", an impact hammer (PCB 086E80) and a
laser vibrometer (Polytec OFV-505 / OFV-3001), "the strings were damped", the violin
"horizontally on a block of soft foam", H1 over 5 impacts. The direction isn't stated; the
convention for this measurement (Jansson; Woodhouse) is horizontal, in the bridge's plane:
the strings' bowing direction, which is what the model's bridge takes. The CSVs' ``H`` is
``Velocity / Force`` (checked: their ratio is 1.0), and its level (0.01-0.3) is m/s/N.

The files differ in frequency resolution (1.5625 Hz, one per violin 0.39 Hz), all to
25.6 kHz (a 51.2 kHz acquisition).

**A channel delay, removed here (found 2026-11-30):** the stored H has a group delay of
1.17-1.33 ms in every file and band (300 Hz-16 kHz), and its real part is negative half the
time, which no passive driving point allows. Advancing velocity by 64 samples at 51.2 kHz
(1.25 ms: the vibrometer's decoder or the acquisition's latency, not acoustics) makes Re Y > 0
in 99-100 % of bins from 180 Hz to 12 kHz for all three violins (searched: 1.244-1.250 ms
best, sign as stored). Above ~12 kHz the hammer's band ends (Re Y > 0 only 79-94 %).
"""

from __future__ import annotations

import io
import zipfile
from functools import cache

import numpy as np

from varimu.woodwind import reference as wr

DELAY_S = 64 / 51_200
ZIP = wr.SAMPLES / "violin-zenodo" / "dataset.zip"
VIOLINS = ("Klimke", "Levaggi", "Stoppani")


def available() -> bool:
    return ZIP.exists()


@cache
def _zip() -> zipfile.ZipFile:
    return zipfile.ZipFile(ZIP)


def measurements(violin: str, phase: int = 1) -> list[str]:
    pre = f"admittances/Phase {phase}/{violin}/"
    return sorted(n for n in _zip().namelist() if n.startswith(pre) and n.endswith(".csv"))


def admittance(path: str) -> tuple[np.ndarray, np.ndarray]:
    """(f_hz, Y m/s/N complex) of one measurement, the channel delay removed."""
    raw = _zip().read(path).decode()
    d = np.genfromtxt(io.StringIO(raw), delimiter=",", names=True)
    f = d["f"].astype(float)
    return f, (d["H_real"] + 1j * d["H_imag"]) * np.exp(2j * np.pi * f * DELAY_S)


def mocap_takes(excerpt: str | None = None) -> list[tuple[str, str, str, str]]:
    """The motion-capture takes: (folder, phase, violin, excerpt), e.g. ``("mocap/Phase 2/
    Stoppani/Scale/1", "Phase 2", "Stoppani", "Scale")``. The paper (section 2.4.3): only the
    Test Violinist was captured (OptiTrack Motive, 12 cameras, 120 Hz); Phase 1's folders also
    hold the take's audio (``recording.wav``)."""
    out = []
    for n in sorted(_zip().namelist()):
        if n.startswith("mocap/") and n.endswith("/markers.csv"):
            folder = n[: -len("/markers.csv")]
            _, phase, violin, ex, _take = folder.split("/")
            if excerpt is None or ex == excerpt:
                out.append((folder, phase, violin, ex))
    return out


def markers(folder: str) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """(t_s, {marker: (n, 3) mm}) of one take's labelled rigid-body markers (Motive's CSV:
    names in row 4, kinds in row 5, axes in row 6)."""
    rows = _zip().read(folder + "/markers.csv").decode().splitlines()
    names, kinds, axes = rows[3].split(","), rows[4].split(","), rows[5].split(",")
    data = np.genfromtxt(io.StringIO("\n".join(rows[6:])), delimiter=",")
    cols: dict[str, dict[str, int]] = {}
    for i, (n, k, a) in enumerate(zip(names, kinds, axes, strict=False)):
        if k == "Position" and ":" in n:
            cols.setdefault(n.split(":")[1], {})[a] = i
    m = {k: data[:, [v["X"], v["Y"], v["Z"]]] for k, v in cols.items() if len(v) == 3}
    return data[:, 1], m


def bowing(folder: str) -> dict[str, np.ndarray]:
    """A take's bow-bridge distance and bow speed from its markers (after the paper's Fig. 2
    and its ref. [11]): the string axis from the bridge's two string markers (G and A) to the
    nut's, the hair's line from its frog marker to its tip marker; the contact is the closest
    approach of the two lines. ``x_mm`` its distance from the bridge along the string, ``v_mm_s``
    the speed of the contact along the hair (the bow's speed relative to the string), ``gap_mm``
    the lines' distance (markers sit off the hair and string: its minimum is an offset, not
    contact), ``length_mm`` the bridge-nut distance. The markers' heights above the hair and
    string bias ``x_mm`` by an unknown offset per session, so compare excerpts within a session."""
    t, m = markers(folder)
    b = 0.5 * (m["GstringBridge"] + m["AstringBridge"])
    nut = 0.5 * (m["GstringNut"] + m["AstringNut"])
    length = np.linalg.norm(nut - b, axis=1)
    u = (nut - b) / length[:, None]
    h0 = m["HairFrog"]
    h = m["HairTip"] - h0
    h = h / np.linalg.norm(h, axis=1)[:, None]
    w0 = b - h0
    c = np.sum(u * h, 1)
    du, dh = np.sum(u * w0, 1), np.sum(h * w0, 1)
    den = 1.0 - c * c
    sa = (c * dh - du) / den  # along the string from the bridge
    sb = (dh - c * du) / den  # along the hair from the frog
    gap = np.linalg.norm(b + sa[:, None] * u - (h0 + sb[:, None] * h), axis=1)
    v = np.gradient(sb, float(np.median(np.diff(t))))
    return {
        "t_s": t,
        "x_mm": sa,
        "v_mm_s": v,
        "gap_mm": gap,
        "length_mm": length,
        # the contact's place along the hair from the frog marker (the bow's frog -> tip)
        "hair_mm": sb,
        "hair_length_mm": np.linalg.norm(m["HairTip"] - h0, axis=1),
    }


def mocap_audio(folder: str) -> tuple[np.ndarray, float] | None:
    """A Phase 1 take's audio (mono), or None."""
    import soundfile as sf

    name = folder + "/recording.wav"
    if name not in _zip().namelist():
        return None
    x, fs = sf.read(io.BytesIO(_zip().read(name)))
    return (x if x.ndim == 1 else x.mean(axis=1)), float(fs)


def mean_admittance(
    violin: str, phase: int = 1, df_hz: float = 1.5625
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The complex mean over a violin's measurements in one phase, on one grid (the finer
    files interpolated onto it), and their spread: (f_hz, Y, std |Y| / |mean|)."""
    f = np.arange(0.0, 25_600.0 + df_hz / 2, df_hz)
    ys = []
    for p in measurements(violin, phase):
        fi, yi = admittance(p)
        ys.append(np.interp(f, fi, yi.real) + 1j * np.interp(f, fi, yi.imag))
    y = np.array(ys)
    m = y.mean(axis=0)
    spread = np.abs(y).std(axis=0) / np.maximum(np.abs(m), 1e-12)
    return f, m, spread
