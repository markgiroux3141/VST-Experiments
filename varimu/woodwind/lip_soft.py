"""The trumpet's lips at soft dynamics: small-signal tools and the candidate lips
(docs/fable/TRUMPET_SOFT_LIP_FABLE.md; the handoff docs/fable/HANDOFF_TRUMPET_SOFT_LIP.md).

Everything here works on the horn exactly as ``lips.simulate`` plays it with the bell's
radiation (``radiation.prepare``'s cut horn and fitted load), so the analysis and the
time-domain runs see one instrument:

- ``impedance``: the input impedance at the cup for a concert note's fingering (cached);
- ``aperture``: a ``lips.Lip``'s area law, the channel's area over its width and its slope;
- ``small_signal``: the lip linearized about its blown-open equilibrium at a mouth pressure:
  the equilibrium opening, the channel's conductance, the lips' flow per pascal in the cup
  (the opening's and the swing's parts, the swept flow);
- ``modes``: every frequency at which the loop cup -> lips -> flow -> cup closes with zero
  phase, with its gain (over 1: a growing oscillation), the horn's loading by the open channel
  and the lip's phase there (what pulls the note off the horn's peak);
- ``threshold``: the lowest mouth pressure with a growing oscillation near the note.

Nothing in the time-domain model depends on this module.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from . import lips, radiation
from . import trumpet as tr
from . import trumpet_lab as lab
from .brass import RHO, hz

CACHE = Path(__file__).resolve().parents[2] / "cache" / "woodwind"
F_GRID = np.arange(60.0, 1700.0, 0.5)
_Z: dict = {}

# The door lip, Fable's prototype (docs/fable/TRUMPET_SOFT_LIP_FABLE.md, section 3), was the
# trumpet's lip on 2026-12-03/04 (trumpet_lab.LIP_DOOR, every value's source there); since
# 2026-12-04 the trumpet plays its wider, freer form (trumpet_lab.LIP). The horn is the trumpet's
# (trumpet_lab.GEO, the slide re-tuned). The names stay for the study's scripts.
DOOR = lab.LIP_DOOR
GEO = lab.GEO


def impedance(
    midi: int, freqs: np.ndarray = F_GRID, rad: radiation.Radiation | None = lab.RAD,
    geo: tr.Geometry | None = None,
):  # fmt: skip
    """The cup's input impedance (Pa s / m^3) with the pistons of concert ``midi``, on the horn
    the loop plays (the bell's load when ``rad``; None: brass.py's L || R). ``geo``: the horn
    (None: the door's, ``GEO``; ``trumpet_lab.GEO`` the trumpet's)."""
    geo = geo or GEO
    valves, _ = lab.note(geo, midi)
    key = (tuple(valves.tolist()), freqs.tobytes(), rad, geo)
    if key in _Z:
        return _Z[key]
    here = Path(__file__).resolve().parent
    src = b"".join((here / p).read_bytes() for p in ("radiation.py", "brass.py", "trumpet_lab.py"))
    tag = hashlib.sha256(src + repr(key).encode()).hexdigest()[:16]
    path = CACHE / f"trumpet_soft_z_{tag}.npy"
    if path.exists():
        z = np.load(path)
    else:
        horn, net = lab.net_for(geo)
        if rad is None:
            from . import lip_analysis

            z, _ = lip_analysis.horn_response(horn, valves, freqs, net)
        else:
            prep = radiation.prepare(horn, rad)
            z, _ = radiation.horn_response(
                prep.horn, valves, freqs, prep.net, lambda f: prep.load.y(2j * np.pi * f)
            )
        CACHE.mkdir(parents=True, exist_ok=True)
        np.save(path, z)
    _Z[key] = z
    return z


def peaks(z: np.ndarray, freqs: np.ndarray = F_GRID) -> list[tuple[float, float, float]]:
    """The impedance's peaks: (frequency, |Z|, Q from the half-power width)."""
    a = np.abs(z)
    out = []
    for i in range(1, a.size - 1):
        if a[i] > a[i - 1] and a[i] >= a[i + 1] and a[i] > 5e6:
            half = a[i] / math.sqrt(2)
            lo = i
            while lo > 0 and a[lo] > half:
                lo -= 1
            hi = i
            while hi < a.size - 1 and a[hi] > half:
                hi += 1
            out.append((float(freqs[i]), float(a[i]), float(freqs[i] / (freqs[hi] - freqs[lo]))))
    return out


