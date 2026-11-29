"""A chalumeau played by its fingers (sketched 2026-11-29; docs/WOODWIND_PLAN.md).

The question: if a keyboard key doesn't pick a recording or retune an oscillator but moves
the instrument's fingers, does each note sound different depending on the note it came
from, the way a woodwind does? The chalumeau (the clarinet's ancestor: a single reed on a
cylindrical bore, finger holes, no keys, no register key) is the smallest real instrument
where that holds: every note is the same air column with a different set of holes open.

The physics and the player are ``air.py``'s. Here: a 14.6 mm cylinder with seven finger
holes (each finger closes its own hole), tuned to D major D3-D4. Every value is
provisional except the bore's length and the holes' positions, which ``tune`` sets as a
maker would: blowing each fingering and moving the hole until the note is in tune.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from .air import (  # noqa: F401  (re-exported for the scripts and tests)
    FINGER_UP_M,
    FS_SIM,
    REED_CLOSING_PA,
    Bore,
    Controls,
    Event,
    Keywork,
    hole_area,
    hz,
    legato_phrase,
    pitch_hz,
    yin_track,
)
from .air import perform as _perform
from .air import simulate as _simulate

# The bore: provisional, model knowledge (a Bb clarinet's 14.6-15 mm bore, Nederveen 1969).
BORE_RADIUS_M = 7.3e-3
# Tone holes: provisional, model knowledge (clarinet-like, Keefe JASA 72, 1982).
HOLE_RADIUS_M = 4.0e-3
HOLE_CHIMNEY_M = 4.0e-3  # the wall's thickness

# The scale: D major from all holes closed (the bore's own note) up an octave.
SCALE = (50, 52, 54, 55, 57, 59, 61, 62)  # D3 E3 F#3 G3 A3 B3 C#4 D4
N_HOLES = len(SCALE) - 1
CACHE = Path(__file__).resolve().parents[2] / "cache" / "woodwind"


def fingering(midi: int) -> np.ndarray:
    """Open (1) or closed (0) per hole, hole 0 nearest the bell: note k opens holes 0..k-1."""
    k = SCALE.index(midi)
    return (np.arange(N_HOLES) < k).astype(float)


def _pressed(midi: int) -> np.ndarray | None:
    return 1.0 - fingering(midi) if midi in SCALE else None


KEYWORK = Keywork(
    n_controls=N_HOLES,
    fingering=_pressed,
    standing=("O",) * N_HOLES,
    links=tuple((k,) for k in range(N_HOLES)),
    lift_m=(FINGER_UP_M,) * N_HOLES,
    rng_name="chalumeau fingers",
)


@dataclass(frozen=True)
class Geometry:
    bore_m: float  # reed tip to the open end
    holes_m: tuple[float, ...]  # from the reed tip, hole 0 nearest the bell
    hole_radius_m: float = HOLE_RADIUS_M
    chimney_m: float = HOLE_CHIMNEY_M

    def key(self) -> str:
        return hashlib.sha256(json.dumps(asdict(self)).encode()).hexdigest()[:12]

    def bore(self) -> Bore:
        return Bore(
            self.bore_m,
            (0.0,),
            (BORE_RADIUS_M,),
            self.holes_m,
            (self.hole_radius_m,) * N_HOLES,
            (self.chimney_m,) * N_HOLES,
        )


def first_guess() -> Geometry:
    """Quarter waves with rough end corrections; ``tune`` corrects it."""
    from .air import C

    lengths = [C / (4 * hz(m)) for m in SCALE]
    bore = lengths[0] - 0.6 * BORE_RADIUS_M
    holes = tuple(lengths[k] - 0.025 for k in range(1, len(SCALE)))
    return Geometry(bore, holes)


def simulate(geo: Geometry, ctl: Controls) -> dict[str, np.ndarray]:
    return _simulate(geo.bore(), ctl)


def perform(
    events: list[Event],
    seconds: float,
    seed: int = 1,
    ideal: bool = False,
    start_midi: int | None = None,
) -> Controls:
    return _perform(KEYWORK, (HOLE_RADIUS_M,) * N_HOLES, events, seconds, seed, ideal, start_midi)


def blow(geo: Geometry, midi: int, seconds: float = 0.4, vel: float = 0.4) -> dict:
    """One fingering blown steadily (tongued at 0.02 s)."""
    ev = [Event(0.02, midi, True, vel), Event(seconds, midi, False)]
    return simulate(geo, perform(ev, seconds + 0.01, ideal=True))


def played_hz(geo: Geometry, midi: int) -> float:
    out = blow(geo, midi)
    i0 = int(0.2 * FS_SIM)
    return pitch_hz(out["mouthpiece"][i0 : int(0.4 * FS_SIM)], FS_SIM, hz(midi))


def source_key(*names: str) -> str:
    """A cache key over this package's sources (the physics, the player, the instrument)."""
    here = Path(__file__).parent
    return hashlib.sha256(b"".join((here / n).read_bytes() for n in names)).hexdigest()[:16]


def tune(passes: int = 2, verbose: bool = True) -> Geometry:
    """The maker's job: the bore's length for the all-closed note, then each hole from the
    bell up for its note, each by the secant method on the played pitch (log frequency);
    twice, since closed holes' chimneys lower the notes below them. Cached by the sources."""
    path = CACHE / f"chalumeau_tuning_{source_key('air.py', 'chalumeau.py')}.json"
    if path.exists():
        d = json.loads(path.read_text())
        return Geometry(d["bore_m"], tuple(d["holes_m"]))
    geo = first_guess()

    def solve(get, setx, midi: int, x0: float) -> float:
        target = math.log(hz(midi))
        xa, xb = x0, x0 * 0.995  # small: the top holes are ~13 mm apart
        fa = math.log(played_hz(setx(xa), midi)) - target
        for _ in range(8):
            fb = math.log(played_hz(setx(xb), midi)) - target
            if abs(fb) < 1e-4 or fb == fa:  # 0.17 cents
                break
            xa, xb, fa = xb, xb - fb * (xb - xa) / (fb - fa), fb
        if verbose:
            print(f"  {midi}: {get(setx(xb)):.5f} m, {1200 * fb / math.log(2):+.2f} c", flush=True)
        return xb

    for _ in range(passes):

        def setb(v: float, geo: Geometry = geo) -> Geometry:
            return Geometry(v, geo.holes_m)

        bore = solve(lambda g: g.bore_m, setb, SCALE[0], geo.bore_m)
        geo = Geometry(bore, geo.holes_m)
        for k in range(N_HOLES):

            def setk(v: float, k: int = k, geo: Geometry = geo) -> Geometry:
                h = list(geo.holes_m)
                h[k] = v
                return Geometry(geo.bore_m, tuple(h))

            geo = setk(solve(lambda g, k=k: g.holes_m[k], setk, SCALE[k + 1], geo.holes_m[k]))
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"bore_m": geo.bore_m, "holes_m": list(geo.holes_m)}, indent=2))
    return geo
