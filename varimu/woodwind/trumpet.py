"""A Bb trumpet played by its valves (sketched 2026-11-29; docs/WOODWIND_PLAN.md, "The
trumpet").

The physics and the player are ``brass.py``'s. The instrument:

- **The bore, mouthpiece to bell** (``PROFILE``): the pointwise Bb trumpet of OpenWInD, the
  Inria acoustics library (GPL; ``examples/frequential/Geom_trumpet_conical.txt``, release
  0.4.1, 2020-12-10; web: https://gitlab.inria.fr/openwind/openwind). The file doesn't say
  which instrument it is; its irregular radii (the dip after the cylinder, the steps at the
  mouthpiece's shank and the tuning slide) read like a caliper measurement, and it matches
  a Bach Stradivarius' published figures: an 11.64 mm cylinder (Bach's ML bore, 0.459" =
  11.66 mm), a 122 mm bell (Bach's 37 bell, 4.8"), a 3.65 mm throat (Bach's #27 drill,
  3.66 mm), 1.419 m in all. The Iowa recordings are a Bach 180S37. Kept fixed.
- **The valves** (provisional, model knowledge; the profile is the open horn and says
  nothing of them): three pistons in the cylinder after the tuning slide, each a 30 mm
  windway straight through, its loop a cylinder at the bore's radius. Each loop's length
  is the one value tuned per valve, as a maker cuts its slide: the 4th partial (written
  C5) with that valve alone a whole tone (1), a semitone (2), a minor third (3) lower
  (``tune``). The combinations (1+3, 2+3, 1+2+3) are then predictions: on a real trumpet
  they are sharp, which is why it has slide triggers.
- **The chart**: the standard fingerings, each note a valve combination and a partial of
  that tube, and a lip tension: the lips' resonance a ratio of the note's frequency, at the
  middle of the note's slot (``find_slots``).
- **The lips' mass** (``fit_lips``): the one lip value fitted, so the thresholds match
  Fletcher & Tarnopolsky's measured K = 7 Pa/Hz (the rest are Matteoli et al.'s).

Keys are concert pitch (MIDI); the trumpet sounds a tone below written: written C4 (60)
sounds Bb3 (58). Range written F#3-C6 (concert E3-Bb5).
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from . import brass
from .brass import FS_SIM, Event, Horn, Profile, Valve, hz, pitch_hz
from .chalumeau import source_key

CACHE = Path(__file__).resolve().parents[2] / "cache" / "woodwind"
SOURCE = (
    "web: https://gitlab.inria.fr/openwind/openwind (OpenWInD 0.4.1, "
    "examples/frequential/Geom_trumpet_conical.txt)"
)

# OpenWInD's Geom_trumpet_conical.txt, verbatim: (x m from the cup's rim, radius m).
PROFILE = (
    (0.0000000e00, 8.4000000e-03),
    (2.0000000e-03, 8.4000000e-03),
    (6.0000000e-03, 6.6262909e-03),
    (1.0000000e-02, 3.1069360e-03),
    (1.4000000e-02, 1.9895242e-03),
    (1.7734052e-02, 1.8250000e-03),
    (8.3704052e-02, 4.2000000e-03),
    (8.3704052e-02, 4.6400000e-03),
    (1.3870405e-01, 5.0000000e-03),
    (1.9370405e-01, 5.5000000e-03),
    (2.4870405e-01, 5.7000000e-03),
    (3.0370405e-01, 5.8200000e-03),
    (7.9870405e-01, 5.8200000e-03),
    (7.9870405e-01, 5.8250000e-03),
    (8.1870405e-01, 6.1250000e-03),
    (8.3770405e-01, 6.1000000e-03),
    (8.6770405e-01, 5.9850000e-03),
    (9.0270405e-01, 6.2050000e-03),
    (9.3270405e-01, 6.3250000e-03),
    (9.6170405e-01, 6.6500000e-03),
    (9.9170405e-01, 6.9700000e-03),
    (1.0227041e00, 7.3900000e-03),
    (1.0527041e00, 8.4500000e-03),
    (1.1137041e00, 8.6800000e-03),
    (1.1437041e00, 9.2500000e-03),
    (1.1747041e00, 9.8450000e-03),
    (1.2067041e00, 1.0645000e-02),
    (1.2367041e00, 1.1550000e-02),
    (1.2617041e00, 1.2750000e-02),
    (1.2977041e00, 1.4375000e-02),
    (1.3277041e00, 1.6700000e-02),
    (1.3617041e00, 2.2500000e-02),
    (1.3907041e00, 3.4700000e-02),
    (1.4187041e00, 6.1000000e-02),
)
BORE_R_M = 5.82e-3  # the cylinder

# The valves (provisional, see the module docstring): windways' positions on the main bore.
VALVE_SPANS_M = ((0.56, 0.59), (0.625, 0.655), (0.69, 0.72))
# Each valve's added length, the first guess for ``tune``: HyperPhysics' figures for a
# 148 cm tube (web: https://hyperphysics.gsu.edu/hbase/Music/trumpet.html: 17.9, 8.6,
# 27.8 cm), plus the windway the loop replaces.
LOOP_GUESS_M = (0.179 + 0.03, 0.086 + 0.03, 0.278 + 0.03)
INTERVALS = (2, 1, 3)  # semitones each valve alone lowers the 4th partial (tune's target)


# Written note -> (valves pressed, partial). The standard chart; the 7th partial avoided.
NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
_COMBOS = ((), (2,), (1,), (1, 2), (2, 3), (1, 3), (1, 2, 3))  # 0..6 semitones down


def midi_of(name: str) -> int:
    n = NAMES.index(name[:-1])
    return 12 * (int(name[-1]) + 1) + n


def name_of(midi: int) -> str:
    return f"{NAMES[midi % 12]}{midi // 12 - 1}"


def _chart() -> dict[int, tuple[tuple[int, ...], int]]:
    """Written MIDI -> (valves, partial): each partial's open note and the semitones down
    from it the valves reach (down to the next partial's reach)."""
    open_notes = {2: "C4", 3: "G4", 4: "C5", 5: "E5", 6: "G5", 8: "C6"}
    down = {2: 6, 3: 6, 4: 4, 5: 3, 6: 2, 8: 4}  # F#3..C4, C#4..G4, G#4..C5, ...
    out: dict[int, tuple[tuple[int, ...], int]] = {}
    for n, top in open_notes.items():
        t = midi_of(top)
        for s in range(down[n] + 1):
            out.setdefault(t - s, (_COMBOS[s], n))
    return out


CHART = _chart()
WRITTEN_SHIFT = 2
N_VALVES = 3


FIT_NOTES = ("C4", "G4", "C5", "G5")  # written: the lips' mass fitted on their thresholds
THRESHOLD_K_PA_HZ = brass.BREATH_K_PA_HZ  # Fletcher & Tarnopolsky's professional
TUNE_RATIO = 0.85  # the lips' ratio while the loops are tuned (it speaks partials 2-6)
SLOT_RATIOS = tuple(round(0.70 + 0.02 * k, 2) for k in range(21))  # 0.70 .. 1.10


SLIDE_AT_M = 0.45  # the main tuning slide in the cylinder, before the valves (provisional)


@dataclass(frozen=True)
class Geometry:
    loops_m: tuple[float, float, float] = LOOP_GUESS_M
    lip_mu: float = brass.LIP_MU
    lip_ratio: float = TUNE_RATIO
    slots: tuple[tuple[int, float], ...] = ()  # (concert MIDI, the lips' ratio) per note
    slide_m: float = 0.0  # the main tuning slide pulled out (adds 2x to the cylinder)

    def horn(self) -> Horn:
        ext = 2 * self.slide_m  # a U slide: pulling it out by s adds 2 s of tube

        def shift(x: float) -> float:
            return x + ext if x > SLIDE_AT_M else x

        main = Profile(tuple(shift(p[0]) for p in PROFILE), tuple(p[1] for p in PROFILE))
        valves = tuple(
            Valve(
                f"valve {k + 1}",
                shift(a),
                shift(b),
                Profile((0.0, self.loops_m[k]), (BORE_R_M, BORE_R_M)),
                BORE_R_M,
            )
            for k, (a, b) in enumerate(VALVE_SPANS_M)
        )
        return Horn(main, valves)

    def ratio(self, concert_midi: int) -> float:
        return dict(self.slots).get(concert_midi, self.lip_ratio)


def note(geo: Geometry, concert_midi: int) -> tuple[np.ndarray, float] | None:
    entry = CHART.get(concert_midi + WRITTEN_SHIFT)
    if entry is None:
        return None
    valves = np.zeros(N_VALVES)
    for v in entry[0]:
        valves[v - 1] = 1.0
    return valves, geo.ratio(concert_midi) * hz(concert_midi)


def chart(geo: Geometry) -> brass.Chart:
    return brass.Chart(N_VALVES, lambda m: note(geo, m), "trumpet valves")


_NETS: dict = {}


def simulate(geo: Geometry, ctl: brass.Controls) -> dict[str, np.ndarray]:
    horn = geo.horn()
    net = _NETS.get(horn)
    if net is None:
        net = _NETS[horn] = brass.build(horn)
    return brass.simulate(horn, ctl, net, lip_mu=geo.lip_mu)


def perform(
    geo: Geometry,
    events: list[Event],
    seconds: float,
    seed: int = 1,
    ideal: bool = False,
    start_midi: int | None = None,
) -> brass.Controls:
    return brass.perform(chart(geo), events, seconds, seed, ideal, start_midi)


def blow(
    geo: Geometry,
    midi: int,
    seconds: float = 0.5,
    vel: float = 0.5,
    mouth_pa: float | None = None,
) -> dict:
    """One note blown steadily (tongued at 0.02 s); ``mouth_pa`` overrides the breath."""
    ev = [Event(0.02, midi, True, vel), Event(seconds, midi, False)]
    ctl = perform(geo, ev, seconds + 0.01, ideal=True)
    if mouth_pa is not None:
        ctl.mouth_pa = ctl.mouth_pa / max(ctl.mouth_pa.max(), 1e-9) * mouth_pa
    return simulate(geo, ctl)


def sounding(out: dict, midi: int, t0: float = 0.3, t1: float | None = None) -> float:
    """The played frequency if the note's own partial speaks (the mouthpiece's AC over
    100 Pa rms and its pitch within 150 c of the note), else nan."""
    mp = out["mouthpiece"]
    seg = mp[int(t0 * FS_SIM) : (None if t1 is None else int(t1 * FS_SIM))]
    ac = seg - seg.mean()
    if np.sqrt(np.mean(ac**2)) < 100.0:
        return float("nan")
    f = pitch_hz(seg, FS_SIM, hz(midi))
    if not np.isfinite(f) or abs(1200 * math.log2(f / hz(midi))) > 150:
        return float("nan")
    return f


def played_hz(geo: Geometry, midi: int, vel: float = 0.5) -> float:
    return sounding(blow(geo, midi, vel=vel), midi)


def cents(geo: Geometry, written: str, vel: float = 0.5) -> float:
    m = midi_of(written) - WRITTEN_SHIFT
    return 1200 * math.log2(played_hz(geo, m, vel) / hz(m))


LOWEST = min(CHART) - WRITTEN_SHIFT
NOTES = tuple(sorted(w - WRITTEN_SHIFT for w in CHART))


def pmap(fn, items, workers: int):
    if workers <= 1:
        return [fn(x) for x in items]
    from concurrent.futures import ProcessPoolExecutor

    with ProcessPoolExecutor(workers) as ex:
        return list(ex.map(fn, items))


def threshold_pa(geo: Geometry, midi: int, steps: int = 9) -> float:
    """The lowest steady mouth pressure at which the note's partial speaks (bisection in
    log pressure between f and 60 f Pa/Hz)."""
    f = hz(midi)
    lo, hi = 1.0 * f, 60.0 * f
    for _ in range(steps):
        mid = math.sqrt(lo * hi)
        out = blow(geo, midi, seconds=0.6, mouth_pa=mid)
        if np.isfinite(sounding(out, midi, 0.4)):
            hi = mid
        else:
            lo = mid
    return hi


def _threshold_k(args) -> float:
    geo, w = args
    m = midi_of(w) - WRITTEN_SHIFT
    return threshold_pa(geo, m) / hz(m)


def _cache(name: str) -> Path:
    return CACHE / f"trumpet_{name}_{source_key('air.py', 'brass.py', 'trumpet.py')}.json"


def fit_lips(geo: Geometry | None = None, workers: int = 4, verbose: bool = True) -> Geometry:
    """The lips' mass per area mu, the one lip value fitted: the thresholds of FIT_NOTES
    (mean K = threshold / f) equal Fletcher & Tarnopolsky's K for their professional. The
    threshold scales nearly as mu (secant in log mu). Cached by the sources."""
    geo = geo or Geometry()
    path = _cache("lips")
    if path.exists():
        return replace(geo, lip_mu=json.loads(path.read_text())["lip_mu"])

    def err(mu: float) -> tuple[float, list[float]]:
        ks = pmap(_threshold_k, [(replace(geo, lip_mu=mu), w) for w in FIT_NOTES], workers)
        if verbose:
            print(f"  lips mu {mu:.3f}: K {np.round(ks, 2)} Pa/Hz", flush=True)
        return math.log(float(np.mean(ks)) / THRESHOLD_K_PA_HZ), ks

    xa = math.log(geo.lip_mu)
    fa, _ = err(geo.lip_mu)
    xb = xa - fa  # threshold ~ mu
    ks: list[float] = []
    for _ in range(6):
        fb, ks = err(math.exp(xb))
        if abs(fb) < 0.02 or fb == fa:
            break
        xa, xb, fa = xb, xb - fb * (xb - xa) / (fb - fa), fb
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({"lip_mu": math.exp(xb), "k_pa_hz": dict(zip(FIT_NOTES, ks, strict=True))})
    )
    return replace(geo, lip_mu=math.exp(xb))


