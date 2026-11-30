"""A Bb contrabass tuba played by its valves (sketched 2026-11-29; docs/WOODWIND_PLAN.md, "The
tuba").

The physics and the player are ``brass.py``'s, unchanged (its constants set per call by
``engine``, so the trumpet's cached fits stay valid). The instrument:

- **The bore, mouthpiece to bell, is fitted to a measured tuba.** No measured tuba bore is
  public (OpenWInD has a trumpet and a trombone; the Edinburgh brass theses and the tuba-family
  papers show plots at most; Myers' measured tuba bores are in a print-only book). What is
  measured and public is the input impedance of a Besson BE994 Bb contrabass tuba with a
  Perantucci PT-50 mouthpiece, valves up (Mattéoli et al. 2022, Fig. 3a; digitized from its
  vector path: data/datasheets/matteoli_2022_be994_impedance.csv). So the bore is built from the
  dimensions its maker and the mouthpiece's publish, and the few lengths and shapes nobody
  publishes are fitted so the grid's own input impedance has the measured resonances
  (``fit_bore``): bore reconstruction from the impedance, with a small parametric family.
  - published: the PT-50's 33 mm cup and 8.3 mm throat; the BE994's 18.54 mm (.730") bore and
    483 mm (19") bell (``SOURCES``);
  - provisional, fixed: the cup's depth and funnel shape, the backbore;
  - fitted (``fit_bore``): the leadpipe's and the valve section's lengths, and the expanding
    branch after the valves, its length and its radius at five knots (a monotone cubic in log
    radius from the valve bore to the bell's rim), to all 12 measured resonances (the pedal's
    at 33.0 Hz included) **and** to a playable tuba's valves: valves 1 and 4 lowering
    resonances 2-6 alike (an assumption, model knowledge: the open impedance alone can't tell a
    bore whose valves work from one whose don't). Three fits, docs "The tuba": the open
    resonances alone (11.3 c rms, but valve 1 lowered resonance 2 by 120 c and 3 by 76, where
    the 4th by 200); with the valves (7.0 c, valves even to 7 c, but a long narrow front put the
    pedal resonance 595 c low); with the pedal too (12.3 c on 12 resonances, the valves' spread
    14.6 c: kept). A cone-then-Bessel-flare family couldn't fit at all (57 c rms).
- **Four plain valves.** The BE994 is a compensating 3 + 1 tuba; the first build has four
  independent valves (the user's call, 2026-11-29): 1 a whole tone, 2 a semitone, 3 a minor
  third, 4 a fourth, each loop tuned on the input impedance (``tune``) as the trumpet's. The low
  combinations are then sharp, as on a real non-compensating tuba. Positions and windways are
  provisional.
- **The lips** are Mattéoli et al.'s (the values LAUM uses for every tuba in the paper above:
  w 12 mm, Q 7, mu 9.09 kg/m^2, H = k / f_l with k 0.074 m Hz; the rest opening uncapped, as
  theirs, which extrapolates Elliott & Bowsher's 100-450 Hz below 100 Hz). Unfitted: no
  measured tuba blowing thresholds were found.
- **The breath** follows the model's own thresholds (``fit_breath``): a note's threshold is
  ~K f, K measured on the open notes, and the breath is 1.25-3x K f over velocity, as the
  trumpet's (whose K was Fletcher & Tarnopolsky's measured one).
- **The chart**: the standard 4-valve fingerings (the 4th valve for 5 and 6 semitones down),
  Eb1-D4 (concert = written: a tuba doesn't transpose); the lips' tension per note at the
  middle of its slot (``find_slots``); one played-pitch value, the main tuning slide.
"""

from __future__ import annotations

import contextlib
import functools
import json
import math
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from . import brass
from .brass import FS_SIM, Event, Horn, Profile, Valve, hz, pitch_hz
from .chalumeau import source_key

REPO = Path(__file__).resolve().parents[2]
CACHE = REPO / "cache" / "woodwind"
MEASURED_Z = REPO / "data" / "datasheets" / "matteoli_2022_be994_impedance.csv"
SOURCES = {
    "impedance": (
        "web: https://arxiv.org/pdf/2207.05395v3 (Mattéoli et al. 2022, Fig. 3a; "
        "data/datasheets/matteoli_2022_be994.provenance.yaml)"
    ),
    "bore_bell": (
        'web: https://besson.com/en/instruments/tubas/sovereign-be994 (BE994: bore .730" / '
        "18.54 mm, 4 compensating valves 3 + 1); bell 19\" / 483 mm (Besson's Chinese page, "
        "web: https://www.besson.com/zh-hans/?p=632; John Packer's listing, 483 mm)"
    ),
    "mouthpiece": (
        "web: https://www.thomann.de/ie/perantucci_pt50_tubamundstueck.htm (PT-50: cup 33 mm, "
        "throat 8.3 mm, 'very deep, funnel-shaped'); the 13.5 mm 'Schaft' of "
        "web: https://www.kirstein.de/en/Wind-Instruments/Accessories/Mouthpieces/Mouthpieces-"
        "Brass/Perantucci-PT-50-Tuba-Mouthpiece-Silver-Plated.html read as the backbore's exit"
    ),
}

