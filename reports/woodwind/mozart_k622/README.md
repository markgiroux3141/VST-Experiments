# Mozart, Clarinet Concerto in A, K. 622: passages on the clarinet (2026-11-30)

Four passages played on the clarinet (`varimu/woodwind/clarinet.py`, the measured Yamaha Y250,
`../clarinet/`) by its fingers, tongue and breath. Rendered by `scripts/clarinet_mozart_k622.py`.
The played notes, times and velocities are in `performance_<passage>.json`, the pitch check of every
note in `check.json`. Every WAV is at -20 LUFS, with a `_plate` version through the EMT 140, and
there are two takes of each passage (the fingers' timing differs).

**The score:** "Solo Clarinet in A with articulation" (worldofclarinet.com; the PDF is in the ignored
`cache/woodwind/sources/`). The edition is the usual A-clarinet version, not the basset clarinet's.
Slurs, staccato dots, ties, grace notes, trills, triplets and sextuplets are played as printed.

**A Bb clarinet plays the A part as written** (the user's call: don't force one clarinet to play
like the other). Written C5 is fingered C5, so the fingerings are the ones Mozart wrote for, and the
music sounds a semitone high (Bb major instead of A major). The first renders transposed the part
down a semitone, as a Bb player reads an A part; that put easy passages across the Bb's break (see
"Diagnosis" below) and was dropped.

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

As written, with the tone holes' viscous loss and reed B (the softer lip, the user's choice by ear:
`../clarinet_reed_ab/`); the current renders, 2026-11-30:

| Take | In tune | What went wrong |
|---|---|---|
| I b57-64 | 35 of 37 | bar 58's staccato F5 and E5: tongued clarion notes that begin an octave low |
| I b57-64 take 2 | 34 of 37 | the same two (F5 far off), and bar 63's D5 |
| I b134-140 | 103 of 105 | bar 139's C5 (the clarion reached across the break in a 16th hasn't settled), bar 140's G4 up a twelfth |
| I b134-140 take 2 | 101 of 105 | bar 139's C5 twice, and its G4 and E4 up a twelfth (a wrong regime held after the C5) |
| II b43-51 | 55 of 55 | none |
| II b43-51 take 2 | 55 of 55 | none |
| II b92-98 | 55 of 57 | the trill's first upper note, tongued from silence, doesn't speak in its 110 ms; bar 93's G5 starts an octave low |
| II b92-98 take 2 | 56 of 57 | the trill's first note |

The tracked notes are 8.4 c rms from equal temperament. No squeaks. The trill itself works: tracked
every 10 ms, it alternates cleanly at 8-10 notes a second after a silent first 130 ms. (Before the hole
loss and reed B, as written: 492 of 508, 8.4 c rms.)

The first renders (the part transposed down a semitone) had 491 of 506 in tune at 10.5 c rms, with a
loud squeak in I b57-64 take 2 (bar 60) and soft chalumeau notes held up a twelfth in II b43-51 take 2;
the Alberti's pedal D landed on the Bb's C#4, 14 c sharp.

Looking closer at the flagged clarion notes: a tongued clarion note is silent for 30-50 ms, then sounds
an octave below its pitch for 30-60 ms (a period-doubled onset), then settles. A staccato eighth at
this tempo sounds for 110 ms, so about half of it is attack.

## What the piece needs that the clarinet can't do yet

The passages above were chosen because they fit. Most of the concerto doesn't, for these reasons, in
order of how much of the piece each one blocks:

1. **The top of the range.** Written B5 / C6 and up on the Bb don't speak (docs/WOODWIND_PLAN.md, "The
   clarinet"). That is C6 and up in the A part, and the part reaches F#6 (I, bar 146). It shuts out the
   Adagio's theme (C6 in bar 3), the Rondo's theme (bar 2), and every run and arpeggio in the first
   movement above A5. Needed: the clarion's top to speak (the plan's candidates: the register tube's
   protrusion, the vocal tract, the reed model), then altissimo fingerings in the chart (written C#6 to
   C7: cross fingerings with the register key and the vented L1 ring).