def resonance_hz(geo: Geometry, valves: np.ndarray, near_hz: float) -> float:
    """The input impedance's peak nearest ``near_hz`` (searched over +-15 %)."""
    from . import impedance

    f = np.arange(0.85 * near_hz, 1.15 * near_hz, 0.25)
    r = impedance.resonances_hz(f, impedance.input_impedance(geo.horn(), valves, f))
    return float(r[np.argmin(np.abs(r - near_hz))])


def tune(geo: Geometry | None = None, verbose: bool = True) -> Geometry:
    """Each loop's length, the maker's job: the input impedance's 4th resonance with that
    valve alone INTERVALS lower than the open horn's (secant on the length). Tuned on the
    impedance rather than the played pitch: the one-mode lips pull a note toward their own
    resonance, so a loop tuned by ear in this model came out up to 100 mm long. The
    combinations and every played pitch are then predictions. Cached by the sources."""
    geo = geo or fit_lips(verbose=verbose)
    path = _cache("loops")
    if path.exists():
        return replace(geo, loops_m=tuple(json.loads(path.read_text())["loops_m"]))
    f4 = resonance_hz(geo, np.zeros(N_VALVES), 4 * hz(midi_of("C4") - WRITTEN_SHIFT))
    loops = list(geo.loops_m)
    for k in range(N_VALVES):
        target = f4 * 2 ** (-INTERVALS[k] / 12)
        valves = np.zeros(N_VALVES)
        valves[k] = 1.0

        def err(length: float, k=k, target=target, valves=valves) -> float:
            g = replace(geo, loops_m=tuple(loops[:k] + [length] + loops[k + 1 :]))
            return 1200 * math.log2(resonance_hz(g, valves, target) / target)

        xa, xb = loops[k], loops[k] * 1.05
        fa = err(xa)
        for _ in range(10):
            fb = err(xb)
            if verbose:
                print(f"  valve {k + 1} loop {xb * 1000:.1f} mm: {fb:+.2f} c", flush=True)
            if abs(fb) < 0.2 or fb == fa:
                break
            step = max(-0.3 * xb, min(0.3 * xb, -fb * (xb - xa) / (fb - fa)))
            xa, xb, fa = xb, xb + step, fb
        loops[k] = xb
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"loops_m": loops, "open_resonance_4_hz": f4}))
    return replace(geo, loops_m=tuple(loops))


