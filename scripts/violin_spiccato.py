"""Off-the-string strokes (docs/VIOLIN_PLAN.md "Off-the-string strokes"): the Philharmonia
violinist's spiccato measured first, then the model's bouncing bow the same way.

``reference``: each spiccato phrase (repeated notes, a bow each) through
``philharmonia.articulated`` (spacing, attack, fall, the level before the next note) and
``stroke_envelope``, and against the same violinist's staccato phrase at its pitch and dynamic
(the bow stopping on the string instead of leaving it: the cleanest pair, one player, one room)
and his ordinary note: harmonics, centroid, the floor between harmonics, the noise per octave
(``philharmonia.interharmonic``), and how soon a stroke speaks (the harmonic share of its first
and its middle 20 ms) -> ``reports/violin/spiccato/reference.json``.

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_spiccato.py reference
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
OUT = ROOT / "reports" / "violin" / "spiccato"


def _f0(m: int) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


def onsets(x: np.ndarray, fs: float, rise_db: float = 10.0, min_gap_s: float = 0.12) -> list:
    """``philharmonia.articulated``'s onsets, in seconds."""
    from varimu.violin import philharmonia as ph

    t, db = ph.envelope_db(x, fs, win_s=0.01, hop_s=0.002)
    hop = t[1] - t[0]
    w = int(0.04 / hop)
    ons = []
    i = w
    while i < db.size:
        lo = int(np.argmin(db[i - w : i])) + i - w
        if db[i] - db[lo] >= rise_db and db[i] > np.percentile(db, 99) - 30:
            ons.append(t[lo])
            i = lo + int(min_gap_s / hop)
            continue
        i += 1
    return ons


def share(y: np.ndarray, fs: float, f0: float) -> float:
    """The share of a short window's power within +-3 % of a harmonic of f0 (k = 1..20)."""
    w = y.size
    sp = np.abs(np.fft.rfft((y - y.mean()) * np.hanning(w), n=8 * w)) ** 2
    f = np.fft.rfftfreq(8 * w, 1 / fs)
    m = (f > 0.5 * f0) & (f < min(fs / 2.2, 21 * f0))
    hm = np.zeros_like(m)
    for k in range(1, 21):
        hm |= (f > k * f0 * 0.97) & (f < k * f0 * 1.03)
    tot = sp[m].sum()
    return float(sp[m & hm].sum() / tot) if tot > 0 else float("nan")


