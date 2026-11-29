# The chalumeau played by its fingers: listening guide

From `uv run --extra listen python scripts/chalumeau_transitions.py` (docs/WOODWIND_PLAN.md).
Every file is at -20 LUFS; `*_plate.wav` is the same through the EMT 140 plate (30 %).
The sound is the radiated pressure 1 m away (every open hole and the bell as monopoles),
with no room. The instrument is a single reed on a 14.6 mm cylindrical bore with seven
finger holes, tuned to D major D3-D4. Tuning is the only fitted part; every other value
is provisional. Rerendered 2026-11-29 with the clarinet's tone fixes (sqrt(f) wall losses,
gentler breath, a firm lip, little breath noise: docs/WOODWIND_PLAN.md "Tone"); played at
velocity 0.4 (mezzo-forte).

| File | What to listen for |
|---|---|
| `transitions_to_A3.wav` | The same A3, reached seven ways, in this order: from D3 (4 fingers lift), from G3 (1 finger lifts), from B3 (1 finger falls), from D4 (3 fingers fall), tongued from silence, then from D3 and from D4 with ideal fingers (all at once, in 0.3 ms). Each case starts 0.35 s before the A3 key. |
| `D3_to_A3_five_takes.wav` | The same slur five times. Only the fingers' timing draws change. |
| `phrase_fingers.wav` | A phrase (legato scale up and down, leaps, a G-A trill, three detached notes, an octave slur) played by the fingers. |
| `phrase_fingers_take2.wav` | The same keys and the same player, another take (seed 2). |
| `phrase_ideal_fingers.wav` | The same keys, every finger moving at once. |
| `phrase_crossfaded_samples.wav` | The control: each pitch recorded once from this same model and crossfaded at every slur (15 ms), as a sample player does. The same notes, without the instrument's memory. |

Pictures: `transitions_to_A3_pitch.png` (the pitch and level of each arrival), `transitions_to_A3_waveforms.png`
(the mouthpiece pressure around the key press, with each moving hole's opening), a
spectrogram per file.

## What was measured (A3, velocity 0.4)

| Arrival | Settles (ms) | No pitch (ms) | Gliding (ms) |
|---|---|---|---|
| from D3, 4 fingers lift | 13 | 8 | 6 |
| from G3, 1 finger lifts | 11 | 0 | 12 |
| from B3, 1 finger falls | 14 | 0 | 15 |
| from D4, 3 fingers fall | 18 | 11 | 8 |
| tongued from silence | 59 | 6 | 11 |
| from D3, ideal fingers | 4 | 3 | 2 |
| from D4, ideal fingers | 34 | 5 | 0 |

"Settles" means within +-10 cents and 1 dB of the held note. "No pitch" means the pitch
tracker (YIN, 16 ms frames) finds no period. "Gliding" means pitched but still moving. The
five takes of D3 -> A3 settle in 10-19 ms, with 8-9 ms of it unpitched.
