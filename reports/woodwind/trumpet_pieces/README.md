# Trumpet pieces: URMP's lyrical parts, played from their scores

`scripts/trumpet_pieces.py`. Three lyrical trumpet parts from URMP (CC0), each played by the
trumpet from its score and set beside URMP's own recording of the same part. Every file is at
-20 LUFS (loudness-matched; the excerpts each on their own).

| piece | score |
|---|---|
| `air` | Bach, Air on the G String (URMP 07, the melody, concert Eb major) |
| `jesu` | Bach, Jesu, Joy of Man's Desiring (URMP 09, concert G major, 3/4) |
| `arioso` | Bach, Arioso (URMP 42, trumpet 1, concert Bb major) |

## Since 2026-12-04: the wider door, adopted (re-rendered)

You adopted Fable's door lip, then its wider, freer form ("I like wide door a lot"). These renders
are the trumpet as it now is:

- the **wide door lip** with its own slide, **one lip tension per note for every dynamic** (in tune
  at mf within 2.2 c rms, every note steady at ff), and a **breath set by loudness**: each dynamic
  plays the level Fletcher & Tarnopolsky's professional played at that point of his pp-ff range
  (their Fig. 1), with mf where Iowa's trumpeter puts it (8.7 dB over pp);
- the player retuned, above all **the note changes** (you: "very noisy, almost clicky"): the
  tongue stops the air for 30 ms before each tongued note and the pistons move inside that stop,
  not under the sounding note; the tongue opens over 12 ms; an intonation spread like a player's.

