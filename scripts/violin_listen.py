"""A listening set for the violin as it stands (docs/VIOLIN_PLAN.md, "Status").

Each take is the radiated pressure 1 m from the body (the Stoppani's measured admittance, its
radiation fitted to its recordings: scripts/violin_radiation_fit.py), -20 LUFS, dry and through
the EMT 140 plate (``varimu.invented.common.finish``), with a spectrogram:
- ``d4_helmholtz``: the open D (S08's Prim D) bowed as S08 establish Helmholtz motion (an
  attack found for this bow position, then the force moved to the note's over 0.5 s), held
  ~2.5 s, 10 cm/s at beta 0.09, steady, on the instrument's bow with its rosin: the control;
- ``d4_played``: the open D from a key held 3 s, as the player plays it (the attack's bite,
  the bow's measured wander);
- ``b4_vibrato``: a stopped B4 (the A string's second finger) from a key held 3 s, with the
  wander, the intonation and the vibrato;
- ``phrase``: a short legato then detached phrase from keys, as played (all of the above);
- ``phrase_plain``: the same phrase without the human variation, vibrato or bite (the
  player before VN3) on the same body, for the difference they make;
- ``iowa_d4_mf`` / ``iowa_b4_mf``: the real violin's open D and B4 (sul A), mf (the University
  of Iowa MIS violin, anechoic; its notes have no vibrato).
Each bowed take's motion is classified (S08's way) into summary.json: the held notes over
their last second, the phrases per note.

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_listen.py [--only NAME ...]

-> reports/violin/listen/ (<take>.wav, <take>_plate.wav, <take>.png, summary.json)
"""

from __future__ import annotations

import argparse
import json
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import violin_schelleng as vs

ROOT = Path(__file__).resolve().parents[1]
OUT_ROOT = ROOT / "reports" / "violin"
NAME = "listen"
BETA = 0.09
FORCE_N = 0.3  # the held note's force: mid-region at beta 0.09 (S08: 0.085-1.0 N)
ATTACK = (0.669, 0.05)  # found by violin_schelleng's attack_force at beta 0.09 (Stoppani)
HOLD_S = 2.5
VELOCITY = 0.5


def _stroke() -> tuple[np.ndarray, list[str]]:
    from varimu.violin import engine as en
    from varimu.violin import violin as vn

    fs = en.FS_SIM
    f_att, ramp = ATTACK
    n = int((vs.T_ATTACK_S + vs.T_TRANS_S + HOLD_S + 0.3) * fs)
    t = np.arange(n) / fs
    x = np.clip((t - vs.T_ATTACK_S) / vs.T_TRANS_S, 0, 1)
    w = 0.5 - 0.5 * np.cos(np.pi * x)
    contour = np.exp((1 - w) * math.log(f_att) + w * math.log(FORCE_N))
    contour *= np.clip(t / ramp, 0, 1)
    end = n - int(0.3 * fs)
    lift = np.clip(1 - (t - t[end]) / 0.05, 0, 1)  # the bow stops and lifts
    grids, _ = vs._grids(False)
    fsn = np.zeros((n, 4))
    fsn[:, 1] = contour * lift
    speed = vs.SPEED_M_S * np.clip(t / ramp, 0, 1) * lift
    ctl = en.Controls(
        speed,
        fsn,
        np.full(n, BETA * vn.LENGTH_M),
        np.full((n, 1), -1),
        np.zeros((n, 1)),
        np.zeros((n, 1)),
    )
    from varimu.violin import player

    ctl.rosin = player.rosin_noise(n, 1)
    out = en.simulate(
        grids,
        vn.body(),
        vn.FRICTION,
        vn.FINGER,
        vn.BOW_WIDTH_M,
        ctl,
        bow_model=vn.bow_model(vn.BOW, vs.SPEED_M_S),
    )
    return out["radiated"], [vs.classify(out["slip"][end - fs : end, 1], BETA)["regime"]]


