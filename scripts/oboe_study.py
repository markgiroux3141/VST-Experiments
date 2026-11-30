"""The oboe played by its fingers and keys (docs/WOODWIND_PLAN.md, "The oboe").

1. The survey: every note blown at pp, mf and ff (Ob1's pressures), its pitch against
   equal temperament (the bore and holes are a measured Strasser oboe, the reed's volume the
   one value tuned on played pitch, so these are predictions), the embouchure's slots, and
   a chromatic scale tongued.
2. One note (D5, the half-hole) reached from different notes: the half-hole octave slur
   from D4 (L1 rolls), from C#5 (one pinky key), across from C5 (the cross-fingering: the
   plate rolls, five fingers fall), from E5 (the thumb's octave key off), from A4, tongued
   from silence, and from D4 and C5 with ideal fingers.
3. C5 -> D5 in five takes.
4. A phrase (scales, half-hole octave slurs, a trill, detached notes, leaps) played by the
   fingers (two takes), by ideal fingers and as crossfaded single-note samples.

Writes reports/woodwind/oboe/ (WAVs at -20 LUFS dry and through the EMT 140 plate,
spectrograms, survey.png, slots.png, the transitions' pitch and waveform plots,
summary.json).

    uv run --extra listen python scripts/oboe_study.py [--only survey transitions takes phrase]
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from varimu.invented import common  # noqa: E402
from varimu.woodwind import double_reed as dr  # noqa: E402
from varimu.woodwind import oboe as ob  # noqa: E402
from varimu.woodwind import study  # noqa: E402


def N(name: str) -> int:  # noqa: N802
    return ob.midi_of(name)


def instrument(geo: ob.Geometry) -> study.Instrument:
    return study.Instrument(
        name="oboe",
        perform=lambda ev, s, **kw: ob.perform(geo, ev, s, **kw),
        simulate=lambda ctl: ob.simulate(geo, ctl),
        hole_b_m=np.full(len(ob.CONTROLS), 1 / np.sqrt(np.pi)),
        hole_names=list(ob.CONTROLS),
        openings=lambda ctl: ctl.hole_h_m,
    )


def run_survey(inst: study.Instrument, geo: ob.Geometry, takes: list[dict]) -> dict:
    plt = study._plt()
    dyn = {"pp": 0.0, "mf": 2 / 3, "ff": 1.0}
    data = {k: ob.survey(geo, v) for k, v in dyn.items()}
    names = list(data["mf"])
    for n in names:
        row = "  ".join(f"{k} {data[k][n]['cents']!s:>7}" for k in dyn)
        e = data["mf"][n]
        print(
            f"  {n:4s} {row}  reed {e['reed_hz']} Hz {e['lip_pressure_pa'] / 1e3:.0f} kPa",
            flush=True,
        )
    fig, ax = plt.subplots(figsize=(11, 4))
    x = np.arange(len(names))
    for (k, d), dx in zip(data.items(), (-0.27, 0.0, 0.27), strict=True):
        y = [d[n]["cents"] if d[n]["cents"] is not None else np.nan for n in names]
        ax.bar(x + dx, y, 0.27, label=f"{k} (Ob1's pressures)")
    ax.axhline(0, color="k", lw=0.5)
    for lim in (-20, 20):
        ax.axhline(lim, color="k", lw=0.5, ls=":")
    ax.set_xticks(x, names, rotation=90, fontsize=8)
    ax.set_ylim(-120, 120)
    ax.set_ylabel("cents from equal temperament")
    ax.set_title("A measured Strasser oboe (Plitnik & Strong 1979), one tuned value: every note")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(study.ROOT / inst.name / "survey.png", dpi=100)
    plt.close(fig)
    plot_slots(inst)
    ev, t = [], 0.1
    for m in ob.NOTES:
        ev += [dr.Event(t, m, True, 2 / 3), dr.Event(t + 0.45, m, False)]
        t += 0.6
    y = inst.simulate(inst.perform(ev, t + 0.3))["radiated"]
    takes.append(common.finish(inst.name, "chromatic_tongued", study.to48(y), root=study.ROOT))
    out: dict = {"dynamics": data}
    for k in dyn:
        played = [abs(data[k][n]["cents"]) for n in names if data[k][n]["cents"] is not None]
        out[f"speaks_{k}"] = f"{len(played)} of {len(names)}"
        if played:
            out[f"rms_cents_{k}"] = round(float(np.sqrt(np.mean(np.square(played)))), 1)
            out[f"worst_cents_{k}"] = round(max(played), 1)
    return out


def plot_slots(inst: study.Instrument) -> None:
    """Each note's slots: how many of the lip pressures speak cleanly at each of the
    reed's resonances (colour), with the player's choice (its pressure in kPa)."""
    plt = study._plt()
    tab = ob.slot_table()
    freqs = np.asarray(tab["reed_hz"])
    notes = sorted(int(k) for k in tab["played_hz"])
    grid = np.zeros((len(notes), freqs.size))
    for i, m in enumerate(notes):
        cells = np.array(tab["played_hz"][str(m)], dtype=float)
        grid[i] = np.isfinite(cells).sum(axis=0)
    fig, ax = plt.subplots(figsize=(8, 8))
    im = ax.imshow(
        grid, aspect="auto", origin="lower", cmap="Greens", vmin=0, vmax=len(tab["p_m_pa"])
    )
    for i, m in enumerate(notes):
        c = tab["centre"].get(str(m))
        if c is not None:
            j = int(np.argmin(np.abs(np.log(freqs / c[0]))))
            ax.text(j, i, f"{c[1] / 1000:.0f}", ha="center", va="center", fontsize=7)
    ax.set_xticks(range(freqs.size), [f"{f:.0f}" for f in freqs], rotation=90, fontsize=7)
    ax.set_yticks(range(len(notes)), [ob.name_of(m) for m in notes], fontsize=7)
    ax.set_xlabel("the reed's resonance with the lips on it (Hz)")
    ax.set_title("Slots: lip pressures where each note speaks cleanly (the player's, kPa)")
    fig.colorbar(im, ax=ax, label="lip pressures that speak")
    fig.tight_layout()
    fig.savefig(study.ROOT / inst.name / "slots.png", dpi=100)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parts = ["survey", "transitions", "takes", "phrase"]
    ap.add_argument("--only", nargs="*", choices=parts)
    args = ap.parse_args()
    only = set(args.only or parts)
    t0 = time.perf_counter()
    geo = ob.instrument(verbose=True)
    inst = instrument(geo)
    (study.ROOT / inst.name).mkdir(parents=True, exist_ok=True)
    summary: dict = {
        "geometry": {
            "p_m_pa": geo.p_m_pa,
            "reed_volume_cm3": round(geo.reed_volume_m3 * 1e6, 4),
            "embouchure": {ob.name_of(m): {"reed_hz": f, "p_m_pa": pm} for m, f, pm in geo.slots},
            "length_m": round(ob.bore_profile()[0][-1], 4),
        },
        "source": ob.SOURCE,
    }
    takes: list[dict] = []
    vel = 2 / 3
    if "survey" in only:
        print("the survey:", flush=True)
        summary["survey"] = run_survey(inst, geo, takes)
    if "transitions" in only:
        print("into D5:", flush=True)
        summary["transitions_to_D5"] = study.run_transitions(
            inst,
            N("D5"),
            [
                ("from D4: the half-hole alone (an octave)", N("D4"), False),
                ("from C#5: one pinky key", N("C#5"), False),
                ("from C5: the cross (plate rolls, 5 fingers fall)", N("C5"), False),
                ("from E5: the thumb's octave key off", N("E5"), False),
                ("from A4: half-hole and 4 fingers", N("A4"), False),
                ("tongued from silence", None, False),
                ("from D4, ideal fingers", N("D4"), True),
                ("from C5, ideal fingers", N("C5"), True),
            ],
            takes,
            "transitions_to_D5",
            vel=vel,
        )
    if "takes" in only:
        print("the cross, C5 -> D5, five takes:", flush=True)
        summary["cross_takes"] = study.run_takes(inst, N("C5"), N("D5"), takes, "cross_five_takes")
    if "phrase" in only:
        print("the phrase:", flush=True)
        up = [N(n) for n in ("D4", "E4", "F#4", "G4", "A4", "B4", "C#5", "D5")]
        arp = [N(n) for n in ("C4", "E4", "G4", "C5", "E5", "G5", "C6")]
        phrase = (
            study.Phrase()
            .legato(up + up[-2::-1], 0.2, vel)
            .rest(0.25)
            .legato([N("D4"), N("D5"), N("E4"), N("E5"), N("G4"), N("G5")], 0.35, vel)
            .rest(0.25)
            .legato([N("C5"), N("D5")] * 6, 0.08, vel)
            .rest(0.25)
            .legato(arp, 0.18, vel)
            .rest(0.2)
            .detached([N("A4"), N("A4"), N("B4"), N("C5")], 0.18, 0.08, vel)
            .rest(0.2)
            .legato([N("A5"), N("A#3")], 0.4, vel)
            .hold_last(1.0)
        )
        summary["phrase"] = study.run_phrase(inst, phrase, takes)
    summary["compute_s"] = round(time.perf_counter() - t0, 1)
    path = study.write_summary(inst, summary, takes, merge=bool(args.only))
    print(f"done in {summary['compute_s']} s -> {path.parent}")


if __name__ == "__main__":
    main()
