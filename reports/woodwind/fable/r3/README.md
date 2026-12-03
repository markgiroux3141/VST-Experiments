# R3: the clarinet's clarion attack (Claude Fable 5.2, 2026-12-02)

The findings are in `docs/fable/REEDS_FINDINGS.md`, R3. Every WAV is mono at -20 LUFS, with a
`_plate` version through the EMT 140 and a spectrogram.

## What to listen to

`<phrase>_<p|mf>_main.wav` against `<phrase>_<p|mf>_attack.wav`, for the bench's
`clarion_tongued_scale`, `clarion_tongued_repeats`, `staccato_break` and `soft_entrances`.

- **main** is the main clarinet today: each tongued clarion note takes 40-120 ms from its key to
  come up to level, with a breathy, undecided start (the tongue's click, then the note growing out
  of it).
- **attack** is the same clarinet, reed and steady breath with a player's attack: the breath 15 %
  over the note's own behind the tongue and for 30 ms after it (back over 60 ms), and the tongue
  leaving the reed free within 0.5 ms. Listen for notes that speak at once, and for whether the
  overshoot reads as an accent on every note (then it is too much: `OVER` in
  `scripts/fable_clarinet_attack_demo.py`).

## Measured (tongued notes, two finger seeds)

Median (worst) time from the key until the note's fundamental stays within 10 dB of its steady
level; the tongue leaves 12 ms after the key.

| Phrase | main | attack |
|---|---|---|
| `clarion_tongued_scale` p | 64 (112) ms | 26 (72) ms |
| `clarion_tongued_scale` mf | 43 (113) ms | 24 (86) ms |
| `clarion_tongued_repeats` p | 60 (97) ms | 26 (59) ms |
| `clarion_tongued_repeats` mf | 39 (87) ms | 23 (47) ms |
| `staccato_break` p | 24 (46) ms | 19 (32) ms |
| `staccato_break` mf | 29 (50) ms | 23 (54) ms |
| `soft_entrances` p | 122 (188) ms | 35 (53) ms |
| `soft_entrances` mf | 60 (88) ms | 32 (47) ms |

The bench's pitch measure (settle) moves less, because the pitch is readable long before the
level is there: medians 23-31 ms -> 19-24 ms; `staccato_break`'s B4 after G4 (64-66 ms) is ok
(33-35 ms); one note of 166 goes the other way (`clarion_tongued_scale` mf, 55 ms).

## Files

- `demo_measures.json`: every note (`scripts/fable_clarinet_attack_demo.py`).
- `lsa.json`: each note's modes with the reed on, for the model's reed and for measured
  embouchures at players' pressures (`scripts/fable_clarinet_lsa.py`).
- `growth.json`: the time domain against that analysis (`scripts/fable_clarinet_growth.py`; its
  "grows" column takes in the release's kick: the exponential stage proper is in the findings).