# --- the bore -------------------------------------------------------------------------------

CUP_R_M = 33e-3 / 2  # published (PT-50)
THROAT_R_M = 8.3e-3 / 2  # published (PT-50)
SHANK_R_M = 13.5e-3 / 2  # published as the "Schaft" (read as the backbore's exit: provisional)
BORE_R_M = 18.54e-3 / 2  # published (BE994)
BELL_R_M = 483e-3 / 2  # published (BE994)
# Provisional, model knowledge (a deep funnel cup; a tuba mouthpiece is ~90 mm long):
CUP_DEPTH_M = 0.032
THROAT_LEN_M = 0.006
MOUTHPIECE_M = 0.090
# The expanding branch's knots (fractions of its length): its radius is a monotone cubic
# (PCHIP) in log radius through the valve bore, the five fitted radii, and the bell's rim.
KNOT_Y = (0.3, 0.55, 0.75, 0.88, 0.95)
BRANCH_SAMPLES = 121


@dataclass(frozen=True)
class Branch:
    """The bore's unpublished part (``fit_bore`` fits all of it): the leadpipe's length (a
    cone from the backbore's exit to the valve bore), the valve section's (a cylinder at the
    valve bore, the main tuning slide its first tubing, the four valves in it), and the
    expanding branch after it, its length and its radius at KNOT_Y. The defaults: the first
    fit's (the open impedance alone: 11.3 c rms, but valves that detune the low resonances
    unevenly), with a tuba's leadpipe ~0.8-1 m and valve section ~0.6-0.8 m (model
    knowledge)."""

    length_m: float = 3.96
    knots_r_m: tuple[float, ...] = (0.0218, 0.0351, 0.0763, 0.0967, 0.1365)
    leadpipe_m: float = 0.85
    valve_section_m: float = 0.70

    @property
    def valve_section_at_m(self) -> float:
        return MOUTHPIECE_M + self.leadpipe_m


def branch_radius(b: Branch, y: np.ndarray) -> np.ndarray:
    """The branch's radius at fractions y of its length."""
    from scipy.interpolate import PchipInterpolator

    ky = np.array([0.0, *KNOT_Y, 1.0])
    kr = np.log([BORE_R_M, *b.knots_r_m, BELL_R_M])
    return np.exp(PchipInterpolator(ky, kr)(y))


def main_profile(b: Branch, slide_m: float = 0.0) -> Profile:
    """The main bore from the cup's rim (x = 0) to the bell's, ``slide_m`` the main tuning
    slide pulled out (adds 2 slide_m of cylinder at the valve section's start)."""
    xs = [0.0, 0.001, CUP_DEPTH_M, CUP_DEPTH_M + THROAT_LEN_M, MOUTHPIECE_M]
    rs = [CUP_R_M, CUP_R_M, THROAT_R_M, THROAT_R_M, SHANK_R_M]
    x = b.valve_section_at_m
    xs.append(x)
    rs.append(BORE_R_M)
    x += b.valve_section_m + 2 * slide_m
    y = np.linspace(0.0, 1.0, BRANCH_SAMPLES)
    xs += [x + float(v) * b.length_m for v in y]
    rs += [float(r) for r in branch_radius(b, y)]
    return Profile(tuple(xs), tuple(rs))


def measured_resonances(fmin: float = 45.0) -> np.ndarray:
    """The BE994's resonances above ``fmin`` (the floor below ~50 Hz is noisy): local maxima
    of |Z| over 4e6 refined by a parabola in log |Z| through their top three points."""
    d = np.loadtxt(MEASURED_Z, delimiter=",", skiprows=1)
    f, z = d[:, 0], d[:, 1]
    lz = np.log(z)
    out = []
    for k in range(3, f.size - 3):
        if f[k] < fmin or z[k] < 4e6 or lz[k] < lz[k - 3 : k + 4].max():
            continue
        a, b, c = lz[k - 1], lz[k], lz[k + 1]
        den = a - 2 * b + c
        off = 0.5 * (a - c) / den if den != 0 else 0.0
        out.append(float(np.interp(k + off, np.arange(f.size), f)))
    return np.array(out)


def model_resonances(b: Branch, fmax: float = 400.0, df: float = 1.0) -> np.ndarray:
    """The open horn's input-impedance peaks on the simulation's own grid (the pedal first)."""
    from . import impedance

    horn = Horn(main_profile(b))
    f = np.arange(20.0, fmax, df)
    return impedance.resonances_hz(f, impedance.input_impedance(horn, np.zeros(0), f))


