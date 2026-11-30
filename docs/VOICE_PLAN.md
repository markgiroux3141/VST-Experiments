# The human voice

2026-11-29, the user's ask after the woodwinds: model the human voice, get vowels and words,
male and female. Built the same way as the woodwinds (`docs/WOODWIND_PLAN.md`): an offline
Python sketch of the physics, one coupled system per sample, every value sourced or marked
provisional, checked against real recordings. Built in the worktree `voice` (branch `voice`),
beside the woodwinds' session on main; nothing outside `varimu/voice/`, `scripts/voice_study.py`,
`tests/test_voice.py` and this file was touched.

**Status (2026-11-30): parked by the user** after the singing experiment ("interesting, still
a ways away from a real sounding human voice, but it was a good experiment"); merged into main.
The "Open" list below is where to pick it up.

## The idea

A voice is a woodwind whose reed is the vocal folds and whose bore is reshaped while it plays.
So the same pieces as the clarinet: a self-oscillating valve (the folds) driven by the lungs'
pressure, coupled both ways to a 1D air column (the trachea below, the vocal tract above, the
nasal tract hung on the side at the velum), radiating from the lips and nostrils. What a
woodwind does with fingers on holes, a speaker does by moving the tongue, lips, jaw and velum:
the tract's area function changes continuously, and consonants are constrictions made on top
of the vowels around them. Nothing is a source-filter: the glottal flow is what the folds and
the pressures on both sides make of each other every sample, so source-tract interaction,
voicing that dies in a stop closure as the mouth fills, and noise that follows the airflow
all come out of the same equations.

## Sources

- **The vocal tract's shapes, male and female**: Story, Vorperian, Bunton & Durtschi, "An
  age-dependent vocal tract model for males and females based on anatomic measurements", JASA
  143(5), 2018 (Tables II-IV): Story's parametric model A(x) = pi/4 [Omega + q1 phi1 + q2
  phi2]^2 at 44 sections, the adult male built by PCA from MRI vowels (Story, Titze & Hoffman
  1996), the adult female derived from it by CT measurements of 10 women (VTL 15.53 vs 17.6
  cm); the ten vowels' [q1, q2]. PDF from Story's lab site (sites.arizona.edu/sapl).
- **Consonants**: Story, "A parametric model of the vocal tract area function for vowel and
  consonant simulation", JASA 117(5), 2005 (Eqs. 4-9, Tables I-II): Gaussian constrictions
  (place, area, range, skew, magnitude) multiplied onto whatever vowel is under them, fitted to
  the same speaker's MRI consonants; nasal port areas for m, n, ng.
- **The nasal tract**: Pruthi, Espy-Wilson & Story, JASA 121(6), 2007, Fig. 1 (the 1996 male
  speaker, MRI), digitized by eye.
- **The trachea and driving pressure**: Bunton & Story, JASA 125(1), 2009.
- **The vocal folds**: Ishizaka & Flanagan's two-mass model (BSTJ 51, 1972), its published
  parameters for the male; the female scaled from Titze, JASA 85, 1989 (provisional, below).
- **Yielding walls**: Sondhi & Schroeter, IEEE ASSP 35, 1987.
- **Turbulence**: at the glottis Story's law (Samlan & Story, JSLHR 54, 2011, after Titze and
  Fant); in the tract Stevens' jet scaling (JASA 50, 1971) with an obstacle (teeth) factor after
  Shadle (1985).
- **Real voices to check against**: Hillenbrand, Getty, Clark & Wheeler, "Acoustic
  characteristics of American English vowels", JASA 97(5), 1995: 45 men and 48 women saying
  heed, hid, hayed, head, had, hod, hawed, hoed, hood, who'd, hud, heard (16 kHz), with their
  measured F0, formants, durations and vowel boundaries. Hosted with Hillenbrand's permission
  on GitHub (santiagobarreda/hillenbrand_et_al_1995), downloaded to the untracked
  `real instrument samples/Hillenbrand 1995 vowels/`.

