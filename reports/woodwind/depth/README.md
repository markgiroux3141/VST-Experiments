# The clarinet taken apart: D0-D3 (2026-12-03)

docs/CLARINET_DEPTH_PLAN.md's first rungs. Code: `varimu/woodwind/depth/` (`theory`, `reed`,
`measures`), `scripts/clarinet_depth.py d0|d1|d2|d3`, tests `tests/test_clarinet_depth.py`. Nothing
in `air.py`, `clarinet.py` or the Rust loop changed; experiments set `air`'s constants inside
context managers. Every WAV here is dry, 48 kHz, at -20 LUFS.

## Listening (short, isolating; ~5-8 s each)

| File | What it is | Listen for |
|---|---|---|
| `d2/reed_alone_main.wav` | the main reed alone, no tube: the mouth at 0.5 p_M, the mouthpiece's pressure a 147 Hz sine rising over 4 s until the reed beats; the sound is its flow's derivative (what the reed injects) | a sine that grows a buzz: the reed's nonlinearity alone (the slit's sqrt, then the lay's closure, the last second) |
| `d2/reed_alone_old.wav`, `_bare.wav` | the same with the reed of before (2500 Hz, q_r 0.38) and a bare reed (q_r 0.05) | nearly the same: at 147 Hz all three are far below their resonance (the reed's dynamics only colour what it injects near 1.6-2.5 kHz) |
| `d3/cylinder_swell_main_viscothermal.wav` | the main reed on a plain 0.57 m cylinder (no holes, no mouthpiece, open end), a slow swell gamma 0.25 -> 0.75 -> 0.25 over 8 s, the radiated sound | the note appearing from nothing (direct onset), getting reedy as it starts beating, fading back to nothing at the same place |
| `d3/cylinder_swell_measured_pm_viscothermal.wav` | the same with a measured reed's p_M / H0 (6.03 kPa, 0.41 mm) | the same shape (in gamma the reeds agree; in pascals this one needs 1.5 x the breath) |
| `d3/cylinder_swell_old_viscothermal.wav` | the old reed (q_r 0.38) | the same on real walls |
| `d3/cylinder_swell_old_raman.wav` | the old reed with the walls' losses frequency-independent (the harmonics' resonances 1.6-1.9 x sharper) | **squeaks**: it climbs onto a regime near its own resonance instead of the note |
| `d3/cylinder_swell_bare_viscothermal.wav` | a bare reed (q_r 0.05) | a squeal from the start (the reed regime), as theory says for a barely damped reed |
| `d3/cylinder_swell_massless_*.wav`, `*_raman.wav` | the quasi-static reed (5 kHz), and every reed on idealized walls | the reference end of the ladder |

## What was found

**D1, the reed's steady flow.** The engine's own reed, driven quasi-statically, gives the elementary
characteristic U = w H0 (1 - dp / p_M) sqrt(2 dp / rho) to 1e-4: the maximum at p_M / 3 (0.151 l/s for
the main reed, 0.190 for the measured p_M / H0), closing exactly at p_M; the lay's stiff contact
changes nothing statically. Variants: the channel's friction (Hirschberg et al. 1990, L 8 mm) moves the
maximum to 0.28 p_M and lowers it 33 %; the curl (`air.CURL_START` 0.5) leaves 28 % of the opening at
p_M (the closure gradual). Against reality: Dalmont, Gilbert & Ollivier 2003 measured this curve on
real reeds; their paper is behind HAL's bot block (fetch list below), so the shape is not yet checked.
What is checked: the model's p_M is 1.5 x lower than Dalmont & Frappé's measured reeds (4.0 against
6.03-6.67 kPa at similar H0; docs/fable/REEDS_FINDINGS.md's audit).

**D2, the reed driven alone.** Exactly the 2nd-order oscillator it is written as (within 0.2 dB of the
analytic response, 100 Hz-8 kHz, all three reeds), and linear at every amplitude until it meets the lay
(the gain at 200 Hz is flat to 1e-3 until the drive reaches the closing pressure, then clips: 0.93 at
0.8 p_M around a 0.4 p_M mean, 0.81 at 1.2). The main reed (1600 Hz, q_r 0.95) barely resonates: a
1.19 x peak at 1.18 kHz; the old one 2.6 x at 2.3 kHz; the bare one 11 x. Real cane's damping rises with
amplitude and a lipped reed's stiffness depends on the lip: none of that is in the model (the plan's
D2 candidates).

