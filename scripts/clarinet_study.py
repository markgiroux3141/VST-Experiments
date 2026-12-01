"""The Bb clarinet played by its fingers and keys (docs/WOODWIND_PLAN.md, "The clarinet").

1. The survey: every fingering blown at two pressures, its pitch against equal temperament
   (the instrument is a measured Yamaha Y250 with one tuned value, so these are
   predictions), and a chromatic scale tongued note by note to hear each fingering.
2. One note (written C5) reached from different notes: a twelfth slur (only the register
   key moves), one little-finger key, across the break from the throat (ten controls),
   three fingers and a key falling, tongued from silence, and across the break with ideal
   fingers.
3. The break (written A#4 -> B4) in five takes.
4. A phrase that crosses the break (scales, twelfths, a trill across the break, an
   arpeggio, detached throat notes) played by the fingers (two takes), by ideal fingers and
   as crossfaded single-note samples.

Notes are named as written (a Bb clarinet sounds a tone lower). Writes
reports/woodwind/clarinet/ (WAVs at -20 LUFS dry and through the EMT 140 plate,
spectrograms, survey.png, the transitions' pitch and waveform plots, summary.json).

    uv run --extra listen python scripts/clarinet_study.py [--only survey transitions takes phrase]
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from varimu.invented import common  # noqa: E402
from varimu.woodwind import clarinet as cl  # noqa: E402
from varimu.woodwind import study  # noqa: E402


def W(name: str) -> int:  # noqa: N802  (written note -> concert MIDI)
    return cl.midi_of(name) - cl.WRITTEN_SHIFT


def instrument() -> study.Instrument:
    geo = cl.tune()
    return study.Instrument(
        name="clarinet",
        perform=cl.perform,
        simulate=lambda ctl: cl.simulate(geo, ctl),
        hole_b_m=np.asarray(cl.HOLE_B),
        hole_names=[f"hole {r[0]}" for r in cl.HOLES],
        label=lambda m: f"written {cl.name_of(m + cl.WRITTEN_SHIFT)}",
    )


def run_survey(inst: study.Instrument, takes: list[dict]) -> dict:
    plt = study._plt()
    geo = cl.tune(verbose=False)
    soft = cl.survey(geo, 0.4)
    loud = cl.survey(geo, 0.7)
    names = list(soft)
    for n in names:
        print(f"  {n:4s} {soft[n]['cents']!s:>7} c  loud {loud[n]['cents']!s:>7} c", flush=True)
    fig, ax = plt.subplots(figsize=(11, 4))
    x = np.arange(len(names))
    for data, label, dx in ((soft, "velocity 0.4", -0.2), (loud, "velocity 0.7", 0.2)):
        y = [data[n]["cents"] if data[n]["cents"] is not None else np.nan for n in names]
        ax.bar(x + dx, y, 0.4, label=label)
    ax.axhline(0, color="k", lw=0.5)
    for lim in (-20, 20):
        ax.axhline(lim, color="k", lw=0.5, ls=":")
    ax.axvspan(names.index("G4") - 0.5, names.index("A#4") + 0.5, alpha=0.1, color="k")
    ax.text(names.index("G4"), 45, "throat", fontsize=8)
    ax.set_xticks(x, names, rotation=90, fontsize=8)
    ax.set_ylim(-60, 60)
    ax.set_ylabel("cents from equal temperament")
    ax.set_title("The clarinet (designed vents), one tuned value (the mouthpiece): every fingering")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(study.ROOT / inst.name / "survey.png", dpi=100)
    plt.close(fig)
    # every note tongued, 0.45 s each
    ev, t = [], 0.1
    for m in cl.NOTES:
        ev += [cl.Event(t, m, True, 0.4), cl.Event(t + 0.45, m, False)]
        t += 0.6
    y = inst.simulate(inst.perform(ev, t + 0.3))["radiated"]
    takes.append(common.finish(inst.name, "chromatic_tongued", study.to48(y), root=study.ROOT))
    within = [abs(soft[n]["cents"]) for n in names if soft[n]["cents"] is not None]
    return {
        "soft": soft,
        "loud": loud,
        "rms_cents_soft": round(float(np.sqrt(np.mean(np.square(within)))), 1),
        "worst_cents_soft": round(max(within), 1),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parts = ["survey", "transitions", "takes", "phrase"]
    ap.add_argument("--only", nargs="*", choices=parts)
    args = ap.parse_args()
    only = set(args.only or parts)
    t0 = time.perf_counter()
    inst = instrument()
    geo = cl.tune(verbose=False)
    (study.ROOT / inst.name).mkdir(parents=True, exist_ok=True)
    summary: dict = {
        "geometry": {"mp_short_m": geo.mp_short_m, "length_m": geo.length_m},
        "source": cl.SOURCE,
    }
    takes: list[dict] = []
    if "survey" in only:
        print("the survey:", flush=True)
        summary["survey"] = run_survey(inst, takes)
    if "transitions" in only:
        print("into written C5:", flush=True)
        summary["transitions_to_C5"] = study.run_transitions(
            inst,
            W("C5"),
            [
                ("from F3: a twelfth, the register key alone", W("F3"), False),
                ("from B4: one little-finger key", W("B4"), False),
                ("from A4: across the break (10 controls)", W("A4"), False),
                ("from G5: three fingers and a key fall", W("G5"), False),
                ("tongued from silence", None, False),
                ("from A4, ideal fingers", W("A4"), True),
            ],
            takes,
            "transitions_to_C5",
        )
    if "takes" in only:
        print("the break, A#4 -> B4, five takes:", flush=True)
        summary["break_takes"] = study.run_takes(inst, W("A#4"), W("B4"), takes, "break_five_takes")
    if "phrase" in only:
        print("the phrase:", flush=True)
        up = [W(n) for n in ("G4", "A4", "B4", "C5", "D5", "E5", "F5", "G5")]
        arp = [W(n) for n in ("E3", "G3", "C4", "E4", "G4", "C5", "E5", "G5")]
        phrase = (
            study.Phrase()
            .legato(up + up[-2::-1], 0.22)
            .rest(0.25)
            .legato([W("E3"), W("B4"), W("C4"), W("G5"), W("C4")], 0.35)
            .rest(0.25)
            .legato([W("A4"), W("B4")] * 6, 0.08)
            .rest(0.25)
            .legato(arp, 0.18)
            .rest(0.2)
            .detached([W("G4"), W("A4"), W("A#4")], 0.2, 0.1)
            .rest(0.2)
            .legato([W("G5"), W("C4")], 0.4, 0.7)
            .hold_last(1.0)
        )
        summary["phrase"] = study.run_phrase(inst, phrase, takes)
    summary["compute_s"] = round(time.perf_counter() - t0, 1)
    path = study.write_summary(inst, summary, takes, merge=bool(args.only))
    print(f"done in {summary['compute_s']} s -> {path.parent}")


if __name__ == "__main__":
    main()
