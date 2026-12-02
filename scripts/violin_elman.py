"""Elman's Méditation: a recording's own timing for the score (docs/VIOLIN_PLAN.md "Elman's
timing").

Mischa Elman with Josef Bonime, Victor 6100 (matrix C-13186, take 3, Camden NJ, 1919-11-10;
web: https://adp.library.ucsb.edu/index.php/objects/refer/39469); the transfer from FAU's
Richard Stern / Research Station collection (web: https://rsa.fau.edu/album/4281: "pre-1923
Victor recordings are in the public domain"), in the untracked ``real instrument samples/Elman
1919 Meditation/``. Bars 3-15 of the violin aligned note by note (``varimu.violin.align``), the
times corrected for the transfer's speed from its tuning.

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_elman.py align [--plot]
        -> config/violin/timing/elman_1919.json, reports/violin/elman/align.png
    uv run python scripts/violin_elman.py tempo   # his local tempo vs the score's arch
    uv run python scripts/violin_elman.py vibrato   # his vibrato per note vs the player's
    uv run python scripts/violin_elman.py slides [--take WAV]   # his slides vs a take's
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
REC = ROOT / "real instrument samples" / "Elman 1919 Meditation" / "elman_1919_meditation.mp3"
OUT = ROOT / "reports" / "violin" / "elman"
TIMING = ROOT / "config" / "violin" / "timing" / "elman_1919.json"
VIB = ROOT / "config" / "violin" / "vibrato" / "elman_1919.json"
# where bars 3-21 lie in the transfer (seconds, read off its pitch track: the violin enters at
# ~7.7 s, bar 15's F#6 at ~49.5 s, bar 21's D4 ends at ~73.7 s: the exit state takes what
# follows; bars 3-15 until session 20, SEARCH_S then (6.0, 51.0))
SEARCH_S = (6.0, 75.0)
BARS = (3, 21)
# the transfer's speed assumes Elman tuned to A440 (provisional: model knowledge, US concert
# pitch by 1919; Victor's recording speed and the transfer's are not documented)
A_REF_HZ = 440.0


def load():
    import soundfile as sf

    x, fs = sf.read(REC)
    x = x if x.ndim == 1 else x.mean(axis=1)
    return x.astype(float), float(fs)


def score_notes(bars=(3, 15)):
    import violin_meditation as vm

    out = []
    for bar, content in vm.SCORE:
        if bars[0] <= bar <= bars[1]:
            beat = 0.0
            for i, (name, beats, stroke, flags) in enumerate(content):
                out.append((bar, i, beat, beats, name, vm.midi(name), stroke, flags))
                beat += beats
    return out


def cmd_align(args) -> None:
    from varimu.violin import align

    x, fs = load()
    sp = align.spectrogram(x, fs)
    f = (sp.t_s >= SEARCH_S[0]) & (sp.t_s <= SEARCH_S[1])
    notes = score_notes(BARS)
    midis = [n[5] for n in notes]
    tune = align.tuning_cents(sp, f, midis)
    print(f"tuning {tune:+.1f} c re A440 -> the transfer runs x {2 ** (tune / 1200):.4f}")
    spans, emit, times = align.align(sp, midis, tune, *SEARCH_S)
    spans = align.split_repeats(sp, spans, midis, [n[3] for n in notes])
    speed = 2 ** (tune / 1200)  # recording time = transfer time x speed
    rows = []
    for j, (n, (a, b)) in enumerate(zip(notes, spans, strict=True)):
        k = np.flatnonzero((times >= a) & (times < b))
        conf = float(np.median(emit[j, k]))
        rows.append(
            {
                "bar": n[0],
                "index": n[1],
                "beat": n[2],
                "beats": n[3],
                "pitch": n[4],
                "onset_transfer_s": round(a, 4),
                "end_transfer_s": round(b, 4),
                "onset_s": round(a * speed, 4),
                "end_s": round(b * speed, 4),
                "salience_margin": round(conf, 3),
            }
        )
        print(
            f"bar {n[0]:2d} beat {n[2]:5.2f} {n[4]:4s} {a:7.3f} -> {b:7.3f} "
            f"({b - a:5.3f} s) margin {conf:+.2f}"
        )
    TIMING.parent.mkdir(parents=True, exist_ok=True)
    meta = {
        "source": "Mischa Elman, Josef Bonime (piano), Victor 6100, matrix C-13186 take 3, "
        "1919-11-10 (web: https://adp.library.ucsb.edu/index.php/objects/refer/39469); transfer "
        "web: https://rsa.fau.edu/album/4281 (public domain); aligned by scripts/violin_elman.py",
        "tuning_cents_re_a440": round(tune, 2),
        "speed_correction": round(speed, 5),
        "speed_source": "provisional: model knowledge (Elman at A440; the transfer's pitch "
        "offset taken as its speed error)",
        "bars": list(BARS),
        "notes": rows,
    }
    TIMING.write_bytes(json.dumps(meta, indent=1, ensure_ascii=False).encode("utf-8"))
    print(f"-> {TIMING.relative_to(ROOT)}")
    if args.plot:
        _plot(sp, tune, rows, notes)


def _plot(sp, tune, rows, notes) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from varimu.violin import align

    OUT.mkdir(parents=True, exist_ok=True)
    f = (sp.t_s >= SEARCH_S[0]) & (sp.t_s <= SEARCH_S[1])
    grid = np.arange(62, 92)
    roll = np.stack([align.salience(sp, m, tune)[f] for m in grid])
    roll -= roll.max(axis=0, keepdims=True)
    t = sp.t_s[f]
    n_pan = 4
    span = (t[-1] - t[0]) / n_pan
    fig, axes = plt.subplots(n_pan, 1, figsize=(16, 3.2 * n_pan))
    for p, ax in enumerate(axes):
        lo, hi = t[0] + p * span, t[0] + (p + 1) * span
        ax.imshow(
            roll,
            aspect="auto",
            origin="lower",
            extent=[t[0], t[-1], grid[0] - 0.5, grid[-1] + 0.5],
            vmin=-3,
            vmax=0,
            cmap="magma",
        )
        for r, n in zip(rows, notes, strict=True):
            a, b = r["onset_transfer_s"], r["end_transfer_s"]
            if b < lo or a > hi:
                continue
            ax.plot([a, b], [n[5], n[5]], color="cyan", lw=2)
            ax.axvline(a, color="white", lw=0.5, alpha=0.6)
            ax.text(a, n[5] + 0.6, f"{n[0]}.{n[1]}", color="cyan", fontsize=7)
        ax.set_xlim(lo, hi)
        ax.set_ylabel("MIDI")
    axes[-1].set_xlabel("transfer time (s)")
    fig.tight_layout()
    fig.savefig(OUT / "align.png", dpi=90)
    print(f"-> {(OUT / 'align.png').relative_to(ROOT)}")


def cmd_tempo(args) -> None:
    """Elman's local tempo (beats a minute per note) against the score's tempo with its rall. and
    phrase arch (what the model played until now) -> reports/violin/elman/tempo.png, .json."""
    import violin_meditation as vm

    from varimu.violin import score

    a = score.schedule(vm.piece(), (3, 15))
    b = score.schedule(vm.piece("elman_1919"), (3, 15))
    rows = []
    for na, nb, beats in zip(a.notes, b.notes, a.beats, strict=True):
        rows.append(
            {
                "bar": na[3],
                "beat": round(na[4], 3),
                "beats": beats,
                "arch_bpm": round(60 * beats / (na[1] - na[0]), 1),
                "elman_bpm": round(60 * beats / (nb[1] - nb[0]), 1),
            }
        )
    bars = {}
    for na, nb, beats in zip(a.notes, b.notes, a.beats, strict=True):
        d = bars.setdefault(na[3], [0.0, 0.0, 0.0])
        d[0] += na[1] - na[0]
        d[1] += nb[1] - nb[0]
        d[2] += beats
    print("bar  beats  arch s  elman s  (bpm arch / elman)")
    for bar, (sa, sb, bt) in bars.items():
        print(f"{bar:3d} {bt:5.2f} {sa:7.2f} {sb:8.2f}   {60 * bt / sa:5.1f} / {60 * bt / sb:5.1f}")
    ta = a.notes[-1][1] - a.notes[0][0]
    tb = b.notes[-1][1] - b.notes[0][0]
    print(f"bars 3-15: arch {ta:.2f} s, Elman {tb:.2f} s")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "tempo.json").write_bytes(
        json.dumps({"notes": rows, "arch_s": ta, "elman_s": tb}, indent=1).encode("utf-8")
    )
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    x = [r["bar"] + r["beat"] / 4 for r in rows]
    fig, ax = plt.subplots(figsize=(12, 4))
    ax.step(x, [r["arch_bpm"] for r in rows], where="post", label="score tempo + arch (until now)")
    ax.step(x, [r["elman_bpm"] for r in rows], where="post", label="Elman 1919")
    ax.set_yscale("log")
    ax.set_xlabel("bar")
    ax.set_ylabel("local tempo (bpm, per note)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUT / "tempo.png", dpi=90)


def cmd_vibrato(args) -> None:
    """Elman's vibrato per note (``align.pitch_track`` / ``align.vibrato`` on each aligned note of
    at least 0.35 s, from 60 ms after its onset to 30 ms before its end: the slides out) ->
    reports/violin/elman/vibrato.json and the medians, against the player's VIBRATO_HZ /
    VIBRATO_CENTS (the CNSM player's scales)."""
    from varimu.violin import align, player

    x, fs = load()
    d = json.loads(TIMING.read_bytes())
    tune = d["tuning_cents_re_a440"]
    speed = d["speed_correction"]
    rows = []
    for n in d["notes"]:
        a, b = n["onset_transfer_s"], n["end_transfer_s"]
        if b - a < 0.35:
            continue
        t, c = align.pitch_track(x, fs, score_midi(n["pitch"]), tune, a + 0.06, b - 0.03)
        v = align.vibrato(t, c)
        if v is None:
            continue
        # the transfer's speed: its rate reads x speed fast, its times x 1 / speed short
        v["rate_hz"] = None if v["rate_hz"] is None else v["rate_hz"] / speed
        v["onset_s"] *= speed
        rows.append(
            {
                "bar": n["bar"],
                "index": n["index"],
                "beat": n["beat"],
                "pitch": n["pitch"],
                "length_s": round((b - a) * speed, 3),
                **{k: (None if w is None else round(w, 3)) for k, w in v.items()},
            }
        )
        r = rows[-1]
        print(
            f"bar {r['bar']:2d} {r['pitch']:4s} {r['length_s']:5.2f} s  rate {r['rate_hz']} Hz  "
            f"extent {r['extent_cents']:5.1f} c  centre {r['centre_cents']:+5.1f} c  "
            f"onset {r['onset_s']:.2f} s"
        )
    rates = [r["rate_hz"] for r in rows if r["rate_hz"]]
    exts = [r["extent_cents"] for r in rows]
    summary = {
        "notes": rows,
        "median_rate_hz": float(np.median(rates)),
        "rate_quartiles_hz": [float(q) for q in np.percentile(rates, (25, 75))],
        "median_extent_cents": float(np.median(exts)),
        "extent_quartiles_cents": [float(q) for q in np.percentile(exts, (25, 75))],
        "player_rate_hz": player.VIBRATO_HZ,
        "player_extent_cents": player.VIBRATO_CENTS,
    }
    print(
        f"Elman: rate {summary['median_rate_hz']:.2f} Hz {summary['rate_quartiles_hz']}, "
        f"extent {summary['median_extent_cents']:.1f} c {summary['extent_quartiles_cents']}; "
        f"the player: {player.VIBRATO_HZ} Hz, {player.VIBRATO_CENTS} c"
    )
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "vibrato.json").write_bytes(json.dumps(summary, indent=1).encode("utf-8"))
    # the player's per-note vibrato (``violin_meditation.py --vibrato elman_1919``): each measured
    # note's rate (the medians' where none was found), half swing and rise; the rest the medians
    rises = [r["onset_s"] for r in rows]
    default = [summary["median_rate_hz"], summary["median_extent_cents"], float(np.median(rises))]
    cfg = {
        "source": d["source"] + "; measured by scripts/violin_elman.py vibrato "
        "(align.pitch_track / align.vibrato: rates exact, swings within 10 % on synthetic vibrato)",
        "notes": [
            {
                "bar": r["bar"],
                "index": r["index"],
                "pitch": r["pitch"],
                "rate_hz": r["rate_hz"] or default[0],
                "extent_cents": r["extent_cents"],
                "onset_s": r["onset_s"],
            }
            for r in rows
        ],
        "default": default,
    }
    VIB.parent.mkdir(parents=True, exist_ok=True)
    VIB.write_bytes(json.dumps(cfg, indent=1, ensure_ascii=False).encode("utf-8"))
    print(f"-> {VIB.relative_to(ROOT)}")


