# Why a real oboe is darker than ours: findings (2026-12-04, Claude Fable 5.2)

Answer to [HANDOFF_OBOE_DARKNESS.md](HANDOFF_OBOE_DARKNESS.md). Nothing in the engine, the instrument or its config
changed, and nothing is committed. The probes are `scripts/oboe_darkness.py`; its tables and the listening guide are
in [reports/woodwind/oboe_darkness/README.md](../../reports/woodwind/oboe_darkness/README.md). "Top" is the 4-16 kHz
share of the harmonics' power, read per 64 ms frame.

## Pick up here

- **State (2026-12-04):** probes only. The engine, the instrument and `config/woodwind/oboe.json` are as they were.
  Committed with this doc: `scripts/oboe_darkness.py`, `tests/test_oboe_darkness.py`, the reports' JSON and README,
  `data/datasheets/almeida_2016_fig7.csv` with its provenance.
- **Owed by the user:** the ear on `reports/woodwind/oboe_darkness/listen/settled/` (the WAVs are not in git:
  `uv run --extra fast --extra listen python scripts/oboe_darkness.py settled` writes them, `... listen` the other
  two folders).
- **The user's decisions:**
  1. Go or no go on the settled embouchure. On a go, build [HANDOFF_OBOE_SETTLE_ADOPT.md](HANDOFF_OBOE_SETTLE_ADOPT.md).
  2. Whether the low register's kazoo is worth a measurement ("What would settle the low register", below), and
     which one. The cheapest that needs somebody else is asking Almeida's group for input impedances.
  3. Whether to correct the three code comments that cite "around 2 mm^2" as a lipped opening. Editing `oboe.py`
     re-keys the oboe design's caches (about 25 minutes to refit on next use).
- **For a session that continues without a decision:** the next useful probe is the handoff's step 2 (slurs,
  re-attacks, how short the move can be), which needs no switch in the instrument: `_settled_run` in the script
  does a single note, and the same arrays can be moved inside a phrase.
- **Rerun anything:** every number below names its subcommand; the script's docstring lists them with their
  extras. Tests: `uv run --extra fast pytest tests/test_oboe_darkness.py` (5, about 6 s).

## The answer

There are two problems, and the handoff's framing hid the first one.

1. **The model's mf is the players' ff, and the players' mf is a regime the engine already has.** On D4, G4, A4 and
   C5 the main oboe's mf sits on Iowa's ff band by band up to 9 kHz (within about 5 dB, 7 at one band). The players'
   mf is 0-5 dB quieter than their ff and 4-16 dB darker. The engine has that regime today: the slit at about two thirds of the cell's, the lips'
   damping two to four times the cell's, the same breath. There the pressure across the reed peaks at 1.0-1.2 times
   its closing pressure, where the cells peak at 1.4-2.4. On E4, A4, C5 and E5 it lands on Iowa's mf top at 3-5 dB
   under today's level, in tune and steady.
   The regime can't be tongued from silence. It holds when the note is tongued on today's cell and the embouchure
   moves once the note sounds. Every earlier feasibility test started the note from silence on the embouchure
   under test, or moved one lever alone, so each one read "stops speaking".
2. **The low register stays too bright, and I can't say why.** At Iowa's level step A#3, C4 and D4 settle 5-17 dB
   short of Iowa's mf (A#3 comes within 6 dB only at 11 dB under today's level). On their cells A#3 and C4 are
   brighter than Iowa's ff (4-10 dB at 2.5-6 kHz, 9-18 dB above 6 kHz). That is the kazoo. Settling helps (A#3's
   2-3 kHz band falls 4-7 dB and its pitch moves from 30 c flat to 13-16 c sharp), but nothing in this reed model's
   family closes the rest. "What would settle it" is at the end.

The premise that a human does something an artificial mouth can't is not supported by the sources. Read whole, they
say a machine-blown oboe changes colour steeply with its operating point, as the players do and the model's cells
don't.

## What the audit found

Each item is a claim in the handoff or the plan checked against its source.

- **"Machine-blown oboes are bright" (Almeida, ISMRA 2016, Fig. 3) is a misreading.**
  - The paper says the amplitudes are "obtained from signal radiated near the bell", and that the cutoff "lies
    between the 2nd and 3rd harmonics". A microphone near the bell favours everything above the cutoff. The figure
    stops at the 9th harmonic (4.8 kHz), so it says nothing about most of the top band.
  - Fig. 3 is a sweep of the blowing pressure with fixed lips, and it shows the opposite of one fixed colour. From 3.7
    to 5 kPa the rms rises about 11 dB (2 to 6.9 on its linear scale) while harmonics 7-9 rise about 20 dB (0.1-0.3
    to 1.2-3.3; read off the figure by eye). From 5 to 8 kPa the rms is flat. Ob1 blows the neighbouring D5 at 4.3 /
    4.9 / 5.8 kPa (pp / mf / ff), inside the steep part.
