# The oboe's darkness: the lips, the mouth, the reed (handoff, 2026-12-04)

**Status (2026-12-04, the same day):** E0-E2 run, results in OBOE_DEPTH_PLAN.md "The reed alone and the lips" and
`reports/woodwind/oboe_lips/README.md`: the darkener is the regime (a reed that barely shuts), the 2-DOF lip ruled out
as built; options L-A / L-B / L-C there.

For the next session. The user's question: **why does a real oboe sound so much darker than ours?** The source
session ([OBOE_SOURCE_HANDOFF.md](OBOE_SOURCE_HANDOFF.md); [OBOE_DEPTH_PLAN.md](OBOE_DEPTH_PLAN.md) from "The source:
darker and smoother" to "The low register's coupling and colour"; every table in `reports/woodwind/oboe_source/README.md`)
narrowed it to one place: **the player's mouth acting on the reed**. The user's brief: go deeper into the physics of the
lips, the mouth or the reed until the effect is found, with the most isolated experiment that targets it.

## The effect, measured

- **The target.** The real oboe's low register is 20-40 dB darker on top (the 4-16 kHz share of the harmonics' power)
  than the model at mf, on every note, in two players. Model mf -14 to -27 dB; Iowa mf -28 to -50 (ff -20 to -43);
  the Philharmonia oboe mezzo-forte -47 to -72 (fortissimo -37 to -53; MP3 from a studio, its absolute numbers a little
  dark). A#3 at mf: model -22, Iowa -50, Philharmonia -72. Measured by `oboe_source._nasal` (`top_db`, `b2_3k_db`) and
  `oboe_source_probes.py philharmonia`.
- **Where.** Through the model's path (validated: `scripts/oboe_radiation.py` r1 / r2; Benade's measured transformation
  agrees within 2.5-5 dB above the tone holes' cutoff) the whole excess is the source's (r3's per-note rows): on A#3 / C4
  +10-12 dB at 1.5-4 kHz and +21-24 dB at 4-6 kHz in the source at the staple; on G4-C5 from 4 kHz up.
- **The clue.** Vergez et al. 2003's artificial-mouth reed (Fig. 12, `data/datasheets/vergez_2003_fig12.csv`; a reed
  blown without lips) is as bright as the model. A sponge "bite" on the blades (Almeida 2002 Fig. 10) darkens the opening
  only ~2 dB. A single-reed comparison of human and artificial players (web:
  https://hal.archives-ouvertes.fr/hal-01921285) found the artificial mouth right on the pressure across the reed and
  wrong on the reed's motion, from the lips. So: **lips on the reed, not a sponge on the blades, and not the breath.**

## Ruled out (don't redo; numbers in the README)

The radiation (the bell's directivity: alike on every note); the bore's losses (x2 darkens E5 more than A#3, every note
flat); the wall material (rigid smooth tube, wood only in the losses); the vocal tract (the clarinet's `tract.py` in series:
the oboe's bore outweighs it 20-50 dB; tone +-1 dB); the breath (the beating reed's colour is set: 0.2-0.6 dB of top per dB);
the reed's resonance 1.4-3.2 kHz and its damping (bands within 2-3 dB on the cone); a one-sided lip cushion (the bitten
overshoot reached, +-2 dB); the slit's Poiseuille viscosity (a few dB, silences notes); the closure's rounding as modelled
(`SMOOTH_S` to 1 x S0: A#3 unchanged, squeaks from 2); a non-beating register (none in the model: it beats once it sounds).
The opening (pinched darker, 4-13 dB) is the one lever of size, and it needs a tube in the harmonicity window to speak.

## Also established

- **Harmonicity is the low register's playability gate.** On the A#3 cone (`oboe_source.py t7`) a pinched reed or a 3 kHz
  reed plays plain notes in f2/f1 ~2.007-2.03; exactly harmonic it warbles, from 2.05 it squeaks or jumps. The designed oboe's
  resisting notes sit at exactly 2.000 (A#3 1.992, B3-C#4 2.000), the measured Strasser's at 2.05-2.10. A tube re-fit into
  the window is the prerequisite for any lipped or pinched low register; it doesn't darken by itself.
- The low notes' Option 1 openings (A#3 2.45 mm^2, F4 2.15, C#4 2.77) were what let them speak; the resisting notes are those.

## The experiment: isolate the reed's source function, then add the lips

The most isolated test of "what lips do to the reed's flow" is the reed with **no tube**: the artificial mouth and diaphragm of
Almeida et al.'s rig in its limit. `varimu/woodwind/depth/double.py`'s `drive(mouth_pa, downstream_pa, r)` already steps
`double_reed.simulate`'s reed lines line for line with an imposed mouth pressure and an imposed downstream (staple) pressure.

1. **E0, the source function.** Impose a periodic downstream pressure: the model's own staple pressure from a played A#3 / E4 /
   G4 (one period, repeated; `oboe_source.run_probe_variant(...)["out"]["mouthpiece"]`), mouth at Ob1's mf breath. Read the
   flow's harmonics (the source) and the opening. Positive controls: closing the loop must give back the played note's flow
   (drive with its own pressure -> its own flow, within numerics); the flow's top must match the model's played source
   (~-30 dB top at A#3). Then sweep the downstream pressure's amplitude and the reed's opening: how the flow's top depends on
   them with no tube feedback.
2. **E0 + lips.** Add each lip mechanism to `drive` (a copy, or switches defaulting off; never `double_reed.py` until one
   earns it) and ask one question: **at the same fundamental flow, does the flow's top fall 20 dB?** Candidates, each from a
   physical picture with sourced values:
   - **lips covering the tip**: the slit closing against compliant lip tissue instead of cane on cane (a soft, lossy contact
     whose deformation spreads the closure in time); the lip tissue's stiffness and loss from in-vivo measurements (brass
     players' lips: Newton, Campbell, Gilbert, Cullen and co-workers; soft-tissue elasticity tables);
   - **the reed as more than one mode with the lips' mass on it**: a 2-DOF blade + lip system (the lips moving with the blade
     near the tip, their own spring and loss), against Almeida 2002 Fig. 10's opening (free 1.69 / bitten 1.28 overshoot,
     shut 12-13 %, fall 0.10-0.14 ms: `oboe_reed_physics.opening_figures`);
   - **the lips shaping the flow**: the channel between the lips and the blades upstream of the slit, the jet's formation
     at small openings (where the flow's edges are made);
   - **the closure's geometry**: the tip closing from the centre outward (the measured closure's sides,
     `double_reed.SIDE_SHARE`), with lips pressing on the sides.
   A mechanism passes E0 only if it darkens the flow by the right amount for physical values, and the opening it produces
   stays near the measured played reed's.
3. **E1, the loop on a cone.** The passing mechanism on the A#3 cone *inside the harmonicity window* (`note_cone(..., x0_x=1.2)`,
   f2/f1 2.013), where a pinched reed speaks: does the note speak, is its source dark, how does the dark change with breath and
   opening (Iowa: +7 dB pp -> mf, +12 mf -> ff)?
4. **E2, the instrument**, only after E1: on the main oboe (and a tube re-fit into the window if the low notes need it),
   screened with `scripts/oboe_option1.py screen | phrases` and the describer, the tone against Iowa and Philharmonia.
   Then, if the user adopts it, into `double_reed.py` and `woodwind.rs` behind a switch defaulting to today's, Rust within
   1e-9 of the Python reference (`tests/test_reed_rust.py`).

If no lip mechanism passes E0, the next isolated question is the measurement itself: a played oboe's internal spectrum (none
found; the user fetches walled sources), which would separate the source from the path for good.