OPEN_NOTES = ("C4", "G4", "C5", "E5", "G5")  # written: the player tunes the slide on them


def _played_cents(args) -> float:
    geo, w = args
    m = midi_of(w) - WRITTEN_SHIFT
    f = played_hz(geo, m)
    return 1200 * math.log2(f / hz(m)) if np.isfinite(f) else float("nan")


def tune_slide(geo: Geometry, workers: int = 5, verbose: bool = True) -> Geometry:
    """The main tuning slide, the one value tuned on the played pitch (as a player tunes
    before playing): the open notes' mean in tune, the lips in their slots. Cached."""
    path = _cache("slide")
    if path.exists():
        return replace(geo, slide_m=json.loads(path.read_text())["slide_m"])

    def err(s: float) -> float:
        c = pmap(_played_cents, [(replace(geo, slide_m=s), w) for w in OPEN_NOTES], workers)
        if verbose:
            print(f"  slide {s * 1000:+.1f} mm: {np.round(c, 1)} c", flush=True)
        return float(np.nanmean(c))

    xa, xb = 0.0, -0.005
    fa = err(xa)
    for _ in range(8):
        fb = err(xb)
        if abs(fb) < 0.5 or fb == fa:
            break
        step = max(-0.02, min(0.02, -fb * (xb - xa) / (fb - fa)))
        xa, xb, fa = xb, xb + step, fb
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"slide_m": xb, "mean_cents": fb}))
    return replace(geo, slide_m=xb)


