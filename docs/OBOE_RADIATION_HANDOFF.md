# The oboe's radiation: handoff (2026-12-04)

For the next session. The reed-and-mouth work ([OBOE_REED_PHYSICS_HANDOFF.md](OBOE_REED_PHYSICS_HANDOFF.md),
its steps 0-3 in [OBOE_DEPTH_PLAN.md](OBOE_DEPTH_PLAN.md) "The reed physics, step 0" onward; numbers in
`reports/woodwind/oboe_reed/README.md`) found that the oboe's brightness (+13-15 dB over Iowa above 4
kHz at mf) most likely isn't the reed's: **the path from the bore to the listener is 31-38 dB brighter
than reality's above ~3.7 kHz**, while the model's source is darker than a measured one. This session
checks the radiation on its own, against reality, and fixes it if it is wrong.

## What was found (read the README's step 0-3 sections for the tables)

- **Step 0**: the closure's sharpness moves the top by many dB; the staple's recovery, the lips'
  damping, a measured-size leak don't. The model's mf is an ff (Iowa brightens 5-16 dB over 4 kHz from
  mf to ff; the model's mouthpiece spectrum is the same at both).
- **Step 1** (built, off): the measured closure, `double_reed.SIDE_SHARE` / `SIDE_STIFFNESS` (the tip's
  slit and the blades' leaking sides, fitted to Almeida 2007 Fig. 13; both engines;
  `$VARIMU_OBOE_CLOSURE=measured`). More faults, no darker; the per-note smoothing cells (0.3-1.0 x S0)
  are patches. The user's ear: "bad notes with closure"; stays off.
- **Step 2** (probes only): the reed's lumped volume (0.0756 cm^3, tuned on pitch) is today's main
  darkener (+11 / +13 dB over 4 / 8 kHz without it); its physical form (the blades' swept flow) and the
  slit's air inertia are brighter still; the channel's flat walls do nothing.
- **Step 3's reference** (the user found the sources, in `cache/woodwind/sources/oboe/`): Almeida et al.
  ISMSA 2002 (hal-01161426) Fig. 10 and Vergez et al. 2003 Fig. 12, digitized by
  `scripts/digitize_double_reed_motion.py` -> `data/datasheets/almeida_2002_fig10.csv` (a played reed's
  opening over time, free and sponge-"bitten") and `vergez_2003_fig12.csv` (the opening and the pressure
  at the bore's beginning, no time scale, ~G4). The reed's motion is close (shut 12-14 %, overshoot ~1.7,
  fall ~0.13 ms; F#4 / G4 open half as far and ring at ~1.7 kHz vs the real ~3 kHz). The model's pressure
  at the staple's end is 10-40 dB under the measured from h8 up. `s3-transfer`: radiated harmonics (re h1)
  minus the internal ones, model minus real (Iowa over Fig. 12): h10-h15 +31 to +38 dB on G4 / F#4 at mf
  and ff. The real path rises ~25 dB to about the tone holes' cutoff and levels off (Benade's
  internal-to-external pattern); the model's keeps climbing (+40-60 dB at 5-6 kHz) and its radiated
  harmonics have deep notches (G4 h7 -26, h9 -37 dB): a monopole comb.

## The radiation as it is

`double_reed.simulate` (and `reed_rust._radiate` for the Rust loop): every tone hole's flow and the
bell's flow are point monopoles, radiated = rho / (4 pi r) dQ/dt from each source's own distance and
delay, the listener `air.LISTENER_M` = 1 m **abeam the bore's middle**; no directivity, no baffling by
the body, the bell's load a parallel L-R (end correction, rho c / S). Iowa's oboe: anechoic, a KM 84 at
5 ft, the mic's angle not stated (`varimu/woodwind/reference.py`). The flute moved its listener to 1 m
at 45 deg toward the head (`jet.LISTEN_*`); the trumpet worktree (`VST-Experiments-trumpet`, uncommitted)
adopted a bell radiation from a BEM that matches BYU's measured directivity: a precedent.

## The work, in order (each judged against reality, not the model)

1. **The path alone, in the frequency domain**: for a few fingerings (G4, F#4, A4, C5), the model's
   linear transfer from the pressure at the bore's beginning (`od.X_UPPER`, 75 mm) to the radiated
   pressure, from the engine's own discretization (`fable/reeds.tube_impedance`'s machinery or
   `oboe_design.input_impedance`'s, extended to the outputs), checked against the time-domain runs'
   harmonics (`s3-probe`, `s3-transfer`).
2. **Reality for the path**: what a real oboe's radiation does with frequency and angle. Candidates to
   find and read (each value sourced): Patynen & Lokki 2010 (Acta Acustica 96, the symphony orchestra's
   directivities, oboe included, open access); Benade (Fundamentals of Musical Acoustics, the internal
   vs external spectra of woodwinds); measured oboe radiation or transfer functions (UNSW's oboe pages,
   Caussé / Kergomard on tone-hole lattice radiation); Iowa's mic placement if anything states it.
3. **Find the culprit** and bring options with numbers before changing the engine: the listener abeam
   the middle; point monopoles where a bell at ka ~1-3 has directivity; the open holes above the cutoff
   (their phases at the listener, the comb); the bell's load. Probes first (the radiated sum is computed
   from saved flows after the loop, so a new radiation can be tried without touching the loop).
4. **Then the source** (back on the reed ladder): its flatness with dynamic (the lips, step 4: the
   "bitten" reed's lower overshoot is a measured lip effect) and its darkness against Fig. 12 (the
   reed's ~3 kHz ringing; the lumped volume). Expect that fixing the radiation alone makes the oboe too
   dark until the source is fixed: the two errors partly cancel today.

Screen every candidate as before: `scripts/oboe_option1.py screen` (and `phrases`), the describer
(`scripts/sound_describe.py`), the tone vs Iowa at mf and ff; short isolating loudness-matched
listening files for the user.

## Tools

- `scripts/oboe_reed_physics.py`: `s0 --name N --variants ...` (one-value probes on 8 notes at mf / ff:
  bands vs Iowa, the mouthpiece's bands, the bell's and holes' radiation apart; `VARIANTS` holds the
  probes, `_simulate_variant` runs one), `s1*`, `s2-listen`, `s3-ref` (the opening's figures vs the
  measurements), `s3-probe` (the pressure at the staple's end, Python reference), `s3-transfer`.
- `reports/woodwind/oboe_reed/` (README, json, listening sets `s0_listen/`, `s1_listen/`, `s2_listen/`).
- `varimu/woodwind/reference.py` (Iowa), `varimu/woodwind/describe.py`, `varimu/woodwind/depth/double.py`.

## Rules (the user's) and gotchas

- Don't commit until the user says. Targeted tests only (`tests/test_reed_rust.py`,
  `tests/test_oboe_depth.py`, `tests/test_oboe_design.py`, `tests/test_woodwind_describe.py`). New
  physics behind switches defaulting to today's, Rust checked against the Python reference within 1e-9.
  Physical values with sources, never tuned to a sound; judge whole notes against reality; instrument
  before player; sources behind logins: the URLs to the user, each alone in a code block (the user has
  found PDFs when asked, into `cache/woodwind/sources/oboe/`). Fold results into OBOE_DEPTH_PLAN.md,
  WOODWIND_PLAN.md and CLAUDE.md as you go. Stop background tasks by their id. Push back when a step
  isn't worth it.
- [DIFFERENTIABLE_TUNING_PLAN.md](DIFFERENTIABLE_TUNING_PLAN.md) is slotted into the reed ladder's step 7.
- Editing `double_reed.py` or `air.py` re-keys the oboe design's caches. After a Rust edit run
  `uv run --extra fast ...`. Write patch scripts with the Write tool, not bash heredocs (escapes and
  nested quotes break); `python -I` ignores `PYTHONIOENCODING` (use `sys.stdout.reconfigure`).
- `reed_phrases.py` writes audio only for the first seed listed; the describer reads a note from a file
  name token like `_C4_` (a leading underscore).