def measured_pedal_hz() -> float:
    """The BE994's first resonance: the curve's maximum in 31-38 Hz (above the noisy floor,
    which ends near 31 Hz; the antiresonance follows at ~41 Hz), refined by a parabola in
    log |Z|. Left out of the first two fits; ~33 Hz."""
    d = np.loadtxt(MEASURED_Z, delimiter=",", skiprows=1)
    f, z = d[:, 0], d[:, 1]
    w = np.flatnonzero((f > 31.0) & (f < 38.0))
    k = int(w[np.argmax(z[w])])
    a, b, c = np.log(z[k - 1 : k + 2])
    den = a - 2 * b + c
    off = 0.5 * (a - c) / den if den != 0 else 0.0
    return float(np.interp(k + off, np.arange(f.size), f))


def resonance_cents(b: Branch) -> np.ndarray:
    """Each measured resonance, the pedal first, against the model's: cents, model re
    measured."""
    meas = np.r_[measured_pedal_hz(), measured_resonances()]
    mod = model_resonances(b, fmax=meas[-1] * 1.12)
    n = min(meas.size, mod.size)
    out = np.full(meas.size, np.nan)
    out[:n] = 1200 * np.log2(mod[:n] / meas[:n])
    return out


def horn_of(b: Branch, loops_m: tuple[float, ...], slide_m: float = 0.0) -> Horn:
    """The whole horn: the main bore and the four valves in the valve section."""
    at = b.valve_section_at_m + 2 * slide_m
    valves = tuple(
        Valve(
            f"valve {k + 1}",
            at + a,
            at + c,
            Profile((0.0, loops_m[k]), (BORE_R_M, BORE_R_M)),
            BORE_R_M,
        )
        for k, (a, c) in enumerate(VALVE_OFFSETS_M)
    )
    return Horn(main_profile(b, slide_m), valves)


SPREAD_VALVES = (0, 3)  # valves 1 and 4: the bore fit's playability term
SPREAD_RESONANCES = slice(1, 6)  # resonances 2-6 (Bb1-F3 open)


def valve_shifts(b: Branch, loops_m: tuple[float, ...] | None = None) -> np.ndarray:
    """Each SPREAD_VALVES valve's shift of resonances 2-6 (cents, rows per valve), with the
    loops at ``loops_m`` (default ``loop_guess``)."""
    from . import impedance

    horn = horn_of(b, loops_m or loop_guess())
    f = np.arange(15.0, 260.0, 1.0)
    with engine():
        r0 = impedance.resonances_hz(f, impedance.input_impedance(horn, np.zeros(N_VALVES), f))
        rows = []
        for k in SPREAD_VALVES:
            v = np.zeros(N_VALVES)
            v[k] = 1.0
            r1 = impedance.resonances_hz(f, impedance.input_impedance(horn, v, f))
            n = min(r0.size, r1.size, SPREAD_RESONANCES.stop)
            sh = np.full(SPREAD_RESONANCES.stop, np.nan)
            sh[:n] = 1200 * np.log2(r1[:n] / r0[:n])
            rows.append(sh[SPREAD_RESONANCES])
    return np.array(rows)


def valve_spread_cents(b: Branch) -> float:
    """rms over SPREAD_VALVES of each valve's shifts' standard deviation over resonances 2-6:
    0 when a loop lowers every low resonance alike, as it does on a playable tuba."""
    sh = valve_shifts(b)
    return float(np.sqrt(np.mean(np.nan_to_num(np.std(sh, axis=1), nan=300.0) ** 2)))


# The evolution's search box: the branch's length, each knot's radius, the leadpipe's and
# the valve section's lengths (m; the valve section holds the four valves: VALVE_OFFSETS_M).
# The Nelder-Mead polish after it is unbounded and left the box on the fitted bore (a 0.36 m
# leadpipe, a 0.53 m valve section, a 4.66 m branch): the box's lengths were guesses (model
# knowledge), the polish's result is the measured resonances' and the valves' (docs).
BORE_BOUNDS = (
    (2.6, 4.6),
    (0.0095, 0.025),
    (0.012, 0.045),
    (0.015, 0.08),
    (0.02, 0.13),
    (0.03, 0.20),
    (0.5, 1.3),
    (0.6, 1.6),
)


def _branch(x) -> Branch:
    return Branch(float(x[0]), tuple(float(v) for v in x[1:6]), float(x[6]), float(x[7]))


def _bore_err(x) -> float:
    """The open horn's rms cents over the measured resonances, combined (root sum of squares)
    with the valves' spread (``valve_spread_cents``); a knot below its neighbour costs 1000."""
    r = np.asarray(x[1:6])
    if np.any(np.diff(np.r_[BORE_R_M, r, BELL_R_M]) <= 0):
        return 1e3
    b = _branch(x)
    c = resonance_cents(b)
    e_open = float(np.mean(np.nan_to_num(c, nan=300.0) ** 2))
    return float(np.sqrt(e_open + valve_spread_cents(b) ** 2))


