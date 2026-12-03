"""VN5a: vibrato rules, where a violinist vibrates and how much (docs/VIOLIN_PLAN.md "Vibrato
rules").

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_vibrato_rules.py measure [--workers 6]
        -> reports/violin/vibrato_rules/notes.json: every note's swing and features, the CNSM
           Test Violinist's motion-capture takes (notes found by pitch) and Elman's bars 3-15
    uv run python scripts/violin_vibrato_rules.py survey   # the swing against each feature
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
OUT = ROOT / "reports" / "violin" / "vibrato_rules"
ZIP = ROOT / "real instrument samples" / "violin-zenodo" / "dataset.zip"
REPERTOIRE = ("Mozart", "Glazounov", "Sibelius", "Bach", "Tchaikovsky")
OTHER = ("Open_string", "Open_strings", "Long_note", "Scale")
# a note is read only when its curve sits within CENTRE_MAX_C of its label and the sine fit leaves
# under RESID_MAX_C (a curve over two notes, a slide or a mislabel otherwise; provisional, chosen
# on the Sibelius take's pitch tracks: mislabels read |centre| 60-77 c, residual 20-47 c)
CENTRE_MAX_C = 50.0
RESID_MAX_C = 15.0


def _take(row: dict) -> list[dict]:
    import soundfile as sf

    from varimu.violin import vibrato_rules as vr

    with zipfile.ZipFile(ZIP) as z:
        try:
            raw = z.read("mocap/" + row["folder"] + "/recording.wav")
        except KeyError:
            return []
    x, fs = sf.read(io.BytesIO(raw))
    if x.ndim > 1:
        x = x[:, int(np.argmax(np.sqrt(np.mean(x * x, axis=0))))]
    x = vr.denoise(x.astype(float), fs)
    notes, tun = vr.track_notes(x, fs)
    for n in notes:
        s = vr.swing_of(x, fs, n["midi"], tun, n["t0"], n["t1"])
        if s is not None and abs(s["centre_cents"]) > CENTRE_MAX_C:
            m2 = n["midi"] + int(np.sign(s["centre_cents"]))
            s2 = vr.swing_of(x, fs, m2, tun, n["t0"], n["t1"])
            if s2 is not None and s2["resid_cents"] < s["resid_cents"]:
                n["midi"], s, n["relabelled"] = m2, s2, True
        n["swing"] = s
    feats = vr.note_features(notes)
    out = []
    for f in feats:
        s = f.pop("swing")
        f.update(
            {
                "player": "cnsm",
                "excerpt": row["excerpt"],
                "violin": row["violin"],
                "phase": row["phase"],
                "take": row["take"],
                "tuning_cents": tun,
            }
        )
        if s is not None:
            f.update(s)
            f["clean"] = abs(s["centre_cents"]) <= CENTRE_MAX_C and s["resid_cents"] <= RESID_MAX_C
        out.append(f)
    return out


def _elman() -> list[dict]:
    """Elman's bars 3-15: the aligned notes (``config/violin/timing/elman_1919.json``), each with
    the score's features (the player's string and finger for it, the score's dynamic, slur and
    phrase) and its swing in the recording."""
    import violin_elman as ve
    import violin_meditation as vm

    from varimu.violin import player, score
    from varimu.violin import vibrato_rules as vr

    x, fs = ve.load()
    d = json.loads(ve.TIMING.read_bytes())
    tune, speed = d["tuning_cents_re_a440"], d["speed_correction"]
    pc = vm.piece()
    by = {(n["bar"], n["index"]): n for n in d["notes"]}
    notes = []
    for bar, content in vm.SCORE:
        beat = 0.0
        for i, (name, beats, stroke, _flags) in enumerate(content):
            n = by.get((bar, i))
            if n is None:
                beat += beats
                continue
            m = score.midi(name)
            p = player.choose(m, 0)
            sw = vr.swing_of(x, fs, m, tune, n["onset_transfer_s"], n["end_transfer_s"])
            notes.append(
                {
                    "t0": n["onset_s"],
                    "t1": n["end_s"],
                    "midi": m,
                    "bar": bar,
                    "index": i,
                    "beats": beats,
                    "stroke": stroke,
                    "velocity": score.velocity(pc, bar, beat),
                    "string": None if p is None else p.string,
                    "finger": None if p is None else p.finger,
                    "swing_t": sw,
                }
            )
            beat += beats
    phrase_starts = []
    for b0, _b1 in vm.PHRASES:
        k = next(j for j, n in enumerate(notes) if n["bar"] >= b0)
        phrase_starts.append(notes[k]["t0"])
    feats = vr.note_features(notes, gaps=phrase_starts[1:])
    out = []
    for f in feats:
        s = f.pop("swing_t")
        f.update({"player": "elman", "excerpt": "meditation", "tuning_cents": tune})
        # his open notes: the A4s (2.9-5.2 c); his E5s read 20-24 c, stopped (the model's fingering
        # puts E5 on the open E: docs/VIOLIN_PLAN.md "Vibrato rules")
        # (bar 17's A4 and the D4s of bars 17-21: their string isn't known)
        f["open"] = f["midi"] == 69 and f["bar"] in (3, 5, 11, 13)
        if s is not None:
            s = dict(s)
            s["rate_hz"] /= speed  # the transfer runs x speed fast
            f.update(s)
            f["clean"] = abs(s["centre_cents"]) <= CENTRE_MAX_C and s["resid_cents"] <= RESID_MAX_C
        out.append(f)
    return out


def cmd_measure(args) -> None:
    if args.only == "elman":  # Elman's notes again, the CNSM rows kept
        out = [r for r in load_notes() if r["player"] != "elman"]
        el = _elman()
        print(f"Elman: {len(el)} notes, {sum(1 for r in el if r.get('clean'))} clean")
        (OUT / "notes.json").write_bytes(json.dumps(out + el, indent=0).encode("utf-8"))
        return
    with zipfile.ZipFile(ZIP) as z:
        rows = list(csv.DictReader(io.StringIO(z.read("mocap/dataset.csv").decode())))
    rows = [r for r in rows if r["excerpt"] in REPERTOIRE + OTHER]
    out = []
    with ProcessPoolExecutor(args.workers) as ex:
        for row, res in zip(rows, ex.map(_take, rows), strict=True):
            n_clean = sum(1 for r in res if r.get("clean"))
            n_read = sum(1 for r in res if "swing_cents" in r)
            print(
                f"{row['folder']:40s} {len(res):4d} notes, {n_read:4d} read, {n_clean:4d} clean",
                flush=True,
            )
            out.extend(res)
    el = _elman()
    print(f"Elman: {len(el)} notes, {sum(1 for r in el if r.get('clean'))} clean")
    out.extend(el)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "notes.json").write_bytes(json.dumps(out, indent=0).encode("utf-8"))
    print(f"-> {(OUT / 'notes.json').relative_to(ROOT)}")


def load_notes() -> list[dict]:
    return json.loads((OUT / "notes.json").read_bytes())


def floors(d: list[dict]) -> dict:
    """The measure's floor per player: the CNSM soloist's open-string takes (no vibrato is
    possible; clean notes), Elman's open notes (his arpeggios' A4s), the median swing."""
    op = [
        r["swing_cents"]
        for r in d
        if r["player"] == "cnsm" and r["excerpt"].startswith("Open") and r.get("clean")
    ]
    el = [
        r["swing_cents"]
        for r in d
        if r["player"] == "elman" and r.get("open") and "swing_cents" in r
    ]
    return {"cnsm": float(np.median(op)), "elman": float(np.median(el)) if el else 0.0}


def net(sw: float, floor: float) -> float:
    """A swing less its floor, in quadrature (the floor's noise adds in power)."""
    return float(np.sqrt(max(sw * sw - floor * floor, 0.0)))


def _ci(v: np.ndarray, rng: np.random.Generator, n: int = 400) -> tuple[float, float]:
    if v.size < 3:
        return float("nan"), float("nan")
    b = [np.median(rng.choice(v, v.size)) for _ in range(n)]
    return float(np.percentile(b, 16)), float(np.percentile(b, 84))


FEATURES = {
    "length_s": [(0.2, 0.35), (0.35, 0.5), (0.5, 0.8), (0.8, 1.2), (1.2, 99)],
    "midi": [(55, 62), (62, 69), (69, 76), (76, 84), (84, 99)],
    "note_rate_hz": [(0, 2), (2, 3), (3, 4.5), (4.5, 99)],
    "phrase_pos": [(0, 0.25), (0.25, 0.5), (0.5, 0.75), (0.75, 1.01)],
    "level_re_phrase_db": [(-99, -12), (-12, -6), (-6, -3), (-3, 1)],
    "velocity": [(0, 0.35), (0.35, 0.55), (0.55, 1.01)],
}
FLAGS = ("phrase_peak", "phrase_last", "open_pitch", "open")


def survey_rows(d, player: str) -> list[dict]:
    """A player's stopped, clean, read notes of its repertoire (the CNSM's five excerpts; Elman's
    bars 3-15), each with ``net`` (the swing less the player's floor)."""
    fl = floors(d)[player]
    out = []
    for r in d:
        if r["player"] != player or "swing_cents" not in r or not r.get("clean"):
            continue
        if player == "cnsm" and r["excerpt"] not in REPERTOIRE:
            continue
        out.append({**r, "net": net(r["swing_cents"], fl)})
    return out


def cmd_survey(args) -> None:
    d = load_notes()
    rng = np.random.default_rng(0)
    print("floors (median swing, c):", {k: round(v, 1) for k, v in floors(d).items()})
    res = {}
    for player in ("elman", "cnsm"):
        rows = survey_rows(d, player)
        allv = np.array([r["net"] for r in rows])
        lo, hi = _ci(allv, rng)
        print(
            f"\n== {player}: {len(rows)} notes, net swing median {np.median(allv):.1f} c "
            f"[{lo:.1f}, {hi:.1f}]"
            f", rate {np.median([r['rate_hz'] for r in rows if r['net'] > 8]):.2f} Hz"
        )
        res[player] = {"n": len(rows), "median": float(np.median(allv))}
        for feat, bins in FEATURES.items():
            if feat not in rows[0] or rows[0][feat] is None:
                continue
            line = []
            for a, b in bins:
                v = np.array(
                    [r["net"] for r in rows if r.get(feat) is not None and a <= r[feat] < b]
                )
                if v.size:
                    lo, hi = _ci(v, rng)
                    line.append(f"{a}-{b}: {np.median(v):5.1f} [{lo:4.1f},{hi:4.1f}] n{v.size}")
                    res[player][f"{feat} {a}-{b}"] = [float(np.median(v)), lo, hi, int(v.size)]
            print(f"  {feat:20s} " + " | ".join(line))
        for flag in FLAGS:
            if flag not in rows[0]:
                continue
            for val in (True, False):
                v = np.array([r["net"] for r in rows if bool(r.get(flag)) == val])
                if v.size:
                    lo, hi = _ci(v, rng)
                    print(
                        f"  {flag:20s} {val!s:5s}: {np.median(v):5.1f} "
                        f"[{lo:4.1f},{hi:4.1f}] n{v.size}"
                    )
                    res[player][f"{flag} {val}"] = [float(np.median(v)), lo, hi, int(v.size)]
    (OUT / "survey.json").write_bytes(json.dumps(res, indent=1).encode("utf-8"))


def elman_arrivals(bars=(3, 21)) -> list[dict]:
    """Elman's timing through the player (``player.perform`` alone, no string): the schedule's
    features per note (score order) and each note's hand arrival (s after its onset: ``SHIFT_S``
    where the hand moves, x 0.85 guided on one string, as ``perform``'s hand vibrato lands it)."""
    import violin_meditation as vm

    from varimu.violin import player, score
    from varimu.violin import vibrato_rules as vr
    from varimu.violin import violin as vn

    pc = vm.piece("elman_1919")
    sch = score.schedule(pc, bars)
    feats = vr.schedule_features(sch, phrase_starts(sch, vm.PHRASES))
    _ctl, pl = player.perform(
        sch.events,
        sch.notes[-1][1] + 0.5,
        (vn.LENGTH_M,) * 4,
        seed=1,
        natural=True,
        strokes=sch.strokes,
    )
    arrive, prev = {}, None
    for t, _m, p, _l in pl.notes:
        a = 0.0
        if prev is not None and p is not None and prev.position != p.position:
            guide = prev.finger > 0 and prev.string == p.string
            a = player.SHIFT_S * (0.85 if guide else 1.0)
        arrive[round(t, 4)] = (a, p)
        prev = p if p is not None else prev
    for f in feats:
        a, p = arrive.get(round(f["t0"], 4), (0.0, None))
        f["arrive_s"] = a
        f["open_model"] = p is not None and p.finger == 0
    return feats


def phrase_starts(sch, phrases) -> list[float]:
    """The onsets of a schedule's phrases after the first (``phrases``: (first bar, last bar))."""
    out = []
    for b0, _b1 in phrases:
        k = next((j for j, n in enumerate(sch.notes) if n[3] >= b0), None)
        if k:
            out.append(sch.notes[k][0])
    return out


def _pred(rows, st) -> np.ndarray:
    from varimu.violin import vibrato_rules as vr

    return np.array([r["gain"] * vr.target_swing(st, r) for r in rows])


def _fit_style(rows: list[dict], name: str, dyn_grid=(0.0,), end_grid=(0.0,), half_grid=(99.0,)):
    """A VibratoStyle fitted on ``rows`` (each with net, gain and the features): least squares on
    the readings' log over the grids (level in closed form); the rate the median of the notes of
    0.6 s and more read over 8 c (the short windows' rates scatter to the grid's ends)."""
    from varimu.violin import vibrato_rules as vr

    meas = np.array([r["net"] for r in rows])
    best = None
    for half in half_grid:
        for dyn in dyn_grid:
            for end in end_grid:
                st = vr.VibratoStyle(1.0, 6.6, float(dyn), float(end), float(half))
                lp = np.log(_pred(rows, st))
                lv = np.mean(np.log(meas) - lp)
                err = 20 / np.log(10) * np.sqrt(np.mean((np.log(meas) - lp - lv) ** 2))
                if best is None or err < best[0]:
                    best = (float(err), st, float(np.exp(lv)))
    err, st, level = best
    st.level_c = level
    st.rate_hz = float(
        np.median([r["rate_hz"] for r in rows if r["net"] > 8 and r["length_s"] >= 0.6])
    )
    st.name = name
    return st, err


def _err_db(rows, st) -> tuple[float, float]:
    """rms and median of 20 log10(measured / predicted) over ``rows``."""
    dd = 20 * np.log10(np.array([r["net"] for r in rows]) / _pred(rows, st))
    return float(np.sqrt(np.mean(dd * dd))), float(np.median(dd))


def _relevel(st, rows):
    """``st``'s shape with its level re-fitted on ``rows``."""
    import dataclasses

    s2 = dataclasses.replace(st, level_c=1.0, depth=1.0)
    s2.level_c = float(
        np.exp(np.mean(np.log(np.array([r["net"] for r in rows]) / _pred(rows, s2))))
    )
    return s2


def fit_rows():
    """(Elman's rows, the CNSM soloist's rows) for the fit: each clean, stopped, read note with its
    net swing, the forward model's gain, note rate and velocity."""
    from varimu.violin import vibrato_rules as vr

    d = load_notes()
    fl = floors(d)
    feats = elman_arrivals()
    el_all = [r for r in d if r["player"] == "elman"]
    assert len(el_all) == len(feats), (len(el_all), len(feats))
    el = []
    for r, f in zip(el_all, feats, strict=True):
        if "swing_cents" not in r or not r.get("clean") or r.get("open"):
            continue
        g = vr.reading_gain(r["length_s"], f["arrive_s"], r["rate_hz"])
        nt = net(r["swing_cents"], fl["elman"])
        if g is None or nt < 1.0:
            continue
        el.append(
            {
                **r,
                "net": nt,
                "gain": g,
                "note_rate_hz": f["note_rate_hz"],
                "velocity": f["velocity"],
                "arrive_s": f["arrive_s"],
            }
        )
    cn = []
    for r in survey_rows(d, "cnsm"):
        g = vr.reading_gain(r["length_s"], 0.0, r["rate_hz"])
        if g is None or r["net"] < 1.0:
            continue
        cn.append({**r, "gain": g, "velocity": vr.VEL_REF})
    return el, cn


HALVES = (1.5, 2, 3, 4, 6, 10, 99)
ENDS = np.arange(-6.0, 9.01, 1.5)
DYNS = np.arange(-1.0, 2.01, 0.25)


def cmd_fit(args) -> None:
    """Each player's rule parameters (``varimu.violin.vibrato_rules.VibratoStyle``) through the
    forward model (the hand's envelope read as the recordings are), Elman's on bars 3-14 with 15-21
    held out; each player's shape tried on the other -> reports/violin/vibrato_rules/fit.json and
    the styles in config/violin/vibrato_rules.json."""
    import dataclasses

    el, cn = fit_rows()
    train = [r for r in el if r["bar"] <= 14]
    test = [r for r in el if r["bar"] >= 15]
    print(
        f"Elman: {len(train)} notes fitted (bars 3-14), {len(test)} held out (15-21); "
        f"CNSM {len(cn)}"
    )
    cands = {
        "constant (hand only)": _fit_style(train, "constant (hand only)"),
        "+ passagework": _fit_style(train, "+ passagework", half_grid=HALVES),
        "+ dynamic": _fit_style(train, "+ dynamic", dyn_grid=DYNS),
        "+ phrase end": _fit_style(train, "+ phrase end", end_grid=ENDS),
        "+ dynamic + phrase end": _fit_style(train, "+ dynamic + phrase end", DYNS, ENDS),
    }
    out = {"elman": {}, "cnsm": {}}
    print("Elman, fitted on bars 3-14:")
    for k, (st, e) in cands.items():
        t_rms, t_med = _err_db(test, st)
        print(
            f"  {k:24s} level {st.level_c:5.1f} c, rate {st.rate_hz:.2f}, dyn {st.dyn:+.2f}, end "
            f"{st.phrase_end_db:+.1f} dB, half {st.fast_half_hz}: fit {e:.2f} dB rms; bars 15-21 "
            f"{t_rms:.2f} dB rms (median {t_med:+.2f})"
        )
        out["elman"][k] = {
            **dataclasses.asdict(st),
            "fit_db": e,
            "held_out_db": t_rms,
            "held_out_med_db": t_med,
        }
    print("CNSM soloist (all five excerpts):")
    cc = {
        "constant (hand only)": _fit_style(cn, "constant (hand only)"),
        "+ passagework": _fit_style(cn, "+ passagework", half_grid=HALVES),
        "+ phrase end": _fit_style(cn, "+ phrase end", end_grid=ENDS),
    }
    for k, (st, e) in cc.items():
        print(
            f"  {k:24s} level {st.level_c:5.1f} c, rate {st.rate_hz:.2f}, "
            f"end {st.phrase_end_db:+.1f} dB, "
            f"half {st.fast_half_hz}: fit {e:.2f} dB rms"
        )
        out["cnsm"][k] = {**dataclasses.asdict(st), "fit_db": e}
    # each excerpt's level re the soloist's (a period / piece factor)
    st_cn = cc["+ phrase end"][0]
    exc = {}
    for ex in REPERTOIRE:
        sel = [r for r in cn if r["excerpt"] == ex]
        exc[ex] = round(10 ** (_err_db(sel, st_cn)[1] / 20), 3)
    print("  each excerpt's level re his:", exc)
    # shapes across players
    st_el = cands["+ dynamic"][0]
    for st, rows, who in (
        (st_cn, train, "the soloist's shape on Elman 3-14"),
        (st_cn, test, "the soloist's shape on Elman 15-21"),
        (st_el, cn, "Elman's shape on the soloist"),
    ):
        print(f"  {who:36s} {_err_db(rows, _relevel(st, rows))[0]:.2f} dB rms")
    (OUT / "fit.json").write_bytes(
        json.dumps({**out, "excerpt_factor": exc}, indent=1).encode("utf-8")
    )
    # the styles: Elman's with his dynamic (fitted on bars 3-14, checked on 15-21), the soloist's
    # with his phrase end; the default depth the user's choice on Elman's per-note vibrato
    cfg = {
        "source": 'scripts/violin_vibrato_rules.py fit (docs/VIOLIN_PLAN.md "Vibrato rules"): '
        "each note's swing by varimu.violin.vibrato_rules.note_swing on its pitch_curve, through "
        "the "
        "forward model of the hand (reading_gain), the floor out in quadrature; Elman: Victor 6100 "
        "(1919, public domain), bars 3-14 (15-21 held out); the soloist: the CNSM dataset's Test "
        "Violinist (Zenodo 10.5281/zenodo.18696785, CC BY 4.0), motion-capture phase 1, five "
        "excerpts",
        "styles": {
            "elman_1919": dataclasses.asdict(dataclasses.replace(st_el, name="elman_1919")),
            "cnsm_soloist": dataclasses.asdict(dataclasses.replace(st_cn, name="cnsm_soloist")),
        },
        "default_depth": {"elman_1919": DEFAULT_DEPTH_ELMAN, "cnsm_soloist": 1.0},
        "default_depth_source": "the user's choice (session 19: depth 0.6 of his per-note vibrato "
        "'definitely sounds more natural'); that take reads 0.69 of Elman's swing note by note by "
        "this measure (meditation_elman_vib60 and _take2: 0.69 / 0.68)",
        "excerpt_factor_cnsm": exc,
        "excerpt_factor_source": "the soloist's level per excerpt re his whole (Bach his "
        "narrowest)",
    }
    (ROOT / "config" / "violin" / "vibrato_rules.json").write_bytes(
        json.dumps(cfg, indent=1, ensure_ascii=False).encode("utf-8")
    )
    print("-> config/violin/vibrato_rules.json")


DEFAULT_DEPTH_ELMAN = 0.69


MODEL_FLOOR_C = 0.9  # the measure on a take without vibrato (floor_novib: median 0.9 c)


def take_swings(wav: Path) -> list[dict]:
    """Each note's swing in a take (``violin_meditation.play``'s WAV and JSON), by the measure the
    recordings get (``vibrato_rules.swing_of``), with its bar and string."""
    import soundfile as sf

    from varimu.violin import vibrato_rules as vr

    y, fs = sf.read(wav)
    y = y if y.ndim == 1 else y.mean(axis=1)
    nt = json.loads(wav.with_suffix(".json").read_bytes())["note_times"]
    out = []
    for n in nt:
        s = vr.swing_of(y, fs, n["midi"], 0.0, n["t"], n["end"])
        out.append({**n, "swing_cents": None if s is None else s["swing_cents"]})
    return out


def cmd_check(args) -> None:
    """Takes against Elman note by note (bars 3-14: the rules' fit; 15-21: held out), by one
    measure on both (the floors out in quadrature): each take's median ratio to his swing, the rms
    of 20 log10 of the ratio about that median, the correlation of the notes' swings, and the notes
    the take leaves still -> reports/violin/vibrato_rules/check.json."""
    d = load_notes()
    fl = floors(d)["elman"]
    el = [r for r in d if r["player"] == "elman"]
    res = {}
    for wav in args.take:
        rows = take_swings(Path(wav))
        pairs = {"3-14": [], "15-21": []}
        for e, t in zip(el, rows, strict=False):
            if e["bar"] != t["bar"]:
                raise SystemExit(f"{wav}: notes out of step at bar {e['bar']} / {t['bar']}")
            if not e.get("clean") or e.get("open") or e.get("swing_cents") is None:
                continue
            if t["swing_cents"] is None:
                continue
            a, b = net(e["swing_cents"], fl), net(t["swing_cents"], MODEL_FLOOR_C)
            pairs["3-14" if e["bar"] <= 14 else "15-21"].append((a, b, e["bar"], e["midi"]))
        out = {}
        for k, p in pairs.items():
            if not p:
                continue
            a = np.array([x[0] for x in p])
            b = np.array([x[1] for x in p])
            ok = (a >= 1.0) & (b >= 0.5)
            ratio = b[ok] / a[ok]
            dd = 20 * np.log10(ratio / np.median(ratio))
            out[k] = {
                "n": int(ok.sum()),
                "still_in_take": [(int(x[2]), int(x[3])) for x in p if x[1] < 0.5],
                "median_ratio": round(float(np.median(ratio)), 3),
                "rms_db_about_median": round(float(np.sqrt(np.mean(dd * dd))), 2),
                "corr": round(float(np.corrcoef(a[ok], b[ok])[0, 1]), 2),
                "take_median_c": round(float(np.median(b)), 1),
                "elman_median_c": round(float(np.median(a)), 1),
            }
        res[Path(wav).stem] = out
        print(Path(wav).stem)
        for k, v in out.items():
            print(f"  bars {k:6s} {v}")
    (OUT / "check.json").write_bytes(json.dumps(res, indent=1).encode("utf-8"))


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("measure")
    m.add_argument("--workers", type=int, default=6)
    m.add_argument("--only", choices=("elman",), default=None)
    sub.add_parser("survey")
    sub.add_parser("fit")
    c = sub.add_parser("check")
    c.add_argument("--take", nargs="+", required=True)
    args = ap.parse_args()
    {"measure": cmd_measure, "survey": cmd_survey, "fit": cmd_fit, "check": cmd_check}[args.cmd](
        args
    )


if __name__ == "__main__":
    main()
