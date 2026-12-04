# Handoff to Claude Fable 5.2: why is a real oboe so much darker than ours?

**Answered 2026-12-04: [OBOE_DARKNESS_FINDINGS.md](OBOE_DARKNESS_FINDINGS.md)** (start at its "Pick up here"). Two of
this handoff's framing facts didn't survive the audit: fact 1 ("machine-blown oboes are bright") and fact 4's last
sentence ("Grothe says real double reeds beat hard too"). The rest stands as the record of what was asked.

Written 2026-12-04 by Claude Opus 5.5 at the user's request, for Claude Fable 5.2 working in this repository
(`D:\Claude Code Projects\VST Experiments`, Windows, Claude Code). Several sessions have tested one mechanism at a time
and each was falsified. The user calls this the last-ditch try: **a fresh look at what was tried, and insight into what
wasn't.** Earlier handoffs found their answers by auditing a value against its source (the flute's jet was driven twice
as hard as measured: `docs/fable/FLUTE_TONE_FABLE.md`), not by more sweeps. Look for that kind of answer first. It is
also a legitimate answer that the model can't reach the target for a stated reason, or that the target is wrong.

## The question, measured

The main oboe's held notes at mf are 2-24 dB brighter on top than two real players. "Top" is the 4-16 kHz share of
the harmonics' power, read frame by frame: `scripts/oboe_source.py framewise_top` (64 ms frames, f0 per frame). The
user's ear has agreed with this measure on every file heard.

| note | Iowa mf | Philharmonia mf | the model (main oboe) | gap to the nearer player |
|---|---|---|---|---|
| A#3 | -45.7 | -55.7 | -22.2 | 23.5 |
| C4 | -37.3 | -44.7 | -20.3 | 17.0 |
| D4 | -32.5 | -46.7 | -26.8 | 5.7 |
| E4 | -39.1 | -45.9 | -18.6 | 20.5 |
| G4 | -33.3 | -45.2 | -20.6 | 12.7 |
| A4 | -37.3 | -48.1 | -24.1 | 13.2 |
| C5 | -26.4 | -46.7 | -24.0 | 2.4 |
| E5 | -38.6 | -55.2 | -22.6 | 16.0 |

`reports/woodwind/oboe_lips/c_band.json` (the `_fw` fields; pp / mf / ff for both players). The second target is
the dynamics: Iowa's top rises from mf to ff by +5 to +16 dB (median +12), and the model's by ~0-1 dB.

**Measure warning (found 2026-12-04, the last session):** every number written before that session reads harmonics at
one fixed f0 over ~0.6 s (`oboe_source._nasal`). A real player's pitch wanders 1-4 c, and harmonic k wanders k times as
far, so the fixed-f0 reading underread the players: Philharmonia's A#3 -71.0 fixed against -55.9 frame-wise (-52.6 by
its PSD); Iowa 1-3 dB. The models' readings are unchanged. Docs quoting "20-40 dB" or "15-25 dB between Iowa and
Philharmonia" are inflated; the table above is the corrected one.

## The facts that frame it

1. **Machine-blown oboes are bright, like the model.**
   - **Vergez et al. 2003, Fig. 12:** a cane reed in an artificial mouth, measured in the bore. It is 15-25 dB brighter
     than what Iowa needs and as bright as the model (`data/datasheets/vergez_2003_fig12.csv`; OBOE_DEPTH_PLAN.md
     "The radiation", "The source").
   - **Almeida, ISMRA 2016, Fig. 3:** a Yamaha YOB-441 oboe with a Légère synthetic reed and artificial lips, the
     mouth pressure swept, recorded near the bell, C#5 at ~533 Hz. Harmonics 3-9 (to 4.8 kHz) are as strong as or
     stronger than h1. By eye that is >= -7 dB on top, brighter than the model. (A microphone near the bell overweights
     the top.) The paper: `cache/woodwind/sources/oboe/almeida_2016_ismra85_nonstationary.pdf`.
   - **Grothe's bassoon thesis:** an artificial mouth with a glycerin lip modelled on human lips. The reed beats hard
     at every dynamic and the two-step waveform keeps its shape piano to forte; his spectra span only 24 dB.
