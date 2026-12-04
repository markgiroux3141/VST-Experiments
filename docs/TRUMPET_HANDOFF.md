# Handoff: the trumpet, next session

Written 2026-12-03 by Claude Opus 5.5 at the end of a long session, for a fresh Claude Opus 5.5
session to take over building. Read this, then `docs/TRUMPET_PLAN.md` (the record: method,
diagnosis, every number), then `docs/fable/TRUMPET_LIP_FABLE.md` (Fable 5.2's lip study).

## Where the work lives

- **Worktree** `D:\Claude Code Projects\VST-Experiments-trumpet`, branch `trumpet`, **nothing
  committed** (commit only when the user asks). Another session works in the main checkout
  (`D:\Claude Code Projects\VST Experiments`) on the clarinet / oboe and was porting the reeds to
  Rust there (`crates/circuitsim/src/woodwind.rs`, edits to `lib.rs` / `python.rs`): don't touch
  main. Merging later: this branch adds one line each to `crates/circuitsim/src/lib.rs`
  (`pub mod brass;`) and `python.rs` (`crate::brass::register(m)?;`), everything else is new files.
- The worktree's venv is built (`uv run --extra fast --extra listen ...` rebuilds circuitsim after a
  Rust edit; plain `uv run` keeps a stale build and `varimu.sim.fast` refuses it). Its line endings
  were matched to main's (CLAUDE.md memory: a fresh worktree's CRLF breaks byte-keyed caches).
- `real instrument samples/` in the worktree is a junction to main's (recordings are untracked).
- `cache/woodwind/sources/trumpet/` (worktree): the papers (Fletcher & Tarnopolsky 1999, Benade
  1973, Adachi & Sato's ATR preprints, Boutin 2015 / 2020, Bromage, Stevenson, Newton, Richards
  theses, Fréour 2023, Matteoli 2021, Vergez & Rodet 2001).
- Throttle beside the other session: `CARGO_BUILD_JOBS=4`, at most 6 worker processes.

## What exists

- `varimu/woodwind/lips.py`: the brass engine with a configurable lip (`Lip`) and opt-in
  nonlinear propagation (`simulate(..., nl=)`); `engine="rust"` (default) or `"python"` (the
  reference). `Lip()` is `brass.simulate` bit for bit.
- `crates/circuitsim/src/brass.rs`: `brass_run`, the Rust loop (0.27x real time; within 1e-9 of
  the reference, `tests/test_trumpet_lips.py`, 9 tests).
- `varimu/woodwind/trumpet_lab.py`: `LIP` (the trumpet's lip, adopted 2026-12-03: Fable's
  `fable_w10`, Adachi & Sato's two-dimensional lip with a stiff collision, every value sourced in
  its comment), `GEO` (the 2026-11-29 horn: OpenWInD's bore, valve loops tuned on the impedance,
  slide -12.8 mm), `blow`, `threshold_pa`, `iowa`.
- `varimu/woodwind/lip_analysis.py` (Fable: linear stability of a lip on the horn).
- Scripts: `trumpet_phrases.py` (per-note lip tension for a lip, three passages, Iowa crossfaded
  as the tone reference -> `reports/woodwind/trumpet_phrases/`, README the listening guide),
  `trumpet_phrase_check.py` (note by note: pitch, speech), `trumpet_brassiness.py` (F&T's Fig. 9 /
  Fig. 1 vs the breath), `trumpet_lip_study.py`, `trumpet_lip2d_study.py`, `trumpet_lip_breath.py`,
  `trumpet_lip_stability.py`, `trumpet_lip_renders.py`, `trumpet_diag/` (`tmm_check.py`: the horn
  vs an exact transfer-matrix model; `waveforms.py`; `horn_vs_iowa.py`; `forced_lip.py`).
- `brass.py`, `trumpet.py`, `tuba.py`, `air.py` are untouched and must stay so (the tuba's fits key
  on brass.py's source; trumpet.py's own fits are stale anyway since air.py changed).

## The user's verdicts so far

- "2 lip is definitely better" (the two-dimensional lip over the one-mode lip): adopted.
- "the nl audio files sound the best for sure. Things are moving in the right direction": the
  nonlinear bore is wanted, done properly (task 1).
- Still "kind of like a bad trumpet plugin": lots to do. Iowa's notes stitched into phrases sound
  synthetic too: articulation, transitions and variation matter as much as tone (task 4).

## Task 1: nonlinear propagation, done properly (the user's priority)

