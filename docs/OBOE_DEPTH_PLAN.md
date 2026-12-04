# The oboe, taken apart and put back together (2026-12-03, a plan; O0, O1, O3 built the same day)

The clarinet's ladder ([CLARINET_DEPTH_PLAN.md](CLARINET_DEPTH_PLAN.md)) for the oboe, started from
[OBOE_DEPTH_HANDOFF.md](OBOE_DEPTH_HANDOFF.md): each part of the instrument tested alone against its
own measured reference, then on a plain tube whose answer is known, then reassembled. **Instrument
before player**: the listening player ([LISTENING_PLAYER_HANDOFF_2.md](LISTENING_PLAYER_HANDOFF_2.md))
waits behind this.

## Why

The main oboe (`oboe_design.main_oboe()`, `config/woodwind/oboe.json`) fails in its low register: C4
starts on its octave about 120 ms in and stays; C#4 slips to its octave 100-200 ms in; A#3 settles
slowly from ~40 c flat; A#3-E4 have no soft range (Iowa: mf - pp 7-9 dB on A#3-C4); A#3 breaks at ff.
No single lever is monotone for the attack (the notes are bistable). The last redesign (`law6`) was
"way worse" by ear. Known going in (docs/fable/REEDS_FINDINGS.md): the low notes are blown at gamma
0.29-0.31 of the lips' p_M, at the lipped reed's static flow maximum; with the lips on, the model's
reed loses the pressure recovery Almeida et al. measured (R4).

## The parts and their references

| Part | The model today | Alone, measure | Reality to check against |
|---|---|---|---|
| reed, quasi-static | `double_reed.py`: Almeida et al.'s k_s 1.04e10 Pa/m^2, the staple's recovery C_P 0.8 at S_c 4 mm^2, closure smoothed (S_s 0.1 S0); lips = the slit shrunk at the same stiffness (S0 = p_M / k_s, p_M 9-16 kPa per note) | steady flow vs the pressure difference, with and without lips | Almeida, Vergez & Causse 2007 (arXiv physics/0607011), Fig. 13 / 15, digitized: `data/datasheets/almeida_2007_fig13.csv`; no lipped double reed measured anywhere |
| reed, dynamic | one mode per note, 1.4-4.5 kHz, 3000-20000 1/s (Q 0.4-2.9), chosen per note for playability | its response to a driving pressure | Almeida, Vergez & Causse 2007 (Acta Acustica 93, image analysis of a played double reed; HAL, to fetch); Grothe 2014 (bassoon, no lip) |
| reed on a plain cone | the engine on any `Bore` | thresholds, onset kind, regimes, the fold | Dalmont, Gilbert & Kergomard 2000 (Acta Acustica 86, 671-684: cones subcritical, no small-amplitude oscillations); Grand, Gilbert & Laloe 1996 (Acustica 82, 137); Colinot et al. 2021 (Acta Acustica 5, 33: harmonicity and the first register) |
| staple + reed volume | a lumped volume (0.0756 cm^3, the one tuned value) + the channel as bore | the geometry alone, then on the oboe | Plitnik & Strong 1979; Almeida et al. 2007 Fig. 14 (the channel) |
| slit turbulence | none (0.3 % breath noise at the mouth) | the noise floor between harmonics | Iowa pp's floor (-27 to -31 dB) |
| lips, airway | the reed's numbers; `tract.py` exists (clarinet) | the reed alone and on the cone, per lip law | thin: see O1's options |
| the player | rules: Ob1's breath (Fuks & Sundberg 1996, Table A5), the attack's overshoot | the control signals | Fuks & Sundberg 1996 (Ob1 3.7-4.0 kPa on Bb3 at every dynamic) |

## The ladder

- **O0, the measures** (built): the whole-note audit on A#3-G4 tongued 1 s at pp / mp / mf / f / ff,
  levels against Iowa; on the instrument, per low note with its mf embouchure held: the tube's peaks,
  the linear stability analysis per gamma (`fable.reeds.modes`) and a staircase up and down (onset,
  fold, regimes). And LISTENING_PLAYER_HANDOFF_2's step 0 rerun on the recalibrated audit.
- **O1, the reed alone, quasi-static** (built): the engine's law against Almeida et al.'s measured
  curve; what each lip law does to it.
- **O2, the reed alone, dynamic**: resonance, damping, amplitude dependence, against Almeida et al.'s
  image analysis of a played reed (to fetch).
- **O3, the reed on a plain cone** (built): a frustum with the oboe's own half-angle and apex
  truncation; thresholds, onset kind, regimes, the fold; does the oboe's low-note gamma sit at a fold?
- **O4** the staple and the reed's volume as geometry; **O5** the slit's turbulence; **O6** the lips and
  the airway; **O7** the player's gestures (Fuks & Sundberg's measured breath and attacks), then the
  listening player; **O8** assembled, against the main oboe, the phrase bench, Iowa / URMP and K. 314.

A part is kept only if it moves a measure toward reality or the user prefers it by ear.

## Status (2026-12-03): O0, O1, O3 built, before the user's ear

Code: `varimu/woodwind/depth/double.py` (the double reed's static law exactly, parametrized by the
slit's area; the engine's reed lines driven with imposed pressures; lip laws; the plain cone; the
double reed on any tube through the Rust loop, the linear analysis, growth and the staircase),
`scripts/oboe_depth.py o0 | o1 | o3 [--reeds ...] | harm | probe | tone | listen` ->
`reports/woodwind/oboe_depth/` (**README.md there: numbers and the listening guide**),
`scripts/digitize_almeida_2007.py` -> `data/datasheets/almeida_2007_fig13.csv` (+ provenance), tests
`tests/test_oboe_depth.py` (7). **Nothing in `double_reed.py`, `oboe_design.py`, `air.py` or the Rust
loop changed**: experiments set `double_reed`'s module constants in a context manager
(`double.engine_double`) or around a run (k_s); no oboe cache moved. The Rust loop equals the
Python reference to the bit on the cone with every variant reed (the test).

### O0, the baseline

- **The audit** (A#3-G4 x pp-ff, 3 seeds; a single tongued note is the same on every seed, only the
  fingers are seeded): 16 of 150 faulted = A#3 mp and f (range: the slow flat settle), A#3 ff (break),
  C4 mp (break to the octave), C4 pp (range), and F4 mp once (aperiodic). Levels: mf - pp 0.0-0.1 dB on
  A#3-C#4 (Iowa 7.4 / 9.0 / 7.7 on A#3 / B3 / C4; Iowa's pp C#4-B4 are misnamed, see WOODWIND_PLAN.md
  "The second pass"), 3.8-5.7 dB on D4-G4; ff - mf 0.1-1.4 dB (Iowa 3-5).