## The model (`varimu/voice/`)

- `tract.py`: the area functions (both speakers' tables as transcribed, the vowels, the
  consonants, the nasal tract and trachea).
- `sim.py`: the coupled airway (its docstring lists every element and source).
- `speech.py`: the speaker (phonemes to articulation, F0 to fold tension).
- `reference.py`: Hillenbrand's data and the measurements applied identically to recordings
  and to the model.

**The speaker** (`speech.py`) takes a phrase as IPA tokens (`"h ə l ˈoʊ"`, `ˈ` = stress,
`i:0.3` = a duration) and does what Story's TubeTalker does: the vowel substrate moves
smoothly from vowel to vowel straight through the consonants; each consonant's constriction is
switched in and out by its magnitude; the velum opens early and slowly for nasals; the glottis
abducts through voiceless sounds (for a voiceless stop it opens during the closure and peaks
at the release: aspiration); the breath builds before the phrase and falls over it; F0 has
declination, a final fall, a stress lift and a slow wander, turned into the folds' tension Q
through a table measured on the model (`f0_table`).

Voices: **male** (Story's adult male tract, Ishizaka-Flanagan folds, F0 131 Hz = Hillenbrand's
men's mean) and **female** (Story's derived adult female tract, scaled folds with a posterior
chink, F0 220 Hz = the women's mean). Cost: ~14x (male) / ~18x (female) slower than real time
in pure Python.

## Checks against reality

1. **The simulator against an independent calculation**: the airway's resonances (driven with
   white flow at a shut glottis, `sim.response`) against rigid-walled chain matrices of the
   same 44 tubes: within 1-2 % on every resonance resolved (`tests/test_voice.py`). So formant
   differences below are the shapes' and the physics', not the numerics'.
2. **The measurement against Hillenbrand's**: my LPC on their recordings lands within 5 % of
   their hand-checked formants on 88-92 % of tokens (median bias < 1 %).
3. **The vowels** (`scripts/voice_study.py hvd` -> `reports/voice/hvd/`): the airway's resonances at each vowel's middle
   against the talkers' mean formants (nothing fitted to formants):

   | | F1 | F2 | F3 | within 1 sd of the talkers (F1 / F2 / F3) |
   |---|---|---|---|---|
   | male (45 men) | 11.1 % rms | 12.0 % | 8.9 % | 6 / 7 / 7 of 12 |
   | female (48 women) | 13.7 % | 10.9 % | 10.5 % | 5 / 8 / 6 of 12 |

   The vowel space has the right shape in both voices (`vowel_space.png`). The largest misses:
   "hayed" (F2 300-500 Hz low: /e/ isn't in the MRI set, its target is my midpoint of /ɪ/ and
   /ɛ/), "had" (F2 ~200 Hz low), "who'd" (F2 ~250-300 Hz high), "hood" (F1 high, F2 low), the
   female front vowels' F1 (~15 % high). For scale: Story's own computed formants differ from
   his MRI speaker's natural speech by under 10 % for 95 % of formants, and here the target is
   93 other people. LPC on the model's sound (the measurement used on the recordings) gives the
   same picture within a few percent.
4. **Levels of [h] and of a word-final release**, rms re the vowel, against all 93 talkers:
   5 ms rms peaks (releases) and rms (the [h]):

   | | real median (IQR) | male | female |
   |---|---|---|---|
   | [h] in heed / hod / who'd | -22 to -28 dB | -8 / -24 / -15 | -15 / -26 / -17 |
   | final /d/ release, heed / hod / who'd | -10 to -19 dB | -8 / -12 / -13 | -15 / -8 / -10 |

   Fricatives (rms re the vowel, no recording to compare yet): /s/ -17 / -18 dB, /ʃ/ -15 / -15,
   /f/ -32 / -33 (male / female).

