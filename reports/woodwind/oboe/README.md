# The oboe: listening guide (2026-11-30)

The project's oboe is `oboe_design.main_oboe()`: a designed instrument, frozen in
`config/woodwind/oboe.json`. Its tube is the measured Strasser oboe's (Plitnik & Strong 1979),
moved by an optimizer until every note plays in tune with no warble and no dead notes. The
user chose the version with the dark reed (more lip on the blades for a darker tone). It plays
Bb3-F6: the third octave uses the Woodwind Fingering Guide's fingerings. D5 plays on the reed's
own lips, because the dark lips overblow a short tongued D5. At ff the lips open: 13 notes
take their own ff cell and 10 lighter lips (the ff embouchure, found by `oboe_design_study.py
--ff`), blended in only above mf, so pp and mf sound exactly as before. How it was designed is in
docs/WOODWIND_PLAN.md, "The designed oboe". The measured Strasser played as built (the old
oboe) is gone, code and renders.

Rendered by `scripts/oboe_design_study.py --render` and `scripts/oboe_high_notes.py`. Every
WAV is at -20 LUFS, with a `_plate` version through the EMT 140. The music is in
`../mozart_k314/`.

## Listen

| File | What it is |
|---|---|
| `vs_iowa_mf.wav` | nine notes, each twice: the real Iowa oboe, then this one |
| `vs_iowa_ff.wav` | the same at ff: Bb3 is still silent here (the one ff note that doesn't speak) |
| `chromatic_tongued.wav` | every note Bb3-C6, tongued at mf |
| `high_notes.wav` | A5 to F6 held: A5 -4, A#5 -9, B5 -3, C6 +3, C#6 +15, D6 -8, D#6 -19, E6 -1, F6 -18 c |
| `transitions_to_D5.wav` | D5 reached from eight different notes and fingerings (order in summary.json) |
| `cross_five_takes.wav` | C5 -> D5 five times, the fingers' timing drawn per take |
| `phrase_fingers.wav`, `_take2` | a phrase played by the fingers |
| `phrase_ideal_fingers.wav` | the same with ideal (simultaneous, instant) fingers |
| `phrase_crossfaded_samples.wav` | the same as single-note samples crossfaded: what a sample player would do |

## Numbers (`summary.json`)

- **Speaks:** 27 of 27 at pp (seven top notes with a pp embouchure of their own), 27 of 27
  at mf, 26 of 27 at ff (was 17, 11 of them in tune and clean), 12.9 c rms; the third octave
  speaks at ff too. Only Bb3 is silent at ff (no secure embouchure found).
- **Between mf and ff** (velocities 0.75 / 0.8 / 0.9): no note fails that played before; 26 /
  26 / 28 of 32 pass (before 26 / 25 / 21).
- **Pitch at mf:** 13.2 c rms. Worst notes: C#4 -36 c; F#4, A#4 and G5 about +20 c.
- **Tone vs Iowa** (bands rms): 9.2 dB at mf (the top two bands +10 dB), 3.9 dB at ff (the
  4.3 before counted five notes that didn't play the note).
- **Into D5 from D4** (the half-hole octave): 51 ms, through the octave-below regime the
  in-tune tube holds up (docs/WOODWIND_PLAN.md).

## `design/`

The design's history and data: `rounds.json` (every candidate and round), `tone.json`,
`high_notes.json` (the third-octave fingering search), `ff.json` (the ff embouchure's search:
every grid, pick and the checks), and plots of this tube against the
Strasser's: `tube.png` (bore and holes), `passive.png` (the tube's resonances) and
`survey.png` (every note at pp / mf / ff).
