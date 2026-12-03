"""Fast détaché against the Philharmonia violinist's (docs/VIOLIN_PLAN.md "Double stops' leftovers":
the bow change's double slipping).

After a bow change the model's stopped strings can lock into two slips a period for 50-150 ms
(slip intervals 0.47 / 0.53, 0.27 / 0.73 periods) before Helmholtz motion returns; open strings
settle at once. Two slips a period weaken the odd harmonics against the even ones (evenly spaced,
the sound an octave up), so the measure is the sound's: per 20 ms Hann frame every 10 ms from
each onset, the odd harmonics' power (1, 3, 5, 7) over the even (2, 4, 6, 8), in dB; a note's
**dip** is its late frames' median (the last 40 % before the next onset) minus its lowest frame
in 20-150 ms. ``reference``: the violinist's détaché phrases (repeated notes, a bow each: their
rate, the dips); ``model``: the same notes repeated at each phrase's rate and dynamic, each its
own bow, the same measure, and the strings' slips (the share of notes whose judged part has two
slips a period).

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_detache.py reference
    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_detache.py model [--set K=V ...] [--name N]

-> reports/violin/detache/{reference,<name>}.json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "violin" / "detache"
sys.path.insert(0, str(ROOT / "scripts"))
FRAME_S = 0.02
HOP_S = 0.01
EARLY_S = (0.02, 0.15)
# the violinist's dynamics -> the player's velocity (pp 0.2, mf 0.5, f 0.7, ff 0.9: the map's
# points; mp between pp and mf, provisional)
DYN_VEL = {"mezzo-piano": 0.35, "mezzo-forte": 0.5, "forte": 0.7, "fortissimo": 0.9}
LEAD_S = 0.4
N_NOTES = 12


def odd_even_profile(x: np.ndarray, fs: float, f0: float, ons: list[float]) -> list[dict]:
    """Per note (onset to the next): frames' odd / even harmonic power in dB, and the dip."""
    w = int(FRAME_S * fs)
    nf = 16 * w
    f = np.fft.rfftfreq(nf, 1 / fs)
    win = np.hanning(w)
    odd = np.zeros(f.size, bool)
    even = np.zeros(f.size, bool)
    for k in range(1, 9):
        band = (f > k * f0 * 0.95) & (f < k * f0 * 1.05)
        (odd if k % 2 else even)[:] |= band
    rows = []
    for a, b in zip(ons[:-1], ons[1:], strict=False):
        prof = []
        t = a
        while t + FRAME_S <= b:
            y = x[int(t * fs) : int(t * fs) + w]
            sp = np.abs(np.fft.rfft((y - y.mean()) * win, n=nf)) ** 2
            prof.append(10 * np.log10((sp[odd].sum() + 1e-30) / (sp[even].sum() + 1e-30)))
            t += HOP_S
        prof = np.array(prof)
        if prof.size < 6:
            continue
        tt = np.arange(prof.size) * HOP_S
        late = prof[tt >= 0.6 * (b - a - FRAME_S)]
        early = prof[(tt >= EARLY_S[0]) & (tt <= EARLY_S[1]) & (tt < 0.6 * (b - a - FRAME_S))]
        if not late.size or not early.size:
            continue
        rows.append(
            {
                "late_db": round(float(np.median(late)), 2),
                "dip_db": round(float(np.median(late) - early.min()), 2),
                "profile_db": [round(float(v), 1) for v in prof],
            }
        )
    return rows


def _summ(rows: list[dict]) -> dict:
    d = np.array([r["dip_db"] for r in rows])
    return {
        "notes": int(d.size),
        "dip_db_median": round(float(np.median(d)), 2),
        "dip_db_quartiles": [round(float(v), 2) for v in np.percentile(d, (25, 75))],
        "dip_over_10db_share": round(float(np.mean(d > 10)), 3),
    }