def _bore_key() -> str:
    """The bore fit's cache key: the bore's own code and constants, the engine it is measured
    on and the measured curve (not the rest of this module, so later edits keep the fit)."""
    import hashlib
    import inspect

    h = hashlib.sha256()
    for fn in (branch_radius, main_profile, measured_resonances, measured_pedal_hz,
               model_resonances,
               resonance_cents, horn_of, valve_shifts, valve_spread_cents, loop_guess,
               _branch, _bore_err, fit_bore):  # fmt: skip
        h.update(inspect.getsource(fn).encode())
    h.update(repr((CUP_R_M, THROAT_R_M, SHANK_R_M, BORE_R_M, BELL_R_M, CUP_DEPTH_M,
                   THROAT_LEN_M, MOUTHPIECE_M, KNOT_Y, BRANCH_SAMPLES, BORE_BOUNDS,
                   SPREAD_VALVES, SPREAD_RESONANCES, VALVE_OFFSETS_M, INTERVALS, WINDWAY_M,
                   NOMINAL_LENGTH_M, TUBA_ENGINE, Branch())).encode())  # fmt: skip
    h.update(MEASURED_Z.read_bytes())
    return h.hexdigest()[:12] + "_" + source_key("air.py", "brass.py", "impedance.py")


def _code_key() -> str:
    """This module's code without its comments and docstrings (its syntax tree), so a fix to
    the prose doesn't throw away ~25 min of fits."""
    import ast
    import hashlib

    tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if (
            isinstance(node, ast.Module | ast.ClassDef | ast.FunctionDef)
            and body
            and isinstance(body[0], ast.Expr)
            and isinstance(body[0].value, ast.Constant)
            and isinstance(body[0].value.value, str)
        ):
            node.body = body[1:] or [ast.Pass()]
    return hashlib.sha256(ast.dump(tree).encode()).hexdigest()[:12]


def _cache(name: str) -> Path:
    """Everything after the bore is keyed on this module's code and the engine as a whole."""
    if name == "bore":
        return CACHE / f"tuba_bore_{_bore_key()}.json"
    key = _code_key() + "_" + source_key("air.py", "brass.py", "impedance.py")
    return CACHE / f"tuba_{name}_{key}.json"


def fit_bore(workers: int = 7, verbose: bool = True) -> Branch:
    """The unpublished bore (``Branch``) fitted so the open horn's input-impedance peaks on
    the grid fall on the BE994's measured ones, while valves 1 and 4 lower its resonances 2-6
    alike (``_bore_err``; the open impedance alone can't tell a bore whose valves work from one
    whose don't, docs "The tuba"): differential evolution in BORE_BOUNDS (seeded), then
    Nelder-Mead from its best. Cached by ``_bore_key``."""
    from concurrent.futures import ProcessPoolExecutor

    from scipy.optimize import differential_evolution, minimize

    path = _cache("bore")
    if path.exists():
        d = json.loads(path.read_text())["branch"]
        return Branch(d["length_m"], tuple(d["knots_r_m"]), d["leadpipe_m"], d["valve_section_m"])
    b0 = Branch()
    x0 = np.array([b0.length_m, *b0.knots_r_m, b0.leadpipe_m, b0.valve_section_m])
    with ProcessPoolExecutor(workers) as ex:
        res = differential_evolution(
            _bore_err, BORE_BOUNDS, x0=x0, popsize=10, maxiter=50, tol=1e-4, seed=20261129,
            polish=False, updating="deferred", workers=ex.map, disp=verbose,
        )  # fmt: skip
    if verbose:
        print(f"  evolution: {res.fun:.2f} c rms after {res.nfev} evaluations", flush=True)
    res2 = minimize(_bore_err, res.x, method="Nelder-Mead",
                    options={"xatol": 1e-5, "fatol": 0.01, "maxfev": 300})  # fmt: skip
    x = res2.x if res2.fun < res.fun else res.x
    b = _branch(x)
    c = resonance_cents(b)
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "branch": {"length_m": b.length_m, "knots_r_m": list(b.knots_r_m),
                   "leadpipe_m": b.leadpipe_m, "valve_section_m": b.valve_section_m},
        "rms_cents": float(np.sqrt(np.mean(c**2))),
        "valve_spread_cents": valve_spread_cents(b),
        "valve_shifts_cents": np.round(valve_shifts(b), 1).tolist(),
        "cents": [round(float(v), 2) for v in c],
        "measured_hz": [round(float(v), 2) for v in np.r_[measured_pedal_hz(),
                                                         measured_resonances()]],
        "model_hz": [round(float(v), 2) for v in model_resonances(b)[:13]],
        "length_m": main_profile(b).length_m,
        "evaluations": int(res.nfev + res2.nfev),
    }, indent=1))  # fmt: skip
    return b


# --- the valves ------------------------------------------------------------------------------

# Provisional, model knowledge: four pistons in the valve section after the main tuning slide,
# each a 50 mm windway straight through, its loop a cylinder at the valve bore.
VALVE_OFFSETS_M = ((0.10, 0.15), (0.20, 0.25), (0.30, 0.35), (0.45, 0.50))
INTERVALS = (2, 1, 3, 5)  # semitones each valve alone lowers a resonance (tune's target)
WINDWAY_M = 0.05
N_VALVES = 4
NOMINAL_LENGTH_M = 5.5  # 18 ft: only the loops' first guess


