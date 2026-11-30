# Singing "ah": listening guide

docs/VOICE_PLAN.md "Singing" has the model and the numbers. Rendered by `scripts/voice_sing.py`;
every file matched to -20 LUFS, `_plate` the same through the EMT 140 plate.

One original phrase, C D E G C' B A G F E D C (a rising arpeggio to the octave, then stepwise
down), 84 bpm, on /ɑ/: the male an octave below the female (C3-C4, C4-C5).

## The files

- `male_all_techniques.wav`, `female_all_techniques.wav`: the phrase in every technique, in
  this order, with a pause between: legato, straight, portamento, scoop, glottal, aspirated,
  staccato, legato_untuned.
- One file per technique (`female_portamento.wav`, ...).
- `male_pitch.png`, `female_pitch.png`: the intended pitch (grey) against what the folds
  actually sang (red), one row per technique. (Spikes at note changes and at the end are the
  pitch tracker losing the cycle at a stop or an [h], not the voice.)
- `summary.json`: per technique, how far each note's middle sat from the score (cents).

## The techniques (how the voice goes from note to note)

| | |
|---|---|
| legato | a trained classical legato: a small overshoot past each new note, a dip before it, vibrato growing in on each note (5.5 Hz, +-45 cents); measured on real singers (Saitou et al. 2005) |
| straight | the same without vibrato (early music, much pop) |
| portamento | slides between notes at 17 semitones/s, mostly before the new note (real portamenti measured by Schubert & Wolfe 2013) |
| scoop | every note entered from 150 cents below (a pop and jazz habit) |
| glottal | each new note re-attacked through a 35 ms glottal stop (marcato) |
| aspirated | each new note entered through a 45 ms [h]: the coloratura "ha-ha" run |
| staccato | short notes, the folds pressed shut and the breath dipped between |
| legato_untuned | legato on a plain "ah" without the singer's vowel shading: listen for the flat D's and top C (female) and B (male), where the folds lock onto a formant |

Listen for: whether the transitions read as the named techniques; the overshoot and
preparation in legato (most people don't hear them as such, only as "sung"); the voice break
in legato_untuned against legato; the timbre (the voices are known to be too bright above
3 kHz: VOICE_PLAN.md "Open").
