# Woodwinds played by their fingers

2026-11-29, the user's idea: a keyboard key doesn't trigger a sample or retune an
oscillator. It presses the instrument's own keys (holes). Going from one note to another
means lifting some fingers and putting others down, so a note sounds different depending
on the note it came from, as on a real woodwind. This doc covers the minimal experiment
that tests whether that works, what it showed, and the options after it. Nothing here is
in the engine yet: it is an offline Python sketch.

## The instrument: a chalumeau

The chalumeau is the clarinet's ancestor: a single reed on a cylindrical bore, seven
finger holes, no keys, no register key. It is the smallest real instrument where every
note is the same air column with a different set of holes open, and where the fingers
cover the holes directly. "Press a key" maps one to one onto "a finger covers a hole".
A reed instrument was picked over a flute or recorder because the reed is the robust
self-oscillator of woodwind modelling (it speaks at once and holds pitch over its
pressure range), while a flute's air jet is fragile and has more unsourced parameters.

Proportions are a Bb clarinet's (bore 14.6 mm, reed and mouthpiece values from
Chaigne & Kergomard 2016 and Dalmont et al. 2003, holes after Keefe 1982), scaled
to D major D3-D4. Every value is provisional (`varimu/woodwind/chalumeau.py` names each
source), except the bore's length and the holes' positions. `tune()` sets those the way a
maker does: it blows each fingering and moves the hole until the note is in tune (all
eight within 0.12 cents; cached in `cache/woodwind/`).

## The model (`varimu/woodwind/air.py`; the chalumeau `chalumeau.py`)

One coupled system per sample at 96 kHz:
- the bore as plane waves on a staggered 1D grid over any radius profile (Courant 0.9: at
  1, the holes' masses made the grid unstable), with wall losses fitted to the visco-thermal
  sqrt(f) law (a constant plus three high-passed resistances; until the clarinet, two
  levels, which overdamped its clarion's twelfth);
- the reed as a mass-spring-damper beating on the lay, its flow solved implicitly with
  the mouthpiece pressure, plus the air it sweeps;
- each hole a side branch (an acoustic mass and Bernoulli's loss through the open area),
  its area the curtain 2 pi b h between the finger and the hole, so it closes acoustically
  only in the last ~2 mm of the finger's fall; a closed hole keeps its chimney volume;
- the bell as a radiation mass in parallel with rho c / S;
- the sound as every open hole's and the bell's outflow radiated as monopoles, 1 m away.

The player (`perform`) is monophonic with last-note priority:
- **Legato**: a key pressed while another is held keeps the breath, and only the fingers
  that differ move, each with its own lateness (drawn once per finger, up to 10 ms) and
  jitter and speed per move (after Almeida, Chow, Smith & Wolfe, JASA 126, 2009, flute:
  key motions ~10 ms, fingers tens of ms apart). A falling finger accelerates into the
  hole; a lifting one accelerates away from rest.
- **Tongued**: a key pressed from silence builds the breath behind the tongue, then the
  tongue releases the reed.
- **Release**: letting go of the last key puts the tongue back on the reed; the breath
  goes 0.25 s later.
- **Velocity**: sets the blowing pressure (0.42-0.75 of the reed's closing pressure).

## The experiment (`scripts/chalumeau_transitions.py` -> `reports/woodwind/chalumeau/`)

The listening guide is the report folder's README.md. The experiment has three parts:
1. **One note, seven arrivals:** A3 reached legato from D3, G3, B3 and D4, tongued from
   silence, and from D3 and D4 with ideal fingers (all at once in 0.3 ms, the control).
2. **The same slur five times** (D3 -> A3), only the fingers' timing draws changed.
3. **A phrase** (scales, leaps, a trill, detached notes, an octave slur) played by the
   fingers (two takes), by ideal fingers, and as crossfaded single-note samples from the
   same model (what a sample player does).

## What it showed (2026-11-29)

- **It works: the arrival depends on the origin, and the kind of difference follows the
  fingering.**
  - One finger moving (G3 -> A3, B3 -> A3) **glides**: the pitch slides over 12-17 ms as
    the hole's curtain opens or closes. This is the half-holing physics, not an effect
    added on top.
  - Several fingers moving (D3 -> A3, D4 -> A3) go **unpitched** for 8-10 ms. The
    intermediate fingerings flash past faster than one or two periods, so they aren't
    heard as notes. The air column turns briefly aperiodic, and the mouthpiece pressure
    loses or stretches a cycle (`transitions_to_A3_waveforms.png`).
  - A falling finger slams its hole and puts a hiccup in the cycle; a lifting one blends
    in.
- **The bore's memory carries the slur.** Across a legato change the level dips under
  1 dB, and the oscillation never stops. A tongued note takes ~48 ms to build up.
- **The fingers' timing is audible as variation.** Ideal fingers settle in 7-9 ms with a
  short burst of high-frequency ringing. Real fingers take 13-17 ms, and five takes of
  the same slur range 10-16 ms. Repeated notes and trills don't repeat exactly.
- **Cost:** 2.2x slower than real time in pure Python (one bore of 141 cells, 7 holes).
  In Rust this is a few microseconds per sample: live is easy.

Not checked against reality yet (the "check against reality before live" rule): the
transition times are of the order Almeida et al. measured on the flute, but no recording
of a real clarinet or chalumeau slur has been compared. The timbre is untested too
(the bright spectrum above 3 kHz comes from the beating reed and provisional losses).

## Options after it (the user's call)

1. **Listen** to the report folder first: does the slur from D3 sound different from the
   slur from G3, and does it sound like a woodwind?
2. **A reference:** a real clarinet's slurs (recordings with the same note reached from
   different notes, ideally with the fingerings known) to check the transition times and
   the glide-versus-unpitched split against.
3. **Live:** the bore, reed and holes as a circuitsim medium or a standalone source in
   varimu-app, the keyboard driving `perform`'s logic in real time. Breath could come
   from velocity, the mod wheel, aftertouch or a breath controller (the user picks).
4. **The real clarinet:** the register key (the 12th), cross-fingerings and the throat
   notes. These are where a woodwind's transitions get their character (the "break"
   between registers), and they need a fingering chart per note.
5. **A flute or recorder:** the same fingers on an air-jet instrument (a jet's delay and
   its own transitions), after the reed version has been heard.
6. **The player's model:** a pianist pressing keys isn't a woodwind player. Options are
   per-finger habits (which fingers lag), anticipation (the fingers starting before the
   key, which needs a short look-ahead), and the vocal tract.

## The clarinet (2026-11-29, the user's next step)

`varimu/woodwind/clarinet.py`, `scripts/clarinet_study.py` -> `reports/woodwind/clarinet/`,
`tests/test_clarinet.py`. The engine moved to `air.py` (any bore profile, a hole table with
its own radii and chimneys, fingers and keys driving holes through linkages); the chalumeau
is a thin layer on it, and its takes are the same draws.

**The instrument is measured.** Every tone hole of a Yamaha Y250, from Moers & Kergomard,
"On the cutoff frequency of clarinet-like instruments" (arXiv:1101.4742, 2011), Appendix A:
Table 1 (24 holes: distance from the reed tip, radius, chimney, the bore's radius there;
+-0.02 / 0.04 / 0.005 mm) and Table 2 (the first opened holes of every standard fingering).
Checked against the PDF by eye, row by row. Provisional, model knowledge, each said in the
module:
- **The keywork** (which finger or key moves which pad, ring vents, the A key lifting the G#
  pad) and the chromatic fingerings the paper leaves out (one closed-standing pad each). The
  test checks that every Table 2 fingering opens what the table lists first.
- **The bell:** a catenoid with the paper's 85 mm expansion length to a 30 mm mouth.
- **The mouthpiece:** its volume deficit as a length of bore taken off the top, the one
  tuned value (20.8 mm since the tone fit; 27.9 mm with the reed's swept flow), set so the
  Table 2 notes are in tune on average. Held at the full
  bore, the clarinet played 100-190 c flat, worst at the top of the tube. A narrower 50 mm
  chamber was tried first: it made the throat and clarion squeak.
- **The pads' lift:** 0.6 b, at least 1.5 mm.

**Every note's own pitch is a prediction** (`survey.png`; velocity 0.4 / 0.7). The six
chromatic fingerings I inferred land within 11 c, which supports the keywork:

| Range (written) | Cents from equal temperament |
|---|---|
| Most notes, chalumeau and clarion (26 of 31 fingerings) | within +-12 |
| Low E3, F3 | -26 to -29 |
| Throat G#4-A#4 | +11 to +21 |
| Clarion B4 | -13: the twelfth over E3 is 16 c wide, the known flaw of real clarinets |

**What doesn't work yet:** written B5 and C6 (E4 / F4 fingerings + the register key) stay in
the low regime at any blowing pressure or lip (H0 0.25-0.4 mm, reed 2.5-3.5 kHz); A#5 fell
there when blown hard until the tone fit. The register vent sits halfway down those short tubes, where it
detunes the fundamental and the 12th alike. The sqrt(f) losses (the old two levels favoured
the fundamental) didn't change it. Candidates: the register tube's protrusion into the bore
(the paper gives the hole only), the vocal tract, the reed model. The range ends at written
A#5 for now.

**The transitions** (`reports/woodwind/clarinet/README.md` has the table):
- Into written C5, the arrival's character follows the mechanism:
  - one little-finger key slides in 25 ms, overshooting 80 c;
  - a twelfth by the register key alone takes 43 ms, the old and new regimes overlapping
    with a ~6 dB dip;
  - across the break (ten controls, pads landing over 20 ms) takes 54 ms with an ~8 dB dip;
  - tongued from silence takes 82 ms.
- The break (A#4 -> B4) varies most from take to take: it settles in 39-76 ms, with 0-42 ms
  unpitched.

**Cost:** 3.4x slower than real time in Python (170 cells, 24 holes).

## Tone (2026-11-29, the user: "very buzzy and harsh")

The reference is the University of Iowa MIS Bb clarinet: anechoic, one KM 84, chromatic
pp / mf / ff (`real instrument samples/Iowa MIS Bb clarinet/`, untracked;
`varimu/woodwind/reference.py` cuts the notes and measures harmonics h1-h20, the energy
share per band <1.5 / 1.5-4 / 4-8 / >8 kHz, and the centroid). `scripts/clarinet_tone.py`
scores nine notes across the registers against a dynamic (`--set` an air.py constant,
`--gamma`, `--ab` writes the real-vs-model `vs_iowa_mf.wav`).

| | Bands rms vs mf (dB) | 1.5-4 / 4-8 / >8 kHz vs mf (dB) |
|---|---|---|
| First renders | 21.8 | +12 / +27 / +32 |
| After the fit | 7.7 | +6 / +8 / +5 |

What moved it (the engine's defaults since; `air.py`'s "Tone" comment has every number):
1. **Breath noise** 2 % -> 0.3 %: the floor between harmonics was 30-40 dB over the
   recordings' and stirred the reed.
2. **Gentler breath:** velocity -> 0.47-0.60 p_M (was 0.42-0.75). Every note was beating
   hard, the reed shut a third of each cycle. mf matches at ~0.50, ff at ~0.58.
3. **No swept flow from the reed:** a rigid one-mode reed striking a rigid lay turns each
   impact into an impulse of swept flow (7-14 dB of the excess above 4 kHz); a real reed
   touches down along its length.
4. **A firm lip:** reed damping 3000 -> 9000 1/s (1-3 dB).

Tried without effect, and kept off unless more physical:
- the tone holes' radiation resistance and the listener's geometry (both on: more
  physical);
- viscous flow in the reed channel (Hirschberg et al. 1990; `REED_CHANNEL_M`, off);
- a 192 kHz grid (no aliasing);
- a softer lay;
- the reed curling onto the lay (`CURL_START`), which made it worse.

The clarinet's wood: not modelled. The literature finds the wall material barely matters
for a bore this thick and stiff.

Open:
- **The chalumeau's h4-h8** are 5-20 dB rich (the even harmonics a cylinder should
  suppress).
- **pp is too rich:** real pp notes are nearly pure, which a reed just above threshold
  only approaches.
- **Slower transitions:** with the firmer lip they settle ~1.5x slower (tongued 120 ms,
  the break 57-100 ms). Unchecked against real slurs; the Iowa set has none.

### Mozart's K. 622 on it (2026-11-30, the user's ask)

`scripts/clarinet_mozart_k622.py` -> `reports/woodwind/mozart_k622/` (README: files, the check, the
gaps). Four passages that fit the range (I bars 57-64 and 134-140, II bars 43-51 and 92-98), the
A part played on the Bb down a semitone, articulation as printed (the K. 314 script's reader).
Pitch-tracked: 491 of 506 notes in tune, 10.5 c rms; the trill alternates cleanly. Found:
- tongued clarion notes start 30-50 ms late, then 30-60 ms an octave low (period-doubled);
- slurred 16ths across the break don't settle within the note; soft chalumeau notes can stay up a
  twelfth after a clarion note (take-dependent);
- **the velocity range is only 4.5-5 dB** (vs ~30 dB pp-ff): the breath floor 0.47 p_M is far above
  threshold, so p doesn't exist.

What the whole piece needs, in order (the README's list): the top (written C6 up to F#6 in the A
part: the Adagio's and Rondo's themes), an A clarinet (written E3 = concert C#3; the transposition
puts easy passages across the Bb's break), dynamic range, tongued attacks, the break at speed, regime
capture, alternate / resonance fingerings and trill keys, per-note lipping, and the score reader's
multi-note graces, tied trills, keyed trill intervals and fermatas.

After the user's listen (the README's "Diagnosis"; `scripts/clarinet_k622_diagnose.py`,
`scripts/clarinet_attack_anatomy.py`): the strange attacks are the clarion's alone (47-155 ms to
pitch through a sub-octave, vs 5-17 ms on the Iowa clarinet; chalumeau 5 ms), unchanged by ideal
fingers or the A fingerings, so physics, likely shared with B5 / C6 not speaking. The squeak (a
throat note locked in its 3rd-harmonic regime, +10 dB) and the fast passages' lag are finger timing at
break crossings (ideal fingers: gone, 2-4 ms). Since then the part is played **as written** on the
Bb, a semitone high (the user's call: don't force one clarinet to play like the other; it also
removed the squeak): 492 of 508 in tune, 8.4 c rms, the misses nearly all clarion attacks.

**The clarion's attacks, measured (2026-11-30; nothing adopted, the user's call):**
- `scripts/clarinet_attack_sweep.py` (single levers, tongued from silence) ->
  `reports/woodwind/clarinet/attack_sweep.json`;
- `scripts/clarinet_impedance_check.py`: the model's input impedance on the engine's grid against
  the UNSW clarinet's measured spectra (Wolfe, Dickens, Smith; `ImpedClarinet.xlsx` exported to
  the ignored `cache/woodwind/sources/unsw_clarinet/`).

Found:
- The model's resonance frequencies match the real clarinet's within a few Hz on every fingering,
  the register vent's detuning too.
- But the vent hardly weakens the first resonance: 10-13 dB too strong, since the tone holes'
  chimneys have no viscous loss.
- `air.HOLE_VISCOUS` (a tube's boundary-layer resistance on each open chimney, held at 300 Hz;
  1 = theory, 0 = off, bit for bit, the default) at 1 brings the vented first peak within
  0.5-1.3 dB of the measured clarinet's.
- In the engine at 1: B5 speaks (+13 c); clarion attacks 15-30 % faster (C#5 67 -> 47 ms, F5 93
  -> 77, A5 143 -> 125); tone 1-3 dB less bright above 1.5 kHz (bands rms 7.65 -> 7.83); pitch
  within 1 c.
- The attacks still pass through a sub-octave reading: the vented first mode and the playing
  mode grow together for ~50 ms.
- A real C6's first peak is +3.4 dB over its playing peak too (it doesn't speak here): what is
  left is the player's side, the tongue's release (1 ms: A5 109 ms) and the vocal tract, not the
  tube.