## What the build found (2026-11-29)

- **Numerics.** The woodwinds' Courant number (0.9) is too close to leapfrog's limit for a
  tract that moves: a nearly shut tubelet between two heavy joints rings at w dt ~1.8, and an
  opening velum port was pumped over the limit. Now 120 / 144 kHz (c dt / L ~0.7) and a volume
  floor for nearly shut tubelets (0.1 cm^2); the high-passed wall losses are implicit (in a
  narrow passage their coefficient exceeds 1).
- **The snaps the user heard** at the ends of the words (+19 dB over the vowel) were three
  things at once: a phrase-final /d/ held the full lung pressure (the breath only fell after
  the last phone), the release opened the tongue ~10x faster than a real one, and Story's area
  function, which doesn't conserve the tongue's volume, pumped ~500 cm^3/s out of the lips as
  the closure formed (a click before it). Fixed: the breath falls through a final obstruent,
  releases take 35 ms, the tubelets don't pump. Male releases now sit in the talkers' range.
- **Turbulence.** Story's Reynolds-number law is right at the glottis (the [h]'s glottal noise
  alone lands at the talkers' -23 dB) but can't tell a jet at the teeth from flow along a wide
  tube: in the tract it made [h] 27-41 dB too loud while /s/ was too quiet. Stevens' jet law
  (p ~ rho u^3 sqrt(A) / c) with a 20 dB obstacle advantage for jets just behind the teeth
  fixes most of it.
- **The female voice** was 18 dB weaker than the male: her folds, scaled by length, swung half
  as wide as real female folds. A shallower vibrating depth (x 0.5) puts her peak glottal area
  (0.11 cm^2) and MFDR (330 L/s^2) in Holmberg et al.'s (1988) female ranges.

## Singing (2026-11-29, the user's next step)

A sung "ah" and one original phrase (C D E G C' B A G F E D C: a rising arpeggio to the
octave, a stepwise descent; 84 bpm; male C3-C4, female C4-C5) in seven ways of going between
notes. `varimu/voice/singing.py`, `scripts/voice_sing.py` -> `reports/voice/singing/`
(README the listening guide), tests in `tests/test_voice.py`.

**The singer** controls what a singer controls: fold tension, lung pressure, adduction. The
intended pitch is turned into tension through a table measured on the model over tension and
pressure (`f0_grid`: male 79-479 Hz, female 117-736 Hz; F0 rises ~1 semitone from 600 to
1600 Pa, as in real voices), and the pressure rises with the note (x 1.4 an octave).

**The intended pitch** is Saitou, Unoki & Akagi's model of sung F0 (Speech Communication 46,
2005, fitted to real singers): the score's steps plus overshoot (13 % past the new note,
settling in ~150 ms), preparation (a dip away before the change), vibrato (5.5 Hz, +-45
cents, grown in over a quarter second) and fine fluctuation (< 10 Hz, ~20 cents).

