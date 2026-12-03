"""Held notes on the jet with its constants set for one run, and a look inside (the flute's
checks: ``scripts/flute_levers.py``, ``flute_rise_times.py``; first written for
docs/fable/FLUTE_TONE_FABLE.md "Experiments").

``jet.py``'s constants are module state; ``consts`` sets them for one call and restores them.
``held`` returns the simulation and, from its own outputs, the jet's state: how far the jet swings
past the edge (eta / b), the flux's harmonics (the source before the tube), the window's flow and
the radiated tone. ``main_cells`` are the main flute's (config/woodwind/flute.json).
"""

from __future__ import annotations

import contextlib
import json
import math
from pathlib import Path

import numpy as np
from scipy import signal

from varimu.woodwind import flute as fl
from varimu.woodwind import flute_tone as tone
from varimu.woodwind import jet
from varimu.woodwind.air import FS_SIM, hz

REPO = Path(__file__).resolve().parents[3]
EMB = REPO / "reports" / "woodwind" / "flute" / "embouchure"
CELL_KEYS = ("p", "w", "wh", "yh", "window_r", "face")


@contextlib.contextmanager
def consts(**kw):
    """``jet``'s module constants set inside the block, restored after."""
    old = {k: getattr(jet, k) for k in kw}
    try:
        for k, v in kw.items():
            setattr(jet, k, v)
        yield
    finally:
        for k, v in old.items():
            setattr(jet, k, v)


def main_cells() -> dict[int, dict]:
    """The main flute's cells (``flute.main_flute``), as ``cells`` reads a search's."""
    return {m: {k: c[k] for k in CELL_KEYS if k in c} for m, c in fl.main_flute().cells.items()}


def cells(names: str) -> dict[int, dict]:
    """Cells from comma-separated searches (the first holding a note wins), as flute_play's."""
    out: dict[int, dict] = {}
    for name in names.split(","):
        res = json.loads((EMB / f"{name}.json").read_text(encoding="utf-8"))
        for v in res["notes"].values():
            if v and int(v["final"]["midi"]) not in out:
                out[int(v["final"]["midi"])] = {
                    k: v["final"][k] for k in CELL_KEYS if k in v["final"]
                }
    return out


def embouchure(midi: int, c: dict) -> fl.Embouchure:
    """``flute_embouchure.emb_of``'s reading of a cell."""
    med = fl.median_embouchure(midi)
    w = med.jet_w_m * c.get("w", 1.0)
    h = w / c.get("wh", fl.W_OVER_H)
    return fl.Embouchure(
        med.pressure_pa * c.get("p", 1.0), w, h, c.get("yh", fl.Y0_OVER_H) * h,
        c.get("window_r", med.window_r_m), med.face * c.get("face", 1.0),
    )  # fmt: skip


def held(
    midi: int,
    cell: dict,
    seconds: float = 0.9,
    turb: float = 0.003,
    seed: int = 1,
    rise_s: float = 0.012,
    engine: str | None = None,
    simulate=None,
    drive: float | None = None,
    **kw,
) -> dict:
    """A held note at a cell under ``kw`` jet constants. ``simulate``: another loop with
    ``jet.simulate``'s signature (the experiments' copies)."""
    emb = embouchure(midi, cell)
    ctl = fl.held_note(midi, seconds, emb, rise_s)
    if drive is not None:  # the jet's drive (JetControls.drive), constant
        ctl.drive = np.full(ctl.mouth_pa.size, float(drive))
    if turb:
        ctl.turbulence = np.full(ctl.mouth_pa.size, float(turb))
    with consts(**kw):
        out = (simulate or jet.simulate)(fl.pearl_pf661(), ctl, seed=seed, engine=engine)
        b = jet.B_OVER_H * emb.lip_h_m * jet.JET_SPREAD
    out["emb"] = emb
    out["b_m"] = b
    out["midi"] = midi
    return out


def _harm(x: np.ndarray, f0: float, n: int = 16) -> np.ndarray:
    """Harmonic amplitudes (linear, peak) of a steady stretch at FS_SIM."""
    w = np.hanning(x.size)
    sp = np.abs(np.fft.rfft((x - x.mean()) * w, 1 << 20)) * 2 / w.sum()
    fr = np.fft.rfftfreq(1 << 20, 1 / FS_SIM)
    out = []
    for k in range(1, n + 1):
        m = (fr > 0.97 * k * f0) & (fr < 1.03 * k * f0)
        out.append(sp[m].max() if m.any() else 0.0)
    return np.asarray(out)


def inside(out: dict, settle_s: float = 0.4) -> dict:
    """The jet's state over the held part: the swing past the edge, the flux's and the window
    flow's harmonics, the radiated tone's descriptors (``tone.held`` at 48 kHz)."""
    i0 = int(settle_s * FS_SIM)
    midi = out["midi"]
    b = out["b_m"]
    emb = out["emb"]
    eta = out["eta"][i0:]
    uj = float(np.median(out["uj"][i0:]))
    rad = out["radiated"]
    f0 = fl.sounding_hz(rad[i0:], FS_SIM, fmax=1.3 * hz(midi))
    arg = (eta - emb.y0_m) / b
    flux = np.tanh(arg)  # g / (b Uj), without the noise
    v = out["v_ac"][i0:]
    hf = _harm(flux, f0)
    hv = _harm(v, f0)
    hr = _harm(rad[i0:], f0)
    y = signal.resample_poly(rad[i0:], tone.FS, int(FS_SIM))
    d = tone.held(y, midi) or {}

    def db(a):
        return np.round(20 * np.log10(np.maximum(a / max(a[0], 1e-30), 1e-6)), 1).tolist()

    return {
        "midi": midi,
        "f0_hz": float(f0),
        "cents": float(1200 * math.log2(f0 / hz(midi))) if f0 > 0 else float("nan"),
        "uj": uj,
        "v_ac_peak": float(np.percentile(np.abs(v), 99.5)),
        "v_over_uj": float(np.percentile(np.abs(v), 99.5) / max(uj, 1e-9)),
        "eta_over_b": float(np.percentile(np.abs(eta), 99.5) / b),
        "y0_over_b": float(emb.y0_m / b),
        "tau_over_T": float((emb.jet_w_m - jet.DEAD_M) / (jet.GAMMA * max(uj, 1e-9)) * f0),
        "flux_h_db": db(hf),
        "v_h_db": db(hv),
        "rad_h_db": db(hr),
        "rad_h_pa": hr.tolist(),
        "spl_db": float(20 * np.log10(max(np.std(rad[i0:]), 1e-12) / 2e-5)),
        **{k: d.get(k) for k in ("t1", "t2", "t3", "above_3k_db", "above_5k_db",
                                 "upper_re_body_db", "odd_even_db", "noise_db", "noise_total_db",
                                 "centroid_h")},
    }  # fmt: skip


def speak_ms(out: dict, settle_s: float = 0.4) -> float:
    """The fundamental's envelope reaching 70 % of its held level (flute_embouchure.speech)."""
    x = out["radiated"]
    f0 = hz(out["midi"])
    sos = signal.butter(2, (f0 * 0.85, f0 * 1.15), "bandpass", fs=FS_SIM, output="sos")
    env = np.abs(signal.hilbert(signal.sosfiltfilt(sos, x)))
    k = int(0.004 * FS_SIM)
    env = np.convolve(env, np.ones(k) / k, "same")
    level = float(np.median(env[int(settle_s * FS_SIM) :]))
    up = np.flatnonzero(env > 0.7 * level)
    return float(up[0] / FS_SIM * 1e3) if up.size else float("inf")
