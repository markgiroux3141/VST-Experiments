# Why the oboe and the clarinet struggle to get their notes out: findings

Claude Fable 5.2, 2026-12-02/03, answering `docs/fable/HANDOFF_REEDS.md`. Nothing is committed
and no existing file is edited: the tools are in `varimu/woodwind/fable/reeds.py`, the scripts are
`scripts/fable_*.py`, the tests `tests/test_fable_reeds.py` (9 pass), the results and listening
files in `reports/woodwind/fable/<r1|r2|r3|r3b>/` (each with a README).

**The build that follows from this is `docs/fable/HANDOFF_REEDS_ADOPT.md`** (2026-12-03, after the
user listened; read "After the user's listening" below before the sections it corrects).

Tags: **[code]** read in the source, **[measured]** run here (script and output named),
**[literature]** read in the paper by a search agent this session (table or figure given),
**[docs]** from the plans, **[estimate]** my arithmetic, **[memory]** unchecked.

## The short version

| | Status | The cause, in one line | What fixes it |
|---|---|---|---|
| R1 oboe low attacks | diagnosed; the attack fixed on a variant whose held C4 / D4 warble (see the corrections) | the low notes are blown under their own threshold and start on a mode near 4 x the note that a 1.4 kHz, lightly damped reed destabilizes; the octave on re-attacks is the cone's own second register, favoured by a second resonance at 1.98 x the first | a lip-damped reed started by the tongue, and the tube's second resonance a little over 2 x the first |
| R2 oboe second register | diagnosed; one part of three fixed on the bench | the vents' chimneys have no viscous loss (the first register's resonance under the note 6-10 dB too strong); at pp the notes are blown at their threshold; at mf C#5 / D5 start on modes above the note (R1's reed again) | the clarinet's hole loss in the double reed engine; then R1's reed |
| R3 clarinet clarion attack | diagnosed; a fix demonstrated on the bench | no physics is missing: the note grows as the theory says for its breath, and the bench's mf is blown where players blow pp; the tongue's slow release seeds it 8 dB low | a player's attack: the breath's overshoot (the fast release I added was heard as a pop and is dropped: see the corrections) |
| R3b the twelfth with no vent | diagnosed; a fix demonstrated on the bench | with the reed's damping chosen by ear (q_r 0.38) the twelfth's mode grows as fast as the fundamental on E4-G4; lips damp a real reed 2-4 times more | a reed at 1.8 kHz with the lip's damping, q_r 1.0 (a tone decision) |
| R4 oboe soft range | not worked; one audit finding | with the lips on, the model's reed has lost the pressure recovery Almeida measured | see R4 |

The tool behind all four is a **linear stability analysis** (`fable.reeds.modes`): the tube's
impedance on the engines' own grid at complex frequency, the reed's linearized admittance at its
static equilibrium, and each resonance's growth rate (dB/s) and frequency with the reed on. It
says which regime an attack finds first. Checked: the tube equals `oboe_design.input_impedance`
to 1e-9; the reeds' admittances equal the slope of their static curves; the clarinet's
exponential stage in the time domain grows at the predicted rate (E5: 327 dB/s run, 355
predicted; A5 503 / 603) **[measured: `tests/test_fable_reeds.py`, `scripts/fable_clarinet_growth.py`
with the trace in R3 below]**.

## The parameter audit

