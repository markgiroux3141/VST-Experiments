"""VN2's radiation: a measured body's radiating areas fitted to recordings of the same violin
(docs/VIOLIN_PLAN.md, "VN2: the radiation").

The CNSM bridge admittances say nothing about radiation, and the provisional areas (each mode
a monopole, ``body.with_areas``) made the sound 8-15 dB too bright above 2.5 kHz and weak at
A0. The CNSM dataset also holds scales recorded on the same violins by 13 players
(``recordings/``): their long-term average spectrum in third octaves is the radiativity times
the bridge force's, and the model's bridge force in Helmholtz motion is the ideal sawtooth to
within ~3 dB up to 10 kHz (measured on the open D, scripts/violin_listen.py's stroke). So a
sawtooth (1 / n) over a G major scale (G3-G6) through the model's radiativity is compared
with the recordings, and five numbers of ``body.Radiation`` are fitted to it (A0's area, the
other signature modes', the statistical modes' level, knee and slope), for the unit played
(``unit`` 1). The fit absorbs what the model's bridge force lacks (a real bow's rounded
corner) and the recording room's colour (the paper doesn't say where the microphone was).
The Iowa MIS violin (anechoic, another violin) is the check.

Since VN4 the bridge force is the instrument's bow's (``--bridge``, default ``violin.BOW``):
its harmonics re 1 / n measured on held notes from keys (G3, D4, B4, G5 at velocity 0.5,
``bridge_rounding``), averaged over the notes on log frequency, weight the sawtooth. A ribbon
with thermal friction rounds the Helmholtz corner (-13 dB at 2-4 kHz, -22 at 4-8 kHz on the
open D), which the first fit had to put into the radiation. ``--bridge sawtooth`` is VN2's.

The rounding is measured at the dynamic the scales were played at (``--velocity``, the player's
map ``player.DYNAMICS_POINTS``). Since 2026-11-30 (docs/VIOLIN_PLAN.md "Soft playing", "The
anchor"): 0.7, f. The CNSM motion capture of the Test Violinist's Phase 1 scales (the scale the
players recorded in sessions 1-2) gives v / beta 3.4-4.5 m/s, median 3.8
(scripts/violin_anchor.py bowing): Schoonderwaldt's f (thesis Fig. 2.14: pp 1.0, mf 2.3, f 4.0).
The fits until then took mf (0.5). The Iowa check is also per dynamic: the rounding at mf
against Iowa's mf, at f against Iowa's ff.

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_radiation_fit.py [--violin Stoppani]
        [--bridge sawtooth | point | thermal | ribbon | full] [--velocity 0.7] [--out DIR]

-> config/violin/radiation/<violin>.json, reports/violin/radiation/<violin>.{png,json}
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
from pathlib import Path

import numpy as np
from scipy import optimize, signal

from varimu.violin import body as bd
from varimu.violin import body_fit as bf
from varimu.violin import cnsm
from varimu.violin import reference as ref
from varimu.violin import violin as vn

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "violin" / "radiation"
BANDS_HZ = 1000 * 2.0 ** (np.arange(-12, 13) / 3)  # 63 Hz .. 16 kHz
FIT = (BANDS_HZ > 180) & (BANDS_HZ < 13_000)
# the recordings disagree below 400 Hz (CNSM's scales 15-20 dB stronger there than Iowa's
# anechoic notes, re 400-1300 Hz: rooms and microphones), so the law is fitted from 400 Hz
FIT_LAW = (BANDS_HZ > 350) & (BANDS_HZ < 13_000)
NAMES = ("air", "plate", "stat", "knee_hz", "slope")
UNITS = range(1, 9)
SEARCH_UNITS = range(1, 65)
REF = (BANDS_HZ > 400) & (BANDS_HZ < 1300)
SCALE = [55 + 12 * o + s for o in range(3) for s in (0, 2, 4, 5, 7, 9, 11)] + [91]
IOWA_NOTES = list(range(55, 89))  # G3 .. E6, chromatic: Iowa's mf files cover them


def band_db(f: np.ndarray, p: np.ndarray) -> np.ndarray:
    out = np.array([p[(f >= b / 2 ** (1 / 6)) & (f < b * 2 ** (1 / 6))].sum() for b in BANDS_HZ])
    db = 10 * np.log10(out + 1e-30)
    return db - db[REF].mean()


def recording_ltas(x: np.ndarray, fs: float) -> np.ndarray:
    f, p = signal.welch(x, fs, nperseg=8192)
    return band_db(f, p)


def cnsm_ltas(violin: str) -> tuple[np.ndarray, np.ndarray, int]:
    import soundfile as sf

    z = cnsm._zip()
    rows = list(csv.DictReader(io.StringIO(z.read("recordings/dataset.csv").decode())))
    acc = []
    for r in rows:
        if r["violin"] == violin:
            x, fs = sf.read(io.BytesIO(z.read("recordings/" + r["path"])))
            acc.append(recording_ltas(x if x.ndim == 1 else x.mean(axis=1), fs))
    acc = np.array(acc)
    return acc.mean(axis=0), acc.std(axis=0), len(acc)


def iowa_ltas(dyn: str = "mf") -> np.ndarray:
    import soundfile as sf

    acc = []
    for p in sorted(ref.ROOT.glob(f"{ref.PREFIX}.{dyn}.sul*.aiff")):
        x, fs = sf.read(p)
        acc.append(recording_ltas(x if x.ndim == 1 else x.mean(axis=1), fs))
    return np.mean(acc, axis=0)


ROUNDING: tuple[np.ndarray, np.ndarray] | None = None  # (f_hz, dB re 1 / n), log-interpolated
ROUNDING_NOTES = (55, 62, 71, 79)
ANCHOR_VELOCITY = 0.7  # the CNSM scales' dynamic, f (the module docstring)


# Since 2026-11-30 ("The anchor"): each note's own bridge force, midi -> dB re 1 / n per
# harmonic (``bridge_per_note``). One rounding averaged over ROUNDING_NOTES (``--rounding
# mean``, the fits before) is 13 dB too dark at 8 kHz for the E string's notes and too bright
# for the G string's (G3 -24 dB, G5 -10 at f): the scale's top octaves come from its E-string
# notes, so the fit put their missing brightness into the radiation, and every note played
# through it came out 5-12 dB brighter at 5-10 kHz than the fit had predicted.
PER_NOTE: dict[int, np.ndarray] | None = None


def _harmonics(notes: list[int]) -> tuple[np.ndarray, np.ndarray]:
    fs, ws = [], []
    for m in notes:
        f0 = 440 * 2 ** ((m - 69) / 12)
        h = np.arange(1, int(16_500 / f0) + 1)
        fs.append(h * f0)
        w = 1.0 / h**2
        if PER_NOTE is not None and m in PER_NOTE:
            db = PER_NOTE[m]
            w = w * 10 ** (np.pad(db, (0, max(0, h.size - db.size)), mode="edge")[: h.size] / 10)
        elif ROUNDING is not None:
            fr, db = ROUNDING
            w = w * 10 ** (np.interp(np.log(h * f0), np.log(fr), db) / 10)
        ws.append(w)
    return np.concatenate(fs), np.concatenate(ws)


def _rounding_one(args: tuple[str, int]) -> tuple[int, str, np.ndarray, np.ndarray]:
    import sys

    sys.path.insert(0, str(ROOT / "scripts"))
    import violin_listen as vl

    from varimu.violin import engine as en
    from varimu.violin import player
    from varimu.woodwind.air import Event

    bow, midi, velocity = args
    ev, dur = [Event(0.2, midi, True, velocity), Event(3.2, midi, False)], 3.8
    ctl, plan = player.perform(ev, dur, (vn.LENGTH_M,) * 4, natural=True, vibrato=False)
    out = vn.simulate(ctl, bow=bow)
    fs = en.FS_SIM
    y = out["bridge_n"][int(1.5 * fs) : int(3.0 * fs)]
    y = y - y.mean()
    spec = np.abs(np.fft.rfft(y * np.hanning(y.size)))
    fr = np.fft.rfftfreq(y.size, 1 / fs)
    f0 = 440 * 2 ** ((midi - 69) / 12)
    hs = np.arange(1, int(16_000 / f0) + 1)
    amps = np.array([spec[(fr > f0 * (h - 0.3)) & (fr < f0 * (h + 0.3))].max() for h in hs])
    db = 20 * np.log10(amps / amps[0]) + 20 * np.log10(hs)
    a, b = int(1.5 * fs), int(3.0 * fs)
    regime = vl.classify(
        out["slip"][a:b, plan.notes[0][2].string] * np.sign(ctl.bow_v_m_s[a:b]),
        f0,
        float(np.median(np.abs(ctl.bow_v_m_s[a:b]))),
        fs,
    )
    return midi, regime, hs * f0, db


def bridge_rounding(
    bow: str, velocity: float = ANCHOR_VELOCITY
) -> tuple[tuple[np.ndarray, np.ndarray], dict]:
    """The bow's bridge force re a sawtooth, over ROUNDING_NOTES played from keys at
    ``velocity``: (f_hz, dB) and per note."""
    from concurrent.futures import ProcessPoolExecutor

    with ProcessPoolExecutor(len(ROUNDING_NOTES)) as ex:
        res = list(ex.map(_rounding_one, [(bow, m, velocity) for m in ROUNDING_NOTES]))
    grid = np.geomspace(150.0, 16_000.0, 60)
    per = []
    for _m, _reg, f, db in res:
        per.append(np.where(grid < f[0], db[0], np.interp(np.log(grid), np.log(f), db)))
    return (grid, np.mean(per, axis=0)), {
        str(m): {
            "motion": reg,
            "db_at_2k_4k_8k": np.interp(np.log([2e3, 4e3, 8e3]), np.log(f), db).round(1).tolist(),
        }
        for m, reg, f, db in res
    }


def bridge_per_note(
    bow: str, velocity: float, notes: list[int]
) -> tuple[dict[int, np.ndarray], dict]:
    """Each note's bridge force re a sawtooth (dB per harmonic, n = 1 at 0 dB), played from a
    key at ``velocity`` (the held 1.5-3 s), and its motion. Cached in cache/violin/ by the
    violin package's source, the bow and the velocity (~2 min for 35 notes on 14 workers)."""
    import hashlib
    import os
    from concurrent.futures import ProcessPoolExecutor

    src = hashlib.sha256()
    for p in sorted((ROOT / "varimu" / "violin").glob("*.py")):
        src.update(p.read_bytes())
    src.update((ROOT / "config" / "violin" / "radiation" / "stoppani.json").read_bytes())
    key = f"{bow}_{velocity:.3f}_{src.hexdigest()[:12]}"
    cache = ROOT / "cache" / "violin" / f"bridge_notes_{key}.json"
    notes = sorted(set(notes))
    have = json.loads(cache.read_text()) if cache.exists() else {}
    todo = [m for m in notes if str(m) not in have]
    if todo:
        workers = int(os.environ.get("VIOLIN_WORKERS", "14"))
        with ProcessPoolExecutor(min(workers, len(todo))) as ex:
            for m, reg, _f, db in ex.map(_rounding_one, [(bow, m, velocity) for m in todo]):
                have[str(m)] = {"motion": reg, "db": np.round(db, 3).tolist()}
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(have) + "\n")
    per = {m: np.array(have[str(m)]["db"]) for m in notes}
    motion = {str(m): have[str(m)]["motion"] for m in notes}
    return per, motion


