"""VN5c, fingering (docs/VIOLIN_PLAN.md "Fingering and slides"): where a violinist plays each note.

``cnsm``: the CNSM soloist's strings, note by note, from the motion capture (his Bach BWV 1004
Allemanda and Tchaikovsky Op. 35 bars 23-29, 9 takes each, aligned to their scores by
``violin_rubato_cnsm.py align``). The bow's inclination about the strings
(``violin_multislip.inclination``) clusters by string (``violin_multislip._clusters``); the
clusters are labelled G / D / A / E by the notes' pitches (a note can't sound below its string's
open pitch, nor much above its 7th position); each note's string is the cluster nearest the bow's
median inclination over the note's middle half. The audio and the markers don't share a start: the
audio's level follows the bow's speed best ~0.18 s late in every take (``audio_lag_s``, checked
against the string crossings' timing) -> ``reports/violin/fingering/cnsm_strings.json``.

``plan``: the player's fingering of a piece (the Méditation, the Air, the CNSM excerpts) against
the soloist's strings and Elman's same-string slides -> ``reports/violin/fingering/plan.json``.

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_fingering.py cnsm
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "violin" / "fingering"
sys.path.insert(0, str(ROOT / "scripts"))

OPEN = (55, 62, 69, 76)
# the highest note a string is played at in these excerpts: its open pitch + 19 (provisional, model
# knowledge: 7th-8th position, a romantic soloist's G string goes higher, these excerpts don't)
SPAN = 19
LAG_SEARCH = np.arange(-60, 61)  # frames of 1 / 120 s


def audio_lag_frames(t, v, x, fs) -> tuple[int, float]:
    """The lag (frames) at which the audio's log level best follows the bow's speed, and the
    correlation there: the audio at t + lag is the bow at t."""
    dt = float(np.median(np.diff(t)))
    hop = int(round(fs * dt))
    n = len(x) // hop
    env = np.sqrt((x[: n * hop] ** 2).reshape(n, hop).mean(1))
    m = min(n, len(v))
    a = np.log(env[:m] + 1e-6)
    b = np.abs(v[:m])
    a = (a - a.mean()) / a.std()
    b = (b - b.mean()) / b.std()
    c = np.array(
        [np.mean(a[max(0, L) : m + min(0, L)] * b[max(0, -L) : m - max(0, L)]) for L in LAG_SEARCH]
    )
    k = int(np.argmax(c))
    return int(LAG_SEARCH[k]), float(c[k])


def fit_strings(note_theta: list[float], midis: list[int]) -> tuple[float, float]:
    """(theta_G, step) in degrees: the four strings' inclinations as theta_G + s * step (step's
    sign the direction), the grid's best for the notes' own inclinations: the most notes playable
    on their nearest string, then the least squared distance to it. Equal spacing is approximate
    (the bridge's arch: the take histograms' strings sit 14-21 degrees apart), well within the
    half-spacing a note's string is told by."""
    th = np.array(note_theta, float)
    mm = np.array(midis)
    good = np.isfinite(th)
    best = None
    for step in np.concatenate([np.arange(-21.0, -12.9, 0.5), np.arange(13.0, 21.01, 0.5)]):
        for g in np.arange(-60.0, 60.01, 0.5):
            s = np.clip(np.rint((th[good] - g) / step), 0, 3).astype(int)
            res = th[good] - (g + s * step)
            op = np.array(OPEN)[s]
            ok = int(np.sum((op <= mm[good]) & (mm[good] <= op + SPAN)))
            rank = (ok, -float(np.sum(np.minimum(res * res, 64.0))))
            if best is None or rank > best[0]:
                best = (rank, g, step)
    return best[1], best[2]


