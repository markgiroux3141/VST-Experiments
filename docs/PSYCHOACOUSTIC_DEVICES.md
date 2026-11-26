# Devices that work on the ear

A brainstorm with the user on 2026-11-26; nothing is built. The question: can what the ear and
brain do to loud sound (the acoustic reflex, the cochlea's compression, masking, adaptation)
inform an invented compressor, and which other devices could rest on psychoacoustics?

This doc follows INVENTED_DEVICES.md: its "How to design one" and the Hard rules apply as
written. In particular, **the genome is physical only**. A device here takes an *ear
mechanism as its brief* and builds the behaviour from period parts the engine already
models (lamps, photocells, saturable reactors, 6AL5s, RC networks, the Blackmer cell). It
never runs a hearing model as DSP inside a device. The one exception is the separation work,
where the user allows any processing (SEPARATION_FABLE.md). Ear models are welcome as
**measurement tools**.

The numbers are rough, from the literature as remembered ([memory]) or a web summary
([web]). They size the ideas; they aren't data. "Sources" at the end lists where real values
would come from.

## Status (2026-11-26): PA4 and PA2 run, the listening is the user's

The user delegated the calls. Built as plain-DSP prototypes and measurements:
- `varimu/psycho/` (outside the render cache key): `ear.py` (the contour EQ, the reflex, the
  controls), `release.py` (PA2's compressor), `measure.py` (calibration to pascals, matching by
  ECMA-418-2 loudness, the metrics).
- `scripts/pa4_loudness_signature.py` -> `reports/psychoacoustic/pa4/`,
  `scripts/pa2_masked_release.py` -> `reports/psychoacoustic/pa2/` (README tables, PNGs; audio in
  `audio/`, not committed).
- `scripts/psycho_listen.py --test pa4|pa2` (blind pairs; answers to `data/judgments/psycho/`).
- `tests/test_psycho.py`; the `psycho` extra (MOSQITO: ISO 532-1, ECMA-418-2). Run with
  `uv run --extra listen --extra psycho ...`. ECMA roughness takes ~2 GB per process: the scripts
  default to `--workers 2`.

**PA4, what the models say** (four clips, 6 s each, a 95 dB SPL source played at 65 dB SPL, every
variant matched to the dry one by ECMA-418-2):
- **LUFS misjudges spectral changes at quiet playback by several dB.** After a hearing-model
  match, the contour EQ (a bass boost) reads +7.1 dB louder in LUFS on the drums, +5.4 on the bass,
  +1.9 on the mix. The reflex (a bass cut) reads 2-5 dB quieter. ISO 532-1's Zwicker loudness
  agrees with ECMA-418-2 to within ~1 dB equivalent, so it is LUFS that is off: K-weighting is level
  independent, and at 65 dB the ear hardly hears bass. This bears on the project's own matching rule
  ("Loudness lies", LUFS) for A/Bs that move the bass (the Pultecs' LOW BOOST, the MEQ-5) when
  listened to quietly. Nothing is changed (options before changes): an option is to report a
  hearing-model loudness beside LUFS in such comparisons.
- **The reflex at 95 dB SPL** cuts the low band by 7-10 dB on average (p95 12-13 dB) on all four
  clips and brightens them (DIN sharpness +0.2-0.3 acum). Its first version, driven by a 10 ms
  level, pumped 13-15 dB on every drum hit. With the reflex's temporal summation (~150 ms) it
  follows the passage, not the hit.
- **The loud ear's two bass effects nearly cancel.** The contours' relative bass gain (+8 dB at
  125 Hz) and the reflex's cut leave the `ear` variant's share below 200 Hz within 0.5-3 dB of
  the dry one; what remains is a brighter top on the mix and the vocal.
- **The fast compressor** raises roughness on the drums (0.24 -> 0.47 asper) and the crest factor
  (its 5 ms attack lets the hit through: punch); on the other clips it barely moves the models.
- The models can't say whether any of it reads as the *louder performance*: that's the listening
  test, which decides PA1 (`--test pa4`, 48 pairs, ~12 min, a quiet and fixed volume).

**PA2, a negative result on its premise:**
- **Forward masking hides nothing a release does.** The masked threshold sits ~10-40 dB under
  a masker over 10-200 ms. Music never drops that far that fast: on the drums the level falls at
  most 14 dB in 50 ms (99th percentile), on the mix 4 dB. No output frame of any clip fell under
  the threshold (the function does mark a burst's tail 50 dB down). This is a broadband measure; per
  band, a cymbal's decay might be masked in places, but the premise as stated fails.
- **The ladder pumps a little less anyway:** at the same mean gain reduction (the matched
  exponential 120-280 ms), its 2-10 Hz gain modulation is 12 % lower on the kick + pad, 17 % on
  the drums, 8 % on the mix, unchanged on the vocal and the bass; roughness is the same or lower.
  That's the known program-dependent release (the 670's TC 5-6, two- and three-capacitor
  networks): its slow branch holds a baseline. **Not a new device; PA2 is closed as an
  invention.** Whether its 8-17 % is heard is a 5-minute check (`--test pa2`).

**Owed: the user's listening tests** (not run yet, 2026-11-26; nothing past this point gets built
until they are). Set a quiet volume at the level check and don't touch it:

```sh
uv run --extra listen --extra psycho --with sounddevice python scripts/psycho_listen.py --test pa4   # 48 pairs, ~12 min
uv run --extra listen --extra psycho --with sounddevice python scripts/psycho_listen.py --test pa2   # ~5 min
```

The audio isn't committed: if `reports/psychoacoustic/pa4/audio/` or `pa2/audio/` is missing,
rerun `scripts/pa4_loudness_signature.py` / `scripts/pa2_masked_release.py` first (a few minutes
each at `--workers 2`). Answers land in `data/judgments/psycho/`; the script prints a binomial
summary.

**Next, after the listening:** if `reflex` or `ear` is picked as the louder performance clearly
above chance, build PA1 from parts; if not, PA1 is an ordinary dynamic EQ and stays an idea. PA5
(dbx, Dolby A) doesn't depend on either.

## The ear's own dynamics, as a designer's datasheet

| Mechanism | What it does | Timing | Size |
|---|---|---|---|
| Acoustic reflex (stapedius) | stiffens the middle ear: a high-pass that rises with level | latency ~25-150 ms, shorter when louder; relaxes in ~0.1-0.5 s; fades over seconds on a sustained sound | ~15 dB at 20 dB above its ~70-90 dB SPL threshold, mostly below 1-2 kHz [web: Wikipedia] |
| Cochlear amplifier (outer hair cells) | compression per place on the basilar membrane | sub-millisecond: effectively instantaneous | ~0.2-0.3 dB/dB between ~30 and 90 dB SPL; linear for quiet and very loud sound [memory: Ruggero et al. 1997] |
| Upward spread of masking | a loud low band masks higher bands, more so as it gets louder | instantaneous | the auditory filters widen on their high side with level [memory: Zwicker & Fastl] |
| Temporal integration of loudness | loudness follows energy over a window, not peaks | short-term ~20-50 ms attack / release; long-term ~0.1 s / ~2 s [memory: Glasberg & Moore 2002] | peaks shorter than ~100-200 ms count for less |
| Forward masking (post-masking) | the ear is deaf-ish after a loud event | decays roughly linearly in log time, gone by ~200 ms [memory: Jesteadt et al. 1982] | tens of dB right after the masker |
| The ear's distortion (2f1 - f2) | the cochlea makes cubic difference tones | instantaneous | audible at moderate to high levels [memory: Goldstein 1967] |
| Loudness adaptation, TTS | sensitivity drops after long exposure, mostly an octave or two above the exposure | minutes to hours | a few dB after a loud evening, ~6 dB after 4 h of loud music [web: TTS studies] |
| Roughness / fluctuation strength | amplitude modulation heard as grit (~70 Hz) or as throb (~4 Hz) | modulation rate | the peaks of Zwicker's curves [memory] |
| Missing fundamental (residue pitch) | harmonics 3-7 alone are heard at the fundamental's pitch | instantaneous | the basis of MaxxBass (Shashoua, 1999) [web] |
| Binaural masking level difference | a band in antiphase between the ears comes out of the masker | instantaneous | up to ~15 dB near 500 Hz (N0Sπ) [memory: Hirsh 1948] |

Three things in that table matter for a compressor. The ear has **two** compressors. The fast
one is multiband and needs no attack or release, and the reflex is slow, low-shelf only, and
fatigues. **Release is masked** only inside ~200 ms. Loudness is an **energy integrator**,
which is why peak limiting plus makeup gain reads louder. No commercial or published device
we found emulates the reflex as a processor; the web search turned up only cochlear-implant
patents. The closest prior art is hearing aids. Moore & Glasberg's dual front-end AGC (1988)
mixes a fast arm (~10 ms attack / 60 ms release) and a slow one, so that weak sounds after a
strong one stay audible [web].

## Compressors

### PA1. The Reflex Leveler (the stapedius as a circuit)

**The brief.** A compressor that acts on a loud sound the way the middle ear does: the
transient arrives untouched, then the low end pulls back, with a latency that shortens the
louder the hit. Under a sustained roar the clamp lets go over seconds (the reflex's
adaptation). It gives tightness without lost punch.

**The physical design (about 1955):**
- **The gain element is a high-pass shelf whose corner moves.** S1's saturable reactor is the
  shunt leg of an L-R high-pass, so DC in the control winding lowers its inductance and
  raises the corner. This is the ossicles stiffening, literally a stiffness control. Above
  ~2 kHz the path is untouched.
- **The latency comes from a lamp's filament.** A #327 (`LAMP327@1`) heated by the rectified
  program lights a photocell (`PDVP9203@1`, the Uni-Vibe's pair) that drives the reactor's
  control tube. A filament heats faster the harder it's driven, which gives level-dependent
  latency for free: about 30 ms on a big hit, 100+ ms near threshold. Lamp and cell are
  sized so that is the range.
- **Adaptation is a second, slow path.** A 1-4 s RC (or a second, heavier lamp) integrates the
  same rectified signal and backs the control tube's bias off, so a sustained level lets the
  clamp relax. It's the reflex's fatigue, and it's also what keeps a held organ chord from
  being shelved forever.
- **Panel:** THRESHOLD, DEPTH (the reactor's control range, 0-15 dB), REACH (the shelf's top,
  300 Hz-1.5 kHz), FATIGUE (the slow path's share), and a meter on the control winding's
  current.

**What it might be good for:** the drum bus, bass under a loud chorus, cranked guitar. That's
the job engineers do today with a sidechain high-pass or dynamic EQ. The new parts are the
level-dependent latency and the adaptation. Whether those are heard is the prototype's
question (step 5 of the method).

**What we have:** the reactor, the lamp, the photocell, tube control stages.
**What's new:** nothing at the device level; only the topology is invented.

### PA2. The Masked-Release Compressor

**The brief.** Release should finish inside the ear's post-masking window. Forward masking
decays roughly linearly in log time, so a release that is *logarithmic* (fast at first, then
creeping) hides its own gain change better than an exponential with the same average time.
The hypothesis is that it pumps less at a faster average release, so it gets more density
for the same audible movement.

**The physical design:** the 670's own TC 5-6 already uses two-capacitor release networks for
program dependence, and a ladder of RCs (three or four poles spaced a decade apart) fed
through diodes approximates log-time recovery. The control element can be anything we have:
a vari-mu bank, the Blackmer cell, an opto cell. The ear only sets the network's design
target.

**What it might be good for:** it's the most likely of the set to be *measurably* useful, and
the cheapest to test, because the network can be tried on the existing 670 and SSL circuits
as a bend.

**Test:** match two releases for LUFS and gain reduction (the "Loudness lies" rule), then
compare the residual modulation in the 4-16 Hz band where fluctuation strength lives
(`varimu/separation/grouping.py`'s modulation filterbank is close). Then ABX, because
Phase 5 says such differences may be subtle.

### PA3. The Cochlear Compressor (a shelf of 4:1 compressors with no time constants)

**The brief.** About 20 bands, each a near-instantaneous 4:1 between a lower and an upper
knee, like the basilar membrane. Applied to a recording, this *pre-compresses* it the way a
loud live sound is compressed before the brain hears it.

**Honest prior:** instantaneous multiband compression is close to a hearing aid's
wide-dynamic-range compression, and on music it smears and intermodulates. Lyon's CARFAC
(a pole-zero cascade whose poles move with level) is the elegant form: as a model it
reproduces masking and level-stable zero crossings [web]. Physically, about 20 diode- or
lamp-controlled resonators is a big box: plausible for 1960s lab gear, ugly for a product.
**Expected to be less useful than PA1 / PA2;** worth a Python sketch only if PA4's experiment
says the cochlear signature carries "loudness".

### PA4. The Loudness Illusion (an experiment before a device)

**The question:** does a sound played quietly, carrying the ear's own signature of a loud
sound, read as loud and close? That signature is reflex bass reduction, upward spread of
masking, a flatter equal-loudness balance, the 2f1 - f2 tones and a slight dulling. The
hi-fi LOUDNESS button (Fletcher-Munson compensation) is the inverse, and it's a real period
circuit.

**Why it matters:** if yes, it is the mechanism behind "compression makes it sound like
you're in the room", and the target for PA1. If no, the folklore is just loudness, and PA1 is
an ordinary dynamic EQ.

**The experiment (offline, plain DSP: a measurement, not a device):** apply each ingredient
alone at realistic strength, match LUFS, and ask (a) Glasberg & Moore 2002's time-varying
loudness, (b) the user, blind, "which is louder / closer?". Five ingredients times one or two
clips is about one session. The rule from CLAUDE.md applies: realistic first, then
exaggerated if inaudible.

## Other devices on the same idea

### PA5. Period noise reduction that is psychoacoustic by design (real devices, not invented)

Dolby A (1965) splits the signal into four bands so that tape hiss is masked by program in
the same band. dbx Type I (1971) is a 2:1 RMS compander. Both are period-true and fit the
tape track: the 351, the 300-4, and the PG1 multitrack mix. dbx is close to free, because
the Blackmer cell from B11 (`scripts/blackmer_cell.py`) is already built. They are the
strongest *useful* item here, but they belong in DEVICE_CANDIDATES.md under the device
builder's rules (a schematic first), not as inventions.

### PA6. Phantom Bass (the missing fundamental, from tubes)

A 6AL5 full-wave rectifier on a low band-pass of the program gives the octave and its
harmonics. A second stage (a biased triode, for odd harmonics) adds the third, level
following the input, mixed over a high-passed dry path. The bass's pitch then survives a
small speaker: the Suitcase, the record player's portable, a 1960s transistor radio as a
"car test". The Octavia-style octave fuzz is the unruly cousin. Useful for translation;
in the 1960s, "for small-speaker playback" is a plausible brief.

### PA7. The Roughness Drive (grit without distortion)

Amplitude modulation near 70 Hz is heard as roughness, a growl without new harmonics in the
usual sense. A device: an envelope follower drives a tremolo (a vari-mu stage, or the
Uni-Vibe's lamp and cell) whose *rate* rises from ~4 Hz throb to ~70 Hz roughness as the
input gets louder. Push it, and it growls. It's a period-plausible effect that hasn't been
built, but it's a tremolo underneath, and Zwicker's curves predict the sweet spots.

### PA8. Residue and Tartini instruments (for INVENTED_DEVICES.md)

- **I23. The Residue Organ:** each key sounds only harmonics 3-7 (filtered pipes or tines),
  heard as a fundamental an octave or more below. Deep bass from small parts; the timbre is
  hollow and odd. A church bell's strike note is the same effect, which links to
  INSTRUMENT_PLAN.md's first instrument.
- **I24. The Tartini Organ:** two high voices per key whose difference tone plays the tune.
  The ear's 2f1 - f2 is weak at sane levels, so in practice the intermodulation comes from a
  saturating stage. That makes it SCENE_ANALYSIS.md's "intermodulation lands on the root"
  finding turned into an instrument.

### PA9. Not recommended

- **Ear fatigue (TTS) as a processor:** it's real physiology, but it works over minutes, so
  it's a mix-wide novelty ("hour two at the club"). If wanted at all, it's a condition dial
  on a mix bus.
- **BMLD / antiphase unmasking:** headphone-only and fragile on speakers; SEPARATION_FABLE.md
  SR5 covers it.

## Suggested order (Claude's, not agreed)

1. **PA4 first:** it decides whether PA1's brief is real. It costs one session and needs no
   device.
2. **PA2 as a bend on an existing compressor:** the cheapest test of whether an ear-shaped
   time constant buys anything measurable.
3. **PA1**, if PA4 says yes or PA2 shows timing matters: the invented device of this doc.
4. **PA5 (dbx, then Dolby A)** whenever the tape track wants it: useful regardless.
5. PA6 / PA7 / PA8 as ideas for the next brainstorm's shortlist.

**Open (the user's):** whether to run PA4; whether PA5 joins DEVICE_CANDIDATES.md; whether
the ear-model measurement (Glasberg & Moore 2002 loudness) is worth building as a shared
tool, since it would also serve SEPARATION_FABLE.md and the headless mix.

## Sources

- Acoustic reflex: [web: https://en.wikipedia.org/wiki/Acoustic_reflex]; the stapedius as a
  second limiting stage: [web: https://www.prosoundweb.com/perception-is-reality-psychoacoustics-from-an-audio-engineers-perspective/2/].
  Primary sources to fetch: Møller's reviews of reflex latency and adaptation [memory].
- Dual time-constant hearing-aid compression, Moore & Glasberg 1988 / Moore et al. 1991:
  [web: https://pmc.ncbi.nlm.nih.gov/articles/PMC4111434] (secondary; fetch the originals).
- Time-varying loudness, Glasberg & Moore, JAES 2002, and real-time versions:
  [web: https://www.ntnu.edu/documents/1001201110/1266017954/DAFx-15_submission_44.pdf/f409da1d-5cfb-45b3-b568-5a2afd6000a3],
  [web: https://www.open-access.bcu.ac.uk/7228/1/PhD%20Thesis.pdf].
- Compressor design reference, Giannoulis, Massberg & Reiss 2012 (JAES) [memory].
- CARFAC, Lyon: [web: https://research.google/pubs/pub37215] and *Human and Machine Hearing*
  (2017).
- Missing fundamental / MaxxBass: [web: https://en.wikipedia.org/wiki/Missing_fundamental];
  US8625813 (asymmetric polynomial bass enhancement) [web: https://patents.google.com/patent/US8625813].
- Aphex Aural Exciter (a high-passed sidechain, generated harmonics, the 1975 tube model 402):
  [web: https://www.soundonsound.com/techniques/how-enhancers-work], [web: https://en.wikipedia.org/wiki/Exciter_(effect)].
- TTS recovery: [web: https://en.wikipedia.org/wiki/Auditory_fatigue], [web: https://pmc.ncbi.nlm.nih.gov/articles/PMC3480981].
- Basilar-membrane compression (Ruggero et al. 1997), forward masking (Jesteadt et al. 1982),
  roughness and fluctuation strength (Zwicker & Fastl, *Psychoacoustics*), cubic difference
  tones (Goldstein 1967), BMLD (Hirsh 1948), Dolby A (Dolby, JAES 1967): [memory], to fetch.