def sawtooth_ltas(modes: list[bd.Mode] | list[list[bd.Mode]], notes: list[int]) -> np.ndarray:
    """A sawtooth over ``notes`` through the radiativity; a list of bodies (units) averaged
    in power (the expected spectrum of a violin whose areas are drawn)."""
    f, w = _harmonics(notes)
    many = modes and isinstance(modes[0], list)
    bodies = modes if many else [modes]
    p = np.mean([np.abs(bf.modal_radiativity(f, m)) ** 2 for m in bodies], axis=0)
    return band_db(f, p * w)


X_ALL = np.array([0.0, 0.0, 0.0, math.log(3000.0), 1.0])
LO = np.array([math.log(0.05), math.log(0.05), math.log(0.05), math.log(300.0), 0.0])
HI = np.array([math.log(20.0), math.log(20.0), math.log(20.0), math.log(12_000.0), 3.0])


def law_of(x: np.ndarray, free: list[int], source: str) -> bd.Radiation:
    v = X_ALL.copy()
    v[free] = x
    return bd.Radiation(
        float(math.exp(v[0])),
        float(math.exp(v[1])),
        float(math.exp(v[2])),
        float(math.exp(v[3])),
        float(v[4]),
        source,
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--violin", default="Stoppani")
    ap.add_argument("--free", nargs="*", default=["stat", "knee_hz", "slope"], choices=NAMES)
    ap.add_argument("--bridge", default=vn.BOW, choices=("sawtooth", *vn.BOW_MODELS))
    ap.add_argument("--velocity", type=float, default=ANCHOR_VELOCITY)
    ap.add_argument("--out", default="", help="a study: the law and report go here only")
    ap.add_argument("--rounding", default="per-note", choices=("per-note", "mean"))
    args = ap.parse_args()
    free = [NAMES.index(k) for k in args.free]
    global ROUNDING, PER_NOTE
    rounding_notes = {}
    bridge_by_dyn = {}  # dyn -> (ROUNDING, PER_NOTE) for the held-out check
    all_notes = sorted(set(SCALE) | set(IOWA_NOTES))

    def bridge_at(vel: float) -> tuple:
        if args.rounding == "per-note":
            per, motion = bridge_per_note(args.bridge, vel, all_notes)
            return (None, per), motion
        rnd, notes = bridge_rounding(args.bridge, vel)
        return (rnd, None), notes

    if args.bridge != "sawtooth":
        (ROUNDING, PER_NOTE), rounding_notes = bridge_at(args.velocity)
        for dyn, vel in (("mf", 0.5), ("ff", 0.7)):
            same = abs(vel - args.velocity) < 1e-9
            bridge_by_dyn[dyn] = (ROUNDING, PER_NOTE) if same else bridge_at(vel)[0]
    real, spread, n_rec = cnsm_ltas(args.violin)
    body = bf.load(args.violin)
    how = "each note's own bridge force" if args.rounding == "per-note" else "a mean rounding"
    src = (
        f"fitted to the CNSM recordings of the {args.violin} ({n_rec} scales, 13 players; "
        "Zenodo 10.5281/zenodo.18696785) by scripts/violin_radiation_fit.py: the "
        f"{args.bridge} bow's bridge force ({how}, from keys at velocity {args.velocity}, the "
        "scales' dynamic) over G3-G6 through the model, "
        f"{', '.join(args.free)} free, the "
        f"expected spectrum over units {UNITS.start}-{UNITS.stop - 1}, bands from 400 Hz"
    )

    def resid(x: np.ndarray, units=UNITS, bands=FIT_LAW) -> np.ndarray:
        law = law_of(x, free, "")
        m = [bf.modes(body, vn.BODY, u, law) for u in units]
        d = (sawtooth_ltas(m, SCALE) - real)[bands]
        return d - d.mean()

    off = np.array([0.0, 0.0, 0.0, math.log(1e9), 0.0])
    before = resid(off[free])
    sol = optimize.least_squares(resid, X_ALL[free], bounds=(LO[free], HI[free]))
    law = law_of(sol.x, free, src)
    after = sol.fun
    per_unit = {u: float(np.sqrt(np.mean(resid(sol.x, [u]) ** 2))) for u in UNITS}
    per_unit_before = {u: float(np.sqrt(np.mean(resid(off[free], [u]) ** 2))) for u in UNITS}
    # the instrument played: the draw of areas (and of the tail above 6 kHz) nearest its
    # recordings, among SEARCH_UNITS
    search = {u: float(np.sqrt(np.mean(resid(sol.x, [u]) ** 2))) for u in SEARCH_UNITS}
    unit = min(search, key=search.get)
    m1 = [bf.modes(body, vn.BODY, u, law) for u in UNITS]
    m0 = [bf.modes(body, vn.BODY, u, None) for u in UNITS]
    iowa = iowa_ltas()
    iowa_model = sawtooth_ltas(m1, IOWA_NOTES)
    iowa_before = sawtooth_ltas(m0, IOWA_NOTES)
    di = (iowa_model - iowa)[FIT_LAW]
    di0 = (iowa_before - iowa)[FIT_LAW]
    # held out per dynamic: the rounding at mf against Iowa's mf, at f against Iowa's ff
    iowa_by_dyn = {}
    saved = ROUNDING, PER_NOTE
    hi = (BANDS_HZ > 4500) & (BANDS_HZ < 11_000)
    for dyn, state in bridge_by_dyn.items():
        ROUNDING, PER_NOTE = state
        mdl = sawtooth_ltas(m1, IOWA_NOTES)
        real_d = iowa_ltas(dyn)
        d = (mdl - real_d)[FIT_LAW]
        iowa_by_dyn[dyn] = {
            "rms_db": float(np.sqrt(np.mean((d - d.mean()) ** 2))),
            "model_minus_iowa_5_10k_db": float(np.mean((mdl - real_d)[hi])),
            "model_db": mdl.round(2).tolist(),
            "iowa_db": real_d.round(2).tolist(),
        }
    ROUNDING, PER_NOTE = saved
    rec = {
        "violin": args.violin,
        "air": law.air,
        "plate": law.plate,
        "stat": law.stat,
        "knee_hz": law.knee_hz,
        "slope": law.slope,
        "bridge": args.bridge,
        "velocity": args.velocity,
        "rounding": args.rounding,
        "unit": unit,
        "source": src + f"; unit {unit} the nearest draw of units 1-{SEARCH_UNITS.stop - 1}",
    }
    out_dir = Path(args.out) if args.out else OUT
    path = (out_dir if args.out else bf.RADIATION) / f"{args.violin.lower()}_law.json"
    if not args.out:
        path = bf.RADIATION / f"{args.violin.lower()}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rec, indent=1) + "\n", newline="\n")
    model = sawtooth_ltas(m1, SCALE)
    summary = {
        **rec,
        "recordings": n_rec,
        "rounding_notes": rounding_notes,
        "rounding_db": None if ROUNDING is None else ROUNDING[1].round(2).tolist(),
        "rms_db_before": float(np.sqrt(np.mean(before**2))),
        "rms_db_after": float(np.sqrt(np.mean(after**2))),
        "rms_db_per_unit": per_unit,
        "rms_db_per_unit_before": per_unit_before,
        "rms_db_unit_played": search[unit],
        "rms_db_searched_median": float(np.median(list(search.values()))),
        "iowa_rms_db_before": float(np.sqrt(np.mean((di0 - di0.mean()) ** 2))),
        "iowa_rms_db_after": float(np.sqrt(np.mean((di - di.mean()) ** 2))),
        "iowa_by_dynamic": iowa_by_dyn,
        "bands_hz": BANDS_HZ.round(1).tolist(),
        "real_db": real.round(2).tolist(),
        "real_spread_db": spread.round(2).tolist(),
        "model_db": model.round(2).tolist(),
        "model_unit_db": sawtooth_ltas(bf.modes(body, vn.BODY, unit, law), SCALE).round(2).tolist(),
        "model_before_db": sawtooth_ltas(m0, SCALE).round(2).tolist(),
        "iowa_db": iowa.round(2).tolist(),
        "iowa_model_db": iowa_model.round(2).tolist(),
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{args.violin.lower()}.json").write_text(
        json.dumps(summary, indent=1) + "\n", newline="\n"
    )
    _plot(summary, out_dir / f"{args.violin.lower()}.png")
    short = {k: v for k, v in summary.items() if not k.endswith("_db") and k != "bands_hz"}
    short["iowa_by_dynamic"] = {
        k: {kk: vv for kk, vv in v.items() if not kk.endswith("_db")}
        for k, v in iowa_by_dyn.items()
    }
    print(json.dumps(short, indent=1))


def _plot(s: dict, path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    f = np.array(s["bands_hz"])
    k = FIT
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.5), sharey=True)
    for a, (real, model, before, title) in zip(
        ax,
        (
            (s["real_db"], s["model_db"], s["model_before_db"], f"CNSM {s['violin']} scales"),
            (s["iowa_db"], s["iowa_model_db"], None, "Iowa MIS violin, mf (held out)"),
        ),
        strict=True,
    ):
        a.semilogx(f[k], np.array(real)[k], "k-o", ms=3, label="recordings")
        a.semilogx(f[k], np.array(model)[k], "C0-o", ms=3, label="model, fitted (units 1-8)")
        if before is not None:
            unit = np.array(s["model_unit_db"])[k]
            a.semilogx(f[k], unit, "C0:", label=f"model, unit {s['unit']}")
        if before is not None:
            a.semilogx(f[k], np.array(before)[k], "C3--", label="model, provisional areas")
        a.set_title(title)
        a.set_xlabel("third-octave band (Hz)")
        a.grid(True, which="both", alpha=0.3)
        a.legend()
    ax[0].set_ylabel("dB re the 400-1300 Hz bands")
    fig.tight_layout()
    fig.savefig(path, dpi=110)


if __name__ == "__main__":
    main()
