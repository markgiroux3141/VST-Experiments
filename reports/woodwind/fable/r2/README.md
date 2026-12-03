# R2: the oboe's second register (Claude Fable 5.2, 2026-12-03)

The findings are in `docs/fable/REEDS_FINDINGS.md`, R2. Every WAV is mono at -20 LUFS, with a
`_plate` version through the EMT 140 and a spectrogram.

## What to listen to

`mid_tongued_scale_<pp|mp|mf|f>_main.wav` against `..._holevisc.wav` (a tongued scale A4-A5 and
back), and `octave_slurs_*` the same way.

- **main** is the main oboe today.
- **holevisc** is the same oboe, reed and embouchures with one thing added: the viscous loss of
  the open holes' chimneys (the boundary layer's resistance the clarinet's holes already have).
  It weakens the first register's resonance that the half-hole and the octave keys leave under
  the note by 6-10 dB.

Expect a modest difference, mostly at pp: G#5 and E5 start cleanly, D5 at f does. **C#5 still
stumbles at every dynamic and D5 at pp-mf**: those are another cause (the reed starting modes
above the note; the notes blown at their threshold at pp), and the slur G4 -> G5 is unchanged.
The pitch is 2-3 c lower with the loss.

## Measured (the bench's own measure, two finger seeds)

| `mid_tongued_scale` (30 notes) | main: ok, ms in wrong regimes | holevisc |
|---|---|---|
| pp | 13, 805 ms | 19, 668 ms |
| mp | 24, 329 ms | 23, 349 ms |
| mf | 25, 508 ms | 25, 477 ms |
| f | 24, 598 ms | 26, 395 ms |

`octave_slurs`: 13-17 of 20 ok either way. The low phrases (`low_tongued`,
`low_slurred_chromatic`: no audio) do not move.

## Files

- `demo_measures.json`: every note (`scripts/fable_oboe_holevisc_demo.py`).
- `register_lsa.json`: per note at pp and mf, the note's own resonance and the one under it,
  their strength and growth rate, without and with the hole loss
  (`scripts/fable_oboe_register_lsa.py`).