def classify(dv: np.ndarray, f0: float, vb: float, fs: float) -> str:
    """S08's classes for any note: slips (dv < -2 vb, dv signed along the bow) per period."""
    period = fs / f0
    slip = dv < -2 * vb
    starts = np.flatnonzero(np.diff(slip.astype(int)) == 1)
    per = starts.size / (dv.size / period)
    if starts.size < 3:
        return "decaying"
    iv = np.diff(starts) / period
    if abs(per - 1) < 0.07 and np.mean(np.abs(iv - 1) < 0.1) > 0.9:
        return "helmholtz"
    return "multiple" if per > 1.07 else "raucous"


def _played(events, seconds: float, plain: bool) -> tuple[np.ndarray, list[str]]:
    from varimu.violin import engine as en
    from varimu.violin import player
    from varimu.violin import violin as vn

    if plain:  # the player before VN3: force and speed rising together, no bite
        player.ATTACK = "bite"
        player.BITE = 1.0
        player.ATTACK_S = 0.05
    ctl, plan = player.perform(
        events, seconds, (vn.LENGTH_M,) * 4, natural=not plain, vibrato=not plain
    )
    out = vn.simulate(ctl)
    fs = en.FS_SIM
    times = [nt[0] for nt in plan.notes] + [max(e.t_s for e in events)]
    regimes = []
    for k, (t, midi, p, _legato) in enumerate(plan.notes):
        # up to the next note or this key's release, whichever comes first (then the bow stops)
        off = min((e.t_s for e in events if not e.on and e.midi == midi and e.t_s > t), default=t)
        t1 = min(times[k + 1], off if off > t + 0.2 else times[k + 1], t + 1.2)
        a, b = int(max(t + 0.15, t1 - 1.0) * fs), int(t1 * fs)
        vb = float(np.median(np.abs(ctl.bow_v_m_s[a:b])))
        dv = out["slip"][a:b, p.string] * np.sign(ctl.bow_v_m_s[a:b])
        regimes.append(classify(dv, 440 * 2 ** ((midi - 69) / 12), vb, fs))
    return out["radiated"], regimes


def _phrase_events():
    from varimu.woodwind.air import Event

    ev = []
    t = 0.2
    prev = None
    for m in (62, 64, 66, 67, 69):  # D4 E4 F#4 G4 A4, legato
        ev.append(Event(t, m, True, VELOCITY))
        if prev is not None:
            ev.append(Event(t + 0.005, prev, False))
        prev = m
        t += 0.45
    ev.append(Event(t, 69, False))
    t += 0.15
    for m in (69, 67, 66, 64, 62):  # back down, detached
        ev.append(Event(t, m, True, VELOCITY))
        ev.append(Event(t + 0.35, m, False))
        t += 0.45
    ev.sort(key=lambda e: e.t_s)
    return ev, t + 0.6


def _note_events(midi: int):
    from varimu.woodwind.air import Event

    return [Event(0.2, midi, True, VELOCITY), Event(3.2, midi, False)], 3.8


def render(take: str) -> dict:
    from varimu.invented import common
    from varimu.violin import playback
    from varimu.violin import violin as vn

    if take.startswith("iowa_"):
        _, note, dyn = take.split("_")
        file, index = IOWA[note]
        from varimu.violin import reference as ref

        path = next(ref.ROOT.glob(file.format(dyn=dyn)))
        return {**_iowa(take, path.name, index), "take": take}
    if take == "d4_helmholtz":
        p, regimes = _stroke()
    elif take in ("phrase", "phrase_plain"):
        p, regimes = _played(*_phrase_events(), plain=take == "phrase_plain")
    else:
        p, regimes = _played(*_note_events({"d4_played": 62, "b4_vibrato": 71}[take]), False)
    x = vn.to_wav(p, common.FS)
    s = playback.finish(take, "take", x, root=OUT_ROOT / NAME)
    _flatten(take)
    return {
        **s,
        "take": take,
        "motion": regimes,
        "helmholtz_share": float(np.mean([r == "helmholtz" for r in regimes])),
        "peak_pa": float(np.max(np.abs(p))),
    }