def _slot_row(args) -> list[float]:
    geo, m = args
    out = []
    for r in SLOT_RATIOS:
        g = replace(geo, lip_ratio=r, slots=())
        out.append(sounding(blow(g, m, seconds=0.45), m, 0.25))
    return out


def find_slots(geo: Geometry | None = None, workers: int = 6, verbose: bool = True) -> Geometry:
    """The player's lip tension per note: the lips' ratio swept over SLOT_RATIOS at mf,
    the note's slot the longest run of ratios where its own partial speaks, the target the
    slot's middle (a player centres the note in its slot; its pitch is then a prediction).
    Cached by the sources; ``slot_table`` has the sweep."""
    geo = geo or tune(verbose=verbose)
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
            print(f"  {name_of(m + WRITTEN_SHIFT)}: slot {centre.get(m)}", flush=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({"ratios": SLOT_RATIOS, "centre": centre, "played_hz": table}, indent=1)
    )
    return replace(geo, slots=tuple(centre.items()))


def slot_table() -> dict:
    return json.loads(_cache("slots").read_text())


def instrument(verbose: bool = True) -> Geometry:
    """The lips fitted, the loops tuned, the slots found, the slide tuned (each cached)."""
    geo = find_slots(tune(fit_lips(verbose=verbose), verbose=verbose), verbose=verbose)
    return tune_slide(geo, verbose=verbose)


def survey(geo: Geometry, vel: float = 0.5) -> dict[str, dict]:
    """Every note blown: its pitch in cents from equal temperament (A4 = 440)."""
    out = {}
    for m in NOTES:
        f = played_hz(geo, m, vel)
        valves, partial = CHART[m + WRITTEN_SHIFT]
        out[name_of(m + WRITTEN_SHIFT)] = {
            "concert": name_of(m),
            "valves": list(valves),
            "partial": partial,
            "lips": geo.ratio(m),
            "hz": round(f, 2) if np.isfinite(f) else None,
            "cents": round(1200 * math.log2(f / hz(m)), 1) if np.isfinite(f) else None,
        }
    return out
