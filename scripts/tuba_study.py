"""The Bb tuba played by its valves (docs/WOODWIND_PLAN.md, "The tuba").

1. The bore: the open horn's input impedance against the BE994's measured one (the fit), the
   profile, and every note's own resonance on the impedance (the passive horn) next to where
   the lips play it (the diagnosis per note).
2. The survey: every note blown soft and loud, its pitch against equal temperament (the bore
   fitted to a measured impedance, the loops tuned on the impedance, one slide tuned on the
   open notes' mean: these are predictions) and its periodicity, the lips' slots, a chromatic
   scale tongued, and the pedal Bb0 (outside the chart: does the open horn's lowest note speak?).
3. One note (Bb2, open, the 4th partial) reached from different notes: one valve (A2), two
   valves (G2, F#2), a lip slur up (F2) and down (D3), valves and lips together (C3, C2),
   tongued from silence, and with ideal valves and lips from G2 and F2.
4. Crossing valves (E2 -> Eb2: valve 2 up, valve 1 down) in five takes.
5. A phrase (an oom-pah bass line, lip slurs on the open horn, a legato chromatic scale, a lip
   trill, a valve trill, leaps to the low register) played by the valves (two takes), by ideal
   valves and lips, and as crossfaded single-note samples.

Writes reports/woodwind/tuba/ (WAVs at -20 LUFS dry and through the EMT 140 plate,
spectrograms, bore.png, survey.png, slots.png, the transitions' pitch and waveform plots,
summary.json).

    uv run --extra listen python scripts/tuba_study.py [--only bore survey transitions takes phrase]
"""

from __future__ import annotations

import argparse
import math
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from varimu.invented import common  # noqa: E402
from varimu.woodwind import brass, impedance, study  # noqa: E402
from varimu.woodwind import tuba as tu  # noqa: E402

N = tu.midi_of


def instrument(geo: tu.Geometry, name: str = "tuba") -> study.Instrument:
    return study.Instrument(
        name=name,
        perform=lambda ev, s, **kw: tu.perform(geo, ev, s, **kw),
        simulate=lambda ctl: tu.simulate(geo, ctl),
        hole_b_m=np.full(tu.N_VALVES, 1 / np.sqrt(np.pi)),
        hole_names=[f"valve {k + 1}" for k in range(tu.N_VALVES)],
        label=tu.name_of,
        openings=lambda ctl: ctl.valves,
        yin_frame_s=0.03,
        plot_ms=400.0,
        wave_ms=(30.0, 90.0),
    )


def run_bore(inst: study.Instrument, geo: tu.Geometry) -> dict:
    plt = study._plt()
    import json

    fit = json.loads(tu._cache("bore").read_text())
    meas = np.loadtxt(tu.MEASURED_Z, delimiter=",", skiprows=1)
    f = np.arange(20.0, 500.0, 0.5)
    z = impedance.input_impedance(brass.Horn(tu.main_profile(geo.branch)), np.zeros(0), f)
    passive = tu.passive_cents(geo)
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 7))
    ax1.semilogy(meas[:, 0], meas[:, 1], label="BE994, measured (Mattéoli et al. 2022)")
    ax1.semilogy(f, np.abs(z), "--", label="the model's open horn (on its grid)")
    for r in tu.measured_resonances():
        ax1.axvline(r, color="k", lw=0.3)
    ax1.set_xlabel("Hz")
    ax1.set_ylabel("|Z| (Pa s / m^3)")
    rms = fit["rms_cents"]
    ax1.set_title(f"Input impedance, valves up: fitted, {rms:.1f} c rms on its 12 peaks")
    ax1.legend(fontsize=8)
    prof = tu.main_profile(geo.branch)
    x = np.linspace(0, prof.length_m, 2000)
    ax2.plot(x, 2000 * prof.radius(x))
    ax2.set_yscale("log")
    ax2.set_xlabel("m from the cup's rim (valves up)")
    ax2.set_ylabel("diameter (mm)")
    ax2.set_title("The bore: published ends, the expanding branch fitted (knots: dots)")
    x0 = geo.branch.valve_section_at_m + geo.branch.valve_section_m
    ax2.plot(
        [x0 + y * geo.branch.length_m for y in tu.KNOT_Y],
        [2000 * r for r in geo.branch.knots_r_m],
        "o",
    )
    fig.tight_layout()
    fig.savefig(study.ROOT / inst.name / "bore.png", dpi=100)
    plt.close(fig)
    return {
        "fit": fit,
        "passive_cents": passive,
        "loops_m": [round(v, 4) for v in geo.loops_m],
    }


