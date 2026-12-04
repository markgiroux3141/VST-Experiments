# The oboe's darkness, audited (2026-12-04, Claude Fable 5.2)

Probes for [docs/fable/OBOE_DARKNESS_FINDINGS.md](../../../docs/fable/OBOE_DARKNESS_FINDINGS.md), which has the
reasoning. `scripts/oboe_darkness.py` wrote everything here. Nothing in the engine changed. "Top" is the 4-16 kHz
share of the harmonics' power, read per 64 ms frame (`oboe_source.framewise_top`'s way).

## Listening guide

All files are dry, -20 LUFS, 48 kHz. `*_z_iowa.wav` and `*_z_philharmonia.wav` are the real players at mf and ff.
The WAVs are not in git (`reports/**/*.wav` is ignored). Write them again with
`uv run --extra fast --extra listen python scripts/oboe_darkness.py listen` (`ff/`, `soft/`, ~1 min) and `... settled`
(`settled/`, ~1 min).

- **`listen/ff/`: is the model's mf the players' ff?** `<note>_a_model_today_mf.wav` beside Iowa's and
  Philharmonia's mf and ff, for A#3, C4, D4, G4, A4, C5. The numbers say D4, G4, A4 and C5 sit on Iowa's ff band by
  band, and A#3 and C4 are brighter than even the ff. Listen for whether the model belongs with the ff files.
