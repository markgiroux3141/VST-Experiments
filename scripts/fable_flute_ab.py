"""Short listening A/Bs for the flute's tone (docs/fable/FLUTE_TONE_FABLE.md "Experiments").

    uv run --extra fast --extra listen python scripts/fable_flute_ab.py [--only dynamics real]

Writes reports/woodwind/fable/flute_tone/ (48 kHz, every segment at the same LUFS, 0.3 s gaps;
README.md there says what to listen for):

- ``ab_dynamics_b.wav`` / ``ab_dynamics_ern.wav``: G4, D5, A5, each as the player blows it at
  -4, 0 and +4 dB (``flute_player.dynamic_scales``), on the "b" jet (the flute before the tone
  round) and on the same cells with the measured jet growth (ALPHA_I_H 0.195, DELTA_D_SCALE
  2.25: Ernoult's fit). Loudness-matched, so only the colour differs: which is the soft one?
- ``ab_dynamics_ern_tuned.wav``: the same nine notes on the cells and breath noise of
  ``sarabande_ern_level2``, each note's pitch held by the lip coverage (the uncovered window's
  radius, found per note from three trial coverages): what a player does as the breath rises.
- ``ab_real_vs_model.wav``: per note G4, D5, A5, D6: the Iowa flute pp, then mf; the model "b"
  (its mf cell); the model on the measured growth, its soft cell and its mf cell.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy import signal

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from varimu.woodwind import flute as fl  # noqa: E402
from varimu.woodwind import flute_lab as jetx  # noqa: E402
from varimu.woodwind import flute_player as fp  # noqa: E402
from varimu.woodwind import reference as ref  # noqa: E402
from varimu.woodwind.air import FS_SIM  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "reports" / "woodwind" / "fable" / "flute_tone"
# The jet before 2026-12-02's adoption ("b": the discovery's starting point, jet.py's defaults then,
# kept here to reproduce the record) and the measured growth on it.
TONE_B = {"B_OVER_H": 0.75, "JET_NOISE": 0.0, "ETA_SAT": 0.0, "JET_NOISE_PULSED": False,
          "ALPHA_I_H": 0.4, "DELTA_D_SCALE": 1.0}  # fmt: skip
ERN = {**TONE_B, "ALPHA_I_H": 0.195, "DELTA_D_SCALE": 2.25}
SECONDS = 1.3
FS = 48_000


def _note(job: dict) -> tuple[str, np.ndarray]:
    cell = dict(job["cell"])
    if "p_abs" in job:
        cell["p"] = job["p_abs"]
    cell["wh"] = cell["wh"] / job.get("h_scale", 1.0)
    out = jetx.held(
        job["midi"],
        cell,
        seconds=SECONDS,
        rise_s=0.02,
        turb=job.get("turb", 0.003),
        **job["consts"],
    )
    y = signal.resample_poly(out["radiated"], FS, int(FS_SIM))
    return job["key"], y


def _fable_cells(name: str) -> dict[int, dict]:
    res = json.loads((OUT / f"{name}.json").read_text(encoding="utf-8"))
    return {int(v["final"]["midi"]): {k: v["final"][k] for k in jetx.CELL_KEYS if k in v["final"]}
            for v in res["notes"].values() if v}  # fmt: skip


def _match(z: np.ndarray) -> np.ndarray:
    from varimu.invented import common

    z = z * common.loudness_gain(z)
    fade = int(0.015 * FS)
    z = z.copy()
    z[:fade] *= np.linspace(0, 1, fade)
    z[-fade:] *= np.linspace(1, 0, fade)
    return z


def _write(name: str, parts: list[np.ndarray]) -> None:
    import soundfile as sf

    gap = np.zeros(int(0.3 * FS))
    out = np.concatenate([np.concatenate([_match(p), gap]) for p in parts])
    out *= min(1.0, 0.99 / np.max(np.abs(out)))
    sf.write(OUT / f"{name}.wav", out.astype(np.float32), FS, subtype="FLOAT")
    print(f"wrote {OUT / name}.wav ({out.size / FS:.1f} s)")


def dynamics() -> None:
    cells = jetx.cells("search_v5,search_v4a")
    jobs = []
    for tone, consts in (("b", TONE_B), ("ern", ERN)):
        for m in (67, 74, 81):
            for d in (-4.0, 0.0, 4.0):
                p_abs, hs = fp.dynamic_scales(d, cells[m]["p"])
                jobs.append({"key": f"{tone}/{m}/{d}", "midi": m, "cell": cells[m],
                             "consts": consts, "p_abs": p_abs, "h_scale": hs})  # fmt: skip
    with ProcessPoolExecutor(6) as ex:
        got = dict(ex.map(_note, jobs))
    for tone in ("b", "ern"):
        order = [(m, d) for m in (67, 74, 81) for d in (-4.0, 0.0, 4.0)]
        _write(f"ab_dynamics_{tone}", [got[f"{tone}/{m}/{d}"] for m, d in order])


def _cents(job: dict) -> tuple[str, float]:
    cell = dict(job["cell"])
    cell["p"] = job["p_abs"]
    cell["wh"] = cell["wh"] / job["h_scale"]
    out = jetx.held(job["midi"], cell, seconds=0.8, **job["consts"])
    return job["key"], jetx.inside(out)["cents"]


def tuned() -> None:
    """The level take's flute at -4 / 0 / +4 dB with the coverage holding the pitch."""
    res = json.loads((OUT / "search_ern_pp_level3.json").read_text(encoding="utf-8"))
    cells = _fable_cells("search_ern_pp_level3")
    consts = {**ERN, "JET_NOISE": 0.008, "JET_NOISE_HZ": 1500.0, "JET_NOISE_PULSED": True}
    turb = float(res["global"].get("turb", 0.003))
    base, trials = {}, []
    for m in (67, 74, 81):
        for d in (-4.0, 0.0, 4.0):
            p_abs, hs = fp.dynamic_scales(d, cells[m]["p"])
            base[(m, d)] = {"midi": m, "cell": cells[m], "consts": consts, "p_abs": p_abs,
                            "h_scale": hs}  # fmt: skip
            for k in (0.88, 1.0, 1.12):
                cell = {**cells[m], "window_r": cells[m]["window_r"] * k}
                trials.append({**base[(m, d)], "cell": cell, "key": f"{m}/{d}/{k}"})
    with ProcessPoolExecutor(6) as ex:
        cents = dict(ex.map(_cents, trials))
    jobs = []
    for (m, d), job in base.items():
        ks = np.array([0.88, 1.0, 1.12])
        cs = np.array([cents[f"{m}/{d}/{k}"] for k in ks])
        slope, icpt = np.polyfit(ks, cs, 1)
        k0 = float(np.clip(-icpt / slope, 0.75 * fl.WINDOW_R_M / cells[m]["window_r"],
                           1.15 * fl.WINDOW_R_M / cells[m]["window_r"]))  # fmt: skip
        print(f"{m} {d:+.0f} dB: {cs[1]:+.0f} c at the cell's coverage; window x {k0:.2f}")
        cell = {**cells[m], "window_r": cells[m]["window_r"] * k0}
        jobs.append({**job, "cell": cell, "key": f"{m}/{d}", "turb": turb})
    with ProcessPoolExecutor(6) as ex:
        got = dict(ex.map(_note, jobs))
        after = dict(ex.map(_cents, jobs))
    for key, c in after.items():
        print(f"  {key}: {c:+.1f} c")
    order = [(m, d) for m in (67, 74, 81) for d in (-4.0, 0.0, 4.0)]
    _write("ab_dynamics_ern_tuned", [got[f"{m}/{d}"] for m, d in order])


