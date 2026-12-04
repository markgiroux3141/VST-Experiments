# The oboe's darkness: the reed alone, then the lips (docs/OBOE_LIPS_HANDOFF.md, 2026-12-04)

`scripts/oboe_lips.py e0 | e0-lips | e0-amplitude | e1` writes everything here. Nothing in the engine changed:
E0 steps `double_reed.simulate`'s reed lines (line for line, the played note's per-sample embouchure) with
the staple's pressure imposed; E1 runs the Python reference patched in a namespace (`lip_simulate_src`,
the lips' hooks; None = the reference).

"top": the 4-16 kHz share of the harmonics' power (dB), as `oboe_source._nasal`. The flow's top and the
radiated top agree within 0-3 dB on the played notes (the path is linear: `path_of`, radiated / flow per
harmonic), so a flow 20 dB darker is a radiated sound 20 dB darker. Targets at mf (radiated): Iowa -28 to
-50, Philharmonia -47 to -72; A#3 Iowa -50, Philharmonia -72.

## The short of it

- **E0's controls pass.** Driven by its own staple pressure the reed gives back the played flow (max
  |dq| 1e-11 of its peak, A#3 / E4 / G4); driven by that pressure's Fourier series (one period at f0,
  repeated) it gives the played flow's top (E4 / G4 exactly, A#3 -22.2 vs -23.0).
- **The flow's top is not made by the reed's dynamics.** A massless reed (the static law, no mass, no
  damping) fed the same staple pressure is as bright or brighter: A#3 -14.1 (dynamic -23.0), E4 -19.8
  (-18.7), G4 -19.0 (-23.4). Low-passing the imposed pressure makes the flow *brighter* (A#3 -22 -> -11 to
  -15 at 2-4 kHz): the tube's high-frequency reaction partly cancels the top the reed makes.
- **The top is made where the pressure across the reed sweeps through the closing pressure p_M.** The
  model's notes beat hard: the cone's pulse takes the swing to 2.43 p_M on A#3, 1.39 on E4 and G4, the
  reed is slammed shut (10-14 % of the period) and reopens in 0.11-0.15 ms (20 -> 80 %), against a
  1.8-3.4 ms fall. With a smooth pressure across the reed (harmonics <= 1.5 kHz), scaled:

  | swing's peak / p_M | A#3 | E4 | G4 |
  |---|---|---|---|
  | ~0.5-0.65 (never shuts) | -61 | -77 / -70 | -77 / -66 |
  | ~0.75-0.85 | -51 | -59 / -49 | -47 / -39 |
  | ~1.0 (grazes closure) | -32 | -40 / -33 | -16 |
  | 1.2-2.5 (beats hard; today's played 1.4-2.4) | -15 to -25 | -15 to -19 | -16 to -17 |

  (dynamic reed; the static law within 1-6 dB.) The real oboe's mf sits on the left of that table, the
  model on the right. Iowa's mf -> ff (+2.5 dB of level, +12 dB of top) is the steep sensitivity just
  below closure; the model, far past it, moves 0.2-0.6 dB of top per dB of breath (OBOE_DEPTH_PLAN.md
  "The source"). With the played (sharp) pressure imposed instead, the flow's top floors at -23 to -33
  even when the reed doesn't shut: the Helmholtz pulse itself is bright (its staple pressure's top -32 to
  -36), so a dark sound needs both a smooth pressure and a reed that barely closes, self-consistently.
- **No lip mechanism on the blade passes E0.** A 1-DOF damping sweep x2-x16 and a 2-DOF blade + lip
  (below), under the played pressure: at most -16 dB, and only where the fundamental moves by 10 dB or
  the reed stops shutting (G4). On A#3 damping x16 slows the reopening 0.15 -> 0.57 ms and moves the top
  2.5 dB: the edge is pinned by the imposed pulse.

## E0 (`e0.json`): the reed driven

