# A violin played by its player's hands

2026-11-30, the user's ask after the woodwinds and brass ([WOODWIND_PLAN.md](WOODWIND_PLAN.md)):
"replicate a violin" the same way. Built in the worktree `../VST-Experiments-violin` (branch
`violin`) beside another session. Offline Python, `varimu/violin/` (outside the render cache
key), as the woodwinds were.

## The idea, carried over

On the woodwinds a keyboard key presses the instrument's own holes and valves, so a note
depends on the note it came from. On a violin a key is a note the **player** has to find:
- **the left hand** chooses a string and a finger, and the finger falls onto the string (or
  lifts off it, or slides along it in a shift);
- **the bow** keeps its stroke (a slur), changes direction (a detached note), or tilts across
  to another string.

So the same note arrives differently from different notes: a hammer-on, a pull-off (the
string between two fingers is suddenly speaking), a string crossing (the bow passes through a
double stop), a shift (the finger slides, a portamento), a bow change (the Helmholtz motion
rebuilt). None of these is an effect laid on top; each is the hands acting on the physics.

Things a violin has that no instrument here had:
- **stick-slip friction as the excitation of a string** (the Rosin Wheel Organ bowed bars);
- **four strings on one bridge:** the open strings ring in sympathy;
- **intonation is the player's:** the instrument has no fixed pitches but its open strings.
  Finger positions are equal temperament on the open length by default; the pitch that comes
  out (the finger's width, the bridge's give, the bow's flattening) is the prediction, and a
  table tuned by ear is a later step (the player's job, not the instrument's).

## The engine (`varimu/violin/fd.py`, `engine.py`)

One coupled system per sample at 96 kHz:
- **Each string** a stiff, lossy string on a finite-difference grid (Bilbao, *Numerical Sound
  Synthesis*, 2009, ch. 7: the explicit scheme with frequency-dependent loss, the grid at its
  stability bound). One transverse polarization, the bow's (parallel to the top plate); the
  second is an option.
- **The bow:** a contact at a distance from the bridge with the bow's speed and a normal force
  per string (the bow's tilt shares it out). The friction force follows a rosin curve with
  stick, solved implicitly inside the step, its root chosen with hysteresis (McIntyre,
  Schumacher & Woodhouse 1983).
- **A finger:** a spring and a damper from the string to the fingerboard over the finger's
  width. Both grow as the finger presses: a light touch only damps (a harmonic), a pressed
  finger clamps (a stop). Solved implicitly, the spring averaged over the step
  (energy-conserving).
- **The bridge and body** (`body.py`): the bridge's top a mass rocking on its feet over the
  body's modes (the "bridge hill"), all four strings pulling on it, stepped exactly as one
  diagonalized linear system.
- **The sound:** each body mode a monopole of an effective area, 1 m away.

Checked so far (`tests/test_violin_engine.py`, on a test string): the friction solve obeys its
law; a bowed string settles into Helmholtz motion (one slip a period, sticking 1 - beta of it);
a pressed finger stops the string within 25 c; a light touch at the middle sounds the octave.

## The player (`varimu/violin/player.py`)

Monophonic, last-note priority, as the woodwinds' `perform`:
- **Where:** the hand stays in its position while the note is there (first position: G3-B5),
  shifts on the E string above, and the string is the lowest that has the note.
- **Fingers** fall and lift with the woodwind fingers' timing; fingers behind the playing one
  stay down. A shift on one string is guided by the last note's finger, sliding with its
  pressure eased.
- **The bow:** from silence, the hair settles, then the stroke accelerates; legato keeps the
  stroke; a detached note changes direction; it changes by itself when the stroke runs out.
- **Velocity** moves speed, force and distance from the bridge together.
- **Vibrato:** optional (a rolling finger).

## Milestones

- **VN0 sources** (strings, rosin, body, fingers, the Iowa MIS violin as the reference).
- **VN1 one bowed string** against reality: Helmholtz motion, Schelleng's bow-force limits
  against Schoonderwaldt et al.'s measured ones, the flattening effect.
- **VN2 the body:** the bridge admittance against a measured one; four strings on the bridge,
  sympathy.
- **VN3 the hands:** the experiment of the woodwinds (one note reached from different notes,
  the same transition in several takes, a phrase against crossfaded samples).
- **VN4 tone** against the Iowa MIS violin.
- **VN5 the player's musicianship** (added 2026-12-02, the user's goal: "could you apply this vibrato technique to an entirely
  new piece ... this is obviously the goal"): general performance rules learned from recordings, not copies of them, playing
  a score nobody recorded. A recording is a reference to fit rules on; per-note copies (Elman's timing and vibrato, session 19)
  stay as references and checks. In order:
  - **VN5a vibrato rules:** where a violinist vibrates and how much, from each note's features (length, register, the string,
    open or stopped, dynamic, place in the phrase; fast passagework hardly or not at all), fitted on Elman's notes and the
    CNSM player's, the hand's shape (session 19's second round) under them, the depth a style setting (the user: 0.6 of Elman's
    sounds more natural);
  - **VN5b timing rules:** rubato from the score's structure (phrase ends slowing, peak notes lengthened, melodic charge:
    the KTH rule system's kind, Friberg, Bresin & Sundberg), replacing the phrase arch, checked against Elman's bars;
    **built 2026-12-02 (session 21, "Timing rules"):** a slurred run's landing, the score's rall., louder is faster, F&S's
    final ritardando and a measured random part, fitted on Elman's bars 3-14 and the CNSM soloist's repeated takes; held
    out better than the arch; the Air in four versions for the user's A/B; the default takes keep the arch until then;
  - **VN5c fingering and expressive slides:** the player's own fingering choice with expressive shifts where a violinist
    would slide (Elman's five slides as the check), the score's fingerings read where given;
    **built 2026-12-02 (session 22, "The finger table", "Fingering", "Expressive slides"):** the finger table a
    violinist's, a phrase planner fitted on the CNSM soloist's strings from his motion capture (held out 0.81 against
    the note-by-note player's 0.67), Elman's slide shape at the plan's same-string shifts (the takes' slides read
    69 / 83 ms median, his 69-93); where Elman slides isn't predicted; an option (`--fingering`); since session 23
    the score says where (`port` / `noport` marks, passages: "Slides from the score"), picked by ear;
  - **VN5d bowing:** up / down bow planning (a downbeat on a down-bow), the bow's distribution over a phrase;
    **built 2026-12-02 (session 22, "Bowing"):** a direction plan (downbeats down, hooks), 0.92 of the soloist's Bach
    (today's start-down 0.06), inaudible while the bow's place on the stick is fixed; the distribution: `BOW_PLAN`
    0.85 confirmed, no speed law transfers between his two excerpts; an option (`--bowing plan`); since session 23 a
    slur longer than the bow divided at a downbeat and downbeats inside slurs counted (his Tchaikovsky 0.54 -> 0.72);
  - **done when** a piece neither reference recorded (the Méditation's bars 15-21 against Elman, then the Bach Air with no
    reference) plays with rules alone, with no per-note data, and the user hears it as played, not copied.
    **Met 2026-12-02** (the user on session 22's Air takes: "good"); the rules stay options, the defaults the user's call.
- **VN6 live play:** a keyboard plays the violin in real time (the per-sample loop to circuitsim as a keyed medium, MIDI CC
  for bow force, speed and position), its own plan first (`docs/VIOLIN_LIVE_PLAN.md`).
  **Parked (the user, 2026-12-02):** no Rust port until the user chooses; the orchestral work may be ported to another
  repository first. The violin's functional (offline) part is finished first.

## Sources (VN0, read 2026-11-30)

- **Strings:** Desvages' PhD thesis (Edinburgh 2018, "Table of physical parameters", pp.
  xxix-xxxi, from Pickering 1985 and Percival 2013): linear densities, radii, moduli, the
  core-only bending rule (`violin.STRINGS`). Its E radius implies ~4800 kg/m^3, so the E is
  Schoonderwaldt et al.'s measured plain steel E (0.26 mm, 0.41 g/m). Tensions follow from
  tuning on Guettler's 32.8 cm. Decays: Schoonderwaldt et al. 2008 Table VI (monochord D Q 480,
  E Q 945); Desvages' loss model is fitted to theory (Q ~2200 at A4's fundamental, 4-5x the
  measured), so only its high end is used (T60 1.4 s at 4 kHz).
- **Rosin:** Schoonderwaldt, Guettler & Askenfelt, Acta Acustica 94, 2008 (S08): mu_d 0.4, K
  8 cm/s, z0 20 cm/s (mu_s 0.8); the hair ribbon 10 mm; the measured Schelleng limits.
- **Body:** since VN2 the **CNSM dataset** (Pauget Ballesteros et al., arXiv 2605.18305,
  Acta Acustica 2026; Zenodo 10.5281/zenodo.18696785, CC BY 4.0; fetched by the user into
  `real instrument samples/violin-zenodo/dataset.zip`, read from the zip by
  `varimu/violin/cnsm.py`): impact-hammer / laser-vibrometer bridge admittances of three
  violins (Klimke 2012, Levaggi 2012, Stoppani 2018), G side to E side, strings damped, the
  violin on foam; also its players' recordings and bow motion capture (since VN2-VN3: the radiation and the variation). The first
  session's body (McLennan's PhD thesis, UNSW, Table 8.3: CBR 411 Hz / 0.15 kg / Q 29, B1- 470
  / 0.12 / 36, B1+ 581 / 0.04 / 58, 620 / 0.20 / 26; statistical modes and a bridge above,
  provisional) is `violin.body(violin=None)`; its signature areas are still the radiation's
  references.
- **Fingers:** Desvages' finger damping 30 kg/s ("conjectured"); fingerboard 270 mm (a maker's
  table). The clamp's stiffness (2e5 N/m) and width (8 mm) provisional.
- **Vibrato:** Fletcher & Sanders 1967: 5-6 Hz, ~30 c extent.
- **Reference:** the Iowa MIS violin (`real instrument samples/Iowa MIS violin/`, 35 arco files,
  pp / mf / ff per string; `varimu/violin/reference.py`). Played **without vibrato** (held notes
  wander 1-3 c rms).

## VN1: the bowed string against a real violin (2026-11-30)

`scripts/violin_schelleng.py` -> `reports/violin/schelleng/`: the open D (S08's Prim D) bowed at
10 cm/s over beta x force, against S08's measured violin D (F_max = 91 mN / beta, F_min = 0.69
mN / beta^2).

What it found:
- **The upper limit is right at small beta:** 107 mN / beta at beta 0.04-0.06 (S08: 91).
- **The Helmholtz region is far too narrow:** at beta >= 0.09 most forces settle in steady
  *multiple slipping* (2-6 main slips a period, perfectly periodic), where the real violin plays
  Helmholtz motion from 0.085 to 1 N. The lower limit, where it exists, is 3-13x S08's.
- **The attack matters** (Guettler's attack diagram, real physics): full force before the bow
  accelerates locks a double slip in; force and speed rising together reach Helmholtz motion
  where the double slip is the other stable regime. The player now raises them together, and a
  bow change dips the force to half.
- **As played** (the instrument's own strings, the player's attacks, pp / mf / ff on 8 notes),
  most notes still multiple-slip.
- **Ruled out:** the body (a one-mode body does the same), the friction curve's sharpness, the
  string's losses and stiffness (the engine test's values double-slip too on this string), a
  slower attack. A coarser grid (h 1.6x the bound) helps one case and not another: not the fix.