**Today's version** (`lips.py`, `nl`): the 1D Euler equations' quadratic terms in the leadpipe,
cylinder and loops (cells of radius 4.5-8 mm), on the acoustic velocity (each cell's 10 Hz mean
removed), upwind, with a quadratic shock viscosity and a guard. It is stable to ~10 kPa on low
notes, but **first-order upwinding damps ~10 kHz by ~20 dB over the cylinder** (an artefact), and
past ~10 kPa on written C4 / C5 it fails into grid noise. What was learned (don't repeat it):
- explicit central differences of the advection or the kinetic term grow without bound; central
  stepped by Adams-Bashforth 2 failed from 5.7 kPa;
- the lips' mean jet out of the throat drove the leadpipe's entry unstable: keep the mean flow out;
- the stiffness term must be the adiabatic one (gamma (P0 + p) over rho0 (1 + p / (gamma P0))):
  with gamma (P0 + p) alone a simple wave travels at c + 1.7 v, 40 % too fast to steepen; the
  physical speed is c + beta v, beta = (gamma + 1) / 2 = 1.2;
- at extreme breaths the lips drive the cup to +-45-60 kPa (Fable: the dips are too deep by ~2x),
  far past any weakly nonlinear model.

**Build:** the established split. Keep the linear staggered grid as it is; in the nonlinear region
add, per step, a nonlinear correction on the travelling waves:
1. at the region's nodes form the characteristic variables w+- = (p +- Z_c U) / 2 (U the node's
   volume flow from its cells, Z_c = rho c / S) from the step's p and q;