Played (Python reference, breath noise off, the mf cell; read 0.7-1.3 s): flow top A#3 -23.0, E4 -18.7,
G4 -23.4; staple top -32.5 / -32.2 / -35.7; shut 0.10 / 0.14 / 0.13, overshoot 1.63 / 1.23 / 1.42. The
periodic drive's variants (flow top, dB): low-passed at 8 / 4 / 3 / 2 kHz: A#3 -15.4 / -11.3 / -12.7 /
-13.5, E4 -18.7 / -13.8 / -13.2 / -21.8, G4 -23.0 / -16.4 / -14.4 / -13.6; the swing x0.5 / 0.8 / 1.2:
A#3 -21.9 / -22.8 / -26.3, E4 -27.5 / -22.0 / -14.3, G4 -26.9 / -23.8 / -17.8. Pinched / opened (k_s x
0.6-3.0, gamma held): within 0.4-3 dB, h1 moving with the opening: under an imposed pressure the slit's
normalized motion is invariant (S / S0 obeys the same equation) and the flow scales with S0, so the loop's
pinch darkening (OBOE_DEPTH_PLAN.md t3, 4-13 dB) is the loop's, not the reed's.

## E0 + lips (`e0_lips.json`)

The lips as a two-degree-of-freedom blade + lip (`Lips`, kind "tissue"): the lip's tissue under a 5 x 7 mm
contact (provisional) as a spring k_t = E A_c / h and a loss sqrt(k_t m_L) / Q to a lip mass m_L = rho A_c
h / 3 (0.098 g) held by the face (100 Hz, provisional); the static law kept (the reed's own spring
reduced by the lip's series stiffness). Sourced: E 33.7 kPa relaxed (Luboz, Promayon & Payan 2014, the
lower lip by aspiration) to 303 kPa contracted (arXiv:2404.05056's extrapolation, an upper bound), h 8 mm
(Alkhalaf & Al-Sabbagh 2015), Q 0.46-1.8 for flesh (Velut, Vergez, Gilbert & Djahanbani 2017's review;
artificial latex lips 3-10), all via arXiv:2404.05056 ("A lip vibration model using mechanical properties
of flesh"). Unsourced: the blade's modal mass m_b, swept 3 / 10 / 30 mg (it converts the lip into the
reed's area units: k_t 147-1326 N/m against the blade's ~300-3000; added damping 2,000-260,000 1/s
against today's 3000-6000).

Flow top (dB) under the played pressure, today's / the best tissue variant, with its h1 change:
A#3 -22.2 / -37.9 (3 mg contracted, h1 +10 dB, shut 0.24); E4 -18.7 / -37.3 (3 mg contracted Q 0.46,
h1 +1); G4 -23.4 / -42.0 (3 mg contracted, h1 +19, the reed no longer shutting at Q 1.8). At 10-30 mg
every variant is within 0-8 dB of today's. The plain damping x16: A#3 -24.7, E4 -34.7, G4 -35.6 (G4 no
longer shuts from x8).

## E1 (`e1.json`, `e1_sweep.json`): the loop on the A#3 cone

The main oboe's fitted cone cut to A#3 with its truncation x1.2 (f2/f1 2.013: inside the harmonicity
window, OBOE_DEPTH_PLAN.md t7), A#3's mf reed (1607 Hz, 3000 1/s, smoothing 0.1, p_M 13 kPa), a breath
staircase up and back down (gamma 0.12-0.50); the lips' hooks in the Python reference (no lip = the Rust
loop to 0.0 Pa). Flow top read per held step; "at h1": the top interpolated at the same fundamental flow.