def real() -> None:
    notes = (67, 74, 81, 86)
    b = jetx.cells("search_v5,search_v4a")
    soft, mf = _fable_cells("search_ern_pp"), _fable_cells("search_ern_mf")
    jobs = []
    for m in notes:
        jobs.append({"key": f"b/{m}", "midi": m, "cell": b[m], "consts": TONE_B})
        jobs.append({"key": f"soft/{m}", "midi": m, "cell": soft[m], "consts": ERN})
        jobs.append({"key": f"mf/{m}", "midi": m, "cell": mf[m], "consts": ERN})
    with ProcessPoolExecutor(6) as ex:
        got = dict(ex.map(_note, jobs))
    iowa: dict[str, dict[int, np.ndarray]] = {"pp": {}, "mf": {}}
    octs_pp = {"B3B4": range(59, 72), "B4Bb5": range(71, 83), "C6Bb6": range(84, 95)}
    for octave in octs_pp:
        iowa["pp"].update(ref.notes("pp", octave, ref.Set(ref.IOWA_FLUTE, "Flute.nonvib", octs_pp)))
    for octave in ref.FLUTE_OCTAVES:
        iowa["mf"].update(ref.notes("mf", octave, ref.FLUTE))
    parts = []
    for m in notes:
        for dyn in ("pp", "mf"):
            if m in iowa[dyn]:
                parts.append(signal.resample_poly(iowa[dyn][m], FS, 44100)[: int(SECONDS * FS)])
        parts += [got[f"b/{m}"], got[f"soft/{m}"], got[f"mf/{m}"]]
    _write("ab_real_vs_model", parts)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", default=["dynamics", "real"])
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if "dynamics" in a.only:
        dynamics()
    if "tuned" in a.only:
        tuned()
    if "real" in a.only:
        real()


if __name__ == "__main__":
    main()