| Value | In the model | Source says | Verdict |
|---|---|---|---|
| Oboe k_s, p_M without lips, C_P, S_c | 1.04e10 Pa/m², 35 kPa, 0.8, 4 mm² | Almeida, Vergez & Caussé 2007 (arXiv physics/0607011), Fig. 13 caption (the rising-pressure branch; falling: 27 kPa, 8.86e9), Sec. IV.B.1, eq. 17 text **[literature]** | as measured |
| Oboe rest opening | 3.4 mm² without lips, 0.87-1.54 mm² with (p_M 9-16 kPa at the same k_s) | "around 2 mm²" typical (Sec. III.B.1); no measurement with lips anywhere ("artificial lips were not used", Sec. II.C) **[literature]** | the lips are a guess |
| Oboe flow maximum | at p_M / 4.1 without lips, **p_M / 3.36 with** [measured: this session] | "usually between 1/4 and 1/5 p_M" (Sec. IV.A) **[literature]** | **the lipped reed has lost the recovery**: (S / S_c)² falls from 0.6 to 0.08 [estimate] |
| Oboe low notes' breath against the reed | 3.8-3.9 kPa at p_M 13 kPa: gamma 0.29-0.31, exactly at the static flow maximum (3.87 kPa), so the reed's negative resistance is ~0 | Ob1's 3.7-4.0 kPa on Bb3 at every dynamic (Fuks & Sundberg 1996, Table A5) **[docs]**; Colinot et al. 2021 (Acta Acustica 5, 33), Fig. 3: a saxophone's first register is born at gamma 0.4 with its fold near 0.3 **[literature]** | **played under the threshold, at the fold** |
| Oboe reed resonance and damping | 1397 Hz, 3000 1/s (Q 2.9) on A#3-C4; 1.4-4.5 kHz, 3000-6000 1/s elsewhere; 12000-20000 1/s soft | nothing measured with lips. Grothe 2014 (bassoon, no lip, off the bocal): 1306 Hz, Q 4.3 "a rough estimate" (Table 3.2); Guillemain 2004 (synthesis): 3150 Hz, q_r 0.5; Colinot 2021: 672 Hz, q_r 1 (from Muñoz Arancón 2016, a saxophone in playing) **[literature]** | unsourced; the lightly damped low value is what makes the low notes start, and why they start badly |
| Oboe tube: first peak under the second on the low notes | 4.1-4.3 dB (A#3-C4), 3.7 dB (D4) [measured] | Benade's measurement of the same Strasser in Plitnik & Strong 1979, Figs. 4-6: 4-5 dB (B3-D4) **[literature]** | right |
| Oboe open holes | no viscous loss in the chimneys **[code]** | the clarinet needed it (10-13 dB on the vented peak against UNSW) **[docs]** | **missing; -6 to -10 dB on the second register's under-resonance** (R2) |
| Clarinet p_M and H0 | 4 kPa at 0.4 mm | Dalmont & Frappé 2007's set in Dalmont, Guillemain & Taillard, Table 1: 6.03 kPa at 0.41 mm, 6.11 at 0.49, 6.67 at 0.68; "realistic values correspond to h0 < 0.7" **[literature]** | p_M 1.5 x low; zeta 0.23 is inside the cited 0.05-0.4 |
| Clarinet breath | gamma 0.47-0.60: 1.9-2.4 kPa; the bench's mf is gamma 0.50, 2.0 kPa | Fuks & Sundberg 1996, Tables A1 / A2, clarion: pp 2.3-2.9, mf 3.2-4.0, ff 4.2-5.1 kPa; Li et al. 2016 (JASA 139, 825): ~2.1 kPa minimal attack, ~2.6 normal, ~3.0 accent **[literature]** | **the model's mf is at players' pp pressure**; in gamma, players' mf on a measured reed is 0.5-0.65 |
| Clarinet reed damping | 6000 1/s at 2.5 kHz: q_r 0.38, "chosen by ear" | Gazengel et al. as cited by Karkar, Vergez & Cochelin 2012 (arXiv 1202.2562, Sec. 4.2): q_r 0.05 bare to 1.54 at high lip pressure; Silva et al. 2008 (arXiv 0810.2870): at q_r 0.4 "strongly damped" the emerging regime is always the first register **[literature]** | in range, at its light end for a lipped reed |
| Clarinet tongue | lets go 12 ms after the key over a 4 ms raised cosine; breath built in 15 ms | pre-tone pressure patterns 0.35-0.60 s (Fuks & Sundberg 1996); on the playing machine the reed returns in 6-17 ms after the release, growth 475 ± 20 dB/s at 4.6 kPa (Li et al. 2016, JASA 140, 1089) **[literature]** | the short build is harmless here (R3: 12 or 60 ms give the same growth); the release's shape is not |

One correction to the handoff: its "real 470-730 dB/s" for the clarion are the plan's own
measurements on real notes (C#5 469 ... A5 732) **[docs]**, and they stand. Players span far
more: 50-2700 dB/s, ~250 at 2.1 kPa, ~800 at 2.6, ~1300 at 3.0, and G5's rate rises 1840 dB/s
per kPa (Li et al. 2016, Conclusions and Table II) **[literature]**. Growth is a matter of how
hard the note is blown.

## R1. The oboe's low register

### What happens [measured: `tests/test_fable_reeds.py`, `reports/woodwind/fable/r1/base.json`]

At the mf breath the main oboe's A#3, B3 and C4 have **no unstable low mode**. For A#3 (3825 Pa
on a 13 kPa, 1397 Hz, Q 2.9 reed):

| Resonance | passive | with the reed | growth |
|---|---|---|---|
| 1 | 240 Hz, 304 MOhm | 240 Hz | **-216 dB/s** |
| 2 | 479 Hz, 492 MOhm | 475 Hz | **-289 dB/s** |
| 3 | 715 Hz | 702 Hz (-33 c) | +103 dB/s |
| 4 | 935 Hz | **895 Hz (-76 c)** | **+874 dB/s** |
| 5 | 1132 Hz | 1056 Hz (-120 c) | +209 dB/s |

The breath (gamma 0.29) is under the fundamental's threshold (gamma 0.42-0.44 for this tube
[estimate from the static law and Z1]); the only thing that grows is the fourth resonance, which
the reed's own resonance (1.5 x above it) both destabilizes and pulls 76 c flat. The time domain
shows exactly that: for 60-100 ms after the tongue the fourth harmonic leads at 895 Hz (10 dB
over the fundamental), the pitch reads 66 c flat and slides up as the regime locks. That slide
is the "flutter". With a stiff, damped reed at the same lips nothing grows at all: the low
register exists only as a regime that must be kicked into (the "inverse bifurcation" of
Dalmont et al., Forum Acusticum 2023, and Colinot et al. 2021 **[literature]**), and the
embouchure search found the one reed that starts it by itself, slowly.

