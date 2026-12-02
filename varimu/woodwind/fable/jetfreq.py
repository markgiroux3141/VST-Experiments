"""The jet's growth as a function of frequency: a prototype (docs/fable/FLUTE_TONE_FABLE.md WP6).

``jet.simulate`` amplifies the window's velocity by one number, exp(ALPHA_I_H wa / h), at every
frequency. A real jet's spatial growth rate depends on the Strouhal number: de la Cuadra's
thesis (2005) Figs 2.17b and 4.11 show alpha_i h rising from 0.20 at omega h / Uj = 0.05 to
about 0.5 at 0.45-0.65 and falling to zero near 2. A flute's fundamental sits near 0.1, so its
harmonics up to the 5th-8th get more growth than the fundamental and those past the ~20th none.

Here the deflection at the edge is the window's velocity history filtered around the jet's delay:

    eta(t) = (h / Uj) exp(ALPHA_I_H wa / h) sum_k c_k v(t - tau + k dt)

with c a symmetric kernel (zero phase about the delay, as a growth without dispersion is) whose
response is exp((SCALE F(omega h / Uj) - ALPHA_I_H) wa / h) times the edge's averaging
(``jet.EDGE_AVERAGE``'s boxcar, a sinc), F the measured curve. The kernel must fit inside the
delay (the jet can't read the future), so it is cut to +-(tau fs - 1) samples with a taper.

``simulate`` is ``jet.simulate``'s own Python loop with that one line changed: its source is
read, the deflection's line patched and the result compiled against ``jet``'s current
constants (so ``jetx.consts`` works). ``MODE = "flat"`` keeps the flat growth through the same
kernel path (the edge's averaging only): the check that the path itself changes nothing.

A prototype for held notes: a kernel per (Uj, h, W) is cached, and Uj is quantized to 0.5 %.

**The drive's scale per sample** (section 8 of the write-up: the dynamic's lever). ``simulate(...,
drive=x)`` multiplies the jet's source pressure by ``x[i]`` at each sample: the share of the
window's width the jet covers (Verge's source is the jet's flux over the window's area), or any
other scale on the loop's gain that leaves the growth along the jet alone. A constant ``x`` is
``jet.DELTA_D_SCALE`` times ``x``. ``MODE = "off"`` runs the loop without the kernel.

Nothing here is used by the instrument.
"""

from __future__ import annotations

import inspect
import math

import numpy as np

from varimu.woodwind import jet

# alpha_i h against omega h / Uj: de la Cuadra's thesis (2005) Fig. 2.17b (three flue exits) and
# Fig. 4.11, read by eye from the rendered pages (+-0.03); the point at 0 is the first points'
# straight line carried down (provisional: unmeasured below 0.05); zero at 2 from his text
# (p. 30: "eventually the jet becomes stable around Str = 2").
GROWTH_S = (0.0, 0.05, 0.10, 0.15, 0.22, 0.30, 0.40, 0.50, 0.65, 0.85, 1.0, 1.1, 2.0)
GROWTH_F = (0.165, 0.20, 0.24, 0.27, 0.33, 0.40, 0.45, 0.50, 0.50, 0.47, 0.45, 0.33, 0.0)
# The curve's scale. 0.8 puts the flute's fundamental (omega h / Uj ~ 0.1, F 0.24) at 0.19,
# Ernoult's fitted growth (jet.ALPHA_I_H on the measured-growth cells), so the fundamental's
# loop and the cells stay as they are and only the harmonics' gain changes. design: chosen.
SCALE = 0.8
# "flat": the kernel path with the flat growth (the check); "off": no kernel.
MODE = "measured"
N_FFT = 4096
K_MAX = 96  # taps either side at most (1 ms at 96 kHz)
PATCH_AT = "                eta = gain * v_del\n"
PATCH = (
    PATCH_AT
    + "                if pos >= 1:\n"
    + "                    _alt = _fable_eta(v_hist, pos, i, uj, hj, wj, wa, fs)\n"
    + "                    if _alt is not None:\n"
    + "                        eta = gain * _alt\n"
)

DRIVE_AT = "            dp_src = JET_SIGN * rho_j * delta_d / wj * (g_now - g_prev) / dt\n"
DRIVE = DRIVE_AT.rstrip("\n") + " * _fable_drive[i]\n"

# jet.simulate's Python loop raises OverflowError at math.cosh(arg) with the pulsed flux noise
# when a tongue throttles the jet while the window still moves (arg past 710; the Rust loop gets
# 1 / inf = 0 there). The copy clamps the argument; jet.py's own loop is left for its owner.
COSH_AT = "/ math.cosh(arg) ** 2"
COSH = "/ math.cosh(min(abs(arg), 300.0)) ** 2"

