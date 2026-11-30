"""A sung "ah" phrase in every way of going between notes (docs/VOICE_PLAN.md, "Singing")
-> reports/voice/singing/.

    uv run python scripts/voice_sing.py [--voices male female] [--techniques ...] [--workers 4]

One original phrase (a rising arpeggio to the octave and a stepwise descent, 84 bpm), sung on
/ɑ/ by each voice with each technique (varimu/voice/singing.py). For each: the audio, and the
intended F0 against the F0 the folds actually made (the physics follows the singer's intent
only as well as tension and pressure let it); the summary has the intonation on the notes'
middles.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from varimu.invented import common  # noqa: E402
from varimu.voice import singing, speech  # noqa: E402

OUT = common.REPO / "reports" / "voice"
# (semitones above the root, beats)
PHRASE = [(0, 1), (2, 0.5), (4, 0.5), (7, 1), (12, 1.5), (11, 0.5), (9, 1), (7, 1), (5, 0.5),
          (4, 0.5), (2, 1), (0, 2)]  # fmt: skip
ROOT = {"male": 48, "female": 60}  # C3 / C4
BPM = 84.0


def notes_for(voice: str) -> list[singing.Note]:
    return [singing.Note(ROOT[voice] + s, b) for s, b in PHRASE]


def _render(job):
    voice, tech = job
    tuning = not tech.endswith("_untuned")
    tech = tech.removesuffix("_untuned")
    try:
        import ctypes

        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    except Exception:
        pass
    singer = singing.Singer(speech.SPEAKERS[voice])
    r = singing.sing(singer, notes_for(voice), BPM, tech, tuning=tuning)
    tech = tech if tuning else tech + "_untuned"
    perf = r["perf"]
    real = singing.realized_cents(r["glottal_flow"], r["fs"], perf.t)
    return voice, tech, r["audio48"], perf, real


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--voices", nargs="+", default=["male", "female"])
    ap.add_argument(  # NAME_untuned: without formant tuning
        "--techniques", nargs="+", default=[*singing.TECHNIQUES, "legato_untuned"]
    )
    ap.add_argument("--workers", type=int, default=min(4, os.cpu_count() or 1))
    a = ap.parse_args()
    for v in a.voices:
        singing.f0_grid(speech.SPEAKERS[v], workers=a.workers)
    jobs = [(v, t) for v in a.voices for t in a.techniques]
    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        results = list(ex.map(_render, jobs))
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    summary = {}
    for v in a.voices:
        rows = [r for r in results if r[0] == v]
        fig, axes = plt.subplots(len(rows), 1, figsize=(11, 2.2 * len(rows)), sharex=True)
        axes = np.atleast_1d(axes)
        reel = []
        for ax, (_, tech, x, perf, real) in zip(axes, rows, strict=True):
            common.finish("singing", f"{v}_{tech}", x, root=OUT)
            reel += [x, np.zeros(int(0.6 * common.FS))]
            # Intonation: the realized F0 against the score on each note's middle half.
            errs, rough = [], []
            for k, (on, en) in enumerate(zip(perf.onsets_s, perf.ends_s, strict=True)):
                dur = en - on
                sel = (perf.t > on + 0.25 * dur) & (perf.t < on + 0.75 * dur)
                if tech == "staccato":
                    sel = (perf.t > on + 0.1 * dur) & (perf.t < on + 0.35 * dur)
                ok = sel & np.isfinite(real)
                if ok.sum() > 5:
                    score = 100 * (ROOT[v] + PHRASE[k][0])
                    errs.append(float(np.mean(real[ok]) - score))
                    rough.append(float(np.std(real[ok] - perf.cents[ok])))
            summary[f"{v}_{tech}"] = {
                "note_offsets_cents": [round(e, 1) for e in errs],
                "rms_offset_cents": round(float(np.sqrt(np.mean(np.square(errs)))), 1),
                "intent_tracking_rms_cents": round(float(np.mean(rough)), 1),
                "notes_voiced": f"{len(errs)} of {len(PHRASE)}",
            }
            ax.plot(perf.t, perf.cents / 100, color="0.6", lw=1, label="intended")
            ax.plot(perf.t, real / 100, color="C3", lw=0.9, label="the folds")
            for k, on in enumerate(perf.onsets_s):
                ax.hlines(ROOT[v] + PHRASE[k][0], on, perf.ends_s[k], color="k", lw=0.5)
            ax.set_ylabel("MIDI")
            ax.set_title(
                f"{v} {tech}: offsets rms {summary[f'{v}_{tech}']['rms_offset_cents']} c",
                fontsize=9,
            )
        axes[0].legend(fontsize=8, loc="upper right")
        axes[-1].set_xlabel("s")
        fig.tight_layout()
        out = OUT / "singing"
        fig.savefig(out / f"{v}_pitch.png", dpi=90)
        plt.close(fig)
        common.finish("singing", f"{v}_all_techniques", np.concatenate(reel), root=OUT)
    (OUT / "singing" / "summary.json").write_text(json.dumps(summary, indent=1))
    for k, s in summary.items():
        print(
            f"{k:22s} intonation rms {s['rms_offset_cents']:5.1f} c,"
            f" intent tracking {s['intent_tracking_rms_cents']:4.1f} c, voiced {s['notes_voiced']}"
        )


if __name__ == "__main__":
    main()
