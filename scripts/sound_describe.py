"""Describe takes in a listener's words (``varimu.woodwind.describe``) and, given the user's labels,
say where the reading and the ear agree.

    uv run python scripts/sound_describe.py [DIR] [--labels FILE] [--midi M] [--plots]
    uv run --extra listen python scripts/sound_describe.py --real [--workers N]

--real is the held-out check: real oboes (Iowa MIS's A#3-B5 at pp / mf / ff, URMP's oboe parts in
pieces) should read as plain notes; ``low_held_f_reedlaw`` (labelled note by note on 2026-12-03:
A#3 starts low, D4 flips to its octave, the rest fine, C#4 "about to flip ... harsh") is set against
its labels -> reports/woodwind/oboe/audit/describe_real.json.

DIR defaults to reports/woodwind/oboe_depth/listen (labels: its user_labels.json). Each file's
sounding
stretches (gaps of silence between) are read in turn; a stretch's note comes from the file name's
note tokens (``oboe_main_As3_C4_Cs4_*``: A#3, C4, C#4) or ``--midi`` (default 58, A#3: the depth
cone's first resonance, 230 Hz). Writes DIR/describe/describe.json and, with --plots, a spectrogram
per file with the words drawn under it.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import numpy as np
import soundfile as sf

from varimu.woodwind import describe as ds

ROOT = Path(__file__).resolve().parents[1]
FAULTS = {
    "squeak",
    "octave",
    "double",
    "twelfth",
    "below",
    "unpitched",
    "warble",
    "in_between",
    "slow",
    "off_pitch",
}
NOTE_NAMES = {"C": 0, "Cs": 1, "D": 2, "Ds": 3, "E": 4, "F": 5, "Fs": 6, "G": 7, "Gs": 8, "A": 9,
              "As": 10, "B": 11}  # fmt: skip
COLORS = {"note": "#4caf50", "in_between": "#cddc39", "warble": "#ff9800", "squeak": "#e91e63",
          "octave": "#9c27b0", "double": "#673ab7", "twelfth": "#3f51b5", "below": "#795548",
          "unpitched": "#9e9e9e", "onset": "#bdbdbd"}  # fmt: skip


def stretches(x: np.ndarray, fs: float, quiet_db: float = 35.0, min_s: float = 0.2):
    hop = int(0.01 * fs)
    e = np.array([np.sqrt(np.mean(x[i : i + hop] ** 2)) for i in range(0, x.size - hop, hop)])
    lv = 20 * np.log10(e + 1e-12)
    on = lv > lv.max() - quiet_db
    out, k = [], 0
    while k < on.size:
        if not on[k]:
            k += 1
            continue
        j = k
        while j < on.size and on[j]:
            j += 1
        if (j - k) * 0.01 >= min_s:
            out.append((max(0.0, k * 0.01 - 0.1), min(j * 0.01 + 0.02, x.size / fs)))
        k = j
    return out


def notes_from_name(name: str) -> list[int] | None:
    toks = re.findall(r"(?<=_)([A-G]s?)(\d)(?=_)", name)
    return [12 * (int(o) + 1) + NOTE_NAMES[n] for n, o in toks] or None


def words_of(d: dict, min_s: float = 0.1) -> list[str]:
    seq = ["slow"] if ds.is_slow(d) else []
    for s in d["segments"]:
        if (s["dur_s"] < min_s and s["word"] != "squeak") or s["word"] in (
            "attack",
            "transient",
            "onset",
        ):
            continue
        if not seq or seq[-1] != s["word"]:
            seq.append(s["word"])
    return seq


# what the ear's word may be read as: on the cone the ear didn't separate the octave regime from a
# note with a weak fundamental ("an intermediate tone" for both, "a higher tone" for the octave)
SAME = {"in_between": {"in_between", "octave"}, "octave": {"octave", "in_between"}}


def agree(mine: list[str], heard: list[str]) -> str:
    """'yes' when the ear's fault words appear in the reading in order and the reading has no fault
    the ear didn't name (``SAME``: the words the ear used for one percept); 'missed' / 'extra'."""
    k, missing = 0, []
    for w in heard:
        ok = SAME.get(w, {w})
        j = next((i for i in range(k, len(mine)) if mine[i] in ok), None)
        if j is None:
            missing.append(w)
        else:
            k = j + 1
    named = set().union(*(SAME.get(w, {w}) for w in heard)) if heard else set()
    extra = sorted({w for w in mine if w in FAULTS} - named)
    if not missing and not extra:
        return "yes"
    out = []
    if missing:
        out.append("missed " + "/".join(missing))
    if extra:
        out.append("extra " + "/".join(extra))
    return "; ".join(out)


def plot(path: Path, x, fs, reads, out: Path):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from scipy import signal

    fr, t, s = signal.spectrogram(x, fs, nperseg=4096, noverlap=4096 - 480)
    fig, ax = plt.subplots(2, 1, figsize=(13, 5.5), sharex=True,
                           gridspec_kw={"height_ratios": [4, 1]})  # fmt: skip
    m = fr < 3000
    top = 10 * np.log10(s.max())
    ax[0].pcolormesh(t, fr[m], 10 * np.log10(s[m] + 1e-14), vmin=top - 70, vmax=top,
                     shading="auto", cmap="magma")  # fmt: skip
    ax[0].set_ylabel("Hz")
    ax[0].set_title(path.name)
    for d in reads:
        for sg in d["segments"]:
            ax[1].axvspan(sg["t_s"], sg["t_s"] + sg["dur_s"], color=COLORS.get(sg["word"], "k"))
            if sg["dur_s"] > 0.12:
                ax[1].text(sg["t_s"] + sg["dur_s"] / 2, 0.5, sg["word"].replace("_", "-"),
                           ha="center", va="center", fontsize=8,
                           rotation=90 if sg["dur_s"] < 0.4 else 0)  # fmt: skip
    ax[1].set_yticks([])
    ax[1].set_xlabel("s")
    fig.tight_layout()
    fig.savefig(out, dpi=80)
    plt.close(fig)