def _flatten(take: str) -> None:
    d = OUT_ROOT / NAME / take
    for suffix in ("", "_plate"):
        (d / f"take{suffix}.wav").replace(OUT_ROOT / NAME / f"{take}{suffix}.wav")
    (d / "take.png").replace(OUT_ROOT / NAME / f"{take}.png")
    for leftover in d.glob("*"):
        leftover.unlink()
    d.rmdir()


def _iowa(take: str, file: str, index: int) -> dict:
    """The ``index``-th note of an Iowa file, whole (runs above -35 dB re its peak)."""
    import soundfile as sf
    from scipy import signal

    from varimu.invented import common
    from varimu.violin import playback
    from varimu.violin import reference as ref

    x, fs = sf.read(ref.ROOT / file)
    if x.ndim > 1:
        x = x.mean(axis=1)
    hop = int(0.01 * fs)
    env = np.sqrt(np.convolve(x * x, np.ones(hop) / hop, "same"))[::hop]
    db = 20 * np.log10(np.maximum(env, 1e-12) / env.max())
    runs, start = [], None
    for i, v in enumerate(np.append(db > -35, False)):
        if v and start is None:
            start = i
        elif not v and start is not None:
            if (i - start) * 0.01 > 0.3:
                runs.append((start, i))
            start = None
    a, b = runs[index]
    while b + 1 < db.size and db[b + 1] > -45:
        b += 1
    seg = x[max(0, (a - 10) * hop) : (b + 20) * hop]
    y = signal.resample_poly(seg, common.FS, int(fs)) * IOWA_PA_PER_UNIT
    s = playback.finish(take, "take", y, root=OUT_ROOT / NAME)
    _flatten(take)
    return {
        **s,
        "source": f"University of Iowa MIS violin, {file}, note {index + 1}",
        "calibration": IOWA_CALIBRATION,
    }


# Iowa's files have no stated calibration (a KM 84 at 5 feet, the gain fixed across a string's
# pp / mf / ff: their levels differ by 10-20 dB). One constant maps them to pascals at 1 m: the
# Iowa mf open D's held level set to the model's d4_played (mf) held level (the anchor; Iowa's
# pp / ff then follow at their own distances from it).
# 2026-11-30, "The anchor": the model's d4_played held (0.4 s median) 64.35 dB SPL at 1 m (was
# 66.82 with the radiation fitted at mf: 2.01)
IOWA_PA_PER_UNIT = 1.51
IOWA_CALIBRATION = "Iowa mf D4's held rms = the model's d4_played held rms (both at 1 m)"
TAKES = (
    "d4_helmholtz",
    "d4_played",
    "b4_vibrato",
    "phrase",
    "phrase_plain",
    "iowa_d4_pp",
    "iowa_d4_mf",
    "iowa_d4_ff",
    "iowa_b4_pp",
    "iowa_b4_mf",
    "iowa_b4_ff",
)
IOWA = {
    "d4": ("Violin.arco.{dyn}.sulD.D4*.aiff", 0),
    "b4": ("Violin.arco.{dyn}.sulA.A4B4.aiff", 2),
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", default=list(TAKES))
    args = ap.parse_args()
    (OUT_ROOT / NAME).mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(len(args.only)) as ex:
        res = list(ex.map(render, args.only))
    path = OUT_ROOT / NAME / "summary.json"
    old = json.loads(path.read_text()) if path.exists() else {}
    old.update({r["take"]: r for r in res})
    path.write_text(json.dumps(old, indent=1, default=str) + "\n", newline="\n")
    for r in res:
        print(r["take"], r.get("motion", ""), r.get("peak_pa", ""))


if __name__ == "__main__":
    main()
