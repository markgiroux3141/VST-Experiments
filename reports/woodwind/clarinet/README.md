# The Bb clarinet played by its fingers and keys: listening guide

From `uv run --extra listen python scripts/clarinet_study.py` (docs/WOODWIND_PLAN.md, "The
clarinet"). Every file is at -20 LUFS; `*_plate.wav` is the same through the EMT 140 plate
(30 %). The sound is the radiated pressure 1 m away (every open hole and the bell as
monopoles), with no room.

The instrument is a Yamaha Y250 as measured: all 24 tone holes from Moers & Kergomard 2011
(arXiv:1101.4742, Appendix A). The keywork, the bell and the pads are provisional, and one
value is tuned (the mouthpiece's volume deficit, 20.8 mm of bore). The tone is fitted to
real clarinets, the Iowa MIS anechoic recordings (docs/WOODWIND_PLAN.md "Tone"); played at
velocity 0.4 (mezzo-forte). Notes are named as written; a Bb clarinet sounds a tone lower. The range is written E3-A#5.

| File | What to listen for |
|---|---|
| `vs_iowa_mf.wav` | Nine notes (written E3 A3 D4 F#4 A4 B4 D5 F#5 A5), each a real clarinet first (Iowa, mezzo-forte, mid-note) and then the model, each segment at -20 LUFS (no plate). Written by `scripts/clarinet_tone.py --vel 0.25 --ab`. |
| `chromatic_tongued.wav` | Every fingering, tongued, E3 to A#5. The chalumeau's hollow odd harmonics, the throat notes (G4-A#4, few holes closed), the clarion over the break. |
| `transitions_to_C5.wav` | Written C5 reached six ways, in this order: from F3 (a twelfth, the register key alone), from B4 (one little-finger key), from A4 across the break (ten fingers and keys), from G5 (three fingers and a key fall), tongued from silence, from A4 with ideal fingers. Each starts 0.35 s before the C5 key. |
| `break_five_takes.wav` | The break, written A#4 -> B4, five times. Every finger and the little finger go down; only the draws change. |
| `phrase_fingers.wav` | A phrase that crosses the break: a scale G4-G5 and back, twelfths and leaps, a trill A4-B4 across the break, an arpeggio E3-G5, detached throat notes, a slur down a twelfth. |
| `phrase_fingers_take2.wav` | The same keys, another take (seed 2). |
| `phrase_ideal_fingers.wav` | The same keys, every finger and key moving at once. |
| `phrase_crossfaded_samples.wav` | The control: each pitch recorded once from this same model and crossfaded at every slur (15 ms), as a sample player does. |

Pictures: `survey.png` (every fingering's pitch, the predictions),
`transitions_to_C5_pitch.png` (pitch and level of each arrival; the -1200 c plateaus are
the tracker finding the common period of two overlapping regimes),
`transitions_to_C5_waveforms.png` (the mouthpiece pressure around the press, with each
moving pad's opening), a spectrogram per file.

## What was measured

**Tone against the Iowa recordings (mezzo-forte, nine notes):** band energies rms 7.7 dB
(the first renders: 21.8), the model still +6 / +8 / +5 dB bright in 1.5-4 / 4-8 / >8
kHz; the clarion within a few dB per harmonic, the chalumeau's h4-h8 5-20 dB rich.

**Pitch, velocity 0.4:** rms 10.2 c from equal temperament, worst 28.0 c (written E3).
The low E3 and F3 are 25-28 c flat, the throat G#4-A#4 11-19 c sharp, and the twelfth
E3 -> B4 is 14 c wide (a real clarinet's known flaw). B5 and C6 don't speak.

**Arriving at written C5 (velocity 0.4):**

| From | Settles (ms) | No pitch (ms) | Gliding (ms) |
|---|---|---|---|
| F3, register key alone | 63 | 16 | 19 |
| B4, one little-finger key | 31 | 0 | 25 |
| A4, across the break | 90 | 14 | 33 |
| G5, three fingers and a key | 54 | 16 | 36 |
| tongued from silence | 120 | 0 | 43 |
| A4, ideal fingers | 40 | 7 | 29 |

**The break, five takes:** settles in 57-100 ms, with 3-53 ms unpitched. Some takes are
clean and some aren't, decided by which pads land first. (Before the tone fit, with a
harder breath and a lighter lip, everything settled ~1.5x faster.)

**Cost:** 3.4x slower than real time in Python.