def loop_guess() -> tuple[float, ...]:
    return tuple(NOMINAL_LENGTH_M * (2 ** (s / 12) - 1) + WINDWAY_M for s in INTERVALS)


# --- the engine's constants for a tuba ---------------------------------------------------------

# Provisional, model knowledge: a tuba piston's ports are cut at the valve bore, and it travels
# about 3 port radii as a trumpet's does (18 mm at 5.8 mm); heavier and longer, it presses a
# little slower.
TUBA_ENGINE = {
    "LIP_H_MAX_M": 1.0,  # uncapped: Mattéoli et al.'s H = k / f_l at the tuba's low f_l
    "VALVE_STROKE_M": 3.1 * BORE_R_M,
    "VALVE_PRESS_S": 0.016,
    "VALVE_RELEASE_S": 0.024,
}


@contextlib.contextmanager
def engine(**extra):
    """``brass``'s module constants set for the tuba during the block (and restored), so
    ``brass.py`` stays the trumpet's byte for byte. ``extra``: more constants (experiments)."""
    saved = {}
    try:
        for k, v in (TUBA_ENGINE | extra).items():
            saved[k] = getattr(brass, k)
            setattr(brass, k, v if callable(saved[k]) else type(saved[k])(v))
        yield
    finally:
        for k, v in saved.items():
            setattr(brass, k, v)


# --- the chart -------------------------------------------------------------------------------

NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
# 0..7 semitones down: the 4-valve chart (the 4th valve in place of 1+3 and 1+2+3).
_COMBOS = ((), (2,), (1,), (1, 2), (2, 3), (4,), (2, 4), (1, 4))


def midi_of(name: str) -> int:
    return 12 * (int(name[-1]) + 1) + NAMES.index(name[:-1])


def name_of(midi: int) -> str:
    return f"{NAMES[midi % 12]}{midi // 12 - 1}"


def _chart() -> dict[int, tuple[tuple[int, ...], int]]:
    """MIDI -> (valves, partial): each partial's open note and the semitones down from it the
    valves reach (down to the partial below's reach). The 7th partial is avoided."""
    open_notes = {2: "A#1", 3: "F2", 4: "A#2", 5: "D3", 6: "F3", 8: "A#3", 9: "C4", 10: "D4"}
    down = {2: 7, 3: 6, 4: 4, 5: 3, 6: 2, 8: 4, 9: 1, 10: 1}  # Eb1..Bb1, B1..F2, ...
    out: dict[int, tuple[tuple[int, ...], int]] = {}
    for n, top in open_notes.items():
        t = midi_of(top)
        for s in range(down[n] + 1):
            out.setdefault(t - s, (_COMBOS[s], n))
    return out


CHART = _chart()
NOTES = tuple(sorted(CHART))
LOWEST, HIGHEST = NOTES[0], NOTES[-1]


# --- the instrument ---------------------------------------------------------------------------

TUNE_RATIO = 0.85  # the lips' ratio before the slots are known (the trumpet's)
SLOT_RATIOS = tuple(round(0.70 + 0.02 * k, 2) for k in range(21))  # 0.70 .. 1.10
OPEN_NOTES = ("A#1", "F2", "A#2", "D3", "F3", "A#3")  # the player tunes the slide on them
BREATH_NOTES = OPEN_NOTES  # the thresholds the breath law is fitted to


@dataclass(frozen=True)
class Geometry:
    branch: Branch = Branch()
    loops_m: tuple[float, ...] = ()
    lip_ratio: float = TUNE_RATIO
    slots: tuple[tuple[int, float], ...] = ()  # (MIDI, the lips' ratio) per note
    slide_m: float = 0.0
    breath_k_pa_hz: float = 10.0  # the breath law's scale at 100 Hz (``fit_breath``)
    breath_exp: float = 1.0  # and its exponent: threshold ~ K 100 Hz (f / 100 Hz)^exp

    def horn(self) -> Horn:
        return horn_of(self.branch, self.loops_m or loop_guess(), self.slide_m)

    def ratio(self, midi: int) -> float:
        return dict(self.slots).get(midi, self.lip_ratio)

    def constants(self) -> dict:
        """The engine's player for this tuba: its breath law in place of brass's K f."""
        return {"breath_pa": functools.partial(breath_pa, self.breath_k_pa_hz, self.breath_exp)}


def breath_pa(k_pa_hz: float, exponent: float, midi: int, vel: float) -> float:
    """The mouth pressure for a note: brass's 1.25-3x over velocity (BREATH_OVER), over this
    tuba's own threshold law k 100 Hz (f / 100 Hz)^exponent, capped at BREATH_MAX_PA."""
    lo, hi = brass.BREATH_OVER
    over = lo + (hi - lo) * min(max(vel, 0.0), 1.0)
    law = k_pa_hz * 100.0 * (hz(midi) / 100.0) ** exponent
    return min(law * over, brass.BREATH_MAX_PA)


