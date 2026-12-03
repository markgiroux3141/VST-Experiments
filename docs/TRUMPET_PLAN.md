# The trumpet, done properly

2026-12-02, the user's ask: the trumpet of 2026-11-29 (WOODWIND_PLAN.md "The trumpet") was a first
sketch; now that the flute showed how an instrument comes good, get the trumpet sounding right.
Rust where the experiments get expensive, a Fable 5.2 handoff if stuck. Branch / worktree `trumpet`
(beside the clarinet / oboe session in main). BRASS_PLAN.md stays the long list; this is the
working plan and its record.

## What the flute taught (the method)

1. **Measure each stage apart before changing physics.** The flute's hiss was one parameter (the
   jitter), found by isolating it; its reedy tone one constant (the jet's drive), found by Fable.
2. **One tone measure for the model and the recordings** (Iowa), and a second, independent
   reference where one exists (Fletcher's flautists; here Fletcher & Tarnopolsky's trumpeter).
3. **A search over the player's controls per note** (the flute's cells), scored against the
   reference, with security, speech and steadiness in the cost; then the relaxed layer (physical
   values moved within bounds, `design: ...` sources) if the replica can't get there.
4. **Rust for the searches** (the flute's loop: ~27x, a 9720-cell search in ~4 min).
5. **Then the player**: attacks, slurs, dynamics, a passage measured against a recording.

## Diagnosis (2026-12-02, first session)

Scripts in the session's scratchpad, numbers here; the old fits (cache key `aa17cab...`, stale
since air.py's clarinet changes) loaded by hand.

**The horn is right.** An exact transfer-matrix model (0.5 mm cylinders, Zwikker-Kosten's
visco-thermal losses with Bessel functions) on the same bore against the network's input
impedance (`impedance.py`): peaks within ~1 % in frequency (the 4 mm grid ~20 c sharp, which the
tuning slide absorbs) and 0.7 dB in height; the cup -> 1 m transfer (monopole) within 1-2 dB of
the TMM with the same load, and within 2 dB with Levine-Schwinger's unflanged load. h1 -> h5 at
written C4: +15 dB (+17-18 with the on-axis shelf), i.e. the ~6 dB/octave below ~1 kHz that
Fletcher & Tarnopolsky 1999 and Elliott et al. 1982 give for the radiation transfer.

**The cup is too pure.** The model's cup (mouthpiece pressure) per note, against the cup the
Iowa recordings imply through that verified transfer (h1 / h2 / h3, dB re h1):

| note (written) | implied real cup | model cup (vel 0.5) |
|---|---|---|
| C4 | 0 / +10 / +5 | 0 / -6 / -17 |
| G4 | 0 / +1 / +1 | 0 / -8 / -20 |
| C5 | 0 / 0 / -3 | 0 / -12 / -23 |
| G5 | 0 / -3 / -16 | 0 / -23 / -31 |

So the radiated h1 is the strongest harmonic in the model, 10-22 dB under the 1-1.5 kHz peak in
Iowa (and ~10-15 dB under in F&T's Fig. 5 at 3.3-6.6 kPa, same setup: anechoic, 1-1.5 m on axis).
Iowa's mf and ff files are within 1 dB in level (re-gained per dynamic, it seems) and alike in
tone; pp is 8-10 dB lower.

**Lips touching at rest** (the rest opening H from Matteoli's k / f_l ~ 0.37 mm down to 0 and
-0.19 mm; a quick test): the lips' open share falls 0.72 -> 0.55, cup h3 rises up to ~10 dB,
h1 still leads the cup by 8-15 dB. Right direction, not enough.

**Fletcher & Tarnopolsky 1999** (JASA 105, 874-881; `cache/woodwind/sources/trumpet/`) explain
the trumpet's spectrum by two things:
- the lip flow has a **plateau and a sharp drop to zero** as the lips close once per cycle (their
  Fig. 8), a near-flat flow spectrum for several harmonics, shaped by the cup's broad resonance
  in the input impedance (already in our horn); the opening area S ~ x^1.5 (their eq. 3);
- **nonlinear steepening in the cylinder** extends the spectrum upward as the breath rises (Fig.
  9: the frequency where the envelope falls 20 dB below its peak rises linearly with blowing
  pressure; C4 reaches 16 kHz by ~8 kPa). BRASS_PLAN.md had this last (BR7); for the trumpet it
  is central.

## Work packages

### TP1. A fast engine with the lip options (this session)

`varimu/woodwind/lips.py`: `brass.simulate`'s loop with a `Lip` of parameters, the Python
reference; `Lip()` reproduces `brass.simulate` bit for bit. Options, each off by default:
- `h_offset_m`: added to the rest opening (negative: lips pressed together at rest);
- `area_exp`: the opening's area w h (h / (h + h_s))^(e - 1) (2 = today's, 1 = w h; F&T's 1.5);
- `contact_k`, `contact_q`: a contact spring and damping when the lips overlap (h < 0);
- `swept_m`: the flow the lips' own motion sweeps, w l dh/dt;
- (TP2) a second mode.
circuitsim's `brass.rs` (`brass_run`) the port, `engine="rust"` the default once it agrees with
the reference to 1e-9 (`tests/test_trumpet_lips.py`). brass.py, trumpet.py and tuba.py untouched.

### TP2. Which lip makes F&T's cup

Predict, then measure each option alone and in pairs on written C4 / G4 / C5 / G5: the cup's h1-h6,
the lips' open share, threshold (K Pa/Hz against F&T's 4-8), pitch against the horn's resonance.
Target: a cup flat within ~5 dB through h3-h4 at mf (F&T's flow, the cup's resonance on top), the
radiated envelope rising ~6 dB/octave to ~1 kHz. Candidates in order: area law, rest closure with
contact, swept flow, two modes (Cullen, Gilbert & Campbell 2000; Newton, Campbell & Gilbert 2008).

#### TP1 built (2026-12-02)

`varimu/woodwind/lips.py` (the reference; `Lip()` is `brass.simulate` bit for bit), circuitsim's
`brass.rs` (`brass_run`, registered by `brass::register`: one line each in lib.rs and python.rs,
so the merge with main's reed port is trivial), `tests/test_trumpet_lips.py` (4 pass: bit for bit,
and Rust within 1e-9 with every option on). The options built: `h_offset_m`, `area_exp`,
`contact_k` / `contact_q`, `swept_m`, `stiff_m` (the tissue's cubic stiffening). Speed: the loop
0.27x real time (the per-cell state packed; first port 0.6x), ~11x the Python per held note with
setup. `varimu/woodwind/trumpet_lab.py` holds held notes and their figures (cup and 1 m harmonics,
open share, peak opening, threshold).

#### TP2, first study (2026-12-02): the one-mode lip can't

`scripts/trumpet_lip_study.py` -> `reports/woodwind/trumpet/lip_study/` (per option, written C4 /
G4 / C5 / G5 x lip ratio 0.70-1.05 x breath 1.5-8 K f; the cell closest to Iowa mf's radiated h1-h8
among those in tune). Mean radiated h1-h8 rms vs Iowa mf, dB:

| option | mean | C4 | notes |
|---|---|---|---|
| baseline (Matteoli's lip) | 5.4 | 8.5 | peak opening 1.6-5.1 mm |
| area w h / w h^1.5 | 5.6 | 8.4 | no change |
| pressed 0.2 / 0.4 mm | 5.6 / 6.0 | 8.3 / 8.0 | open share 0.55-0.65, cup h3 up |
| swept flow (5 mm) | 5.8 | 8.6 | |
| contact (k 4 w^2) | 6.1 | 8.2 | lips bounce open (open 0.8-0.9) |
| stiffening 1 / 0.5 mm (+ contact) | 13-28 | 31 / silent | open ~1.0, near-sine |

Every best cell sits at the breath grid's top (8 K f), like the flute's search at its edges.
**What the waveforms show** (C4 at 4-8 K f): the lips swing +-3-5.5 mm (real trumpet openings
peak ~1 mm, F&T) and spend ~40 % of the cycle "shut" while overlapping up to 2.6 mm with no
force; while open the cup is pinned at the mouth pressure (F&T's plateau), while shut it ramps
smoothly down to -2.3 p_mouth: the smooth ramp is where the harmonics went. Bounding the motion
to ~1 mm (stiffening, contact) keeps the lips open all cycle and the cup goes nearly sinusoidal.
So the one-mode outward-striking lip makes harmonics only through unphysical swings; no
parameter of it reaches Iowa's C4. **Next: a lip that closes once per cycle with a ~1 mm
opening** (two modes: Cullen, Gilbert & Campbell 2000; Adachi & Sato 1996's 2D lip, which
simulated realistic trumpet waveforms; Newton, Campbell & Gilbert 2008's measured lip
responses), and TP3, which is independent of the lips.

#### Fable's lip (2026-12-02), and phrases on it

`docs/fable/TRUMPET_LIP_FABLE.md` (Fable 5.2, from `docs/fable/HANDOFF_TRUMPET_LIP.md`): a
two-dimensional lip (Adachi & Sato 1996's trumpet lip with a stiff, lossy collision, no channel
force while the lips touch) as `Lip` options in `lips.py` / `brass.rs`; the lips close ~5-7 % of
each cycle and the cup develops with the breath as Benade's measured one does. Not yet the "works"
line (mean 5.2 dB vs Iowa mf, openings 2-3 mm when loud, pitch moving with the breath), and it found
the handoff's "implied cup" too rich: Benade 1973's measured cup says the horn's cup -> 1 m transfer
radiates h1 4-9 dB too strongly (a horn question, its section 1.3).

The user found single notes hard to judge, so `scripts/trumpet_phrases.py` ->
`reports/woodwind/trumpet_phrases/` (README the listening guide): both lips through three
passages (the old study phrase, Ode to Joy, a Taps-style bugle call) with a lip tension per note
each (in tune within 20 c, secure, closest to Iowa), and Iowa's notes crossfaded as the tone
reference. The two-d lip: all 31 notes secure within 19 c (one-mode: four insecure or 27-56 c
off), every passage note in tune (rms 14-15 c; one-mode 23-26 c, 45 / 64 in the study phrase),
tongued notes speaking in 41-47 ms (one-mode 96-122). `scripts/trumpet_phrase_check.py` measures
the renders note by note. Open: the user listens.

#### The lip adopted (2026-12-03, the user: "2 lip is definitely better")

`trumpet_lab.LIP` = Fable's `fable_w10` (a test keeps them equal). Tried first, Newton et al.
2008's measured layout (the swing's resonance 0.5-0.7 of the note; `newton_*` in
`scripts/trumpet_lip2d_study.py --ratios 0.85 1.4 0.05`): at 0.5-0.6 the lips mostly don't speak;
at 0.7 / Q 1.5 the best four-note tone yet (4.1 dB mean vs Iowa mf, `fable_w10` 5.2), but over all
31 notes at a normal breath worse (tone cost 16 vs 6.75) with slow attacks (92-153 ms): not
adopted. The predicted gains (pitch at the horn's peak, smaller openings) didn't appear. The
thresholds at the player's tensions are already on F&T's line without a fit: 7.3 / 7.3 / 7.5 Pa/Hz
at written C4 / G4 / C5; the top is hard to start (G5 8.7, C6 13.8: open, a per-register mass law).

### TP3. Nonlinear propagation

**Built, experimental, off by default (2026-12-03):** `lips.simulate(..., nl=1.0)` in both
engines (`tests/test_trumpet_lips.py`: within 1e-9; the linear horn bit for bit). The 1D Euler
equations' quadratic terms in the leadpipe, cylinder and loops (radius 4.5-8 mm): the kinetic term,
the stiffness's adiabatic rise with pressure (gamma (P0 + p) over rho0 (1 + p / (gamma P0)): the
first version used gamma (P0 + p) alone, c + 1.7 v, 40 % too strong) and the advection, on the
acoustic velocity (each cell's 10 Hz mean removed: the lips' mean jet out of the throat drove the
leadpipe's entry unstable), a von Neumann-Richtmyer viscosity (1.5) and a guard (+-40 m/s, +-25 kPa).
What the numerics taught (each measured, `scripts/trumpet_brassiness.py`):
- explicit central advection is unconditionally unstable; central stepped by Adams-Bashforth 2
  failed from 5.7 kPa on written C4; **upwinding** is stable to ~10 kPa on low notes but damps
  ~10 kHz by ~20 dB over the cylinder (a numerical artefact: the nonlinear bugle has *less* energy
  above 8 kHz than the linear one);
- past ~10 kPa on written C4 / C5 the scheme fails into grid noise (138 dB); the lips drive the cup
  to +-45-60 kPa there (Fable's too-deep dips), far past a weakly nonlinear model.
Against F&T's Fig. 9 (the 20 dB bandwidth vs breath): linear 1.9-3.7 kHz flat at any breath; with
`nl` it rises (C5 2.8 -> 7 kHz over 4.6-15.6 kPa, C6 3.7 -> 6.5 over 13-24) but stays under F&T's
4-17 kHz. Part of that is the bell's on-axis beaming F&T measured (a baffled piston of 61 mm: ~+9-12
dB over our +6 dB shelf at 5-10 kHz; step 3). Level vs breath matches F&T's Fig. 1 (C4 92 dB(A)
at 3 kPa, theirs 92 at 3.3).

**Also found: the linear model is too bright above 8 kHz** (the bugle call's 8-16 kHz band -28 dB
re total, Iowa -51; 16-24 kHz -32 vs -76): a fault before any steepening, most likely the stiff
lip collision's clicks (`contact_k` 100, provisional) or the sound output's shelf. To find before
TP3 is judged by ear.

**Next for TP3:** replace the upwind terms by the established split: the cylinder's forward and
backward Riemann waves, each steepened by a conservative, shock-capturing Burgers step (TVD /
Godunov: low dissipation on smooth waves, stable at shocks), the linear grid unchanged
(Msallam, Dequidt, Caussé & Tassart, Acustica 86, 2000; Bilbao's nonlinear brass schemes).

#### TP3 rebuilt: the split (2026-12-03, second session; TRUMPET_HANDOFF.md task 1)

`varimu/woodwind/steepen.py` (the reference; its docstring is the method) replaces the upwind
terms in `lips.py` (`simulate(..., nl=)` as before; `nl` 0 bit for bit the linear horn); circuitsim's
`brass.rs` `Steep` the port (within 1e-9, `tests/test_trumpet_lips.py`). Per step, in the region's
chains (runs of cells between the valves' ports; the region now to 20 mm radius, the flare
included): w+- = (p +- Z_c U) / 2 at the nodes, each steepened by a conservative Burgers step (the
extra speed beta v, beta 1.2), the flux split by Lax-Friedrichs and reconstructed by MP5 (Suresh &
Huynh 1997), SSP-RK3 in substeps of Courant <= 0.2, the breath's mean removed; p and q rebuilt
from the corrections. Guards (named as such): substeps <= 64, the flux sees w within +-30 kPa.
`steepen.tube` (and its Rust twin `brass_tube`, bit for bit) is a straight lossless tube on the
horn's grid for checks. Tests `tests/test_steepen.py`; checks `scripts/trumpet_nl_check.py
[--soft] [--loud]` -> `reports/woodwind/trumpet/nl_check/`; `scripts/trumpet_brassiness.py
[--flux]`.

What the checks showed (each against a reference, not the model itself):
- **Fubini**: a 1 kHz, 3 kPa sine's 2nd and 3rd harmonics along a tube within 0.3 % / 1 % of
  Blackstock's solution up to sigma 0.47 (`test_fubini`).
- **The decomposition's time level matters most.** First built with U the mean of q's half steps
  either side (at p's time), a click riding a loud wave (the lips' closure on the trough) lost 5 dB
  at 8-16 kHz and 15 dB at 16-24 kHz in 0.8 m against the exact simple-wave (Poisson) solution,
  in either direction of travel: the click split into a part that moved with the wave and one that
  didn't. With U from the new flows (n + 1/2, where q's correction goes) the bands are within
  0.3 / 2.4 dB (`test_a_click_riding_a_wave_keeps_its_top`). The flux was not the cause: an
  entropy-conservative sixth-order flux (LeFloch, Mercier & Rohde 2002) damped the click the same.
- **Fluxes tried**: sixth-order central where MP5's limiter doesn't act (grew without bound beside
  shocks); entropy-conservative with MP5 at shock-forming faces and chain ends (stable after the
  fix, but within 0.4 kHz of MP5 on Fig. 9 and 0.3-0.5 dB at 8-16 kHz on the trumpet: not kept); a
  sixth-difference filter of the grid's top modes (no effect: dropped). MP5 everywhere stays.
- **Stable on all 31 notes at 12 and 25 kPa** (`--loud`). Before the w guard the low notes at
  18-25 kPa failed: the lips drive the cup to 140-370 kPa there (beyond an atmosphere; the linear
  horn's cup 200-240 kPa: Fable's too-deep dips), where the steepening's speed passes c.
- **F&T's Fig. 9** (20 dB bandwidth vs breath; linear 1.9-3.7 kHz at any breath): written C4 2.8 /
  3.7 / 6.5 kHz at 3 / 5.7 / 7.8 kPa (F&T ~4.2 / 9.9 / 14.4), then the shock regime from 10.6 kPa
  (19.6 kHz, 116-130 dB(A): a shock front arrives at 1 m as a spike, the radiated pressure being
  the outflow's derivative; ~10 dB louder than F&T's Fig. 1 extrapolated); C5 4.7 / 6.1 / 11.2 kHz
  at 9.6 / 12.2 / 15.6 kPa (F&T 9.9 / 13.4 / 17.7); C6 4.7-9.3 kHz at 13-24 kPa (F&T 7.8-16). The
  rise is right; it comes ~1.5x the breath late. Extending the region from 8 to 20 mm radius took
  C4 at 7.8 kPa from 3.5 to 6.5 kHz. Open: the bell's radiation (task 3) moves this measure.
- **Soft breaths** (~1.4x threshold, `--soft`): the steepening adds 5-9 dB at 4-8 kHz on C5 / G5,
  but takes 2.7-3.9 dB from 8-16 kHz and 7.5-10.6 dB from 16-24 kHz, where the linear model itself
  is 15-20 dB too bright (the sizzle, below). Not the flux, not the backward wave (steepening w+
  alone loses the same), not the decomposition (tube tests within ~1.5 dB); unexplained, open.
- **Speed**: ~10x the linear loop (4.6x real time against 0.4x on a shared machine). An option:
  contiguous padded chains so the MP5 stencils vectorize.

#### The sizzle (2026-12-03, second session; TRUMPET_HANDOFF.md task 2, first measurements)

The linear model's radiated top (soft C4: 8-16 kHz -35 dB re total, 16-24 kHz -38; Iowa mf -51 /
-76) is the model's physics, not numerics:
- **Not aliasing**: the same note at 192 and 384 kHz has the same or slightly more (8-16 kHz
  -33.5 / -33.0 dB, 16-24 kHz -33.2 / -33.1).
- **The lips' closure corners**: 70-85 % of the cup's and the lips' flow's > 8 kHz energy is within
  +-0.2 ms of a closure or an opening. The channel's area w h goes linearly to zero, so the flow's
  slope jumps; the radiated pressure on axis goes as the outflow's derivative, so a corner arrives
  as a step: a 1/f spectrum, flat per octave band as measured. The HF in the bore is broadband to
  48 kHz, strongest in the throat (nodes 2-10).
- **Not the collision**: contact_k 30 / 10, Q 1 or no contact leave it within ~2 dB (softer is
  brighter).
- **The lever, the closure's area law** (linear, soft C4 / C5, 8-16 and 16-24 kHz): F&T's S ~ x^1.5
  near closure, w h (h / (h + h_s))^0.5, h_s 50 um: -4 / -6 dB; h_s 100 um: -6 / -8; h_s 200 um: -8
  / -9; S ~ h^2 (brass.py's law) h_s 100 um: -11 / -13. Pitch moves 3-6 c, the cup level ~1 %.
  Still above Iowa; the bell's on-axis shelf (task 3) is the next suspect. **Adopted (the user,
  2026-12-03: "I definitely like the smooth lip closure"):** `trumpet_lab.LIP` has `area_exp`
  1.5, `smooth_m` 100 um. The TP3 numbers above were measured on the old closure.

#### Re-measured on the smooth closure (2026-12-03, third session)

The same scripts on `trumpet_lab.LIP` with the smooth closure (old closure -> new):
- **Soft notes** (`trumpet_nl_check.py --soft`; bands at 1 m re the total, 4-8 / 8-16 / 16-24
  kHz): linear C4 -31.0 / -34.9 / -38.1 -> -34.4 / -41.1 / -46.0; G4 -34.0 / -34.4 / -38.1 ->
  -34.4 / -41.1 / -46.2; C5 -37.5 / -33.1 / -36.4 -> -35.2 / -39.8 / -42.1; G5 -32.2 / -31.5 /
  -35.7 -> -37.2 / -34.8 / -44.9. The steepening's change (nl minus linear) stays the same
  shape: +0.4 / -2.0 / -9.1 dB on C4 (was -0.6 / -2.7 / -9.3), G5 +14.2 / -4.1 / -13.2. So the
  unexplained loss above 8 kHz on soft notes is still there.
- **Loud** (`--loud`): 62 of 62 finite at 12 and 25 kPa. The cup peaks at 15-317 kPa and the
  pitch jumps a regime (+200-370 c) on the low notes at a fixed lip tension, as before.
- **Fig. 9** (`trumpet_brassiness.py`, nonlinear, 20 dB width in kHz, F&T in brackets): C4 2.6 /
  2.8 / 3.0 / 3.5 / 6.8 at 2.2 / 3.0 / 4.1 / 5.7 / 7.8 kPa [2.4 / 4.2 / 6.6 / 9.9 / 14.4], then
  19.6 (the shock regime) from 10.6; C5 2.8 / 3.3 / 4.2 / 4.7 / 6.1 / 12.6 at 4.6-15.6 kPa [3.6 /
  5.2 / 7.3 / 9.9 / 13.4 / 17.7]; C6 3.7 / 5.6 / 6.5 / 9.3 at 13-24 kPa [7.8 / 10.0 / 12.7 /
  16.0]. Within ~1 kHz of the old closure everywhere: the closure doesn't set this measure. Level
  vs breath -0.4 to -0.9 dB(A) (C4 91.4 dB(A) at 3 kPa; F&T 92 at 3.3).
- **Phrases** (`trumpet_phrases.py`, `trumpet_phrase_check.py`): every two-d take in tune (64 /
  64, 30 / 30, 21 / 21; rms 12.9-18.4 c, was 13.7-20.5), tongued notes speaking in 34-46 ms (was
  34-47). The bands of the renders (dB re total, 4-8 / 8-16 / 16-24 kHz): bugle two_d -31.7 /
  -31.2 / -36.1, two_d_nl -16.9 / -33.0 / -49.4, two_d_nl_f -11.5 / -18.4 / -30.3; Iowa's notes
  in the same phrase -26.2 / -51.5 / -76.3. On whole phrases the closure took only 3-4 dB from
  the linear model's 8-16 kHz band (held soft notes: 6-8): the linear horn is still ~20 dB too
  bright above 8 kHz, and the nonlinear takes ~10 dB too bright at 4-8 kHz. The bell is next.

### TP6. The bell's radiation (2026-12-03, third session; TRUMPET_HANDOFF.md task 3)

**Method.** `varimu/woodwind/bell.py` (the BEM; its docstring is the method) and `radiation.py`
(the join to the horn). The 1D horn is cut inside the flare at 20 mm radius, the top of the
steepening's region, so no nonlinear cell is lost (7.2 cm behind the mouth; the plane mode alone
is exact at the cut to kr = 3.83, 10.5 kHz, above which only the 1D side's own neglect remains).
Past the cut, one rigid body of revolution: the cut as a piston (the plane mode's uniform
velocity), the flare's inner wall (`trumpet.PROFILE`), a rim turned through the wall's half
circle, the outer wall offset by 0.5 mm of brass (provisional), the bore filled behind the cut
back to a 0.15 m tail (provisional; the rest of the trumpet and the player aren't axisymmetric).
The Kirchhoff-Helmholtz equation with CHIEF points, constant panels: `varimu.mics.bor`'s double
layer plus a single layer added here. It gives, per frequency (25 Hz steps to 24 kHz, 153 panels,
~4 min on 6 workers, cached by the module's syntax tree): the impedance at the cut, the pressure on
the axis at 1 m and 5 ft, and the far-field pattern. In the loop the end node's L || R becomes the
BEM's admittance (plus the < 1 cell of bore past the last node as a series mass) fitted as a
nonnegative sum of R / L / C branches on fixed poles (NNLS: a physical network, so passive by
construction), on the bilinear transform's warped axis, stepped by the trapezoidal rule on the
node's step-averaged pressure (`lips.simulate(..., radiation=)`, both engines; `brass.rs`'s
`EndLoad`, the block-diagonal matrix as its nonzeros). The output is the BEM's transfer from the
cut's flow to a stated point as an FIR (its bulk delay removed). Points: Iowa's (a KM 84 at 5 ft,
anechoic, from the MIS site; on axis is the assumption, the site doesn't say) and F&T's (1-1.5 m on
axis, corrected to 1 m). Off by default (`trumpet_lab.RAD`, `blow(..., rad=)`).

**Predictions, written before the simulations** (from the linear chain, cup -> point, measured
first; below):
- Fable's h1 excess (Iowa mf minus Benade's loud cup asks the transfer for +14 dB at C4's h2, the
  model gives +5): not the bell. At 233 Hz ka = 0.26 and both bells are monopoles; the old L || R
  overstates the low-frequency radiation resistance by ~1.7 dB (0.61^2 (ka)^2 against L&S's
  (ka)^2 / 4), not 4-9 dB. Expect the harmonic steps to move by <= 2 dB.
- The handoff's "+9-12 dB on axis at 5-10 kHz" was a directivity *index*. On axis a piston's
  pressure per volume flow tends to 2x the monopole's, which the old shelf already gives; a flaring
  bell's curved wavefront should give less, not more. Expect the top on axis to fall a few dB.
- So: the sizzle bands fall with the top's loss (the bugle's 8-16 kHz band, linear, from -31 dB re
  total toward -38 to -40; still ~10 dB over Iowa's -51); Fig. 9's 20 dB widths fall too (moving
  away from F&T, whose rise we already reach ~1.5x the breath late); the upper resonances move flat
  a few cents (a plane-wave bell is known to sit sharp), which the player's per-note lip tension
  absorbs.

**The checks** (`scripts/trumpet_bell.py` -> `reports/woodwind/trumpet/bell/summary.json`;
`tests/test_bell.py`):
- The pulsating sphere's exact impedance, on-axis and far field: within 1e-4.
- Levine & Schwinger's unflanged pipe (their integrals evaluated, matching an independent
  evaluation to 4 digits; a 10 mm tube, the wall 2 % of the radius, the cut 10 radii in): |R|
  within 0.001-0.012 and l/a within 0.002-0.025 a for ka 0.25-3.5 (the finite wall lowers |R| as a
  small flange does); their far-field identities G(0) = (ka)^2 / (1 - |R|^2) and G(pi) / G(0) =
  |R|^2 within 0.1-0.3 dB to ka 3 (0.9 at 3.5).
- **Against a played trumpet's measured directivity** (2026-12-03, after adoption; the user fetched
  Bellows, Avila & Leishman's BYU dataset: `scripts/trumpet_directivity_byu.py` ->
  `reports/woodwind/trumpet/bell/byu.json`, `byu.png`): the first 100 partials of a played Bach 43's
  chromatic scale, 233-2085 Hz, 2521 points at 1.17 m, the player included. The data's bell axis
  (its beam's mean direction above 1.5 kHz) at 5.5 deg below horizontal (their text: "near -5
  deg"). Predicted: the front within 2-3 dB, the BEM's DI 1.5-3 dB low (from their text), the
  player's shadow behind. Measured, per band (BEM minus BYU in 15 deg bins from the axis, rms
  over the front / rear hemisphere; DI BYU / BEM): 200-500 Hz 1.0 / 1.6 dB, -0.1 / 0.3 dB;
  500-1000 Hz 1.0 / 1.4, 1.4 / 1.5; 1-1.5 kHz 1.4 / 1.7, 4.0 / 4.1; 1.5-2.1 kHz 0.6 / 2.0, 6.8 /
  6.5. The band DIs agree within 0.4 dB (the text's "~5 dB at 1 kHz" was my misreading of a rough
  figure). Single partials scatter +-2 dB: the real pattern ~2 dB wider at 25-50 deg around 0.9-1.4
  kHz (DI 0.8 / 2.6 measured at 932 / 1392 Hz, BEM 2.4 / 4.8), at 233 Hz the played trumpet ~2 dB
  louder to the side than on axis (a bare bell is omni there), and behind at 1.9 kHz the BEM ~4 dB
  louder (the player's shadow, the 150-180 deg bins +2.8-3.4 dB above 1.5 kHz). The data stop at 2.1
  kHz: the bell above that (the sizzle's region) is untested by them.
- Sensitivity (the cup -> point transfer): the mesh 2 -> 1 mm, the wall 0.5 -> 1 mm, the tail 0.15
  -> 0.3 m move it <= 0.4 dB; the cut 20 -> 16.7 / 12.75 mm <= 0.9 dB to 10 kHz, ~2 dB above
  (where the plane mode at the cut is the approximation). The tail matters not at all.
- The directivity against a played trumpet (Bellows, Avila & Leishman, Acta Acustica 9, 13, 2025:
  a Bach 43, 2521 points at 1.17 m; per-angle data at BYU ScholarsArchive "directivity/18", behind a
  bot check: the user would fetch it): DI 0.1 / 0.6 / 2.8 / 7.1 / 12.6 / 15.8 dB at 250 Hz-8 kHz
  against their ~1.5 / - / ~5 / - / ~15 (their text) and Weinzierl et al.'s 2.5 dB at 250 Hz, 5 at 1
  kHz, > 10 by 3 kHz. The bare bell is 2-3 dB under at 1-4 kHz and ~1.5 dB under at the bottom:
  the size of what the player's body and the rest of the instrument add (their shadow behind the
  player exceeds 10 dB at 311 Hz). The -3 dB half-widths 40 deg / 25 deg at 2 / 4 kHz against
  Masovic's coverage angles 80 / 40 deg (arXiv:2111.01900 Table 1.6, unsourced there).
- **The load's fit.** First as NNLS on fixed poles: 2.6 % p95, which moved the horn's peaks 2-10 c
  between runs that changed nothing physical: fit error, not physics. Now vector fitting
  (Gustavsen & Semlyen 1999) with a fixed pole at 0, anchored above 24 kHz to the plane wave
  leaving the cut whole (the BEM's Z is within 3 % of rho c / S from 19 kHz) at a low weight, no
  constant (Y(inf) = 0 behind the remainder's mass), then passivity (Re Y >= 0 to far past
  Nyquist) as the smallest change in the whitened LS metric. The free fit is 0.4 % everywhere (the
  BEM data's own causality floor, it seems: it doesn't fall with more poles) and dips below Re Y =
  0 at low frequency, where Re Y (1.4e-7 at 25 Hz) is under its error; the passive one is ~1.5 %.
  Measured where it matters: against the BEM's admittance used directly (no fit), the passive fit
  moves the horn's resonances <= 0.9 c and their heights <= 0.1 dB (the free fit 0.2 c).

**What the bell changes, linear** (open horn, cup -> Iowa's point, the old model at 1 m with its
shelf, both re h1 or scaled to 1 m):
- **Pitch**: brass.py's L || R bell is sharp of the BEM's by 0.5 / 1.5 / 2.7 / 2.8 / 4.3 / 7.2 /
  8.9 / 9.3 c at peaks 1-8 (85-903 Hz) and 13-29 c at 1-1.25 kHz (the BEM's admittance itself),
  peak heights within 1-4 MOhm. The direction is the known one: a plane-wave bell sits sharp at the
  top, its wavefront in the flare being longer than a plane's.
- **Fable's h1 excess is not the bell** (predicted): the harmonic steps re h1 move <= 1.5 dB (C4:
  +4.0 / +10.7 / +14.1 / +20.5 at h2-h5, was +4.8 / +11.3 / +13.6 / +19.9; Iowa minus Benade asks
  +14.1 / +15.5 / +22.6 / +27.1). The excess stays 4-10 dB on C4, C5 and G5. Left: Benade's cup
  isn't Iowa's player's (a different trumpet and player, fff), the lips, or the horn's impedance
  envelope (Fable 1.4).
- **The top on axis falls** (predicted in sign; larger than guessed): new minus old, third
  octaves: +0.8 dB at 1 kHz, -0.7 at 2k, -0.9 at 4k, -2.5 at 6.3k, -4.9 at 8k, -7.6 at 10k, -10.6
  at 12.5k, -10.1 at 16k, -8.6 at 20k. The bell's last 3 cm are a ~43 deg cone, so its wavefront
  leaves the mouth as a cap ~24 mm deep (~4 rad at 10 kHz across the mouth): it cancels on axis
  where the old shelf assumed a flat piston.

**Played** (the same scripts with `--bell`; the phrases' `_bell` takes, the lip tension per note
re-chosen on the bell's horn; final numbers after the fit's last fix, 15 targeted tests passing,
Rust within 1e-9 of the reference with the load, linear and nonlinear):
- **Soft notes** (`trumpet_nl_check.py --soft --bell`, 4-8 / 8-16 / 16-24 kHz re total), linear:
  C4 -34.0 / -47.3 / -54.0 (old bell -34.4 / -41.1 / -46.0), G4 -35.3 / -49.4 / -55.2, C5 -35.2 /
  -45.2 / -49.8, G5 -37.7 / -41.8 / -53.8: 4-9 dB less above 8 kHz. The steepening's loss at 8-16
  kHz on soft notes shrinks to 0-3.3 dB (was 2-4); at 16-24 kHz still 7-12 dB.
- **Loud**: 62 of 62 finite at 12 and 25 kPa with the load.
- **The phrases' top** (dB re total, 4-8 / 8-16 / 16-24 kHz; `check.json`):

  | take | bugle | ode | study |
  |---|---|---|---|
  | two_d (old bell) | -31.7 / -31.2 / -36.1 | -30.9 / -36.8 / -39.6 | -31.8 / -31.5 / -36.9 |
  | two_d_bell | -33.7 / -38.7 / -45.9 | -31.8 / -44.1 / -48.3 | -33.5 / -39.1 / -46.3 |
  | two_d_nl (old bell) | -16.9 / -33.0 / -49.4 | -23.2 / -42.1 / -53.8 | -17.0 / -32.6 / -50.3 |
  | two_d_nl_bell | -24.6 / -44.4 / -59.7 | -25.8 / -48.6 / -61.6 | -21.9 / -41.0 / -59.3 |
  | Iowa's notes | -26.2 / -51.5 / -76.3 | -28.6 / -60.2 / -79.2 | -26.4 / -51.0 / -75.9 |

  The user's recording on the same measure: -31.0 / -61.3 (0-7 s), -28.1 / -48.5 (90-108 s), nothing
  above 16 kHz (the mp3). With the bell and the steepening the 4-8 kHz band is within 1.6-4.5 dB of
  Iowa (was 3-9 dB over) and 8-16 kHz within 7-12 dB (was 18-19); the user's two passages bracket
  -44. The 16-24 kHz band is still 16-18 dB over Iowa: the rest of the sizzle (the closure, the
  steepening's top at soft notes: TP3's open item).
- **Pitch**: every bugle and ode note in tune, rms 9.5-9.7 c on the bugle (was 13.9-16.7) and
  11.2 / 17.3 c on the ode; the study 62-63 of 64 (one or two notes +50-57 c in the chromatic run's
  0.12 s notes, where the check is crude). Tongued speech unchanged (39-46 ms).
- **Fig. 9** (`trumpet_brassiness.py --bell`, F&T's point 1 m on axis; 20 dB width, nonlinear):
  C4 2.6 / 2.8 / 2.6 / 3.5 / 4.4 kHz at 2.2-7.8 kPa (old bell 2.6 / 2.8 / 3.0 / 3.5 / 6.8; F&T 2.4 /
  4.2 / 6.6 / 9.9 / 14.4), the shock regime from 10.6 kPa as before; C5 2.8-7.9 kHz at 4.6-15.6
  kPa (old 2.8-12.6); C6 4.7 kHz at 13-24 kPa (old 3.7-9.3). Further from F&T, as predicted.
- **But F&T's Fig. 9 isn't what Iowa's recordings show.** F&T's measure on Iowa's own notes
  (`reference.notes`, the middle half): pp C4 / G4 / C5 / G5 / C6 1.9 / 2.1 / 2.3 / 2.1 / 2.8 kHz,
  mf 3.0 / 3.1 / 3.3 / 3.5 / 3.7, ff 3.5 / 3.5 / 3.3 / 3.5 / 4.7. A real trumpet at ff, 5 ft on
  (presumably) its axis, reaches 3.5-4.7 kHz, where F&T's lines put a loud C4 at 10-14 kHz. The
  model with the bell (3.5-4.4 kHz on C4 at 5.7-7.8 kPa) sits with Iowa. So "Fig. 9's rise ~1.5x
  the breath late" (TP3) is a disagreement between references, 3-4x, not yet a model fault: F&T's
  figure was read off a plot (the handoff's ~2 kHz at 2 kPa, ~16 kHz at 8.5 kPa), their player is
  one professional; Iowa's KM 84 may be off axis (the site doesn't say), which would darken it.
  To settle it: F&T's figure re-read from the PDF (cache/woodwind/sources/trumpet/), or a third
  measured spectrum vs breath (Bellows et al.'s data are mf only).

**Status: adopted (2026-12-03, the user: "bell definitely sounds better, a more rounded sound").**
`trumpet_lab.blow` uses `RAD` by default (`rad=None` keeps brass.py's bell for tools built on it:
`lip_analysis`, whose test compares like with like); `trumpet_nl_check.py`, `trumpet_brassiness.py`
and `trumpet_phrases.py` play the bell only (their `--bell` / `_bell` options removed); the
old-bell renders and results are deleted. `lips.simulate`'s default stays brass.py's bell (the
engine's bit-for-bit reference). **The slide is not re-fitted** (measured first,
`slide_probe`): on the open notes whose slot middle stays put the bell moves the pitch only -1.6 to
-4 c (C4, G4, C5), and with this lip the pitch runs ~200 c across a slot, so the old fit's
criterion (the open notes' mean in tune at their slots' middles) jumps ~20 c with one ratio step at
a slot's edge (E5 -9 -> -32 c that way): a fit on it would chase that, not the bell. The player's
per-note lip tension absorbs the shift (phrases in tune). Cost: the BEM once per bell (~4 min on 6 workers, cached), the fit < 1 s, the load 49
states (~5 % of the loop), the output an FIR (offline). Open:
- the 16-24 kHz band (16-18 dB over Iowa) and the steepening's loss on soft notes (TP3);
- Fable's h1 excess (4-10 dB), now known not to be the bell;
- the references' disagreement on Fig. 9 (above);
- the player's body and the rest of the instrument (DI 2-3 dB under a played trumpet's at 1-4 kHz;
  the bare bell's, against Bellows' text; on their data the band DIs agree within 0.4 dB, see
  "The checks"); above 2.1 kHz no measured pattern tests it (BYU's partials stop there).

### Reference recordings (2026-12-03, a search; `real instrument samples/`, each with a README)

Nothing free is lyrical, unaccompanied, close, dry *and* has a public-domain score. Downloaded:
`Commons trumpet solo/` (Der gute Kamerad, 42 s, CC BY-SA, reverberant, a real phrase, score from
Wikipedia's LilyPond, sounds a tritone up; three Taps takes, public domain; a Flaggenparade signal;
an improvisation), `US Army Band bugle calls/` (public domain, reverberant), `PHENICX-Anechoic
trumpet/` (Aalto's anechoic orchestra parts, Beethoven 7 / Bruckner 8 / Mahler 1 trumpet parts
with note annotations, dry: academic / non-commercial only), `Philharmonia trumpet/` (single notes
and articulation exercises). The best candidate, **URMP** (CC0: isolated trumpet tracks with
scores and note annotations, Air on the G String, Arioso, ...), is a 12 GB archive behind Dryad's
bot check: the user would fetch it.

### Next session (2026-12-03)

The user: "the nl audio files sound the best for sure. Things are moving in the right direction";
build the proper nonlinear scheme; for the bell's radiation, the session's judgement. Handed to a
fresh session: **`docs/TRUMPET_HANDOFF.md`** (tasks 1-4: the split Burgers scheme, the >8 kHz
sizzle, the bell's radiation, the measured player on URMP). The user's own recording
(`real instrument samples/Trumpet/`, trumpet at 0-7 s and 1:30-1:48) has -48 to -61 dB above 8 kHz,
Iowa -51, the linear model -28: the sizzle is a model fault. URMP's trumpet tracks extracted into
`real instrument samples/URMP trumpet/` (README there).

### TP3 (old heading). Nonlinear propagation, the plan

A convective (Burgers) term in the cylinder's and leadpipe's cells, stable at the grid's step;
checked against F&T's Fig. 9 (the 20 dB bandwidth linear in blowing pressure, 2-16 kHz) and their
Fig. 6 (spectra vs pressure at C4 / C5 / C6), then Iowa's 1.5-16 kHz bands.

### TP4. The embouchure search (the flute's cells)

Per note and dynamic: lip tension ratio x breath x (the TP2 lip's free values), scored against
Iowa pp / mf / ff (h1-h12, bands) and F&T's threshold and level-vs-pressure curves, with
security, speech and pitch in the cost. Frozen into a config (the flute's `flute.json` pattern).

### TP5. The player

Iowa's tongued attacks measured (BRASS_PLAN BR0.1), the tongue's release, lip slurs, the valves'
timing, an embouchure per dynamic, vibrato; a passage beside a recording.

#### What real trumpeters do (2026-12-03, third session; TRUMPET_HANDOFF.md task 4, step 1)

`varimu/performance/articulation.py` (instrument-neutral: a recording and its notes in, per note
the transition's kind, attack, slur, ending, vibrato, wander, onset settling, swell, intonation;
its docstring defines each), `scripts/trumpet_performance_measure.py` ->
`reports/woodwind/trumpet/performance/summary.json` (per part `<name>.json`). URMP's 21 distinct
isolated trumpet parts (4,056 notes; the hall adds ~70 ms to endings: its last notes' decay) and
PHENICX-Anechoic's 9 orchestral parts (609 notes, dry; its score-aligned annotations sit tens of
ms off, so only the envelope-anchored attack and ending are used from it). The analyzer was
checked by eye on URMP's Jesu before trusting it (`dbg_urmp`): its first version read slow pitch
drift as 3 Hz vibrato and measured attacks from the previous note's tail; both fixed.

| measure | URMP lyrical | URMP articulated | PHENICX (dry) | the model now (bugle / ode / study) |
|---|---|---|---|---|
| attack, -20 -> -6 dB re held | 16.2 ms | 14.3 ms | **8.7 ms** | 6.3-8.7 ms |
| attack, -20 -> -3 dB | 27.0 ms | 21.5 ms | 12.5 ms | 8-11 ms |
| onset pitch re the note (first 30 ms) | -2 c (-16..+7) | -5 c (-17..+7) | (unusable) | **+11 to +36 c** |
| settles within 10 c | 65 ms (15-205) | 48 ms (15-125) | (unusable) | 30-40 ms |
| slur, pitch 10 -> 90 % | 40 ms (25-65) | 35 ms (20-65) | | 25 ms |
| slur's level dip | 3.1 dB | 2.5 dB | | 0.9-1.4 dB |
| ending, 70 % -> 10 % | 60 ms (hall) | 51 ms (hall) | **47 ms** | **20-23 ms** |
| pitch wander < 2.5 Hz | 4.0 c rms | 3.8 c | | **0.1-0.3 c** |
| level wander < 2.5 Hz | 1.1 dB rms | 1.4 dB | | 0.1 dB |
| intonation spread (robust sd) | 9.7 c | 11.7 c | | 2-19 c |
| swell (long notes' middle re ends) | +0.8 dB | +0.2 dB | | 0 |
| vibrato (>= 3 c rms, a clear 3.5-9 Hz peak) | 16 % of long notes, 4.1 c at 4.0 Hz | 9 %, 3.9 c | (44 %, 4.2 c) | none |
| transitions detached / legato-tongued / slurred | 41 / 36 / 10 % | 75 / 11 / 4 % | | (by the score) |
| a note's sounding share of its spacing | 0.97 (gaps ~12 ms) | 0.91 (~29 ms) | | |

Predicted before measuring: attacks ~10-20 ms with the model too slow (its "41-46 ms" from the key),
slurs 20-40 ms, light vibrato at 5-6 Hz on a third to two thirds of long notes. Measured: the
model's attack is **about a dry professional's** (6-9 ms against PHENICX's 8.7; URMP's 14-16 ms
carry their hall's smoothing): its "41-46 ms" was the delay from the key, which in a solo line only
shifts timing. **Hardly any vibrato** (shallow, ~4 c at ~4 Hz, on 9-16 % of URMP's long notes:
students playing Bach, Haydn and marches to a guide). And the model is **too exact**: it starts its
notes sharp where players come in a little flat, its pitch and level don't wander, its notes stop
in ~20 ms where dry players fade over ~47 ms, and long notes don't swell. Three versions of the
analyzer were wrong before this table (checked on synthetic notes since, `tests/test_articulation.py`):
it read slow drift as 3 Hz vibrato, measured attacks from the previous note's tail, and quantized
10 ms rises to its 5 ms hop.

#### The player (2026-12-03, third session; task 4, steps 2-3)

`varimu/woodwind/trumpet_player.py` (`Habits`, `LineNote`, `controls`: beside brass.perform,
which stays as it is; every habit's comment says its source), calibrated by
`scripts/trumpet_player_bench.py` (invented phrases that each isolate a habit: tongued notes,
slurs, long notes; one habit swept at a time, measured by the same analyzer ->
`reports/woodwind/trumpet/player_bench/`), `tests/test_trumpet_player.py`. What the bench showed:
- **Timing**: the model's sound starts ~20 ms after the tongue opens: each tongued note starts
  `lead_s` 20 ms early (onset error 0).
- **The attack doesn't follow the tongue or the breath** (release 4-26 ms, the breath built
  behind the tongue or rising with it: -20 -> -6 dB stays 6-9 ms): the lips' growth rate sets
  it, and it is already a dry player's. `tongue_release_s` 8 ms.
- **The lips can't move the pitch much**: 20 c of lip-tension noise gave 0.3 c of pitch, a lip
  offset of -50 c at the onset moved its first 30 ms from +7 to 0 c (-30 c adopted: +2 c), the
  settling time didn't change (the horn locks the pitch at once; players take ~50-65 ms).
- **The breath moves it**: +-10 % of breath is +-4-6 c and +-1 dB on a held note; a slow breath
  wander of 10 % rms under 2.5 Hz gives 3.9 c and 0.7 dB of wander (players 3.8-4.0 c, 1.1-1.4
  dB): adopted, a player's unsteady support. (The first version's noise, filtered at 2.5 Hz at
  96 kHz, was numerically degenerate and wandered 2.8 %, not 10: generated at 200 Hz since.)
- **Slurs**: the lips' retuning over 65 ms gives a 35 ms pitch move (players 35-40 ms); the level
  dip falls as slurs slow (2.3 dB at an instant jump, 0.6 dB at 70 ms) where players dip 2.5-3
  dB: the dip isn't faked with the breath (open).
- **Endings**: ~20 ms for any breath taper 4-70 ms: the model's oscillation runs near full
  amplitude until the pressure crosses threshold, then stops; dry players fade over ~47 ms. A
  property of the lip model's extinction, not the player's (open: the lip, or the threshold's
  hysteresis).
- **The swell** follows its setting (1 dB -> 1.0 dB): 0.8 dB (lyrical).
- **Per-note scatter** not needed: the model's own spread across 12 notes is 15 c (players 10-12).
- **On whole phrases two faults showed that the bench's phrases hid** (the study phrase: a
  chromatic run and trills of 0.08-0.12 s notes): 50 of 64 notes in tune (was 62), and with the
  steepening 8-16 / 16-24 kHz -24 / -28 dB (brass.perform's -41 / -59). Isolated: the 65 ms slur
  (with 20 ms both came back; the breath taper took only 2-5 dB, the wander added 7-12 dB). Note by
  note the hiss sat in upward slurs whose cup spiked to 24-59 kPa: a slow lip retune leaves the
  lips mistuned through the move, and kept at full pressure that transient swings the cup hard.
  URMP's slurs don't get faster on short notes (45 ms after notes under 0.2 s: a median 0.33 of
  the note; 34-40 ms after longer ones), so a slur takes at most a third of the note it leaves
  (`slur_share`, measured): the tuning came back (62-64 / 64), the hiss didn't. Players' slurs
  dip 2.5-3 dB, the model's lips none: easing the breath by 30 % through the slur (`slur_ease`, a
  calibration to that dip, not a claim about the mechanism) gives a 2.7 dB dip, the cup <= 23 kPa
  and the top back to brass.perform's within 0.3 dB. The 10 % breath wander still lifts 8-16 kHz
  ~5 dB through the steepening's peaks: 5 % adopted (about 2 c of wander against players' 4: a
  compromise, open).

Habits adopted (`trumpet_player.Habits`' defaults): tongue release 8 ms, lead 20 ms, the breath
built 20 ms behind the tongue, the lips' onset -30 c settling over 50 ms, a 40 ms breath taper at
endings, detached notes sounding 0.91 of their spacing, slurs of 65 ms at most a third of the note
left with the breath eased 30 %, a 5 % breath wander under 2.5 Hz, long notes swelling 0.8 dB, no
vibrato. Renders: `reports/woodwind/trumpet_phrases/*_player.wav` beside the old player's (README).
Open: the endings (the lips' extinction), the onset's settling (the horn locks the pitch at once),
the slurs' mechanism, the wander's compromise; then the interpretation (rules.interpret's timing,
breaths and phrase dynamics on a score: URMP's MIDI scores need a reader, slurs from their PDFs).

### If stuck

A Fable 5.2 handoff in `docs/fable/` (the flute's pattern): the faults measured, what was tried,
the sources, the question.
