# The oboe's reed and mouth in depth (docs/OBOE_REED_PHYSICS_HANDOFF.md)

`scripts/oboe_reed_physics.py` writes everything here. Nothing in the engine changed.

## Step 0: does the closure move the brightness? (`s0`, `s0.json`)

The main oboe, A#3 C4 D4 E4 G4 A4 C5 E5 tongued from silence, held 1 s at mf and ff, one reed value
changed at a time. The bands are the energy share per band (`reference.tone`) minus Iowa's, averaged
over the notes Iowa names (dB):

| variant | mf: 50-1.5k / 1.5-4k / 4-8k / 8-16k | ff: same | faulted of 16 |
|---|---|---|---|
| today | +0.7 / +3.2 / **+13.5 / +13.8** | -0.6 / +3.5 / +4.3 / +6.7 | 0 |
| closure smoothing x0.3 | 0.0 / +5.0 / +17.2 / +20.2 | -1.3 / +5.2 / +6.5 / +11.1 | 0 |
| closure smoothing x3 | +1.2 / -0.7 / +6.2 / +0.6 | -0.4 / +0.9 / -0.5 / -2.5 | 10 |
| no staple recovery (C_P 0) | +0.6 / +3.3 / +13.7 / +13.9 | same as today | 0 |
| lips' damping x2 / x4 | +14.0 / +15.3 at 4-8k | ~today | 4 / 6 |
| reed resonance x0.7 / x1.4 | +12.1 / +16.4 at 4-8k | +3.9 / +6.1 | 6 / 4 |
| leak 5 % of S0 (Python reference) | +13.8 / +12.6 at 4-8k / 8-16k | +4.9 / +6.1 | 2 |
| leak 20 % of S0 | +12.9 / +10.5 | +1.2 / +1.4 | 9 |
| breath noise off | as today | as today | 0 |

- **The closure's sharpness moves the top by many dB** (smoothing x3: -7 dB at 4-8 kHz, -13 dB at
  8-16 kHz), the staple's recovery and the lips' damping don't, a leak of the measured size doesn't.