- **`listen/settled/`: the same notes with the embouchure settled after the attack.** `<note>_a_model_today_mf.wav`
  is today's note; `_b_` and `_c_model_settled.wav` are tongued exactly as today, then the lips close the slit and
  damp the reed between 0.15 and 0.40 s after the key, with the breath held. Each file is the whole note (1.85 s), so
  the move is audible at the start. The table below says what each state is. Listen for:
  - whether the settled second sounds like the players' mf (E4, A4, C5 and E5 measure on Iowa's mf);
  - whether the low notes (A#3, C4, D4) lose the kazoo (at Iowa's level step they still measure 5-17 dB short of
    Iowa's mf);
  - whether the move itself is a wanted sound or an artefact (A#3's takes ~0.15 s to settle).
- **`listen/soft/`: the embouchure tightened as Grothe measured** (the closing pressure falling with the slit, the
  lips' damping rising, the breath held), G4 at about -2 / -6 / -10 dB and E5 at -2 / -6 dB. This is the path
  toward pp. It darkens about 1 dB per dB.

## The model's mf beside Iowa (`bands`, `bands.json`)

Harmonic power per band as a share of the total (dB), and the level (dB re full scale for Iowa; the model's is
arbitrary).

| note | who | 1.5-2.5 k | 2.5-4 k | 4-6 k | 6-9 k | 9-16 k | top | level |
|---|---|---|---|---|---|---|---|---|
| A#3 | model mf | -7.7 | -13.6 | -23.4 | -30.1 | -34.3 | -22.2 | |
| | Iowa mf | -17.4 | -23.9 | -47.0 | -52.9 | -56.4 | -45.6 | -29.1 |
| | Iowa ff | -11.2 | -19.3 | -33.3 | -39.3 | -43.7 | -32.0 | -24.2 |
| C4 | model mf | -8.3 | -9.6 | -21.3 | -27.8 | -36.4 | -20.3 | |
| | Iowa mf | -11.8 | -24.3 | -37.6 | -53.0 | -55.9 | -37.4 | -27.6 |
| | Iowa ff | -11.4 | -18.0 | -25.2 | -46.1 | -52.1 | -25.1 | -22.4 |
| D4 | model mf | -12.9 | -16.2 | -27.4 | -37.0 | -42.7 | -26.8 | |
| | Iowa mf | -18.1 | -23.6 | -31.9 | -53.2 | -56.0 | -31.8 | -27.4 |
| | Iowa ff | -17.4 | -17.4 | -27.1 | -42.0 | -49.7 | -26.9 | -24.1 |
| E4 | model mf | -10.9 | -9.0 | -19.0 | -29.5 | -42.6 | -18.6 | |
| | Iowa mf | -11.9 | -21.6 | -38.7 | -53.5 | -56.8 | -38.5 | -25.8 |
| | Iowa ff | -15.5 | -15.4 | -34.9 | -46.8 | -49.8 | -34.5 | -22.4 |
| G4 | model mf | -4.9 | -8.7 | -21.3 | -28.6 | -41.0 | -20.6 | |
| | Iowa mf | -3.2 | -11.5 | -33.5 | -46.0 | -49.6 | -33.1 | -30.3 |
| | Iowa ff | -9.0 | -9.1 | -18.0 | -29.4 | -39.9 | -17.7 | -28.9 |
| A4 | model mf | -14.2 | -10.8 | -25.2 | -30.8 | -43.3 | -24.1 | |
| | Iowa mf | -3.8 | -19.3 | -38.2 | -48.4 | -48.5 | -37.5 | -26.7 |
| | Iowa ff | -12.6 | -16.5 | -21.2 | -37.9 | -40.4 | -21.0 | -24.2 |
| C5 | model mf | -8.6 | -7.0 | -24.6 | -33.8 | -41.6 | -24.0 | |
| | Iowa mf | -1.4 | -9.1 | -26.7 | -41.1 | -45.2 | -26.5 | -31.3 |
| | Iowa ff | -7.5 | -7.0 | -19.1 | -29.8 | -33.0 | -18.6 | -31.6 |
| E5 | model mf | -12.5 | -10.8 | -23.0 | -33.4 | -44.0 | -22.6 | |
| | Iowa mf | -18.7 | -26.0 | -38.5 | -58.7 | -58.3 | -38.4 | -21.0 |
| | Iowa ff | -30.7 | -14.9 | -27.2 | -42.3 | -46.7 | -27.0 | -20.3 |

Iowa's mf is 0-5 dB under its ff in level (median 2.9) and 4-16 dB darker on top.

## Continuation, one lever at a time (`morph`, `morph_main.json`, `morph --tube strasser`)

The paths: `relax`, `stiffen`, `pinch`, `open`, `damp`, `breath`, `tighten`, `tighten_damp`, `reed3k` (the script's
`PATHS` says what each moves). The JSON keeps every third frame.

A held note starts on today's mf cell at Ob1's mf breath, then one value moves over 4 s.

- On G4 the top stays between -17 and -26 dB along every path (the breath down, p_M up, the slit closed, the lips'
  damping up) until the last tenths of a second, where the note collapses (the reed stops shutting, the swing falls
  to 0.85-1.0 p_M, and the frames go dark on the way to silence).
- A#3 holds when its slit is closed x2.8 (2.45 -> 0.88 mm^2): in tune (+7 c against today's -30), the top -22.3 ->
  -33.5, the 2-3 kHz band -9.6 -> -14.7, the level -7.7 dB. Attacks from silence had said it stops speaking
  pinched.
- One lever held at its end point goes partway and then the note dies (`frontier.json`'s rows with one factor off
  1). The slit / 1.5 alone: G4 -22.7, E4 -28.6, E5 -31.9 dB at 2-3 dB under today's level; G4 dies at / 3, E4 at
  / 2.2. The damping x4 alone: E4 -23.1, E5 -29.6; G4 dies. The two together give the frontier's table.

## The frontier (`frontier`, `frontier.json`; `frontier --low`, `frontier_low.json`)

From the sounding note to 144 end points (the slit / 1, 1.5, 2.2, 3; p_M x 0.6, 0.8, 1, 1.3; the lips' damping x 1,
2, 4; the reed's resonance x 0.8, 1, 1.25; the breath held), kept when steady (level sd < 0.5 dB, pitch sd < 4 c),
periodic and within 15 c. The darkest top per level step under today's:

| note | today | -1.5..-3 dB | -3..-5 dB | -5..-8 dB | -8..-12 dB | Iowa mf (its step under ff) |
|---|---|---|---|---|---|---|
| A#3 | -22.2 | -24.0 | -28.2 | -29.9 | -39.8 | -45.6 (-4.9 dB) |
| C4 | -20.3 | -23.9 | -26.7 | -28.7 | -30.7 | -37.4 (-5.2) |
| D4 | -26.8 | -25.8 | -27.3 | -26.4 | none | -31.8 (-3.3) |
| E4 | -18.6 | -32.4 | -38.9 | -40.4 | none | -38.5 (-3.4) |
| G4 | -20.6 | -24.4 | -25.8 | -30.7 | -38.1 | -33.1 (-1.4) |
| A4 | -24.1 | -27.5 | -35.8 | -45.5 | -62.0 | -37.5 (-2.5) |
| C5 | -24.0 | -26.6 | -30.8 | -33.9 | -54.0 | -26.5 (+0.3) |
| E5 | -22.6 | -38.2 | -40.5 | -54.3 | -50.1 | -38.4 (-0.7) |

The dark states have the slit at 2/3 of today's (k_s x1.5), the lips' damping x2-4 and the swing at 1.0-1.2 p_M. The
low register's wider grid (the resonance up to x2, the damping to x8) finds nothing darker for C4 and D4.

## The settled states from a tongued attack (`settled`, `settled.json`)

The note is tongued as today; the embouchure moves between 0.15 and 0.40 s after the key. Three seeds give the same
numbers. The describer reads every one as "note" from the onset on. "ff breath" is the same state with the breath
raised by Ob1's ff / mf at the move.

| note | the slit / , p_M x, damping x, resonance x | level | top | 2-3 kHz | pitch | swing | top at the ff breath |
|---|---|---|---|---|---|---|---|
| A#3 | today | 0 | -22.2 | -9.6 | -30 c | 2.43 | |
| | 2.2, 0.8, 1, 0.8 | -7.8 | -29.9 | -13.8 | +13 | 1.43 | -28.2 |
| | 3.0, 0.8, 2, 1 | -10.9 | -39.8 | -17.1 | +16 | 1.03 | -31.9 |
| C4 | today | 0 | -20.3 | -8.2 | -1 | 1.91 | |
| | 1.5, 1, 1, 1 | -2.7 | -23.9 | -9.4 | +10 | 1.56 | -22.6 |
| | 2.2, 1.3, 1, 1 | -4.0 | -26.8 | -12.3 | +7 | 0.96 | -25.0 |
| D4 | today | 0 | -26.8 | -16.1 | -3 | 1.54 | |
| | 1.5, 1, 4, 1.25 | -4.6 | -27.3 | -21.9 | -1 | 1.10 | -28.5 |
| E4 | today | 0 | -18.6 | -9.1 | +7 | 1.39 | |
| | 1.5, 1, 2, 1 | -2.8 | -32.4 | -13.3 | +8 | 1.11 | -27.3 |
| | 1.5, 1, 4, 1 | -3.8 | -39.0 | -16.9 | -2 | 1.09 | -32.5 |
| G4 | today | 0 | -20.6 | -8.7 | -9 | 1.39 | |
| | 1.5, 1, 2, 1 | -4.6 | -25.8 | -13.4 | -9 | 1.03 | -27.0 |
| | 1.5, 0.8, 4, 1.25 | -5.8 | -30.7 | -14.4 | +4 | 1.21 | -29.3 |
| A4 | today | 0 | -24.1 | -19.5 | +2 | 1.36 | |
| | 1.5, 1, 4, 1.25 | -3.9 | -35.8 | -23.6 | +6 | 1.05 | -37.3 |
| C5 | today | 0 | -24.0 | -10.7 | +14 | 1.33 | |
| | 1.5, 1, 1, 0.8 | -2.8 | -26.6 | -15.1 | +7 | 1.04 | -22.9 (unsteady) |
| | 1.5, 1, 4, 1.25 | -4.8 | -30.8 | -16.5 | +2 | 0.99 | -30.6 |
| E5 | today | 0 | -22.6 | -15.9 | +8 | 1.22 | |
| | 1.5, 1, 2, 1 | -2.9 | -38.2 | -21.8 | +12 | 1.01 | -31.9 |

## The census on plain cones (`census`, `census_As3.json`, `census_G4.json`)

240 random reeds per note inside physical ranges (p_M 8-35 kPa, the slit 0.8-3.4 mm^2, the resonance 1.5-4.5 kHz, Q
0.3-3, the closure's smoothing 0.03-1) on cones of four harmonicities, the mouth pressure swept up and back down.

- A#3's cone: 188 play the first register; the median reed's top within 6 dB of its loudest frame is -20.1 dB and
  moves 3.4 dB over the reed's range. 12 have a stretch where the reed never shuts.
- G4's cone: 209 play; median -19.4 dB, 3.8 dB; 6 with a stretch where the reed never shuts.
- The reeds that are dark while loud all have a small slit (0.8-1.9 mm^2) and a heavily damped or rounded closure (Q
  0.3-0.7, or smoothing 0.5-0.9), mostly on a stretched cone. One example on A#3's cone (f2 / f1 2.009; p_M 27.8 kPa,
  slit 1.88 mm^2, 4.4 kHz, Q 0.31, smoothing 0.89): the reed doesn't shut between gamma 0.26 and 0.37, within 1-6
  dB of its loudest, top -42 to -49 dB; beating above that, -37 to -40. Today's A#3 cell on the same cone: -11.

## Checks that came out negative (don't redo)

**Staircases on A#3's stretched cone** (`cone`, `cone_As3.json`; f2 / f1 2.013; today's A#3 cell plays -11 to -16 dB
there). The mouth pressure steps down from 14 to 1.8 kPa; "holds to" is the lowest step that still plays the first
register (the next step down is 0.3-0.5 kPa lower).

| reed (all at 3 kHz unless today's cell) | holds to | top over the first register |
|---|---|---|
| the measured free reed, 35 kPa fit, Q 1 | 5.0 kPa | -14.3 to -11.6 |
| the same, Q 3 | 4.2 | -14.4 to -10.1 |
| the measured free reed, 27 kPa fit, Q 1 | 3.9 | -15.4 to -11.5 |
| the lip law at 20 kPa, Q 1 | 3.3 | -18.1 to -12.2 |
| the lip law at 13 kPa, Q 1 | 12.0 (the octave below that) | -16.1 to -14.9 |
| today's A#3 cell (1.6 kHz, Q 3.4) | 2.7 | -15.9 to -10.6 |
| 27 kPa fit, Q 0.5 / 0.3 / 0.2 / 0.12 | 5.5 / 7.0 / 9.0 / 14.0 | -12.5 to -17.0 |
| 27 kPa fit, Q 1, smoothing 0.07 / 0.3 / 1 / 3 / 10 (rest area held) | 3.9 / 3.6 / 3.3 / 3.3 / 3.0 | -11.5 to -19.7 |
| today's slit at 13 kPa, Q 1, the same smoothings | 2.4 / 2.1 / 1.8 / 1.8 / 1.8 | -10.9 to -15.7 |

Ob1 blows A#3 at 3.8 kPa. So a reed at the measured resonance and the measured free reed's closing pressure holds
the low register about where a player blows it, and neither the closing pressure, the damping nor the closure's
smoothing darkens a wide-open reed. Damping only raises the fold.

**The reed moved to 3 kHz and Q 1 while sounding, on the Strasser's tube** (`morph --tube strasser --paths reed3k
--notes A#3 C4`, `morph_strasser.json`): both notes hold; the top stays -19 / -20 dB.

**Where the top is made** (`closing`, `closing.json`): the share of the energy above 4 kHz that falls within 0.12 ms
of the reed's closing instant (about 5-15 % of the time).

| note | the flow | the staple's pressure |
|---|---|---|
| A#3 | 64 % | 63 % |
| C4 | 76 | 57 |
| D4 | 53 | 50 |
| G4 | 57 | 49 |
| C5 | 57 | 48 |
| E5 | 18 (the reopening 32, the open phase 49) | 14 |

## The tube beside a measured oboe (`fig7`, `fig7.json`)

Almeida 2016's Fig. 7 (a YOB-441, every key released, the reed off), digitized into
`data/datasheets/almeida_2016_fig7.csv` (provenance `almeida_2016.provenance.yaml`; rerun with `--with pymupdf`),
beside the tubes cut at the staple's top, the same fingering. Peaks, Hz and dB re the characteristic impedance:

| | 1st | 2nd | 3rd | 4th | 5th | 6th |
|---|---|---|---|---|---|---|
| measured | 612, +16.6 | 1312, +8.5 | 1576, +5.1 | 2136, +3.2 | 2516, -0.3 | 2812, +6.2 |
| main oboe | 609, +15.7 | 1267, +10.0 | 1539, +10.2 | 2077, +9.9 | 2534, +8.6 | 3045, +7.3 |
| Strasser | 596, +15.8 | 1221, +10.0 | 1526, +8.7 | 2066, +9.2 | 2540, +6.2 | 3054, +7.2 |

The first dip is at 828 Hz (main) and 808 Hz (Strasser), -25 dB; the measured one is near 950 Hz, about -25 dB, read
by eye (the green curve covers it, so the CSV misses it). The paper doesn't say where the measurement plane is or
what area its Z_c uses, so only the shape counts: the model's 3rd to 5th peaks stand 5-9 dB taller.
