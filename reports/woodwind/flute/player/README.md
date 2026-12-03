# The flute played by the measured player (2026-12-02)

## Now (2026-12-02, evening): the drive search's flute is the main flute

You preferred the candidate to the main flute and to the noise change alone, so it is now the
main flute (`config/woodwind/flute.json`, frozen by `scripts/flute_freeze.py` from
`../embouchure/flute_d1_cand.json`). `sarabande*.wav` and `bouree*.wav` are rendered by plain
`flute_play.py` and equal the candidate takes bit for bit. The old main takes, the candidate
copies and the `_noise` takes are deleted.

What it changed against the flute before:
- **The noise.** The breath's hiss follows how fast and thin the jet is (`jet.JET_NOISE_STROUHAL`).
  G5-B5 have the hiss of real soft flutes above 2 kHz (they were 7-8 dB too dry). C6-D6 may be a
  little too breathy (4-6 dB over).
- **New embouchures from C4 to E5**, from a search that plays each one softly and loudly. Notes
  speak faster and tuning is steadier (1.7 cents spread, was 4.2). In the Sarabande, 4 notes have
  a faint octave below (was 8). The second octave is brighter: 7 dB more above 3 kHz, between
  real soft and mf flutes.
- **The vibrato** moves the jet's drive as well as the breath. The tone pulses like Goff's:
  h1 / h2 / h3 0.82 / 1.90 / 2.05 dB against his 0.90 / 1.68 / 1.78.
- F5 and up keep the previous flute's embouchures.

Numbers: docs/FLUTE_PLAN.md "The drive search, the noise's corner and the vibrato".

## Earlier (2026-12-02)


**Now (2026-12-02, latest): the main flute is Claude Fable 5.2's approved take.** `sarabande.wav`
/ `sarabande_plate.wav` are bit for bit `../../fable/flute_tone/sarabande_ern_level2*.wav`, rendered
by plain `flute_play.py --piece sarabande` from `config/woodwind/flute.json` (the jet's measured
growth, ALPHA_I_H 0.195 and DELTA_D_SCALE 2.25; its cells and floors; docs/fable/FLUTE_TONE_FABLE.md).
`bouree*.wav` are on the same flute. **Since step 6 (later the same day) the renders here play the
dynamic on the jet's drive** (the user preferred `sarabande_ern_width`): the prototype's lever
with each note's drive on a level line (+5 dB per octave, was +7.7) and no tongue clicks; the user
heard `sarabande_plate.wav` as the best of the three, and the prototype passages
(`../../fable/flute_tone/sarabande_ern_*`, `bouree_ern_*`) were deleted. Numbers:
docs/FLUTE_PLAN.md "Step 6, adopted". The tone round's flute ("now") and the one before it ("b") and
their renders are gone. The sections below are this folder's history; their tables describe those
older flutes.

`uv run --extra listen python scripts/flute_play.py --piece sarabande [--bars 1 16]` (and
`--piece bouree`), ~2-4 min each. FLUTE_PLAN.md "FL2: the measured player" has the design.

The player reads only the score, so it can play any piece. Its rules, from music-performance
research:
- breaths at the score's boundaries, near the style's phrase length;
- phrases slowing into their ends, and a final ritard;
- a phrase's middle louder than its ends;
- notes placed slightly off the beat, as a player does;
- trills from the upper note;
- vibrato on notes of 0.25 s and longer.