- **The 10 mm ribbon as one friction force chatters** (2-3 secondary slips): the bow is a point
  for now (spread over the grid's nearest two spacings).

What is missing, by the literature (Woodhouse & Galluzzo 2004's "the bowed string as we know it
today"): **torsion** (the bow drives the string's surface: v + r omega; Schoonderwaldt's model
puts the torsional impedance in parallel at the contact, Z0 ZR / (Z0 + ZR), lowering the
impedance the bow sees and so the minimum force; Bavu, Smith & Wolfe 2005, arXiv
physics/0505059, measured torsional Q 17 and r omega a third of the stick speed, on a bass
guitar string), **the ribbon's width with compliant hair** (Pitteroff & Woodhouse 1998), and
**thermal friction** (Woodhouse 2003). No violin string's torsional figures found open yet
(Gillan & Elliott 1989; Woodhouse & Loach 1999 measured them).

## VN2: the body, measured (2026-11-30, second session)

`scripts/violin_body_fit.py` -> `config/violin/bodies/<violin>_p1.json`, `reports/violin/body/`
(`varimu/violin/body_fit.py`):
- **A channel delay in the data:** every CNSM admittance has a 1.17-1.33 ms group delay and
  a real part negative half the time (no passive driving point does that). Advancing the
  velocity by 64 samples at 51.2 kHz (1.25 ms, the vibrometer's or the acquisition's latency)
  makes Re Y > 0 in 99-100 % of bins, 180 Hz-12 kHz, all three violins (`cnsm.DELAY_S`). The
  sign is as stored. Above ~12 kHz the hammer's band ends.
- **The fit:** the measurement includes the bridge (its hill at 2.2-2.8 kHz), so a measured
  body is modes driven directly at the bridge's top (`body.direct_state_space`), no separate
  bridge. Poles by vector fitting 180 Hz-6 kHz, masses by non-negative least squares, then
  every mode's frequency, Q and mass refined on log Y (level and phase); above 6 kHz
  statistical modes (spacing from the fit's top octave, Q from the measured scatter in dB,
  their level fitted with the modes on the data to 12 kHz); the modes above the data as one
  compliance (a damped mode at 40 kHz: modal analysis' upper residual; without it the
  fitted modes' mass lines put 6-12 kHz 5 dB high). 59-66 modes; **1.0 dB rms, median 0.6
  dB** from the mean measurement 180 Hz-6 kHz (the measurements' own spread ~0.5 dB), 2.7-3.5
  dB rms 6-12 kHz. Above 12 kHz (no data) the residual makes it rise.
- **Radiation** stays provisional: each mode's area scales as sqrt(its mass at the bridge)
  from the signature modes' (`body.with_areas`); a note at mf is ~0.2 Pa peak at 1 m.
- The provisional body was far off: 2-4x too high at 500-1000 Hz, 3-4x too low above 2.5 kHz
  (the plot's last panel). `violin.BODY_VIOLIN = "Stoppani"`.

## VN1 revisited: S08's protocol (2026-11-30, second session)

S08 measured where *established* Helmholtz motion survives: an attack that sets it up, the force
moved to the target over 0.5 s, the last 0.3 s classified (a slip is dv < -2 v_B). Under that
protocol (`scripts/violin_schelleng.py --protocol s08`, -> `reports/violin/schelleng/s08_*`,
an attack found per beta) the model matches the real violin: c_lower 0.40-0.59 mN (S08 0.69),
c_upper 70-108 mN (S08 91) at beta 0.06-0.13. The first session's "narrow region" was the
protocol: from rest, multiple slipping is a second stable regime and the attack's outcome is
chaotic (0.2 % of force flips it; `test_a_stiff_twist_is_no_twist`). Torsion (`TORSION`, off)
helps some bow positions and loses others: not adopted. `scripts/violin_attacks.py` (beta 0.09,
8 forces x 5 ramps x 3 jitters, -> `reports/violin/attacks/`): from rest 22 % of attacks reach
Helmholtz; 46 % with 10 ms ramps (11 of 12 at 0.34-0.84 N), none with 200 ms.

## VN2: the radiation, fitted to the same violin's recordings (2026-11-30, third session)

The user heard the takes as harsh. Measured (third octaves re 400-1300 Hz): the model 8-15 dB
too bright above 2.5 kHz against both the CNSM Stoppani's recorded scales and the Iowa violin,
while its bridge force in Helmholtz motion is the ideal sawtooth to ~3 dB up to 10 kHz. So the
excess was the radiation:
- **A bug:** `body.direct_state_space` dropped the force's direct part of each mode's
  acceleration (x'' = a-row . x + F / m), which gave every mode above a frequency a false
  -A F / m there and cut each mode's mass line above its resonance. Now `Body.dp`, the engine
  adds `dp * F` (`test_a_modes_radiation_above_its_resonance_is_its_mass_line`).
- **The law** (`body.Radiation`, `body_fit.radiation`; `scripts/violin_radiation_fit.py` ->
  `config/violin/radiation/stoppani.json`, `reports/violin/radiation/`): a sawtooth over a G
  major scale (G3-G6) through the model's radiativity (`body_fit.modal_radiativity`, closed
  form) against the CNSM's 90 Stoppani scales (13 players), the statistical areas' level, knee
  and slope fitted on the expected spectrum over 8 draws from 400 Hz up (the recordings
  disagree below: CNSM's 15-20 dB stronger at 250-400 Hz than Iowa's, rooms and microphones):
  areas x 17.7 (300 / f)^1.38 (the knee at its bound: a power law; a plate mode's net volume
  velocity cancels more as its cells shrink, edge radiation below coincidence). **Superseded by VN4's refit through the bow's own rounded corner (no roll-off).** 7.5 -> 1.8 dB
  rms; the Iowa violin (held out) 7.0 -> 5.9 dB. The played draw is the one nearest the
  recordings of 64 (`unit` 53, 2.85 dB; the median draw 4.4): `violin.body()` takes it. A0's
  and the plate modes' areas stay provisional (freeing them ran them to their bounds). The fit
  absorbs what the bow lacks (a real Helmholtz corner's rounding) and the room's colour.
- In the time domain (`reports/violin/listen/`) the open D above 2.5 kHz went from +10..+17 dB
  to within a few dB of Iowa's to 5 kHz; 6-10 kHz is still 5-10 dB bright, and the phrase 6-8
  dB bright above 5 kHz against the CNSM scales.

## VN3 (part): a human's variation (2026-11-30, third session)

The user heard the takes as perfectly consistent. `player.perform(natural=True, vibrato=True)`,
the instrument's defaults in `violin.perform` (the studies' `player.perform` defaults off), all
from the CNSM dataset:
- **The bow's wander** (`WANDER_*`): its motion capture (the Stoppani's player, phase 2,
  `Open_strings`, 17 strokes of 2.4-3.1 s at 18-29 cm/s, from the hair and string markers; the
  marker string is 328 mm, as the model's): within a stroke less a quadratic trend, speed sd
  8.6 % at a median 1.4 Hz, the distance from the bridge sd 1.7 mm at ~0.5 Hz. The force isn't
  captured: provisional, as the speed's, independent.
- **The vibrato** (`VIBRATO_*`): the session 1 scales' held notes with vibrato (25 of 242, four
  players): 6.05 Hz, half the swing 15.7 c, 4.7 c over a note's first 0.2 s, so it starts at 0.3
  of its depth and grows over 0.3 s (was 5.5 Hz / 20 c, always on). The Iowa notes have none.
- **Intonation** (`INTONATION_CENTS` 10.6): the sd of one player's repeats of one stopped note
  in the scales (171 notes, 63 groups).
- **The attack** (`ATTACK_S` 0.05 -> 0.02, `BITE` 3.2 over `BITE_EASE_S` 0.15): the force peaks
  at 3.2 x the note's and eases back, as S08 establish Helmholtz motion; provisional, chosen on
  the listening phrase (8 of 10 notes Helmholtz at 3.2 with the variation; 6 at 2.4, 5 at 1.6;
  without the bite or the variation 2-4 of 10). An accent: a real player's gentler attack would
  need the bowed string's missing physics.
- **The rosin's hiss, not built:** the Iowa open D's floor between harmonics is -40 / -23 / -5
  dB re them at 1-2 / 2-4 / 4-8 kHz (the model's -52 / -40 / -38): a real violin's top octave
  is half noise. A broadband or high-band (3-12 kHz) fluctuation of the friction
  (`ROSIN_NOISE`, off) at a tenth of that hiss already knocks the model's Helmholtz motion into
  multiple slipping: the same fragility as the attacks'.

Tests `tests/test_violin_variation.py`. The listening set `scripts/violin_listen.py` ->
`reports/violin/listen/` (the second session's set in `before/`).

## VN4: the bow's contact, and the rosin's hiss (2026-11-30, fourth session)

The user asked for the hiss with all of VN3's recommendations. `engine.BowModel` (with no
options the old point bow, bit for bit: `test_the_default_bow_model_is_the_old_point_bow`),
`violin.bow_model(kind)` (`point`, `thermal`, `ribbon`, `full`), the instrument's `violin.BOW =
"full"`:
- **Thermal friction** (`varimu/violin/thermal.py`, after Woodhouse, Acta Acustica 89 (2003)
  355-368, W03, read from euphonics.org's copy): the coefficient a function of the contact's
  temperature only, Coulomb's within a step at the temperature the last step left (W03's
  Friedlander intersection, unique); the heat is friction x sliding speed over an area
  proportional to the normal force; the temperature is the heat conducted into the string and
  the bow (W03 Table I's materials and its 250 um contact radius at 1 N), through the mean
  temperature of a uniformly heated disc on two half-spaces in parallel (W03's own Green's
  function is in its reference [8], not open; this one's short-time limit is the 1-D kernel
  through the effusivities, W03 eq. 3's only parameter), 30 positive lags fitted to 0.8 %
  (`test_the_heat_kernel_is_the_disc_on_two_half_spaces`). The rosin's law mu(T) is W03 Fig.
  3's (Smith & Woodhouse's rosin): 1.2 at ambient, falling ~linearly over 40 K to 0.35, then
  flat. The contact runs ~35 K above ambient in Helmholtz motion (W03: 17-31 K, broadly as
  Pickering measured). Two wrong turns kept as `thermal.LAW` options: mu(T) calibrated on the
  bowing contact itself so steady sliding gives S08's curve ("steady": 6x too shallow, no
  attack reached Helmholtz motion), and W03's shape between S08's levels 0.8 / 0.4
  ("w03_s08": a contact that never cools to ambient never reaches 0.8, the Helmholtz region
  1.3-2.5x above S08's forces).
- **The ribbon** (Pitteroff & Woodhouse 1998): contact points across S08's 10 mm, as many as
  the grid allows two spacings apart (G 4, D 3, A and E 2: their spreading vectors don't
  overlap, so the explicit scheme couples nothing within a step), the force shared, each
  sticking, slipping and heating on its own.
- **Compliant hair:** each point on a massless spring along the bowing direction, the ribbon's
  stiffness at the bow's middle E A (1 / L1 + 1 / L2) = 1.25e5 N/m (`violin.HAIR_K_N_M`,
  provisional: ~160 hairs of ~0.18 mm, E ~5 GPa).
- **Torsion** (VN1's grids): as W03 found, "only a very minor influence" with thermal friction;
  left off.
- **The rosin's hiss** (`player.ROSIN_NOISE` 0.1, `ROSIN_BAND_HZ` 50-1000 Hz, `rosin_noise`):
  each point's own fluctuation of its friction (`Controls.rosin`).

Attacks from rest (`scripts/violin_attacks.py`'s grid, open D, beta 0.09, 8 forces x 3 ramps x 2
jitters; VN4's runs by a scratch harness on `violin_schelleng._play`, which now takes the bow
from `VIOLIN_BOW` / `--bow`):

| bow | torsion off | torsion on |
|---|---|---|
| point, friction curve | 31 % | 2 % |
| ribbon + compliant hair, friction curve | 65 % | 35 % |
| thermal point (W03) | 50 % | 62 % |
| **full: ribbon + hair + thermal (W03)** | **65 %: every attack 0.34-0.84 N, any ramp** | 71 % |

S08's protocol (`violin_schelleng.py --protocol s08 --bow full`, -> `reports/violin/schelleng/
s08_stoppani_full*`): c_lower 0.39-0.59 mN (S08 0.69), c_upper 72-105 mN (S08 91), an
established Helmholtz region at all five bow positions (the point bow's: 0.40-0.59 / 70-108 at
four). The ribbon on the friction curve alone finds none at beta 0.04-0.06 and its upper limit
falls short (47-73 mN). With torsion: the same but c_upper 32 mN at beta 0.04.

**The corner:** the full bow rounds the Helmholtz corner: its bridge force re 1 / n -13 dB at
2-4 kHz, -22 at 4-8 kHz, -30 at 8-12 kHz on the open D (the point bow's -3 / -6 / -12). The
radiation was refitted through it (`violin_radiation_fit.py --bridge full`, the bow's rounding
measured on G3 / D4 / B4 / G5 from keys): the high modes' areas need no roll-off now (slope 0,
x 3.8): the darkness is the bow's, not a filter's. 3.5 dB rms on the expected spectrum, the
played draw (unit 1) 2.8 dB, the Iowa violin (held out) 4.7 dB (VN2's sawtooth fit: 5.9).

**The hiss:** on the full bow the rosin's fluctuation keeps Helmholtz motion where VN3's point
bow lost it at a tenth of the level. Flat to 12 kHz it matched Iowa's floor between harmonics
but brightened the top 4-9 dB past the recordings; below 1 kHz it still jitters every slip, and
the stick-slip spreads that over the whole band: the open D from a key -30 / -26 / -16 dB re the
harmonics at 1-2 / 2-4 / 4-8 kHz (Iowa -40 / -23 / -5; no hiss -50 / -44 / -33), its spectrum
above 2.5 kHz within ~5 dB of Iowa's. At 0.1 notes speak as often as without hiss; 0.15 lost
some held notes.

**Played** (`scripts/violin_listen.py`, three seeds): held G3, D4, B4 Helmholtz every time
(with BITE >= 2; G3 needs it); the phrase 73 % at BITE 3.2 (50 % at 1.0); **G4 on the D string
multiple-slips in two takes of three, with or without hiss** (not a body resonance: the
admittance at 392 Hz is below A4's): open. The phrase's spectrum above 5 kHz -5..-15 dB re
400-1300 Hz (the Stoppani's recordings -9..-19; VN2's -1..-8).

Tests `tests/test_violin_contact.py`. The listening set `reports/violin/listen/` (VN3's in
`vn3/`, the second session's in `before/`); speed ~5x slower than real time per note in Python.

## Repertoire: the Méditation from Thaïs (2026-11-30, fifth session)

The user asked for a fairly complex phrase from the repertoire, played from the score's
notation (not a bare MIDI file): `scripts/violin_meditation.py` -> `reports/violin/repertoire/`
(two seeds; per note the string, finger, stroke and motion in the JSON).
- **The score:** Massenet's Méditation, Marsick's arrangement for violin and piano (the Russian
  edition, cantorion.org/music/723, "Licence: Public domain"; mfiles' MIDI is "all rights
  reserved", not used). The violin's bars 3-15 transcribed: the theme, its restatement and the
  climb to the climax's F#6, 57 notes in 30 strokes, ~57 s. Pitches read off the scan's pixels
  against its staff lines (scratch tools; page 2 is printed rotated, so bars 15-21's dense
  triplets were left out rather than guessed).
  **Corrected 2026-11-30 (session 9, the user heard it):** bars 4 and 12's half notes are B5, not A5 (each head
  sits above the first ledger line, which touches its bottom; bar 12's carries a cautionary natural); the takes
  re-rendered, the A5 ones in `reports/violin/repertoire/before_b5/`. Re-checked on the scan at the same time: bar
  11 (F#5, D5 with a cautionary natural, A4 D5 F#5), bar 13's last sixteenth (A5: its ledger through the head's
  centre), bar 14 (C natural 6, D6, E6); the other bars' notes were not re-checked.
- **The notation kept:** slurs as the bow's strokes, `player.perform(strokes=)`: a legato note
  starting a stroke turns the bow without stopping (a `LEGATO_BITE` 1.6x attack), and a stroke's
  speed and force are cut together so the stroke fits `BOW_PLAN` 0.85 of the bow (a player's bow
  distribution: the opening's 2.8 s F#5 is played slower, not split); ties merged; triplets and
  the quintuplet; tenuto +0.05 velocity; dynamics and hairpins as velocity; Andante 54 bpm
  (provisional); bar 10's rall. to 0.8, a tempo at 11; vibrato and the human variation on.
- **Found and fixed:** a key re-pressed before its release (the score's repeated B5 across a
  slur, bar 8) was ended by the first press's release: the bow stopped for a second (`player`
  now counts presses; `test_a_key_pressed_again_before_its_release_keeps_sounding`).
- **Motion:** 84 % of the notes Helmholtz in both seeds (82 % before that fix); the misses cluster at
  the climax, bars 13-15 on the E string in high positions at più f / f (multiple slipping or
  raucous). Scaling each string's force by its wave impedance (Schelleng: F_max ~ Z0 v / beta;
  `violin.force_scale`, an option) made it worse (65-68 %) and didn't save the climax: open.

## Soft playing (2026-11-30, sixth session)

The user heard the Méditation (`before_soft/`) as loud and scratchy with a very sharp attack,
not played gently. `scripts/violin_soft.py` (`palette`, `attacks`, `compare`) ->
`reports/violin/soft/`; tests `tests/test_violin_soft.py`.

**The references.** Schoonderwaldt's KTH thesis (2009, "Mechanics and acoustics of violin
bowing", kth.diva-portal.org diva2:133385; Papers II and IV and chapter 4), read from its figures:
- Fig. 2.14 (three violinists, sustained détaché, D / A / E strings' mean): half notes pp 18 cm/s,
  0.11 N, beta 0.18; mf 28 cm/s, 0.35 N, 0.12; f 30 cm/s, 0.93 N, 0.075. Whole notes: half the
  speed, the same force, beta ~0.8x (the G string takes more force at mf / f).
- Figs. 2.4-2.5 (bowing machine, monochord D, Helmholtz cases): the spectral centroid rises from
  ~0.97 kHz at 58 mN to ~2.45 kHz at 1.47 N; beta barely matters; faster bowing is duller (Fig.
  2.17's regression on players).
- Fig. 4.1 (162 attacks, stopped D): soft attacks 0.2-1.2 m/s^2 at 0.05-0.4 N, neutral 1-2.5 m/s^2
  at 0.2-0.6 N, strong 3-10 m/s^2 at 0.5-2.8 N, soft ones at large beta.
- Paper I: a real string's lower force limit doesn't depend on bow speed (5-20 cm/s) and falls
  steeply with damping; Guettler & Askenfelt's acceptance limits: pre-Helmholtz transients of
  50 ms (prolonged periods) and 90 ms (multiple slipping).
- The Iowa violin (same gain across a string's dynamics): pp sits 10-20 dB under ff; at 5-10 kHz
  pp is 10-15 dB darker than ff; its onsets rise 10 -> 90 % in 0.8-1.4 s at pp, 0.55-0.7 s at mf,
  0.18-0.36 s at ff, and a pp onset is no brighter than its held note.

**1. Brightness: the map, not the contact's physics.** On the instrument's bow (S08's protocol,
`palette`), the bridge force's corner follows force as on his bowing machine: at beta 0.09 and
10 cm/s the centroid goes 1.01 -> 1.80 kHz from 0.065 to 0.75 N (his 1.15 -> 2.15 kHz, 0.1 -> 1
N), 4-8 kHz re 1 / n -22 -> -8 dB; faster is duller, beta weak. So the model's p was bright
because the player played it with an mf force (0.28 N) and a 3.2x bite (0.9 N for ~0.15 s
of every attack). `player.DYNAMICS_POINTS` is now Fig. 2.14's (velocity 0.2 pp, 0.5 mf, 0.7 f; a
provisional ff at 0.9), and a stroke slowed to fit the bow keeps its force and moves toward the
bridge (`BETA_PER_SPEED` 0.3, his whole notes) instead of cutting the force with the speed.

**2. Attacks: Guettler's, as players start a note.** `player.ATTACK = "guettler"`: the bow set on
the string at the note's force (`SETTLE_S`), then accelerated uniformly at
`attack_accel(velocity)` (0.5 / 1.5 / 4 m/s^2 at pp / mf / f: Fig. 4.1's soft / neutral / strong),
no bite (`BITE` 1, `LEGATO_BITE` 1; `ATTACK = "bite"` is the old attack). On a stopped G4 (Fig.
4.1's note; `attacks`) Guettler's attack at pp's 0.12 N and beta 1/5.5 speaks in 23-36 ms for
every acceleration 0.25-2 m/s^2 (under 50 ms); near the bridge (1/8.4) soft forces never speak
(players use a large beta for soft attacks); the force raised with the speed (the old way) takes
100-600 ms at soft forces. A soft note from silence now reaches its speed in ~0.3-0.4 s.

**3. The thermal contact's bow side moves.** At the measured forces the Méditation lost Helmholtz
motion (47-53 % of notes) and held mf notes broke into multiple slipping after ~2 s; neither the
attack, the hiss, the wander nor the vibrato mattered (ablations): the contact crept to 40-50 K
above ambient (W03's simulations: 17-31 K) and W03's rosin law reached its floor. VN4's heat
kernel had both half-spaces standing still, but the hair slides past the contact at the bow's
speed (Peclet number ~100). `thermal.disc_impedance(..., v_m_s)` is Jaeger's moving heat source
(checked: the standing disc's 8 / (3 pi), and the exact high-Peclet limit 0.6885 / sqrt(Pe)
within 4 %); `violin.bow_model("full", speed)` builds the kernel at a run's median bowing speed
(`bowing_speed`), `"full_static"` is VN4's. Now: the contact runs 21-24 K, held mf notes stay in
Helmholtz motion for 3 s in every seed, the Méditation's bars 3-10 are 97 % Helmholtz at the
measured forces (the 1.5x force a standing bow needed, `FORCE_COMPENSATION`, is back to 1). S08's
protocol: c_lower 0.36-0.40 mN (S08 0.69; standing 0.39-0.59), c_upper 49-72 mN (S08 91; standing
72-105, one step of the grid's 1.5x): a cooler contact grips harder; at playing speeds the upper
limit stays far above the players' forces. The cooler contact rounds the corner less, so the
radiation was refitted through it (`violin_radiation_fit.py --bridge full`): the statistical modes'
areas x 3.81 -> x 2.87, still no roll-off, the Iowa violin (held out) 4.6 dB rms (VN4 4.7); the old
law is in `reports/violin/radiation/before_soft/`.

**4. A fixed playback level.** `varimu.violin.playback.finish`: 0 dBFS = 2 Pa peak at 1 m (100 dB
SPL), one gain for every take, the plate's send fixed (its response energy-normalized, 0.3); the
take's SPL at 1 m in its JSON (`spl_db_*`, `section_spl_db`). The Méditation and the listening set
use it; the Iowa notes are scaled by one constant (`violin_listen.IOWA_PA_PER_UNIT`: Iowa's mf open
D held level = the model's mf open D), so their pp / ff sit at Iowa's own distances.

**Also measured, not changed:**
- The rosin's hiss: Iowa's floor between harmonics re them at 4-8 kHz is -16.5 dB at pp, -24 at
  mf, -31 at ff, but Iowa's pp is 10-20 dB quieter, so a fixed microphone / room floor would rise
  as much: the recordings can't tell whether a lighter bow hisses relatively more. The model's hiss
  scales with the force (relatively ~3 dB less at pp).
- The stationary-bow interim takes: `reports/violin/repertoire/soft_measured_forces/` (the map and
  attacks on VN4's bow, 47-53 %) and `soft_static_bow_force1.5/` (with 1.5x force, 65-72 %).

**Result** (`reports/violin/repertoire/meditation{,_take2}.*`, seeds 1 / 2; `compare_*.json` in
`reports/violin/soft/`):
- Helmholtz motion in 93 % / 96 % of the notes (VN4's takes 84 %); **the climax on the E string
  speaks** (bars 13-15, item 1 of the old list: the overheated contact too). The listening set
  (`reports/violin/listen/`, the old one in `before_soft/`): every held note and 10 of 10 phrase
  notes Helmholtz (VN4: 73 %).
- Levels at 1 m: the pp restatement 59-60 dB SPL, the p theme 61.5-62.5, the hairpins 65.5, the
  climax 68 (VN4 normalized each take to -20 LUFS). Iowa anchored at mf: D4 pp / mf / ff 55 / 66.6
  / 72, B4 52 / 67 / 75. The model's range pp -> f is ~8 dB where Iowa's pp -> ff is 17-23.
- Brightness (third octaves 5 / 6.3 / 8 / 10 kHz re 400-1250 Hz, against Iowa on the same notes
  and strings): the p theme -4.9 / -6.1 / -14.1 / -16.2 (seed 2: -5.4 / -5.6 / -12.9 / -15.6),
  Iowa mf -4.8 / -9.2 / -14.3 / -19.2, Iowa pp -9.4 / -17.0 / -17.9 / -25.0, VN4's take -3.5 /
  -5.3 / -12.9 / -14.7: within 0-4 dB of Iowa's mf, still 4-9 dB brighter than its pp. The pp
  restatement sits about at Iowa's mf-ff (-1.1 / -3.5 / -11.9 / -12.8 against pp -5.6 / -11.7 /
  -17.2 / -20.0). The climax at Iowa's ff (8 kHz 1.7 against 1.5).
- Why pp is still bright: the radiation law is fitted so that the model's bridge force at
  velocity 0.5 (mf, the rounding measured on four held notes) gives the CNSM players' recorded
  scales, whose dynamic isn't stated. The force map darkens pp re mf as the physics does (the
  palette: 4-8 kHz ~3-6 dB from 0.11 to 0.35 N), but if the CNSM scales were played louder than
  mf, every dynamic is too bright by that much. Checked only against Iowa, a different violin in
  another room: the absolute comparison mixes instruments.
- The interim takes (`soft_measured_forces/`, `soft_static_bow_force1.5/`) are VN4's standing
  bow; `before_soft/` is VN4's player and level.

### The anchor (2026-11-30, seventh session)

`scripts/violin_anchor.py` (`bowing`, `spectra`, `ladder`) -> `reports/violin/soft/anchor_*.json`;
`cnsm.mocap_takes` / `markers` / `bowing` / `mocap_audio`; tests `tests/test_violin_anchor.py`.

**The CNSM scales' dynamic.** The paper (arXiv 2605.18305, section 2.4.2) states no dynamic and no
calibration: a large dry room (~100 m^2), a DPA 4010 pair above the player, the gain fixed across
sessions. Two routes:
- *The bowing* (`bowing`): the motion capture (the Test Violinist, OptiTrack at 120 Hz) gives the
  bow's speed and its distance from the bridge (the hair's and the string's marker lines, their
  closest approach). Schoonderwaldt's beta is relative to the *vibrating* length (his thesis: "0.03
  (7 mm)", a stopped fourth), so Phase 1's takes, which have audio, give each frame's stopped
  length from its pitch. The Phase 1 scale (the ~36 s scale the 13 players recorded in sessions
  1-2) on all three violins: **v / beta 3.4-4.5 m/s, median ~3.8** (v ~40 cm/s, beta 0.10-0.14):
  his **f** (Fig. 2.14: pp 1.0, mf 2.3, f 4.0 m/s). The repertoire excerpts: Bach 1.8-3.8,
  Mozart 1.9-3.6 (mf-ish), Glazounov / Tchaikovsky / Sibelius 3.2-5.5. Phase 2's scale (a slower
  chromatic one, no audio): v / x 10-14 /s, about f too. The force isn't captured.
- *The spectra* (`spectra`): the CNSM scales are 7-13 dB darker than Iowa's notes at 2.5-4 kHz at
  *every* Iowa dynamic (microphones above the player, other violins, other rooms), more than Iowa's
  whole pp -> ff change: this route can't place the dynamic.

So the anchor is f (`violin_radiation_fit.ANCHOR_VELOCITY` 0.7, the player's map).

**A bug in the fit, found on the way.** On held notes from keys (`ladder`: a fourth above each
open string and the open strings, pp / mf / f / ff) the model was 5-12 dB *brighter* than Iowa at
5-10 kHz at every dynamic, while the fit's own prediction put it 8 dB darker. The simulator
radiates exactly as the fit's closed form (`body_fit.modal_radiativity`: within 0.7 dB to 11 kHz
on a held D4). The fit weighted every scale note's sawtooth by one corner rounding averaged over
G3 / D4 / B4 / G5, but the rounding depends on the note (at 8 kHz, f: G3 -24 dB re 1 / n, D4 -21,
B4 -12, G5 -10). A scale's top octaves come from its E-string notes, which the mean made too dark,
so the fit put their brightness into the radiation and every note played through it came out
brighter. Now (`--rounding per-note`, the default) every note G3-G6 (35, all Helmholtz) is played
from a key at the anchor's velocity and its own bridge force goes into the fit (cached in
`cache/violin/bridge_notes_*.json`, ~2 min).

**The law** (`config/violin/radiation/stoppani.json`; the old one in
`reports/violin/radiation/before_anchor/`; studies in `anchor_study/`):

| fit | statistical areas | rms vs CNSM (played unit) | unit |
|---|---|---|---|
| mf, mean rounding (session 6) | x 2.87, flat | 4.74 (3.93) | 1 |
| f, mean rounding | x 2.68 (300 / f)^0.18 | 4.53 (3.63) | 1 |
| mf, per note | x 5.20 (300 / f)^0.56 | 4.14 (3.36) | 53 |
| **f, per note (adopted)** | **x 6.66 (300 / f)^0.74** | **3.40 (2.94)** | **53** |

A second pass on unit 53's mechanics: x 6.63, the same slope (a fixed point). The high modes'
areas fall again above the knee, as VN2's first fit found before the bow's rounding was in it.
S08's limits are unchanged: its protocol builds `vn.body(1)` and the areas don't enter the
mechanics (the played instrument's tail draw above 6 kHz moved, 1 -> 53).

**Checked against Iowa** (held notes, `ladder`; bands re the summed power 400-1250 Hz,
`thirds_re_energy`: a held note leaves some of those bands empty, and `violin_soft.thirds_db`'s mean
of band dB sinks with the valleys, which are far deeper in the model than in a recording). Model -
Iowa at 5 / 6.3 / 8 / 10 kHz:

| | before | now |
|---|---|---|
| pp vs Iowa pp | +9.0 / +8.5 / +7.5 / +8.1 | +6.3 / -0.7 / +0.7 / +1.1 |
| mf vs Iowa mf | +3.7 / +7.2 / +2.7 / +8.0 | +1.1 / -1.3 / -3.7 / +0.5 |
| ff vs Iowa ff | +7.3 / +9.8 / +7.3 / +11.8 | +5.5 / +0.6 / +0.2 / +4.7 |

Per string at pp (mean 5-10 kHz): G -0.1, D +4.8, A +7.1, E -4.3 dB; the model's string-to-string
contrast is smaller than Iowa's (its E notes darker, its A / D notes brighter). The radiation now
plays ~2.5 dB quieter (the fit fixes only the shape; the level follows the provisional areas), so
Iowa's one constant moved with its anchor (`violin_listen.IOWA_PA_PER_UNIT` 2.01 -> 1.51: Iowa's mf
D4 = the model's d4_played, 64.4 dB SPL). Levels on the held notes, pp / mf / ff: model 56.5 /
64.2 / 72.4 dB SPL at 1 m, Iowa 55.8 / 63.1 / 72.4.

**The Méditation** (seeds 1 / 2; `before_anchor/` the sixth session's takes; `compare_*.json`):
model - Iowa pp on the same notes at 5 / 6.3 / 8 / 10 kHz: the p theme +3.6 / +2.3 / -2.4 / +2.2
and +3.7 / +2.9 / -1.2 / +3.3 (it sits between Iowa's pp and mf); the pp restatement +5.3 / +2.6
/ +1.3 / +3.0 and +6.1 / +1.5 / +2.0 / +3.2 (was +4.5 / +8.2 / +5.3 / +7.2); the climax between
Iowa's mf and ff. Helmholtz 95 % / 96.5 % (misses: A4 on the D string at bars 5 and 11 in both,
multiple slipping; B4 on the D string at bar 8 in seed 1). Levels at 1 m: p 58, hairpins 63.5,
pp 54.5, climax 64 dB SPL. The listening set (`reports/violin/listen/`, the previous one in
`before_anchor/`): every held note and 10 of 10 phrase notes Helmholtz.

### The dynamic range (2026-11-30, seventh session)

The map is right: on held notes the model spans pp -> f 12.3 dB and pp -> ff 15.9 dB (Iowa pp ->
ff on the same notes 16.6), its levels following 20 log (v / beta) as Schoonderwaldt's Fig. 2.16
(20 dB per decade, R^2 0.90; the model pp -> mf 7.8 dB for 7.4, mf -> f 4.5 for 4.7). In the
Méditation the sections' levels follow their bowing exactly: 20 log of the time-weighted v / beta
predicts p 2.5, hairpins 6.5, pp 0.6, climax 8.8 dB (pp -> climax 8.2), the take gives 9.5. The
range is the score's: the excerpt's loudest is "più f" -> f (velocity 0.6-0.72, only its last note
at f), and the climax section includes its crescendo from 0.25; there's no ff. The bow plan
(`BOW_PLAN`'s slower long strokes, beta toward the bridge) costs only 1.2-1.6 dB (without it: p
2.9, climax 10.4). Iowa's pp -> ff 17-23 dB on the Méditation's notes is a range the excerpt
never asks for. Nothing changed.

### The listener (2026-11-30, proposed, not built)

Today the sound is the pressure 1 m from the body, an omnidirectional sum, anechoic. A listener in
a hall hears the reverberant field, set by the radiated power (for a violin darker than its
near-axis sound above ~1 kHz), plus air absorption and their own head. Three steps, cheapest
first:
- **L1, the take in a room (no new physics, hours).** The dry take as a source of the Room view
  (`varimu/rooms/`, a scene with `room: {preset: vaulted_hall | stone_chapel | wood_live_room}`)
  heard by the virtual head (`head: pp4-pinna130`, the user's) at 3-8 m, rendered with
  `scripts/room_print.py` (the room's responses cached by geometry). Missing: directivity (the
  model's omni sum makes on-axis and power the same, so the hall's darkening by directivity isn't
  there).
- **L2, a measured directivity (a day).** A violin's radiation per third octave from a published
  database: TU Berlin's (Shabtai, Pollow, Weinzierl et al., JASA 141 (2017) 1246, 41 instruments
  as spherical harmonics; its licence to check) or Pätynen & Lokki (Acta Acustica 96 (2010), 22
  microphones around orchestral instruments), as a new `varimu.rooms.directivity` kind
  (coefficients per band) beside the cap-on-sphere presets. The source's power response then
  feeds the diffuse field. (Model knowledge, to verify: a violin is near omni below ~600 Hz and
  lobed above ~1 kHz, its top plate's normal favoured.)
- **L3, Weinreich's directional tone colour (research).** Above ~1 kHz each body mode radiates
  its own pattern (Weinreich, JASA 101 (1997) 2338), so the timbre depends on direction and the
  vibrato's frequency modulation becomes an amplitude modulation that differs per direction (part
  of why a violin sounds alive in a hall). The model: a pattern per mode (low-order spherical
  harmonics, drawn for the statistical modes as their areas are), the body's output K
  spherical-harmonic channels instead of one pressure, each through the room as such a source
  (GPU, roomsim). Checked against L2's database: its per-band variability.

Suggested: L1 first; L2 if L1 sounds right; L3 only on the user's go.

**Open (soft playing):** the 5 kHz band at pp (+5-6 dB over Iowa's pp in the Méditation, +6 on held
notes); the strings' brightness contrast (the model's E darker and A / D brighter than Iowa's);
the absolute level (the fit fixes the radiation's shape, the level follows provisional areas;
Iowa's calibration is anchored on the model, so no reference fixes it); A4 / B4 on the D string
multiple-slipping at p; the kernel at one speed per run (a bow change's slow moment heats as if
moving at the median speed); the upper limit at 10 cm/s 20-45 % under S08's; the hiss at pp
(unresolved by the recordings); the listener (above).

## The strings' losses (2026-11-30, eighth session)

**A bug since the first session:** `fd.losses` took Bilbao's eq. 7.29 with 6 ln 10, but the
scheme's amplitude decays as exp(-(sigma0 + sigma1 xi) t), and a displacement falls 60 dB in
3 ln 10 / rate. Every string's T60 was half its source's: the D string at S08's monochord Q 480
played as Q 240, 4 kHz at 0.7 s instead of D1's 1.4 s. Checked on the scheme's own update-matrix
eigenvalues (the D string: 1.80 s at its fundamental against the stated 3.60 s, 0.68 s at 4 kHz
against 1.4 s). Fixed: `fd.DECAY_NEPERS` = 3 ln 10 (6 ln 10 restores the old strings);
`test_a_string_decays_at_its_stated_t60`. Found because pizzicato notes decayed twice as fast as
Iowa's.

What it moved, re-measured:
- **S08's protocol** (`violin_schelleng.py --protocol s08 --bow full --name
  s08_stoppani_full_losses`): c_upper 48-70 mN (before 49-72; S08 91), unchanged; c_lower 0.24-0.27
  mN (before 0.36-0.40; S08 0.69): the lower limit falls with less damping (as Schoonderwaldt's
  Paper I found on real strings), so the real violin's lower limit comes from more damping than the
  model has; the players' forces (0.11 N at pp) are far above either.
- **The radiation** (refit per note at f): areas x 6.65 (300 / f)^0.75 (before x 6.66, ^0.74), 3.40
  dB rms vs CNSM as before: the corner barely moves, so the arco tone stays. The old report is in
  `reports/violin/radiation/before_losses/`.
- **The Méditation** (`reports/violin/repertoire/`, the previous takes in `before_losses/`):
  Helmholtz 94.7 % / 98.2 % (seed 1's misses A4 / B4 / A4 on the D string at bars 5, 8, 11; seed 2
  only bar 5's A4); levels unchanged (p 58, pp 54.6, climax 63.9 dB SPL). The listening set
  (`reports/violin/listen/`, previous in `before_losses/`): every held note and 10 of 10 phrase notes
  Helmholtz.
- Tests: two test strings (`test_violin_engine.py`, `test_a_stiff_twist_is_no_twist`) now state
  their T60s at what they played as (halved), so the tests keep the same strings; the brightness
  test bows at 0.5 N with the new S08 attack (0.752 N lies above the new upper limit at beta 0.09,
  ~0.54 N, one step of the force grid).

## Multiple slipping at p: A4 / B4 on the D string (2026-11-30, eighth session)

`scripts/violin_multislip.py` (`trace`, `crossing`, `mocap`) -> `reports/violin/multislip/`.

**Why** (`trace`: the Méditation's own controls to bar 11, slips per period in 50 ms windows): the
three misses are **not steady multiple slipping**. Each note starts with a double slip (2 slips a
period) lasting 100-250 ms, then settles into Helmholtz motion; the notes are short (0.37-0.56 s)
and the classifier starts 0.12 s in, so the transient decides the label (bar 6's long B4 has the
same 200 ms transient in seed 2 and counts as Helmholtz). Their steady bowing (0.12-0.32 N,
0.18-0.25 m/s, beta 0.11-0.19) sits well inside S08's region (F_min ~0.03 N, F_max ~0.6 N at beta
0.155 and 10 cm/s). Each is a stopped note in third position reached by a crossing from a higher
string (bars 5, 8: slurred from the E string; bar 11: a bow change from the A string). The
reference: Guettler & Askenfelt accept a multiple-slipping pre-Helmholtz transient of up to 90 ms.

**The crossing in isolation** (`crossing`: the three cases with the hand in third position, the
Méditation's velocities and variation, six seeds; settle = the time until one slip a period to the
note's end). On the corrected strings (a first run was void: a pool worker kept one job's player
constants for the next; `crossing_void_contaminated.json`):

| setting | within 90 ms | Helmholtz label |
|---|---|---|
| now (CROSS_S 40 ms) | 7 / 18 | 13 / 18 |
| the bow x 0.5 while crossing | 11 / 18 | 15 / 18 |
| the bow x 0.3 while crossing, the bow change at the dynamic's acceleration | 12 / 18 | 12 / 18 |
| a realistic crossing (CROSS_S 0.22 s, centred: the motion capture's) | 6 / 18 | 13 / 18 |
| the same, not centred / starting late / 0.18 s | 0 / 0 / 3 of 18 | 8 / 5 / 13 of 18 |
| a lead of 40 ms | 6 / 18 | 11 / 18 |
| the bow change at the dynamic's acceleration (Fig. 4.1's ratio) / at 1 m/s^2 | 5 / 6 of 18 | 10 / 12 of 18 |
| the pulp damper (Pizzicato, below), 1 / 2 kg/s at 4 mm | 2 / 4 of 18 | 6 / 4 of 18 |
| the pulp's loss at the clamp's edge, 1 / 3 kg/s over 12 mm | 2 / 2 of 18 | 10 / 9 of 18 |
| the clamp's damping 10 / 3 kg/s (Desvages' 30, "conjectured") | 4 / 5 of 18 | 16 / 14 of 18 |

The outcome swings between seeds (the chaotic attack S08's protocol found).

**The real reference** (`mocap`: the CNSM motion capture, the Test Violinist, 120 Hz; the bow's
inclination about the strings from the bridge / nut string markers and the hair's frog / tip
markers, measured about each take's own median so it doesn't wrap at +-180 degrees; four strings as
the inclination histogram's peaks; 1068 crossings in the scales and repertoire, 613 slurred):
- **slurred crossings keep the bow's speed:** median 1.02 x the stroke's speed 100-200 ms either
  side (quartiles 0.64-1.48). Players don't slow down to cross, so the slow-down that helped the
  model (11-12 / 18) is **not adopted**;
- **crossings are slow:** 92 ms from 20 to 80 % of the step (quartiles 75-142 ms); the model's 40
  ms cosine ramp does it in 16 ms. As a full cosine ramp: ~0.22 s. Not adopted yet (it didn't help
  the transients, and changes how every crossing sounds): an option for the user.

**What's open:** the transient depends most on how the stopped string is terminated: adding loss
beside the finger makes it worse, lowering the clamp's damping makes it more consistent (Helmholtz labels
16 / 18 at 10 kg/s, settling at 100-130 ms), and neither has a reference. This is the same question pizzicato's stopped
decays raise (below): how a real fingertip terminates a string.

## Pizzicato (2026-11-30, eighth session)

`varimu/violin/engine.py` (`Pluck`, `Controls.pluck_*`), `player.perform(pizz=, lh_pizz=)`,
`reference.pizz_notes` / `pluck_measure`, `scripts/violin_pizz.py` (`iowa`, `notes`, `listen`) ->
`reports/violin/pizz/`; tests `tests/test_violin_pizz.py` (6).

**The reference:** the Iowa MIS pizzicato violin (`Violin.pizz.<dyn>.sul<S>...aiff`, pp / mf / ff,
36 files, fetched 2026-11-30 to `real instrument samples/Iowa MIS violin pizz/`, 201 notes found by
onset and verified by pitch). Each note rings to silence: decays open G 2.4-2.7 s (T60), D 3.9-4.4,
A 1.5-2.6, E 2-5.8; stopped notes 1-2 s at the bottom of a string, 0.2-0.3 s high on it. Its levels
anchor nothing: the pizz files run ~13 dB hotter than the arco set and pp / mf / ff barely separate
(the open D -26 / -28 / -22 dB re full scale, its arco 16 dB apart).

**The plucking finger** (after Chadefaux, Le Carrou & Fabre, JASA 131 (2012) and 133 (2013): a
sticking phase, ~250 ms on the harp, the string pulled by the fingertip's Kelvin-Voigt pad; a
slipping phase, ~3 ms on the harp and ~0.5 ms quoted for guitarists, as the string slides off the
skin, whose friction they measured at mu 0.9-1.0): the pad a spring and damper from the string,
over its width, to the fingertip, solved implicitly like the stopping finger; when the pad's force
reaches the grip's limit the contact fades over `slip_s` and stays off until the finger lifts. Pad
1.5 kN/m (provisional: fingertip pulp, Serina et al. 1998, to verify), 2 N s/m (provisional: Hajian
& Howe 1997's order, to verify), 10 mm (the finger's thickness, Chadefaux); their fitted pad table
(Table I) has inconsistent units, so it isn't used. Checked: it lets go once at its grip, and the
string's displacement there is the force over the string's static stiffness
(`test_the_pluck_lets_go_at_its_grip_and_displaces_the_string_by_its_force`).

**The player:** a note starting in a `pizz` span is plucked: the bow lifts (always off before the
finger pulls), the left hand stops the note ahead, the right hand's finger lands `PIZZ_STICK_S` 60
ms early (provisional) and pulls so the string lets go at the note's time (within 1 ms), the grip's
limit `pizz_force(velocity)` 0.35 / 1.0 / 1.8 / 2.8 N at pp / mf / f / ff (provisional: ~0.3-3 mm of
pull); a key's release damps (a touch at the plucking point). **Left-hand pizzicato** (`lh_pizz`,
the score's "+"): an open string plucked by the fourth finger at its place in the hand's frame (in
first position 0.71 of the length from the bridge), 0.6 x the force (provisional); a stopped note
marked "+" is plucked by the right hand (a pull-off pizzicato isn't modelled).

**Fitted:** the slipping phase `PLUCK_SLIP_S` **0.8 ms** on the early spectra (16 notes at mf,
harmonics 2-8: +4 dB at 0.5 ms, -5 dB at 1.5 ms on average). The plucking point `PIZZ_X_M` 0.06 m
(the fingerboard's end) stays provisional: 0.05 and 0.075 m are within 0.6 dB rms, each notching
harmonics Iowa doesn't (a real player's point varies). Harmonics 2-8 still ~13 dB rms per note
from Iowa's (another violin's body on every note).

**Decays against Iowa** (48 notes, pp / mf / ff; `notes_x06_slip08.json`): **open strings T60
median 1.12 x Iowa's** (half within 30 %); **stopped notes 1.99 x** (22 % within 30 %), the early
decay (T20) 2.0 x. Before the losses' fix the strings decayed twice as fast and every pizz note was
~0.5 x. What was tried for the stopped notes:
- **the stopping finger's damping** (30 -> 100 / 300 / 1000 kg/s): slower (1.79 / 1.95 / 2.30 x): the
  clamp is already a near-rigid end (30 kg/s ~ 100 Z0); more damping makes it more rigid;
- **the fingertip's pulp** (`Finger.pulp_r_n_s_m`, a damper beside the clamp toward the bridge, 4 mm
  over 6 mm): 0.3 / 1 / 3 kg/s -> T60 1.26 / 1.01 / 0.78 x on stopped mf notes (T20 1.88 / 1.81 / 0.88):
  it fits Iowa, but **it breaks Helmholtz motion at p on stopped notes** (the crossing cases: 2-4 /
  18 settle within 90 ms, 4-6 / 18 Helmholtz): a lumped damper of a few Z0 reflects most of a wave (R = -r / (r + 2 Z0)),
  so the Helmholtz corner meets a second partial end. Not adopted (an option, off);
- **the same loss at the clamp's edge** (0 mm, 12 mm wide): the clamp shorts it: 1.50 / 1.68 x;
- **the second polarization** (`simulate(..., vertical=c)`, `Pluck.angle_rad`: each string's twin
  normal to the top, its end on c times the body's coordinate, the vertical admittance c^2 times the
  horizontal): at c 0.15-0.3 and 0.5-0.8 rad it changes the decays by under 3 %. No vertical
  admittance is measured; not adopted (an option, off; `test_the_second_polarization_at_no_coupling_
  is_the_first_alone`).

So the done-when (within ~30 % of Iowa's decays) holds for open strings, not for stopped ones: the
finger's termination is the open physics (with item 1's transients).

Also open: the damping touch only takes a note 6.4 dB under the undamped one in 0.15-0.25 s (the
same lumped-pad reflection); the levels (the model's mf pizz peaks ~70 dB SPL at 1 m; Iowa can't
anchor them); a pluck's direction (one polarization: in the bowing plane); sympathetic strings
ring freely (A5 on the E string rings 4-5 x Iowa's: the open A's second partial at 880 Hz).

**Listening** (`reports/violin/pizz/listen/`, at the fixed playback level, each with `_plate`):
`phrase_pizz` (the listening set's phrase plucked; its arco take `reports/violin/listen/phrase.wav`),
`open_strings` (G D A E, each by the right hand then the left), `scale_dynamics` (D4-D5 at pp / mf /
ff), `arco_pizz` (A major arpeggios, a bar arco, a bar pizz, twice), `note_D_62` / `note_D_64` /
`note_A_71` / `note_E_81` beside `iowa_*` on the same notes (Iowa matched to the model's level over
the first 0.5 s).

## The finger's termination (2026-11-30, ninth session)

`scripts/violin_finger.py` (`reflection`, `q`) -> `reports/violin/finger/`; the pizz and crossing studies take
the stop's stiffness and width (`violin_pizz.py --set FINGER_K= FINGER_W=`, `violin_multislip.py`'s `finger_k*`
settings, `violin_schelleng.py --stop 1.032 --finger-k`); tests `tests/test_violin_finger.py` (3).

**The references found:**
- **S08 Table VI-VII** (Schoonderwaldt, Guettler & Askenfelt 2008, its open copy): the same D string on a violin,
  open and stopped by "a piece of expanded polystyrene" clamped against it, "adjusted to be similar to the damping
  of a finger in normal playing conditions by comparing the decay times of pizzicato notes"; plucked with a copper
  wire at beta ~1/18: tau1 open 0.448 s (Q 410), stopped 0.296 s (Q 281, x 0.661; f1 ~303 Hz, the clamp ~10 mm from
  the nut). Bowed: c_lower 0.69 -> 1.56 mN (x 2.26), c_upper 91 -> 103 mN (x 1.13). This is the measurement of a
  stopped versus an open string on one violin the handoff asked for.
- **The fingertip's shear impedance** (Wiertlewski & Hayward, Rev. Sci. Instrum. 83, 2012, Fig. 11; web:
  mwiertlewski.github.io/pdf/pub/2012-MW-VH-RSI.pdf): at 0.6 N of push a spring (~450 N/m) below 100 Hz, a damper
  of ~0.7-1 N s/m above 150 Hz, an apparent mass of 0.2 g. That is 2-4 Z0 of a violin string: a string held by the
  pulp alone would lose most of a wave at every reflection, so a stop is the fingerboard's grip with the pulp beside it.
- **Real players' transients** (Guettler & Askenfelt, quoted in Schoonderwaldt's thesis 1.4): in professional
  performances 20-50 % of attacks "perfect" (5 ms of aperiodic start allowed), up to 80-90 % within the acceptance
  limits (50 ms of prolonged periods, 90 ms of multiple slipping).
- **Fletcher & Sanders** (JASA 41, 1967, Fig. 15): stopped notes whose partials meet an open string's ("E on the D
  string", "D on the G string") have "a definite after-ring" from that open string (D on G: the fundamental 17 dB down
  at 1/2 s), "negligible when the frequencies ... are not close to those of the open string".
- Desvages' finger (30 kg/s, a 20 g fingertip) is "conjectured from trial and error" (his thesis' parameter table).

**The stop measured in the engine** (`reflection`: a pulse on a 2 m test string with the D's tension, density and
stiffness, a finger at 1 m; per band the energy absorbed per reflection, what passes, the end's shift):

| finger | 300 Hz | 800 Hz | 1.5-3 kHz | 6-8 kHz |
|---|---|---|---|---|
| rigid (the harness's floor) | 0.08 % | 0.08 % | 0.06-0.07 % | 0.1-0.3 % |
| 2e5 N/m, 30 kg/s (sessions 1-8) | 0.60 % | 1.5 % | 2.7-3.6 % | 3.9-4.2 % |
| **1.1e5 N/m, 30 kg/s (adopted)** | 1.2 % | 2.5 % | 3.5-3.9 % | 4.0-4.2 % |
| 5e4 N/m | 2.2 % | 3.5 % | 3.9-4.0 % | 4.0-4.2 % |
| the pulp's damper, 1 kg/s at 4 mm | 3.5 % | 11 % | 24-49 % | 71-76 % |

The clamp is one lossy termination, a Kelvin-Voigt end Z = r + k / (i omega): its absorption 4 Z0 r / (r^2 + (k /
omega)^2) rises as omega^2 up to k / r and stays at 4 Z0 / r (~4 %) above, so its **compliance alone** sets the loss
at the fundamentals and its damping the loss at the corner's frequencies, and the end's shift barely moves (0.49-0.56
mm). That is the contact that absorbs without a second scatterer. The pulp's damper (session 8's option) fitted Iowa's
fundamentals by absorbing 50-75 % of the Helmholtz corner at every reflection, 10x Iowa's stopped-minus-open excess
(Iowa, per harmonic: ~1.3 % at the fundamentals low on a string, ~2-3 % above 1.5 kHz over the open strings'
baseline): that, not the reflection as such, broke bowing at p. Also seen: an 8 mm clamp passes 9-15 % of 6-8 kHz into
the afterlength (one force over a raised cosine can't pin short waves; 4 mm: 0.1 %), which the model leaves
undamped; not changed (it moves the Q study < 2 %).

**Fitted:** the stop's stiffness to S08 Table VI (`q`: the model's D plucked as S08 did; open tau1 0.420 s, Q 387 vs
S08's 410): 2e5 -> x 0.87, 1.3e5 x 0.72, **1.1e5 x 0.655** (S08 0.661), 1e5 x 0.62, 5e4 x 0.40. `violin.FINGER.k_n_m`
1.1e5 (was 2e5, provisional); its damping stays D1's 30 kg/s (its ~4 % at the corner's frequencies is about Iowa's
excess there).

**Checked against the held-out references:**
- *Iowa's pizzicato* (`violin_pizz.py notes`, 48 notes): stopped T60 median x 1.99 -> **x 1.54** (open x 1.12
  unchanged); without the octave coincidences (G4 on D, D5 on A, A5 on E: x 1.5-3.6 at every stiffness, the open
  string ringing in sympathy) x 1.96 -> x 1.39. Iowa alone would pick ~7e4 N/m (x 1.23; 5e4 x 1.11, which S08 rules
  out at x 0.40). The early decay T20 is x 2.03 on the open strings too, so that part isn't the finger's. Harmonics
  unchanged (13.5 dB rms).
- *S08's bow-force limits on its stopped D* (`violin_schelleng.py --protocol s08 --bow full --stop 1.032`, the force
  grid 1.48x a step): c_lower 0.36-0.56 mN (open 0.24-0.27: x ~1.5; S08 x 2.26), c_upper 69-73 mN (S08 x 1.13): the
  stopped string keeps an established Helmholtz region at every beta. The model's lower limit follows Schelleng's 1 /
  R where S08 measured R^-2.3 (the model's known weak lower limit), so this check can't fit the stiffness by itself.
- *The crossing study* (`violin_multislip.py crossing`, the three Méditation misses x 6 seeds): Helmholtz labels 13
  -> 11 / 18 (bar 11's pp bow change 2 / 6; with the bow change at 1 m/s^2, 13 / 18), settled within 90 ms 7 -> 2 /
  18. The seeds swing more than any setting, and these cases were picked because they failed.
- *The whole Méditation against real players* (`violin_meditation.py`'s new per-note `settle_s` and the shares
  settled within 90 / 10 ms; before the radiation's refit, `reports/violin/repertoire/finger_study/`): the old finger
  91 / 93 % within 90 ms and 32 / 30 % within 10 ms (seeds 1 / 2), S08's finger 91 / 95 % and 28 / 32 %; professional
  players 80-90 % and 20-50 %. **The model's transients are already a real player's**, so the remaining double slips
  at crossings are not a defect against that reference: item 1's misses are closed on that ground.
- *The radiation* (refit per note at f): areas x 6.65 -> x 6.67, slope 0.752 -> 0.754, 3.40 dB rms vs the CNSM
  scales, the Iowa violin (held out) 5.05 -> 5.02 dB, unit 53 (the old law in `reports/violin/radiation/before_finger/`).

**Takes** (`reports/violin/repertoire/`, `reports/violin/listen/`, `reports/violin/pizz/listen/`; the previous ones in
each `before_finger/`): the Méditation 96.5 / 98.2 % Helmholtz (was 94.7 / 98.2), settled within 90 ms 91 / 95 %, within 10 ms 28 / 32 %, its section levels unchanged (p 58, hairpins 63.3-63.5, pp 54.5-54.8, climax 63.8-63.9 dB SPL at 1 m); the listening set's held notes all Helmholtz, the phrase 10 of 10 (`phrase_plain`, no variation, 9 of 10 as before); the pizz set (`phrase_pizz`, `open_strings`, `scale_dynamics`, `arco_pizz`, `note_*` beside `iowa_*`).

**Not adopted:** the pulp's damper (above); a narrower clamp (4 mm: the afterlength's leak; moves the Q < 2 %); a
damper on the afterlength (`pulp_offset_m` < 0: it only absorbs what leaks past the stop); the measured crossing time
(`CROSS_S` 0.22 s: neutral on the transients in session 8, 8 / 18 labels with S08's finger: the user's option).

## The damping touch and the after-ring (2026-11-30, ninth session)

Session 8's damping touch took a pizz E4 on the D string only 6.4 dB under the same note left ringing (3.6 dB with
S08's finger) and blamed the pad's reflection. Measured on F4 / F#4 on the D (no open string near their partials):
the touch takes **12-15 dB** off the held note 0.15-0.25 s after the release, and the note's own harmonics are 1-9 %
of what remains; the rest is the open G ringing in sympathy (72 %). The pad's impedance barely matters (0.6 or 2 N
s/m: within 1 dB; 0.6 N s/m = 2 Z0, Wiertlewski's measured fingertip). E4's residual is the open E at its 2nd
harmonic, the after-ring Fletcher & Sanders measured, which damping the played string can't stop. So the touch is
right and the old test measured the wrong note: `test_the_player_plucks_at_the_note_with_the_bow_off_and_damps_at_
the_release` now plays F4 (>= 10 dB) and `test_e4_on_the_d_string_rings_on_in_the_open_e` keeps the after-ring.
Open: whether the model's open strings ring too long in sympathy (Iowa's octave notes decay 1.5-3.6 x faster;
Fletcher & Sanders' D on G, 17 dB down at 1/2 s, is a number to check the model against), and C6 on the E (x 9:
Iowa's dies in 0.09 s).

**The score's pizz. / arco:** `violin_meditation.py`'s SCORE takes the flags "z" (the notes between "pizz." and
"arco") and "+" (left-hand pizzicato); `pizz_spans` merges them into `player.perform(pizz=, lh_pizz=)`'s spans (a
score without them plays as before); `test_the_scores_pizz_and_arco_become_the_players_spans`. No piece uses them yet
(item 7: Paganini's Caprice 24, variation 9).

## The careful left hand (2026-12-01, ninth session, the user's ear)

The user heard "faint sounds of other strings being hit" in the opening, "like an inexperienced player". Measured
(the opening with a probe on every string, seed 2): the bow touches two strings only ~6 ms per crossing; what sounds
is strings the bow has left. After F#5 on the E string (first finger), the E string was 3-4.5 dB under the next D5 on
the A string and sounding **659 Hz, the open E**: the hand's fingers sit on one string, so the first finger left the
still-ringing E string in FINGER_OPEN_S (10 ms) and the string rang on open, a pull-off by accident. (The open A
ringing on under the next F#5 after the open A4 is real: an open string rings.)

Built (`player.LIFT_TOUCH_PRESS` 0.04, `LIFT_TOUCH_S` 0.08 s, provisional): a finger leaving a string other than the
new note's eases off through a light touch, a damper near 2 Z0 (the most a point damper absorbs: FINGER.r 30 kg/s x
smooth(p / 0.5)), then lifts; a finger the new note needs behind it lands after; the new note's sounding finger and
the played string's fingers still lift at once (an open note must speak). The ghost: -4.5 -> -12.1 dB under the D5,
and what remains on the E string is the D5's own frequency (585 Hz, the string driven through the bridge), not the
open E. A firmer touch (0.1) does less (-11.0), a longer one (0.15 s) nothing more. The beginner's hand isn't kept
(the user's call). `tests/test_violin_phrasing.py::test_a_finger_leaving_a_ringing_string_damps_it_on_the_way`.

## Legato, the dynamic and rubato (2026-12-01, ninth session, the user's ask)

**Bow changes against real players** (`violin_multislip.py bowchange` -> `reports/violin/multislip/bowchanges.json`:
the CNSM Test Violinist's 2535 bow changes in six excerpts, from the motion capture's contact speed): the speed below
half the strokes' for a median 42 ms (quartiles 33-58), leaving the turn at 7.6 m/s^2 (4.3-12.2). The model's
Méditation: 49 ms, but leaving at 3 m/s^2 (`CHANGE_ACCEL`'s floor, provisional): **`CHANGE_ACCEL` 7.6 m/s^2**, the
players' median, adopted.

**The sound's dip at a bow change** (`violin_meditation.py`'s `bow_change_dip_db`: the quietest 20 ms within 80 ms of
a change, re the median level 150-400 ms either side), against the same measure on the CNSM Phase 1 audio at the
motion capture's turns (2075 changes; a scratch script, its numbers here): real players median -2.5 dB (quartiles
-6.5 to +0.8), their Long_note exercise -10.5 dB; the model -11.2 dB. The room fills some of a recording's dip and
repertoire strokes are short, so only the long-note figure compares; the model matches it. Tried on the Méditation
(two seeds each, `reports/violin/repertoire/legato_study/`): the players' re-acceleration -9.5 to -10 dB; with the
force kept at 0.8 at the turn (provisional) the same; with the bow lightened to 0.2 or 0.05 the same (so the dip is
the Helmholtz amplitude following the bow's speed through zero, not the bow damping the string); with the measured
crossing time (0.22 s) worse transients (82 % settled within 90 ms). Only the re-acceleration is adopted.

**A note's dynamic moves while it sounds** (the user: each note sounded at one constant volume). Until now a note took
the score's velocity at its start and held it (a hairpin was a staircase). `player.perform(dynamic=)`: a velocity per
sample; while a note sounds its bow speed, force and beta follow it through `dynamics` (Schoonderwaldt's players'
map) relative to the velocity it started with (`_dynamic_ratios`, a 1 ms grid). `violin_meditation.dynamic_curve`: the
score's dynamics at each note's moving position (the hairpins through the note), its tenuto, and a swell over notes
of 0.9 s or longer (+ `SWELL_VEL` 0.06 at the middle, a sine: a messa di voce; provisional). The opening F#5's force
0.16 N held -> 0.19 / 0.20 / 0.17 N at 20 / 50 / 90 % of it. `--flat` plays the old way.

**Rubato** (`violin_meditation.RUBATO` 0.15, `PHRASES`, `tempo_arch`): each phrase (bars 3-6, 7-10, 11-12, 13-15) on a
tempo arch, 1 + RUBATO (4 x (1 - x) - 2 / 3) at its position x in beats: its ends ~10 % slower, its middle ~5 % on, its
length kept (Todd, JASA 91, 1992; the KTH rule system's Phrase arch: the form; the amount provisional, ~10-20 % in
measured performances, model knowledge). On top of the score's rall. in bar 10; `--rubato 0` plays in time. The
opening F#5 2.78 -> 2.95 s; the excerpt 57.0 s as before. A recording's own timing (an early public-domain
Méditation, aligned note by note) is the user's later option.

**Takes** (`reports/violin/repertoire/meditation{,_take2}.wav`; the previous, B5-corrected ones in `before_legato/`):
seed 1 / 2 Helmholtz 96 / 93 %, settled within 90 ms 95 / 88 % (real players 80-90 %), the bow-change dip median -9.8 /
-9.6 dB (upper quartile -5.7 / -5.1; was -11.2 / -8.3), sections p 58.6, hairpins 63.1, pp 55.2, climax 65.1 dB SPL
(seed 2; was 57.9 / 63.5 / 54.5 / 63.9). `legato_study/lg_shape_only_s2` has the dynamic without the rubato.
Tests `tests/test_violin_phrasing.py` (3). Not re-rendered: the listening set and the pizz takes (they predate the
left hand's change).

## Articulations from notation (2026-12-01, tenth session)

docs/VIOLIN_HANDOFF.md item 1, tremolo and trills first (the user's pick), then staccato, martelé and accents. Code:
`varimu/violin/score.py` (the score format, moved out of `violin_meditation.py`, which delegates to it: its schedule
is identical, 0.0 s over its 57 notes), `varimu/violin/philharmonia.py` (the reference and its measures),
`player.perform(tremolo=, trills=, articulations=)`, `scripts/violin_articulations.py` (`mocap`, `reference`, `notes`
-> `reports/violin/articulations/`), `scripts/violin_vivaldi.py` (the takes), `violin_meditation.play()` (any
`score.Piece` as a take with its analysis; ornamented notes judged per stroke / per trill note, staccato notes up to
their stop). Tests `tests/test_violin_articulations.py` (9). Nothing touched the bow's or the finger's contact or the
map at f, so the radiation and S08's limits stand as they were.

**The references found:**
- **The Philharmonia Orchestra's violin samples** (web: https://philharmonia.co.uk/audio-sound-samples/, the
  orchestra's "Strings" zip; "free to use ... must not be sold or made available 'as is'"), fetched into the untracked
  `real instrument samples/Philharmonia strings/violin/` (1502 mp3s, one violinist): arco-tremolo at pp / mp / mf / ff
  (39 phrases), 21 major trills (mp), staccato (28 phrases), martelé (17), détaché, spiccato (36), sul ponticello (39),
  sul tasto (23), natural / artificial harmonics (35 / 20), con sordino (44), col legno, au talon, punta d'arco, and
  ordinary notes at every dynamic. Dry-ish but with a room: compare shapes and rates, not absolute levels or tails.
- **Moelants 2004** (ICMPC8, "The timing of tremolo, trills and vibrato by string instrument players", 56 string
  players; only its abstract was reachable): tremolo and trill rates alike, 6.4 / 9.3 / 12.1 a second at slow / medium /
  fast, 3.5-15 in all, bowed strings faster than plucked.
- **The CNSM motion capture's strokes** (`violin_articulations.py mocap`, 3490 strokes between reversals of >= 4 mm,
  120 Hz): 4-16 strokes a second have a peak acceleration of 19-25 m/s^2 (median 21, quartiles 5.6-34) whatever the
  rate (as Rasamimanana et al., Gesture Workshop 2007, found for varying stroke frequency), their peak speed pi rate L /
  2 (a sine's), 10-12 a second 37 mm long at mid-bow (the Mozart excerpt's fast détaché). No tremolo in the excerpts.

### Bowed tremolo

Measured on the violinist (`philharmonia.tremolo`: the 5 ms level's modulation peak, each stroke's swing): **11-14.4
strokes a second**, pp 13.5 (median), mp 13.2, mf 13.2, ff 11.7 (two ff phrases at 7.4-7.8 left out); each stroke's
level swings 12.6 dB (10.8-14.1). Against the same player's ordinary note at its pitch and dynamic
(`philharmonia.spectrum`: harmonics re their sum, the floor between harmonics): the harmonics barely move (h1 +0.7 dB),
**the floor rises +19.9 dB** (median of the pairs).

Built (`player.bowed_tremolo`, after the event loop): a note in a tremolo span strokes a whole odd number of times
(so the next stroke turns as the bow plan expects), the bow's position a sine (the motion capture's), at the
violinist's rate by velocity (`TREMOLO_RATE`) or the score's measured one (`trem:N`), starting where the stroke before
has turned; no bow plan (a tremolo travels a few cm). The first law, the motion capture's 21 m/s^2 at mf, made the mean
speed 1.4x the map's at the map's force: 98 % of strokes multiple slipping, the floor +8.7 dB. Adopted: the stroke's
mean speed the map's (`TREMOLO_LAW` "speed"; its peak acceleration then 12-23 m/s^2, inside the motion capture's
range) and **the force x 3 over the map's** (`TREMOLO_FORCE`, one unknown fitted to one figure, the floor rise: x 1
+8.7 dB, x 2 +16.8, x 3 +20.7, x 4 +24.3; a mean speed x 0.6 at x 1 +11.8). Held out at x 3: each stroke's swing 11.5
dB (real 12.6), h1 +0.35 dB (+0.7), the harmonics' change 4.9 dB rms from the real's; a quarter of the strokes reach
Helmholtz motion in their middle, the rest multiple-slip (the shimmer). That a tremolo is pressed harder for its speed
is what Guettler's attack asks of a fast-reversing bow; a measured tremolo force wasn't found. Known miss: the real
tremolo is darker than its ordinary note (centroid x 0.885), the model's not (x 1.05): the stroke near the tip (the
bow's contact sits at the stick's middle) is a candidate.

### Trills

Measured on the violinist (`philharmonia.trill`: the two notes' fundamental bands, their level difference over time):
the 13 trills whose bands are >= 20 dB apart run **11.9-16.4 notes a second (median 12.9)**, a change takes 30 ms
(20-80 %, quartiles 24-40), the notes 44 dB apart; the low ones (G3-F#4) can't be read this way (their bands overlap
the other's harmonics). Moelants' fast 12.1.

Built (`player.perform(trills=)`, the left hand): the auxiliary's finger hammers on and pulls off above the stopping
finger on the same string at `TRILL_RATE` 12.7 (or the score's `tr:PITCH:N`), starting on the main note (19th-century,
the default) or on the auxiliary (`Piece.trill_start` "upper", the Baroque trill), ending on the main note, the
vibrato off while it trills, one placement error for the auxiliary's finger; a trilled note is placed where its
auxiliary has a finger free (`choose_trill`: D#5's first-position fourth finger has none, so the hand moves up; the
first try left D#5, B5 and D6 untrilled). On the violinist's notes (`notes`, mp): rate 12.7 (median), changes 32 ms
(real 30), the notes 40 dB apart (real 44), 95 % of trill notes with one slip a period. G4 on the D string (its
auxiliary A4 the open A's unison) reads 13 dB apart against the violinist's 27.5: the open A rings in sympathy.

### Staccato, martelé and accents

Measured (`philharmonia.articulated`, repeated notes, each its own bow): staccato 0.27 s apart, the attack 62 ms, the
peak to 10 dB under it 78 ms, the level at the next note -25.5 dB; martelé 0.54 s apart, 74 / 147 ms, -22 dB; détaché
phrases 0.64 s apart, 71 / 145 ms, -21 dB (the violinist's détaché samples are separated strokes too).

Built (`player.perform(articulations=)`; the score's `.` staccato, `mart` martelé, `>` accent): a staccato stroke
stops on the string after `STACCATO_SHARE` of the note (the bow resting on the string damps it; slurred, a portato:
the bow stops and goes on the same way); martelé pinches first (`MARTELE_BITE` 2.5 x the force before the bow moves,
provisional), starts fast (`MARTELE_ACCEL` 6 m/s^2, the middle of Schoonderwaldt's strong attacks, provisional) and
stops after `MARTELE_SHARE`; an accent bites (`ACCENT_BITE` 1.6) and its velocity rises by `score.ACCENT_VEL` 0.12 over
the note's start (decaying over 0.15 s; provisional). Fitted, one figure each (six notes A3-A5 at f): staccato's share
0.35 -> fall 41 ms / end -25.7 dB, 0.5 -> 47 / -23.1, **0.6 -> 63 / -21.1** (real 78 / -25.5: the two pull apart, the
model's note falling from its attack's peak while the bow still moves; 0.6 keeps the end in the violinist's quartiles);
martelé's 0.35 -> 104 ms, 0.43 -> 164, **0.5 -> 145** (real 147). Its end level (the model -30 dB, real -22) isn't
comparable: the recording's room holds the tail. A trill on a staccato note ends where its stroke stops
(`player.sounding_end`).

**Takes** (`reports/violin/articulations/takes/`, at the fixed playback level; Vivaldi's Winter I from the Mutopia
edition, CC BY-SA 3.0, its pitches from the edition's own MIDI, tempo 88 and the opening's crescendo provisional):
- `winter_trills.wav`: bars 4-11, the trilled repeated eighths, slurred in pairs with dots as the edition has them
  (portato), Baroque trills from the auxiliary: 92 % of notes Helmholtz through their trill notes, 97 % settled within
  90 ms, 19 % within 10 ms (real players 80-90 % / 20-50 %), 61.6 dB SPL; `before_portato/` each eighth its own bow (86 %
  / 91 %).
- `winter_tremolo.wav`: bars 47-56, "Piano", the 32nds tremolo's upper voice (the double stops are item 3): 11.0
  strokes a second, each stroke's swing 13.5 dB (the violinist 12.6), 60.8 dB SPL. Rendered with the force x 3.
- The single notes beside the violinist's: `reports/violin/articulations/notes/`, `strokes/notes/`, the sweeps in
  `sweep/`.

**Not done in item 1:** harmonics (the engine's light touch; the violinist's natural / artificial harmonics are the
reference), sul ponticello / sul tasto / flautando (beta and force; the violinist's sul ponticello and sul tasto are the
reference), the mute (a mass at the bridge's top; con sordino at every pitch is the reference), the measured stroke
near the tip (punta d'arco is the reference), and a faithful take of a staccato passage on its own.

## Articulations, the rest: timbre (2026-12-01, eleventh session)

docs/VIOLIN_HANDOFF.md item 1's rest, then item 2's after-ring. Code: `score.MARK_KINDS` (the marks `harm`, `aharm`,
`pont`, `tasto`, `flaut` beside `.`, `mart`, `>`), the player's harmonics (`natural_harmonic`, `artificial_harmonic`,
`touch_press`, the hand's `harmonic_hand`), the bow's fixed place (`PONT_*`, `TASTO_X_M`, `FLAUT_*`), `BOW_MIN_X_M`,
`TREMOLO_BETA` (a study, 1), `MARTELE_STOP_S`; the mute `body.with_mute` / `with_top_mass` and `violin.simulate(mute_kg=)`
(`violin.MUTE_*`); the measures `philharmonia.thirds`, `pitch_hz`, `harmonicity`, `stroke_envelope`;
`scripts/violin_articulations.py colour` (each timbre technique against the violinist's ordinary note at its pitch and
dynamic -> `reports/violin/articulations/colour.json`) and `notes --kinds natural artificial ponticello tasto mute
[--notes ...]` (the model the same way, against its own ordinary note; `TIMBRE` the pairs), `violin.NAME=VALUE` in `--set`
(reset per job); `scripts/violin_afterring.py [--lifted]`; `scripts/violin_timbre.py` (the takes);
`violin_meditation.play(mute_kg=)`. Tests `tests/test_violin_timbre.py` (8).

**The reference measured first** (`colour`, the Philharmonia violinist, each sample against his arco-normal note at the
same pitch and dynamic, the nearest dynamic where it's missing; harmonics re their sum, the floor between harmonics,
the harmonics' centroid, third-octave bands re 400-1250 Hz; medians):

| technique | pairs | centroid ratio | h1 | h5-h8 | floor | bands |
|---|---|---|---|---|---|---|
| sul ponticello | 23 | x 1.76 (1.09-2.10) | -5.9 dB | +8 to +10 | +11.0 dB | +8-13 dB everywhere |
| sul tasto | 20 | x 1.00 (0.87-1.05) | +0.2 | -2 to +1 | -2.4 | within 2-4 dB |
| con sordino | 34 | x 0.96 | +0.6 | -4 to 0 | -0.9 | -3.3 / -5.9 / -7.7 / -5.9 at 1.25 / 1.6 / 2 / 2.5 kHz, back to +1-2 above 4 kHz |
| natural harmonic | 21 | x 0.86 | +0.4 | -7 to -12 | +7.0 | -10 to -13 above 3 kHz |
| artificial harmonic | 8 | x 0.80 | +1.2 | -12 to -17 | +5.0 | -15 to -19 above 5 kHz |
| punta d'arco (phrases) | 9 | x 1.10 | | | | not darker |

The sample names are the sounding pitches (checked by `pitch_hz`; four harmonic files sound an octave off their name and
are left out). His harmonics put 99 % (natural) / 99.6 % (artificial) of their power in the harmonics, and 84 % / 93 % of
their 100 ms windows speak at their pitch (`harmonicity`).

### Harmonics

Built (`player.HARMONIC_*`): a natural harmonic is the lowest partial n of an open string that sounds the note (within 30
c, n <= 6), touched at its node nearest the nut, (n - 1) / n of the length from the bridge; an artificial one the first
finger stopping two octaves under (where it is lowest on the neck) and the fourth touching a fourth above, at 3 / 4 of
the stopped length. The touch is the fingertip's measured shear damping, 1 N s/m (Wiertlewski & Hayward 2012 Fig. 11:
0.7-1 at 0.6 N), so a partial end of a few Z0, never a clamp; the other fingers lift; a natural harmonic has no vibrato
(the hand's vibrato rolls an artificial one, both fingers). The bow's beta is taken on the bridge-side segment (L / n,
the stopped length / 4: Schelleng's limits follow the vibrating segment), so a high harmonic is bowed near the bridge, and
no nearer than `BOW_MIN_X_M` 6 mm (the 10 mm ribbon's half and a millimetre, provisional: the first try put the ribbon's
points past the bridge on the short segments).

Found on the way: **the averaged slip can't judge a harmonic**. On an 82 mm segment the 10 mm ribbon spans beta 0.06-0.18,
its points stick at different phases and their average never reaches zero (|dv| > 0.05 v_b throughout), while the sound
is periodic at the harmonic's pitch throughout; a point bow multiple-slips first and then settles into one slip a period.
So harmonics are judged by their sound (`harmonicity`), as the violinist's are. The touch's width (8 mm, 4, 2: one grid
cell) changed nothing; n = 8 (G6, D7 on the G and D) didn't speak (the touch at 7L / 8 only half-damps the 17th and 25th
partials, which took over): HARMONIC_MAX_N 6, a note without a natural place plays as an artificial harmonic.

Checked (`notes --kinds natural artificial`, 12 natural / 8 artificial notes at mf, each against the model's ordinary
note at its pitch): natural harmonics speak in **97 %** of windows (the violinist 84 %), artificial **100 %** (93 %);
centroid ratio **x 0.88 / x 0.80** (real x 0.86 / x 0.80); the harmonics' changes 4-6 dB rms from his, the bands above 3
kHz within 3-6 dB. The touch swept (`sweep2/`): 0.5 N s/m (~2 Z0, a point damper's most absorbing) speaks 99 / 100 %,
x 0.85 / x 0.80; 3 N s/m x 0.99 (the natural ones lose their colour); a lighter bow (x 0.7, x 0.5) speaks less (88 / 67
%). 1 N s/m, the measured fingertip, kept. **Known miss:** the floor between harmonics rises +1 dB (real +5 to +7): his
harmonics are breathier; no bowing or touch setting raised it without losing the colour.

### Sul ponticello, sul tasto, flautando

Built: the score's `pont` / `tasto` / `flaut` put the contact's middle at a fixed distance from the bridge (a 50 ms glide
from beta's place and back; on a string shorter than twice it, at the speaking length's half). Sul tasto at **62 mm**
over the fingerboard's end (the board 270 of the 328 mm: 58 mm, and a few over it), the map's force and speed. Sul
ponticello at **8 mm** with the force **x 2**, fitted (`pont_sweep/`, 8 notes at p / mf against the violinist's 8 / 23
pairs): 8 mm x 1: h1 -18.8 dB, centroid x 1.83, the harmonics 7.4 dB rms from his; **8 mm x 2: h1 -8.2, x 1.47, 4.3 dB**;
12 mm x 2: -3.2, x 1.28, 4.5 dB; 16 mm: x 1.14-1.18. A player presses near the bridge for the same reason (Schelleng's
minimum force grows as 1 / beta^2). Flautando: the tasto place, force x 0.5, speed x 1.5 (provisional, no reference).

Checked: sul tasto centroid **x 1.03** (real x 1.00), harmonics within ~2 dB, all Helmholtz; its floor +3.3 dB (real
-2.4) and 74 % of windows periodic (real 99 %): the light far bow at p is a little noisy. Sul ponticello multiple-slips
(every note); **known miss:** his ponticello is noisy (floor +11 dB, 86 % of windows periodic) and his harmonic bands
carry that noise; the model's stays clean (floor -4 dB). With the harmonics' breathiness this is one gap: the real bow's
noise rises where the tone is weak or irregular; the model's rosin noise doesn't.

### The mute

A mass on the bridge's top changes a measured admittance exactly as Y / (1 + i omega m Y) (`body.with_top_mass`: a
rank-one change, the top's acceleration having a direct part in the force, sum 1 / m_i; the test 1e-13). A rigid 2 g mass
cut every band above 2.5 kHz 12-14 dB; the violinist's dip is local and **recovers above 4 kHz**, which no rigid mass
does (the best, 1 g, 6.8 dB rms over the bands from 630 Hz). A rubber mute is a mass on a compliant clip: **`with_mute`**,
the mass behind a spring and damper (two states more), which loads the top below the clip's resonance and lets go above
it. Fitted through the body's transfer function (pressure per bridge force, on the 14 con sordino notes' harmonic lines,
a sawtooth's 1 / k force) to his bands: 1.0 g / 1.5 kHz / Q 4 2.9 dB, **1.3 g / 1.1 kHz / Q 2.5 2.2 dB** (adopted,
`violin.MUTE_*`; the optimum is shallow, 1-1.3 g at 1.1-1.3 kHz). Checked by playing (14 notes, `timbre/mute/`): the dip
-4.2 / -3.3 / -2.6 / -3.7 dB at 1.25-2.5 kHz (real -3.3 / -5.9 / -7.7 / -5.9), the top back to 0-+1 dB, the bands 2.1 dB
rms from 630 Hz, centroid x 0.92 (x 0.96), all Helmholtz. The 2 kHz dip is ~3 dB shallow. A take is muted or not
(`simulate(mute_kg=)`); putting the mute on in a rest isn't modelled.

### The tremolo's darker tone

The violinist's tremolo is darker than his ordinary note (centroid x 0.885), the model's not (x 1.05). The candidate,
the stroke near the tip, is ruled out by his own punta d'arco (x 1.10, not darker). The bow's place, tried as a second
unknown beside the force x 3 (`TREMOLO_BETA`, `tremolo_beta/`): beta x 1.3 x 1.15, x 1.7 x 1.27 (brighter: the heavy bow
nearer Schelleng's upper limit), x 0.7 x 1.07, x 0.7 with the force x 2 x 1.13 (floor +12 dB): in the model the
tremolo's brightness follows its force wherever the bow is. Not changed (TREMOLO_BETA 1); open: what darkens a real
tremolo (the reversals' own sound? a lighter bow whose floor comes from elsewhere?).

### Staccato's shoulder

`philharmonia.stroke_envelope` (each note's 10 ms level from its onset re its peak, the median over notes; the error
with both clipped at -30 dB) showed that staccato's fall10 (model 63 ms, real 78) hid a shape: the violinist's
shoulder is rounded and starts ~20 ms earlier, the slopes after it alike (a stroke slowing to its stop). Envelope error
(the stop's share / its length): 0.6 / 25 ms 5.18 dB, 0.5 / 50 ms 3.15, 0.45 / 70 ms 3.49, **0.4 / 100 ms 3.48** (fall
75 ms, end -23.2 dB: real 78 / -25.5), adopted (`STACCATO_SHARE` 0.4, `STACCATO_STOP_S` 0.1). Martelé keeps its fitted
stop (`MARTELE_STOP_S` 25 ms). The Winter takes predate it (their portato).

### The after-ring against Fletcher & Sanders (item 2)

**Superseded by "The after-ring, read again" (twelfth session):** Fig. 15's "17 dB down at 1/2 s" is 1/2 s after the
chart's fiducial time, ~0.25 s after the bowed tone ends, and the -28.5 dB below came from the seed's random intonation
(D4 ~10 c flat), not a weak coupling. The section is kept as the record.

`scripts/violin_afterring.py`: a note bowed 1 s on a chosen string, the bow stopped on it (a staccato stop: the resting
bow damps the played string), the finger held; the band (+-3 %) of the partial an open string meets, per 50 ms, re its
level before the stop. Fletcher & Sanders (JASA 41, 1967, Fig. 15): D on the G string's fundamental 17 dB down at 1/2 s.

| note | partial | 0.5 s after the stop (resting) | (lifted) |
|---|---|---|---|
| D4 on G (the open D) | 1 | **-28.5 dB** | -31.9 |
| D#4 on G | 1 | -86.5 | -55.1 |
| E4 on D (the open E) | 2 | -43.9 | -44.9 |
| F4 on D | 2 | -97.5 | -69.3 |
| A4 on D (the open A) | 1 | -46.5 | -39.1 |
| G#4 on D | 1 | -84.2 | -82.7 |
| E5 on A (the open E) | 1 | -43.4 | -45.2 |
| D#5 on A | 1 | -87.5 | -94.2 |

(The resting runs used the old 25 ms staccato stop; `--lifted` the player's own stop and lift, the finger held.) The
coincident notes ring on 25-60 dB above their neighbours, Fletcher & Sanders' "negligible when not close", but D on G
is **11-15 dB weaker** than theirs: the model's after-ring doesn't last too long, it is short. At unisons (A4 on D, E5
on A) the open string's ring decays ~100-160 dB/s, far faster than its own Q: the two strings are one coupled pair, and
the damped one drains the other. So the Iowa octave pizz notes decaying 1.5-3.6 x faster than the model's (item 2's
question) aren't the model's sympathy ringing on. Iowa's pizz decays are not one recording's: the Philharmonia
violinist's pizz-normal T20s agree with Iowa's note for note (A#5 0.06-0.07 s vs 0.06-0.10, C6 0.07 vs 0.04, C#6
0.06-0.14 vs 0.04-0.05; his files are 0.6-1.1 s long, so their T60s mean nothing), so C6's fast decay is real. Open:
a stronger string-to-string coupling (the bridge's vertical motion and rocking: one polarization, the bridge moving
horizontally only) is the candidate for the weak after-ring; why the model's stopped high pizz notes ring long.

**Takes** (`reports/violin/timbre/takes/`, at the fixed playback level): one phrase of our own (a D major line, slurred in
pairs, mf, `scripts/violin_timbre.py`) as `ordinary` (93 % Helmholtz, 63.2 dB SPL at 1 m), `sul_tasto` (100 %, 58.7 dB),
`sul_ponticello` (multiple slipping, 67.2 dB), `flautando` (100 %, 61.5 dB), `con_sordino` (93 %, 61.2 dB); `harmonics`
(eight natural, D5-E7, then six artificial, G#5-E7, two to a bow: every note speaks, 92-100 % of windows, 63.6 dB); the
phrase in staccato, each note its own bow, `staccato` (the new stop, 86 %, 61.4 dB) and `staccato_before` (0.6 / 25 ms,
93 %, 62.3 dB).

## Pizzicato's and the after-ring's leftovers (2026-12-01, twelfth session)

docs/VIOLIN_HANDOFF.md item 1. Code: `scripts/violin_afterring.py coupling [--lifted] [--vibrato] [--notes N:S:K ...]
[--cents ...]` (probes on the bridge, the open string's middle and the played string's speaking middle; the stop placed at
given cents from the open string's own pitch, both measured in the engine), the player's pull-off (`LH_PULL_OFF`,
`LH_PULL_MIN_SEMITONES`), `scripts/violin_pizz.py pulloff` and `notes --midis ...`; tests
`tests/test_violin_sympathy.py` (1), `test_violin_pizz.py`'s left-hand test rewritten for the pull-off. Nothing touched
the bow's contact, the stopping finger or the map at f: the radiation and S08's limits stand.

### The after-ring, read again

**The reference read properly** (Fletcher & Sanders, JASA 41, 1534-1544, 1967, p. 1539 and Fig. 15; web:
physics.byu.edu/docs/publication/1499, the text extracted locally): their tones are **vibrato** tones; "the tone from the
bowed string decays rather quickly owing to the damping by the finger of the player"; Fig. 15 plots each of the first
five harmonics' level over 1 s from a fiducial time (the panels' left edge), and the bowed tone ends ~0.24 s after it
(harmonics 3-5 fall vertically there). D on the G string's fundamental: "only 3 dB below its maximum" at 1/4 s (about
the stop), "only 17 dB down" at 1/2 s (**~0.25 s after the stop**), then ~65 dB/s, past the chart's floor (-32 dB re the
maximum) ~0.45 s after the stop; A# on the G string's fundamental falls ~350 dB/s. Sessions 9-11 read "17 dB at 1/2 s
after the bow" and compared the model at 0.5 s after its stop: on F&S's chart that time is below -32 dB.

**The coupling measured** (`coupling`; the bridge shares one horizontal displacement among the strings): the stopped D4
on G at equal temperament sounds +3.3 c above the free open D (293.12 Hz, itself -3.1 c from equal temperament: the
bridge's loading); in tune the open D's middle swings **up to 322x the bridge's motion** (an open string driven at its
end reaches 2Q / pi ~ 306x at Q 480: the Q-limited sympathetic amplitude) and as wide as the played string's; 8 c off,
35-50x. The after-ring therefore follows the intonation by +-15 dB within +-8 c. Fletcher & Sanders' measure (the
fundamental's 20 ms level re its maximum over the 0.5 s before the stop), D4 on G, the stop placed from the measured
in-tune point:

| D4 on G, vibrato | -6 c | -3 c | 0 c | +3 c | +6 c | F&S |
|---|---|---|---|---|---|---|
| bow resting on the string, 0.25 s after the stop | -25.2 | -21.3 | -13.0 | -8.3 | -8.8 | **-17** |
| bow lifted (its stop, then off), finger held | -35.7 | -29.2 | -20.4 | -11.4 | -6.8 | |
| A#3 control (no open string), resting: the fall | ~340 dB/s, -48 dB at 0.25 s ||||| **~350 dB/s** |

So F&S's -17 dB sits inside the model's range at a few cents of intonation; the coupling is not weak, and the resting
bow's ending reproduces F&S's control. Session 11's -28.5 dB was its seed's intonation (~10 c flat: -26 / -31 dB here at -8
/ -10 c). **One difference stays:** after the stop the model's open D rings at its own rate, 21-26 dB/s (Q ~390 with the
bridge's share), F&S's single example ~65 dB/s; Iowa's freely ringing open D pizz (T60 3.9-4.4 s, ~15 dB/s) rings longer
than either, so F&S's fall is their violin (an open D near a strong body mode) or a drain one curve can't show (the
lifted, in-tune stopped string drains the open D only to 24-29 dB/s; the resting bow pins the G string and detunes it). Not
changed: the check-against-reality rule (one curve, and Iowa disagrees with it).

`tests/test_violin_sympathy.py::test_an_in_tune_d_on_the_g_string_rings_on_in_the_open_d` (equal temperament, the bow
resting: D4's fundamental above -17 dB at 0.25 s, D#4's under -35).

### The pull-off

No left-hand pizzicato is recorded in either set (the Philharmonia violinist has snap, quasi-guitar and glissando pizz;
Iowa the right hand only), so it is checked against the plucked string's own physics. Built (`player.pluck`): a stopped
note marked "+" keeps its stopping finger down and the fourth finger, on the bridge side at its place in the hand's frame
(at least `LH_PULL_MIN_SEMITONES` 2 above the note: provisional, a finger needs room to pull), pulls the string aside and
lets go (the same pad and grip as an open string's left-hand pizz, `LH_PIZZ_FORCE` 0.6 x the right hand's, provisional);
a note the fourth finger stops itself has no finger above it and the right hand plucks it, as before. `LH_PULL_OFF`
False restores sessions 8-11.

Checked (`pulloff`: eight stopped notes on fingers 1-3 with no octave coincidence, mf, the right hand against the pull-off,
`reports/violin/pizz/pulloff.json`): for a release at force F at a fraction beta of the speaking length, mode n's
amplitude is 2 F L sin(n pi beta) / (T n^2 pi^2), so the bridge force's harmonics, left over right, should be (F_L / F_R)
sin(n pi beta_L) / sin(n pi beta_R): the model is within **0.7-2.2 dB rms per note over harmonics 1-8** (0.2 dB on 1-3;
the pad's width and slip smooth the top). The pull-off is 4-10 dB quieter than the right hand's (the force, and beta 0.79-0.89
near the stop against 0.20-0.24), brighter on fingers 2-3 (centroid 1.5 -> 2.4, 2.0 -> 3.1 harmonics), its decay the same
(the same stop). The level and the force are provisional; the spectrum is the string's.

### Iowa's stopped high pizz decays

Iowa recorded every semitone on each string (`notes --midis ...`, `notes_chromatic.json`). A stopped note's fundamental T60
falls steeply up the E string: the open E 2-5.8 s, F5 0.34-0.82, C6 0.09-0.19, A#6 0.08 (the A string's at the same
frequencies alike: C6 0.15, E6 0.10). Against the model (mf; the notes meeting an open string's partial left out: G5 the open
G's 4th, A5, D6 the open D's 4th and G's 6th):

| E string, mf | F5 | F#5 | G#5 | A#5 | C6 |
|---|---|---|---|---|---|
| model T60 (s) | 0.86 | 0.73 | 0.61 | 0.54 | 0.35 |
| Iowa T60 (s) | 0.82 | 0.73 | 0.25 | 0.18 | 0.11 |
| ratio | x 1.05 | x 1.01 | x 2.44 | x 2.99 | x 3.19 |

The A string's stopped notes are within Iowa's scatter (x 0.4-1.6, G5's coincidence aside), the D's too (session 8): the stop
is right on the wound strings and the low E, too reflective high on the thin plain E. The E's wave impedance is the
smallest (Z0 0.18 kg/s); a Kelvin-Voigt stop absorbs at most 2 Z0 / X a reflection, X = k / omega its reactance (at r = X),
and Iowa's ~11 % at C6 (3 % at F#5) needs X <= 3.2 kg/s: a stop on the E ~5x softer (k <~ 2e4 N/m) and far less damped
(r ~ 3 kg/s) than the fitted 1.1e5 N/m / 30 kg/s (the thin steel sinking into the pulp rather than pressed through to the
board, model knowledge). **Not built, an option:** a stop per string (the engine's `Finger` is one for all four), fitted
to Iowa's E-string notes; it changes bowed stopped E notes (the Méditation's climax), so the radiation's refit and S08's
limits follow it.

## The bow's noise (2026-12-01, twelfth session)

docs/VIOLIN_HANDOFF.md item 2. Code: `philharmonia.interharmonic` (per octave from 250 Hz: the median power density in the
middle 40 % of the gaps between harmonics, as the power in one f0 of bandwidth, re the note's total harmonic power and re
the octave's mean harmonic; an octave past harmonic 25 unresolved; the recording's background from the quietest 0.1 s),
`scripts/violin_bownoise.py` (`measure`: the violinist's techniques against his ordinary notes, his pp against ff, Iowa's
ordinary notes, the model's session-11 pairs; `dirs`: any render folders' pairs) -> `reports/violin/bownoise/`; the engine's
option `BowModel.rosin_slip_*` / `violin.ROSIN_SLIP_V_M_S` (off).

**Measured** (median paired differences, dB re the note's harmonics, per octave from the band's lower edge):

| | 250 | 500 | 1k | 2k | 4k | 8k |
|---|---|---|---|---|---|---|
| violinist: sul ponticello (36 pairs) | +21 | +17 | +14 | +14 | +6 | +3 |
| violinist: natural harmonic (23) | | | +12 | +12 | +3 | -1 |
| violinist: artificial harmonic (12) | | | +10 | +8 | +5 | +1 |
| violinist: tremolo (11) | +25 | +17 | +16 | +16 | +9 | +3 |
| violinist: sul tasto | -3 | -2 | -2 | -2 | -2 | +1 |
| violinist: con sordino | 0 | +2 | -4 | -2 | 0 | +5 |
| violinist: ordinary pp re ff (47) | -5 | -6 | -3 | -1 | +1 | +2 |
| model (session 11): sul ponticello | +8 | +5 | +1 | -5 | -12 | -5 |
| model: natural harmonic | | | +2 | +4 | +1 | -5 |

- The weak-tone techniques' extra noise is broadband and **low-mid**, falling with frequency: not the recording's
  background, which would rise equally in every octave against a weaker harmonic total.
- **A soft tone isn't noisier:** his pp is 3-6 dB cleaner than his ff below 1 kHz. The noise follows the bowing regime
  (irregular slipping, reversals, a touched node), not the level.
- **Iowa's floor is its recording's background** (the quietest 0.1 s at the in-note floor: mf -27 / -32 / -34 / -32 /
  -42 / -50 against -31 / -34 / -35 / -32 / -39 / -42), so VN4's `ROSIN_NOISE` 0.1, fitted to Iowa's floor at 1-8 kHz,
  fitted a room. The Philharmonia files are gated (digital silence), their ordinary floor (-35 / -38 / -40 / -39 / -40 /
  -42) an upper bound on the violin's own; the mp3 doesn't set it (Iowa's uncompressed floors are as high).
- **The model's ordinary floor is its hiss:** without it -49 to -56 dB, 10-15 dB under the violinist; at 0.03 -38 to -41
  at 1-4 kHz (his -39 / -40), at 0.1 3-12 dB over him from 500 Hz up (it scales as the level squared).

**Ruled out** (`reports/violin/bownoise/rosin_*`, `slip_v1_*`: ponticello and natural harmonics on G3 / B4 / G5 / D6 with
their ordinary pairs): a louder or softer hiss (0, 0.03, 0.1, 0.3) raises every note alike, the techniques' excess staying
+6 to +12 dB at 250 Hz and ~0 above 1 kHz; a hiss growing with each point's sliding speed as (|dv| / 1 m/s)^0.75 and silent
while it sticks (a rough contact's noise rises as a power ~3/4 of the sliding speed: Ben Abdelounis, Le Bot,
Perret-Liaudet & Zahouani, Wear 268 (2010) 335-345, and the group's ICSV26 paper, abstracts; provisional for rosin) does
the same (ponticello +6.7 / +3.3 / -1.7 / -1.1 dB at 0.04). However the friction fluctuates, the model's string makes a
weak tone only a few dB noisier. The real excess must come from what the model lacks there: the bow's own motion near the
bridge (the stick and hair bouncing: item 4's vertical dynamics) or slipping irregular in a way the ribbon's thermal
contact smooths. The tremolo's darkness is part of the same gap (its +25 dB at 250 Hz). Not built further.

**Options (the user's):** `ROSIN_NOISE` 0.03 (the ordinary floor on the violinist's at 1-4 kHz; every take changes, the
radiation's refit and S08's limits after it); the slip law stays in the code, off. The staccato passage's take wasn't
rendered this session.

## Double stops and chords (2026-12-01, twelfth session)

docs/VIOLIN_HANDOFF.md item 3. Code: the score's `"Bb5/Db6"` (low to high, up to four: `Schedule.chords`, the note carrying
the top), `player.perform(chords=)`, `player.chord_places`, `JUST_CENTS`, `CHORD_FORCE`, `ROLL_S`, the player's
`chord_hand` and a fifth contact slot (only when a piece has chords: every other take's controls bit for bit);
`scripts/violin_doublestops.py` (`held`, `take winter|cadence`) -> `reports/violin/doublestops/`;
`scripts/violin_vivaldi.py tremolo_double`; the Mutopia edition's MIDI and LilyPond in the ignored
`cache/violin/sources/winter/`; tests `tests/test_violin_chords.py` (4). The bow's contact, the finger and the map at f are
unchanged: the radiation and S08's limits stand.

**Built:** a chord's notes on adjacent strings in one hand position, an open string at any position, the fewest stopped
notes first (A4 / E5 the open A and E), then the position nearest the hand's; one finger per string, but a fifth one
finger flat across two strings (a contact slot of its own, vibrating with the hand); the upper notes tuned pure to the
lowest (5-limit ratios: a player tunes a double stop to its beatless interval, model knowledge), carrying the lowest's
placement error, none over an open string; the bow tilted between the strings, its force x `CHORD_FORCE` 1.65 so each
string takes a single note's (1 / the tilt's share midway, 0.606: provisional, a real bow's split between two strings
isn't measured); three and four notes rolled: the lower pair for `ROLL_S` 60 ms, then the upper pair held (the common 2 +
2; provisional).

**Checked** (no reference set has double stops, so physics and practice; `held`: eleven pairs held at mf, each note also
alone in the chord's position): **every voice in Helmholtz motion (22 of 22)**, each string at a single note's force,
each voice's level within ~+-1 dB of the note alone (+2-3 dB on some upper voices). Over an open string the interval is
within 3 c of pure (the octave D4 / D5 1197 c, A4 / G5 1019.6 vs 1017.6); stopped pairs miss pure by -11 to +7 c: the
geometric placement can't correct each string's own bowed offset (a player tunes by ear). Found on the way: **the model's
bowed pitch runs flat** (open D 292.33 Hz, -7.9 c; open A 436.52, -13.8 c; D5 on the A -19 c, C6 -13 c at mf; the plucked
open D -3.1 c, the bridge's loading), so the open fifth D / A sounds 6 c narrow when bowed; Iowa's bowed open strings
read -0 to -18 c (its tuning reference unstated) and its stopped notes scatter +-20 c, so this isn't a demonstrated defect.

**Takes** (`reports/violin/doublestops/takes/`, at the fixed playback level, each with `_plate`):
- `winter_tremolo_double.wav`: Vivaldi's Winter bars 47-56 with both voices (the edition's MIDI: the lower voice held under
  the upper, the voices a beat apart from bar 51, so a double stop wherever either moves): 29 double stops, **90 % of the
  voices' tremolo strokes Helmholtz** (lower 87 %, upper 93 %; the weakest the seconds and thirds of bars 52-53, 57-71
  %), 63.3 dB SPL (the upper voice alone, session 10's `articulations/takes/winter_tremolo.wav`, 60.8).
- `cadence.wav`: a cadence in G of our own (not a score): G3 / D4, B3 / G4, then rolled D4 / A4 / F#5, G3 / D4 / B4 / G5,
  C4 / G4 / E5, each its own down-bow at f: 13 of the 14 held voices Helmholtz; the last chord (four beats, tenuto)
  multiple-slips on its upper pair (the bow plan slows a long stroke toward the bridge); chords settle slowly (29 % within
  90 ms against real players' 80-90 %: two strings start at once).

**Open:** pure tuning by ear (a table of each stop's bowed pitch: it would retune every take, the user's call); the open
strings tuned in pure fifths (players tune them so; the model's are equal temperament and bowed 6 c narrow D / A); a held
note keeping its finger across chord changes (bar 54's C5 changes finger 2 -> 1 as the hand moves); chords' attacks; Bach's
chords from a score (the Partitas' rolled chords: the Mutopia BWV 1006 source is item 6's).

## Off-the-string strokes (2026-12-01, thirteenth session)

docs/VIOLIN_HANDOFF.md item 1. Code: the score's `spicc` (`score.MARK_KINDS`, kind "spiccato"), the player's bouncing bow
(`player.bounce_contact`, `bounce_pulse`, `landing_speed`, `spiccato_hair_m`, `bounced_bow`; `BOW_J_KG_M2`, `HAIR_*`,
`BOUNCE_*`, `SPICC_*`), a spiccato note judged over its contact (`violin_meditation._motion`);
`scripts/violin_spiccato.py` (`reference`, `model [--set ...]`, `take`) -> `reports/violin/spiccato/`; tests
`tests/test_violin_spiccato.py` (4). The bow's vertical motion lives in the player (the bounce is 6-20 Hz, far under the
string's vertical modes, so the string is a static spring there): its contact force is the engine's `bow_force_n`,
which already lifts the ribbon at zero force and lands it slipping. The engine is unchanged.

**The reference measured first** (`reference`: the Philharmonia violinist's 35 spiccato phrases, against his staccato
phrase at the same pitch and dynamic, 20 pairs: one player, one room, the bow leaving the string against stopping on it):
0.254 s apart (3.9 notes a second: a slow spiccato), attack 54 ms (his staccato 61), peak to -10 dB 62 ms (the same
as staccato), the level before the next note **+4.8 dB over staccato's** (the string rings on), centroid x 0.85 (quartiles
x 0.74-1.16). Time-resolved (`noise_profile`: 40 ms frames from each onset, the noise between harmonics re the frame's
harmonics): his spiccato's first 30 ms -23 / -25 / -25 / -28 dB, ~6 dB noisier than his staccato's start at equal level,
the same from 50 ms on (-35 ... -52). The whole-phrase noise figure (+5-10 dB over staccato) is mostly his staccato's
resting-bow tail and doesn't separate the two; a 20 ms harmonic share can't resolve the low notes (dropped).

**The sources** (read in the papers, the PDFs on Guettler's site, knutsacoustics.com/files/): Askenfelt & Guettler, "The
bouncing bow: an experimental study", CASJ 3(6) II, 3-8, 1998 (the rigid-bow bounce f = sqrt(T r / (1 - r / L) / J) / 2 pi
follows their Fig. 2 to 2/3 of the bow; Q 15-20 hand-held; mechanical spiccato: 0.5 N static, 1.5-2 N peaks, contacts
40-60 ms, a landing at ~0.25 m/s rising 0.12-0.23 N/ms with a 150 Hz ripple; players' 11 Hz spiccato on points bouncing
13.7-14.5 Hz); Guettler & Askenfelt, "On the kinematics of spiccato and ricochet bowing", CASJ 3(6) II, 9-15, 1998 (the
force 53 degrees behind the speed); Guettler's CISM lecture "Some Physical Properties of the Modern Violin Bow" (60 g,
balance 190 mm, J 0.0053 kg m^2, hair 60 N over 0.65 m, the string's stiffness in series); Demoucron, Vienna Talk 2010
(viennatalk.mdw.ac.at, Pap_01_50: sautillé peak forces p 0.22 / mf 0.65 / f 2.1 N at 90 bpm, ~2x the sustained map; ~70 ms
bells; peak bow speeds 8 / 33 / 76 cm/s); Ablitzer et al., JASA 131 (2012), and Gough, JASA 131 (2012), read but not used
(the stick's compliance; the bounce under the rigid one in the bow's upper half).

**Built:** the bow a rigid stick about the frog, its contact a mass J / r^2 on the hair in series with the string
(`bounce_contact`): 11.5 / 15.2 / 19.7 Hz at 0.30 / 0.39 / 0.47 m (A & G's 12.5 / 16 / 20.5 on a rigid support, the
string's compliance 1-2 Hz under, as they say); one landing per note, caught after it leaves (`bounce_pulse`, Q 17), its
peak `SPICC_PEAK` 2 x the map's force (Demoucron), the bow's weight pressing at most a quarter of it (A & G's 0.5 N under
2 N); the stroke a half sine of speed per note, alternating, its peak `SPICC_SPEED` (Demoucron), 53 degrees of the force's
cycle before the force's peak; the place on the hair by the note rate (`spiccato_hair_m`: the bounce 2.5 Hz above the
rate, A & G's players' rule extended to slower notes, provisional): 11 a second -> 0.34 m (their typical point), 6 a second
-> 71 ms contacts (Demoucron's ~70 ms bells at ~6 a second: an independent check), 3.9 a second -> 0.14 m, 94 ms. The
hair's own mass (`BOUNCE_SLOPE` 2.2, a second mass between the string and the rigid bow, its ripple 150 Hz, Q 30): under A
& G's mechanical conditions the force rises 0.19 N/ms (measured 0.12-0.23), peaks 1.55 N (1.5-2), lasts 48 ms (40-60).

**Checked** (`model`: 12 of his phrases' notes, the model's spiccato against its own staccato, the same measures):

| | violinist | 0.35 m fixed | by the note rate | + the hair's mass (adopted) |
|---|---|---|---|---|
| attack | 54 ms | 31 | 42 | 42 |
| peak to -10 dB | 62 ms | 78 | 95 | 96 |
| level before the next note re staccato | +4.8 dB | -0.5 | +4.1 | +4.2 |
| centroid re staccato | x 0.85 | x 1.17 | x 1.05 | x 1.10 |
| noise, first 30 ms (dB re harmonics) | -23 to -28 | | -30 to -34 | -31 to -34 |

The peak force swept (x 1, 1.4, 2): the centroid ratio stays x 1.09-1.13; x 1 loses h1 by 8.6 dB and the tail (+1.5 dB):
brightness doesn't follow the force here; 2 kept (sourced). **Known misses:** the landing is 3-6 dB cleaner than his at
equal level (his rise is also 20-30 ms slower, his staccato's too: not spiccato's alone); the hair's ripple doesn't change
it; the likely missing physics is the ribbon's 150-200 hairs landing one by one (the model's four points land together).
The colour (x 1.10 vs x 0.85, overlapping quartiles) is not explained.

**The weak-tone noise, checked on paper:** session 12's +10-25 dB lies mid-gap between harmonics; a force modulated at the
bounce (6-20 Hz) puts sidebands within ~20 Hz of each harmonic, never mid-gap, so the bouncing bow can't be it. The stick's
higher modes (59-169 Hz pivoted, A & G Fig. 6; 60-1700 Hz free, Guettler) could reach the gaps, but only if the string
drives the bow (the friction along the hair exciting the stick): a two-way coupling the model lacks. An option, not built.

**Takes** (`reports/violin/spiccato/takes/`, at the fixed playback level, rendered with the hiss at 0.03): a line of our own
(violin_timbre's phrase up and back, mf to f and back, 120 bpm) in spiccato eighths (4 a second) and sixteenths (8 a
second), beside the same in staccato. Ricochet and sautillé (the bow left to bounce, not caught) are not built. S08's classes over each contact's last 60 % read the 4 a second take "decaying" (22 of 27: fewer than 3 slips, the
release's falling force letting the string slide) and the 8 a second take "raucous" (24 of 27); neither is judged
yet: the window must leave the release out (the force's peak half, say), and no reference has spiccato at 8 a second (the
violinist's are all 3.9: the rate rule's other end is unchecked).

### Off-the-string strokes, the rest (2026-12-01, fourteenth session)

Code: `_motion` judges a spiccato (or ricochet) note over its force's peak half (from the first to the last sample at half the
contact's peak force); the engine's optional `Controls.bow_contact` and the player's `SPICC_ROLL` (off); ricochet
(`score`'s `ric`, `player.ricochet_train`, `landings`, `ricochet_throw`, `ricochet_bow`, `RICOCHET_*`, `Plan.bounces`);
`violin_spiccato.py take` adds `ricochet_4per_beat`. Tests 2 more.

- **Two bugs found.** `_motion`'s spiccato branch read an unbound `t1` (its loop named it `_t1`): session 13's last take run died
  in the analysis (its `take.log`), so the spiccato takes on disk were an earlier run's, rendered before session 13's last
  spiccato values, and their "decaying" / "raucous" classes came from it. And `violin_meditation.play` passes no string tensions:
  the bounce then rode on a 1 N string (~44 N/m in series with the hair), so every spiccato note rendered through `play` bounced on
  a nearly slack string. The bounce now takes the violin's tensions when none are given (`ten_bow`); the studies
  (`violin_spiccato.py model`) passed them, so session 13's fitted figures stand. The pizzicato fallback (a fixed 4 mm pull
  without tensions) is left as it is: it moves the Méditation take's pizz notes; an option.
- **Spiccato's landing, measured by its sound.** The odd / even harmonic dip (`violin_detache.odd_even_profile`): the violinist's
  spiccato 12.8 dB median (quartiles 5.8-19.0), 65 % of notes over 10 dB; his staccato 4.82 / 26 %; the model's staccato 4.32 /
  25 % (a match), its spiccato **3.83 / 18 %**. So a real spiccato landing passes through a strong two-slips-a-period phase that the
  model's barely has: the character behind session 13's "landing 3-6 dB too clean". Tried: the hairs landing one by one
  (`SPICC_ROLL`: the ribbon's points touching in turn as the force rises, the fingerboard-side edge first): cleaner, not noisier
  (first frames -33 to -41 dB against -31 to -34; the attack 42 -> 49 ms toward his 54, the fall 96 -> 82 ms toward his 62); the
  bow placed lower (`SPICC_ABOVE_RATE_HZ` 1.0): dip 5.0 dB; a heavier bow (`SPICC_STATIC_SHARE` 0.5): it never leaves the string.
  The lead for next time: Guettler's attack diagram at the landing (the bow already moving when the force arrives multiple-slips;
  his force rises 20-30 ms more slowly than the model's).
- **Ricochet built.** The bow thrown once in its upper half (`RICOCHET_HAIR_M` 0.45 m, provisional) and left to bounce under its
  weight share: `bounce_contact`'s mass on the hair and string (with the hair's mass) integrated through its flights, the contact's
  damping taking energy at each landing (the bounces shrink and quicken). The throw sets the rate (a harder throw flies longer):
  its first contact's peak is solved for the group's note rate (a first try threw at the spiccato's peak, 1.9 N at f, and flew
  240-300 ms). Checked against Guettler & Askenfelt 1998: at their 10.5 notes a second the solved throw's peaks are 1.15-1.35 N,
  falling (theirs 1.4-1.5 N); the take at 8 a second lands 119-126 ms apart at 1.6-1.8 N. Sautillé is the spiccato at its rate
  (Demoucron's forces were sautillé's): not built apart.
- **The 8 a second spiccato:** no reference found (the Philharmonia's are 3.9 a second). The takes' slip classes over the force's
  peak half read "multiple" for nearly every bounced note; by the sound measure the model is cleaner than the violinist, not
  rougher, so the class is not a fault in itself.

## The bowed pitch (2026-12-01, thirteenth session; measured only, the user's call)

`scripts/violin_pitch.py iowa | philharmonia | model` -> `reports/violin/pitch/`: no reference states its tuning, so the
pitch is compared within one violin, bowed against the same string plucked (YIN medians: bowed over the active span, plucked
0.1-0.5 s after the onset). Iowa's open strings bowed read **+0.5 to +5 c above** plucked (medians pp +3.2, mf +2.6, ff
+4.2 c; ff - pp +1.8); the model's **6-9 c below** (pp -8.2, mf -7.0, ff -6.5; ff - pp +2.1). The force dependence matches;
the model's bowed string sits a constant ~10 c under the real one's relative to its free pitch: not the flattening effect
(that grows with force). Iowa's stopped notes scatter +-20 c (placements per take) and the Philharmonia's open-string
pitches have vibrato (and may be stopped): neither separates. Candidates, not studied: the sticking hair's and the ribbon's
effect on the Helmholtz period, the thermal contact. Not changed.

## The E string's stop (2026-12-01, thirteenth session; tried, off)

Built: one stop per string (`engine.simulate(finger=)` takes four; `violin.fingers()`, `FINGER_E`, and the player's
placement nearer the bridge by the change in T / k, `violin.stop_correction_m`, so a soft stop isn't heard flat: 5.2 mm on
the E at 1.3e4 N/m). Fitted to the absorption Iowa's F5-C6 need (1 / T60 = f0 A / 13.8 over the model's): no single
Kelvin-Voigt stop has a law that steep (F#5 needs none extra, G#5 four times as much); the best is 1.3e4 N/m / 0.35 kg/s
(rms 0.56 in ln A, was 1.17). Played (`violin_pizz.py notes --strings E --midis 77 78 80 82 84`): T60 x Iowa's 1.05 / 1.01 /
2.44 / 2.99 / 3.19 -> 1.11 / 0.86 / 1.68 / 3.00 / 2.75 (F5 ... C6). A soft stop transmits into the afterlength (finger to
nut, undamped in the model), which sends it back, rather than absorbing it. Off (`FINGER_E` None: bit for bit as before;
the tried values `FINGER_E_TRIED`); the afterlength's damping is the option to try with it. The step in Iowa between F#5 and
G#5 may be its player's change of position or finger.

## Double stops' leftovers (2026-12-01, thirteenth session; part)

A held note keeps its string and finger into the next chord where a position allows it (`player.CHORD_KEEP`, ranked before
the stopped-note count), the hand stretching around it up to `CHORD_STRETCH` 2 semitones (provisional), and a finger
retuned on its string by under 2 mm rolls rather than lifting (the pure tuning moves with each chord's lowest note). Winter
bars 47-56: held notes changing finger 7 -> 2 (bar 54's C5 kept; the two left are 4-semitone jumps).

**Session 14 (2026-12-01).** Code: `player.Plan.chords` (each chord's places as the player chose them), `CHORD_GUIDED`,
`CHORD_BETA_ON` (a study option), `PORTATO_ATTACK` / `PORTATO_MIN_SPEED` (options, off); `violin_multislip.voice_onset`,
`settle_time`'s span; `violin_meditation.play` judges a chord by its held voices from their own arrival (`voice_settle_s`, the
worst the chord's) and a short staccato / portato note over its sounding part's last 70 %; `violin_doublestops.py held --vel`
(per-voice settle times, the notes alone beside them) and `changes` (the pairs as detached chords at a bow change, against the
same line's lower and upper notes alone); `violin_vivaldi.py portato | portato_detache | portato_staccato`;
`scripts/violin_detache.py` (`reference | model`). Tests 5 more (99).

- **Chords' attacks.** The cadence's 29 % within 90 ms was mostly the measure: it timed a chord from its start on the top
  voice, which a rolled chord reaches only after `ROLL_S` + `ROLL_CROSS_S` = 90 ms. Timed per voice from its arrival: from rest
  a double stop's voices settle as fast as their notes alone (`held`: median 30 ms, 91 % within 90 ms, at mf and f alike); at a
  bow change at f the lower voice is slower (`changes`: median 0.10 s, 45 % within 90 ms, against 0.065 / 73 % for the same notes
  alone; upper voices 0.04 s, 82 % / 95 %). The bow's one distance for both strings (beta on the geometric mean of their lengths)
  is part of it: placed on the lower string's length, 59 %; no reference has chords' attacks, so it stays "mean". The cadence now
  reads 0.04-0.13 s per voice (the slowest voice 0.10-0.13 in four of seven chords).
- **Chord shifts.** `chord_hand` lifted every finger at a chord in a new position and landed them `SHIFT_S` (90 ms) later, the
  bow playing the open strings meanwhile (six such 85-99 ms gaps in Winter's bars 47-56, mid-tremolo). Now (`CHORD_GUIDED`) a
  finger already down on a voice's string slides to its place with its pressure eased (as a single note's shift; the flat
  finger too, as the finger it is), the new finger falling as the slide arrives: no voice unstopped for 40 ms or more (Winter's
  voices with any gap over 5 ms 27 -> 10, all the fingers' own fall). Winter's tremolo double stops 90 -> 97 % of the voices'
  strokes Helmholtz. Players shift double stops so (model knowledge).
- **The long chord.** Not a chord problem: judged Helmholtz now (the old take's "multiple" predates session 13's re-render), 97-98
  % of its 20 ms windows Helmholtz, its few bad ones where its notes alone also have them (the bow's wander, same seed).
- **A measuring artifact found:** `settle_time`'s 20 ms span held 3.92 periods of G3, and as its phase drifted one window held 3
  slips (0.77, under 0.8): the open G read "never settled" (1.35-1.47 s in `held`, nan in the cadence). The span now holds at least
  5.2 periods (a regular slip train counts 5 or 6 wherever it falls); unchanged from 260 Hz up. Every settle share recorded before
  on G-string notes was pessimistic.
- **The staccato passage:** Winter's bars 19-22 (the tutti's dots under slurs: a portato; Db5 / E5 eighths in pairs, then F5 and
  fifteen F4 sixteenths four to a bow; the pitches from the edition's MIDI; f provisional). The fast F4s read "multiple" (40 of 48
  by the slip): after each bow change or portato stop a stopped string locks into two slips a period for 50-150 ms (intervals 0.47
  / 0.53, 0.27 / 0.73 periods) before Helmholtz; open strings settle at once. Neither a bite (`BITE` 1.6) nor no force dip at the
  change (`CHANGE_FORCE` 1) helps. Measured against a real reference by the sound (`violin_detache.py`: per 20 ms frame from each
  onset the odd harmonics' power over the even, a note's dip its late median minus its lowest frame in 20-150 ms; two slips a period
  weaken the odd ones): the Philharmonia violinist's détaché phrases (13, mostly stopped G-string notes at mp / mf, 3.3 notes a
  second) dip 3.97 dB median, 16 % over 10 dB; Winter's F4s 4.67 dB / 18 %, détaché 4.15 / 15 %, separate staccato 8.33 / 41 %.
  So the model's bow-change transients sound within a real player's; at his own rate and notes the model is cleaner than him
  (0.85 dB, 0.6 %). Options studied, both off: `PORTATO_ATTACK` (a portato note restarting as Guettler's attack: Helmholtz 23 -> 42
  %, dip 1.74 dB, but at p its soft attack takes ~0.2 s to reach speed and Winter's trilled portato pairs went 58 -> 0 of 64 notes
  settled per trill note) and `PORTATO_MIN_SPEED` (Galamian's louré, the bow slowing to a share instead of stopping: at 0.3, 48 %,
  dip 3.0 dB). Not done: Bach's chords from a score (item 4's BWV 1006 source).
- Found on the way: Eb6 alone on the E string radiates its fundamental 12-18 dB under C6 / D6 (any seed): the body's radiation
  dip at ~1.2 kHz; Iowa's violin dips the same (its pp Eb6's fundamental 19-22 dB under C6 / D6). Not a chord fault.

## The rosin's hiss at 0.03 (2026-12-01, thirteenth session; the user's call)

`player.ROSIN_NOISE` 0.1 -> 0.03 ("The bow's noise": Iowa's floor was its room). The radiation refit
(`violin_radiation_fit.py --bridge full`, `reports/violin/radiation/rosin003/`, installed; the old law in
`before_rosin003/`): x 6.668 (300 / f)^0.754 -> **x 6.571 (300 / f)^0.744**, rms 3.398 -> 3.379 dB (played unit 53, 2.94),
Iowa (held out) 5.02 -> 4.97 dB. S08's protocol runs without rosin noise and the stops are unchanged: rechecked anyway, open and stopped at 1.032 (`reports/violin/schelleng/s13_open/`, `s13_stopped/`): identical to `s08_stoppani_full_losses` and `s08_stopped_k110000`. The trill
test's one seed read 10.0 a second at 0.03 (a missed crossing pair in its 0.5 s; seeds 2-3 12.3-12.5): it takes three seeds
now. Every take recorded before this has the old hiss.

## The afterlength damped, and the E string's stop (2026-12-01, fifteenth session)

docs/VIOLIN_HANDOFF.md item 1 (the user's yes). Code: `scripts/violin_finger.py stop [--grid]` (the stop's loss with its
afterlength: the string alone on a rigid bridge, stopped at a note, plucked at 1/18; each harmonic's decay rate over a rigid
stop's at the same place, as an energy loss per reflection, 1 - exp(-2 sigma / f1): what the stop takes plus what the afterlength
keeps and loses, which `reflection` counts apart), `violin_pizz.py notes --set E_K= E_R= E_W= E_PULP_R= E_PULP_OFFSET=` (the E's
own stop); `violin.FINGER_E_FIT` **5e4 N/m, 15 kg/s** (an option: `FINGER_E` stays None). Tests 2 more (`test_violin_finger.py`).

- **The afterlength matters only behind a soft stop.** FINGER (1.1e5 N/m, 30 kg/s) passes ~0.01 % of the energy at the E's
  notes: nothing behind it can be heard. Session 13's soft stop (1.3e4, 0.35) takes 1.6-3.5 % per reflection at the fundamental
  (FINGER 1.4-1.8 %) but **less** at h3-h4 (0-1 % from G#5 up, FINGER 2-2.5 %): they pass into the afterlength and come back. The pulp
  behind the stop (6 mm toward the nut: the existing `pulp_offset_m` < 0) at Wiertlewski & Hayward's ~1 kg/s doesn't give h2 back
  (G#5 / A#5 / C6 1.7 / 0.3 / 0.9 % -> 1.1 / 0.6 / 0.5 %); at 3 kg/s it does (2.9 / 2.5 / 1.2 %); the fundamental moves little
  above F5 (G#5 3.2 -> 3.1 / 3.5 %; F5 1.6 -> 3.3 / 4.0 %). On the E's 4.75 mm grid a pulp 6 mm
  behind shares nodes with the clamp's spread: part of what it adds behind the stiff stop (h2-h4 +0.5-2.5 %) is the stop's own
  damping. Not adopted: behind the fitted stop below it moves nothing (rms 0.331 -> 0.329).
- **The reference was one take per note.** Iowa's mf E pizz (files `E5Ab5`, `Ab5F6`) gave session 13 F5 0.82 s, F#5 0.73, G#5
  0.25, A#5 0.18, C6 0.11, a step between F#5 and G#5 that no stop law can make (G#5 needs ~4 % more per reflection than F#5,
  two semitones up). The same notes in Iowa's other takes (both mf files, pp, ff): F5 0.30-0.82 s, F#5 0.41-0.73, G5 0.22-0.68,
  G#5 0.25-1.37; G5 in the *first* file is already 0.30 s, so the step isn't the file boundary. Over all takes the medians fall
  smoothly (0.51, 0.49, 0.33, 0.25, 0.15 s) and the model's FINGER rings x 1.5-2.3 longer, rising with pitch: one stop law can
  follow that.
- **Fitted** (`stop --grid`: k 1.3e4-1.1e5 N/m x r 0.35-30 kg/s x the pulp 0 / 1 / 3 kg/s, predicted per note from the loss's
  change, then rendered): 5e4 N/m, 15 kg/s takes 2.7-3.3 % at the fundamentals, 3-4.5 % at h2-h4 (FINGER's twice). Rendered
  (`notes_e_k5e4_r15.json`, F5-C6 at mf), against the medians of Iowa's takes per harmonic: fundamentals x 0.85 / 0.53 / 1.00 /
  1.29 / 1.30 (FINGER x 1.41 / 0.88 / 1.77 / 2.07 / 1.94), h1-h2 rms 0.55 -> **0.36** in ln T60; the overall T60 x 1.63 / 1.17 /
  1.27 / 1.96 / 1.80 (FINGER x 1.68-2.33), F5's overall held up by something ringing late (its fundamental fell 0.82 -> 0.49 s).
  The stop correction 0.84 mm. The decays' T60s in `reports/violin/pizz/notes_e_all_base.json`, `notes_e_k5e4_r15.json`; Iowa's
  takes per note read from its files (pp `E5B5`; mf `E5Ab5`, `Ab5F6`; ff `E5A5`, `Bb5G6`). G5, A5 and B5 (the open G's 4th harmonic, the open A's octave, the open E's 3rd at B5's 2nd) ring
  x 3-5 Iowa's either way: the after-ring, left out ("Rules": octave coincidences).
- **Bowed, it barely moves a held note** (G#5, A5, A#5, C6 at mf and f, one seed): levels within 0.1-0.7 dB, the bridge force's
  harmonics within 0-1.5 dB, all Helmholtz. The ladder (`violin_anchor.py ladder --tag s15_estop | s15_base`) moved its one
  stopped E note, A5, by -14 to +4 dB: the open A's octave, whose sympathetic ring (~4 c wide) the stop's 0.84 mm correction
  detunes, not the tone.
- **The radiation refit moves the whole law** (`reports/violin/radiation/estop15/`; on today's code without it,
  `estop15_base/`, identical to session 13's `rosin003/`): x 6.571 (300 / f)^0.744 -> **x 8.184 (300 / f)^0.895**, the CNSM scales
  3.38 -> 3.07 dB (the played unit 2.94 -> 2.54), **the held-out Iowa 4.97 -> 5.98 dB** (its tilt: +1.5 dB at 500-1250 Hz, -1 to
  -2 dB above 4 kHz). The fit's bowed E notes (G5-G6, cached per note) move by +-1-11 dB per harmonic, both ways, a sensitivity
  the held notes above don't show.
- **Not adopted** (the user's call, "options before model changes"): `FINGER_E` stays None (bit for bit as before); the fitted stop
  is `violin.FINGER_E_FIT`. S08's protocol plays the D string, whose stop is FINGER: unchanged by construction. Listening:
  `reports/violin/pizz/listen/e_stop/` (G#5, A#5, C6 plucked at mf with FINGER and with the fitted stop, `{finger,fitted}_E_*/take.wav`,
  beside Iowa's own takes `iowa_E_*.wav` matched to the FINGER take's level).

## Spiccato's landing (2026-12-01, fifteenth session)

docs/VIOLIN_HANDOFF.md item 2. Code: `violin_spiccato.py`'s `phrase_row` measures each note's odd / even dip
(`violin_detache.odd_even_profile`, onset to the next, the phrase's last to the file's end), pooled in `summarize`
(`dip_db_self`, `dip_db_staccato`: quartiles and the share over 10 dB). The reference by the script: the violinist's spiccato
**12.4 dB median, 64 % over 10** (35 phrases), his staccato 5.5 / 27 %; the model's spiccato 4.4 / 21 %, its staccato 6.1 / 24 %.

**Guettler's account** (his thesis' introduction to Paper III, knutsacoustics.com/files/thesis-guettler-020607.pdf, p. 16; the
paper itself not found online): only a bow on the string as it changes direction (pattern a) gives clean attacks, the release
"just before the normal bow force reaches its maximum"; a bow that turns in the air and "lands on the string with substantial
horizontal speed" (b) causes "multiple slips at every onset". Four phases: a ~30 ms build-up, the bow leaving, a forced decay
under a lightly touching returning bow, a firm grip quieting the old corner before the reversed stroke. The model's stroke (the
speed's peak 53 degrees of the force's cycle before the force's) turns ~108 ms before the landing and lands at ~97 % of its
peak speed: pattern b. Its landings are nonetheless cleaner than the violinist's.

| (`model`, 12 notes) | dip median (share > 10 dB) | attack | fall10 | tail re staccato | centroid re staccato |
|---|---|---|---|---|---|
| violinist | 12.4 (64 %) | 54 ms | 62 ms | +4.8 dB | x 0.85 |
| lag 53 degrees (now) | 4.4 (21 %) | 44 | 95 | +3.4 | x 1.10 |
| lag 0 | 4.8 (25 %) | 43 | 87 | +4.2 | x 1.13 |
| lag -80 (lands at ~45 % speed) | 5.0 (35 %) | 37 | 98 | +6.2 | x 0.93 |
| lag -153 (the turn at the landing: a) | 7.7 (27 %) | 44 | 112 | +3.9 | x 0.78 |
| lag 120 | 5.8 (24 %) | 42 | 54 | +1.2 | x 1.05 |
| the hair's mass off / heavier (`BOUNCE_SLOPE` 1 / 3) | 4.8 / 4.6 | 48 / 44 | 91 / 90 | | |
| half the landing force (`SPICC_PEAK` 1) | 4.8 (23 %) | 54 | 74 | +2.7 | x 1.24 |
| the stick's modes in the force (`STICK_NOISE` 0.3) | 3.2 (20 %) | 42 | 92 | +3.3 | x 1.01 |

No landing reaches the violinist's two-slip phase: the speed at the landing, the turn, the force's size and rise, the hair's
mass, the stick, and (session 14) the hairs landing one by one leave the share over 10 dB at 20-35 % against 64 %. In the model a
turn at the landing (Guettler's clean pattern) dips *more*, and darkens the stroke to the violinist's colour (x 0.78 vs his
0.85, session 13's open "colour" item), but its fall is 112 ms against his 62. Halving the force doesn't deepen the dip, so the
landing isn't near the model's lower force limit (its open D's c_lower 2.5-3x under S08's, "The finger's termination"); `SPICC_PEAK`
0.6 left phrases without measurable notes. Nothing changed (`SPICC_LAG_DEG` 53, sourced). Open: what makes a real landing
double-slip (the string's own response at low force: S08's R^-2.3 lower limit, which the model doesn't follow; or the previous
note's corner still running when the reversed stroke grips, Guettler's phases 3-4).

## The stick's modes (2026-12-01, fifteenth session)

docs/VIOLIN_HANDOFF.md item 3 (the user's yes): the string driving the bow, the only bow motion that could reach the weak-tone
noise between harmonics (the violinist's sul ponticello +21 / +17 / +14 / +14 dB at 250 Hz-2 kHz over his ordinary notes, his
natural harmonics +12 at 1-2 kHz; the model +7 / +4 / -1 / -4 and +1 / +3). Askenfelt & Guettler 1998 Fig. 6 (read from the
rendered page): the pivoted bow's modes 14 Hz (the bounce), 59, 157, 169 Hz, "Q-values ... of the order of 30". Session 13 ruled
out the bounce (its sidebands stay within ~20 Hz of the harmonics); the stick's 59-169 Hz sidebands do reach mid-gap on low notes.
Code: `player.STICK_NOISE` / `stick_noise` (white noise through the three modes as a relative force fluctuation, an open-loop
bound), `engine.Stick` (the closed loop: the friction summed over the strings drives the modes, resonators with no DC response,
their sum modulating the bow force a sample later; `violin.STICK_*`, the gain the force's relative change per newton of friction
at resonance, provisional), `scripts/violin_stick.py probe`; both off (bit for bit). Tests `test_violin_stick.py` (2).

- **The open-loop bound reaches the violinist** (`violin_articulations.py notes --kinds ponticello natural --set STICK_NOISE=`,
  `violin_bownoise.py dirs`, `reports/violin/bownoise/stick*`): 30 % rms on the techniques only, the ordinary notes without,
  gives ponticello +20.3 / +14.0 / +9.1 / +8.4 / -2.3 / +4.8 dB (the violinist +21.2 / +17.2 / +14.1 / +13.7 / +6.5 / +2.9) and
  harmonics +11.4 / +12.6 / +8.2 / -0.2 at 1-8 kHz (his +11.7 / +12.2 / +2.6 / -0.6); 10 % about half. On every note alike it
  cancels in the difference. So the mechanism needs the weak tone's friction to drive the stick far harder than Helmholtz motion's.
- **The closed loop doesn't** (`probe`, G3 p / B4 mf sul ponticello, E6 natural harmonic, against their ordinary notes): the
  modulation 0.04-0.08 % rms per 0.3 / N of gain, 0.14-0.33 % at 1 / N, linear in the gain; ponticello drives it 1.4-1.6x the
  ordinary note, the harmonic no more. At 3 / N the ponticello B4 runs away (135 % rms): the friction follows the force, so the
  loop's gain passes 1 at the modes' Q before the modulation gets anywhere near 30 %. The friction's content at 59-169 Hz is the
  bow's slow variation, alike in weak and ordinary tones. **Ruled out** as the weak-tone noise through the normal force. Not
  studied: the hair's own longitudinal modes (the ribbon is a massless spring, `HAIR_K_N_M`), the other path from the friction
  into the contact.

## The bowed pitch's offset, studied (2026-12-01, fifteenth session; nothing changed, the user's call)

docs/VIOLIN_HANDOFF.md item 4. Code: `violin_pitch.py model --open --kinds ... --set NAME=VALUE --name N` (violin constants per
run, the module reloaded per job). The open strings bowed at mf against the same string plucked (`reports/violin/pitch/s15_*.json`;
Iowa's open strings +2.6 c, all +0.5 to +5):

| bow (`violin.BOW` and its parts) | bowed - plucked, mf, open (quartiles) |
|---|---|
| point bow on the friction curve (`point`) | +0.9 / **+2.1** / +4.2 c |
| ribbon and compliant hair on the friction curve (`ribbon`) | +3.0 / **+3.7** / +4.9 |
| a point with thermal friction (`thermal`) | -4.0 / **-3.8** / -2.9 |
| ribbon, compliant hair, thermal (`full`, the instrument's) | -7.6 / **-7.0** / -6.2 |
| `full` on one point (`RIBBON_WIDTH_M` 0.1 mm) | -11.3 / -9.2 / -7.5 |
| `full` with rigid hair (`HAIR_K_N_M` 1e12) | -17.6 / -12.9 / -7.8 |

**The offset is the thermal friction.** Both friction-curve bows sit on Iowa's +2-4 c; the thermal law flattens by 6-11 c. The
ribbon's width and the compliant hair sharpen (by ~1.5 c on the friction curve, by 2-6 c under thermal friction), so they hide part
of it. The force dependence (ff - pp +2 c) is the same with either law. Not changed (VN4 adopted the thermal bow for S08's limits
and Helmholtz from rest). An option for the user: the thermal law's parameters that set its hysteresis (the contact's size, the
hair's speed past it, `thermal.kernel`), checked against both this offset and S08's limits.

## The thermal law's hysteresis (2026-12-01, sixteenth session; nothing changed)

The user's call on session 15's option: study the thermal law's parameters against the bowed pitch's ~10 c offset and S08's
limits. Code: `violin_pitch.py sweep --variant NAME:SET[+SET]` (the open strings bowed at mf against the same strings plucked
once; `--set thermal.NAME=VALUE` sets a `varimu.violin.thermal` constant, the module reloaded and `kernel`'s defaults rebound per
job: `apply_settings`), `violin_schelleng.py --set` (the same, in S08's workers), `violin.THERMAL_SPEED_SCALE` (a factor on the
kernel's hair speed, 1 = the run's bowing speed: bit for bit). `reports/violin/pitch/s16_sweep{1,2}.json`.

| variant (bowed - plucked, open strings at mf, median of four; Iowa +2.6 c) | c |
|---|---|
| today (W03: radius 250 um at 1 N, the hair at the run's speed, the fall 40 K, mu 1.2 -> 0.35) | -7.0 |
| contact radius x 0.5 / x 2 | -5.8 / -5.8 |
| the hair's speed past the contact x 0.5 / x 2 / x 4 | -7.0 / -6.3 / -6.2 |
| a keratin hair half-space (1300 kg/m^3, 1500 J/(kg K), 0.3 W/(m K); W03's is PMMA-like) | -7.3 |
| the knee x 5 (`W03_KNEE` 0.5) | -6.9 |
| mu's levels 0.8 / 0.4 (S08's), 1.0 / 0.35, 1.2 / 0.5, 1.2 / 0.25 | -5.0, -6.3, -7.0, -6.1 |
| the fall over 80 / 20 / **10 K** | -7.4 / -4.9 / **-0.6** |
| 10 K with the hair x 4 | -5.2 |

**The contact's size and the hair's speed past it, the hysteresis' two parameters, move the pitch by about 1 c**, as do the
law's levels and knee and the hair's material. Only the law's temperature scale moves it, and at 10 K the offset is gone. A
probe of the open D at mf (`temperature_k`) says why: under W03's 40 K the contact swings ~33 K a period about a 23 K mean (W03's
simulated contacts 17-31 K) and mu cycles 0.37-0.91: that cycle is the hysteresis, and it flattens. With a 10 K fall the contact
never cools under 10 K (mean 17 K, swing 6 K) and mu sits at 0.35 throughout: the "fix" is a constant Coulomb coefficient, the
thermal law switched off, against W03 Fig. 3's measured rosin (a fall over ~40 K). S08 with it (`schelleng/s16_fall10/`): c_lower
0.87 / 0.88 / 0.89 / 0.56 / 0.11 mN over beta 0.04-0.19 (S08 0.69; today 0.24-0.27), c_upper 48-73 mN (today 48-71, S08 91): the
lower limit nearer S08's at small beta and collapsing at the largest, not S08's R^-2 either. **Not adopted, and no sourced
parameter is left:** the offset is the measured rosin law's own (W03), kept. Open: whether real rosin's ~10 c is hidden by
something the model lacks (the string's own heating along its length, a rosin layer's thickness), with no reference to fit.

## The hair's longitudinal modes (2026-12-01, sixteenth session; ruled out, off)

The user's call: the last path left for the weak-tone noise (session 15's "The stick's modes"), open loop first. The ribbon was a
massless spring (`violin.HAIR_K_N_M` 1.25e5 N/m = E A (1 / L1 + 1 / L2) at the bow's middle). With its mass each half of the hair,
clamped at the frog or the tip and driven at the contact, has quarter-wave modes c / (4 L) (2 k + 1), c = sqrt(E / rho):
provisional, model knowledge (horse hair, keratin: E ~5 GPa, rho ~1300 kg/m^3, c ~1960 m/s; Q ~20 for a keratin fibre's loss
factor ~0.05): 1.5, 4.5, 7.5 kHz each side at the middle. Code: `player.HAIR_NOISE` / `hair_noise` (the open loop: white noise
through those modes as a relative fluctuation of the bow's speed), `engine.HairWaves` / `BowModel.hair_waves` and
`violin.HAIR_WAVES` / `hair_waves()` (the closed loop: per contact point the hair's two halves as lossy waveguides, clamped ends,
a one-pole loss per round trip with unity at DC, the delays less its phase delay at the mode; the contact's hair moves at v_in - F /
(2 Z), Z = E A / c = 10.4 kg/s shared by the points; the engine's `hair_v_m_s`). The lines alone: modes 1.52 / 4.71 / 8.06 kHz, the
first's Q 19.3, the spring at low frequencies 1.253e5 N/m. Both off (bit for bit). `reports/violin/bownoise/hair/`, `hair.json`,
`hair_waves.json`.

| noise between harmonics re ordinary (dB at 250 / 500 / 1k / 2k / 4k / 8k Hz) | ponticello | natural harmonics |
|---|---|---|
| the violinist | +21.2 / +17.2 / +14.1 / +13.7 / +6.5 / +2.9 | - / - / +11.7 / +12.2 / +2.6 / -0.6 |
| today | +7.1 / +3.7 / -0.6 / -3.8 / -10.6 / -3.0 | - / - / +0.7 / +2.8 / 0.0 / -6.5 |
| open loop, 30 % on the techniques only | +19.3 / +13.6 / +13.3 / +13.5 / +9.0 / +13.4 | - / - / +17.5 / +20.2 / +21.2 / +15.7 |
| closed loop (the hair's waves on every note) | +9.3 / +5.0 / +2.9 / -0.9 / -7.3 / -1.2 | - / - / -0.3 / +1.8 / -1.3 / -7.6 |

- **The open loop reaches the violinist** below 2 kHz on ponticello (and overshoots above, and on harmonics): the mechanism could
  make the noise if the hair moved ~30 % of the bow's speed in its modes.
- **The closed loop moves it 1-3 %** (a probe, 0.8-12 kHz of the hair's velocity over the bow's: ponticello G3 p 1.5 %, B4 mf 3.2
  %; the natural harmonic E6 1.3 %; their ordinary notes 1.5 / 1.4 / 1.1 %): weak tones drive it 1.0-2.3x harder, ~10x short. The
  friction's content up there is the Helmholtz corner (periodic: at the harmonics, not between them), 0.02-0.05 N rms in either
  tone, through the lines' peak admittance of 1.2 s/kg only on resonance. Ponticello gains 2-4 dB between harmonics, harmonics none.
- **Ruled out** as the weak-tone noise, like the stick's modes: neither path from the friction back into the contact (the normal
  force, the hair's stretch) is driven hard enough by the string. What's left is in the friction itself (the real rosin's
  fluctuation in an irregular slip, which session 12's two laws didn't find), or in the recording (the violinist's own bowing of the
  technique). No further option.

## Off-the-string strokes in a piece (2026-12-01, sixteenth session)

docs/VIOLIN_HANDOFF.md item 1, the user's choice of score: Bach's Preludio, Partita No. 3 in E major, BWV 1006 (Mutopia's
LilyPond edition from the Bach-Gesellschaft 1879, typeset by Hajo Dezelski, CC BY-SA 3.0; its `.ly` and `.mid` in the ignored
`cache/violin/sources/bach1006/`). Code: `scripts/violin_bach.py PASSAGE [--stroke spicc|detache] [--set] [--out]` (the pitches
from the edition's MIDI, both voices merged: they alternate, one note at a time to bar 133; the edition's slur in bar 2 and its p /
f at bars 5, 7, 11, 13 as terraced velocities 0.4 / 0.7, provisional; tempo a quarter at 120, provisional) -> `reports/violin/bach/`;
the score's **string indication** `sul:G|D|A|E` (`score`: the articulation kind `sul_X`; `player.perform` places the note on that
string); flying staccato (`player.bounced_bow`'s `keep_dir`: spiccato notes under one slur keep the stroke's direction);
`violin_spiccato.py take --only fly_4 ric_arp_4` (a flying staccato four to a stroke on the take phrase, and `ARPEGGIO`, a ricochet
over four-string chords, a throw per chord) -> `reports/violin/spiccato/takes/`. Tests `test_violin_hair.py` (the flying staccato,
the pluck's timing; 5 in all, 108).

- **The bariolage needed string marks.** Bars 13-16 put the moving voice on the E string (`EEEEAEEE...`): no crossing. The
  edition writes two voices, the repeated e and the moving line alternating from bar 13's second beat; by the bariolage's
  convention (model knowledge: the edition prints no string marks) the repeated E is the open string and the moving voice is
  stopped on the A, so those notes carry `sul:E` / `sul:A` (`violin_bach.string_mark`): the take crosses every note. Its first
  render without them is `bach/no_string_marks/`.
- **The takes, judged by their sound** (the odd / even dip per note, `violin_detache.odd_even_profile`, each note's own f0; the
  violinist's spiccato at 3.9 a second 12.4 dB median, 64 % over 10): the opening (bars 1-12, 134 notes, 8 a second) in spiccato
  3.4 dB, 16 % over 10 (classes 34 multiple, 53 raucous, 44 decaying, 3 Helmholtz); the same in détaché 2.2 dB, 4 % (65 %
  Helmholtz, 78 % settled within 90 ms against players' 80-90 %); the bariolage in spiccato 1.4 dB (31 multiple, 17 raucous);
  the flying staccato 4.9 dB, 4 % (the line's spiccato 2.8 / 19 %); the ricochet arpeggio 3.1 dB, 5 % (landings 119-126 ms apart,
  peaks 1.55-1.72 N). No reference has spiccato at 8 a second, a flying staccato or a ricochet arpeggio (a web search found
  measurements of bow force and motion, none of these strokes): judged by ear. By S08's classes nearly every bounced note is
  "multiple" or worse, as session 14 found: the model is cleaner by its sound than the violinist, not rougher.
- **Ricochet across strings:** the throw's bounce takes the first note's string's tension (handoff item 1's worry); per string the
  bounce runs 18.1 (G) to 19.0 Hz (E) at the ricochet's place (`bounce_contact`): +-2.5 %, not changed. The arpeggio's strings come
  out G D A E per throw.
- **Spiccato's landing** stays open (nothing new tried: session 15's).

## The measured crossing time (2026-12-01, sixteenth session; an option)

The user's call: take up `CROSS_S` 0.22 (session 8's CNSM motion capture: slurred crossings 92 ms 20-80 %, a 0.22 s cosine; the
model's 40 ms ramp does it in 16 ms). First measured whether players cross faster in quick succession
(`reports/violin/multislip/mocap_crossings.json`, each crossing's time to the nearest other in its take): crossings under 0.2 s from
the next still take 83 ms (quartiles 58-125 ms, 349 of 1068), 0.2-0.45 s apart 117 ms, over 1.2 s 100 ms: **the crossing doesn't
shorten with the tempo**; in fast alternation the bow swings between the strings without settling. So a centred 0.22 s ramp
(`CROSS_LEAD_S` 0.11: the string changes at the note's onset), whatever the tempo; in a bariolage the ramps overlap (each ramp
starts from wherever the bow is).

| `CROSS_S` 0.04 (today) / 0.22 centred | Helmholtz | settled within 90 ms | within 10 ms |
|---|---|---|---|
| the Méditation, seed 2 (bars 3-15, 57 notes) | 98 / 98 % | 89 / 93 % | 35 / 32 % |
| the Preludio's bariolage in spiccato (48 notes) | 31 multiple, 17 raucous / 44 multiple, 4 raucous | | |

The Méditation's reference (players 80-90 % / 20-50 %) is met either way, slightly better with it; the bariolage's sound (the odd /
even dip 1.4 / 1.6 dB) is the same. The Preludio's opening in détaché (134 notes, crossing often at 8 a second): Helmholtz 65 -> 63 %, settled within 90 ms 78 -> 80 %, the dip 2.2 -> 2.9 dB. Not adopted (the user's call): `reports/violin/repertoire/cross_study/`,
`reports/violin/bach/cross_study/` hold the A/B.

## Chords' bow distance (2026-12-01, sixteenth session; an option)

`CHORD_BETA_ON` "low" (the bow's distance for a chord set on the lower voice's length) against "mean" (session 12's), chords at
bow changes at f (`violin_doublestops.py changes --vel 0.7`, each voice from its own arrival): the lower voice 0.085 -> 0.070 s
median, 55 -> 59 % within 90 ms; the upper 0.045 -> 0.040 s, 82 -> 86 %; the chords' Helmholtz share 95 -> 91 %; the same notes
alone 0.065 s / 73 % and 0.040 s / 95 %. A small gain for both voices; no reference has chords' attacks. Not adopted (the user's
call): A/B `reports/violin/doublestops/s16_beta_{mean,low}/changes/changes_chord.wav`.

## The takes' pizzicato (2026-12-01, sixteenth session)

The user's call: the takes' pull by the force law. Measured first: the pull's length only times the release (the string lets go
when the pad's force reaches the grip, `pluck_release_n`), so the fallback without tensions (`violin_meditation.play` passes none: a
fixed 4 mm) didn't change the level, it **let go early**: 47 / 35 / 19-24 ms before the note at p / mf / f (the force law within 1
ms). Fixed: `pluck` takes the violin's tensions when none are given (as the bounce since session 14); every take's pizz notes now
on the beat (the Méditation's and Winter's move). Test `test_a_take_without_tensions_plucks_on_time`.

**Its level, measured** (`scripts/violin_pizz_level.py` -> `reports/violin/pizz/level.json`): the Philharmonia violinist's
pizz-normal peaks over his own arco-normal sustained level at the same note and dynamic (one player, one room; his arco levels follow
the dynamics, pp to ff ~13 dB, so the files keep their gains): p +3.7, mf +12.3, f +7.3 dB, all +8.6 (quartiles 5.3-13.0, 29
pairs); the model -2.0 / -1.8 / -2.0 dB. Iowa agrees in direction: under the one arco calibration (`IOWA_PA_PER_UNIT`) the model's
pizz peaks sit 11-17 dB under Iowa's pizz (`notes_*.json`'s `level_db`). So `PIZZ_FORCE` (provisional, "a violin string ~0.5-3
mm") looks ~3x low: ~4.5 mm at mf. **An option for the user**, not changed (it moves every plucked note's level; the bowed radiation
fit doesn't play pizz).

## Portato as a louré (2026-12-01, sixteenth session; an option)

The user's call: `PORTATO_MIN_SPEED`. No recording has a louré; the Philharmonia violinist's slurred phrases (`arco-legato`) and
separately bowed held ones (`arco-tenuto`) bracket it. `scripts/violin_portato.py reference | model [--speeds]` ->
`reports/violin/portato/`: the level dip at each note change (the lowest 10 ms level within 60 ms of the change re the median over
the 60-160 ms after; a recording's changes from its pitch track):

| dip at a note change (median, quartiles) | dB |
|---|---|
| the violinist: legato / tenuto | -4.8 (-8.7, -2.1; 69) / -8.6 (-17.1, -2.9; 26) |
| the model: legato / tenuto | -4.3 / -10.2 |
| portato, the bow stopping (`PORTATO_MIN_SPEED` 0, today) | -19.9 |
| 0.3 / 0.6 / 0.75 / 0.85 | -12.5 / -9.0 / -7.3 / -6.4 |

The model's legato and tenuto land on the violinist's, so the measure holds; today's portato separates more than his separate bows
do (it is a slurred staccato); a louré at 0.75-0.85 sits inside his bracket. **Open before adopting:** every portato variant is
judged only 56-59 % Helmholtz (legato and tenuto 96 %), even at 0.85 where the bow barely slows: not looked into. Not adopted (the
user's call): A/B `reports/violin/portato/takes/portato_{0,0.75}.wav`.

## The user's calls on session 16's options (2026-12-01, seventeenth session)

Adopted (`varimu/violin/player.py`, each constant's comment its source):
- `CROSS_S` 0.04 -> **0.22**, `CROSS_LEAD_S` 0 -> **0.11** (the motion capture's crossing, centred on the onset: "The measured
  crossing time"), with `CROSS_FIT` (below: a crossing between short notes takes at most the shorter of the two);
- `CHORD_BETA_ON` "mean" -> **"low"** ("Chords' bow distance");
- `PIZZ_FORCE` **x 3** (0.35 / 1.0 / 1.8 / 2.8 N -> 1.05 / 3.0 / 5.4 / 8.4 N at velocity 0.2 / 0.5 / 0.7 / 0.9: "The takes'
  pizzicato"; ~2.9 mm on the A string at mf, inside a harpist's 0.5-7 mm, above the violin's provisional 0.5-3);
- `PORTATO_MIN_SPEED` 0 -> **0.8** (a louré: "Portato as a louré", and below why it read 56-59 % Helmholtz);
- `SPICC_LAG_DEG` 53 -> **-153** (the bow turning at the landing, Guettler's clean pattern (a): "Spiccato's landing"). Read
  since in Demoucron's Vienna Talk 2010 Fig. 1 (sautillé, G on the D string, mf, 90 bpm): the bow's speed is drawn solid where bow
  and string touch, and each solid segment starts at the speed's zero crossing: a real sautillé's bow turns on the string.

Kept (the user's): `FINGER_E` None (`FINGER_E_FIT` an option); pure tuning by ear for double stops and pure-fifth open strings
deferred.

**What they touch.** The radiation fit plays 35 held single notes from keys, started from rest (`violin_radiation_fit.py`'s
`_rounding_one`): none of these changes reaches them (no crossing, chord, pluck, portato or spiccato), so the bowed radiation and
S08's protocol (steady bowing, one string) are unchanged by construction; no refit. Tests: `test_a_portato_note_can_start_from_rest_as_an_attack`
assumed the stopped portato (it pins `PORTATO_MIN_SPEED` 0 now: the attack option needs a stopped bow); new
`test_a_portato_is_a_loure_by_default`, `test_a_string_mark_plays_the_open_string_where_the_hand_is`,
`test_a_crossing_fits_between_short_notes`.

## The louré's Helmholtz share, explained (2026-12-01, seventeenth session)

Session 16's every portato variant read 56-59 % Helmholtz, even at 0.85 where the bow barely slows. **It was the judge:** a
portato's dot is a staccato articulation, so `violin_meditation.play` judged each note up to `player.sounding_end` (40 % of the
note: a staccato's stop), over 48-120 ms from its start. That window lies inside the transient a slurred note change has anyway
(the same notes in legato settle in 40-100 ms and are judged from 120 ms on). A louré never stops: it is now judged as a legato
note (a dotted note slurred to the next while `PORTATO_MIN_SPEED` > 0). Re-run (`violin_portato.py model --speeds 0 0.8`, the new
crossing in all: `reports/violin/portato/s17_model.json`, takes in `takes/`, session 16's in `takes/before_s17/`):

| | Helmholtz | settled within 90 ms | dip at a note change (median; quartiles) |
|---|---|---|---|
| the violinist: legato / tenuto | | | -4.8 / -8.6 dB |
| portato, the bow stopping (0) | 44 % | 89 % | -20.9 (-23.7, -17.2) |
| **louré 0.8 (adopted)** | **89 %** | 89 % | **-6.7** (-10.8, -2.6) |
| legato / tenuto | 93 / 100 % | 85 / 93 % | -4.0 / -10.2 |

The louré sits in the middle of the violinist's bracket. Its three unsettled notes are G4 / F#4 on the D string right after a
slurred crossing from the A (settled in 0.15-0.22 s); legato's same notes take 0.13-0.17 s (0.10 with the 40 ms crossing): the
measured crossing's cost on this line, at 3.3 notes a second.

**A louré's trill runs to its end.** Winter's trilled portato pairs (bars 4-11) still stopped their trill at a staccato's 40 % of
the note while the louré's bow went on; the judge then had 0.136 s of trill minus `TRILL_END_S` 0.06, less than one trill note at
12.7 a second, so every note read "trill-unsettled" (an empty list; it did so with the bow stopping and session 16's crossing too,
so session 16's 91 % file isn't comparable). `player.sounding_end(a, b, articulations, strokes)` now returns the note's end for a
dotted note slurred on while `PORTATO_MIN_SPEED` > 0 (the player's trill, the judge's note and its trill alike; the last note of a
slur still stops). Winter's trills: 28 of 64 notes with 80 % of their trill notes at one slip a period, all settled within 90 ms
98 %; no reference has this passage's trills (open).

## The measured crossing on two seeds (2026-12-01, seventeenth session)

Session 16 measured `CROSS_S` 0.22 on the Méditation's seed 2 only (settled within 90 ms 89 -> 93 %). Seed 1 on today's code
(`reports/violin/repertoire/s17_cross/`): 0.04 Helmholtz 96 %, settled 91 %, within 10 ms 35 %; 0.22 93 / **81** / 35 % (its slower
notes the ones after a string change: B5 bar 4, A5 bar 5, C#5 bar 6, A4 bars 11 and 13, 0.10-0.24 s). Over the two seeds the
measured crossing is neutral (settled 90 -> 87 %, both inside players' 80-90 %): seed to seed the spread is larger than the change.
Kept (the user's call).

## The three-string bariolage (2026-12-01, seventeenth session)

docs/VIOLIN_HANDOFF.md item 1. Bars 17-28 of the Preludio (`violin_bach.py bariolage3`): three voices per beat, an upper line
(G#5 A5 G#5 F#5 E5 D#5), the repeated E5 and a falling bass (D#5 down to F#4), sixteenths at 8 a second. **The strings:** the
edition prints none; a violinist's account of practising it ("playing just the notes on the D and A strings, as double-stops,
just leaving out that open E", web: https://www.violinist.com/blog/laurie/20219/28905, of the three-string bariolage "that begins in
m. 17") puts the upper voice on the A string, the E5 on the open E and the bass on the D: the bow rocks A-E-A-D every beat, and bars
26-27 (the upper voice E5 too) are the unison bariolage, the stopped E5 on the A against the open E (`string_mark`).

**Two player faults it showed:**
- **The open string pulled the hand to first position.** `player.place` allowed an open string only at positions 1-2, so a `sul:E`
  E5 between G#5s in fifth position sent `choose` to first position and back for every open note: 14 shifts in 144 notes here, 19 in
  48 in session 16's two-string bariolage (bars 13-16: the take shifted on nearly every other note, a 90 ms slide each). With the
  score's string the open pitch is now that open string wherever the hand is: 3 shifts in each (the hand in 3rd-6th position here,
  the account's 4th; bars 13-16 in 1st-6th). Notes without a string mark are unchanged.
- **The measured crossing can't fit between sixteenths.** A 0.22 s centred ramp every 0.125 s across three strings never reached
  the outer ones: the open E and the D got **39 %** of the bow's force at their notes' middle (`bach_tilt` probe: the bow played A+E
  and A+D double stops); the opening's G-string notes 63 %. `player.CROSS_FIT` (on): a crossing takes at most the shorter of the two
  notes it joins, centred as `CROSS_LEAD_S` over `CROSS_S`; at 8 a second its 20-80 % is 51 ms, near the motion capture's lower
  quartile for crossings under 0.2 s apart (58 ms). Every note gets its whole force on its own string; notes over 0.22 s cross as
  before. Test `test_a_crossing_fits_between_short_notes`.

| (`reports/violin/bach/`, session 16's in `before_s17/`) | Helmholtz | settled within 90 ms | odd / even dip (median; > 10 dB) |
|---|---|---|---|
| bariolage3 détaché, unfitted crossing (first render) | 52 % | 55 % | |
| **bariolage3 détaché** | **77 %** | **88 %** | 1.8 dB; 6 % |
| bariolage3 spiccato | (multiple / raucous) | | 2.3 dB; 0 % |
| bariolage (13-16) spiccato: session 16 / now | | | 1.2 / 1.2 dB; 2 / 0 % |
| opening détaché: session 16 / now | 65 / 65 % | 78 / 78 % | 2.2 / 2.5 dB; 4 / 3 % |
| opening spiccato: session 16 / now | | | 3.5 / 3.0 dB; 16 / 17 % |

The détaché bariolage settles like a player's (80-90 %); its unsettled notes are the D-string bass. `scripts/violin_take_dips.py`
(new) gives any take's odd / even dips (it reproduces session 16's figures within 0.2 dB).

## Spiccato's landing, the bow's distance (2026-12-01, seventeenth session; a probe, off)

docs/VIOLIN_HANDOFF.md item 1's first lead: the violinist's landings pass through a two-slips-a-period phase (odd / even dip 12.4
dB, 64 % of notes over 10) that the model's don't; perhaps the landing's rising force passes under the minimum bow force, which S08
measured ~3x above the model's. No source gives spiccato's bow-bridge distance (Demoucron's Vienna Talk 2010 Fig. 1 names the panel
in its caption but prints force and speed only). `player.SPICC_BETA` (a factor on the map's beta for spiccato and ricochet notes; 1
= bit for bit) on the 12-note study, with the -153 turn:

| `violin_spiccato.py model` | dip median (25 %, 75 %; share > 10 dB) | attack | fall10 |
|---|---|---|---|
| the violinist | 12.4 (64 %) | 54 ms | 62 ms |
| beta x 1 (session 15's `s15_lag-153`, today's instrument) | 7.7 (2.0, 10.3; 27 %) | 44 | 112 |
| x 2, farther (0.24 / 0.15 at mf / f, capped 0.22) | 7.0 (2.6, 11.4; 31 %) | 40 | 112 |
| x 0.5, nearer: the minimum force x 4 | 4.65 (1.2, 10.4; 29 %) | 48 | 85 |

A minimum force four times higher doesn't make the landing double-slip: the model's landing isn't limited by its low c_lower. With
the speed, turn, force, the hair's mass and the hairs one by one (sessions 14-15), the bow's place is ruled out too. Left: the
previous note's corner still running when the reversed stroke grips (Guettler's phases 3-4), or the friction itself. In the take
phrase the -153 turn moved the dip 5.2 -> 6.4 dB at 4 a second (notes over 10 dB 30 -> 11 %), 2.8 -> 3.1 dB at 8 a second.

## Takes (2026-12-01, seventeenth session)

All at the fixed playback level, every previous take in a `before_s17/` beside it: `reports/violin/repertoire/meditation{,_take2}.wav`
(seed 1: Helmholtz 96 -> 93 %, settled 95 -> 81 %; seed 2: 93 -> 98 %, 88 -> 93 %); `reports/violin/bach/{opening_spicc,
opening_detache,bariolage_spicc,bariolage3_spicc,bariolage3_detache}.wav`; `reports/violin/articulations/takes/winter_{portato,trills,
tremolo}.wav` (the portato 23 -> 73 % Helmholtz, settled 27 -> 79 %); `reports/violin/doublestops/takes/{cadence,winter_tremolo_double}.wav`
(unchanged in class; the cadence's settled 29 -> 14 %, its voices by arrival); `reports/violin/spiccato/takes/*.wav`;
`reports/violin/portato/takes/{portato_0.8,legato,tenuto}.wav`; `reports/violin/pizz/listen/arco_pizz.wav` (x 3 pluck).

## The louré's ticks (2026-12-01, eighteenth session)

The user heard "rhythmic ticks that sound not natural" in the portato takes. **Measured first** (`scripts/violin_ticks.py`, new: bursts of the
3 kHz high-passed sound in 2 ms frames over their local ±50 ms median): `portato_0.8` had bursts of +17-28 dB at 1.6, 2.8, 4.0, 7.6 s (each slur's
first note, every 1.2 s: four notes a slur), each 1 ms after the onset with the bow at rest, and one at the last note's end;
legato's same line had none, tenuto one at +7 dB. Winter's portato (1.77 s, +18.5 dB) and trilled louré pairs (five over 12 dB)
had them too; the Méditation and the Bach takes none over 12 dB but one (36.55 s, the bow moving, unchanged since session 17).

**Ruled out:** the finger lifting (a 3x slower lift, `FINGER_OPEN_S` 30 ms, left every tick as it was: they come before the finger
moves) and the legato bow change's force dip (an attack from rest, `REST_TURN_ATTACK`, left them too). **The cause, read in the
controls** (`player.perform` sample by sample at the ticks): **the bow's place jumped** in one sample at each note change, 29.3
-> 39.2 mm at 7.6 s, 31.7 -> 35.5 at 2.8 (6.4 s, no tick: 1.8 mm). The player sets the bow at beta times the speaking length, and
the speaking length steps at the onset; with the bow stuck on the string (a louré's last dot stops it, as a staccato) the string
was let go at once: a pluck. In legato the same jump is masked by the moving bow. And at a note before a rest (the take's end) the
score's dynamic, 0 between notes, dropped the ratios to pp's within 1 ms while the bow was still stopping on the string: its force
x 0.15 and its place x 1.8 at once.

**Fixed (both on by default, the instrument's behaviour, not an option):**
- `player.BOW_X_GLIDE_S` 0.05 (`_bow_length`): a step in the speaking length while the bow is on the string glides over 50 ms
  (provisional: the player's own beta change, `beta.ramp`'s 0.05 s); with the bow off the string (a landing, a note from rest) the
  place is taken at once. 0 = sessions 1-17.
- `player.DYN_HOLD` (`_dynamic_ratios`): the last note's dynamic holds through a rest while the bow is still on the string.

Every slur tick is gone (`reports/violin/portato/s18_ticks/`: `base` the old code, `fixed`; what is left are four 6-8 dB bursts
after the last note's lift at -71 to -83 dB, 30-40 dB under the ticks). Also tried and kept as study options, off: the slur's last
dotted note slowing like the others (`LOURE_LAST_SLOWS`: removes the ticks too, by masking them), the attack from rest
(`REST_TURN_ATTACK`). **What they touch:** the radiation fit's 35 held notes from rest get bit-for-bit the same controls (no
note change with the bow on the string, no `dynamic=`), S08's protocol builds its own controls: no refit. Takes do change. The
Méditation, two seeds (`reports/violin/repertoire/s18_fix/`): seed 1 Helmholtz 93 -> 95 %, settled within 90 ms 81 -> 77 %; seed
2 98 -> 98 %, 93 -> 89 %; over both 87 -> 83 % settled (players 80-90 %): a few notes settle slower now that the bow reaches a new
stop's place in 50 ms instead of jumping (bar 8's G5 0.04 -> 0.10 s, bar 11's F#5 0.05 -> 0.12), others faster. Tests
`test_the_bow_glides_to_a_new_stops_place`, `test_a_dynamic_holds_through_the_bows_stop_before_a_rest` (both fail on the old code).

## Spiccato's landing, the old corner and the friction (2026-12-01, eighteenth session; probes, off)

docs/VIOLIN_HANDOFF.md item 1's last leads. **When the dip falls** (the odd / even profile per 10 ms from each onset, re the note's
late level, `violin_detache.odd_even_profile`'s frames): the violinist's spiccato is odd-poor from the first frame, -6 dB median
(-9 to -12 on the notes over 10 dB) held ~90 ms, back by ~150 ms; the model's (`SPICC_LAG_DEG` -153) has the same shape at -1 to
-4 dB. A sustained two-corner phase, not a single slip at the landing.

**The old corner, open loop** (`player.SPICC_LAND_SCALE`: at each spiccato note's landing the string's motion, displacement and
velocity with its torsion, scaled, `Controls.state_scale`; `violin_spiccato.py model`, 12 notes):

| landing scale | dip median (> 10 dB) | median profile, first 60 ms |
|---|---|---|
| the violinist | 12.3 (63 %) | -6 -6 -8 -7 -6 -6 |
| 0 (lands on a string at rest) | 6.1 (29 %) | -3 -2 -3 -3 -2 -2 |
| 1 (today, `s18_land1` = session 17's figures) | 7.7 (27 %) | -1 -2 -3 -4 -4 -3 |
| 2 | 7.2 (39 %) | -4 -4 -5 -5 -5 -5 |
| 4 | 7.2 (25 %) | -0 -1 -2 -2 -3 -3 |
| -1 (the old corner reversed) | 7.6 (25 %) | -2 -3 -4 -5 -4 -4 |

From silence to four times the corner, either direction, the dip moves +-1.5 dB: **the old corner is ruled out.**

**The friction** (`violin_articulations._apply` takes a name now: `--set violin.BOW=ribbon`): the point bow on the friction curve
1.4 dB (15 %), the ribbon on it 3.0 (25 %), the ribbon with thermal friction (today) 7.7 (27 %): only the thermal contact moves
toward the violinist. In the engine a lifted bow's contact stops cooling (its kernel's lags freeze), so each landing starts on the
last note's warm rosin; off the string the rosin's heat still goes into the hair. `BowModel.flight_cool` / `violin.FLIGHT_COOL`
(0 frozen, today; 1 the kernel's decay goes on in flight; inf each landing on cold rosin): 7.2 (31 %), 8.0 (32 %): the landing's
heat is ruled out too. With sessions 13-17's (the landing's speed, turn, force and rise, the hair's mass, the hairs one by one, the
stick's and the hair's modes, the bow's distance), no mechanism tried reaches the violinist's two-slip phase. Left: the thermal law's
own form at a landing (W03's law was fitted to steady sliding), or what the recordings hold that the model doesn't (a player's
landing is not one motion: no motion capture of a spiccato landing at this resolution is at hand). Diminishing returns: parked.

## The bariolage's D-string bass: each string pressed by its impedance (2026-12-01, eighteenth session; adopted, the user's call)

docs/VIOLIN_HANDOFF.md item 1's second part. Session 17's détaché bariolage (bars 17-28) had its unsettled notes in the D-string
bass: **5-6 of 33 Helmholtz** (multiple slipping, most never settled) against 67-68 of 72 on the A and 37-39 of 39 on the open E,
with the session's fixes as without them. **Measured** (the controls at 60 % of each note): the D's notes got the A's force (0.92 vs
0.93 N), speed (0.30 m/s) and beta (0.076 vs 0.075), the whole force on their own string. The D's wave impedance is 1.49 x the A's
(`violin.force_scale`), and Schelleng's limits scale with it: at the A's force the D is under its minimum.

**Open loop first** (the D's force alone, `player.STRING_FORCE` (1, d, 1, 1), `reports/violin/bach/s18_dforce/`):

| the D's force | D notes Helmholtz | D settled within 90 ms | whole take Helmholtz / settled |
|---|---|---|---|
| x 0.75 | 0 / 33 | 4 | 72 / 79 % |
| x 1 (until now) | 5 / 33 | 12 | 77 / 84 % |
| x 1.25 | 13 / 33 | 23 | 83 / 92 % |
| x 1.5 (Z0 of the D over the A's) | 21 / 33 | 28 | 89 / 97 % |
| x 2 | 23 / 33 | 29 | 90 / 97 % |

**The player's force per string.** `violin.force_scale` (each string's sqrt(T rho_l) over the D's) was session 5's option, then
normalized to the D: the A and E pressed lighter, and the Méditation lost Helmholtz motion (82 -> 65-68 %). Normalized to the A
instead (G x 1.73, D x 1.49, A x 1, E x 0.85), on today's instrument, the Méditation with the session's fixes, two seeds
(`reports/violin/repertoire/s18_force/`):

| | Helmholtz seed 1 / 2 | settled within 90 ms seed 1 / 2 | D-string notes Helmholtz |
|---|---|---|---|
| one force on every string | 95 / 98 % | 77 / 89 % | 2/5, 4/5 |
| sqrt(Z0) re the A (G 1.31, D 1.22, E 0.92) | 98 / 98 % | 86 / 88 % | 4/5, 4/5 |
| **Z0 re the A (adopted)** | **100 / 100 %** | **84 / 89 %** | 5/5, 5/5 |

The level is unchanged (61.7-61.8 dB rms). Adopted (the user's call): `player.STRING_FORCE` "z0" (the force on each string times
its impedance over the A's whenever a caller passes no `force_scale`; None = sessions 1-17). A player leaning on a heavy string is
model knowledge; the scaling is Schelleng's (provisional as a player's rule: no measured per-string bow force at hand).

**The radiation refit** (the change moves the player's map at f: the fit's 35 scale notes are on every string). On today's code
without the change (`reports/violin/radiation/s18_noforce/`) the fit reproduces the law to every digit (stat 6.5707, slope 0.7439:
the session's other changes don't reach it); with it (`s18_z0/`, written to `config/violin/radiation/stoppani.json`)
stat 6.571 -> 6.633, slope 0.744 -> 0.748, knee 300 Hz as before; the CNSM fit 2.94 -> 2.90 dB
rms on the played unit, the held-out Iowa 4.97 -> 4.93 dB. S08's protocol builds its own controls (no player): unchanged by
construction.

## Takes (2026-12-01, eighteenth session)

All at the fixed playback level with the session's instrument (the bow's place gliding, the dynamic held, each string pressed
by its impedance, the refitted radiation); every previous take in a `before_s18/` beside it. Bursts over 12 dB by
`scripts/violin_ticks.py` (spiccato takes burst at every landing by nature):

| take | Helmholtz s17 -> s18 | settled within 90 ms | bursts > 12 dB |
|---|---|---|---|
| `repertoire/meditation` (seed 1) | 93 -> 100 % | 81 -> 89 % | 1 -> 1 |
| `repertoire/meditation_take2` (seed 2) | 98 -> 100 % | 93 -> 89 % | 0 -> 1 |
| `bach/opening_detache` | 65 -> 79 % | 78 -> 96 % | 0 -> 0 |
| `bach/bariolage3_detache` | 77 -> 85 % | 88 -> 97 % | 0 -> 0 |
| `articulations/takes/winter_portato` | 73 -> 85 % | 79 -> 92 % | 1 -> 0 |
| `articulations/takes/winter_trills` | 44 -> 44 % | 98 -> 98 % | 6 -> 2 (the last note's lift) |
| `articulations/takes/winter_tremolo` | 96 -> 100 % | | 3 -> 1 |
| `portato/takes/portato_0.8` (the louré) | 89 -> 93 % | 89 -> 89 % | 8 -> 0 |
| `portato/takes/legato` / `tenuto` | 93 / 100 -> 100 / 100 % | 85 / 93 -> 96 / 100 % | |

The louré's dip at a note change -6.7 -> -6.3 dB (the violinist's legato / tenuto -4.8 / -8.6). `bach/{opening,bariolage,
bariolage3}_spicc` re-rendered too (unchanged in class). Not re-rendered (still session 17's instrument): the double stops'
(`doublestops/takes/`), the spiccato study takes (`spiccato/takes/`), the pizz set.

## Elman's timing (2026-12-02, nineteenth session)

docs/VIOLIN_HANDOFF.md item 1's first part (the user's pick). **The recording:** Mischa Elman with Josef Bonime, Victor 6100
(matrix C-13186, take 3, Camden NJ, 1919-11-10; web: https://adp.library.ucsb.edu/index.php/objects/refer/39469), FAU's Research
Station transfer (web: https://rsa.fau.edu/album/4281, "pre-1923 Victor recordings are in the public domain"; fetched from its
player's JSON endpoint), 128 kbps mono, 4:22, in the untracked `real instrument samples/Elman 1919 Meditation/`. The violin enters
at 7.7 s; bars 3-15 run to ~50 s. Elman plays the score's notes (Marsick's), with liberties in rhythm.

**The transfer's speed:** the whole side sits +51.4 c above A440, a 78 dubbed ~3 % fast (a ~76 rpm recording played at 78). Its
times are multiplied by 1.0301 (`speed_correction`); that Elman tuned to A440 is provisional (model knowledge: US concert pitch by
1919; neither the recording's nor the transfer's speed is documented).

**The aligner** (`varimu/violin/align.py`, `scripts/violin_elman.py align [--plot]` -> `config/violin/timing/elman_1919.json`,
`reports/violin/elman/align.png`): a score-informed left-to-right Viterbi over the 57 notes, between an entry and an exit state,
each note at least 35 ms. What failed first, each measured on the plot:
- the tuning as a circular mean is known only modulo a semitone: at +51 c it read -49 c and every note was searched a semitone
  low. The semitone is now the one where the score's pitches hold the most salience;
- a note's salience over the frame's best of every pitch: an acoustic recording's band (~4 kHz, provisional) leaves a high note
  little but its fundamental, so the climb to the climax went to sub-octaves; over its neighbours (+-2 semitones) the octaves
  were confused (A4 / A5 in bar 13: A4's second harmonic is A5); with the octave above added a sounding D5 held up the D6 over
  it, with the octave below the piano's chord killed bars 12-15;
- **adopted:** each note's harmonic comb (teeth 30 c wide at k f0 to 4 kHz, weights 1 / sqrt(k), its best over +-45 c of
  vibrato) against the frame's log magnitude above its median, by cosine similarity: a note an octave below what sounds puts teeth
  where nothing is, one an octave above leaves the odd harmonics unexplained. Every boundary agrees with a hand reading of the
  pitch track (bar 13's D5 / A4 / D5 / F#5 / A5 within a frame); a repeated pitch (bar 8's B5 B5) is split at the score's
  proportion, snapped to the deepest level dip within 50 ms (approximate: the vibrato's level swings hide the bow change).
On a synthetic line with octaves, vibrato and a held chord under it (`tests/test_violin_expression.py`) the onsets come ~12 ms late
alike (the window's half-crossing: a shift the intervals don't hear) and scatter within 35 ms about it; the tuning within 8 c.

**His timing** (`violin_elman.py tempo` -> `reports/violin/elman/tempo.png`): bars 3-15 in 44.6 s against the score tempo and arch's
56.6 s (54 bpm). Bar by bar (bpm): 61, 94 (bar 4: the D6 a 0.1 s touch before bar 5's D5, which he holds longer: **wrong, the
aligner's**, the D6 is a full beat, 0.74 s: "Bar 4's D6" below), 53, 74, 67,
63, 59, 51 (the rall.), 60, 74, 85, 91 (the climb to the climax hurried), the F#6 1.4 s. The arch moved each phrase by +-15 %; Elman
moves bars by -10 to +70 %.

**Built:** `score.Piece.timing` ({(bar, index): (onset_s, end_s)}: a timed note starts at the recording's onset, shifted to
`lead_s`, and lasts its recorded length; tempo, rall. and rubato don't apply to it), `violin_meditation.py --timing elman_1919`
(`piece(timing=)`, `load_timing`). Test `test_a_recordings_timing_places_each_note`.

**The takes on his timing** (two seeds; the score-tempo takes 100 / 100 % Helmholtz, 89 / 89 % settled):

| | Helmholtz seed 1 / 2 | settled within 90 ms | bursts > 12 dB |
|---|---|---|---|
| Elman's timing | 93 / 98 % | 89 / 89 % | 1 / 1 (30.82 s) |
| Elman's timing and vibrato | 95 / 95 % | 91 / 91 % | 0 / 1 (30.82 s) |

The burst at 30.82 s is the defect backlog's "36.55 s" (handoff item 3) moved by the timing: both are **bar 11's first F#5**
(the score-tempo take's bar 11 starts at 36.53 s), +12-13 dB, 6-8 ms after the onset, the bow moving: found, not explained.
**Bar 5's A5** (E string, after the quintuplet, before the crossing to the D string's A4) read raucous in all four takes: on Elman's
timing it lasts 0.335 s (0.54 s at the score tempo); its force, speed and place are the score-tempo take's. **It was the judge:**
re-rendered (seed 2) and read per 20 ms, the E string slips once a period from 10.36 s to 10.60 s; at 10.62 s the bow leaves it for
the crossing, 35 ms before the note's end, and the judge's window counted that silence. `violin_meditation.play` now judges a note
up to where its own string's force falls under half its median in the window's second half (on the probe's signals the A5 reads
Helmholtz); the takes above were judged before the fix (their sound is the same; the A5 adds one note of 57).
Also seen: the player's fourth finger shifts by a semitone back and forth through bar 5's quintuplet (F#5 / G5 / F#5 at 0.12 s on
Elman's timing): a fingering no violinist would use, the score's fingerings' business.

## Elman's vibrato (2026-12-02, nineteenth session; an option)

Handoff item 1's per-note vibrato, measured on the same recording (`align.pitch_track`: each note's strongest in-band harmonic in
46 ms windows, parabolic peaks; `align.vibrato`: rate from the maxima, extent half the median swing, a 160 ms trend out; on
synthetic vibrato rates exact, extents within 10 %; `violin_elman.py vibrato` -> `reports/violin/elman/vibrato.json` and
`config/violin/vibrato/elman_1919.json`): 24 notes of 0.35 s and more, **6.67 Hz (quartiles 6.31-7.04), +-34 c (29-38)**, against
the player's 6.05 Hz, +-15.7 c (the CNSM player's scales). He vibrates from the note's start (the player grows in over 0.3 s); bar
5's A4 has +-5.5 c (an open string); his high notes sit sharp (centre +12 to +27 c from C#6 up). Wider than a typical violinist of
his time (Seashore's ~+-25 c at ~6.5 Hz, model knowledge, not checked against the source): Elman's.

**Built:** `player.perform(vibrato_notes=[(onset_s, rate_hz, cents, rise_s)])` (a rate and half swing from each note's start, the
depth from `VIBRATO_NOTE_START` 0.5 to full over the rise, at least `VIBRATO_NOTE_MIN_RISE_S` 0.05 s; provisional), `score.Piece.vibrato`
/ `Schedule.vibrato`, `violin_meditation.py --vibrato elman_1919` (the unmeasured notes take his medians). Off by default: every
other take, the radiation fit's notes and S08 unchanged bit for bit. Test `test_a_notes_own_vibrato_reaches_the_finger`.
**Checked against him** (the same measure on the takes' sound): the vibrato takes 6.76 / 6.57 Hz, +-35.0 / 34.8 c; the timing-only
takes 6.09 / 6.00 Hz, +-15.4 / 15.7 c (the player's own).

## Elman's slides (2026-12-02, nineteenth session; measured, not built)

`align.glide_track` (the band-limited harmonic sum's best on a 10 c grid between two notes, per 3 ms; the fundamental alone jumps
from note to note: a slide's fundamental is weak beside the notes either side) and `glide_time` (25-75 % of the interval; within 3 ms
of the truth from 30 ms up on synthetic slides, faster ones read short), `violin_elman.py slides [--take WAV]` ->
`reports/violin/elman/slides.json`. Of bars 3-15's 24 changes of a third or more, **five are slides of 69-90 ms (25-75 %; ~0.2-0.27
s whole)**: bar 3 D5 -> A4, bar 7 E5 -> G5, bar 11 D5 -> A4, bar 13 D6 -> F#5, bar 14 A5 -> C6; the rest are clean (one frame);
the octave drops can't be read. **The model slides at none of them** (every change one frame, on both timings): the player shifts
only where its fingering needs one, from the onset, with the pressure eased (`SHIFT_PRESS`, `SHIFT_S` 0.09 s: ~30 ms by this
measure), and at Elman's five it crosses strings (bars 11, 13), drops to the open A (bar 3) or stays in position (bars 7, 14).
His aligned onsets are a slide's arrival; the player's shift starts at its onset. An expressive slide needs the score's fingering
(both notes on one string) and a shift that ends at the onset, audible: with the score's fingerings, item 1's last part.

## Takes (2026-12-02, nineteenth session)

At the fixed playback level, the session-18 instrument; new names, so the score-tempo takes stay beside them:
- `reports/violin/repertoire/meditation_take2.wav`: the score tempo and arch (session 18, the reference);
- `meditation_elman{,_take2}.wav`: Elman's timing;
- `meditation_elman_vib{,_take2}.wav`: Elman's timing and his vibrato;
- `reports/violin/elman/elman_1919_bars3-15_a440.wav`: Elman himself, bars 3-15, the transfer's speed undone (x 1.03: at A440,
  his times as the takes'); `_transfer.wav` as dubbed. A room, a piano and a 1919 horn: compare timing and vibrato, not tone.
Plots: `reports/violin/elman/align.png` (the alignment over the pitch salience), `tempo.png` (his local tempo against the arch).

## Bar 4's D6 (2026-12-02, nineteenth session, second round; the aligner fixed)

The user, on session 19's Elman takes: "the 8th note is missing or very short". The 8th note of bars 3-15 is bar 4's D6, a
beat, which the alignment gave 84 ms (salience margin -0.045: not even the best pitch within it), with bar 5's D5 2.09 s for 1.5
beats. **The recording says a full beat:** read frame by frame in bands (the transfer's time), C#6 ends at ~13.85 s; from there to
14.65 s D6's fundamental leads (~25 dB) and D5's 3rd harmonic stays at the floor (-5 dB); at 14.70 s D5's 3rd harmonic jumps
+25 dB, the violin's D5 arriving. Under the D6 the piano holds a D5 whose distant fundamental is all the horn kept (~20 dB): D5's
comb took the piano's fundamental at its first tooth and D6's partials at its 2nd, 4th and 6th, and outscored D6's.

**The octave test** (`align.similarity`; `ODD_GAP` 2 log-magnitude units, ~17 dB; `ODD_W` 0.05; `ODD_MAX_HZ` 2.5 kHz; provisional,
model knowledge): a bowed note's 3rd harmonic is within ~10-15 dB of its 2nd, so a candidate whose 3rd sits more than `ODD_GAP`
under its 2nd loses `ODD_W` of similarity per unit past it; only where the 3rd harmonic is well inside the band (nearer its edge
the horn's roll-off sets it). Re-aligned: D6 0.74 s (bar 4 82 bpm), D5 from 14.97 s, 1.44 s; elsewhere only bars 5, 11 and 13
moved, by 12-18 ms; the total is still 44.6 s. A synthetic line (the D6 over a bare D5 fundamental at four levels) doesn't
reproduce the error (its D6 won with the test off too), so the test is the recording's (`test_elmans_bar_4_d6_keeps_its_beat_over_
the_pianos_d5`, skipped without it): with the test the D6 spans its beat, without it under 0.3 s. `violin_elman.py vibrato` and
`tempo` re-run on the new timing (medians 6.63 Hz, +-33.9 c). The statement in "Elman's timing" (the D6 a touch) was the
aligner's.

## Elman's vibrato, as a hand (2026-12-02, nineteenth session, second round)

The user, on the vibrato takes: "a bit weird ... too intense and constant over time, and sounds purely sinusoidal and not like a
human rocking their hand back and forth"; "probably not during note transitions, but after the note has been established"; the
intensity "probably a period choice ... perhaps a vibrato intensity option". **Measured cycle by cycle** (`violin_elman.py cycles
[--take WAV ...]` -> `reports/violin/elman/cycles.json`: `align.pitch_track` on each note of 0.6 s or more, `align.vibrato`'s
detrended curve, each half cycle's swing against the time since the note's onset and before its end; on notes of 1 s or more the
full cycles' period sd and the lag-1 correlations):

| half swing (c) | first 0.1 s | 0.1-0.2 | 0.2-0.3 | 0.3-1.2 | last 0.2-0.1 s | last 0.1 s | swing CV | period sd | swing lag-1 |
|---|---|---|---|---|---|---|---|---|---|
| Elman (24 notes, 386 half cycles) | 21.7 | 28.6 | 31.4 | 34.1 | 26.9 | 22.3 | 0.21 | 0.094 | 0.33 |
| session 19's take, seed 1 | 38.6 | 36.2 | 34.4 | 35.0 | 35.3 | 34.3 | 0.10 | 0.045 | -0.02 |
| session 19's take, seed 2 | 46.3 | 36.9 | 34.2 | 34.4 | 33.8 | 31.8 | 0.11 | 0.043 | 0.34 |

The first and last bins don't compare between him and a take: the takes' onsets are where their shifts start (the bin reads
the note change: 31 c even on the timing-only take, whose vibrato is +-15.7 c), Elman's where his slides arrive, and his last bins
hold his slides. Session 19's vibrato did run (at half depth from the onset) through every shift, by its code; this measure can't
show it. From 0.1 s in to 0.2 s before the end the bins compare: there his swing grows to full by ~0.3 s; session 19's was full
at once. And it was regular: a constant sine reads swing CV 0.10 and period sd 0.045 by this measure
(its floor: the recording's noise isn't in the takes, so the floor is the measure's own); Elman's 0.21 / 0.094 are, the floor
taken out in quadrature, ~18 % of swing and ~8 % of period cycle to cycle, the periods independent (lag-1 0.00), the swings partly
slow (0.33). His rising and falling halves are equal (0.985): not an asymmetric waveform. The rate hardly moves in a note (6.4-7.0
Hz across its time bins). He does start at once: ~2/3 of his swing in the first half cycle after the arrival; "after the note has
been established" is the hand's arrival, not 0.3 s later.

**Built** (`player.perform(vibrato_notes=)` only; the default vibrato, every other take, the radiation fit's notes and S08
unchanged bit for bit; the per-note entries carry the note's end, `score.Schedule.vibrato`'s fifth field):
- nothing while the hand shifts: the depth is 0 from the onset until the hand lands as `left_hand` lands it (`SHIFT_S`, x 0.85
  guided, x 0.3 `ideal`; at the onset for a finger without a shift);
- from the arrival `1 - (1 - VIBRATO_ARRIVE) exp(-t / VIBRATO_GROW_S)` (0.55, 0.12 s: 0.70, 0.87, 0.94 of full at 0.05 / 0.15 /
  0.25 s, against his 0.64, 0.84, 0.92);
- narrowed linearly to `VIBRATO_END` 0.65 over the note's last `VIBRATO_END_S` 0.2 s (notes longer than 0.4 s from the arrival);
- each cycle's period `1 + VIBRATO_PERIOD_SD` 0.08 x N(0, 1) (independent, clipped 0.7-1.3) and swing an AR(1) per cycle,
  `VIBRATO_SWING_SD` 0.17, `VIBRATO_SWING_RHO` 0.33 (clipped 0.4-1.6), interpolated through the cycle (`_vibrato(hand=True)`, in
  place of the 4 % drift); the per-cycle sd's are provisional (Elman's less the floor);
- the intensity: `violin_meditation.py --vibrato-depth F` scales every note's swing (1 = Elman's, recorded in the take's JSON).
Tests: `test_a_notes_own_vibrato_reaches_the_finger` (read by `align.vibrato`'s median now), `test_a_hands_vibrato_waits_for_the_
shift_grows_in_and_narrows_at_the_end` (F#5 -> D6 on the E string, a guided shift to the fourth position: the finger moves as
without vibrato until the hand lands; the first 0.1 s and the last 0.1 s under 0.85 of the middle; cycles vary).

**The intensity, a period's or Elman's?** His +-34 c is twice our modern reference (the CNSM player's +-15.7 c, 6.05 Hz); one
1919 violinist can't separate the era from the man (a second recording of the period would). The depth option spans both: 0.46
is the CNSM player's swing at Elman's rate and shape, 0.6 ~+-20 c.

**Checked against him** (the same measure on the takes' sound; the first bin reads each take's note changes, see above):

| | Helmholtz / settled | 0.1-0.2 s | 0.2-0.3 | 0.3-1.2 | swing CV | period sd | swing lag-1 |
|---|---|---|---|---|---|---|---|
| Elman | | 28.6 | 31.4 | 34.1 | 0.21 | 0.094 | 0.33 |
| depth 1, seed 1 / 2 | 98 / 98 %, 93 / 95 % | 29.8 / 31.0 | 31.7 / 34.4 | 35 / 33 | 0.18 / 0.16 | 0.083 / 0.082 | 0.16 / 0.24 |
| depth 0.6, seed 1 / 2 | 98 / 95 %, 95 / 93 % | 19.0 / 20.6 | 20.6 / 21.0 | 22 / 22.5 | 0.22 / 0.22 | 0.088 / 0.088 | 0.03 / 0.38 |
| session 19 (constant), seed 1 / 2 | 95 / 95 %, 91 / 91 % | 36.2 / 36.9 | 34.4 / 34.2 | 35 / 34 | 0.10 / 0.11 | 0.045 / 0.043 | -0.02 / 0.34 |

The irregularity reaches his (the takes' swing CV a little under his, whose recording adds its noise; at depth 0.6 the smaller
swing reads noisier, as the CNSM vibrato's +-15.7 c reads 0.22); the growth from the arrival is his within 2-3 c. The narrowing
can't be checked on his recording (his ends hold his slides); on the finger it is 0.65 of full at the note's end.

## Takes (2026-12-02, nineteenth session, second round)

At the fixed playback level; session 19's Elman takes moved to `reports/violin/repertoire/s19/` for A/B:
- `meditation_elman{,_take2}.wav`: Elman's timing, bar 4's D6 a beat again (seed 1: 96 % Helmholtz, 91 % settled; seed 2
  98 % / 93 %);
- `meditation_elman_vib{,_take2}.wav`: his timing and the hand's vibrato at his depth (+-34 c);
- `meditation_elman_vib60{,_take2}.wav`: the same at depth 0.6 (~+-20 c);
- against `s19/meditation_elman_vib{,_take2}.wav` (session 19's constant vibrato, during the shifts too) and Elman himself,
  `reports/violin/elman/elman_1919_bars3-15_a440.wav`.

`violin_ticks.py` (the 3 kHz band's 2 ms bursts over +6 dB): at full depth 32 / 16 (seed 1 / 2), mid-note, +6-7 dB, as session
19's constant vibrato at the same depth (31 / 15): the +-34 c swing sweeping the harmonics through the body's high resonances, a
flicker at the vibrato's rate, not the hand's shape; at depth 0.6 3 / 1, timing alone 3. Bar 11's first F#5 (30.82 s, +11-14 dB,
the backlog's) is in every take.


## The user's calls on session 19's options (2026-12-02, twentieth session)

Elman's timing stays an option (`--timing elman_1919`) until VN5b's timing rules; the score-tempo takes' vibrato (the CNSM
player's constant sine) is replaced by VN5a's rules, below. The default vibrato of every repertoire take
(`violin_meditation.play`, so the Bach, Vivaldi and articulation takes too) is now the rules'; the radiation fit's notes and
S08 keep `player.perform`'s own default (they play no score), unchanged.

## Bars 15-21 (2026-12-02, twentieth session)

The Méditation's score went to bar 15's F#6 only. Bars 15-21 transcribed from the scan's page 3 (fetched into the ignored
`cache/violin/sources/meditation/`): filled noteheads located by blob (an opening that removes stems, beams and lines) and
mapped to the staff lines measured in their own column (the scan is skewed ~25 px across a system); hollow heads,
accidentals and one beam-confused group read by eye, by staff-step size. **Checked against Elman** (the unconstrained
note tracker on his recording, and his alignment): his notes are the reading's throughout, except bar 17's first, read as
C5 (a natural before it): Elman plays D5, and the sign is a cautionary natural for bar 15's D#s. Bars 15-21: F#6 (tied, 2.5
beats) D#6, a B major triplet down | A5 G5, E5 B4 G4 (triplets), F#5 E5, B4 G4 E4 | D5 A4, F#4 D4 A3, B3, C#4 D4 | E4 (half)
F#4 G4 (tenuto) | E4 F#4 B3 E4 (tenuto) | D4 C#4 (p, rall.) | D4 (a tempo); dynamics f to bar 16, p at 17 swelling to bar 18's
f (expressif), p at 20 (`DYNAMICS`, `PHRASES` (16, 17), (18, 21), `RALL` 20). The default excerpt (`--bars 3 15`) now ends
with bar 15's whole bar.

**Elman aligned over bars 3-21** (`violin_elman.py`'s `BARS`, `SEARCH_S` (6, 75)): bars 3-14 moved only by the tuning's
0.15 c (51.36 -> 51.21 c: the speed correction, 2-4.6 ms by bar 14); bar 15's F#6 now ends at the D#6 (1.56 s). The
descent and the close are slow: bar 17's A3 0.61 s, bars 18-21 E4 1.74 s ... C#4 2.81 s, D4 3.06 s.

## Vibrato rules (VN5a, 2026-12-02, twentieth session)

The user's goal: where a violinist vibrates and how much, as rules a new piece can be played by. `varimu/violin/
vibrato_rules.py` (measures, forward model, rules), `scripts/violin_vibrato_rules.py measure | survey | fit | check`
-> `reports/violin/vibrato_rules/`, `config/violin/vibrato_rules.json`; tests `tests/test_violin_vibrato_rules.py` (6).

**Two players.** Elman (bars 3-21 aligned, 1919) and the CNSM dataset's motion-capture repertoire: one player, the
"Test Violinist", a professional soloist (the paper, arXiv 2605.18305 §2.2 / 2.4.3, read by an agent from its HTML: "11
professional and semi-professional violinists ... one, a professional soloist and violin professor ... Kinematic data of the
Test Violinist"), phase 1 only (phase 2 has markers, no audio), five excerpts (folders Mozart, Glazounov, Sibelius, Bach,
Tchaikovsky; the paper names no works or bars) x three violins x ~3 takes: ~26 minutes, plus open strings, long notes and
scales. Its second channel is silent; the cameras' 120 Hz harmonic series sits ~48 dB under a mf note (removed by spectral
subtraction, `denoise`, which changed no reading).

**The measure** (`note_swing` on `pitch_curve`, the same for both players and the model):
- a note's half swing: a + b t + a sine at the best rate of a 4.5-8.5 Hz grid, least squares in 0.3 s windows along its
  middle (60 ms after the onset to 30 ms before the end), the windows' median. One sine over a whole note left a residual
  growing with the swing (median swing 2 c at residual < 5 c, 19 c at 30-60 c): the hand's rate and swing drift. On
  synthetic curves unbiased from a 0.2 s span (a 30 c hand read 30 within 1.5 c), so notes from ~0.24 s are read
  (`MIN_SPAN_S` 0.15);
- the pitch curve: the harmonic sum on a 2 c grid in 46 ms windows, zero-padded x 4 (linear interpolation between bins
  scalloped G3: a 3 c floor, 26 for 30). Chosen over two others on all three sources: the strongest harmonic alone
  (`align.pitch_track`, session 19's) and YIN (time domain, the segment upsampled x 4). On synthetic tones and the model's
  takes all three read the finger (a depth-0.6 take: 18.9 c by two of them, the finger's ~20); on Elman they agree within 6 %
  (24.0 / 25.1 / 28.4 c); on the soloist they disagree (6.6 / 7.1 / 12.0 c, note by note r 0.3-0.4): his narrow vibrato is at
  the scale of what the room and the sympathetic strings do to a pitch curve (a sympathetic open D beat on D5 as a ~22 Hz,
  +-8 c ripple; YIN reads such beats as period jitter, one harmonic alone follows that harmonic's resonances). **The
  soloist's notes are trusted in aggregate, not one by one.**
- the old extent (`align.vibrato`, half the median peak-to-trough) reads high with noise (a 30 c sine with 6 c of noise:
  39 c; the fit 29-30): Elman's "+-34 c" was ~27 c. Measured one way on both, **the depth-0.6 takes read 0.69 of Elman per
  note** (0.69 / 0.68), depth 1 1.17 (over-intense, as the user heard), the old CNSM sine 0.53: the default depth is 0.69 of
  Elman's level, the user's intensity whatever the scale is called.
- floors: the model with no vibrato 0.9 c (`reports/violin/vibrato_rules/takes/floor_novib`), the soloist's open-string takes
  3.0 c, Elman's arpeggio A4s (bars 3, 5, 11, 13: his only certain open notes) 3.2 c; out in quadrature.

**The note tracker** (`track_notes`, the soloist has no score): `align.similarity` over every semitone frame by frame (2048
windows), runs of one semitone of at least 60 ms, split at level dips of 9 dB (his vibrato swings the level 5-10 dB; 4 dB cut
held notes into 0.2 s pieces); the tuning from the notes' median pitch (a circular mean of frames read a take at +20 c as
+36, and the +-45 c search then gave a G#5 to G5); a note whose curve sits over 50 c off its label is tried a semitone over;
clean = |centre| <= 50 c and the windows' residual <= 15 c. 813 of 1535 read repertoire notes clean (685 stopped notes
used, 597 in the fit).

**What they do** (net swing medians; `survey`):

| | Elman (69 notes) | the soloist (685) |
|---|---|---|
| level | 24.6 c | 6.5 c |
| short notes 0.2-0.35 s / long 0.8 s+ | 18.6 / 27-29 | 6.9 / 7-13 |
| 3+ notes a second / under 2 | 20.6 / 26.7 | 6.2 / 9.2 |
| loud / soft | f 31.8, p 23.1 | his loudest notes in a phrase 4.8, quieter 7-8 |
| a phrase's last note / the rest | 22.8 / 24.6 | 16.9 / 6.3 |
| his E5s (an open string's pitch) | 20-24 c: stopped | |

Both vibrate short notes; both vibrate less in passagework, and less on short notes.

**The forward model** (`hand_envelope`, `reading_gain`): what the measure reads of a unit target through the hand's shape
(none until the hand lands, grown in from the arrival, narrowed at the end) on each note's own length and arrival (Elman's
arrivals from the player's plan on his timing: `SHIFT_S` where the hand moves, x 0.85 guided; the soloist's at the onset).
A 0.25 s note reads 0.83 of the target (0.58 after a shift), 0.6 s 0.91, 2 s 1.0. **The rules are fitted through it**, so a
note's target is the hand's full swing, not its reading.

**The fit** (`fit`; Elman on bars 3-14, bars 15-21 held out; each player's shape tried on the other):

| Elman | level | fit (dB rms) | bars 15-21 held out |
|---|---|---|---|
| one level, the hand only | 26.2 c | 2.60 | 2.78 (median +0.74) |
| + passagework (1 / (1 + (rate / half)^2)) | fitted off | 2.60 | 2.78 |
| + the dynamic, exp(dyn (v - 0.4)) | 26.9 c, dyn +1.0 | 2.35 | **2.67** (-0.85) |
| + phrase end | -3 dB | 2.52 | 2.95 (worse) |
| + both | | 2.23 | 2.73 |

The soloist: one level 9.1 c (5.75 Hz), 6.95 dB rms; his phrase end +4.5 dB 6.89; passagework fitted off; his level per
excerpt re his whole: Mozart 0.93, Glazunov 1.59, Sibelius 0.93, **Bach 0.76**, Tchaikovsky 1.16. His shape (the phrase end)
on Elman: 3.08 / 3.27 dB (worse than Elman's own); Elman's on him: 6.95 (as a constant).

**General against style** (one player each can't separate a man from a rule, so each finding says which):
- general (both players, every note read): **every stopped note vibrates at one level, shaped by the hand**; the passagework
  narrowing both show in their readings is the hand's growth on short notes (the passagework factor fits off for both
  through the forward model);
- general by construction: open strings don't vibrate; a long note at an open string's pitch is stopped so it can
  (`stopped_open_notes`, `OPEN_STOP_S` 0.8 s; Elman's bar 10 E5 and his bars 20-21 D4s vibrate, his arpeggios' A4s don't;
  his short E5s, stopped too, are a fingering: VN5c); no vibrato in passagework under 0.2 s at 6+ notes a second
  (`fast_none_*`, provisional: no note under 0.24 s is readable in either recording);
- style (one player shows it, the other doesn't or can't): the level (Elman 26.9 c, the soloist 9.1 c), the rate (6.8 /
  5.75 Hz), Elman's widening with the dynamic (the soloist's dynamics aren't readable: his level re the phrase isn't a
  dynamic), the soloist's phrase-end bloom (Elman's ends hold steady), the soloist's lighter Bach;
- the styles (`config/violin/vibrato_rules.json`): `elman_1919` (26.9 c, 6.8 Hz, dyn +1.0) at depth 0.69 (the default),
  `cnsm_soloist` (8.9 c, 5.75 Hz, phrase end +4.5 dB) at 1.

**Built:** `vibrato_rules.plan(features, style)` -> `player.perform(vibrato_notes=)` (the hand's shape as session 19's second
round built it); `violin_meditation.play` uses it by default (`VIBRATO_RULES` "elman_1919", `RULES_DEPTH` None; the take's
JSON `vibrato_rules`), with the long open-pitch notes' string marks; `violin_meditation.py --vibrato rules | sine |
elman_1919 [--style NAME] [--vibrato-depth F]`. Nothing per note is left in the rules' takes: each note's swing comes from its
length, dynamic, note rate and place in the phrase by the style's few numbers.

**Checked against Elman** (`check`: each note's swing in the take and in his recording by the one measure, the floors out;
the ratio's median, the scatter about it in dB rms, the correlation of the notes' swings; bars 3-14 the fit's, 15-21 held
out), the takes on his timing:

| | bars 3-14: ratio / scatter / r | bars 15-21: ratio / scatter / r |
|---|---|---|
| rules, seed 1 / 2 | 0.65 / 2.87 dB / 0.35; 0.67 / 2.57 / 0.37 | 0.72 / 2.64 / 0.47; 0.80 / 3.53 / 0.01 |
| his per-note vibrato at depth 0.6 (session 19), seed 1 / 2 | 0.70 / 2.79 / 0.26; 0.68 / 2.87 / 0.19 | |
| the old sine (timing only) | 0.53 / 3.13 / 0.06 | |

With nothing per note, the rules are as close to Elman note by note as the copy of his notes was (scatter 2.6-2.9 dB on both,
the rules' correlation a little higher), and at the depth chosen. Held out, the level holds on both seeds (0.72 / 0.80, the
style's 0.69 plus his louder bars there); the note-by-note correlation on one seed only: the hand's own cycle-to-cycle
irregularity is a large share of a note's reading. Before the slur rule bar 17's D4 played open (1.8 c against his 31.6) and
bars 15-21 scattered 5.83 dB; the other outlier there is bar 17's D5, which Elman doesn't vibrate (1.0 c: a pale note at the
subito p after his slide), an expressive choice no rule here makes. The cycle measure (`violin_elman.py cycles --take`, bars
3-21 now): swing CV 0.24 / 0.22 (Elman 0.22), period sd 0.081 / 0.068 (0.094), grown in from the arrival and narrowed over
the last 0.1 s, at ~0.6 of his swing by that measure. The first take (before the slur rule) is in
`reports/violin/vibrato_rules/takes/before_slur_rule/`.

**The Bach Air** (no reference recorded it; `scripts/violin_air.py`): the rules at Elman's style x the soloist's Bach factor
(depth 0.52), quarter 40, mp throughout (provisional: the edition has neither): 96 % Helmholtz, 92 % settled, 3 bursts at
the detector's threshold; its notes swing 12 c, long ones and short alike; seven open-pitch notes stopped (its long A4s on
the D string, E5s on the A).

## Takes (2026-12-02, twentieth session)

At the fixed playback level, the session-19 instrument (only the vibrato and the bar-17 string marks are new):
- `reports/violin/repertoire/meditation_rules.wav`: the new default, bars 3-21 at the score tempo with the arch, the rules'
  vibrato (100 % Helmholtz, 89 % settled, 8 bursts: bar 11's first F#5 at 36.55 s the backlog's);
- `meditation_rules_elman{,_take2}.wav`: bars 3-21 on Elman's timing with the rules alone (94 / 97 % Helmholtz, 90 / 92 %
  settled); A/B against `meditation_elman_vib60{,_take2}.wav` (bars 3-15, his per-note vibrato at 0.6) and Elman himself,
  `reports/violin/elman/elman_1919_bars3-15_a440.wav` (bars 15-21: the transfer past 49 s);
- `reports/violin/air/air.wav`: the Bach Air, rules alone.
Ticks (`violin_ticks.py`): seed 1 8 bursts, seed 2 23, mostly at +6-7 dB; seed 2's largest cluster is mid-note on bar 17's A3
(50.1-50.2 s, a G-string note the old excerpt didn't have) and at bar 7's D#5 and bar 15's F#6 onsets; the per-note take had 3.


## The user's verdict on session 20, and timing next (2026-12-02)

"The rules sound really good. It definitely works." The Air "obviously sounds too robotic because of the timing": the
question is now rules for rubato that transfer to a new piece, not notes landing on the grid (VN5b). The Air has the phrase
arch and a last-bar ritardando; it has nothing below the phrase (every sixteenth equal, no agogic accent, no breath at a
group's end, no variation from beat to beat).

**What the literature says transfers** (model knowledge; each to be read from its source before use): the final ritardando
(Friberg & Sundberg 1999, JASA 105: the runners' deceleration curve, v(x) = [1 + (w^q - 1) x]^(1/q)); the KTH rule system
(Friberg, Bresin & Sundberg 2006, Advances in Cognitive Psychology 2: duration contrast, melodic charge, punctuation, faster
uphill, leap lengthening, phrase arch, each with defaults set by listening); basis-function models learned from corpora
(Cancino-Chacón & Widmer: phrase-level tempo predicted moderately, note-level timing much less); the variation's structure
(Hennig et al. 2011, PLoS ONE 6: listeners prefer long-range correlated, 1/f-like timing deviations to white jitter); on the
violin, a shift takes time (Elman's slides 70-90 ms, "Elman's slides"): time borrowed at expressive shifts.

**The experiments proposed** (the user's go on 1 and 2 first, 3 if needed):
1. **Elman's timing decomposed** (data in hand: `config/violin/timing/elman_1919.json`, bars 3-21): his deviations from the
   score split into the phrase level (arch, final ritardando) and the note level; the rules above as a few weighted features
   fitted on bars 3-14, checked on the held-out bars 15-21, as VN5a's vibrato was.
2. **The CNSM soloist's repeated takes:** identify his five excerpts (Mozart, Glazunov, Sibelius, Bach, Tchaikovsky: they
   sound like standard concerto passages), fetch public-domain scores, align his ~9 takes of each (3 violins x ~3 takes) with
   `align.py`; what he repeats is intention (rules or style), what varies take to take is the random part, its size and its
   correlation (white or 1/f) measured, which one recording of Elman can't give. An excerpt whose score can't be found is
   skipped.
3. **More players on the Méditation:** US recordings published before 1926 are public domain; any other violinist's
   Méditation of that time aligned separates Elman's habits from general ones on the same notes (to be searched for).
4. **A listening A/B on the Air:** today's arch; the fitted rules; the rules with the measured random part; the rules with
   white jitter of the same size (is it the rules or the variation that sounds human?). The bow plan must follow the moved
   notes (strokes re-timed with them).
The result, as with vibrato: general rules plus a style setting (a rubato amount), Elman's habits kept apart from the rule.


## Timing rules (VN5b, 2026-12-02, twenty-first session)

The user's ask after session 20 ("The user's verdict on session 20, and timing next"): rubato rules that transfer to a new
piece. `varimu/violin/timing_rules.py` (features, fit, a piece's timing, the random part), `scripts/violin_rubato.py
decompose | fit | check TAKE.wav ...` and `scripts/violin_rubato_cnsm.py align | analyse` -> `reports/violin/rubato/`, the
styles in `config/violin/timing_rules.json`; tests `tests/test_violin_timing_rules.py` (7).

**The sources, read from their pages** (PDFs in the ignored `cache/violin/sources/kth/`, pages rendered and read):
- Friberg 1991, "Generative rules for music performance", Computer Music Journal 15(2) (web:
  https://www.continuum-hypothesis.com/music/Friberg-GenerativeRulesMusic-1991.pdf), pp. 57-62 at k = 1: Durational Contrast
  DDC 1 (DR 30 / 200 / 400 / 600 ms -> 0 / -16.5 / -10.5 / 0 ms); Leap Tone Duration GMI 1B (singular leaps: the first tone
  +4.2 sqrt(N) ms, its target -4.2 sqrt(N) ascending, -2.4 sqrt(N) descending); Faster Uphill GMI 1C (-2 ms); Melodic Charge
  DPC 2A (+(2/3) C_mel %, C_mel per scale degree re the chord's root); Phrase GMA 1 (+40 ms on a phrase's last tone, +80 on
  the piece's); the 1991 Final Ritard GMA 3;
- Friberg & Sundberg 1999, JASA 105(3) (web: https://continuum-hypothesis.com/music/Does_music_performance_allude_to_locomotion_A_mode.pdf):
  v(x) = [1 + (v_end^q - 1) x]^(1/q), q ~ 3 (the runners' and the mean ritardando's), IOIs by their Eq. 4, the
  ritardando from the first onset 1.3 s before the last, the penultimate IOI normalized to 1 / v_end; their musicians set
  v_end 0.3 / 0.4 / 0.4 (Table III);
- Bresin & Friberg 2000, Computer Music Journal 24(4) (web: https://continuum-hypothesis.com/music/FULLTEXT01.pdf), Table 2:
  the Phrase Arch rule applied on the phrase and the sub-phrase level, its parameters (`:turn`, `:last`, ...). The 2006
  overview (Advances in Cognitive Psychology 2) wasn't reachable as a PDF; the Punctuation rule's paper (Friberg et al. 1998,
  JNMR 27) not read: its grouping is replaced by the score's slurs (provisional).

**Elman's timing decomposed** (`decompose`; bars 3-21, his log IOI ratio per note re his median tempo, 70.4 bpm): 0.378
log rms in all; **31 % phrase level** (a mean per phrase: his phrases run 60-95 bpm, the climb to the climax, bars 13-15,
the fastest; a quadratic arch within each phrase), **69 % note level** (0.314 log rms, lag-1 -0.19). The note level's
strongest correlate: a slur group's last note (r 0.39).

**The fit** (`fit`: bars 3-14, 57 IOIs; bars 15-21, 31, held out; least squares with a free tempo; "per phrase": each
phrase's own tempo free too):

| bars 15-21 held out | log rms | per phrase | r |
|---|---|---|---|
| no rule (the score's tempo) | 0.423 | 0.382 | |
| today's arch (0.15) and rall. (0.8) | 0.422 | 0.377 | 0.07 |
| the KTH rules at k = 1 + today's | 0.413 | 0.370 | 0.22 |
| the KTH rules, arch, rall. fitted | 0.400 | 0.362 | 0.35 |
| forward selection over all 19 features (leave-one-phrase-out) | 0.393 | 0.303 | 0.39 |
| **adopted: a run's body and last note, rall., louder is faster** | **0.311** | **0.280** | **0.68** |
| the adopted + the arch | 0.313 | 0.273 | 0.67 |

- **Runs land** (`run_body`, `run_end`: three or more equal notes under a beat in one slur, the tuplets and slurred
  sixteenths: the smallest sub-phrase): Elman holds a run's last note x 1.71 (weight +0.53, 90 % bootstrap CI +0.19 to
  +0.91; raw means +0.53 in bars 3-14, +0.43 held out: bar 9's D5, 13's A5, 16's G4 and E4, 17's A3) and rushes its body a
  little (-0.09, CI -0.23 to +0.09);
- the score's rall. (+1.00 at the bar's end: x 0.37 tempo, CI 0 to 1.33); louder is faster (+0.78, CI 0.02 to 1.46,
  marginal: it carries his fast climax, a phrase-level effect);
- **the phrase arch isn't in him:** fitted, its weight's CI spans 0 (-0.18 to +0.31) and it changes nothing held out; so for
  his style the arch is replaced (held out 0.311 against the arch's 0.422);
- **the KTH micro-rules aren't his:** fitted, leap, uphill and melodic charge come out with the opposite signs to their
  sources (he lengthens leap targets and rising notes), and they don't hold out; at their k = 1 defaults they move bars
  15-21 by 0.01. Forward selection over all features overfits (0.27 in training, 0.39 held out).
- The fit was first run with a Faster Uphill that marked every note before a rise (a bug: "the previous tone lower and the
  next higher" was missing); that version selected "uphill" at weight -15 and held out 0.34; with the rule as written it
  holds out nothing.

**The second player: the CNSM soloist's repeated takes** (`violin_rubato_cnsm.py`). His five excerpts identified by pitch
sequence against the scores (an agent, from Mutopia's MIDI, the NMA's pages and Commons' incipits): Mozart K. 219 i bars
40-45 (the Adagio entry), Glazunov Op. 82 bars 1-7, Sibelius Op. 47 bars 4-18, **Bach BWV 1004 Allemanda, the upbeat to bar
4's first note**, **Tchaikovsky Op. 35 i bars 23-29** (the entrance and the theme's first bar). Machine-readable public-domain
scores exist for the last two only (Mutopia: the Bach-Gesellschaft's Allemanda, CC BY-SA 3.0; Eulenburg 1920's Op. 35, public
domain); the other three were skipped (Sibelius isn't public domain in the EU until 2028). 9 takes each (3 violins x 3, phase
1). The Tchaikovsky's takes run on past bar 27 and stop at different notes: the excerpt ends at the shortest take's last note
(bar 29's E4); its turns and graces left out, bar 28's rest counted in the F#4 before it.
- **The tuning:** `align.tuning_cents` (the circular mean) read the Bach takes +25 to +40 c and five Tchaikovsky takes a
  semitone off (+145 c); the note tracker's median pitch (session 20's) reads -8 to +18 c: the alignment uses the tracker's.
- **The alignment, checked against an independent estimator** (the note tracker's onsets of the same pitch within 50 ms):
  `align.align` gave 65-88 % (Bach) and 56-79 % (Tchaikovsky), and six of the nine Bach takes squeezed bar 2's low sixteenths
  to the 35 ms minimum beside a B-flat held x 15 (the take-to-take "random part" read 0.40 log rms). **Built:**
  `align.align_durations`, a semi-Markov Viterbi with each note's length under a soft log-normal prior about its value at the
  take's mean tempo (`DUR_SD` 0.6, `DUR_W` 4, provisional: it breaks ties only; `align.align` unchanged bit for bit): 79-88 %
  and 63-79 %; the squeezes gone. Test `test_the_duration_prior_aligns_the_soloists_bach_as_the_tracker_reads_it` (Klimke
  take 2: 73 -> 87 %).
- **What he repeats:** his intention (the 9 takes' mean log IOIs) is the same in either half of his takes (split-half r
  0.97 / 0.97); his tempo varies 3.8 / 3.7 % take to take (Bach 49.5-55.5, Tchaikovsky 80.8-90.1 bpm); his intention
  0.37 / 0.58 log rms (the Tchaikovsky's entrance is quasi-cadenza, ritenuto and a fermata in the score).
- **What varies:** over all IOIs 0.20 / 0.20 log rms (a share still the aligner's); on the IOIs whose both onsets the two
  estimators place within 50 ms in all nine takes (11 of 51, 5 of 42) **0.093 / 0.103**; the aligner's floor on a known
  timing is ~0.05 (`check` on session 20's takes of Elman's own timing: 0.048-0.067), so **~0.08 net, ~8 % per note**. The
  violin explains a third of it (between violins 0.10 / 0.09, within a violin 0.17 / 0.18). Its correlation: near white
  in the IOIs (lag-1 -0.17 / -0.04 on the trusted, spectral exponent 0.28 / -0.20 on all), **1/f^1.1 / 1/f^1.6 in the onsets**
  (each take's onsets about its own straight line): Hennig et al. 2011's long-range correlated kind lives in the onsets.
  Built as `timing_rules.onset_variation` (the first difference of 1/f^beta onset deviations, beta 1.3, scaled to 0.08 log
  rms) and `variation` (white, for the A/B), both styles' `noise_*` (Elman's one take can't give his: the soloist's, an
  assumption).
- **His rules:** a slurred run's last note +0.13 / +0.10 over its body's -0.12 / -0.20 (raw means); pooled, the run's body
  -0.25 (x 0.78), its end +0.03 (`cnsm_soloist`: 0.460 log rms against 0.477 without: most of his intention is the excerpts'
  own, the cadenza's fermata and ritenuti). **His unslurred groups of four sixteenths don't land** (their last note -0.01 /
  -0.02 against the body). Elman's fitted weights predict his intention at r 0.17 / 0.13.

**General and style** (one player each can't separate a man from a rule; two say this much):
- general (both players): **a slurred run's last note is long against its body** (Elman +0.62 log, the soloist +0.28);
  unslurred groups don't land (the soloist; Elman's runs are all slurred, so he can't say); the final ritardando
  (Friberg & Sundberg, not fitted here: Elman's last bars carry the score's rall.); a random part of ~8 % per note, 1/f in
  the onsets (the soloist; Elman can't say);
- style: how the run's contrast is made (Elman holds the end x 1.7, the soloist rushes the body x 0.78), Elman's strong
  rall. and fast climaxes, the soloist's whole-excerpt freedom (fermatas, ritenuti);
- not either's: the phrase arch (Elman's CI spans 0; the soloist's excerpts are a phrase or two), the KTH micro-rules
  (reversed in Elman, mixed in the soloist);
- **experiment 3** (other pre-1926 Méditation recordings) not run: the one question it would settle (is the run's landing
  Elman's?) the soloist answered.

**Built:** `timing_rules.timing(piece, bars, style, ...)` -> `score.Piece.timing` (the schedule's timed path, so the bow's
strokes follow the moved notes: `test_a_rules_timing_keeps_the_tempo_and_moves_the_bow_with_its_notes`; the mean tempo
kept); styles `elman_1919` (the adopted weights, F&S's final ritardando at weight 1, v_end 0.4), `cnsm_soloist`,
`kth_defaults` (the KTH rules at k = 1, the old arch and rall., F&S); `violin_meditation.py --timing-rules STYLE
[--rubato-amount A] [--timing-noise style | white | none]` and the same in `violin_air.py` (the rules' final ritardando in
place of the Air's provisional last-bar rall.); the take's JSON keeps each note's deviation and random part. The amount
scales the rules, not the random part. The default takes are unchanged (the arch) until the user's A/B.

**Checked against Elman** (`check`: the take aligned by the aligner Elman was aligned by, log IOIs with a free tempo; the
measure's floor 0.05-0.07, session 20's takes on his own timing read 0.048-0.067, r 0.98-0.99):

| | bars 3-14: rms / r | bars 15-21 held out: rms / r | the take's own schedule read back |
|---|---|---|---|
| no rule | 0.336 | 0.429 | |
| session 20's take, the arch (`meditation_rules`) | 0.334 / 0.13 | 0.432 / 0.02 | 0.047 / 0.028 |
| **the rules, Elman's style** (`meditation_trules`) | **0.279 / 0.56** | **0.379 / 0.58** | 0.046 / 0.041 |

97 % Helmholtz, 89 % settled within 90 ms (session 20's 100 / 89 %). Held out the take is further from him than the fit
predicted (0.379 against 0.311): bar 20 has both the score's rall. (his fitted weight) and F&S's final ritardando, a double
ending the fit never saw; one take, no random part.

**The Bach Air in four versions** (`violin_air.py`, seed 1, Elman's style, the rules' vibrato as session 20; `violin_rubato.py
air` reads each take's notes back by `align_durations`; the arch take's schedule reads 0.042 log rms, lag-1 0.97: a smooth
curve):

| take | the schedule's log rms / lag-1 | read back | Helmholtz / settled | ticks (+6 dB) |
|---|---|---|---|---|
| `air_arch`: today's arch and the last bar's rall. | 0.042 / 0.97 | 0.052 | 96 / 92 % | 3 |
| `air_rules`: the rules (bar 9's slurred run lands, F&S's final ritardando, no arch) | 0.093 / 0.37 | 0.076 | 97 / 94 % | 4 |
| `air_rules_var`: + the measured random part (0.08, 1/f^1.3 in the onsets) | 0.110 / 0.08 | 0.068 | 96 / 92 % | 3 |
| `air_rules_white`: + white jitter of the same size | 0.133 / 0.32 | 0.076 | 94 / 93 % | 6 |

The rules touch few of the Air's notes: its sixteenths are separate bows or two-note slurs, and the landing is a slurred run's
(the soloist's unslurred groups don't land); 6 of its 141 notes move by more than 2 % (bar 9's run, the last bar's three before its last note).
What makes the versions differ is the random part. The lag-1s include the final ritardando's smooth curve.

## Takes (2026-12-02, twenty-first session)

At the fixed playback level, the session-20 instrument (only the timing is new); session 20's Air moved to
`reports/violin/air/s20/`:
- `reports/violin/air/air_arch.wav`: today's phrase arch (the reference: every sixteenth equal within its phrase);
- `air_rules.wav`: the rules alone (the arch gone; listen to the end's ritardando and bar 9's slurred run of three
  thirty-seconds landing on its D5);
- `air_rules_var.wav`: the rules + the soloist's measured variation (~8 % per note, 1/f in the onsets: notes that drift
  early or late together for a few notes);
- `air_rules_white.wav`: the rules + white jitter of the same size (each note's error its own);
- `reports/violin/rubato/takes/meditation_trules.wav`: the Méditation, bars 3-21, Elman's fitted rules, no random part:
  against `reports/violin/repertoire/meditation_rules.wav` (session 20: the arch) and Elman himself
  (`reports/violin/elman/elman_1919_bars3-15_a440.wav`); listen to the runs (bars 5, 9, 13, 16-17) rushing to a held last note.
The A/B's question: which of the four Air takes sounds played, and whether the measured variation beats white jitter.

## The user's verdict on session 21 (2026-12-02)

The Méditation on Elman's timing rules (`meditation_trules.wav`) "sounded quite good". The Air: the version with white jitter
"definitely sounded more natural" (`air_rules_white.wav`); telling the random parts apart "will be hard until I've heard more
examples": noted, and the options stay available (`--timing-noise style | white | none`, `--timing-rules elman_1919 |
cnsm_soloist | kth_defaults`, `--rubato-amount`). Measured, the white take's schedule moves more than the measured-variation
take's (0.133 against 0.110 log rms: the same 0.08 random part, white adding to the final ritardando's curve where the onsets'
1/f partly cancels it), so "more natural" may be the size as much as the correlation: a later A/B at equal schedule rms, and
on more pieces, would separate them. Nothing in the defaults changed.

## The finger table (VN5c, 2026-12-02, twenty-second session)

`player.finger_of` sent a note a major third above the first finger (base + 5) to the 4th finger. In first position
that is D#5 on the A string (a low 4th, arguable); in third position it is F#5 on the A and B4 on the D, where a
violinist uses the 3rd: bar 5's quintuplet F#5 G5 F#5 E5 F#5 was 4 4 4 2 4, the 4th finger sliding a semitone back
and forth (session 19 heard it). The hand's frame itself was right (base + 1 the first finger: a whole tone above the
nut in first position, a fourth in third, as the `position` docstring says): only that entry was a finger high. Now
1 at base / base + 1, 2 at + 2 / + 3, 3 at + 4 / + 5, 4 at + 6. `TETRA` (the resting fingers' places, used by a
shift's guiding finger, the fingers behind a note and the left-hand pizz) put each finger a semitone under
`finger_of`'s; now {1: 1, 2: 3, 3: 4, 4: 6} (first position's B C# D E on the A, provisional). Test
`test_the_finger_table_is_a_violinists_in_first_and_third_position`.

**The radiation refit** (the rule: a finger change touches the finger's contact): fitted twice into study folders,
on the committed player (`reports/violin/radiation/s22_base/`: the adopted law to every digit, x 6.633 ^0.748, held-out
Iowa 4.92 -> 4.93 dB) and on the new one (`s22_fingers/`: x 6.374 ^0.731, fit 2.98 dB rms (was 2.90), held-out Iowa
4.88 -> 4.87 dB). It moved more than a resting finger was expected to: 24 of the 35 scale notes' bridge forces changed by
0.1-7 dB rms per harmonic (C5 on the A 7.4, the G and D strings' stopped notes 2-5; the E string's high notes under 1),
all still Helmholtz. The cause is the finger behind the playing one: with the old frame the first finger rested a
semitone flat (Bb4 under a C5 on the 2nd finger, a violinist's rests on B4), and the short length of string between
the two fingers (2-4 cm, its resonances ~3-7 kHz) colours the harmonics near them. The new places are a violinist's
and the held-out Iowa is a little closer: **adopted** (`config/violin/radiation/stoppani.json`).
**S08's limits:** rechecked, open and stopped at 1.032 (`reports/violin/schelleng/s22_open/`, `s22_stopped/`): identical
to session 13's `s13_open` / `s13_stopped` (S08's protocol places its own stop on the D: no finger behind it).

**A shift down one string ran into the fingers behind it** (found by the planned takes, which diverged: 1.7e7 of
full scale): `left_hand` left the fingers behind the guiding finger pressed until the hand landed, so a shift toward the
nut (bar 7's G5 3rd finger in 6th position -> D#5 3rd finger in 1st) slid the guide through them (two pressed contacts
within 2 mm, 568-5549 samples). The note-by-note fingering hardly ever shifted down a string with fingers behind. Now
the other fingers lift as the shift starts and land with the hand; no two pressed fingers come within 2 mm in any of the
three fingerings' controls.

## Fingering: the player's string choice (VN5c, 2026-12-02, twenty-second session)

`player.choose` keeps the hand where it is and takes the lowest string that has the note. A violinist plans the phrase.

**The reference: the CNSM soloist's strings, note by note** (`scripts/violin_fingering.py cnsm` ->
`reports/violin/fingering/cnsm_strings.json`). His motion capture's bow inclination about the strings
(`violin_multislip.inclination`) sits at four angles ~15-18 degrees apart (the lifted bow at 40-85 degrees between
phrases); four equally spaced strings are fitted to the notes' own inclinations (the G / D / A / E labels from the
notes' pitches: a note can't sound below its open string) and each note takes the string nearest its median
inclination over its middle half. **The audio and the markers don't share a start:** the audio's level follows the bow's
speed best 0.15-0.21 s late in all 18 takes (median 0.18-0.19 s), and on that lag the bow's string crossings fall
-22 / -4 ms from the onsets of the notes that change string (an independent check). The 9 takes agree on 98 %
(Bach) / 91 % (Tchaikovsky) of the notes. What he does: one string through a figure, shifting rather than crossing
(the Tchaikovsky's arpeggio three notes a string: A3 C#4 E4 on the G, G4 A4 C#5 on the D, E5 G5 on the A, A5 C#6 E6
on the E); almost no open strings (D4 on the G, the Bach's final A4 on the D, E4 on the G); high on the lower
strings (C#5 on the D, A4 on the G).

**The planner** (`varimu/violin/fingering.py`): a Viterbi path over each note's places (string, hand position 1-16,
finger by `finger_of`) under costs per note (position height `pos`, an open string `open`, the low first finger
`ext`, a long note on a thinner string `thin`) and per change (a shift `shift` + `shift_dist` per semitone, cheaper
when the hand is free: an open string or a rest `shift_free`; a crossing `cross` per string). The kind follows
Sayegh 1989 (guitar) and Maezawa 2012 / Nagata 2014 (violin, an HMM); their tables not read.

| string agreement with the soloist | Bach | Tchaikovsky |
|---|---|---|
| the note-by-note player (`player.choose`) | 0.67 | 0.67 |
| the planner, provisional weights (unfitted) | 0.83 | 0.67 |
| nine weights, a random search (fitted on Bach / held out) | 0.94 | 0.54 |
| four weights (cross, open, thin, pos), fitted on Bach / held out | 0.90 | 0.67 |
| four weights, fitted on Tchaikovsky / held out | 0.73 | 0.91 |
| **four weights, shifts bounded, fitted on Tchaikovsky (adopted, `cnsm_soloist`)** / held out | **0.81** | **0.86** |
| the same bound, fitted on Bach / held out Tchaikovsky | 0.90 | 0.81 |

Fifty notes an excerpt can't hold many weights: nine overfit (0.54 held out), and the four-weight optimum is sharp (two
grid points within one note of the best). The extra bound uses what the strings imply: on his strings the hand must
shift at least 7 (Bach) / 19 (Tchaikovsky) times; weights shifting more than twice that + 2 are out (the best-scoring
corner, thin 4 / pos 0.4, shifted on 39 of 42 Tchaikovsky notes). With it, fitted on either excerpt the other holds
out 0.81. The Bach-fitted weights (thin 4, pos 0.4) put the Méditation's slow notes high on the lower strings (B5 on
the D string in 15th position: the per-second `thin` term extrapolates past the excerpts' note lengths), so the style
is the Tchaikovsky-fitted one: **cross 1, open 2, pos 0.02, thin 0** (a crossing costs a shift; open strings avoided),
`config/violin/fingering.json`. On the Méditation: 8 shifts, every long or slurred E5 stopped from the A string as
Elman plays them, bar 5's quintuplet 3 4 3 2 3 in third position, bar 3's A4 on the D string; on the Air 9 shifts, one
open string (a sixteenth's A4), positions to 8th.
**Built:** `player.perform(fingering=)` (a planned place per note, `choose` elsewhere), `violin_meditation.py` /
`violin_air.py --fingering STYLE` (an option: the default takes keep `choose`), the take's JSON the plan.
Tests `test_the_planned_fingering_plays_bar_5s_quintuplet_with_neighbouring_fingers`,
`test_the_planner_holds_out_the_soloists_strings_better_than_the_note_by_note_player`.

## Expressive slides (VN5c, 2026-12-02, twenty-second session)

**Elman's changes, bars 3-21** (`violin_elman.py slides`, now through bar 21; octaves unreadable, left out): bars 3-14
the five slides of session 19 (69-90 ms 25-75 %) and 16 clean changes (3 ms, one frame); bars 15-21, held out,
F#6 -> D#6 75 ms, D4 -> A3 105, F#4 -> B3 152, and quicker audible shifts E5 -> B4 42, E4 -> D5 27, B3 -> E4 45; the
other 14 clean. Bar 5's A5 -> A4 now reads 93 ms (an octave: not counted). A slide is a fingering's consequence: a
change slides where the hand shifts on one string between connected notes (F#5 -> B5, a crossing, is clean; A5 -> C6, a
shift on the E, slides; D5 -> A4 needs both on the D string).

**Where he slides isn't predicted:** fitting the planner's weights to his slides (bars 3-14) gave an absurd fingering
(the whole piece in 13th-16th position) and held out 0.75, no better than the soloist's style (0.75) or "never
slides" (0.70); a romantic preference for taking leaps by a shift (`leap_slide`, a bonus for a same-string shift at a
third or more) catches his slides only once it slides nearly everywhere (at -1.25: 4 of 5 hit, 12 of 16 clean
changes slid). Five slides on one recording can't say which leaps a player slides.

**Built:** the slide itself, as Elman's: `player.perform(slides=)` (the onsets reached by an expressive slide): the
guiding finger slides the whole way as a raised cosine over `SLIDE_S` 0.24 s (a raised cosine's 25-75 % is a third:
80 ms, his 69-90), its pressure eased, its middle at the onset (`SLIDE_LEAD` 0.5 of it before; at most 0.6 of the
note it leaves), no vibrato from its start to its arrival; `fingering.for_schedule`: a style with `"slides": true` slides at
every same-string shift of its plan between connected notes a third or more apart (`fingering.is_slide`). Style
`elman_1919` = the soloist's fingering + Elman's slides: on the Méditation it slides 5 times, 2 at Elman's (bars 15,
19), 3 where he doesn't (bars 5, 7, 16). Test `test_a_planned_fingering_is_played_and_an_expressive_slide_arrives_at_the_note`.
**Checked by one measure on both** (`violin_fingering.py slides --take` -> `reports/violin/fingering/slides.json`:
`violin_elman._glides` at every change of a third or more, split by what the plan did there), the Méditation on
Elman's timing rules, seeds 1 / 2 (the final takes, after the fixes below: the shift that slid into the fingers behind,
bar 11's dynamic-frame burst):

| change | `elman_1919` (slides) seed 1 / 2 | `cnsm_soloist` (plain shifts) |
|---|---|---|
| bar 5 F#5 -> A5 (from a quintuplet sixteenth: the slide starts 0.6 of it early) | 40 / 45 ms | 32 |
| bar 7 G5 -> D#5 (3rd finger down five positions, at a bow change) | 67 / 75 | 19 |
| bar 15 F#6 -> D#6 (the 4th guides to its place, the 3rd falls) | 131 / 123 | 56 |
| bar 16 G5 -> E5 | 88 / 77 | 21 |
| bar 19 B3 -> E4 | 72 / 72 | 40 |
| median | **72 / 75** (Elman 69-93, bars 3-14; 75-152 in 15-21) | 32 |

Every other change reads one frame (3 ms) as his clean ones, on all the takes. Bar 15's slide runs long where the guide
finger covers two thirds of the interval before the next falls; bar 5's short one leaves a sixteenth (before the fixes,
bar 7's seed 1 read no glide: 3 ms). The takes (`SLIDE_LEAD` 0.5): 98 / 94 % Helmholtz, 90 / 89 % settled within 90 ms; the soloist's
fingering with plain shifts 96 / 92 %, the note-by-note fingering 93 / 88 % (session 21's take on the same timing: 97 /
89 %); ticks (`violin_ticks.py`, +6 dB) 10 / 12 / 12 / 12, none above +7 dB (before the bar-11 fix the strongest in all
four was its F#5, +9-11 dB).

## Bowing (VN5d, 2026-12-02, twenty-second session)

**The reference: the soloist's bow, note by note** (`scripts/violin_bowing.py cnsm` -> `reports/violin/bowing/cnsm.json`;
the bow's direction the sign of the contact's speed along the hair, + toward the tip a down-bow; the same 0.18 s lag):
the 9 takes bow nearly every note alike (9 of 9); within a slur one direction (97 % / 95 % of slurred pairs), a new
slur the other way (98 % / 86 %); downbeats down-bow (Bach 4 of 4, its pickup up-bow; Tchaikovsky 5 of 6); his breaks
of alternation: one hook (Tchaikovsky bar 25: A5 | G#5 A5 A#5 both down, so bar 26's downbeat is down) and the long
slur over bars 23-24 divided at bar 24's downbeat.

**The plan** (`varimu/violin/bowing.py`): strokes are the slurs; a two-state Viterbi pays `DOWNBEAT_UP` 1.0 for a
downbeat up-bow and `HOOK` 0.6 for two strokes the same way (0.1 after a rest), provisional and unfitted. Against the
soloist: Bach 0.92 of notes (today's player, which starts every take down and alternates: 0.06, its pickup down),
Tchaikovsky 0.54 (0.51: his divided slur isn't planned). On the Méditation 2 hooks leave 1 downbeat up-bow (alternation
from down: 9), on the Air 4 hooks leave 2 (9). **In the model the bow's place along the stick is fixed at its middle,
so a direction isn't heard**; the plan is recorded and followed (`player.perform(bow_dirs=)`, `--bowing plan`), ready for
when the bow's place is modelled. Tests `test_the_bowing_plan_takes_the_soloists_bach_as_he_bows_it`,
`test_the_player_follows_the_bowing_plans_directions`.

**The bow's distribution:** the soloist's whole strokes take 0.85 of the bow in the scales (CNSM Scale, 381 strokes of
1.24 s) and 0.80 in the Tchaikovsky's long strokes: `player.BOW_PLAN` 0.85 (provisional until now) stands. A speed law
by stroke length doesn't transfer: per stroke, the Bach's speed falls as T^-0.35 (r -0.38), the Tchaikovsky's rises
as T^0.11 (r 0.13: its long strokes are its loud arpeggios). Not built: the player's plan (the dynamic's speed, slowed
only where a stroke would need more than 0.85 of the bow) is what both excerpts allow.

**A slide's burst in the Air** (the full take with slides, +10.5 dB at 27.10 s, bar 5's A5 -> D5: the 4th finger sliding
down to its place in 3rd position, the 2nd falling on D5): found on bars 4-6 alone (+8.6 dB, 4-16 ms before the onset,
the old stroke still at 0.22 m/s, 0.16 s into the slide). Not the sliding finger's press (0.35, 0.6 and 1.0 all +8.2-8.6
dB, the glide 85 ms in each); with the slide's middle at the onset (`SLIDE_LEAD` 0.7 -> 0.5) it is gone: at 0.7 the
slide crossed G5 with the bow at full speed before its turn, at 0.5 it crosses it after. `SLIDE_LEAD` 0.5 adopted (as
provisional as 0.7 was); studies in `reports/violin/fingering/study/`. **The cause is G5 itself:** the Air's bar-8 slide
(A5 -> C5, the 4th finger down five positions) then burst +10.3 dB at 40.94 s, and at both bursts the sliding stop is at
MIDI 78.65-78.74 (G5 nominal 79; the bowed pitch sits a little flat), the bow at full speed: G5 is the open G's 4th
harmonic, so all of the slid note's partials meet the G string's as it passes. Whether a real violin flares there is
unchecked (a recording of a slide through G5 on the A string would say); the Méditation's slides don't pass G5 at full
bow and read nothing above +7 dB. Left as found, for the user's ear (the Air with slides, 40.94 s).

## Bar 11's first F#5 (2026-12-02, twenty-second session; fixed)

The defect backlog's burst (+12-14 dB 6-8 ms after the onset, every take since session 17; +9-11 dB at 34.70 s on
this session's timing), read sample by sample on the controls: at the F#5's bow change the force went 0.10 -> 0.83 N
within 2 ms and back to 0.11 N by 20 ms, the bow still moving the old way (and 40 % faster). The tracks are in each
note's own frame: `dynamic` scales them by the dynamics at the curve over the dynamics the note started at
(`_dynamic_ratios`). Bar 10's F5 starts f (0.7: raw force 0.93 N) and the score's diminuendo carries it to pp (its
sounding force ~0.10); bar 11 starts pp (0.2). At the onset the ratio switched to the pp note's (~1) while the raw
force ramped down from the f note's 0.93 N: 8x for 10 ms. The same mechanism moved the speed, and on its 1 ms grid the
ratio's step was spread across the onset. **Fixed:** at a note whose starting velocity differs from the last's, the raw
tracks' value at the onset is carried into the new note's frame (x the new over the old note's dynamics), so the
ramps start where the sound is; the note's part of the ratio steps exactly at the onset (`_dynamic_ratios`). On the
controls: bar 11's peak 0.86 -> 0.11 N, bar 9's onset overshoot (1.9x) gone; the largest left (bars 17 and 20, 2-4x by
"the first 20 ms over the note's force") are a score's f -> p at a barline with the force falling straight to the new
note's, no spike. Only takes with a dynamic curve change: the radiation fit's notes and S08 have none.

## Takes (2026-12-02, twenty-second session)

At the fixed playback level, on the session-22 instrument (the finger table, the radiation refit, the two fixes), in
`reports/violin/fingering/takes/`; all on Elman's timing rules (`--timing-rules elman_1919`, the Méditation without a random
part as session 21's `meditation_trules`, the Air with white jitter as the `air_rules_white` the user preferred), the bowing
plan on:
- `meditation_vn5_greedy.wav`: the player's note-by-note fingering (the reference: what changed is only the fixes);
- `meditation_vn5_clean.wav`: the planned fingering, the soloist's style (bar 5's quintuplet on neighbouring fingers in third
  position, bar 3's A4 on the D string, every long E5 stopped on the A; shifts plain, ~30 ms);
- `meditation_vn5_slides.wav` / `_take2.wav` (seeds 1 / 2): the same fingering with Elman's slides at its five same-string
  shifts (bars 5, 7, 15, 16, 19; Elman's own are bars 3, 7, 11, 13, 14, 15, 17, 19: two shared);
- `air_vn5.wav`: the Air on rules alone (VN5's done-when), the soloist's fingering (9 shifts, one open string);
- `air_vn5_slides.wav`: the same with Elman's slides (bars 5, 8, 12 x 2, 17: slides in Bach are a 1919 habit, here to hear
  them); its bar-8 slide flares at 40.94 s (the G5 coincidence above).
Against session 21's `reports/violin/rubato/takes/meditation_trules.wav` (bar 11's burst at its first F#5 is gone) and
`reports/violin/air/air_rules_white.wav` (the old fingering). Listen for: bar 5's quintuplet (no semitone slide back and
forth), the slides' speed and where they fall, whether the Air's fingering sounds like a player's.

## The user's verdict on session 22 (2026-12-02)

The user likes the note-by-note fingering (`meditation_vn5_greedy.wav`) and the planned fingering with Elman's slides
(`meditation_vn5_slides.wav`): "they should definitely be options that we can use going forward". Both stay options of
`violin_meditation.py` / `violin_air.py`: `--fingering greedy` (the default; `none` the same) and `--fingering elman_1919`
(`cnsm_soloist`, the planned fingering with plain shifts, stays too). The defaults are unchanged.
The Air takes (`air_vn5.wav`, rules alone; `air_vn5_slides.wav`) "are good as well": **VN5's done-when is met** (a piece no
reference recorded, played with rules alone, heard as played). On the slides: "there's times where things like slides ...
sound awkward, so this is why it will be good to be able to have it as an option" (a next step: say per note or per
passage where a slide may go, a score mark, rather than all of a style's or none).

## Slides from the score (VN5c, 2026-12-02, twenty-third session)

The user's ask after session 22 ("there's times where things like slides ... sound awkward"): say per note or per passage
where a slide may go, so the good slides stay and the awkward ones go.

**The marks** (`score.py`): a note's `port` (a portamento: it is reached by an expressive slide from the note before) and
`noport` (it isn't: a shift there is a plain one); a passage's default `Piece.slides = ((first bar, last bar, "on" | "off"),
...)`: "on" slides at every shift on one string between connected notes a leap apart (a third or more), "off" at none. A
note's mark wins over its passage, a passage over the fingering style's own rule. The schedule carries one mark per note
(`Schedule.slides`: True, False, "auto", None).

**The decision** (`fingering.wants_slide`): `--slides none` never; `noport` never; `port` wherever the hand shifts on one
string, any interval; otherwise at a leap in an "on" passage, in `--slides all`, or when the style slides (`elman_1919`).
A slide is heard only where the hand moves the interval's way (`can_slide`: a shift against the interval glides away from the
note before the new finger falls; none of the planned styles' slides did, checked on the Méditation's five and the Air's
five, so they are unchanged).

**A `port` note is reached by a slide if the hand can:**
- the planned fingering pays `FORCE_SLIDE` (1e3) for any other way into it, and `PORT_TRAVEL` (0.3 per semitone,
  provisional) for the hand's travel short of the interval (a finger sliding one position for a fourth is hardly heard:
  the first dry run's bar 3 D5 -> A4 did that);
- the note-by-note fingering (the default, `player.choose`) is read from a first pass of `player.perform` (10 s for the
  Méditation; `fingering.greedy`), and the earliest `port` note it doesn't reach on one string is repaired: it and the note
  before placed by `fingering.repair` (the soloist's costs plus the travel term), the notes after left to `choose` from
  there, the controls played again, until every mark slides or can't. Repairs stay at or under `REPAIR_MAX_BASE` (10;
  above only when no lower place slides): `choose` keeps the hand where a repair leaves it, and an unbounded repair (B5 in
  14th position) ran the Air's bars 12-16 up the D string at 14th position.

Elman's eight measured places as marks (`--slide elman`: bars 3:3, 7:3, 11:3, 13:1, 14:1, 15:2, 17:5, 19:3; bar 5's A5
-> A4 octave left out, as in "Expressive slides": no string has both notes stopped under 13th position) on the
note-by-note fingering: all eight slide, six by a repair (bars 14 and 17 the fingering's own shifts), each repair the same
finger the whole way (bar 3 D5 -> A4 the 4th down five semitones on the D string, bar 7 E5 -> G5 the 2nd up three on the
A, bar 11 as bar 3 on the 3rd, bar 13 D6 -> F#5 the 1st down eight on the E, bar 15 F#6 -> D#6 the 4th down three on the
E, bar 19 F#4 -> B3 the 2nd down seven on the G). On the soloist's planned fingering the planner reaches all eight itself.

**Options:** `violin_meditation.py` / `violin_air.py --slides style | all | none`, `--slide BAR:N ... | elman`, `--no-slide
BAR:N ...` (n the note's place in its bar from 1), each take's JSON `slides` (bar, n, from, to, when the slide starts and
arrives) and the log's `slide bar B:N ...` lines; without marks and in mode "style" every take is as before (the
pre-pass runs only with marks or `--slides all`). Tests
`test_score_marks_forbid_and_force_slides_and_passages_set_their_default`,
`test_a_marked_slide_repairs_the_note_by_note_fingering_and_slides_the_interval`.

## Bar 20's double ending (VN5b, 2026-12-02, twenty-third session; fixed)

Session 21's held-out Méditation read further from Elman than the fit predicted (0.379 against 0.311) at bar 20, where the
score's rall. (Elman's fitted weight 1.0) and Friberg & Sundberg's final ritardando (weight 1, v_end 0.4) both apply. Read
on the rules' own prediction against Elman's log IOIs (no take needed): one note has both, bar 20's C#4, and the sum made it
x 6.0 its nominal length (+1.79 log) where Elman holds it x 1.7 (+0.53). The two are one written slowing at the piece's end,
so the larger counts (`timing_rules.predict`): that note x 2.8 (+1.04).

| | held out bars 15-21 | bars 20-21 | bars 3-14 (training) |
|---|---|---|---|
| the sum (sessions 21-22) | 0.371 | 0.533 | 0.275 |
| **the larger (adopted)** | **0.317** (the fit predicted 0.311) | **0.184** | 0.275 |

No training note has both, so the fit is unchanged; the Air's takes on the rules clear the score's rall. and are unchanged.
It moves only `--timing-rules` takes of pieces ending in a rall. Test
`test_the_scores_rall_and_the_final_ritardando_slow_the_end_once`.

## The divided slur (VN5d, 2026-12-02, twenty-third session)

Session 22's bowing plan took 0.54 of the soloist's Tchaikovsky directions: his long slur over bars 23-24 is divided at bar
24's downbeat (9 of 9 takes), and from bar 25 the plan ran in anti-phase. **Measured** (his bow's place per note, the motion
capture, medians over 9 takes): his undivided slurs take up to 0.90 of the bow (Tchaikovsky's stroke 3; the Bach's at most
0.68), the divided one would take 1.33 (min 1.11): he changes where a slur needs more than the bow. In the model a stroke
never runs out (`BOW_PLAN` slows it to fit 0.85).

**Built** (`bowing.py`, with `--bowing plan`):
- `divide_slurs`: a slur that would need more than `DIVIDE_NEED` 1.0 bow (between 0.90 and 1.11, provisional) at its
  notes' dynamics (`player.dynamics`' speed x each note's length / `BOW_LENGTH_M`) is divided at the downbeat inside it
  that best halves the need (again while a part needs more); a slur with no downbeat inside stays whole (the player slows
  it). On the soloist's Tchaikovsky at mf the model's speed map gives that slur 1.22 bows (at f 1.30, at p 0.91: not
  divided), every other slur 0.65 or less: the one cut is bar 24's downbeat, his;
- `INNER_DOWNBEAT` 1.0: a downbeat inside a stroke (a slur over the barline) taken up-bow costs as a stroke's downbeat
  does. The rule is the bar's first beat's, slurred or not: his hook at bar 25 (A5 | G#5 A5 A#5 both down) brings bar
  26's C#5, inside the slur A5 G#5 | C#5, on a down-bow.

| the soloist's Tchaikovsky directions | whole slurs | divided |
|---|---|---|
| session 22's plan (downbeats where a stroke starts) | 0.54 | 0.56 |
| with the downbeats inside strokes | 0.65 | **0.72** |

What is left: bar 27's second hook (A4 | G4 both down) and bar 28's downbeat F#4 he takes up-bow before a long down-bow
F#4. The Bach Allemanda's 0.92 is unchanged (no slur there crosses a barline or needs the bow). The Méditation and the Air
are unchanged too (no slur over a barline, none over the bow at their dynamics: same 45 / 123 strokes, 2 / 4 hooks): their
takes stand. The take's JSON lists `divided_slurs`. Test
`test_a_slur_longer_than_the_bow_is_divided_at_a_downbeat_as_the_soloist_divides_it`.

## The G5 slide flare (2026-12-02, twenty-third session; measured, nothing changed)

Session 22 left a burst for the ear: the Air with Elman's slides, bar 8's A5 -> C5 at 40.94 s, +10.3 dB in
`violin_ticks.py`' measure (the sound above 3 kHz per 2 ms over its ±50 ms median), the sliding stop at G5, the open G's
4th harmonic. The handoff's rule: a real violin's slide through G5 first.

**The reference** (`scripts/violin_glide_flare.py reference` -> `reports/violin/glide_flare/reference.json`): the
Philharmonia violinist's 21 arco glissandi, one measure on both (YIN pitch per 10 ms; the same HF excess, read along
every frame whose pitch moves faster than 4 st/s). Seven glides cross G5; the 23 gliding frames within ±30 c of it read
at most +2.9 dB, none over 6; each glide's largest anywhere 3.7-6.6 dB (all frames: p90 3.0, max 7.3). His glides are
slow (4-8 st/s at G5). His ordinary frames are noisier than the model's (p90 3.0 vs 1.8 dB), so the room and the mp3
don't hide bursts.

**The model** (same measure, `take`): its held G5s on the A string swing through 783 Hz with vibrato hundreds of times
without a burst (max 4.9 dB, the Air without slides); the flare is a slide's. **Probes** (`probe`: one slide on the A
string, 1 s notes at mp, seeds 1 / 2, slurred or a bow change at the arrival, with and without the slide; `probes*.json`):

| what varied | slides' largest burst | plain shifts' |
|---|---|---|
| A5 -> C5 through G5 / F5 -> C5 under it / C6 -> A5 above it / A5 -> D5 | 5.8-8.7 / 3.8-6.0 / 6.2-8.6 / 3.9-8.6 dB | 2.8-7.0 |
| the finger's width 8 / 12 / 16 mm (its spreading vector's wobble ±14 / ±1 / ±0.6 % per node) | 7.2-10.0 dB at every width | 2.8-5.0 |
| `SLIDE_LEAD` 0.3 / 0.5 / 0.7 (the slide's middle 48 ms after / at / 48 ms before the onset) | 3.5-5.8 / 5.8-8.7 / 4.6-6.4 dB, the peak with the slide's middle | |
| `SLIDE_S` 0.48 (half Elman's speed) | 3.4-6.3 dB | |
| `BOW_X_GLIDE_S` 0.15 / 0.25 (the bow's place following the sliding stop) | unchanged | |

So it isn't G5 (C6 -> A5 bursts as much; the bursts sit wherever the slide is fastest, at the nearest open-string
harmonic only by chance: 775 Hz, 965 Hz), nor the grid (the width), nor the bow's place, nor the press (session 22: 0.35
to 1.0 alike). It is the stop's own speed, worst when the new note's onset lands on the slide's fastest point: at Elman's
measured speed (25-75 % in 80 ms, ~45-60 st/s at the peak) a slide bursts 6-9 dB, at half of it 3.4-6.3 dB, about the
real glissandi's largest at their 4-8 st/s. Whether a real fast portamento bursts so is unmeasured: no recording here
has one with its top octaves (Elman's 78 keeps little above 4 kHz). Session 22's +10.3 dB was the planned fingering's
slide (the 4th finger guiding down five positions, the 2nd falling); the same slide on the note-by-note fingering's
repair (the 2nd the whole way, this session's Air audition) reads under +7 dB, and no slide in this session's takes reads
over +7.4. **Nothing changed.** Options (the user's): a slower slide (`SLIDE_S`, off Elman's measured speed); the
slide's middle off the onset (`SLIDE_LEAD` 0.3 or 0.7, -2 to -3 dB, but the slide then arrives early or late of
Elman's reading); a real fast portamento with its top octaves first (the CNSM soloist's Glazunov or Sibelius takes, his
motion capture saying where he slides; FAU's Kreisler 1916 Méditation is another 78).

## Mozart K. 219 bars 40-45 (VN5b, 2026-12-02, twenty-third session; waiting for the scan)

The CNSM soloist's third excerpt with a public-domain score, for a timing rule in a piece without slurred runs and a test of
the fingering planner and bowing plan. **The source:** IMSLP #00873, Mozarts Werke Serie XII Bd. 1 No. 5 (ed. Ernst
Rudorff, Breitkopf & Härtel 1877, pp. 113-44, public domain), the full score; the download sits behind IMSLP's disclaimer
page, which this session couldn't pass (the user fetches it). Not usable: the Toronto print collection (a catalogue entry),
the BSB's copy of the same volume (behind a bot check from the DDB), the DME / NMA scans (not public domain). **Ready:** the
soloist's 9 takes are tracked note by note (`reports/violin/vibrato_rules/notes.json`, excerpt "Mozart"): the Adagio entry,
G#5 A5 ... the held C#6 and E6, a G5 / F#5 trill, the long E5, the cadence to A4; `violin_rubato_cnsm.py`'s `EXCERPTS`
takes the typed score as its Bach and Tchaikovsky do, then `align`, `analyse`, `violin_fingering.py cnsm`,
`violin_bowing.py cnsm`.

## Winter's tremolo burst (2026-12-02, twenty-third session; closed)

The backlog's mid-stroke burst at 21.28 s (`articulations/takes/winter_tremolo`, +13.0 dB; also +10.9 at 21.12 s,
+10.4 at 21.35 s): a held G5 on the A string (1st finger, 9th position) in a measured tremolo at 11.7 strokes a second,
the bow at its stroke's peak speed (-0.35 m/s). The controls read sample by sample are smooth there: the force 0.47-0.48 N,
the speed a sine, the finger's vibrato ±1.7 mm about 185.5 mm (grid node 60 of the A string is at 185.6 mm), nothing
starting or stopping. The bursts come 0.16 s apart, one vibrato cycle. The same G5 held with vibrato at legato speeds (the
Air) never bursts, and the finger-width probes rule the node out for slides. **Re-rendered on today's instrument**
(`articulations/takes/winter_tremolo`, session 18's in `before_s23/`): Helmholtz 100 %, the largest +11.5 dB (was 13.0),
now at four places (2.35, 19.5, 20.9, 21.2 s), all mid-stroke. **Against the real violinist's tremolo**, the same
measure on the Philharmonia's 42 arco tremolo phrases (the frames within 40 dB of each file's loudest): 99th percentile
4.5-8.6 dB, largest 5.2-18.5 dB (his G5 ff 7.9 / 10.1); the model's Winter 8.1 / 13.6. **Closed:** a tremolo's strokes
burst so on a real violin too.

## The user's slide picks (VN5c, 2026-12-02, twenty-fourth session)

The user's pick from `reports/violin/slides/` (session 23's candidates): **Elman's eight places only** in the Méditation
(bars 3:3, 7:3, 11:3, 13:1, 14:1, 15:2, 17:5, 19:3), none of the seven others, **none of the Air's six**. Written into the
score as `PORTS` in `violin_meditation.py` (as the Air writes its `TRILLS`: `piece()` adds them with `score.with_marks`;
a `--slide` / `--no-slide` on the same note wins, `--slides none` plays none; `piece(ports=False)` the bare score, which
`violin_fingering.py`'s planner checks and session 23's mark test read); the take's JSON lists `score_ports`. The Air's
score is unchanged (no marks: its takes stand).

**Checked:** the Méditation rendered with the score's marks on session 23's settings (the note-by-note fingering, Elman's
timing rules without the random part, the bowing plan) is **bit for bit `meditation_slides_elman.wav`** (max |diff| 0), the
take the user picked from, so it was not kept twice. The 42.26 s burst (bar 12's B5 crossing, +9.3 dB) is gone: it came
only with the "others" take's bar 7:4 repair; `violin_ticks.py` on the Elman take reads nothing over +6.7 dB there
(44.23 s, -43 dB). **The user's call: marked slides are the default** (`--slides style`, as before, now plays the score's
eight). Tests `test_the_meditations_score_marks_the_users_picked_slides`.

## The slide's burst against a real violinist (2026-12-02, twenty-fourth session; closed, the user's call)

"The G5 slide flare" left one question: does a real fast portamento burst above 3 kHz as the model's (6-9 dB at Elman's
speed)? **The reference:** the CNSM soloist's Phase 1 takes of the Glazunov (9: three violins x 3) and the Sibelius (12),
checked first: 44.1 kHz, the sound on one channel (the other silent), the top octaves there (8-16 kHz at -19 dB re 1-2 kHz),
background 34-48 dB under the loudest 0.1 s.

**The measure** (`violin_glide_flare.py portamento [--takes STEM ...]` -> `reports/violin/glide_flare/
portamento_{reference,takes}.json`), one on both: at each change between connected notes (the soloist's tracked notes,
`reports/violin/vibrato_rules/notes.json`; a take's `note_times`) two semitones or more apart, the pitch by the harmonic
sum (`align.glide_track`, the tracker Elman's slides were read with) and its 25-75 % glide time; a slide takes 60 ms or more
(Elman's criterion), a plain change less; the HF excess (`violin_ticks`' measure) over a slide's 25-75 %, and within ±20 ms
of a plain change's onset. A first try with YIN frames was dropped: YIN loses the model's slides at their fast end (NaN or
an octave up for ~80 ms after the arrival). Checked on the model: no slide on `meditation_noslides` (its floor), 7 of the
eight on `meditation_slides_elman` (bar 14's +3 not), 4 of the Air's six, glides 72-91 ms (session 22's reading 69-83);
test `test_the_portamento_measure_tells_a_glide_from_a_jump` (a synthetic glide and jump).

| | slides | their speed over 25-75 % | HF excess over the slide | plain changes' excess |
|---|---|---|---|---|
| the soloist, Glazunov | 17 (of 158 leaps) | median 13 st/s, max 22 | median 7.2, p90 11.2, max 14.1 dB | median 4.4, p90 8.6 |
| the soloist, Sibelius | 12 (of 327) | median 12.5, max 22 | median 4.5, max 7.3 dB | median 2.4, p90 4.9 |
| the model, the Méditation (Elman's eight) | 7 | 30-60 | median 3.8, max 6.3 dB | median 2.5, p90 3.7 |
| the model, the Air's candidates | 4 | 40-60 | median 5.8, max 7.0 dB | median 2.3, p90 4.1 |

**Found:** the soloist slides only over seconds and thirds (all 29 slides 2-3 semitones); every leap of four or more (142
read) is a clean shift, 3-26 ms. So no recording here has a fast romantic portamento with its top octaves (Elman's and
Kreisler's 78s keep little above 4 kHz). But a real violinist's slides burst above 3 kHz as much as the model's or more,
2-3 dB over his own plain changes (the model's 1.3-3.5), at a third of the model's speed. **Closed, nothing changed** (the
user's call): the model's slide burst is within a real violin's.

## The bow's place along the stick (2026-12-02, twenty-fourth session; measured, nothing to build)

The handoff's guess was that the bow's place (frog to tip) is what makes a bowing plan's directions audible. **Measured
first.** Schoonderwaldt's thesis (2009, kth.diva-portal.org diva2:133385, now cached in
`cache/violin/sources/schoonderwaldt/`), its Fig. 2.19 read from the page: in full-bow whole notes at f / mf / pp the bow
force stays nearly constant along the stroke (f ~0.6-0.9 N, no fade toward the tip): the player compensates for the bow's
weight; his tilt rises toward the frog (and at pp). **The CNSM soloist** (`scripts/violin_bow_place.py cnsm` ->
`reports/violin/bow_place/cnsm.json`; Phase 1 takes, his place on the hair per 120 Hz frame, the audio 0.18 s behind the
markers as session 22 found: per take that lag runs to its search's ends on long notes): within held stretches of a note
(each note's mean removed, bow speed and bow-bridge distance regressed out), level and brightness (above 2 kHz re 0.4-1.25
kHz) against place: the slopes disagree in sign between excerpts (level per unit place +0.6 / -10.5 / -1.3 / +2.3 / -5.1 /
+2.1 dB, Scale / Bach / Tchaikovsky / Mozart / Glazunov / Sibelius; brightness +6.6 / -11.1 / -5.0 / -4.0 / -3.5 / +0.7),
over the ±0.15-0.27 of the hair a note spans. Split by the bow's direction they mostly flip sign (down-bows quieter and darker
toward the tip, up-bows toward the frog): a taper over each stroke's time (~0.5-1.5 dB over a note), not the place. His bow
changes at the frog and at the tip dip alike (-4.6 to -9.3 dB at both ends) and burst above 3 kHz within 1.5 dB.

**Nothing built:** a good player's sound doesn't change with the bow's place (he compensates the weight, tilts at the frog),
and the model, its contact fixed at the middle (`HAIR_PLACE_M`, the hair's stiffness E A (1 / x + 1 / (L - x)) there),
already sounds so; building the place's physics without the compensation would add a brightness change the player doesn't
have. Left as a note: the stroke's taper (a playing habit, small).

## The weak-tone noise, probed again (2026-12-02, twenty-fourth session; nothing adopted)

The user's ask: iron out the small timbre details if they will go. The real violinist's ponticello and harmonics are noisier
between their harmonics than his ordinary notes ("The bow's noise"); the model's are not. **Today's gap**
(`violin_articulations.py notes --kinds normal ponticello natural --seeds 1 2`, `violin_bownoise.py dirs`; the noise between
the harmonics re the same player's ordinary notes, per octave, medians over the pairs; `reports/violin/bownoise/s24_*.json`):

| | 250 | 500 | 1k | 2k | 4k Hz |
|---|---|---|---|---|---|
| ponticello, the violinist | +21.2 | +17.2 | +14.1 | +13.7 | +6.5 dB |
| ponticello, the model | +9.5 | +1.7 | -2.1 | -5.1 | -9.9 |
| with torsion (`violin.TORSION_ON`) | +8.5 | +1.9 | -1.3 | -4.2 | -7.0 |
| with the second polarization (`violin.VERTICAL_C` 0.2) | +9.2 | +1.8 | -2.3 | -4.9 | -9.7 |
| harmonics, the violinist | | | +11.7 | +12.2 | +2.6 |
| harmonics, the model | | -2.7 | +2.9 | +5.0 | +1.9 |
| with torsion | | -4.9 | -5.5 | -0.2 | -7.7 (12 of 24 pairs) |
| with the second polarization | | -3.0 | +2.8 | +5.4 | +1.9 |

The ribbon at 8 contact points (`violin.RIBBON_POINTS`) came out identical to 4: the string's grid already caps the 10 mm
ribbon below 4 points (`engine`: `min(max_points, width / (2 h) + 1)`), so a finer contact needs a finer string grid. None
of the three closes a 10-20 dB gap; with the bounce, the stick's and the hair's modes and the rosin's hiss ruled out before,
what remains is new physics (a finer grid with the hairs slipping apart, Pitteroff & Woodhouse's partial slipping), not
detail work. `RIBBON_POINTS` and `VERTICAL_C` stay as study options, off (every take bit for bit). **The tremolo's darkness**
lost its last lead (no tip effect in the soloist's sound, "The bow's place along the stick"); **spiccato's landing** stays
parked (the user's, session 18). All three go to the last pass.

## The command line's defaults (2026-12-02, twenty-fourth session; the user's)

`violin_meditation.py` and `violin_air.py` now default to what the takes the user liked used: Elman's timing rules
(`--timing-rules elman_1919`; the Méditation without the random part, `--timing-noise none`; the Air with white jitter, as
`air_rules_white`), the bowing plan (`--bowing plan`), the note-by-note fingering and the score's slides (as before); the
Méditation's default bars 3-21 (was 3-15). `--timing-rules none` is the phrase arch, `--bowing none` start down and
alternate. The module's `BOWING` stays False: the other pieces' scripts (Bach, Vivaldi, the double stops) calling `play`
keep their own bowing.

## Mozart K. 219 and Kreisler's Méditation (2026-12-02, twenty-fourth session; waiting)

**K. 219:** IMSLP #00873 wasn't in `cache/violin/sources/cnsm_scores/` (nor in main's cache or Downloads); skipped this
session (the user's call). **Kreisler 1916** (FAU rsa.fau.edu/album/5383, Victor 74182, one track): the album page names
the player's track list `sites/all/modules/rsa_player/json_tracks.php?rsa_id=5383&rsa_type=album`; fetching it by script
was refused here (the site's player is for listening in a browser), so the user fetches the audio. Then: `violin_elman.py
align` on it as on Elman (the transfer's speed from its tuning), `slides`, and the two players' places compared before any
rule.

## Gaps (2026-11-30)

**Playing techniques not modelled:**
- **Pizzicato:** built (right and left hand, "Pizzicato" above), the score's "pizz." / "arco" and "+" flags, the
  pull-off since session 12; open: stopped notes high on the E string ring x 1.5-2.3 the medians of Iowa's takes (one take
  per note scatters x 2-5); a stop fitted to them, `FINGER_E_FIT`, is an option, not adopted: its radiation refit moves the
  whole law ("The afterlength damped, and the E string's stop"); the pluck's direction; the plucked level ~10 dB under the
  bowed one relative to the Philharmonia violinist's and Iowa's (`PIZZ_FORCE` x 3 since session 17: "The takes' pizzicato").
  The after-ring is as strong as Fletcher & Sanders' ("The after-ring, read again"); it decays at the open string's
  own rate where their one example falls ~3x faster.
- **Double stops and chords:** built in session 12 ("Double stops and chords": adjacent strings, pure tuning
  over the lowest, a flat finger for fifths, three and four notes rolled 2 + 2); open: pure tuning by ear for
  stopped pairs (-11 to +7 c), the open strings in pure fifths, Bach's chords from a score (a held note keeps its finger
  since session 13; chord shifts slide since session 14; a chord's lower voice settles slower at a bow change than alone).
- **Off-the-string strokes:** spiccato built in session 13 ("Off-the-string strokes": the bow's vertical
  motion, one caught bounce per note); ricochet since session 14 (the bow thrown and left to bounce); open: the landing's
  two-slips-a-period phase (the violinist's odd / even dip 12.4 dB, the model's 4.4: not the hairs landing one by one, nor the
  landing's speed, turn, force or the hair's mass, "Spiccato's landing"), its colour; since session 16 flying staccato,
  a ricochet arpeggio and Bach's Preludio in spiccato ("Off-the-string strokes in a piece"), none with a reference; since session
  17 the bow turns at the landing (`SPICC_LAG_DEG` -153) and the bow's distance is ruled out for the two-slip phase ("Spiccato's
  landing, the bow's distance"); the Preludio's three-string bariolage ("The three-string bariolage"); since session 18 the old
  corner and the rosin's heat in flight ruled out too, the landing parked (the user's call: "Spiccato's landing, the old corner and
  the friction").
- **Expression:** a note's dynamic moves within it and the phrases breathe (rubato) since session 9 ("Legato, the
  dynamic and rubato"); since session 19 a recording's own timing and vibrato per note (Elman's 1919 Méditation: "Elman's
  timing", "Elman's vibrato"); his slides are measured, not played ("Elman's slides": they need the score's fingerings).
- **Tremolo, trills, staccato, martelé, accents:** read from the score since session 10 ("Articulations from
  notation"); staccato's stop since session 11 slows over 100 ms ("Staccato's shoulder"); the tremolo is brighter than
  the violinist's (neither the tip nor the bow's place darkens it in the model: "The tremolo's darker tone").
- **Harmonics, sul ponticello / sul tasto / flautando, the mute:** built in session 11 ("Articulations, the rest:
  timbre"); the real bow's noise where the tone is weak or irregular (harmonics +5-7 dB, ponticello +11 dB between the
  harmonics) is missing (not the bounce, not the stick's modes, not the hair's own modes: none is driven hard enough by
  the string, "The stick's modes", "The hair's longitudinal modes"); the mute is on or off for a whole take; col legno (the stick's wood) needs its own contact.
- **Expressive portamento and fingering from the score:** shifts are the player's own choice
  (it stays low); a string indication per note (`sul:A`) is read since session 16, the score's fingerings aren't.

**Physics:**
- The E string's high positions at forte (the climax) and G4 on the D string multiple-slipped
  until the thermal contact's hair moved ("Soft playing"): now Helmholtz in both seeds.
- One transverse polarization by default (the second built as an option, `vertical`, not
  adopted: no measured vertical admittance); the bridge moves only horizontally.
- How a fingertip terminates a stopped string: one lossy end, its stiffness fitted to S08 Table VI ("The finger's
  termination"); Iowa's pizzicato would take it ~1.5 x softer. The afterlength (finger to nut) is undamped and an 8 mm
  clamp leaks 9-15 % of 6-8 kHz into it; behind FINGER nothing returns that can be heard (session 15).
- The bowed pitch sits ~10 c under Iowa's relative to the plucked string: the thermal friction's ("The bowed pitch's offset");
  no sourced parameter of the law moves it ("The thermal law's hysteresis").
- The sound is an omnidirectional sum at 1 m, anechoic: a violin's radiation above ~1 kHz is
  strongly directional, and its sound is heard in a room (the Room view, the virtual head).
- The bow's position along the stick (frog to tip: hair stiffness, bow weight) is fixed at the
  middle; no noise of the bow landing, the finger's squeak on shifts, or string types / age.

**The player and expression** (VN5 and VN6 in "Milestones"):
- Vibrato: rules since session 20 (VN5a, "Vibrato rules": one level per style, shaped by the hand, Elman's dynamic, open-pitch
  notes stopped where a violinist would); open: the phrase-end bloom and the period factor rest on one player each, notes
  under 0.24 s can't be read (the passagework rule is provisional), the expressive "white" note (Elman's bar 17 D5) has no rule.
- Fingering (VN5c, session 22): the table fixed, a planner fitted on one modern soloist (two excerpts), Elman's slide
  shape at its shifts; since session 23 the score's `port` / `noport` marks place slides by ear; open: where a
  romantic player slides (five slides on one recording can't say: Kreisler's 1916 record is a second, "The G5 slide
  flare"), the score's fingerings (none of the sources print any), the Tchaikovsky's 86 % ceiling (G-string colour);
  a real violinist's slides burst above 3 kHz as the model's do ("The slide's burst against a real violinist"), but no
  recording here has a fast romantic portamento with its top octaves.
- From MIDI only velocity; no controls for bow force, speed or position, vibrato depth / rate per
  note, or aftertouch; slurs only from a score script (MIDI has none).
- Rubato and phrasing: since session 21 timing rules (VN5b, "Timing rules": a slurred run's landing, rall., louder is
  faster, the final ritardando, a measured random part), an option until the user's A/B; open: the rules move few notes of
  a piece without slurred runs (the Air), bar 20's double ending (rall. + final), the phrase level beyond the rall. (Elman's
  fast climax is only "louder is faster"), breaths at group ends (neither player's groups show one).
- Bowing (VN5d, session 22): directions planned and followed, but the bow's place along the stick is fixed at its middle,
  so frog and tip, a down-bow's natural decay and a hook's stop aren't heard (session 24: a good player's sound doesn't
  change with the place either, "The bow's place along the stick"); a slur longer than the bow is divided
  at a downbeat since session 23 ("The divided slur"; one division to fit on), the soloist's second hook and his up-bow
  downbeat in bar 28 aren't planned.

**Speed:** ~5x slower than real time in Python: offline only; playing it live needs the
circuitsim port the other keyed instruments have (a keyed medium).

## Takes (2026-12-02, twenty-third session)

In `reports/violin/slides/` (README the listening guide with every slide's bar:n and times; `slides.md` by
`scripts/violin_slide_guide.py`), at the fixed playback level, Elman's timing rules, the bowing plan, the note-by-note
fingering:

| take | slides | Helmholtz / settled 90 ms | largest burst above 3 kHz |
|---|---|---|---|
| `meditation_noslides` | none (bar 20's C#4 5.6 s, was 11.0) | 99 / 93 % | +8.0 dB (the last note's lift, -53 dB) |
| `meditation_slides_elman` | Elman's eight places (`--slide elman`) | 96 / 87 % | +7.3 dB (bar 15's slide) |
| `meditation_slides_others` | the seven other candidates | 96 / 91 % | +9.3 dB at 42.26 s: bar 12's B5 crossing (not a slide; the fingering bar 7's repair left) |
| `air_slides_candidates` | the Air's six | 94 / 91 % | +7.2 dB |

Every slide reads +2.0 to +7.3 dB within itself (session 22's Air flare +10.3). `before_fix/` holds the first renders
(bar 20 summed, bar 16:3 lost to the next repair); `articulations/takes/winter_tremolo` re-rendered (session 18's in
`before_s23/`). Listen for: which slides to keep (the user's pick becomes `port` marks), the 42.26 s crossing, the new
bar 20.

## Takes (2026-12-02, twenty-fourth session)

The Méditation with the score's slides is `reports/violin/slides/meditation_slides_elman.wav` (bit for bit the render from the
score's `PORTS`). The handoff's stale takes (session 17's instrument) re-rendered on today's, at the fixed playback level, each
folder's old takes in `before_s24/`:

| takes | before (session 17) | now |
|---|---|---|
| `doublestops/takes/cadence` | Helmholtz 100 %, settled 90 ms 14 % | 100 %, **57 %** |
| `doublestops/takes/winter_tremolo_double` | voices' strokes Helmholtz 0.968 | 0.918 (seed 2: 0.919) |
| `spiccato/takes/*` (7) | staccato 2 a beat 37 % / 63 % settled | **59 % / 85 %**; the others as before (the whole-note judge reads off-the-string strokes as not Helmholtz: they are judged by the odd / even dip, "Off-the-string strokes") |
| `pizz/listen/*` | | single notes 0.4-1.4 dB rms of Iowa's same notes |

**Winter's double-stop tremolo, the -5 points** (two seeds agree): its E voices read 0.86-0.87 (session 17: 0.96). One change at a
time, every string pressed as the A (`STRING_FORCE` before session 18; `reports/violin/doublestops/s24_force1_seed{1,2}/`):
the E voices 0.92-0.93, but the D voices (a chord now fingered on D / A since session 22's finger table: the C5 / F5 at 24.26 s, on A / E before)
0.58-0.67, the total 0.90-0.92 alike. So session 18's per-string force trades the E's share for the D's; neither gives back
0.968, the rest is the new fingering. Nothing changed (no reference for a double-stop tremolo's per-stroke share; Winter's
tremolo bursts were closed against the Philharmonia violinist's in session 23).

Listen for: the cadence's chords (attacks settle faster now), the spiccato and staccato sets against `before_s24/`, the pizz
phrase and open strings (unchanged physics since session 17's pluck fixes: a check that nothing drifted).

**The user's verdict (2026-12-02):** the double stops, spiccato and staccato "all sound better".

After the commit (`e0e8abb`): the Air on the new defaults, `reports/violin/air/air_defaults.wav` (Elman's timing rules with
white jitter, the bowing plan, the note-by-note fingering, no slides): 96 % Helmholtz, 92 % settled within 90 ms, nothing over
+6.7 dB above 3 kHz; A/B with `air_rules_white.wav` (session 21's, alternating bows, an older instrument). The Méditation on its
defaults is `reports/violin/slides/meditation_slides_elman.wav` (the same settings).

## Status

2026-11-30, nine sessions in the worktree `violin`: the engine, player, measured bodies (VN2) with their radiation
fitted to the Stoppani's recordings through each note's own bridge force at the scales' dynamic (f), the player's
measured variation (VN3, part), the bow's contact (VN4), soft playing, the strings at their sourced losses (session
8), pizzicato by either hand, and since session 9 the stopping finger fitted to S08's open / stopped D ("The finger's
termination"); tests `tests/test_violin_{engine,body,variation,contact,soft,anchor,pizz,finger,phrasing}.py` (68). The
Méditation 96-98 % Helmholtz, 91-95 % of its notes settled within 90 ms (professional players 80-90 %): the crossing
transients are closed as a real player's. Pizz decays x 1.12 Iowa's on open strings, x 1.54 stopped. Open, the user's
call: the listening (the Méditation with B5 in bars 4 / 12, the careful left hand, legato bow changes, dynamics
within notes and rubato: `reports/violin/repertoire/`, A/B `before_legato/`); the open strings' sympathy; the measured crossing
time (0.22 s); the listener in a room ("The listener"); the gaps above. Session 10 (2026-12-01): articulations from
notation, tremolo, trills, staccato, martelé and accents measured on the Philharmonia violinist and built ("Articulations
from notation"; tests 9 more, 77), takes of Vivaldi's Winter (`reports/violin/articulations/takes/`); next: harmonics, sul
ponticello / sul tasto / flautando, the mute, then item 2. Session 11 (2026-12-01): the rest of item 1, each measured first on the violinist
(`violin_articulations.py colour`): natural and artificial harmonics (a 1 N s/m touch at the node, the bow on the
segment; 97 / 100 % speak, centroid x 0.88 / x 0.80 vs his x 0.86 / x 0.80), sul tasto (62 mm: x 1.03 vs x 1.00), sul
ponticello (8 mm, force x 2: x 1.47 vs x 1.76), flautando (provisional), the mute (a 1.3 g mass on a 1.1 kHz clip: the
1.25-2.5 kHz dip and the top's recovery, 2.1 dB rms), staccato's rounded shoulder (envelope error 5.2 -> 3.5 dB); the
tremolo's darkness not found; item 2's after-ring is *weaker* than Fletcher & Sanders' (D on G -28.5 vs -17 dB at 0.5
s), not too long ("Articulations, the rest: timbre"; tests 8 more, 85; the radiation's refit unchanged to every digit);
takes `reports/violin/timbre/takes/`. Next: item 2's rest (the weak after-ring's coupling, the pull-off pizz), then item 3
(double stops).

Session 12 (2026-12-01), docs/VIOLIN_HANDOFF.md items 1-3, each measured first: **the after-ring read again** (Fletcher & Sanders' Fig. 15 re-read from the paper: their 17 dB is ~0.25 s after the bow stops, not 0.5 s; with the stop in tune the model's open D reaches its Q-limited sympathetic amplitude, -8 to -25 dB at 0.25 s over +-6 c around their -17, and the resting bow's ending matches their control's ~350 dB/s; session 11's -28.5 dB was its seed's intonation; the decay after the stop, 21-26 dB/s against their one example's ~65, left as is); **the pull-off** (built; within 0.7-2.2 dB rms of the plucked string's theory); **Iowa's stopped high pizz** (the excess is the E string's alone, x 2.4-3.2 from G#5 up: a softer stop on the thin E, an option); **the bow's noise** (measured per octave: the violinist's weak-tone techniques add +10-25 dB low-mid noise, a soft tone doesn't; Iowa's floor is its room, so VN4's hiss level fitted a room; two fluctuation laws ruled out; `ROSIN_NOISE` 0.03 an option); **double stops and chords** (built: every voice Helmholtz in eleven held pairs, Winter bars 47-56 with both voices 90 % of tremolo strokes Helmholtz, a rolled cadence; the model's bowed pitch found 8-19 c flat at mf, within Iowa's scatter). Tests 90 (`test_violin_sympathy.py`, `test_violin_chords.py`). Takes `reports/violin/doublestops/takes/`. Next: item 4 (off-the-string strokes), or the options above.

Session 13 (2026-12-01): the user's calls on session 12's options first (the hiss to 0.03, a softer E stop built, pure
tuning deferred, the bowed pitch measured only). **Off-the-string strokes** ("Off-the-string strokes"): the Philharmonia
spiccato measured against the same violinist's staccato (the tail +4.8 dB, the landing ~6 dB noisier), the bouncing bow
built from Askenfelt & Guettler, Guettler's bow and Demoucron's forces (the bounce within 1-2 Hz of their Fig. 2, the
contact 40-60 ms, the place on the bow by the note rate), the model's tail +4.2 dB over its staccato, its landing 3-6 dB
too clean; the weak-tone noise can't be the bounce (its sidebands stay by the harmonics). **The bowed pitch** measured
bowed against plucked: Iowa +3 c, the model -7 c, the force dependence alike (not changed). **The E stop** tried and left off
(a soft stop transmits into the undamped afterlength). **Held notes keep their finger** across chords (Winter's changes 7 ->
2). **The hiss at 0.03** with the radiation refit (x 6.571 ^0.744, 3.38 dB) and S08 rechecked. Tests 94
(`test_violin_spiccato.py`; the trill test on three seeds). Takes `reports/violin/spiccato/takes/`,
`reports/violin/doublestops/takes/` (re-rendered: the hiss, the held fingers). Next: item 2's rest (chords' attacks, the
long chord, a staccato passage), then the options.

Session 14 (2026-12-01): the user's calls on session 13's options first (the afterlength damped and the soft E stop after
items 1-2, the hairs landing one by one inside item 2, the stick modes after 1-2, the bowed pitch studied only). **Double stops'
leftovers** (that section): chords' attacks were mostly the measure (voices now timed from their own arrival: from rest as their
notes alone; at a bow change the lower voice slower); chord shifts slide their fingers (`CHORD_GUIDED`: no open-string gaps;
Winter's tremolo double stops 90 -> 97 %); the long chord no longer multiple-slips; `settle_time` read low notes pessimistically
(fixed); Winter's portato bars 19-22 rendered, its fast stopped notes' bow-change transients measured within the Philharmonia
violinist's détaché (`violin_detache.py`). **Off-the-string strokes, the rest:** two bugs (the spiccato judge's unbound `t1`;
takes bouncing on a 1 N string), spiccato judged over its force's peak half, its landing's missing two-slip phase found by the
odd / even dip (12.8 vs 3.8 dB), the hairs landing one by one tried (cleaner: off), ricochet built against Guettler & Askenfelt.
Tests 99. Not reached (the context ran out): the afterlength damped and the soft E stop, the stick modes, the bowed pitch study.
Takes: `reports/violin/doublestops/takes/` (A/B `before_session14/`), `reports/violin/articulations/takes/winter_portato*`,
`reports/violin/spiccato/takes/` (A/B `before_session14/`: session 13's stale renders).

Session 15 (2026-12-01): the user's four calls of session 14, in order. **The afterlength damped** matters only behind a soft
stop (FINGER passes ~0.01 %); session 13's single-take reference for the E's decays was replaced by the medians of all Iowa's
takes, to which one stop fits (5e4 N/m, 15 kg/s: the fundamentals x 0.53-1.30 Iowa's, was x 0.88-2.07), but its radiation refit
moves the whole law (x 8.18 ^0.895; the held-out Iowa 4.97 -> 5.98 dB): an option, `FINGER_E_FIT`, the instrument unchanged.
**Spiccato's landing:** the odd / even dip now in `violin_spiccato.py`; Guettler's own account read (the turn on the string is the
clean pattern); the landing's speed, turn, force and the hair's mass leave the share of notes dipping over 10 dB at 20-35 % against
the violinist's 64 %; nothing changed. **The stick's modes:** an open-loop modulation of 30 % through Askenfelt & Guettler's
pivoted modes would give the violinist's weak-tone noise, but the string driving the stick (`engine.Stick`) reaches 0.1-0.3 %
before its loop goes unstable, alike in weak and ordinary tones: ruled out. **The bowed pitch:** the ~10 c offset is the thermal
friction (both friction-curve bows sit on Iowa's +2-4 c). Tests 103 (`test_violin_stick.py`, 2 in `test_violin_finger.py`).
Takes: `reports/violin/pizz/listen/e_stop/`; the stick's open-loop notes `reports/violin/bownoise/stick/`; spiccato variants
`reports/violin/spiccato/s15_*/`. No instrument change, so the Méditation take 2 stays the reference.

Session 16 (2026-12-01): the user's calls on session 15's options (the E stop stays off, the thermal law studied, spiccato's
turn kept at 53 degrees, the hair's modes tried) and on the handoff's others (`CHORD_BETA_ON`, `PORTATO_MIN_SPEED`, the takes'
pizz pull, `CROSS_S`), then item 1. **The thermal law's hysteresis:** the contact's size and the hair's speed move the bowed
pitch ~1 c; only a 10 K fall (W03's rosin: 40 K) removes the offset, by freezing mu at 0.35: no sourced parameter left. **The
hair's modes:** the open loop could make the weak-tone noise, the string drives the hair 1-3 % of the bow's speed (needed ~30
%): ruled out, off. **Item 1:** Bach's Preludio from Mutopia (`violin_bach.py`; the opening in spiccato and détaché, the
bariolage in spiccato with the new `sul:X` string marks), flying staccato (spiccato under a slur keeps its direction) and a
ricochet arpeggio across the strings; no reference has these strokes at these rates (judged by ear). **The options, measured:**
the measured crossing (`CROSS_S` 0.22 centred: the motion capture shows crossings don't speed up with the tempo) is neutral to
slightly better on the Méditation (settled 89 -> 93 %); chords' beta on the lower voice helps both voices a little; a louré
(`PORTATO_MIN_SPEED` 0.75-0.85) lands inside the violinist's legato / tenuto bracket, but every portato reads 56-59 %
Helmholtz (open); the takes' plucks let go 19-47 ms early (fixed), and the plucked level is ~10 dB low against two references (an
option). Tests 108 (`test_violin_hair.py`). Takes: `reports/violin/bach/`, `reports/violin/spiccato/takes/{flying_staccato,
ricochet_arpeggio}_4per_beat.wav`, the A/B sets in each section above.

Session 17 (2026-12-01): the user's calls ("The user's calls on session 16's options"): the measured crossing, chords' beta on the
lower voice, the louré (0.8), the pluck x 3 and the turn at the landing (-153) adopted; the E stop off, pure tuning deferred. **The
louré's 56-59 %** was the judge (a dotted note judged as a staccato inside its change transient): judged as legato, 89 %, its dip
-6.7 dB mid-bracket; a louré's trill now runs to its end (`sounding_end`'s `strokes`). **The measured crossing on two seeds** is
neutral on the Méditation (seed 1 settled 91 -> 81 %, seed 2 89 -> 93 %). **The three-string bariolage** (bars 17-28, strings from a
violinist's account): two player faults fixed, an open string under a string mark no longer pulls the hand to first position
(shifts 14 -> 3 of 144, 19 -> 3 of 48 in bars 13-16) and a crossing fits between short notes (`CROSS_FIT`: the outer strings
had 39 % of the force); détaché 77 % Helmholtz, 88 % settled. **Spiccato's landing:** the bow's distance ruled out (a 4x minimum
force doesn't double-slip the landing). Radiation and S08 unchanged by construction. Tests 111 (3 new in
`test_violin_articulations.py`). Takes: "Takes (2026-12-01, seventeenth session)".

Session 18 (2026-12-01): the user's verdict on session 17's takes: only the portato's "rhythmic ticks, not natural". **The louré's
ticks** were the player's bow jumping along the string at each note change (its place beta times a speaking length that steps at
the onset: up to 1 cm in one sample), heard where the louré's last dot had stopped the bow, and the dynamic dropping to pp's at a
note before a rest; both fixed (`BOW_X_GLIDE_S`, `DYN_HOLD`): no tick left in any take but the last note's lift. **Spiccato's
landing** parked (the user's call): the old corner (scaled 0-4x, reversed) and the rosin's heat in flight ruled out open loop; only
the thermal friction moves the dip. **The bariolage's D-string bass** was under its minimum bow force at the A's force; each string
pressed by its wave impedance re the A (`STRING_FORCE` "z0", the user's call) with the radiation refit (x 6.633 ^0.748; held-out
Iowa 4.97 -> 4.93 dB): the Méditation 100 % Helmholtz on both seeds, the détaché Preludio 79-85 %, settled 96-97 %. Tests 113 (2 in
`test_violin_phrasing.py`). Takes: "Takes (2026-12-01, eighteenth session)".

Session 19 (2026-12-02): the user's verdict on session 18's takes: fine, no new defects; `FINGER_E_FIT` stays off, pure tuning
deferred. Item 1, expression, from a real recording: **Elman's 1919 Méditation** (Victor 6100, public domain) aligned note by note
to bars 3-15 by a harmonic-comb Viterbi (`varimu/violin/align.py`, `scripts/violin_elman.py`), the transfer's +51 c taken as its
speed; his timing (44.6 s against the arch's 56.6; bars -10 to +70 %) played through `score.Piece.timing` (93-98 % Helmholtz,
89 % settled); **his vibrato** (6.67 Hz, +-34 c, from the note's start; the player's 6.05 Hz, +-15.7 c) per note as an option
(`perform(vibrato_notes=)`; the takes sound 6.6-6.8 Hz, +-35 c); **his slides** measured (five of 0.2-0.27 s, the model none):
they need the score's fingerings. Found: bar 5's A5 "raucous" was the judge (fixed); the backlog's burst is bar 11's first F#5.
Tests 116 (`test_violin_expression.py`). Takes: "Takes (2026-12-02, nineteenth session)".
Its second round (the user's listening; sessions 2-19 committed, `bca9467`): bar 4's D6 "missing" was the aligner's (the piano's
D5 under it; an octave test, "Bar 4's D6"); the vibrato "too intense, constant, sinusoidal" measured cycle by cycle on Elman and
rebuilt as his hand (none while the hand shifts, grown in from its arrival, narrowed at the end, each cycle's period and swing its
own; `--vibrato-depth` for its intensity: "Elman's vibrato, as a hand"). Tests 118. Takes: "Takes (2026-12-02, nineteenth session,
second round)".

Session 20 (2026-12-02): the user's calls first (Elman's timing stays an option until VN5b; the score-tempo vibrato replaced by
rules). **VN5a, vibrato rules** ("Vibrato rules"): a per-note measure that reads from one cycle (a sine per 0.3 s window on the
harmonic-sum pitch curve; the old extent read Elman ~25 % high), a second player (the CNSM motion-capture soloist, five excerpts,
notes found by pitch), a forward model of the hand through which the rules are fitted; Elman is one level shaped by the hand
(2.6 dB rms per note) and wider at louder dynamics (held-out bars 15-21 2.67 dB), the soloist narrower (9 c), blooming on phrase
ends and lighter in Bach; passagework narrowing is the hand's growth on short notes. Long or slurred notes at an open string's
pitch are stopped. The rules are every repertoire take's default vibrato (Elman's style at 0.69, the user's intensity).
Checked: on his timing as close to Elman note by note as his per-note copy; held out, the level on both seeds. Bars 15-21 of the
Méditation transcribed (checked on Elman: bar 17 opens on D5), Elman aligned through bar 21; the Bach Air (Mutopia 242) played
with the rules alone. Tests 124 (`test_violin_vibrato_rules.py`). Takes: "Takes (2026-12-02, twentieth session)". Not reached:
VN5b-d.

Session 21 (2026-12-02): VN5b, timing rules ("Timing rules"). Elman's timing decomposed (69 % note level); the KTH rules read
from Friberg 1991's pages and Friberg & Sundberg 1999's model: at their defaults they don't move Elman's held-out bars, and
fitted they reverse sign; what holds out is a slurred run's landing (his last note x 1.71), the score's rall. and louder is
faster (held out 0.311 log rms against the arch's 0.422). The CNSM soloist's five excerpts identified (Mozart K. 219, Glazunov,
Sibelius, Bach BWV 1004's Allemanda, Tchaikovsky Op. 35); the last two aligned take by take from Mutopia's scores with a new
duration-aware aligner (`align.align_durations`, checked against the note tracker): he repeats his timing (split-half r 0.97),
his random part is ~8 % per note, near white in the IOIs and 1/f in the onsets; his slurred runs land too (by rushing their
body), his unslurred groups don't. The Méditation on Elman's rules: held out 0.379 / r 0.58 against the arch take's 0.432 /
0.02. The Air in four versions (arch, rules, rules + measured variation, rules + white jitter). Tests 131
(`test_violin_timing_rules.py`). Takes: "Takes (2026-12-02, twenty-first session)". Not reached: VN5c-d.

Session 22 (2026-12-02): VN5c and VN5d ("The finger table", "Fingering", "Expressive slides", "Bowing", "Bar 11's first
F#5"). The finger table was a finger high for a major third above the first finger (bar 5's back-and-forth fourth): fixed,
with the radiation refit it needs (the resting finger's place moves the bridge force 0.1-7 dB; x 6.374 ^0.731, held-out Iowa
4.87 dB, adopted); S08 identical. The CNSM motion capture gives the soloist's string and bow direction per note (its audio
0.18 s behind its markers); a phrase fingering planner fitted on his Tchaikovsky holds out 0.81 of his Bach's strings (the
note-by-note player 0.67). Elman's slides built as a shape at the plan's same-string shifts (the takes read 72 / 75 ms median,
his 69-93), but no weight predicts where he slides. A bowing plan takes 0.92 of the soloist's Bach directions (start down and
alternate 0.06), inaudible while the bow's place on the stick is fixed; no speed law by stroke length transfers between his
two excerpts; `BOW_PLAN` 0.85 confirmed. Two old bugs fixed in every take: a shift down a string slid the guide into fingers
left pressed (the planned takes diverged), and a softer note ramped from the louder note's raw level (bar 11's burst). Found,
left for the ear: a slide through G5 at full bow flares (the open G's 4th harmonic). Tests 137 (`test_violin_fingering.py`).
Takes: "Takes (2026-12-02, twenty-second session)". Options, the user's call: `--fingering`, `--bowing plan`, and VN5b's
`--timing-rules` as defaults.

Session 23 (2026-12-02, the user away, every call this session's): **slides from the score** ("Slides from the score": a
note's `port` / `noport`, a passage's `Piece.slides`, `--slides style | all | none`, `--slide BAR:N | elman`, `--no-slide`;
a `port` note reached by a shift on one string, the note-by-note fingering repaired around it, the hand moving the
interval's way and most of it); **the G5 slide flare** measured ("The G5 slide flare": not G5 but the stop's speed, the
real glissandi too slow to compare; nothing changed, options listed); **bar 20's double ending** fixed (the rall. and the
final ritardando one slowing: held out 0.371 -> 0.317); **the divided slur** and downbeats inside slurs in the bowing plan
(the soloist's Tchaikovsky 0.54 -> 0.72; the Méditation and the Air unchanged); Winter's tremolo burst closed
(re-rendered, within the Philharmonia violinist's tremolo); **Mozart K. 219** waiting for IMSLP #00873 (the user fetches it). Tests 141
(`test_violin_fingering.py` 9, `test_violin_timing_rules.py` 8). Takes: "Takes (2026-12-02, twenty-third session)".

Session 24 (2026-12-02): the user's slide picks first: **Elman's eight slides only**, written as the Méditation's `PORTS` (the
render from the score bit for bit `meditation_slides_elman.wav`; the 42.26 s crossing gone with the other candidates' repair),
**the score's marks the default** (the user's call); the Air keeps none ("The user's slide picks"). **The slide's burst** measured
on the CNSM soloist's Glazunov and Sibelius takes with one harmonic-sum measure on both (`violin_glide_flare.py portamento`): he
slides only over seconds and thirds, slower than the model, and his slides burst above 3 kHz as much or more (median 4.5-7.2 dB,
up to 14), so the model's is within a real violin's: **closed, nothing changed** (the user's call; "The slide's burst against a
real violinist"). K. 219 skipped (the scan wasn't there, the user's call); Kreisler's audio can't be fetched by script here (the
user fetches it: "Mozart K. 219 and Kreisler's Méditation"). The stale double stops', spiccato and pizz takes re-rendered; Winter's
double-stop tremolo's E voices -10 points traced to session 18's per-string force against session 22's fingering, nothing changed
("Takes (2026-12-02, twenty-fourth session)"). Tests 143 (2 in `test_violin_fingering.py`).
After the commit (`e0e8abb`, the user's OK), the user's last round: **the bow's place** measured on Schoonderwaldt's force
traces and the CNSM soloist's sound: no place effect a good player lets through (a stroke's taper in time instead), nothing to
build ("The bow's place along the stick"); **the weak-tone noise** probed with torsion, the second polarization and a finer
ribbon: none closes its 10-20 dB ("The weak-tone noise, probed again"); **the defaults** set to the user's ("The command
line's defaults"). The user's verdict: the violin is complete enough; the rest is a last pass once more instruments are done.
Merged into main the same day (`193d7d9`, the user's word); the worktree and its branch removed.