The octave on re-attacks is the cone's second register, stable beside the first (Colinot 2021:
the attack's transient decides; Dalmont 2023: the octave gains a stable range) **[literature]**.

### Hypotheses, predictions, tests

| # | Hypothesis | Predicted | Test | Result |
|---|---|---|---|---|
| 1 | the holes' missing viscous loss | nothing: A#3 has no open hole, B3 / C4 one or two wide ones | `fable_oboe_lowgrid.py --hole-viscous 0 1`, A#3-D4 x 4 dynamics | 8 against 9 of 60 attacks ok, settle 71 ms both: **no effect** [measured: `t1_holevisc.json`] |
| 2 | the reed (1397 Hz, Q 2.9) starts a high mode | a lip-damped stiffer reed leaves no unstable mode; the note then starts from the tongue's kick in a few periods, if it lands | grids over the resonance (2-5 kHz), Q (0.5-2), p_M (5-14 kPa) | where it lands the note is settled **4-8 ms after the tongue leaves** (was 40-75); but it lands in at most 15-20 of 36 attacks, the rest octaves [measured: `stiff2.json`, `t3_kick.json`] |
| 3 | a more realistic breath-to-reed ratio (p_M 5-8 kPa, gamma 0.5-0.75) | every low mode unstable, the higher ones faster | the same grid; and a morph from a sounding note | **the first register does not exist there**: a sounding A#3 / C4 morphed to a stiff reed keeps its register in 0 of 36 cells at p_M <= 7 kPa, 5 of 12 at 8, 35 of 36 at 9-13 kPa; attacks give octaves and squeals. It lives only at gamma ~0.29-0.42 [measured: `stiff1.json`; `scripts/fable_oboe_morph.py`, `morph.json`] |
| 4 | the tongue's release | Colinot: the transient decides | the reed opening over 0.5-30 ms | with the main reed nothing (0-2 of 36); with the damped reed 0.5-2 ms is best, 8-30 ms worse [measured: `t5_open*.json`] |
| 5 | the second resonance at 1.98 x the first (with the reed on) | Colinot 2021, Figs. 9-12: exactly 2 favours the octave, a little over 2 the first register | the design's upper-bore variables moved: ratio 1.94, 1.98 (main), 2.01-2.02, 2.03-2.04 | with the damped reed: **0-7, 15-20, 21-29, 11-22 of 36 ok; octaves 9-36, 10-17, 0-1, 8-13**. The predicted direction and an optimum just over 2 [measured: `t6_inharm_stiff.json`]. With the main reed it changes nothing (its start is the fourth mode) |
| 6 | the reed's volume | shifts the ratio | 0-0.13 cm³ | the ratio only moves 1.96-2.01; no effect [measured: `t4_volume.json`] |

### The demonstration [measured: `scripts/fable_reed_demo.py`, `reports/woodwind/fable/r1/`]

Hypotheses 2, 4 and 5 together, as one reed for A#3-D4 at every dynamic (2.8 kHz, Q 1.4, 11.5
kPa; the reed opening over 2 ms; the upper joint's two variables +0.8, inside the design's
±8 %), on the bench's own phrases and measure:

| A#3-D4 | main oboe | variant |
|---|---|---|
| `low_tongued`, 4 dynamics x 2 seeds: ok | 33 of 120 | **106 of 120** |
| ... A#3, B3, C4 alone | 0 of 72 | **66 of 72** |
| ... octaves and other wrong regimes | 25 | 9 (5 of them C#4 at mp) |
| ... median settle from the key | 55-71 ms | 33-40 ms (the tongue leaves at 25) |
| `low_held`: ok | 9 of 40 | 38 of 40 |

Against reality: the Iowa oboe's low notes rise from -20 to -3 dB in 20-60 ms **[docs]**; the
variant's rise 13-20 ms (A#3 at pp / mf 80 ms: it swells in), and the main oboe's level was
never the problem (11-13 ms), its pitch was. Fuks & Sundberg: "the lowest tones of the oboe are
particularly difficult to start" **[literature]**, so a real oboist does not get 120 of 120
either.

**Read "After the user's listening" below first: the variant's C4 and D4 warble in the hold,
which this table does not see.** It is a demonstration, not a tuned instrument. The variant's low notes are +44 to -20 c off,
its other notes are untested on the changed tube (E4 at f flips), and one reed setting for five
notes was picked on a grid (50 of 60 attacks: `t7_refine.json`), which is still an embouchure
choice. What is physics and should go into the instrument:
1. the design's target for the second resonance on the bell notes: **2.02 x the first with the
   reed on**, not the note's exact octave (`oboe_design.residuals`' `harm2_c` aims at 0 c);
2. a reed whose resonance sits well above the bore's cutoff with the lips' damping (Q ~1-1.4),
   so that no single high mode starts the note, and a clean tongue release that does;
3. then the embouchure and tuning re-searched on that tube (the reed's pull changes: the
   stiff reed plays 20-45 c sharper on the same tube).

### What the user decides

