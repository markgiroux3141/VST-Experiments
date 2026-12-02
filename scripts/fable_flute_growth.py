"""The jet's growth against frequency, tried on held notes
(docs/fable/FLUTE_TONE_FABLE.md WP6 and section 8).

    uv run --extra fast --extra listen python scripts/fable_flute_growth.py
        [--emb search_ern_pp_level3] [--notes 60 64 67 74 81 86] [--scales 0.8 1.0] [--name growth]

Each note is held on its cell with the approved take's jet (the measured growth, its breath
noise) under:

- ``rust``: the flute as it is (``jet.simulate``);
- ``flat``: ``fable.jetfreq``'s kernel path with the flat growth: must match ``rust``;
- ``k<SCALE>``: de la Cuadra's measured growth curve times SCALE in the kernel.

For ``flat`` and the first scale the breath also runs at x 0.9 and x 1.1, for each partial's
sensitivity d ln a_n / d ln p (Fletcher 1975 Table I: 1, 2, 4, 7 at C4 and 2, 5, 5, 5 at C5).
Prints per note: the register, pitch, level, the jet's swing, h2-h8 re h1, the brightness and
the speech, beside Iowa's pp and mf notes. Writes reports/woodwind/fable/flute_tone/<name>.json.
The kernel runs in Python: about 7 s per note.
"""

from __future__ import annotations

import argparse
import json
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

from varimu.woodwind import jet  # noqa: E402
from varimu.woodwind.air import hz  # noqa: E402
from varimu.woodwind.fable import jetfreq, jetx  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "reports" / "woodwind" / "fable" / "flute_tone"
NOISE = {"JET_NOISE": 0.008, "JET_NOISE_HZ": 1500.0, "JET_NOISE_PULSED": True}
TURB = 0.0005
_N = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


def name_of(m: int) -> str:
    return f"{_N[m % 12]}{m // 12 - 1}"


def cells_of(name: str) -> tuple[dict[int, dict], dict]:
    res = json.loads((OUT / f"{name}.json").read_text(encoding="utf-8"))
    cells = {
        int(v["final"]["midi"]): {k: v["final"][k] for k in jetx.CELL_KEYS if k in v["final"]}
        for v in res["notes"].values()
        if v
    }
    consts = {k: v for k, v in res["global"].items() if k != "turb"}
    return cells, {**consts, **NOISE}


def run(job: dict) -> dict:
    cell = {**job["cell"], "p": job["cell"]["p"] * job["p_scale"]}
    sim = None
    if job["cond"] != "rust":
        jetfreq.MODE = "flat" if job["cond"] == "flat" else "measured"
        jetfreq.SCALE = job.get("scale", 1.0)
        sim = jetfreq.simulate
    out = jetx.held(job["midi"], cell, turb=TURB, simulate=sim, **job["consts"])
    r = jetx.inside(out)
    r["speak_ms"] = jetx.speak_ms(out)
    extra = {}
    if job["cond"] not in ("rust", "flat") and job["p_scale"] == 1.0:
        emb = out["emb"]
        with jetx.consts(**job["consts"]):
            f = hz(job["midi"]) * np.arange(1, 9)
            wa = max(emb.jet_w_m - jet.DEAD_M, 0.5e-3)
            jetfreq.MODE, flat_mode = "flat", jetfreq.MODE
            ref = jetfreq.realized(f, r["uj"], emb.lip_h_m, emb.jet_w_m, wa, 96000.0)
            jetfreq.MODE = flat_mode
            got = jetfreq.realized(f, r["uj"], emb.lip_h_m, emb.jet_w_m, wa, 96000.0)
        # The kernel's gain per harmonic re the flat growth's (the edge's averaging in both).
        extra["kernel_re_flat_db"] = np.round(20 * np.log10(np.abs(got / ref) + 1e-9), 1).tolist()
        extra["omega_h_over_uj"] = float(2 * np.pi * hz(job["midi"]) * emb.lip_h_m / r["uj"])
    return {"midi": job["midi"], "cond": job["cond"], "p_scale": job["p_scale"], **r, **extra}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--emb", default="search_ern_pp_level3")
    ap.add_argument("--notes", type=int, nargs="*", default=[60, 64, 67, 74, 81, 86])
    ap.add_argument("--scales", type=float, nargs="*", default=[0.8, 1.0])
    ap.add_argument("--name", default="growth")
    a = ap.parse_args()
    cells, consts = cells_of(a.emb)
    jobs = []
    for m in a.notes:
        base = {"midi": m, "cell": cells[m], "consts": consts}
        jobs.append({**base, "cond": "rust", "p_scale": 1.0})
        for ps in (0.9, 1.0, 1.1):
            jobs.append({**base, "cond": "flat", "p_scale": ps})
        for k, sc in enumerate(a.scales):
            for ps in (0.9, 1.0, 1.1) if k == 0 else (1.0,):
                jobs.append({**base, "cond": f"k{sc}", "scale": sc, "p_scale": ps})
    with ProcessPoolExecutor(6) as ex:
        rows = list(ex.map(run, jobs))
    (OUT / f"{a.name}.json").write_text(json.dumps(rows, indent=0), encoding="utf-8")
    sv = json.loads((OUT / "survey.json").read_text(encoding="utf-8"))
    conds = ["rust", "flat"] + [f"k{sc}" for sc in a.scales]
    for m in a.notes:
        print(f"\n{name_of(m)}  cell {cells[m]}")
        for s in ("iowa_nonvib_pp", "iowa_nonvib_mf"):
            d = sv[s].get(str(m))
            if d:
                hs = " ".join(f"{v:5.0f}" for v in d["h_db"][1:8])
                print(f"   {s:14s} {'':40s} h2-h8 {hs}   >3k {d['above_3k_db']:6.1f}"
                      f"  h5+/h2-4 {d['upper_re_body_db']:6.1f}")  # fmt: skip
        for c in conds:
            sub = {r["p_scale"]: r for r in rows if r["midi"] == m and r["cond"] == c}
            r = sub[1.0]
            ok = abs(r["cents"]) < 50 and (r["t1"] or 0) > 0.05
            hs = " ".join(f"{v:5.0f}" for v in r["rad_h_db"][1:8])
            print(f"   {c:14s} {r['cents']:+5.0f} c  {r['spl_db']:5.1f} dB"
                  f"  eta/b {r['eta_over_b']:4.2f}  speak {r['speak_ms']:4.0f} ms  h2-h8 {hs}"
                  f"   >3k {r['above_3k_db'] or 0:6.1f}"
                  f"  h5+/h2-4 {r['upper_re_body_db'] or 0:6.1f}"
                  + ("" if ok else "   OFF THE NOTE"))  # fmt: skip
            if 0.9 in sub and 1.1 in sub:
                lo, hi = (np.asarray(sub[x]["rad_h_pa"][:6]) for x in (0.9, 1.1))
                sens = np.log(hi / lo) / np.log(1.1 / 0.9)
                print(
                    f"   {'':14s} d ln a_n / d ln p, n = 1-6: "
                    + " ".join(f"{v:+5.1f}" for v in sens)
                )
            if "kernel_re_flat_db" in r:
                print(f"   {'':14s} omega h / Uj {r['omega_h_over_uj']:.3f}; the kernel's gain"
                      f" re flat, h1-h8, dB: {r['kernel_re_flat_db']}")  # fmt: skip


if __name__ == "__main__":
    main()
