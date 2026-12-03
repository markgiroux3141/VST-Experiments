"""A measured violin's body as modes at the bridge (docs/VIOLIN_PLAN.md, "VN2").

The CNSM dataset's bridge admittance (``cnsm``) already holds the bridge: its rocking on the
body makes the measured "bridge hill" at 2-3 kHz. So a fitted body has no separate bridge:
the strings' end is the sum of modes driven directly by their pull,

    Y(s) = sum_i s / (m_i (s^2 + s w_i / Q_i + w_i^2)),

each mode a mass m_i > 0 at the bridge (a driving-point admittance; the measurement is G side
to E side across the bridge's top, which the rocking bridge moves as one).

Up to ``F_SPLIT_HZ`` the modes are the measurement's: poles by vector fitting (Gustavsen &
Semlyen, IEEE Trans. Power Delivery 14, 1999), weighted so every band counts alike, then the
masses by non-negative least squares on the mobility form (modes the fit wants negative,
anti-phase in a transfer measurement, drop out). Above it the modes are too dense to resolve:
statistical, drawn per ``unit`` (Rayleigh spacings, exponential mode shapes, as
``body.unit_modes``) with their mean spacing and Q from the fit's top octave and their mean
mass from the measured mean conductance there (one mode's conductance integrates to
pi / (2 m), so <Re Y> = 1 / (4 m df)), up to ``F_TOP_HZ``; their Q so the model's level
scatters as the measurement's does there (the std of 20 log |Y| over the band: it measures the
modes' overlap, Woodhouse & Langley's statistics; the fit's own Qs up there are too few and
biased to the sharpest).

The measurement says nothing about radiation: the areas are ``body.py``'s provisional ones,
the signature modes' given to the fitted modes nearest them.
"""

from __future__ import annotations

import json
import math
import zlib
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares, nnls

from . import body as bd
from . import cnsm

ROOT = Path(__file__).resolve().parents[2]
BODIES = ROOT / "config" / "violin" / "bodies"
F_FROM_HZ = 180.0  # below: the hammer's noise, no modes (A0 is ~270 Hz)
F_SPLIT_HZ = 6000.0
F_DATA_HZ = 12_000.0  # the hammer's band (cnsm)
F_TOP_HZ = 16_000.0
Q_MIN = 4.0  # below: catch-all modes the fit grows at its band's edge
Q_MIN_HIGH = 10.0  # the same above F_SPLIT_HZ / 2
# the modes above the data, as their compliance (modal analysis' upper residual): one damped
# mode well above the band, below the engine's Nyquist frequency, so it steps like the others
RESIDUAL_HZ = 40_000.0
RESIDUAL_Q = 1.0


def _basis(s: np.ndarray, poles: np.ndarray) -> np.ndarray:
    """Real basis per complex pole pair: 1/(s-p) + 1/(s-p*), j/(s-p) - j/(s-p*)."""
    a = np.empty((s.size, 2 * poles.size), dtype=complex)
    for i, p in enumerate(poles):
        u, v = 1 / (s - p), 1 / (s - np.conj(p))
        a[:, 2 * i] = u + v
        a[:, 2 * i + 1] = 1j * (u - v)
    return a


def vector_fit(
    s: np.ndarray, h: np.ndarray, w: np.ndarray, poles: np.ndarray, iters: int = 8
) -> np.ndarray:
    """The poles (upper half plane) of h over s, from starting ``poles``."""
    for _ in range(iters):
        a = _basis(s, poles)
        n2 = a.shape[1]
        m = np.hstack([a, np.ones((s.size, 1)), s[:, None], -h[:, None] * a]) * w[:, None]
        rhs = h * w
        mr = np.vstack([m.real, m.imag])
        rr = np.concatenate([rhs.real, rhs.imag])
        scale = np.linalg.norm(mr, axis=0)
        scale[scale == 0] = 1
        x = np.linalg.lstsq(mr / scale, rr, rcond=None)[0] / scale
        ct = x[n2 + 2 :]
        ap = np.zeros((n2, n2))
        b = np.zeros(n2)
        for i, p in enumerate(poles):
            ap[2 * i : 2 * i + 2, 2 * i : 2 * i + 2] = [[p.real, p.imag], [-p.imag, p.real]]
            b[2 * i] = 2.0
        z = np.linalg.eigvals(ap - np.outer(b, ct))
        z = np.where(z.real > 0, -np.conj(z), z)  # stable
        z = z[z.imag > 0]
        poles = np.sort_complex(z)
    return poles