def _take(row: dict, notes: list) -> dict:
    import violin_multislip as vm

    from varimu.violin import cnsm, score

    folder = "mocap/" + row["folder"]
    t, theta, v = vm.inclination(folder)
    ok = np.isfinite(theta) & np.isfinite(v)
    theta = np.interp(t, t[ok], theta[ok])
    v = np.interp(t, t[ok], v[ok])
    x, fs = cnsm.mocap_audio(folder)
    lag, corr = audio_lag_frames(t, v, x, fs)
    dt = float(np.median(np.diff(t)))
    lag_s = lag * dt
    onsets = list(row["onsets_s"]) + [row["last_end_s"]]
    midis = [score.midi(n[1]) for n in notes]
    note_theta, spread = [], []
    for j in range(len(notes)):
        # the audio's times on the markers' clock
        a, b = onsets[j] - lag_s, onsets[j + 1] - lag_s
        lo, hi = a + 0.25 * (b - a), a + 0.75 * (b - a)
        k = (t >= lo) & (t <= hi)
        if k.sum() < 2:
            k = np.abs(t - 0.5 * (a + b)) <= dt
        note_theta.append(float(np.median(theta[k])) if k.any() else float("nan"))
        spread.append(float(np.ptp(theta[k])) if k.any() else float("nan"))
    g0, step = fit_strings(note_theta, midis)
    strings, margin = [], []
    for th in note_theta:
        u = (th - g0) / step if np.isfinite(th) else -9.0
        s = int(np.clip(np.rint(u), 0, 3))
        strings.append(s)
        # how far inside its string's band (0 on the boundary, 0.5 on the string), in strings
        margin.append(float(0.5 - abs(u - s)) if 0 <= u <= 3 else float(0.5 - abs(u - s)))
    cen = g0 + step * np.arange(4)
    cen = np.sort(cen)
    # the crossings' timing against the notes that change string, on the lag found (a second
    # estimate of the clocks' offset: a crossing's middle is near its note's onset)
    mids = 0.5 * (cen[1:] + cen[:-1])
    cross_t = []
    for mid in mids:
        above = theta > mid
        for i in np.flatnonzero(np.diff(above.astype(int)) != 0):
            cross_t.append(float(t[i]))
    cross_t = np.array(sorted(cross_t))
    d_on = []
    for j in range(1, len(notes)):
        if strings[j] != strings[j - 1] and cross_t.size:
            a = onsets[j] - lag_s
            d = cross_t - a
            i = int(np.argmin(np.abs(d)))
            if abs(d[i]) < 0.15:
                d_on.append(float(d[i]))
    return {
        "folder": row["folder"],
        "violin": row["violin"],
        "take": row["take"],
        "audio_lag_s": round(lag_s, 4),
        "lag_corr": round(corr, 3),
        "strings_deg": [round(float(g0 + step * k), 2) for k in range(4)],
        "strings": strings,
        "margin_strings": [round(m, 3) for m in margin],
        "spread_deg": [round(s, 2) for s in spread],
        "playable": [
            bool(OPEN[s] <= m <= OPEN[s] + SPAN) for s, m in zip(strings, midis, strict=True)
        ],
        "crossing_minus_onset_s": [round(d, 4) for d in d_on],
    }


def cmd_cnsm(args) -> None:
    import violin_rubato_cnsm as rc

    rows = json.loads((ROOT / "reports" / "violin" / "rubato" / "cnsm_align.json").read_bytes())
    out = {}
    for excerpt in ("Bach", "Tchaikovsky"):
        notes = rc.EXCERPTS[excerpt]["notes"]
        takes = [_take(r, notes) for r in rows if r["excerpt"] == excerpt]
        n = len(notes)
        # each note's string by vote over the takes, and how many takes agree
        names = [nn[1] for nn in notes]
        votes = []
        for j in range(n):
            c = np.bincount([tk["strings"][j] for tk in takes], minlength=4)
            votes.append(
                {
                    "note": names[j],
                    "bar": notes[j][0],
                    "string": "GDAE"[int(np.argmax(c))],
                    "agree": int(c.max()),
                    "counts": c.tolist(),
                }
            )
        lags = [tk["audio_lag_s"] for tk in takes]
        dco = [d for tk in takes for d in tk["crossing_minus_onset_s"]]
        out[excerpt] = {
            "audio_lag_s_median": float(np.median(lags)),
            "audio_lag_s": lags,
            "crossing_minus_onset_s_median": float(np.median(dco)) if dco else None,
            "crossing_minus_onset_s_quartiles": np.percentile(dco, (25, 75)).tolist()
            if dco
            else None,
            "unanimous_share": float(np.mean([vv["agree"] == len(takes) for vv in votes])),
            "playable_share": float(np.mean([p for tk in takes for p in tk["playable"]])),
            "notes": votes,
            "takes": takes,
        }
        print(
            excerpt,
            "lag median",
            round(out[excerpt]["audio_lag_s_median"], 3),
            "crossing - onset median",
            out[excerpt]["crossing_minus_onset_s_median"],
            "unanimous",
            round(out[excerpt]["unanimous_share"], 2),
            "playable",
            round(out[excerpt]["playable_share"], 3),
        )
        print(" ".join(f"{vv['note']}:{vv['string']}{vv['agree']}" for vv in votes))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "cnsm_strings.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")