def _glides(x, fs, changes, tune: float) -> list:
    """Each change (a_on, b_on, b_end, midi_a, midi_b): the 25-75 % glide time
    (``align.glide_time``) over [b_on - 0.3 s (not before a's start), b_on + 0.25 s (not past b's
    end)]."""
    from varimu.violin import align

    out = []
    for a_on, b_on, b_end, ma, mb in changes:
        t, semis = align.glide_track(
            x, fs, ma, mb, tune, max(a_on + 0.02, b_on - 0.3), min(b_end - 0.01, b_on + 0.25)
        )
        out.append(align.glide_time(t, semis, mb - ma))
    return out


def cmd_slides(args) -> None:
    """Elman's slides: the 25-75 % glide time at each note change of ``--min`` semitones or more
    (the transfer's speed corrected), and the same measure on a model take at the same changes
    (``--take``: a violin_meditation.py take on Elman's timing, its JSON beside it) ->
    reports/violin/elman/slides.json."""
    import soundfile as sf

    x, fs = load()
    d = json.loads(TIMING.read_bytes())
    tune, speed = d["tuning_cents_re_a440"], d["speed_correction"]
    ns = d["notes"]
    pairs = [
        (i, ns[i], ns[i + 1])
        for i in range(len(ns) - 1)
        if abs(score_midi(ns[i + 1]["pitch"]) - score_midi(ns[i]["pitch"])) >= args.min
    ]
    ch = [
        (
            a["onset_transfer_s"],
            b["onset_transfer_s"],
            b["end_transfer_s"],
            score_midi(a["pitch"]),
            score_midi(b["pitch"]),
        )
        for _i, a, b in pairs
    ]
    rec = [None if g is None else g * speed for g in _glides(x, fs, ch, tune)]
    model = [None] * len(pairs)
    if args.take:
        take = Path(args.take)
        y, fs_t = sf.read(take)
        y = y if y.ndim == 1 else y.mean(axis=1)
        nt = json.loads(take.with_suffix(".json").read_bytes())["note_times"]
        chm = [
            (nt[i]["t"], nt[i + 1]["t"], nt[i + 1]["end"], nt[i]["midi"], nt[i + 1]["midi"])
            for i, _a, _b in pairs
        ]
        model = _glides(y, fs_t, chm, 0.0)
    rows = []
    for (_i, a, b), g_r, g_m in zip(pairs, rec, model, strict=True):
        rows.append(
            {
                "bar": b["bar"],
                "from": a["pitch"],
                "to": b["pitch"],
                "elman_s": None if g_r is None else round(g_r, 4),
                "model_s": None if g_m is None else round(g_m, 4),
            }
        )
        print(
            f"bar {b['bar']:2d} {a['pitch']:>4s} -> {b['pitch']:4s}  Elman "
            f"{'-' if g_r is None else f'{1000 * g_r:4.0f} ms'}  model "
            f"{'-' if g_m is None else f'{1000 * g_m:4.0f} ms'}"
        )
    er = [r["elman_s"] for r in rows if r["elman_s"] is not None]
    mr = [r["model_s"] for r in rows if r["model_s"] is not None]
    summary = {
        "min_semitones": args.min,
        "changes": rows,
        "elman_median_s": float(np.median(er)) if er else None,
        "model_median_s": float(np.median(mr)) if mr else None,
        "take": args.take,
    }
    print(f"medians: Elman {summary['elman_median_s']}, model {summary['model_median_s']}")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "slides.json").write_bytes(json.dumps(summary, indent=1).encode("utf-8"))