**The techniques**: `legato` (Saitou's model), `straight` (no vibrato), `portamento` (slides
at 17 semitones/s, 120-400 ms, after Schubert & Wolfe 2013's measured portamenti), `scoop`
(each note entered 150 cents from below), `glottal` (a 35 ms glottal stop at each change: a
marcato), `aspirated` (a 45 ms [h] at each change: the coloratura "ha"), `staccato` (45 % of
each note; between, the folds pressed shut and the breath dipped).

**What it found**:
- **Intonation needs an ear.** The steady-tone table alone left notes ~27 cents off in a
  moving phrase; one rehearsal (sing it, hear the slow pitch error below 3 Hz, take it off the
  tension, sing again: `sing`'s `rehearsals`) brings the male to 12 cents.
- **Some notes can't be sung on a plain "ah".** Where a low harmonic meets a formant the
  folds lock below it or jump past it (a voice break: Titze, JASA 123, 2008): the female D4
  sang 100 cents flat both times, her C5 165 flat, the male B3 100 flat, through any amount
  of rehearsal. Predicting the bands from the formants failed (the open glottis moves them;
  they have hysteresis), so the singer **learns** them: per vowel shade a slow glide up and
  down on the coupled model (`stability_map`, cached; plain "ah" fails exactly at the female's
  62-63 and 71.8-74, the male's 58.5-58.9) and sings each note on the least-changed shade that
  holds it with room for the vibrato (`tuned_vowels`): vowel modification, which trained
  singers do (Sundberg 1987; Joliveau, Smith & Wolfe 2004).
- **Then both voices sing in tune**: each note's middle against the score (rms cents, after one
  rehearsal; trained singers typically sit within 10-20):

  | | legato | straight | portamento | scoop | glottal | aspirated | staccato | legato, plain "ah" |
  |---|---|---|---|---|---|---|---|---|
  | male | 9.7 | 3.7 | 8.2 | 14.1 | 9.4 | 11.1 | 10.4 | 20.8 |
  | female | 7.7 | 5.2 | 9.0 | 10.7 | 8.6 | 9.3 | 12.9 | 104.1 |

- **Staccato** needed the breath: with the folds only pressed (-0.03 cm^2) they kept creaking
  through the gaps; pressed firmly with the breath dipped to 30 %, the gaps are silent. And the
  rehearsal re-tunes each note on its own (a smoothed error over the take smeared staccato's
  onsets into the notes).
- Cost: the phrase (8.3 s) takes ~3 min (male) / ~4 min (female) per technique with its
  rehearsal; the stability map ~4 min per voice once.

## Open (the user's calls)

1. **Listen** (`reports/voice/README.md`): the twelve h-V-d words beside a real talker's,
   words, phrases; male and female.
2. **Brightness**: both voices are 10-15 dB too strong at 3-5 kHz against the recordings. The
   two-mass folds close along their whole length at once (male MFDR 786 L/s^2, about twice
   Holmberg's norm). Options: a zipper-like closure (a rest gap tapered along the folds' length,
   so they close progressively), or the body-cover three-mass model (Story & Titze 1995).
3. **Female breathiness**: the posterior chink is off (it starved the voice and made releases
   snap). A chink that's part of an abducting-adducting glottis model, or a smaller one with
   the release fixed another way.
4. **[h] before /i/** is still ~16 dB loud (a palatal jet and the [h]'s 790 cm^3/s); probably
   the [h]'s flow (its abduction) and the palatal source.
5. **Formant misses**: /e/ needs a target (a female or male MRI /e/, or Story 2008's 2002 set,
   which has /e/); lip protrusion and larynx height per vowel (Story's tier III) would move the
   rounded vowels; the piriform sinuses (left out) lower F1-F2 slightly.
6. **Connected speech**: prosody is a declination and a final fall; coarticulation timing is
   Story-like but untuned; durations fixed per phoneme class. Stress, rhythm and intonation
   from a text are the next layer if words should become sentences.
7. **Live**: like the woodwinds, a Rust port would make it real time (now ~14-18x slower than
   real time in Python); a keyboard could play it as a singing voice (pitch from keys, vowels
   from the mod wheel / a vowel pad).
8. **Singing**: listen (`reports/voice/singing/README.md`). Next options: other vowels (each
   needs its own stability map), a singer's formant (the ~3 kHz cluster of classical male
   voices: a narrowed epilarynx and lowered larynx in the tract), registers (chest / head:
   the two-mass folds have one mode, the body-cover model would give two), messa di voce and
   dynamics, lyrics (the speaker and the singer are the same airway: sung words are the
   speaker's articulation on the singer's pitch and breath), a keyboard playing it.
9. **Merge**: the work is in the worktree `../VST-Experiments-voice` (branch `voice`), not
   committed; CLAUDE.md gets its paragraph at merge time, after the woodwinds' session.