2. **Humans are dark:** Iowa (anechoic chamber, one KM 84 at 1.52 m), Philharmonia (room undocumented), URMP's players
   (`real instrument samples/`).
3. **The recording explains ~3-5 dB, at most ~10 dB** (`scripts/oboe_room.py`, `reports/woodwind/oboe_room/README.md`,
   the last session). The model was played through the room engine as Iowa was recorded: anechoic, a KM 84 into a clean
   preamp at 1.52 m, the bell's directivity aimed 40 deg down. A deliberately extreme bound (a bigger bell aimed 75 deg
   down) takes 8-10 dB, and A#3 / C4 / E4 stay 9-14 dB above Iowa.
   **The user's ear on those takes: no darker; the low notes "still sound like a kazoo".** That is the symptom in the
   user's words: a buzzy, nasal low register, heard in every take so far, today's main oboe included.
4. **Where the model's top is made** (E0, `scripts/oboe_lips.py`): the top is made where the pressure across the reed
   sweeps through the closing pressure p_M. A massless reed fed the played staple pressure is as bright as the dynamic
   one. With a smooth pressure the flow's top follows how close the swing comes to closure: -47 to -77 dB never
   shutting, -32 to -40 grazing, -15 to -25 beating hard. The model's notes beat hard (the swing 1.4-2.4 p_M, shut
   10-14 % of the period, reopening in 0.11-0.15 ms). Grothe says real double reeds beat hard too.

## Ruled out (don't redo; each with where its numbers are)

All in `docs/OBOE_DEPTH_PLAN.md` from "The reed physics, step 0" on, with reports in `reports/woodwind/oboe_*/`.

- **The radiation path:** linear passive physics, near a passive bore's ceiling above 3 kHz; the bell's directivity
  (bor.py) is 2-3 dB.
- **The bore:** its losses, and its material (Yamamoto 2025's 3D-printed classical oboe sounds like the wooden
  original).