def _cycle_stats(x, fs, spans, tune: float, speed: float) -> dict:
    """The vibrato cycle by cycle on each note of 0.6 s or more (``spans``: (onset_s, end_s,
    midi) in the signal's time; ``speed`` turns its times into the performance's): each half
    cycle's swing (half its extremum-to-extremum) against the time since the note's onset and
    before its end; per note the swing's coefficient of variation and the half periods' rising /
    falling ratio; on notes of 1 s or more the full cycles' (maximum to maximum) period sd and the
    lag-1 correlations of successive swings and periods."""
    from varimu.violin import align

    rows, per_note, lag_sw, lag_p, period_sd = [], [], [], [], []
    for a, b, m in spans:
        if (b - a) * speed < 0.6:
            continue
        t, c = align.pitch_track(x, fs, m, tune, a, b)
        if t.size < 20:
            continue
        y, keep = _extrema(t, c)
        if len(keep) < 5:
            continue
        half = []
        for i, j in zip(keep[:-1], keep[1:], strict=True):
            mid = 0.5 * (t[i] + t[j])
            sw = 0.5 * abs(y[j] - y[i])
            rows.append(((mid - a) * speed, (b - mid) * speed, sw))
            half.append((sw, (t[j] - t[i]) * speed, y[j] > y[i]))
        h = np.array(half, float)
        rise, fall = h[h[:, 2] == 1, 1], h[h[:, 2] == 0, 1]
        per_note.append(
            (float(np.std(h[:, 0]) / np.mean(h[:, 0])), float(np.mean(rise) / np.mean(fall)))
        )
        if (b - a) * speed < 1.0:
            continue
        mx = [i for i in keep if y[i] > 0]
        if len(mx) < 6:
            continue
        per = np.diff(t[mx]) * speed
        sw = np.array([0.5 * (y[i] - np.min(y[i:j])) for i, j in zip(mx[:-1], mx[1:], strict=True)])
        ok = (per > 0.1) & (per < 0.25)
        per, sw = per[ok], sw[ok]
        if per.size < 5:
            continue
        lag_sw.append(float(np.corrcoef(sw[:-1], sw[1:])[0, 1]))
        lag_p.append(float(np.corrcoef(per[:-1], per[1:])[0, 1]))
        period_sd.append(float(np.std(per) / np.mean(per)))
    r = np.array(rows, float)

    def binned(col, edges):
        out = []
        for lo, hi in edges:
            m = (r[:, col] >= lo) & (r[:, col] < hi)
            out.append(
                [lo, hi, int(m.sum()), round(float(np.median(r[m, 2])), 1) if m.any() else None]
            )
        return out

    return {
        "notes": len(per_note),
        "half_cycles": len(r),
        "swing_from_onset": binned(
            0, [(0, 0.1), (0.1, 0.2), (0.2, 0.3), (0.3, 0.5), (0.5, 1.2), (1.2, 9)]
        ),
        "swing_before_end": binned(1, [(0, 0.1), (0.1, 0.2), (0.2, 0.4), (0.4, 9)]),
        "swing_cv_median": round(float(np.median([p[0] for p in per_note])), 3),
        "rise_over_fall_median": round(float(np.median([p[1] for p in per_note])), 3),
        "period_sd_median": round(float(np.median(period_sd)), 3) if period_sd else None,
        "swing_lag1_median": round(float(np.median(lag_sw)), 3) if lag_sw else None,
        "period_lag1_median": round(float(np.median(lag_p)), 3) if lag_p else None,
    }


