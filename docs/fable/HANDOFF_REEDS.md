# Handoff to Claude Fable 5.2: why the oboe and the clarinet struggle to get their notes out

Written 2026-12-02 by Claude Opus 5.5 at the user's request, for Claude Fable 5.2 working in this
repository (`d:\Claude Code Projects\VST Experiments`, Windows, Claude Code). The user hears a
couple of fluttery low notes on the oboe, and a clarinet that "sounds like the player is
struggling to get some of the notes out". The cheap checks are done (below); what is left is
physics that resisted several tries. This replaces `HANDOFF_WOODWINDS_STRINGS.md`'s F1 and F3 for
the reeds (that file predates the designed clarinet, the dynamic range work and the warble fix;
its F2, the brass lips, and F4, the violin, stand for other sessions).

The flute went through the same kind of handoff (`docs/fable/FLUTE_TONE_FABLE.md`,
`HANDOFF_FLUTE_ADOPT.md`): the key finding there was a parameter far outside its measured range
(the jet driven twice as hard as measured on soft notes), found by auditing values against
sources rather than by more sweeps. Expect the same here, and look for it first.

## Read first

1. `CLAUDE.md`: **Hard rules**, **Conventions**, and the woodwind paragraphs ("Woodwinds played
   by their fingers" through "The low register's warble").
2. `docs/WOODWIND_PLAN.md`: "The clarinet", "Tone", "Mozart's K. 622 on it" (the clarion's
   attacks, the vocal tract, the reed), "The tongue's release", "Designing the register vent",
   "Crossing the break"; "The oboe", "The designed oboe" (both sessions), "The main oboe", "The ff
   embouchure", "Dynamics within a note", "Loudness", "The low register's warble".
3. `reports/woodwind/phrases/README.md` and its WAVs: **the test bench for this handoff** (below).
4. Code: `varimu/woodwind/air.py` (the 1D bore, holes, the single beating reed, the optional vocal
   tract, the player), `double_reed.py` (Almeida, Vergez & Caussé 2007's double reed), `clarinet.py`
   (the designed clarinet: four switched register vents), `oboe_design.py` (the main oboe: its tube,
   embouchure per note and dynamic, `input_impedance` on the engine's grid), `loudness.py`,
   `dynamics.py`, `tract.py`, `reed_rust.py`, `crates/circuitsim/src/woodwind.rs`.

## What you have that the last handoff didn't

- **The engines in Rust** (2026-12-02): `clarinet.simulate(..., engine="rust")` and
  `oboe_design.simulate(..., engine="rust")` are the defaults, ~16x the Python loops (a phrase at
  ~0.2x real time; the Python references `air.simulate` / `double_reed.simulate` within 1e-9 of
  each output's peak, `tests/test_reed_rust.py`). A grid of 1000 half-second notes is ~2 min on
  6 workers. Sweeps are cheap now: use them to test hypotheses, not to search blindly.
- **A test bench**: `scripts/reed_phrases.py --inst clarinet|oboe [--only PHRASE ...] [--dyn ...]
  [--seeds ...] [--tag NAME] [--no-audio]` renders short phrases each built to expose one way of
  struggling and measures every note's arrival from its key (settle time, ms in a wrong regime,
  steady pitch). Today's numbers are `reports/woodwind/phrases/<inst>/measures.json`. Judge every
  change on it, with a `--tag`, and keep its WAVs for the user.
- `scripts/clarinet_margin_study.py` (single notes from silence against the Iowa notes, the same
  measures) and `scripts/clarinet_attack_modes.py`.

## The cheap checks already done (2026-12-02) [measured]

- **The clarinet's breath margin is not the cause.** The loudness law puts pp at 1.00-1.04x each
  note's tongued speaking threshold (players: piano at ~1.1-1.35x, Pamies-Vila et al. 2018), but
  from silence every note speaks at every dynamic, and a 1.1x floor buys ~4 ms in the clarion
  for 6 dB of pp (`reports/woodwind/clarinet/margin.json`).
- **The clarinet's squeaks on slurs down across the break are the fingers**, not the tube: C5 ->
  F4, B4 -> E4, E5 -> G4 land on the lower note's twelfth and stay, but with every control moving
  at once they land. The register key is still open for a few ms after the fingers lift (the
  intermediate fingering is the lower note's twelfth), and the third regime holds once the vent
  shuts. A practised thumb (a scratch copy of `air.perform`'s finger moves: the register key
  opens after the fingers have landed going up and shuts first going down, the fingers lifting
  once it is 70 % shut) cuts these from 23 of 96 slurs to 7, and to 5 with the fingers waiting
  until the vent is fully shut; nothing else in the phrases moves. That part is the player
  layer's, not yours. **The last 5 are yours (R3b below)**: the twelfth survives on a fingering
  with no vent open at all.
- **The parameter audit so far** (yours to complete and source):
  - the clarinet's reed is "provisional: typical values" (Chaigne & Kergomard 2016 ch. 9; Dalmont
    et al. 2003): H0 0.4 mm, p_M 4 kPa, 2.5 kHz; `REED_DAMPING_S` 6000/s (Q 2.6) was **chosen by
    ear** from three candidates. With p_M 4 kPa the mf mouth pressure is ~2.0 kPa; Li, Almeida,
    Smith & Wolfe 2016 (JASA 139, 825) measured ~2.5 kPa at the release and ~3 kPa steady on an
    expert's clarion C5, Fuks & Sundberg 1999 2.3-6.4 kPa pp-ff. So either p_M is low or the
    model plays at a higher gamma than players do.
  - the clarinet's tongue lets go 12 ms after the key, before the 15 ms breath build has finished;
    Li et al. 2016: the pressure is built 100-150 ms before the release.
  - **the oboe's tone holes have no viscous chimney loss.** `double_reed.simulate` has no
    `HOLE_VISCOUS` term [code]. On the clarinet the same omission left the vented first resonance
    10-13 dB too strong against UNSW's measured impedance, and adding it (`air.HOLE_VISCOUS = 1`,
    the boundary layer's sqrt(f) resistance) made the clarion speak faster and B5 speak
    (WOODWIND_PLAN.md "The clarion's attacks, measured"). Whether the oboe's chimneys need it is
    unmeasured. The designed oboe's holes moved up to 43 % wider, so its low resonances may be
    too strong in the same way.
  - the oboe's soft embouchure damps the lips at 12000-20000/s (Q < 1); its low notes' lips were
    picked by search (3000-6000/s, "design: optimized"). No measured double reed with lips is
    behind either; Almeida et al.'s measured reed has no lips at all.

## The problems

### R1. The oboe's low register: every attack wobbles, re-attacks flip an octave (first)

**What the user hears:** "fluttery low notes". `reed_phrases.py --inst oboe`'s `low_tongued` and
`low_held` [measured, today]:
- A#3, B3 and C4 settle 65-150 ms after the key at every dynamic, tongued or from silence, the
  pitch wandering within ~30-150 c until then (the slurred chromatic line settles in 12 ms: the
  attack is the problem, not the note);
- the 2nd or 3rd re-attack of a repeated A#3 / B3 / C4 (and C#4 at pp / mf) jumps an octave up,
  ~40 c flat, and stays; C4 at mp starts in the octave from silence;
- D4 53-62 ms. Real oboes rise from -20 to -3 dB in 20-60 ms (the Iowa MIS oboe; WOODWIND_PLAN.md
  "The low register's warble").

**Tried** [docs]: embouchure searches per note and dynamic (fixed C#4-G4's burble from 200-850 ms
to 50-175 ms, but no embouchure passed every dynamic for A#3 and C4; B3's searched cell broke tongued
runs at ff); the attack's overshoot behind the tongue (0 / 490 / 1000 Pa), its fall (0.05 / 0.25 s)
and the tongue's release (4 / 15 ms) move the median 150-450 ms without fixing it; the tube is not
the obvious cause (C#4's resonances like its neighbours'). The model's oboe starts at an inverse
bifurcation on every note (it jumps to full size; quiet only on a lower branch once sounding:
WOODWIND_PLAN.md "Loudness"), as Dalmont et al. (Forum Acusticum 2023) say a conical bore's low
register does.

**Questions:** Why does the oscillation take 4-7 periods longer to settle than a real oboe's on
these notes, and what in the model (not the embouchure search) would fix it? Candidates to rank and
test: the holes' missing viscous loss (above: the cheapest test; note it moves the tuning, so
re-check pitch); the double reed's flow law near closure and the closure smoothing; the reed's
volume as one lump; the bore's Z1 / Z2 inharmonicity on these fingerings (`oboe_design.input_impedance`,
`passive_table`); the tongue's release on a double reed (Almeida et al.'s tonguing work is on the
clarinet). Why do the re-attacks find the octave (the tube still ringing when the tongue lets go?
the breath's overshoot on a re-attack?).

### R2. The oboe's second register and its octave slurs

`mid_tongued_scale` and `octave_slurs` [measured]: tongued C#5, D5, F#5, G#5 pass through the
octave below for 20-118 ms (worst at pp and f); the slur G4 -> G5 lands ~670 c off at mp-f, both
finger seeds; D5 from D4 spends 50 ms in the low regime. Known [docs]: the design tuned the low
notes' harmonics onto resonances, which also holds the second register's octave-below regime up
(D5's |Z(3f/2)| / |Z(f)| 0.34 -> 0.57); an opt-in residual on |Z| at f/2 and 3f/2 fixed D5's
transition (65 -> 34 ms) but broke other notes, and the tube fit is stuck (cost ~1850, variables at
bounds, steps of 1e-6: residuals from picked peaks are non-smooth). `HANDOFF_WOODWINDS_STRINGS.md`
F1 (a playability solver from the impedance: thresholds, harmonic balance, stability, coexisting
regimes) is the general tool; its validation cases still apply. Build as much of it as R1-R2 need,
not more.

### R3. The clarinet's clarion attack

`margin.json` and `reed_phrases.py --inst clarinet` [measured]: the clarion reaches pitch 22-31 ms
after its first sound (the Iowa clarion at mf ~6 ms, at pp ~28 ms), with the vented first
resonance -10 to -13 dB re the fundamental in the first 30 ms (Iowa ~-22 to -24 dB at mf / pp); the
lowest clarion notes are slower: B4 after G4 64-66 ms with ~40 ms in the low regime, C4 -> G5 slurred
59-72 ms. The earlier measurement [docs]: the note grows at 285-360 dB/s in its exponential stage
against real 470-730 dB/s (C#5 469, E5 523, F5 571, A5 732), while the first mode grows alike. The
designed register vents (WOODWIND_PLAN.md "Designing the register vent") cleaned the regime after
~30 ms; the start is what is left.

**Tried and ruled out, each measured** [docs]: the tube (its impedance matches UNSW's within
0.1-1.5 dB on the vented first peaks), an untuned vocal tract, the reed's resonance and damping over
1.5-3 kHz x Q 1.7-6, the swept flow, the closing pressure, gentler / slower / sealing tongues (a
slow smooth seal kills the kick but makes notes 34-130 ms late), a harder breath (helps, but the
first mode grows as much). Measured to work but not adopted: a vocal tract tuned 50-85 Hz above
the note (Chen, Smith & Wolfe 2009) gives the real growth margins on E5-A5, but pulls the pitch,
works in a narrow band, and the engine holds one tract per run.

**Questions:** what physical difference between this one-mode reed on a cylinder and a real
clarinet makes the real note grow ~2x faster from the tongue's release? Rank: p_M / the operating
gamma (the audit above); a distributed reed rolling onto the lay (the one-mode reed's effective
mass and stiffness are wrong for the transient even where its steady state fits); a vocal tract
retuned per note (then: how strong a tract resonance is real, since Story's "ee" may be several
times too resonant against Fritz & Wolfe's players); the tongue's contact as Almeida et al. measured
it. For each: the predicted change in growth rate and first-mode level, then the test.

### R3b. The clarinet's twelfth that survives without its vent

On a slur down from the clarion (B4 -> E4, E5 -> G4, C5 -> F4, written), even with the register
vent shut before any finger lifts, 5 of 96 takes stay on the lower fingering's third regime (the
fundamental ~60 dB under the third harmonic) [measured: `reed_phrases.py`'s `break_down_slurred`
with the scratch thumb rule above, four finger seeds, p and mf]. With every control moving at once
they land. So the third regime of a no-vent chalumeau fingering is stable at these breaths in the
model, and the order of the other fingers decides whether the oscillation finds it. Whether a real
clarinet at a normal embouchure holds that regime as readily is **[memory]**: overblowing a twelfth
without the register key is possible on a real clarinet but takes a firmer lip; find a measurement
(regime coexistence vs mouth pressure and lip force on a real or an artificially blown clarinet:
the Dalmont / Kergomard / Bergeot line, or UNSW's) before deciding the model is wrong. If it is,
it is likely R3's physics (the reed's dynamics favouring the wrong mode), and F1's stability
analysis on this fingering's impedance says how large the coexistence region is.

### R4 (optional). The oboe's soft range

The model's double reed has no quiet regime above threshold, so pp is ~8 dB under ff where the Iowa
oboe has ~13 (WOODWIND_PLAN.md "Loudness", Open 1: the flow law near closure, a two-mode reed, a
stiffening reed, the bore's inharmonicity). Only if R1's answer touches the same physics.

## Ground rules

- **Don't edit `air.py`, `double_reed.py`, `oboe.py`, `brass.py`, `trumpet.py`, `tuba.py`,
  `chalumeau.py`, `clarinet.py`.** Their bytes key long fits (the tuba's bore ~40 min). Write new
  files: `varimu/woodwind/fable/` (a new subpackage with an `__init__.py`), `scripts/fable_*.py`,
  `tests/test_fable_*.py`, results in `reports/woodwind/fable/<problem>/` (audio mono float32 WAV at
  -20 LUFS through `varimu.invented.common.finish`, with a README saying what to listen for).
  Subclass or wrap the engines. A module constant may be set only inside a `try/finally` that
  restores it (as `oboe_design.simulate` does with `SMOOTH_S`).
- **A new reed or hole model needs both engines eventually**, but prototype it in Python on a copy
  of the loop (`varimu/woodwind/fable/`), check it, and only then, if a sweep needs the speed, add a
  Rust function in a **new file** under `crates/circuitsim/src/` with an agreement test against your
  Python. `uv run --extra fast ...` rebuilds circuitsim; plain `uv run` does not (CLAUDE.md "Rebuilds").
- **Never commit, stash, reset or check out.** The working tree has uncommitted work.
- **Every value carries a source** (a paper with its table or figure, `web: <url>`, or `provisional:
  model knowledge (...)`; a designed or tuned value says so). Tag your claims **[code]**, **[docs]**,
  **[measured]** (with the script and output), **[literature]**, **[memory]** (unchecked: find a
  source before it becomes a value), **[estimate]**.
- **Check against reality, not only self-agreement.** The references: the Iowa MIS clarinet and oboe
  (`real instrument samples/`, `varimu.woodwind.reference`), UNSW's measured clarinet impedance
  (`scripts/clarinet_impedance_check.py`; the oboe's is not in the repo: if UNSW publishes one, say
  where), the cited papers' figures. "Faster than before" is not "like a real oboe".
- **Fixes go to the instrument, not around it.** The user's rule: a fix heard as better becomes
  the default; per-note embouchure workarounds hide physics. Say when a result is a workaround.
- Running code: `uv run --extra fast --extra listen python ...`; `OPENBLAS_NUM_THREADS=1`; pools at
  **6 workers or fewer** with an `if __name__ == "__main__":` guard; write scripts with the
  file-writing tool, not shell heredocs (the shell collapses `\\n`); `encoding="utf-8"` on every
  `read_text` / `write_text`. Pool workers re-import modules from disk: don't edit a module a running
  pool imports.
- Sources behind logins or paywalls: list each URL alone in a code block for the user to fetch.

## Order and budget

R1 first (the user hears it), then R3 and R3b, then R2 (with as much of F1's solver as it needs), R4 only if
it falls out of R1. For each problem: the audit of its parameters against sources, ranked hypotheses
with predicted sizes, the cheapest tests run (each under ~15 min at 6 workers), and, where one
works, the fix demonstrated on `reed_phrases.py` with a `--tag` and listening files. Stop at a
problem boundary with a written result if the session runs long: a ranked, tested diagnosis is worth
more than an unfinished model.

## When you finish

Write `docs/fable/REEDS_FINDINGS.md`: per problem its status, the main finding with its tag, the
artifacts (paths), what the user decides, and a table of today's phrase measures against yours. Add
a list of sources the user must fetch. Report the same in your final message. Don't edit `CLAUDE.md`
or the plans; the next Opus session folds your results in.
