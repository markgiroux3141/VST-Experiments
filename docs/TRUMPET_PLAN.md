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

**Adopted (2026-12-03, fourth session; the user: "sounding pretty good").** `trumpet_phrases.py`
plays only `trumpet_player` (the `brass.perform` and one-mode takes and their renders deleted); the
per-note lip tension moved to `varimu/woodwind/trumpet_tension.py` (shared with the pieces and the
bench; its cache key no longer includes a script, so editing a script doesn't re-run it); every take
also as `_plate` (the EMT 140, 30 % wet, -20 LUFS like the dry: `common.finish`; the response was
missing from this worktree's cache, so no plates had been written; the script now refuses to run
without it). The re-rendered dry takes are the same as what the user heard on every measure
(`check.json` identical to its precision: pitch 0.1 c, bands 0.1 dB, every habit; the lip-tension
table identical) but not byte for byte: Iowa's sample crossfades, which run no model, changed bytes
too, so it's the shared writer's or a library's last-bit rounding (the old files were overwritten
before the difference could be measured; not pursued).

#### Pieces: URMP's lyrical parts from their scores (2026-12-03, fourth session)

`scripts/trumpet_pieces.py` -> `reports/woodwind/trumpet_pieces/` (README the listening guide).

**The scores.** `varimu/performance/midi.py`, a standard MIDI file reader (no library installed).
URMP's `Sco_*.mid` are **concert pitch**: the trumpet track's first notes equal the recordings'
annotated pitches (Air G4 C5 Ab4 F4 Eb4 ..., Arioso D4 Eb4 F4 G4 C4 ..., the Arioso's track named
"Trumpet in Bb" included), and the PDFs are C scores. They are a notation program's **playback
export**: onsets on the grid, lengths humanized (legato overlaps of 4-86 ticks of 960, other notes
short by 15-97), velocities varied with no dynamics in the print, and the written-out trills (Jesu
bar 59's 32nd triplets, the Arioso's bar 12) played accelerating and slowing. The reader takes
written lengths from the onsets (a gap under 1/8 of a quarter is no rest; before a rest the end is
rounded up to that grid), drops the velocities, keeps the trills' timing. **The printed scores have
no slurs**: every curve in the three PDFs (109) joins two noteheads at the same height (ties, which
the MIDI merges). So every note is tongued as written, except the written-out trills
(`rules.written_trills`: six or more notes under 0.2 q alternating between two pitches, slurred
after the first, as `interpret` plays a marked trill; `trill_note` added to `analysis.ORNAMENTS`).
`rules.interpret`: a breath in a written rest now takes only the time the rest doesn't give it (it
added `breath_s` on top; BWV 1013's played movements have no rests, so no flute render moves).
The trumpet's lyrical habits `trumpet_player.LYRICAL`: detached notes sound 0.97 of their spacing
(URMP lyrical; on the annotations the held-out lyrical parts, Nocturne, Pavane, Chorale 1-2, and
the three test parts both 0.98, articulated 0.93).

**URMP's players, measured against the score** (`align` + `analysis`, all notes found):

| | Air | Jesu | Arioso |
|---|---|---|---|
| s per quarter | 0.875 | 0.865 | 0.763 |
| tempo arch (phrase end re middle) | 3.8 % | 6.5 % | 7.8 % |
| final ritard | 3.2 % | -0.6 % | 8.4 % |
| breaths (gaps > 0.1 s) / time each takes | 41 / 0.05 s | 94 / 0.03 s | 55 / 0.11 s |
| playing between breaths | 5.5 s | 5.3 s | 4.1 s |
| level contour / per note (rms) | 1.2 / 1.4 dB | 1.7 / 1.9 dB | 1.1 / 1.7 dB |

The interpretation uses the flute's styles at these tempos (`style_for` -> the slow anchor, Goff's
Sarabande: arch 0.28, final ritard 1.0, breath 0.64 s, phrases 8.2 s; the Arioso interpolated a
little toward the fast one). URMP's players played to a guide: their breaths take almost no time.

