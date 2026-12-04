# The oboe's source: darker and smoother (docs/OBOE_SOURCE_HANDOFF.md, 2026-12-04)

`scripts/oboe_source.py t1 | t2 | t3 | t4 | t5 | t7 [and -listen]` and `scripts/oboe_source_probes.py` write everything here. Nothing in the
engine changed: step 3's probes patch `double_reed.simulate`'s source in a namespace of their own
(`probe_simulate`; every term off reproduces today's reference to 0.0).

## The short of it

- **Step 1: there is no excess noise on the low notes.** The radiation session's "C4 +14 dB between the
  harmonics" was the measure: `oboe_smoothness.py` masked only h1-h20 and summed to 8 kHz, so on C4
  (h20 = 5.2 kHz) the model's strong h21-h30 counted as noise (fixed: every harmonic below 8 kHz masked).
  Measured properly, A#3-E4 at mf: model -41 to -47 dB, Iowa -37.6 to -40.2. The model is the
  *cleaner* one; its floor (-63 to -68 dB re the harmonics, Iowa's -57 to -61) is its breath noise
  (-80 to -113 without it), and Iowa's extra energy sits in sidebands ~8-10 Hz off each harmonic
  (aperiodic -18 to -21 dB, the model's -39 to -41): the player's motion, the "frozen sound".
- **Step 2: the breath doesn't change the source's colour.** Held in its mf cell, a note's top (4-16
  kHz share) moves 0.2-0.6 dB per dB of breath (E5 -1), i.e. +0.2 to +0.6 dB (E5 -1.2) over Ob1's
  measured mf -> ff breath (+0.6 / +1.0 / +1.4 dB on C4 / G4 / E5), and <= 3 dB over each note's whole
  speaking range (2.6-6.5 dB of breath); the plain cone the same. Iowa's top rises +11.8 / +13.6 /
  +10.2 dB mf -> ff. Once the reed beats (shut 10-15 % of the period from the first speaking breath)
  its spectrum is set. The handoff's "cells hold gamma" is not the reason mf = ff: C4's and G4's
  cells are identical at mf and ff; the measured breath barely rises.
- **Step 3's probes: lips aimed at the overshoot buy ~2 dB; the reed's opening is the lever of the
  right size.**
  - Almeida 2002 Fig. 10 itself, per whole cycle: the bitten opening is 2.2 / 2.3 dB darker over
    h5-h8 / h9-h15 than the free one (+0.3 at h2-h4), overshoot 1.69 -> 1.28 (one digitized cycle each).
  - A one-sided lip cushion reaching that overshoot (1.30-1.38): the top -1.4 / +2.3 / -1.7 dB on C4 /
    G4 / E5; it lifts the reed's ringing toward the real ~3 kHz (G4 1714 -> 1920 Hz, E5 2286 -> 3429).
  - Damping alone: -1.4 to -10 dB where the note still speaks, but C4 silent at x4, G4 at x2.
  - The slit's viscosity (Poiseuille in series, l 1-4 mm provisional): -0.4 to -4.5 dB, G4 / E5
    silent at l >= 2 mm.
  - The patches can't go: the measured smoothing silences G4 and brightens E5 +7 dB; the lumped
    volume out too, +12-15 dB and 28-47 c sharp. Nothing probed replaces them.
  - **The opening** (the reed's area stiffness x KS, gamma held: pinched or opened by the lips):
    pinched darker, opened brighter, on every note while it speaks; C4 -18.1 / -20.3 / -24.7 / -26.9
    / -31.4 dB (radiated top) at x0.6 / 1 / 1.6 / 2.2 / 3.0, level 88.5 -> 80.4 dB, +35 c sharp across.
    But today's cells stop speaking or flip past x1.6 on G4 / E5 (x1.3 on D4).
- **Today's mf is Iowa's ff** in the middle register (radiated top: G4 -20.6 vs Iowa ff -20.1, A4
  -24.1 / -24.0, E5 -22.6 / -29.9); the low notes are brighter than even Iowa's ff (C4 -20.3 / -29.7,
  A#3 -22.2 / -42.4).

## t1: the low notes between the harmonics (`t1.json`)

A#3-E4 at mf, 2 s, the settled stretch 1.0-1.7 s (0.35-0.95 s alike), radiated 1 m abeam. "between":
`oboe_smoothness`'s measure (every harmonic below 8 kHz masked); "floor": the median between-bin re the
harmonics' mean bin; variants one at a time.

| | between (dB) | aperiodic (dB) | floor (dB) |
|---|---|---|---|
| model today | -41.5 to -46.7 | -38.9 to -40.7 | -63 to -68 |
| breath noise off | -42.9 to -50.6 | -39.5 to -41.3 | -81 to -113 |
| fingers ideal, attack overshoot off | unchanged | unchanged | unchanged |
| the blades' contact x4 / x0.25 (numerics) | +-1 | +-1.5 | +-1.5 (E4 silent at x4) |
| Iowa mf | -37.6 to -40.2 | -18.2 to -21.2 | -56.8 to -61.5 |
| Iowa pp / ff | -23 to -29 / -36 to -41 | -12 to -19 / -9 to -18 | -48 to -56 / -55 to -61 |

## t2: the cell held, the breath swept (`t2.json`, `t2_summary.json`)

C4, G4, E5; the mf cell (resonance, beating pressure, damping, smoothing, stiffness, the reed's volume)
fixed, the breath x0.6-1.7 of the note's mf (Ob1), on the instrument and on the main oboe's fitted cone
cut to the note; 0.7-1.3 s. The top = the 4-16 kHz share of the harmonics' power (dB).

| | C4 | G4 | E5 |
|---|---|---|---|
| speaks from (x mf breath) / flips at | 0.8 / 1.35 (octave) | 0.9 / - | 0.7 / 1.2 (octave) |
| top's slope, dB per dB of breath (source / radiated) | 0.39 / 0.64 | 0.56 / 0.28 (cone 0.19) | -0.86 / -1.02 |
| over Ob1's mf -> ff breath | +0.2 / +0.4 | +0.6 / +0.3 | -1.2 / -1.4 |
| today, mf -> ff (cells moving) | +0.2 / +0.9 | -0.7 / -0.5 | +0.4 / +1.0 |
| today, pp -> mf | 0.0 / +0.1 | +7.9 / +7.7 | +2.4 / +0.9 |
| **Iowa, mf -> ff / pp -> mf** | **+11.8 / +7.4** | **+13.6 / +13.3** | **+10.2 / +3.3** |
| Ob1's breath mf -> ff | +0.6 dB | +1.0 | +1.4 |

The model's only darkening with dynamic is G4 / E5's pp cells (damping 12,000 1/s, smoothing 1.0): the
patches. C4's cells are the same at every dynamic.

## t3: the probes (`t3.json`, the opening grid `t3_ks.json`)

Radiated top (dB), mf, the Python reference patched; "-": the note doesn't speak (or flips):

| | C4 | G4 | E5 | overshoot (C4 / G4 / E5) |
|---|---|---|---|---|
| today | -20.3 | -20.6 | -22.6 | 1.70 / 1.61 / 1.76 |
| damping x2 / x4 | -21.8 / - | - / - | -26.5 / -29.6 | 1.46 / - / 1.42, 1.16 |
| lip cushion (at 0.7 S0, x1 stiffness, 10,000 1/s) | -21.6 | -18.8 | -23.5 | 1.32 / 1.30 / 1.38 |
| viscosity l 1 / 2 / 4 mm | -20.8 / -21.1 / -22.9 | -25.1 / - / - | - | |
| measured smoothing (patch out) | -20.3 | - | -15.8 | |
| ... and no lumped volume | -10.2 (+28 c) | -5.8 (+47 c) | - | |
| opened x0.6 / pinched x1.6 | -18.1 / -24.7 | -16.1 / -22.9 | -18.8 / -24.6 | |
| Iowa mf / ff | -41.5 / -29.7 | -33.7 / -20.1 | -40.1 / -29.9 | |

The opening over seven notes (`t3 --tag _ks`), radiated top at mf, x0.6 / 0.8 / 1 / 1.3 / 1.6 / 2.2 /
3.0 (cents at x1.6 in brackets): A#3 - / - / -22.2 / -23.1 / -23.3 (0) / - / -; C4 above (+12 c); D4
-19.3 / -23.8 / -26.8 / - / -; G4 -16.1 / -18.9 / -20.6 / -22.1 / -22.9 (+9) / -; A4 -19.2 / -21.9 /
-24.1 / -27.3 / -32.4 / -; C5 -18.0 / -20.8 / -24.0 / -19.6 / -18.2 (+37, unsteady) / -35.5 / -; E5 -18.8
/ -21.1 / -22.6 / -26.7 / -24.6 (+20) / -. Level falls ~2-3 dB per x1.6 of pinch; pitch rises 10-40 c.

## Listening (each file alone at -20 LUFS, dry, 1 m abeam, ~1 s; the describer reads all as notes)

`t2_listen/` (step 2, the breath doesn't change the colour):
- `C4_held_x0.9`, `C4_held_x1.0_mf`, `C4_held_x1.35` (the last flips to the octave): the mf cell at three
  breaths; `G4_held_*` the same, G4 speaks at all three. Listen for how alike they are.
- `*_today_pp_cell` / `*_today_ff`: today's pp (on G4 the heavy-lip patch, 8 dB darker) and ff.
- `*_iowa_mf`, `*_iowa_ff`: the real oboe, mf against ff: the colour change the model lacks.

`t3_listen/` (step 3):
- `G4_a_today` vs `G4_b_lip_cushion_bitten_overshoot`: lips that bring the overshoot to the bitten
  reed's; little changes.
- `C4_a_opened_x0.6`, `C4_b_today`, `C4_c_pinched_x1.6`, `C4_d_pinched_x3.0`: the opening ladder, from
  bright to dark (the pinched ones 12-19 c sharp), against `C4_z_iowa_mf` / `_ff`.
- `E5_a_today` vs `E5_b_pinched_x1.6_lip_cushion` (the closest to Iowa mf's top: -36.4 vs -40.1) and
  `E5_z_iowa_mf` / `_ff`.

Smoothness on these files (`oboe_smoothness.py DIR --glob "*.wav"`): the model's shimmer 0.00-0.09 dB and
jitter 0 c in every variant (Iowa 0.04-0.19 dB, 0.5-1.0 c); between harmonics model -42.6 to -47.6,
Iowa -39.4 to -52.2.

## The user's ear (2026-12-04)

- t2: C4 x1.35 an octave up (as read); C4 0.9 vs 1.0 hardly different; G4's first two the same, x1.35 slightly
  sharp (+5 c); G4 today's pp cell clearly darker than today's ff.
- t3: much more tone change. C4 pinched x1.6 darker, x3.0 more so "although a bit more nasal than the mf Iowa
  reference, but the tone change is encouraging"; E5 pinched x1.6 with the lip cushion "darkened nicely"; G4's lip
  cushion (the bitten overshoot) not darker.

## t4: can a pinched reed speak, and on which embouchure? (`t4.json`; Rust, no engine edit)

C4, D4, G4, E5 at mf, the reed's stiffness x1 / 1.6 / 2.2 / 3.0 (gamma held), its resonance x0.7-1.4 and the lips'
damping x0.5-2 of the cell's (15 embouchures a pinch). Radiated, 0.7-1.3 s; "2-3k": that band's share of the
harmonics' power.

| | x1.0 | x1.6 | x2.2 | x3.0 | Iowa mf: top / 2-3k |
|---|---|---|---|---|---|
| C4: speak (of 15) | 11 | 6 | 2 | 1 | -41.4 / -25.3 |
| D4 | 10 | 1 | 0 | 0 | -33.2 / -23.2 |
| G4 | 12 | 7 | 2 | 0 | -33.7 / -19.1 |
| E5 | 13 | 11 | 9 | 0 | -40.1 / -32.8 |

- The low register can't be pinched on any embouchure in the grid; E5 can, and its x1.6 with the resonance x0.85 and
  damping x2 reaches Iowa mf's top (-39.1 vs -40.1 dB, +7 c) with nothing new in the engine.
- **The nasal band is today's**: C4 at mf has -12.4 dB at 2-3 kHz (Iowa mf -25.3, ff -20.7), +13 dB, hidden under the
  bright top; pinching darkens above 3 kHz and leaves it (C4 x1.6-3.0: -9.8 to -11.6). Only the reed's resonance
  at x0.7 takes it to -23.4 (C4 x1.6), 48 c flat. E5 x1.6: +9 dB there.

Listening `t4_listen/` (each alone at -20 LUFS; the describer reads all as notes): `C4_a_pinched_x1.6` vs
`C4_b_pinched_x1.6_resonance_x0.7_48c_flat` (is the nasal band gone? the second is flat), `E5_a_today` vs
`E5_b_pinched_x1.6_resonance_x0.85_damping_x2` (the buildable E5), against `*_z_iowa_mf`.

### The user's ear on t4 (2026-12-04)

C4 with the reed's resonance x0.7 loses the nasal quality; the pinched E5 "much closer to the real thing, the harsh
buzz is gone", though Iowa's E5 has more "high-frequency nasal energy". Measured (harmonic shares of the total):
Iowa's E5 is carried by h2 with h1 18 dB under it; ours has h1 level with h2 (h1 16 dB too strong; h3-h6 6-9 dB over
Iowa's). C4 at resonance x0.7: h8-h10 on Iowa's (-30 to -37 dB vs -30 to -36), h11-h14 5-10 dB over.

## t5: the low register pinched, with a lower resonance and the reed's volume (`t5.json`; Rust)

A#3-G4 at mf; pinch x1 / 1.3 / 1.6, resonance x0.6 / 0.7 / 0.8 / 1, damping x1 / 2, the reed's lumped volume x1 /
0.75 / 0.5 (the one value tuned on pitch); kept where the note speaks within 15 c of today's pitch; distance =
|top - Iowa mf's| + |2-3 kHz - Iowa mf's| (dB, radiated).

| note | today: top / 2-3k (dist) | best within 15 c | its top / 2-3k (dist) | Iowa mf |
|---|---|---|---|---|
| A#3 | -22.2 / -9.6 (46.5) | x1.6, res x0.8 | -26.5 / -16.0 (35.8) | -50.2 / -28.1 |
| B3 | -24.4 / -16.5 (35.4) | x1.3, res x0.8, vol x0.75 | -30.8 / -19.7 (25.8) | -48.9 / -27.4 |
| C4 | -20.3 / -8.2 (38.2) | x1.6, res x0.8 | -26.6 / -13.8 (26.3) | -41.4 / -25.3 |
| C#4 | -15.7 / -12.6 (28.2) | x1.6 | -17.6 / -16.6 (22.3) | -28.3 / -28.2 |
| D4 | -26.8 / -16.1 (13.5) | x1.6, res x0.8 | -31.4 / -24.6 (3.2) | -33.2 / -23.2 |
| D#4 | -24.2 / -15.4 (21.2) | x1.6, res x0.6, vol x0.5 | -36.9 / -24.5 (5.2) | -34.0 / -26.8 |
| E4 | -18.6 / -9.1 (36.8) | x1.6, res x0.7, damp x2 | -38.8 / -19.2 (6.5) | -41.1 / -23.4 |
| F4 | -14.0 / -13.5 (40.9) | x1.6, res x0.6, damp x2 | -20.7 / -15.3 (32.4) | -43.2 / -25.2 |
| G4 | -20.6 / -8.7 (23.5) | x1.3, res x0.7, vol x0.5 | -22.1 / -13.4 (17.3) | -33.7 / -19.1 |

One setting for all nine: none beats today's (the best uniform settings play 7-8 of 9 notes at distances 27-33,
today 31.6). So the darker mf is per note: D4, D#4, E4 reach Iowa mf; C4, B3, C#4, G4 come halfway; A#3 and F4
resist. These are one take each at mf, not yet checked for attacks, seeds or other dynamics.

Listening `t5_listen/` (each alone at -20 LUFS; the describer reads all as notes): per note `*_a_today`,
`*_b_pinched_...` (its setting in the name), `*_z_iowa_mf`, for A#3, C4, D4, D#4, E4.

## Why the low end stays bright (2026-12-04, the user's question after t5)

The user hears A#3 darken a little, and more toward Iowa as the notes go up. Whatever darkens the real low notes grows
with the sounding air column. Three candidates of that shape, checked:
- **The bell's directivity** (r5's per-note rows): at 4-8 kHz it moves A#3 -2.3 dB, E5 -2.6, alike on every note; not it.
- **Losses along the bore** (the wall loss x1.5 / 2 / 3, the reference patched; `oboe_source_probes.py losses` -> `losses.json`): the opposite pattern.
  At x2 A#3's top doesn't darken (its 2-3 kHz -8 dB), C4 -4, E4 -8, E5 -6; every note 20-50 c flat; G4 silent from x2.
  The wall-loss fit itself is within 4 % of the visco-thermal sqrt(f) to 6 kHz (12-34 % low above 8 kHz).
- **The low notes' opened reed** (Option 1's per-note openings): the notes that resist darkening are the most opened,
  A#3 2.45 mm^2, F4 2.15, C#4 2.77 (halfway); D4 / D#4 / E4, which reach Iowa pinched, keep the reed's own ~1.25 mm^2.
  They were opened because they didn't speak otherwise, and pinched they stop again: the low register's brightness and
  its speaking trouble look like one problem, the reed and tube coupling there (O3: the low notes blown under their
  threshold; an exactly harmonic tube caps the first register).
Not modelled and unchecked: a vent (resonance) hole in the bell (Plitnik & Strong's Table IV lists the bell's keyed Bb
hole only), the bell's shape (two cones), the player's airway (the double reed has no vocal tract).

## The player's airway (2026-12-04, the user: the clarinet has one, try it here)

The clarinet's `tract.py` (Fritz & Wolfe 2005's model on Story's area functions; no oboist's tract has been measured in
the mouth: the studies are of clarinettists and saxophonists) coupled into the double reed in series with the reed,
line for line as `air.simulate` couples it, in `oboe_source.probe_simulate` (`run_probe_variant(..., tract=)`; off =
today's reference to 0.0; on, the mean mouth pressure holds the control: 4313 vs 4315 Pa on G4).
`oboe_source_probes.py tract` -> `t6_tract.json`.
- **The oboe's bore outweighs the tract**: at the staple the tract's impedance is 20-50 dB under the bore's (median
  per band, A#3-E5; within 7-10 dB only at 3-8 kHz minima near its 2.7 / 3.7 kHz peaks); the mouth's acoustic swing is
  33 Pa rms against the staple's 6.2 kPa (-45 dB). On a clarinet the tract's peaks are within 6-15 dB of the bore's.
- **The tone doesn't move**: top +-1 dB, 2-3 kHz <= 0.3 dB (2.6 on C4 pinched with "i"), pitch <= 6 c, on A#3, C4,
  E4, G4, E5 at mf with "ɔ", "ə", "i", today's embouchure and the pinched one.
- **It tips A#3 to its octave**: pinched with any tract shape, today's with "i": the low note already on the edge.
So the airway is not the low register's darkener; it matters only where a note sits on a regime's edge.

The bore's material: the model's tube is rigid and smooth, the wood only in the wall-loss coefficient (visco-thermal,
scaled by the radius); no wall vibration, porosity or moisture. The loss probe above (x1.5-3) didn't darken A#3, so a
lossier wooden bore isn't the missing darkener either (Backus 1964 and Coltman 1971, from model knowledge: the wall
material matters little to a woodwind's steady tone).

## The low register's coupling and colour (2026-12-04, later)

`oboe_source.py t7` -> `t7_As3.json`; `oboe_source_probes.py strasser-tube | cone-resonance | staircase | cone-smoothing |
philharmonia` -> `t8_strasser_tube.json`, `t9_cone_reed_resonance.json`, `t10_staircase.json`, `t11_cone_smoothing.json`,
`philharmonia.json`.

- **Harmonicity is the low register's playability gate.** The A#3 cone (the main oboe's fitted cone cut to the note,
  A#3's mf reed, blown at Ob1's mf breath), stepped by the reed's volume and, separately, by the cone's truncation:
  exactly harmonic (f2/f1 1.985-2.000) it warbles on almost every reed setting, pinched or not; in **f2/f1 ~2.007-2.03**
  it plays a plain note across pinches x1-2 (truncation x1.2, f2/f1 2.013: all 8 settings, -6 c); from 2.05 up it
  squeaks, jumps to the octave or doubles.
- **The designed oboe's resisting notes sit at exactly 2.000; the measured Strasser's at 2.05-2.10.** Input impedance
  f2/f1, A#3 / B3 / C4 / C#4 / D4 / E4 / G4: main 1.992 / 2.000 / 2.000 / 1.998 / 2.002 / 2.008 / 2.053, Strasser
  (Plitnik & Strong's measured bore) 2.103 / 2.098 / 2.082 / 2.066 / 2.048 / 2.017 / 2.025. The main oboe's embouchures
  on the Strasser's tube: A#3-D4 warble, jump or barely sound (out of the window on the other side; its old Bb3 / B3
  warble); E4 / G4 as on the main tube.
- **But the window doesn't darken.** Inside it the cone's source stays near -30 dB top at A#3; the reed's resonance
  1.4-3.2 kHz and damping x1-2 move its bands within 2-3 dB (x4 never speaks; a 3 kHz reed speaks even on the harmonic
  cone, where the cell's 1397 Hz warbled); a slow breath staircase finds no non-beating first register (one threshold
  step at most) and no consistent dark small-amplitude branch; rounding the closure (smoothing to 1.0 x S0) leaves A#3 at
  -31 to -35 and squeaks from 2.0 (E4 reaches -48 at 2.0 x S0 on the near-harmonic cone only).
- **Reality, a second player**: the Philharmonia oboe's single notes (extracted to `real instrument samples/Philharmonia
  oboe/`; MP3, a studio, so absolute numbers run a little dark): top -47 to -72 dB at mezzo-forte over A#3-A4, -37 to -53
  at fortissimo (Iowa mf -28 to -50, ff -20 to -43; the model's mf -14 to -27). So the real low register is 20-40 dB
  darker on top than ours at mf on every note, in two players; Iowa's bright C#4 (-28) is that take's.
- **Reading**: Vergez et al. 2003's artificial-mouth reed (Fig. 12, set aside in the radiation session as "15-25 dB
  brighter than Iowa") is as bright as the model: a reed blown without lips sounds like ours, players are far darker.
  Through the model's path (Benade's measured transformation agrees with it within 2.5-5 dB above the cutoff) the gap is
  the player's mouth acting on the reed: not a sponge on the blades (Fig. 10: 2 dB), not the tract (the bore outweighs
  it), not the breath, the reed's resonance, its damping or the closure's rounding as modelled. The single-reed
  comparison of human and artificial players (web: https://hal.archives-ouvertes.fr/hal-01921285) found the artificial
  mouth right on the pressure across the reed and wrong on its motion, from the lips.