_cache: dict[tuple, np.ndarray] = {}
_compiled = None


def growth(s: np.ndarray) -> np.ndarray:
    """alpha_i h at omega h / Uj = s (zero past 2: a stable jet)."""
    return SCALE * np.interp(s, GROWTH_S, GROWTH_F, right=0.0)


def response(freqs_hz: np.ndarray, uj: float, hj: float, wj: float, wa: float) -> np.ndarray:
    """The kernel's target: the growth re the flat one, times the edge's averaging."""
    f = np.asarray(freqs_hz, float)
    if MODE == "flat":
        d = np.ones_like(f)
    else:
        d = np.exp((growth(2 * math.pi * f * hj / uj) - jet.ALPHA_I_H) * wa / hj)
    if jet.EDGE_AVERAGE > 0:
        span = jet.EDGE_AVERAGE * 4 / math.pi * math.sqrt(2 * hj * wj)
        d = d * np.sinc(2 * f * 0.5 * span / (jet.GAMMA * uj))
    return d


def taps(uj: float, hj: float, wj: float, wa: float, k_half: int, fs: float) -> np.ndarray:
    """The kernel's 2 k_half + 1 taps (cached)."""
    geom = (round(math.log(uj) * 200), round(hj * 1e7), round(wj * 1e7), round(wa * 1e7))
    key = (MODE, SCALE, jet.ALPHA_I_H, jet.EDGE_AVERAGE, jet.GAMMA, k_half, *geom)
    c = _cache.get(key)
    if c is None:
        d = response(np.fft.rfftfreq(N_FFT, 1 / fs), uj, hj, wj, wa)
        full = np.fft.irfft(d, N_FFT)
        k = np.arange(-k_half, k_half + 1)
        # A Tukey taper: flat over the middle 60 %, a cosine to zero over each outer 20 %.
        x = np.abs(k) / (k_half + 1)
        taper = np.where(x < 0.6, 1.0, 0.5 * (1 + np.cos(math.pi * (x - 0.6) / 0.4)))
        c = full[np.abs(k)] * taper
        if len(_cache) > 4000:
            _cache.clear()
        _cache[key] = c
    return c


def realized(freqs_hz: np.ndarray, uj: float, hj: float, wj: float, wa: float, fs: float):
    """The cut kernel's actual response at ``freqs_hz`` for a delay of wa / (GAMMA Uj)."""
    k_half = max(min(K_MAX, int(wa / (jet.GAMMA * uj) * fs - 1.5)), 2)
    c = taps(uj, hj, wj, wa, k_half, fs)
    k = np.arange(-k_half, k_half + 1)
    return np.array([float(np.sum(c * np.cos(2 * math.pi * f * k / fs))) for f in freqs_hz])


def _eta(v_hist, pos, i, uj, hj, wj, wa, fs):
    """The filtered velocity at history position ``pos`` (None: too early for a kernel)."""
    if MODE == "off":
        return None
    n = int(math.floor(pos))
    k_half = min(K_MAX, i - n, n - 2)  # the history is known up to index i + 1
    if k_half < 2:
        return None
    c = taps(uj, hj, wj, wa, k_half, fs)
    fr = pos - n
    a = v_hist[n - k_half : n + k_half + 1]
    b = v_hist[n - k_half + 1 : n + k_half + 2]
    return (1 - fr) * float(c @ a) + fr * float(c @ b)


def simulate(fl, ctl, air=jet.PLAYED, seed: int = 1, engine: str | None = None, drive=None,
             **kw):  # fmt: skip
    """``jet.simulate``'s Python loop with the deflection filtered (``MODE``) and the source
    scaled per sample by ``drive`` (None: 1). ``engine`` is ignored: this is the Python loop."""
    global _compiled
    if _compiled is None:
        src = inspect.getsource(jet.simulate)
        if src.count(PATCH_AT) != 1 or src.count(DRIVE_AT) != 1 or src.count(COSH_AT) != 1:
            raise RuntimeError("jet.simulate's patched lines moved: update jetfreq's *_AT")
        src = src.replace(PATCH_AT, PATCH).replace(DRIVE_AT, DRIVE).replace(COSH_AT, COSH)
        _compiled = compile(
            "from __future__ import annotations\n" + src,
            "<jet.simulate with a growth kernel and a drive scale>",
            "exec",
        )
    ns = dict(vars(jet))  # jet's constants as they stand now (jetx.consts sets them)
    ns["_fable_eta"] = _eta
    n = ctl.mouth_pa.size
    ns["_fable_drive"] = (
        np.ones(n) if drive is None else np.broadcast_to(np.asarray(drive, float), (n,))
    )
    exec(_compiled, ns)
    return ns["simulate"](fl, ctl, air=air, seed=seed, engine="python", **kw)