- Whether the variant's attacks are the sound wanted (`low_tongued_*_variant.wav` against
  `_main.wav`). If yes, the next session redesigns the tube with the new target and re-searches
  the embouchures (the design fit ~25 min a round, by the plan).
- The remaining misses are the instrument's real difficulty or a fault: an oboist's view.

## R2. The oboe's second register

### What happens [measured: `scripts/fable_oboe_register_lsa.py`, `reports/woodwind/fable/r2/register_lsa.json`]

The half-hole and the octave keys leave the first register's resonance under the note (0.57-0.60
x the note on C#5-D#5, 0.65-0.73 x on E5-A5). In the model it is as strong as the note's own
peak or stronger (504-1105 MOhm against 670-1184), and it grows: at pp faster than the note on
F#5 and G5 (710 against 404 dB/s; 724 against 355). That is the octave-below (really a
fifth-below on the octave-key notes) visit of 20-118 ms.

The vents are the narrowest holes on the instrument (the half-hole's perforation 1 mm across,
the octave holes 2.6 mm) and `double_reed.py` gives their chimneys no viscous loss **[code]**.
With the clarinet's law (`air.HOLE_VISCOUS` = 1, the boundary layer's resistance):

| Note | under-resonance, MOhm | its growth at pp, dB/s | at mf | the note's own peak |
|---|---|---|---|---|
| C#5 | 504 -> 163 (-9.8 dB) | -11 -> -510 | 71 -> -430 | 670 -> 591 |
| D5 | 566 -> 190 (-9.5 dB) | 3 -> -511 | 129 -> -390 | 676 -> 633 |
| E5 | 725 -> 291 (-7.9 dB) | -2 -> -419 | 336 -> -84 | 849 -> 781 |
| F#5 | 973 -> 435 (-7.0 dB) | 710 -> 285 | 1695 -> 1217 | 759 -> 740 |
| G5 | 1056 -> 514 (-6.3 dB) | 724 -> 316 | 1731 -> 1269 | 751 -> 709 |
| G#5 | 1105 -> 556 (-6.0 dB) | 658 -> 247 | 3246 -> 2709 | 783 -> 667 |
| A5 | 1099 -> 441 (-7.9 dB) | 768 -> 200 | 2423 -> 1755 | 1184 -> 1062 |

The same omission, the same size as on the clarinet (10-13 dB there against UNSW's measurement)
**[docs]**. On C#5-E5 the under-resonance becomes stable outright; on F#5-A5 it falls from
faster-than-the-note to half the note's growth at pp.

### The demonstration

Only the hole loss added (`fable.reeds.run_double(hole_viscous=1)`), the same tube, reed and
embouchures [measured: `scripts/fable_oboe_holevisc_demo.py`, `reports/woodwind/fable/r2/`]:

| `mid_tongued_scale` (30 notes: 15 x 2 seeds) | main | with the hole loss |
|---|---|---|
| pp: ok, ms in wrong regimes | 13, 805 ms | **19**, 668 ms |
| mp | 24, 329 ms | 23, 349 ms |
| mf | 25, 508 ms | 25, 477 ms |
| f | 24, 598 ms | 26, 395 ms |
| notes that fail | C#5 (every dynamic), D5, E5 / F#5 / G#5 at pp | C#5 (every dynamic), D5 (pp-mf), F#5 at pp |

`octave_slurs` does not move (the slur G4 -> G5 still lands wrong at mp-f), the low phrases do
not move (control), and the pitch falls 2-3 c. So the loss is real and it fixes G#5 and E5 at pp
and D5 at f, **but it is a third of R2, not all of it**. The analysis names the other two parts:

- **At pp the half-hole notes are blown at their threshold.** With the soft embouchure (20000
  1/s, 0.7-1.0 x the breath) the note's own growth is 85 dB/s on C#5, 113 on D5, -2 on D#5, 140
  on E5 (26 / 79 / -39 / 87 with the hole loss): tens of periods to speak, or a start that only
  the tongue's kick provides. That is the soft embouchure's price (it was searched for level,
  not for speech) **[measured: `register_lsa.json`]**.
- **At mf and f, C#5 and D5 start above the note, not below it.** C#5: its own mode grows at
  524 dB/s, the resonances at 1.57 and 2.05 x the note at 971 and 1937; D5: 626 against 1521
  and 2831 (its reed is the one note on "the reed's own" 3000 1/s at 2.7 kHz, Q 5.7). The same
  cause as R1: a lightly damped reed whose resonance sits one to two octaves over the note
  starts the highest mode it reaches, and the note locks late **[measured: this session's LSA
  table, reproducible with `fable.reeds.oboe_modes`]**. The bench's "octave below" there is
  the pitch tracker reading the beat between those partials.

### What is left

- No measured oboe impedance is public to check the vented peaks against: UNSW's double-reed
  page has none (web: https://newt.phys.unsw.edu.au/jw/double-reed-acoustics.html)
  **[literature]**; Plitnik & Strong's Figs. 4-7 (Benade's curves of this Strasser) are low
  notes only. So the factor 1 is the wide-tube theory, checked on the clarinet, not on an oboe.
- The slur G4 -> G5 and the handoff's F1 solver (thresholds, coexisting regimes by harmonic
  balance): not built. The linear analysis was enough to find the cause; the nonlinear
  question that remains (which regime a slur lands on) is the same one as R1's octave.
