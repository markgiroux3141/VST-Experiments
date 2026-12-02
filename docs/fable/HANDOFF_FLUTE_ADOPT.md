# Handoff to Claude Opus 5.5: put the flute's new tone into the main project

Written 2026-12-02 by Claude Fable 5.2 at the user's request. The discovery is done and the user
has heard the result. This is the build: make the prototype the main flute, then replace its
hand-made parts with proper ones. Everything you need is in this file and the two it points to.

## Where things stand

- The diagnosis and all numbers: `docs/fable/FLUTE_TONE_FABLE.md` (read "The answer", section 7
  and section 4). The listening guide: `reports/woodwind/fable/flute_tone/README.md`.
- **The user's verdict (2026-12-02):** on the old jet the soft note "sounds awful" and the loud
  one "the best", which confirmed the diagnosis. The take `sarabande_ern_level2` is "sounding
  really good", and they said "let's definitely get what we've done into the main project".
  So the take is approved as the new starting point. It is not finished.
- Nothing is committed. No default changed. The prototype lives in `varimu/woodwind/fable/`,
  `scripts/fable_flute_*.py`, `tests/test_fable_flute_tone.py` and
  `reports/woodwind/fable/flute_tone/`.
- The loud end is settled in `FLUTE_TONE_FABLE.md` section 8, and step 6 below builds it. The
  jet's frequency-dependent growth was tried and dropped. The dynamic's lever is a scale on the
  jet's drive. A prototype take, `sarabande_ern_width`, awaits the user's ear.

## What the approved take is

`sarabande_ern_level2` is the unchanged player, score, seed and timing on:

| what | value | was |
|---|---|---|
| `jet.ALPHA_I_H` | 0.195 | 0.4 |
| `jet.DELTA_D_SCALE` | 2.25 | 1.0 |
| `jet.B_OVER_H` | 0.75 | 1.3 |
| `jet.ETA_SAT` | 0 (off) | 1.5 |
| `jet.JET_NOISE`, `JET_NOISE_HZ` | 0.008, 1500 (two poles, pulsed) | 0.06, 700 |
| the position turbulence (`turb`) | 0.0005 b | 0.003 b |
| cells | `reports/woodwind/fable/flute_tone/search_ern_pp_level3.json` | `search_v8` |
| register floors | `reports/woodwind/fable/flute_tone/floors_search_ern_pp_level3.json` | `player/register_floor.json` |
| the line's breath | from the cells, up to 2.2 x (as the "now" profile) | the same |

Sources for the constants (put them in the comments, the project's first hard rule):
- 0.195 and 2.25: Ernoult's thesis 2016, s. 7.2.2 and Fig. 7.3 (this jet-drive model fitted to a
  recorder's measured amplitudes: provisional for a flute's lips). De la Cuadra's thesis 2005,
  Figs 2.17b and 4.11, gives 0.20-0.25 at the flute's Strouhal number.
- The noise: `design: fitted` to the median of Iowa and TinySOL at pp and mf
  (`scripts/fable_flute_noise.py --grid flux_fine`: 4.4 dB rms over six notes).
- The cells: `design: searched` (`scripts/fable_flute_search.py`), C4-F4 swapped in by hand
  from a second choice. Step 3 replaces them.

The exact render command is in the listening guide's "Reproduce" block.

## The steps, in order

Do step 1 and stop for the user to listen before going on. Each later step has a check. The
measures are in `varimu/woodwind/fable/tone.py`. `scripts/fable_flute_notes.py` reads a take
note by note beside Goff's recording and is the main check throughout.

### 1. Make the approved take the main flute

- Set the constants above as `jet.py`'s defaults. Keep each constant's history in its comment,
  as the file does now.
- `scripts/flute_embouchure.py` `GLOBAL`: the same constants and `turb` 0.0005, so searches run
  on the jet that is played.
- Cells and floors: the flute should not depend on files under `reports/`. Freeze the cells,
  the floors and the jet's constants into `config/woodwind/flute.json` with a loader in
  `flute.py`, as `config/woodwind/oboe.json` and `oboe_design.main_oboe()` do. FLUTE_PLAN.md
  already planned this.
- `scripts/flute_play.py`: the default tone plays the frozen flute. The user's standing rule is
  that a fix heard as better becomes the default and the worse renders go, with no opt-in for
  the old. Remove the "now" (tone round) profile and its renders. Ask the user before removing
  "b", which they once preferred.
