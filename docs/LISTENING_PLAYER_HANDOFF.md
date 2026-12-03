# Handoff: the player who listens (the oboe), 2026-12-03

**Picked up the same day (steps 1-4 below done as research): docs/WOODWIND_PLAN.md "The second pass"
has what was built and found (the audit as `varimu/woodwind/audit.py`, the reproduction, the levers,
`feedback.Player`, the comparison, step 4's options). What follows is the handoff as written.**

For the next session. Read this, then docs/WOODWIND_PLAN.md's last four sections ("The reed law",
"Listening tools: sweeps and the workbench", "A player who listens") and CLAUDE.md's woodwind
paragraph ("The reeds' fixes").

## The goal

A real oboist holds a low note by ear and feel: when it starts to slip (to its octave or twelfth,
into a warble, sharp or flat) they correct the embouchure within a reaction time. The model's player
is open loop: every control is a precomputed per-sample array, so a held note at one dynamic is
constant after its attack and whatever the physics does goes uncorrected. The research question
(the user's idea): does a closed-loop player make the oboe's low notes hold like a real oboe's, and
does it sound natural doing it?

## Where it stands

- **The main oboe** is `oboe_design.main_oboe()` (config/woodwind/oboe.json), with the holes' viscous
  loss on since 2026-12-03 (`double_reed.HOLE_VISCOUS` 1). The reed-law redesign (`law6`,
  reports/woodwind/oboe/reed_law/) was rejected by ear ("way worse, the notes break and squeak") and
  is NOT the oboe.
- **The hook:** `double_reed.simulate(bore, ctl, reed, player=None, player_every=480)`: every 5 ms
  `player(i, mouthpiece_so_far, knobs)` may change, from sample i on, the arrays the loop reads
  (`knobs["mouth"]` Pa, `["s0"]` the reed's rest opening = p_M / K_S, `["w2"]` (2 pi f_r)^2,
  `["damping"]`). Python reference only (~4x slower than real time); None = bit for bit as before;
  the Rust loop (`crates/circuitsim/src/woodwind.rs`, `reed_rust.py`) has no player.
- **The player:** `varimu/woodwind/feedback.py` `LipListener`: hears the last 30 ms at the staple
  (normalized autocorrelation at the note's period and at 1/2, 1/3, 1/4 of it: "note" with its cents,
  "octave", "twelfth", "lost"), acts on what it heard 60 ms ago, moves only the lip pressure (PI on
  the pitch; relax toward more pressure when off the note; 0.75-1.4 x, at most 1.5 x per s).
  `tests/test_woodwind_feedback.py` checks its ear on known tones.
- **The study:** `scripts/oboe_feedback_study.py` -> reports/woodwind/oboe/feedback/ (WAVs open loop vs
  listening, results.json). First pass: the main oboe's D4 under a lip sweep, frames off the note 38 %
  -> 23 %; `law6`'s D4 swell 6 -> 4 breaks; its held D4 / C#4 didn't break alone (they broke inside
  phrases).
- **Listening tools** (the user is experimenting with them; read their output, don't redesign them):
  the Sweep Ear Test page https://claude.ai/artifact/TQxHBHdZAXPsrqQ2Atzn2V (the user's marks: the
  artifact's db collection `marks`, read with ArtifactData `list`; sweeps by
  `scripts/oboe_sweep_listen.py`, manifest in reports/woodwind/oboe/sweeps/) and the workbench
  `scripts/woodwind_workbench.py` (http://127.0.0.1:8770; every render in
  reports/woodwind/workbench/renders.jsonl, the user's kept picks in kept.jsonl).

## What has been learned (measured 2026-12-03)

1. **Judge whole notes, not attacks.** The phrase bench (`scripts/reed_phrases.py`) scores settle
   time and the last 40 %'s median pitch; it called a much worse oboe better. Audit each note's body:
   frames > 150 c off after the first 60 ms, breaks (flips in and out), wobble (the pitch's spread on
   the note), level-gated (within 25 dB of the note's peak), several seeds, in phrases and swells, not
   only one note held at one setting. Anchor on reality: the Iowa oboe's A#3-E4 at pp / mf / ff read
   0 breaks, 1-3 c of wobble on the same audit.
2. **D4's break is to its twelfth** (+1930 c, 3 x the note) at low lip pressure (under ~9.5 kPa), not
   to the octave. **Its held pitch has two branches**: rising through 10-12 kPa 27-37 c flat, falling
   2-17 c sharp (the D4_lips sweep).
3. **The lips barely bend this model's pitch**: -2 c per kPa on D4, -7 on A#3; more breath is also
   flatter (~-9 c per 10 %). Oboists bend tens of cents with the lips. The lips are modelled as the
   reed's rest opening shrunk at the same stiffness, which also loses the staple's pressure recovery
   (docs/fable/REEDS_FINDINGS.md R4). A player can only correct with the levers the model gives it.
4. **The low notes live in a narrow window** (A#3-E4 play only at ~10-13 kPa of lip pressure; their
   regime starts at full size, an inverse bifurcation), so they have no soft range (pp ~ f) and are
   fragile; settings at a window's edge break first.
5. **Why sweeps sound synthetic** (the user: "an intense almost synth ring modulation effect" when
   lip pressure moves): measured on the sweeps, most of a lip sweep stays strictly periodic (harmonics
   only, the pitch sagging), but where the regime gives way the model goes **quasi-periodic**: A#3 at
   15-17 kPa becomes a dense comb of partials a few Hz apart around 700 / 900 Hz with 4-12 Hz level
   pulsing of -4 to -11 dB (C4 and D4 likewise at their edges) — two oscillations that don't lock,
   which is exactly a ring modulator's sound. Real reeds have such regimes too (warbles, multiphonics),
   but they are buried in noise and damped. What makes the model's clean and unnatural, the candidates:
   - almost no noise: breath turbulence 0.3 % at the mouth, **no turbulence at the reed's slit** (a real
     double reed's jet is a strong broadband source), so beating patterns are mathematically clean;
   - a one-mode reed, linear in stiffness and damping (real cane's damping grows with amplitude, the
     blades touch down softly along their length);
   - the mouth an ideal pressure source (the oboe has no airway model; the clarinet's `tract.py` exists);
   - the lips as a single number (see 3);
   - the controls themselves: a slider moves one value alone along a path no player takes (real lip
     pressure moves the opening, the stiffness, the damping and the reed's resonance together, and the
     breath answers), perfectly smooth and noise-free (no tremor or slow fluctuation), into values
     (17-22 kPa) players never hold.
   - the tone: on D4 the 4th harmonic (~1.15 kHz, near the reed's resonance) leads the fundamental by
     12-25 dB, so whatever happens near the reed's resonance is very audible.

## The user's rules for this work

- Stop for the user's ear before making anything the default; the user listens to every candidate.
- Don't commit until the user says.
- Targeted tests only; the full suite is batched.
- Physical levers only (a player's lips, breath, tongue; the reed and the tube), no DSP on the output.
- Listening files: short invented phrases that isolate the symptom (not repertoire), loudness-matched.
- Report against reality (Iowa: `varimu/woodwind/reference.py` `OBOE`; URMP's oboe parts with note
  annotations: real instrument samples/URMP_woodwinds/, README) as well as the model's own numbers.
- Fold what's learned into docs/WOODWIND_PLAN.md and CLAUDE.md as you go.

## A suggested plan (the user picks)

1. **The ear first.** Put the whole-note audit into the bench (a function, with tests, level-gated),
   and validate the player's hearing and the audit on (a) Iowa / URMP real notes (should read clean),
   (b) the renders the user said break (low_held_f_reedlaw, reports/woodwind/phrases/oboe/*_reedlaw.wav
   if still there, the sweeps' marked spans once the user has marked them).
2. **Reproduce the failures where they happen**: the cases must be the notes that break in context
   (swells, the low phrases, several finger seeds), not single held notes, which mostly hold.
3. **The player as a physiology**: what a player can sense (pitch by ear ~100 ms, a felt slip of the
   reed's vibration faster), what they can move and how fast (lip pressure, how much lip on the reed:
   damping and resonance together, breath), with physiological fluctuation in the controls. Compare
   strategies on the audit and by ear: none, pitch-hold only, regime-rescue only, both.
4. **The levers' physics** (finding 3): if the lips can't bend pitch or rescue a regime in the model,
   a player can't either. Options to bring to the user: a lip model that changes the reed's stiffness,
   damping and resonance with lip pressure together; the reed slit's turbulence noise; an airway for the
   oboe. Each is a model change: bring options with numbers, the user decides.
5. **Only then** speed: if a listening player belongs in renders, it has to move into the Rust loop.

## Commands

```sh
uv run --extra fast --extra listen python scripts/oboe_feedback_study.py [--only CASE ...] [--latency 0.06]
uv run --extra fast --extra listen python scripts/oboe_sweep_listen.py [--only NAME ...]
uv run --extra fast --extra listen python scripts/woodwind_workbench.py        # http://127.0.0.1:8770
uv run --extra fast --extra listen python scripts/reed_phrases.py --inst oboe [--tag T]
uv run --extra fast --extra listen pytest tests/test_woodwind_feedback.py tests/test_reed_rust.py tests/test_oboe_design.py -q
```
