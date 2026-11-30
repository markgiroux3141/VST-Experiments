# The voice: listening guide

docs/VOICE_PLAN.md has the model and the checks. Every file is matched to -20 LUFS; `_plate`
is the same through the EMT 140 plate. Rendered by `scripts/voice_study.py` (2026-11-29).

## hvd/ — the twelve h-V-d words (heed hid hayed head had hod hawed hoed hood who'd hud heard)

- `male_all.wav`, `female_all.wav`: the model, vowel durations from Hillenbrand et al.'s talkers.
- `real_m02_all.wav`, `real_w02_all.wav`: one real man and woman saying the same words
  (Hillenbrand 1995; 16 kHz recordings, so nothing above 8 kHz).
- `vowel_space.png`: the model's resonances against the 45 men's / 48 women's formants.
- One file per word (`male_heed.wav`, ...).

Listen for: the vowels' identity (the MRI shapes alone get ~55 % vowel identification in Story's
own listening test, Bunton & Story 2009, so expect neighbours to blur), the word endings (the
snaps you heard are fixed), the model's brightness against the real talkers (open item 2).

## words/ — eighteen words

hello, mama, no, yes, see, shoe, buy, pie, tea, key, day, go, zoo, five, nine, water, morning,
thanks: `male_all.wav` / `female_all.wav`, and one file each.

## phrases/

"we were away", "hello, how are you", "my name is voice", "a year ago", "see you soon".