## Tools

- `scripts/oboe_source.py`: `run_probe_variant` (the Python reference patched in a namespace: `probe_simulate`, the probes'
  switches `PROBE_DEFAULTS`, a vocal tract `tract=`, a control function `ctl_fn=`), `pinched_ctl`, `cell`, `note_cone`,
  `read_run`, `_nasal`, `band_shape`, `_top`, `phasors`, `measured_f0`, `_iowa_nasal`; subcommands t1-t7.
- `scripts/oboe_source_probes.py`: losses, tract, strasser-tube, cone-resonance, staircase, cone-smoothing, philharmonia.
- `varimu/woodwind/depth/double.py`: `drive`, `run`, `staircase`, `cone`, `peaks`, `DoubleParams`, `engine_double`.
- `scripts/oboe_reed_physics.py`: `opening_figures`, `refined_period`, `_reference_figures` (Fig. 10 / 12).
- `varimu/woodwind/describe.py` (screening), `reference.py` (Iowa), `real instrument samples/Philharmonia oboe/`.

## Rules (the user's) and gotchas

- Commit only when the user says. Targeted tests only. New physics behind switches defaulting to today's, Rust within 1e-9.
- Physical values carry sources, never tuned to a sound; tone is the check, not the target. Judge whole notes against
  reality (Iowa, Philharmonia), never the model against itself. Instrument before player.
- Short, isolating, loudness-matched listening files after each step; screen them with the describer first.
- Walled sources: give the user the URLs, each alone in a code block (PDFs go to `cache/woodwind/sources/oboe/`).
- Fold results into OBOE_DEPTH_PLAN.md, WOODWIND_PLAN.md and CLAUDE.md as you go. Stop background tasks by their id.
- Editing `double_reed.py` or `air.py` re-keys the oboe design's caches. After a Rust edit run `uv run --extra fast ...`.
- Read harmonics at a refined f0 (`refined_period`, `measured_f0`); compare band shares, not "re h1".
- `oboe_smoothness.py`'s between-harmonics measure now masks every harmonic below 8 kHz (its first version counted C4's
  h21-h30 as noise). Write patch scripts with the Write tool; `encoding="utf-8"` on every read / write.