def note(geo: Geometry, midi: int) -> tuple[np.ndarray, float] | None:
    entry = CHART.get(midi)
    if entry is None:
        return None
    valves = np.zeros(N_VALVES)
    for v in entry[0]:
        valves[v - 1] = 1.0
    return valves, geo.ratio(midi) * hz(midi)


def chart(geo: Geometry) -> brass.Chart:
    return brass.Chart(N_VALVES, lambda m: note(geo, m), "tuba valves")


_NETS: dict = {}


def simulate(geo: Geometry, ctl: brass.Controls, **extra) -> dict[str, np.ndarray]:
    horn = geo.horn()
    net = _NETS.get(horn)
    if net is None:
        net = _NETS[horn] = brass.build(horn)
    with engine(**(geo.constants() | extra)):
        return brass.simulate(horn, ctl, net)


def perform(
    geo: Geometry,
    events: list[Event],
    seconds: float,
    seed: int = 1,
    ideal: bool = False,
    start_midi: int | None = None,
    **extra,
) -> brass.Controls:
    with engine(**(geo.constants() | extra)):
        return brass.perform(chart(geo), events, seconds, seed, ideal, start_midi)


BLOW_S = 0.9  # a steady note: tubas speak slower than trumpets (~0.1-0.3 s to build here)
MEASURE_FROM_S = 0.5


def blow(
    geo: Geometry,
    midi: int,
    seconds: float = BLOW_S,
    vel: float = 0.5,
    mouth_pa: float | None = None,
    **extra,
) -> dict:
    """One note blown steadily (tongued at 0.02 s); ``mouth_pa`` overrides the breath."""
    ev = [Event(0.02, midi, True, vel), Event(seconds, midi, False)]
    ctl = perform(geo, ev, seconds + 0.01, ideal=True, **extra)
    if mouth_pa is not None:
        ctl.mouth_pa = ctl.mouth_pa / max(ctl.mouth_pa.max(), 1e-9) * mouth_pa
    return simulate(geo, ctl, **extra)


# A note speaks only if it is periodic (docs "The oboe": the warble the user heard was
# quasi-periodic at the right pitch): the energy off its harmonic series at least this far under
# the energy on it, its pitch within 150 c of the note, and the cup's AC over 50 Pa rms.
PERIODIC_DB = -10.0


def off_harmonic_db(seg: np.ndarray, f0: float) -> float:
    """The energy off the harmonics of f0 (more than 4 Hz or ~1.5 bins away) re on them, below
    12 f0, from a Welch spectrum (oboe.py's measure, on any rate's segment at FS_SIM)."""
    from scipy import signal

    n = min(1 << 15, 1 << int(np.log2(seg.size)))
    f, p = signal.welch(seg - seg.mean(), FS_SIM, nperseg=n)
    harm = np.zeros(f.size, dtype=bool)
    for h in range(1, 13):
        harm |= np.abs(f - h * f0) < max(4.0, 1.5 * FS_SIM / n)
    band = (f > 0.4 * f0) & (f < 12 * f0)
    return float(10 * np.log10(p[band & ~harm].sum() / max(p[band & harm].sum(), 1e-30)))


def sounding(out: dict, midi: int, t0: float = MEASURE_FROM_S, t1: float | None = None) -> float:
    """The played frequency if the note speaks (periodic, within 150 c, the cup's AC over 50 Pa
    rms), else nan."""
    mp = out["mouthpiece"]
    seg = mp[int(t0 * FS_SIM) : (None if t1 is None else int(t1 * FS_SIM))]
    if np.sqrt(np.mean((seg - seg.mean()) ** 2)) < 50.0:
        return float("nan")
    f = pitch_hz(seg, FS_SIM, hz(midi))
    if not np.isfinite(f) or abs(1200 * math.log2(f / hz(midi))) > 150:
        return float("nan")
    if off_harmonic_db(seg, f) > PERIODIC_DB:
        return float("nan")
    return f


def played_hz(geo: Geometry, midi: int, vel: float = 0.5) -> float:
    return sounding(blow(geo, midi, vel=vel), midi)


def pmap(fn, items, workers: int):
    if workers <= 1:
        return [fn(x) for x in items]
    from concurrent.futures import ProcessPoolExecutor

    with ProcessPoolExecutor(workers) as ex:
        return list(ex.map(fn, items))


def input_impedance(geo: Geometry, valves: np.ndarray, freqs_hz: np.ndarray) -> np.ndarray:
    """The horn's input impedance with the pistons at ``valves``, through the tuba's engine
    constants: ``impedance`` reads brass's piston stroke, and the trumpet's (18 mm) is shorter
    than the tuba's port diameter, so a valve up would leave its loop port partly open."""
    from . import impedance

    with engine():
        return impedance.input_impedance(geo.horn(), valves, freqs_hz)