- Rust: no change. `flute.rs` already takes `alpha_i_h` and `delta_d_scale`.
- **Check:** `flute_play.py --piece sarabande` must measure as `sarabande_ern_level2` does in
  `scripts/fable_flute_notes.py`: harmonics above 3 kHz -46 / -48 / -50 / -43 dB per register,
  level against pitch +5.9 dB per octave, brightness against level +0.6 dB per dB, tuning 6.3
  cents sd, no note off by more than 35 cents. The render should be the same audio.
- **Tests:** `tests/test_flute.py`'s jet tests (G4, A5, C4, the front, the sealing tongue) run
  on the defaults and may need their figures re-measured. `tests/test_performance.py`'s floor
  tests read the floors' file. `tests/test_flute_rust.py` should pass as it is. Run only
  `tests/test_flute*.py`, `tests/test_performance.py`, `tests/test_fable_flute_tone.py`.

### 2. Move the measures into the project

- `varimu/woodwind/fable/tone.py` becomes the flute's tone measure (a name without "fable").
  Keep its tests.
- Keep `fable_flute_notes.py`, `fable_flute_survey.py`, `fable_flute_levers.py` and
  `fable_flute_attacks.py` as the flute's checks, renamed. `flute_passage_check.py` overlaps
  with the first: fold one into the other.
- The lever sweep is the guard against the old fault. Add a test: on three notes, the player's
  dynamic at +4 dB must measure brighter above 3 kHz than at -4 dB.

### 3. A proper search (replaces the hand-merged cells)

The old cost chose over-driven cells. `flute_embouchure.choose` needs:
- **A level line.** Each dynamic has a target level per note: a line through C5 rising with
  pitch. The user chose the nearly level take over the rising one, so aim for +4 to +6 dB per
  octave (Goff plays -0.7, single notes +6). `fable_flute_search.level_chooser` is a first
  version: 80 mPa at C5, +4 dB per octave, 1.5 dB of cost per dB off.
- **A hiss term**: cost per dB that a cell's noise above 4 kHz sits over the target's. Without
  it the level line picks wide lip openings for the low notes, which the user heard as "very
  breathy". Measure the noise on `tone.NOISE_BANDS` (five bands), not the search's four wide
  ones.
- **Speech by dynamic.** Real flutes' rise from 5 % to 70 % of the fundamental
  (`reports/woodwind/fable/flute_tone/attacks.json`): about 50 periods at pp, 30 at mf, 20 at
  ff. The old cost asked every note for 25 periods from the breath's start, which is a loud
  note's speech and is what drove the jet's gain up.
- **Start over the note before.** Score a cell on a two-note phrase, as
  `flute_register_floor.py` plays it. The approved take has 11 notes with a faint octave below
  and C5-F#5 speaking in about 120 ms. Both come from choosing cells from silence.
- **Tone on harmonics to 16 kHz**: add `above_3k_db` and `upper_re_body_db` to the h1-h8
  distance. Drop the four wide bands.
- **The grid.** Wide enough for soft and loud: breath 0.6-2.2 x Fletcher's median, W / h down
  to 3. On this jet a wide lip opening is the loud, fast, breathy cell and a narrow one the
  clear, quiet, slow one. The low register needs the clear one.