**D3, the reed on a plain cylinder: the key experiment.** 0.57 m x 7.3 mm, first peak 146.9 Hz at
|Z| = 36.3 Z_c (mu = 0.0275), zeta 0.241 for the main reed.

| Reed (walls) | threshold: theory / linear analysis / engine | onset | regime | amplitude vs the exact map |
|---|---|---|---|---|
| massless (visco-thermal) | 0.3829 / 0.3804 / 0.3834 | direct | first | +3-11 % (the walls' frequency dependence) |
| main, q_r 0.95 | 0.3829 / 0.3803 / 0.3832 | direct | first | +3-11 % |
| old, q_r 0.38 | 0.3829 / 0.3796 / 0.3826 | direct | first | +3-13 % |
| bare, q_r 0.05 | (first register 0.383) | squeals from gamma <= 0.26 | reed regime, then others | - |
| measured p_M / H0 (zeta 0.201) | 0.3925 / 0.3905 / 0.3929 | direct | first | +4-12 % |
| massless / main (Raman walls) | 0.3829 / - / 0.3855 | direct | first | **within 0.1-1 % from gamma 0.45 up** |
| old (Raman walls) | - / - / 0.3701 | squeaks on the way up (gamma 0.34-0.98); first register on the way down | reed regime | - |

"Theory": Taillard & Kergomard 2015's threshold with the tube's own first peak (eq. 17, 28-29); "linear
analysis": `fable.reeds.modes` on the same model; "engine": the zero crossing of the measured growth
rate (`measures.growth`, which agrees with the linear analysis's rates within ~9 dB/s). "The exact map":
the iterated map of the same zeta and mu (frequency-independent losses, an ideal end), exact for that
idealization; with the engine's walls made frequency-independent too, the engine lands on it.

Read: **on a tube whose answer is known, the reed does what the theory says.** The threshold is within
0.001 of gamma; the onset is direct as Taillard & Kergomard's criterion predicts for these parameters
(beta = zeta mu = 0.007, far under its ~0.36 limit); damped reeds give the first register and a bare one
the reed regime (Silva et al. 2008, after Wilson & Beavers 1974); with idealized walls the amplitude curve
is the exact solution's. The coupling and the numerics are right, so whatever goes wrong in the
instrument is not the reed's coupling to a tube. Two physics notes for later rungs:
- **The breath it takes is too low in pascals.** The cylinder's threshold is 0.383 p_M: 1.53 kPa with
  the model's p_M, 2.37 kPa with the measured reed's. Real players' softest attacks are ~2.1 kPa (Li,
  Almeida, Smith & Wolfe 2016) and their clarion pp 2.3-2.9 kPa (Fuks & Sundberg 1996): the measured
  p_M lands in it, the model's sits a third under it. D1's open question is exactly this p_M.
- **The old reed squeaks when the harmonics are less damped** (Raman walls), the real walls only just
  keep it on the note: the mechanism behind the old clarinet's squeaks across the break, isolated
  (docs/fable/REEDS_FINDINGS.md R3b), with no holes, no keys and no player.
- No extinction up to gamma 1.2, in the engine or the map (Taillard & Kergomard's extinction exists for
  these losses but above that); the up branch's late start (0.41 against 0.383) is the dynamic delay of
  growth from roundoff, not hysteresis (the onset kind is read against the linear threshold).

**D0 on the clarinet itself** (the main clarinet, `clarinet.tune()`'s geometry, the main reed, the same
measures; `d0/results.json`): written E3 and G3 start at gamma 0.384 / 0.385 (the cylinder's 0.383),
direct, and never stop up to 1.2; written C5 and G5 start at 0.442 / 0.430, direct, and stop at
1.04-1.06 on the way up (0.99 down). The clarion's higher threshold is its vented resonance's weaker
peak (|Z| 28 Z_c against 38-40).

**The user's ear (2026-12-03):** the samples sound good; `cylinder_swell_main_viscothermal` "very
natural"; the massless reed the worst, the most synthetic; even the squeaking and breaking takes sound
real ("a good sign"). Read: the reed's dynamics (the 1.6 kHz damped mode, absent from the quasi-static
reed) and the walls' frequency-dependent loss are heard; the cylinder alone, with no holes, mouthpiece
or player, is already natural, so the synthetic sound of the instrument's sweeps comes from what is
added on top (the controls, the tube's holes and bell, the missing noise), not from the reed on a tube.
Sources go in `cache/woodwind/sources/clarinet/` (git-ignored, the flute's precedent).

## The order's steps 1-2 (2026-12-03, second session)

Code: `varimu/woodwind/depth/articulation.py` (Pàmies-Vilà et al. 2018's melody, conditions and
measures), `varimu/woodwind/depth/embouchure.py` (Dalmont 2003's middle embouchure as an option, its
own tuning), `scripts/clarinet_depth.py pv [--reed dalmont_mid] | ab | tone`. Nothing in `air.py`,
`clarinet.py` or the Rust loop changed.

### Listening (step 2: main reed first, then Dalmont's embouchure, 0.6 s apart, each at -20 LUFS)

| File | What | Listen for |
|---|---|---|
| `d3_embouchure/cylinder_swell_main_viscothermal.wav`, `..._dalmont_mid_...` | the plain cylinder's swell, gamma 0.25 -> 0.75 -> 0.25 (in pascals the embouchure blows 1.5 x) | the same shape; the embouchure starts at 2.2 kPa, the main reed at 1.5 |
| `listen_step2/measured_legato_60_p.wav` | bar 1, slurred, at the players' piano (2.7 kPa held) | the main reed beats 42 % of each cycle there, the embouchure 11 %: a rounder piano? |
| `listen_step2/measured_staccato_60_f.wav` | bar 1, slow staccato at the players' forte (3.8 kPa) | the main reed's notes wander (24 of 28 notes audited "range", 16 c wobble), the embouchure's don't |
| `listen_step2/measured_portato_120_f.wav` | bars 1-2, portato at the players' fast forte (4.1 kPa) | **the main reed is silent** (the first half is silence: shut at gamma > 1); the embouchure plays |
| `listen_step2/ours_portato_120_p.wav` | bars 1-2, portato, our breath law at p | the law's own piano on each reed (main 1.8 kPa, embouchure 2.7) |
| `listen_step2/ours_legato_60_f.wav` | bar 1, slurred, our law at f | main 2.2 kPa, embouchure 3.3: the embouchure beats as hard but louder in pascals |

The whole melodies per condition are `pv/<breath>_<art>_<bpm>_<dyn>.wav` and `pv_dalmont_mid/...`
(none where no note sounds).

### Step 1: the main clarinet against Pàmies-Vilà et al.'s Table 1 (`pv/table.md`)

Their melody (Fig. 2, written G3 A3 B3 C4 D4 D4 D4 | D4 E4 F#4 G4 A4 A4 A4 | A4 F#4 A4 F#4 G4 G4 G4 |
E4 C4 E4 C4 D4 D4 D4, eighths, a rest per bar) in 12 conditions, read with their definitions (p̂_m the
mouth pressure over T1 = 5.6 ms; p̃ the mouthpiece's upper envelope over 2 T1; T_A / T_R 5-95 % of
each note's peak; T_sil, P_d, T_ce, p̂_m;e as theirs; the phrase ends across the rests left out, as
they do). The player is told the articulation by the keys' timing only (portato: their 37 ms tongue
contact; staccato: technique I's 347 / 115 ms); two breaths: ours (the clarinet's law, p 0.12 / f 0.6)
and theirs (Table 1's mean p̂_m held in pascals). Found (main reed):
- **At the players' fast forte (4.1-4.2 kPa) no note sounds**: gamma 1.03-1.05 (1.23 with the attack's
  overshoot) is past p_M, and a note started there finds the reed pressed shut. At 3.8 kPa (slow forte)
  every note speaks but the staccato's wander (24 of 28 audited "range", 16 c of wobble).
- **Our breath law blows 40-45 % under players**: mean p̂_m 1.4-2.3 kPa against 2.7-4.2.
- **The mouthpiece swings 0.86-0.99 x the mouth pressure** (players: ~0.64; p̃ 1.6-3.5 kPa against 1.7 /
  2.6); the reed is shut 42-47 % of each cycle at the players' pressures (1-38 % at our law's).
- **Attacks are 2-3 x too fast in portato**: 14-18 ms to the note's steady level (players' T_A 33-48 ms;
  70 ms only at 3.8 kPa, the reed near closure);
  staccato's 23-35 ms are near theirs (29-38). (Their T_A against each note's peak reads 21-30 ms: our
  attack's 20 % breath overshoot makes the peak an attack transient, and their T_R then 180-440 ms, so
  times are also read against the note's steady level.)
