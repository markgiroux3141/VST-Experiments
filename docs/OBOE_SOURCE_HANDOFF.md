# The oboe's source: handoff (2026-12-04)

For the next session. The question the user keeps on the plan: **why does the real oboe sound much
darker and smoother than ours?** The radiation session ([OBOE_RADIATION_HANDOFF.md](OBOE_RADIATION_HANDOFF.md);
[OBOE_DEPTH_PLAN.md](OBOE_DEPTH_PLAN.md) "The radiation"; numbers in `reports/woodwind/oboe_radiation/README.md`)
showed that the path from the bore to the listener is right as physics and not the culprit. The
brightness is the **source's**, chiefly at mf. This session goes back to the source on the reed ladder
([OBOE_REED_PHYSICS_HANDOFF.md](OBOE_REED_PHYSICS_HANDOFF.md), step 4: the lips), with "smoother" as a
second measured target.

## What is established (don't redo)

- **The path** (`scripts/oboe_radiation.py r1 | r2`): the engine's grid solved in the frequency domain
  (`tube_solution`) equals the time-domain transfer within 1-3 dB per harmonic. Above ~3 kHz the
  radiation takes half the power entering the bore, 3-4 dB under a passive bore's ceiling. Point
  monopoles vs the bell's directivity on the body (`r4-directivity`, `bor.py` by reciprocity) move 4-8
  kHz by only +-2-3 dB. Reality: Benade (Fundamentals sec. 22.4, Fig. 22.7), Patynen & Lokki 2010,
  Fletcher 1999 (sourced in the README). Meyer 2009 and Benade & Kouzoupis 1988 are paywalled. The user
  declined them: work without.
- **The source a real oboe needs** (`r3`: Iowa taken back through the validated path, compared with the
  model's pressure at the staple's end, `od.X_UPPER`): the model is too bright by these amounts.

  | dynamic | 2.5-4 kHz | 4-6 kHz | 6-9 kHz | 9-16 kHz |
  |---|---|---|---|---|
  | mf | +5 dB | +11 dB | +15 dB | +12 dB |
  | ff | +4 dB | +5 dB | +8 dB | +4 dB |

  The model's source spectrum is the same at mf and ff. Iowa brightens 5-16 dB over 4 kHz from mf to ff.
  So the target is a source that darkens with the dynamic: ~7 dB less over 4 kHz at mf than at ff.
- **Why mf = ff today**: the per-note embouchure cells (`oboe_design.Oboe`'s slots, `ff_slots`, the soft
  block, `breath_at`, `ff_share`, `pp_share`) raise the reed's beating pressure along with the breath.
  That holds gamma near 0.30 at mf and 0.32 at ff, so both dynamics play the same regime.
- **The patches that darken today**: the reed's lumped volume (0.0756 cm^3, tuned on pitch: without it
  +11 / +13 dB over 4 / 8 kHz) and the per-note smoothing cells (0.3-1.0 x S0, where the real closure is
  no rounder than 0.07 x S0). Every physical addition so far (the measured closure, swept flow, slit
  inertia) brightened. The missing darkener is level-dependent and at the reed: its motion and the lips.
- **The reed's motion vs a measured played reed** (Almeida et al. ISMSA 2002 Fig. 10, Vergez et al. 2003
  Fig. 12; `data/datasheets/almeida_2002_fig10.csv`, `vergez_2003_fig12.csv`):
  - shut 12-14 % of the period, as measured;
  - overshoot ~1.7, where the real reed's is 1.69 free and **1.28 bitten** (a sponge on the blades,
    standing in for the lips);
  - F#4 / G4 open half as far and ring at ~1.7 kHz, against the real ~3 kHz.

  Fig. 12's spectrum is 15-25 dB brighter than Iowa needs, so it is not a source reference for the tone.
- **"Smoother", measured once** (`scripts/oboe_smoothness.py reports/woodwind/oboe_radiation/r5_listen`;
  C4 / G4 / E5 at mf, one take each, the table in the radiation README). It is four things:
  1. **The top's slope**: h8 and up are 10-25 dB too strong. This is the darkness itself.
  2. **Noise between the harmonics on the low notes**: C4 is -27 dB in the model against -42 in Iowa
     (+14 dB). G4 and E5 are within ~5 dB. Not traced yet.
  3. **A frozen sound**: the model's harmonic levels move 0.01-0.04 dB from frame to frame and its pitch
     0 cents; the real player's move 0.1-0.2 dB and 0.7-1 c. This is mostly the player's, which comes
     after the instrument. Slit turbulence (the ladder's step 5) may give some of it as instrument
     physics.
  4. **The monopole comb abeam**: G4's h7 / h9 notches. It goes away at a frontal listener with the
     bell's directivity (options R-A + R-B in the plan), after the source.

## The work, in order (each judged against reality, not the model)

1. **Trace the low notes' noise between harmonics** (cheap, first). Run A#3-E4 at mf (`held`, the
   oboe_radiation script). Test which it is:
   - **noise**: switch off the model's noise sources one at a time;
   - **a quasi-periodic or multiphonic regime**: the describer's `aperiodic_db`, and the spectrum
     between harmonics: lines or a floor?
   - **the reed's beating**.

   Measure Iowa's other low notes too: one take is thin, and Iowa's pp C4-B4 file has no C#4
   (`reference.notes` misnames it). Report what it is before fixing anything.
