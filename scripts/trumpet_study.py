"""The Bb trumpet played by its valves (docs/WOODWIND_PLAN.md, "The trumpet").

1. The survey: every note blown soft and loud, its pitch against equal temperament (the
   bore is fixed, the loops tuned on the impedance, one slide tuned on the open notes'
   mean: these are predictions), the lips' slots, and a chromatic scale tongued.
2. One note (written G4, open, the 3rd partial) reached from different notes: one piston
   (F#4), two pistons (E4, D4), a lip slur up (C4) and down (C5), pistons and lips
   together (A4), tongued from silence, and with ideal fingers and lips from E4 and C4.
3. Crossing pistons (written F4 -> F#4: valve 1 up, valve 2 down) in five takes: halfway
   both are half down, or one is up before the other is down.
4. A phrase (a tongued fanfare, lip slurs on the open horn, a legato chromatic scale, a
   lip trill, a valve trill, leaps) played by the valves (two takes), by ideal valves and
   lips, and as crossfaded single-note samples.

Notes are named as written (a Bb trumpet sounds a tone lower). Writes
reports/woodwind/trumpet/ (WAVs at -20 LUFS dry and through the EMT 140 plate,
spectrograms, survey.png, slots.png, the transitions' pitch and waveform plots,
summary.json).

    uv run --extra listen python scripts/trumpet_study.py [--only survey transitions takes phrase]
        [--set LIP_Q=15 --name trumpet_q15]   (a preview: brass.py constants, no refit)
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from varimu.invented import common  # noqa: E402
from varimu.woodwind import brass, study  # noqa: E402
from varimu.woodwind import trumpet as tr  # noqa: E402


def W(name: str) -> int:  # noqa: N802  (written note -> concert MIDI)
    return tr.midi_of(name) - tr.WRITTEN_SHIFT


def instrument(geo: tr.Geometry, name: str = "trumpet") -> study.Instrument:
    return study.Instrument(
        name=name,
        perform=lambda ev, s, **kw: tr.perform(geo, ev, s, **kw),
        simulate=lambda ctl: tr.simulate(geo, ctl),
        hole_b_m=np.full(tr.N_VALVES, 1 / np.sqrt(np.pi)),
        hole_names=[f"valve {k + 1}" for k in range(tr.N_VALVES)],
        label=lambda m: f"written {tr.name_of(m + tr.WRITTEN_SHIFT)}",
        openings=lambda ctl: ctl.valves,
    )


def run_survey(inst: study.Instrument, geo: tr.Geometry, takes: list[dict]) -> dict:
    plt = study._plt()
    soft = tr.survey(geo, 0.25)
    loud = tr.survey(geo, 0.75)
    names = list(soft)
    for n in names:
        v = "+".join(map(str, soft[n]["valves"])) or "0"
        print(
            f"  {n:4s} {v:5s} p{soft[n]['partial']} {soft[n]['cents']!s:>7} c"
            f"  loud {loud[n]['cents']!s:>7} c",
            flush=True,
        )
    fig, ax = plt.subplots(figsize=(11, 4))
    x = np.arange(len(names))
    for data, label, dx in ((soft, "velocity 0.25", -0.2), (loud, "velocity 0.75", 0.2)):
        y = [data[n]["cents"] if data[n]["cents"] is not None else np.nan for n in names]
        ax.bar(x + dx, y, 0.4, label=label)
    ax.axhline(0, color="k", lw=0.5)
    for lim in (-20, 20):
        ax.axhline(lim, color="k", lw=0.5, ls=":")
    labels = [f"{n} {'+'.join(map(str, soft[n]['valves'])) or '0'}" for n in names]
    ax.set_xticks(x, labels, rotation=90, fontsize=7)
    ax.set_ylim(-80, 80)
    ax.set_ylabel("cents from equal temperament")
    ax.set_title("The trumpet as measured: every note blown (written, valves)")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(study.ROOT / inst.name / "survey.png", dpi=100)
    plt.close(fig)
    plot_slots(inst)
    ev, t = [], 0.1
    for m in tr.NOTES:
        ev += [brass.Event(t, m, True, 0.4), brass.Event(t + 0.45, m, False)]
        t += 0.6
    y = inst.simulate(inst.perform(ev, t + 0.3))["radiated"]
    takes.append(common.finish(inst.name, "chromatic_tongued", study.to48(y), root=study.ROOT))
    played = [abs(soft[n]["cents"]) for n in names if soft[n]["cents"] is not None]
    combos = {n: soft[n]["cents"] for n in names if len(soft[n]["valves"]) >= 2}
    return {
        "soft": soft,
        "loud": loud,
        "speaks_soft": f"{len(played)} of {len(names)}",
        "rms_cents_soft": round(float(np.sqrt(np.mean(np.square(played)))), 1),
        "worst_cents_soft": round(max(played), 1),
        "combinations_soft": combos,
    }


def plot_slots(inst: study.Instrument) -> None:
    """Each note's slot: where over the lips' ratio its own partial speaks, and at what
    pitch (colour: cents from the note), with the chosen centre."""
    plt = study._plt()
    tab = tr.slot_table()
    ratios = np.asarray(tab["ratios"])
    notes = sorted(int(k) for k in tab["played_hz"])
    grid = np.full((len(notes), ratios.size), np.nan)
    for i, m in enumerate(notes):
        for j, f in enumerate(tab["played_hz"][str(m)]):
            if f is not None:
                grid[i, j] = 1200 * np.log2(f / brass.hz(m))
    fig, ax = plt.subplots(figsize=(8, 8))
    im = ax.imshow(
        grid, aspect="auto", origin="lower", cmap="coolwarm", vmin=-100, vmax=100,
        extent=(ratios[0] - 0.01, ratios[-1] + 0.01, -0.5, len(notes) - 0.5),
    )  # fmt: skip
    for i, m in enumerate(notes):
        c = tab["centre"].get(str(m))
        if c is not None:
            ax.plot([c], [i], "k|", ms=8)
    ax.set_yticks(range(len(notes)), [tr.name_of(m + tr.WRITTEN_SHIFT) for m in notes], fontsize=7)
    ax.set_xlabel("the lips' resonance / the note's frequency")
    ax.set_title("Slots: where each note speaks (colour: cents), | the player's target")
    fig.colorbar(im, ax=ax, label="cents from the note")
    fig.tight_layout()
    fig.savefig(study.ROOT / inst.name / "slots.png", dpi=100)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parts = ["survey", "transitions", "takes", "phrase"]
    ap.add_argument("--only", nargs="*", choices=parts)
    ap.add_argument("--set", nargs="*", default=[], help="brass.py constants (a preview)")
    ap.add_argument("--name", default="trumpet", help="the report folder under woodwind/")
    args = ap.parse_args()
    only = set(args.only or parts)
    t0 = time.perf_counter()
    geo = tr.instrument(verbose=True)  # fitted with the defaults; --set doesn't refit
    for kv in args.set:
        k, v = kv.split("=")
        setattr(brass, k, type(getattr(brass, k))(float(v)))
    inst = instrument(geo, args.name)
    (study.ROOT / inst.name).mkdir(parents=True, exist_ok=True)
    summary: dict = {
        "geometry": {
            "loops_m": [round(x, 4) for x in geo.loops_m],
            "slide_m": round(geo.slide_m, 4),
            "lip_mu": round(geo.lip_mu, 3),
            "length_m": round(geo.horn().main.length_m, 4),
        },
        "source": tr.SOURCE,
        "set": args.set,
    }
    takes: list[dict] = []
    if "survey" in only:
        print("the survey:", flush=True)
        summary["survey"] = run_survey(inst, geo, takes)
    if "transitions" in only:
        print("into written G4:", flush=True)
        summary["transitions_to_G4"] = study.run_transitions(
            inst,
            W("G4"),
            [
                ("from F#4: one piston up (2)", W("F#4"), False),
                ("from E4: two pistons up (1+2)", W("E4"), False),
                ("from D4: two pistons up (1+3)", W("D4"), False),
                ("from C4: a lip slur up", W("C4"), False),
                ("from C5: a lip slur down", W("C5"), False),
                ("from A4: pistons and lips (1+2, partial 4)", W("A4"), False),
                ("tongued from silence", None, False),
                ("from E4, ideal valves", W("E4"), True),
                ("from C4, ideal lips", W("C4"), True),
            ],
            takes,
            "transitions_to_G4",
        )
    if "takes" in only:
        print("crossing pistons, F4 -> F#4, five takes:", flush=True)
        summary["crossing_takes"] = study.run_takes(
            inst, W("F4"), W("F#4"), takes, "crossing_five_takes"
        )
    if "phrase" in only:
        print("the phrase:", flush=True)
        fanfare = [W(n) for n in ("C4", "E4", "G4", "C5", "G4", "C5")]
        slurs = [W(n) for n in ("C4", "G4", "C5", "E5", "G5", "E5", "C5", "G4", "C4")]
        scale = [W(n) for n in ("C4", "C#4", "D4", "D#4", "E4", "F4", "F#4", "G4",
                                "G#4", "A4", "A#4", "B4", "C5")]  # fmt: skip
        phrase = (
            study.Phrase()
            .detached(fanfare, 0.16, 0.06)
            .rest(0.2)
            .legato(slurs, 0.2)
            .rest(0.25)
            .legato(scale + scale[-2::-1], 0.12)
            .rest(0.25)
            .legato([W("C5"), W("E5")] * 5, 0.08)  # a lip trill (open horn)
            .rest(0.2)
            .legato([W("E5"), W("F5")] * 5, 0.08)  # a valve trill (valve 1)
            .rest(0.2)
            .legato([W("C4"), W("C5"), W("F#3"), W("G5")], 0.35)
            .hold_last(1.0)
        )
        summary["phrase"] = study.run_phrase(inst, phrase, takes)
    summary["compute_s"] = round(time.perf_counter() - t0, 1)
    path = study.write_summary(inst, summary, takes, merge=bool(args.only))
    print(f"done in {summary['compute_s']} s -> {path.parent}")


if __name__ == "__main__":
    main()
