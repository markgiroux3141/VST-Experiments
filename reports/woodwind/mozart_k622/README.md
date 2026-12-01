# Mozart, Clarinet Concerto in A, K. 622: passages on the clarinet (2026-11-30)

Four passages played on the clarinet (`varimu/woodwind/clarinet.py`: since 2026-11-30 the Yamaha
Y250 with designed register vents and the throat notes right hand down, `../clarinet/`) by its
fingers, tongue and breath. Rendered by `scripts/clarinet_mozart_k622.py`.
The played notes, times and velocities are in `performance_<passage>.json`, the pitch check of every
note in `check.json`. Every WAV is at -20 LUFS, with a `_plate` version through the EMT 140, and
there are two takes of each passage (the fingers' timing differs).

**The score:** "Solo Clarinet in A with articulation" (worldofclarinet.com; the PDF is in the ignored
`cache/woodwind/sources/`). The edition is the usual A-clarinet version, not the basset clarinet's.
Slurs, staccato dots, ties, grace notes, trills, triplets and sextuplets are played as printed.

**A Bb clarinet plays the A part as written** (the user's call: don't force one clarinet to play
like the other). Written C5 is fingered C5, so the fingerings are the ones Mozart wrote for, and the
music sounds a semitone high (Bb major instead of A major). The first renders transposed the part
down a semitone, as a Bb player reads an A part; that put easy passages across the Bb's break
(`scripts/clarinet_k622_diagnose.py` measured it) and was dropped.

**Not printed, chosen as period practice:** the tempi (Allegro at quarter = 120, Adagio at quarter = 50,
easing into cadences); the dynamics (only bar 57's p is printed here), as phrase arcs plus a messa di
voce on the Adagio's long G5 and A5 (bars 50-51); the trill's upper-note start; short grace notes on the
beat; the lengths (a slur's last note 70 %, staccato 45 %, unmarked notes 80-88 % in the Allegro and
92 % in the Adagio); the slur from bar 92's turn into bar 93; no vibrato.

## Files

| File | Bars | What's in it |
|---|---|---|
| `k622_I_b57-64.wav` (+ `_take2`) | I, 57-64 | the solo's first theme, p: the slurred pairs, the staccato eighths of bar 58, bar 61's tied C and its 16ths, the leap G4-F5 in bar 62, the slurred 16th run in bar 63 |
| `k622_I_b134-140.wav` (+ `_take2`) | I, 134-140 | the chalumeau: four bars of slurred Alberti figures over a D pedal, then arpeggios across the break (bars 138-139) and tongued 16ths into the cadence |
| `k622_II_b43-51.wav` (+ `_take2`) | II, 43-51 | the Adagio: down into the low register (bar 45's G3), triplets and a sextuplet, then the leaps C4 -> G5 and D4 -> A5, each long note swelling |
| `k622_II_b92-98.wav` (+ `_take2`) | II, 92-98 | the Adagio's close: a 3.3 s trill on G5 with its printed turn, the descent and the low cadence |

## Checked: a pitch track over every note longer than 80 ms (the mouthpiece, YIN)

The current renders (2026-11-30, the main clarinet): **508 of 508 in tune** (within 50 c), both takes
of all four passages, 8.2 c rms from equal temperament, the worst note 30 c. No squeaks, no notes an
octave off, none silent.

How it got there, the same passages each time (docs/WOODWIND_PLAN.md):

| The clarinet | In tune | What went wrong |
|---|---|---|
| the measured Y250, transposed (the first renders) | 491 of 506 | a loud squeak in bar 60, held twelfths |
| the measured Y250, as written, the hole losses and reed B | 494 of 508 | tongued clarion notes starting an octave low (bar 58), bar 139's C5, twelfths after it |
| designed vents, first version | 476 of 508 | squeaks: slurs from the clarion down to G4 / E4 jumped a twelfth (the upper vent flicked open) |
| designed vents, the throat right hand down | 497 of 508 | B4 / C5 in fast staccato and slurs (bars 60-61, 138-140) |
| **+ the second lower vent (the clarinet now)** | **508 of 508** | none |

Listen for the tongued clarion notes (bar 58's staccato eighths, the trill's start in II b92-98): on
pitch in 20-45 ms with no growl under them after ~30 ms, where the measured Y250 passed through the
octave below for 50-150 ms.

## What the piece still needs

The passages above were chosen because they fit. The rest of the concerto needs, in order of how much
of it each blocks:

1. **The altissimo.** Written B5 / C6 speak now; the A part reaches F#6 (I, bar 146), so written C#6
   to F#6 and up need altissimo fingerings in the chart (cross fingerings with the register key and
   the vented L1 ring).
2. **Dynamic range.** From velocity 0 to 1 the radiated level moves ~5 dB; a real clarinet spans about
   30 dB from pp to ff. Needed: a breath range down to threshold and an embouchure that changes with
   dynamics (as the oboe's pp / ff slots do).
3. **Intonation by the lips.** One fixed embouchure: E3 / F3 ~-28 c, G5 +18 c, C6 -18 c. Players lip
   these in tune; a per-note embouchure would do it.
4. **More alternate fingerings.** The throat notes are right hand down; the chart still has one
   fingering per note otherwise (left / right little-finger alternation, chromatic F#, trill keys:
   hole 13 is never used).
5. **The score reader** (`perform()`, shared with the K. 314 script): groups of grace notes (the
   Adagio's bar 39), trills over tied notes and wavy lines (I bars 75, 153, 269; III bar 96), the
   trill's interval from the key signature (now always a whole tone), fermatas (I bar 127, II bar
   59), and breaths in rests (the long runs of I bars 141-153).

Cost: each take runs ~3.4x slower than real time in Python.