| | first register (gamma, up) | flow top near threshold | at h1 -95 / -91.5 / -88.5 dB | at gamma 0.5 | pitch (c) | hysteresis |
|---|---|---|---|---|---|---|
| today | 0.23-0.50 (down to 0.14) | -24 to -26 | - / -21.7 / -20.8 | -21.0 | -22..-13 | yes |
| damping x4 | 0.34-0.50 (down to 0.20) | -33 (down) | - | -23.5 | | yes |
| lip, contracted, Q 0.46, 3 mg | 0.10-0.50 | -62 to -50 | **-41.6 / -36.0 / -33.6** | -32.8 | -9..-16 | none |
| lip, contracted, Q 1.0, 3 mg | 0.12-0.50 | -54 | -37.9 / -34.8 / -32.5 | -32.3 | +5..-10 | none |
| lip, contracted, Q 1.8, 3 mg | 0.10-0.50 | -87 to -45 | -37.7 / -33.9 / -32.7 | -32.4 | +11..-3 | none |
| lip, contracted, 2 mg (Q 0.46 / 1.0 / 1.8) | 0.10-0.50 | -35 / -32 / -30 | -33.0 / -31.9 / -30.2 (at -91.5) | -31 to -32 | -25..-2 | none |
| lip, contracted, 1.5 mg | 0.10-0.50 | -37 to -30 | -37.5 / -36.7 / -29.6 (at -91.5) | -29 to -32 | -124..-24 | none |
| lip, relaxed (1.5-7 mg) | silent, or from 0.22-0.34 | -25 to -53 | mostly no overlap | -25 to -37 | **-30 to -142** | none |
| lip, contracted, 5-7 mg | no first register ("other") | | | | | |

- **The contracted lip on a 2-3 mg blade darkens the flow 11-14 dB at the same fundamental** (h1 -91.5:
  -33 to -36 against -21.7), starts the first register lower (gamma 0.10-0.12 against 0.23), with no
  hysteresis (a direct onset), and at 3 mg the top **brightens with the breath** (-42 -> -34 over 6.5 dB
  of h1), as Iowa's does; the staple pressure's top -45 to -77 against today's -29 to -32. Pitch within
  -25 c at 2-3 mg.
- So the lip gives about half the gap (10-15 of Iowa's / Philharmonia's 20-40 dB at mf), on the light
  end of the blade-mass estimate, and only with the contracted lip's stiffness (303 kPa is the
  extrapolated upper bound): the relaxed lip plays 30-140 c flat or not at all; a 5-7 mg blade stops the
  first register.
- **Why E0 missed it:** under an imposed pulse the lip rounds the flow's edge once; in the loop the
  rounding compounds every round trip (the pulse it makes is the pulse it is next driven by), as a bowed
  string's corner is rounded per round trip. E0's "falls 20 dB at the same pressure" was too strict for a
  mechanism that acts through the loop; E0 still says where the dark lies (a swing that only just shuts the
  reed), and E1 shows the lip moves the loop toward it.
- **But the darkening is a heavy reed, not a lip (E2 below).** The tissue's loss (c_t ~0.8 N s/m)
  against a 3 mg blade locks the blade to the 0.1 g lip, so blade + lip are one heavy reed resonating at
  sqrt(k_b / (m_b + m_L)) ~265-280 Hz: on the A#3 cone (229 Hz) just above f0, where an overdamped reed
  rounds the pulse every round trip. On the instrument that resonance captures the pitch.
- **The blade's modal mass** is the one unsourced value the result hangs on: a scraped blade tip ~10 x 7 mm
  x ~0.2 mm of cane at ~0.5 g/cm^3 is ~7 mg, of which a cantilever's tip carries 33/140: ~1.7 mg,
  ballpark 1.5-5 mg (model knowledge, estimated before any run). A measured value would settle it.

## E2 (`e2.json`, `e2_implicit_check.json`): the lip on the instrument

The main oboe's held notes at mf through the reference with the lips' hooks (control: no lip = the
reference and the Rust loop to 0.0 Pa on E4). Two flavours: the lip on each note's own cell, and `+blade`,
E1's one blade for every note (A#3's cell: 1607 Hz, 3000 1/s, smoothing 0.1), each note keeping only its
p_M and opening. The blade-lip coupling first explicit, then implicit (the damper between blade and lip
solved at both ends each step: a 2 x 2 solve); both the same.