def aperture(lip: lips.Lip, a_m: float) -> tuple[float, float]:
    """The channel's area over its width (m) at the aperture ``a_m``, and its slope: lips.py's
    area law, width x a (a / (a + h_s))^(e - 1)."""
    if a_m <= 0:
        return 0.0, 0.0
    hs, e = lip.smooth_m, lip.area_exp
    if hs <= 0:
        return a_m, 1.0
    r = a_m / (a_m + hs)
    hh = a_m * r ** (e - 1)
    return hh, r ** (e - 1) * (1 + (e - 1) * hs / (a_m + hs))


@dataclass
class Small:
    a_eq: float  # the aperture at rest under the breath, m
    h_eq: float  # the opening coordinate there
    x_eq: float  # the swing there
    area: float  # the channel's area, m^2
    c_p: float  # the channel's conductance dU / d(p_m - p), m^3 / (s Pa)
    y_lip: np.ndarray  # dU / dp_cup through the lips' motion (complex, per frequency)
    da_dp: np.ndarray  # the aperture per pascal in the cup


def small_signal(lip: lips.Lip, f_lip: float, mouth_pa: float, freqs: np.ndarray) -> Small:
    """The lip about its equilibrium at ``mouth_pa`` with the cup at 0 Pa (the mean flow sees
    no impedance). The aperture is a = h + swing_open (x - x_rest); the flow U = width hh(a) v,
    v = sqrt(2 (p_m - p) / rho), plus the swept flows."""
    w = 2 * math.pi * freqs
    wl = 2 * math.pi * f_lip
    mu = lip.mu_hz / f_lip if lip.mu_hz > 0 else lip.mu
    h_rest = min(lip.k_m_hz / max(f_lip, 1.0), lip.h_max_m) + lip.h_offset_m
    g_y = 1 / (wl * wl - w * w + 1j * w * wl / lip.q)
    g_open, lever = lip.swing_open, lip.lever
    if lip.swing_len_m <= 0:
        h_eq = h_rest + mouth_pa / (mu * wl * wl)
        x_eq = 0.0
        dh = -g_y / mu
        da = dh
        sweep = 1j * w * lip.width_m * lip.swept_m * dh
    else:
        wx = wl * lip.swing_ratio
        qx = lip.q_swing if lip.q_swing > 0 else lip.q
        g_x = 1 / (wx * wx - w * w + 1j * w * wx / qx)
        x_eq = lip.x_rest_m + mouth_pa / (mu * wx * wx)
        h_eq = h_rest + 2 * lever * mouth_pa * x_eq / (lip.swing_len_m * mu * wl * wl)
        dx = -g_x / mu
        dh = 2 * g_y / (lip.swing_len_m * mu)
        dh = dh * ((lip.thick_m - lever * x_eq) + lever * mouth_pa * dx)
        da = dh + g_open * dx
        sweep = 1j * w * lip.width_m * (lip.swing_sweep_m * dx + lip.swept_m * dh)
    a_eq = h_eq + g_open * (x_eq - lip.x_rest_m)
    hh, slope = aperture(lip, a_eq)
    v = math.sqrt(2 * mouth_pa / RHO)
    return Small(
        a_eq=a_eq,
        h_eq=h_eq,
        x_eq=x_eq,
        area=lip.width_m * hh,
        c_p=lip.width_m * hh / (RHO * v),
        y_lip=lip.width_m * v * slope * da + sweep,
        da_dp=da,
    )


@dataclass
class Mode:
    f_hz: float
    gain: float  # the loop gain at its zero phase (over 1: it grows)
    load: float  # |Z| c_p there: how hard the open channel loads the horn
    lip_deg: float  # the lips' phase there (0: the note sits on the loaded horn's peak)