2. advance each by a conservative Burgers step for its *self*-steepening only (the cross terms of
   counter-propagating waves don't accumulate): dw/dt + d/dx (beta / (2 rho c^2) w^2 . c) = 0 in
   the wave's direction, i.e. the extra speed beta v = beta w / (rho c); a TVD scheme (MUSCL with
   a van Leer or minmod limiter, or Godunov's exact Burgers flux) so smooth waves are hardly damped
   and shocks stay sharp and stable;
3. rebuild p and q from the corrected w+- (q per cell from its nodes' corrections).
Sources: Msallam, Dequidt, Caussé & Tassart, Acustica 86 (2000) (the trombone's nonlinear
propagation as a nonlinear delay on the outgoing wave); Hirschberg, Gilbert, Msallam & Wijnands,
JASA 99 (1996); the NESS brass work (Harrison, Bilbao, Perry & Wishart, CMJ 39(4) 2015); LeVeque's
"Finite Volume Methods" for the TVD Burgers step. Find open copies; list walled ones for the user.

**Tests before ears:**
- the linear limit: `nl` 0 bit for bit (exists); a tiny `nl` changes nothing above numerical noise;
- a sine's second harmonic growing along a long straight lossless tube against Fubini / Burgers
  (p2 / p1 = beta k x p1 / (2 rho c^2) before the shock distance x_s = rho c^3 / (beta omega p1));
- no damping of the top: a linear take and an `nl` take at a soft breath have the same 8-16 kHz
  band within ~1 dB;
- stable and finite to 25 kPa on every note (F&T's player reached 25 kPa on high notes);
- `scripts/trumpet_brassiness.py` against F&T's Fig. 9 (the 20 dB bandwidth linear in breath,
  C4 ~2 kHz at 2 kPa to ~16 kHz at 8.5 kPa) and Fig. 1 (level vs breath, already matching).
- Python reference and Rust within 1e-9, as every engine change here.

## Task 2: the sizzle above 8 kHz (before judging task 1 by ear)

The linear model's renders carry far too much above 8 kHz: the bugle call's 8-16 kHz band is -28
dB re the total, 16-24 kHz -32 dB; Iowa's mf notes ~-51 / -76; the user's recording
(`real instrument samples/Trumpet/`, trumpet at 0-7 s and 1:30-1:48 only, the rest is talking)
-48 to -61. Suspects, to measure in this order: the lip collision's clicks (`contact_k` 100 x the
opening's spring, Q 3: provisional); aliasing of the flow's kinks at 96 kHz (the 16-24 kHz band is
suspicious; try the reference at 2x); the sound output's on-axis shelf (task 3). Look at the cup
spectrum above 8 kHz and the lips' flow waveform at closure (`scripts/trumpet_diag/waveforms.py`).

## Task 3: the bell's radiation (the user: "use your best judgement")

Today the sound at 1 m is the bell's outflow as a monopole with an on-axis shelf to 2x (+6 dB) at
ka > 1, and the bell's load is an L || R end. Two measured reasons to do better:
- F&T, Iowa and the user's recordings are on (or near) the bell's axis, where a 61 mm bell beams the
  top: a baffled piston's directivity index is ~+9-12 dB over our shelf at 5-10 kHz, which moves
  F&T's Fig. 9 measure a lot;
- Fable (TRUMPET_LIP_FABLE.md 1.3): Benade's measured cup says our cup -> 1 m transfer radiates h1
  about 4-9 dB too strongly.
Plan (the session's judgement, the user delegated it): (1) compute the bell's exterior radiation
properly once, offline: the project's BEM for bodies of revolution (`varimu/mics/bor.py`, its
docstrings; it solved capsules and a ribbon's baffle) on the bell's flare from `trumpet.PROFILE` as
a thin-walled horn with its mouth as the vibrating surface, giving (a) the radiation impedance at the
mouth to replace L || R and (b) the transfer from the mouth's flow to the pressure at any angle and
distance; check it against Levine & Schwinger's unflanged pipe at low ka and against a published
trumpet directivity (BYU's trumpet directivity measurements, Bellows et al.; DAGA 2021). (2) Apply
(a) in the loop (a fitted rational impedance, stable in the scheme) and (b) as the output filter for
a stated listening point (Iowa: a KM 84 at 5 ft, on axis is the assumption). (3) Re-measure Fable's
h1 excess against Benade's cup and Iowa. If the bell's BEM is too heavy, an analytic unflanged
piston (impedance and directivity) is the fallback, named as such.

## Task 4: the measured player (the flute's FL2 pattern)

`varimu/performance/` (score reader, aligner, analysis, rules) was built for the flute and is
meant for any instrument; the flute's player (`varimu/woodwind/flute_player.py`) shows the
controls side. References, all in `real instrument samples/` with READMEs:
- **`URMP trumpet/`** (CC0, extracted 2026-12-03 from the user's download, see its README): the
  URMP dataset's isolated trumpet tracks with their MIDI scores and note annotations. The best
  reference: real lyrical pieces, isolated, already aligned note by note;
- `PHENICX-Anechoic trumpet/` (dry, note annotations; academic / non-commercial use only);
- `Commons trumpet solo/` (Der gute Kamerad with a score, three Taps takes), `US Army Band bugle
  calls/`, `Philharmonia trumpet/` (articulation exercises), `Trumpet/` (the user's, see above).
Measure: tongued attacks (rise times; today's model 41-47 ms, real trumpets ~10-20 ms), slurs
(lips leading the valves), the level across phrases, vibrato (lip / jaw), note endings, variation.
Then the player: the tongue's release with pressure built behind it, slurs, dynamics within notes
(the breath line), vibrato, unsteadiness. `brass.perform` is minimal; write the trumpet's player
beside it (don't edit brass.py).

## Smaller open items

- The top is hard to start: thresholds 8.7 / 13.8 Pa/Hz at written G5 / C6 against F&T's ~7 (a
  per-register lip mass law, one value fitted per published figure: F&T's Fig. 4).
- Pitch drifts 40-70 c over a crescendo on the new lip (the player re-centres per note today).
- The cup's dips (-4 to -5 p_mouth; Adachi & Sato's -1.6): probably the horn's absolute impedance
  or the lip; check against Elliott & Bowsher 1982 if the user can fetch it.
- `trumpet_phrases.py`'s pitch check is crude on 0.12 s notes.

## Status after the second session (2026-12-03)

- **Task 1 built**: `varimu/woodwind/steepen.py` (the split: MP5 Burgers steps on w+-, SSP-RK3,
  guards), `brass.rs`'s `Steep` (within 1e-9), the region to 20 mm radius, `tests/test_steepen.py`
  (Fubini, a click on a wave vs the exact solution, Rust tube = Python tube, the linear limit, a low
  note at 25 kPa). Every check and number: TRUMPET_PLAN.md "TP3 rebuilt". Open: ~3 dB less 8-16 kHz
  on soft notes than linear (unexplained); Fig. 9's rise ~1.5x the breath late; ~10x the linear
  loop's cost.
- **Task 2 measured**: the sizzle is the lips' closure corners (not aliasing, not the collision);
  a smooth closure law cuts it 6-13 dB (TRUMPET_PLAN.md "The sizzle"). The user adopted F&T's
  S ~ x^1.5 closure (h_s 100 um): `trumpet_lab.LIP` since 2026-12-03.
- Next: the user listens (`reports/woodwind/trumpet_phrases/`, README); then task 3 (the bell's
  radiation: the on-axis shelf is the sizzle's next suspect and moves Fig. 9), then task 4.

## Status after the third session (2026-12-03)

- **Step 0** (re-measured on the smooth closure): TRUMPET_PLAN.md "Re-measured on the smooth
  closure". Fig. 9 barely moved (within ~1 kHz); whole phrases lost only 3-4 dB at 8-16 kHz.
- **Task 3 built**: `varimu/woodwind/bell.py` (the BEM: radiation from a body of revolution on
  `varimu.mics.bor`'s double layer plus a single layer; cached in `cache/woodwind/bell/` by its
  syntax tree), `radiation.py` (the horn cut at 20 mm radius, the BEM's admittance as a passive
  vector-fitted state space in the loop, the output an FIR at a stated point),
  `lips.simulate(..., radiation=)` in both engines (`brass.rs`'s `EndLoad`, within 1e-9),
  `trumpet_lab.RAD` / `blow(..., rad=)`, `--bell` in `trumpet_nl_check.py` and
  `trumpet_brassiness.py`, the `_bell` takes in `trumpet_phrases.py`, the bands in
  `trumpet_phrase_check.py`, `scripts/trumpet_bell.py` (checks, sensitivity, directivity, Fable's
  h1 test), `tests/test_bell.py` (6). Every number: TRUMPET_PLAN.md "TP6".
- Found: the bell's top on axis is 5-10 dB under the old shelf above 8 kHz (a curved wavefront),
  which brings the nonlinear takes' 4-16 kHz within a few dB of Iowa and the user's recording;
  Fable's h1 excess is not the bell; the old bell sat 1.5-9 c sharp; F&T's Fig. 9 and Iowa's own
  notes disagree 3-4x (the model sides with Iowa).
- **Adopted** (the user: "bell definitely sounds better, a more rounded sound"): `trumpet_lab.RAD`
  the default, the old-bell takes and results deleted, the slide kept (TRUMPET_PLAN.md TP6,
  "Status": the bell moves the open notes only 2-4 c and the fit's criterion is noisier than that).
- BYU's measured directivity against the BEM's (`scripts/trumpet_directivity_byu.py`): within
  0.6-1.4 dB rms in front, DI within 0.4 dB per band, 233-2085 Hz (TRUMPET_PLAN.md TP6, "The
  checks").
- **Task 4 started (the player)**: real trumpeters measured (`varimu/performance/articulation.py`,
  `scripts/trumpet_performance_measure.py`: URMP and PHENICX-Anechoic), the player built and
  calibrated (`varimu/woodwind/trumpet_player.py`, `scripts/trumpet_player_bench.py`), rendered as
  the `_player` takes; tests `tests/test_articulation.py`, `tests/test_trumpet_player.py`. Every
  number: TRUMPET_PLAN.md TP5. Open: the user listens; endings and onset settling are the lip
  model's (not the player's); then the interpretation on a score (URMP's pieces).
- The 16-24 kHz rest of the sizzle (TP3's soft notes) is the bell-independent open item.

## Fourth session (2026-12-03)

- The player adopted (the user: "sounding pretty good"): `trumpet_phrases.py` plays only
  `trumpet_player`, the old takes deleted; every take also `_plate` (the EMT 140); the lip tension
  table moved to `varimu/woodwind/trumpet_tension.py`.
- URMP's Air, Jesu and Arioso played from their scores (`varimu/performance/midi.py`, an SMF
  reader; the scores are concert pitch and have no slurs; `rules.written_trills`; a breath in a rest
  takes no extra time; `trumpet_player.LYRICAL`): `scripts/trumpet_pieces.py` ->
  `reports/woodwind/trumpet_pieces/` (README the listening guide). TRUMPET_PLAN.md TP5 "Pieces" has
  the predictions, the measurements against URMP's recordings and the options: the lip-tension table
  picks tone over pitch within +-20 c (the pieces' intonation spread 12-19 c against URMP's 9-10),
  the flute's phrasing (too much final ritard, slow breaths) against these guide-following players.

## Fifth session (2026-12-03): the door lip adopted, noisy joins

- The soft lip went to Fable (`docs/fable/HANDOFF_TRUMPET_SOFT_LIP.md`), which answered with the
  door lip (`docs/fable/TRUMPET_SOFT_LIP_FABLE.md`, `varimu/woodwind/lip_soft.py`); the user
  listened and adopts it as it is. Its section 7 from step 3 is the next work.
- The user: the note changes are "very noisy, almost clicky", URMP's "almost inaudible". Measured
  (TRUMPET_PLAN.md TP5 "Noisy joins", `scripts/trumpet_diag/join_noise.py`): ~15 dB more energy
  between the harmonics at the joins than URMP's, and 8-16 kHz bursts; mostly the player's
  coordination (valves sliding under the blown note, a 12 ms tongue gap against a ~30 ms horn
  ring-down), partly the 6 ms attack and the steepening. Part of the player's retune.

## Sixth session (2026-12-03/04): the door lip adopted, the joins retuned

Fable's section 7 from step 3, done; every number in TRUMPET_PLAN.md TP5 "The door lip adopted".

- `trumpet_lab.LIP` is the door (the two-dimensional lip kept as `LIP_2D` / `GEO_2D`, the record
  and the engine tests' fixture); `lip_soft.DOOR` / `GEO` are aliases.
- The trumpet's own breath map, `trumpet_lab.breath_pa(midi, vel, db)` (and `dynamic_of`, its
  inverse): F&T's Fig. 1 digitized (`scripts/digitize_ft1999_fig1.py`), velocity even in level
  between GC's pp and ff, mf placed by Iowa's mf - pp (8.7 dB); `trumpet_lab.DYNAMICS`.
  `brass.BREATH_OVER` is untouched (the tuba's).
- The slide -9.18 mm re GEO_2D's (`SLIDE_DOOR_M`), the tension table on a 0.00625 grid (31 of
  31, mf 4.2 c rms), both fitted on the steepened bore, frozen with the map in
  `config/woodwind/trumpet.json` (`scripts/trumpet_door_fit.py level map slide table write
  [--check]`; ~2 h in all). `trumpet_tension.table()` reads it; the old tables are gone.
- `trumpet_tension.note_health` (cycle by cycle) replaces `_note_health`; URMP re-measured with
  it (`scripts/trumpet_steadiness.py`).
- The player: the joins' coordination (`Habits.stop_s` 30 ms, `valve_margin_s` 2 ms: the pistons
  inside the tongue's stop; `tongue_release_s` 12 ms; `scripts/trumpet_join_bench.py` against URMP
  and PHENICX's dry players), an upward slur's overshoot (60 c), the intonation on the tension
  (`lip_scatter_cents` 50, `lip_wander_cents` 30). No measured trumpet valve timing exists that a
  web search could find: `brass.VALVE_*` stays provisional.
- Fable's not-run checks: `scripts/trumpet_door_checks.py`.
- **Then the wider, freer door adopted (2026-12-04, the user: "I like wide door a lot")**:
  `trumpet_lab.LIP` = `replace(LIP_DOOR, smooth_m=0.75e-3, swing_open=1.0)`, the door kept as the
  record `LIP_DOOR`; its fits are the trumpet's (`door_fit/`; the door's `door_fit_door/`), table
  31 / 31 at mf 2.2 c rms with every ff steady; the pieces rendered on it; the joins re-checked,
  the player kept. `$VARIMU_TRUMPET` remains for future variants (none now).
- Open: the ascending notes of a lip slur read unsteady; the joins are about dry players' but URMP's
  booth is the reference the user hears; the wide lip's thresholds (1.6-1.9 Pa/Hz against F&T's
  4-8); its top 6-12 dB brighter than URMP's booth recording at mf.

## Rules (CLAUDE.md's Hard rules apply; the user's standing preferences)

- Every value sourced (`web:`, a paper's table / figure, or `provisional: model knowledge (...)`).
- Predict before measuring; check against reality (recordings, papers), not self-agreement.
- A fix heard as better becomes the default; delete the worse renders (no opt-in for the old).
- Listening comparisons loudness-matched (`varimu.invented.common.finish` does -20 LUFS).
- Per feature only targeted tests (`tests/test_trumpet_lips.py`); the full suite is batched.
- Flag diminishing returns early and bring options; Fable 5.2 handoffs for hard discovery
  (`docs/fable/`, the flute's and the trumpet lip's are the models).
- Update `docs/TRUMPET_PLAN.md` as you go; CLAUDE.md's trumpet line at merge time.
