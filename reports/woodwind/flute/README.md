# The flute (2026-12-01)

docs/FLUTE_PLAN.md has the model and what these show.

## FL1: an embouchure per note (second session) — listen to these first

Regenerate with `uv run --extra listen python scripts/flute_embouchure.py --search --name
search_v2` then `--name search_v2 --ab fl1_v2_vs_iowa_mf` (~40 min on 12 cores).

- `fl1_v2_vs_iowa_mf.wav`: C4, E4, G4, A4, C5, E5, G5, A5, C6, each note **real first (Iowa
  mf, non-vibrato, anechoic), then the model** at its searched embouchure, LUFS-matched,
  1.1 s each. No convection jitter now: the noise you hear is the breath's turbulence. Listen
  for: whether the hiss is gone (it should sit near Iowa's breath noise); whether the low notes
  have a flute's octave harmonic (h2 near h1, as Iowa's C4-G4); a steady pitch with no
  vibrato (FL3); any remaining "electronic" purity in the second octave (its upper harmonics
  are still weak).
- `fl1_v1_vs_iowa_mf.wav`: the first search (a smaller grid, no level term; C4 lost its
  register in the coverage step, so its model note is not a flute note).
- `embouchure/search_v2.json`: each note's chosen cell (pressure, jet length, W / h, aim,
  the uncovered window) and its measures; `embouchure/explore_*.json`: the explorations
  (FLUTE_PLAN.md "FL1: what the search showed").

## FL0: first notes

Regenerate with `uv run --extra listen python scripts/flute_study.py --survey --ab`.

- `vs_iowa_mf.wav`: C4, E4, G4, A4, C5, E5, G5, A5, C6, each note **real first (the Iowa MIS
  flute, mf, non-vibrato, anechoic), then the model**, held at the median player's settings
  (Fletcher's pressure and jet length), each LUFS-matched. Listen for: the model's hiss over
  ~4 kHz (the jet's turbulence, too strong: +13 / +24 dB above 4 / 8 kHz), the low notes'
  weak octave harmonic (the real C4-G4 have h2 as strong as h1), the steady pitch.
- `survey.json`: every chart note's sounding pitch and level at the medians (25 of 43 in
  register, C4-C6; the third octave silent until FL1 gives it an embouchure).
- `tone_mf.json`: harmonics and bands per note, model and Iowa.
- `impedance/`: the tube against UNSW's measured impedance of the same flute
  (`impedance_bench.png`, `minima_bench.json`).