2. **Hold the cell, sweep the breath** (the probe the radiation session recommended). For G4, C4 and E5,
   hold the mf embouchure cell fixed and sweep the mouth pressure from today's pp to past ff. Record the
   source's bands at `X_UPPER` and the radiated bands. Do the same on the plain cone (`depth.double`) and
   on the instrument.
   - If the top then moves with the breath as Iowa's does, the cells are what flatten the dynamics: a
     patch. The physics they stand in for is the lips. Fuks & Sundberg measure a nearly constant mouth
     pressure; Broy's lesson is that soft = fast air, with the lips rolling in to cushion the reed.
   - If the top doesn't move, the reed law itself has no level-dependent darkening, and step 3 decides.
3. **The lips as a contact** (the ladder's step 4 proper), behind a switch that defaults to today's,
   in `double_reed.py` and `woodwind.rs`, Rust within 1e-9 of the Python reference
   (`tests/test_reed_rust.py`). Model coverage and damping on the blades. The measured target is the
   bitten reed's overshoot, 1.28 against 1.69 free (Fig. 10; `s3-ref` reads it), plus whatever step 2
   says the dynamic needs. Then check:
   - whether the reed's ringing moves toward the real ~3 kHz (step 3's finding);
   - whether the lumped volume and the smoothing cells can go once the lips do their work. This is the
     test that the physics replaced the patches.
4. Only then, and only if the user wants it: the radiation's R-A + R-B (the comb), slit turbulence (the
   ladder's step 5), and the frozen sound (the player: [LISTENING_PLAYER_HANDOFF_2.md](LISTENING_PLAYER_HANDOFF_2.md)).

After each step:
- screen with `scripts/oboe_option1.py screen` (and `phrases`) and the describer (`scripts/sound_describe.py`);
- compare the tone with Iowa at mf and ff: the bands, and the four smoothness measures;
- give the user short, isolating, loudness-matched listening files. Invented phrases that isolate the
  symptom, not repertoire.

Push back if a step isn't worth it.

## Tools

- `scripts/oboe_radiation.py`:
  - `tube_solution` (the linear path), `held(note, dyn)`, `harmonic_phasors`, `measured_f0`;
  - `r3` (the needed source per band), `r5 --listen` (loudness-matched sets vs Iowa).
- `scripts/oboe_smoothness.py DIR`: jaggedness, shimmer, jitter and between-harmonics energy for
  `r5_*_mf_*.wav` files. Generalize it to other file names if you use it on new renders.
- `scripts/oboe_reed_physics.py`:
  - `s0` (one-value probes on 8 notes at mf / ff; `VARIANTS`);
  - `s3-ref` (the opening's figures vs Fig. 10 / 12);
  - `s3-probe` (the pressure at the staple's end);
  - `refined_period`.
- `varimu/woodwind/depth/double.py` (the reed alone, the plain cone), `scripts/oboe_depth.py`.
- `varimu/woodwind/reference.py` (Iowa), `varimu/woodwind/describe.py`, `varimu/woodwind/audit.py`.

## Rules (the user's) and gotchas

- Don't commit until the user says. Run targeted tests only: `tests/test_reed_rust.py`,
  `test_oboe_depth.py`, `test_oboe_design.py`, `test_woodwind_describe.py`.
- New physics goes behind switches that default to today's, with Rust checked against the Python
  reference.
- Physical values carry sources and are never tuned to a sound.
- Judge whole notes against reality, never the model against itself. Instrument before player.
- For sources behind logins, give the user the URLs, each alone in a code block; the user has found
  PDFs when asked, into `cache/woodwind/sources/oboe/`.
- Fold results into OBOE_DEPTH_PLAN.md, WOODWIND_PLAN.md and CLAUDE.md as you go.
- Stop background tasks by their id, never by killing python.exe broadly.
- **Read harmonics at a refined f0**, never at a period rounded to whole samples: that rounding was
  step 3's false 10-29 dB (`refined_period`).
- "Re h1" transfers are ill-conditioned: the played h1 sits on the steep side of the path's dip. Compare
  band powers normalized to the total.
- Editing `double_reed.py` or `air.py` re-keys the oboe design's caches. After a Rust edit, run
  `uv run --extra fast ...`.
- Write patch scripts with the Write tool, not bash heredocs. `python -I` ignores `PYTHONIOENCODING`
  (use `sys.stdout.reconfigure`). Set `OPENBLAS_NUM_THREADS=1` for `bor.py`'s BEM in parallel.