- A#3 and C4 speak and darken ~9-13 dB: C4 radiated top -29.1 (today -20.3; Iowa mf -41.4,
  Philharmonia mf -55.9), 2-3 kHz -18.1 (-8.2), -15 c; A#3 -33.7 (today -22.2; Iowa -50.2, Philharmonia
  -72.0) but 67 c sharper (+37 against today's -30).
- **D4 to E5 lose their pitch**: the radiated, staple and reed spectra all peak at 258-280 Hz on every note
  (C4 258, D4 275, G4 280): the blade locked to the lip mass resonates there and the oscillation follows
  it (the describer: "unpitched"; those rows' "top" figures are read at the wrong f0 and mean nothing).
  The blade alone (`none+blade`, no lip) plays A#3-C5 as notes, -52 to +31 c off (E5 unpitched): one
  blade for every note doesn't hold the pitch either (the cells' per-note resonances do).
- So the two-degree-of-freedom lip **is ruled out as built**: a real reed plays to F6, so its lipped
  resonance can't sit at 280 Hz. A lip's moving mass at kHz must be far smaller than the whole lip (the
  tissue's shear waves are 3-10 mm long at 1 kHz: speed sqrt(E / 3 rho) 3.3-9.8 m/s), so at kHz the lip is
  closer to a resistance into the tissue (rho c_s A_c ~0.12-0.36 N s/m: 40,000-120,000 1/s on a 3 mg
  blade, 4,000-12,000 on 30 mg), i.e. damping, which E1 found raises the threshold and darkens 2-3 dB
  (x4). An estimate, not run.

## Listening (`listen/`; each alone at -20 LUFS, dry, ~1 s)

The describer reads every model file as a note but the D4 pitch capture (unpitched); it also reads both real
players' D4 as unpitched and Philharmonia's C4 as partly warble (its limit on real low notes, whose upper
harmonics outweigh the fundamental). Measured on the files (radiated top / 2-3 kHz, dB; pitch):

| file | top | 2-3 kHz | pitch |
|---|---|---|---|
| `As3_cone_a_today_gamma0.33` | -19.6 | -10.7 | -16 c |
| `As3_cone_b_lip_gamma0.33` (same breath) | -31.8 | -22.3 | -19 c |
| `As3_cone_c_lip_gamma0.15` (the soft end: near-sine) | -115 | -105 | -53 c |
| `As3_z_iowa_mf` / `As3_z_philharmonia_mf` | -47.3 / -70.0 | -26.5 / -30.7 | |
| `C4_a_today` / `C4_b_lip_blade` | -20.3 / -29.0 | -8.2 / -18.1 | -2 / -15 c |
| `C4_z_iowa_mf` / `C4_z_philharmonia_mf` | -39.6 / -55.8 | -24.9 / -22.9 | |
| `D4_b_lip_blade_pitch_captured_275Hz` (the failure) | | | ~275 Hz |
| `D4_z_iowa_mf` / `D4_z_philharmonia_mf` | -32.1 / -52.5 | -22.8 / -26.4 | |

Listen for: what 10-12 dB darker at the same breath does on a plain cone (a over b), against the real
players; the cone's soft end, where the onset is direct and the tone a near-sine; and the D4 that shows why
the heavy lip is rejected.

## The walled sources (read 2026-12-04; `cache/woodwind/sources/oboe/`)

- **Grothe's bassoon thesis** (artificial mouth, a glycerin-balloon lip after measured human lips): the reed closes once
  per period in normal playing, the bocal pressure's two-step shape is the same from piano to forte, gamma 0.15-0.33 in
  the low register, the swing ~1-2 p_M (from his open / closed means): a lipped double reed beats as hard as the model's.
  So the "barely shuts" reading of E0 is not the mechanism; the darkness lies in the two-step's corners.
- **Gazengel et al. 2007**: a human lip's measured moving mass 2-6.3 g, damping 5.8-29 N s/m, compliance 11-300 um/N, Q
  ~1.5; a lipped single reed responds as two damped modes near 1.2 and 4 kHz. Far heavier and lossier than E1's lip: the
  lip is a near-clamp at its contact, not a mass on the vibrating tip.
- **Arundo donax (MDPI 2025)**: outer-layer cane 670-1060 kg/m^3: the blade estimate ~2.5-3.5 mg.

## L-D: the blade as a beam, Gazengel's lip at its contact (`scripts/oboe_blade.py d0 | d2-check | d2-cone | d2-inst`)

**D0, the blade alone (`d0.json`).** A tapered cane cantilever (25 Euler-Bernoulli elements, clamped at the tie):
free length 25 mm and tip width 7.2 mm (Vergez et al. 2003 Fig. 4, an IRCAM oboe reed), tie-on width 5.1 mm (Salter),
cane 870 kg/m^3 and 20 GPa (Arundo reed samples 779-963 kg/m^3, 15-25 GPa: MDPI Materials 18, 2759, Table 1), the
scrape's thickness provisional (tip 0.10, heart 0.33-0.38, back 0.50, bark 0.60 mm), the cane's damping ratio 0.02
(provisional). One scalar fitted to one figure: the bending stiffness x **20.8** so the static tip response gives
Almeida 2007's k_s 1.04e10 Pa/m^2 (two blades closing an ellipse). That factor is about what the gouged cane's arc
section explains (a ~1.3 mm sagitta across 7 mm against ~0.35 mm of thickness: ~10-20x a flat strip's; an estimate).
**Prediction: the free first mode at 4.4 kHz, against the played reed's measured ~3 kHz ringing** (Almeida 2002 Fig.
10), 46 % high: passable for a provisional scrape with no air loading on the blade. The free cane weighs 61 mg a
blade; the first mode's tip modal mass is 10 mg.

**D1, Gazengel's lip at the contact (3, 5, 8 mm from the tip).** The tip's response (re its static), dB:

| lip (tension), contact | 233 Hz | 1 kHz | 2 kHz | 4 kHz | phase at 233 Hz | static x |
|---|---|---|---|---|---|---|
| none (the free blade) | 0.0 | +0.5 | +2.0 | +15.3 | -0.1 deg | 1 |
| small, 5 mm | +5.4 | -23.7 | -43.1 | -43.9 | -61 deg (a lip-mass mode at 249 Hz) | 1.22 |
| medium, 3 / 5 / 8 mm | -0.6 / -0.4 / -0.1 | -9.8 / -9.5 / -8.1 | -19 / -22 / -24 | -26 / -42 / -22 | -39 / -33 / -24 deg | 2.7 / 2.2 / 1.7 |
| high, 3 / 5 / 8 mm | -0.3 / -0.4 / -0.3 | -4.4 / -5.2 / -4.9 | -10 / -14 / -13 | -15 / -28 / -14 | -26 / -21 / -16 deg | 10.2 / 6.7 / 3.8 |

At small tension the 6.3 g lip makes a lip-mass mode at 215-315 Hz (E2's pitch-capture trap); at medium and high
tension the lipped blade is an overdamped low-pass, -5 to -24 dB at 1-2 kHz, with 16-39 deg of lag at A#3. Gazengel's
lipped single reed kept damped modes near 1.2 and 4 kHz; this blade keeps none (its lip is lumped at one node and much
heavier than the blade's tip).

**D2's controls (`d2-check`).** The Newmark stepping in the loop's hooks gives the static law within 8e-4 of S0 on a
slow ramp and the beam's direct response within 0.1 dB at 233 Hz, 1 kHz and 3 kHz, with and without the lip.

**D2 on the A#3 cone (`d2_cone.json`; held breaths, gamma 0.15-0.45; flow top / pitch at gamma 0.45):**

| reed | speaks from | flow top, pitch at 0.45 |
|---|---|---|
| today (A#3's cell) | 0.25 | -25.6 dB, -26 c |
| the free beam blade, no lip | 0.33 | -13.7 dB, +14 c (a light 4.4 kHz blade with the cane's 2 % damping: brighter) |
| Gazengel's lip, medium / high tension, at 3 / 5 / 8 mm | only 0.45 | -15 to -27 dB, **-44 to -52 c**: never darker than today |
| small tension, or high tension at 3 mm | intermittently | not the note (h1 30-80 dB under today's, the power above 4 kHz) |

**L-D as built is ruled out.** A measured human lip (2-6 g, 6-29 N s/m) lumped on a blade whose tip modal mass is 10 mg
freezes it: the lag it adds at f0 (16-39 deg) takes away the reed's negative-resistance drive, so the reed doesn't speak
in the oboe's breath range and plays 44-52 c flat where it does. Real reeds speak with lips on, so what decouples the
vibrating cane from the lip's bulk must be the contact's local compliance, the soft tissue between blade and lip, which
no source measures on a reed (Gazengel's lipped single reed keeps damped modes at 1.2 / 4 kHz, but with an artificial
lip he finds less damped than a real one). The instrument run is skipped (the isolated test doesn't speak).

## Also read: Yamamoto, Sannomiya & Takahashi 2025 (Acoust. Sci. & Tech., `cache/woodwind/sources/oboe/`)

A CT-scanned classical oboe (~1800) printed in PLA and wood-PLA: the replicas' harmonics (h1-h15, a professional
player) differ only slightly from the wooden original's and listeners barely tell them apart: the bore's material
doesn't set the tone (as ruled out before). They can't separate the body from the reed (each design played its own
reed); their cepstral estimate of the reed's source differs between reeds (Fig. 16). No impedance, no internal pressure.

## The user's ear on `listen/` (2026-12-04)

- `As3_cone_b_lip_gamma0.33` "darkens a bit" (measured -12 dB on top); `As3_cone_c_lip_gamma0.15` "darkens immensely,
  more than the real oboe" (a near-sine, -115 dB, against Iowa -47 / Philharmonia -70); `C4_b_lip_blade` "doesn't seem very
  dark" (-29 against Iowa -40 / Philharmonia -56: halfway); the D4 pitch capture a semitone low and not dark. The ear
  agrees with the top measure everywhere.
- Iowa and Philharmonia differ widely themselves (top at mf: A#3 -47 / -70, C4 -40 / -56, D4 -32 / -52): the real target is
  a band 15-25 dB wide (players, reeds, rooms, microphones, MP3), not a number. The model's -20 to -27 sits outside it.

## The contact swept (`scripts/oboe_blade.py c0 | c1 | c2 | c4 | c-listen`; docs/OBOE_CONTACT_SWEEP_HANDOFF.md)

The lip behind a contact layer (`Beam.add_lip_contact`): Gazengel's lip mass M_L on the teeth (K_L = 1 / c_L, R_L,
Table 1's three tensions) joined to the blade's node at the contact's place through a spring k_c and a damper r_c, the
two unknowns. Checks: k_c 1e13 gives `add_lip`'s lumped lip within 5e-7 (1e11: 5e-5), k_c -> 0 the free beam within 3e-8
(`tests/test_oboe_blade.py`); the Newmark stepping within 0.1 dB of the beam's own response with the contact
(`d2-check --names`); in the loop on the cone k_c 1e11 gives L-D's `lip_high_5` rows exactly and k_c -> 0 the free beam's
exactly (`c1_regress.json`; L-D's `lip_medium_5` at gamma 0.45 moves, a marginal state whose h1 is 49 dB under the
strongest line). The blades' closing contact is damped on the free cane's first-mode tip mass (10 mg) when the lip sits
behind a layer (`m_tip_rule` "free"): the lipped system's first mode can be the lip's own, with almost no tip motion.

The grid (each value's source in the code): k_c 50-30,000 N/m, 10 log steps (E A_c / h_c with E 33.7-303 kPa, Luboz 2014
/ arXiv:2404.05056; A_c 2-10 mm x 6.5 mm; h_c 0.5-8 mm, Alkhalaf 2015: 55-39,000); r_c 0.02-2 N s/m, 7 log steps
(flesh's Q 0.46-1.8, Velut 2017; the shear wave's rho c_s A_c 0.045-0.67); the place 2 / 3 / 5 / 7 / 10 mm from the tip;
Gazengel's three tensions: 1050 contacts. Measured cost: 11.8 s a cone run, 10.8 s an instrument note, ~2 s each of
throughput on 14 workers.

**The funnel**

| stage | survive | what killed the rest |
|---|---|---|
| c0, the mechanical screen | 544 / 1050 | 230 a tip peak below 600 Hz at >= -3 dB (the lip's mass mode), 414 no mode left at 2.5-5.5 kHz (the lip locks the blade, L-D) |
| c1, the A#3 cone (the note at gamma 0.33 and 0.45, within 25 c of today) | 15 / 544 | 410 not the note at 0.45 (365 the octave: the light blade's habit, as the free beam's), 108 off pitch, 24 silent at 0.33 |
| c2, the instrument A#3-E5 at mf (notes, +-15 c of the main oboe, no capture) | 0 / 15 | every one: C4 +39 to +42 c, A4 -49 to -51 c, D4 / E4 / G4 the third harmonic strongest (h1 17-23 dB under it, "unpitched") |
| c3, the mf top inside the Iowa-Philharmonia band (+-3 dB) | 0 / 15 | every note 10-33 dB above the band's bright edge (A#3 +29.5, C4 +23, G4 +24.6, C5 +12.4) |
| c4, pp / ff (median rise mf -> ff >= 6 dB, none darker; Iowa's median +9.0, Philharmonia's +15.7) | (none reached) | probe on three c1 survivors: no rise (tops wander a few dB, drop where the regime changes), none speaks at all three dynamics |

The band (`c_band.json`, top at mf): A#3 -50.2 / -72.0, C4 -41.4 / -55.9, D4 -33.2 / -53.3, E4 -41.1 / -58.1, G4 -33.7 /
-65.4, A4 -40.5 / -53.6, C5 -27.2 / -46.7, E5 -40.1 / -65.1 (Iowa / Philharmonia); today's main oboe -18.6 to -26.8.

**Correction (later the same day):** these band edges are fixed-f0 readings (`_nasal`), which underread the real players
(their pitch wanders; harmonic k k times as far): frame-wise (`oboe_source.framewise_top`, `c_band.json`'s `_fw`) the band
is A#3 -45.7 / -55.7, C4 -37.3 / -44.7, D4 -32.5 / -46.7, E4 -39.1 / -45.9, G4 -33.3 / -45.2, A4 -37.3 / -48.1, C5 -26.4 /
-46.7, E5 -38.6 / -55.2. Every verdict above stands (the survivors' bright side barely moves), but the gaps to the
players are 2-24 dB, not 10-33; the earlier sections' players' tops are fixed-f0 too.

- **No contact in the screened set darkens the cone.** At gamma 0.33, 520 of 544 speak as the note, the top -23.2 to
  -13.4 dB (median -16.5) against today's -19.2: the free beam (-14.7) darkened 0-8 dB by the layer's damping, never past
  today. The 15 that pass check 1 agree only on r_c (0.43 or 0.93 N s/m: twelve and three), scattered over k_c (50-14,700
  N/m), place (2-7 mm) and tension; they all play 18-25 c sharp of today on the cone, and on the instrument as bright as
  today or brighter (G4-E5 -9 to -16 against -20 to -24).
- **The darkness the sweep found is the screen's rejected corner, and it captures the pitch** (`c1_rejected.json`,
  `c2_rejected.json`, probes outside the funnel). The darkest cone takes are Gazengel's soft "small" lip (6.3 g on 3,300
  N/m) held stiffly at 10 mm (k_c 30,000, r_c 0.43-0.93): -31 / -38 dB at gamma 0.33, 12-19 dB darker than today at the
  same fundamental and within 5 c of its pitch, but the describer hears a warble, and at 0.45 it is back to -20.7. On the
  instrument the same contacts lock to the lip mass's mode: C4 / D4 / E4 peak at 255 / 274 / 320 Hz off their harmonics,
  A4-E5 all at 435 Hz, every note but A#3 unpitched, A#3 itself -20.7 (today -22.2). This is E1 / E2's heavy reed again.
- **Why** (the layer at the reed's frequencies): the lip's bulk on the contact resonates at sqrt(k_c / M_L) / 2 pi <= 620
  Hz for every k_c in range, so at kHz it is inertial ground and the layer is a spring and a damper from the blade to
  ground, i.e. the damping E0 / E1 already measured (2-3 dB). The three outcomes over the whole range: a soft or lightly
  damped layer leaves the free blade (bright, the octave at higher breath); a lossy layer locks the lip to the blade (L-D:
  stops, or flat); a lip mode near f0 rounds the pulse every round trip (dark on the A#3 cone) and captures the pitch on
  the instrument. No contact inside the physical ranges gives the middle: robustly darker with the pitch held. The
  survivors are not scattered over a dark region; there is no dark region that passes check 2.
- No contact makes Gazengel's lipped single reed's ~1.2 kHz mode (0 of 1050 with a peak at 0.9-1.6 kHz); the 2.5-5.5 kHz
  mode survives in 544 (mostly 4.0-4.7 kHz: the free cane's 4.4).
- A confound, for the record: with `blade=True` every note plays one beam blade (A#3's static law per note through
  `sigma`, no per-note dynamics), which E2 already found doesn't hold the pitch (C4 +40, A4 -50 here). Retuning it per
  note (the reed's volume, allowed by the handoff) would not move check 3's 10-33 dB, so it wasn't run.

### Listening (`listen_contact/`; ~1 s, dry, -20 LUFS each)

`b_damped_contact` = `c_high_3_k1750_r0.431` (a c1 survivor); `c_soft_lip_stiff_contact` = `c_small_10_k30000_r0.928`
(the screen's rejected dark corner). Measured on the files (top / 2-3 kHz dB, pitch):

| file | top | 2-3 kHz | pitch |
|---|---|---|---|
| `As3_cone_g0.33_a_today` / `_b_damped_contact` / `_c_soft_lip_stiff_contact` | -22.4 / -19.0 / **-38.6** | -10.9 / -9.7 / -21.6 | -17 / +2 / -11 c |
| `As3_mf_a_today` / `_b_` / `_c_` | -22.3 / -20.7 / -21.0 | -9.6 / -8.3 / -9.2 | -30 / -30 / -29 c |
| `As3_mf_z_iowa` / `_z_philharmonia` | -50.2 / -72.1 | -28.0 / -30.4 | |
| `C4_mf_a_today` / `_b_` / `_c_` | -20.3 / -18.5 / -12.2 | -8.2 / -9.4 / -8.0 | -2 / +39 / captured |
| `C4_mf_z_iowa` / `_z_philharmonia` | -41.4 / -56.0 | -25.3 / -25.9 | |
| `E4_mf_a_today` / `_b_` / `_c_` | -18.7 / -19.1 / -7.4 | -9.1 / -10.7 / -7.8 | +6 / -14 / captured |
| `E4_mf_z_iowa` / `_z_philharmonia` | -41.2 / -58.1 | -23.4 / -30.6 | |

The describer: the cone's `c_` a warble, today's and `b_` notes; C4 `b_` / `c_` unpitched; on E4 it reads every file,
the real players' too (octave, squeaks), as not a note: its known limit on low notes. Listen for: the cone's `c_`, what a
lip mode near f0 does to the colour (dark, warbling); `b_` against today, the damped contact's near-nothing; C4 / E4 `c_`,
the capture.
