"""The bow's noise where the tone is weak (docs/VIOLIN_PLAN.md "The bow's noise").

Session 11 found the Philharmonia violinist's harmonics +5-7 dB and his sul ponticello +11 dB
noisier between the harmonics than his ordinary notes (``philharmonia.spectrum``'s floor), the
model's not. ``measure``: where that noise lies, per octave (``philharmonia.interharmonic``: the
gaps' median power density per f0 of bandwidth, re the note's harmonics and re the octave's mean
harmonic), for
- each of the violinist's techniques against his ordinary note at the same pitch and dynamic (the
  nearest dynamic where it's missing; the pairs' median differences per octave);
- his ordinary notes at pp against ff, at the same pitch (does the noise rise as the tone weakens
  within ordinary playing?);
- the Iowa MIS violin's ordinary notes (uncompressed AIFF, no vibrato) at pp / mf / ff: the
  Philharmonia's mp3s shape their quantization noise under the harmonics' masking, so their
  absolute floor is checked against a recording without a codec;
- the model's session-11 notes (their wavs beside their ordinary notes, ``MODEL_DIRS``).

    uv run python scripts/violin_bownoise.py measure [--out DIR]

-> reports/violin/bownoise/measure.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "violin" / "bownoise"
sys.path.insert(0, str(ROOT / "scripts"))

TECHNIQUES = (
    "arco-sul-ponticello",
    "natural-harmonic",
    "artificial-harmonic",
    "arco-sul-tasto",
    "con-sord",
    "arco-tremolo",
)
# the model's session-11 renders: directory -> (kind prefix, the violinist's technique)
MODEL_DIRS = {
    "reports/violin/articulations/timbre/notes": (
        ("ponticello", "arco-sul-ponticello"),
        ("tasto", "arco-sul-tasto"),
        ("mute", "con-sord"),
    ),
    "reports/violin/articulations/harmonics/notes": (
        ("natural", "natural-harmonic"),
        ("artificial", "artificial-harmonic"),
    ),
    "reports/violin/articulations/notes": (("tremolo", "arco-tremolo"),),
}
_WAV = re.compile(r"([a-z]+)_([A-G]s?\d)_([a-z-]+)_s(\d+)\.wav$")


def _diff(a: dict, b: dict, q: str) -> dict:
    return {
        k: (None if a[q][k] is None or b[q][k] is None else round(a[q][k] - b[q][k], 2))
        for k in a[q]
    }


def _median(rows: list[dict], q: str) -> dict:
    keys = rows[0][q].keys() if rows else ()
    out = {}
    for k in keys:
        v = [r[q][k] for r in rows if r[q][k] is not None]
        out[k] = (
            None
            if len(v) < 2
            else [round(float(x), 2) for x in np.percentile(v, (25, 50, 75))] + [len(v)]
        )
    return out


def _measure(x: np.ndarray, fs: float, f_nom: float) -> dict:
    from varimu.violin import philharmonia as ph

    f0 = ph.pitch_hz(x, fs, f_nom)
    if not np.isfinite(f0) or abs(1200 * np.log2(f0 / f_nom)) > 50:
        return {}
    return ph.interharmonic(x, fs, f0)


def real() -> dict:
    from violin_articulations import _f0, nearest_ordinary, ordinary_notes

    from varimu.violin import philharmonia as ph

    normal = ordinary_notes()
    res = {}
    for tech in TECHNIQUES:
        rows = []
        for s in ph.samples(tech):
            if s.length == "phrase":
                continue
            ref_s, ref_dyn = nearest_ordinary(normal, s.note, s.dynamic)
            if ref_s is None:
                continue
            a = _measure(*ph.load(s), _f0(s.midi))
            b = _measure(*ph.load(ref_s), _f0(s.midi))
            if not a or not b:
                continue
            rows.append(
                {
                    "note": s.note,
                    "dynamic": s.dynamic,
                    "ref_dynamic": ref_dyn,
                    "noise_db": a["noise_db"],
                    "ref_noise_db": b["noise_db"],
                    "noise_diff_db": _diff(a, b, "noise_db"),
                    "snr_diff_db": _diff(a, b, "snr_db"),
                    "background_db": a["background_db"],
                }
            )
        res[tech] = {
            "pairs": len(rows),
            "background_db": _median([r for r in rows if r["background_db"]], "background_db"),
            "noise_diff_db": _median(rows, "noise_diff_db"),
            "snr_diff_db": _median(rows, "snr_diff_db"),
            "rows": rows,
        }
    # ordinary pp against ff, the same note
    rows = []
    for (note, dyn), s in normal.items():
        if dyn != "pianissimo" or (note, "fortissimo") not in normal:
            continue
        a = _measure(*ph.load(s), _f0(s.midi))
        b = _measure(*ph.load(normal[(note, "fortissimo")]), _f0(s.midi))
        if a and b:
            rows.append(
                {
                    "note": note,
                    "noise_diff_db": _diff(a, b, "noise_db"),
                    "snr_diff_db": _diff(a, b, "snr_db"),
                    "noise_db": a["noise_db"],
                    "ref_noise_db": b["noise_db"],
                }
            )
    res["ordinary pp re ff"] = {
        "pairs": len(rows),
        "noise_diff_db": _median(rows, "noise_diff_db"),
        "snr_diff_db": _median(rows, "snr_diff_db"),
        "rows": rows,
    }
    # the ordinary notes' own floors (mf), for the codec check against Iowa
    rows = []
    for (note, dyn), s in normal.items():
        if dyn == "mezzo-forte":
            a = _measure(*ph.load(s), _f0(s.midi))
            if a:
                rows.append({"note": note, **a})
    res["ordinary mf"] = {
        "n": len(rows),
        "noise_db": _median(rows, "noise_db"),
        "snr_db": _median(rows, "snr_db"),
        "background_db": _median([r for r in rows if r["background_db"]], "background_db"),
    }
    return res


def iowa() -> dict:
    from varimu.violin import reference as vr
    from varimu.woodwind import reference as wr

    res = {}
    for dyn in ("pp", "mf", "ff"):
        kind = vr.string_set(dyn)
        rows = []
        for key in kind.octaves:
            for m, seg in wr.notes(dyn, key, kind).items():
                a = _measure(np.asarray(seg, dtype=float), 44100.0, wr.hz(m))
                if a:
                    rows.append({"key": key, "midi": m, **a})
        res[dyn] = {
            "n": len(rows),
            "noise_db": _median(rows, "noise_db"),
            "snr_db": _median(rows, "snr_db"),
            "background_db": _median([r for r in rows if r["background_db"]], "background_db"),
        }
    return res


KIND_TECHNIQUE = {k: t for kinds in MODEL_DIRS.values() for k, t in kinds}


def model(dirs: dict | None = None) -> dict:
    """The model's notes against its ordinary notes in each directory (``MODEL_DIRS``, or
    ``dirs``: directory -> its kinds)."""
    import soundfile as sf
    from violin_articulations import _f0

    from varimu.violin import philharmonia as ph

    res = {}
    for d, kinds in (MODEL_DIRS if dirs is None else dirs).items():
        files = {}
        for p in (ROOT / d).glob("*.wav"):
            m = _WAV.match(p.name)
            if m:
                files[m.groups()] = p
        for kind, tech in kinds:
            rows = []
            for (k, note, dyn, seed), p in files.items():
                if k != kind or ("normal", note, dyn, seed) not in files:
                    continue
                name = note.replace("s", "#")
                f = _f0(ph._midi(name))
                x, fs = sf.read(p)
                y, _ = sf.read(files[("normal", note, dyn, seed)])
                a, b = _measure(x, fs, f), _measure(y, fs, f)
                if a and b:
                    rows.append(
                        {
                            "note": name,
                            "dynamic": dyn,
                            "noise_db": a["noise_db"],
                            "ref_noise_db": b["noise_db"],
                            "noise_diff_db": _diff(a, b, "noise_db"),
                            "snr_diff_db": _diff(a, b, "snr_db"),
                        }
                    )
            res[tech] = {
                "pairs": len(rows),
                "noise_diff_db": _median(rows, "noise_diff_db"),
                "snr_diff_db": _median(rows, "snr_diff_db"),
                "noise_db": _median(rows, "noise_db"),
                "ref_noise_db": _median(rows, "ref_noise_db"),
                "rows": rows,
            }
    return res


def _show(label: str, d: dict, q: str = "noise_diff_db") -> None:
    print(
        f"{label:40s}",
        " ".join(f"{k}:{'-' if v is None else v[1]:>6}" for k, v in d[q].items()),
        f"(n {d.get('pairs', d.get('n'))})",
    )


def dirs(paths: list[str], out: Path, name: str) -> None:
    """The model's pairs in render directories (``violin_articulations.py notes --out``'s
    ``notes/``), beside the violinist's (``measure.json``'s, when it exists)."""
    found = {}
    for d in paths:
        p = Path(d)
        p = p / "notes" if (p / "notes").is_dir() else p
        rel = p.resolve().relative_to(ROOT)
        kinds = {_WAV.match(f.name).group(1) for f in p.glob("*.wav") if _WAV.match(f.name)}
        found[str(rel)] = tuple((k, KIND_TECHNIQUE[k]) for k in kinds if k in KIND_TECHNIQUE)
    ref = out / "measure.json"
    real = json.loads(ref.read_text(encoding="utf-8"))["real"] if ref.exists() else {}
    res = {}
    for d, kinds in found.items():
        res[d] = model({d: kinds})
        for tech, r in res[d].items():
            _show(f"{Path(d).parent.name} {tech}: ordinary", r, "ref_noise_db")
            _show(f"{Path(d).parent.name} {tech}: technique", r, "noise_db")
            _show(f"{Path(d).parent.name} {tech}: difference", r)
    for tech in {t for r in res.values() for t in r}:
        if tech in real:
            rows = real[tech]["rows"]
            _show(
                f"real {tech}: ordinary",
                {"ref_noise_db": _median(rows, "ref_noise_db")},
                "ref_noise_db",
            )
            _show(f"real {tech}: technique", {"noise_db": _median(rows, "noise_db")}, "noise_db")
            _show(f"real {tech}: difference", real[tech])
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{name}.json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")


def measure(out: Path) -> None:
    res = {"real": real(), "iowa": iowa(), "model": model()}
    out.mkdir(parents=True, exist_ok=True)
    (out / "measure.json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")

    def show(label: str, d: dict, q: str = "noise_diff_db") -> None:
        print(
            f"{label:34s}",
            " ".join(f"{k}:{'-' if v is None else v[1]:>6}" for k, v in d[q].items()),
            f"(n {d.get('pairs', d.get('n'))})",
        )

    print("median per octave (Hz from), dB; differences re the ordinary note")
    for tech in TECHNIQUES:
        show("real " + tech, res["real"][tech])
        if tech in res["model"]:
            show("model " + tech, res["model"][tech])
    show("real ordinary pp re ff", res["real"]["ordinary pp re ff"])
    print("floors re the note's harmonics (noise_db) and re the octave's harmonic (snr_db):")
    show("real (mp3) ordinary mf", res["real"]["ordinary mf"], "noise_db")
    show("real (mp3) ordinary mf", res["real"]["ordinary mf"], "snr_db")
    show("real (mp3) ordinary mf: background", res["real"]["ordinary mf"], "background_db")
    for tech in TECHNIQUES:
        show(f"real {tech}: background", res["real"][tech], "background_db")
    for dyn in ("pp", "mf", "ff"):
        show(f"iowa {dyn}", res["iowa"][dyn], "noise_db")
        show(f"iowa {dyn}", res["iowa"][dyn], "snr_db")
        show(f"iowa {dyn}: background", res["iowa"][dyn], "background_db")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["measure", "dirs"])
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--dirs", nargs="*", default=[])
    ap.add_argument("--name", default="dirs")
    args = ap.parse_args()
    if args.mode == "measure":
        measure(Path(args.out))
    else:
        dirs(args.dirs, Path(args.out), args.name)


if __name__ == "__main__":
    main()