def cnsm_notes(excerpt: str) -> list:
    """An excerpt's notes as the planner's, timed at the takes' median tempo (the score's
    quarters; the strokes are its slurs)."""
    import violin_rubato_cnsm as rc

    from varimu.violin import fingering, score

    ex = rc.EXCERPTS[excerpt]
    tempo = {"Bach": 52.5, "Tchaikovsky": 85.0}[excerpt]  # the takes' median tempi (session 21)
    t = 0.0
    out = []
    for _bar, name, q, stroke in ex["notes"]:
        d = q * 60.0 / tempo
        out.append(fingering.Note(score.midi(name), t, t + d, stroke))
        t += d
    return out


def greedy(notes, position: int = 1) -> list:
    """Today's player (``player.choose``: stay in the position, the lowest string that has it)."""
    from varimu.violin import player

    base, out = position, []
    for n in notes:
        p = player.choose(n.midi, base, n.only)
        out.append(p)
        base = p.position
    return out


def agreement(places, ref: dict, min_agree: int = 0) -> float:
    ok = [
        p is not None and "GDAE"[p.string] == v["string"]
        for p, v in zip(places, ref["notes"], strict=True)
        if v["agree"] >= min_agree
    ]
    return float(np.mean(ok))


# the weights fitted (the others keep ``fingering.Style``'s provisional values: with ~50 notes an
# excerpt, nine free weights overfit: a random search over all nine held out 0.54 on the other
# piece)
FIT_GRID = {
    "cross": (0.1, 0.25, 0.5, 1.0, 2.0, 4.0),
    "open": (0.0, 0.25, 0.5, 1.0, 2.0, 4.0),
    "thin": (0.0, 0.25, 0.5, 1.0, 2.0, 4.0),
    "pos": (0.0, 0.02, 0.05, 0.1, 0.2, 0.4),
}


def grid_scores(notes: dict, refs: dict) -> list[tuple[dict, dict]]:
    """Every ``FIT_GRID`` combination's string agreement per excerpt."""
    import itertools
    from dataclasses import replace

    from varimu.violin import fingering

    out = []
    keys = list(FIT_GRID)
    for vals in itertools.product(*(FIT_GRID[k] for k in keys)):
        w = dict(zip(keys, vals, strict=True))
        st = replace(fingering.Style(), **w)
        out.append((w, {e: agreement(fingering.plan(notes[e], st), refs[e]) for e in notes}))
    return out


def best_of(rows, key) -> tuple[dict, dict]:
    """The best row by ``key`` (ties: the first in the grid's order, the smallest weights)."""
    return max(rows, key=key)


def cmd_fit(args) -> None:

    from varimu.violin import fingering

    ref = json.loads((OUT / "cnsm_strings.json").read_bytes())
    ex = ("Bach", "Tchaikovsky")
    notes = {e: cnsm_notes(e) for e in ex}
    res = {"baseline": {}, "defaults": {}, "fits": {}}
    for e in ex:
        res["baseline"][e] = agreement(greedy(notes[e]), ref[e])
        res["defaults"][e] = agreement(fingering.plan(notes[e]), ref[e])
    print("greedy (today's player)", res["baseline"])
    print("planner, provisional defaults", res["defaults"])
    rows = grid_scores(notes, ref)
    for tr, te in (("Bach", "Tchaikovsky"), ("Tchaikovsky", "Bach")):
        w, sc = best_of(rows, lambda r, tr=tr: r[1][tr])
        res["fits"][f"on {tr}"] = {"weights": w, "train": sc[tr], f"held out ({te})": sc[te]}
        print(f"fitted on {tr}: train {sc[tr]:.3f}, held out {te} {sc[te]:.3f}", w)
    w, sc = best_of(rows, lambda r: r[1]["Bach"] + r[1]["Tchaikovsky"])
    res["fits"]["on both"] = {"weights": w, "train": sc}
    print("fitted on both:", sc, w)
    # how flat the optimum is: the rows within one note of the best sum
    top = max(r[1]["Bach"] + r[1]["Tchaikovsky"] for r in rows)
    near = [r for r in rows if r[1]["Bach"] + r[1]["Tchaikovsky"] >= top - 0.025]
    res["near_best"] = len(near)
    print("rows within ~1 note of the best:", len(near), "of", len(rows))
    from dataclasses import replace

    st = replace(fingering.Style(), **w)
    for e in ex:
        pl = fingering.plan(notes[e], st)
        print(
            e,
            " ".join(
                f"{v['note']}:{'GDAE'[p.string]}{p.finger}"
                + ("" if "GDAE"[p.string] == v["string"] else "!" + v["string"])
                for p, v in zip(pl, ref[e]["notes"], strict=True)
            ),
        )
    (OUT / "fit.json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")


