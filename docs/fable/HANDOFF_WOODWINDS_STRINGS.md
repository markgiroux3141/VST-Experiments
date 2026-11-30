# Handoff to Claude Fable 5.2: the hard problems in the played instruments

Written 2026-11-30 by Claude Opus 5.5 at the user's request, for Claude Fable 5.2 working in this
repository (`d:\Claude Code Projects\VST Experiments`, Windows, Claude Code). The user's words: what
are the difficult things where Opus struggled, so that a stronger model can produce artifacts
(designs, prototypes, analyses) that later sessions build from.

You are getting four problems (F1-F4) and one optional design (F5). Each lists what is known, what
was tried and ruled out, what to deliver, and how to check it. They are independent: do them in the
order of "Order and budget" below, and stop at any package boundary with a written result.

## What this project is (read first)

The repo simulates audio hardware and acoustic instruments from physics ("analog magic, not a
clone": real data are anchors; pitches and behaviours are predictions, not fits). The instruments
this handoff is about are offline Python models where **a keyboard key drives the instrument's own
fingers, keys, valves or bow**, so a note sounds different depending on the note it came from.

Read, in this order:
1. `CLAUDE.md` (long; read its **Hard rules**, **Conventions** and the paragraphs on the woodwinds,
   the voice and the violin; skim the rest).
2. `docs/WOODWIND_PLAN.md` in full: the chalumeau, the clarinet, the trumpet, the oboe, the tuba and
   "The designed oboe" (with its "Status" and the second-session block, if present).
3. The code: `varimu/woodwind/air.py` (the 1D bore scheme, the single beating reed, holes),
   `double_reed.py` (Almeida, Vergez & Caussé 2007's double reed with its channel), `brass.py`
   (tube networks, piston valves, Matteoli et al. 2022's outward-striking lips), `oboe.py`,
   `oboe_design.py` (the frequency-domain input impedance on the time-domain grid, the tube fit),
   `trumpet.py`, `tuba.py`, `impedance.py`, `study.py`, `reference.py`.
4. For F4 only: the violin worktree `d:\Claude Code Projects\VST-Experiments-violin` (branch
   `violin`): `docs/VIOLIN_PLAN.md` (VN1 and Status) and `varimu/violin/*.py`.

## Ground rules (they matter here)

- **Do not edit existing modules.** `air.py`, `double_reed.py`, `brass.py`, `oboe.py`,
  `trumpet.py`, `tuba.py`, `clarinet.py` key long fits and caches on their source (editing one
  costs 7-40 min of refits). `oboe_design.py` and `scripts/oboe_design_study.py` may be in use by
  another session as you work. Everything you write is **new files**:
  - documents in `docs/fable/` (this folder);
  - prototype code in `varimu/woodwind/fable/` (a new subpackage, with an `__init__.py`), the
    violin's in `docs/fable/violin/` as code listings, not in the worktree;
  - tests in `tests/test_fable_*.py`; scripts in `scripts/fable_*.py`;
  - plots, numbers and audio in `reports/woodwind/fable/<package>/` (audio: mono float32 WAV,
    -20 LUFS for listening, with a README saying what to listen for).
  Import the existing modules freely; subclass or wrap them, don't patch them (no monkeypatching
  module constants outside a `try/finally` that restores them, as `oboe_design.simulate` does).
- **Never commit, stash, reset or check out.** The working tree has uncommitted work. The violin
  worktree is read-only for you.
- **Every value carries a source** (CLAUDE.md's first hard rule): a paper with its table or
  figure, `web: <url>`, or `provisional: model knowledge (...)`. A designed or tuned value says so
  (`design: ...`, `fitted: ...`).
- **Tag your claims** as the earlier Fable reviews in `docs/*_FABLE.md` did: **[code]** (read in
  the code: path and function), **[docs]** (a project plan's figure, not re-measured),
  **[measured]** (you ran it: the script and its output), **[literature]** (a cited paper),
  **[memory]** (your recollection, unchecked: find a source before it becomes a value),
  **[estimate]** (derived here).
- **Check against reality, not only self-agreement.** A new mechanism needs a real reference
  (a measured instrument, a published curve) before it is called better.
- Running code: Python is `.venv/Scripts/python` (or `uv run --extra fast --extra listen python`).
  Set `OPENBLAS_NUM_THREADS=1`. Multiprocessing needs an `if __name__ == "__main__":` guard
  (Windows spawns). Keep pools at **6 workers or fewer** (another session may be running 14). Write
  scripts with the file-writing tool, not shell heredocs (the shell collapses `\\n`), and never run
  `cat > file` without input (it waits on stdin forever). Estimate a run's time from a measured
  rate before calling it quick: the woodwind engines run 3-7x slower than real time per note.
- **Pool workers re-import modules from disk** (Windows spawn): editing a module while any run
  that imports it is going (yours or another session's) changes what its workers run. A run
  crashed this way on 2026-11-30. Another reason to write only new files.
- Sources behind logins (GroupDIY, some publishers): list each URL alone in a code block for the
  user to fetch; don't work around paywalls.

## The problems

### F1. A playability solver: steady regimes from the impedance, without time-domain sweeps

**Why it is the main bottleneck.** Every question about a reed or lip instrument here ("does this
note speak, at what pitch, is it periodic, what else could it play, how secure is it") is answered
by running the time-domain engine. The designed oboe's loop (`oboe_design.find_slots`) plays every
note over a 10 x 4 embouchure grid (reed resonance x lip pressure), 1080 runs a round, 10-20 min a
round on 14 cores; the tube fit can only use the passive impedance, so each round's played error
comes back as a target correction and the loop converges slowly or wanders (WOODWIND_PLAN.md, "The
designed oboe", lessons 1 and 4). A solver that gives the oscillating regimes directly would let the
fit put **played** pitch, regime coexistence and security into its residuals.

**What it should compute**, for one fingering's input impedance Z(w) (from
`oboe_design.input_impedance`; the trumpet's / tuba's from `impedance.py` / `tuba.input_impedance`)
and one exciter with its control parameters (mouth pressure, the embouchure's reed resonance,
damping and beating pressure; the lips' resonance and mass):
1. the static regime and the **oscillation threshold** per Hopf bifurcation (linear stability of
   the exciter on Z: frequency and pressure at threshold);
2. **periodic regimes** by harmonic balance (N harmonics), followed in mouth pressure by
   continuation (pseudo-arclength or the asymptotic numerical method), with the branch's
   frequency, spectrum and amplitude;
3. their **stability** (Floquet multipliers, or Hill's method in the frequency domain), and the
   period-doubling / torus (Neimark-Sacker) bifurcations where they lose it;
4. **coexisting** stable regimes at one operating point (the octave below, the twelfth, a
   quasi-periodic one).

**Prior art to read** (search; verify every citation):
- harmonic balance on reed instruments: Gilbert, Kergomard & Ngoya, JASA 86 (1989);
  Farner, Vergez, Kergomard & Lizée, JASA 119 (2006);
- continuation with the asymptotic numerical method (MANLAB): Cochelin & Vergez, JSV 324 (2009);
  Karkar, Vergez & Cochelin, JASA 131 (2012) / 2013 on clarinet thresholds;
- the trumpet's lips: Velut, Vergez, Gilbert & Djahanbani, Acta Acustica 103 (2017); Fréour et al.;
- Colinot, Guillemain, Vergez, Doc & Sanchez on saxophone regimes and their "ease of playing";
- the double reed's own threshold and regimes: Almeida, Vergez & Caussé (2007) and later work.

**The model to solve is this repo's**, not the literature's: the same reed equations, the same
flow law with its closure smoothing (`double_reed.SMOOTH_S`), the same channel and pressure
recovery, and the impedance **on the same discrete grid** as the time-domain scheme (that is what
`oboe_design.input_impedance` is). Check whether the time stepping's own dispersion (leapfrog at
Courant 0.9: w -> (2 / dt) sin(w dt / 2)) moves the played pitch measurably; if it does, solve on
the discrete-time impedance.

**Validation cases** (each against the time-domain engine, then against reality where it exists):
- The designed oboe's D5 (`v0p0756_held` in `reports/woodwind/oboe/design/rounds.json`, tube via
  `scripts/oboe_design_study.geometry_of`): the held embouchure (2726 Hz, 13 kPa) hangs on an
  octave low for ~50 ms after the key, tongued too, while some cells (1651 Hz at 9-11 kPa) arrive
  in ~20 ms **[measured: this session's scratch study, figures in WOODWIND_PLAN.md "The designed
  oboe", second session]**. The solver should show the octave-below regime stable (or nearly) at
  the slow cells and unstable at the fast ones.
- The Strasser's Bb3 at its first-round reed: quasi-periodic (a second series 11.7 Hz above the
  harmonics; WOODWIND_PLAN.md "The oboe", "What it showed"): no stable periodic branch, a torus.
- The embouchure grids already measured: `cache/woodwind/oboe_designed_slots_*.json` (each cell's
  played frequency or none). Reproduce which cells speak and at what pitch.
- The clarinet's pitches (`clarinet.py`, rms 10.2 c against the notes) and the trumpet's lip
  thresholds (fitted to Fletcher & Tarnopolsky's 7 Pa/Hz).

**Deliver:** `docs/fable/F1_PLAYABILITY_SOLVER.md` (the formulation, the equations as this repo's
models state them, the numerical method, the agreement tables, the speed, the failure modes) and a
prototype `varimu/woodwind/fable/regimes.py` with `tests/test_fable_regimes.py`. Then a section
"How the design loop would use it": which residuals, which stability margins, what replaces the
grid. Target: a fingering's regime map in seconds, not minutes.

**A second struggle for the same section: the tube fit itself.** `oboe_design.design` is
`scipy.optimize.least_squares` (trf, finite differences, `diff_step` 2e-3) on residuals built
from **picked peaks** (`peaks`, `nearest`: the resonance nearest a target within a window). On the
converged designed tube it is stuck [measured]: cost ~1850, many of the 50 normalized variables
exactly at their bounds (+-1), the trust region collapsing to steps of 1e-6 with no gain, even
when a new residual term is added. Peak picking makes the residual non-smooth (a peak appears,
vanishes or changes identity as the tube moves). Propose a formulation that is smooth and
well-posed: e.g. resonances as zeros of the admittance's imaginary part tracked by continuation in
the design variables, the impedance's phase at the target frequency, analytic gradients by the
adjoint of the tridiagonal solve (`input_impedance` is a tridiagonal elimination; its derivative
with respect to cell areas and hole parameters is cheap), and how to treat bounds that are design
limits (penalties, a log-barrier, or re-parameterization). Say what you would replace and show it
on one fit.

### F2. The brass lips: a two-mode lip model

**The faults** (WOODWIND_PLAN.md, the trumpet's and the tuba's "What it showed"), all attributed to
the one-mode outward-striking lip:
- slurs and attacks regrow too slowly (trumpet 180-350 ms, tuba 119-600 ms; real: tens of ms);
- the low notes' fundamental 9-20 dB too strong against h2-h6;
- the tuba's bottom octave ~60 c sharp although its horn is in tune there on average;
- no pedal Bb0 on the tuba (it plays 230-510 c above);
- pp too rich (the one-mode lip jumps to a large oscillation at threshold).

**Tried without effect on h1** [docs]: the bell's spherical wavefront, the lips' Q / width / rest
opening, the breath's level, the bell's on-axis gain. Lip Q 15 (outside the published 3-7) halves
the regrowth times and improves the bands, but leaves h1 where it is.

**Deliver** `docs/fable/F2_TWO_MODE_LIP.md`:
- the model (an outward "swinging door" mode plus an upward "sliding door" mode, or whatever the
  literature supports better: Cullen, Gilbert & Campbell, Acustica 86 (2000); Newton, Campbell &
  Gilbert, JASA 123 (2008); the Forum Acusticum 2023 work on the one-mode lip's sharp intonation;
  Boutin, Fletcher, Smith & Wolfe's in-vivo lip measurements), with its equations of motion, the
  flow law and the two modes' contributions to the opening area;
- a sourced parameter table for a trumpet player and a tuba player (resonances, Q, effective
  masses, the modes' area weights), each value's source, the provisional ones flagged;
- a linear stability analysis on this repo's measured impedances (the trumpet's from `impedance.py`,
  the tuba's from `tuba.input_impedance`): threshold pressure and playing frequency vs the lips'
  resonance, against the published threshold curves and against the one-mode lip's;
- **predictions before any refit**: for each fault above, does the two-mode lip move it, which
  way, by roughly how much, and why;
- how it discretizes beside `brass.py`'s port (the step, the coupling to the cup's pressure, its
  stability at the engine's rate), as a prototype `varimu/woodwind/fable/lips2.py` that a later
  session can wire into a copy of the engine. If F1's solver exists, use it for the analysis.

### F3. The double reed's brightness, and the closure family

**The fault.** The oboe's radiated tone is +15-30 dB too strong above 4 kHz against the Iowa MIS
oboe since the reed's measured channel went in (bands rms 7.3 -> 15.7 dB vs Iowa mf on the
Strasser; 12.9 on the designed tube). Without the channel the tone matched (a large reed volume
lumped at the staple) but Bb3 / B3 warbled.

**Tried** [docs, this session]: the closure's smoothing (`SMOOTH_S` 0.3 / 0.6: 1-3 dB); the lips'
damping (6000 / 9000 /s: 1-3 dB; 6000 with smoothing 1.0 gets the designed tube to 8.1-10 dB but
silences Bb3 and costs pitch); a larger reed volume at the tip, in front of the channel (a cavity
with a narrow neck: its own resonator, 8-19 of 27 notes speak, 60-130 c flat); the blades' swept
flow (silences Bb3-C4); extra wall losses (silence the low notes).

Since 2026-11-30's second session the lips' damping and closure smoothing can vary per note
(`double_reed.ReedControls.damping_s` / `smooth_s`, `oboe_design.Oboe.lips`; old calls bit for
bit unchanged), and `scripts/oboe_design_study.py --lips` picks per note the darkest lips that
keep a secure cell. That is a player's workaround, not the physics: the questions stand.

Note for question 1: `double_reed.simulate`'s `radiated` is a sum of monopoles, each hole's and
the bell's volume flow differentiated (rho / 4 pi r dQ/dt, `LISTENER_M` abeam the middle)
[code]. A real bell's directivity, the body's shadowing and Iowa's microphone placement (not
documented in `reference.py`; the recordings are in `real instrument samples/Iowa MIS oboe/`)
are not in it.

**Questions:**
1. Is the brightness the reed's (its flow pulses too sharp), the channel's (too little loss in a
   ~1-2 mm channel at high frequency? the flow's separation and pressure recovery?), the radiation
   path (`radiated`: how bell and holes radiate, and what Iowa's microphone saw), or the
   comparison itself (`reference.tone`'s bands, the recording's distance and room)?
2. Is there a physically sourced reed model in which **both** the low register stays periodic and
   the tone is dark: a reed whose stiffness rises as the tip closes, lips as a distributed
   contact with damping that depends on the opening, the reed's own second mode, a moving
   "pinch" point?
3. The same family: the voice's two-mass glottis is too bright above 3 kHz (`docs/VOICE_PLAN.md`,
   "Open"), and the trumpet's lips' closure took 10 dB off >8 kHz when it was smoothed. Is there
   one principle (contact mechanics of closing soft tissue or cane) that fixes all three?

**Deliver** `docs/fable/F3_REED_BRIGHTNESS.md`: ranked hypotheses, each with the physics, a
predicted size in dB per band, the cheapest test that would confirm or kill it (a script the user
or a later session runs, with its estimated time), and sources. Run the cheapest tests yourself if
each takes under ~15 min at 6 workers, in `scripts/fable_*.py` with results in
`reports/woodwind/fable/f3/`.

### F4. The violin's bowed string: the Helmholtz region far too narrow

**The fault** (the violin worktree's `docs/VIOLIN_PLAN.md`, VN1 and Status): against
Schoonderwaldt's 2008 measurements of the playable region (bow force against bow-bridge
distance), the model's upper bow-force limit is right at small beta, but steady **multiple
slipping** fills most of the region where a real string plays Helmholtz motion, also as played.
**Ruled out** [docs]: the body, the friction curve's sharpness, the losses, the attack's speed.
Explicit bridge coupling was unstable (now implicit). **Proposed, not built:** torsion (first),
the bow's ribbon width and hair compliance, thermal (plasticity) friction.

**Deliver** `docs/fable/F4_BOWED_STRING.md`: read `varimu/violin/fd.py`, `engine.py` and
`player.py` in the worktree (read-only); check the friction contact's formulation and its
discretization (a stick-slip solve that can't hold sticking against the travelling corner, an
energy leak, a time step that blurs the corner: name the line); rank the missing physics by its
known effect on the lower bow-force limit (Schelleng's minimum, Woodhouse & Galluzzo 2004,
Galluzzo's thesis, Woodhouse's thermal friction model, Pitteroff & Woodhouse's finite bow width,
Bavu / Serafin / Demoucron on torsion); give each a predicted direction and size against
Schoonderwaldt's region and the cheapest experiment. Code you propose goes in
`docs/fable/violin/` as listings for the violin session to apply.

### F5 (optional). A flute's jet, designed before it is built

The user asked about a flute; the tube is documented (UNSW's input impedance per fingering), the
jet is the hard part. If F1-F4 are done, write `docs/fable/F5_FLUTE_JET.md`: a jet-drive model that
fits this repo's 1D scheme (jet velocity from the blowing pressure, the jet's instability and
convection delay, its deflection by the acoustic flow at the window, the jet / labium interaction,
vortex shedding as a loss), its parameters with sources (Verge, Fabre, Hirschberg; Auvray,
Fabre & Lagrée 2012-2014; Coltman), the player's controls (jet length, the covered embouchure,
the angle), breath noise as turbulence at the labium, and a recorder as the first, simpler case.
No code required.

## Order and budget

Suggested: **F3 and F4 first** (mostly reading and reasoning, cheap to run), then **F1** (the
largest lever: it changes how every reed and lip instrument is designed), then **F2** (uses F1's
solver if it exists), then F5. Stop at a package boundary if the session is running long; a
written partial result with its open questions is worth more than an unfinished prototype.

## When you finish

Write `docs/fable/README.md`: one table row per package (status, the main finding, the artifact
paths, what the user decides next), and the list of sources the user must fetch. Report the
same in your final message to the user. Do not update `CLAUDE.md` or the plans; the next Opus
session folds your results in.
