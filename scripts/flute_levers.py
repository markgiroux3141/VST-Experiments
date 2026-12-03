"""What the player's levers do to the model's tone (docs/fable/FLUTE_TONE_FABLE.md
"Experiments": the breath's reach into the partials, the lips' inverted colour).

    uv run --extra fast --extra listen python scripts/flute_levers.py [--notes 67 74 81 86]

Held notes on the main flute's cells (config/woodwind/flute.json; ``--emb`` a search's instead):

- **breath**: p x 0.9 / 1.0 / 1.1 at the cell; each radiated partial's sensitivity
  d ln a_n / d ln p. Fletcher (JASA 57, 1975, Table I) measured a vibrato of +-10 % pressure
  moving the partials by delta_n = 0.1, 0.2, 0.4, 0.7 (C4, n = 1-4) and 0.2, 0.5, 0.5, 0.5 (C5):
  sensitivities 1, 2, 4, 7 and 2, 5, 5, 5;
- **lips**: the lip opening x 0.7-1.6 at the cell's breath (the aim keeping its y0 / h), as
  ``flute_player`` scales it for a dynamic: the level and the colour;
- **dynamic**: the player's own mapping, ``flute_player.note_scales`` at -4 .. +4 dB on the line's
  breath (breath and lips together, raised to a note's register floor).

The guard against the old fault (soft notes the brightest): the dynamic's +4 dB must measure
brighter above 3 kHz than its -4 dB (``tests/test_flute_tone.py`` checks three notes).

Writes reports/woodwind/flute/tone/levers.json and prints the tables.
"""

from __future__ import annotations

import argparse
import json
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

from varimu.woodwind import flute as fl  # noqa: E402
from varimu.woodwind import flute_lab as jetx  # noqa: E402
from varimu.woodwind import flute_player as fp  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "reports" / "woodwind" / "flute" / "tone"
# name -> (searches or None for the main flute's cells, jet constants over the defaults)
TONES: dict[str, tuple[str | None, dict]] = {"main": (None, {})}
_N = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


def name_of(m: int) -> str:
    return f"{_N[m % 12]}{m // 12 - 1}"


def run(job: dict) -> dict:
    cell = dict(job["cell"])
    cell["p"] = cell["p"] * job.get("p_scale", 1.0) if "p_abs" not in job else job["p_abs"]
    cell["wh"] = cell["wh"] / job.get("h_scale", 1.0)  # h = W / wh; y0 = yh h follows
    out = jetx.held(job["midi"], cell, turb=job["turb"], **job["consts"])
    r = jetx.inside(out)
    r["speak_ms"] = jetx.speak_ms(out)
    return {**{k: job[k] for k in ("tone", "midi", "kind", "x")}, **r}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--notes", type=int, nargs="*", default=[60, 67, 72, 74, 81, 86])
    ap.add_argument("--variant", nargs="*", default=[],
                    help="NAME=main:K=V:K=V ..., the main flute with jet constants or cell "
                         "values (cell.wh=8) changed; only the variants run")  # fmt: skip
    ap.add_argument("--emb", default=None, help="a search's cells in place of the main flute's")
    ap.add_argument("--name", default="levers")
    a = ap.parse_args()
    cell_over: dict[str, dict] = {}
    if a.variant:
        base_tones = dict(TONES)
        TONES.clear()
        for item in a.variant:
            name, spec = item.split("=", 1)
            base, *kvs = spec.split(":")
            emb, consts = base_tones[base]
            consts = dict(consts)
            cell_over[name] = {}
            for kv in kvs:
                k, v = kv.split("=")
                val = (
                    float(v)
                    if v.replace(".", "").replace("-", "").replace("e", "").isdigit()
                    else v
                )
                if k.startswith("cell."):
                    cell_over[name][k[5:]] = val
                else:
                    consts[k] = val
            TONES[name] = (emb, consts)
    jobs = []
    turb = fl.main_flute().turb
    if a.emb:
        TONES.update({k: (a.emb, c) for k, (_, c) in TONES.items()})
    for tone, (emb, consts) in TONES.items():
        cells = jetx.cells(emb) if emb else jetx.main_cells()
        line = fp.Cells(cells)
        for m in a.notes:
            cells[m] = {**cells[m], **cell_over.get(tone, {})}
            base = {"tone": tone, "midi": m, "cell": cells[m], "consts": consts, "turb": turb}
            for ps in (0.9, 1.0, 1.1):
                jobs.append({**base, "kind": "breath", "x": ps, "p_scale": ps})
            for hs in (0.7, 0.85, 1.25, 1.6):
                jobs.append({**base, "kind": "lips", "x": hs, "h_scale": hs})
            for d in (-4.0, -2.0, 0.0, 2.0, 4.0):
                p_abs, hs = fp.note_scales(m, d, line.breath(m))
                jobs.append({**base, "kind": "dynamic", "x": d, "p_abs": p_abs, "h_scale": hs})
    with ProcessPoolExecutor(6) as ex:
        rows = list(ex.map(run, jobs))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{a.name}.json").write_text(json.dumps(rows, indent=0), encoding="utf-8")
    for tone in TONES:
        print(f"\n===== tone {tone} =====")
        for m in a.notes:
            sub = [r for r in rows if r["tone"] == tone and r["midi"] == m]
            br = {r["x"]: r for r in sub if r["kind"] == "breath"}
            a_lo, a_hi = (np.asarray(br[x]["rad_h_pa"][:6]) for x in (0.9, 1.1))
            sens = np.log(a_hi / a_lo) / np.log(1.1 / 0.9)
            c0 = br[1.0]
            print(f"\n{name_of(m)}: eta/b {c0['eta_over_b']:.2f} tau/T {c0['tau_over_T']:.2f} "
                  f"SPL {c0['spl_db']:.1f}  d ln a_n / d ln p, n = 1-6: "
                  + " ".join(f"{v:+5.1f}" for v in sens))  # fmt: skip
            print(
                "   kind      x    SPL  cents  eta/b    t1  >3k dB  up/body  speak ms   "
                "h2..h6 re h1"
            )
            for kind in ("lips", "dynamic"):
                mid = [{**c0, "kind": kind, "x": 1.0}] if kind == "lips" else []
                pts = sorted([r for r in sub if r["kind"] == kind] + mid, key=lambda r: r["x"])
                for r in pts:
                    ok = abs(r["cents"]) < 60
                    print(f"   {kind:8s} {r['x']:+5.2f} {r['spl_db']:5.1f} {r['cents']:+6.0f} "
                          f"{r['eta_over_b']:6.2f} {r['t1'] or 0:5.2f} "
                          f"{r['above_3k_db'] or 0:7.1f} "
                          f"{r['upper_re_body_db'] or 0:8.1f} {r['speak_ms']:8.0f}   "
                          + " ".join(f"{v:5.0f}" for v in r["rad_h_db"][1:6])
                          + ("" if ok else "   (off the note)"))  # fmt: skip


if __name__ == "__main__":
    main()
