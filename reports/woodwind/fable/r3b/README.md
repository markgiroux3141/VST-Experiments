# R3b: the clarinet's twelfth without its vent (Claude Fable 5.2, 2026-12-03)

The findings are in `docs/fable/REEDS_FINDINGS.md`, R3b (and R3 for the attack). Every WAV is
mono at -20 LUFS, with a `_plate` version through the EMT 140 and a spectrogram.

## Listen to `*_damped_overshoot.wav` (2026-12-03, after the user's listening)

The user heard a pop at every tongued note in `*_damped_attack.wav`: it is the fast tongue
release those files have (the reed free within 0.5 ms), not the reed.
**`<phrase>_<p|mf>_damped_overshoot.wav` is the same reed and the same breath overshoot with the
engine's own 4 ms release: no pop.** That is the version proposed for the instrument
(`docs/fable/HANDOFF_REEDS_ADOPT.md`, step 1). On the bench it has 440 of 456 ok and 1 wrong
(today 440 and 11; the popping version 447 and 1): the squeaks are gone, a few tongued clarion
notes settle late, and the reed and the overshoot still have to be tuned together.

## What to listen to (the first set)

`<phrase>_<p|mf>_damped_attack.wav` here against the same phrase today in
`reports/woodwind/phrases/clarinet/<phrase>_<p|mf>.wav` (all ten bench phrases).

- **Today**: `break_down_slurred` squeaks up a twelfth on C5 -> F4, B4 -> E4, E5 -> G4.
- **Here**: the same clarinet and the same fingers (the register key still late, no practised
  thumb), with a reed at 1.8 kHz damped as lips damp one (11300 1/s: q_r 1.0, where the model's
  is 0.38) and R3's attack on every tongued note (the breath 15 % over behind the tongue, a clean
  release). The slurs down should land; the clarion should speak sooner.

**Listen to the tone as well**: a more damped reed is darker. That is the decision this reed
asks for (the model's damping was chosen by ear among three); the tone fit against the Iowa
clarinet was not rerun.

## Measured (all ten phrases, p and mf, two finger seeds: 456 notes)

| Reed | ok | wrong regime | `break_down_slurred` (48) |
|---|---|---|---|
| the model's (2.5 kHz, 6000 1/s) | 440 | 11 | 37 ok, 11 on the twelfth |
| 2.5 kHz, 12000 1/s | 444 | 5 | 41 ok, 5 |
| 2.5 kHz, 24000 1/s | 429 | 19 | 46 ok, 0 (but the top of the clarion fails) |
| 1.8 kHz, 11300 1/s | 446 | 1 | 44 ok, 0 |
| 1.8 kHz, 11300 1/s with the attack (these files) | 447 | 1 | 44 ok, 0 |

## Files

- `twelfth.json`: the growth of the fundamental and of the twelfth's mode per note and reed, and
  `break_down_slurred` over four finger seeds (`scripts/fable_clarinet_twelfth.py`).
- `bench_overshoot.json`: the whole bench with the overshoot alone, today's reed and the damped
  one (the run that wrote `*_damped_overshoot.wav`).
- `bench_all.json`: the whole bench for four reeds, without and with the attack;
  `bench_damped_attack.json`: the run that wrote these WAVs
  (`scripts/fable_clarinet_reed_bench.py`).