- The fix belongs in the engine: `HOLE_VISCOUS` in `double_reed.py` as in `air.py` (the Rust
  tube already has it; the Python reference needs the same four lines), then the reed's volume
  and the embouchures re-tuned, since the loss moves the played pitch a few cents.

## R3. The clarinet's clarion attack

### What happens [measured: `scripts/fable_clarinet_lsa.py`, `fable_clarinet_growth.py`, `reports/woodwind/fable/r3/`]

Nothing in the physics is missing. The note's level after the tongue's release, E5 at the
bench's mf (gamma 0.50):

| ms after the release | 4 | 12 | 24 | 40 | 64 |
|---|---|---|---|---|---|
| level re steady, the engine's tongue | -34 dB | -28 | -24 | -19 | -11 |
| ... the reed free within 0.5 ms | -23 dB | -21 | -17 | -12 | -5 |

Two stages: the release's kick puts the note at -28 dB (-22 with a clean release), then it
grows exponentially at 327 dB/s (A5: 503). The linear analysis predicts 355 (A5 603): the
model is doing what a clarinet with this reed at this breath does.

What sets that rate is how hard the note is blown. The analysis for E5 / G5 / A5:

| Reed and breath | gamma | E5 | G5 | A5 |
|---|---|---|---|---|
| the model at the bench's mf (2.0 kPa) | 0.50 | 348 | 547 | 593 dB/s |
| the model at gamma 0.55 / 0.60 | | 485 / 623 | 734 / 921 | 787 / 982 |
| Dalmont & Frappé's reed (0.49 mm, 6.11 kPa) at 2.6 kPa | 0.43 | 108 | 219 | 252 |
| ... at 3.0 kPa | 0.49 | 316 | 503 | 547 |
| ... at 3.6 kPa (players' mf: 3.2-4.0) | 0.59 | 587 | 872 | 931 |
| real notes (the plan's measurements) | | 523 | | 732 |

On a measured embouchure at the pressures players use for mf the predicted growth brackets the
real one. The model's mf sits at gamma 0.50 because the **tone** fit put it there (at a harder
breath the one-mode reed on a rigid lay is too bright **[docs]**): the attack paid for the tone.

The "first mode grows alike": on E5 the fingering's first resonance (285 Hz) grows at 169 dB/s
when the note grows at 348, and the ratio does not depend on how the growth is bought (for a
given growth of the note the reed's conductance is fixed, and the first mode's follows from the
tube) **[estimate, and `lsa.json`]**. So a harder breath cannot separate them, as the handoff
found; a more damped reed widens the gap the wrong way for the clarion (it favours the lower
mode: R3b's table) **[estimate]**; a tract tuned above the note separates them but is narrow (the handoff's result; Chen,
Smith & Wolfe 2009: in normal playing players "are not tuning", |Z_mouth| ~9 MPa s/m³ against a
bore peak of 40-90 **[literature]**). The first mode stays 24-52 dB under the note at the
mouthpiece once the note is within 10 dB of its level [measured: `growth.json`], so it is a
feature of the first 30 ms only: shorten those.

### The fix demonstrated [measured: `scripts/fable_clarinet_attack_demo.py`]

A player's attack, in the controls only (`air.py` untouched): the breath 15 % over the note's
behind the tongue and for 30 ms after the release, back over 60 ms (the bench's mf attacks at
gamma 0.58 and settles to its 0.50, so the steady tone is unchanged), and the reed free within
0.5 ms of the release. Time from the key until the note's fundamental stays within 10 dB of
its level, tongued notes, median (worst):

| Phrase | main | with the attack |
|---|---|---|
| `clarion_tongued_scale` p / mf | 64 (112) / 43 (113) ms | 26 (72) / 24 (86) ms |
| `clarion_tongued_repeats` p / mf | 60 (97) / 39 (87) ms | 26 (59) / 23 (47) ms |
| `staccato_break` p / mf | 24 (46) / 29 (50) ms | 19 (32) / 23 (54) ms |
| `soft_entrances` p / mf | 122 (188) / 60 (88) ms | 35 (53) / 32 (47) ms |

The tongue leaves at 12 ms, so the note is there ~12 ms after it: about nine periods of E5.
The Iowa clarion at mf reaches pitch ~6 ms after its first sound **[docs]**.

Sources for the two parts: the overshoot is measured on the oboe (3-7 cm H2O over the steady
pressure, Fuks & Sundberg 1996, Fig. 7) and as accents on the clarinet (Li et al. 2016: ~3.0
kPa against ~2.6); 15 % of 2 kPa is 3 cm H2O. **The clean release is my choice**: Li et al.'s
machine reed took 6-17 ms to return and Almeida et al. (ISMA 2019) saw the reed follow the wet
tongue ~20 ms **[literature]**, which argues for a slower release than mine; with one, the seed
falls and only the overshoot is left to carry the attack.

### What the user decides

- Listen: `reports/woodwind/fable/r3/*_attack.wav` against `*_main.wav`. If the overshoot
  sounds like an accent on every note, halve it.
- Whether to move the breath itself to players' pressures (p_M 6 kPa, mf at gamma ~0.55): that
  is the honest fix, and it reopens the tone fit (the beating reed's brightness), which the
  plan lists as open.

## R3b. The twelfth that survives without its vent

### What happens [measured: `scripts/fable_clarinet_twelfth.py`, `reports/woodwind/fable/r3b/twelfth.json`]

On a chalumeau fingering with no vent the model's reed lets the third-harmonic mode (the
twelfth) grow as fast as the fundamental from E4 up (gamma 0.50):

| Written note | model reed (q_r 0.38): fundamental / twelfth | 2.5 kHz, 24000 1/s (q_r 1.5) | 1.8 kHz, 11300 1/s (q_r 1.0) |
|---|---|---|---|
| E3 | 272 / 181 dB/s | 264 / 127 | 268 / 156 |
| C4 | 486 / 432 | 454 / 195 | 469 / 297 |
| E4 | 633 / 588 | 573 / 141 | 603 / 296 |
| F4 | 678 / 634 | 607 / 109 | 642 / 275 |
| G4 | 786 / **788** | 687 / 45 | 735 / 223 |

A slur down from the clarion arrives already sounding that mode (B4 is E4's twelfth), and a
mode that grows as fast as the fundamental from nothing holds when it starts at full size.

Is a real clarinet like that? Partly: Li et al.'s playing machine (JASA 140, 2016, Sec. III.D,
Fig. 8) found on written C4's fingering, near 1.5 N of lip and 3 kPa, without tonguing, that
"the wrong note can be initiated: G5 instead of C4", in a hysteresis region that G4 lacks
**[literature]**. So the regime exists on a real instrument in a limited region; in the model
it is everywhere from E4 up. What decides it is the lip: Silva et al. 2008 and Karkar et al.
2012 both find a strongly damped reed always gives the first register **[literature]**, and the
measured lip damping reaches q_r 1.54 where the model has 0.38.

### The fix demonstrated

The bench's `break_down_slurred` with **the fingers as they are** (the register key still late:
no practised thumb), lower notes left on a wrong regime, of 48 (6 slurs x p, mf x 4 seeds):

