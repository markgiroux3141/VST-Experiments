# The Bb tuba played by its valves: listening guide

From `uv run --extra listen python scripts/tuba_study.py` (docs/WOODWIND_PLAN.md, "The tuba").
Every file is at -20 LUFS; `*_plate.wav` is the same through the EMT 140 plate (30 %). The sound
is the bell's radiated pressure 1 m away on its axis, with no room.

**The instrument:**
- **A BBb contrabass tuba whose bore is fitted to a real one.** No measured tuba bore is public.
  What is measured is the input impedance of a Besson BE994 (Mattéoli et al. 2022), so the
  bore is reconstructed from it. The ends are published: the Perantucci PT-50 mouthpiece's
  33 mm cup and 8.3 mm throat, and the BE994's 18.54 mm bore and 483 mm bell. The lengths and
  the expanding branch in between are fitted to all 12 measured resonances (12.3 c rms), and
  so that valves 1 and 4 lower the low resonances alike, as on a playable tuba (an
  assumption). The horn is 5.68 m long: a short leadpipe and valve section, then a long, slowly
  widening branch (`bore.png`).
- **Four plain valves** (the BE994's compensating system comes later, if wanted). Each loop is
  tuned on the input impedance: 848 / 450 / 1227 / 2021 mm for a whole tone, a semitone, a minor
  third and a fourth.
- **Lips:** Mattéoli et al.'s values for every tuba in their paper, unfitted (no measured tuba
  blowing thresholds were found). The breath follows the model's own thresholds, ~f^1.3.
- **Lip tension:** each note is aimed at the middle of the band of tensions where it speaks
  periodically (`slots.png`). The main tuning slide is pulled 22 mm, the one value tuned on
  played pitch.

Played at velocity 0.4. A tuba doesn't transpose: notes are named as they sound, Eb1 to D4.

| File | What to listen for |
|---|---|
| `vs_iowa_mf.wav` | Ten notes (F1, Bb1, C2, F2, A2, Bb2, D3, F3, Bb3, C4) at mezzo-forte. Each is a real tuba first (Iowa MIS: a Miraphone 1865U CC, a cousin, not the same horn; its recording has some hiss) and then the model, every segment at -20 LUFS (no plate). Written by `scripts/tuba_tone.py --ab`. |
| `chromatic_tongued.wav` | Every note tongued, Eb1 to D4. Hear the slow swell of each attack, and the bottom octave's sharpness (below). |
| `transitions_to_Bb2.wav` | Bb2 reached ten ways, each starting 0.35 s before the Bb2 key, in this order: from A2 (one valve up), G2 (1+2 up), F#2 (2+3 up), F2 (a lip slur up), D3 (a lip slur down), C3 (valve 1 and lips), C2 (valve 4 and lips), tongued from silence, from G2 with ideal valves, and from F2 with ideal lips. |
| `crossing_five_takes.wav` | E2 -> Eb2 five times: valve 2 comes up while valve 1 goes down. Whichever valve moves first decides the brief note in between. |
| `pedal_Bb0.wav` | The pedal Bb0 (29 Hz), off the chart: the open horn blown with the lips swept 0.8-1.1 of 29 Hz at two breaths. It doesn't speak at Bb0 (see below). |
| `phrase_fingers.wav` | A phrase: an oom-pah bass line (tongued), lip slurs on the open horn (Bb1-F2-Bb2-D3-F3 and back), a legato chromatic scale F2-F3 and back, a lip trill Bb2-D3, a valve trill Bb2-A2, and leaps down to Eb1. |
| `phrase_fingers_take2.wav` | The same keys, another take (seed 2). |
| `phrase_ideal_fingers.wav` | The same keys, every valve and the lips moving at once. |
| `phrase_crossfaded_samples.wav` | The control: each pitch recorded once from this same model and crossfaded at every slur (15 ms), as a sample player does. |