def _mobility(s: np.ndarray, f_hz: np.ndarray, q: np.ndarray) -> np.ndarray:
    w = 2 * math.pi * f_hz
    return s[:, None] / (s[:, None] ** 2 + s[:, None] * (w / q)[None, :] + (w * w)[None, :])


def modal_admittance(f_hz: np.ndarray, modes: list[bd.Mode]) -> np.ndarray:
    s = 2j * math.pi * np.asarray(f_hz, dtype=float)
    ff = np.array([m.f_hz for m in modes])
    q = np.array([m.q for m in modes])
    g = np.array([1 / m.mass_kg for m in modes])
    return _mobility(s, ff, q) @ g


def modal_radiativity(
    f_hz: np.ndarray, modes: list[bd.Mode], distance_m: float = 1.0
) -> np.ndarray:
    """The pressure ``distance_m`` away per unit force at the bridge (Pa/N): each mode a
    monopole, p = rho A x'' / (4 pi r) (``body.direct_state_space``'s, in closed form)."""
    w = 2 * math.pi * np.asarray(f_hz, dtype=float)[:, None]
    ff = 2 * math.pi * np.array([m.f_hz for m in modes])[None, :]
    q = np.array([m.q for m in modes])[None, :]
    mass = np.array([m.mass_kg for m in modes])[None, :]
    area = np.array([m.area_m2 for m in modes])[None, :]
    acc = -w * w / (mass * (ff * ff - w * w + 1j * w * ff / q))
    return (bd.RHO_AIR * area / (4 * math.pi * distance_m) * acc).sum(axis=1)


def _smooth_abs(y: np.ndarray, n: int) -> np.ndarray:
    k = np.ones(n) / n
    return np.convolve(np.abs(y), k, mode="same")


def stat_modes(
    unit: int, f_from: float, f_to: float, spacing_hz: float, q: float, mass_kg: float, seed: str
) -> list[bd.Mode]:
    g = np.random.default_rng([unit, zlib.crc32(seed.encode())])
    out = []
    f = f_from
    while True:
        f += spacing_hz * g.rayleigh(math.sqrt(2 / math.pi))
        if f > f_to:
            break
        mass = mass_kg / max(g.chisquare(2) / 2, 0.02)
        out.append(bd.Mode(f"s{len(out)}", f, q * math.exp(0.2 * g.standard_normal()), mass, 0.0))
    return out