| Reed | wrong | late |
|---|---|---|
| the model's (2.5 kHz, 6000 1/s) | **23** | 0 |
| 2.5 kHz, 12000 1/s | 12 | 5 |
| 2.5 kHz, 24000 1/s | **0** | 4 |
| 1.8 kHz, 11300 1/s | **0** | 8 |
| 1.5 kHz, 14500 1/s | 4 | 0 (and 8 upper notes fail) |

The whole bench with those reeds, and with R3's attack on top:

All ten phrases, p and mf, two finger seeds, 456 notes: ok / wrong regime [measured:
`scripts/fable_clarinet_reed_bench.py`, `reports/woodwind/fable/r3b/bench_all.json`]:

| Reed | all: ok, wrong | `break_down_slurred` (48) | `soft_entrances` (20) | `swell_entrances` (12) | `clarion_tongued_scale` (68) |
|---|---|---|---|---|---|
| the model's (2.5 kHz, 6000 1/s) | 440, 11 | 37, 11 wrong | 20 | 12 | 68 |
| ... with R3's attack | 437, 15 | 34, 12 wrong | 20 | 12 | 67 |
| 2.5 kHz, 12000 1/s | 444, 5 | 41, 5 wrong | 20 | 12 | 67 |
| 2.5 kHz, 24000 1/s | 429, 19 | 46, 0 wrong | 12, 5 wrong | 8, 4 wrong | 61, 6 wrong |
| **1.8 kHz, 11300 1/s (q_r 1.0)** | **446, 1** | **44, 0 wrong** | 18 | 12 | 67 |
| **... with R3's attack** | **447, 1** | 44, 0 wrong | 20 | 12 | 68 |

Damping alone at 2.5 kHz trades the squeaks for the top of the clarion (the damped reed no longer
feeds C6 and the soft entrances). A reed a little lower with the lip's damping (1.8 kHz, q_r 1.0)
does both: no squeak left across the break with the fingers untouched, the clarion whole, and
with R3's attack the best bench of all (447 of 456, one wrong note). R3's attack on the model's
own reed makes the squeaks slightly worse (the harder breath feeds the twelfth too): the two
fixes belong together.

### What the user decides