def modes(lip: lips.Lip, f_lip: float, mouth_pa: float, z: np.ndarray, freqs=F_GRID):
    """Every zero-phase crossing of the loop gain Z / (1 + Z c_p) y_lip (phase falling), the
    strongest first. (None when the lips are shut at rest under this breath.)"""
    s = small_signal(lip, f_lip, mouth_pa, freqs)
    if s.a_eq <= 0:
        return None, s
    g = z / (1 + z * s.c_p) * s.y_lip
    ph = np.angle(g)
    k = np.flatnonzero((ph[:-1] > 0) & (ph[1:] <= 0) & (ph[:-1] - ph[1:] < 2.0))
    out = []
    for i in k:
        fr = ph[i] / (ph[i] - ph[i + 1])
        out.append(
            Mode(
                f_hz=float(freqs[i] + fr * (freqs[i + 1] - freqs[i])),
                gain=float(abs(g[i]) + fr * (abs(g[i + 1]) - abs(g[i]))),
                load=float(abs(z[i]) * s.c_p),
                lip_deg=float(np.degrees(np.angle(s.y_lip[i]))),
            )
        )
    out.sort(key=lambda m: -m.gain)
    return out, s


def threshold(lip: lips.Lip, f_lip: float, z: np.ndarray, note_hz: float, freqs=F_GRID):
    """(the lowest mouth pressure at which a mode within 200 c of the note grows, its
    frequency, the strongest other mode's gain there); nan when none below 40 kPa."""

    def near(pm):
        ms, _ = modes(lip, f_lip, pm, z, freqs)
        if not ms:
            return None, 0.0
        mine = [m for m in ms if abs(1200 * math.log2(m.f_hz / note_hz)) < 200]
        other = max([m.gain for m in ms if m not in mine], default=0.0)
        return (max(mine, key=lambda m: m.gain) if mine else None), other

    prev = 50.0
    for pm in np.geomspace(50.0, 40_000.0, 120):
        m, _ = near(pm)
        if m is not None and m.gain >= 1.0:
            lo, hi = prev, float(pm)
            for _ in range(24):
                mid = math.sqrt(lo * hi)
                mm, _ = near(mid)
                if mm is not None and mm.gain >= 1.0:
                    hi = mid
                else:
                    lo = mid
            mm, other = near(hi)
            return hi, mm.f_hz, other
        prev = float(pm)
    return float("nan"), float("nan"), float("nan")


def cents(f: float, midi: int) -> float:
    return 1200 * math.log2(f / hz(midi))


# --- time-domain measures ---------------------------------------------------------------


def envelope_mod_db(x: np.ndarray, fs: float) -> float:
    """The envelope's 4-40 Hz modulation, dB rms (the old ``trumpet_tension._note_health``'s
    measure, 2 ms rms frames in dB, band-passed; replaced by ``trumpet_tension.note_health`` on
    2026-12-03)."""
    from scipy import signal

    hop = int(0.002 * fs)
    env = np.sqrt(np.convolve(x * x, np.ones(hop) / hop, "same"))[::hop]
    edb = 20 * np.log10(np.maximum(env, 1e-9))
    if edb.size < 60:
        return float("nan")
    sos = signal.butter(2, (4, 40), "bandpass", fs=500, output="sos")
    return float(np.std(signal.sosfiltfilt(sos, edb - edb.mean())))


def line_hz(x: np.ndarray, fs: float, lo: float = 80.0, hi: float = 1600.0) -> float:
    """The strongest spectral line between lo and hi (Hann, parabolic interpolation)."""
    n = x.size
    sp = np.abs(np.fft.rfft((x - x.mean()) * np.hanning(n)))
    f = np.fft.rfftfreq(n, 1 / fs)
    sel = np.flatnonzero((f >= lo) & (f <= hi))
    k = sel[np.argmax(sp[sel])]
    if k <= 0 or k >= sp.size - 1:
        return float(f[k])
    a, b, c = np.log(sp[k - 1 : k + 2] + 1e-300)
    return float(f[k] + (f[1] - f[0]) * 0.5 * (a - c) / (a - 2 * b + c))