def fit(violin: str, phase: int = 1) -> dict:
    """Fit one violin's mean admittance; returns the JSON-able body."""
    f, y, spread = cnsm.mean_admittance(violin, phase)
    band = (f >= F_FROM_HZ) & (f <= F_SPLIT_HZ)
    fb, yb = f[band], y[band]
    s = 2j * math.pi * fb
    w = 1 / np.maximum(_smooth_abs(yb, 65), 1e-6)  # ~100 Hz: every band alike
    start = np.concatenate(
        [np.geomspace(F_FROM_HZ, 1000.0, 16)[:-1], np.arange(1000.0, F_SPLIT_HZ, 45.0)]
    )
    p0 = 2 * math.pi * start * (-0.01 + 1j)
    poles = vector_fit(s, yb, w, p0)
    fp = np.abs(poles) / (2 * math.pi)
    qp = np.abs(poles) / (-2 * poles.real)
    keep = (fp > 0.9 * F_FROM_HZ) & (fp < F_SPLIT_HZ) & (qp > Q_MIN) & (qp < 400)
    fp, qp = fp[keep], qp[keep]
    top = (fp > F_SPLIT_HZ / 2) & (fp < F_SPLIT_HZ)
    spacing = (F_SPLIT_HZ / 2) / max(int(top.sum()), 1)
    hi = (f > F_SPLIT_HZ) & (f < F_DATA_HZ)

    # the tail first from the measured conductance and scatter above F_SPLIT_HZ, then the
    # masses (non-negative), then the modes and the tail's level refined together on the data
    # to F_DATA_HZ (the tail and the fitted modes overlap at the edge: fitted apart, the
    # in-band fit grew a broad catch-all mode there)
    mass_stat = 1 / (4 * spacing * max(float(np.mean(y[hi].real)), 1e-4))
    q_stat = _tail_q(f[hi], y[hi], spacing, mass_stat, violin)
    tail = stat_modes(1, F_SPLIT_HZ, F_TOP_HZ, spacing, q_stat, mass_stat, f"violin body {violin}")
    target = yb - modal_admittance(fb, tail)
    basis = _mobility(s, fp, qp) * w[:, None]
    amat = np.vstack([basis.real, basis.imag])
    rhs = np.concatenate([(target * w).real, (target * w).imag])
    g, _ = nnls(amat, rhs, maxiter=50 * amat.shape[1])
    used = g > 0
    data = band | (hi & (np.arange(f.size) % 4 == 0))
    fq, qq, mq, scale, m_res = _refine(f[data], y[data], tail, fp[used], qp[used], 1 / g[used])
    mass_stat /= scale
    tail = stat_modes(1, F_SPLIT_HZ, F_TOP_HZ, spacing, q_stat, mass_stat, f"violin body {violin}")
    fitted = [
        bd.Mode(f"f{i}", a, b, c, 0.0) for i, (a, b, c) in enumerate(zip(fq, qq, mq, strict=True))
    ] + [bd.Mode("residual", RESIDUAL_HZ, RESIDUAL_Q, m_res, 0.0)]
    modes = [
        {"name": m.name, "f_hz": float(m.f_hz), "q": float(m.q), "mass_kg": float(m.mass_kg)}
        for m in fitted
    ]
    model = modal_admittance(fb, fitted + tail)
    err_db = 20 * np.log10(np.abs(model) / np.abs(yb))
    err_hi_db = 20 * np.log10(np.abs(modal_admittance(f[hi], fitted + tail)) / np.abs(y[hi]))
    return {
        "violin": violin,
        "phase": phase,
        "source": (
            "fitted by varimu/violin/body_fit.py to the CNSM dataset's mean bridge admittance "
            f"(Pauget Ballesteros et al. 2026, doi 10.5281/zenodo.18696785, CC BY 4.0), {violin}, "
            f"phase {phase}, {len(cnsm.measurements(violin, phase))} measurements"
        ),
        "band_hz": [F_FROM_HZ, F_SPLIT_HZ],
        "modes": modes,
        "tail": {
            "from_hz": F_SPLIT_HZ,
            "to_hz": F_TOP_HZ,
            "spacing_hz": spacing,
            "q": q_stat,
            "mass_kg": mass_stat,
            "source": "statistical: spacing from the fit's top octave; Q from the measured "
            f"scatter in dB {F_SPLIT_HZ:.0f}-{F_DATA_HZ:.0f} Hz; mass fitted with the modes on "
            f"the data to {F_DATA_HZ:.0f} Hz",
        },
        "fit": {
            "rms_db": float(np.sqrt(np.mean(err_db**2))),
            "median_abs_db": float(np.median(np.abs(err_db))),
            "above_split_rms_db": float(np.sqrt(np.mean(err_hi_db**2))),
            "above_split_mean_db": float(np.mean(err_hi_db)),
            "measurement_spread": float(np.median(spread[band])),
            "poles": int(keep.sum()),
            "modes": len(modes),
        },
    }