- **The model's mf is an ff.** Iowa's oboe gets 5-16 dB brighter over 4 kHz from mf to ff (4-8 kHz
  share, mf -> ff: A#3 -45 -> -33, C4 -38 -> -25, G4 -33 -> -18, A4 -37 -> -21 dB); the model's
  mouthpiece spectrum is the same at mf and ff (breath gamma 0.30 -> 0.32, the reed closed 12 % of the
  period at both, the mouthpiece swinging 1.3-2.4 x p_M peak to peak). About 9 of the 13.5 dB at mf is
  this; the rest (+4 / +7 dB at ff) is what radiation, the listener's place or the closure could be.
- **The radiation** (each hole and the bell a monopole abeam the middle at 1 m, against a KM 84 at 5 ft
  in Iowa's chamber) can't make the mf / ff difference: it doesn't depend on level.
- **The measured closure** (Almeida et al. 2007 Fig. 13's markers inverted for the slit's area with
  their C_P 0.8 at S_c 4 mm^2): linear down to ~0.4 mm^2 (12 % of S0), then a floor of 0.09-0.10 mm^2
  (~3 % of S0) up to 47 kPa. That is about as sharp as today's smoothing (0.1 S0), and a 5 % leak moves
  4-8 kHz by 0.3 dB: the measured closure can't be the missing darkness.

### Listening (`s0_listen/`, each file alone at -20 LUFS, dry, ~1 s)

`s0_<note>_<dyn>_iowa.wav` (the Iowa oboe), `s0_<note>_<dyn>_model.wav` (today), for C4 and A4 at mf and
ff; `s0_<note>_mf_smooth_x3_probe.wav`: the closure's smoothing x3 at mf, a probe of what a rounder
closure does, **not physics** (the measured reed is not that round; it faults 10 of 16 takes, and A4's
probe plays its twelfth: the describer reads it so).
Listen for: Iowa's mf against its ff (the real oboe darkens when softer), the model's mf against its ff
(nearly the same sound), and whether the probe's darkness is the "softer, subdued" sound you mean.

## Step 1: the measured closure (`s1`, `s1-cone`, `s1-listen`; off by default)

**The physics** (`double_reed.SIDE_SHARE` / `SIDE_STIFFNESS`, both engines, Rust within 1e-9 of the
reference: `tests/test_reed_rust.py`; `$VARIMU_OBOE_CLOSURE=measured` or `use_measured_closure()`):
two slits in parallel. The tip's slit is the reed's oscillator, at rest (1 - share) S0; the blades'
sides keep a share of the opening and close quasi-statically at their own stiffness under the same
pressure difference; a tongue on the tip shuts both. The tip's smoothing stays (refitted).

**The fit** (`s1_fit.json`, `s1_fit.png`): Almeida et al.'s Fig. 13 markers inverted for the slit's
area (C_P 0.8, S_c 4 mm^2). Past p_M the area declines 0.136 -> 0.098 mm^2 over 36-46 kPa (53 markers),
which gives the sides' stiffness alone: **29.7 x k_s**. Then the share and the tip's smoothing by least
squares on the rising branch: **share 0.078 (+-0.002), smoothing 0.0655 (+-0.002)** (today 0.1, a
provisional value). Flow rms (l/s):

| | rising, all | rising, 0.7-1.35 p_M | falling (held out), all | falling, 0.7-1.35 p_M | flow past p_M (measured 0.028 / 0.024) |
|---|---|---|---|---|---|
| today (smoothing 0.1, seals) | 0.018 | 0.025 | 0.018 | 0.018 | 0 / 0 |
| measured closure | 0.016 | 0.011 | **0.010** | **0.006** | 0.033 / 0.023 |

The driven reed on a slow ramp is its static law to 2e-5 (`tests/test_oboe_depth.py`).

**On the plain cone** (O3's frustum, O3's A#3 reed; `s1_cone.json`): the quasi-static threshold drops
0.009 in gamma, the first register's windows barely move (plain up 0.25-0.33, was 0.25-0.34); at gamma
0.29 the attacks now land on the 5th-resonance regime (plain) or a weak first (harmonic), where today's
land on the first. The source at the same regime is unchanged (the mouthpiece's 4-8 kHz share -38.1 vs
-38.3 dB). The closure isn't where the brightness lives, as step 0 said.

**On the instrument** (`oboe_option1.py screen`, every chart note pp-ff x 3 seeds; `reports/woodwind/
oboe/option1/s1_*.json`):

| | low faulted | high faulted | over 4 kHz vs Iowa mf, low (4-8k / 8-16k) | high | mf - pp of the notes that speak | soft takes near silent |
|---|---|---|---|---|---|---|
| today | 0 / 180 | 3 / 300 | +15.0 / +16.7 | +6.6 / +12.5 | 5.7 dB | 6 |
| A: the closure, the embouchure cells kept | 21 / 180 | 27 / 300 | +14.3 / +15.1 | +5.5 / +9.5 | 6.7 dB | 21 |
| B: the closure, every smoothing cell at the fitted 0.0655 | 33 / 180 | 62 / 300 | +16.9 / +20.5 | +10.3 / +17.5 | | |

A is 1-3 dB darker over 4 kHz on notes whose cells smooth the closure most (E5 8-16 kHz -42.7 ->
-47.2, A4 -41.3 -> -46.8; C4, whose cell is the default, unchanged), but faults 16x more takes: the
cells (resonance, damping, smoothing, opening) were searched on the old law. B, the patches removed, is
brighter (+2-5 dB): the per-note smoothing cells (0.3-1.0 x S0) have been darkening the instrument,
and the measured reed says the real closure is no rounder than 0.07 x S0. What they stand in for is
still to find (steps 3-4).

The phrase bench (`reed_phrases.py --inst oboe --tag closure`, `$VARIMU_OBOE_CLOSURE=measured`, seeds 1-2;
`oboe_option1.py phrases --tags v2 closure` -> `reports/woodwind/oboe/option1/phrases_v2_closure.json`):
**96 of 688 notes bad (today 70)**: breaks 12 -> 21, squeaks 17 -> 27, octave slurs 9 -> 19, the mid tongued
scale 11 -> 19, low held 2 -> 8; low tongued 48 -> 50, slurred chromatic and swells clean in both.

### Listening (`s1_listen/`, each file alone at -20 LUFS, dry, ~1 s; the describer agrees with each)

- the tone, clean in both: `s1_C4_mf_*`, `s1_C4_pp_*` (C4 has no dynamics, both oboes), `s1_E5_mf_*`,
  `s1_G4_mf_*` (`today` / `closure`; `s1_G4_mf_nopatch`: no smoothing cell at all, brighter);
- the cost: `s1_As3_ff_closure` (in-between, then the octave; today a note), `s1_Ds5_f_closure` (the
  octave; today a note).

**The user's ear (2026-12-04):** "not much difference except that I hear some bad notes with closure"
(A#3 ff off, a couple of others). The closure stays behind its switch, off.

## Step 2: the channel and the staple (probes; nothing built; `s0 --name s2_*`, `s2-listen`)

- **The aerodynamic loss from geometry** (Vergez, Almeida, Causse & Rodet 2003, Acta Acustica 89:
  the paper is walled, HAL record hal-00088314). Not rebuilt: Almeida et al. 2007's measured recovery
  (C_P at S_c), which the engine has, is the same group's later, measured form of that loss, and step
  0 showed it moves neither the tone nor the faults.
- **The channel's walls** (`s2_channel.json`): the channel near the tip is a flat slit (Almeida's areas
  on an ellipse 7 mm wide at the tip, provisional, round at the staple), so its wall losses are up to
  2.5x a round duct's. Rescaled in the probe's tube: <= 0.9 dB over 4 kHz (x2: 0.9 dB). Not it.
- **The reed's lumped volume** (the blades' give, 0.0756 cm^3, the one value tuned on pitch;
  `s2_probe.json`): **it is what darkens today's oboe.** Without it 4-8 / 8-16 kHz rise +11 / +13 dB at
  mf (6 of 8 notes fault). Its physical form, the blades' swept flow (`SWEPT_LENGTH_M`, rho c^2 L / k_s
  below the reed's resonance; L_EQ 5.6 mm gives the same compliance), is far brighter: +12 / +26 dB
  (x0.7: +9 / +23; x1.4: +13 / +26), each closure an impulse of flow, as on the clarinet. Both: +5 / +11.
  A lump keeps soaking up flow at every frequency as a capacitor; a blade past its resonance (1.4-4.5
  kHz) doesn't. So the lump stands in for a darkening the model lacks.
- **The slit's air inertia** (unsteady Bernoulli, rho l / S dq/dt, on the Python reference;
  `s2_slit.json`; l 1-4 mm, provisional): **brighter**, +5 to +7 dB at 4-8 kHz, +5 to +11 at 8-16
  kHz, 7-12 of 16 takes faulted: the flow keeps coming as the slit shuts and is cut off hard (a valve
  slamming).

So nothing in the channel and staple darkens the tone; every physical addition here brightens it, and
the model's darkness comes from the tuned lump and the per-note smoothing cells (step 1). What the
real oboe has must be level-dependent (its mf is 5-16 dB darker than its ff) and at the reed: the
reed's motion (a blade touching down along its length rather than one mode slamming) and the lips
cushioning it (steps 3-4).

### Listening (`s2_listen/`, C4 and G4 at mf, each file alone at -20 LUFS, dry)

`s2_<note>_mf_today`, `_no_lump` (the lump removed: G4 warbles), `_swept_eq` (the blades' swept flow in
its place), `_slit_2mm` (the slit's air inertia). Each is brighter than today; the describer reads every
file a note but G4 without the lump.

## Step 3's reference: a played reed measured (`s3-ref`, `s3-probe`, `s3-transfer`)

**Corrected 2026-12-04 (the radiation session, `reports/woodwind/oboe_radiation/README.md`):** `s3-probe`
read the model's pressure harmonics at the opening's period rounded to whole samples, which put h10-h15
off their bins (10-29 dB too low). Fixed (`refined_period`), `s3_probe.json` / `s3_transfer.json` re-run.
With it the model's source is ~5 dB darker than Fig. 12 at h5-h9 and ~12 dB at h10-h15 (not 10-40), the
path +10-20 dB "re h1" (not +31-38), and both comparisons are weak: "re h1" is ill-conditioned (h1 sits on
a deep dip of the path), and through the validated path Iowa asks for a source darker than the model's,
which Fig. 12 is 15-25 dB brighter than. The radiation is not the prime suspect; the tables below are
kept as first written, struck by this note.

Two papers the user found (2026-12-04, PDFs in `cache/woodwind/sources/oboe/`), digitized by
`scripts/digitize_double_reed_motion.py` (provenance sidecars beside each CSV):
- Almeida, Vergez, Causse & Rodet, ISMSA 2002 (HAL hal-01161426), Fig. 10 ->
  `data/datasheets/almeida_2002_fig10.csv`: an oboe reed's opening area (m^2) over time, blown by an
  artificial mouth, filmed by stroboscope; free ("unbitten") and clamped by a wire around a sponge
  ("bitten", their stand-in for lips). Vector paths, one vertex per frame.
- Vergez, Almeida, Causse & Rodet 2003 (the authors' preprint of Acta Acustica 89, 964-973), Fig. 12 ->
  `data/datasheets/vergez_2003_fig12.csv`: the opening / S0 and **the pressure at the bore's beginning**
  of a played oboe (no time scale; its pressure axis's "x 10^5 Pa" can't be Pa, so shape only). Its
  opening's figures equal Fig. 10's free reed's, so probably the same kind of run, at ~2.5-2.6 ms (~G4).

**The opening** (`s3_reference.json`, `s3_reference.png`; medians over whole cycles):

| | period | shut | plateau | overshoot | ringing | rise | fall |
|---|---|---|---|---|---|---|---|
| measured, free (Fig. 10) | 2.63 ms | 0.124 | 1.71 mm^2 | 1.69 | ~3 kHz | 0.15 ms | 0.14 ms |
| measured, "bitten" | 2.81 ms | 0.133 | 1.68 mm^2 | 1.28 | ~3 kHz | 0.15 ms | 0.10 ms |
| model F4 mf | 2.89 ms | 0.137 | 1.50 mm^2 | 1.82 | 3.7 kHz | 0.14 ms | 0.12 ms |
| model F#4 mf | 2.70 ms | 0.139 | 0.90 mm^2 | 1.84 | 1.8 kHz | 0.25 ms | 0.15 ms |
| model G4 mf | 2.56 ms | 0.138 | 0.90 mm^2 | 1.61 | 1.7 kHz | 0.26 ms | 0.16 ms |

The model's reed moves much like the measured one (the shut share, the overshoot, the fall); F#4 / G4
open half as far and ring at their per-note resonances, ~1.7 kHz, where the real reed rings at ~3 kHz.
The model's slit is its flow area (the smoothing applied), the measurement's the optical one.

**The pressure at the bore's beginning** (`s3_probe.json`; the model's recorded at the staple's end,
75 mm from the tip, on the Python reference), harmonics dB re h1:

| | h5 | h8 | h10 | h12 | h15 |
|---|---|---|---|---|---|
| measured (Fig. 12) | -16 | -24 | -30 | -34 | -36 |
| model G4 mf | -28 | -38 | -43 | -65 | -78 |
| model F#4 mf | -32 | -54 | -52 | -59 | -64 |

**The model's source is darker than the measured one**, by 10-40 dB from h8 up (the measured trace's
small bumps repeat identically in both periods: signal, not the digitization's noise, whose floor is
~-56 dB). Yet its radiated sound is brighter than Iowa's.

**So the path from the bore to the listener** (`s3_transfer.json`: the radiated harmonics re h1 minus
the pressure's at the bore's beginning; real = Iowa's radiated over Fig. 12's pressure, another oboe,
reed and dynamic, so a rough reference): model minus real, h10-h15 (>= 3.7 kHz) **+31 to +38 dB** at
G4 / F#4, mf / ff; h5-h9 -2 to +32. The real path rises ~25 dB up to around the tone holes' cutoff
(h3-h9) and then levels off and falls (Benade's internal-to-external pattern); the model's keeps
climbing to +40-60 dB at 5-6 kHz, and its radiated harmonics have deep notches (G4 h7 -26, h9 -37 dB):
the comb of summed monopoles heard abeam. The radiation (every hole and the bell a monopole, no
directivity, the listener abeam the middle at 1 m) is the prime suspect for the brightness, the
source the suspect for its flatness with dynamic. Step 0's bound on the radiation (+4 / +7 dB at ff)
assumed the source was right; it isn't.
