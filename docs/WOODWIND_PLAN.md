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
`scripts/oboe_study.py` -> `reports/woodwind/oboe/` (README the listening guide),
`scripts/oboe_tone.py`, `tests/test_oboe.py`. A conservatory oboe played by its fingers and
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

## Queued (the user's, 2026-11-29)

After the clarinet: brass (built: the trumpet, above; a tuba is the same engine with its own
bore and four valves) and the double reeds (built: the oboe, above; a bassoon is the same
engine with its bore, its double reed's own figures and the boot's doubled holes).