def _refine(
    f: np.ndarray,
    y: np.ndarray,
    tail: list[bd.Mode],
    fp: np.ndarray,
    qp: np.ndarray,
    mp: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, float]:
    """Every mode's (f, Q, m) and the tail's level (a factor on its 1 / m) on log Y's error
    (level and phase), from the linear fit."""
    s = 2j * math.pi * f
    y_tail = modal_admittance(f, tail)
    y_res = _mobility(s, np.array([RESIDUAL_HZ]), np.array([RESIDUAL_Q]))[:, 0]
    n = fp.size
    log_y = np.log(y)

    def unpack(x):
        return (
            np.exp(x[:n]),
            np.exp(x[n : 2 * n]),
            np.exp(x[2 * n : 3 * n]),
            math.exp(x[-2]),
            math.exp(x[-1]),
        )

    def resid(x):
        ff, qq, mm, sc, mr = unpack(x)
        model = _mobility(s, ff, qq) @ (1 / mm) + sc * y_tail + y_res / mr
        d = np.log(model) - log_y
        d = d.real + 1j * np.angle(np.exp(1j * d.imag))
        return np.concatenate([d.real, d.imag])

    m_res0 = 1.0 / (2 * math.pi * RESIDUAL_HZ) ** 2 * 1e6  # a soft start: K ~ 1e6 N/m
    x0 = np.log(np.concatenate([fp, qp, mp, [1.0, m_res0]]))
    q_lo = np.where(fp > F_SPLIT_HZ / 2, Q_MIN_HIGH, Q_MIN)
    lo = np.concatenate(
        [x0[:n] - 0.03, np.log(q_lo), x0[2 * n : 3 * n] - 5, [math.log(0.05), x0[-1] - 12]]
    )
    hi = np.concatenate(
        [
            np.minimum(x0[:n] + 0.03, math.log(F_SPLIT_HZ)),
            np.full(n, math.log(500.0)),
            x0[2 * n : 3 * n] + 5,
            [math.log(20.0), x0[-1] + 12],
        ]
    )
    x0 = np.clip(x0, lo + 1e-9, hi - 1e-9)
    r = least_squares(resid, x0, bounds=(lo, hi), x_scale="jac", max_nfev=60)
    return unpack(r.x)


def _tail_q(f: np.ndarray, y: np.ndarray, spacing: float, mass: float, violin: str) -> float:
    """The statistical tail's Q whose level scatters as the measured one does (the std of 20
    log10 |Y| over the band, a unit's draw averaged over four units)."""
    target = float(np.std(20 * np.log10(np.abs(y))))
    qs = np.geomspace(8.0, 150.0, 15)
    stds = []
    for q in qs:
        v = []
        for unit in range(1, 5):
            tail = stat_modes(
                unit, f[0] - 500, f[-1] + 500, spacing, q, mass, f"violin body {violin}"
            )
            v.append(np.std(20 * np.log10(np.abs(modal_admittance(f, tail)))))
        stds.append(np.mean(v))
    return float(np.interp(target, stds, qs))  # stds grow with q


def save(body: dict) -> Path:
    BODIES.mkdir(parents=True, exist_ok=True)
    p = BODIES / f"{body['violin'].lower()}_p{body['phase']}.json"
    p.write_text(json.dumps(body, indent=1) + "\n", newline="\n")
    return p


def load(violin: str, phase: int = 1) -> dict:
    return json.loads((BODIES / f"{violin.lower()}_p{phase}.json").read_text())


def modes(
    body: dict, spec: bd.BodySpec, unit: int = 1, law: bd.Radiation | None | str = "fitted"
) -> list[bd.Mode]:
    """The fitted modes plus the unit's statistical tail, with ``spec``'s areas
    (provisional) under ``law``: "fitted" the violin's own (``radiation``), None none."""
    t = body["tail"]
    fitted = [
        bd.Mode(m.get("name", f"f{i}"), m["f_hz"], m["q"], m["mass_kg"], 0.0)
        for i, m in enumerate(body["modes"])
    ]
    tail = stat_modes(
        unit,
        t["from_hz"],
        t["to_hz"],
        t["spacing_hz"],
        t["q"],
        t["mass_kg"],
        f"violin body {body['violin']}",
    )
    if law == "fitted":
        law = radiation(body["violin"])
    return bd.with_areas(fitted + tail, spec, unit, law)


RADIATION = ROOT / "config" / "violin" / "radiation"


def radiation_unit(violin: str) -> int:
    """The unit (draw of areas and tail) nearest the violin's recordings, else 1."""
    p = RADIATION / f"{violin.lower()}.json"
    return int(json.loads(p.read_text()).get("unit", 1)) if p.exists() else 1


def radiation(violin: str) -> bd.Radiation | None:
    """The violin's radiation law fitted to its recordings (scripts/violin_radiation_fit.py),
    or None (the provisional areas)."""
    p = RADIATION / f"{violin.lower()}.json"
    if not p.exists():
        return None
    d = json.loads(p.read_text())
    keys = ("air", "plate", "stat", "knee_hz", "slope")
    return bd.Radiation(**{k: d[k] for k in keys}, source=d["source"])