How much each rule bends is measured on Scott Goff's recording of the whole BWV 1013
(`scripts/flute_performance_measure.py` -> `../performance/`: each movement aligned note by note
to Mutopia's score; `summary.json` holds the numbers). A new piece takes the habits measured at
its tempo, interpolated between Goff's slow Sarabande and his fast Allemande and Corrente. The
Bourrée is held out as a piece the rules never saw.

The flute itself is the one you chose (B). Its breath and lip opening follow the phrase's
dynamic on one curve, so no note jumps out the way bar 14's D6 did. The tongue and every finger
vary a little from note to note.

Listen to the `_plate` files against `../sarabande/goff_bars1-16.wav` (Goff, the same bars):
- `sarabande_bars1-16_plate.wav`: the player, the same 16 bars as the uniform take
  `../sarabande/bars1-16_plate.wav`;
- `sarabande_plate.wav`: the whole Sarabande (135 s, no repeats, as Goff plays it);
- `bouree_plate.wav`: the Bourrée, the unseen piece (84 s).

Each render is measured exactly as Goff's recording was:

| | Sarabande: model | Goff | Bourrée: model | Goff |
|---|---|---|---|---|
| seconds per quarter | 0.88 | 0.82 | 0.56 | 0.54 |
| phrase ends slower than middles | 15 % | 28 % | 4 % | -5 % |
| the last two bars slower than the rest | 28 % | 22 % | 12 % | (unclear) |
| timing scatter per note (robust, % of the interval) | 14.0 | 15.4 | 13.0 | 16.2 |
| breaths | 10 | 10 | 15 | 10 |
| phrase middle louder than its ends | 2.7 dB | 3.2 dB | 0.1 dB | 1.7 dB |
| vibrato, pitch | 6.3 c rms, 5.5 Hz | 8.0 c, 5.7 Hz | 6.1 c, 6.6 Hz | 9.3 c, 7.0 Hz |
| vibrato, level | 0.7 dB | 1.0 dB | 0.8 dB | 2.5 dB |

Bar 14's D6, the one you heard as loud and harsh, is now +0.9 dB against its neighbours. In the
uniform take it measures +3.6 dB the same way. 102 of 103 notes are in tune, and no note sounds
the octave below (the uniform mf take has 2).

What to listen for:
- **Does it sound like someone playing?** The tempo breathes, phrases lean into their middles
  and relax into breaths, and no two notes start alike.
- **Known gaps:**
  - The dynamics are about half Goff's. The model's level barely follows the breath: +2.5 dB
    for 1.9 times the pressure, a jet that saturates (FL3).
  - Goff presses forward into the Bourrée's phrase ends, as a dancer would. The rules slow
    there, because they know the tempo, not the dance.
  - Goff plays his second half freer than his first. One rule can't follow that.
  - The Bourrée breathes 15 times where Goff breathes about 10.
  - The vibrato's breath swing is calibrated to Goff's depth, ±27-35 % of the pressure where
    Fletcher measured ±10 %. The model's pitch follows the pressure too weakly.
- The measurement has its own error: onsets 7-9 ms rms dry, 7-26 ms through a plate.

## Update (2026-12-02, after the user's listening): the octave below fixed

The user heard two notes at 1:15 of `sarabande_plate.wav` "like an oboe": the G#5 and A5 at
75.6-76.6 s played an octave low. The player's soft phrase end blew them at 0.8 x Fletcher's
breath with the lips at 0.7, below what holds a second-octave note over the note before.
Fixed by **register floors** (`scripts/flute_register_floor.py` -> `register_floor.json`):
- each of D5-D6 is played after the same fingering an octave down, a step below and above,
  and a fourth below, with the player's own tongue and vibrato, over breath x lip opening;
- the floor is the least breath that holds the note after all four, per lip opening;
- the player blows 10 % over the floor;
- where no breath holds at soft lips (E5, F5, G5, C6, C#6 at 0.7), it opens the lips instead:
  a high note can't be played as softly.

The Sarabande re-rendered (`sarabande_plate.wav`, `sarabande_bars1-16_plate.wav`): **301 of 301
notes in tune, none an octave low** (was 2 octave-low notes at 1:15, then a C6 after a D5 leap
at 83 s fixed by the margin); the measured interpretation is unchanged (breaths 11 / 10,
timing 13.7 / 15.4 %, final ritard 28 / 22 %, vibrato 6.3 c / 8 c). `bouree_plate.wav` re-rendered too:
404 of 412 in tune, **7 still an octave low** (E5 / G5 / A5, short notes of 0.14-0.3 s in fast
passages, blown well over their floors: the floors were measured on 0.75 s notes after 0.45 s
ones; floors for short notes in fast lines are owed).

Still open, the second cause the user heard ("hard", "nasally" high notes, e.g. the Bourree's
D5 / C5 run at 24.7-25.3 s): the second octave's **octave harmonic is 7-12 dB weak** (G5-B5 h2
-24 dB re h1, the reference mf -17.5; D5 -16 against +2), so its odd harmonics lead, a reed's
balance. `scripts/flute_h2_study.py` found the lever: the aim at ~1 lip opening off the edge
with a wider lip jet (`B_OVER_H` 1.0, now 0.75) and more breath (1.7-2.2 x) give D5 h2 -2 dB,
C6 -22 dB. The aim alone, searched (`search_v5`, C5-D6 with y0 / h to 1.0), costs too much
speech for the search to take it. The wider jet is a constant for the whole flute, so it needs
a full re-search (~2 h in Python): planned after a Rust port of the jet's engine (50-200x).

## Update (2026-12-02, the tone round): a breathier, rounder flute

The user: still "nasal reed like (sometimes almost synth sound)". `sarabande_plate.wav`,
`sarabande_bars1-16_plate.wav` and `bouree_plate.wav` are re-rendered on the new flute
(FLUTE_PLAN.md "The tone round"):
- **breath noise**: the model's tone was 6-22 dB cleaner between its harmonics than real flutes
  (1.5-4 kHz the worst); now the jet's own turbulence sounds, pulsed with the tone as a real jet's
  is (a steady hiss beside a periodic tone is how synthesizers fake breath);
- **a rounder jet**: its deflection saturates at 1.5 jet widths (it swung 3.5 and clipped like a
  square wave), a wider lip jet and a larger aim; the low register's harmonics now within 1.4 dB
  rms of the reference flutes;
- the cells re-searched for all of it, the breath following the cells over neighbouring notes,
  the register floors re-measured: the Sarabande 300 of 301 in tune, none an octave low; the
  Bourree 2 octave-low notes (was 5-7).

What is still off: the second octave's octave harmonic (~9 dB short, with the 4th-6th a few dB
strong), so the high notes may keep some of the reed. What to listen for: is the breathy
"air" there now, and does it fuse with the tone or sit beside it like a separate hiss?
