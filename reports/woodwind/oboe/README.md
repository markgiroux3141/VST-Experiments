# The oboe played by its fingers and keys: listening guide

From `uv run --extra listen python scripts/oboe_study.py` (docs/WOODWIND_PLAN.md, "The oboe").
Every file is at -20 LUFS; `*_plate.wav` is the same through the EMT 140 plate (30 %). The
sound is the radiated pressure 1 m away (every open hole and the bell as monopoles), with no
room.

The instrument is a Strasser oboe as measured by Plitnik & Strong (JASA 65, 1979): its bore
and staple, and all 20 tone holes with their pads. The fingerings are the conservatory
oboe's basic chart. Which key moves which hole is inferred (the conservatoire interlocks,
the half-hole, the two octave keys). The breath is a professional oboist's measured
pressures (Fuks & Sundberg, player Ob1, on a Marigaux conservatoire oboe), with his measured
attack behind the tongue. The double reed is Almeida et al.'s measured one (2007), with its
measured cane channel in front of the staple. The player's embouchure (where the lips sit,
how hard they press) is set per note where the note speaks most securely, and one value is
tuned (the reed's volume). Played at mf (velocity ⅔). The oboe is in C; range Bb3-C6 (C6 by
the chart's alternate fingering; G#5 doesn't speak: it plays a wrong note).

| File | What to listen for |
|---|---|
| `vs_iowa_mf.wav` | Nine notes (Bb3 D4 F4 A4 C5 E5 G5 A5 C6), each a real oboe first (Iowa MIS, a Howarth S5, mf, mid-note), then the model, each at -20 LUFS (no plate). From `scripts/oboe_tone.py --ab`. |
| `chromatic_tongued.wav` | Every note tongued, Bb3 to C6. The low notes' reedy formant, the half-hole notes (C#5-Eb5), the thumb's octave key (E5-G#5), the side key (A5-C6). |
| `transitions_to_D5.wav` | D5 reached eight ways, in this order: from D4 (the half-hole alone: an octave by one finger rolling), from C#5 (one pinky key), from C5 (the cross: the plate rolls and five fingers fall), from E5 (the thumb's octave key off), from A4, tongued from silence, from D4 with ideal fingers, from C5 with ideal fingers. Each starts 0.35 s before the D5 key. |
| `cross_five_takes.wav` | The cross, C5 -> D5, five times. Only the fingers' timing draws change. |
| `phrase_fingers.wav` | A phrase: a D major scale up and down, octave slurs by the half-hole and the thumb's key, a C5-D5 trill (the cross, twelve times), an arpeggio C4-C6, detached notes, a slur from A5 down to Bb3. |
| `phrase_fingers_take2.wav` | The same keys, another take (seed 2). |
| `phrase_ideal_fingers.wav` | The same keys, every finger and key moving at once. |
| `phrase_crossfaded_samples.wav` | The control: each pitch recorded once from this same model and crossfaded at every slur (15 ms), as a sample player does. |

Pictures:
- `survey.png`: every note's pitch at Ob1's pp / mf / ff pressures (the predictions).
- `slots.png`: where over the reed's resonance (the embouchure) each note speaks, with the
  player's choice.
- `transitions_to_D5_pitch.png`: pitch and level of each arrival.
- `transitions_to_D5_waveforms.png`: the pressure at the staple's top around the press, with
  each moving finger and key.
- A spectrogram per file.

## What was measured

These files are the second round (2026-11-29). The first round's warble on Bb3 / B3 is gone,
but the tone got brighter.

**Tone against the Iowa recordings (nine notes, nothing fitted to tone):** band energies rms
15.7 dB vs mf and 9.0 dB vs ff (the first round: 7.3 / 6.1). Every note is +15-30 dB too
bright over 4 kHz: listen for a harsher edge than the real oboe in `vs_iowa_mf.wav`.

**Periodicity:** every note is periodic at mf (the first round's Bb3 and B3 carried more
energy off the harmonic series than on it). G#5 never finds a clean embouchure and plays a
wrong note (~-580 c); G5 at pp jumps register.

**Pitch:** rms 42 c from equal temperament at mf (was 48). The low notes are 55-85 c flat,
Bb4 +56, A5 +68, A#5 +80.

**Arriving at D5 (mf):**

| From | Settles (ms) | No pitch (ms) | Gliding (ms) |
|---|---|---|---|
| D4, the half-hole alone (octave) | 29 | 0 | 28 |
| C#5, one pinky key | 17 | 0 | 18 |
| C5, the cross | 33 | 11 | 23 |
| E5, the thumb's octave key off | 20 | 1 | 20 |
| A4, half-hole and 4 fingers | 24 | 18 | 5 |
| tongued from silence | 43 | 5 | 6 |
| D4, ideal fingers | 22 | 0 | 18 |
| C5, ideal fingers | 10 | 5 | 2 |

The half-hole octave slur glides without losing a cycle. The cross with real fingers goes
unpitched for 11 ms, against 5 ms with ideal fingers.

**The cross, five takes:** settles in 25-36 ms with 12-29 ms unpitched (the first round:
41-295 ms; its slots sat in less stable regimes).

**Cost:** 3.4x slower than real time in Python.
