# Tuning on regimes, not renders: a smooth, differentiable target for the oboe

2026-12-04, a brainstorm with the user ("is there anything to a differentiable model for parameter
tuning, or is it another blind alley?"). Nothing built. The oboe first; the clarinet and the brass
reuse the solver later (RT6).

## Why

Tuning the oboe from first principles keeps stalling, for two reasons:

- **What we score is a step function.** The whole-note audit (`varimu/woodwind/audit.py`), the
  describer (`describe.py`) and the phrase bench say *speaks / squeaks / warbles / flips*: an
  outcome, not a distance to it. An optimizer has nothing to follow between outcomes, so the
  embouchure is found by brute force (`oboe_design.find_slots`: every note on a 10 x 4 grid, 1080
  runs a round, 10-20 min on 14 cores) and the design loop converges slowly or wanders
  (WOODWIND_PLAN.md "The designed oboe", lessons 1 and 4).
- **The tube fit's residuals aren't smooth.** `oboe_design.design` is `least_squares` (trf, finite
  differences, `diff_step` 2e-3) on **picked peaks** (`peaks`, `nearest`): a peak appears, vanishes
  or changes identity as the tube moves. On the converged designed tube it is stuck: cost ~1850,
  many of the 50 normalized variables at their bounds, steps of 1e-6 with no gain
  (docs/fable/HANDOFF_WOODWINDS_STRINGS.md, F1's last paragraph).

**Not the way out: differentiating the simulator through a note.** Three reasons, each enough alone:
- the faults are discrete (which regime a note lands on); no gradient crosses from one to another;
- gradients through long runs of a self-oscillator are dominated by phase drift and explode (Metz,
  Freeman, Schoenholz & Kachman 2021, "Gradients are Not All You Need", web:
  https://arxiv.org/abs/2111.05803, to verify);
- matching an oscillator's pitch by gradient descent is badly non-convex (the DDSP literature's
  sinusoidal-frequency losses). The differentiable-synthesis successes (DDSP, a differentiable
  piano) are mostly instruments that don't sustain themselves.

**The way out: differentiate the equations of the steady note.** Every fault we chase is a
bifurcation, and underneath each is a smooth quantity:

| heard | mathematically | the smooth quantity |
|---|---|---|
| the low notes need a kick and can't play soft (OBOE_DEPTH_PLAN.md O1, O3) | an inverse (subcritical) Hopf | the Hopf's criticality (the branch's slope at the threshold), the fold's breath |
| warble (the Strasser's Bb3, the harmonic cone's cap) | a torus (Neimark-Sacker) bifurcation | the Floquet multipliers' distance from the unit circle |
| starting on the octave, flipping (C4, C#4, D5) | a second regime also stable | the octave branch's stability margin |
| squeak | the upper register's branch stable | the same |
| "secure" | | the width in breath and lips where the target is the only stable regime |

**Harmonic balance plus continuation** gives these directly: the periodic regime solved in the
frequency domain, followed in mouth pressure, its stability from Floquet / Hill. A point costs
milliseconds, not a rendered note, and the gradient of any margin with respect to any parameter is
one linear solve (the implicit function theorem: dx/dθ = -J⁻¹ ∂R/∂θ at a converged regime). With
~50 parameters even finite differences work once the objective is smooth and fast: **smooth matters
more than differentiable.**

This is Fable's F1 (HANDOFF_WOODWINDS_STRINGS.md "F1", its formulation, prior art and validation
cases; never built: CLARINET_DEPTH_PLAN.md D0's note), built here ourselves and pointed at tuning.
The linear part exists: `varimu/woodwind/fable/reeds.py` (the engine's grid at complex frequency,
`tube_impedance`; the reed's linearized admittance, `DoubleReedPoint.admittance`; the roots of
Z Y = 1, `modes`) and `varimu/woodwind/depth/double.py` (`lsa`, `lsa_threshold`, the engine's
`staircase` up and down: the measured bifurcation diagrams RT1 checks against).

## Milestones

Each ends with a done-when; RT1 is a go / no-go for RT2-RT4.

### RT0, the smooth tube fit (cheap; independent of the rest)

Replace picked peaks with residuals smooth in the design variables:
- each fingering's resonances as **poles of Z(s) in the complex plane**, tracked from the previous
  iterate by Newton on 1 / Z(s) = 0 (as `fable/reeds.modes` already does at frac 0): a pole moves
  smoothly where a picked peak jumps; or the admittance's phase at the target frequency;
- the gradient of `input_impedance` exactly: it is a tridiagonal elimination, so its derivative
  with respect to cell areas, hole radii / positions and the reed's volume comes from the adjoint
  of that solve (numpy, no new dependency) or from JAX (a new extra: the user's call, decision 1);
- bounds that are design limits as a re-parameterization (a sigmoid onto the box) or a log-barrier,
  so a variable doesn't park at its bound with a dead gradient.

First use: O3's finding as a direct target. The low notes need f2/f1 stretched 0.5-0.9 % (2.009 =
+7.8 c re the octave) while the played resonance stays in tune; the main oboe's A#3-D4 sit at
1.992-2.001 (OBOE_DEPTH_PLAN.md O3, "The cone's harmonicity"). `residuals`' `harm2_c` already takes
such targets; the picked peaks are what can't follow them.

**Done when:** the gradient agrees with finite differences to 1e-6 relative; from the main oboe's
tube the smooth fit reaches a lower cost than the peak fit with fewer variables at a bound; A#3-D4's
f2/f1 land in 2.005-2.009 with the played resonances within today's tuning (9.9 c rms); the tube is
played (the low register's held notes at pp-ff, 3 seeds, the whole-note audit) and the result
reported whatever it is.

### RT1, one note by harmonic balance (the go / no-go; timebox one session)

A#3 on the main oboe at its mf embouchure, and the plain cones of O3 (`plain`, `reed`), where the
engine's diagrams are measured.

- **The tube** as a finite ODE: a modal fit of Z(jω) on the engine's grid (`tube_impedance`; vector
  fitting, 20-40 complex poles, checked against the grid's Z to 1 % in |Z| and 1 deg up to ~6 kHz).
  Then harmonic balance, Floquet and (RT5) shooting are standard. The alternative, Z kept in the
  frequency domain with Hill's method on Z(s + jkω), only if the modal fit can't hold the bell's
  high-frequency load.
- **The reed** with `double_reed.simulate`'s equations, not the literature's: the 1-DOF blades
  (resonance, damping, k_s), the flow law with the closure's smoothing (`SMOOTH_S`), the staple's
  pressure recovery (C_P, S_c, its floor), the swept volume, the lips as today's law (`double.lipped`).
  List each non-smooth point (the square root at zero pressure difference, the recovery floor, the
  blades' clamp at S = 0) and give the solver the engine's own smoothing, or say where it differs.
- **Harmonic balance** with AFT (alternating frequency-time: the flow law evaluated on a time grid,
  N harmonics, N up to ~20 for a closing reed), Newton, pseudo-arclength continuation in the mouth
  pressure up through the threshold and down to the fold; branches started from `lsa`'s Hopf
  points.
- **Stability** from the Floquet multipliers of the modal ODE around each periodic point.
- **The discrete-time check** F1 asks for: does the engine's leapfrog dispersion at Courant 0.9
  (ω -> (2 / dt) sin(ω dt / 2)) move the played pitch measurably? If so, fit the modal tube to the
  discrete-time impedance.

**Done when (thresholds proposed here, not sourced; the user may move them):** against
`double.staircase` on the same note and reed: threshold and fold within 0.02 in gamma, onset kind
the same (inverse on today's reed, direct on the stretched plain cone with `free`), pitch within 5 c,
h1-h4 within 2 dB; the 5x regime of O3's table found as a branch where the engine finds it. **If it
doesn't agree, stop** and write why (what the engine has that the solver doesn't: the holes' jet
loss, left out of `input_impedance`; noise; the tongue's transient), then decide on RT5.

### RT2, a fingering's regime map

Every branch of one fingering (first register, octave, the high-mode regimes, quasi-periodic onsets
marked where a Neimark-Sacker crosses), coexistence at each operating point, over the embouchure
plane (reed resonance x lip pressure) and the breath.

**Done when:** it reproduces the measured embouchure grids (`cache/woodwind/oboe_designed_slots_*.json`:
which cells speak and at what pitch) on 90 % of cells or better, shows D5's octave-below regime
stable at the slow cells and unstable at the fast ones, and the Strasser's Bb3 at its first-round
reed without a stable periodic branch (F1's validation cases); a fingering's map in seconds.

### RT3, the falsification question (a diagnostic, before any optimizing)

Within physically bounded reed and lip parameters (O1's laws `shrink` / `open2` / `free`, p_M, k_s,
the reed's resonance and damping, S_c, C_P, each bound sourced), on today's tube and on RT0's
stretched one: **is there any set where A#3-D4's first register starts directly and holds as the
only stable regime from pp's breath to ff's?** The criticality and the stable range are smooth, so
this is a bounded search with gradients, not a grid.

- **Yes:** where, and what it costs elsewhere (pitch, tone): a tuning problem, RT4 solves it.
- **No:** the model's physics is missing something, the answer the reed-physics pivot is after
  (docs/OBOE_REED_PHYSICS_HANDOFF.md); report which margin hits which bound first.

**Done when:** the answer, with the parameter sets or the binding bounds, in this plan's Status.

### RT4, margins as the design objective

The design loop on smooth residuals: per note, the threshold under the player's breath by a margin,
the onset's criticality, the target regime's stable width in breath and lips, every coexisting
regime unstable by a margin, the played pitch; within a regime the harmonics against Iowa (the
tone is a smooth function of the parameters once the regime is held). Tube (RT0's variables),
reed and per-note embouchure together; gradients by the implicit function theorem or finite
differences on the smooth objective. It replaces `find_slots`' grid.

Rules: physical parameters only, inside sourced bounds; values the optimizer picks are sourced
`design: optimized` as the designed oboe's are; no patches (a margin bought by a parameter outside
its physics is a finding for RT3, not a result).

**Done when:** a candidate oboe judged as candidates are judged here (judge whole notes: the audit on
held notes pp-ff over seeds, the phrase bench against today's 70 of 688 bad, the describer's screen,
anchored on Iowa), then the user's ear decides whether it becomes the main oboe.

### RT5, shooting on the engine itself (only if RT1 fails on the engine's features)

If the modal tube or the reduced reed can't hold what the time-domain engine does, differentiate
**one period** of the engine instead of a note: the periodic orbit as x(T) = x(0) (Newton-Krylov),
the monodromy's leading multipliers by Arnoldi on tangent runs (a forward-mode tangent of the reeds'
loop in `crates/circuitsim/src/woodwind.rs`, checked against finite differences). One period stays
short of the phase drift that ruins whole-note gradients. Costlier to build; exact to our engine.

### RT6, later: the clarinet and the brass

The single reed (`SingleReedPoint`, the roll, Dalmont's embouchure) and the lips (BRASS_PLAN.md BR0
asks for a stability analysis first) on the same solver. Not before RT1-RT3 have paid off on the oboe.

## Not doing, and why

- **Backpropagation through rendered notes:** the three reasons under "Why".
- **A neural surrogate of the engine** (train an emulator, differentiate it): regime maps are
  discontinuous, the worst case for a learned emulator; it would need tens of thousands of runs, and
  an optimizer exploits the emulator's errors. If a black box is ever wanted, Bayesian optimization on
  RT2's smooth margins is the simpler form of the same idea.

## What this won't fix

- **Attacks are transients.** Steady-state analysis says which regimes exist, not which one an
  attack lands on. But if the target is the only stable regime, the attack has nowhere else to go;
  where regimes coexist, the attack is a basin question and stays with the engine and the player
  (`feedback.Player`).
- **Wrong physics.** Step 0 of the reed physics found the model's mf already plays like an ff
  (OBOE_DEPTH_PLAN.md "The reed physics, step 0"); no fit should paper over that. RT3 is there to
  say when the parameters can't do it.
- **Noise and turbulence**, the tongue, the player's gestures: the engine's, not the solver's.

## Sources (to verify before quoting; all from model knowledge, none fetched for this plan)

- Harmonic balance on reed instruments: Gilbert, Kergomard & Ngoya, JASA 86 (1989); Farner, Vergez,
  Kergomard & Lizée, JASA 119 (2006).
- Continuation: Cochelin & Vergez, JSV 324 (2009) (the asymptotic numerical method, MANLAB); Karkar,
  Vergez & Cochelin, JASA 131 (2012) (clarinet thresholds).
- Direct / inverse onsets: Dalmont, Gilbert & Kergomard, Acta Acustica 86 (2000); harmonicity and
  the first register's range: Colinot et al. 2021 (both already used in OBOE_DEPTH_PLAN.md O3).
- The double reed: Almeida, Vergez & Caussé, JASA 121 (2007) (the engine's law).
- Gradient-based bore inversion: Ernoult, Chabassier et al., full waveform inversion of woodwind
  bores (OpenWInD, ~2021); design optimization from simulations: Noreland et al. 2013 ("the logical
  clarinet"), Tournemenne et al., JASA (2019) on brass.
- Why whole-run gradients fail: Metz et al. 2021 (above).

## Open decisions (the user's)

1. RT0's gradient: a numpy adjoint (no dependency) or JAX (a new extra).
2. RT0 first, or RT0 and RT1 side by side (they're independent).
3. Past RT1: go on only if it agrees with the engine (as proposed), or also try RT5 at once.
4. If RT3 answers "no": back to the reed and mouth physics with the binding bounds as the brief.
5. Whether an RT4 candidate becomes the main oboe: by ear, as always.

## Status

2026-12-04: planned; nothing built. **Slotted** (the user's call) into the reed physics' step 7
(docs/OBOE_REED_PHYSICS_HANDOFF.md: re-search the embouchures and openings on the new reed), after
steps 2-6 have settled the reed's equations the solver must copy. Notes from that session: step 1's
screen found the embouchure cells' closure smoothing (0.3-1.0 x S0) are patches (the measured reed's
closure is no rounder than 0.07 x S0), exactly what RT2's maps and RT3's question should expose; the
reed now has a measured closure behind a switch (`double_reed.SIDE_SHARE`, two slits in parallel), a
non-smooth point (the sides' clamp) RT1 must list.