- **Releases**: portato 28-32 ms (theirs 44, sd 26: in range); staccato 97-124 ms (82-110); but **T_ce,
  the sound outlasting the tongue's touch, is 96-129 ms against their 53**: once the tongue has stopped
  the reed, our tube rings down on its own losses with a rigid reed end. A real tongue on the reed is a
  lossy end (a candidate for later, not built).
- **The breath between notes**: in portato our mouth pressure dips/rises 0.34-0.54 kPa per note (the
  overshoot; players' portato pressure is constant); in slow staccato it falls 2.1-3.8 kPa, to zero
  (`air.BREATH_HOLD_S` 0.25 s is shorter than the 335 ms gap; players' P_d 1.2-2.2); in fast staccato
  0.33-0.54 (theirs 0.8-1.1). That is step 4's (D7's) material.

### Step 2: Dalmont's middle embouchure (`pv_dalmont_mid/table.md`, `d3_embouchure/`, `tone/`)

H0 0.6 mm, k 100 mbar/mm so p_M 6.0 kPa, w 0.95 x 14 mm = 13.3 mm (U_max 308 cm^3/s, inside their
200-600; the main reed's 151 under it); the reed's dynamics kept (k unchanged, so its mass too).
- **Cylinder**: threshold gamma 0.371 (theory 0.3708, linear analysis 0.367), direct; **2.23 kPa**, inside
  players' softest 2.1-2.9 (the main reed's 1.53 under it).
- **Clarinet at the players' pressures**: every condition speaks, fast forte included; 1 note of 336
  faulted (a "range"). The reed shut 11 % of each cycle at their slurred piano, 25 % tongued piano,
  41-44 % forte (main: 42-47 % throughout).
- **The swing stays 0.94-0.99 x the mouth pressure.** This is the elementary model's, not p_M's: its
  square wave reaches the mouth pressure for every gamma >= 1/2 (`theory.lossless_amplitude`), so p_M
  only moves which gamma the pascals land on. Players' 0.64 needs the characteristic itself to change:
  a reed that never shuts gives F(gamma - p) = F(gamma + p) at p < gamma (step 3's prediction).
- **Attacks unchanged** (12-15 ms to steady in portato): not the embouchure's.
- **Our law under it** blows 2.5-2.7 kPa at p (players 2.7) and 3.2-3.5 at f (3.8-4.2).
- **Tuning**: the mouthpiece's deficit 26.76 mm (the clarinet's 23.84) for the same mean pitch.
- **Tone vs Iowa** (`tone/results.json`, `clarinet_tone.py`'s nine notes): at the same velocity it is
  brighter (a larger zeta, 0.33 against 0.24, beats harder at the same gamma): vel 0.25, 7.92 dB rms vs
  Iowa mf (main 7.41); against Iowa ff 6.39 at vel 0.25 (main's best 6.20 at vel 0.5). Adopting it would
  mean re-measuring the per-note loudness table (`config/woodwind/clarinet_loudness.json`, the main
  reed's) and re-placing the law's velocities.

## Step 3: the reed rolling onto the lay (2026-12-03, second session; behind `air.REED_ROLL`, off)

The user's call after step 2 (`listen_breath/`: "barely a difference"): the clarinet stays as it is (the
main reed, our breath law), then step 3. New physics, off by default in `air.py` and `woodwind.rs`
(`air.REED_ROLL`, `ROLL_START` 0.415, `ROLL_GAIN` 3.52): below the opening h_c = 0.415 H0 the lay adds a
pressure p_M 3.52 ((h_c - h) / H0)^2 against closing. Off is HEAD's engine bit for bit; on, Rust equals
the Python reference within 1e-9 (`tests/test_reed_rust.py`, at the phrase's breath and 2.2 x it).

### Listening (`listen_step3/`: roll off first, then on, 0.6 s apart, each at -20 LUFS)

| File | What | Listen for |
|---|---|---|
| `cylinder_swell_main.wav`, `cylinder_swell_dalmont_mid.wav` | the plain cylinder's swell, gamma 0.25 -> 0.75 -> 0.25 | the same start; with the roll the reed beats only from gamma ~0.85 (off: from 0.5-0.6): is the middle of the swell less buzzy? |
| `ours_legato_60_p.wav`, `ours_portato_120_f.wav`, `ours_staccato_60_p.wav` | the clarinet at our breath law (1.7-2.3 kPa) | with the roll the reed never shuts at these pressures (numbers: darker, attacks slower, portato 24-25 ms to steady, was 14-18) |
| `measured_legato_60_p.wav`, `measured_legato_60_f.wav` | at the players' pressures, 2.7 / 3.8 kPa | off, the numbers say the tone barely changes between them; on, piano measures near Iowa mf and forte near Iowa ff: does p vs f now differ by ear? |
| `measured_portato_120_f.wav` | at the players' fast forte, 4.1 kPa | off: silence (the reed shut); on: it plays |

**The user's ear (2026-12-03):** the cylinder swells little different (off "a bit sharper sounding"); the six
clarinet phrases "the second half [roll on] much better although darker", off "kind of bright"; with the roll
our law's "f" a little soft.

### Found

- **The reed alone against Fig. 8** (`r1/`, `scripts/digitize_dalmont_2003.py`, `data/datasheets/dalmont_2003_fig8.csv`):
  on the figure's embouchure (H0 0.635 mm, p_M 72.1 mbar from the fit; w 13.0 mm from the peak flow) the
  opening is the measured one within 0.007 mm rms (off 0.050: shut at p_M) and 0.118 mm at p_M (measured
  0.117); the flow, Bernoulli through that opening, an independent check, follows the measured to ~60
  mbar: 19 cm^3/s rms above 40 mbar (off 89), 48 % of its peak at p_M (measured 42 %). The channel's
  friction fitted on top (L 0.33 mm) changes nothing measurable: left out.
- **The cylinder** (`d3_roll_main/`, `d3_roll_dalmont/`): the threshold unchanged to 4 digits (0.3832 /
  0.3711), direct, the first register; beating starts at gamma ~0.85 instead of 0.5-0.6, and below it
  the swing is 0.72-0.95 x gamma (off 0.90-0.99).
- **The clarinet** (`pv_main_roll/table.md`, the main reed): every condition speaks, the players' fast
  forte too; portato attacks 24-25 ms to steady at our law, 29-53 at the players' pressures (players
  33-48; off 14-18); the swing 0.71-0.87 x the mouth pressure at our law, 0.85-0.91 at the players' (off
  0.86-0.99; players ~0.64: closer, not there); the reed never shuts at our law's pressures, 34-39 % of
  each cycle at the players' forte. Releases and T_ce unchanged (the tongue's rigid stop is still 2 x
  theirs). Staccato attacks at the players' pressures got slower than theirs (63-74 ms against 29-38).
- **Tone against Iowa** (`tone_roll/`, `tone_players/`; nine notes, bands rms dB):

  | main reed, blown at | roll off: vs Iowa mf / ff | roll on: vs Iowa mf / ff |
  |---|---|---|
  | our law, vel 0.25 (2.0 kPa, the clarinet's mf) | **7.41** / 8.27 | **5.94** / 8.77 |
  | our law, vel 0.85 (2.3 kPa) | 10.89 / 7.87 | 5.87 / 8.33 |
  | gamma 0.70 (2.8 kPa, players' piano) | 12.53 / 8.46 | **6.45** / 7.92 |
  | gamma 0.85 (3.4 kPa) | 12.88 / 8.85 | 7.13 / 6.50 |
  | gamma 1.00 (4.0 kPa, players' forte) | 12.74 / 8.85 | 7.71 / **4.28** |

  Off, the tone is saturated bright from 2.8 to 4 kPa (~17 dB over Iowa above 1 kHz at each); on, the
  players' pressures span Iowa's dynamics: their piano nearest Iowa mf, their forte 4.28 dB from Iowa ff
  (the clarinet's best ff so far). At our own law (2.0-2.3 kPa) the roll makes it darker than Iowa above
  4 kHz (-6 to -7.5 dB) and leaves no ff: with the roll the law's breath is too low, as step 1 measured.
  Nothing here is tuned: the roll's two numbers are Fig. 8's opening, the pressures Pàmies-Vilà's players.

## Folding it in (2026-12-03, same session): the embouchure, the roll, the players' pascals

The user's calls: the roll for the clarinet only; the breath in players' pascals; then (after `pa_levels/`: with the
4 kPa reed the players' pp came out loud and written B4 broke at their mf) Dalmont's embouchure as the clarinet's
**The user's ear (2026-12-03):** "the second take in each of the bench recordings is miles ahead of the first. It sounds really good", one squeak heard (the E4). Adopted; the bench re-rendered as its main takes, the old ones deleted.

reed. The clarinet now: `clarinet.EMBOUCHURE` + `REED_ROLL`, `perform`'s law "players" (docs/CLARINET_DEPTH_PLAN.md,
"Folding the roll in", has the code and every number). Listening: `listen_players/` (README there).

| | this morning | now | reality |
|---|---|---|---|
| notes faulted, every note x pp-ff (`notes_audit/`) | 0 / 165 | 1 / 165 (written B4 pp) | |
| mouth pressure pp / p / mf / f / ff (kPa) | 1.64 / 1.76 / 2.01 / 2.19 / 2.32 | 2.37 / 2.60 / 3.3 / 4.0 / 4.6 | pp 2.1-2.9, p 2.7, f 3.8-4.2 |
| mf - pp, ff - mf (dB) | 9.3, 2.9 | 10.7, 4.6 | Iowa 11.2, 2.1 |
| phrase bench ok / late / wrong | 447 / 9 / 0 | 446 / 9 / 1 (a tongued E4 on its twelfth) | |
| tuning on the bench, median / rms (c) | +6.6 / 12.4 | -0.9 / 10.7 | |
| tone vs Iowa mf at mf / vs Iowa ff at ff (dB) | 7.41 / 7.87 | 5.54 / 6.90 | |
| mouthpiece swing / mouth pressure (melody) | 0.86-0.99 | 0.76-0.93 | ~0.64 |
| portato attack to steady (ms) | 14-18 | 19-23 | 33-48 |

## Sources still to read (behind logins / bot blocks)

Dalmont, Gilbert & Ollivier 2003 (the measured characteristic, D1's reference): https://hal.science/hal-00474990 ;
Dalmont & Frappé 2007 (measured thresholds on a cylinder, D3's reality check) and Dalmont, Gilbert,
Kergomard & Ollivier 2005 (the analytic direct / inverse criterion): see docs/CLARINET_DEPTH_PLAN.md.

## The squeak, written B4 and step 4 (2026-12-03, third session)

Numbers in docs/CLARINET_DEPTH_PLAN.md "The squeak and written B4" and "Step 4 (D7)". Listening: `squeak/` (the B4 -> E4
slur today / with the reed's induced flow / with the keys together; written B4 today / with the redesigned lower vent)
and `listen_gestures/` (today's breath, then Pàmies-Vilà's between tongued notes), READMEs there. Audits:
`notes_audit_swept*/`, `notes_audit_candidates/`, `notes_audit_lv250/`, `notes_audit_lvre/`; the melody: `pv_smooth/`
(today, = `pv_now/`), `pv_gestures/`; the bench: `reports/woodwind/phrases/clarinet/measures_<variant>.json`.