- **The depth measures on the instrument** (mf embouchure held; LSA = the linear analysis):
  | note | breath gamma | flow max gamma | first register's LSA threshold | the first mode to grow (LSA) | staircase up | fold (down) | f2/f1 | Z1/Z2 |
  |---|---|---|---|---|---|---|---|---|
  | A#3 | 0.294 | 0.299 | 0.393 | 899 Hz at 0.26 | 0.28 on a 3.7x regime, first from 0.29 | 0.27 (octave above 0.31) | 1.992 | -4.2 dB |
  | B3 | 0.297 | 0.299 | 0.387 | 955 Hz at 0.25 | 0.26 (3.8x) | 0.22 | 2.001 | -4.4 |
  | C4 | 0.300 | 0.299 | 0.375 | 1013 Hz at 0.24 | 0.25 (3.8x) | 0.21 | 2.000 | -4.2 |
  | C#4 | 0.246 | 0.270 | 0.348 | 1385 Hz at 0.23 | 0.24 (5x) | 0.17 (octave above 0.22) | 1.998 | -4.1 |
  | D4 | 0.306 | 0.273 | 0.346 | 1146 Hz at 0.22 | 0.24 (3.8x) | 0.19 | 2.001 | -3.8 |
  | E4 | 0.318 | 0.259 | 0.333 | 1003 Hz at 0.28 | 0.30 (first) | 0.21 | 2.007 | -3.3 |
  | G4 | 0.270 | 0.257 | 0.299 | 1149 Hz at 0.25 | 0.26 (twelfth) | 0.19 | 2.054 | -3.0 |

  Every low note is blown **under its own first-register threshold** (by 0.03-0.10 in gamma) and lives
  on a subcritical branch. The oscillation is born on a resonance 3.7-5 x the note, which the lightly
  damped reed (A#3-C4: 1397 Hz, Q 2.9) destabilizes first, and falls into the first register. The
  first register's window is narrow and capped: A#3 plays it between 0.27 and 0.30 on the way down and
  its octave above 0.31 (its ff breath, 0.313, is past the cap: the ff break); C#4 has its octave
  coexisting from 0.22 up, its breath 0.246 inside that window (the slip).
- **Step 0** (the player study rerun on the recalibrated audit; WOODWIND_PLAN.md "The second pass"):
  open loop, the main oboe 123 of 816 notes faulted (24 breaks, 99 range) as before, the old
  "near octave" calls gone; `law6` 187 (69 breaks, was 26): the audit now sees what the user heard.
  The `players` comparison (Python reference, the seven phrases x pp-f x seeds 1-2) reproduces its table
  exactly in faulted notes (open 99, the muscles' motion 112, pitch 117, rescue 112, both 117) and notes
  with a break; time off the note within 0.1-0.4 points (rescue 1.0 -> 1.1 % of the notes' time); only the
  old "near octave" calls (10-11 a strategy) are gone. The rescued C4s still crack 0.14-0.17 s
  (`listen`, re-rendered). The player study's conclusions stand on the recalibrated audit.

### O1, the reed alone

- **The digitization**: Fig. 13's 1137 markers (the run's order: rising to the largest pressure, then
  falling) and the paper's fitted curves; label fits within 0.002 kPa / 0.0001 l/s. Measured maximum
  0.311 l/s at ~7.6 kPa rising (p_M / 4.6), 0.248 at ~6 kPa falling.
- **The engine's law is Almeida et al.'s**: without the closure's smoothing it reproduces their Fig. 15
  curves to 0.004 l/s rms (the digitization's level); the elementary model their Fig. 13 to 0.003. On
  the markers the engine's law (with its smoothing) is closer than the elementary model: rms 0.016 vs
  0.021 l/s rising, 0.015 vs 0.035 falling. The dynamic reed on a slow ramp is the static law to 7e-6.
- **Where the measured reed departs from the law**: it closes gradually, not linearly (normalized flow
  at 3x the maximum's pressure ~0.6 against the engine's law's 0.44 without lips, 0.15 with today's), and never seals (a residual ~0.025 l/s,
  8-9 % of the maximum, from 35 kPa up; their Fig. 9-10: "very hard to completely close the reed").
  The double reed's counterpart of the clarinet's roll; not modelled.
- **What lips do** (no measurement exists: "artificial lips ... were not used", their Sec. II.C). The
  recovery is C_P (S / S_c)^2 of the slit's pressure drop, so it scales with the opening squared. The
  lip laws, each at the note's p_M (`double.lipped`):
  | law | S0 at 13 kPa | k_s | flow max at | A#3 / C4 breath over the max | C#4 | static flow at C4 mf's breath |
  |---|---|---|---|---|---|---|
  | `shrink` (today: the slit closed at the reed's stiffness) | 1.25 mm^2 | 1.04e10 | p_M / 3.35 | 0.98 / 1.00 | 0.91 | 0.062 l/s |
  | `open2` (the slit at "around 2 mm^2", their Sec. III.B.1) | 2.0 | 6.5e9 | p_M / 3.51 | 1.03 / 1.05 | 0.93 | 0.099 |
  | `free` (the measured reed's own 3.37 mm^2) | 3.37 | 3.86e9 | p_M / 4.10 | 1.21 / 1.23 | 1.03 | 0.164 |
  | `scaled_sc` (today's opening, S_c scaled with it: the measured shape; an analysis device) | 1.25 | 1.04e10 | p_M / 4.10 | 1.21 / 1.23 | 1.03 | 0.061 |

  With today's lips A#3 and C#4 are blown at or below the static flow maximum (a positive conductance:
  no negative resistance at all), C4 exactly at it. Real flows can't yet settle the laws: UNSW says
  only "0.1 to 1 L/s ... maybe a bit lower for oboes playing softly"; Bouhuys 1964 is walled.

### O3, the reed on a plain cone

The main oboe's bore from the staple's end to the bell (75-545 mm) is one cone within 0.07 mm rms:
half-angle 0.76 deg, apex 73 mm above the reed's tip (truncation 0.11 of the length). The frustum alone
(`plain`, 0.653 m, no holes, no bell): f1 231 Hz (A#3's region), f2/f1 2.017, the first peak 4.1 dB
*under* the second, as Benade measured on the Strasser (4-5 dB). Its missing apex holds 0.072 cm^3, the
reed's 0.0756: with the reed's volume (`reed`) the resonances are harmonic (f2/f1 2.0005). The reed is
the main oboe's A#3 at mf (p_M 13 kPa, 1397 Hz, 3000 1/s, smoothing 0.1) under each lip law.

- **The theory holds on the cone**: with a near-massless elementary reed the linear analysis's
  threshold equals the quasi-static first-peak threshold exactly (0.450 / 0.444), and the onset's kind
  follows the harmonicity: direct on the stretched plain cone (a tiny oscillation at 0.41), inverse on the
  harmonic one (born at 0.40, held down to a fold at 0.18): Dalmont, Gilbert & Kergomard 2000's
  subcritical cone, Colinot et al. 2021's harmonicity.
- **The reeds on the cones** (`plain` f2/f1 2.017 | `reed` 2.0005; the first register's strong
  branch is its steps with a1 > 0.1 p_M; "range" its amplitude from the fold up; `first_window`):
  | reed | flow max | first register's threshold (LSA) | first mode to grow (LSA) | strong first register, way down: plain / harmonic | range plain / harmonic | at the breath (0.29-0.31), way down: plain / harmonic |
  |---|---|---|---|---|---|---|
  | today | 0.299 | **0.408 / 0.402** | 1110 / 885 Hz at 0.23 / 0.26 | 0.19-0.27 / 0.20-0.26 | 4.8 / 2.5 dB | the 5x regime / first, weak (a1 0.07) |
  | `open2` | 0.285 | 0.347 / 0.343 | | 0.16-0.36 / 0.17-0.24 | 6.9 / 3.3 | first, weak / other |
  | `kept` (`scaled_sc`) | 0.244 | 0.371 / 0.363 | 1118 / 1095 Hz at 0.16 / 0.17 | 0.14-0.25 / 0.15-0.19 | 6.0 / 2.2 | |
  | `free` | 0.244 | **0.276 / 0.274** | 1063 / 844 Hz at 0.18 / 0.19 | **0.15-0.55** / 0.18-0.30 | **12.8** / 4.2 | first / first, other from 0.31 |
  | elementary | 0.333 | 0.440 / 0.434 | 1106 / 883 Hz at 0.27 / 0.29 | 0.21-0.29 / 0.22-0.29 | 5.8 / 2.5 | |

  (Every row is inverse: it holds below its threshold down to the fold. "The 5x regime": the cone's 5th
  resonance, ~1.15 kHz, which a reed resonating at 1397 Hz with Q 2.9 drives.)
- **The cone's harmonicity** (`harm`: the reed's volume 0-0.11 cm^3 steps f2/f1 from 2.017 to 1.992;
  `o3/harmonicity.json`, `.png`). With the measured opening (`free`) the first register runs from the fold
  (0.15-0.17) through the whole staircase (to 0.55) while f2/f1 >= 2.009, with 6.5-12.8 dB of range; at
  f2/f1 <= 2.004 it is **capped at gamma 0.29-0.32** (a weak regime at 0.85-0.9 f1 takes over, then the
  octave), with 3-4.6 dB. With today's reed no harmonicity helps: on the stretched cones the 5x regime
  holds the breath on the way down, on the harmonic ones the first register there is weak (a1 0.07),
  its strong branch ending at 0.24-0.28. Colinot et al. 2021 (abstract): a slightly positive
  inharmonicity gives the first register over the widest range, a perfectly harmonic resonator less.
  The main oboe's A#3-D4 are at 1.992-2.001 (the design fit aims the second harmonic at a resonance
  exactly: the cure for the old warble at 2.09-2.10; REEDS_FINDINGS.md's correction found the window
  between "octave" and "warble" narrower than 2.02).
- **The answer to O3's question.** On a plain cone the reed with today's lips, blown at the oboe's
  low-note gamma (0.29-0.31), sits **0.1 under its own first-register threshold**: a note there exists
  only on the subcritical branch, reached through a high mode the reed destabilizes first, and competes
  with that mode's regime. Not at the fold on the cone (0.19-0.20); on the oboe the tube lifts A#3's fold
  to 0.27, right under its breath. So two causes, each shown on a plain cone: **the reed and lips** put
  the low notes under threshold (any cone, any harmonicity), and **an exactly harmonic tube** caps the
  first register at the breath (even for a reed above threshold). Only a reed that keeps the measured
  opening puts the breath above threshold, and with a tube stretched 0.5-0.9 % it gives the first
  register a soft range beyond Iowa's 7-9 dB.
- **The probe on the instrument** (only k_s changed, so S0 under the lips is the law's; cells, tube and
  breath today's; A#3-D4 x pp-ff x 3 seeds; `probe`, `tone`):
  | law | faulted of 75 | where | flow at mf | pitch at mf | tone vs Iowa mf (A#3-C4), bands rms / over 4 kHz |
  |---|---|---|---|---|---|
  | today | 15 | A#3 mp / f / ff, C4 pp / mp | 0.036-0.049 l/s | -3 to -15 c | 11.7 dB / +16 dB |
  | `open2` | 6 | C#4 f / ff (breaks) | 0.053-0.062 | -13 to -35 c | 14.1 / +19 |
  | `free` | 6 | A#3 f / ff (breaks, aperiodic) | 0.078-0.091 | -30 to -68 c | 16.3 / +22 |

  mf - pp stays ~0 on A#3-C#4 under every law: Ob1's breath barely changes with dynamic there, so the
  soft range is the lips' (O6 / O7), not the reed law's.

### The user's ear on the listening set (2026-12-03)

Labels verbatim in `reports/woodwind/oboe_depth/listen/user_labels.json`. What they say about O3:
- **The harmonicity result holds by ear.** `cone_plain_swell_free` (the measured opening on the stretched
  cone, f2/f1 2.017): "plays the note consistently", a slight squeak at the start: the only clean cone take.
  The same reed on the exactly harmonic cone (`cone_reed_swell_free`): "a short squeak, then warbles
  throughout". The harmonic cone's cap is a **warble** (a quasi-periodic beating, 4.5 s of it read from the
  audio), not "a weaker regime" as the staircase's ratio test called it.
- **Today's reed** on the plain cone squeaks on its 5th-harmonic regime (~1.12 kHz) for 5 s, then drops to
  the tone, as predicted. On the harmonic cone it goes squeak, warble, octave ("a higher tone"), then a
  note with a weak fundamental. The ear called both the cone's octave regime and that weak-fundamental note
  "intermediate" / "in-between": h1 14-20 dB under h2 sounds between the note and its octave.
- **At the oboe's low-note breath** (the attacks, gamma 0.29-0.305) no reed plays a clean note on the
  harmonic cone: today warbles then plays the in-between tone, `kept` the in-between tone, `free` warbles.
- **On the instrument**, `open2` (2 mm^2) was heard clean on all three notes at mp and ff (one seed; the
  probe's C#4 f / ff breaks didn't show); `free` warbles on A#3 ff; today's lips: A#3 ff and C4 mp flip to the
  octave, A#3 mp is slow (a 60 c scoop over 0.15 s), C#4 mp starts with a slight squeak.

So the ear points at Option 1 with `open2`, and at the stretched tube (the only clean cone take).

### Reading the ear from the audio (2026-12-03)

The user asked for a general way to tell a squeak, flutter and a weird in-between note from the audio, good
enough to iterate on alone, the ear the final check (not an exact match of the labels).
`varimu/woodwind/describe.py` reads a note into those words (its docstring: what each word is, its sources
and numbers); `scripts/sound_describe.py [DIR] [--plots]` reads a folder against its `user_labels.json`
(-> `DIR/describe/`: a json and a spectrogram per file with the words under it), `--real` the held-out
check; `tests/test_woodwind_describe.py`. What it reads:
- **octave / twelfth**: the audit's labels; plus Hermes' (1988) subharmonic summation for an upper
  harmonic's own series carrying the sound (**squeak**: the cone's 5x regime scores 1.6-1.75, octaves
  1.15-1.42, every note heard as fine <= 0.93);
- **warble** (flutter): energy between the harmonics over 0.3 s windows, -25 dB or more re the series and
  tonal (99th percentile 20 dB over the median: breath noise is flat), bands widened by a glide;
- **in-between**: the fundamental 10 dB or more under the 2nd harmonic, up to A4 (Iowa's low notes keep it
  within 9 dB; the cone's in-between tones 14-20 dB under);
- **onset** hints: an onset squeak (a tonal rough onset of 0.1 s or more) and slow (over 0.15 s, past a
  real player's mf / ff 0.05-0.10 s; the user heard 0.08-0.11 s as slow next to faster notes, so
  `speaks_s` is reported for that comparison).

Agreement: 28 of 36 labelled stretches (the misses: the kept attacks' 70-140 ms octave start, which "halfway
between squeak and the expected note" may include; two onsets heard as slow at 0.08 s; a slight squeak at
0.11 s read as nothing). Held out: Iowa's A#3-A4 read clean on 27 of 35 notes (the 8 are onset hints:
breathy pp onsets, short tongued transients), C5-B5 on 34 of 42; `low_held_f_reedlaw` 5 of 7 (D4's octave
found; A#3's semitone-low start read as an onset squeak). URMP (room recordings) can't referee the
in-between and warble readings: its room shapes the fundamental and fills the gaps between the harmonics.
Robust: the words read on a note's body. Hints: the onset words.

### Option 1, worked (2026-12-03, the user: "let's just start slogging through this")

`scripts/oboe_option1.py` (`screen`, `opening`, `converge`, `lips`, `phrases`) -> `reports/woodwind/oboe/
option1/`; listening `reports/woodwind/oboe_depth/option1_listen/` (README). Built, off by default:
`ReedControls.k_s_pa_m2` (the reed's stiffness per sample, both engines, Rust within 1e-9 of the
reference: `tests/test_reed_rust.py`), `double_reed.perform(..., reed_ks=)`, `Oboe.reed_open_m2` /
`Oboe.reed_opens` (per note; a config's `reed.open_m2` / `reed.opens`).
- **`open2` on every note is worse** (the screen: every chart note pp-ff x 2 seeds): low register 12 of 120
  takes faulted (today 11), high 62 of 200 (today 8), the high notes 40-90 c flat. The probe had only
  looked at A#3-D4; above them today's opening is 0.87-1.06 mm^2, so 2 mm^2 nearly doubles it.
- **Per note** (`opening`: each note's opening x 0.8-2.0 with its embouchure held; a note clean today
  keeps it, the others take the factor whose neighbours are clean too): A#3, C4, F4, G#4 x1.4; C#4, C#5
  x1.8; A4, D#5, F5 x1.2; D5, D#6 x0.8. A player opening the reed for the low notes and pinching it for
  the high ones. Screened on 3 seeds (the third held out of the choice): low **0 of 180** faulted, no
  fault words (today 16, with octave flips, squeaks, in-between tones); high 3 of 300 (today 12). Cost:
  the opened notes 8-22 c flat.
- **The tube re-fit doesn't take it** (`converge`, the reed-law study's loop): the low notes come into
  tune but A#5 / B5 go 30 c flat and E4 silent; moving only the opened notes' targets, two notes still go
  silent and the fit stalls. The main tube's embouchures were searched on it.
- **The lips take it** (`lips`: the reed's resonance, the player's intonation; ratio from a measured
  slope, +-15 %, notes within 5 c left alone): A#3 -14 -> -6 c, C4 -12 -> -2, C#5 -9 -> -2, D#5 +6 -> -1;
  C#4, F4, G#4 stay 12-18 c flat at the cap. Low still 0 of 180 faulted (A4's 2.8 c, tuned, broke its f /
  ff: left). Low mf 9.6 c rms (today 7.6), tone vs Iowa mf 12.1 dB (10.8: ~1.3 dB brighter over 4 kHz),
  mf - pp 4.6 dB (5.0; Iowa 10.8).
- **The phrase bench** (688 notes, 2 seeds, audit + describer): today 151 bad, the candidate **83**
  (breaks 34 -> 12, squeaks 48 -> 17; low held 15 -> 2, low tongued 95 -> 61, slurred chromatic 8 -> 0).
  Left in both: short tongued low notes scooping > 30 c (the audit's `range` on 0.3 s notes), D#4 / E4
  pp near the twelfth, D5's below-regime blips, and **G4 -> G5 landing on D5** (1.5 x G4) at mp-f: a tube
  fault, today's too.
- **Adopted (2026-12-03, the user: "if candidate is a better design that will get us further let's go
  with it")**: `config/woodwind/oboe.json`'s `reed.opens`. The user heard `low_tongued`'s second note
  warble at mf and pp: A#3 re-attacked 45 ms after a note lands on a regime ~110 c flat (on pitch or flat
  by chance and opening, `retongue`); the describer had no word for it, now **off-pitch** (against the
  same note's other attacks in the take: alone, an 82 c flat A#3 was heard as "consistent"). A#3 opened
  again x1.4 (2.45 mm^2): 1 of 36 re-attacks bad (was 14 of 24 by the first candidate's opening); its
  lips can't pull it up (more resonance brings the flat regime back), so it plays ~20 c flat. The whole
  bench: 70 bad of 688 (the old main 151); single low notes still 0 of 180. The old main's comparison
  renders deleted.
- **A#3 has no dynamics**: Ob1's breath is the same at pp and mf there and it has no soft embouchure, so
  its pp is its mf to the sample (the phrase bench's pp and mf A#3 identical). The soft range's start.
- Left: short tongued notes scooping (B3, C4; both oboes; the ear's call), D#4 / E4 pp near the twelfth,
  D5's blips, G4 -> G5 on D5 (the tube), the low register's tuning (12.7 c rms at mf; A#3 -20, C#4 / F4 /
  G#4 12-18 flat), ~1.3 dB brighter over 4 kHz.

**Next, the soft range** (O6 / O7, from an oboist's teaching: Aaron Broy, principal oboe of the
Saskatoon Symphony, a YouTube lesson on soft dynamics, summarized by the user 2026-12-03; URL not
kept): soft playing keeps the air fast (the mouth pressure up; Fuks & Sundberg also measure it nearly
constant across dynamics) and the embouchure limits the air: the lips roll in and cushion the reed from
the mouth's corners, not by biting. In the model: at pp a smaller reed opening (`reed_opens` per
dynamic) and more lip damping with the breath held, where today's soft layer lowers the breath. The
mf - pp gap (4.6 against Iowa's 10.8 dB) is the target.

### The pivot: the reed and mouth in depth (2026-12-03, the user's decision)

The main oboe is far too bright (+13-15 dB over Iowa above 4 kHz at mf) and leans on per-note patches;
the user: simulate the reed and mouth at least as deeply as the clarinet's, where the magic may be.
The ladder (sensitivity check, the closure, the channel and staple, the reed's dynamics, the lips,
turbulence at the slit, the airway, then re-search the embouchures) and everything a fresh session needs:
[OBOE_REED_PHYSICS_HANDOFF.md](OBOE_REED_PHYSICS_HANDOFF.md). The options below predate it.

### The reed physics, step 0: where the brightness comes from (2026-12-03/04)

`scripts/oboe_reed_physics.py s0 | s0-listen` -> `reports/woodwind/oboe_reed/` (README: the table, the
listening guide). Eight notes A#3-E5 at mf and ff, one existing reed value changed at a time:
- **The closure's sharpness moves the top by many dB** (its smoothing x3: -7 dB at 4-8 kHz, -13 at
  8-16 kHz, but 10 of 16 takes faulted); the staple's recovery (C_P 0), the lips' damping (x2, x4) and
  breath noise move nothing; the reed's resonance x0.7 -1.4 / -4 dB; a leak of the measured size (5 %
  of S0) 0.3 dB, 20 % 0.6-3 dB.
- **The model's mf is an ff.** Iowa's oboe is 5-16 dB brighter over 4 kHz at ff than at mf; the model's
  mouthpiece spectrum is the same at both (gamma 0.30 -> 0.32, the reed closed ~12 % of the period at
  both: the cone's Helmholtz-like motion, the closed share ~ the truncation 0.11). About 9 of the +13.5 dB
  at mf is this; the rest, +4 / +7 dB at ff, bounds what radiation (monopoles abeam vs a KM 84 at 5 ft),
  the listener's place or the closure could add. Radiation can't depend on level.
- **The measured closure won't supply it**: Fig. 13's markers inverted for the slit's area (C_P 0.8, S_c
  4 mm^2) close linearly to ~0.4 mm^2 (12 % of S0), then hold a floor of 0.09-0.10 mm^2 (~3 % of S0) to
  47 kPa: about as sharp as today's smoothing (0.1 S0), and a leak that size does nothing to the tone.
  So step 1 (the closure) is not where the brightness lives; what makes a real oboe darker at mf with the
  breath nearly constant (Fuks & Sundberg) has to be the reed's motion and the lips (steps 3-4), i.e.
  how far and how sharply the played reed closes at each dynamic. The reference for that is Almeida et
  al.'s image analysis of a played reed (hal-00109075, or Almeida's 2006 thesis): walled. The user
  tried both (2026-12-04): HAL had nothing to download, the thesis is paywalled; work without them.

### The reed physics, step 1: the measured closure (2026-12-04, built behind a switch, off)

The user's call: build it for completeness. `double_reed.SIDE_SHARE` / `SIDE_STIFFNESS` (0 = off, bit for
bit; both engines, Rust within 1e-9: `tests/test_reed_rust.py`), `use_measured_closure()`,
`$VARIMU_OBOE_CLOSURE=measured`; `depth.double`'s `static_curve`, `flow_at`, `drive` know it
(`tests/test_oboe_depth.py`). Two slits in parallel: the tip's (the oscillator, at rest (1 - share) S0)
and the sides' (a share of S0 closing quasi-statically at their own stiffness; a tongue shuts both).
Fit (`scripts/oboe_reed_physics.py s1`): the sides' stiffness 29.7 x k_s from the markers' area declining
past p_M alone, then share 0.078 and the tip's smoothing 0.0655 (today's provisional 0.1) on the rising
branch: flow rms 0.016 l/s (today 0.018), near closing 0.011 (0.025); the falling branch held out 0.010
(0.018), near closing 0.006; the leak past p_M 0.033 / 0.023 l/s against the measured 0.028 / 0.024
(today's law seals). On the plain cone (`s1-cone`): thresholds 0.009 lower, windows the same, the source's
spectrum at a given regime unchanged; at gamma 0.29 the attacks land on the 5x regime or a weak first.
On the instrument (`oboe_option1.py screen`, 3 seeds; README in `reports/woodwind/oboe_reed/`): with
today's embouchure cells 48 of 480 takes faulted (today 3), 21 soft takes near silent (6), 1-3 dB darker
over 4 kHz where the cells smooth most, mf - pp of the speaking notes 6.7 dB (5.7); with every smoothing
cell at the fitted 0.0655 (the patches removed) 95 faulted and 2-5 dB *brighter*. The phrase bench: 96 of
688 notes bad (today 70; breaks 12 -> 21, squeaks 17 -> 27). The user's ear (2026-12-04): "not much difference
except that I hear some bad notes with closure" (A#3 ff off, a couple of others): as predicted; it stays off.
So the per-note smoothing cells (0.3-1.0 x S0) are patches darkening the instrument, and the real reed's
closure is no rounder than 0.07 x S0: what they stand in for is in the reed's motion or the lips (steps 3-4).
Listening in `reports/woodwind/oboe_reed/s1_listen/`.
[DIFFERENTIABLE_TUNING_PLAN.md](DIFFERENTIABLE_TUNING_PLAN.md) (regime maps by harmonic balance) is slotted into
step 7 (the handoff's ladder).

### The reed physics, step 2: the channel and the staple (2026-12-04, probes; nothing built)

`scripts/oboe_reed_physics.py s0 --name s2_probe | s2_channel | s2_slit`, `s2-listen` (README in
`reports/woodwind/oboe_reed/`). Vergez et al. 2003 (the aerodynamic loss from geometry) is walled, and
Almeida et al. 2007's measured recovery, already in the engine, is its successor and moves nothing (step 0):
not rebuilt. The channel's flat walls (up to 2.5x a round duct's losses): <= 0.9 dB. **The reed's lumped
volume (0.0756 cm^3, tuned on pitch) is today's darkener**: without it +11 / +13 dB over 4 / 8 kHz at mf;
the blades' swept flow at the same compliance (its physical form) +12 / +26 dB; the slit's air inertia
(unsteady Bernoulli, l 1-4 mm) +5-11 dB and more faults. Every physical addition so far brightens; the
model's darkness comes from the lump and the smoothing cells, both patches. The missing darkener is
level-dependent and at the reed: its motion and the lips (steps 3-4).

### The reed physics, step 3's reference: a played reed measured, and the radiation (2026-12-04)

The user found Vergez, Almeida, Causse & Rodet 2003 (the preprint) and Almeida et al.'s ISMSA 2002 paper
(HAL hal-01161426); digitized by `scripts/digitize_double_reed_motion.py` ->
`data/datasheets/almeida_2002_fig10.csv` (a played reed's opening over time, free and "bitten" by a
sponge) and `vergez_2003_fig12.csv` (the opening and the pressure at the bore's beginning). Compared by
`scripts/oboe_reed_physics.py s3-ref | s3-probe | s3-transfer` (README in `reports/woodwind/oboe_reed/`):
- **The reed's motion is close**: shut 0.10-0.15 of the period (measured 0.12-0.13), overshoot 1.6-1.8
  (1.69 free, 1.28 bitten), fall 0.12-0.16 ms (0.10-0.14). F#4 / G4 open half as far (0.9 vs 1.7 mm^2)
  and ring at ~1.7 kHz where the real reed rings at ~3 kHz.
- **The source is darker than the measurement**: the model's pressure at the staple's end is 10-40 dB
  under Fig. 12's from h8 up (h10 -43 vs -30 dB, h15 -78 vs -36 at G4 mf).
- **The bore-to-listener path is far brighter than reality's**: model minus real (Iowa over Fig. 12),
  h10-h15 +31 to +38 dB on G4 / F#4 at mf and ff; the real path levels off above the tone holes'
  cutoff, the model's keeps climbing, and its radiated harmonics carry a monopole comb. The radiation
  (each hole and the bell a monopole without directivity, heard abeam at 1 m) is now the prime suspect
  for the brightness; step 0's bound on it assumed a right source. The flatness with dynamic stays the
  source's (the lips). Caveat: the real path pairs another oboe, reed and dynamic (Iowa) with Fig. 12's.

### The radiation (2026-12-04, probes; nothing in the engine changed)

`scripts/oboe_radiation.py r1 | r1-compare | r2 | r3 | r4-directivity | r5` -> `reports/woodwind/oboe_radiation/`
(README: every table, the sources, the listening guide). From [OBOE_RADIATION_HANDOFF.md](OBOE_RADIATION_HANDOFF.md):
- **Step 3's headline was mostly a measurement bug.** `s3-probe` read the model's pressure at the opening's period
  rounded to whole samples, so h10-h15 fell off their bins (10-29 dB too low). Fixed (`oboe_reed_physics.refined_period`),
  re-run: the source is ~5 / ~12 dB darker than Fig. 12 at h5-h9 / h10-h15, the path +10-20 dB "re h1"; and "re h1"
  is ill-conditioned (the played h1 sits on the steep side of the path's dip at the resonance).
- **The path is linear, passive and right as physics (r1, r2).** The engine's grid solved in the frequency domain
  (`tube_solution`) equals the time-domain transfer within ~1-3 dB per harmonic, the holes' jet loss on or off. Above
  ~3 kHz the radiation loads take half the power entering at the staple's end (the rest wall loss): 3-4 dB under a
  passive bore's ceiling. Among point monopoles the listener's place moves bands <= 5 dB.
- **Reality** (sources in the README): Benade sec. 22.4: +6 dB/octave to the cutoff (~1450-1500 Hz for a conservatory
  oboe, Fig. 22.7), flat above, beaming along the axis above ~1.5 f_c; Patynen & Lokki 2010: the oboe beams toward the
  bell from 1-2 kHz, the front 6-10 dB and the side 10-15 dB under the maximum at 4 kHz, dynamics barely matter; Iowa:
  a KM 84 at 5 ft, no angle stated. The model's path keeps rising above f_c by ~2.5-5 dB, ~3 of it the bell's monopole
  past ka ~ 2 ((ka)^2 / 4 x its load's power).
- **The bell's directivity on the body** (r4: `varimu/mics/bor.py` by reciprocity, the mouth a uniform piston, the
  outside provisional) on the played oboe (r5): 4-8 kHz -2 dB abeam, +3 dB at a frontal Iowa-like place; 8-16 kHz -11
  dB abeam (much of it the piston's null). Model - Iowa at 4-8 kHz stays +11-15 dB at mf whatever the radiation.
- **Through the validated path Iowa asks for a darker source** (r3): the model's internal spectrum +5 / +11 / +15 / +12 dB
  too bright over 2.5-4 / 4-6 / 6-9 / 9-16 kHz at mf, +4-8 at ff, and the same at both; Fig. 12 is 15-25 dB brighter than
  what Iowa needs, so it isn't a usable source reference there. **The brightness is the source's, chiefly the missing
  mf**: the handoff's expectation that fixing the radiation would make the oboe too dark doesn't hold.

Options (the user's call):
- R-A, the bell's directivity behind a switch (post-processing, `_radiate` in both paths; the loop untouched): -2 dB at
  4-8 kHz, a softer top; its uniform piston over-deepens the side above 8 kHz (ff's 8-16 kHz 4.7 dB under Iowa). Worth
  it only with a bell whose mouth isn't a uniform piston, and after the source.
- R-B, a frontal listener (Iowa's place, its angle inferred): no darkening (the bell beams toward it).
- R-C (recommended): leave the radiation; back to the source, step 4: the mf / ff difference (r3's target: the
  source ~7 dB darker over 4 kHz at mf than at ff). First probe: the embouchure cells raise the beating pressure with
  the breath, holding gamma (0.30 mf, 0.32 ff), so both dynamics play the same regime; hold a note's cell and sweep the
  breath, and the bitten reed's overshoot (Almeida 2002 Fig. 10), on the plain cone and the instrument.

**The user's call (2026-12-04): R-C**, step 4 next, keeping on the plan why the real oboe sounds much darker *and
smoother* than ours. Meyer 2009 and Benade & Kouzoupis 1988 are paywalled: work without them (Patynen & Lokki,
Benade's book, Fletcher 1999 suffice for the path). **"Smoother", a first check** (`scripts/oboe_smoothness.py`
on `r5_listen/`; table in the radiation README): four things, only the last one the radiation's: the top's slope
(h8 up 10-25 dB too strong: the darkness itself); noise between the harmonics on the low notes (C4 +14 dB over
Iowa, G4 / E5 within ~5): not yet traced; a frozen sound (the model's harmonic levels move 0.01-0.04 dB frame to
frame and its pitch 0 cents, Iowa's 0.1-0.2 dB and 0.7-1 c: the player's, after the instrument); the monopole
comb abeam (G4's h7 / h9 notches), gone at a frontal listener with the bell's directivity (R-A + R-B, for later).
The next session starts from [OBOE_SOURCE_HANDOFF.md](OBOE_SOURCE_HANDOFF.md).

### The source: darker and smoother (2026-12-04, probes; nothing in the engine changed)

`scripts/oboe_source.py t1 | t2 | t2-listen | t3 | t3-listen` -> `reports/woodwind/oboe_source/` (README: every
table, the listening guide). From [OBOE_SOURCE_HANDOFF.md](OBOE_SOURCE_HANDOFF.md), its steps 1-3:
- **Step 1, the low notes' noise: there is none in excess.** The "C4 +14 dB between the harmonics" was the
  measure (`oboe_smoothness.py` masked only h1-h20 while summing to 8 kHz: C4's h21-h30 counted; fixed). Measured
  properly the model's A#3-E4 are cleaner than Iowa's (-41 to -47 dB vs -37.6 to -40.2 at mf); their floor is the
  breath noise; Iowa's extra energy is sidebands ~8-10 Hz off each harmonic (20 dB more aperiodic): the player's
  motion. So "smoother" is the top's slope and the living sound, not less noise.
- **Step 2, the cell held, the breath swept: the breath doesn't change the source's colour.** 0.2-0.6 dB of top
  (4-16 kHz share) per dB of breath (E5 -1), +0.2 to +0.6 dB over Ob1's measured mf -> ff breath (+0.6-1.4 dB),
  <= 3 dB over a note's whole speaking range; the plain cone alike. Iowa's top rises +10-14 dB mf -> ff. The reed
  beats from its first speaking breath (shut 10-15 %), so its spectrum is set. Correction to the handoff: C4's and
  G4's cells are the same at mf and ff; mf = ff because the measured breath barely rises, not because cells hold
  gamma. The model darkens with dynamic only through G4 / E5's pp cells (heavy damping and smoothing: the patches).
- **Step 3's probes (Python reference patched in a namespace; off = today's to 0.0):** Fig. 10's bitten opening is
  itself only ~2 dB darker than the free one over h5-h15 (one digitized cycle each); a one-sided lip cushion reaching
  the bitten overshoot (1.30-1.38 vs 1.28) moves the top -1.4 / +2.3 / -1.7 dB on C4 / G4 / E5 and lifts the reed's
  ringing toward the real ~3 kHz (G4 1714 -> 1920 Hz, E5 2286 -> 3429); damping alone or the slit's viscosity
  (Poiseuille, l provisional) darken a few dB but silence notes on today's cells; the lumped volume and the smoothing
  cells can't go (+7 to +15 dB brighter, notes silent or 28-47 c sharp). **The reed's opening at the same gamma** (the
  lips pinching or opening it: its area stiffness x0.6-3.0) is the one lever of the right size: pinched darker,
  opened brighter on every note while it speaks (C4's radiated top -18.1 to -31.4 dB over x0.6-3.0, level -8 dB,
  +35 c), but today's cells stop speaking or flip past x1.6 on G4 / E5 (x1.3 on D4). Today's mf is Iowa's ff in the
  middle register (G4 -20.6 vs -20.1, A4 -24.1 vs -24.0); the low notes are brighter than Iowa's ff (C4 +9, A#3 +20).

Options (the user's call; nothing built):
- **S-A, the dynamic as the reed's opening** (recommended as the next probe): mf pinched, ff opened, at Ob1's breath.
  No engine change (k_s per sample is in both engines; `Oboe.stiffness_at` per velocity, as `reed_opens` per note);
  each note's cells re-searched at its openings (the pinched reed sharp 10-40 c and fragile on today's cells).
  Measured 4-13 dB of top and 2.5-8 dB of level over x0.6-3.0 where notes speak; Iowa's mf -> ff asks +10-14 dB
  of top, +1-5 of level. A hypothesis: no source found that oboists make dynamics with the opening (Hyperphysics:
  breath and opening both change volume, pitch and timbre); Ob1's breath does rise a little. It leaves the low
  register's absolute brightness (C4 / A#3 over Iowa's ff).
- **S-B, the lips as a contact in both engines** (the handoff's step 3 proper): the bitten overshoot and a ringing
  toward 3 kHz, the reed's motion closer to the measured; +-2 dB of tone. Worth it for the motion's fidelity, not
  the darkness: not now, unless S-A's cells need it to speak.
- **S-C, the slit's viscosity**: a physical rounding of the closure where the smoothing cells sit, a few dB; only
  with S-A's re-search (it silences notes on today's cells); its viscous length needs a source.
- **S-D, the living sound** (the player's motion, LISTENING_PLAYER_HANDOFF_2.md): Iowa's shimmer and jitter, the
  other half of "smoother"; after the instrument, by the rule.

**The user's ear (2026-12-04):** the breath's sweep sounds the same (C4 x1.35 the octave); today's G4 pp cell
clearly darker than ff; the lip cushion not darker; the pinched reed darker (C4 x3.0 "a bit more nasal" than Iowa
mf, "encouraging"), E5 pinched with the cushion "darkened nicely". **S-A's feasibility** (`oboe_source.py t4`, Rust):
on 15 embouchures a pinch (resonance x0.7-1.4, damping x0.5-2) the low register stops speaking when pinched (C4 6 /
2 / 1 of 15 at x1.6 / 2.2 / 3.0, D4 1 / 0 / 0, G4 7 / 2 / 0); E5 plays to x2.2, and x1.6 with resonance x0.85 and
damping x2 reaches Iowa mf's top (-39.1 vs -40.1 dB, +7 c) with no engine change. The nasal band is today's: C4 at
mf +13 dB at 2-3 kHz over Iowa mf, hidden under the bright top, untouched by pinching; only the reed's resonance at
x0.7 removes it (48 c flat). So S-A works where the reed has room (the second register) and the low register needs
more than the opening: the 2-3 kHz band and a reed that speaks pinched (the cells, the tube's pull or new physics).

**The user's ear on t4:** C4's resonance x0.7 loses the nasal quality; the pinched E5 "much closer to the real thing,
the harsh buzz is gone", Iowa's with more "high-frequency nasal energy": Iowa's E5 is carried by h2 (h1 18 dB under),
ours has h1 level with h2. **t5** (A#3-G4 pinched with a lower resonance, the reed's volume giving the pitch back, within
15 c of today's): per note D4, D#4, E4 reach Iowa mf's top and 2-3 kHz band, C4 / B3 / C#4 / G4 halfway, A#3 and F4 resist;
no single setting beats today's on all nine. So the darker mf is an embouchure per note: a re-search of the mf cells
(pinch, resonance, damping) with the reed's volume. Its open question (the user's): such a search would aim at Iowa's
tone, where the cells were searched on playability; by the rule (never tuned to a sound) tone should be the check, not
the target (a search on playability inside a sourced range of lipped openings, Almeida et al. 2007's ~1-2 mm^2).

**Why the low end stays bright** (the user's question; `reports/woodwind/oboe_source/README.md` has the numbers): the
darkening the real oboe has grows with the sounding air column. The bell's directivity is the same on every note (not
it); a lossier bore darkens E5 more than A#3, goes 20-50 c flat and silences G4 (not it); the notes that resist are the
ones Option 1 opened to make them speak (A#3 2.45 mm^2, F4 2.15, C#4 2.77, against ~1.25 on D4-E4, which reach Iowa
pinched). So the low register's brightness and its speaking trouble look like one problem: the reed and tube coupling
there (O3). Unmodelled candidates: a bell vent hole, the bell's shape, the player's airway.

**The player's airway, tried** (the user: at the clarinet's depth): the clarinet's `tract.py` coupled in series with the
double reed (`oboe_source.probe_simulate`, `tract=`; off = today's to 0.0). The oboe's narrow bore outweighs it: the
tract's impedance 20-50 dB under the bore's at the staple (the clarinet's within 6-15 dB), the mouth's swing -45 dB
re the staple's; the tone moves <= 1 dB on A#3-E5 with three tract shapes, pitch <= 6 c; it tips A#3 (on the edge)
to its octave. Not the darkener. The bore's material: a rigid, smooth tube, the wood only in the wall loss, which
didn't darken A#3 when raised; not the darkener either. Left: the reed and tube coupling on the low notes (their
harmonicity, O3), the bell (a vent hole, its shape: sources needed).

**The low register's coupling and colour** (`oboe_source.py t7`, `oboe_source_probes.py`; the README has the tables): **harmonicity
is the playability gate**. On the A#3 cone a pinched reed (or the measured reed's ~3 kHz resonance) plays plain notes
in f2/f1 ~2.007-2.03 and warbles exactly harmonic, squeaks / jumps from 2.05. The designed oboe's resisting low notes sit
at exactly 2.000 (A#3 1.992, B3-C#4 2.000), the measured Strasser's at 2.05-2.10 (its old warble); neither in the
window. But the window doesn't darken: inside it the source stays near -30 dB top at A#3 whatever the reed's resonance,
damping, pinch or closure rounding, and the reed has no non-beating register. A second real player (the Philharmonia
oboe, `real instrument samples/Philharmonia oboe/`) is 20-40 dB darker on top than the model at mf on every low note,
like Iowa. Vergez et al.'s artificial-mouth reed is as bright as the model: what darkens the real oboe is the player's
mouth on the reed, in a way none of the mechanisms modelled reproduces. Open, for the user:
- the tube re-fit with the low notes' f2/f1 in the window (the playability prerequisite for any pinched or real-resonance
  reed: `oboe_design`'s `harm2_c`, the cells re-searched after);
- the lips as more than a damper: covering the tip and shaping the slit's flow (the reed's real motion near closure,
  more than one mode); the literature on how lips change a double reed's motion (walled: Almeida's thesis);
- a measured internal spectrum of a played oboe (separates the source from the path for good; none found).

The user's call (2026-12-04): the lips, the mouth or the reed, in depth, with the most isolated experiment; the next
session starts from [OBOE_LIPS_HANDOFF.md](OBOE_LIPS_HANDOFF.md).

### The reed alone and the lips (2026-12-04, probes; nothing in the engine changed)

`scripts/oboe_lips.py e0 | e0-lips | e0-amplitude | e1 | e1-sweep | e2 | listen` -> `reports/woodwind/oboe_lips/`
(README: every table, the listening guide). From [OBOE_LIPS_HANDOFF.md](OBOE_LIPS_HANDOFF.md):
- **E0, the reed under an imposed staple pressure** (its reed lines line for line, the played note's per-sample
  embouchure): controls pass (its own staple pressure gives back the played flow to 1e-11; the periodic drive its top).
  **The flow's top is not made by the reed's dynamics**: a massless reed fed the same pressure is as bright (A#3 -14,
  E4 -20, G4 -19 dB against the dynamic -23 / -19 / -23); damping x16 slows A#3's reopening 0.15 -> 0.57 ms and moves
  its top 2.5 dB. It is made where the pressure across the reed sweeps through the closing pressure: the model's notes
  beat hard (the cone's pulse takes the swing to 1.4-2.4 p_M, shut 10-14 %, reopening in 0.11-0.15 ms). With a smooth
  pressure the flow's top follows the swing's reach: -47 to -77 dB never shutting (0.5-0.75 p_M), -32 to -40 grazing
  closure, -15 to -25 beating hard. **The real oboe's mf sits where the reed barely shuts, the model's far past it**;
  Iowa's mf -> ff (+2.5 dB level, +12 top) is that steep side, the model's 0.2-0.6 dB of top per dB of breath the flat
  one. A dark note also needs a smooth pressure: the cone's own sharp pulse floors the flow at -23 to -33.
- **E0 + lips**: a 1-DOF damping sweep and a 2-DOF blade + lip (the lip tissue's sourced modulus 33.7-303 kPa,
  thickness 8 mm, flesh's Q 0.46-1.8, via arXiv:2404.05056; the blade's modal mass 3-30 mg unsourced, estimated
  1.5-5 mg) under the played pressure: at most -16 dB, mostly with the fundamental moving. None passes E0 as stated.
- **E1, the loop on the A#3 cone in the harmonicity window** (f2/f1 2.013): the contracted lip on a 2-3 mg blade is
  11-14 dB darker than today at the same fundamental, starts the first register at gamma 0.10-0.12 (today 0.23) with no
  hysteresis (a direct onset), and at 3 mg its top brightens with the breath (-42 -> -34) as Iowa's does. E0's single
  pass missed it: the rounding compounds every round trip.
- **E2, the instrument: the 2-DOF lip is ruled out as built.** The tissue's loss locks the 3 mg blade to the 0.1 g lip
  mass: one heavy reed resonating at ~265-280 Hz. On the A#3 cone that sits just above f0 and rounds the pulse (E1's
  darkening); on the instrument it captures the pitch (D4 plays 275 Hz, G4 280; C4 and A#3 speak, 9-12 dB darker, A#3
  67 c sharper). A reed that plays to F6 can't have a 280 Hz lipped resonance. At kHz the lip's moving mass is the
  tissue within a shear wavelength (3-10 mm at 1 kHz), closer to a resistance (rho c_s A ~0.12-0.36 N s/m, i.e.
  damping: E1's x4 raised the threshold and darkened 2-3 dB). An estimate, not run.
- So: the darkener is the regime (the reed at mf barely shutting, with a smooth pressure), and no lip mechanism probed
  puts the loop there for physical values. A slower (heavier, lower-resonance) reed is darker, as t4 / t5's lower
  resonance was, until it captures the pitch.

Options (the user's call; nothing built):
- **L-A, the regime directly** (recommended): what embouchure puts the loop where the reed barely shuts on each note,
  with the instrument's pitch held: the steady note's amplitude-to-closure margin as a function of p_M, the opening, the
  resonance and damping, by harmonic balance and continuation (DIFFERENTIABLE_TUNING_PLAN.md RT1-RT2, brought forward
  from the ladder's step 7), the margins as the target, Iowa's tone the check. It answers whether any physical reed has
  a dark mf regime on this tube, and how far (O3's subcritical low notes say: not today's).
- **L-B, the lip as the tissue's impedance**: a frequency-dependent lip load (stiffness at low frequency, the shear
  waves' resistance at kHz, no locked mass), sourced from soft-tissue viscoelasticity (walled: the sources below). Its
  prior: damping, 2-3 dB. Cheap with the hooks built (one session); worth it only for the motion's fidelity.
- **L-C, measure the reed**: the blade's modal mass or tip stiffness, a lipped reed's resonance and damping, and a
  played oboe's staple pressure (the one measurement that would say how close to closure real players are). Walled
  sources below; the user's clarinet bench (CLARINET_MEASUREMENTS_PLAN.md) could do the single-reed analogue.

**The walled sources read (2026-12-04, the user fetched them to `cache/woodwind/sources/oboe/`): L-A's premise doesn't
fit reality, so it isn't built.**
- Grothe's bassoon thesis (five bassoons in an artificial mouth with a glycerin-balloon lip modelled on human lips;
  Sec. 5.1.2, 5.2.3, Figs. 5.10, 5.18-5.20): "in the normal playing regimes on the bassoon, the reed closes once per
  period"; the bocal pressure's two-step waveform keeps its shape from piano to forte ("subtle details ... are
  preserved"); gamma 0.15-0.33 in the low register (above 1/3 from A3, >1 at the top); from his open / closed means
  (|p_c| = 0.84 tau_o / tau_c p_o, tau_c / tau 0.1-0.45) the swing reaches ~1-2 p_M, as hard as the model's. The radiated
  centroid still rises with dynamics (up to +150 Hz), the reed pressure's barely moves. So a lipped double reed beats
  hard at mf; the darkness is in the two-step's corners, not in avoiding closure (E0's map stays true physics, not the
  mechanism). His spectra (Fig. 5.17) span only 24 dB: no top to compare.
- Gazengel et al., ISMA 2007 (a human lip by impedance head, three tensions; Table 1): moving mass 2-6.3 g, damping
  5.8-29 N s/m, compliance 11-300 um/N, Q ~1.5, resonance 56-323 Hz with the plate; a single reed pressed by an
  artificial lip responds as two damped modes, ~1.2 kHz and ~4 kHz, the first nearly vanishing at high lip pressure.
  20-60x heavier and 7-35x lossier than E1's lip: on a few-mg blade tip it would freeze it (E2's pitch capture, worse).
  The lip acts as a heavy lossy near-clamp at its contact; the blade vibrates around it.
- The Arundo donax paper (MDPI Materials 18, 2759): outer-layer cane 670-1060 kg/m^3 (the stem ~500): the blade's
  modal mass estimate rises to ~2.5-3.5 mg.
- Next (the user's call): **L-D**, the lip as Gazengel's heavy lossy clamp at the contact on a two-mode blade (modes
  checked against his lipped reed's ~1.2 / 4 kHz and Almeida 2002's played opening), asking E1 / E2's question: darker
  corners with the pitch held A#3-E5. L-C (a human-played oboe's staple pressure) stays the decisive measurement.

**L-D run (2026-12-04, `scripts/oboe_blade.py d0 | d2-check | d2-cone`; the lips README has the tables): ruled out as
built.** D0: a tapered cane cantilever (Vergez 2003 Fig. 4's reed, Salter's tie width, MDPI's cane 870 kg/m^3, 20 GPa,
the scrape provisional) with one factor fitted to Almeida's k_s (x20.8, about what the gouge's arc section explains)
predicts its free mode at 4.4 kHz against the played reed's ~3 kHz (46 % high); tip modal mass 10 mg. D1: Gazengel's
lip at the contact makes the blade an overdamped low-pass (-5 to -24 dB at 1-2 kHz, 16-39 deg of lag at A#3) or, at
low tension, a 215-315 Hz lip-mass mode. D2 (Newmark in the hooks; the stepping within 0.1 dB of the beam): on the A#3
cone the lipped blade speaks only at gamma 0.45, 44-52 c flat and never darker than today; the free beam is brighter
(-13.7 dB). A measured human lip lumped on a 10 mg blade freezes it: what lets real reeds speak is the contact's local
compliance between cane and lip, which no source measures. Yamamoto et al. 2025 (a printed classical oboe) confirms the
bore's material doesn't set the tone. Where the lips line stands: every lip model built on sourced values either
captures the pitch or stops the reed; the next step needs a measurement (L-C) or the contact's compliance (L-B with an
unsourced contact): the user's call.

**Next (the user's call, 2026-12-04): the contact swept**, inside physical ranges, kept only where every check against
the real players passes (pitch held, speaks pp-ff, inside the Iowa-Philharmonia band, brightening mf -> ff): the next
session starts from [OBOE_CONTACT_SWEEP_HANDOFF.md](OBOE_CONTACT_SWEEP_HANDOFF.md).

**The user's ear on the lips' files:** the cone's lip at gamma 0.33 a bit darker, at 0.15 far darker than the real oboe,
C4 with the lip not very dark, the D4 capture a semitone low; the ear agrees with the top measure. Iowa and Philharmonia
differ 15-25 dB on top at mf: the target is a band, not a number.

Sources fetched for this (originally bot-blocked): Grothe's bassoon thesis (an artificial mouth with measured lip
force and position on a double reed):

```
https://core.ac.uk/download/pdf/236371590.pdf
```

The Arundo donax cane's density and moduli (the blade's mass):

```
https://www.mdpi.com/1996-1944/18/12/2759
```

Gazengel et al., ISMA 2007, human and artificial lips' mechanical impedance on a single reed:

```
https://www.researchgate.net/publication/272819457_EXPERIMENTAL_INVESTIGATION_OF_THE_INFLUENCE_OF_THE_MECHANICAL_CHARACTERISTICS_OF_THE_LIP_ON_THE_VIBRATIONS_OF_THE_SINGLE_REED
```

### The lip's contact swept (2026-12-04, probes; nothing in the engine changed)

From [OBOE_CONTACT_SWEEP_HANDOFF.md](OBOE_CONTACT_SWEEP_HANDOFF.md); `scripts/oboe_blade.py c0 | c1 | c2 | c4 | c-listen`
-> `reports/woodwind/oboe_lips/` (README "The contact swept": every table and the listening guide),
`tests/test_oboe_blade.py`. The lip behind a contact layer: Gazengel's lip mass on the teeth joined to the beam blade's
node through a spring k_c and damper r_c (k_c -> infinity reproduces L-D's rows, k_c -> 0 the free beam, both exactly in
the loop). Swept inside the physical ranges (k_c 50-30,000 N/m from tissue moduli, contact area and layer thickness;
r_c 0.02-2 N s/m from flesh's Q and the shear wave's resistance; 2-10 mm from the tip; Gazengel's three tensions: 1050
contacts), then the handoff's checks in order.

- **The funnel: 1050 -> 544 (mechanical screen) -> 15 (the A#3 cone) -> 0 (the instrument at mf) -> 0 (the band).** Check
  3 is the decisive one: every survivor's mf top is 10-33 dB brighter than the Iowa-Philharmonia band, as today is. Check
  4 was set before any run as the players pass it (the median rise mf -> ff >= 6 dB, none darker: per note would fail
  Iowa's D4 / E4 and Philharmonia's C4); probed on three survivors, no rise.
- **Inside the screened set no contact darkens even the cone** (gamma 0.33: tops -23.2 to -13.4 against today's -19.2;
  the free beam -14.7). The 15 survivors agree only on r_c (0.43-0.93 N s/m), scattered over k_c, place and tension, and
  play as bright as today or brighter on the instrument.
- **The one dark corner is the screen's rejected one, and it captures the pitch**: the soft "small" lip (6.3 g) held
  stiffly at 10 mm gives -31 / -38 dB on the cone at gamma 0.33 (12-19 dB darker, pitch within 5 c) as a warble, back to
  -21 at 0.45; on the instrument it locks to the lip's mode (C4 / D4 / E4 at 255 / 274 / 320 Hz, A4-E5 at 435 Hz). E1 /
  E2's heavy reed again.
- **The physics, why it can't work as a lumped contact:** the lip's bulk on any physical k_c resonates at <= 620 Hz, so at
  the reed's kHz it is inertial ground and the layer is just a spring and damper on the blade, the damping E0 / E1
  measured at 2-3 dB. Over the whole range there are three outcomes: the free blade (bright), the locked blade (L-D:
  stops or flat), or a lip mode near f0 (dark on the cone, pitch captured on the instrument). None in between. The
  survivors' agreement on r_c is the damping that keeps a light blade on its first register, not a darkener.
- No contact gives Gazengel's ~1.2 kHz lipped mode (0 of 1050); the ~4.4 kHz cane mode survives in 544.
- A confound noted: `blade=True` plays one beam blade for every note (E2: doesn't hold the pitch); retuning it per note
  wouldn't move check 3.

So the lip, as a mass behind a lumped contact on a beam, is not the darkener, for any physical value.

**The same day, after the sweep (the user: take the remaining routes, Fable last; the order mine):**
- **The measure was biased.** `oboe_source._nasal` reads harmonics at one f0 over the stretch; a real player's pitch
  wanders 1-4 c and harmonic k k times as far, so it underread the players' top: Philharmonia's A#3 -71.0 fixed, -55.9
  frame-wise (`oboe_source.framewise_top`), -52.6 by its PSD; Iowa 1-3 dB; models unchanged. The corrected band (mf,
  Iowa / Philharmonia, `c_band.json`'s `_fw`): A#3 -45.7 / -55.7, C4 -37.3 / -44.7, D4 -32.5 / -46.7, E4 -39.1 / -45.9,
  G4 -33.3 / -45.2, A4 -37.3 / -48.1, C5 -26.4 / -46.7, E5 -38.6 / -55.2. The gap to the model is 2-24 dB (median
  ~15), not 20-40, and the players differ 7-20 dB, not 15-25. Numbers above this note that quote players' tops are
  fixed-f0 readings.
- **The recording explains ~3-5 dB** (the user's idea; `scripts/oboe_room.py`, `reports/woodwind/oboe_room/README.md`):
  the model played through the room engine as Iowa was recorded (anechoic, a KM 84 into a clean preamp at 1.52 m: the
  Iowa MIS pages; the bell's directivity aimed 40 deg down, provisional) is 2-4 dB darker (the mic ~1 dB, the bell 2-3),
  a tracking room 0-3 dB more; an extreme bound (a larger bell 75 deg down) 8-10 dB. A#3 / C4 / E4 stay 14-20 dB above
  Iowa recorded the same way (9-14 at the bound); D4 is within ~2 dB.
  The user's ear: the room takes no darker, the low notes "still sound like a kazoo".
- **Machine-blown oboes are bright** (Almeida, ISMRA 2016, Fig. 3: a YOB-441 with a Légère reed and artificial lips, C#5,
  near the bell: h3-h9 to 4.8 kHz as strong as or stronger than h1, a top >= ~-7 dB by eye; the PDF in
  `cache/woodwind/sources/oboe/`), as Vergez 2003's cane reed in an artificial mouth is. So the blade's curved shape
  isn't the darkener either (Vergez's reed is a real cane shell), and no published human-played internal pressure was
  found (L-C stays a measurement nobody has made public).
- So the darkness belongs to what a human player does that an artificial mouth doesn't, and no mechanism modelled
  reproduces it: **handed to Claude Fable 5.2**, [fable/HANDOFF_OBOE_DARKNESS.md](fable/HANDOFF_OBOE_DARKNESS.md)
  (results to `docs/fable/OBOE_DARKNESS_FINDINGS.md`).

### The darkness, audited (2026-12-04, Claude Fable 5.2; probes, nothing in the engine changed)

[fable/OBOE_DARKNESS_FINDINGS.md](fable/OBOE_DARKNESS_FINDINGS.md) (the reasoning, the hypotheses ranked);
`scripts/oboe_darkness.py bands | morph | frontier [--low] | settled | census | cone | closing | fig7 | listen` ->
`reports/woodwind/oboe_darkness/` (README: every table, the listening guide; the WAVs are rewritten by `listen` and
`settled`), `tests/test_oboe_darkness.py`, `data/datasheets/almeida_2016_fig7.csv`. **The next session starts from
the findings' "Pick up here"**: the user's ear on `listen/settled/` and three decisions are owed.

- **The frame was wrong.** Almeida 2016's Fig. 3 is recorded near the bell, stops at 4.8 kHz and is a pressure sweep
  in which harmonics 7-9 rise ~20 dB while the rms rises ~11 dB over the first 1.3 kPa above threshold: a
  machine-blown oboe changes colour steeply with its operating point. Vergez's Fig. 12 has no note or scale and isn't
  a low note's two-step. Grothe calls his machine's dynamic range "very small", and his Sec. 4.3 measures the closing
  pressure proportional to the slit under the lip, "tight embouchures, with small slit heights, are required to play
  softly": a source for the engine's lip law and for S-A. Almeida 2007's "around 2 mm^2" is the free reed's opening,
  not a lipped one. So "what a human does that a machine doesn't" isn't supported.
- **The model's mf is the players' ff**, band by band to 9 kHz on D4, G4, A4, C5 (`bands`); A#3 and C4 are brighter
  than Iowa's ff (4-10 dB at 2.5-6 kHz, 9-18 above 6 kHz: the kazoo). Iowa's mf is 0-5 dB under its ff in level and
  4-16 dB darker.
- **The players' mf exists in today's engine, reached from the sounding note** (`frontier`: the slit, p_M, the lips'
  damping and the reed's resonance moved together while the note sounds, the breath held). The dark states have the
  slit at 2/3 of the cell's, the damping x2-4 and the swing at 1.0-1.2 p_M (the cells: 1.4-2.4). From a tongued
  attack with the embouchure moved 0.15-0.40 s after the key (`settled`, three seeds, the describer "note"
  throughout): E4 -39.0 dB at -3.8 dB (Iowa mf -38.5), A4 -35.8 at -3.9 (-37.5), C5 -30.8 at -4.8 (-26.5), E5 -38.2
  at -2.9 (-38.4); G4 -30.7 at -5.8 (-33.1). With Ob1's ff breath the top then rises 6-8 dB for under 1 dB of level
  on E4, E5 and A#3 (the players' signature), 2 dB or less on the others. Every earlier "stops speaking" (t4 / t5,
  the contact sweep's check 2) was an attack from silence on the cell under test: it says a regime can't be
  tongued, not that it doesn't exist. One lever alone goes partway and then the note dies (`morph`; the slit
  / 1.5 alone: E4 -28.6, E5 -31.9 dB).
- **The low register stays unexplained.** At Iowa's level step A#3, C4 and D4 settle 5-17 dB short of Iowa's mf
  (A#3 -39.8 only at -10.9 dB; its 2-3 kHz band -4 to -7 dB, its pitch from -30 to +13-16 c). Negative on A#3's
  stretched cone (`cone`): a reed at 3 kHz, Q 1 with the measured free reed's 27-35 kPa holds the first register
  down to 3.9-5.0 kPa (Ob1: 3.8) but is no darker; p_M 13-35 kPa, Q 3 to 0.12 and the closure's smoothing 0.07-10
  (the rest area held) leave the top between -10 and -20 dB on a wide-open reed. Over 4 kHz half to three quarters of the energy
  sits within 0.12 ms of the closing instant. A lead: against Almeida 2016's Fig. 7 (a YOB-441's measured input
  impedance, every key released, the reed off) the tube's first peak agrees (609 Hz, +15.7 dB; measured 610, +17)
  but its peaks at 1.5-2.6 kHz stand 5-9 dB taller (another maker's oboe, one fingering).
- **A census on plain cones** (240 random physical reeds per note): the median reed is as bright as today's and
  moves 3-4 dB over its range; the few that are dark while loud have a small slit (0.8-1.9 mm^2) and a heavily
  damped or rounded closure: the frontier's recipe.
- **The candidate** (the user's ear first; `reports/woodwind/oboe_darkness/listen/settled/`): the settled embouchure,
  a player-layer change with no engine change, [fable/HANDOFF_OBOE_SETTLE_ADOPT.md](fable/HANDOFF_OBOE_SETTLE_ADOPT.md).
  What would settle the low register: the ear on those files, a measured input impedance for Bb3-D4 to 6 kHz, a
  machine-blown oboe recorded at a distance, a human-played staple pressure (L-C).

### Options (the user's call; nothing is a default)

1. **A lipped reed that keeps more of its opening, with the low notes' tube stretched** (O1's laws, then
   O6, then the design loop): `open2` (2 mm^2) clears A#3 and C4 at every dynamic on the probe with nothing
   re-fitted, at the cost of C#4 at f / ff, 13-35 c flat and ~2.5 dB brighter; `free` goes further on the
   cone (threshold under the breath; with f2/f1 >= 2.009 the first register from 0.15 to past 0.55, 6.5-13
   dB of range) but plays 30-68 c flat and 4.6 dB brighter on the instrument as it stands. Either needs
   the embouchure cells re-searched and the tube re-fitted for the new pull, with the low notes' f2 / f1
   aimed at ~2.01 instead of 2.00 (the fit's `harm2_c` target; under the old warble's 2.09), and a real flow
   to check against (Bouhuys 1964). A physical reading: a more open, softer reed (a professional's
   scrape), not lips that soften a reed: provisional.
1b. **The harmonicity alone** (the tube re-fitted with f2/f1 ~2.01 on A#3-D4, today's reed): the cone says
   it won't help today's reed (the 5x regime holds the breath); cheap to confirm on the instrument
   (`passive_table` + the probe) before any re-fit.
2. **The measured closure** (O1): gradual, never sealed (8-9 % leak). New physics behind a switch in
   `double_reed.py` and `woodwind.rs` (re-keys the oboe design's caches when edited): the clarinet's roll
   for the double reed, fitted to Fig. 13's markers. Its effect on the thresholds is untested (a gentler
   negative slope past the maximum).
3. **The reed's dynamics first** (O2): the first mode to grow is a 0.9-1.4 kHz resonance driven by the
   lightly damped 1397 Hz reed; Almeida et al.'s image analysis of a played reed (walled) would replace
   the per-note resonance and damping.
4. Leave the instrument; the listening player's rescue (LISTENING_PLAYER_HANDOFF_2) covers the breaks.

### Sources to fetch (bot-blocked; each URL alone)

Dalmont, Gilbert & Kergomard 2000, "Reed instruments, from small to large amplitude periodic
oscillations and the Helmholtz motion analogy" (O3's theory: the cone's subcritical threshold, read here
only in its abstract):

```
https://hal.science/hal-00474996
```

Colinot, Vergez, Guillemain & Doc 2021, Acta Acustica 5, 33 (open access, but 403 to scripts; its Fig. 3's
fold, cited from REEDS_FINDINGS.md):

```
https://acta-acustica.edpsciences.org/articles/aacus/full_html/2021/01/aacus200059/aacus200059.html
```

Almeida, Vergez & Causse 2007, image analysis of a played double reed (O2):

```
https://hal.science/hal-00109075
```

Bouhuys 1964, air flow in wind playing (the oboe's flow: O1's check between the lip laws):

```
https://doi.org/10.1152/jappl.1964.19.5.967
```

## Rules (the user's)

Don't commit until told; targeted tests only (`tests/test_oboe_depth.py`, `test_oboe_design.py`,
`test_oboe.py`, `test_reed_rust.py`, `test_woodwind_audit.py`, `test_woodwind_feedback.py`,
`test_fable_reeds.py`); new physics behind switches defaulting to today's, Rust checked against the
Python reference; physical values from real sources where they exist, and where there are gaps whatever is
necessary (sweeps, fits: amended by the user 2026-12-04, was "never tuned to a sound"), judged by several independent
checks against reality with the ear last, each moved value tagged with what chose it; judge whole notes against
reality; instrument before player; listening files short, isolating, loudness-matched; stop for the
user's ear before anything becomes the default; fold results into this doc, WOODWIND_PLAN.md and
CLAUDE.md. `oboe_design.py`'s caches are keyed on `air.py`, `double_reed.py` and `oboe.py`'s bytes.
