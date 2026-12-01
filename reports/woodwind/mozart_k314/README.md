# Mozart, Oboe Concerto in C, K. 314: passages on the oboe (2026-11-30)

Three passages from the first movement (Allegro aperto), played on the main oboe
(`oboe_design.main_oboe()`, `../oboe/`) by its fingers, tongue and breath. Rendered by
`scripts/oboe_mozart_k314.py`. The played notes, times and velocities are in
`performance*.json`. Every WAV is at -20 LUFS, with a `_plate` version through the EMT 140.

**The score:** the solo oboe part typeset by Notenschreiber (IMSLP #33631, 2009, CC BY-SA 3.0,
https://imslp.org/wiki/Special:ImagefromIndex/33631; the PDF is in the ignored
`cache/woodwind/sources/`). Played as printed: slurs, staccato dots, grace notes, ties,
trills, triplets and the fp accents. **Not printed, chosen as period practice:** the tempo
(quarter = 120, easing into cadences), the dynamics (a phrase arc; the part prints only fp),
the trills' upper-note start and their turn where none is written, short grace notes on the
beat, the eighth-note appoggiatura taking half its note, and the hairpins on the long notes
(below).

**Dynamics within a note** (since 2026-12-01, `varimu/woodwind/dynamics.py`): every note
follows the phrase arc while it sounds, and the long notes carry hairpins (marks in the
script's score): the entrance's held C6 a crescendo over its four bars (velocity 0.45 to 0.85),
a messa di voce on the tied G5 of bars 37-38 and on bar 88's E5, the phrase ends dying away
(bar 38's G5, bar 47's C5), a crescendo up to bar 83's D6. An fp is now a forte held 40 ms
that falls to the piano over 120 ms. The breath and the embouchure (the pp / mf / ff cells and
lips, blended) follow the dynamic, except D4 and C#4, whose lips hold
(`../swells/README.md`).

**How it is played:**
- A slur: the next key goes down before the last comes up; the breath carries on, and only
  the fingers move.
- Every other note is tongued, on the beat. Staccato sounds 45 % of the note, unmarked notes
  80-88 %, and a slur's last note 70 %.
- A trill is the fingers alternating.
- Vibrato on the notes of 0.4 s and longer: the breath and the lips pulsed together at
  5.4 Hz, set to what Remley's preferred oboists measured (UNT 1996: 27-38 c and 2-3 dB peak
  to trough).

## Files

| File | Bars | What's in it |
|---|---|---|
| `k314_b32-47.wav` (+ `_take2`) | 32-47 | the solo's entrance: the trill, the run, C6 held four bars swelling with vibrato, the turn up to D6, then the first phrase |
| `k314_b39-47.wav` (+ `_take2`) | 39-47 | the first phrase alone |
| `k314_b82-90.wav` (+ `_take2`) | 82-90 | the second solo's climb: D6 in bars 83, 85 (twice) and 90 (fp), staccato triplets |
| `k314_b32-47_breath.wav`, `k314_b82-90_breath.wav` | | the dynamics with the breath alone (the lips stay where each note began) |
| `k314_b32-47_flat.wav`, `k314_b82-90_flat.wav` | | no dynamics within notes: each note at the velocity it starts with (as before 2026-12-01, without the old messa di voce) |
| `long_notes_vibrato.wav` | | G4, C5, C6 held 2 s each: plain, then with vibrato |

The two takes of each passage differ in the fingers' timing.

## Checked (a pitch track over every note longer than 80 ms)

| Take | In tune | Cracks (a short note jumping an octave or into a wrong regime) |
|---|---|---|
| b32-47 | 75 of 78 | the trill's first D5 (bar 32); F5 in bars 41 and 43 |
| b32-47 take 2 | 75 of 78 | the trill's first D5; D5 and C#5 in bar 41 |
| b39-47 | 62 of 63 | E4 in bar 44 |
| b39-47 take 2 | 63 of 63 | none |
| b82-90 | 51 of 52 | bar 83's F#5, slurred down from the D6 |
| b82-90 take 2 | 50 of 52 | bar 83's F#5; bar 88's D5 at the end of a fast run |

Re-rendered 2026-11-30 with the ff embouchure: the louder notes (vel 0.7-0.8, fp) move
6-16 % of the way to it; a pitch track of every note, old takes against new, found the same
notes in tune and the same cracks. The D6s come out -8 to 0 c and the held C6s -1 to +9 c. The cracks are this tube's weak spot,
fast notes in the second register: the octave-below regime its tuning holds up, overblowing
when a note is short and tongued, and the octave keys' venting (an inference) after D6.

**Re-rendered 2026-12-01 with dynamics within notes.** A pitch track of the radiated sound
(YIN at 48 kHz, so its counts differ from the table's mouthpiece track) finds the same notes
in tune and the same cracks in the takes with dynamics, with the breath alone and flat: the
dynamics add no cracks. **What they change is small.** The held C6's crescendo moves the level
~1-2 dB (no more than the flat take wanders) and the brightness not at all; the G5 of bars
37-38 swells brighter than flat (spectral centroid ~1090 Hz against ~960 at its middle); the
fp's piano is ~1 dB under the flat take's. The oboe's level hardly follows its dynamics
(2.5 dB pp to ff, a real oboe ~13 dB): docs/WOODWIND_PLAN.md "Dynamics within a note".