- **The vocal tract**, coupled in series: the bore outweighs it by 20-50 dB.
- **The breath:** 0.2-0.6 dB of top per dB.
- **The reed's settings:** its resonance and damping (within a few dB, until the pitch is captured), and its lumped
  volume (today's darkener, tuned on pitch).
- **The closure:**
  - the measured closure (Almeida 2007 Fig. 13, `double_reed.SIDE_SHARE`: 1-3 dB, and bad notes by ear);
  - smoothing cells 0.3-1.0 S0, far rounder than reality: only 2-5 dB.
- **The reed's channel:** the slit's viscosity and air inertia, the channel's walls, the staple.
- **The opening:** pinched is darker by 4-13 dB, the one lever of that size, but the low register stops speaking.
- **Harmonicity:** it gates playability, not darkness.
- **Lips:**
  - a one-sided cushion: ~2 dB;
  - a 2-DOF blade + lip: 11-14 dB darker on a cone, but as one heavy reed at ~270 Hz that captures the instrument's
    pitch;
  - L-D, a cane beam under Gazengel 2007's measured human lip: the lip freezes the blade;
  - the contact between lip and cane, swept: 1050 physical contacts -> 544 (mechanical screen) -> 15 (A#3 cone) -> 0
    (the instrument) -> 0 (the band). At kHz the lip's bulk is inertial ground, so a contact is only damping. The one
    dark corner has a lip mode near f0, and it captures the pitch (`reports/woodwind/oboe_lips/README.md` "The
    contact swept").
- **The blade's curved shape:** not modelled, but Vergez's reed *is* a real curved cane shell, and it is bright in an
  artificial mouth.
- **A human-played oboe's internal pressure:** no published measurement found (searched 2026-12-04).

## What is open (unranked; your judgement over this list)

- Something a human does that an artificial mouth doesn't: the reed wet and played-in, the lips' seal and their
  asymmetry (Almeida's machine needed different lip positions on the two blades), air leaking at the corners, the
  teeth, the player's continuous adjustments (vibrato, the "frozen sound": the model's shimmer 0.01 dB, jitter 0;
  players' 0.1-0.2 dB, ~1 c).
- Whether the comparison is fair: the real players' reeds, scrapes and dynamics against the model's mf. The model's mf
  sits at a gamma where its notes beat hard. Do players at "mf" really blow where the model's mf is?
- A gap in the reasoning above. The E0 map and Grothe's thesis pull in different directions (dark needs a swing that
  barely shuts; real reeds beat hard). Which is wrong, or how are both true?
- The target itself: Iowa and Philharmonia, two players on old recordings. Is there a third, better-documented
  reference (URMP's oboe parts are in `real instrument samples/URMP_woodwinds/`)?

## Tools (with measured costs)

- **The engine.** `varimu/woodwind/double_reed.py` (the Python reference) and `crates/circuitsim/src/woodwind.rs`
  (Rust, within 1e-9). `oboe_design.simulate(geo, ctl)` runs Rust by default, a 1.5 s note in well under a second.
  `oboe_design.main_oboe()` is the instrument (its embouchure cells, `config/woodwind/oboe.json`).
- **Hooks.** `scripts/oboe_lips.py`'s `lip_simulate_src` patches the Python reference with hooks on the reed's step.
  `lip_run(note, ...)` is a held note on the instrument (~11 s in Python). `cone_held(gamma, ...)` is A#3's reed on a
  plain cone (~12 s). `scripts/oboe_blade.py` has the beam blade, the lip contact and the funnel (`c0`-`c4`,
  `c-listen`).
- **Readers.** `oboe_source.framewise_top` is the measure. `varimu/woodwind/describe.py` and
  `scripts/sound_describe.py` read squeak / octave / warble / unpitched; they mislabel real low notes, whose upper
  harmonics outweigh h1.
- **References.** `oboe_blade.write_references` writes the listening references. `varimu/woodwind/reference.py` reads
  Iowa; Philharmonia's mp3s are in `real instrument samples/Philharmonia oboe/oboe/`.
- **Rooms and mics.** `scripts/oboe_room.py` (33 s once its rooms are cached).
- **Sources** are in `cache/woodwind/sources/oboe/`: Grothe, Gazengel, the Arundo paper, Yamamoto, Almeida 2007 and
  2016, Vergez, Colinot, Dalmont. Extract their text with
  `uv run --no-project --with pymupdf python -I <script> <pdf>`; with -I, call `sys.stdout.reconfigure(encoding="utf-8")`
  in the script, since -I ignores PYTHONIOENCODING. Walled sources: ask the user, each URL alone in a code block.

## The user's rules

- **Sources and tagging:** real sources where they exist; sweeps / fits where there are gaps. Every moved value is
  tagged with what chose it, and judged by several checks against the real players, the ear last.
- **Engine changes:** probes first. New physics goes behind switches defaulting to today's. Anything going into the
  engine needs Rust within 1e-9 of the Python reference (`tests/test_reed_rust.py`), and only after the user has
  listened.
- **Runs and tests:** targeted tests only. Time one note before estimating a sweep.
- **Commits:** none until the user says.
- **Listening files:** short (~1 s), dry, -20 LUFS (`clarinet_depth.write_wav`), each beside Iowa and Philharmonia.
- **Documentation:** fold results into `docs/OBOE_DEPTH_PLAN.md`, `docs/WOODWIND_PLAN.md` and `CLAUDE.md` as you go.
- **Patch scripts:** write them with the Write tool, with `encoding="utf-8"` on every read / write. Never run
  `ruff --fix` on a computed file list.

## What to hand back

`docs/fable/OBOE_DARKNESS_FINDINGS.md`:
- your hypotheses ranked, each with the evidence for and against;
- the cheap decisive experiments you ran and their numbers;
- what you would build, written so a later Opus session can build it from the doc alone (a `HANDOFF_*_ADOPT.md` if a
  candidate is ready for the user's ear);
- listening files for the user.

If your answer is "it can't be reached in this model, because ...", say exactly why and what measurement would settle
it.
