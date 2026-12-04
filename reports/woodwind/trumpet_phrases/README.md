# Trumpet phrases: the trumpet's player

`scripts/trumpet_phrases.py`. Three passages played by the player calibrated on real trumpeters
(URMP's isolated trumpet parts and PHENICX's anechoic orchestral players; docs/TRUMPET_PLAN.md,
TP5), on the trumpet's 3D bell (heard at Iowa's microphone, 5 ft on axis). Every file is at -20
LUFS, so comparisons are loudness-matched.

**Since 2026-12-04 the trumpet plays the wider door lip** (you adopted it): one lip tension per
note for every dynamic, a breath set by loudness (mf where a real trumpeter plays it), and the
player retuned for it: the tongue stops the air 30 ms before a tongued note with the pistons moving
inside the stop, an upward lip slur firms the lips past the new note and settles, and a player's
intonation spread on the lips (docs/TRUMPET_PLAN.md TP5 "The door lip adopted").

**Each take comes twice:** `<take>.wav` dry and `<take>_plate.wav` through the EMT 140 plate (30 %
wet). Dry is how the model is judged; the plate is how it would sit in a record.

| passage | what it tests |
|---|---|
| `study_*` | tongued fanfare, lip slurs up and down the open horn, a legato chromatic scale, a lip trill, a valve trill, wide leaps |
| `ode_*` | Ode to Joy (Beethoven 9), tongued, stepwise on the valves |
| `bugle_*` | an open-horn call in the style of Taps, every note tongued |

| suffix | what it is |
|---|---|
| `_nl` | **the trumpet** (mf): the door lip with the bore's steepening |
| `_linear` | the same without the steepening (a linear bore), for reference |
| `bugle_nl_f` | the bugle call at f |
| `_iowa_samples` | the real trumpet's tone (Iowa's notes crossfaded: judge only the tone colour) |

The `*_two_d_*` files are the old (two-dimensional) lip's takes: they weren't re-rendered and can be
deleted.

## What to listen for

- **The tongued note changes** (the Ode, the bugle): quiet between notes, no click as the next note
  starts (the energy between the harmonics at a join 7-8 dB lower than before on the bench, the
  high-frequency bursts 2-5 dB smaller). Dry they may sound a little separated; listen on the plate.
- **In tune**: the Ode 30 of 30 (8.2 c rms), the bugle 21 of 21 (10.2 c), the forte bugle 21 of 21.
- **The study's faults**: 58 of 64 in tune. The fast lip trill on written C5 / E5 (12.5 notes a
  second) doesn't reach its upper note (61-89 c flat), and the closing leap up to written G5
  lands a partial low: the lips' upward slurs are the weak point (the slow lip slurs land, but
  their ascending notes waver more than the descending ones).
- **The tone**: fuller than the narrower door (less fundamental), brighter on top than URMP.

## Not fixed (the lip model's)

- Note endings stop in ~20-45 ms; real players fade over ~47 ms.
- The onset's settling: real notes take ~50-65 ms to settle; the model's horn locks the pitch at
  once.

## Numbers

`check.json` (`scripts/trumpet_phrase_check.py`): per take, the notes in tune, pitch rms, the
bands, and `habits` (the player's measures as the recordings were measured). The calibration:
`reports/woodwind/trumpet/player_bench/`, `reports/woodwind/trumpet/join_bench/`; Fable's checks
on the door: `reports/woodwind/trumpet/door_checks/`. Pieces played by the same player:
`reports/woodwind/trumpet_pieces/`.