2. **Dynamic range.** From velocity 0 to 1 the radiated level moves 4.5-5 dB (D5, A#3). A real clarinet
   spans about 30 dB from pp to ff. The breath law's floor (0.47 p_M, fitted for tone at mf and ff)
   sits well above the reed's threshold, so p (bar 57, the Adagio) and the messa di voce barely sound.
   Needed: a breath range down to threshold, an embouchure that changes with dynamics (as the oboe's
   pp / ff slots do), and a fix for the plan's open "pp is too rich".
3. **Tongued attacks.** 30-50 ms of silence, then a sub-octave onset on clarion notes (the same family
   as the oboe's octave-below cracks). A real tongued clarinet note is steady in roughly 20-40 ms.
   This affects every staccato and repeated note. To look at: the tongue's release (now a 4 ms ramp
   off a reed held shut), the breath building behind it (15 ms), the reed's state at release.
4. **The break at speed.** Slurred 16ths across the break (bar 139) don't settle within a 16th
   (125 ms). The plan measured 57-100 ms for one crossing with the firm lip.
5. **Regime capture.** Soft chalumeau notes after a clarion note can stay in the clarion regime
   without the register key (bar 139's G4 / E4 in I b134-140 take 2; three notes of II b43-51 in the
   transposed renders). The upper regime holds too well.
6. **Alternate and resonance fingerings.** The chart has one fingering per note. Real players choose
   by context: left / right little-finger alternation (B, C#, E, F), chromatic F#, resonance fingerings
   for the throat notes (which would also pull the +17 c throat down), right-hand fingers kept down
   across the break, and trill keys. The model's trill key (hole 13) is never used.
7. **Intonation by the lips.** One fixed embouchure: the throat is +12-18 c, F3 -22 c, B4 -15 c (the
   wide twelfth). Players lip these in tune. A per-note embouchure, as the designed oboe has, would do it.
8. **The score reader** (`perform()`, shared with the K. 314 script): groups of several grace notes
   (the Adagio's bar 39), trills over tied notes and wavy lines (I bars 75, 153, 269; III bar 96), the
   trill's interval from the key signature (now always a whole tone), fermatas (I bar 127's Eingang,
   II bar 59), and the player taking breaths in rests (the long runs of I bars 141-153).

## Diagnosis after the first listen (2026-11-30)

The user heard `k622_I_b57-64_take2` as the weakest: strange attacks in the opening notes, a loud squeak,
and fast passages that "couldn't keep up". Measured by `scripts/clarinet_k622_diagnose.py` (each note's
time to a steady pitch and its squeaks, in three variants: as rendered, with ideal fingers where every
key moves at once, and with the A clarinet's own fingerings, i.e. the written notes fingered on the Bb,
sounding a semitone sharp; `diagnosis/diag.json`) and `scripts/clarinet_attack_anatomy.py` (attacks
against the Iowa recordings).

- **The attacks are the clarion's, and they are physics.** Tongued notes above the break take 47-155 ms
  to reach their pitch and pass through the octave below on the way. The real Iowa clarinet's clarion
  locks in 5-17 ms. The model's chalumeau and throat attacks are fine (5 ms; 10 ms median in bars
  134-140). Ideal fingers don't change them (60 ms median), and neither do the A fingerings (62-66 ms).
  So the register vent starts the upper regime too weakly. That is plausibly the same cause as written
  B5 / C6 not speaking. Bar 61's grace note (70 ms) never sounds at all.
- **The squeak is the fingers crossing the break.** Bar 60's B4 (the Bb's throat A#4, slurred from its
  B4) locks into its third-harmonic regime at 1198 Hz, about 10 dB louder than its neighbours, for the
  whole note. Ideal fingers remove it, and so do the A fingerings (in both takes): on the A clarinet
  this slur is one key in the clarion. The model holds a wrong regime once it falls into one.
- **The fast passages are finger timing at break crossings.** In bars 134-140, ideal fingers settle
  every note in 2-4 ms (median). With the modelled fingers (each key's own lateness up to 10 ms, pads
  travelling 7-10 ms; provisional), slurred notes settle in 13-15 ms, but crossings of the break take
  51-75 ms of an 88 ms 16th. One take falls into wrong regimes (bars 136-139). The A fingerings don't
  help here (bar 139 crosses the break on either clarinet).

What would shore them up: the clarion's regime start (the attacks, the grace note, likely the top of
the range); the fingerings players use across the break (right-hand fingers kept down for throat
notes, resonance fingerings) and a model that doesn't hold a wrong regime (the squeak, the fast
passages); playing the part as written (this squeak and bar 61), done since: see the table above.

Cost: each take runs ~3.4x slower than real time in Python (these renders took longer, sharing the
machine with another job).