def reference() -> dict:
    import violin_spiccato as vs

    from varimu.violin import philharmonia as ph

    phrases = []
    for s in ph.samples("arco-detache"):
        x, fs = ph.load(s)
        # on-the-string bow changes dip only a few dB: a 4 dB rise; the last note to the file's end
        ons = vs.onsets(x, fs, rise_db=4.0)
        if len(ons) < 3:
            continue
        ons = ons + [x.size / fs]
        f0 = 440 * 2 ** ((s.midi - 69) / 12)
        rows = odd_even_profile(x, fs, f0, ons)
        if not rows:
            continue
        ioi = float(np.median(np.diff(ons[:-1])))
        phrases.append(
            {
                "note": s.note,
                "midi": s.midi,
                "dynamic": s.dynamic,
                "ioi_s": round(ioi, 3),
                "summary": _summ(rows),
                "rows": rows,
            }
        )
        print(s.note, s.dynamic, f"{1 / ioi:.1f} a second", phrases[-1]["summary"])
    allrows = [r for p in phrases for r in p["rows"]]
    return {"phrases": phrases, "summary": _summ(allrows)}


def _model_job(job: tuple) -> dict:
    import importlib

    import violin_listen as vl

    from varimu.violin import engine as en
    from varimu.violin import player
    from varimu.violin import violin as vn
    from varimu.woodwind.air import Event

    note, midi, dyn, ioi, settings, seed = job
    importlib.reload(player)  # pool workers keep module state
    for kv in settings:
        k, v = kv.split("=")
        setattr(player, k, type(getattr(player, k))(v))
    vel = DYN_VEL[dyn]
    starts = [LEAD_S + k * ioi for k in range(N_NOTES)]
    events = []
    for a in starts:
        events += [Event(a, midi, True, vel), Event(a + ioi - 1e-3, midi, False)]
    t1 = starts[-1] + ioi
    ctl, plan = player.perform(
        events,
        t1 + 0.4,
        (vn.LENGTH_M,) * 4,
        seed=seed,
        natural=True,
        vibrato=True,
        tensions_n=tuple(vn.tensions_n()),
        strokes=[(a, a + ioi) for a in starts],
    )
    out = vn.simulate(ctl)
    fs = en.FS_SIM
    f0 = 440 * 2 ** ((midi - 69) / 12)
    x = vn.to_wav(out["radiated"], 48_000)
    rows = odd_even_profile(x, 48_000.0, f0, starts + [t1])
    p = plan.notes[0][2]
    two = 0
    for a in starts:
        lo, hi = int((a + 0.4 * ioi) * fs), int((a + ioi) * fs)
        v = ctl.bow_v_m_s[lo:hi]
        dv = out["slip"][lo:hi, p.string] * np.sign(v + 1e-12)
        two += vl.classify(dv, f0, float(np.median(np.abs(v))), fs) == "multiple"
    return {
        "note": note,
        "dynamic": dyn,
        "string": "GDAE"[p.string],
        "finger": p.finger,
        "ioi_s": ioi,
        "summary": _summ(rows),
        "multiple_share": round(two / len(starts), 3),
        "rows": rows,
    }


def model(settings: list[str], ref: dict, seed: int, workers: int) -> dict:
    jobs = [
        (p["note"], p["midi"], p["dynamic"], p["ioi_s"], settings, seed) for p in ref["phrases"]
    ]
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    with ProcessPoolExecutor(workers) as ex:
        res = list(ex.map(_model_job, jobs))
    for r, p in zip(res, ref["phrases"], strict=True):
        print(
            f"{r['note']:4s} {r['dynamic']:12s} {r['string']}{r['finger']} model {r['summary']} "
            f"multiple {r['multiple_share']}  | violinist {p['summary']}"
        )
    allrows = [x for r in res for x in r["rows"]]
    summ = _summ(allrows)
    summ["multiple_share"] = round(float(np.mean([r["multiple_share"] for r in res])), 3)
    print("model", summ, "| violinist", ref["summary"])
    return {"set": settings, "seed": seed, "phrases": res, "summary": summ}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["reference", "model"])
    ap.add_argument("--set", nargs="*", default=[])
    ap.add_argument("--name", default="model")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if args.mode == "reference":
        res, name = reference(), "reference"
    else:
        ref = json.loads((OUT / "reference.json").read_text(encoding="utf-8"))
        res, name = model(args.set, ref, args.seed, args.workers), args.name
    (out / f"{name}.json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
