# The oboe's reed and mouth in depth: handoff (2026-12-03)

For the next session. The user's decision, after the oboe depth work so far: **pivot from patching to
physics.** The main oboe is far too bright ("a real oboe has a much softer, subdued sound"), it needs
many per-note patches, and the user suspects something fundamental is missing in the reed and mouth.
The clarinet got better when its reed and embouchure were simulated more deeply (the reed rolling onto
the lay, Dalmont's measured embouchure, players' measured pressures: the user, "miles ahead"). Do the same
for the oboe, at least to that depth, so that problems patched today go away by themselves.

Read first: [OBOE_DEPTH_PLAN.md](OBOE_DEPTH_PLAN.md) (everything so far: O0, O1, O3, the user's ear,
the describer, Option 1 adopted), [CLARINET_DEPTH_PLAN.md](CLARINET_DEPTH_PLAN.md)'s top and its "Status"
blocks (the method that worked), and `varimu/woodwind/double_reed.py`'s docstring (the reed law).

## Where it stands

- **The main oboe** (`config/woodwind/oboe.json`, `oboe_design.main_oboe()`) plays per-note reed
  openings since 2026-12-03 (`reed.opens`, `Oboe.reed_opens`: the reed's stiffness k_s = the note's mf
  beating pressure / its opening), seven notes' pitch pulled back with the lips (the reed's resonance).
  Low single notes pp-ff: 0 of 180 takes faulted (the old main 16); phrase bench 70 of 688 notes bad (151).
- **Its gaps, measured** (`scripts/oboe_option1.py screen` against Iowa MIS): the low register at mf
  **+13-15 dB over Iowa above 4 kHz** (bands 50-1.5k / 1.5-4k / 4-8k / 8-16k: ~0 / +2 / +13.5 / +14.6 dB),
  at ff only +4 / +8; mf - pp 4.6 dB (Iowa 10.8); A#3 has no dynamics at all (Ob1's breath is equal at pp
  and mf and it has no soft embouchure: its pp is its mf to the sample); tuning 12.7 c rms at mf (A#3 -20,
  C#4 / F4 / G#4 12-18 flat); short tongued notes scoop; D#4 / E4 pp thin; D5 blips; G4 -> G5 lands on D5
  (a tube fault).
- **What is physics and what is a patch**: the reed's static law matches Almeida, Vergez & Causse 2007's
  measured reed (O1; Fig. 13 digitized, `data/datasheets/almeida_2007_fig13.csv`); everything else at the
  reed is fitted or searched: each note's reed resonance, damping, beating pressure, closure smoothing
  (embouchure cells found where the note speaks), and the per-note openings (chosen to avoid faults).
  Some of these may be compensating for missing physics.
- **What the real reed does that ours doesn't** (O1): it closes gradually and never seals (a leak of
  ~0.025 l/s, 8-9 %); ours seals, smoothed by a provisional 0.1 x S0. The staple's pressure recovery is
  one fitted coefficient (C_P 0.8 at S_c 4 mm^2). The lips are a shrunk slit plus a damping number.

## The ladder (agreed with the user; each part alone against its reference, then on the plain cone, then in the instrument)

