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

## Queued (the user's, 2026-11-29)

After the clarinet: brass (a trumpet or tuba: the lips as an outward-striking valve, a
flared bore, valves switching tubing in and out, which is this experiment's question again)
and the double reeds (an oboe or bassoon: a conical bore and a double reed, the same engine
with a cone's profile).