def resonance_hz(geo: Geometry, valves: np.ndarray, near_hz: float) -> float:
    """The input impedance's peak nearest ``near_hz`` (searched over +-15 %)."""
    from . import impedance

    f = np.arange(0.85 * near_hz, 1.15 * near_hz, 0.1)
    r = impedance.resonances_hz(f, input_impedance(geo, valves, f))
    return float(r[np.argmin(np.abs(r - near_hz))])


TUNE_PARTIAL = 4  # the loops are cut so this resonance (Bb2's) drops by INTERVALS


def tune(geo: Geometry, verbose: bool = True) -> Geometry:
    """Each loop's length, the maker's job: the input impedance's 4th resonance with that valve
    alone INTERVALS lower than the open horn's (secant on the length), as the trumpet's. The
    combinations and every played pitch are then predictions. Cached."""
    path = _cache("loops")
    if path.exists():
        return replace(geo, loops_m=tuple(json.loads(path.read_text())["loops_m"]))
    f4 = resonance_hz(geo, np.zeros(N_VALVES), measured_resonances()[TUNE_PARTIAL - 2])
    loops = list(geo.loops_m or loop_guess())
    for k in range(N_VALVES):
        target = f4 * 2 ** (-INTERVALS[k] / 12)
        valves = np.zeros(N_VALVES)
        valves[k] = 1.0

        def err(length: float, k=k, target=target, valves=valves) -> float:
            g = replace(geo, loops_m=tuple(loops[:k] + [length] + loops[k + 1 :]))
            return 1200 * math.log2(resonance_hz(g, valves, target) / target)

        xa, xb = loops[k], loops[k] * 1.05
        fa = err(xa)
        for _ in range(12):
            fb = err(xb)
            if verbose:
                print(f"  valve {k + 1} loop {xb * 1000:.1f} mm: {fb:+.2f} c", flush=True)
            if abs(fb) < 0.2 or fb == fa:
                break
            step = max(-0.3 * xb, min(0.3 * xb, -fb * (xb - xa) / (fb - fa)))
            xa, xb, fa = xb, xb + step, fb
        loops[k] = xb
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"loops_m": loops, "open_resonance_hz": f4}))
    return replace(geo, loops_m=tuple(loops))


def threshold_pa(geo: Geometry, midi: int, steps: int = 9) -> float:
    """The lowest steady mouth pressure at which the note speaks (bisection in log pressure
    between 2 f and 200 f Pa/Hz)."""
    f = hz(midi)
    lo, hi = 2.0 * f, 200.0 * f
    for _ in range(steps):
        mid = math.sqrt(lo * hi)
        if np.isfinite(sounding(blow(geo, midi, mouth_pa=mid), midi)):
            hi = mid
        else:
            lo = mid
    return hi


def _threshold(args) -> float:
    geo, m = args
    return threshold_pa(geo, m)


def fit_breath(geo: Geometry, workers: int = 6, verbose: bool = True) -> Geometry:
    """The breath law: the open notes' thresholds (lips at TUNE_RATIO) fitted as
    K 100 Hz (f / 100 Hz)^a (least squares in log); the player then blows 1.25-3x that over
    velocity, as the trumpet's player blows over Fletcher & Tarnopolsky's measured K f. The
    tuba's thresholds aren't proportional to f (the first build's K: 9.8 Pa/Hz at Bb1, 19.5 at
    Bb3), so a single K left its soft high notes under threshold. Cached with the
    thresholds."""
    path = _cache("breath")
    if path.exists():
        d = json.loads(path.read_text())
        return replace(geo, breath_k_pa_hz=d["k_pa_hz"], breath_exp=d["exponent"])
    ms = [midi_of(n) for n in BREATH_NOTES]
    th = pmap(_threshold, [(geo, m) for m in ms], workers)
    lf = np.log([hz(m) / 100.0 for m in ms])
    a, c = np.polyfit(lf, np.log(th), 1)
    k = float(np.exp(c) / 100.0)
    if verbose:
        print(f"  thresholds {np.round(th)} Pa -> K {k:.2f} Pa/Hz at 100 Hz, f^{a:.2f}", flush=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "k_pa_hz": k, "exponent": float(a),
        "thresholds_pa": dict(zip(BREATH_NOTES, th, strict=True)),
        "law_pa": {n: k * 100 * (hz(m) / 100) ** a for n, m in zip(BREATH_NOTES, ms, strict=True)},
    }, indent=1))  # fmt: skip
    return replace(geo, breath_k_pa_hz=k, breath_exp=float(a))


def _slot_row(args) -> list[float]:
    geo, m = args
    return [sounding(blow(replace(geo, lip_ratio=r, slots=()), m), m) for r in SLOT_RATIOS]