**Predictions, written before rendering** (the model measured as the recordings are):
- tempo arch 12-18 % (the Sarabande's rules measured 15 %) against URMP's 4-8 %; final ritard
  15-20 % against -1 to 8 %: **too much rubato** for these players;
- breaths: 21-35, each taking 0.5-0.6 s against URMP's 0.03-0.11 s; playing between them 6-8 s
  against 4-5.5 s; the Air ~25 s longer than URMP's;
- the level: an arch of 2-3 dB (URMP -1.5 to +0.6), contour 1.5-2 dB (URMP 1.1-1.7);
- articulation: attacks 6-9 ms (URMP 16-17 ms, its hall), endings ~20 ms (URMP 41-64 ms), every
  transition "detached" or "start" (> 70 %; URMP lyrical 41 % detached, 36 % legato-tongued): the
  model's tongue seals fully between notes where URMP's players often keep the air going;
- pitch: the notes' spread (robust sd) ~15 c against URMP's ~10; no vibrato (URMP's analysis flags
  2.8-5.5 c of movement on long notes, mostly wander);
- the written trills: URMP's player slurs them (or blurs them: the hall).

**Measured** (seed 1; `reports/woodwind/trumpet_pieces/<piece>.json`, the README's table; 18 min
for the three on 6 workers, each piece ~1.4x slower than real time):

| model / URMP | Air | Jesu | Arioso |
|---|---|---|---|
| tempo arch | 4.9 / 3.8 % | 8.8 / 6.5 % | 3.2 / 7.8 % |
| final ritard | 28.7 / 3.2 % | 12.5 / -0.6 % | 14.9 / 8.4 % |
| breaths, time each | 36, 0.65 s / 41, 0.05 s | 24, 0.70 / 94, 0.03 | 54, 0.28 / 55, 0.11 |
| level contour, per note (rms) | 0.45, 2.1 / 1.2, 1.4 dB | 0.62, 1.9 / 1.7, 1.9 | 0.49, 1.8 / 1.1, 1.7 |
| attack, ending | 6, 26 / 17, 42 ms | 7, 24 / 16, 49 | 6, 25 / 17, 64 |
| detached / legato-tongued | 25 / 59 % vs 39 / 45 % | 47 / 40 vs 77 / 10 | 16 / 56 vs 25 / 46 |
| intonation spread | 18.5 / 9.7 c | 11.8 / 9.3 | 16.9 / 8.7 |

Against the predictions: **right** on the final ritard (too much: 12-29 % against -1 to 8 %), the
breaths' time (0.28-0.70 s against 0.03-0.11; the Air 27 s longer), the attacks, the endings and the
wider intonation. **Wrong** on the tempo arch (3-9 %, as URMP's 4-8 %, not 12-18: measured over the
analysis's gap-delimited phrases it comes out small, as the flute's whole Sarabande did against
Goff), on the level contour (flatter than URMP's: 0.5-0.6 dB against 1.1-1.7; the rules' 3.2 dB arch
over 8 s phrases spreads thin, while URMP's players shape smaller groups), and on the transitions:
not mostly detached but **mostly legato-tongued** (the lyrical 0.97 share keeps the dip under 15 dB),
which is URMP's Air and Arioso; in Jesu URMP's player separates the quarters (77 % detached).
The written trills: URMP's player plays them slurred or legato-tongued at ~80 ms a note (Jesu 16
notes, the Arioso 7 then the held note, where 15 are written), as the model does.

**The intonation is the lip-tension table's, not the horn's**: within a pitch the render's notes
spread ~4 c, but each pitch's offset follows the table's (r 0.86-0.95): the table accepts any ratio
within +-20 c and picks the best tone, so Bb3 / C4 sit ~20 c flat, Ab4 / Bb4 ~20 c sharp, D5 / E5
~25 c sharp, every time. A trumpeter lips each note into tune.

**Options (the user's):**
1. **The table chooses by pitch** (within ~5 c on a finer ratio grid, then tone): cheap (~1 min, the
   pieces 18 min), but it re-renders the phrases the user approved (the same notes, retuned).
2. **A trumpeter's phrasing** in place of the flute's: the rules' amounts measured on URMP's held-out
   lyrical parts (Pavane, Nocturne, Chorale) as a third anchor beside Goff's; it would take the
   final ritard and the breaths' time toward URMP's (but those players followed a guide: a soloist
   takes more time), and a smaller-scale dynamic shape.
3. **Character from the score**: Jesu's separated quarters (a chorale melody over running triplets)
   are the player's choice; the rules can't see it. A per-piece articulation (the sounding share) is
   one number, measured on URMP's Jesu would be fitting the test.
4. The known faults stay (endings ~25 ms, onsets locked at once: the lip model's; TP5).

**The user's listening (2026-12-03): "very brassy compared to the reference", transitions "very
loud and almost snappy".** URMP's recording set-up (Li et al. 2018, Sec. III-D, Fig. 4; the paper,
not the dataset's doc): a treated 9 x 6 ft booth ("anechoic sound booth"), an AT2020 cardioid ~4 ft
in front of the player on the bell's line, students and ensemble players (the Hatch Hall photos are
the videos' backdrop: "recorded in a hall" above and in TP5's table is wrong; the ~70 ms "room
decay" there is the booth's and the players'). Predicted: the room and mic at most ~3 dB.
`scripts/trumpet_pieces_tone.py` -> `reports/woodwind/trumpet_pieces/tone.json`:

| held notes, the shared pitches | 4-8 kHz re total | 8-16 kHz | h6 / h8 / h10 | nearest Iowa (h1-h10 rms) |
|---|---|---|---|---|
| model, Air / Jesu / Arioso | -28 / -24 / -30 dB | -48 / -47 / -48 | -10 / -17 / -23 | mf / ff, 5-7 dB |
| URMP | -54 / -52 / -48 | -66 / -64 / -60 | -15..-22 / -29..-34 / -44..-51 | pp, 7 dB (mf / ff 14-16) |
| Iowa pp / mf / ff | -49 / -29 / -25 | -70 / -61 / -51 | | |

- **Mostly the dynamic**: URMP's students play these lines at an Iowa-pp top; the model at mf. A
  breath sweep on held notes (C4 F4 G4 Bb4 C5 at their table tensions, the steepening and bell):
  4-8 kHz -29.6 / -29.7 / -26.5 / -35.4 / -40.9 dB at 2.5 / 1.7 / 2.0 / 1.4 / 1.2x the threshold
  breath, all speaking, the pitch -9..-27 c sinking to -59..-88 c at 1.2x (predicted ~11 dB lower
  at 1.4x and no speech under 1.3x: the drop is right, the speech wrong).
- **The rest is the lips**: at 1.2x the model's top is still 7-13 dB over URMP / Iowa pp (h8 / h10
  -25 / -40 against Iowa pp's -33 / -54), and the linear bore gives the same 4-8 kHz there (-38.9
  dB): the soft notes' excess is the lip source's waveform, not the steepening (at mf the
  steepening adds ~3 dB at 4-8 kHz, ~6 dB at h6).
- **The snap** (per note joined to the one before; the onset re the note's held middle): the model
  overshoots +1.1 to +2.1 dB with a 2-8 kHz flash +2.6 to +4.3 dB; URMP -1.2 to +0.2 / -0.1 to +1.8;
  PHENICX's dry professionals +3.0 / -0.1 (they accent, but their attacks aren't brighter than the
  note). On the phrases the flash is 1.0-1.4 dB with the linear bore and 2.9-3.5 dB with the
  steepening on the same attacks: the attack's overshoot, steepened.

**Options (the user's):** (a) play the lyrical pieces softer (p), with a lip-tension table per
dynamic so the pitch holds (it falls 50-90 c), cheap, ~11 dB of the 20-25 dB; (b) the lips' soft-note
waveform (7-13 dB too bright at 4-8 kHz; the closure, TP2 / TP3's 16-24 kHz item): model work, a
candidate Fable handoff; (c) the attack without overshoot: the breath built behind the tongue
(`breath_lead_s`) and the tongue's release measured on the bench for overshoot and flash (the
bench only measured rise times), cheap.

#### Soft playing (2026-12-03, fourth session; the user: softer renditions, attacks or a
continuous breath for these legato pieces, and lip physics work if ours are sharper than real)

**What makes the soft notes bright** (held notes, concert C4 F4 G4 Bb4 C5, the steepening and
bell, measured at the cup and 5 ft):

| breath (x 7 Pa/Hz x f) | the lips close | 4-8 kHz | h6 / h8 / h10 | pitch (table tension) |
|---|---|---|---|---|
| 1.0 | never (0.07-0.68 mm) | -47.9 dB | -35 / -48 / -60 | -150 to -194 c |
| 1.2 | 4 % of the cycle | -40.9 | -17 / -25 / -40 | -59 to -88 c |
| 2.5 | 5 % | -29.6 | -16 / -23 / -27 | -9 to -27 c |

The top jumps (7 dB at 4-8 kHz, 15-20 dB at h8-h10) when the lips start to collide; without
collision the model's top is URMP's / Iowa pp's (Bromage 2007: "The lips close, or almost close,
once during each cycle in all but a few cases (some very quiet notes)"; area exponent ~1.8 at p
against ~0.95 at ff). The linear bore gives the same 4-8 kHz at 1.2x (-38.9 dB): at soft breath the
excess is the lips', not the steepening.

**The lip channel's air, built (opt-in, not adopted).** `Lip.chan_inert_m` and `Lip.chan_viscous`
(both engines, Rust within 1e-9: `tests/test_trumpet_lips.py`; off = the quasi-static jet bit for
bit): the unsteady Bernoulli equation along the channel with the jet's velocity a state, dp = rho/2
v|v| + rho l dv/dt + 12 mu d / h^2 v (Boutin et al. JASA 137, 2015: the channel's inertance
negligible at a trombone note's fundamental, "larger at higher frequency", and in the closing half
of the open phase the measured drop exceeds Bernoulli's; Hirschberg et al. 1990's Poiseuille term,
as air.py's reed). Estimated first: at 4 kHz the inertance (l 2 mm) is 0.6-1.4x the Bernoulli
resistance; viscosity 4 % of it over the open phase, 25-41 % near closure. Predicted -3 dB at 4 kHz,
-7 at 8 kHz; measured: 4-8 kHz -1.7 / -2.7 / +1.4 dB at 1.2 / 1.6 / 2.5x, h10 -6 dB at soft;
viscosity 8-16 kHz -6 dB at soft, little else. Real, small, not the cause: left off.

**The pitch moves 5-10x too much with the dynamic.** Iowa's trumpet (the same player at pp / mf /
ff, 32 notes, `reference.notes`): pp - mf +2.3 c (quartiles -2.8 / +4.6), ff - mf +10 c (+6 / +12)
(predicted within 10-15 c). The model: 40-60 c from 1.2 to 2.5x at the table's tension, 100-150 c
from its quiet non-closing regime. Fable's lip handoff named it (TRUMPET_LIP_FABLE.md section 6:
"15-50 c flat of the horn's peak and rising 40-70 c over a crescendo"; players within ~20 c).
**Newton's measured layout** (Newton, Campbell & Gilbert, JASA EL 123, 2008: on trombone the
dominant outward-striking resonance at ~0.55 of the note, an inward one at ~1.27, human lips' Q
1.4-1.6), tried with the existing parameters (`scripts/trumpet_lip_layout.py` ->
`reports/woodwind/trumpet/lip_layout/`: the opening's resonance 1.0-1.3x the note, the swing's
0.5-0.6x, Q 1.5 / 3): **all 24 layouts silent up to 2.5x** on C4 / G4 / C5 (predicted: pitch locked
to the bore). In this two-dimensional lip the opening is driven through the swing's lever, and a
swing mass-controlled at the note barely moves: the model can't take the measured layout without
restructuring (open; the Fable handoff below).