def stroke_shares(x: np.ndarray, fs: float, f0: float, win_s: float = 0.02) -> dict:
    """Per stroke (to the next onset): the harmonic share of its first ``win_s`` (the landing)
    and of the ``win_s`` around its level's peak; medians over the strokes."""
    from varimu.violin import philharmonia as ph

    ons = onsets(x, fs)
    w = int(win_s * fs)
    first, peak = [], []
    t, db = ph.envelope_db(x, fs, win_s=0.01, hop_s=0.002)
    for a, b in zip(ons[:-1], ons[1:], strict=False):
        i0 = int(a * fs)
        if i0 + w > x.size:
            break
        first.append(share(x[i0 : i0 + w], fs, f0))
        m = (t >= a) & (t < b)
        tp = t[m][int(np.argmax(db[m]))]
        j = max(int(tp * fs) - w // 2, 0)
        peak.append(share(x[j : j + w], fs, f0))
    if not first:
        return {}
    return {
        "first_share": round(float(np.median(first)), 3),
        "peak_share": round(float(np.median(peak)), 3),
    }


def noise_profile(
    x: np.ndarray, fs: float, f0: float, win_s: float = 0.04, hop_s: float = 0.01, span_s=0.25
) -> dict:
    """Where in a stroke the noise lies: from each onset, 40 ms Hann frames every 10 ms; per
    frame the noise between harmonics (the median power density in the middle 40 % of the gaps,
    0.5-8 kHz, as the power in one f0) re the frame's harmonic power (+-3 % of k f0, k f0 < 8 kHz),
    and the frame's level re the stroke's loudest frame; medians over the strokes."""
    ons = onsets(x, fs)
    w, h = int(win_s * fs), int(hop_s * fs)
    nf = 8 * w
    f = np.fft.rfftfreq(nf, 1 / fs)
    win = np.hanning(w)
    frac = f / f0 - np.floor(f / f0)
    gap = (np.abs(frac - 0.5) < 0.2) & (f >= max(500.0, 1.5 * f0)) & (f < 8000.0)
    hm = np.zeros(f.size, bool)
    for k in range(1, int(8000.0 / f0) + 1):
        hm |= (f > k * f0 * 0.97) & (f < k * f0 * 1.03)
    rows_n, rows_l = [], []
    for a, b in zip(ons[:-1], ons[1:], strict=False):
        i0 = int(a * fs)
        nfr = min(int(span_s / hop_s), int((b - a) / hop_s))
        nn, ll = np.full(int(span_s / hop_s), np.nan), np.full(int(span_s / hop_s), np.nan)
        for j in range(nfr):
            y = x[i0 + j * h : i0 + j * h + w]
            if y.size < w:
                break
            sp = np.abs(np.fft.rfft((y - y.mean()) * win, n=nf)) ** 2
            hp = float(sp[hm].sum())
            if hp <= 0 or not np.any(gap):
                continue
            nn[j] = 10 * np.log10(float(np.median(sp[gap])) * f0 / (f[1] - f[0]) / hp + 1e-30)
            ll[j] = 10 * np.log10(hp + 1e-30)
        ll -= np.nanmax(ll) if np.any(np.isfinite(ll)) else 0.0
        rows_n.append(nn)
        rows_l.append(ll)
    if not rows_n:
        return {}
    with np.errstate(all="ignore"):
        return {
            "noise_db": [round(float(v), 2) for v in np.nanmedian(np.array(rows_n), axis=0)],
            "level_db": [round(float(v), 2) for v in np.nanmedian(np.array(rows_l), axis=0)],
        }


def phrase_row(x, fs, f0: float) -> dict:
    from varimu.violin import philharmonia as ph

    r = ph.articulated(x, fs)
    if not r.get("notes"):
        return {}
    r["envelope_db"] = ph.stroke_envelope(x, fs)
    r["profile"] = noise_profile(x, fs, f0)
    r["spectrum"] = ph.spectrum(x, fs, f0)
    r["noise"] = ph.interharmonic(x, fs, f0)
    # the landing's two-slips-a-period phase by its sound (violin_detache.odd_even_profile: each
    # note from its onset to the next, the phrase's last to the file's end)
    from violin_detache import odd_even_profile

    ons = onsets(x, fs)
    r["dips_db"] = [d["dip_db"] for d in odd_even_profile(x, fs, f0, ons + [x.size / fs])]
    return r


def _pct(v) -> list:
    v = [a for a in v if a is not None and np.isfinite(a)]
    return [round(float(q), 3) for q in np.percentile(v, (25, 50, 75))] if v else []


def summarize(rows: list, key: str) -> dict:
    """Medians and quartiles over the phrases; paired differences against ``key``'s rows."""
    out: dict = {"phrases": len(rows)}
    for k in ("ioi_s", "attack_s", "fall10_s", "end_db", "first_share", "peak_share"):
        out[k] = _pct([r["self"].get(k) for r in rows])
    from violin_articulations import _median_env

    out["envelope_db"] = _median_env([r["self"]["envelope_db"] for r in rows])
    for who in ("self", key):
        dips = [d for r in rows if r.get(who) for d in r[who].get("dips_db", [])]
        if dips:
            out[f"dip_db_{who}"] = _pct(dips) + [round(float(np.mean(np.array(dips) > 10)), 3)]
    pr = [r for r in rows if r.get(key) and r[key].get("spectrum") and r["self"].get("spectrum")]
    if not pr:
        return out
    out[f"vs_{key}"] = {"pairs": len(pr)}
    d = out[f"vs_{key}"]
    a = [r["self"]["spectrum"] for r in pr]
    b = [r[key]["spectrum"] for r in pr]
    d["harm_diff_db"] = [
        round(float(v), 2)
        for v in np.median(
            [np.array(x["harm_db"]) - np.array(y["harm_db"]) for x, y in zip(a, b, strict=True)],
            axis=0,
        )
    ]
    d["centroid_ratio"] = _pct(
        [x["centroid_hz"] / y["centroid_hz"] for x, y in zip(a, b, strict=True)]
    )
    d["floor_diff_db"] = _pct([x["floor_db"] - y["floor_db"] for x, y in zip(a, b, strict=True)])
    noise = {}
    for o in ("250", "500", "1000", "2000", "4000", "8000"):
        v = [
            r["self"]["noise"]["noise_db"][o] - r[key]["noise"]["noise_db"][o]
            for r in pr
            if r["self"]["noise"].get("noise_db", {}).get(o) is not None
            and r[key]["noise"].get("noise_db", {}).get(o) is not None
        ]
        noise[o] = round(float(np.median(v)), 2) if v else None
    d["noise_diff_db"] = noise
    if key == "staccato":
        for k in ("fall10_s", "end_db", "first_share", "peak_share"):
            v = [
                r["self"][k] - r[key][k]
                for r in pr
                if r["self"].get(k) is not None and r[key].get(k) is not None
            ]
            d[f"{k}_diff"] = _pct(v)
    return out


def reference() -> dict:
    from violin_articulations import nearest_ordinary, ordinary_notes

    from varimu.violin import philharmonia as ph

    normal = ordinary_notes()
    stacc = {(s.note, s.dynamic): s for s in ph.samples("arco-staccato") if s.length == "phrase"}
    rows = []
    for s in ph.samples("arco-spiccato"):
        if s.length != "phrase":
            continue
        x, fs = ph.load(s)
        f0 = _f0(s.midi)
        me = phrase_row(x, fs, f0)
        if not me:
            continue
        row = {"note": s.note, "dynamic": s.dynamic, "self": me}
        st = stacc.get((s.note, s.dynamic))
        if st is not None:
            row["staccato"] = phrase_row(*ph.load(st), f0)
        ref_s, ref_dyn = nearest_ordinary(normal, s.note, s.dynamic)
        if ref_s is not None:
            xr, fr = ph.load(ref_s)
            row["ordinary"] = {
                "dynamic": ref_dyn,
                "spectrum": ph.spectrum(xr, fr, f0),
                "noise": ph.interharmonic(xr, fr, f0),
            }
        rows.append(row)
    return {
        "rows": rows,
        "by_dynamic": {
            d: summarize([r for r in rows if r["dynamic"] == d], "staccato")
            for d in sorted({r["dynamic"] for r in rows})
        },
        "vs_staccato": summarize(rows, "staccato"),
        "vs_ordinary": summarize(rows, "ordinary"),
    }


# the model's phrases: the reference's notes (a spread over the strings) at its dynamics
MODEL_NOTES = [
    ("A3", "forte"),
    ("C#4", "forte"),
    ("D4", "mezzo-forte"),
    ("F#4", "forte"),
    ("A4", "mezzo-forte"),
    ("B4", "forte"),
    ("D5", "forte"),
    ("E5", "mezzo-forte"),
    ("F#5", "mezzo-forte"),
    ("A5", "forte"),
    ("C5", "forte"),
    ("G5", "forte"),
]
DYN_VEL = {"mezzo-forte": 0.5, "forte": 0.7}
IOI_S = 0.254  # the reference's median spacing
N_STROKES = 7
LEAD_S = 0.3


def _model_run(job: tuple) -> dict:
    kind, note, dyn, settings, seed = job
    import importlib

    from violin_articulations import _apply

    from varimu.violin import engine as en
    from varimu.violin import player, score
    from varimu.violin import violin as vn
    from varimu.woodwind.air import Event

    importlib.reload(player)  # pool workers keep module state
    _apply(settings)
    m = score.midi(note)
    vel = DYN_VEL[dyn]
    starts = [LEAD_S + k * IOI_S for k in range(N_STROKES)]
    events = []
    for a in starts:
        events += [Event(a, m, True, vel), Event(a + IOI_S + 0.01, m, False)]
    t1 = starts[-1] + IOI_S
    kw = {
        "strokes": [(a, a + IOI_S) for a in starts],
        "articulations": [(a, a + IOI_S, kind) for a in starts],
    }
    ctl, plan = player.perform(
        events,
        t1 + 0.4,
        (vn.LENGTH_M,) * 4,
        seed=seed,
        natural=True,
        vibrato=True,
        tensions_n=tuple(vn.tensions_n()),
        **kw,
    )
    out = vn.simulate(ctl)
    fs = en.FS_SIM
    x = out["radiated"]
    p = plan.notes[0][2]
    f0 = _f0(m)
    row = phrase_row(x, fs, f0)
    fn = ctl.bow_force_n[:, p.string]
    i0, i1 = int(LEAD_S * fs), int(t1 * fs)
    on = fn[i0:i1] > 0
    row["contact_share"] = round(float(np.mean(on)), 3)
    row["peak_force_n"] = round(float(np.max(fn[i0:i1])), 3)
    starts_on = np.flatnonzero(np.diff(on.astype(int)) == 1)
    row["contacts"] = int(starts_on.size + (1 if on[0] else 0))
    res = {"kind": kind, "note": note, "dynamic": dyn, "seed": seed, "set": settings, "self": row}
    return {**res, "_wav": vn.to_wav(x, 48_000).astype(np.float32)}


def model(workers: int, settings: list[str], out: Path, seeds: list[int], only=None) -> dict:
    from concurrent.futures import ProcessPoolExecutor

    import soundfile as sf

    from varimu.violin import playback

    notes = [nd for nd in MODEL_NOTES if only is None or nd[0] in only]
    jobs = [
        (k, nt, d, settings, s) for nt, d in notes for k in ("spiccato", "staccato") for s in seeds
    ]
    with ProcessPoolExecutor(workers) as ex:
        res = list(ex.map(_model_run, jobs))
    out.mkdir(parents=True, exist_ok=True)
    for r in res:
        w = r.pop("_wav")
        sf.write(
            out / f"{r['kind']}_{r['note']}_{r['seed']}.wav",
            w / playback.FULL_SCALE_PA,
            48_000,
            subtype="FLOAT",
        )
    rows = []
    for nt, d in notes:
        for s in seeds:
            sp = next(r for r in res if (r["kind"], r["note"], r["seed"]) == ("spiccato", nt, s))
            st = next(r for r in res if (r["kind"], r["note"], r["seed"]) == ("staccato", nt, s))
            rows.append({"note": nt, "dynamic": d, "self": sp["self"], "staccato": st["self"]})
    summ = summarize(rows, "staccato")
    for k in ("contact_share", "peak_force_n", "contacts"):
        summ[k] = _pct([r["self"][k] for r in rows])
    return {"rows": rows, "summary": summ, "set": settings}


TAKE_TEMPO = 120.0
# A ricochet arpeggio across the four strings (a Paganini Caprice 1 figure, our own chords): each
# chord's four notes low to high, one throw (docs/VIOLIN_PLAN.md "Off-the-string strokes in a
# piece")
ARPEGGIO = [
    "G3", "D4", "B4", "G5",
    "A3", "E4", "C#5", "A5",
    "B3", "F#4", "D5", "B5",
    "A3", "E4", "C#5", "A5",
    "G3", "D4", "B4", "G5",
]  # fmt: skip


def take_piece(flags: str, beats: float):
    """A line of our own (violin_timbre.PHRASE up and back, every note its own bow) in notes of
    ``beats`` at TAKE_TEMPO, mf rising to f and back. ``fly``: spiccato four to a stroke (a flying
    staccato); ``ric_arp``: ricochet over ``ARPEGGIO``, a throw per chord."""
    from violin_timbre import PHRASE

    from varimu.violin import score

    line = ARPEGGIO if flags == "ric_arp" else PHRASE + PHRASE[-2::-1]
    per_bar = int(round(4 / beats))
    # ricochet: four bounces to a throw; flying staccato: four bounces to a stroke
    per_stroke = 4 if flags in ("ric", "ric_arp", "fly") else 1
    flags = {"ric_arp": "ric", "fly": "spicc"}.get(flags, flags)
    bars = []
    for b in range(0, len(line), per_bar):
        bars.append(
            (
                len(bars) + 1,
                [
                    (n, beats, (b + j) // per_stroke, flags)
                    for j, n in enumerate(line[b : b + per_bar])
                ],
            )
        )
    nb = len(bars)
    return score.Piece(bars, [(1, 0, 0.5), (nb // 2 + 1, 0, 0.7), (nb + 1, 0, 0.5)], TAKE_TEMPO)


def takes(workers: int, only=None) -> None:
    from concurrent.futures import ProcessPoolExecutor

    jobs = [(kind, beats) for kind in ("spicc", ".") for beats in (0.5, 0.25)] + [("ric", 0.25)]
    jobs += [("fly", 0.25), ("ric_arp", 0.25)]
    if only:
        jobs = [j for j in jobs if f"{j[0]}_{int(round(1 / j[1]))}" in only]
    with ProcessPoolExecutor(min(workers, len(jobs))) as ex:
        for r in ex.map(_take_run, jobs):
            print(r)


def _take_run(job) -> str:
    import violin_meditation as vm

    flags, beats = job
    kind = {
        "spicc": "spiccato",
        ".": "staccato",
        "ric": "ricochet",
        "fly": "flying_staccato",
        "ric_arp": "ricochet_arpeggio",
    }[flags]
    name = f"{kind}_{int(round(1 / beats))}per_beat"
    pc = take_piece(flags, beats)
    res = vm.play(pc, (1, len(pc.score)), name, OUT / "takes")
    keep = ("helmholtz_share", "spl_db", "settled_90ms_share")
    motions = {}
    for nt in res["notes"]:
        motions[nt["motion"]] = motions.get(nt["motion"], 0) + 1
    extra = ""
    if res["_plan"].bounces:  # ricochet: each throw's landings and peaks (A & G: ~95 ms, 1.4-1.5 N)
        b = res["_plan"].bounces
        ioi = [1000 * y for g in b for y in np.diff(g["landings_s"])]
        pk = [x for g in b for x in g["peaks_n"]]
        extra = (
            f" landings {np.percentile(ioi, (25, 50, 75)).round(0)} ms apart, peaks"
            f" {np.percentile(pk, (25, 50, 75)).round(2)} N, places"
            f" {sorted({round(g['hair_m'], 2) for g in b})}"
        )
    return f"{name}: " + str({k: res.get(k) for k in keep if k in res}) + f" {motions}" + extra


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("what", choices=["reference", "model", "take"])
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--set", nargs="*", default=[])
    ap.add_argument("--seeds", type=int, nargs="*", default=[1])
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--out", type=Path, default=OUT / "model")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if args.what == "reference":
        res = reference()
        (OUT / "reference.json").write_bytes(json.dumps(res, indent=1).encode("utf-8"))
        brief = {k: v for k, v in res.items() if k != "rows"}
        print(json.dumps(brief, indent=1))
    elif args.what == "take":
        takes(args.workers, args.only)
    else:
        res = model(args.workers, args.set, args.out, args.seeds, args.only)
        (args.out / "model.json").write_bytes(json.dumps(res, indent=1).encode("utf-8"))
        print(json.dumps(res["summary"], indent=1))


if __name__ == "__main__":
    main()