New physics behind switches defaulting to today's, in `double_reed.py` and `crates/circuitsim/src/
woodwind.rs` both, the Rust loop within 1e-9 of the Python reference (`tests/test_reed_rust.py`). Each
step judged on: the tone against Iowa (bands, above all over 4 kHz, at mf and ff), mf - pp, the audit and
the describer (`scripts/oboe_option1.py screen` and `phrases`), then the user's ear on short isolating
phrases. A part is kept only if it moves a measure toward reality or the user prefers it.

0. **Sensitivity check first (~1 h).** Do the closure parameters we already have (`double_reed.SMOOTH_S`,
   `RECOVERY_FLOOR`, a leak) move the brightness over 4 kHz by many dB, on the cone (`depth.double`) and
   on the instrument? If not, the brightness comes from elsewhere (the tone holes' radiation, the bell,
   or the comparison: our pressure at 1 m against Iowa's KM 84 at 5 ft) and step 1 isn't first.
1. **The closure**: the blades closing gradually (tip first, the sides leaking), fitted to Fig. 13's
   markers near closing, as the clarinet's `air.REED_ROLL` was fitted to Dalmont 2003's Fig. 8.
2. **The channel and the staple**: the flow's separation and pressure loss from geometry (Vergez,
   Almeida, Causse & Rodet 2003, Acta Acustica, on the aerodynamic losses in the double reed's
   embouchure) in place of one coefficient.
3. **The reed's dynamics**: resonance, damping and their amplitude dependence for a played reed
   (Almeida et al.'s image analysis of the reed's opening: walled, ask the user), in place of the
   searched per-note values.
4. **The lips**: coverage and damping as a contact; where soft playing lives. An oboist's lesson (Aaron
   Broy, OBOE_DEPTH_PLAN.md "Next, the soft range"): soft = the air kept fast (the mouth pressure up;
   Fuks & Sundberg also measure it nearly constant) and the lips rolling in to cushion the reed from the
   corners, not biting.
5. **Turbulence at the reed's slit** (neither reed has it; part of why sweeps sound synthetic,
   docs/LISTENING_PLAYER_HANDOFF.md).
6. **The airway**: the clarinet's vocal tract (`varimu/woodwind/tract.py`, Fritz & Wolfe 2005).
7. **Re-search the embouchures and openings on the new reed**, see which patches are no longer needed,
   then the user listens. If the soft range is still short, its own work (Broy's) on top.
   **The tool for it (slotted 2026-12-04, the user's call): [DIFFERENTIABLE_TUNING_PLAN.md](DIFFERENTIABLE_TUNING_PLAN.md).**
   RT0 (the smooth tube fit: poles, not picked peaks; aims A#3-D4's f2/f1 at ~2.007, O3's stretch) and RT1-RT3
   (harmonic balance + continuation on the reed as it stands after steps 1-6; RT3 asks whether *any* physically
   bounded reed and lips hold the low notes' first register alone from pp to ff) come here, replacing
   `find_slots`' grid; RT4 only if RT3 says yes. Not before: the solver re-implements the reed's equations, so
   it waits until steps 2-6 have settled them. RT4's tone term (harmonics against Iowa) must stay inside sourced
   physical bounds, or it is tuning to a sound.

## Tools (all built)

- `varimu/woodwind/depth/double.py`: the reed alone (`static_curve`, `drive`), the plain cone at the
  oboe's taper and truncation (`oboe_cone`, `cone`), `run`, `lsa`, `staircase`; `engine_double(r)` sets the
  reed's module constants for a run. `scripts/oboe_depth.py o0|o1|o3|harm|probe|tone|listen`.
- `scripts/oboe_option1.py`: `screen` (every chart note pp-ff x seeds: faults, words, mf pitch, mf - pp,
  tone vs Iowa; ~1 min), `opening`, `converge` (the tube re-fit stalls on the main oboe: its embouchures
  were searched on it), `lips`, `phrases` (reads `reed_phrases.py --inst oboe --tag T` renders),
  `retongue`. Candidates are configs played with `$VARIMU_OBOE=<path>`.
- `varimu/woodwind/describe.py` + `scripts/sound_describe.py [DIR] [--plots] [--real]`: a note in the
  ear's words (squeak, octave, warble, in-between, off-pitch, note, slow), for screening renders between
  listens; anchored on Iowa; the user's ear is the final check (memory: screen-renders-by-describer).
- `ReedControls.k_s_pa_m2` (the reed's stiffness per sample, both engines), `double_reed.perform(...,
  reed_ks=)`.

## Rules (the user's) and gotchas

- Don't commit until the user says (everything since commit 4c581bd is uncommitted: ask at the start
  whether to commit it as a checkpoint). Targeted tests only. Physical values with sources, never tuned
  to a sound; judge whole notes and check against reality, not the model itself; instrument before
  player. Sources behind logins: give the user the URLs, each alone in a code block. Fold results into
  OBOE_DEPTH_PLAN.md, WOODWIND_PLAN.md and CLAUDE.md as you go. Stop background tasks by their id.
- A fix the user hears as better becomes the default; delete the worse renders (memory:
  fold-fixes-into-main). Listening files: short invented phrases that isolate the symptom, dry, loudness
  matched.
- Editing `double_reed.py` or `air.py` re-keys the oboe design's caches (`Oboe.key`): cached fits recompute
  on next use. After a Rust edit, run with `uv run --extra fast ...` (plain `uv run` keeps a stale build).
- `cargo clippy --all-targets` fails on an older line in `noise.rs` (a newer clippy rule), not ours.