# Elman's five slides (docs/VIOLIN_PLAN.md "Elman's slides"): (bar, index) of the note slid from and
# to, each pair necessarily on one string; his long and slurred E5s are stopped (vibrated)
ELMAN_SLIDES = (
    ((3, 1), (3, 2)),
    ((7, 1), (7, 2)),
    ((11, 1), (11, 2)),
    ((12, 2), (13, 0)),
    ((13, 5), (14, 0)),
)


def meditation_schedule(bars=(3, 21)):
    import violin_meditation as vm

    from varimu.violin import score

    return score.schedule(vm.piece(ports=False), bars)


def note_keys(sch) -> list[tuple[int, int]]:
    """(bar, index in the bar) per schedule note."""
    out, last, k = [], None, 0
    for n in sch.notes:
        k = k + 1 if n[3] == last else 0
        last = n[3]
        out.append((n[3], k))
    return out


def style_places(notes, name: str):
    from dataclasses import replace

    from varimu.violin import fingering

    if name == "greedy":
        return greedy(notes)
    if name == "defaults":
        return fingering.plan(notes)
    fits = json.loads((OUT / "fit.json").read_bytes())["fits"]
    return fingering.plan(notes, replace(fingering.Style(), **fits[name]["weights"]))


def elman_check(sch, places) -> dict:
    keys = note_keys(sch)
    at = dict(zip(keys, places, strict=True))
    same = []
    for a, b in ELMAN_SLIDES:
        pa, pb = at[a], at[b]
        same.append(bool(pa and pb and pa.string == pb.string and pa.position != pb.position))
    e5 = []
    for (a, b, m, _bar, _beat, st, _f), p, _k in zip(sch.notes, places, keys, strict=True):
        if m != 76:
            continue
        slurred = sum(1 for n in sch.notes if n[5] == st) > 1
        if b - a >= 0.6 or slurred:
            e5.append(bool(p and p.finger > 0))
    shifts = sum(
        1
        for q, p in zip(places, places[1:], strict=False)
        if q and p and q.position != p.position and p.finger
    )
    return {
        "slide_pairs_shifted_on_one_string": same,
        "long_or_slurred_E5_stopped": e5,
        "shifts": shifts,
    }


def cmd_plan(args) -> None:
    from varimu.violin import fingering

    sch = meditation_schedule()
    notes = fingering.schedule_notes(sch)
    keys = note_keys(sch)
    res = {}
    names = ["greedy", "defaults", "on Bach", "on Tchaikovsky", "on both"]
    for nm in names:
        pl = style_places(notes, nm)
        chk = elman_check(sch, pl)
        res[nm] = {
            **chk,
            "places": [
                None if p is None else [p.string, p.finger, p.offset, p.position] for p in pl
            ],
        }
        print(
            f"{nm:16s} slides on one string {sum(chk['slide_pairs_shifted_on_one_string'])}/5",
            f"E5 stopped {sum(chk['long_or_slurred_E5_stopped'])}"
            f"/{len(chk['long_or_slurred_E5_stopped'])}",
            "shifts",
            chk["shifts"],
        )
        if args.verbose:
            from varimu.violin import score as _s  # noqa: F401

            NAMES = "C C# D D# E F F# G G# A A# B".split()
            print(
                "  ",
                " ".join(
                    f"{k[0]}.{NAMES[n[2] % 12]}{n[2] // 12 - 1}:"
                    f"{'GDAE'[p.string]}{p.finger}p{p.position}"
                    for k, n, p in zip(keys, sch.notes, pl, strict=True)
                    if p
                ),
            )
    (OUT / "plan.json").write_text(json.dumps(res, indent=1) + chr(10), encoding="utf-8")