Pictures:
- `bore.png`: the measured and the model's input impedance, valves up, and the fitted bore.
- `survey.png`: every note's pitch soft and loud, next to its own resonance on the impedance
  (where the horn alone puts it).
- `slots.png`: where each note speaks over the lips' tension, and the player's target.
- `transitions_to_Bb2_pitch.png`, `transitions_to_Bb2_waveforms.png`: each arrival's pitch and
  level, and the mouthpiece pressure around the press with each valve's travel.
- A spectrogram per file.

## What was measured

**Pitch: 34 of 36 notes speak soft, 35 loud.**

| Register | Speaks (soft / loud) | Played, rms (soft / loud) | The horn's own resonances |
|---|---|---|---|
| F2-D4 | 22 / 22 | 17 c / 20 c | 32 c flat on average |
| Eb1-E2 | 12 / 13 | 70 c / 74 c, sharp (+64 / +53 on average) | in tune on average (-1 c) |

- **F2 up plays about in tune.** The horn's own resonances there are ~30 c flat, as the measured
  BE994's are (its F2 resonance is 37 c flat), and the lips lift them.
- **The bottom octave plays sharp, by ~60 c.** There the horn is in tune on average, but the
  lips pull far above it. That is the one-mode lip model's known sharpening, much stronger at the
  tuba's low lip frequencies than on the trumpet.
- **Eb1 (1+4) and E1 (2+4) barely speak.** On the impedance their resonances are 112 and 72 c
  sharp: a non-compensating 4-valve tuba's flaw, and the reason the BE994 has compensating
  loops. Nothing put it there.
- **The pedal Bb0 doesn't speak at Bb0.** It plays 230-510 c above, near the horn's first
  resonance (32.6 Hz). A real tuba's pedal is held by the upper resonances, which this lip
  doesn't find.

**Transitions, into Bb2:**

| Arrival | Settles in | Unpitched |
|---|---|---|
| One valve up | 119 ms | 0 ms |
| Two valves up | 177-180 ms | 80-82 ms |
| Valve 1 and lips (from C3) | 211 ms | 99 ms |
| Lip slur up / down | 257 / 334 ms | 77 / 61 ms |
| Valve 4 and lips (from C2) | 537 ms | 33 ms |
| Tongued from silence | 596 ms | 42 ms |
| Ideal valves / ideal lips | 147 / 263 ms | 58 / 72 ms |

The crossing (E2 -> Eb2) settles in 91-198 ms over five takes, with 13-93 ms unpitched. Each
arrival differs by its origin, as on the trumpet, but everything is slow. A change of partial,
or the tongue, lets the oscillation fall 10-25 dB, and the new one regrows slowly. Real low brass
attacks build in well under 100 ms.

**Tone, against the Iowa tuba** (`scripts/tuba_tone.py`; harmonic levels h1-h12; the recording's
bands above 1.5 kHz are its hiss at mf, so those are compared at ff only):

| | Harmonics rms (dB) | h1 vs real (dB) | ff bands rms (dB) |
|---|---|---|---|
| The build (lip Q 7) | 12.5 (mf) / 13.3 (ff) | +8.6 / +14.8 | 9.9 |
| Lip Q 15 (a preview, `--set LIP_Q=15`) | 11.3 / 11.3 | +8.3 / +14.5 | 6.4 |

- **The low notes' fundamental is far too strong.** The real tuba's F1-C2 have h1 13-29 dB under
  their strongest harmonic, with the energy around h4-h6 (~200-300 Hz). The model's C2 has h1 on
  top. This is the trumpet's problem again, larger.
- **The top notes are too pure:** C4's h2 sits 15 dB under h1; on the real tuba they're level.
- **Above 300 Hz the model's impedance peaks stand ~2x higher than the measured ones** (the real
  horn loses or radiates more there).
- **Cost:** 6.2x slower than real time in Python (a 5.7 m horn and 4.5 m of loops: 2572 nodes, 16 ports).