def cycle_levels(cup: np.ndarray, x: np.ndarray, fs: float, f0: float):
    """(each cycle's rms level of ``x`` in dB, each cycle's length in seconds): the cycles cut at
    the upward zero crossings of the cup's pressure low-passed under 1.6 f0. A steady note's
    cycles are alike (sd under ~0.1 dB); a beat between two regimes or a subharmonic shows as
    their spread at any rate, where a frame-based envelope aliases the waveform's own ripple
    (the handoff's 2 ms frames read 0.4-0.7 dB on exactly periodic tones and up to 1.7 dB on a
    steady bright note: docs/fable/TRUMPET_SOFT_LIP_FABLE.md, section 1)."""
    from scipy import signal

    sos = signal.butter(4, min(1.6 * f0, 0.45 * fs), fs=fs, output="sos")
    y = signal.sosfiltfilt(sos, cup - cup.mean())
    k = np.flatnonzero((y[:-1] < 0) & (y[1:] >= 0))
    if k.size < 8:
        return np.zeros(0), np.zeros(0)
    c2 = np.concatenate([[0.0], np.cumsum(x * x)])
    ms = (c2[k[1:]] - c2[k[:-1]]) / np.maximum(np.diff(k), 1)
    return 10 * np.log10(np.maximum(ms, 1e-30)), np.diff(k) / fs


FLUTTER_HZ = 4.0  # slower level changes are the player's breath (its wander, a swell), not flutter


def steadiness(cup: np.ndarray, x: np.ndarray, fs: float, f0: float) -> dict:
    """The spread of a stretch's cycles: level sd and peak to peak (dB) of what changes faster
    than ``FLUTTER_HZ`` (the cycles' levels high-passed at their own rate; a stretch too short
    for that: less its cubic trend), the period's sd (cents), and the alternate cycles'
    difference (dB: a subharmonic, period doubling)."""
    from scipy import signal

    lv, per = cycle_levels(cup, x, fs, f0)
    if lv.size < 8:
        return {"cyc_sd_db": float("nan"), "cyc_pp_db": float("nan"), "per_sd_c": float("nan"),
                "alt_db": float("nan")}  # fmt: skip
    n = lv.size // 2 * 2
    alt = float(abs(np.mean(lv[0:n:2] - lv[1:n:2])))
    rate = 1.0 / float(np.mean(per))
    if lv.size > 3 * rate / FLUTTER_HZ:
        sos = signal.butter(2, FLUTTER_HZ, "highpass", fs=rate, output="sos")
        lv = signal.sosfiltfilt(sos, lv - lv.mean())
        edge = int(0.5 * rate / FLUTTER_HZ)
        lv = lv[edge:-edge]
    else:  # a short stretch (a note's middle in a line): its trend as a cubic
        k = np.linspace(-1.0, 1.0, lv.size)
        lv = lv - np.polyval(np.polyfit(k, lv, 3), k)
    return {
        "cyc_sd_db": round(float(np.std(lv)), 3),
        "cyc_pp_db": round(float(np.ptp(lv)), 2),
        "per_sd_c": round(float(np.std(per) / np.mean(per) * 1200 / math.log(2)), 2),
        "alt_db": round(alt, 3),
    }


def measure(out: dict, midi: int, t0: float, t1: float | None = None, bands: bool = True) -> dict:
    """A held stretch of a run's outputs: whether it sounds, its pitch (the strongest line, re
    the note), the lips' closed share and largest aperture, the levels, the radiated sound's
    steadiness and (``bands``) its tone."""
    from . import reference as ref
    from .brass import FS_SIM

    a = int(t0 * FS_SIM)
    b = None if t1 is None else int(t1 * FS_SIM)
    cup, rad, h = out["mouthpiece"][a:b], out["radiated"][a:b], out["h"][a:b]
    ac = cup - cup.mean()
    rms = float(np.sqrt(np.mean(ac**2)))
    if not (np.all(np.isfinite(cup)) and rms > 50.0):
        return {"speaks": False, "cup_rms_pa": rms if np.isfinite(rms) else float("nan")}
    f = line_hz(cup, FS_SIM)
    res = {
        "speaks": True,
        "cents": round(cents(f, midi), 1),
        "closed": round(float(np.mean(h <= 0)), 4),
        "a_max_mm": round(float(h.max() * 1e3), 3),
        "a_mean_mm": round(float(h.mean() * 1e3), 3),
        "cup_db": round(20 * math.log10(rms / 20e-6), 1),
        "rad_db": round(20 * math.log10(max(float(np.std(rad)), 1e-12) / 20e-6), 1),
        "mod_db": round(envelope_mod_db(rad, FS_SIM), 2),
        "swing_mm": round(float(np.max(out["swing"][a:b]) * 1e3), 2),
        **steadiness(cup, rad, FS_SIM, f),
    }
    if bands:
        t = ref.tone(rad, FS_SIM, f)
        res["bands_db"] = [round(float(v), 1) for v in t.bands_db]
        res["rad_h_db"] = [round(float(v), 1) for v in t.harmonics_db[:10]]
        res["cup_h_db"] = [round(float(v), 1) for v in ref.tone(cup, FS_SIM, f).harmonics_db[:8]]
    return res