The reed's damping was the user's choice by ear among 3000 / 6000 / 9000 1/s. The squeaks say
it should be heavier, and a little lower: 1.8 kHz at q_r 1.0 keeps the clarion that 2.5 kHz at
the same damping loses. What it costs is tone (unmeasured here: the plan's tone fit against the
Iowa clarinet has to be rerun on it). Listening files: `reports/woodwind/fable/r3b/` (that reed
with R3's attack, every bench phrase) against `reports/woodwind/phrases/clarinet/` (today).

## R4. The oboe's soft range (not worked)

One finding from the audit bears on it. Almeida's measured reed has its flow maximum at a
quarter to a fifth of the beating pressure because the staple recovers pressure; the model
reproduces that without lips (p_M / 4.1) and loses it with them (p_M / 3.36), because the lips
are modelled as the opening shrunk to a third at the same stiffness and the recovery goes as
the opening squared **[measured, estimate]**. A lipped reed that kept its opening nearer the
measured "around 2 mm²" with a softer stiffness would keep some recovery, put the threshold
lower against the same breath, and change where the soft regime lives. Untested; no source
says how lips change k_s and S0 separately (Almeida 2004, hal-01161130, assumes they change
only the rest opening **[literature]**).

## Today's phrase measures against these

The handoff's numbers (`reports/woodwind/phrases/`) against this session's, on the bench's own
measure. "ok" is settled within 50 ms of the key in the note's own regime.

| Bench phrase | today | here | by |
|---|---|---|---|
| oboe `low_tongued`, A#3-C4 (72 attacks) | 0 ok; settle 65-140 ms; octaves on re-attacks | 66 ok; settle 33-40 ms | R1's variant (reed + tube + release) |
| oboe `low_tongued`, A#3-D4 (120) | 33 ok, 25 wrong | 106 ok, 9 wrong | the same |
| oboe `low_held`, A#3-D4 (40) | 9 ok | 38 ok | the same |
| oboe `mid_tongued_scale` pp (30) | 13 ok, 805 ms in wrong regimes | 19 ok, 668 ms | R2's hole loss alone |
| oboe `mid_tongued_scale` f (30) | 24 ok, 598 ms | 26 ok, 395 ms | the same |
| oboe `octave_slurs` (20 a dynamic) | 13-17 ok; G4 -> G5 wrong at mp-f | unchanged | not fixed |
| clarinet, all ten phrases (456 notes) | 440 ok, 11 wrong | 447 ok, 1 wrong | R3b's reed + R3's attack |
| clarinet `break_down_slurred` (48) | 37 ok, 11 on the twelfth | 44 ok, 0 wrong | R3b's reed, the fingers untouched |
| clarinet `staccato_break` (32) | 30 ok (B4 after G4 64-66 ms) | 32 ok | R3's attack |
| clarinet tongued clarion: key to within 10 dB of level, p / mf | 60-64 / 39-43 ms (soft entrances 122 / 60) | 26 / 23-24 ms (35 / 32) | R3's attack |

Not reached: the oboe's C#5 / D5 (R1's reed carried up the instrument), its slur G4 -> G5, the
clarinet's `leaps_slurred` (37-38 of 40 either way) and R4.

## Artifacts

| Path | What |
|---|---|
| `varimu/woodwind/fable/reeds.py` | the tube at complex frequency, both reeds linearized, `modes` (the stability analysis), `run_double` (the Rust double reed with hole loss and model edits), `yin_fast` (the bench's YIN, 33 x faster, identical) |
| `tests/test_fable_reeds.py` | 9 tests: the tools against the engines and the two findings the analysis rests on |
| `scripts/fable_oboe_lowgrid.py`, `fable_oboe_morph.py` | R1's grids (reed, lips, tongue, reed volume, hole loss, the design's variables) and where the first register exists |
| `scripts/fable_reed_demo.py` | R1's demonstration on the bench's low phrases |
| `scripts/fable_oboe_register_lsa.py`, `fable_oboe_holevisc_demo.py` | R2's analysis and demonstration |
| `scripts/fable_clarinet_lsa.py`, `fable_clarinet_growth.py`, `fable_clarinet_attack_demo.py` | R3's analysis, its check in the time domain, the demonstration |
| `scripts/fable_clarinet_twelfth.py`, `fable_clarinet_reed_bench.py` | R3b's analysis and the whole bench per reed |
| `reports/woodwind/fable/r1/`, `r2/`, `r3/`, `r3b/` | results (JSON), listening files, a README each |

## After the user's listening (2026-12-03): corrections

The user listened to all four sets. What they heard, checked the same day (scratch measurements,
not kept as scripts: the numbers are here) **[measured]**:

- **R1's variant still warbles and squeaks: the bench's "ok" overstated it.** The bench measures
  when the pitch settles, not whether the held note is periodic. Held 1 s, off-harmonic energy
  (`oboe.off_harmonic_db`, periodic under -10 dB): the variant's **C4 reads +7 to +8 dB at every
  dynamic** (the main oboe's -34: clean), its D4 -5.5 dB at mf with the pitch wandering 8 c; on
  the changed tube D#4 sounds its octave at every dynamic and E4 at f. So of the phrase's ten
  notes four are wrong in the sustain, and the "66 of 72" above counts warbling C4s as ok. What
  stands is the attack (the user: "the variant does sound better in its attack") and the cause.
  What falls is the tube tweak as a fix: a second resonance pushed over 2 x the first trades the
  octave for the quasi-periodic regime (Dalmont & Gilbert's, the Strasser's old warble at
  2.09-2.10). **Any redesign must carry a periodicity check on held notes beside the attack
  measure**, and the window between "octave" (under 2.00) and "warble" is narrower than 2.02.
- **A held-note check is now in the grid** (`fable_oboe_lowgrid.py --hold 1.0`: a fourth note held
  1 s, periodic under -10 dB and in its register), and with it the best cell is the upper-bore
  variables at **+0.6, not the variant's +0.8**: 44 of 60 attacks ok, 2 wrong, 3 of 20 held notes
  failing (A#3 at mp does not hold, C4 at mp and C#4 at mf sound the octave) and none warbling;
  +0.8 has 6 of 20 (C4 warbling at pp, mp and mf), the main tube 15 of 20 with this reed, the
  main oboe 5 of 20 with its own [`reports/woodwind/fable/r1/t8_held.json`, `t8_held_main.json`].
- **"pp sounds almost as loud as f" is not the attack test.** Every file is normalized to -20
  LUFS on its own, and on these notes the instrument has no range to begin with: pp to f is
  +0.2-0.3 dB on the main oboe's A#3-C#4 (Ob1's breath is the same at every dynamic there, and
  the plan already lists the four lowest notes as having no soft range), +0.1-0.5 on the variant.
- **R3b's pop is R3's fast release**, not the damped reed. High-frequency burst at tongued starts
  re the note's steady level above 5 kHz: -10 dB today, **+5 to +10 dB (worst +20) with the 0.5
  ms release**, -4 dB with the overshoot on the engine's 4 ms release. Drop the fast release
  (it was my choice against the measurements, as said above). The overshoot alone keeps most of
  the gain, key to within 10 dB of level: clarion scale p 63 -> 40 ms (26 with the release), mf
  44 -> 30 (27); soft entrances p 122 -> 55 (35), mf 60 -> 45 (32).
- **The whole bench with what is proposed** (the damped reed, the overshoot, the 4 ms release:
  `reports/woodwind/fable/r3b/bench_overshoot.json`, files `*_damped_overshoot.wav`): 440 of 456
  ok, 1 wrong (today 440 and 11; with the popping release 447 and 1). The squeaks are gone; nine
  tongued clarion notes settle late that did not with the damped reed alone. The reed and the
  overshoot were each picked alone and have to be tuned together.
- **The damped reed costs attack at mf** (clarion scale 44 -> 54 ms, soft entrances 60 -> 107
  without the overshoot; 36 and 61 with it): one more reason the two belong together, and the
  reed's exact place (1.8 kHz, q_r 1.0) is a first point, not a tuned one.
- **The clarinet's harshness is the tone**, the same in main and attack takes as the user says:
  nothing here touched it (the plan's open item: the one-mode reed on a rigid lay).
- **R2's remaining warble** is the two parts the hole loss does not reach (above).

## Limits

- Nothing here has been listened to: every "fixed" is the bench's measure. The WAVs are for that.
- The demonstrations are variants built in the fable scripts; no instrument file, config or
  engine changed. R1's variant is not tuned; R3b's reed has no tone measurement.
- The linear analysis says what starts first, not what a note settles on: the oboe's octave on
  re-attacks and its slur G4 -> G5 need the nonlinear solver the earlier handoff called F1, which
  was not built.
- `ruff check` passes on `fable/reeds.py` and the tests; the `fable_*.py` scripts keep 29 style
  remarks (long lines in print statements, imports after the path insert).

## Sources the user must fetch

Behind logins, paywalls or bot blocks; each would replace a secondary citation above.

Vergez, Almeida, Caussé & Rodet 2003 (the double reed model's parameter table):

```
https://hal.science/hal-00088314
```

Almeida, Vergez & Caussé 2007, the reed's opening by image analysis (dynamics of a played double reed):

```
https://hal.science/hal-00109075
```

Almeida's thesis (2006), a draft:

```
https://www.scribd.com/document/551675106/ThesisAlmeida-Draft22052006
```

Luce & Clark 1965, attack durations (the oboe's values):

```
https://www.aes.org/e-lib/browse.cfm?elib=1205
```

Bouhuys 1964, air flow in wind playing (the oboe's flow; the model's 0.02-0.06 l/s is unchecked):

```
https://doi.org/10.1152/jappl.1964.19.5.967
```

Dalmont, Gilbert & Ollivier 2003 and Dalmont & Frappé 2007 (the clarinet reed's measured p_M, H0, zeta: read here only through Dalmont, Guillemain & Taillard's Table 1):

```
https://hal.science/hal-00474990
```

```
https://doi.org/10.1121/1.2747197
```

(the second link is from memory, unchecked)

Muñoz Arancón et al. 2016 (a saxophone reed's parameters in playing, the source of Colinot's 672 Hz, q_r 1):

```
https://hal.science/hal-01877649
```

Chatziioannou & van Walstijn 2012 (clarinet reed parameters by inverse modelling):

```
https://pure.qub.ac.uk/en/publications/estimation-of-clarinet-reed-parameters-by-inverse-modelling/
```

Takahashi, Goya & Goya 2014 (mode selection on a clarinet):

```
https://doi.org/10.7566/JPSJ.83.124003
```

Taillard's reed measurements (FHNW):

```
https://irf.fhnw.ch/entities/publication/58bea4dc-9876-4099-81db-ad6c55c29629
```