- **Vergez 2003, Fig. 12 can't referee a low note.** It has no note, no pressure scale and no time scale. Its
  pressure swings 1.6 times as far below its mean as above and spends 36 % of the period below it. A low note's
  two-step swings about 8 times as far below (A#3 in the model: 8.5) for about 10 % of the period. So it is a short
  tube or a weakly beating regime, at an unknown blowing pressure.
- **Grothe's thesis does not say a lipped double reed beats hard at every dynamic.**
  - "The reed closes once per period" is also true of a reed that barely closes. The "1-2 p_M" was the last
    session's inference from his fitted means.
  - He says of his own blowing experiments that "the dynamical range of single notes ... was very small": fortissimo
    only 30-50 % louder in sones than pianissimo. His machine never played a real piano.
  - Sec. 4.3 measures what the plan called unsourced: the closing pressure is proportional to the slit's height under
    the lip, and "tight embouchures, with small slit heights, are required to play softly". That is a source for the
    lip law the engine uses, and for option S-A (the dynamic as the reed's opening).
- **"Around 2 mm^2" is not a lipped opening.** Almeida et al. 2007, Sec. III.B.1 compares the bassoon reed's opening at
  rest (7 mm^2) with the oboe reed's ("around 2 mm^2"), both without lips. `oboe.py`, `oboe_design.py` and
  `depth/double.py` cite it as the opening under the lips.
- **The tube was only ever checked against itself.** The radiation work compared the engine's time domain with its
  own frequency domain. One measured curve is in the cache: Almeida 2016, Fig. 7, the input impedance of a YOB-441
  with every key released and the reed off. Against the main oboe's tube cut at the staple's top, same fingering:
  - the first peak agrees (measured 610 Hz, +17 dB re Z_c; the model 609 Hz, +15.7);
  - the model's peaks between 1.5 and 2.6 kHz stand at +9 to +10 dB where the measured stand at 0 to +5;
  - the first dip is at 829 Hz in the model and about 950 Hz measured (read off the figure by eye).
  It is another maker's oboe and one fingering, so this is a lead, not a fault found. Its size (5-9 dB on the
  resonances just above the cutoff) is the size of the low register's excess at 2.5-4 kHz.
- **Iowa's level steps are trusted, not verified.** The files' peaks (-23 / -17 / -13 dBFS for pp / mf / ff) look like
  one fixed gain, but the silences between notes are digital zeros, so the noise floor can't confirm it. If the gain
  was changed between dynamics, the players' mf is quieter than the tables say and the frontier below reaches it
  more easily.

## The experiments

All on the main oboe at Ob1's mf breath unless said. Costs: a 1.5 s note takes 0.4 s (Rust).

1. **The bands** (`bands`). The model's mf beside Iowa's pp / mf / ff, power per band. The model against Iowa's ff
   (model minus Iowa, dB, at 1.5-2.5 / 2.5-4 / 4-6 / 6-9 kHz):

   | note | 1.5-2.5 k | 2.5-4 k | 4-6 k | 6-9 k | the model's top | Iowa mf / ff top |
   |---|---|---|---|---|---|---|
   | A#3 | +3.5 | +5.7 | +9.9 | +9.2 | -22.2 | -45.6 / -32.0 |
   | C4 | +3.1 | +8.4 | +3.9 | +18.3 | -20.3 | -37.4 / -25.1 |
   | D4 | +4.5 | +1.2 | -0.3 | +5.0 | -26.8 | -31.8 / -26.9 |
   | E4 | +4.6 | +6.4 | +15.9 | +17.3 | -18.6 | -38.5 / -34.5 |
   | G4 | +4.1 | +0.4 | -3.3 | +0.8 | -20.6 | -33.1 / -17.7 |
   | A4 | -1.6 | +5.7 | -4.0 | +7.1 | -24.1 | -37.5 / -21.0 |
   | C5 | -1.1 | 0.0 | -5.5 | -4.0 | -24.0 | -26.5 / -18.6 |
   | E5 | +18.2 | +4.1 | +4.2 | +8.9 | -22.6 | -38.4 / -27.0 |

   Iowa's mf is 0-5 dB under its ff in level (median 2.9 dB).
2. **Continuation, one lever at a time** (`morph`). A held note on today's cell, then one value moved over 4 s.
   - On G4 the top stays between -17 and -26 dB whichever lever moves (the breath, p_M, the slit, the damping),
     until the note collapses in its last tenths of a second.
   - One lever held at its end point goes partway and then the note dies. The slit / 1.5 alone gives G4 -22.7, E4
     -28.6 and E5 -31.9 dB; the damping x4 alone gives E4 -23.1 and E5 -29.6 and kills G4. The frontier's states
     need the two together.
   - A#3 holds with its slit closed x2.8 (in tune, top -33.5 dB, the level -7.7 dB), where attacks from silence
     had said it stops speaking.
3. **The frontier** (`frontier`). From the sounding note to 144 end points (the slit, p_M, the lips' damping, the
   reed's resonance; the breath held), kept when steady, periodic and in tune. The darkest top per level step:

   | note | today | -1.5..-3 dB | -3..-5 dB | -5..-8 dB | Iowa mf (its step under ff) |
   |---|---|---|---|---|---|
   | A#3 | -22.2 | -24.0 | -28.2 | -29.9 | -45.6 (-4.9 dB) |
   | C4 | -20.3 | -23.9 | -26.7 | -28.7 | -37.4 (-5.2) |
   | D4 | -26.8 | -25.8 | -27.3 | -26.4 | -31.8 (-3.3) |
   | E4 | -18.6 | -32.4 | -38.9 | -40.4 | -38.5 (-3.4) |
   | G4 | -20.6 | -24.4 | -25.8 | -30.7 | -33.1 (-1.4) |
   | A4 | -24.1 | -27.5 | -35.8 | -45.5 | -37.5 (-2.5) |
   | C5 | -24.0 | -26.6 | -30.8 | -33.9 | -26.5 (+0.3) |
   | E5 | -22.6 | -38.2 | -40.5 | -54.3 | -38.4 (-0.7) |

   The dark states share one recipe: the slit / 1.5, the damping x2-4, the swing 1.0-1.2 p_M. The grid is coarse; a
   finer one will do better. A wider grid for the low register (the reed's resonance up to x2, the damping to x8:
   `frontier --low`) finds nothing darker for C4 and D4.
4. **The settled states from a tongued attack** (`settled`). The note is tongued exactly as today, and the
   embouchure moves between 0.15 and 0.40 s after the key.
   - Every state in the table speaks, on three seeds, and the describer reads "note" from the onset on.
   - With the breath then raised by Ob1's ff / mf (6-17 %), the top rises 6.5 dB on E4, 6.3 dB on E5 and 7.9 dB on A#3
     for under 1 dB of level, which is the players' signature. On G4, A4, C5 and D4 it moves 2 dB or less.
5. **The census** (`census`). 240 random physical reeds per note on plain cones of four harmonicities, the pressure
   swept up and down. The median reed is as bright as today's and its colour moves 3-4 dB over its whole range. The
   few reeds that are dark while loud (12 of 188 on A#3's cone, 6 of 209 on G4's) all have a small slit (0.8-1.9
   mm^2) and a heavily damped or rounded closure, mostly on a stretched cone. That is the frontier's recipe again,
   found without the instrument's cells.
6. **Where the top is made** (`closing`). Above 4 kHz, about half to three quarters of the staple pressure's and the flow's
   energy sits within 0.12 ms of the instant the reed closes, on A#3 to C5. It is the closing edge, not the reopening or the reed's ringing
   (E5 is the exception).
7. **Negative results on A#3's stretched cone** (`cone`; so nobody repeats them). Today's cell plays -11 to -16 dB
   there.
   - A reed at the measured ~3 kHz with Q 1 and the measured free reed's own closing pressure holds the first
     register down to 3.9 kPa (the 27 kPa fit) or 5.0 kPa (the 35 kPa fit); Ob1 blows A#3 at 3.8 kPa. So the low
     register doesn't need a reed tuned to 1.5 kHz to speak. It is no darker: -11.5 to -15.4 dB over its range.
   - The closing pressure (13-35 kPa), the damping (Q 3 to 0.12) and the closure's smoothing (0.07 to 10 with the
     rest area held) leave the top between -10 and -20 dB on a wide-open reed. Damping only raises the fold (the 27
     kPa reed: 3.9 kPa at Q 1, 5.5 at Q 0.5, 7 at Q 0.3, 9 at Q 0.2).
   - On the Strasser's tube with today's cells, A#3 and C4 hold with the reed moved to 3 kHz and Q 1 while sounding
     (`morph --tube strasser --paths reed3k`), and the top doesn't move.
8. **The tube beside a measured oboe** (`fig7`). The audit's Fig. 7 comparison, peak by peak; the measured curve is
   digitized in `data/datasheets/almeida_2016_fig7.csv`.

## Hypotheses, ranked

1. **The operating point: the players' mf is the embouchure after the attack.** Likely for the mid register.
   - For: experiments 1, 3, 4 and 5; Almeida's Fig. 3; Grothe's Sec. 4.3; the E0 map (a reed that barely shuts is
     dark), which the last session set aside on a misreading of Grothe. Both hold together: a reed at 1.0-1.2 p_M
     closes once per period and is dark.
   - Against: on G4 the frontier is 7-9 dB short at Iowa's 1.4 dB step (Iowa's G4 ff is its brightest note). The rise
     with the ff breath shows on three of eight states. Whether players move the embouchure after an attack has no
     source; Fuks and Sundberg measured only the breath's overshoot. A real reed may simply be attackable where the
     model's isn't.