def run_survey(inst: study.Instrument, geo: tu.Geometry, takes: list[dict]) -> dict:
    plt = study._plt()
    soft = tu.survey(geo, 0.25)
    loud = tu.survey(geo, 0.75)
    passive = tu.passive_cents(geo)
    names = list(soft)
    for n in names:
        v = "+".join(map(str, soft[n]["valves"])) or "0"
        print(
            f"  {n:4s} {v:6s} p{soft[n]['partial']:<2d} passive {passive[n]!s:>6} c  "
            f"soft {soft[n]['cents']!s:>7} c  loud {loud[n]['cents']!s:>7} c",
            flush=True,
        )
    fig, ax = plt.subplots(figsize=(12, 4))
    x = np.arange(len(names))
    for data, label, dx in ((soft, "velocity 0.25", -0.27), (loud, "velocity 0.75", 0.0)):
        y = [data[n]["cents"] if data[n]["cents"] is not None else np.nan for n in names]
        ax.bar(x + dx, y, 0.27, label=label)
    pas = [np.nan if passive[n] is None else passive[n] for n in names]
    ax.bar(x + 0.27, pas, 0.27, label="passive (impedance)", color="0.6")
    ax.axhline(0, color="k", lw=0.5)
    for lim in (-20, 20):
        ax.axhline(lim, color="k", lw=0.5, ls=":")
    labels = [f"{n} {'+'.join(map(str, soft[n]['valves'])) or '0'}" for n in names]
    ax.set_xticks(x, labels, rotation=90, fontsize=7)
    ax.set_ylim(-100, 100)
    ax.set_ylabel("cents from equal temperament")
    ax.set_title("The tuba: every note blown, and its own resonance (valves)")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(study.ROOT / inst.name / "survey.png", dpi=100)
    plt.close(fig)
    plot_slots(inst)
    ev, t = [], 0.1
    for m in tu.NOTES:
        ev += [brass.Event(t, m, True, 0.4), brass.Event(t + 0.55, m, False)]
        t += 0.75
    y = inst.simulate(inst.perform(ev, t + 0.4))["radiated"]
    takes.append(common.finish(inst.name, "chromatic_tongued", study.to48(y), root=study.ROOT))
    played = [abs(soft[n]["cents"]) for n in names if soft[n]["cents"] is not None]
    loud_played = [abs(loud[n]["cents"]) for n in names if loud[n]["cents"] is not None]
    return {
        "soft": soft,
        "loud": loud,
        "passive_cents": passive,
        "speaks_soft": f"{len(played)} of {len(names)}",
        "speaks_loud": f"{len(loud_played)} of {len(names)}",
        "rms_cents_soft": round(float(np.sqrt(np.mean(np.square(played)))), 1),
        "rms_cents_loud": round(float(np.sqrt(np.mean(np.square(loud_played)))), 1),
        "rms_passive_cents": round(float(np.sqrt(np.nanmean(np.square(pas)))), 1),
        "pedal": run_pedal(inst, geo, takes),
    }


def run_pedal(inst: study.Instrument, geo: tu.Geometry, takes: list[dict]) -> dict:
    """The pedal Bb0 (29.1 Hz) on the open horn: outside the chart (its own resonance sits
    near 33 Hz; a real tuba's pedal is a 'privileged frequency' the upper resonances hold).
    The lips swept 0.8-1.1 of 29.1 Hz at two breaths; the played pitch and periodicity."""
    f_note = brass.hz(N("A#0"))
    rows = []
    audio = []
    for ratio in (0.8, 0.9, 1.0, 1.1):
        for over in (1.5, 3.0):
            mouth = over * geo.breath_k_pa_hz * brass.hz(N("A#1"))  # Bb1's breath law
            ctl = _steady(1.6, mouth, ratio * f_note)
            out = tu.simulate(geo, ctl)
            seg = out["mouthpiece"][int(0.8 * brass.FS_SIM) :]
            f = brass.pitch_hz(seg, brass.FS_SIM, f_note)
            per = tu.off_harmonic_db(seg, f) if np.isfinite(f) else float("nan")
            c = 1200 * math.log2(f / f_note) if np.isfinite(f) else float("nan")
            rows.append(
                {"lips": ratio, "mouth_pa": round(mouth), "cents": round(c, 1),
                 "off_harmonic_db": round(per, 1)}
            )  # fmt: skip
            print(f"  pedal: lips {ratio} breath {mouth:.0f} Pa: {c:+.0f} c, {per:+.1f} dB")
            audio += [study.to48(out["radiated"]), np.zeros(int(0.3 * common.FS))]
    takes.append(common.finish(inst.name, "pedal_Bb0", np.concatenate(audio), root=study.ROOT))
    return {"note_hz": round(f_note, 2), "sweep": rows}


def _steady(seconds: float, mouth_pa: float, lip_hz: float) -> brass.Controls:
    n = int(seconds * brass.FS_SIM)
    t = np.arange(n) / brass.FS_SIM
    mouth = mouth_pa * np.clip((t - 0.01) / brass.BREATH_ON_S, 0, 1)
    tongue = np.clip(1 - (t - 0.03) / brass.TONGUE_MOVE_S, 0, 1)
    return brass.Controls(mouth, tongue, np.full(n, lip_hz), np.zeros((n, tu.N_VALVES)))


