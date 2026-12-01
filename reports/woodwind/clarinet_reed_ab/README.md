# The clarinet's reed: three choices to hear (2026-11-30)

From `scripts/clarinet_reed_ab.py`. Every file is the clarinet as it is now: the tone holes' viscous
loss adopted (docs/WOODWIND_PLAN.md, "The clarion's attacks"), K. 622 played as written. Only the reed
differs: its resonance with the lip on it and the lip's damping, both provisional values.

| Reed | Resonance / damping | What the numbers say (`scripts/clarinet_reed_fit.py`) |
|---|---|---|
| `A_today` | 2500 Hz / 9000 1/s (Q 1.75), the tone fit's firm lip | written B5 and C6 don't speak; tone 7.68 dB from the Iowa clarinet (band energies, rms) |
| `B_softer_lip` | 2500 Hz / 6000 1/s (Q 2.6) | B5 speaks (+15 c), C6 doesn't; tone 7.53 dB, the top bands 1-2 dB brighter |
| `C_lower_reed` | 2000 Hz / 4500 1/s (Q 2.8) | B5 (+12 c) and C6 (+16 c) speak; tone 9.39 dB, ~6 dB brighter at 4-8 kHz |

Every file is at -20 LUFS (the A/B files segment by segment); the passages also have a `_plate`
version through the EMT 140.

## Files, per reed

| File | What to listen for |
|---|---|
| `tone_vs_iowa_<reed>.wav` | Nine notes across the range (written E3 to A5), each the real Iowa clarinet's steady tone first, then the model's. Which reed's model sounds most like the real one, and how bright or buzzy each is. |
| `attacks_vs_iowa_<reed>.wav` | Five clarion notes (written B4, C#5, E5, F5, A5) from silence: the real note's first 0.7 s, then the model's. The model's attack is the "strange" sound: a low growl under the note for its first ~100 ms. No reed fixes it (the cause is still open); hear whether any is less bad. |
| `top_phrase_<reed>.wav` | Written G5, A5, A#5, B5, C6 tongued, then slurred E5 up to C6 and back. With `A_today` the B5 and C6 come out a low, wrong note (the regime below); with `B_softer_lip` the B5 plays; with `C_lower_reed` both play. |
| `k622_I_b57-64_<reed>.wav` | The first movement's solo theme (bars 57-64): the tone in music, and the staccato eighths' attacks in bar 58. |
| `k622_II_b43-51_<reed>.wav` | The Adagio's descent to the low register and its leaps back up (bars 43-51). |

And `k622_I_b57-64_A_today_tract.wav`: the first passage with the player's vocal tract on (the neutral
tract after Fritz & Wolfe 2005, `varimu/woodwind/tract.py`), against `k622_I_b57-64_A_today.wav`
without it. Expect little difference (a few cents, under 1 dB).

Suggested order: `tone_vs_iowa` for all three, then `top_phrase`, then the K. 622 passages; the
attack files show what is still wrong whichever reed is chosen.

**Chosen (2026-11-30): `B_softer_lip`** (the user, by ear). `air.REED_DAMPING_S` is 6000 now; the mouthpiece re-tuned (20.6 mm) and written B5 added to the chart.