def find_slots(geo: Geometry, workers: int = 6, verbose: bool = True) -> Geometry:
    """The player's lip tension per note: the lips' ratio swept over SLOT_RATIOS at mf, the
    note's slot the longest run of ratios where it speaks (periodic, within 150 c), the target
    the slot's middle (the trumpet's rule). Cached; ``slot_table`` has the sweep."""
    path = _cache("slots")
    if path.exists():
        d = json.loads(path.read_text())
        return replace(geo, slots=tuple((int(k), v) for k, v in d["centre"].items()))
    rows = pmap(_slot_row, [(geo, m) for m in NOTES], workers)
    centre, table = {}, {}
    for m, row in zip(NOTES, rows, strict=True):
        ok = [bool(np.isfinite(f)) for f in row]
        best, run = (0, -1), None
        for k, v in enumerate([*ok, False]):
            if v and run is None:
                run = k
            elif not v and run is not None:
                if k - 1 - run > best[1] - best[0]:
                    best = (run, k - 1)
                run = None
        if best[1] >= 0:
            centre[m] = round(0.5 * (SLOT_RATIOS[best[0]] + SLOT_RATIOS[best[1]]), 3)
        table[m] = [None if not np.isfinite(f) else round(f, 2) for f in row]
        if verbose:
            print(f"  {name_of(m)}: slot {centre.get(m)}", flush=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({"ratios": SLOT_RATIOS, "centre": centre, "played_hz": table}, indent=1)
    )
    return replace(geo, slots=tuple(centre.items()))


def slot_table() -> dict:
    return json.loads(_cache("slots").read_text())


def _played_cents(args) -> float:
    geo, m = args
    f = played_hz(geo, m)
    return 1200 * math.log2(f / hz(m)) if np.isfinite(f) else float("nan")


def tune_slide(geo: Geometry, workers: int = 6, verbose: bool = True) -> Geometry:
    """The main tuning slide, the one value tuned on the played pitch (as a player tunes
    before playing): the open notes' mean in tune, the lips in their slots. Cached."""
    path = _cache("slide")
    if path.exists():
        return replace(geo, slide_m=json.loads(path.read_text())["slide_m"])
    ms = [midi_of(n) for n in OPEN_NOTES]

    def err(s: float) -> float:
        c = pmap(_played_cents, [(replace(geo, slide_m=s), m) for m in ms], workers)
        if verbose:
            print(f"  slide {s * 1000:+.1f} mm: {np.round(c, 1)} c", flush=True)
        return float(np.nanmean(c))

    xa, xb = 0.0, -0.01
    fa = err(xa)
    fb = fa
    for _ in range(8):
        fb = err(xb)
        if abs(fb) < 0.5 or fb == fa:
            break
        step = max(-0.04, min(0.04, -fb * (xb - xa) / (fb - fa)))
        xa, xb, fa = xb, xb + step, fb
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"slide_m": xb, "mean_cents": fb}))
    return replace(geo, slide_m=xb)


def instrument(verbose: bool = True) -> Geometry:
    """The bore fitted, the loops tuned, the breath's scale measured, the slots found, the
    slide tuned (each cached)."""
    geo = Geometry(branch=fit_bore(verbose=verbose))
    geo = tune(geo, verbose=verbose)
    geo = fit_breath(geo, verbose=verbose)
    geo = find_slots(geo, verbose=verbose)
    return tune_slide(geo, verbose=verbose)


def _survey_row(args) -> float:
    geo, m, vel = args
    f = played_hz(geo, m, vel)
    return f


def survey(geo: Geometry, vel: float = 0.5, workers: int = 6) -> dict[str, dict]:
    """Every note blown: its pitch in cents from equal temperament (A4 = 440), and the
    resonance of its own fingering and partial on the impedance (the passive instrument)."""
    fs = pmap(_survey_row, [(geo, m, vel) for m in NOTES], workers)
    out = {}
    for m, f in zip(NOTES, fs, strict=True):
        valves, partial = CHART[m]
        out[name_of(m)] = {
            "valves": list(valves),
            "partial": partial,
            "lips": geo.ratio(m),
            "hz": round(f, 2) if np.isfinite(f) else None,
            "cents": round(1200 * math.log2(f / hz(m)), 1) if np.isfinite(f) else None,
        }
    return out


def passive_cents(geo: Geometry) -> dict[str, float | None]:
    """Each note's own resonance on the input impedance (its fingering's resonances from the
    pedal up, the note's partial by index), in cents from the note: where the passive horn
    puts it before the lips pull."""
    from . import impedance

    f = np.arange(12.0, 420.0, 0.25)
    res: dict[tuple, np.ndarray] = {}
    out: dict[str, float | None] = {}
    for m in NOTES:
        valves_on, partial = CHART[m]
        if valves_on not in res:
            v = np.zeros(N_VALVES)
            for k in valves_on:
                v[k - 1] = 1.0
            res[valves_on] = impedance.resonances_hz(f, input_impedance(geo, v, f))
        r = res[valves_on]
        out[name_of(m)] = (
            round(1200 * math.log2(r[partial - 1] / hz(m)), 1) if r.size >= partial else None
        )
    return out