REEDLAW_LABELS = {58: ["slow", "note"], 61: ["note"], 62: ["octave"]}  # the rest: ["note"]


def _real_job(item):
    import oboe_audit_check as oac

    kind, name, path, notes = item
    x, fs = oac.read(path)
    if kind == "iowa":
        notes = oac.iowa_notes(x, fs, name.split(".")[1])
    rows = []
    for m, t0, t1, *_ in notes:
        if kind != "urmp":  # a note after silence: read from before its onset
            t0 = max(0.0, float(t0) - 0.1)
        r = ds.describe(x, fs, int(m), float(t0), float(t1))
        rows.append({"midi": int(m), "t0_s": round(float(t0), 2), "words": words_of(r),
                     "reading": ds.sentence(r), "late_s": r["late_s"]})  # fmt: skip
    return kind, name, rows


def real(workers: int) -> None:
    import sys
    from collections import Counter
    from multiprocessing import Pool

    sys.path.insert(0, str(ROOT / "scripts"))
    import oboe_audit_check as oac

    its = [i for i in oac.items(["iowa", "urmp"])]
    its.append(("render", "low_held_f_reedlaw", oac.PHRASES / "low_held_f_reedlaw.wav",
                oac.render_notes("low_held", "f")))  # fmt: skip
    with Pool(workers) as pool:
        res = pool.map(_real_job, its)
    out = {}
    for kind, name, rows in res:
        out[f"{kind}:{name}"] = rows
    for kind in ("iowa", "urmp"):
        for low in (True, False):
            sel = [r for k, _n, rows in res if k == kind for r in rows if (r["midi"] <= 69) == low]
            if not sel:
                continue
            faulty = [r for r in sel if any(w in FAULTS for w in r["words"])]
            cnt = Counter(w for r in faulty for w in set(r["words"]) if w in FAULTS)
            print(
                f"{kind} {'A#3-A4' if low else 'above A4'}: {len(faulty)} of {len(sel)} notes "
                f"with a "
                f"fault word {dict(cnt)}"
            )
            out[f"_{kind}_{'low' if low else 'high'}"] = {"notes": len(sel), "faulty": len(faulty),
                                                         "words": dict(cnt)}  # fmt: skip
    for k, name, rows in res:
        if k != "render":
            continue
        print(f"== {name}")
        for r in rows:
            heard = REEDLAW_LABELS.get(r["midi"], ["note"])
            print(
                f"   {r['midi']} {r['t0_s']:5.2f} s  {r['reading']}  -> {agree(r['words'], heard)}"
            )
    path = ROOT / "reports/woodwind/oboe/audit/describe_real.json"
    path.write_text(json.dumps(out, indent=1), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("dir", nargs="?", default=str(ROOT / "reports/woodwind/oboe_depth/listen"))
    ap.add_argument("--labels")
    ap.add_argument("--midi", type=int, default=58)
    ap.add_argument("--plots", action="store_true")
    a = ap.parse_args()
    if a.real:
        real(a.workers)
        return
    d = Path(a.dir)
    lab_path = Path(a.labels) if a.labels else d / "user_labels.json"
    labels = json.loads(lab_path.read_text(encoding="utf-8")) if lab_path.exists() else {}
    out = d / "describe"
    out.mkdir(exist_ok=True)
    res, n_yes, n_all = {}, 0, 0
    for f in sorted(d.glob("*.wav")):
        x, fs = sf.read(f)
        if x.ndim > 1:
            x = x.mean(1)
        st = stretches(x, fs)
        named = notes_from_name(f.name)
        notes = named or [a.midi] * len(st)
        heard = labels.get(f.name, {}).get("words")
        reads, rows = [], []
        for i, (t0, t1) in enumerate(st):
            r = ds.describe(x, fs, notes[min(i, len(notes) - 1)], t0, t1)
            reads.append(r)
            row = {"t0_s": t0, "t1_s": round(t1, 2), "midi": r["midi"], "reading": ds.sentence(r),
                   "words": words_of(r), "segments": r["segments"], "speaks_s": r["speaks_s"],
                   "late_s": r["late_s"]}  # fmt: skip
            if heard and i < len(heard):
                row["heard"] = heard[i]
                row["agree"] = agree(row["words"], heard[i])
                n_all += 1
                n_yes += row["agree"] == "yes"
            rows.append(row)
        res[f.name] = rows
        print(f"== {f.name}" + (f"   [{labels[f.name]['heard']}]" if f.name in labels else ""))
        for row in rows:
            tag = f"  -> {row['agree']}" if "agree" in row else ""
            print(
                f"   {row['t0_s']:5.2f} s  [speaks {row['speaks_s']} late {row['late_s']}] "
                f"{row['reading']}{tag}"
            )
        if a.plots:
            plot(f, x, fs, reads, out / f"{f.stem}.png")
    if n_all:
        print(f"\nagree with the ear on {n_yes} of {n_all} stretches")
        res["_agreement"] = {"yes": n_yes, "stretches": n_all}
    (out / "describe.json").write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