SLIDE_S = 0.06  # Elman's slides in bars 3-14 read 69-93 ms, his clean changes 3 ms (one frame)
AUDIBLE_S = 0.025  # bars 15-21 also hold quicker audible shifts (27-45 ms): any shift heard


def elman_changes(sch) -> list[dict]:
    """The Méditation's changes of LEAP_SEMITONES or more (schedule order), with Elman's glide
    time from ``reports/violin/elman/slides.json`` (``violin_elman.py slides``, bars 3-21); octave
    changes left out (the measure can't read them: "Elman's slides")."""
    from varimu.violin import fingering

    d = json.loads((ROOT / "reports" / "violin" / "elman" / "slides.json").read_bytes())
    rows = iter(d["changes"])
    out = []
    ns = sch.notes
    for i in range(len(ns) - 1):
        iv = ns[i + 1][2] - ns[i][2]
        if abs(iv) < d["min_semitones"]:
            continue
        r = next(rows)
        assert r["bar"] == ns[i + 1][3], (r, ns[i + 1])
        if abs(iv) % 12 == 0 or r["elman_s"] is None or abs(iv) < fingering.LEAP_SEMITONES:
            continue
        out.append(
            {"i": i, "bar": r["bar"], "from": r["from"], "to": r["to"], "elman_s": r["elman_s"]}
        )
    return out


def slide_score(sch, notes, places, changes, lo_bar, hi_bar, thr) -> dict:
    from varimu.violin import fingering

    hit = fa = miss = cr = 0
    for c in changes:
        if not lo_bar <= c["bar"] <= hi_bar:
            continue
        i = c["i"]
        q, p = places[i], places[i + 1]
        pred = bool(q and p and fingering.is_slide(q, p, notes[i], notes[i + 1]))
        real = c["elman_s"] >= thr
        hit += pred and real
        fa += pred and not real
        miss += real and not pred
        cr += not pred and not real
    n = hit + fa + miss + cr
    return {
        "hit": hit,
        "false": fa,
        "miss": miss,
        "clean": cr,
        "accuracy": (hit + cr) / n if n else None,
    }


ELMAN_GRID = {
    "cross": (0.25, 0.5, 1.0, 2.0),
    "open": (0.0, 0.5, 2.0),
    "pos": (0.0, 0.02, 0.05, 0.1),
    "thin": (0.0, 0.25, 0.5),
    "leap_slide": (0.0, -0.5, -1.0, -1.5, -2.0, -3.0),
}


def cmd_elman(args) -> None:
    """Elman's fingering style: the planner's weights for which the changes his fingering shifts
    on one string between connected notes are his slides, fitted on bars 3-14 (a slide: SLIDE_S),
    tested on bars 15-21 (an audible shift: AUDIBLE_S); his long and slurred E5s stopped."""
    import itertools
    from dataclasses import asdict, replace

    from varimu.violin import fingering

    sch = meditation_schedule()
    notes = fingering.schedule_notes(sch)
    ch = elman_changes(sch)
    print(
        len(ch),
        "readable changes;",
        sum(c["elman_s"] >= SLIDE_S for c in ch if c["bar"] <= 14),
        "slides in bars 3-14;",
        sum(c["elman_s"] >= AUDIBLE_S for c in ch if c["bar"] >= 15),
        "audible shifts in 15-21",
    )
    rows = []
    for vals in itertools.product(*(ELMAN_GRID[k] for k in ELMAN_GRID)):
        w = dict(zip(ELMAN_GRID, vals, strict=True))
        st = replace(fingering.Style(), **w)
        pl = fingering.plan(notes, st)
        tr = slide_score(sch, notes, pl, ch, 3, 14, SLIDE_S)
        te = slide_score(sch, notes, pl, ch, 15, 21, AUDIBLE_S)
        chk = elman_check(sch, pl)
        e5 = sum(chk["long_or_slurred_E5_stopped"]) == len(chk["long_or_slurred_E5_stopped"])
        rows.append((w, tr, te, chk["shifts"], e5))
    ok = [r for r in rows if r[4]]
    best = max(ok, key=lambda r: (r[1]["accuracy"], -r[3]))
    w, tr, te, shifts, _ = best
    print("fitted on bars 3-14:", w, "train", tr, "held out 15-21", te, "shifts", shifts)
    near = [r for r in ok if r[1]["accuracy"] >= best[1]["accuracy"] - 1e-9]
    print(
        len(near),
        "rows tie on the training accuracy; their held-out accuracies:",
        sorted({round(r[2]["accuracy"], 3) for r in near}),
    )
    for nm in ("greedy", "defaults", "cnsm_soloist"):
        if nm == "cnsm_soloist":
            pl = fingering.plan(notes, fingering.style("cnsm_soloist"))
        else:
            pl = style_places(notes, nm)
        print(
            nm,
            "train",
            slide_score(sch, notes, pl, ch, 3, 14, SLIDE_S),
            "held out",
            slide_score(sch, notes, pl, ch, 15, 21, AUDIBLE_S),
        )
    st = replace(fingering.Style(), **w)
    pl = fingering.plan(notes, st)
    keys = note_keys(sch)
    NAMES = "C C# D D# E F F# G G# A A# B".split()
    print(
        " ".join(
            f"{k[0]}.{NAMES[n[2] % 12]}{n[2] // 12 - 1}:{'GDAE'[p.string]}{p.finger}p{p.position}"
            for k, n, p in zip(keys, sch.notes, pl, strict=True)
            if p
        )
    )
    out = {
        "weights": asdict(st),
        "train": tr,
        "held_out": te,
        "shifts": shifts,
        "ties": len(near),
        "changes": ch,
    }
    (OUT / "elman.json").write_text(json.dumps(out, indent=1) + chr(10), encoding="utf-8")