def _extrema(t, c):
    """``align.vibrato``'s detrended curve and its alternating extrema at least 50 ms apart."""
    dt = t[1] - t[0]
    w = max(int(round(0.04 / dt)), 1)
    y = c - np.convolve(c, np.ones(4 * w) / (4 * w), "same")
    s = np.sign(np.diff(y))
    keep = []
    for i in np.flatnonzero(s[1:] != s[:-1]) + 1:
        if keep and (t[i] - t[keep[-1]] < 0.05 or np.sign(y[i]) == np.sign(y[keep[-1]])):
            if abs(y[i]) > abs(y[keep[-1]]) and np.sign(y[i]) == np.sign(y[keep[-1]]):
                keep[-1] = i
            continue
        keep.append(i)
    return y, keep


def cmd_cycles(args) -> None:
    """Elman's vibrato cycle by cycle (``_cycle_stats``), and the same measure on model takes
    (``--take``: violin_meditation.py takes on Elman's timing, each JSON beside it; a take's
    note onsets are where its shifts start, the recording's where its slides arrive) ->
    reports/violin/elman/cycles.json (docs/VIOLIN_PLAN.md "Elman's vibrato, as a hand")."""
    import soundfile as sf

    x, fs = load()
    d = json.loads(TIMING.read_bytes())
    tune, speed = d["tuning_cents_re_a440"], d["speed_correction"]
    spans = [
        (n["onset_transfer_s"], n["end_transfer_s"], score_midi(n["pitch"])) for n in d["notes"]
    ]
    out = {"elman": _cycle_stats(x, fs, spans, tune, speed)}
    for take in args.take or []:
        y, fs_t = sf.read(take)
        y = y if y.ndim == 1 else y.mean(axis=1)
        nt = json.loads(Path(take).with_suffix(".json").read_bytes())["note_times"]
        out[Path(take).stem] = _cycle_stats(
            y, fs_t, [(n["t"], n["end"], n["midi"]) for n in nt], 0.0, 1.0
        )
    for name, st in out.items():
        print(f"== {name}: {st['notes']} notes, {st['half_cycles']} half cycles")
        print(
            "  swing from onset  "
            + "  ".join(f"{lo}-{hi}s {v}" for lo, hi, _n, v in st["swing_from_onset"])
        )
        print(
            "  swing before end  "
            + "  ".join(f"{lo}-{hi}s {v}" for lo, hi, _n, v in st["swing_before_end"])
        )
        print(
            f"  swing cv {st['swing_cv_median']}  period sd {st['period_sd_median']}  "
            f"lag-1 swing {st['swing_lag1_median']} period {st['period_lag1_median']}  "
            f"rise / fall {st['rise_over_fall_median']}"
        )
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "cycles.json").write_bytes(json.dumps(out, indent=1).encode("utf-8"))


def score_midi(name: str) -> int:
    import violin_meditation as vm

    return vm.midi(name)


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("align")
    a.add_argument("--plot", action="store_true")
    sub.add_parser("tempo")
    sub.add_parser("vibrato")
    sl = sub.add_parser("slides")
    sl.add_argument("--min", type=int, default=3, help="the smallest interval, semitones")
    sl.add_argument("--take", default=None, help="a model take's WAV (its JSON beside it)")
    cy = sub.add_parser("cycles")
    cy.add_argument("--take", nargs="*", default=[], help="model takes' WAVs (JSON beside)")
    args = ap.parse_args()
    cmds = {
        "align": cmd_align,
        "tempo": cmd_tempo,
        "vibrato": cmd_vibrato,
        "slides": cmd_slides,
        "cycles": cmd_cycles,
    }
    cmds[args.cmd](args)


if __name__ == "__main__":
    main()
