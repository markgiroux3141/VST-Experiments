"""Why does the model sound brassier than URMP's trumpeter, and why are its note changes louder?
(docs/TRUMPET_PLAN.md, TP5 "Pieces": the user's listening, 2026-12-03.)

1. **The tone of held notes**: each note of 0.35 s or more, its middle half through
   ``reference.tone`` (harmonics re the strongest, band shares, the centroid in harmonic numbers),
   per concert pitch; the model's pieces, URMP's recordings of the same parts (an AT2020 cardioid
   ~4 ft in front of the player in a treated 9 x 6 ft booth: Li et al. 2018, Fig. 4) and Iowa's
   anechoic trumpet (a KM 84, ~5 ft on axis) at pp / mf / ff on the same pitches: which Iowa
   dynamic each sits nearest (harmonics h1-h10, rms dB).
2. **The transitions**: per note after another (0.25 s or more), from a 5 ms envelope around its
   onset: the dip before it (the lowest level in the 80 ms before the onset's rise, re the note's
   held level), the overshoot (the highest level in the 100 ms after, re held), and the flash (the
   2-8 kHz band's level re the whole, at its highest in the onset's first 60 ms, re the same in
   the held middle). On the model, URMP, and PHENICX-Anechoic's professional players (dry;
   non-commercial data: only aggregates leave this script).

    uv run --no-sync python scripts/trumpet_pieces_tone.py

-> reports/woodwind/trumpet_pieces/tone.json (aggregates only).
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.performance import articulation as art  # noqa: E402
from varimu.performance import rules  # noqa: E402
from varimu.woodwind import reference as ref  # noqa: E402


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pc = _load("pc", "trumpet_pieces.py")
pm = _load("pm", "trumpet_performance_measure.py")
OUT = pc.OUT
HOLD_MIN_S = 0.35
TRANS_MIN_S = 0.25
H = 10  # harmonics compared


def model_notes(piece: str, tag: str = "") -> list[art.NoteIn]:
    """The render's notes as played (the interpretation rebuilt exactly as the script did)."""
    notes, _bar = pc.score_notes(piece)
    res = json.loads((OUT / f"{piece}{tag}.json").read_text(encoding="utf-8"))
    played = rules.interpret(notes, rules.style_for(res["style"]["s_per_quarter"]), res["seed"])
    variant = res.get("variant", {})
    line = pc.line_of(played, pc.tp.LYRICAL, res.get("dynamic", "mf"),
                      variant.get("articulation", "written"))  # fmt: skip
    return [art.NoteIn(n.onset_s + pc.HEAD_S, n.midi, n.dur_s) for n in line]


def held(x, fs, notes) -> dict[int, list[ref.Tone]]:
    by: dict[int, list] = {}
    for n in notes:
        if n.dur_s < HOLD_MIN_S:
            continue
        a, b = int((n.onset_s + 0.25 * n.dur_s) * fs), int((n.onset_s + 0.75 * n.dur_s) * fs)
        m = int(round(n.midi))
        by.setdefault(m, []).append(ref.tone(x[a:b], fs, 440.0 * 2 ** ((m - 69) / 12)))
    return by


def iowa() -> dict[str, dict[int, ref.Tone]]:
    out = {}
    for dyn in ("pp", "mf", "ff"):
        out[dyn] = {}
        for octave in ref.TRUMPET.octaves:
            try:
                cut = ref.notes(dyn, octave, ref.TRUMPET)
            except FileNotFoundError:
                continue
            for m, y in cut.items():
                out[dyn][m] = ref.tone(y, 44100, 440.0 * 2 ** ((m - 69) / 12))
    return out


def tone_row(by: dict[int, list[ref.Tone]], pitches) -> dict:
    ts = [t for m in pitches for t in by[m]]
    return {
        "notes": len(ts),
        "centroid_h": round(float(np.median([t.centroid_h for t in ts])), 2),
        "bands_db": [round(float(v), 1) for v in np.median([t.bands_db for t in ts], axis=0)],
        "harmonics_db": [
            round(float(v), 1) for v in np.median([t.harmonics_db[:H] for t in ts], axis=0)
        ],  # fmt: skip
    }


def nearest_dynamic(by, iw, pitches) -> dict:
    """Per Iowa dynamic, the rms harmonic distance (h1-h10, dB) over the pitches, each pitch's
    median note."""
    out = {}
    for dyn, d in iw.items():
        errs = []
        for m in pitches:
            if m in d:
                mine = np.median([t.harmonics_db[:H] for t in by[m]], axis=0)
                errs.append(np.sqrt(np.mean((mine - d[m].harmonics_db[:H]) ** 2)))
        out[dyn] = round(float(np.mean(errs)), 1) if errs else None
    return out