- Every peak is still 2-3 dB over the measured ones, even all holes shut (the bore's losses).
- A halved register chimney makes B5 and C6 speak, but moves the vent's frequencies 10-14 % off
  the measured ones: not physical, set aside.

**Adopted (2026-11-30, the user's OK): `air.HOLE_VISCOUS = 1`**, its sqrt(f) law on the walls'
scheme (`air.hole_loss_terms`: a constant plus resistances on the high-passed hole flow), the
impedance check on the same law (vented first peaks within 0.1-1.5 dB of UNSW's). The mouthpiece
re-tuned 20.8 -> 21.3 mm. Clarion attacks C#5 67 -> 55 ms, F5 93 -> 85, A5 unchanged; B5 back on
the edge (speaks with a softer lip or a faster tongue); tone bands 1.5-4 / 4-8 / >8 kHz +6.2 / +8.1
/ +5.0 -> +5.1 / +5.3 / +1.5 dB re Iowa mf. Every `air.simulate` instrument hears it (the chalumeau
too; its and the trumpet's caches refit when next used).

**The attack, against real ones** (`scripts/clarinet_attack_modes.py`: the vented first resonance's
level re the fundamental after the first sound, Iowa vs model): real -12 to -33 dB in the first
30 ms, falling fast; the model's 0 to +5 dB, ~100 ms to fall. Sources read (UNSW): Li, Almeida,
Smith & Wolfe, JASA 139, 825 (2016) (experts' clarion C5: mouth pressure built 100-150 ms before
the release, ~2.5 kPa at it, ~3 kPa steady; the fundamental grows ~1000 dB/s); Almeida, Li, Smith &
Wolfe, JASA 142, 3376 (2017) (tongue releases take 2-5 ms; the aperture's step makes a water-hammer
pulse, p = rho c u / A: the engine already has this physics, at a 4 ms release). Ruled out as the
cause, each measured: the tube (its impedance now matches), the vocal tract (below), the reed's
resonance and damping over 1.5-3 kHz x Q 1-6 (`scripts/clarinet_reed_fit.py` ->
`reports/woodwind/clarinet/reed_fit.json`: +22 to +35 dB excess everywhere), the swept flow, the
closing pressure. A harder breath shortens it (vel 0.7: the first mode gone by 60-100 ms). Left:
the excitation (a note grown from below threshold out of turbulence, as Li's normal articulation,
vs the model's tongue step) or the one-mode reed. Open.

**The vocal tract** (built, off by default: `varimu/woodwind/tract.py`, `air.simulate(..., tract=)`,
`clarinet.simulate(geo, ctl, tract)`): Fritz & Wolfe 2005's model (JASA 118, 3306; web:
https://arxiv.org/abs/physics/0505195) on the engine's grid: Story's male area function (the voice
model's), the walls' visco-thermal losses and Sondhi & Schroeter's yielding walls (the voice
model's constants), an expert's 15 mm^2 glottis (4.7 mm effective length), their 1.5 MPa s m^-3
glottal resistance, a resistive 9 mm subglottal load; the player holds the mean mouth pressure (the
control), so the tract adds only its acoustic load. Checked: the schwa tract's input impedance 338
Hz 3.6 MPa s m^-3, 1233 Hz 6.2, 2432 Hz 8.1 against their 16 players' 200-300 Hz 1.8-5.6, 1.0-1.4
kHz ~3-10, 2.1-2.4 kHz; "ee" gives 749 Hz 65 (theirs: a strong peak at 560-1000 Hz); playing, the
mouth's acoustic pressure is 6-15x under the mouthpiece's (32x on A5; Li et al.: 5-10x); pitch moves
a few cents, level < 1 dB. It doesn't calm the attacks, and no voicing (schwa, i, u, I, e) makes
B5 / C6 speak ("ee" drives squeaks off its own resonance). Cost: 3.8x -> 6.1x slower than real
time. Kept for pitch bends and the altissimo later.

**The reed decides the top** (`clarinet_reed_fit.py`; listening files by `scripts/clarinet_reed_ab.py`,
removed with them once chosen; **the user chose B by ear, 2026-11-30: `REED_DAMPING_S` 6000**,
the mouthpiece re-tuned 20.6 mm, written B5 in the chart, K. 622 re-rendered: 494 of 508 in tune;
"still a bit of a weird attack"): at the tone fit's
2500 Hz / 9000 1/s (Q 1.75) neither speaks; 2500 / 6000 (Q 2.6): B5 +15 c, tone bands rms 7.53 dB
(7.68 now, the top bands 1-2 dB brighter); 2000 / 4500 (Q 2.8): B5 +12 c and C6 +16 c, tone 9.39 dB
(+6 dB at 4-8 kHz); 1500 / 4500: both in tune, tone 10.07 dB. (These tone numbers are at velocity
0.25, `clarinet_reed_fit.py`'s; `clarinet_tone.py`'s default 0.5 gives 10.5 dB for reed B.)

### The tongue's release (2026-11-30, the user's next step 1; nothing adopted, the user's call)

Tried as opt-in options in `air.py` (the tongue a one-sided stop that covers the slit's entrance and
uncovers it as it leaves; a tongued note's pressure built before the release to a share of its target,
then risen), scored by `clarinet_tongue_study.py` and `clarinet_growth_rates.py`, K. 622 rendered per
variant, listening files by `clarinet_tongue_ab.py`. **All of it removed when the designed clarinet
became the clarinet** (the user's "A" kept the tongue as it was; the numbers below are the record).
Sources read: UNSW's articulation pages and papers
(Inwood et al. 2016 poster; Almeida, Li, Inwood, Smith & Wolfe, ISMA 2019, "Clarinet tonguing: the
mechanism for transient production"; web: https://newt.phys.unsw.edu.au/jw/clarinet-articulations.html):
the tongue seals the channel, which "opens in about 7 milliseconds"; the lip overdamps the reed after
the release; the mouthpiece pressure follows the aperture (the water hammer), so the release sets the
note's starting amplitude; the note then grows exponentially (475 +- 20 dB/s on their machine).

What the growl is (band envelopes of the mouthpiece and the radiated sound, model and Iowa):
- the release's step of flow kicks the vented first mode to ~-28 dB re the steady note, level with the
  note itself; the reed then holds it neutral until the note saturates (~100 ms). On the Iowa notes that
  band stays at the recording's noise floor (-48 to -60 dB) throughout;
- the playing mode grows from the kick at about the same rate in both when measured from the first
  sound, but in the exponential stage proper the model's grows at 285-360 dB/s against the real notes'
  470-730 (C#5 469, E5 523, F5 571, A5 732), while the first modes grow alike (real 24-295, model
  13-367). On A5 the model's first mode grows faster than the note. The real clarinet's A5 first peak is
  +2.4 dB over its playing peak (UNSW; the model's +2.8), yet it starts clean: the real reed and player
  favour the note's frequency by more than that.

Measured (excess = the first mode's level over the real note's in the first 60 ms, mean of five notes;
today +21.7 dB):
- every gentler release is worse at the same timing: the tongue sealing the slit at a 4 ms release
  +40, the breath built to 0.83 at the release +22.6 (released at 0.75, near threshold, through a first
  seal model since replaced: +28); a faster tongue (2 ms) +19.1, an overshoot at the release +20.7;
- a **slow, smooth seal** (the slit uncovered over 7-20 ms) lowers both kicks 25-35 dB: excess +12 to
  +21, E5 as clean as the real note, the growl gone on C#5-F5. But the note then grows out of the breath
  noise and sounds 34-130 ms after the release (today 6 ms), and A5 still growls: its first mode grows by
  itself. In K. 622: 479 / 480 of 508 in tune at 7 / 15 ms against 494
  today; short tongued notes go silent (5 / 8: bar 58's staccato E5, bars 63 and 92), more notes land on
  the twelfth (13 / 9 against 3), the sub-octave misses drop (6 / 3 against 8);
- **the reed's swept flow** (0.5-2e-4 m^2): the notes fall into the low regime (+5 to +12 dB of first
  mode at 150-300 ms), tone 10.5 -> 14.6-19.6 dB. Out;
- **the reed's resonance and damping** (1500-3000 Hz, Q 1.7-5.2) and **a harder breath** (vel 0.25-1):
  the note's growth reaches the real rates at vel 0.75-1, but the first mode's grows as much; the best
  margin (the 1500 Hz reed at vel 0.75) is 460 / 290 / 250 / 140 dB/s on C#5 / E5 / F5 / A5 against the
  real 445 / 344 / 392 / 437;
- **a vocal tract tuned above the note** (Chen, Smith & Wolfe 2009: clarinettists tune a tract
  resonance ~100 Hz above the note in the clarion; the earlier five vowels were untuned): a geometric
  blend of Story's schwa and "ee" moves the tract's mid resonance 1234 -> 516 Hz. Tuned 50-85 Hz above
  E5 / F5 / A5, the note grows at 470-780 dB/s while the first mode decays (F5 -134 dB/s); with the
  smooth seal the first mode is -43 to -48 dB re the note (cleaner than real), on pitch in 8-24 ms; with
  today's tongue the kick stays 30 ms, then is gone. But it pulls the pitch (E5 -20 c, F5 -52, A5 -5),
  works only in that narrow band (further off the note jumps to the tract's frequency), never cleaned
  C#5 or B4 (their tracts would need resonances under "ee"'s), and Story's "ee" is several times more
  resonant than Fritz & Wolfe's measured players. The engine holds one tract per run: in a phrase it
  can't be retuned per note yet.

Options (the user's, from listening files since removed):
1. **A vocal tract the player retunes per note** (Chen et al. 2009), the one lever measured to give the
   real notes' growth margins: the engine's tract made time-varying, its resonance strength checked
   against measured players' first (Story's "ee" may be too resonant: the narrow band, the pitch pull),
   and a tuning rule per note; then the attacks and K. 622 again. B4 / C#5 need shapes below "ee".
2. The smooth seal as an articulation (a soft, breathy start), not the default: it removes the growl
   but sounds late, and costs K. 622 15 notes.
3. A distributed reed (a beam rolling onto a curved lay) in place of the one-mode reed: unmeasured;
   no one-mode setting reached the real margins.
Not started: the user's steps 2-4 (break crossings at speed, dynamic range, vibrato).

**The user's verdict (2026-11-30): "A" (today's tongue) sounds best.** The tongue stays as it was;
the variants were removed with the designed clarinet's adoption.

### Designing the register vent (2026-11-30, the user: the clarinet gets the oboe's freedom)

The user's rule: the clarinet needn't copy the Y250; anything may change if it follows the physics
(air, keys, reed) and the sound matches the Iowa clarinet. So the growl's cause was attacked in the
instrument: the vented first resonance stands as tall as the playing one (A5 +2.8 dB), and the
register vent's job is to destroy it. `scripts/clarinet_register_design.py` (the impedance: one
vent's radius x chimney x position, every fingering with the register key; `--engine`: each vent
sized in the engine on the notes it serves, tongued from silence with today's tongue) ->
`reports/woodwind/clarinet/register_design.json`, `register_engine.json`.

Found:
- On the impedance a vent moves the first peak only ~2-4 dB (a narrower, shorter vent damps it by its
  viscous loss; moving it toward the mouthpiece helps the top and detunes the bottom), but in the engine
  a small vent kills the first mode (the jet loss through a small hole grows with the flow, which the
  linear impedance leaves out): the first mode decays where it held or grew.
- No one vent serves the whole clarion: the upper vent that cleans G5-C6 sends B4-F5 ~870 c up.

**The design** (`clarinet.use_vents("designed")`, off by default: `VENTS = "y250"` is the measured
clarinet, bit for bit; `DESIGN_VENTS`, values "design: optimized"; `air.Keywork`'s new `requires` /
`blocked_by`, empty = as before): three vents, switched by the fingering as a saxophone's octave key
switches its two:
- the lower vent, hole 24 narrowed (b 1.5 -> 1.05 mm) and shortened (chimney 12.5 -> 2.5 mm), opened by
  the register key while R1 is down: the clarion B4-F#5;
- the upper vent (b 0.9 mm, chimney 2.0 mm) at 106.5 mm, 50 mm higher, while R1 and the A key are up:
  G5-C6;
- the throat vent, the Y250's own register vent 10 mm lower (166.5 mm, on the back: hole 23 is at that
  height), while the A key is down: the throat A#4, which a pinhole sent ~1800 c up (its vent is its tone
  hole).

Measured (the designed clarinet tuned: mouthpiece 20.60 -> 20.26 mm):
- **Attacks, today's tongue** (first mode re the note at 0-30 / 30-60 ms; real B4 -12 / -20, C#5 -15 /
  -27, E5 -19 / -27, F5 -33 / -49, A5 -26 / -36): designed B4 -12 / -42, C#5 -12 / -53, E5 -12 / -43, F5
  -11 / -41, A5 -14 / -53 (the Y250 -4 / -16 ... +4 / 0); on pitch in 19-33 ms (B4 99), the Y250 52-112.
  The growl lasts ~30 ms, then the note is cleaner than the real one's.
- **Range:** written B5 and C6 speak (-11 / -14 c at velocity 0.4; the Y250's B5 -693 c at 0.4), C6 in
  the chart.
- **Pitch** (velocity 0.4 against equal temperament): the throat A#4 +16 -> -11 c, B4 -15 -> -6, G5 +8 ->
  +19, G#5 +10 -> +14, A#5 +7 -> -7; the chalumeau within 1-4 c of before.
- **Tone** (`clarinet_tone.py`, bands rms vs Iowa mf): 7.59 -> 7.57 dB at velocity 0.25, 10.53 -> 10.15
  at 0.5.
- **K. 622** (rendered with these three vents, since removed):
  476 of 508 in tune against the Y250's 494. Not the attacks: the misses are slurs across the break at
  speed, bars 138-140 (19 notes on the twelfth against 3; C5 slurred up staying on its F3), and B4 an
  octave down in bars 60-61. Cause, measured on the controls: **the switch flickers.** In a slur from C5
  (register key + R1) down to G4 (all up), or a tongued B4 from G4, the fingers move at their own times,
  and when R1 is up while the register key is still down the upper vent opens for 4-11 ms. Every failing
  transition had that flicker (G4 in bar 138 8.9 ms, bar 139 9.7 ms, C5 4.9 ms); the same notes without it
  played. A small vent flicked for 5-10 ms is enough to flip the regime (as a player's flicked key does).
  Options: the switch latched (the vent's pad opens only if its condition holds ~15 ms: a damped linkage);
  a player who moves the register key last going down and first going up (a fingering skill); one vent
  without a switch (the narrow vent alone: excess +8.2 dB, B5 / C6 speak; the throat A#4 unmeasured).

#### Crossing the break (2026-11-30, the same day; the user: "experiment until it gets figured out")

The user heard the first design's K. 622 squeak (notes going up a register). The 32 misses (Y250 14),
traced on the controls (which vents opened between the note before and 40 ms into the note):
- **Twelfths, 20** (Y250 3): every one a slur or tongue from a clarion note (register key + R1) down to a
  throat or high chalumeau note (G4, E4; then the regime held through the next D4 / B3). The upper vent
  opened for 4-15 ms while R1 was up before the register key. The upper vent sits where it serves G5-C6,
  which is also where throat fingerings' twelfths are favoured, so a flick captures them.
- **Octave down, chalumeau note or silent, 13:** written B4 / C5 in fast staccato and slurs (bars 60-61,
  138-140), the lower vent open as meant: the longest clarion fingerings start slowly on the lower vent
  alone (B4 ~100 ms to pitch) and a short note never leaves the vented first resonance's regime (the
  Y250 has the same misses, fewer).

What was tried (K. 622's four passages, two takes each, per variant):
- **The throat notes right hand down** (`clarinet.THROAT = "rh_down"`, `use_vents("designed", "rh_down")`;
  default "open": the Y250 and its chart unchanged; R1-R3 stay down on written G4-A#4, as players cross
  the break; the lower vent now blocked by the A key so A#4 still opens only its own vent): R1 down keeps
  the upper vent shut when the register key lifts late, and fewer fingers move. **All twelfths gone:**
  497 of 508 (the Y250 494). The throat notes move little (G4 +5 c, G#4 +3, A4 +13).
- A one-way latch on the upper vent (a pad that opens only once its condition held 12 ms, a door
  closer's dashpot): 485 alone, nothing added to the right hand down (identical counts). Removed.
- **The lower vent sized on the passages** (`scripts/clarinet_break_sweep.py`, the two failing passages
  x two takes, the mouthpiece pinned; `reports/woodwind/clarinet/break_sweep_{lower,split,split2}.json`):
  moving hole 24 from 156.5 to 166.5-176.5 mm clears the misses (0-1 of 284, today's 11) and B4 / C5 speak
  in 27-43 ms, but F5 / F#5 growl again (first mode at 30-60 ms -21 / -16 dB with r 1.35 at 176.5, today
  -41 / -36). One position can't serve the lower clarion either, so **a second lower vent** (hole 27),
  opened with the register key while R3 is down and neither the G# nor the A key (B4-D5), hole 24 kept
  for all of B4-F#5: 0 misses at r 1.2 mm, chimney 2.5 mm, x 171.5-191.5 mm (r 1.05-1.35); the further
  down and smaller, the less it sharpens B4 (two vents open: +43 c at 171.5 / r 1.35, +15 at 191.5 / r 1.2,
  +9 at 191.5 / r 0.9, whose neighbours miss one or three). Adopted: **hole 27 at 191.5 mm, b 1.2, chimney
  2.5** (on the back; hole 22 is 2.5 mm lower on the front), its neighbours all 0 misses.

**The designed clarinet now** (four vents, the throat notes right hand down; mouthpiece 19.93 mm):
- **K. 622: 508 of 508 in tune** in both takes of all four passages, 8.2 c rms (the Y250 494, 8.4 c).
- **Attacks** (today's tongue, first mode at 0-30 / 30-60 ms; real B4 -12 / -20, C#5 -15 / -27, E5 -19 /
  -27, F5 -33 / -49, A5 -26 / -36): B4 -16 / -48, C#5 -22 / -52, E5 -12 / -43, F5 -11 / -41, A5 -14 / -54;
  on pitch in 19-45 ms (the Y250 52-112).
- **Pitch** (velocity 0.4, all 33 notes speak): 10.4 c rms (the Y250 9.9 c over the 31 that speak; B5
  doesn't, C6 isn't in its chart). Off by more than 15 c: E3 -29, F3 -27 (as the Y250's -27 / -24), G5
  +18, B5 -14, C6 -18.
- **Tone** vs Iowa mf (bands rms, velocity 0.25): 7.39 dB (the Y250 7.59).

**The main clarinet (2026-11-30, the user's call, as the designed oboe became the oboe):** this is
the clarinet now. `clarinet.VENTS = "designed"`, `THROAT = "rh_down"` by default; the measured Y250
stays the foundation and the reference (`use_vents("y250", "open")`: `tests/test_clarinet.py`'s Table 2
tests and `clarinet_impedance_check.py` against UNSW's measured clarinet run on it;
`clarinet_register_design.py` and `clarinet_break_sweep.py` are the design's record). Removed with the
adoption: the rejected tongue options and their scripts (`clarinet_tongue_study.py`,
`clarinet_growth_rates.py`, `clarinet_tongue_ab.py`), the variant runner `clarinet_k622_variant.py`, the
reed A/B (`clarinet_reed_ab.py`), and their renders (the variant K. 622 folders, both A/B folders, the
first renders' diagnosis); `reports/woodwind/mozart_k622/` and `reports/woodwind/clarinet/` re-rendered
on the main clarinet. Agreed next if trouble remains (the user's idea, 2026-11-30): a
practised player, each transition of a piece rehearsed and its smallest physical fix logged (finger
order, an alternate fingering, the breath, a half-tongue, later the lip), robust across takes, per
instrument version; only after the instrument's own fixes, so practice never hides a design fault.

## The trumpet (2026-11-29, the user's next step)

`varimu/woodwind/brass.py` (the engine), `trumpet.py` (the instrument), `impedance.py` (the
network's input impedance, for checks), `scripts/trumpet_study.py` ->
`reports/woodwind/trumpet/` (README the listening guide), `scripts/trumpet_tone.py`,
`tests/test_trumpet.py`. A keyboard key presses the trumpet's pistons and sets the lips'
tension. A note so depends on the note it came from in two ways: through which pistons
move (half-valved moments come for free), and through whether the lips must change
partial.

### The engine (`brass.py`)

`air.py`'s scheme (staggered plane waves at Courant 0.9, the sqrt(f) wall losses, the bell's
radiation load) generalized from one bore to a network of tubes:
- **Profiles integrated, not sampled.** Each cell's mass is rho int dx / S and each node's
  volume int S dx over the profile, so the 4 mm grid holds the cup's volume and the throat's
  mass.
- **Piston valves.** A valve joins its loop to the main bore at two junction nodes. Up, the
  air goes through the main bore's cells between them (the straight windway); down, through
  the loop. Each path's two end cells are ports, whose open area is the overlap of two
  circles of the bore's diameter (one in the casing, one in the piston): pressing slides the
  straight ports apart and brings the loop's together. Halfway down, both paths are partly
  open. A port has the orifice's mass and Borda-Carnot's loss on the jet's expansion,
  implicit. After Bilbao, "Modelling of brass instrument valves", DAFx 2011.
- **A sealed loop** keeps half a cell's air at each junction. Moving that air onto the
  loop's side left each junction half a cell's volume for three cells' flow, and the grid
  went unstable (a 1e-4 change in the open horn's impedance either way).
- **The lips.** The "elementary" outward-striking valve, its equations and values from
  Matteoli et al. 2022 (arXiv:2112.08751, Table 1, after Velut et al. 2017): Q 7, w 12 mm,
  and the rest opening H = k / f_l (k 0.074 m Hz, their fit of Elliott & Bowsher's
  measurements). The open area near closure is w h^2 / (h + 0.3 mm), since S ~ h^2 fits
  low regimes better (their remark on Bromage et al. 2010).
- **No lip contact force** (an impact as an impulse made buzz on the clarinet).
- **The sound:** the bell's outflow as a monopole at 1 m, with its on-axis gain (a
  first-order shelf to 2x at ka = 1).

### The instrument (`trumpet.py`)

- **The bore, mouthpiece to bell,** is OpenWInD's pointwise Bb trumpet (Inria, GPL;
  `examples/frequential/Geom_trumpet_conical.txt`, release 0.4.1). The file doesn't name the
  instrument. Its irregular radii read like a caliper measurement, and it matches a Bach
  Stradivarius' published figures: an 11.64 mm bore (ML 0.459"), a 122 mm bell (the 37
  bell), a 3.65 mm throat (#27), 1.419 m in all. The Iowa reference is a Bach 180S37. Kept
  fixed.
- **Other bores looked at:** OpenWInD's Besson E0925 tomography is measured but a natural
  trumpet (2.07 m, no valves). Myers' 1998 thesis has bore plots, not tables. No published
  table of a modern Bb trumpet turned up.
- **The valves** (provisional: the profile is the open horn):
  - three pistons in the cylinder after the tuning slide, each with a 30 mm windway and a
    loop at the bore's radius;
  - each loop's length tuned on the input impedance, the 4th resonance a whole tone / a
    semitone / a minor third lower: they add 188 / 88 / 296 mm, against HyperPhysics' 179 /
    86 / 278 mm;
  - not tuned by ear: the one-mode lips pull a note toward their own resonance, so loops
    tuned on the played pitch came out up to 100 mm long.
- **The lips' mass**, the one lip value fitted: mu 7.33 kg/m^2 (the trombone's 9.09), so
  the thresholds match Fletcher & Tarnopolsky's (JASA 105, 1999) measured K = 7 Pa/Hz times
  f. The model then reproduces their proportionality on its own: 6.8 / 7.3 / 6.6 / 6.9
  Pa/Hz at written C4 / G4 / C5 / G5.
- **The breath** is 1.25-3.0x that threshold over velocity, capped at their 25 kPa.
- **The player's lip tension per note** is the middle of its slot: the lips' resonance swept
  over 0.70-1.10 of the note, the target the middle of the longest run where the note's
  own partial speaks (`slots.png`: 0.81-0.87 through the 6th partial, ~0.9 at the top).
- **The main tuning slide** is the one value tuned on played pitch, the open notes' mean in
  tune. It sits 12.8 mm in: air at 20 °C plays the measured horn ~25 c flat, as warm breath
  would correct.

### What it showed

- **Pitches are predictions** (velocity 0.25: 30 of 31 speak, rms 19.5 c). The valve
  combinations on the 3rd partial come out sharp: C#4 (1+2+3) +53 c, D4 (1+3) +33, E4 (1+2)
  +29, D#4 (2+3) +23. This is real trumpets' valve-compensation flaw (why they have 1st and
  3rd slide triggers), and nothing put it in. The 8th partial plays ~45 c flat, where the
  horn's resonance is; loud low notes go 25-45 c flat.
- **Piston changes behave as hoped.** The oscillation keeps going through the half-valved
  middle (`transitions_to_G4_waveforms.png`).
  - One piston glides in 32 ms.
  - Two pistons take 49 ms, 13 ms of it unpitched.
  - Crossing pistons (F4 -> F#4: valve 1 up, valve 2 down) settle in 34-52 ms over five
    takes, with 0-18 ms unpitched, depending on which piston leads.
- **Lip slurs and attacks are too slow.** The pitch arrives in 30-80 ms, but a change of
  partial lets the oscillation collapse 15-30 dB, and the new regime regrows at ~13 dB per
  100 ms. Lip slurs settle in 180-310 ms and a tongued note in 350 ms, where a real
  trumpet's attack builds in tens of ms. Q 15 halves it all (`../trumpet_q15/`, a preview
  without refitting).
- **Tone** (`scripts/trumpet_tone.py`; reference: the Iowa MIS Bb trumpet, a Bach 180S37,
  anechoic, non-vibrato, pp / mf / ff, in the untracked `real instrument samples/Iowa MIS
  Bb trumpet/`; `reference.TRUMPET`). Against mf, ten notes:

  | | Bands rms (dB) | 1.5-4 / 4-8 / >8 kHz vs mf (dB) | Harmonics rms (dB) |
  |---|---|---|---|
  | First renders (rigid closure, mu 5.45) | 15.5 | -3 / +3 / +28 | 11.4 |
  | The build (lip Q 7, velocity 0.4) | 14.2 | -9 / -13 / +6 | 15.1 |
  | Lip Q 15 | 12.1 | -5 / -2 / +18 | 9.7 |

  - The lips' closure was the top octave's excess: the smooth area took 10 dB off >8 kHz.
  - The low notes' fundamental is 15-20 dB too strong against h2-h6 (real: h1 20 dB under
    the formant at 1.2-1.5 kHz), and the upper notes are too pure.
  - Tried without effect on h1:
    - the bell's spherical wavefront (Benade & Jansson's cap areas: 1-2 dB);
    - the lips' Q, width and rest opening;
    - the breath's level;
    - the bell's on-axis gain.
  - The model's cup-to-1 m transfer is physically consistent, so the real cup pressure must
    be richer in h2-h6 than this lip makes.
  - Iowa's ff is barely brighter than its mf; its pp is much darker than any note the model
    holds (the one-mode lip jumps to a large oscillation at threshold, the clarinet's "pp
    too rich").
- **Cost:** 3.1x slower than real time in Python (513 nodes, 12 ports).

### Options (the user's call)

1. **Listen** (`reports/woodwind/trumpet/README.md`): the half-valved piston changes against
   the crossfaded samples; then `trumpet_q15/` against the build.
2. **Q 15** as the build: twice as fast, closer in tone, but outside the published 3-7. It
   would be one more value fitted to Iowa, with the fits redone (~8 min).
3. **A two-mode lip** (the lips' outward "swinging door" plus the upward "sliding door":
   Cullen, Gilbert & Campbell 2000; Newton et al. 2008; a Forum Acusticum 2023 paper that
   proposes it to fix the one-mode lip's sharp intonation). The physics candidate for the
   slow regrowth, the strong fundamental and the lips' pull on pitch together. It needs a
   sourced second mode.
4. **The player:** a real attack's overpressure behind the tongue (a bigger seed), and
   lips that retune faster or ahead of the valves in a slur.
5. **Nonlinear propagation** in the cylinder, for a brassy ff. Iowa's ff hardly needs it.
6. **Then the queue:** the double reeds.

## The oboe (2026-11-29, the user's next step)

`varimu/woodwind/double_reed.py` (the engine), `oboe.py` (the instrument),
(the measured Strasser played as an instrument by `scripts/oboe_study.py` and
`scripts/oboe_tone.py`, both removed 2026-11-30 with its renders: the designed oboe below
replaced it; `oboe.py` stays as its foundation), `tests/test_oboe.py`. A conservatory oboe played by its fingers and
keys: the conical bore, a double reed, the conservatoire's interlocked keys, the half-hole
and the two octave keys.

### The engine (`double_reed.py`)

`air.py`'s bore, holes, bell and radiation, line for line, with a double reed in place of
the single one. It sits beside `air.py` rather than in it, so the clarinet's and trumpet's
fits (cached by `air.py`'s bytes) stay valid.
- **The reed**, after Almeida, Vergez & Caussé, "Quasistatic nonlinear characteristics of
  double-reed instruments" (JASA 121, 2007; arXiv:physics/0607011). Its opening is an area
  on a mass-spring driven by the pressure drop at the duct's constriction, with their
  measured area stiffness k_s 1.04e10 Pa/m². The flow is Bernoulli through the slit, plus
  their **pressure recovery** in the staple (a conical diffuser: C_P 0.8 at the 4 mm²
  constriction). That recovery is what moves the double reed's flow maximum from p_M / 3 to
  p_M / 4-5. It acts as a lump at the slit, so the quasistatic curve from mouth to staple
  is their measured one (`tests/test_oboe.py` checks it in the running engine). The closure
  is smooth (S² / (S + 0.1 S0)), there is no swept flow, and the blades beating together are
  the clarinet's stiff contact.
- **The reed's volume** (the blades' give; in the first round also the cane channel) is a
  lump at the bore's first node, Plitnik & Strong's "reed cavity". The blades' swept flow is
  there as `SWEPT_LENGTH_M`, off.
- **The keywork** (`Keys`) has what the clarinet's lacks: keys that another finger's ring
  holds shut (the conservatoire interlocks) and perforated plates (the half-hole).
- **The player** is `air.perform`'s, plus a breath in pascals per note and velocity, the
  embouchure per note (the reed's resonance and beating pressure, moved with the fingers on
  a slur: `ReedControls`), and a
  **measured attack**. Fuks & Sundberg (KTH TMH-QPSR 3/1996, Fig. 7, oboe G4 mf) measured the
  pressure behind the tongue peaking 3-7 cm H₂O over the steady pressure, then falling after
  the onset. The player builds 5 cm H₂O over, lets the tongue go at 25 ms (once the breath
  is built) and falls back over 0.25 s.

### The instrument (`oboe.py`)

- **Bore and holes, measured:** a Strasser oboe with its staple, from Plitnik & Strong,
  "Numerical method for calculating input impedances of the oboe" (JASA 65, 1979):
  - Table III: the joints as cones (caliper, micrometer, meter stick);
  - Table IV: all 20 tone holes (distance from the bell, diameter, length, pad diameter, the
    pads' 3 mm lift, the two perforated plates' 1 mm holes);
  - read off the scan by eye, row by row. Table III's second bell row says 7.53 cm, but
    its distances say 3.53 (10.85 − 7.32), and the distances agree with every other row and
    the 62.53 cm total, so they are used (the first build used 7.53 and squeezed the bell's
    flare into 3 cm). The staple's 4.7 mm end steps onto the joint's 4.0 mm top, as the paper
    notes. Kept fixed.
- **The fingerings:** the Woodwind Fingering Guide's basic chart for the conservatory oboe
  (T. Reichard, wfg.woodwind.org/oboe), Bb3-C6.
- **The keywork is my inference (provisional), checked on the measured holes:** each hole
  opened first, with all below it open, raises the input impedance's first peak about a
  semitone. The fingers sit on holes 6 / 8 / 10 / 12 / 14 / 16 (R3 R2 R1 L3 L2 L1), with L1 and
  R2 as the perforated plates. The pinky keys close 1-4; Eb, F and G# lift 5, 7 and 11; the
  octave keys lift 19 (the thumb's, E5-G#5) and 20 (the side key, A5-C6). R1's ring also
  closes hole 9 (the paper: open below C5, closed for it). The **conservatoire interlocks**
  are what make 12-|1-- a Bb and 1--|1-- a C: R1 lifts the Bb vent (13) unless L3 is down
  and the C vent (15) unless L2 is down. The vents then close as the blocking finger lands,
  so their timing is the fingers'. The test checks every first-octave note's highest open
  hole.
- **The breath, measured:** player Ob1 of Fuks & Sundberg, Table A5, on a Marigaux
  conservatoire oboe (Strasser is Marigaux's other name). Mouth pressures per note at pp /
  mp / mf / ff, the arpeggio up and down averaged, are velocity 0 / ⅓ / ⅔ / 1. Ob1 played
  3.8-6 kPa, and pp to ff moved the pressure only 5-30 %.
- **The reed's channel, measured:** Almeida et al. 2007, Fig. 14 (an oboe reed's channel
  measured on a mold, read off by eye): 28 mm from the tip, 2.6 → 6.6 mm², then the staple's
  4.2 mm² (Plitnik & Strong's staple top: 4.15). The bore starts at the reed's tip (65.3 cm
  in all). Added in the second round (below).
- **The reed with the lips on:** Almeida et al.'s stiffness and recovery, the damping 3000/s
  (provisional, chosen for playability). The beating pressure p_M was first one value for
  every note (13 kPa). Fitting the threshold to Ob1's pp was tried and is ill-posed: the low
  register's threshold is 0.3-0.6 × pp at every p_M, and it isn't monotonic in p_M.
- **The embouchure per note, two-dimensional** (like the trumpet's lips): where the lips sit
  on the reed (its resonance, 1.0-4.5 kHz) and how hard they press (its beating pressure,
  9-16 kPa; Fuks & Sundberg: players change the embouchure's tightness). Each note is tongued
  at mf over that grid, and the player settles where it speaks **periodically** (energy off
  the harmonic series 10 dB or more under that on it) within 150 c, most securely: the
  speaking cell with the most speaking neighbours (`oboe.most_secure`), not the one most in
  tune (`slots.png`). The top notes take the loosest lips (9-11 kPa).
- **The reed's volume** (now only the blades' give, the channel being in the bore) is the
  one value tuned on played pitch: 0.076 cm³. The slots are found again at that volume.
- **C6** plays the chart's alternate -23|12-: the basic II 1--|1-- speaks cleanly at no
  embouchure (0 of 40 cells, the alternate 10).

### What it showed

**First round** (the reed a 0.264 cm³ lump at the staple's top, one beating pressure, the
resonance alone per note, a note "speaking" if within 150 c):
- every note spoke at Ob1's pp and mf, 26 at ff;
- pitch rms 48 c;
- the tone was close to Iowa without any fit (bands rms 7.3 dB vs mf, 6.1 vs ff; Bb3 h1 −11 /
  h4 0 dB, real −8 / 0);
- **Bb3 and B3 warbled** (heard by the user). They were quasi-periodic: next to the
  harmonics of Bb3's 225.6 Hz ran a second, stronger series 11.7 Hz above them, with ±13 Hz
  sidebands around the fundamental, and more energy off the harmonic series than on it
  (+4.3 / +3.4 dB). This is the "pseudo-periodic" regime Dalmont & Gilbert (Forum Acusticum
  2023) find when the first two resonances are inharmonic: these fingerings' f2 / f1 is
  ~2.1. G5, G#5 and C6 broke up too.

**What fixed the warble (second round, the user: "let's try to fix these issues"):**
- A diagnosis per note (the grid's passive resonance against the played pitch) put most of
  the error in the passive instrument: its resonances were stretched, −23 c at Bb3 to +121
  at Bb4 and +243 at A5, and the reed pulled everything 30-60 c down. The reed volume,
  tuned to the mean, can't fix a stretch.
- The **reed's channel** (above) halved the second register's passive stretch (A5 +243 →
  +110, C6 +137 → +55) and evened the first register's next resonance (1.98-2.01 × its own,
  was 2.01-2.08). Bb3 and B3 kept their 2.09-2.10 (the bell).
- The **periodic criterion** stopped the slots settling in a quasi-periodic regime; the
  **2D embouchure** lets the low notes and the top take different lip pressures.
- Tried without success: the blades' swept flow (`SWEPT_LENGTH_M`, kept off: 8 mm silences
  Bb3-C4); extra losses (wall losses ×1.5 / ×2, for Plitnik & Strong's leaky pads and
  joints: they silence the low notes); one reed setting for all notes (a grid over p_M,
  damping and volume: at best 7 of 8 test notes). On the first round's bore with the new
  criterion, Bb3 has no clean cell at all: the channel is what makes it clean.

**Now:**
- **No warble.** Every note is periodic at mf (−37 to −48 dB off the harmonics). At pp and
  ff all are at −12 dB or below except G5 at pp (it jumps register) and G#5.
- **Speaks:** 26 of 27 at mf, 25 at ff, 23 at pp. **G#5 speaks cleanly with none of the
  chart's fingerings** (basic, C#4's twelfth, either octave key) and plays a wrong regime
  (about −580 c). It sits at the seam between the two octave keys, whose holes are inferred.
- **Pitch improved only a little:** rms 42 c at mf (was 48). The low notes are 55-85 c flat,
  Bb4 +56, A5 +68, A#5 +80. The passive stretch remains in the first register (the bell
  notes, and Bb4's vent).
- **Transitions are cleaner and more consistent** (into D5, the report's README):
  - the half-hole octave from D4 glides in 29 ms with no unpitched moment;
  - one pinky key settles in 17 ms;
  - the cross from C5 takes 33 ms, 11 of them unpitched (10 ms with ideal fingers);
  - tongued from silence, 43 ms.
  Five takes of the cross settle in 25-36 ms with 12-29 ms unpitched (the first round:
  41-295 ms).
- **The tone got brighter:** bands rms **15.7 dB vs Iowa mf** (was 7.3) and 9.0 vs ff. Every
  note is +15-30 dB over 4 kHz, the low notes with their low embouchures included, so it is
  the channel: the reed's flow pulses no longer pass through the first round's large
  volume. The closure's smoothness (SMOOTH_S 0.3 / 0.6) and the lips' damping (6000 /
  9000/s) move it by 1-3 dB.

**Cost:** 3.4x slower than real time in Python.

### Options (the user's call)

1. **The trade-off, now:** the channel gives clean low notes, a slightly better pitch and
   consistent transitions, but a bright tone (+16-23 dB over 4 kHz). Without it the tone is
   right and Bb3 / B3 warble. Either keep the channel and find the brightness's physics (a
   tone fit, as the clarinet's, is the fallback), or go back to the lump.
2. **The remaining pitch stretch:** the bell's real shape (an oboe bell's inner rim, which
   Table III's two cones leave out: no measured profile found), Bb4's vent (hole 13 looks too
   effective), the reed pulling the low notes harder than the high ones.
3. **The octave keys' holes and G#5:** which of Table IV's holes 17-20 each octave and trill
   key opens is my inference; G#5 and A5 / A#5 point at them. A conservatory oboe's key map
   would settle it.
4. **The reed's resonance and damping with the lips** are provisional; a measured lip-loaded
   double reed would replace the embouchure sweep.
5. **The embouchure with dynamics** (players blow harder and loosen the lips together).
6. **A bassoon** on the same engine (Almeida et al. measured a bassoon reed too).

## The tuba (2026-11-29, the user's next step)

`varimu/woodwind/tuba.py` (the instrument, on `brass.py` unchanged), `scripts/tuba_study.py` ->
`reports/woodwind/tuba/` (README the listening guide), `scripts/tuba_tone.py`,
`tests/test_tuba.py`. A BBb contrabass tuba: a keyboard key presses its four valves and sets
the lips, as on the trumpet, on a 5.7 m horn that widens for most of its length.

### The data: no measured tuba bore is public

Looked for first (the lesson of the clarinet and the oboe), and not found:
- OpenWInD's examples have a trumpet, a trombone and an oboe (its valved example is a toy);
- the Edinburgh brass theses (Braden 2006, Woolley 2006, Newton 2009, Hendrie 2009, Logie 2012,
  Harrison 2018) measure trumpets and trombones. Myers' 1998 thesis tabulates scalar parameters
  per instrument, not bores;
- Myers, "The Typology and Timbre of the Tuba" (Michaelstein 2014; Wissner 2019) has measured
  tuba bores, but only in a print book. Campbell, Gilbert & Myers' *The Science of Brass
  Instruments* (Springer 2021) has bore plots.

What is measured and public: the **input impedance of a Besson BE994 Bb contrabass tuba** (with
a Perantucci PT-50 mouthpiece, valves up), in Mattéoli et al., "Diversity of ghost notes in
tubas, euphoniums and saxhorns" (arXiv:2207.05395; Acta Acustica 2022), Fig. 3a. Its curve is a
vector path in the PDF:
- digitized by `scripts/digitize_be994_impedance.py` ->
  `data/datasheets/matteoli_2022_be994_impedance.csv`, with a provenance sidecar beside it;
- the PDF itself is kept in the git-ignored `cache/woodwind/sources/`: arXiv's licence doesn't
  let the repo redistribute it, and the journal's CC BY copy is bot-blocked;
- it gives 12 resonances: the pedal's at 33.0 Hz above a noisy floor, then 58.3-353.3 Hz. They
  lie nearly on Bb0's harmonic series, as a cone's do: the 3rd 38 c flat, the 4th 22 c flat,
  the rest within 18 c.

The Iowa MIS tuba is a Miraphone 1865U CC with five rotary valves (David Spies, 2003; an
Earthworks mic at 5 feet). It is downloaded to the untracked `real instrument samples/Iowa MIS
tuba/` (`reference.TUBA`). Nothing of that instrument is measured. The user chose:
- **the BBb fitted to the BE994**, with Iowa as a family tone reference (a whole tone higher,
  rotary valves);
- **four plain valves first** (the BE994 is compensating, 3 + 1).

The Iowa files need more care than the others:
- **A hiss floor only 25-32 dB under the notes**, mostly above 5 kHz. The note finder reads its
  envelope in 20 Hz-1.5 kHz (`Set.envelope_band_hz`).
- **The C1-B1 files' lowest notes break into fragments.** Their runs pair from the file's end
  (`Set.align_end`), and only notes whose measured f0 is within 50 c are used: mf F1-C4, ff
  E1-C4, pp mostly the top octave.
- **The hiss also sets the mf and pp bands above 1.5 kHz** (mf reads brighter there than ff).
  For the tuba the harmonics are the measure, and the bands count only at ff.

### The instrument (`tuba.py`)

- **The bore is fitted to the measured impedance** (`fit_bore`): bore reconstruction with a small
  family, on the simulation's own grid (`impedance.py` on `brass.build`'s network).
  - **Published, fixed:** the PT-50's 33 mm cup and 8.3 mm throat, the BE994's 18.54 mm bore and
    483 mm bell (sources in `tuba.SOURCES`).
  - **Provisional, fixed:** the cup's depth (32 mm, a funnel) and the backbore to a 13.5 mm exit
    (the PT-50's published "Schaft", read as that).
  - **Fitted:** the leadpipe's length (a cone from the backbore to the valve bore), the valve
    section's (a cylinder at the valve bore), and the expanding branch after it: its length and
    its radius at five knots, a monotone cubic in log radius to the bell's rim.
- **Three fits, and why the last one is kept** (each a differential evolution, then Nelder-Mead):

  | Fit | Resonances | The valves | Pedal resonance |
  |---|---|---|---|
  | The 11 resonances from 58 Hz | 11.3 c rms | valve 1 lowers resonance 2 by 120 c, 3 by 76, 4 by 200 | 36.5 Hz (+180 c) |
  | + valves 1 and 4 lowering resonances 2-6 alike | 7.0 c | spread 6.9 c | 23.4 Hz (-595 c) |
  | + the measured pedal resonance (kept) | 12.3 c on all 12 | spread 14.6 c (valve 1: -169 to -199 c) | 32.6 Hz (-17 c) |

  - **First fit:** the open impedance alone can't tell a bore whose valves work from one whose
    don't. A cylinder spliced into a cone near its narrow end adds mass but little volume, so it
    lowers a low mode by roughly k²: in a pure cone a 0.6 m loop moved resonance 2 by 54 c and
    resonance 4 by 279. The trumpet's measured bore, by contrast, keeps its valves even (valve 1
    -236 / -200 / -226 c on resonances 2-4). So the second fit adds a playable tuba's valves as an
    assumption (model knowledge).
  - **Second fit:** its long narrow front made the horn trumpet-like at the bottom and put the
    pedal resonance 595 c low.
  - **Third fit:** with the measured pedal resonance as a 12th target, one bore does both. It has
    a short leadpipe (0.36 m), a short valve section (0.53 m) and a long, slowly widening branch
    (4.66 m), 5.68 m in all with the slide.
  - **The bounds:** the polish left the evolution's search box. The box's 0.5-1.3 m leadpipe was a
    guess; the fitted lengths are the data's.
  - **Not fitted, from the plot:** above 300 Hz the model's resonances stand ~2x higher than the
    measured ones (`bore.png`).
- **The valves:** provisional positions, 50 mm windways, loops at the valve bore.
  - Each loop's length is tuned on the input impedance (`tune`): the 4th resonance (Bb2) with
    that valve alone 2 / 1 / 3 / 5 semitones lower. That gives 848 / 450 / 1227 / 2021 mm; a
    whole cone's needs longer loops than plain fractions of its length.
  - The chart is the 4-valve one (4 for 5 semitones down, 2+4 for 6, 1+4 for 7), Eb1-D4.
- **The engine is `brass.py` unchanged.** The tuba's constants (a 29 mm piston stroke, the
  uncapped rest opening, slower pistons, its breath law) are set per call by `tuba.engine()`, so
  the trumpet's fits stay cached. Every impedance with valves goes through it too
  (`tuba.input_impedance`): with the trumpet's 18 mm stroke, shorter than the tuba port's
  diameter, a tuba valve up left its loop port partly open (found by the tests).
- **The lips are Mattéoli et al.'s, unfitted:** the values LAUM uses for every tuba in the
  ghost-note paper (w 12 mm, Q 7, mu 9.09 kg/m², H = 0.074 / f_l).
  - The rest opening is uncapped, as theirs (the trumpet capped it at 1 mm).
  - Elliott & Bowsher's openings span lip resonances of 100-450 Hz, so the tuba's 25-100 Hz
    extrapolate H.
  - No measured tuba blowing thresholds were found (Bouhuys and Fletcher measured trumpets, horns
    and woodwinds), so nothing is fitted to thresholds.
- **The breath follows the model's own thresholds** (`fit_breath`). The tuba's thresholds aren't
  proportional to f: 573 Pa at Bb1 to 3.5 kPa at Bb3 (8.4 to 15 Pa/Hz). So the law is a power
  law, 9.85 Pa/Hz × 100 Hz × (f / 100 Hz)^1.29, and the player blows 1.25-3x it over velocity.
  It is installed as brass's `breath_pa` inside `engine()`. A single K left the soft high notes
  under threshold.
- **Slots and slide**, as the trumpet's:
  - the lips' ratio per note sits at the middle of its slot, counting only periodic notes (the
    oboe's criterion);
  - the main slide is the one played-pitch value, pulled 22 mm.
- **The caches:** the bore is cached on its own code, constants and the measured curve
  (`_bore_key`). Everything after it is cached on this module's syntax tree without docstrings
  (`_code_key`), so fixing the prose costs no refit.

### What it showed

- **Pitch: F2-D4 plays about in tune** (all 22 notes speak, 17 / 20 c rms soft / loud). The
  horn's own resonances there sit ~30 c flat, as the measured BE994's do, and the lips lift
  them.
- **The bottom octave plays ~60 c sharp** (Eb1-E2: +64 c soft, +53 c loud on average), although
  the horn is in tune there on average (-1 c). This is the one-mode lip's sharpening (the
  Forum Acusticum 2023 paper in the trumpet's options), far stronger at the tuba's low lip
  frequencies.
- **Eb1 (1+4) and E1 (2+4) barely speak.** Their resonances are 112 and 72 c sharp on the
  impedance: a non-compensating tuba's flaw, as a prediction.
- **The pedal Bb0 doesn't speak at Bb0.** It plays 230-510 c above, near the first resonance.
  A real tuba's pedal is held by its upper resonances.
- **Transitions differ by origin, as on the trumpet, but are slow:**

  | Into Bb2 | Settles in | Unpitched |
  |---|---|---|
  | One valve | 119 ms | 0 ms |
  | Two valves | ~180 ms | ~80 ms |
  | Lip slurs | 257-334 ms | 61-77 ms |
  | Tongued from silence | 596 ms | |

  Five takes of a crossing settle in 91-198 ms. A change of partial or the tongue lets the
  oscillation fall 10-25 dB, and it regrows slowly: the trumpet's problem, worse.
- **Tone against Iowa:** harmonics 12.5 dB rms at mf, 13.3 at ff.
  - **The low notes' fundamental is far too strong:** +9 dB on average at mf, +15 at ff. The
    real tuba's F1-C2 have h1 13-29 dB under the strongest harmonic, with the energy at h4-h6;
    the model's C2 has h1 on top.
  - **The top notes are too pure.**
  - **Lip Q 15 (a preview)** brings the harmonics to 11.3 dB and the ff bands from 9.9 to
    6.4 dB, but leaves h1 where it is.
- **Cost:** 6.2x slower than real time in Python (2572 nodes, 16 ports).

### Options (the user's call)

1. **Listen** (`reports/woodwind/tuba/README.md`): the valve changes against the crossfaded
   samples, and `vs_iowa_mf.wav`.
2. **The lip model.** The passive horn now matches a measured tuba, so the tuba's remaining
   faults are the lips': the sharp bottom octave, the missing pedal, the slow attacks and
   slurs, and the strong fundamental. All four are the one-mode lip's known faults, larger here.
   A two-mode lip (the trumpet's option 3: Cullen, Gilbert & Campbell 2000; Newton et al. 2008)
   is the physics candidate for all four. It is an engine change (a module beside `brass.py`,
   so the trumpet's fits stay), and it needs a sourced second mode.
3. **The compensating valves** (the BE994's real system): a 4th valve that routes the air back
   through extra loops on valves 1-3. They are the cure for Eb1 / E1. The loops' lengths aren't
   published; they would be tuned on the impedance as the others.
4. **A measured bore** would replace the reconstruction: Myers' Michaelstein paper, or
   Campbell, Gilbert & Myers 2021, if the user can get the pages.
5. **The Iowa horn as built:** a CC with rotary valves (its 5th valve too), once a CC
   measurement exists.

## The designed oboe (2026-11-30, the user's call)

The constraint relaxed: not the Strasser, but **an instrument that sounds like an oboe**,
in tune, with no warble and no dead notes; anything may change. The measured oboe (above)
is the design's starting point (`oboe.py`). The design is
`varimu/woodwind/oboe_design.py`, the loop `scripts/oboe_design_study.py` ->
`reports/woodwind/oboe/` (the design's data in `design/`), tests `tests/test_oboe_design.py`. Every value that moved
has the source `design: optimized` (`oboe_design.SOURCE`): a designed instrument, like the
transformer designs and the invented devices, not a measurement.

**Two layers.**
1. **The tube on its input impedance** (`input_impedance`: `double_reed.simulate`'s own
   grid solved in the frequency domain, all 27 fingerings in ~50 ms; checked on a closed-open
   cylinder, whose quarter waves it puts where the boundary layer's dispersion says, and on
   the Strasser's Bb3 at 2.10 x). A bounded least-squares fit moves 50 variables, starting
   from the Strasser:
   - the bore's radius at 10 points along the joints (+-8 %), the bell's flare at 3 (+-25 %);
   - each of the 18 chart holes' place (+-15 mm a keyed hole, +-8 mm a finger's) and radius
     (x 0.67-1.49), the half-hole's perforation; the trill keys (17, 18) left as they are.

   Per fingering it aims the played resonance at the note plus the reed's pull, puts the
   note's 2nd (and in the low register 3rd) harmonic on a resonance below the cutoff region
   (2 / 1.5 kHz: the warble's cause), keeps the second register's octave-down resonance
   under 0.55 x the played one (dead notes, G#5) and the first register's octave-up under
   2 x (the Strasser's own 1.1-1.8 x plays). Limits that keep an oboe: holes no wider than
   0.95 of the bore, neighbouring holes apart, the bore never narrowing toward the bell, a
   smooth bore, a pull toward the Strasser.
2. **The played check:** the double reed (unchanged) on the designed tube, the embouchure
   found per note as before (`oboe.most_secure`), every note at pp / mf / ff. Each note's
   played error moves its target (0.85 x per round), and the tube is refitted.

**The outer sweep** is the reed's lumped volume (the blades' give): 0.0756 cm³ (the second
round's), 0.15 and 0.264 (the first round's, whose tone matched Iowa's bands). A larger
volume darkens the flow pulses; the designed bore can be made harmonic around it.

**The acceptance test** (`oboe_design.ACCEPT`), every note Bb3-C6:
| Criterion | Pass |
|---|---|
| Periodic | off-harmonic energy <= -18 dB at mf, <= -15 dB at pp / ff (calibrated: the Strasser's clean notes read -22 to -28 dB on this measure, its warble +3 / +4) |
| Pitch | within +-10 c at mf, +-25 c at pp / ff |
| Secure | the embouchure cell chosen has >= 3 speaking neighbours (of 8) |
| No register jumps | covered by the two above (a wrong regime is > 150 c off) |
| Transitions | into D5 settle in < 50 ms |
| Tone | bands rms <= 8 dB vs the Iowa oboe at mf |

### Status (2026-11-30, first session)

Rendered then: `v0p0756_held` (its renders since replaced by the main oboe's, below). The Strasser's reed (0.0756 cm³), the tube tuned with each note's
embouchure held:
- **Fixed:** 27 of 27 notes speak at mf and ff (G#5 now does), pitch rms 9.9 c at mf (was
  42), no warble (the low notes' 2nd resonance 0-6 c from 2 f, was 56-87).
- **The tube stayed an oboe** (`tube.png`): the upper joint unchanged, the lower joint
  ~0.5 mm wider, the bell flaring earlier with a smaller mouth, the octave holes 15 mm
  toward the bell and smaller (G#5), holes 6 / 7 / 10 / 12 up to 43 % wider.
- **Not fixed:** the tone, 12.9 dB vs Iowa (was 15.7; still +15 / +18 dB above 4 / 8 kHz);
  the top notes silent at pp; B3 -26 c; transitions slower than the Strasser's (the
  half-hole octave 65 ms, was 29; tongued 115, was 43; the cross 24-90 ms, was 25-36).

What the session learned:
1. **Hold the embouchure while tuning.** The first loop let the player re-pick its most
   secure embouchure every round; that moved a note's pitch tens of cents, more than the
   tube's change, so rounds 2-4 wandered (16 -> 21 -> 18 c rms). Held, six iterations of 27
   notes went 16 -> 9 c (`run_converge`).
2. **The reed's volume can't darken this reed.** 0.264 cm³ (the first round's, which matched
   Iowa's bands) sits at the reed's tip now, in front of the measured channel: a cavity and
   a narrow neck, its own low resonator. 8-19 of 27 notes speak, 60-130 c flat. The first
   round had it at the staple with no channel.
3. **The tone is in the reed's lips.** On the designed tube: damping 6000/s with closure
   smoothing 1.0 gives bands 10.0 dB (top bands +6 / +5); retuned around it (`v0p0756_d6000_s1`)
   8.1 dB, nearly passing, but Bb3 goes silent and pitch is 21 c rms. Damping 9000 alone made
   it brighter; small volume steps (0.10, 0.12) barely help and detune.
4. **Tuning with the lips** (`lipped`: the most in-tune cell among secure ones) gains little
   on the converged tube (8.7 vs 9.9 c) and loses two ff notes; on an unconverged tube it
   helps more (16 -> 7 c).
5. The periodicity bar was miscalibrated at first (-30 dB): on this measure the Strasser's
   clean notes read -22 to -28; the bar is -18 / -15.

Options (the user's call):
- the dark reed with the low register made secure (re-slot every few iterations, or let
  the embouchure's damping vary per note as the lips' position already does);
- the transitions: why the in-tune tube settles slower (a hypothesis to measure: harmonic
  resonances lock the old regime longer);
- the top notes at pp: an embouchure per dynamic (players tighten and loosen with it).

### Status (2026-11-30, second session: the three options tried)

The user: "keep going with your ideas". All three options were run; the candidates are in
`rounds.json` / `tone.json`.

**What the engine gained** (`double_reed.py`, every old call bit for bit unchanged, checked on
a recorded legato pair): the lips' damping and the closure's smoothing per sample
(`ReedControls.damping_s` / `smooth_s`), and embouchure functions that may take the velocity
(`perform(..., reed_hz, reed_pm, reed_damp, reed_smooth)`, each `(midi)` or `(midi, vel)`). On
the designed tube: `Oboe.pp_slots` (a cell per note at velocities <= `PP_VEL`, 1/6) and
`Oboe.lips` (damping and smoothing per note); `oboe_design_study.py --pp CAND`, `--lips CAND`,
`--converge --name N --start-from CAND:ROUND`, `--render-dir`. The converge loop now keeps
its best iteration (rms + 5 c a silent note; the last one could be worse: 11.0 -> 17.8 c).

**1. The slow transitions: diagnosed.** The fingers aren't the cause (ideal fingers were as
slow), nor the embouchure: the Strasser's D5 cell on the designed tube stays slow (58 ms), the
designed cell on the Strasser stays fast (22 ms). The pitch track shows the reed holding the
**octave below** for ~50 ms after the key goes down, tongued too (`transitions_to_D5_pitch.png`
of the first render). Tuning the low notes' harmonics onto resonances also made the second
register's fingerings hold up the first register's regime: on D5's fingering |Z(3 f / 2)| / |Z(f)|
went 0.34 -> 0.57 (C#5 0.38 -> 0.61, G#5 0.40 -> 0.91), and the leftover low peak moved from
400 c above f / 2 to 268 c, just outside the fit's 250 c wrong-regime window, which never saw
it. A new opt-in residual (`design(..., sub=True)`: |Z| at f / 2 and 3 f / 2 under the
Strasser's 0.12 / 0.35, `Passive.sub_half` / `sub_3half`) confirms it: `v0p0756_sub_held`
arrives at D5 from D4 in 34 ms (was 65), with ideal fingers 19 (55), tongued 61 (115), from A4
27 (58), the Strasser's speed. But the fit paid elsewhere (C5 -> D5 21 -> 41 ms, C#4 -> C#5
33 -> 53, C#4 / D4 / D#5 silent at ff; 26 failures against 19), and the converge wandered
(17.9 -> 9.4 c over six iterations, three notes losing their cells). Not adopted; the fit
itself is the limit (below).

**2. The top notes at pp: fixed.** Every pp failure has a cell that speaks at pp (mostly at
the 9 kPa beating pressure: the lips pressing harder). `v0p0756_held_pp`, the first tube with
pp cells for B3, F#5, G5, G#5, A5, A#5 and C6: **27 of 27 speak at pp, mf and ff**, pp passes
entirely; 13 failures left (was 19): mf B3 -26 c, F4 / G4 / A#4 +12-19 c, G5 -15, G#5 +14, A#5
-13, A5 / B5 / C6 -12 to -18 dB off-harmonic; ff G5 -28 c, B5 -13 dB; A#3's cell 2 neighbours.
The most playable candidate; rendered then (mf is the first
render's tube and cells, so the mf takes sound as before).

**3. The dark reed with the low register secure: the tone nearly passes, ff breaks.** Per note,
the darkest lips (`LIP_OPTIONS`: 6000/s with smoothing 0.5 or 1.0) that keep a secure,
periodic cell within 40 c, by the note's bands against Iowa: 21 of 27 notes take darker lips,
the low notes Bb3-C#4 keep the reed's own (the register the dark reed broke). Retuned
(`v0p0756_lips2_held`, then pp cells): **bands 9.2 dB vs Iowa mf** (12.9; the top bands +10 /
+10 dB, were +15 / +18), **4.3 dB vs ff**, the best tone of any oboe here; mf 12.9 c rms. But at
ff 11 notes go silent: the damped lips close the reed under ff's pressure. Opening the lips at
ff (the reed's own) brings ff from 11 to 19 of 27 passing; choosing per note whichever lips play
would pass ~24. Rendered then; this is the candidate the user chose (below).

**What the session also found:**
- **The tube fit is stuck on the converged tube**: cost ~1850, many of the 50 variables at
  their bounds, steps of 1e-6 with no gain, even with a new residual. Its residuals come from
  picked peaks (non-smooth). This and the played regimes are handed to a stronger model:
  `docs/fable/HANDOFF_WOODWINDS_STRINGS.md`, F1.
- Pool workers re-import modules from disk: an edit to `oboe_design.py` during a run crashed it.

**Mozart, K. 314, bars 39-47** (the user's ask, same day): `scripts/oboe_mozart_k314.py` ->
`reports/woodwind/mozart_k314/` (README the guide), `tests/test_oboe_mozart.py`. The notes and
articulation from IMSLP #33631 (Notenschreiber's typeset solo part, CC BY-SA 3.0; the PDF in
the ignored `cache/woodwind/sources/`); slurs as legato keys, staccato and unmarked notes
tongued on the beat, the grace note and the trill by the fingers; tempo, dynamics and the
trill's upper start and turn are period practice, not printed. Both candidates, a deadpan
version and ideal fingers: the playable takes put all 63 measured notes in tune (12 c rms);
the dark take 1 cracks twice; with ideal fingers bar 42's octave slur into C6 doesn't land.

**The dark reed chosen, and vibrato** (the user, same day: "go with the dark one"; "a bit of
vibrato for notes that last longer"). `varimu/woodwind/vibrato.py` (`tests/test_vibrato.py`)
pulses the breath and the lips' place on the reed together on the controls (no engine
change), on notes >= 0.4 s, easing in after the attack, to Remley 1996 (UNT PhD, the preferred
oboists: 5.4 Hz, ~15 % irregular, 27-38 c and 2.0-3.2 dB peak to trough, 61-86 % of a note).
Found: on this reed breath alone moves the pitch only 2-6 c for +-10 % (mostly level; the
lips' place moves pitch with little level), so the vibrato is breath +-12 % with lips +-14 %
in phase; held notes come out G4 26.6 c / 3.2 dB, C5 38.3 / 2.6, C6 39.2 / 3.0. The weak
pressure-to-pitch response may itself be a reed-model gap (a question for F3 in
`docs/fable/HANDOFF_WOODWINDS_STRINGS.md`). Rendered: `mozart_k314/k314_b39-47*.wav`, `long_notes_vibrato.wav`.

**The third octave** (the user, same day: "let me hear the high notes"):
`scripts/oboe_high_notes.py --search` -> `reports/woodwind/oboe/design/high_notes.json` puts
the WFG's third-octave
fingerings (ob_bas_3: C#6-F6) on the dark tube unchanged (`HighOboe`: a chart entry added
through `Keys.fingering`, no edit to `oboe.py`) and searches each one's embouchure: every
fingering speaks cleanly, C#6 +15, D6 +3 / -8, D#6 -19 (the low-B fingering; the Eb one plays
-117 c), E6 -5 / -1, F6 -18 c, 7-14 of 40 cells clean each (more with the dark lips). Then in
the music (`oboe_mozart_k314.py`, passages "32-47" and "82-90"; triplets, appoggiaturas, a trill
into a written turn, fp, a messa di voce on the held C6): the D6s -8 to 0 c, the held C6 +2 to
+9 c; 1-3 short notes crack per take (D5, F5, C#5, and bar 83's F#5 slurred down from D6,
which locks a high regime in every cell but two). D5 on the reed's own lips fixed bar 41's
staccato D5 (adopted, `OWN_LIPS`). Open: the fast second-register notes (the tube's
octave-below regime, overblowing when short and tongued), the octave keys' inferred venting
(bar 83).

Options (the user's call):
- lips per note **and** dynamic (the dark lips at pp / mf, open at ff): the dark candidate's ff;
- the sub-octave residual with a smooth fit (after F1), for the transitions without the cost;
- listen: `reports/woodwind/oboe/` and `reports/woodwind/mozart_k314/`.

### The main oboe (2026-11-30, the user: "make this oboe the main oboe instrument")

The dark candidate `v0p0756_lips2_held_pp` with its third octave (`oboe_design.THIRD_OCTAVE`,
one fingering per note) and D5 on the reed's own lips is frozen in
`config/woodwind/oboe.json` (`oboe_design_study.py --freeze`) and loaded by
`oboe_design.main_oboe()` (bit for bit the instrument the Mozart passages were first rendered
with). Range Bb3-F6. The old instrument code was removed: `oboe.py`'s playing / tuning
functions (`simulate`, `perform`, `blow`, `find_slots`, `tune`, `instrument`, `survey`, ...),
`scripts/oboe_study.py`, `scripts/oboe_tone.py` and the old test of the Strasser's notes;
`oboe.py` keeps the measured foundation (the Strasser's tube the design starts from, the
keywork, the breath, the embouchure grid, the measures). The old renders were deleted
(`reports/woodwind/oboe/`'s Strasser takes, `oboe_designed/`, `oboe_designed_dark/`,
`oboe_high_notes/`, the earlier `mozart_k314/` takes); the design history is kept in
`reports/woodwind/oboe/design/` (rounds.json, tone.json, high_notes.json). Renders now:
`reports/woodwind/oboe/` (`oboe_design_study.py --render`, `oboe_high_notes.py`) and
`reports/woodwind/mozart_k314/` (`oboe_mozart_k314.py`).

### The ff embouchure (2026-11-30, the main oboe's ff)

At ff the dark lips (6000/s) close the reed under ff's breath: 10 of 27 notes were silent or in
a wrong regime, 6 more out of tune or not periodic (11 of 27 passed). A player opens the lips as
they push into ff, so the embouchure now has an ff setting per note:
- **The model** (`oboe_design.py`): `Oboe.ff_slots` (MIDI, reed Hz, beating Pa) and
  `Oboe.ff_lips` (MIDI, damping, smoothing), what a note plays at vel 1. Above mf they blend in
  by `ff_share(vel) = ((vel - 2/3) / (1/3))^2` (the cell in log Hz, the rest linearly): 0 at and
  below mf, so **pp and mf are bit for bit as before** (`test_the_main_oboe_up_to_mf_ignores_its_ff_embouchure`,
  and a pp / mp / mf performance recorded before the change came out identical); 0.06 / 0.16
  of the way at 0.75 / 0.8, the Mozart passages' loudest, 0.44 at 0.9. The square and the
  shares are a design choice, not data. Notes without an ff entry play their mf embouchure at
  every velocity. ff lips key the played notes' caches, ff cells the survey's.
- **The search** (`oboe_design_study.py --ff` -> `design/ff.json`; the grids cached in
  `cache/woodwind/oboe_ff_grid_<key>.json`): every note failing at ff (the third octave too: 17)
  over the lips (its mf lips; 4500/s with smoothing 0.5 or 1.0; 3000/s with 0.5 or 1.0; the
  reed's own 3000/s, 0.1) x the 40-cell embouchure grid at vel 1. Per lips, the 3 passing cells
  (+-25 c, <= -15 dB off-harmonic) with >= 3 speaking neighbours nearest the mf cell; each
  pick's tone against Iowa's ff (bands rms) + 0.5 dB a grid step from the mf cell; the 4 best
  played along the blend (0.75 / 0.8 / 0.9), and the note takes the best that breaks it at
  none of those where it played before. `--freeze` writes the result into
  `config/woodwind/oboe.json`'s `ff` block (the rest of the file byte for byte unchanged).
- **Three rounds:** (1) 4500 / 0.5 and the reed's own lips, the nearest cell: 26 of 27, but the
  ff tone 5.0 dB (F4, E5 and A5 brighter: +7-12 dB in the top bands); (2) the darker options
  and 3 cells per lips: 26 of 27, 3.3 dB, but the blend broke C#6 at 0.75 and E5 at 0.9 (they
  crossed cells that don't speak); (3) with the path rule: the adopted one.

**Result:** at ff **26 of 27 speak periodically within +-25 c** (was 11), 12.9 c rms, and all
five third-octave notes (C#6 was +31 c). Tone vs Iowa's ff **3.86 dB** (bands' mean difference
0.0 / +1.1 / +1.3 / +2.7 dB); the 4.27 dB before counted five notes that weren't playing the
note (their noise scored 1.6-6.7 dB each). Thirteen notes take an ff cell, ten ff lips: 4500/s
on D4, F4, F#4, A4, C5, C#5, A#5; 3000/s on G5, A5, C#6 (C#4's mf lips are already the reed's
own); D#4, G#4, B4, D#5 and E5 keep the dark lips on a new cell (mostly firmer, 16 kPa). In
between, every note that fails now failed before: 26 / 26 / 28 of 32 pass at 0.75 / 0.8 / 0.9
(before 26 / 25 / 21); the failures left are C#4 and G4 flat (-26 to -35 c), D4 silent at
0.75-0.9, G#4 silent or not periodic at 0.75-0.8, F#4 and B5 silent at 0.9, B5 not periodic at
0.75 (-10 dB). Not fixed: **A#3 at ff** (two isolated cells
speak, with the reed's own lips, none secure). Tests: `tests/test_oboe_design.py` (the blend,
pp / mf unchanged, four formerly silent notes at ff).

## Dynamics within a note (2026-12-01, the user's ask: the violin could, the reeds couldn't)

**Built:** `varimu/woodwind/dynamics.py`, the violin's scheme (`varimu/violin/player.py`'s
`dynamic`) for the reeds. A note's dynamic is its velocity over time while it sounds
(`Shaped`); `apply` makes the controls follow it relative to the velocity the note started
with: the breath by breath(midi, v(t)) / breath(midi, v0), the oboe's embouchure (its pp / mf /
ff cells and lips: `oboe_design.Oboe.*_at`) the lips' place by its ratio, the beating pressure,
damping and smoothing by their difference. Flat dynamics leave the controls untouched (bit for
bit); after a note's end the change hands back over the instrument's legato ramps, so a slur
out of a swell is continuous. The score's side (`curve`, `arc_knots`): the phrase arc followed
through each note (a step at a barline moves over the 60 ms before it), hairpin marks in the
scripts' scores (`<NN` crescendo to NN / 100, `>NN` diminuendo, `<>NN` messa di voce peaking
at it) and an fp (forte for 40 ms, then the piano over 120 ms). The oboe's pp cells now blend
into the mf ones between PP_VEL and mp (`oboe_design.pp_share`; until now a switch at 1/6; no
fit plays in between, so PLAYER_VERSION and the caches stand). Tests
`tests/test_woodwind_dynamics.py`. The Mozart scripts use it (their old breath-only `swell()`
gone): K. 314 and K. 622 re-rendered with hairpins on the long notes, plus `_flat` takes (no
dynamics within notes) and, on the oboe, `_breath` takes (the lips held).

**The swell study** (`scripts/woodwind_swell_study.py` -> `reports/woodwind/swells/`): every
note held 4 s pp -> ff -> pp. The oboe speaks throughout on 28 of 32 notes with the lips
following, 25 of 32 with the breath alone (G#4, A4, C5 turn aperiodic near ff without the ff
lips; the lips also halve G5's and E5's sharp drift). Two ff cells, found for notes attacked at
ff, break a sounding note (D4 aperiodic, C#4 an octave up): they hold their lips
(`dynamics.OBOE_HOLD_LIPS`). The clarinet speaks throughout on 32 of 33 (A4 silent below ~0.4).
The Mozart takes: the same notes in tune and the same cracks with and without dynamics
(K. 622 508 of 508).

**What it showed: the level hardly follows the dynamics.** pp -> ff moves the radiated level a
median 2.5 dB on the oboe and 5.0 dB on the clarinet; the Iowa MIS pp and ff files differ by 13
dB (oboe) and 14 dB (clarinet), median over their notes. So a crescendo is heard as tone (the
clarinet's A5 brighter by ~90 Hz of centroid) more than as loudness. Probes (one note held 1.2
s at a fixed setting, nothing changed in the instruments):
- *The reed's opening* (the oboe's beating pressure x0.7 / x1.3, the clarinet's H0 x0.8 / x1.25
  with its stiffness kept): at most ~1 dB louder at ff, notes break (oboe G5 jumps), and on the
  clarinet a wider reed at the same mouth pressure is quieter. Not the lever in these models.
- *The clarinet's breath below its fitted range* (`air.BREATH_GAMMA` 0.47-0.60 of p_M): 0.43 ->
  0.60 spans 12.7 / 10.2 / 8.9 / 9.9 dB on E3 / C4 / G4 / D5 (0.40 still speaks on E3-G4, at -19
  / -15 / -13 dB re 0.60; D5 silent there), sharper at pp (G4 +26 c at 0.43; real clarinets go
  sharp at pp too). The range is in the model; the velocity law doesn't reach it.
- *The oboe's breath below Ob1's pp* (Fuks & Sundberg's measured pressures): x0.9 loses 0.4-1.5
  dB on D4, G4, C5, then silence at x0.8 (C6 the exception: 14 dB between x0.6 and x1.0). The
  model's oboe starts its oscillation at nearly full size (no quiet regime above threshold),
  where a real oboist plays pp quietly with the same pressure: the double reed's onset, not the
  breath.

**Options (the user's call; each moves every render of the instrument; taken up the same day
in "Loudness" below: 1 built per note, 2 researched and partly built):**
1. *Clarinet: widen the breath law down to ~0.43 at velocity 0* (0.60 kept at 1): ~10-13 dB pp
   to ff from the model as it is. Costs: the tone fit at pp ("Tone") redone, K. 622's p quieter
   and sharper (re-render, re-check), a per-note floor (D5 silent at 0.40).
2. *Oboe: find why the reed starts at full size*: the onset's type (direct or inverse
   bifurcation) against the reed's damping, the staple's pressure recovery and the lips' cover
   (smoothing), on a few notes; then, if a parameter gives a soft onset, a pp embouchure search
   for quiet secure cells (as the ff search). Research first, a day or more.
3. *Leave the level laws* and keep the dynamics as tone: they work and add no cracks; the swells
   are subtle.

## Loudness (2026-12-01, the user's ask: get close to the real instruments' dynamic range)

**The target** (`scripts/woodwind_loudness_study.py iowa` -> `reports/woodwind/loudness/iowa.json`):
the Iowa MIS files keep one gain for pp / mf / ff (their peaks differ), and per note the rms
level differs by a median **mf - pp 10.9 dB, ff - mf 2.1 dB** (clarinet) and **10.8 / 2.5 dB**
(oboe): most of the range is below mf; above it a beating reed's level saturates and ff is
heard as tone. Real pp notes start without a bump (the onset's 10 ms peak -0.4 dB re the
sustain, median) and rise more slowly than mf (60-70 ms from -20 to -3 dB, against 20-48).
The literature (a review, with numbers):
- Fuks & Sundberg 1999 (Acustica, blowing pressures): the clarinet's pressure grows from pp to
  ff (2.3-3.2 to 3.6-6.4 kPa); the oboe's pp and mp pressures are nearly equal (the lips make
  its pp).
- Pamies-Vila, Hofmann & Chatziioannou 2018 (Frontiers in Psychology 9:617) and their 2019
  ISMA paper: clarinettists play piano at ~1.1-1.35x the threshold pressure, forte at ~1.5-2x.
- Almeida et al. 2013 (JASA 134:2247): a lighter lip gives more level than more breath does.
- Weinzierl et al. 2018 (JASA 144:1347): the oboe's range is the smallest of the woodwinds
  (15 dB between Beethoven-weighted pp and ff averages; the clarinet's is 33).
- Dalmont et al. (Forum Acusticum 2023): a conical bore's low register starts at an inverse
  bifurcation and can't play softly.

**What the models do** (the study's `ramp`: a note held while the breath rises slowly and
falls, the bifurcation diagram; `steady`: tongued notes at a fixed breath):
- *The clarinet* starts and stops smoothly. On the way down its level falls ~30 dB to an
  extinction at gamma 0.355-0.375: a direct bifurcation, as theory has it for a clarinet. On a
  rising ramp the onset waits to ~0.53, the dynamic bifurcation's delay (Bergeot et al. 2013).
  Tongued from silence, most notes speak from gamma 0.39-0.41 and the clarion from 0.41-0.45.
  From there to 0.50 (mf) is ~12 dB, and to 0.60 another ~3. The fitted law (0.47-0.60)
  played only the top. The lip (H0, its stiffness kept) moves the level ~1.5 dB per 15 %, but
  its pitch the wrong way: a lighter lip flattens here, where players sharpen with it. Not
  used.
- *The oboe* starts at an inverse bifurcation on every note tried. The oscillation jumps to
  full size at ~0.9-1.15x the mf breath and, once sounding, holds down to 0.5-0.8x on a lower
  branch 18-28 dB deep. That branch is flat until near its end, then falls steeply, and a
  tongued note at the pp breath lands only near its top. Tried:
  - a breath kick at the attack (k0 x mf held behind the tongue, falling to the pp breath in
    20-100 ms): it starts notes at 0.6-0.7x, but with a 2-10 dB bump the recordings don't
    have, or the low notes don't start;
  - pinching (the beating pressure down at a fixed breath): a few dB, then the low notes break;
  - a stiffer reed (the lips' support: S0 down, p_M kept): every note silent but C6 (zeta too
    small);
  - the reed's damping, resonance, closure smoothing, the staple's recovery, the reed volume:
    the hysteresis stays (`ramp --set ...`).

  What works: heavy lip damping (12000-20000 1/s, the lips covering the reed), the closure
  smoothed (1.0) and the breath at ~0.7-0.9x Ob1's pp. That gives 3-17 dB under mf,
  depending on the note.

**Built:**
- `varimu/woodwind/loudness.py`, **the clarinet**:
  - Below mf (velocity 0.25, its tone fit's), each note's breath is the gamma whose steady level
    is the velocity's target re that note's mf. The target is linear in dB down to -10.9 at
    velocity 0. It is read from each note's measured curve (`config/woodwind/clarinet_loudness.json`,
    from `woodwind_loudness_study.py table`: 33 notes x gamma 0.36-0.54), and never goes below
    the lowest gamma at which the note speaks tongued.
  - From mf up the old law holds bit for bit, so the tuning and the tone fit stand.
  - `clarinet.perform(..., law="level")` is the default ("linear" is the old law). It reshapes
    `air.perform`'s breath by new / old per sample (`loudness.reshape_breath`). `air.py` is
    untouched, so the trumpet's and the tuba's caches stand.
  - The velocities keep their meaning (mf ~0.25, ff ~0.85); p ~0.12 is now ~6 dB under mf.
    A4, silent below gamma 0.53, keeps the old law.
- **The oboe**, a soft embouchure:
  - `oboe_design.Oboe.pp_lips` (damping, smoothing) and `pp_breath` (x Ob1's breath) sit beside
    its pp cells and blend into mf's by `pp_share`, as the pp cells do (pp up to 1/6, mp from
    1/3). `Oboe.breath_at` is the breath law, `perform`'s default.
  - They come from a search (`steady --vel 0 --set rel=1 damp=6000,12000,20000 smooth=1.0
    pm=0.8,1.0 --k 0.7 0.8 0.9 1.0`, 32 notes), picked per note by `oboe-soft`: the setting
    nearest -10.8 dB re mf from above that speaks within 20 c, if it is 1 dB under the stock
    pp.
  - They are frozen as `config/woodwind/oboe.json`'s `soft` block. A#3, B3, C4 and C#4 have none:
    nothing quieter speaks. From mp up nothing changed (`tests/test_woodwind_loudness.py`). The
    low register's entries (D4-G4) were searched again the same day on its new cells ("The low
    register's warble" below; `woodwind_loudness_study.py`'s `OBOE_SOFT_SKIP` keeps them).

**Result** (every note tongued, two seeds, `ideal`):
- The clarinet: mf - pp median 10.8 dB, ff - mf 2.8 (Iowa 10.9 / 2.1).
  - 32 of 33 notes speak at pp, p, mf and ff (A4 as before).
  - The clarion spans 8-12 dB (Iowa's top notes 7.5-12).
  - pp is sharper than mf by ~10-15 c on most notes (real clarinets sharpen at pp too).
  - Its pp tone vs the Iowa pp: harmonics 13.8 dB rms, bands 9.6 (the old law's softest,
    gamma 0.47: 18.6 / 12.3).
- The oboe: mf - pp median 6.4 dB (was ~2), ff - mf 1.5, so **~8 dB pp -> ff against the real
  13**.
  - The upper register spans 8-11 dB, the middle 4-8, the four lowest notes nothing.
  - Every note with a soft embouchure speaks at pp with both seeds. Over pp / p / mp / mf / ff
    there are fewer failed runs than before (21 vs 34); the rest are at mp-ff, unchanged.
  - The soft pp is darker than the Iowa pp above 8 kHz (-12 dB in that band; bands rms 11.7 dB,
    the stock pp's 9.0); the harmonics score is the same (15.3).

Re-rendered (2026-12-01): K. 622, 508 of 508 in tune (the `_flat` takes 148 of 149: bar 61's B4
silent); the swells (`reports/woodwind/swells/`): the clarinet's level span 13.2 dB (was 5.0), 23 of 33
throughout (the clarion's notes start a swell from pp late, 0.15-0.35 s, then speak), the oboe's 8.0 dB
(was 2.5), 26 of 32 (A#5, E6, F6 near p, D#6 at 0.51 new). K. 314 isn't re-rendered: its dynamics
stay at mp and above, where nothing changed.

**Open (the user's):**
1. *The oboe's last ~5 dB.* The model's double reed has no quiet regime above its threshold;
   a real one does (Ob1 plays pp at mp's pressure). Candidates, none tried:
   - the reed's flow law (Almeida et al.'s quasistatic curve peaks at p_M / 4-5; a lip on the
     blades changes the curve's shape, not just its scale);
   - a two-mode reed;
   - a reed whose stiffness grows as it closes (the blades' contact along their length);
   - the bore's first two resonances (Z1 / Z2, inharmonicity: what makes a conical bore's onset
     inverse).

   Research and a refit: days.
2. *The clarinet's pp pitch* (+10-15 c re mf, G4 +29 c at pp): a pitch-correcting lip per
   dynamic, if it is heard as a problem.
3. *The oboe's pp brightness* above 8 kHz.

## The low register's warble (2026-12-01, the user's ask after hearing the swells)

**What warbled:** heard as a flutter in the low end of the swells; measured (`woodwind_swell_study.py`
and scratch searches; numbers per note and seed below):
- *C#4 in a swell* (47 % of the windows clean): its cells sat on islands; its lips moved from the pp
  / ff cell (1951 Hz) to the mf one (1651 Hz) and back through ground where it doesn't speak cleanly.
- *D4 in a swell* (25 %): my soft embouchure, 3 dB, held through the swell (`OBOE_HOLD_LIPS`).
- *The low register's tongued attacks*: D4-G4 burbled for 200-850 ms after the tongue (pitch
  jumping +30 to +300 c, aperiodic) before they settled, against ~20-60 ms in the Iowa recordings
  (the -20 to -3 dB rise); F#4 at mf and G4 / D#4 at ff never settled (8 / 3 of 12 attacks); C5 and
  up settle in 50-200 ms. Not the attack's own constants: a sweep of the overshoot behind the
  tongue (0 / 490 / 1000 Pa), its fall (0.05 / 0.25 s) and the tongue's release (4 / 15 ms) on
  B3-G4 moves the median 150-450 ms, and without the overshoot 10 of 28 attacks never settle.
- Not the tube: C#4's resonances are like its neighbours' (`oboe_design.passive_table`).

**The fix: one embouchure per note for every dynamic**, searched on tongued attacks at pp, mp, mf and
ff (the lips' place 1000-4500 Hz, beating pressure 9-22 kPa, damping 3000-12000 1/s, closure
smoothing 0.1-1.0; passing = the acceptance test's pitch and periodicity at each dynamic; ranked by
the attack's settling, the first 50 ms window from which every window is within 20 c and periodic),
then checked on three seeds and in a swell:

| Note | Cell (Hz, kPa) | Lips (1/s, x S0) | Settle median / worst (ms), was | In tune (c) |
|---|---|---|---|---|
| C#4 | 2100, 16 | 3000, 0.3 | swell 100 % clean, was 47 % | -8 .. -4 |
| D4 | 1651, 13 | 3000, 0.3 | 150 / 250, was 250 / 700 | -5 .. +2 |
| D#4 | 2306, 13 | 6000, 0.5 | 175 / 200, was 225 / 300 | -2 .. +4 |
| E4 | 3221, 13 | 6000, 0.5 | 50 / 50, was 200 / 600 | +7 .. +9 |
| F4 | 3221, 16 | 3000, 0.3 | 150 / 350, was 350 / 500 | -7 .. 0 |
| F#4 | 1951, 16 | 3000, 0.5 | 75 / 150, was 250 / 650 (8 of 12 never) | 0 .. +6 |
| G4 | 1951, 16 | 6000, 0.5 | 75 / 150, was 100 / 700 (3 of 12 never) | -13 .. -1 |

Their pp / ff cells and ff lips are gone (one embouchure), so `dynamics.OBOE_HOLD_LIPS` is empty
now (the mechanism stays). Their soft embouchure was searched again on the new cells, with the
attack's settling required (<= 200 ms on two seeds): pp under mf B3 -, D4 3.7, D#4 5.4, E4 5.3, F4
4.3, F#4 5.7, G4 5.6 dB. Tried and set aside: B3's searched cell (1651 Hz / 16 kPa) failed the
first note of a tongued run at ff and the C4 after it; darker lips on D4 / F4 (4500 1/s) gave back
some tone but F4's ff attack never settled on one seed. A#3 and C4: no embouchure passed every
dynamic; they keep theirs (C4 settles in 100-150 ms).

**Result:**
- *A run through C#4* (B3 C4 C#4 D4 C#4 C4 C#4 E4 C#4, legato and tongued, pp / mf / ff, two
  seeds): 4 failed notes of 108 (this morning 18; the ff legato run fell apart from C#4 on).
- *Every note tongued at five dynamics* (two seeds): 25 of 32 speak at all of them (was 23), 16
  failed runs (was 21); the oboe's median mf - pp 7.9 dB (was 6.4).
- *The swells*: 27 of 32 speak throughout (was 26; C#4 and D4 clean).
- *The cost*: the mf tone is brighter above 4 kHz, bands 10.4 dB rms vs the Iowa mf (this morning
  9.2; ff 5.2, was 3.9): D4's and F4's lighter lips. The darker options cost attacks.

## Phrases that test the attacks (2026-12-02, the user: the oboe's low notes flutter, the clarinet struggles)

The user's rule for listening files from now on: phrases invented to expose the thing under test,
not whatever a repertoire passage happens to contain. The K. 622 / K. 314 checks only tested each
note's median pitch over notes longer than 80 ms, so an attack that struggles still counted "in
tune".

**The reeds in Rust.** `crates/circuitsim/src/woodwind.rs` (`single_reed_run`: `air.simulate`'s
loop with its vocal tract and every hole variant; `double_reed_run`: `double_reed.simulate`'s),
driven by `varimu/woodwind/reed_rust.py`, which builds the grid and constants with the references'
own expressions (reading each module's constants at call time) and radiates as they do.
`air.py` and `double_reed.py` are untouched (their bytes key the fits' caches);
`clarinet.simulate(..., engine=)` and `oboe_design.simulate(..., engine=)` pick it, "rust" the
default (`reed_rust.ENGINE`), "python" the reference. Within 1e-9 of each output's peak
(`tests/test_reed_rust.py`: the clarinet's phrase, its hole variants, the vocal tract, the main
oboe's embouchure arrays, the bare double reed); ~16x (a 4.5 s phrase 0.21-0.24x real time, was
3.4-4.0x; the loop ~1.9 us a sample, the radiation in numpy another ~0.3 s). The clarinet's tuning
re-ran on it with the same mouthpiece to the last digit (19.934669753416564 mm).

**The clarinet's breath margin** (`scripts/clarinet_margin_study.py` ->
`reports/woodwind/clarinet/margin.json`): the loudness law puts pp at 1.00-1.04x each note's tongued
speaking threshold (players: ~1.1-1.35x), but every note tongued from silence speaks at pp / p / mf,
and flooring the breath at 1.1x buys ~4 ms in the clarion for 6 dB of pp. Not the cause. Measured
there: the clarion reaches pitch 22-28 ms after its first sound (the Iowa clarion ~6 ms at mf, ~28 at
pp), the vented first resonance -10 to -13 dB in the first 30 ms (Iowa ~-22).

**The phrases** (`scripts/reed_phrases.py --inst clarinet|oboe` -> `reports/woodwind/phrases/`,
README the listening guide and the numbers; every note's settle time and ms in a wrong regime from
its key). What they found:
- *The clarinet*: slurs down from the clarion to a chalumeau note a fifth or more below (C5 -> F4,
  B4 -> E4, E5 -> G4) **squeak up to the lower note's twelfth and stay**, every take. It is the
  fingers: with every control moving at once they land. The register key is still open a few ms
  after the fingers lift, so the instrument plays the lower fingering's twelfth, and the regime holds
  once the vent shuts (a student's crossing of the break). A practised thumb (scratch experiment: the
  register key opens after the fingers land going up, shuts first going down) cuts them from 23 of 96
  slurs to 7 (5 with the fingers waiting until the vent is fully shut), nothing else moving: open, the
  player layer's rule to build (the user's call). The last 5 hold the twelfth on a fingering with no
  vent open: the model's third regime is stable there (handed on as R3b). Also: B4 after G4
  staccato 64-66 ms (40 ms in the low regime), C4 -> G5 slurred 59-72 ms; everything else settles in
  15-31 ms.
- *The oboe*: A#3, B3 and C4 wobble 65-150 ms after every attack at every dynamic (slurred, 12 ms);
  a repeated tongued A#3 / B3 / C4 / C#4 flips an octave up (~40 c flat) a third of the time; tongued
  C#5-G#5 pass through the octave below 20-118 ms; the slur G4 -> G5 lands ~670 c off at mp-f.

**The audit** (values against sources): the clarinet's reed is provisional typical values and its
damping chosen by ear; its p_M 4 kPa puts the mf mouth pressure at ~2 kPa where experts blow ~3 kPa;
its tongue lets go before the breath is built. **The oboe's holes have no viscous chimney loss**
(the term that fixed the clarinet's too-strong vented resonance). The oboe's soft lips damp at Q < 1.

**Handed to Claude Fable 5.2**: `docs/fable/HANDOFF_REEDS.md` (R1 the oboe's low attacks, R2 its
second register and octave slurs, R3 the clarinet's clarion attack, R3b its twelfth without a vent,
R4 the oboe's soft range),
results to `docs/fable/REEDS_FINDINGS.md`.

## The reeds' fixes (2026-12-03, Fable's answer built: `docs/fable/HANDOFF_REEDS_ADOPT.md`)

Fable's findings (`docs/fable/REEDS_FINDINGS.md`, its "After the user's listening" first) put into
the instruments, first as switches off by default until the user had listened, then **adopted the
same day** (the user: "damped sounds good, let's go with it", "holevisc sounds good, let's go with
it"): `clarinet.REED` is the clarinet's reed and attack, `double_reed.HOLE_VISCOUS` is 1; the
switches for the old (`$VARIMU_CLARINET_REED`, `$VARIMU_OBOE_HOLE_VISCOUS`) and the old renders are
gone (the phrase bench's takes and measures, K. 314 and K. 622 re-rendered on the new defaults:
K. 622 508 of 508 in tune; the old clarinet loudness table replaced by the damped reed's).
`clarinet.use_reed` stays for experiments (any reed; tuning and loudness table kept per reed).

### Step 1: the clarinet's damped reed and the attack's overshoot

Built in `clarinet.py` (the numbers below compare the reed of before, "today", with the one adopted): the reed's place and damping (`REED_F_HZ`, `REED_DAMPING_S`, set for the
clarinet's runs inside `clarinet.simulate` for both engines, try / finally; `air.py` and the
chalumeau untouched) and the attack's breath overshoot on every tongued note
(`attack_overshoot`, `tongued_onsets`: a note from silence, `air.perform`'s rule; `ATTACK_OVER` over
the note's breath from the key until `ATTACK_HOLD_S` after the tongue leaves, back over
`ATTACK_FALL_S`), with the engine's 4 ms tongue release (Fable's 0.5 ms release popped). Switched
for experiments by `clarinet.use_reed((f, g, over, hold, fall))`; the tuning and the loudness table
(`config/woodwind/clarinet_loudness.json` for `clarinet.REED`, `clarinet_loudness_reed<F>_<G>.json`
for another, `loudness.CLARINET_TABLE`) are kept per reed. Tests: `tests/test_reed_rust.py` (the damped reed
alike in both engines, the module's reed restored).

**Tuned together on the bench** (`scripts/clarinet_reed_attack_tune.py`: the whole phrase bench,
456 notes, plus per tongued note the key to the fundamental within 10 dB of its level, `t10`, and
the radiated level above 5 kHz in the 25 ms after the tongue leaves re the note's steady part, the
pop check; on today's tube, mouthpiece 19.935 mm; `reports/woodwind/clarinet/reed_attack/`):

| Reed, overshoot | ok | wrong | late | `break_down_slurred` ok / wrong | tongued clarion late | clarion t10 p / mf | soft entrances t10 p / mf | HF burst | median c |
|---|---|---|---|---|---|---|---|---|---|
| today (2500 Hz, 6000 1/s, q_r 0.38), none | 440 | 11 | 5 | 37 / 11 | 0 | 63 / 42 ms | 123 / 60 ms | -3.7 dB | +7 |
| Fable's (1800, 11300, q_r 1.0), 0.15 | 440 | 1 | 15 | 44 / 0 | 7 | 35 / 35 | 50 / 62 | -2.8 | -12 |
| ... no overshoot | 446 | 1 | 9 | 44 / 0 | 1 | 16 / 56 | 22 / 107 | -2.3 | -10 |
| 1600, 8042 (q_r 0.8), 0.15 | **450** | 1 | 5 | 44 / 1 | **0** | 40 / 33 | 56 / 52 | -4.0 | -12 |
| 2000, 12566 (q_r 1.0), none | 445 | **0** | 11 | 44 / 0 | 2 | 16 / 56 | 171 / 97 | -2.4 | -8 |

(grid1: 1600 / 1800 / 2000 Hz x q_r 0.8 / 1.0 / 1.2 x overshoot 0 / 0.08 / 0.15.) Read: q_r 1.2
brings the squeaks back as wrong notes elsewhere (C6 and the soft entrances: 10-25 wrong); q_r 1.0
leaves B5 / C6 at p 30-40 c flat and late with the overshoot; q_r 0.8 at 1600 Hz keeps the clarion
whole but one B4 -> E4 slur at mf squeaks. The overshoot is what buys the clarion's mf (56 -> 33-35
ms) and the soft entrances; it never popped (the burst above 5 kHz -2 to -4 dB re the steady tone
in every cell). grid2 (1500 / 1600 / 1700 Hz x q_r 0.85 / 0.9 / 0.95 x overshoot 0.15 / 0.20)
found the one cell that meets every bar of the handoff, **1600 Hz, 9550 1/s (q_r 0.95), overshoot
0.20, hold 30 / fall 60 ms: `clarinet.REED`** (q_r 0.95 is inside Gazengel's lipped range;
0.20 of 2 kPa is 4 cm H2O, inside Fuks & Sundberg's 3-7). At 0.15 it also passes (446 ok, 0 wrong).

**The candidate, retuned** (`clarinet.tune` with the reed: the mouthpiece's deficit 19.935 -> 23.836
mm; the damped reed pulled the notes ~16 c flat on today's tube) **with its own loudness table**:

| | today | the damped reed + the overshoot |
|---|---|---|
| the bench: ok / wrong / late, of 456 | 440 / 11 / 5 | **447 / 0 / 9** |
| `break_down_slurred` ok / wrong (48) | 37 / 11 | 43 / 0 |
| `leaps_slurred` (40) | 37-39 | 40 |
| tongued clarion (132) late | 0 | 0 |
| clarion key -> within 10 dB of level, p / mf | 63 / 42 ms | 39 / 32 ms |
| soft entrances, p / mf | 123 / 60 ms | 56 / 56 ms |
| HF burst at the tongue's release (re steady, above 5 kHz) | -3.7 dB | -3.8 dB (no pop) |
| tone vs Iowa mf (velocity 0.25), bands rms / mean diff per band | 7.39 dB / -0.1, +5.5, +6.3, +3.5 | 7.41 dB / 0.0, +0.9, +2.9, +0.1 |
| tone vs Iowa ff (velocity 0.85), bands rms | 8.38 dB | 7.87 dB |
| loudness: mf - pp / ff - mf (Iowa 10.9 / 2.1) | 10.7 / 2.8 dB | **9.4** / 2.8 dB |
| notes speaking at pp, p, mf and ff | 32 of 33 (A4) | 32 of 33 (A4) |
| pitch at mf: median / rms; pp's median | +1.5 / 10.2 c; +10.8 | +2.6 / 11.1 c; +12.7 |
| twelfths (clarion - chalumeau), median | -3 c | -7 c (the same shape, +23 at the bottom to -29 at the top) |

Read: the squeaks across the break are gone with the fingers untouched (no practised thumb needed),
the clarion speaks ~25 ms sooner, and the tone is darker in the bands where the model was too bright
(the rms per note the same). What it costs: ~1.3 dB of the soft range (the clarion's thresholds rose
from gamma 0.41-0.44 to 0.44-0.47, `config/woodwind/clarinet_loudness.json` now), and C6
at p plays 40-48 c flat (late on the bench by 2-9 ms: the bench's remaining "late" notes are C6 at p
and the slurs onto E4 / F4).

The user listened (the bench's phrases) and adopted it; the takes are
`reports/woodwind/phrases/clarinet/<phrase>_<dyn>.wav`. If notes ever sound accented, the overshoot
at 0.15 also passes the bench. Scripts: `scripts/clarinet_reed_attack_tune.py` (the bench per
setting), `scripts/clarinet_loudness_check.py` (the dynamics table above), the tone fit
`scripts/clarinet_tone.py --vel 0.25`, the table `woodwind_loudness_study.py table --inst clarinet`.

### Step 2: the oboe's holes' viscous loss

Built: `double_reed.HOLE_VISCOUS` (1 the wide-tube theory, `air.hole_loss_terms`' law, as on the
clarinet, the default since the user adopted it; 0 the engine before, bit for bit), its branch in
`double_reed.simulate`, the Rust call (`reed_rust.simulate_double` passes `viscous`; the loop had
it), `oboe_design.input_impedance` with the same term, and `oboe_design.Oboe.hole_viscous` (None =
the module's; in the tube's cache key when set). Tests: both engines alike with the loss on, the design's impedance
equal to `fable.reeds.tube_impedance(hole_viscous=1)` to 1e-9. `oboe_mozart_k314.py --dir`.

| | today | with the hole loss |
|---|---|---|
| `mid_tongued_scale` ok of 30, pp / mp / mf / f | 13 / 24 / 25 / 24 | **19** / 23 / 25 / **26** |
| ... ms in wrong regimes, pp / f | 805 / 598 | 668 / 395 |
| the bench, the 688 notes measured in both: ok / wrong | 484 / 35 | 486 / 38 |
| `low_tongued` at mp, ok of 60 | 36 | **31**: F4 at mp lands ~1620 c up on 4 of 6 attacks (all in tune today) |
| survey (27 notes) speaking at pp / mf / ff | 25 / 27 / 26 | 25 / 27 / 26 (pp: A5, A#5 now speak; D#5, F5 now silent) |
| survey pitch rms at mf / mean | 10.8 / +1.6 c | 10.4 / -0.5 c (most notes 1-3 c flat, G#5 / B5 / C6 6-8 c) |
| held notes not periodic (over -15 dB off the harmonics) | pp G5 | pp G#5, B5, C6; mf F#5, B5; ff B5 (B5 -18 -> -11 dB at every dynamic) |

Read: Fable's gain on the second register is real (the mid scale at pp 13 -> 19), the handoff's "no
worse anywhere" is not met: F4 at mp and the upper notes' periodicity (B5 worst) move the wrong
way, the embouchure cells having been searched without the loss. The low notes' other changes (C4 /
C#4 / D4 octaves) go both ways, as between seeds today. The user listened (the bench and K. 314)
and adopted it; `reports/woodwind/phrases/oboe/` and `reports/woodwind/mozart_k314/` are on it.
`scripts/oboe_hole_loss_check.py` -> `reports/woodwind/oboe/hole_loss/survey.json` (the "today"
column is now the engine with `hole_viscous=0`). B5 / F#5 / F4's cells want a re-search on it (or
the reed law below replaces them).

### Step 3: the oboe's low register (research; nothing proposed for adoption)

From Fable's best cell (the reed 2.8 kHz, 12566 1/s, Q 1.4, 11.5 kPa, the reed opening over 2 ms;
three tongued attacks and a note held 1 s, judged periodic under -10 dB and in its register; A#3-D4
x pp / mp / mf / f; `fable_oboe_lowgrid.py --hold 1.0`, `reports/woodwind/fable/r1/s3_*.json`):

| Upper bore u[1], u[2] | overshoot 0 | 250 Pa | 490 Pa (today's) | 700 Pa | 900 Pa |
|---|---|---|---|---|---|
| +0.5 | | | 50 ok / 1 wrong / 2 held fail | 35 / 15 / 5 | 39 / 8 / 3 |
| +0.525 | 17 / 15 / 14 | 42 / 8 / 6 | 53 / 1 / 1 | | |
| **+0.55** | 15 / 13 / 14 | 38 / 10 / 7 | **55 / 0 / 1** | 38 / 15 / 5 | 40 / 10 / 4 |
| +0.575 | 20 / 12 / 13 | 36 / 10 / 8 | 47 / 2 / 2 | | |
| +0.6 (Fable's) | | | 44 / 2 / 3 | 42 / 13 / 5 | 40 / 12 / 6 |
| +0.65 | | | 49 / 4 / 5 | 43 / 11 / 6 | 41 / 9 / 4 |
| +0.7 | | | 52 / 3 / 4 | 44 / 15 / 5 | 45 / 8 / 3 |
| only u[1] / only u[2] +0.55 | | | 46 / 5 / 7; 40 / 10 / 4 | | |

(attacks ok of 60 / wrong / held notes failing of 20; the hole loss on changes nothing here: +0.55
at 490 Pa 55 / 0 / 1 with it too). What it says:
1. **The overshoot has an optimum, and it is today's** (490 Pa, the middle of Fuks & Sundberg's
   3-7 cm H2O): without it 15-20 attacks of 60 and 14 of 20 held notes fail; a larger kick (700-900
   Pa, Fable's lever for A#3) puts 8-15 attacks on wrong regimes.
2. **The window is narrow and not smooth**: +0.525-0.55 on both variables together, then scattered
   (one seed per cell: a landscape this rough wants several before any value is trusted).
3. At +0.55 the one failing held note is **A#3 at mp**, which settles on a non-harmonic regime
   (+654 c, +18 dB off the harmonics); at that breath every mode decays in the linear analysis
   (-201 to -659 dB/s), so the note is a regime kicked into and at mp it is kicked into the wrong one.
4. **The pitch is the cost**: held at +0.55 the low notes play sharp, A#3 +23 c, B3 +11, C4 +30 to
   +45, C#4 / D4 -9 to +12 (the stiff, damped reed pulls less, as Fable said: 20-45 c).

So the redesign Fable outlines (the bell notes' second resonance with the reed on, ~2.013-2.025 x the
first here, as a target of the design fit; the reed law carried up the instrument; the tube retuned
for the reed's smaller pull; every candidate judged on attacks and a held note's periodicity at four
dynamics, several seeds) is the next step if the user wants it: a redesign round, not a tweak.
The user said go: "The reed law" below.

## The reed law (2026-12-03, Fable's plan for the low register, the user's go)

The main oboe plays each note on an embouchure cell of its own (reed resonance, lips' pressure,
damping, closure smoothing, a pp and an ff cell blended by dynamic: four or five free numbers a
note, picked where the note speaks). Fable's plan: one lip-damped reed for every note (its
resonance over the bore's cutoff, Q ~1-1.4, the reed opening over 2 ms after the tongue), the tube
redesigned for it, the bell notes' second resonance ~2.015 x the first with the reed on, every
candidate judged on attacks and a held note's periodicity at four dynamics, several seeds.
`scripts/oboe_reed_law_study.py` (`pm-grid`, `converge`, `dyn`, `survey`) ->
`reports/woodwind/oboe/reed_law/`; built for it: `oboe_design.reed_law`, `Oboe.tongue_open_s`
(`tongue_opening`), the fit's optional `harm2_c` (a note's None leaves its second resonance out),
`oboe_design.main_oboe_from`, `$VARIMU_OBOE` (a candidate config, played by every script).

What it found, in order:
1. **One reed and one lip pressure for every note fails.** On the main tube (2.8 kHz, Q 1.4, 11.5
   kPa) 409 of 768 attacks ok; the low notes on the octave (the tube's ratio 1.98), G5 / G#5 a fifth
   high, C#5-D#5 every attack late, the dynamics 0.5-3 dB (only the breath moves).
2. **The lips' pressure has to follow the note** (`pm-grid`: 6-22 kPa x every note x four
   dynamics): ~11.5 kPa low, ~13 in the middle, 8-10 at the top; and it is the dynamic: the
   lowest pressure that still plays is pp, the highest f (the breath hardly moves on the oboe:
   Fuks & Sundberg 1996), worth 6-9 dB in the upper register and ~2-3 dB on A#3-E4, where only
   10-13 kPa play at all.
3. **The half-hole and octave-key notes' trouble is the tube**: a passive resonance at 1.5 x the
   note at 0.8-0.97 of the note's own peak (the design's octave-below limit is 0.35), which the
   damped reed starts first (C#5-D#5 late; G5 plays that 1.5 x regime: the "fifth high"). The fit's
   `sub` constraint (opt-in since 2026-11-30) brings it to 0.30-0.38, and C#5 / D5 then attack 36 of
   36 (`law1`: the start tube Fable's +0.55, the bell notes' passive second resonance aimed at +25 c,
   which is ~2.015 with the reed on; 6 fits of ~3 min).
4. **One reed for the whole range doesn't hold**: on the new tube a 2.2 kHz reed at Q 1.0 plays
   G5 / G#5 and the second register best, the 2.8 kHz one the low notes and the top. So each note
   picks one of the two (both lip-damped) and its lip pressure: two physical choices a note, in place
   of four to five free cells.
5. **The fit stalled twice on its own kinks**: targets winding up while the tube couldn't move (now
   anchored at the tube's own resonances), and A5's second resonance coming and going near 2 kHz
   (a Jacobian of ~8500 per unit: least squares stopped at its first step; A5-C6's second resonance
   now left out, `H2_OFF`).

Every candidate on the same measure (32 notes incl. the third octave x pp / mp / mf / f x seeds 1-3;
three tongued attacks and a note held 1 s each):

| | attacks ok of 1152 | wrong | held notes clean of 384 | pitch at mf, rms | f - pp |
|---|---|---|---|---|---|
| the main oboe (its own cells) | 890 | 68 | 368 | 11.4 c | 5-16 dB mid / top, ~0 low |
| `law2`: the reed law, the cells per note, no dynamic | 1034 | 62 | 355 | 16.8 c | 0-7 dB |
| **`law3`: `law2` + pp / f by the lips' pressure** | **1072** | **32** | **367** | 16.8 c | 1-12, mostly 3-6 dB |
| `law5`: `law3`'s cells, the tube retuned for them | 1003 | 59 | 363 | 14.2 c | similar |

| **`law6`: `law5`'s tube, the cells and dynamics re-picked on it** | 1052 | 36 | **369** | 16.2 c (the chart 12.3, A#3-G4 7.7; the main oboe 10.7 / 7.2) | 1-12 dB |

(Two of my bugs on the way, fixed and rerun: a grid on a candidate tube kept the candidate's own
reed per note and its pp / f cells, so `law6`'s first two runs were wrong; `law1`-`law3`'s grids
predate both and are clean.) **`law6` is the candidate** (`reports/woodwind/oboe/reed_law/
law6_config.json`): the reed opening over 2 ms, per note one of two lip-damped reeds (2.8 kHz Q 1.4
or 2.2 kHz Q 1.0) and the lips' pressure, pp and f by that pressure. On the phrase bench
(`VARIMU_OBOE=<law6_config.json> scripts/reed_phrases.py --inst oboe --tag reedlaw`) against the main
oboe with the hole loss:

| Phrase, ok of (pp / mp / mf / f) | main | `law6` |
|---|---|---|
| `low_tongued` (60 each) | 36 / 31 / 41 / 42 | **48 / 45 / 51 / 54** |
| `low_held` (14) | 7 / 6 / 5 / 6 | 11 / 8 / 9 / 11 |
| `low_slurred_chromatic` (38) | 36 / 36 / 36 / 36 | **26** / 36 / 36 / 36 (8 wrong at pp) |
| `low_swells` (10) | 5 / 5 / 4 / 4 | 10 / 10 / 8 / 8 |
| `octave_slurs` (20) | 17 / 13 / 13 / 14 | 20 / 18 / 19 / 19 (the G4 -> G5 slur lands) |
| `mid_tongued_scale` (30) | 19 / 23 / 25 / 26 | 28 / 29 / 30 / 30 |
| all 688 notes: ok / wrong | 486 / 38 | **600 / 30** |

Listening (the user's): `reports/woodwind/phrases/oboe/<phrase>_<dyn>_reedlaw.wav` against
`<phrase>_<dyn>.wav`; `reports/woodwind/mozart_k314_reedlaw/` (bars 32-47, 39-47 two takes)
against `reports/woodwind/mozart_k314/`.

**The user's verdict (2026-12-03): "way worse, the notes break and squeak like crazy"**
(`low_held_f_reedlaw` the example). Not adopted. The bench was blind to it: it scores when a note
settles and its last 40 %'s median pitch, so a note that settles fast and then breaks is "ok". An
audit over each note's whole body (regime flips > 150 c after the first 60 ms, the pitch's
wobble; a scratch script, to become the bench's) shows it: `law6`'s D4 flips between the note and
its octave 4-8 times inside a swell (22 flips over `low_swells`, the main oboe 0), C#4 held on the
octave at mf / pp, B3 flipping at mp, C4 / B3 in another regime in the pp chromatic scale, A#3
wobbling 16-28 c everywhere. The Iowa oboe's A#3-E4 at pp / mf / ff on the same audit: 0 flips,
1-3 c of wobble. Part of it is the method: `dyn` put pp at the lowest and f at the highest lip
pressure that still played, i.e. on the edges of each note's stable window, and a swell sweeps
across them. Not done: the third octave's pitch (A5 -31, C6 -39, D#6
-48 c: the fit leaves A5-C6's second resonance out, and the third octave's notes aren't in its
targets), F6 (12 of 36 attacks), A#3's attacks (4 of 36; its held notes 10 of 12), the soft range
of A#3-E4 (nothing under 10-11.5 kPa plays them: ~1-2 dB pp to f, Iowa 12), tone against Iowa
(not measured on `law6`).

## Listening tools: sweeps and the workbench (2026-12-03, the user's ideas)

- **Sweeps** (`scripts/oboe_sweep_listen.py` -> `reports/woodwind/oboe/sweeps/`): the main oboe holds a
  low note 26 s while one value goes up over 12 s and back (lip pressure 7-17 kPa on D4, A#3, C4;
  breath 0.6-1.6 x on D4, A#3; the reed's resonance 1.2-3.6 kHz on D4); `manifest.json` has the value
  and the model's pitch every 50 ms. Played in the **Sweep Ear Test** page
  (https://claude.ai/artifact/TQxHBHdZAXPsrqQ2Atzn2V; the page `sweep_ear_test.html` beside them):
  the user marks spans best / good / bad / squeak / breaks, saved to the page's database
  (collection `marks`: sweep, t0, t1, the value at both ends, rising or falling, a comment), which
  Claude reads (`ArtifactData list`) and sets beside the model's measures. Already read off D4's
  lip sweep: under ~9.5 kPa D4 plays its **twelfth** (+1930 c), not its octave; and its pitch has two
  branches (rising through 10-12 kPa 27-37 c flat, falling 2-17 c sharp).
- **The workbench** (`scripts/woodwind_workbench.py`, then http://127.0.0.1:8770; a standalone local
  tool, not `varimu listen`): one note on the main oboe, every value a slider (the dynamic, the length,
  breath, lip pressure, reed resonance, lip damping, closure smoothing, each with a start and an end
  over the note; attack overshoot and its fall, the reed's opening after the tongue, vibrato, breath
  turbulence, the holes' loss, the reed volume), rendered in ~1.3 s with the whole-note audit's
  numbers and the pitch track; a history to replay; "Keep this one" with a comment ->
  `reports/woodwind/workbench/kept.jsonl` (every render's settings in `renders.jsonl`).

**Do controls change within a note?** In the engine every control is a per-sample array. The player
moves them by rules: the breath builds behind the tongue and overshoots (`ATTACK_OVER_PA`, falling
over 0.25 s), legato changes fade over 30 ms, the embouchure blends between pp / mf / ff cells as a
note's dynamic moves (`dynamics.py`: hairpins, phrase arcs), vibrato modulates breath and lips, and
the breath has turbulence. A plain held note at one dynamic is otherwise constant after its attack.
Real players are not: they shape the pressure through a note (Fuks & Sundberg's pressure patterns)
and correct it by ear and feel, which the next section starts on.

## A player who listens (2026-12-03, research, the user's idea)

`varimu/woodwind/feedback.py` (`LipListener`): every 5 ms the player hears the last 30 ms at the
staple, reads "on the note" (periodic at its period, its pitch), "an upper regime" (periodic at a
half, third or quarter of it: octave, twelfth) or "lost", and acts on what it heard 60 ms ago by
moving only its lip pressure (a PI hold of the pitch on the note: more pressure plays flatter here,
about -2 c per kPa on D4, -7 on A#3; relax toward more pressure off it; within 0.75-1.4 x the note's
own, at most 1.5 x per s). It runs in the Python reference through `double_reed.simulate(...,
player=)` (none: bit for bit as before; the Rust loop can't be steered). `scripts/oboe_feedback_study.py`
-> `reports/woodwind/oboe/feedback/` (WAVs open loop and listening; `results.json`).

First pass: on the main oboe's D4 under the lip sweep, the frames off the note **38 % open loop -> 23 %
listening** (the player relaxes its lips and keeps D4 where it had gone to its twelfth), at the cost
of more breaks; `law6`'s D4 swell barely moves (6 -> 4 breaks) and its held D4 / C#4 didn't break alone
(they broke inside phrases: the cases have to come from where it broke). What it says so far:
1. The player's ear has to be checked against labelled audio (its first version heard the twelfth as
   the note; on the swell it still disagrees with the audit): the Sweep Ear Test's marks are that label.
2. **Lips bend this model's pitch very little** (-2 c per kPa on D4 against the several tens of cents
   oboists bend with the lips): the lips as "the opening shrunk at the same stiffness" miss what lips
   do (mass, damping, the reed's working length), the same gap as the pressure recovery (REEDS_FINDINGS
   R4). A player can only correct with levers the model gives them.
Next, the user's calls: the user's marks on the sweeps; a player whose ear is validated on them; the
lip model; whether a listening player belongs in renders (Rust) once it helps.

### The second pass (2026-12-03, docs/LISTENING_PLAYER_HANDOFF.md's order)

**1. The ear first: the whole-note audit is a bench function.** `varimu/woodwind/audit.py`
(`track`, `audit_note`, `audit`, `faults`, `summary`; `tests/test_woodwind_audit.py`, 8 tests on tones
whose answer is known), on the **radiated sound at any rate**, so a recording and a render are judged
alike. Per 64 ms frame it reads the note's harmonic series in the spectrum, independent of the
player's ear (a time-domain autocorrelation), so it can check it:
- the regime by which part of the series is *absent* (the octave has no odd harmonics, the twelfth
  none outside multiples of 3): D4, whose 4th harmonic leads its fundamental by 12-25 dB, is the
  note, which a first-dip pitch tracker (YIN) mistakes for an upper regime. **The earlier scratch
  audit ran YIN on the staple: its "22 flips over `low_swells`" for `law6` were mostly the tracker's.**
- a note's body: after 60 ms, every frame's window inside the note (one reaching past the end hears
  the next note), within 25 dB of its loudest, gaps inside it counted; a break is a run off the note
  of 50 ms or more (Iowa's breathy pp has 20-60 ms noisy moments; the model's breaks last 60-640 ms);
- per note: off share, breaks with their regime, wobble / jitter / range of the pitch, the level's
  pulsing, how near it comes to its octave / twelfth while still on it (the odd / non-multiple-of-3
  harmonics' share, 5th percentile), and `aperiodic_db` (the body's energy off the harmonics on a
  fine spectrum: the quasi-periodic warble a frame can't resolve; Fable's R1 variant C4 read +7 to +8).
- `faults(row)`: outside what the real low notes do (break; near octave under -18 dB; near twelfth
  under -8; range over 30 c; aperiodic over -12).

Checked by `scripts/oboe_audit_check.py` -> `reports/woodwind/oboe/audit/check.json`:

| | notes | with a fault | breaks | wobble (median) | aperiodic, worst low note |
|---|---|---|---|---|---|
| Iowa pp / mf / ff (every note) | 77 | 6 (mostly pp) | 1 | 2-6 c | -22.9 dB |
| URMP's four oboe takes | 604 | 11 | 1 | 1.7-2.6 c | -13.7 (a room) |
| main oboe, the phrase renders | 284 | 59 | 16 | | -14.1 |
| `law6`, the phrase renders | 284 | 35 | 9 | | -3.9 (B3 held mp) |

Found on the way: **Iowa's pp C4-B4 file has no C#4 above the gate**, so `reference.notes`' chromatic
order names D4 "C#4" and so on up to a fragment (the check names runs by their own pitch). The
player's ear (`LipListener.hear`) set against the audit frame by frame: on real notes it agrees on
99.8 % (Iowa note -> lost 18 of 10,577 frames; URMP note -> octave 35 of 32,500), it catches every
octave frame of the renders, and it calls "octave" where the audit still has the note with its odd
harmonics fading (`law6` 107 frames): the early warning a player wants. The user's marks (the Sweep
Ear Test's `marks`) and workbench picks were empty, so the only labels are the user's words.

**The audit does not reproduce the user's verdict on the files the user heard**: on the saved phrase
renders `law6` reads fewer faulted notes than the main oboe (35 against 59), `low_held_f_reedlaw` 1
break (D4's odd harmonics fall 25 dB for ~0.3 s at 5.87 s, a near-octave flicker) and A#3 ~75 c flat
and rough for its first 0.4 s. Onset and release bursts over 2.5 kHz aren't worse on `law6` either
(Iowa's onsets are brighter than both). Open: are those what the user heard as "breaks and squeaks"?

**2. Where it breaks, in context** (`scripts/oboe_player_study.py open`: invented low-register phrases,
held / swells / crescendo / decrescendo / a slurred line / skips / tongued repeats x pp-f x seeds 1-4,
Rust, open loop -> `reports/woodwind/oboe/player/open.json`): over the contexts `law6` is worse (186
faulted notes against 131: C#4 and D4 near the octave and twelfth everywhere), as the user heard. The
**main oboe's** faults are three:
- **C4 starts on its octave** ~120 ms after the key and stays there (held at pp / mp, every swell, the
  mp decrescendo): 17 of 80;
- **C#4 slips to its octave** 100-200 ms in (held at mf, tongued repeats at mf / f): 6 of 176;
- **A#3 settles slowly from flat** (~-40 c rising over ~300 ms, every tongued attack): 92 of 176.

**The levers** (`levers`: one lever scaled on a held note): the low notes' fate is not monotone in any
lever. C4 at mp breaks at its own setting and holds at 0.9 and 1.1 of its lip pressure and its breath;
at mf it breaks at 0.9 and 1.1 and holds at 1.0. So no "more X when it slips" rule exists for the
attack. Pitch: on D4 at mf the note's own setting plays -2.8 c, 0.9 of its p_M -35 c, 1.1 -10.7 c:
**the lips (p_M) are not a monotone pitch lever here**; the reed's resonance is (about +1 c per %:
A#3, C4, D4). (Naming: `p_m_pa` is the reed's closing pressure, larger = more open = a lighter bite.)

**But a broken note can be steered back** (`rescue`: C4 at mp, on its octave, one maneuver 300 ms in):
opening the reed 10-30 % (a lighter bite) brings the note back and it stays at its own setting after
(held there or for 300 ms and back); so does a 300 ms dip of the breath (0.7-0.8) or the reed's
resonance (0.7-0.8), and more damping held (x1.3). The note is bistable: the attack lands on the wrong
branch and a short maneuver after it returns it, as oboists are taught (relax the bite when a low note
cracks up).

**3. The player as a physiology** (`feedback.Player`, `feedback.humanize`; tests in
`tests/test_woodwind_feedback.py`): senses feel (the reed's regime at the staple, 40 ms) and the ear
(pitch, 120 ms: singers' pitch-shift reflex, Burnett et al. 1998); three muscles, each a lag and a
rate limit: bite (p_M x (1 - bite)), cushion (damping and resonance together), breath; the muscles
never hold still: a slow wander (0.8 s) and a 6-10 Hz tremor (bite 1.5 % / 0.3 %, cushion 2 % / 0.3 %,
breath 1 % / 0.2 %, provisional), the same in an open-loop and a listening run of one seed. Strategies:
`open`, `fluct` (the muscles' motion alone), `pitch` (the ear holds the pitch by the bite), `rescue`
(on a felt slip: open the bite 20 % for 300 ms and back), `both`. The rescue's first version also
cushioned the reed (damping x1.22): a rescued C4 went silent 0.28 s; the bite alone turns C4's 0.86 s
on the octave into a 0.11 s crack and the note.

The comparison (`players`: the main oboe, the seven phrases x pp-f x seeds 1-2, 612 notes a strategy,
-> `reports/woodwind/oboe/player/players.json`):

| strategy | notes faulted | notes with a break | time off the note | in excursions |
|---|---|---|---|---|
| `open` | 99 | 13 | 3.9 % | 11.9 s |
| `fluct` (the muscles' motion) | 112 | 24 | 8.7 % | 26.5 s |
| `pitch` | 117 | 26 | 9.1 % | 27.9 s |
| **`rescue`** | 112 | 24 | **1.1 %** | **3.3 s** |
| `both` | 117 | 26 | 1.2 % | 3.6 s |

1. **The muscles' natural motion breaks notes the open loop doesn't** (the crescendos and the pp
   decrescendo: clean open loop, 2 of 10 on the octave with it): the low notes sit on a knife edge, a
   real player's lips wander, so a real player has to listen.
2. **The rescue works**: every break becomes a 90-160 ms crack to the octave and back (the open loop
   held it 0.8-1.4 s), the time off the note 8 x less than the same muscles without listening. The count of
   notes with a break stays (a caught crack still lasts over 50 ms): the ~130 ms is the felt slip (the octave from
   the attack, 40 ms to feel it, the bite's 60 ms lag).
3. **The pitch hold does nothing useful**: the bite isn't a pitch lever here (above), and A#3's range
   (31 c, its slow settle from flat) happens before the ear can act; unchanged under every strategy.
4. Not yet tried: prevention (the ear's early "octave" on fading odd harmonics, or a rehearsed attack:
   C4 at mp holds at 0.9 or 1.1 of its lip pressure, so a player who knows the note sets it there).

Listening (the user's): `reports/woodwind/oboe/player/listen/` (README), three short phrases where C4
breaks, each `open` / `fluct` / `rescue`, loudness-matched (`oboe_player_study.py listen`).

**4. The levers' physics, options with numbers (nothing changed in the model; the user's call):**
- **(a) Lips that move the reed together** (bite: rest opening down, resonance and damping up,
  stiffness up; REEDS_FINDINGS R4's pressure recovery kept): measured here, the reed's resonance is
  the monotone pitch lever (+1 c per %: C4 +15 c over +10 %), p_M is not (D4 mf: both directions
  flatter), and the rescue also works through the resonance (a 0.7-0.8 dip and back). So a coupled lip
  gives the player a pitch lever of ~+-10-20 c for +-10-20 % of resonance and a rescue that moves one
  muscle. Cost: a lip law (no source gives how lips change k_s and S0 separately: R4), the cells
  re-searched. Provisional.
- **(b) Turbulence at the reed's slit**: a stand-in measured (more breath noise at the mouth, Rust,
  A#3 / C4 / C#4 / D4 held x pp-f x 6 seeds): 3 % puts the floor between the harmonics at -27.5 dB,
  Iowa pp's (-27 to -31; the model now -36.6 at every dynamic), and C4's octave starts go 6 -> 14 of
  24; 10 %: -18 dB, 41 of 96 notes faulted. So noise makes the instrument sound more real and break
  more: it needs the listening player. The slit's own (flow-dependent) noise is a model change.
- **(c) An airway for the oboe** (the clarinet's `tract.py`): not measured; the low register's breaks
  are the reed's and the tube's, the tract matters most upward: lowest priority.
- **(d) The player in the Rust loop** (renders; the Python reference is ~4 x slower than real time),
  only once the user has heard whether a listening player is worth it.

**The user's verdict and labels (2026-12-03, after the listening set):** "the other ones will flip
octave and stay there on the second note, but the rescue notices the flip and corrects the note. Very
cool." And `low_held_f_reedlaw.wav` labelled note by note: A#3 "starts a semitone lower than it should
and then hits the note"; C#4 (~4 s) "sounds like it's about to flip but then it stays in the correct
register, but it's harsh"; D4 "completely flips to a higher octave"; the others fine. Set against the
audit, and the audit recalibrated on them (`audit.py`'s constants say why):
- **The ear hears the octave long before the odd harmonics are gone**: D4's sat 18-28 dB under the series
  for its back half (the audit had needed -25: 60 ms "octave"). `ABSENT_DB` -25 -> **-15** up to A4
  (`LOW_TOP_MIDI`; real low notes: 0.07 % of 11,656 frames under -15); above A4 the real oboe's odd
  harmonics are weaker (URMP's E5 / A5 read 22 false breaks at -15), so -25 stays there (unlabelled).
  Near-octave -15.5 low (real low notes' worst 5th percentile -14.8), -18 above. Now D4 reads 0.55 s on
  its octave.
- **A wrong start** is a fault of its own (`wrong_start`: the body's first frames over 50 c off the note's
  own pitch for 100 ms or more): A#3 reads 0.16 s.
- **"Harsh" is the tone, not the regime**: `law6`'s C#4 at f has its 6th and 8th harmonics (1.7 / 2.2
  kHz) strongest, the 1.5-4 kHz band at -2.4 dB of the total against Iowa ff's -7.6 and the main oboe's
  -7 (its 2.2 kHz reed); the odd harmonics dip only briefly to -12 ("about to flip"). Left to the tone
  measure (`reference.tone`), not the audit.
- **The player's ear** recalibrated to match (`LipListener.upper_margin` 0.02 -> 0.06 up to A4: hears the
  octave on 98 % of frames under -15 dB, 0.13 % false calls on real low notes; 0.02 above A4).
- After it (`oboe_audit_check.py`): Iowa 6 of 77 notes faulted, URMP 17 of 604 (one break each), the main
  oboe's phrase renders 61 of 284, `law6`'s 36. **The player study's numbers above were measured with the
  old thresholds and the old ear: rerun them first** (`oboe_player_study.py open`, `players`, `listen`).

## The clarinet taken apart (2026-12-03, the user's idea: docs/CLARINET_DEPTH_PLAN.md)

D0-D3 built (`varimu/woodwind/depth/`, `scripts/clarinet_depth.py`, `reports/woodwind/depth/README.md`,
`tests/test_clarinet_depth.py`; nothing in the instrument changed). The reed alone is the elementary
model exactly (its flow curve to 1e-4, its dynamics the 2nd-order oscillator within 0.2 dB, linear to the
lay). **On a plain cylinder the reed does what the theory says**: the threshold at gamma 0.3832 against
Taillard & Kergomard's 0.3829, a direct onset (as their criterion predicts here), the first register for
damped reeds and a squeal for a bare one (Silva et al. 2008), the exact map's amplitude within 1 % once
the walls' losses are made frequency-independent. So the coupling and the numerics aren't where the
instrument goes wrong. Two findings: the model's p_M (4 kPa, 1.5 x a measured reed's) puts the
threshold at 1.53 kPa, under real players' softest 2.1-2.9 kPa (a measured reed: 2.37); and the old
reed (q_r 0.38) squeaks on the cylinder once its harmonics are less damped, the break's squeak with no
holes or keys. On the clarinet (D0) the chalumeau starts at gamma 0.384, the clarion at 0.43-0.44, all
direct. The user's ear: the main reed on the cylinder "very natural", the massless reed the most
synthetic, the squeaks real. Open: Dalmont 2003 / Dalmont & Frappé 2007 (fetched into
`cache/woodwind/sources/clarinet/`), then the measured p_M as an option.

Second session (same day; CLARINET_DEPTH_PLAN.md "Status (2026-12-03, second session)"): step 1, Pàmies-Vilà
et al. 2018's melody played and read as they read real players (`depth/articulation.py`, `clarinet_depth.py
pv`): at players' fast forte (4.1-4.2 kPa) the main clarinet is silent (past p_M 4 kPa), our breath law is
40-45 % under players', the mouthpiece swings ~1 x the mouth pressure against their 0.64, portato attacks are
2-3 x fast, the sound outlasts the tongue's touch 2 x. Step 2, Dalmont 2003's middle embouchure as an option
(`depth/embouchure.py`: H0 0.6 mm, p_M 6 kPa): everything speaks at players' pressures, the cylinder starts at
2.23 kPa (players' softest), the tone a dynamic brighter per velocity; the swing stays ~1 x (the elementary
characteristic's). The user's ear: the embouchure and the breath (matched pairs) "barely a difference"; the
clarinet stays as it is. Step 3, **the reed rolling onto the lay** (`air.REED_ROLL`, off by default, in `air.py` and
`woodwind.rs`; fitted to Dalmont 2003's Fig. 8, digitized from the PDF's paths): the reed alone opens as measured
(0.118 mm at p_M against 0.117; the flow through it an independent match), the cylinder's threshold unchanged with
beating postponed to gamma ~0.85, and on the clarinet the players' pressures now span Iowa's dynamics (2.8 kPa 6.45
dB from Iowa mf, 4.0 kPa 4.28 from Iowa ff; off, 12.5 / 8.9: saturated bright). Waiting for the user's ear
(`reports/woodwind/depth/listen_step3/`). The user: "much better although darker", its f soft. **Folded in, the
clarinet's since 2026-12-03** (CLARINET_DEPTH_PLAN.md "Folding the roll in"): Dalmont's embouchure
(`clarinet.EMBOUCHURE`, p_M 6 kPa) with the roll, and the breath in players' pascals (`clarinet.perform`'s law
"players", `loudness.PLAYERS_KPA`: mf 3.3, f 4.0, ff 4.6 kPa; below mf each note's level curve, its floor clean by the
audit); `config/woodwind/clarinet_loudness.json` re-measured. Every note pp-ff: 1 of 165 faulted (written B4 pp);
pp lands at 2.37 kPa and p at 2.60, inside the players' measurements; the bench 446 / 9 / 1; tone 5.54 dB from Iowa mf
(7.41 before). The user: "miles ahead ... sounds really good", one squeak (the E4): adopted.

Third session (same day; CLARINET_DEPTH_PLAN.md "The squeak and written B4", "Step 4 (D7)"; nothing a default, three
options for the user's ear in `reports/woodwind/depth/squeak/` and `listen_gestures/`):
- **The squeak** is written B4 *slurred* to E4: when the right hand lifts before the register key, the clarinet is
  briefly fingered written B5, B4's octave, and the model's chalumeau fingerings then keep their twelfth with the vent
  shut at any breath from 2.8 kPa (this morning's reed from ~2 kPa; mf is now 3.3): 13 of 24 seeds at mf in isolation.
  The tube matches UNSW (second resonance 5.5 dB under the first, the real 4.4); tract, losses and the reed's resonance
  don't move it; the reed's induced flow (Nederveen's Delta l 7.5 mm, `clarinet.REED_SWEPT_DL_M`) and a damper lip do, but
  break the top clarion (B5 / C6 at mf). So the fix is the player's register key moving with the fingers (an
  `air.perform` edit: the user's call).
- **Written B4** was weak (8 dB under its neighbours, breaking at pp, falling at ff) on the lower vent sized under the 4 kPa
  reed; re-sized under today's reed (`clarinet.LOWER_VENT` "redesigned", chimney 2.5 -> 6.0 mm,
  `scripts/clarinet_lower_vent.py`): every note pp-ff clean (0 of 165), the bench 442 / 13 / 1 (F5's first attack 50 ms).
- **Step 4**, Pàmies-Vilà's breath between tongued notes (`clarinet.GESTURES` "measured": portato constant, staccato dips
  by their P_d): portato attacks 29-50 ms to steady (players 33-48; today 19-23), the bench 452 / 3 / 1; staccato attacks
  now slower than theirs (41-55 vs 29-38: the tongue's rigid stop is next).

## The oboe taken apart (2026-12-03, the clarinet's ladder: docs/OBOE_DEPTH_PLAN.md)

O0, O1 and O3 built (`varimu/woodwind/depth/double.py`, `scripts/oboe_depth.py`,
`reports/woodwind/oboe_depth/README.md`, `tests/test_oboe_depth.py`; nothing in the instrument or the
engines changed). Found:
- **O1**: Almeida et al. 2007's measured reed digitized (`data/datasheets/almeida_2007_fig13.csv`); the
  engine's law is theirs (their Fig. 15 to 0.004 l/s without the closure's smoothing) and fits the
  markers better than the elementary model. The real reed closes gradually and never seals (8-9 % leak),
  which the law lacks. With the lips as modelled (the slit shrunk at the reed's stiffness) the recovery
  is gone (it scales with the opening squared): the flow maximum moves to p_M / 3.35 and A#3 / C#4 are
  blown at or under it.
- **O0**: every low note is blown 0.03-0.10 in gamma **under its own first-register threshold** (A#3
  0.294 vs 0.393), born on a 3.7-5 x resonance the lightly damped reed destabilizes first, and kept on a
  subcritical branch whose window is narrow (A#3: 0.27-0.30, its octave above 0.31: its ff break; C#4's
  octave coexists from 0.22: its slip).
- **O3**: on a plain cone with the oboe's own taper and truncation (no holes, no bell), two causes
  separate. Today's reed is still 0.1 under its threshold at the low notes' breath (threshold 0.40, fold
  0.20) on any cone, a reed-driven 5x regime competing: the reed and lips. And an exactly harmonic cone
  (f2/f1 <= 2.004, where the design fit put A#3-D4: 1.992-2.001) caps the first register at gamma
  0.29-0.32, the breath, even for a reed above threshold; a 0.5-0.9 % stretch (>= 2.009) lifts the cap
  (Colinot et al. 2021). A reed keeping the measured opening (3.37 mm^2) on a stretched cone: threshold
  0.27, the first register from 0.15 to past 0.55, 6.5-13 dB of range.
- **The probe on the instrument** (only the opening under the lips changed): 2 mm^2 ("around 2 mm^2",
  Almeida et al.) clears A#3 and C4 at every dynamic (15 -> 6 of 75 faulted; C#4 breaks at f / ff), but
  13-35 c flat and ~2.5 dB brighter until the cells and the tube are re-fitted. Options to the user
  (OBOE_DEPTH_PLAN.md).
- **LISTENING_PLAYER_HANDOFF_2's step 0** rerun on the recalibrated audit: open loop the main oboe 123 of
  816 notes faulted (24 breaks) as before, `law6` 187 (69 breaks, was 26); `players` reproduces "The second
  pass"'s table (faulted 99 / 112 / 117 / 112 / 117, the same breaks; time off within 0.1-0.4 points; only
  the old "near octave" calls gone), `listen` re-rendered: its conclusions stand.
- **The user's ear on the depth set** (labels in `reports/woodwind/oboe_depth/listen/user_labels.json`): the
  stretched cone with the measured opening is the only clean cone take, the harmonic cone's cap is a warble,
  `open2` clean on the instrument. **Reading the ear from the audio**: `varimu/woodwind/describe.py` (squeak,
  octave, warble / flutter, in-between, note, slow) and `scripts/sound_describe.py [--plots] [--real]`, for
  screening any woodwind render between listens (28 of 36 labelled stretches; Iowa's low notes clean on 27 of
  35, the rest onset hints). OBOE_DEPTH_PLAN.md "Reading the ear from the audio".
- **The reed and mouth in depth, step 0** (2026-12-04; OBOE_DEPTH_PLAN.md "The reed physics, step 0"): the
  brightness over 4 kHz is mostly the model's mf beating like its ff (Iowa brightens 5-16 dB from mf to ff, the
  model not at all); the closure's sharpness moves it, the measured closure is no rounder than today's.
- **Step 1, the measured closure** (2026-12-04, off by default; OBOE_DEPTH_PLAN.md "The reed physics, step 1"):
  `double_reed.SIDE_SHARE` / `SIDE_STIFFNESS`, the tip's slit and the blades' leaking sides fitted to Almeida et al.'s
  Fig. 13. On the instrument with today's embouchure cells: more faults (48 of 480 takes, bench 96 of 688 bad), 1-3 dB
  darker only where the cells smooth most; without the smoothing cells 2-5 dB brighter: those cells are patches.
- **Step 2, the channel and the staple** (2026-12-04, probes, nothing built): the reed's lumped volume (0.0756 cm^3)
  is today's darkener (+11 / +13 dB over 4 / 8 kHz without it); its physical form, the blades' swept flow, is far
  brighter, as is the slit's air inertia; the channel's flat walls do nothing. The missing darkener is at the reed.
- **Step 3's reference** (2026-12-04; OBOE_DEPTH_PLAN.md "step 3's reference"): a played reed's opening and the
  pressure at the bore's beginning measured (Almeida et al. 2002, Vergez et al. 2003, digitized). The reed's motion is
  close; the model's source is 10-40 dB *darker* than the measured one from h8 up; its bore-to-listener path is
  31-38 dB brighter than reality's from ~3.7 kHz: the radiation is the prime suspect for the brightness.
- **The radiation** (2026-12-04; OBOE_DEPTH_PLAN.md "The radiation", `scripts/oboe_radiation.py`, probes): step 3's
  headline was mostly a bug (the model's harmonics read off their bins; fixed). The path is linear, passive and near a
  passive bore's ceiling above 3 kHz; the bell's directivity moves 4-8 kHz by +-2-3 dB. Through it Iowa asks for a source
  5-15 dB darker over 2.5 kHz at mf, 4-8 at ff: the brightness is the source's, chiefly the missing mf. The user chose
  step 4 next (R-C), keeping "why the real oboe is darker and smoother" on the plan; "smoother" measured once
  (`scripts/oboe_smoothness.py`): the top's slope, noise between the low notes' harmonics (C4 +14 dB), a frozen sound
  (the player's), the comb abeam. Next session: [OBOE_SOURCE_HANDOFF.md](OBOE_SOURCE_HANDOFF.md).
- **The source** (2026-12-04; OBOE_DEPTH_PLAN.md "The source: darker and smoother", `scripts/oboe_source.py`, probes;
  nothing in the engine changed): the low notes' "noise" was the measure counting h21-h30 (fixed; the model is cleaner
  than Iowa, whose extra is the player's motion); with a note's cell held the breath moves the top only 0.2-0.6 dB per
  dB (Iowa mf -> ff +10-14 dB on +0.6-1.4 dB of measured breath): the beating reed's spectrum is set; lips aimed at the
  bitten reed's overshoot buy ~2 dB (Fig. 10's own difference too); the reed's opening at the same gamma (pinched darker,
  opened brighter, 4-13 dB) is the one lever of the size, fragile on today's cells. Options S-A-S-D there (the user's).
  Later the same day: harmonicity is the low register's playability gate (f2/f1 2.007-2.03 on the cone), a second real
  player (Philharmonia) confirms the 20-40 dB, the artificial-mouth reed is as bright as ours: the darkener is the
  player's mouth on the reed. Next: [OBOE_LIPS_HANDOFF.md](OBOE_LIPS_HANDOFF.md).
  E0-E2 probed (2026-12-04, `scripts/oboe_lips.py`, OBOE_DEPTH_PLAN.md "The reed alone and the lips"): the flow's top is
  made where the pressure across the reed sweeps through closure, so the real mf is a reed that barely shuts; a 2-DOF
  blade + lip darkens 11-14 dB on the cone but as one ~270 Hz reed that captures the instrument's pitch (ruled out as
  built). Options L-A / L-B / L-C, the user's. L-D (a beam blade under Gazengel's measured lip) freezes the blade. The
  contact between lip and cane swept (2026-12-04, `scripts/oboe_blade.py c0-c4`, OBOE_DEPTH_PLAN.md "The lip's contact
  swept"): 1050 physical contacts -> 544 (mechanical screen) -> 15 (the A#3 cone) -> 0 (the instrument) -> 0 (the band);
  every survivor 10-33 dB brighter than the players, the one dark corner (a soft lip held stiffly) captures the pitch. A
  lumped lip contact isn't the darkener. Then: the top measure underread the real players (fixed f0 on a wandering pitch;
  `oboe_source.framewise_top`: the gap is 2-24 dB, not 20-40); the recording explains ~3-5 dB (`scripts/oboe_room.py`, Iowa's
  KM 84 at 1.52 m anechoic); machine-blown oboes are bright (Almeida ISMRA 2016, Vergez 2003): handed to Fable,
  [fable/HANDOFF_OBOE_DARKNESS.md](fable/HANDOFF_OBOE_DARKNESS.md).
  **Fable's answer (2026-12-04, [fable/OBOE_DARKNESS_FINDINGS.md](fable/OBOE_DARKNESS_FINDINGS.md); probes
  `scripts/oboe_darkness.py` -> `reports/woodwind/oboe_darkness/`; nothing changed):** the "bright machines" were a
  misreading (Almeida 2016's Fig. 3 is near the bell and shows the colour changing steeply with the blowing
  pressure); the model's mf is the players' ff band by band on D4-C5; the players' mf exists in today's engine (the
  slit at 2/3, the lips' damping x2-4, the swing 1.0-1.2 p_M) but only when reached from the sounding note, which no
  earlier test did (all attacked from silence): E4, A4, C5 and E5 land on Iowa's mf top at 3-5 dB under today's
  level. The low register (A#3, C4, D4) stays 5-17 dB short, unexplained (a lead: the tube's resonances at 1.5-2.6
  kHz stand 5-9 dB over a measured oboe's). Candidate for the ear: the settled embouchure,
  [fable/HANDOFF_OBOE_SETTLE_ADOPT.md](fable/HANDOFF_OBOE_SETTLE_ADOPT.md).

## Queued (the user's, 2026-11-29)

The flute is its own plan since 2026-12-01: [FLUTE_PLAN.md](FLUTE_PLAN.md) (`jet.py`, `flute.py`).

After the clarinet: brass (built: the trumpet and the tuba, above) and the double reeds (built:
the oboe, above, parked; a bassoon is the same engine with its bore, its double reed's own
figures and the boot's doubled holes).
