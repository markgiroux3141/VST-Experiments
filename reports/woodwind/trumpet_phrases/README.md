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

**Re-rendered again 2026-12-04 with the third slide** (the warbling written C#4: the player kicks
the third slide out on it, and written D4's lip tension moved off the edge of its stable range;
docs/TRUMPET_PLAN.md TP5 "The third slide"): the study 64 of 64 (`study_nl`), the Ode 30 of 30, the
bugle 21 of 21, a different random realization of the same playing.

**Re-rendered 2026-12-04 (seventh session): the upward lip slurs fixed** (docs/TRUMPET_PLAN.md TP5
"Upward lip slurs"). Three changes to the player, nothing in the lip:

- a slurred note's lips aim at the note's own tension (past it going up) and only then settle to
  the note's intonation draw: with the draw inside the slur, an unlucky draw put the lips on the
  wrong partial (the closing leap to written G5 drew -68 c and stayed a partial low);
- on short slurred notes the lips move in 0.2 of the note, not 0.33 (the lip trill's upper notes
  now speak in time);
- every slur's lips move over 40 ms, not 65 (the notes after an upward slur were still building
  as they were measured; the slur as heard is now 31-35 ms, URMP's players 36-41).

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


## What to listen for

- **The tongued note changes** (the Ode, the bugle): quiet between notes, no click as the next note
  starts (the energy between the harmonics at a join 7-8 dB lower than before on the bench, the
  high-frequency bursts 2-5 dB smaller). Dry they may sound a little separated; listen on the plate.
- **In tune**: the Ode 30 of 30 (8.2 c rms), the bugle 21 of 21 (10.2 c), the forte bugle 21 of 21.
- **The study** (`study_nl`): **64 of 64 in tune** (was 58): the fast lip trill on written C5 / E5
  (12.5 notes a second) now reaches its upper note, and the closing leap up to written G5 lands
  (the take is a little brighter overall for it: that held G5 is the phrase's brightest note).
  The lip slurs up and down the open horn: the ascending notes as steady as the descending. Listen
  to the trill (about 7.0-7.9 s) and the last leap. `study_linear` 63 of 64 (one chromatic F#4,
  a valve slur, lands a partial high). Over six random seeds of the player 3 notes of 384 still
  miss, all valve slurs or the valve trill (were 38).
- **The tone**: fuller than the narrower door (less fundamental), brighter on top than URMP.

## Not fixed (the lip model's; options in docs/TRUMPET_PLAN.md TP5 "The lip near its threshold")

- Note endings stop in ~20-45 ms; real players fade over ~42-64 ms.
- The onset: URMP's players come in 13-17 c flat for ~40 ms and build over ~50 ms; the model is up
  in 15 ms and on pitch at once (measured cycle by cycle on both).
- The lip speaks at a quarter of a real player's threshold pressure.

## Numbers

`check.json` (`scripts/trumpet_phrase_check.py`): per take, the notes in tune, pitch rms, the
bands, and `habits` (the player's measures as the recordings were measured). The calibration:
`reports/woodwind/trumpet/player_bench/`, `reports/woodwind/trumpet/join_bench/`; Fable's checks
on the door: `reports/woodwind/trumpet/door_checks/`. Pieces played by the same player:
`reports/woodwind/trumpet_pieces/`.