2. **The low register's cells are attack compromises.** Partly true, not sufficient.
   - For: A#3 and C4 were opened x1.4 (Option 1) and hold the reed at 1.5-1.65 kHz with Q 3.4 so that a tongued note
     speaks. Settled, A#3 comes into tune and loses 4-7 dB at 2-3 kHz.
   - Against: the settled low notes are still 5-17 dB brighter than Iowa's mf at its level step, and experiment 7
     says the reed's resonance and damping don't set the top.
3. **The tube is too resonant just above the cutoff.** Possible for the low register; one measurement supports it.
   - For: Fig. 7 (above); the excess sits where the low notes are worst (2.5-4 kHz); sharper returning edges make a
     sharper closing edge (experiment 6).
   - Against: another maker's oboe, one fingering, the reed off. For the all-closed fingering the bell decides, and
     no bell measurement is in the cache.
4. **The closing edge itself is softer in a real reed** (the blades closing from the corners in, the air squeezed
   out of the last tens of micrometres). Possible; untestable here.
   - For: experiment 6. Iowa's spectra fall off a cliff that moves with the dynamic (G4: above 4 kHz at mf, above
     6 kHz at ff), which a smooth edge of about 0.3 and 0.2 ms would give. That reading is my estimate.
   - Against: on the instrument, rounding the closure moved 2-13 dB and broke notes (step 0); on a wide-open reed on
     the cone it moves nothing (experiment 7).