def held(
    lip: lips.Lip, midi: int, ratio: float, over: float, seconds: float = 1.0, nl: float = 0.0,
    rad: radiation.Radiation | None = lab.RAD, keep: bool = False, bands: bool = True,
    geo: tr.Geometry | None = None,
) -> dict:  # fmt: skip
    """One note tongued and held at ``over`` x 7 Pa/Hz x f, the lips' (opening's) resonance
    ``ratio`` x the note, measured over its last 60 %."""
    from . import brass

    geo = geo or GEO
    valves, _ = lab.note(geo, midi)
    chart = brass.Chart(lab.n_valves(geo), lambda _m: (valves, ratio * hz(midi)), "soft lip")
    ev = [brass.Event(0.01, midi, True, 0.5), brass.Event(seconds + 1.0, midi, False)]
    ctl = brass.perform(chart, ev, seconds, ideal=True)
    ctl.mouth_pa = ctl.mouth_pa / max(float(ctl.mouth_pa.max()), 1e-9) * over * 7.0 * hz(midi)
    horn, net = lab.net_for(geo)
    out = lips.simulate(horn, ctl, lip, net, nl=nl, radiation=rad)
    res = measure(out, midi, 0.4 * seconds, bands=bands)
    if keep:
        res["out"] = out
    return res


def swell(
    lip: lips.Lip, midi: int, ratio: float, overs: tuple[float, ...], hold_s: float = 0.5,
    ramp_s: float = 0.3, nl: float = 0.0, rad: radiation.Radiation | None = lab.RAD,
    geo: tr.Geometry | None = None,
) -> list[dict]:  # fmt: skip
    """One breath, stepped through ``overs`` (x 7 Pa/Hz x f; each held ``hold_s`` after a ramp
    of ``ramp_s``) with the lips untouched: the note's pitch, closure and steadiness per level,
    as a player's crescendo or diminuendo without an embouchure change."""
    from . import brass
    from .brass import FS_SIM

    geo = geo or GEO
    valves, _ = lab.note(geo, midi)
    seconds = 0.05 + len(overs) * (hold_s + ramp_s)
    chart = brass.Chart(lab.n_valves(geo), lambda _m: (valves, ratio * hz(midi)), "soft lip")
    ev = [brass.Event(0.01, midi, True, 0.5), brass.Event(seconds + 1.0, midi, False)]
    ctl = brass.perform(chart, ev, seconds, ideal=True)
    n = ctl.mouth_pa.size
    t = np.arange(n) / FS_SIM
    env = ctl.mouth_pa / max(float(ctl.mouth_pa.max()), 1e-9)
    knots_t, knots_v = [0.0], [overs[0]]
    for k, o in enumerate(overs):
        start = 0.05 + k * (hold_s + ramp_s)
        knots_t += [start + ramp_s, start + ramp_s + hold_s]
        knots_v += [o, o]
    ctl.mouth_pa = env * np.interp(t, knots_t, knots_v) * 7.0 * hz(midi)
    horn, net = lab.net_for(geo)
    out = lips.simulate(horn, ctl, lip, net, nl=nl, radiation=rad)
    rows = []
    for k, o in enumerate(overs):
        start = 0.05 + k * (hold_s + ramp_s) + ramp_s
        r = measure(out, midi, start + 0.25 * hold_s, start + hold_s, bands=nl != 0.0)
        rows.append({"over": o, **r})
    return rows


