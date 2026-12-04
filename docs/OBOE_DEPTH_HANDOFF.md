# Handoff: the oboe taken apart and put back together (2026-12-03)

For a new session. The clarinet's depth work ([CLARINET_DEPTH_PLAN.md](CLARINET_DEPTH_PLAN.md)) is done to the
point of diminishing returns. The user's verdict was "miles ahead", and K. 622 plays with every note clean by the
whole-note audit. Its plan always ended "then the oboe, by the same ladder". This is that start. Read this, then:
- CLARINET_DEPTH_PLAN.md's top (Why, The parts and their references, Milestones) and its status blocks, to see what
  the method found;
- WOODWIND_PLAN.md's oboe sections ("The oboe", "The designed oboe", "The ff embouchure", "Loudness", "The low
  register's warble", "The reeds' fixes", "The reed law", "A player who listens" and "The second pass");
- docs/fable/REEDS_FINDINGS.md, the reeds' parameter table with sources: R4 and the oboe rows;
- [LISTENING_PLAYER_HANDOFF_2.md](LISTENING_PLAYER_HANDOFF_2.md), the player work, waiting behind this.

## Why the oboe now, and why this way

The oboe has real faults, not edge cases, all in its low register, on the main oboe (`oboe_design.main_oboe()`,
`config/woodwind/oboe.json`):
- C4 starts on its octave about 120 ms after the key and stays there;
- C#4 slips up to its octave 100-200 ms in;
- A#3 settles slowly from about 40 c flat;
- A#3-E4 have no soft range (mf - pp 6.4 dB against the Iowa oboe's 10.8, nothing on the four lowest notes);
- at ff A#3 doesn't speak.

The last redesign (the reed-law candidate `law6`) the user called "way worse, the notes break and squeak".

What exists to rescue it is the player's: `feedback.Player` notices a break and reopens the reed. The clarinet
showed the better order: **instrument before player**. Test each part of the instrument alone against its own
measured reference, then reassemble it. On the clarinet that found what no tuning had: the reed rolling onto the lay,
and the embouchure and breath measured in pascals. The oboe's notes are bistable (no single lever is monotone for the
attack), which is what a part that is subtly wrong produces.

Known going in (REEDS_FINDINGS.md):
- The tube is right on the first peak against the second (4.1-4.3 dB at A#3-C4; Benade's measurement of this
  Strasser, 4-5 dB).
- The low notes are blown at gamma 0.29-0.31, exactly at the reed's static flow maximum, so the reed's negative
  resistance is about 0 there: "played under the threshold, at the fold". The Iowa oboe's low notes read clean.
- With the lips on, the model's reed has lost the pressure recovery Almeida measured (R4).

That points at the reed's characteristic and the lips first, which is the rung where the clarinet moved most.

## The ladder (the clarinet's D0-D8 for the oboe; each rung ends in measures, listening files, the user's ear)

- **O0, the measures.** Reuse `varimu/woodwind/depth/` (`measures.py`: thresholds by a slow ramp up and down, onset
  kind, hysteresis, regime, periodicity, the floor between harmonics) and the whole-note audit
  (`varimu/woodwind/audit.py`, recalibrated on the user's labels in 1d1077b: the octave at -15 dB of odd harmonics up
  to A4, a `wrong_start` fault). Baseline the main oboe on its low notes, A#3-G4 at pp-ff tongued 1 s each (the
  clarinet's `notes_audit` pattern). Also rerun LISTENING_PLAYER_HANDOFF_2's step 0: its player numbers predate the
  recalibration.
- **O1, the reed alone, quasi-static.** The model's steady flow against the mouth pressure, with and without the
  lips, against Almeida, Vergez & Caussé 2007's measured curve: k_s 1.04e10 Pa/m^2, beating at 35 kPa without lips,
  the pressure recovery C_P 0.8 at S_c 4 mm^2, on the rising and falling branches. Digitize their Fig. 13, as
  `scripts/digitize_dalmont_2003.py` did for the clarinet: the PDF's vector paths, with a provenance sidecar. The
  question to settle: what do lips do to that curve? The model lowers p_M and loses the recovery; Almeida 2004
  (hal-01161130) assumes the lips change k_s and S0 separately.
- **O2, the reed alone, dynamic.** Its response to a driving pressure: resonance (2500 Hz), damping (3000 1/s),
  amplitude dependence, against Almeida et al.'s measured opening of a played double reed (image analysis; their
  2007 and ISMA 2019 papers).