def cmd_slides(args) -> None:
    """A take's slides by Elman's measure (``violin_elman._glides``: the 25-75 % glide time over
    [onset - 0.3 s, onset + 0.25 s]) at every change of LEAP_SEMITONES or more, split by what the
    take's plan did there (an expressive slide, a plain shift, a crossing or a change within the
    hand), against Elman's slides (69-93 ms in bars 3-14) and clean changes (3 ms)."""
    import soundfile as sf
    import violin_elman as ve

    out = {}
    for take in args.take:
        tk = Path(take)
        y, fs = sf.read(tk)
        y = y if y.ndim == 1 else y.mean(axis=1)
        d = json.loads(tk.with_suffix(".json").read_bytes())
        nt = d["note_times"]
        fi = d.get("fingering") or {}
        slid = {round(t, 4) for t in fi.get("slides", [])}
        places = fi.get("places")
        rows = []
        for i in range(len(nt) - 1):
            a, b = nt[i], nt[i + 1]
            iv = b["midi"] - a["midi"]
            if abs(iv) < 3 or abs(iv) % 12 == 0:
                continue
            g = ve._glides(y, fs, [(a["t"], b["t"], b["end"], a["midi"], b["midi"])], 0.0)[0]
            kind = "unknown"
            if places and places[i] and places[i + 1]:
                q, pp = places[i], places[i + 1]
                if round(b["t"], 4) in slid:
                    kind = "slide"
                elif q[0] != pp[0]:
                    kind = "crossing"
                elif q[3] != pp[3] and q[1] and pp[1]:
                    kind = "shift"
                else:
                    kind = "in hand"
            rows.append(
                {
                    "bar": b["bar"],
                    "from": a["midi"],
                    "to": b["midi"],
                    "kind": kind,
                    "glide_s": None if g is None else round(g, 4),
                }
            )
        by = {}
        for r in rows:
            if r["glide_s"] is not None:
                by.setdefault(r["kind"], []).append(r["glide_s"])
        summ = {
            k: {
                "n": len(v),
                "median_ms": round(1000 * float(np.median(v)), 1),
                "range_ms": [round(1000 * min(v), 1), round(1000 * max(v), 1)],
            }
            for k, v in by.items()
        }
        out[take] = {"by_kind": summ, "changes": rows}
        print(tk.name, json.dumps(summ))
    (OUT / "slides.json").write_text(json.dumps(out, indent=1) + chr(10), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("cnsm")
    sub.add_parser("fit")
    sp = sub.add_parser("plan")
    sp.add_argument("--verbose", action="store_true")
    sub.add_parser("elman")
    sp = sub.add_parser("slides")
    sp.add_argument("--take", nargs="+", required=True)
    args = ap.parse_args()
    cmds = {
        "cnsm": cmd_cnsm,
        "fit": cmd_fit,
        "plan": cmd_plan,
        "elman": cmd_elman,
        "slides": cmd_slides,
    }
    cmds[args.cmd](args)


if __name__ == "__main__":
    main()