def transitions(x, fs, notes) -> dict:
    hop = int(0.005 * fs)
    sos = signal.butter(4, (2000, 8000), "bandpass", fs=fs, output="sos")
    bright = signal.sosfilt(sos, x)

    def env(y):
        e = np.sqrt(np.convolve(y * y, np.ones(hop) / hop, "same"))[::hop]
        return 20 * np.log10(np.maximum(e, 1e-9))

    tot, hi = env(x), env(bright)
    rel = hi - tot
    dips, overs, flashes = [], [], []
    for k in range(1, len(notes)):
        n = notes[k]
        if n.dur_s < TRANS_MIN_S or n.onset_s - (notes[k - 1].onset_s + notes[k - 1].dur_s) > 0.15:
            continue  # only notes joined to the one before (not after a rest)
        i = int(n.onset_s / 0.005)
        mid = slice(i + int(0.25 * n.dur_s / 0.005), i + int(0.75 * n.dur_s / 0.005))
        if mid.stop >= tot.size:
            continue
        held_l, held_r = np.median(tot[mid]), np.median(rel[mid])
        lo = max(i - 16, 0)
        a = lo + int(np.argmin(tot[lo : i + 8]))  # the dip, within -80 / +40 ms of the onset
        dips.append(tot[a] - held_l)
        overs.append(np.max(tot[a : a + 20]) - held_l)
        flashes.append(np.max(rel[a + 1 : a + 12]) - held_r)

    def q(v):
        v = np.asarray(v)
        pct = [round(float(np.percentile(v, p)), 1) for p in (25, 50, 75)]
        return {"median": pct[1], "q25": pct[0], "q75": pct[2], "n": int(v.size)}

    return {"dip_db": q(dips), "overshoot_db": q(overs), "flash_db": q(flashes)}


def main() -> None:
    import argparse

    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--tag", default="", help="a variant's tag (trumpet_pieces.py: _soft, ...)")
    ap.add_argument("--no-phenicx", action="store_true")
    a = ap.parse_args()
    iw = iowa()
    res: dict = {"pieces": {}}
    for piece in pc.PIECES:
        y, fs = sf.read(OUT / f"{piece}{a.tag}.wav")
        xr, fr, ann = pc.urmp_audio(piece)
        mn = model_notes(piece, a.tag)
        bm, bu = held(y, fs, mn), held(xr, fr, ann)
        pitches = sorted(set(bm) & set(bu) & set(iw["mf"]) & set(iw["pp"]) & set(iw["ff"]))
        row = {"pitches": pitches}
        for name, by in (("model", bm), ("urmp", bu)):
            row[name] = tone_row(by, pitches) | {
                "iowa_distance_db": nearest_dynamic(by, iw, pitches)
            }
        for dyn in ("pp", "mf", "ff"):
            row[f"iowa_{dyn}"] = tone_row({m: [iw[dyn][m]] for m in pitches}, pitches)
        row["transitions"] = {"model": transitions(y, fs, mn), "urmp": transitions(xr, fr, ann)}
        res["pieces"][piece] = row
        print(piece, "pitches", pitches)
        for k in ("model", "urmp", "iowa_pp", "iowa_mf", "iowa_ff"):
            r = row[k]
            print(f"  {k:8s} centroid {r['centroid_h']:5.2f} h  bands {r['bands_db']}  "
                  f"h1-h10 {r['harmonics_db']}  {r.get('iowa_distance_db', '')}")  # fmt: skip
        for k, v in row["transitions"].items():
            print(f"  transitions {k:6s}", {m: v[m]["median"] for m in v}, "n", v["dip_db"]["n"])
    # PHENICX's dry professionals: the transitions only (orchestral parts, not these pieces)
    ph = []
    for wav in [] if a.no_phenicx else sorted((pm.PHENICX / "audio").glob("*/trumpet*.wav")):
        x, fs = sf.read(wav)
        notes = pm.phenicx_notes(
            pm.PHENICX / "annotations" / wav.parent.name / "trumpet.txt", x, fs
        )
        ph.append(transitions(x, fs, notes))
    res["phenicx_transitions_median_of_parts"] = {
        m: round(float(np.median([p[m]["median"] for p in ph])), 1)
        for m in ("dip_db", "overshoot_db", "flash_db")
    } if ph else None  # fmt: skip
    print("  transitions phenicx (median of 9 parts)", res["phenicx_transitions_median_of_parts"])
    (OUT / f"tone{a.tag}.json").write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
