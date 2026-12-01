# Swells: dynamics within a note (2026-12-01)

Every note of the main oboe (A#3-F6, 32 notes) and the clarinet (33 notes) held 4 s through a
messa di voce, pp to ff and back (the oboe: velocity 0 -> 1 -> 0; the clarinet 0 -> 0.85 -> 0,
its pp to its ff). Re-rendered 2026-12-01 with the loudness laws (docs/WOODWIND_PLAN.md
"Loudness": the clarinet's breath per note below mf, the oboe's soft embouchure). Rendered by `scripts/woodwind_swell_study.py` on
`varimu/woodwind/dynamics.py`: while a note sounds, its breath (and on the oboe its embouchure)
follows a velocity per sample, relative to where the note started.

Each 0.2 s window is checked: does the note speak (the reed's AC over 500 Pa rms, within 50 c,
periodic: `oboe.sounding`'s criteria), its pitch, its radiated level.

## Files

| File | What's in it |
|---|---|
| `oboe_lips.wav` | D4, G4, C5, A5, C6, D6 swelling, the breath and the lips following |
| `oboe_breath.wav` | the same with the breath alone (the lips stay where pp set them) |
| `clarinet_breath.wav` | D3, G3, C4, A4, D5, F5 swelling (the clarinet sets no embouchure per dynamic) |
| `swell_map.png` | every note, window by window: green speaks, yellow aperiodic, red wrong pitch, dark silent |
| `summary.json` | the windows (velocity, result, cents, level) per note and variant |

Every WAV is at -20 LUFS (one normalization for the whole file), with a `_plate` version.

## What it found

| | Speak all the way through | Pitch drift (median) | Level pp -> ff (median) |
|---|---|---|---|
| oboe, breath and lips | 26 of 32 (was 28; C#4 the low-register flutter, older) | 18 c | **8.0 dB** (was 2.5) |
| oboe, breath only (the pp lips held to ff) | 22 of 32 | 14 c | 2.8 dB |
| clarinet | 23 of 33 (was 32) | 14 c | **13.2 dB** (was 5.0) |
| Iowa MIS recordings (pp vs ff files) | | | oboe 13 dB, clarinet 14 dB |

Since the loudness laws: the clarion's notes (B4-A#5) start a swell from pp slowly, silent in the
first window or two (0.15-0.35 s after the tongue) and fine after: their pp sits just above where they
speak tongued. The oboe's new misses are A#5 near p and E6 / F6 at 0.24 (between the pp and mp
embouchures) and D#6 at 0.51. "Breath only" now holds the soft lips up to ff, a combination no player
uses (kept for comparison). Before (2026-12-01, first round):

- **The lips matter on the oboe.** With the breath alone G#4, A4 and C5 turn aperiodic near
  ff (the reason the ff embouchure was found, now also inside a note), and the lips halve G5's
  and E5's sharp drift (28 -> 20 c, 15 -> 9 c).
- **Two ff cells break a sounding note.** They were found for notes attacked at ff: moved into
  while sounding, D4 turns aperiodic and C#4 jumps an octave earlier. They keep their lips
  (`dynamics.OBOE_HOLD_LIPS`) and follow on the breath, where D4 holds to ff. C#4 still jumps an
  octave at full ff.
- D4, F4 and D#6 already fail at their pp attack, the swell aside. The clarinet's A4 is silent
  below about 0.4 (its everyday p, 0.1-0.16, included).
- **The level hardly moves.** A crescendo is heard as tone more than loudness: 2.5 dB on the
  oboe, 5 dB on the clarinet, where real players span 13-14 dB. This is the instruments' level
  law, not the dynamics: see docs/WOODWIND_PLAN.md "Dynamics within a note" for the probes and
  the options.
