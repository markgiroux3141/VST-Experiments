# Phrases that test the attacks (2026-12-02)

**Since 2026-12-03 the files are the adopted instruments'**: the clarinet on its damped reed with
the attack's overshoot, the oboe with its holes' viscous loss (docs/WOODWIND_PLAN.md "The reeds'
fixes", which has their numbers: the clarinet 447 ok / 0 wrong of 456, the slurs down across the
break no longer squeak). The "Measured" columns below are the instruments of 2026-12-02.

Short phrases written to expose one way of struggling each, on the main clarinet and the main
oboe, by `scripts/reed_phrases.py --inst clarinet|oboe` (docs/WOODWIND_PLAN.md, "Phrases that
test the attacks"). Every file is at -20 LUFS, with a `_plate` version through the EMT 140 and a
spectrogram. `measures.json` has every note's arrival (both finger seeds).

**What is measured, per note, from its key** (the mouthpiece's pitch, YIN at a 1 ms hop):
- *settle*: the first of 20 ms in a row within 30 c of the note's own steady pitch;
- *wrong*: how many of the milliseconds before that the reed sounds another regime (> 150 c off:
  the octave below, a twelfth, an octave up);
- *ok* (settled within 50 ms, the oboe's acceptance bar), *late*, *wrong* (the steady pitch is
  another note), *silent*.

For scale, the Iowa recordings' notes from silence (anechoic, measured the same way,
`reports/woodwind/clarinet/margin.json`): the clarinet's clarion at mf reaches pitch in ~6 ms from
its first sound, the throat ~27 ms, the chalumeau ~43 ms; the oboe's low notes rise from -20 to
-3 dB in 20-60 ms.

## The clarinet (`clarinet/`, dynamics p and mf)

| File | What it tests | Listen for | Measured |
|---|---|---|---|
| `break_up_slurred_*` | slurs up across the break, each pair alone | the upper note popping out, or a growl first | 47 of 48 ok, 22 ms median; G4 -> B4 at mf 51 ms |
| `break_down_slurred_*` | slurs down across the break | **a squeak up a twelfth** | **C5 -> F4, B4 -> E4, E5 -> G4 land on the lower note's twelfth (C6, B5, D6) and stay**, every take |
| `leaps_slurred_*` | wide slurs from the chalumeau into the clarion | the upper note hanging | C4 -> G5 at mf 59-72 ms, 44-55 ms in the low regime |
| `clarion_tongued_repeats_*` | four tongued eighths per clarion note | each re-attack | all ok, 23-27 ms |
| `clarion_tongued_scale_*` | a tongued clarion scale | uneven starts | all ok, 24-28 ms |
| `staccato_break_*` | staccato across the break | short notes in the wrong register | B4 after G4 64-66 ms, 40 ms low |
| `fast_slurred_break_*` | slurred 16ths through the break | bumps at A#4 / B4 | all ok, 15 ms |
| `soft_entrances_*` | clarion notes from silence, held | the time to the note | all ok, 30-31 ms |
| `swell_entrances_*` | clarion notes swelled from nothing | the note appearing late | all ok, 27 ms |
| `chalumeau_control_*` | the chalumeau tongued and slurred | the baseline | all ok, 17 ms |

The squeaks are the fingers: with every control moving at once the same slurs land (the lower
note's fundamental 13-14 dB over its third harmonic, against -61 dB with the fingers). The
register key stays open a few ms after the fingers lift, the instrument sounds the lower
fingering's twelfth, and that regime holds once the vent shuts: a student's crossing of the
break. A practised thumb (the register key shut first going down, opened last going up; a scratch
experiment, not built) cuts them from 23 of 96 slurs to 5-7; the rest hold the twelfth with no
vent open at all (docs/fable/HANDOFF_REEDS.md, R3b).

## The oboe (`oboe/`, dynamics pp, mp, mf and f)

| File | What it tests | Listen for | Measured |
|---|---|---|---|
| `low_tongued_*` | the low notes tongued three times each | **flutter after each tongue; octave flips** | A#3, B3, C4 settle in 65-140 ms at every dynamic; a 2nd or 3rd re-attack of A#3 / B3 / C4 (and C#4) jumps an octave up, ~40 c flat; D4 53-62 ms |
| `low_held_*` | the low notes from silence, held | the attack's first 200 ms | A#3 91-150 ms, B3 68-93, C4 64-104 (C4 at mp in the octave), D4 51-56 |
| `low_slurred_chromatic_*` | a slurred chromatic line through the low register | flutter on particular notes | slurred notes settle in 12 ms; only the first A#3 is slow |
| `low_swells_*` | swells on B3, C4, C#4, D4, F4 | the soft ends | B3 71 ms, C4 97-104 ms to start; D4 60 ms from mf |
| `octave_slurs_*` | octave slurs up from the low register | the upper note's arrival | G4 -> G5 lands ~670 c off at mp-f (both seeds); C4 starts in the octave at mp; D5 50 ms through the low regime |
| `mid_tongued_scale_*` | a tongued scale A4-A5 (the control) | evenness | at pp C#5 / D5 / F#5 / G#5 51-94 ms, 20-73 ms in the octave below; at mf / f C#5 and D5 79-134 ms |

The slurred line plays: the struggle is the attack (from the tongue or from silence) in the low
register and the octave-below regime in the second.