- **O3, the reed on a plain cone.** The oboe's answer known on a simple tube: a conical frustum with the oboe's
  apex truncation, as the clarinet used a cylinder. Thresholds, direct or inverse onset, which register, against
  the conical-reed theory (Kergomard's and Dalmont's for cones; Colinot et al. 2021, Acta Acustica 5:33, on the
  saxophone's first register born at gamma 0.4 with its fold near 0.3). **The key experiment: does a reed on a
  cone, blown at the oboe's low-note gamma, sit at a fold?** If it does, the reed or lips are wrong, not the bore.
- **O4, the staple and the reed's volume.** Today they are a lumped volume, the one tuned value. Model them as a
  geometry (the staple's cone, the cane channel), checked alone and then on the oboe.
- **O5, the slit's turbulence.** A noise source at the reed's jet. A mouth-noise stand-in at 3 % matched Iowa pp's
  floor but doubled C4's octave starts (LISTENING_PLAYER_HANDOFF_2 step 4b): test it on the cone first.
- **O6, the lips and the airway.** Lips that move the reed together (the bite lowers the rest opening and raises
  resonance and damping), and `tract.py`, each first on the reed alone and the cone.
- **O7, the player's gestures.** Fuks & Sundberg 1996's measured oboe breath (Ob1: 3.7-4.0 kPa on Bb3 at every
  dynamic, Table A5) and attacks, in place of the rules. Then the listening player (LISTENING_PLAYER_HANDOFF_2)
  on what survives.
- **O8, assembled.** Against the main oboe on O0's measures, the phrase bench (`scripts/reed_phrases.py --inst
  oboe`), the URMP / Iowa oboes, and K. 314 (`scripts/oboe_mozart_k314.py`). Then by ear.

A part is kept only if it moves a measure toward reality or the user prefers it by ear.

## How the clarinet work ran (copy it)

- **New physics behind a switch that defaults to today's, bit for bit.** Prove it: render the same thing with the
  switch off and compare to a saved run. If it touches the reed's loop, port it to `crates/circuitsim/src/woodwind.rs`
  and test the Rust against the Python reference within 1e-9 (`tests/test_reed_rust.py`). Experiments go in
  `varimu/woodwind/depth/` or set module constants in a context manager. Variants are named, as in
  `scripts/clarinet_depth.py`'s `CLARINETS` with `use_variant`. Pool workers on Windows start fresh, so they must
  re-apply module state.
- **Every value sourced.** A datasheet, a paper with figure and table, or `provisional: ...`. Fit one unknown per
  published figure. Never tune to a sound.
- **Judge whole notes against reality.** Use the audit, Iowa (`reference.OBOE`; its pp C4-B4 file has no C#4) and
  URMP (`real instrument samples/URMP_woodwinds/`), not the attack bench's settle time alone; a candidate that
  scored better on attacks was "way worse" by ear. Check against reality, not against the model itself.
- **Options before model changes.** When a fix costs something elsewhere, bring the trade-off with numbers and
  isolating, loudness-matched listening files; the user decides. On the clarinet the reed's induced flow cured
  a squeak but broke B5 and C6, so it was not adopted.
- **A level table or tuning that depends on a switch must be keyed by it.** The clarinet's `loudness_table_name()`
  once didn't know the vent and would have overwritten the clarinet's own table.

## Pitfalls

- `oboe_design.py`'s caches are keyed on the bytes of `air.py`, `double_reed.py` and `oboe.py`. Editing any of
  them re-keys the oboe design's fits; some re-fit on next use and are slow. `air.py` also keys the clarinet, the
  chalumeau, the trumpet and the tuba. Put new oboe physics in `double_reed.py` behind switches, or in `depth/`.
- Don't edit those files while pool workers run; they re-tune or re-fit concurrently.
- `uv sync` fails on a loaded `circuitsim.pyd` (the woodwind workbench on port 8770 holds it). Stop processes by
  id, never python.exe broadly.
- Rust edits need `uv run --extra fast ...` to rebuild circuitsim; plain `uv run` keeps the stale build.
- Shell heredocs mangle patch scripts here: write them to a file with the Write tool. Always pass
  `encoding="utf-8"`.
- `air.pitch_hz` with too high a guess reads a low note's third harmonic. Use `yin_track`.

## Sources

- Local: `cache/woodwind/sources/` (clarinet papers, Pàmies-Vilà).
- REEDS_FINDINGS.md "Sources the user must fetch" lists the double-reed papers, including Vergez, Almeida,
  Caussé & Rodet 2003's parameter table and Almeida's 2006 thesis draft.
- Almeida, Vergez & Caussé 2007 is on arXiv as physics/0607011. Fetch it into `cache/woodwind/sources/oboe/`
  (ignored).
- Plitnik & Strong 1979 (the Strasser) and Fuks & Sundberg 1996 are already read and cited in WOODWIND_PLAN.md.
- Walled sources: give the user each URL alone in a code block.

## The user's rules (in force)

- Don't commit until told.
- Targeted tests only: `tests/test_oboe_design.py`, `test_oboe.py`, `test_reed_rust.py`, `test_woodwind_audit.py`,
  `test_woodwind_feedback.py`, `test_fable_reeds.py`, and new ones for new physics.
- New physics behind switches defaulting to today's, with Rust checked against the Python reference.
- Physical values with sources, never tuned to a sound.
- Judge whole notes; check against reality.
- Listening files: invented phrases that isolate the symptom, short and loudness-matched.
- Stop for the user's ear before anything becomes the default.
- A fix heard as better becomes the default, and the worse renders go.
- Fold results into a new docs/OBOE_DEPTH_PLAN.md (start it from this ladder), docs/WOODWIND_PLAN.md and
  CLAUDE.md as you go.
- Stop background tasks by their id.
