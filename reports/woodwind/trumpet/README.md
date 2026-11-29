# The Bb trumpet played by its valves: listening guide

From `uv run --extra listen python scripts/trumpet_study.py` (docs/WOODWIND_PLAN.md, "The
trumpet"). Every file is at -20 LUFS; `*_plate.wav` is the same through the EMT 140 plate
(30 %). The sound is the bell's radiated pressure 1 m away on its axis, with no room.

**The instrument:**
- **Bore:** OpenWInD's pointwise Bb trumpet, mouthpiece to bell, kept fixed. It matches a
  Bach Stradivarius' figures: an 11.64 mm bore, a 122 mm bell, a 3.65 mm throat.
- **Valves:** three pistons whose ports are circles at the bore's diameter, so half a press
  leaves both paths partly open.
- **Loops:** tuned on the input impedance to a whole tone, a semitone and a minor third. They
  add 188 / 88 / 296 mm; HyperPhysics gives 179 / 86 / 278 mm.
- **Lips:** the outward-striking "elementary" model, with Matteoli et al.'s (Velut et al.'s)
  values. Their mass per area is fitted so the thresholds match Fletcher & Tarnopolsky's
  measured 7 Pa/Hz.
- **Slide:** the main tuning slide is the one value tuned on played pitch. It sits 12.8 mm in,
  because air at 20 °C plays the measured horn ~25 c flat.
- **Lip tension:** each note is aimed at the middle of the band of tensions where it speaks
  (`slots.png`).

Played at velocity 0.4. Notes are named as written; a Bb trumpet sounds a tone lower. The
range is written F#3 to C6, and C6 doesn't speak softly.

| File | What to listen for |
|---|---|
| `vs_iowa_mf.wav` | Ten notes (written F#3, A#3, C4, E4, G4, A#4, C5, E5, G5, C6). Each is a real trumpet first (Iowa MIS, a Bach 180S37, mezzo-forte) and then the model, every segment at -20 LUFS (no plate). Written by `scripts/trumpet_tone.py --vel 0.4 --ab`. |
| `chromatic_tongued.wav` | Every note tongued, F#3 to C6. Hear the slow swell of each attack (see "What doesn't work yet"). |
| `transitions_to_G4.wav` | Written G4 reached nine ways, each starting 0.35 s before the G4 key, in this order: from F#4 (one piston up), E4 (1+2 up), D4 (1+3 up), C4 (a lip slur up), C5 (a lip slur down), A4 (pistons and lips together), tongued from silence, from E4 with ideal valves, and from C4 with ideal lips. |
| `crossing_five_takes.wav` | Written F4 -> F#4 five times: valve 1 comes up while valve 2 goes down. Whichever piston is first decides the brief note in between (E4 with both down, G4 with both up). |
| `phrase_fingers.wav` | A phrase: a tongued fanfare, lip slurs on the open horn (C4-G4-C5-E5-G5 and back), a legato chromatic scale C4-C5 and back, a lip trill C5-E5, a valve trill E5-F5, and leaps. |
| `phrase_fingers_take2.wav` | The same keys, another take (seed 2). |
| `phrase_ideal_fingers.wav` | The same keys, every piston and the lips moving at once. |
| `phrase_crossfaded_samples.wav` | The control: each pitch recorded once from this same model and crossfaded at every slur (15 ms), as a sample player does. |

**`../trumpet_q15/`, an option for you to judge:** the same transitions, takes and phrase
with the lips' quality factor at 15 instead of the published 7. Nothing is refitted (a
preview), and notes play ~10-20 c flatter. Attacks and slurs come about twice as fast, and
the tone is closer to the Iowa trumpet (see below).

Pictures:
- `survey.png`: every note's pitch; these are the predictions.
- `slots.png`: where each note speaks over the lips' tension, and the player's target.
- `transitions_to_G4_pitch.png`: the pitch and level of each arrival.
- `transitions_to_G4_waveforms.png`: the mouthpiece pressure around the press, with each
  piston's travel (1 = down; the axis says "open" in these renders).
- A spectrogram per file.

## What was measured

**Pitch (velocity 0.25):** 30 of 31 notes speak, rms 19.5 c from equal temperament, worst
+53 c. The valve combinations on the 3rd partial come out sharp, which is the flaw real
trumpets have and correct with slide triggers:

| Written | Valves | Cents |
|---|---|---|
| C#4 | 1+2+3 | +53 |
| D4 | 1+3 | +33 |
| E4 | 1+2 | +29 |
| D#4 | 2+3 | +23 |

The 8th partial (A#5, B5, C6) plays ~45 c flat, where the horn's own resonance is. Loud
low notes go 25-45 c flat.

**Tone against the Iowa recordings (mezzo-forte, ten notes, velocity 0.4):**

| | Bands rms (dB) | Bands vs real, 1.5-4 / 4-8 / >8 kHz (dB) | Harmonics rms (dB) |
|---|---|---|---|
| The build (lip Q 7) | 14.2 | -9 / -13 / +6 | 15.1 |
| Lip Q 15 (the preview) | 12.1 | -5 / -2 / +18 | 9.7 |

Two errors stand out:
- The low notes' fundamental is 15-20 dB too strong against h2-h6. On the real trumpet h1
  sits 20 dB under the peak near 1.2-1.5 kHz.
- The upper notes are too pure.

**Arriving at written G4 (velocity 0.4), the build and the Q-15 preview:**

| From | Settles (ms) | No pitch (ms) | Settles, Q 15 (ms) |
|---|---|---|---|
| F#4, one piston | 32 | 0 | 33 |
| E4, two pistons | 49 | 13 | 32 |
| D4, two pistons (1+3) | 136 | 13 | 45 |
| C4, lip slur up | 182 | 39 | 82 |
| C5, lip slur down | 313 | 0 | 136 |
| A4, pistons and lips | 161 | 23 | 92 |
| tongued from silence | 352 | 15 | 185 |
| E4, ideal valves | 35 | 12 | 26 |
| C4, ideal lips | 139 | 32 | 76 |

**Crossing pistons, five takes:** settles in 34-52 ms, with 0-18 ms unpitched (Q 15: 25-44
ms).

**Cost:** 3.1x slower than real time in Python.

## What doesn't work yet

- **The attack and the lip slurs are slow.** A new regime grows only ~13 dB per 100 ms
  from the tiny seed a tongue release leaves; a real trumpet's attack builds in tens of
  ms. Piston changes are fine: the oscillation keeps going through the half-valved middle.
  A lip slur, though, lets it collapse 15-30 dB and regrow.
- **The fundamental is too strong.** The model's transfer from the cup to 1 m is
  physically consistent. Neither the bell's spherical wavefront (1-2 dB) nor the lips' or
  breath's levels move it. So the cup pressure must be poorer in h2-h6 than a real
  player's, which points at the one-mode lip.
- **Above 8 kHz** the model is too bright. On axis that depends on the bell's beaming and
  on where Iowa's mic stood, which isn't published.