**Re-rendered 2026-12-04 (seventh session) with the upward lip slurs fixed** (docs/TRUMPET_PLAN.md
TP5 "Upward lip slurs"): slurred notes find their partial at their own lip tension before the
intonation spread applies, and the lips move faster through a slur. In these pieces only the
written trills are slurred (every other note is tongued, as URMP's scores have no slurs), so that
is where to listen: Jesu bar 59, the Arioso's bars 12 and 25. At mf all 43 trill notes land within
50 c (Jesu 13, the Arioso 30); soft, 42 of 43: Jesu's last trill note (concert A4, 0.11 s) sits
84 c sharp (before this change two of Jesu's soft trill notes missed, +72 and +131 c). Everything
else plays as before (the numbers below unchanged).

**Then re-rendered with the third slide** (your "the 4th note ... sounds bad and warbly" in
`jesu_soft_excerpt`; docs/TRUMPET_PLAN.md TP5 "The warbling B3", "The third slide"). The warble was
concert B3 (written C#4, fingered 1-2-3): every other cycle 3-4 dB louder than the next (a period
doubling), on 12 of its 14 notes in Jesu, soft and mf alike. Like a real trumpet the horn plays 1-2-3
about 24 c sharp, and the lips had been pulled into tune onto a fragile tension. Now the player
**kicks the third slide out** on it (42 mm of tube), as trumpeters do, and plays it at its neighbours'
tension: 0 of 14 warbling, in tune. Concert C4 (written D4) had the same fault on a few notes; its
tension moved off the edge of its stable range (it now plays ~8 c sharp, inside a player's spread).
Where to listen: `jesu_soft_excerpt.wav`'s 4th and 8th notes, and Jesu as a whole: **no warbling
note left in Jesu** (0 of 190 longer notes, soft and mf). Still there, as before: a few period-doubled
low notes at soft in the Air (7 of 249: written E4, D4, C4, A4) and the Arioso (4 of 310), and 1 at mf
in the Air. Tongued notes elsewhere are a different random realization of the same playing (the horn
changed by the kick's piston), not a different player.

| file | what it is |
|---|---|
| `<piece>_excerpt.wav` / `<piece>_urmp_excerpt.wav` | **start here**: the first bars (Air 1-6, Jesu 1-8, Arioso 1-8), model mf / URMP |
| `<piece>_soft_excerpt.wav` | the same bars soft (the dynamic p) |
| `<piece>_excerpt_plate.wav`, `<piece>_soft_excerpt_plate.wav` | through the EMT 140 plate (30 % wet) |
| `<piece>.wav`, `<piece>_soft.wav` (+ `_plate`) | the whole part |
| `<piece>_urmp.wav` | URMP's recording of the whole part |
| `<piece>.json`, `<piece>_soft.json` | the interpretation and both performances measured the same way |


## What to listen for

1. **The note changes**: between the harmonics at the joins -24 to -26 dB (the first renders of the
   day, the two-dimensional lip: -16 to -19; URMP -30 to -32), bursts +4.5 to +7.7 dB (were +8 to
   +21; URMP +1.4 to +2.1). The joins dip -21 to -24 dB: what dry professional players do
   (PHENICX's anechoic recordings: -26 dB, bursts +7.5); URMP's booth fills theirs to -10 to -14,
   so dry the notes sound more separated than URMP's, and **on the plate** the gaps fill.
2. **The tone**: mf sits closest to Iowa's mf (6.9-7.9 dB), the fundamental now about 1 dB under
   the 2nd harmonic (URMP's player: 3-6 under). Above 4 kHz brighter than URMP (mf -36 dB re the
   whole, soft -41.5; URMP -48 to -54): tell me if the top is too much.
3. **Soft notes that hold**: every note sounds; 93-100 % steady cycle by cycle (URMP 76-91 %).
4. **Intonation**: an 8-12 c spread note to note (URMP 9-10), 2-3 c of slow wander (URMP 3-5).
5. **Still the lip model's**: note endings in ~29-36 ms (URMP 42-64), notes that lock onto pitch at
   once, small phrase swells.

## Numbers (whole parts; mf / soft / URMP)

| | Air | Jesu | Arioso |
|---|---|---|---|
| joins: between the harmonics (peak, dB re the note) | -24.1 / -24.6 / -31.2 | -25.5 / -25.9 / -29.9 | -24.2 / -24.8 / -32.0 |
| joins: 8-16 kHz burst over the note's own (dB) | +7.7 / +7.2 / +2.1 | +4.5 / +5.0 / +1.5 | +5.7 / +5.3 / +1.4 |
| joins: dip / overshoot / flash (dB), mf vs URMP | -23.9 / +1.2 / +1.2 vs -13.8 / 0.0 / +0.5 | -23.5 / +0.7 / +1.0 vs -39.2 / -1.2 / -0.1 | -22.2 / +1.2 / +1.2 vs -9.9 / +0.2 / +1.8 |
| attack -20 -> -6 dB (ms) | 10.5 / 12.5 / 16.6 | 10.8 / 12.5 / 15.7 | 10.8 / 12.8 / 17.2 |
| ending 70 -> 10 % (ms) | 29.3 / 30.8 / 41.5 | 33.5 / 35.9 / 48.6 | 33.3 / 35.5 / 63.5 |
| intonation spread (robust sd, c) | 9.0 / 8.0 / 9.7 | 12.1 / 11.0 / 9.3 | 11.0 / 9.6 / 8.7 |
| pitch wander on long notes (c) | 2.2 / 2.3 / 3.7 | 2.8 / 2.7 / 4.7 | 2.1 / 2.2 / 3.3 |
| notes lost; steady (cycle by cycle) | 0, 99 % / 0, 97 % / 0, 76 % | 0, 94 % / 0, 93 % / 0, 91 % | 0, 100 % / 0, 99 % / 0, 90 % |
| nearest Iowa dynamic (h1-h10 rms, dB) | mf 6.9 / mf 10.3 / pp 6.6 | mf 7.9 / pp 11.1 / pp 7.6 | mf 7.8 / mf 10.8 / pp 7.3 |
| 4-8 kHz re the whole (dB) | -35.7 / -41.5 / -53.8 | -36.5 / -42.1 / -51.5 | -36.1 / -41.3 / -48.2 |

(`<piece>.json`; `tone.json` / `tone_soft.json` by `scripts/trumpet_pieces_tone.py`; `steadiness.json`
by `scripts/trumpet_steadiness.py`; the joins by `scripts/trumpet_join_bench.py --renders "" _soft`
in `reports/woodwind/trumpet/join_bench/summary.json`. URMP's steadiness is lower because a real
player's cycles vary and the booth adds reflections: its 90th percentile, 0.7 dB, is the line.
The narrower door's numbers, the day's first adoption: docs/TRUMPET_PLAN.md TP5 "The door lip
adopted".)

**About URMP's recordings.** Eastman students and University ensemble players, each part recorded
alone in a treated 9 x 6 ft booth, an AT2020 cardioid ~4 ft in front (Li et al. 2018, Fig. 4),
**playing along to a guide**: so they hardly slow down and breathe quickly. They are a reference
for a trumpeter's sound and articulation, less for phrasing (the model's phrasing is a solo
flautist's, docs/TRUMPET_PLAN.md TP5 "Pieces").

Everything before 2026-12-04 (the two-dimensional lip's renders, the soft table, why they were
brassier and snappier): docs/TRUMPET_PLAN.md TP5, "Pieces" and "Soft playing".
