# R1: the oboe's low attacks (Claude Fable 5.2, 2026-12-02)

The findings are in `docs/fable/REEDS_FINDINGS.md`, R1. Every WAV is mono at -20 LUFS, with a
`_plate` version through the EMT 140 and a spectrogram (`.png`).

## What to listen to

`low_tongued_<pp|mp|mf|f>_main.wav` against `low_tongued_<...>_variant.wav`: the bench's phrase
"the low notes tongued, each three times" (A#3, B3, C4, C#4, D4, then D#4-G4). `low_held_*`: the
same notes from silence, held one second.

- **main** is the main oboe today. Listen to the first five notes (A#3-D4): each attack slides up
  to its pitch over 60-100 ms with a nasal partial on top (a mode near 4 x the note, 76 c flat,
  that starts first), and now and then a re-attack jumps an octave.
- **variant** is a demonstration, not an instrument to keep: a reed with the lips on it (2.8 kHz,
  Q 1.4, 11.5 kPa) on a tube whose upper joint is a little wider (the bell notes' second resonance
  2.02-2.03 x the first with the reed on, was 1.98), the reed opening over 2 ms as the tongue
  leaves. The same five notes should start at once, on pitch.

## Judge only A#3-D4 in the variant

- Its tuning is not redone: A#3 +23 c, B3 +10, C4 +44, C#4 -18, D4 -20.
- D#4-G4 keep the main oboe's embouchures on the changed tube, and E4 at f flips an octave there.
- A#3's level swells in over ~80 ms at pp and mf (its pitch is there from the start).
- The tone is a little different (a stiffer, more damped reed).

## Measured (the bench's own measure, A#3-D4, two finger seeds)

| Phrase | main: ok / wrong, median settle | variant: ok / wrong, median settle |
|---|---|---|
| `low_tongued` pp | 4 of 30 / 7, 67 ms | 27 of 30 / 0, 33 ms |
| `low_tongued` mp | 6 of 30 / 8, 55 ms | 25 of 30 / 5, 33 ms |
| `low_tongued` mf | 11 of 30 / 6, 71 ms | 28 of 30 / 1, 39 ms |
| `low_tongued` f | 12 of 30 / 4, 65 ms | 26 of 30 / 3, 40 ms |
| `low_held` (4 dynamics) | 9 of 40 / 2 | 38 of 40 / 0 |

"ok" is settled within 50 ms of the key (the tongue leaves at 25 ms); "wrong" is another regime
(the octave). A#3, B3 and C4 alone: 0 of 72 ok on the main oboe, 66 of 72 on the variant. The
variant's misses: C#4 at mp (5 octaves), C4 and D4 scattered.

## Files

- `demo_measures.json`: every note of every take (`scripts/fable_reed_demo.py`).
- `base.json`, `stiff1.json`, `stiff2.json`, `t1_holevisc.json`, `t3_kick.json`, `t4_volume.json`,
  `t5_open*.json`, `t6_inharm_*.json`, `t7_refine.json`: the grids behind the findings
  (`scripts/fable_oboe_lowgrid.py --name ...`; each row one note at one embouchure, its three
  attacks, its steady tone and the linear stability analysis's growth rates).