def plot_slots(inst: study.Instrument) -> None:
    """Each note's slot: where over the lips' ratio it speaks, and at what pitch (colour:
    cents from the note), with the chosen centre."""
    plt = study._plt()
    tab = tu.slot_table()
    ratios = np.asarray(tab["ratios"])
    notes = sorted(int(k) for k in tab["played_hz"])
    grid = np.full((len(notes), ratios.size), np.nan)
    for i, m in enumerate(notes):
        for j, f in enumerate(tab["played_hz"][str(m)]):
            if f is not None:
                grid[i, j] = 1200 * np.log2(f / brass.hz(m))
    fig, ax = plt.subplots(figsize=(8, 9))
    im = ax.imshow(
        grid, aspect="auto", origin="lower", cmap="coolwarm", vmin=-100, vmax=100,
        extent=(ratios[0] - 0.01, ratios[-1] + 0.01, -0.5, len(notes) - 0.5),
    )  # fmt: skip
    for i, m in enumerate(notes):
        c = tab["centre"].get(str(m))
        if c is not None:
            ax.plot([c], [i], "k|", ms=8)
    ax.set_yticks(range(len(notes)), [tu.name_of(m) for m in notes], fontsize=7)
    ax.set_xlabel("the lips' resonance / the note's frequency")
    ax.set_title("Slots: where each note speaks periodically (colour: cents), | the target")
    fig.colorbar(im, ax=ax, label="cents from the note")
    fig.tight_layout()
    fig.savefig(study.ROOT / inst.name / "slots.png", dpi=100)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parts = ["bore", "survey", "transitions", "takes", "phrase"]
    ap.add_argument("--only", nargs="*", choices=parts)
    ap.add_argument("--name", default="tuba", help="the report folder under woodwind/")
    args = ap.parse_args()
    only = set(args.only or parts)
    t0 = time.perf_counter()
    geo = tu.instrument(verbose=True)
    inst = instrument(geo, args.name)
    (study.ROOT / inst.name).mkdir(parents=True, exist_ok=True)
    summary: dict = {
        "geometry": {
            "branch_length_m": round(geo.branch.length_m, 4),
            "knots_r_m": [round(r, 5) for r in geo.branch.knots_r_m],
            "loops_m": [round(x, 4) for x in geo.loops_m],
            "slide_m": round(geo.slide_m, 4),
            "breath_k_pa_hz": round(geo.breath_k_pa_hz, 2),
            "length_m": round(geo.horn().main.length_m, 4),
        },
        "sources": tu.SOURCES,
    }
    takes: list[dict] = []
    if "bore" in only:
        print("the bore:", flush=True)
        summary["bore"] = run_bore(inst, geo)
    if "survey" in only:
        print("the survey:", flush=True)
        summary["survey"] = run_survey(inst, geo, takes)
    if "transitions" in only:
        print("into Bb2:", flush=True)
        summary["transitions_to_Bb2"] = study.run_transitions(
            inst,
            N("A#2"),
            [
                ("from A2: one valve up (2)", N("A2"), False),
                ("from G2: two valves up (1+2)", N("G2"), False),
                ("from F#2: two valves up (2+3)", N("F#2"), False),
                ("from F2: a lip slur up", N("F2"), False),
                ("from D3: a lip slur down", N("D3"), False),
                ("from C3: valve and lips (1, partial 5)", N("C3"), False),
                ("from C2: valve and lips (4, partial 3)", N("C2"), False),
                ("tongued from silence", None, False),
                ("from G2, ideal valves", N("G2"), True),
                ("from F2, ideal lips", N("F2"), True),
            ],
            takes,
            "transitions_to_Bb2",
        )
    if "takes" in only:
        print("crossing valves, E2 -> Eb2, five takes:", flush=True)
        summary["crossing_takes"] = study.run_takes(
            inst, N("E2"), N("D#2"), takes, "crossing_five_takes"
        )
    if "phrase" in only:
        print("the phrase:", flush=True)
        oompah = [N(n) for n in ("A#1", "F2", "F1", "F2", "D#1", "A#1", "F1", "A#1")]
        slurs = [N(n) for n in ("A#1", "F2", "A#2", "D3", "F3", "D3", "A#2", "F2", "A#1")]
        scale = [N(n) for n in ("F2", "F#2", "G2", "G#2", "A2", "A#2", "B2", "C3",
                                "C#3", "D3", "D#3", "E3", "F3")]  # fmt: skip
        phrase = (
            study.Phrase()
            .detached(oompah, 0.28, 0.12)
            .rest(0.25)
            .legato(slurs, 0.3)
            .rest(0.3)
            .legato(scale + scale[-2::-1], 0.16)
            .rest(0.3)
            .legato([N("A#2"), N("D3")] * 4, 0.12)  # a lip trill (open horn)
            .rest(0.25)
            .legato([N("A#2"), N("A2")] * 4, 0.12)  # a valve trill (valve 2)
            .rest(0.25)
            .legato([N("A#2"), N("A#1"), N("D#1"), N("F3")], 0.5)
            .hold_last(1.2)
        )
        summary["phrase"] = study.run_phrase(inst, phrase, takes)
    summary["compute_s"] = round(time.perf_counter() - t0, 1)
    path = study.write_summary(inst, summary, takes, merge=bool(args.only))
    print(f"done in {summary['compute_s']} s -> {path.parent}")


if __name__ == "__main__":
    main()
