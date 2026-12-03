# Trumpet phrases: the new player

`scripts/trumpet_phrases.py` (2026-12-03, third session). Three passages, all at -20 LUFS (so
comparisons are loudness-matched), dry, on the trumpet's 3D bell (heard at Iowa's microphone, 5 ft
on axis). New: **the `_player` takes**, the same notes played by a player calibrated on real
trumpeters (URMP's 21 isolated trumpet parts and PHENICX's anechoic orchestral players;
docs/TRUMPET_PLAN.md, TP5), beside the old player's takes.

| passage | what it tests |
|---|---|
| `study_*` | tongued fanfare, lip slurs up and down the open horn, a legato chromatic scale, a lip trill, a valve trill, wide leaps |
| `ode_*` | Ode to Joy (Beethoven 9), tongued, stepwise on the valves |
| `bugle_*` | an open-horn call in the style of Taps, every note tongued |

| suffix | what it is |
|---|---|
| `_two_d`, `_two_d_nl` | the old player (`brass.perform`), linear bore / with the steepening |
| `_two_d_player`, `_two_d_nl_player` | **the new player**, linear bore / with the steepening |
| `bugle_two_d_nl_f`, `bugle_two_d_nl_f_player` | the bugle call as a forte, old / new player |
| `_one_mode` | the 2026-11-29 lip, for reference |
| `_iowa_samples` | the real trumpet's tone (Iowa's notes crossfaded: judge only the tone colour) |

Start with **`study_two_d_nl` against `study_two_d_nl_player`**, then the bugle and the ode the
same way.

## What the new player does differently, and what to listen for

- **Notes come in on pitch, not sharp.** The old player set the lips exactly, and notes started
  at the lips' own resonance: the bugle's notes began 29-36 cents sharp. Real players come in a
  few cents flat and settle. New: within about 3 cents of pitch at the start. Listen to the
  bugle's attacks: less of a sharp "blip" at each note's start.
- **Slurs sound like slurs.** Real slurs take 35-40 ms and dip the level 2.5-3 dB; the old ones
  took 25 ms with a ~1 dB dip, a nearly clean switch. New: 33 ms with a 2.7 dB dip (the player
  eases the breath through the slur). Listen to the study's lip slurs and the chromatic run: the
  notes should join more like a player's legato.
- **An unsteady breath.** The old player's pitch and level were dead steady (0.1-0.3 cents of
  wander; real players ~4). New: a slow breath wander gives ~1-2 cents and ~0.3-0.5 dB of
  movement, half what players show (more made the steepened top hiss). Long notes swell about
  1 dB in the middle, as lyrical players do. Listen to the long notes: slightly alive rather than
  frozen.
- **Timing and attacks:** the player starts each tongued note 20 ms early so it sounds on the beat;
  the attacks themselves already matched dry professionals (6-9 ms) and are unchanged.
- **The forte bugle** (`bugle_two_d_nl_f_player`) is brighter on top than the old (16-24 kHz -25
  dB against -34): the swell pushes the loud long notes into the bore's shock regime. Tell me if
  it sounds harsh.

## Not fixed (the lip model's, not the player's)

- **Note endings** stop in ~20 ms; real players fade over ~47 ms. The model's lips buzz at nearly
  full strength until the breath falls below threshold and then stop, whatever the breath does.
- **The onset's settling**: real notes take ~50-65 ms to settle; the model's horn locks the pitch
  at once.

## Numbers

`check.json` (`scripts/trumpet_phrase_check.py`): per take, the notes in tune, pitch rms, the
bands, and `habits` (the player's measures as the recordings were measured). The real players'
figures: `reports/woodwind/trumpet/performance/summary.json`; the calibration:
`reports/woodwind/trumpet/player_bench/`.

If you prefer the new player, it becomes the trumpet's player and the old takes are deleted.
