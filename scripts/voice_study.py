"""The voice's experiments (docs/VOICE_PLAN.md) -> reports/voice/<part>/.

    uv run python scripts/voice_study.py hvd [--voices male female] [--workers 4]
    uv run python scripts/voice_study.py words [--voices ...]
    uv run python scripts/voice_study.py phrases [--voices ...]

hvd: Hillenbrand et al.'s twelve h-V-d words, said by each voice with the talkers' mean vowel
durations, the vowels' formants (LPC at 50 % of the vowel, the same measurement as on the
recordings) against the 45 men's / 48 women's, and the spectrum measures; one real talker's
words beside the model's for listening. words / phrases: what the model can say.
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
from varimu.voice import reference as R  # noqa: E402
from varimu.voice import speech  # noqa: E402

OUT = common.REPO / "reports" / "voice"

WORDS = {
    "hello": "h ə l ˈoʊ",
    "mama": "m ˈɑ m ə",
    "no": "n ˈoʊ",
    "yes": "j ˈɛ s",
    "see": "s ˈi",
    "shoe": "ʃ ˈu",
    "buy": "b ˈaɪ",
    "pie": "p ˈaɪ",
    "tea": "t ˈi",
    "key": "k ˈi",
    "day": "d ˈeɪ",
    "go": "g ˈoʊ",
    "zoo": "z ˈu",
    "five": "f ˈaɪ v",
    "nine": "n ˈaɪ n",
    "water": "w ˈɔ t ɚ",
    "morning": "m ˈɔ r n ɪ ŋ",
    "thanks": "θ ˈæ ŋ k s",
}
PHRASES = {
    "we_were_away": "w i w ɝ ə w ˈeɪ",
    "hello_how_are_you": "h ə l ˈoʊ h ˈaʊ ɑ r j ˈu",
    "my_name_is_voice": "m aɪ n ˈeɪ m ɪ z v ˈɔɪ s",
    "a_year_ago": "ə j ˈɪ r ə g ˈoʊ",
    "see_you_soon": "s ˈi j u s ˈu n",
}


def _low_priority() -> None:
    try:
        import ctypes

        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    except Exception:
        pass


def _render(job: tuple) -> tuple[str, str, np.ndarray, dict]:
    _low_priority()
    voice, key, text = job[:3]
    resonate = len(job) > 3 and job[3]
    sp = speech.SPEAKERS[voice]
    r = speech.say(sp, text)
    pl = r["plan"]
    meta = {"intervals": pl.intervals}
    if resonate:  # the airway's own resonances at the vowel's middle (Story's comparison)
        from varimu.voice import sim, tract

        _, a, b = pl.intervals[1]
        k = int(round(0.5 * (a + b) * sim.CONTROL_HZ))
        cs = tuple((c, float(act[k])) for c, act in pl.acts if act[k] > 1e-4)
        area = tract.area_cm2(sp.voice.tract, pl.q1[k], pl.q2[k], cs)
        f, h = sim.response(sp.voice, area, seconds=0.6)
        meta["resonances"] = sim.resonances(f, h)
    return voice, key, r["audio48"], meta


def hvd(voices: list[str], workers: int) -> None:
    out = OUT / "hvd"
    jobs = []
    for v in voices:
        ref = R.table(v)
        for code, (_word, ph) in R.WORDS.items():
            dur = ref[code]["dur_ms"] / 1000
            jobs.append((v, code, f"h:0.08 {ph}:{dur:.3f} d:0.06", True))
    results = _run(jobs, workers)
    summary = {}
    for v in voices:
        ref = R.table(v)
        rows = {}
        audio = []
        for code, (word, _) in R.WORDS.items():
            x, meta = results[(v, code)]
            _, a, b = meta["intervals"][1]
            tm = a + 0.5 * (b - a)
            f = R.formants(x, common.FS, tm, v)
            s = R.spectrum_measures(
                x, common.FS, tm, speech.SPEAKERS[v].f0_hz, max(f[0], 1.0), max(f[2], 1.0)
            )
            rows[code] = {
                "word": word,
                "model": [round(z) for z in meta["resonances"]],
                "model_lpc": [round(z) for z in f],
                "real": [round(ref[code][f"F{k + 1}"]) for k in range(3)],
                "real_sd": [round(ref[code][f"F{k + 1}_sd"]) for k in range(3)],
                "h1_h2": round(s.h1_h2, 1),
                "h1_a1": round(s.h1_a1, 1),
                "h1_a3": round(s.h1_a3, 1),
            }
            audio.append(x)
            audio.append(np.zeros(int(0.25 * common.FS)))
            common.finish("hvd", f"{v}_{word.replace(chr(39), '')}", x, root=OUT)
        common.finish("hvd", f"{v}_all", np.concatenate(audio), root=OUT)
        # One real talker's twelve words, for listening beside the model.
        real = []
        talker = "m02" if v == "male" else "w02"
        for code in R.WORDS:
            y, fs = R.load(talker + code)
            from scipy import signal

            real.append(signal.resample_poly(y, common.FS, fs))
            real.append(np.zeros(int(0.25 * common.FS)))
        common.finish("hvd", f"real_{talker}_all", np.concatenate(real), root=OUT)
        errs = np.array(
            [[r["model"][k] / r["real"][k] - 1 for k in range(3)] for r in rows.values()]
        )
        summary[v] = {
            "rows": rows,
            "rms_err_pct": [
                round(100 * float(np.sqrt(np.mean(errs[:, k] ** 2))), 1) for k in range(3)
            ],
            "within_1sd": [
                int(
                    sum(abs(r["model"][k] - r["real"][k]) <= r["real_sd"][k] for r in rows.values())
                )
                for k in range(3)
            ],
        }
    (out / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False))
    _vowel_space(summary, out)
    for v, s in summary.items():
        print(
            v,
            "rms formant error % (F1, F2, F3):",
            s["rms_err_pct"],
            " within 1 sd of the talkers:",
            s["within_1sd"],
            "of 12",
        )
        for r in s["rows"].values():
            print(
                f"  {r['word']:6s} model {r['model']} (LPC {r['model_lpc']})"
                f" real {r['real']} (sd {r['real_sd']})"
            )


def _vowel_space(summary: dict, out: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, len(summary), figsize=(6 * len(summary), 5.5), squeeze=False)
    for ax, (v, s) in zip(axes[0], summary.items(), strict=True):
        for r in s["rows"].values():
            ax.errorbar(
                r["real"][1],
                r["real"][0],
                xerr=r["real_sd"][1],
                yerr=r["real_sd"][0],
                fmt="o",
                color="0.6",
                ms=4,
            )
            ax.plot(r["model"][1], r["model"][0], "o", color="C3")
            ax.plot(
                [r["real"][1], r["model"][1]],
                [r["real"][0], r["model"][0]],
                "-",
                color="C3",
                lw=0.6,
            )
            ax.annotate(r["word"], (r["real"][1], r["real"][0]), fontsize=8, color="0.3")
        ax.invert_xaxis()
        ax.invert_yaxis()
        ax.set_xlabel("F2 (Hz)")
        ax.set_ylabel("F1 (Hz)")
        ax.set_title(f"{v}: model resonances (red) vs Hillenbrand 1995 talkers (grey, mean +- sd)")
    fig.tight_layout()
    fig.savefig(out / "vowel_space.png", dpi=100)
    plt.close(fig)


def _run(jobs, workers):
    results = {}
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for voice, key, x, meta in ex.map(_render, jobs):
            results[(voice, key)] = (x, meta)
    return results


def say_set(part: str, items: dict, voices: list[str], workers: int) -> None:
    jobs = [(v, k, t) for v in voices for k, t in items.items()]
    results = _run(jobs, workers)
    for v in voices:
        audio = []
        for k in items:
            x, _ = results[(v, k)]
            common.finish(part, f"{v}_{k}", x, root=OUT)
            audio += [x, np.zeros(int(0.3 * common.FS))]
        common.finish(part, f"{v}_all", np.concatenate(audio), root=OUT)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("part", choices=["hvd", "words", "phrases"])
    ap.add_argument("--voices", nargs="+", default=["male", "female"])
    ap.add_argument("--workers", type=int, default=min(4, os.cpu_count() or 1))
    a = ap.parse_args()
    for v in a.voices:  # the F0 tables once, before the pool
        speech.f0_table(speech.SPEAKERS[v])
    if a.part == "hvd":
        hvd(a.voices, a.workers)
    elif a.part == "words":
        say_set("words", WORDS, a.voices, a.workers)
    else:
        say_set("phrases", PHRASES, a.voices, a.workers)


if __name__ == "__main__":
    main()