**The soft table** (`trumpet_tension.soft_table`; breath 1.3-1.75x x tension 0.975-1.0875, 1550
cells of 1 s, 30 min, cached): per note the quietest cell in tune within 15 c whose lips close at
most 1 % of the cycle. A player's soft playing: firmer lips, less air (the search over breath x
tension first found it: at 1.4-1.6x with the tension at 1.05-1.075 every note of C4 / G4 / C5 was
within 2-20 c and didn't close). Concert E3-F5 (written G#3-A5) have cells, all at the grid's top
tension 1.0875 (the firmest that speaks), breath 1.3-1.75x, 5-15 dB quieter in the cup than mf,
-14 to +6 c; written F#3 / G3 and A#5-C6 none (the pieces don't use them). `trumpet_pieces.py
--dynamic soft`.

**Attacks and joins** (`scripts/trumpet_attack_bench.py` -> `reports/woodwind/trumpet/attack_bench/`;
the Ode, every note tongued; the joins' dip / overshoot / flash re the held note, the 4-8 kHz band,
the pitch spread; `Habits.tongue_depth`, a legato tongue, added: 1 = the seal, as before, bit for
bit):

| | dip | overshoot | flash | 4-8 kHz | pitch sd |
|---|---|---|---|---|---|
| mf, sealed (the pieces so far) | -13.9 dB | +2.5 | +5.3 | -31.7 | 12.7 c |
| mf, one breath (slurred) | -4.7 | +1.5 | +3.9 | -31.8 | 12.7 |
| soft, sealed | -10.6 | -2.1 | +7.3 | -42.6 | 5.9 |
| soft, one breath | -1.1 | +2.7 | +5.9 | -38.1 | 17.0 |
| legato tongue 0.3-0.7, mf or soft; soft with the breath rising with the tongue | | | | | 53-65 c |

URMP's lyrical players: dip -10 to -14, overshoot ~0, flash 0-2 dB. Soft is 11 dB darker and in
better tune, with no overshoot; one breath takes the dips away. The legato tongue (and, at soft,
the breath rising with the tongue) knocks notes onto other resonances: not usable as is. **The
flash stays** (+6-7 dB at soft: the note's steady part is dark, its first cycles still collide).
Real brass attacks are the other way round: the upper harmonics build up later than the low ones
(Risset & Mathews, "Analysis of musical-instrument tones", Physics Today 22, 1969; the trumpet).

**Renders** (`trumpet_pieces.py --dynamic soft [--articulation breath]` -> `<piece>_soft*.wav`,
~18 min each set; `trumpet_pieces_tone.py --tag _soft[_breath]` -> `tone_soft*.json`):

| Air / Jesu / Arioso | 4-8 kHz | overshoot | flash | join dip | pitch sd | attack |
|---|---|---|---|---|---|---|
| mf (first renders) | -28 / -24 / -30 dB | +1.8 / +1.1 / +2.1 | +3.6 / +2.6 / +4.3 | -16 / -20 / -15 | 18.5 / 11.8 / 16.9 c | 6 ms |
| soft | -40 / -40 / -43 | -0.6 / -3.4 / -0.6 | +2.0 / +1.8 / +3.4 | -20 / -20 / -16 | 23.4 / 26.0 / 15.8 | 55-57 ms |
| soft, one breath | -38 / -39 / -40 | -0.3 / -4.0 / -0.2 | +2.2 / +2.8 / +3.7 | -6 / -10 / -6 | 22.0 / 24.3 / 16.4 | (few attacks) |
| URMP | -54 / -52 / -48 | 0.0 / -1.2 / +0.2 | +0.5 / -0.1 / +1.8 | -14 / -39 / -10 | 9.7 / 9.3 / 8.7 | 16 ms |

Soft takes 11-15 dB off the top and the overshoot away; the flash halves toward URMP's. Still 8-12
dB over URMP at 4-8 kHz, with h2-h5 now weaker than URMP's (the model's soft held notes h1-h5 0 /
-5..-10 / -10..-13 / -15..-17 / -19..-22 dB, URMP -3..-6 / 0..-3 / -5..-7 / -7..-8 / -12..-16:
centroid 1.8-2.1 against 2.4-2.8 harmonics). The intonation got worse in the pieces (16-26 c, the
Ode alone 5.9): the interpretation's dynamics (a 3 dB phrase arch, 1 dB per note, on the breath)
move the pitch through the lips' too-steep pitch-breath dependence; the phrase dynamics now come
through (level contour 2.9-3.4 dB against mf's 0.5 and URMP's 1.1-1.7). All notes found by the
alignment (0 lost).

**The user (2026-12-03): "the actual tone of the trumpet is good in the soft examples, but it's
horribly inconsistent. A lot of the time, the notes don't even sound, and when they do there's a
breaking up fluttering sound."** Measured per note (each note's middle 60 %: its level re the
piece's median note, the envelope's 4-40 Hz modulation, the share of 10 ms frames periodic and
within 50 c; the same on URMP; `trumpet_tension._note_health`):

| Air / Jesu / Arioso | silent (< -20 dB) | not periodic on its pitch | modulated > 1.5 dB | modulation median |
|---|---|---|---|---|
| URMP | 0 / 2 / 0 | 3 / 0 / 3 | 6 / 8 / 4 | 0.4-0.5 dB |
| mf | 0 / 3 / 0 | 9 / 3 / 4 | **92 / 54 / 129** | 1.0-1.2 |
| soft | **58 / 44 / 59** | **77 / 48 / 52** | 7 / 5 / 17 | 0.5-0.8 |
| soft, one breath | 76 / 51 / 72 | 70 / 48 / 62 | 29 / 10 / 37 | 0.8-1.0 |

40-50 % of the soft notes fail; the failing ones sit only slightly lower in the dynamic (median
+0.0..+0.6 dB against +0.3..+0.4): predicted to concentrate at phrase ends, only partly right. And
**the mf renders flutter too** (a third of their notes modulated over 1.5 dB, URMP's 1-4 %): not
heard as such so far. The mechanism, on G4 (concert, 1.7x, tension 1.05, three tongued notes from
the player): the lips oscillate on two horn resonances at once, 392 Hz and ~460 Hz, beating at
65-70 Hz with 45-50 % amplitude modulation (f0/2 -30..-36 dB, so not period doubling); the note
2 dB softer locks to 392 Hz alone. The firmer lips' own resonance (1.05 x 392 = 411 Hz) sits
between the two.

**Played as the player plays them** (`trumpet_tension.soft_check`; per note tension 1.0-1.075 x
breath 1.5-2.1x, three tongued notes the middle one 2 dB down; passing = all three periodic on
pitch and steady (modulation <= 1 dB, URMP's q90), the last in tune within 15 c and its lips closed
<= 2 % of the cycle): **no cell passed on any note, concert G3-F5** (368 cells, 19 min). On C4 and
G4 in detail: firmer lips (1.05-1.075) go quasi-periodic or jump to the next resonance (+270 to
+375 c); 1.0-1.025 are steady and on pitch only where the lips collide (4-5 % of the cycle, mf's
edge, 5-6 dB under mf); C4 modulates 1.2-2 dB in every cell, its mf cell too (2-3.3 dB). The lips'
Q toward Newton's human 1.4-1.6 (C4 / G4, tension 0.95-1.075 x breath 1.3-2.2x; predicted: steady
cells, some not colliding): Q 1.5 silent everywhere, Q 2 speaks in 15-16 of 24 cells and none
steady, Q 3 G4 3 steady in-tune cells (all colliding), C4 none. So the lip model has no stable dark
soft regime: its soft tone exists only at the edge of speaking. Not a parameter to tune; the
lip-physics handoff (`docs/fable/HANDOFF_TRUMPET_SOFT_LIP.md`; its write-up to `TRUMPET_SOFT_LIP_FABLE.md`). `trumpet_tension.soft_table` stays
the held-note table the `_soft` renders were made with (their reference, recomputed on demand).

**Open, the lips (a Fable handoff proposed, `docs/fable/`):** (1) the pitch's 5-10x too strong
dependence on the breath, so that soft notes need a different tension and a tension table per
dynamic (real players hold pitch within ~10 c pp-ff); (2) Newton's measured resonance layout,
which this lip can't play; (3) the attack's bright first cycles (Risset & Mathews: upper harmonics
late); (4) the legato tongue's mode hops. The targets are measured: Iowa's pitch by dynamic, URMP /
Iowa pp's soft top, the transitions' flash, F&T's thresholds.

**Answered by Fable** (`docs/fable/TRUMPET_SOFT_LIP_FABLE.md`, the door lip; the user adopts it as
it is). Its section 1.1 shows the 4-40 Hz modulation measure above is wrong both ways (2 ms frames
are shorter than a period: a steady bright note reads 1.7 dB, the 67 Hz beat reads steady), so
"the mf renders flutter too" and "C4 modulates in every cell" are not established; the beat at
firm tensions is. `lip_soft.steadiness` (cycle by cycle) replaces it.

#### Noisy joins (2026-12-03, fifth session; the user: "the note changes ... very noisy, almost
clicky. In the reference audio they're almost inaudible")

`scripts/trumpet_diag/join_noise.py` (`pieces`, `sim`, `probe [valves]`) ->
`reports/woodwind/trumpet/join_noise/`. Per note change: the energy above 500 Hz that lies off the
harmonics of both notes (STFT 20 ms / 2 ms hop, +-3 % masks), its peak from -40 to +60 ms re the
level of the held note after it (150-450 ms in); and the 8-16 kHz band's peak re the held note's
own 8-16 kHz. Predicted before measuring: the tongue's closure (the mouth pressure cut in 4 ms, the
lips left open as a conductance to a zero-pressure mouth), a click from the flow's reversal. Wrong.

| | joins | off-harmonic peak re note | 8-16 kHz burst over the note's own |
|---|---|---|---|
| URMP Air excerpt / Arioso excerpt | 17 / 31 | -31.6 / -33.2 dB | +1.6 / +1.4 dB |
| door soft / door mf (Air, Fable's) | 15 / 15 | -18.0 / -16.9 | +13.5 / +20.6 |
| today's lip mf, Air / Arioso | 15 / 30 | -18.6 / -15.6 | +10.7 / +7.7 |

The joins carry ~15 dB more energy between the harmonics than URMP's, and high-frequency bursts the
players don't have; the door doesn't change it. Not noise in the stochastic sense (the model has no
breath noise): the instrument plays two things at once for 20-40 ms. A tongued join traced on the
door (concert F4 -> G4, valves 1+2, soft, the cup and lips at 96 kHz): the valves start 32 ms
before the onset with the old note blown at full breath, valve 1 then valve 2 (through valve 1
alone) over ~16 ms; the tongue then cuts the mouth pressure for only ~12 ms (sounding 0.97 of a
0.6 s spacing), during which the horn still rings at 40-70 % of its level (its ring-down is ~30
ms); the lips restart into that ringing, on the new valves.

Two-note lines on the door (F4 <-> G4 with a valve change, F4 <-> Bb4 without; soft 1.5x / mf
2.5x; off-harmonic peak re note, median of three joins):

| variant | valve soft | valve mf | partial mf |
|---|---|---|---|
| tongued (LYRICAL) | -17.9 | -16.3 | -14.3 |
| the tongue never closes (the breath alone) | -18.6 | -15.6 | -12.0 |
| slurred | -22.2 | -21.0 | -23.0 |
| legato tongue (depth 0.5) | -18.3 | -16.1 | -7.4 |
| lips start on pitch (onset_cents 0) | -21.3 | -14.7 | -11.8 |
| a gentler attack (release 25 ms, breath with it) | -22.2 | -21.2 | -16.7 |
| linear bore (nl 0) | -18.4 | -19.9 | -15.0 (8-16 kHz 6 dB lower) |
| valves together in 5 ms, inside the tongue's seal | -21.1 | -17.4 | -14.3 |
| ... slurred (a 5 ms valve under a blown lip) | -17.9 | -18.4 | |
| a longer gap (sounding 0.90) | **-27.0** | **-24.8** | -17.5 |
| both | -24.0 | **-27.1** | -17.5 |

- The tongue isn't the cause (never closing it changes nothing): it is too short to stop anything.
- What helps most is letting the old note die before the new one starts (a gap 3x longer: 7-9 dB,
  most of the way to URMP's -32) and the valves moving inside that silence. URMP's players sound
  0.97-0.98 of their spacing and still join cleanly, so real players do this within a short gap:
  their joins dip 10-14 dB (the door's 6, Fable 5.4).
- A slow, staggered valve under a blown note is a half-valve smear; a sudden one under a blown note
  (slurred, 5 ms) is a click. Valve timing is provisional (`brass.VALVE_*`, from flute keys).
- The bore's steepening makes the bursts' top (6 dB of the 8-16 kHz at mf); a gentler attack takes
  2-5 dB off.
- Even the lip slur without valves (-23) is 9 dB over URMP: the glide's own transient, open.

So the clicks are mostly the player's coordination (valves vs tongue vs breath, the gap's length
against the horn's ring-down), partly the attack's speed (6 ms, URMP's 16), and the steepening on
top. It belongs to the adopting session's player retune (Fable's section 7, step 3), with this
measure as a check beside the dip / overshoot / flash. Sources wanted: measured valve stroke times
and valve-tongue coordination in trumpet playing.

#### The door lip adopted (2026-12-03, sixth session; Fable's section 7 from step 3)

The user, of Fable's soft Air: "we can go ahead and adopt door fully", as it is. Done in this order
(each value's source in its comment; `scripts/trumpet_door_fit.py`, results in
`reports/woodwind/trumpet/door_fit/`):

1. **The lip frozen**: `trumpet_lab.LIP` is the door (field for field `lip_soft.DOOR`, which is now
   an alias, as `lip_soft.GEO` is of `trumpet_lab.GEO`); the two-dimensional lip is kept as the
   record `trumpet_lab.LIP_2D` on `GEO_2D` (Fable's comparisons, the engine tests' fixture; nothing
   plays it).
2. **The breath's mapping** (before the slide and the table, because the table must hold at the
   breaths the player uses): F&T's Fig. 1 digitized (`scripts/digitize_ft1999_fig1.py` ->
   `data/datasheets/fletcher_tarnopolsky_1999_fig1.csv`, provenance beside it; the names are
   sounding pitch, their Fig. 4 has the same notes at 175-1050 Hz). Each of GC's notes was played
   "from pianissimo up to the fortissimo limit", so velocity 0 / 1 is his first / last point on a
   note, the level between even in dB (below: equal steps of log pressure were tried first),
   interpolated across his notes in log f; the door's breath for that level is read off its own
   measured level against breath at F&T's point (1 m on axis, dB(A), the steepening on, every
   note at its tension: `level`). `trumpet_lab.breath_pa(midi, vel, db)`; a phrase's dynamic and
   a swell are dB through it (`Habits.level_slope` is gone); `trumpet_lab.dynamic_of` is its
   inverse for studies that give the breath directly. `trumpet_lab.DYNAMICS` names the marks
   (below). `brass.BREATH_OVER` stays the tuba's.
3. **The slide** on the open notes' played pitch at the middle of their steady tension windows
   (`trumpet.tune_slide`'s criterion: the lips centred in their slots), at the map's pp / mf / ff.
4. **The tension table** (`lip_soft.table`'s rule, 0.025 steps then a fine pass at 0.00625 to the
   coarse neighbours, kept inside a steady run), at each note's pp / mf / ff breath, frozen with
   the slide and the map in `config/woodwind/trumpet.json` (`trumpet_door_fit.py write
   [--check]`); `trumpet_tension.table()` reads it. The old mf table, `soft_table` and
   `soft_check` are gone.
5. **The steadiness measure**: `trumpet_tension.note_health` (level, on-pitch share,
   `lip_soft.steadiness` with the cycles cut on the sound itself) in place of `_note_health`'s
   4-40 Hz envelope.
6. **The player**: the joins (below).

**The joins, predicted before measuring** (`scripts/trumpet_join_bench.py`: two-note lines,
valve / partial / three-valve changes, tongued and slurred, p and mf, against URMP's lyrical parts
measured the same way). No published trumpet measurement of piston stroke times, finger
asynchrony or valve-tongue timing was found (a search of JASA, Vienna Talk, ISMA, NIME, theses:
the valve-sensing trumpets publish no player data; the synthesis papers set valve paths by hand),
so `brass.VALVE_*` stays provisional. What was found: the tongue's contact in portato lasts
25.5 ms (SD 4.1), independent of tempo (Hofmann & Goebl 2014, alto saxophone, sensor reed:
https://www.frontiersin.org/articles/10.3389/fpsyg.2014.00690/full); a horn's valve slur has a
~15 ms noise band between the notes (Widholm, Forum Acusticum 2005); one trumpeter's lips keep
oscillating after the tone's end (Hruška et al., Vienna Talk 2015). The horn rings down with an
amplitude time constant Q / (pi f), ~30 ms at 400 Hz for its Q of 36-38 (Fable 2.2).

- A seal of 25 ms before the tongue opens (the saxophone's contact), the pistons moving inside it
  and arriving 2 ms before it opens: the off-harmonic peak at the joins from about -17 dB (the door,
  today's player) to about -25, between join_noise's "together" (-21 / -17) and its longer gap
  (-27 / -25); the dip from -6 / -7 to about -10 dB (the ring decays ~9 dB in 25-30 ms); the
  pitched share stays at or over 0.96 (the ringing horn is still periodic, which is how URMP's
  joins dip 10-14 dB while sounding 0.97 of the spacing).
- A 40 ms seal: about -28 dB and a -13 dB dip (URMP's), the pitched share about 0.95.
- A slower tongue release (8 -> 16 ms): the rise toward URMP's 15 ms, the flash ~1 dB lower,
  the off-harmonic peak 1-3 dB lower (join_noise's gentler attack: 2-5 dB).
- Slurred valve changes don't move with any of these (the pistons can only move under the blown
  note): they stay near -21 dB.
- The new mapping puts mf at a higher breath on the low notes (Fable 5.6: the door is a dynamic
  soft per breath), so mf's 8-16 kHz bursts grow by a few dB with the steepening.

**What the fits found** (`reports/woodwind/trumpet/door_fit/`; `level.json`, `map.json`,
`slide.json`, `table.json`; the first passes kept as `*_first.json`):

- **Level against breath** (`level`, 31 notes x 0.8-8 x 7 Pa/Hz x f, the steepening on): the
  door is 5-13 dB(A) under GC at the same pressure (most on the low notes, whose energy sits in a
  fundamental the A curve discounts), and keeps growing past his saturation: 117-122 dB(A) at
  25 kPa where GC tops out at 112. The lowest five notes jump to the regime above over ~5x.
- **The map changed once.** Equal steps of log pressure along GC's curves put mf 18-24 dB over
  pp (his curves rise steeply above threshold: concert C5 81 / 91 / 97 / 104.7 / 108 dB(A) at
  pp / p / mp / mf / ff). Iowa's trumpeter plays mf 8.7 dB over pp (median of 32 notes, q25-q75
  7.9-10.0; Iowa's ff files are levelled at mf, +0.3 dB, so they place nothing above mf). So the
  velocity is even in level between GC's pp and ff (a keyboard's dB law) and mf is 0.35 of his
  ~25 dB range: `DYNAMICS` pp 0, p 0.15, mp 0.25, mf 0.35, f 0.65, ff 1.0 (mf from Iowa; the rest
  provisional). The door's breath: pp 0.9-1.4x, **mf 1.35-1.9x (2.2-2.4x on the six lowest
  notes)**, ff 3.2-5x. The one measured trumpeter's mouth pressures agree: Fréour, Caussé &
  Cossette (CFA 2010, subject 2) blew mf at 1.6x on Bb3 and 1.2x on Bb5 (2.63 / 7.75 kPa), which
  the door, quieter per pascal, needs a little more breath to match. **So by level Fable's "mf"
  (2.5x) was nearer a forte, and the new mf sounds darker than Fable's mf takes.**
- The map never asks for a breath under the door's softest steady cell or over its loudest
  (under ~1.0x the top notes double their period, Fable's soft edge; over ~4-5x the low notes
  jump): the door's pp on A5-C6 is 1.0-1.4x, 0-4 dB over GC's pp; G#4, A5-C6 stop at 2-3.2x, so
  A#5 / B5's ff is ~100 dB(A) against GC's 112.
- **The slide**: the open notes at the middle of their steady windows played 8.8 c flat at
  Fable's -3.9 mm (on the steepened bore; the linear bore reads 3-10 c sharper at mf); the secant
  converged at **-9.18 mm** (mean +0.8 c), `trumpet_lab.SLIDE_DOOR_M`.
- **The table**: steady at pp, mf and ff at one tension and closest to pitch at mf gave 26 notes
  within 2 c but left G#5-C6 without a cell (pp's period doubling) and G3 / G#3 / C#4 / G#4 10-18 c
  off. With the map's pp clamped, the grid down to 0.95, and ff preferred (15 c of cost) instead
  of required: **31 of 31 notes, mf 4.2 c rms (Fable's 0.025 grid: 8.7), worst +12.6 (B5)**. G3 is
  set by hand to the cell that keeps its ff (1.175: -17 c at mf; in tune at 1.24 it can't play
  louder than mf, the regime above takes over at 2.5x): `table.json`'s `chosen`. A#5 / B5 are
  insecure (their neighbours aren't steady) and have no steady ff.

**The joins, measured** (`scripts/trumpet_join_bench.py`, `reports/woodwind/trumpet/join_bench/
summary.json`; the F4 <-> G4 valve change and the F4 <-> Bb4 partial, tongued, p and mf averaged;
the C4 <-> D4 three-valve pair reads -57 dB because at those pitches the two notes' harmonic masks
cover nearly everything above 500 Hz, so it is left out):

| variant (LYRICAL +) | valve: off-harmonic / burst / dip | partial: off-harmonic / burst / dip |
|---|---|---|
| before (a ~4 ms seal, the pistons under the blown note) | -18.5 / +4.8 / -11.6 | -17.4 / +7.1 / -9.0 |
| a 25 ms seal | -21.9 / +7.2 / -19.4 | -24.3 / +6.7 / -19.1 |
| 25 ms, the pistons inside it | -20.2 / +6.7 / -20.5 | -24.3 / +6.7 / -19.1 |
| 40 ms, the pistons inside | -26.8 / +0.8 / -27.1 | -22.9 / +0.8 / -26.2 |
| 40 ms inside, release 25 ms | -26.7 / +0.9 / -33.1 | -29.9 / -0.2 / -37.1 |
| 8-16 ms seals inside, release 16-25 ms | -14.4 to -16.1 / +5-7 / -19 to -24 | -18.5 to -22.1 / +6-7 / -18 to -25 |
| **30 ms inside, release 12 ms (adopted)** | **-26.1 / +3.0 / -24.0** | **-25.1 / +1.6 / -24.5** |
| 35 ms inside, release 12 ms | -29.2 / +0.7 / -29.6 | -24.9 / +0.5 / -27.6 |
| URMP's lyrical parts (whole parts, a treated booth) | -30 to -32 / +1.4 to +2.1 / -10 to -14 | |
| PHENICX-Anechoic's professionals (dry, 8 parts, 347 joins) | -21.6 / +7.5 / -26.3 | |

- The prediction for the off-harmonic peak held (-24 at 25 ms, about -27 at 40); for the dip it
  was wrong: the silence the ear hears is the seal plus the new note's own build-up (15-20 ms
  before it is audible), so the dip is -19 to -33 dB, not -10 to -13. Short seals don't help:
  with 8-16 ms the pistons can't fit inside, and the valve change is noisier than before.
- **Dry players' joins dip -26 dB and carry +7.5 dB bursts**: URMP's near-inaudible joins are
  the booth and microphone filling the gaps (and the lyrical style; PHENICX's parts are
  orchestral, articulated). The dry render is held to the dry players' dip, and is heard as URMP
  was in a room (the `_plate` takes). The adopted coordination: off-harmonic 7-8 dB under before
  and 4 dB under the dry players, bursts +2-3 dB, dip -24, flash ~0 (URMP 0-2), the rise 11-14 ms
  (URMP 15, PHENICX 10), the attack's -20 dB point on the written onset (0 ms; `lead_s` 0.02
  unchanged).
- Slurred valve changes stay at -20 dB off-harmonic and +5 dB bursts in every variant (the
  pistons move under the blown note), as predicted: Widholm measured a ~15 ms noise band in a
  horn's valve slur, so some of it is real. Lip slurs without valves: -30 dB.
- The pitched share of the spacing (the old note on its pitch, 10 ms frames): 0.93-0.96 in every
  variant (URMP by the same pitch tracker 0.87-0.93, by its annotations 0.94-0.98; PHENICX 0.70).

**The player's other habits on the door** (`scripts/trumpet_player_bench.py`; the old values
were set on the two-dimensional lip):

- The attack: `tongue_release_s` 0.008 -> 0.012 (the joins above; onset error 0 ms, rise 11.4).
- `stop_s` 0.030, `valve_margin_s` 0.002 (new: the joins above).
- The onset's scoop and settling: gone on the door (-30 c of lip offset leaves the pitch within
  1 c: the horn locks it at once), as before; kept, it costs nothing.
- The ending: 32-36 ms for any taper (players 40-45: the lips stop at threshold), as before.
- Intonation: the door's pitch follows the lips' tension, not the breath (the breath's 5 %
  wander moves it 0.2-0.6 c, players ~4; the spread note to note 3.5 c, players 10-12). New
  habits on the tension: `lip_scatter_cents` 50 (a normal draw per note; 20 / 40 / 70 c gave a
  spread of 4.3 / 7.3 / 9.5 c, held under the players' so each note stays well inside its
  steady window of about +-0.0125 in ratio) and `lip_wander_cents` 30 (20 / 40 c: 2.9 / 5.6 c of
  wander). The Ode: 6-7 c spread over three seeds, 30 of 30 notes clean in each.
- **An upward lip slur's overshoot** (`slur_overshoot_cents` 60, `slur_settle_s` 0.04, new): the
  open-horn slur E5 -> G5 at mf hung 75 c over E5 for the whole note with the lips moved straight
  to G5's tension; 30 c still hung, 60 and 100 land at p, mf and f. Provisional (model knowledge:
  a player lips up past the note; no measurement found).

**Fable's "not run" checks** (`scripts/trumpet_door_checks.py`, `reports/woodwind/trumpet/
door_checks/`; on pitch = 80 % of 10 ms frames within 50 c, steady = cycle sd under URMP's q90):

- Lip slurs across partials (written C4-G4-C5-E5-G5 and back, 0.35 s): every note on pitch at p /
  mf / f with the overshoot; **the ascending notes F4 / Bb4 / D5 / F5 read unsteady (cycle sd 1-2
  dB) where the same notes descending are steady (0.2-0.6)**: open (whether it is a beat between
  partials or the slur still settling in a 0.21 s middle).
- Valve slurs through half-valve (written C5 down chromatically to F#4 and back, 0.3 s): 13 of 13
  on pitch at every dynamic, 0-2 unsteady (cycle sd 0.7-0.9 dB).
- The legato tongue (depth 0.5) on the same line: clean at p / mf, one F4 lost at f.
- Three seeds of the Ode at mf: 30 / 30 / 30 notes clean.
- Breaths above 3.2x (the level step): most notes steady to 5-8x; G#4 and A5-C6 to 2-3.2x.
- The steadiness measure on real players: URMP's notes of 0.25 s or more read a cycle sd median of
  0.18-0.27 dB, q90 0.67 / 0.71 dB on Jesu / Arioso (1.9 on the Air's trills), alternate cycles
  q90 0.05-0.10 (`scripts/trumpet_steadiness.py`). Fable's 0.25 dB line, right for a dry
  simulated held note, fails half of URMP's notes; a played note's line is URMP's q90, 0.7 dB
  (`trumpet_tension.STEADY_SD_DB`); the table keeps 0.25 (`lip_soft.STEADY_SD_DB`).
- F&T's Fig. 9 (`scripts/trumpet_brassiness.py`, the steepening on): the 20 dB bandwidth grows
  with the breath, slower than F&T's at mid pressures (C4 at 4.1 kPa 2.3 kHz against their ~6.6;
  C5 at 7.5 kPa 4.7 against ~7.3) and reaches theirs at the loudest (C4 10.6 kPa, C5 15.6 kPa:
  19-20 kHz). Fig. 9 and Iowa's own notes disagree 3-4x (TP6): left as it is.

**The renders** (2026-12-04; `reports/woodwind/trumpet_pieces/README.md`,
`reports/woodwind/trumpet_phrases/README.md` the listening guides):

- The pieces at mf and soft (p), whole parts against URMP's: joins between the harmonics -25 to
  -30 dB (the two-dimensional lip's mf renders: -16 to -19; URMP -30 to -32), bursts +3 to +6
  (were +8 to +21; URMP +1.4-2.1), dips -21 to -23 (URMP -10 to -14 in its booth; PHENICX dry
  -26), flash 0.1-0.8; 0 notes lost and 99.5-100 % steady at both dynamics (the old soft takes
  lost 40-50 %); attacks 12-14 ms (URMP 16-17); endings 32-38 ms (URMP 42-64); intonation 7-10 c
  (URMP 9-10), wander 2-3 c (3-5). Tone: mf nearest Iowa mf (8.8-9.9 dB), soft nearest Iowa pp
  (10.2-10.9; URMP's own player: pp, 6.6-7.6); soft's 4-8 kHz -45 dB re the whole (URMP -48 to
  -54); the fundamental as strong as h2 (URMP's 3-6 dB under): the door's, Fable 5.5.
- The phrases: the Ode 30 / 30 in tune (6.8 c rms), the bugle 21 / 21 at mf and at f; the study
  57 / 64: its fast lip trill (written C5 / E5 at 12.5 notes a second) misses the upper note by
  74-135 c, and one lip slur up arrives ~90 ms late (open: the upward lip slurs).
- Files of the old lip not re-rendered (`trumpet_phrases/*_two_d_*`, `trumpet_pieces/
  *_soft_breath*`) are marked in the READMEs for deletion (the session couldn't delete them).

**The wider, freer door, an option for the user** (Fable's step 2, no longer a gate; not
adopted): `$VARIMU_TRUMPET=wide` (`trumpet_lab.VARIANTS`: smooth_m 0.75 mm, swing_open 1.0) gives
its lip, slide, `config/woodwind/trumpet_wide.json` and output folders (`door_fit_wide/`,
`join_bench_wide/`, `reports/woodwind/trumpet/wide_door/`, README the listening guide). The same
fits: its breath mf 1.0-1.65x / ff 2.7-4.2x (louder per pascal, as Fable found), the pp at the
grid's softest breath (0.8x) on most notes, steady to 112-122 dB(A) on every note; the slide's
secant bounced on the windows' grid (-9.18 mm -1.7 c, -11.18 +3.1, -9.89 +2.3, -6.06 -6.4) and the
best measured, the adopted door's -9.18 mm, was kept; the table 31 / 31, mf 2.2 c rms, every ff
steady. The pieces on it: h1 about 1 dB under h2 (the adopted door's level with it; URMP's 3-6
under), nearest Iowa mf at mf (6.9-7.9 dB against 8.8-9.9), brighter (4-8 kHz -36 / -41.5 dB at mf
/ soft against -42 / -45; URMP -48 to -54), joins 1-4 dB noisier, 0 notes lost. The user's call.

**The wider door adopted (2026-12-04; the user: "this sounds much better, and I like wide door a
lot, we can probably adopt this")**: `trumpet_lab.LIP` is it (`replace(LIP_DOOR, smooth_m=0.75e-3,
swing_open=1.0)`), the door kept as the record `LIP_DOOR` (`lip_soft.DOOR`); its fits are the
trumpet's (`reports/woodwind/trumpet/door_fit/`, the door's in `door_fit_door/`; the config written
from them is byte for byte the variant's) and the slide unchanged; `VARIANTS` is empty. The pieces'
renders are its (copied from `wide_door/`). The joins re-checked on it (`join_bench/`, the door's
bench in `join_bench_door/`): the adopted coordination (30 ms stop, the pistons inside, 12 ms
release) gives valve -25.1 / +7.0 / -25.9 and partial -22.6 / +3.6 / -24.2 (off-harmonic / burst /
dip); a 35 ms stop -23.9 / +3.5 / -28.1 and -20.9 / 0.0 / -25.4; 40 ms with a 16 ms release -27.5 /
+2.1 / -31.2 and -18.4 / +2.1 / -29.8: longer stops trade noise against bursts within the bench's
2-3 dB scatter, so the player is kept. Open (beside the above): the thresholds (1.6-1.9 Pa/Hz
against F&T's 4-8: the wide lip speaks too easily at the bottom of the range), the top 6-12 dB
brighter than URMP's booth recording at mf.

#### Upward lip slurs (2026-12-04, seventh session; TRUMPET_HANDOFF.md task A)

`scripts/trumpet_slur_study.py` (-> `reports/woodwind/trumpet/slur_study/`): lines played alone or
the whole study phrase, any `Habits` field set (`--set`), several seeds; per note the cup's cycles
band-passed 0.75-1.3 f0 (each cycle's period in cents, 5 ms bins, the time until they stay within
50 c), the phrase check's own reading (`trumpet_phrase_check.py`: the radiated d/3-5d/6,
`pitch_hz`), `note_health`, the cup's two strongest lines, each note's drawn lip offset, the level
at the start of `note_health`'s window.

**Predictions, written before measuring** (the handoff's suspects): the trill's upper notes read
flat because the D5 regime builds late (the lips' 26 ms move plus the horn's ~20 ms ring,
Q / (pi f)), a mixture of the dying Bb4 and the growing D5 in the window, not because of the
overshoot (that would read sharp); the closing leap E3 -> F5 locks on the 5th partial while the lips
sweep up through it (the old E5 -> G5 hang); the ascending notes' unsteadiness either the overshoot
still settling (descending slurs have the same breath ease but no overshoot) or a beat with the old
partial.

**What it was**:

- **The leap**: in isolation it landed (+7 c); in the phrase its F5 drew a lip offset of -68 c
  (`lip_scatter_cents` 50, per note), which cancelled the +60 c overshoot: the regime stayed on the
  5th partial pulled sharp (614 Hz, -225 c). With the scatter off it landed (-0.6 c). Across six
  seeds the same draws, taken into the slur itself, sent notes to the partial above (draws of +74
  to +91 c) or below, where tongued notes, already speaking, hold against the same draws. The
  prediction (a hang while the lips sweep through) was half right: the hang, but from the draw.
- **The trill**: the upper note switches ~30 ms after its onset (the lower ~20), then alternates
  +-40-60 c cycle to cycle while the old regime dies (a beat); the radiated sound arrives a few ms
  later, so the check's 27-67 ms window straddles the switch (as predicted). The scatter isn't it
  (off: still -49 to -77 c); `slur_ease` 0 and a 20 ms settle barely move it; a faster lip move
  does (`slur_share` 0.15: -15 to +43 c).
- **The ascending notes' unsteadiness**: no second line (one partial and its h2), so no beat: the
  new note was still building in `note_health`'s window (-11 dB re its middle at 70 ms on F4, a
  3 dB residual in the window's first 20 ms, 0.1-0.4 after). Smaller overshoots (30 / 40 c) and a
  shorter settle left it (up 0.9-1.3 dB); so did `slur_ease` 0 (my prediction that the eased
  breath starved upward slurs was wrong); the lips' retune over 40 ms instead of 65 removed it.

**Adopted** (`trumpet_player`):

- The lips find a slurred note's partial at its own tension (past it on an upward slur), then
  settle to the note's intonation draw over `slur_settle_s` (the draw no longer rides the slur).
- `slur_share` 0.33 -> 0.2: 0.33 was URMP's *sound* (a slur after a note under 0.2 s takes a median
  0.33 of it), but this is the lips' move, and the partial speaks after it.
- `slur_s` 0.065 -> 0.04: on the 0.35 s lip slurs the sound's slur (10 -> 90 %, as URMP's) 31 ms,
  upward 35 (was 43), the dip 2.8 dB (was 2.0); URMP's lyrical / articulated medians 41.5 / 36.3 ms,
  q25-q75 26-66, dips 2.5-3.1. Valve slurs 14.5 ms (20).

| the study phrase (64 notes), off by 50 c by the phrase check's reading | seeds 1 / 2 / 3 / 4 / 5 / 6 |
|---|---|
| before (7713dca) | 6 / 8 / 5 / 4 / 6 / 9 (38 of 384) |
| the slur's aim re-centred, `slur_share` 0.33 | 5 / 4 / 7 |
| re-centred, `slur_share` 0.2 (and with `slur_s` 0.04, adopted) | 0 / 1 / 1 / 1 / 0 / 0 (3 of 384) |
| re-centred on lip slurs only (valve slurs to the draw), `slur_share` 0.2 / 0.15 | 8 / 13 of 384 |

The three left are valve slurs and the valve trill (written G#4 and E5 landing the partial above,
the second on a +82 c draw; written C#4 with a -100 c draw, 57 c flat), not lip slurs. The slur line
(`trumpet_door_checks.py slurs`, 0.35 s): unsteady 0 / 0 / 0 at p / mf / f (was 4 / 2 / 2); on
three seeds of the slur study the ascending notes' cycle sd 0.21-0.33 dB, the descending 0.09-0.14
(was 0.9-1.3 / 0.3-0.5). Valve slurs 0 unsteady; the legato tongue and the Ode as before (one
legato F#4 at f, one Ode note at seed 1: the same in 7713dca's checks). The renders
(`trumpet_phrases.py`): the study 64 / 64 in tune (was 58), the linear take 63 / 64; the Ode and the
bugle bit for bit as before (tongued). The study's 4-8 kHz rose 3.9 dB re the whole: every section
within 0.4 dB of before except the closing leap, whose G5 now sounds as written, held 1 s. The
pieces (re-rendered at mf and soft; only their written trills are slurred): the trill notes within
50 c 43 / 43 at mf, 42 / 43 soft (Jesu's last, concert A4 0.11 s, +84 c; the committed player
missed two there, +72 and +131); the rest of the pieces' measures as before, 0 notes lost.

#### The lip near its threshold (2026-12-04, seventh session; TRUMPET_HANDOFF.md task B, cheap checks)

`scripts/trumpet_threshold_study.py` (`sweep`, `sens`, `cands`, `levels` -> `reports/woodwind/
trumpet/threshold_study/`), `scripts/trumpet_onset_cycles.py` (-> `reports/woodwind/trumpet/
onset_cycles.json`). Nothing in the lip changed.

**Predictions**: a supercritical start (onset and extinction within 10 %, near the time-domain
1.6-1.9 Pa/Hz, ~13-20 dB over the first doubling); the threshold about linear in the lip's mass and
in 1 / Q, raised by lips held shut at rest, little moved by the eye; the model's onsets within
+-5 c from ~5 ms.

**The bifurcation** (a held note, the tongue open, the breath 0.12 -> 3 x 7 Pa/Hz x f over 4 s and
back, the player's breath turbulence; the cup's band at the note, 10 ms frames): the note starts on
the way up at 2.34 / 2.13 / 3.92 Pa/Hz (concert Bb3 / Bb4 / Bb5) and dies on the way down at
**1.61 / 1.67 / 3.31**, which is the linear threshold (1.63 / 1.72 / 3.38): supercritical (nothing
plays below the linear threshold; the gap on the way up is the slow sweep's bifurcation delay), the
level continuous from zero, ~10-11 dB per doubling near threshold and ~8 above (F&T: "rises sharply
from zero as the blowing pressure exceeds the threshold value p0, and settles down to a slope of
about 5 to 15 dB per doubling", their players ~15). So the fault is where the threshold sits, not
its kind: at the map's pp (0.9-1.4 x 7 Pa/Hz x f, GC's own threshold region) the lip blows 4-6 x its
threshold, at mf 2.5-5.4 x.

**What sets it** (`lip_soft.threshold`, Pa/Hz at concert Bb3 / Bb4 / Bb5; one change at a time):

| the trumpet's lip and | threshold |
|---|---|
| as it is | 1.63 / 1.72 / 3.38 |
| the opening's Q 4 -> 2 / 8 | 2.99 / 3.15 / 4.50 ; 0.94 / 1.00 / 2.95 |
| the swing's Q 1.7 -> 0.85 / 3.4 | 1.86 / 1.94 / 4.76 ; 1.35 / 1.39 / 2.27 |
| the eye 0.75 -> 1.5 mm (the door's) / 0.4 | 2.48 / 2.61 / 4.98 ; 1.12 / 1.19 / 2.41 |
| swing_open 1.0 -> 0.8 (the door's) | 1.90 / 2.01 / 4.13 |
| the mass law x0.5 / x2 | 0.83 / 0.95 / 1.77 ; 3.50 / 3.42 / 7.21 |
| lips held shut at rest by 0.1 / 0.3 mm | 2.40 / 2.49 / 4.14 ; 4.49 / 4.60 / 6.27 |
| a rest gap of +0.1 mm | 1.30 / 1.39 / 2.97 |
| the width x0.5 / x2 | 2.31 / 2.25 / 4.89 ; 1.27 / 1.45 / 2.65 |

F&T's players: 4 (KB), 7 (GC), 8 (NH) Pa/Hz, proportional to the note. The lips held shut (F&T's
own account: "if it is assumed that the lips are initially held closed, then ... this pressure will
be that which is needed to force the lips open against the lip tension"), a lossier opening (Q 2
is inside Newton, Campbell & Gilbert 2008's 2-5) and a heavier lip reach their range.

**The onsets, cycle by cycle** (tongued notes after a 40 ms gap, 0.25 s or more; the start at
-20 dB re the note's middle in its band, after the gap's minimum; cents re its own steady pitch;
medians):

| ms from the start | 0 | 5 | 10 | 15 | 20 | 25 | 30 | 35 | 40 | 45 | 50 | 55 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| URMP (281 notes): cents | +59 | +31 | +42 | -17 | -15 | -13 | -14 | -14 | -8 | -5 | -4 | -1 |
| URMP: level re the middle (dB) | -13.5 | -9.2 | -5.6 | -3.8 | -4.0 | -2.5 | -2.3 | -1.9 | -1.7 | -1.4 | -1.1 | -1.0 |
| the model (the Ode, 3 seeds, 54 notes): cents | -71 | +15 | +31 | +5 | +6 | +1 | +2 | 0 | -1 | -1 | -1 | -1 |
| the model: level (dB) | -13.6 | -7.0 | -2.5 | -1.1 | -0.6 | -0.2 | -0.1 | 0 | -0.1 | -0.1 | -0.2 | -0.2 |

URMP's first 15 ms are the attack's noise; then the players sit 13-17 c flat to 40 ms and come up
over the next 15-20 ms, their level building over ~50 ms. The model's note is up in 15 ms (-1 dB)
and on pitch from 15 ms (within 10 c: 35 ms median, URMP's 156 including their wander). The analyzer
wasn't missing it. One cause fits all three faults: far above threshold the oscillation grows fast
(the growth rate rises with the distance above it) and the nonlinear regime locks its pitch at once.

**Candidate lips** (`cands`, `levels`; one tongued 0.6 s note with the player's attack and ending
at the breath that gives the trumpet's mf level in the cup's fundamental, the trumpet's tension
table unrefitted, so the pitch isn't meaningful; the levels dB(A) at F&T's point against GC's
at the same pressure, F&T Fig. 1, at 1.2-2.5 x 7 Pa/Hz x f; the notes concert Bb3 / Bb4 / Bb5,
the levels at C4 / C5 / F5):

| lip | threshold (Pa/Hz) | dB per doubling | mf re threshold | rise (ms) | ending (ms) | level re GC (dB) |
|---|---|---|---|---|---|---|
| the trumpet | 1.6 / 1.7 / 3.3 | 11 | 5.4 / 4.5 / 2.5 x | 16 / 8 / 6 | 42 / 21 / 18 | -5 to +4 |
| lips shut by 0.2 mm | 3.4 / 3.5 / 5.0 | 14-15 | 2.8 / 2.3 / 1.9 x | 20 / 11 / 6 | 50 / 29 / 18 | -7 to -1 |
| lips shut by 0.3 mm | 4.5 / 4.7 / 6.1 | 15-16 | 2.3 / 2.0 / 1.7 x | 18 / 13 / 6 | 53 / 32 / 19 | -8 to -1.5 |
| shut 0.3 mm, the mouth x1.4 wide | 4.4 / 4.6 / 5.9 | 14-15 | 2.2 / 1.9 / 1.7 x | 16 / 12 / 4 | 49 / 27 / 18 | -6 to +0.4 |
| shut 0.3 mm, the eye 0.5 mm | 4.3 / 4.5 / 5.7 | 14-15 | 2.2 / 1.9 / 1.8 x | 28 / 13 / 5 | 51 / 29 / 21 | -7 to -1 |
| the opening's Q 2 | 2.4 / 2.7 / 4.3 | 11-12 | 3.8 / 2.9 / 2.0 x | 31 / 17 / 11 | 42 / 20 / 17 | (unsteady: cycle sd 1.0-1.5 dB on Bb3 / Bb4) |
| the mass law x2 | 2.8 / 2.9 / 6.5 | 11-12 | 4.1 / 3.4 / 1.7 x | 25 / 16 / 23 | 51 / 28 / 20 | (Bb5 unsteady, 0.8 dB) |
| the mass law x1.5, shut 0.2 mm | 4.8 / 5.0 / 7.4 | 15-17 | 2.3 / 2.0 / 1.7 x | 24 / 15 / 10 | 65 / 37 / 22 | -13 to -5 |
| URMP / F&T / PHENICX | 4-8 (F&T) | ~15 (F&T) | | 16-17 (URMP) | 42-64 (URMP), 40-45 (PHENICX) | 0 |

Onsets: only the heavier lips start flat (the mass x2 -30 c for 20 ms on Bb3, -20 c for 10 ms on
Bb4; x1.5 shut 0.2 mm -31 / -20 c over the first 10 ms on Bb3) and build like URMP's (x1.5 shut
0.2 mm on Bb4: -16 / -10 / -5 / -3 dB at 0 / 5 / 10 / 15 ms, URMP -13.5 / -9 / -6 / -4); the
shut lips alone build as fast as the trumpet. None makes URMP's 15-40 ms plateau 13-17 c flat;
none lengthens the top's endings (Bb5 18-22 ms). Options for the user in the handoff.

#### The warbling B3 (2026-12-04, seventh session; the user, of `jesu_soft_excerpt`: "the 4th note
#### ... sounds bad and warbly")

The note is concert B3 (written C#4, 1-2-3). Across Jesu (notes of 0.25 s or more) it is the only
unsteady pitch: 12 of 14 at soft and at mf, cycle sd 1.7-1.9 dB, **alternate cycles 3-4 dB apart (a
period doubling)**, where every other pitch reads 0.1-0.3 (B4 / C#5's unsteady notes are the 0.11 s
trills). It predates this session's player changes (tongued notes).

- The table's cell is an island: B3 is the one note `secure: False`. Per ratio at pp / mf / ff
  (`door_fit/table.json` coarse): 0.95 doubled at mf; 0.975 steady +2 c; 1.0-1.025 doubled at pp;
  1.05-1.125 steady everywhere but +24 to +40 c. The fine pass chose 0.969 (in tune) beside the
  doubled cells; its neighbours play at 1.04-1.075.
- My prediction (the attack's -30 c and the intonation draws push the lips into the doubled region,
  which then persists) was wrong: with the dip, the scatter and the wander all off, B3 between
  F#4s (Jesu's figure, the lyrical player, three seeds) still doubles 12 / 12 soft, 10 / 12 mf, at
  -15 c: the table's cell was steady only from silence. At 1.05 it doubles 3 / 24 (+18 c), at 1.075
  0 / 24 (+24 c).
- The horn plays 1-2-3 ~24 c sharp, as a trumpet does (its valve loops each tuned alone); URMP's
  players play B3 in tune with their other notes (16 notes: 0.0 c re their median, the parts
  themselves ~16 c above A440): a trumpeter kicks the third slide out (or lips it down) without the
  note breaking. The model can't lip it down 24 c without doubling, and its horn has no movable
  slide (the loops are fixed per horn build; brass.py and trumpet.py stay untouched).

Options (the user's): (1) B3's tension at 1.075 by hand, as G3's was (steady, 24 c sharp; the
pieces re-rendered, ~30 min); (2) a third-slide kick on 1-2-3 (and 1-3): a movable loop in the horn
and the engine, the fits re-run (~2.5 h) and B3 tuned in at a robust tension, as players do. **The
user chose (2)**, "the proper thing to do".

#### The third slide (2026-12-04, seventh session; the user's option 2)

**Built** (`trumpet_lab.Kicked`, `KICK_NOTES`, `KICK_M`, `note`, `n_valves`;
`radiation.without_casing`; `scripts/trumpet_kick_fit.py`; brass.py, trumpet.py and the engines
untouched):

- The kick as tube in series with the bore: a fourth "piston" just after valve 3 (in the
  cylinder, `KICK_SPAN_M`), its loop its 30 mm windway plus `kick_m`, pressed with the fingers on
  the kicked notes, unpressed elsewhere. Only concert B3 (written C#4) is kicked: E3 (the other
  1-2-3 note), F3 and C4 (1-3) play in tune at their neighbours' tension unkicked. The slide's move
  is a piston's stroke from the kick's own random stream (`trumpet_player`: the three fingers'
  draws unchanged): provisional, a third slide's ring is moved by a finger, unmeasured.
- **A piston has a casing, a slide doesn't**: brass.build keeps half a loop cell's air at each
  junction, so the unpressed kick lowered the open horn's resonances 0-5 c (by position, so no
  slide move could cancel it; its docstring's "1e-4" holds for the impedance's size, not its
  peaks). `radiation.without_casing` takes that air off again for valves named `slide: ...`, in
  `radiation.prepare` and `trumpet_lab.net_for`: unpressed, the impedance is the three-valve
  horn's to 1e-9 at every fingering (a test). In the time domain the kick's two open port cells
  skip the bore's wall losses (lips.py's port cells), a difference the oscillating lips amplify as
  they amplify any: the Ode on the kicked horn against the three-valve horn differs per note by up
  to 11.8 c / 1.5 dB (rms 2.2 c), and a 1e-6 change of the lip's mass on the same horn by 11.4 c /
  1.6 dB (rms 2.1 c): a different realization of the same playing, the instrument unchanged.
- **The kick's length** by the main slide's criterion (B3's mf pitch at the middle of its longest
  steady window at the map's pp / mf / ff; predicted 35-45 mm: the window's middle at +33 c, 30 mm
  lowering it ~24 c): 30 mm +8.7 c, 40 mm +1.5, **42.1 mm -0.2 c** (`door_fit/kick.json`), B3's
  window 1.025-1.125, its middle 1.075, its neighbours' tension. 42 mm of tube is the slide out by
  ~21 mm (provisional: plausible for a kick, unmeasured).
- **B3's tension refitted** (`trumpet_kick_fit.py table`, B3 only; `door_fit/table_before_kick.json`
  the record): 1.075, secure, -0.1 / -0.2 / -3.8 c at pp / mf / ff (was 0.969, insecure, -0.7 /
  -0.4 / -19.9); the table 31 / 31, mf 2.2 c rms; config/woodwind/trumpet.json rewritten (only B3's
  row changed, `kick_m` recorded). B3's breath map kept (fitted unkicked).

**Checked**: B3 in Jesu's figure (F#4 B3 tongued, 0.82 s, the lyrical player, three seeds) 0 / 24
unsteady at soft and mf (was 23 / 24), cycle sd 0.09-0.25 dB, -6 c median (-13 to +4, the
player's intonation spread); Fable's checks as before (the slur and valve lines 0 unsteady, the
legato F#4 at f and the Ode's one note as in 7713dca); the phrases 64 / 64 (both takes), the Ode
30 / 30, the bugle 21 / 21; the study over six seeds 4 of 384 off (3 before the kick): one new, B3
itself in the 0.12 s chromatic valve slur at seed 6, which jumps a partial up for ~50 ms while all
four pistons move and settles in tune by 70 ms (open: the transition, not the note).

**The table's margin** (the pieces re-rendered on the kick: B3 0 of 14 unsteady in Jesu at soft
and mf, was 12 / 12; but concert C4, written D4 on 1-3, doubled on 4 of 17 soft notes, alternate
cycles 3.7-3.9 dB, where it had 2 before: a different realization of the same fault). C4's table
tension 1.0375 sat at its steady window's (1.025-1.1) low edge, 64 c from the doubled 1.0 cell,
and the player moves the lips about it (a 50 c sd draw per note, 30 c of wander, the attack 30 c
low); `secure` asked only that the next coarse cells be steady. Across the table, the margin to the
nearest unsteady coarse cell at pp or mf: written B5 60 c, D4 64, A#5 69, every other note 95 or
more. **The rule** (`trumpet_door_fit.MARGIN_C` 75 c, 1.5 x the draw's sd: each cent short costs a
cent of pitch) and those three refitted (`table --notes 60 80 81`; `door_fit/table_before_margin.json`
the record): C4 1.075, +8.8 c at pp and mf, +3.3 at ff (1.0375: +0.1); A#5 1.219 +0.4 c; B5 1.219
-4.9 c (was +12.6, the table's worst); the table 31 / 31, mf 2.9 c rms (2.2). C4 in context (from
D5, A4 and E4, as in Jesu; soft and mf, three seeds): 0 / 36 unsteady, +6 c median. C4's 1-3 is
nearly in tune (+6 c at its window's middle), so it isn't kicked. Rows changed this session: B3,
C4, A#5, B5.

**The renders** (the phrases and the pieces at mf and soft on the kick and the margin): the study
64 / 64 (`study_nl`; the linear take 63, its chromatic F#4 a partial high), the Ode 30 / 30, the
bugle 21 / 21; the pieces' trills as before (43 / 43 at mf, 42 / 43 soft). Notes of 0.25 s or more
unsteady (all period-doubled): Jesu 0 / 190 at soft and mf; the Air 7 / 249 soft (written E4 x3, D4
x2, C4, A4) and 1 at mf (D5); the Arioso 4 / 310 soft (E4, B3, C4 x2), 0 at mf. The committed
renders read the Air soft 97 % and the Arioso soft 99 % steady: those are the low register's
intermittent doubling at soft, not this fault's (open).

### If stuck

A Fable 5.2 handoff in `docs/fable/` (the flute's pattern): the faults measured, what was tried,
the sources, the question.
