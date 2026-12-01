# The Bb clarinet played by its fingers and keys: listening guide

From `uv run --extra listen python scripts/clarinet_study.py` (docs/WOODWIND_PLAN.md, "The
clarinet"). Every file is at -20 LUFS; `*_plate.wav` is the same through the EMT 140 plate
(30 %). The sound is the radiated pressure 1 m away (every open hole and the bell as
monopoles), with no room.

The instrument is the clarinet since 2026-11-30: a Yamaha Y250 as measured (all 24 tone holes
from Moers & Kergomard 2011, arXiv:1101.4742, Appendix A) with designed register vents, four
small vents switched by the fingering in place of the Y250's one, and the throat notes fingered
right hand down (docs/WOODWIND_PLAN.md, "Designing the register vent" and "Crossing the break").
The keywork, the bell and the pads are provisional, and one value is tuned (the mouthpiece's
volume deficit, 19.9 mm of bore). The tone is fitted to real clarinets, the Iowa MIS anechoic
recordings (docs/WOODWIND_PLAN.md "Tone"); played at velocity 0.4 (mezzo-forte). Notes are
named as written; a Bb clarinet sounds a tone lower. The range is written E3-C6.

| File | What to listen for |
|---|---|
| `vs_iowa_mf.wav` | Nine notes (written E3 A3 D4 F#4 A4 B4 D5 F#5 A5), each a real clarinet first (Iowa, mezzo-forte, mid-note) and then the model, each segment at -20 LUFS (no plate). Written by `scripts/clarinet_tone.py --vel 0.25 --ab`. |
| `chromatic_tongued.wav` | Every fingering, tongued, E3 to C6. The chalumeau's hollow odd harmonics, the throat notes (G4-A#4, few holes closed), the clarion over the break. |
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

**Tone against the Iowa recordings (mezzo-forte, nine notes, velocity 0.25):** band energies
rms 7.4 dB (the measured Y250 7.6; the first renders 21.8), the model still +6 / +6 / +4 dB
bright in 1.5-4 / 4-8 / >8 kHz; the clarion within a few dB per harmonic, the chalumeau's
h4-h8 5-20 dB rich.

**Pitch, velocity 0.4:** rms 10.4 c from equal temperament over all 33 notes, worst 29 c
(written E3; the Y250 9.9 c over the 31 that speak). The low E3 and F3 are 27-29 c flat (as
the Y250's), G5 +18 c, C6 -18 c, A4 +13 c, A#4 -13 c; the rest within 13 c.

**Arriving at written C5 (velocity 0.4).** "Settles" counts until both the pitch is within 10 c
and the level within 1 dB of the steady note; "gliding" the time with a pitch more than 10 c off.
The measured Y250 with the same engine in brackets:

| From | Settles (ms) | No pitch (ms) | Gliding (ms) |
|---|---|---|---|
| F3, register key alone | 78 (67) | 16 (17) | 3 |
| B4, one little-finger key | 83 (32) | 0 (0) | 23 |
| A4, across the break | 109 (96) | 0 (16) | 32 |
| G5, three fingers and a key | 53 (65) | 11 (16) | 15 |
| tongued from silence | 153 (124) | 0 (0) | 52 |
| A4, ideal fingers | 29 (43) | 6 (7) | 4 |

The pitch arrives as fast or faster on the designed clarinet and no arrival goes unpitched for
long; the longer settling from B4 and tongued is the level: C5's two vents let it swell for
~80-150 ms before it holds within 1 dB.

**The break, five takes:** settles in 27-125 ms, with 0-12 ms unpitched (the last Y250 study, before the
hole losses and reed B: 57-100 ms, 3-53 ms unpitched). Which pads land first still decides how clean a take is.

**Cost:** ~4x slower than real time in Python.