5. **Something a human does that a machine can't.** Unlikely as stated. The two machine sources don't show a bright
   machine at a player's operating point.

## What I would build

One candidate is ready for the ear: **the settled embouchure**, a player-layer change with no engine change. A later
session can build it from [HANDOFF_OBOE_SETTLE_ADOPT.md](HANDOFF_OBOE_SETTLE_ADOPT.md). In short: each note keeps
today's cell for the attack and gets a second cell it moves to once it speaks; today's cell becomes the ff, the
settled one the mf; the cells are searched by continuation and chosen on steadiness and the players' level step,
with Iowa's and Philharmonia's tone as the check.

I would not build new reed physics for the low register yet. Nothing tested in this model's family moves it, and
the two leads that remain (the tube above the cutoff, the closing edge) each need a measurement first.

## What would settle the low register

In order of cost:

1. **The user's ear on `listen/settled/`.** If the settled A#3, C4 and D4 no longer sound like a kazoo, the measure
   is asking for more than the ear does and the residual can wait.
2. **A measured input impedance for the low fingerings**, Bb3 to D4, to 6 kHz. It says whether the model's tube
   returns too much above the cutoff (hypothesis 3). UNSW publishes none for the oboe that I know of; Almeida's
   group measured this YOB-441. Asking them is the cheapest route.
3. **A machine-blown oboe recorded at a distance across its pressure range.** Almeida's set-up with the microphone at
   1.5 m instead of near the bell would say directly how dark a machine gets near threshold.
4. **A human-played oboe's pressure in the staple at mf and ff** (the plan's L-C). The swing relative to the closing
   pressure and the closing edge's duration (0.1 ms in the model) separate hypotheses 1 and 4 for good. Nobody has
   published one.

## Listening

`reports/woodwind/oboe_darkness/listen/` (the README there says what to listen for):

- `ff/`: the model's mf beside the players' mf and ff, six notes.
- `settled/`: today's note and the settled states, the whole note from the attack, eight notes.
- `soft/`: G4 and E5 tightened as Grothe measured, the path toward pp.

## Corrections for the plans

- "Machine-blown oboes are bright" should come out of the frame (above).
- The feasibility checks that read "stops speaking" (S-A's `t4` / `t5`, the contact sweep's check 2) tested
  attacks from silence. They say a regime can't be tongued, not that it doesn't exist.
- `oboe.py` line 305, `oboe_design.py`'s `reed_open_m2` comment and `depth/double.py`'s "open2" cite Almeida's
  "around 2 mm^2" as lipped; it is the free reed. I left the comments alone, since those files key the design's
  caches.