# --- the door lip's tension per note ------------------------------------------------------

RYS = tuple(round(1.0 + 0.025 * k, 3) for k in range(15))  # the opening's resonance / the note
TABLE_OVERS = (1.4, 2.5, 3.2)  # soft, mf and f, x 7 Pa/Hz x f
STEADY_SD_DB = 0.25  # a steady note's cycles (the door's held notes: 0.02-0.1 dB)
STEADY_ALT_DB = 0.3  # alternate cycles alike (no subharmonic)


def steady(r: dict, tune_c: float = 60.0) -> bool:
    return bool(
        r.get("speaks")
        and abs(r["cents"]) <= tune_c
        and r["cyc_sd_db"] <= STEADY_SD_DB
        and r["alt_db"] <= STEADY_ALT_DB
    )


def _table_cell(args):
    # each breath tongued from silence at its full pressure (the hardest start: a firm tension
    # that holds through a swell can still start on the regime above the note)
    m, ry = args
    return m, ry, [held(DOOR, m, ry, o, seconds=1.0, bands=False) for o in TABLE_OVERS]


def table_key() -> str:
    here = Path(__file__).resolve().parent
    src = (here / "lips.py").read_bytes()
    tag = {"lip": asdict(DOOR), "geo": asdict(GEO), "rad": asdict(lab.RAD), "rys": RYS,
           "overs": TABLE_OVERS, "cells": "tongued"}  # fmt: skip
    return hashlib.sha256(src + json.dumps(tag, sort_keys=True).encode()).hexdigest()[:12]


def table(workers: int = 6, verbose: bool = True) -> dict[int, dict]:
    """Per concert note the door lip's tension (``ratio``: the opening's resonance over the
    note; the swing's follows by ``swing_ratio``): the ratio at which the note is steady at the
    soft and the mf breath and closest to pitch at mf, its neighbours on the grid steady too
    (``secure``). One tension for every dynamic. Cached."""
    from concurrent.futures import ProcessPoolExecutor

    path = CACHE / f"trumpet_door_{table_key()}.json"
    if path.exists():
        return {int(k): v for k, v in json.loads(path.read_text(encoding="utf-8")).items()}
    jobs = [(m, ry) for m in tr.NOTES for ry in RYS]
    with ProcessPoolExecutor(workers) as ex:
        rows = list(ex.map(_table_cell, jobs, chunksize=4))
    out = {}
    for m in tr.NOTES:
        cells = [(ry, r) for mm, ry, r in rows if mm == m]
        ok = [all(steady(x) for x in r) for _ry, r in cells]
        best = None
        for k, (ry, r) in enumerate(cells):
            if not ok[k]:
                continue
            secure = 0 < k < len(cells) - 1 and ok[k - 1] and ok[k + 1]
            cost = abs(r[1]["cents"]) + 0.5 * abs(r[0]["cents"]) + (0.0 if secure else 30.0)
            if best is None or cost < best[0]:
                best = (cost, ry, r, secure)
        if best is None:
            out[m] = {"ratio": None}
        else:
            _c, ry, r, secure = best
            out[m] = {"ratio": ry, "cents": r[1]["cents"], "cents_soft": r[0]["cents"],
                      "secure": secure}  # fmt: skip
        if verbose:
            print(f"  written {tr.name_of(m + 2):4s}: {out[m]}", flush=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=1), encoding="utf-8")
    return out


def chart(tab: dict[int, dict], geo: tr.Geometry | None = None):
    """``brass.Chart`` for ``trumpet_player.controls``: each note's valves and the lips'
    (opening's) resonance."""
    from . import brass

    def note(m: int):
        row = tab.get(m)
        got = lab.note(geo or GEO, m)
        if got is None or row is None or row["ratio"] is None:
            return None
        return got[0], row["ratio"] * hz(m)

    return brass.Chart(lab.n_valves(geo or GEO), note, "trumpet valves, door lip")