- **Targets**: one cell set per dynamic, pp and mf, each against its own consensus and level
  line (Iowa's steps: mf is 10.6 dB over pp, ff 1.7 dB over mf). This jet reaches the pp
  consensus well (6.0 dB rms) and the mf one poorly (10.7): step 6 is for that. Don't force it
  with breath.
- **Check** on the Sarabande and Bourrée: no note above -25 dB on `sub_db`; rise times inside
  the real ranges; level against pitch +4 to +6 dB per octave; brightness against level >= 0
  in both pieces (the Bourrée is -0.4 on the approved take); D4's noise above 4 kHz within 5 dB
  of the reference (it is 8 to 12 over now).

### 4. The player

- **A dynamic picks a blend of cells** (pp to mf, the oboe's pattern), in place of
  `dynamic_scales`' equal scaling of breath and lip opening. That scaling was the mechanism of
  the old fault.
- **A piece has a base dynamic.** The Sarabande is p to mp. The style or the score says so.
- **Wider dynamics.** Note levels within a pitch vary 1.4 dB sd on the approved take, Goff's
  3.1. Soft notes are no longer harsh, so the phrase arch can be deeper.
- **Hold the pitch with the coverage** as the breath changes. Each cell carries its
  `cents_per_mm`. `fable_flute_ab.py --only tuned` shows it working on eight of nine notes. A
  soft low note needs a second lever (a little more breath or a shorter jet).
- **Check:** `fable_flute_notes.py`: brightness against level between 0 and +2 dB per dB;
  level sd toward 3 dB; tuning sd under 10 cents.

### 5. Noise per dynamic, and the vibrato

- Refit the breath noise at pp and mf with `fable_flute_noise.py` on the new cells. Known
  misses: D4 too breathy, A5 and up 6 to 8 dB too dry above 2 kHz.
- The loud note of a soft / medium / loud triple is breathier than a real flute's by about a
  half again (10 to 14 dB of hiss over 8 dB of dynamic. Iowa: 8 to 13 dB over 12). Check it
  after the blend.
- Vibrato: on the approved take it measures 5.1 cents with h1 / h2 / h3 moving 0.63 / 1.74 /
  1.89 dB (Goff: 5.3 cents, 0.90 / 1.68 / 1.78). Only h1 is short. Recalibrate the breath swing
  after step 4. If h1 stays short, add the lips to the vibrato as the oboe's does.

### 6. The dynamic on the jet's drive (after the user has heard `sarabande_ern_width`)

`FLUTE_TONE_FABLE.md` section 8 has the measurements. On the measured growth the cells are a
soft flute. The mf and ff colours, fast speech and a real dynamic range all come from one
lever the model lacked: a scale on the jet's source that leaves the growth along the jet alone
(physically, how much of the hole's width the jet covers, and the flute's absolute loop gain).

- **Engine:** a per-sample control `JetControls.drive` (default ones) multiplying `dp_src` in
  `jet.simulate` and in `flute.rs` (one more column in the per-sample array). Test: a constant
  drive x equals `DELTA_D_SCALE` times x. `varimu/woodwind/fable/jetfreq.py` is the prototype:
  it patches `jet.simulate`'s source, and agrees with the Rust engine to 1.5e-14.
- **Search:** add x as a grid axis, 0.7 to 2.8. pp cells sit near x 1 and mf cells near 2 to
  2.8, where the mf consensus is met to 3.6 dB rms on h1-h8 (it was 10.7 at x 1).
- **Player:** the interpretation's dynamic moves x (`fable_flute_play.py --rule width`,
  `width_controls`). The coverage holds the pitch from a table of each note's pitch against x
  (`fable_flute_width.py --pitch-table`). This replaces step 4's blend for the dynamic's main
  part: blend the pp and mf cells' other values (aim, jet length, breath) along the same x.
- **Known from the prototype take:** the dynamics widen (2.2 dB sd, was 1.4), brightness
  follows level at +1.5 dB per dB, tuning 4.8 cents sd. The balance tilts back to +7.7 dB per
  octave, so x per note must follow the level line. The vibrato moves h3 half as much: retune
  it.
- **A bug to fix on the way:** `jet.simulate`'s Python loop raises `OverflowError` at
  `math.cosh(arg)` with the pulsed flux noise when a tongue throttles the jet. Clamp the
  argument (`jetfreq.COSH`). The Rust loop is unaffected.
- If the user prefers the approved take's steadier colour, keep x as a smaller part of the
  dynamic. Ask them after they have heard both.

### 7. Records

- `docs/FLUTE_PLAN.md`: a status block for this round (the diagnosis in three lines, what was
  adopted, what is open).
- `CLAUDE.md`'s flute paragraph: the same, short.
- `reports/woodwind/flute/player/README.md`: the listening guide for the new renders.
- The note endings ("the notes stop pretty abruptly") are still parked for after the tone.

## Ground rules

- Commit only when the user asks. The working tree holds uncommitted work from several
  sessions.
- Every value carries a source. Tuned values say `design:` or `fitted:`.
- `uv run --extra fast --extra listen python ...` with `OPENBLAS_NUM_THREADS=1`. Pools of 6
  workers or fewer. Never the full test suite.
- Write patch scripts with the file-writing tool. A shell heredoc turns `\\n` into a real
  newline and the patch then matches nothing, silently. It happened twice in this work.
- A `--reuse` run of a search must restore the saved run's jet constants before it re-runs any
  cell (`fable_flute_search.py` does). Without that the coverage tuning runs on the defaults.
- `fable_flute_floor.py` takes a note's floor as the bottom of the longest run of breaths that
  hold. On a grid up to 2.2 x some notes also leave their register at the top. That is a
  ceiling, and the flute's own floor script reads it as "no floor".
- The user listens to whole passages through the plate, against Goff. Give them the passage
  and one line on what changed. Loudness-match every comparison.

## What not to do

- Don't tune held notes at one dynamic on h1-h8. That is how the numbers improved while the
  sound got worse.
- Don't raise the breath or the aim to get the octave harmonic. Cells at 2.2 x sit on the
  octave jump.
- Don't bring `ETA_SAT` back. It clips a symptom of too much growth.
