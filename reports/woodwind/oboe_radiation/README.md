# The oboe's radiation (docs/OBOE_RADIATION_HANDOFF.md, 2026-12-04)

`scripts/oboe_radiation.py` writes everything here. Nothing in the engine changed.

## The short of it

- **Step 3's "path 31-38 dB too bright" was mostly a measurement bug.** `s3-probe` read the model's
  internal pressure at the opening's period, which `opening_figures` rounds to whole samples
  (G4: 246 samples = 390.24 Hz, true 390.11 Hz); over ~214 periods that put the h10-h15 bins off
  their harmonics, reading them 10-29 dB low. Fixed in `oboe_reed_physics.py` (`refined_period`),
  `s3_probe.json` / `s3_transfer.json` re-run. Corrected: the path h10-h15 is +10-20 dB "re h1"
  over Iowa / Fig. 12, and that comparison is ill-conditioned anyway (below).
- **The model's path is linear, passive physics and checks out.** r1: the engine's grid solved in the
  frequency domain equals the time-domain run's transfer within ~1-3 dB at every harmonic, with or
  without the holes' jet loss. r2: above ~3 kHz the radiation loads take about half of the power
  entering the bore at the staple's end (the rest is wall loss), i.e. the model already sits 3-4 dB
  under the ceiling a passive bore allows. No radiation physics can take 10 dB off there.
- **Radiation owns a few dB, not the brightness.** The bell's monopole over-radiates above ka ~ 2
  (~6 kHz) by (ka)^2 / 4 in power, and real bells beam; the bell's directivity on the oboe's body
  (r4, BEM by reciprocity) moves 4-8 kHz by -2 dB abeam and +3 dB at a frontal place; above 8 kHz
  it takes -11 dB abeam, much of it a uniform piston's null a real bell would soften.
- **Through the validated path, Iowa asks for a darker source, not a brighter one** (r3): the model's
  internal spectrum is +5 / +11 / +15 / +12 dB too bright over 2.5-4 / 4-6 / 6-9 / 9-16 kHz at mf,
  +4-8 dB at ff, and identical at both. Vergez et al.'s Fig. 12 trace is 15-25 dB brighter than
  either: not usable as a source reference at those levels (one artificial-mouth trace, its pressure
  axis can't be Pa, its dynamic unknown). The brightness is the source's, mostly its missing mf.

## r1: the path alone (`r1`, `r1.json`, `r1.png`; `r1-compare`, `r1_compare.json`)

`tube_solution`: `double_reed.simulate`'s grid (nodes' volumes with the reed's lump and the closed
chimneys, the cells' masses and wall losses, each open hole an inner mass plus its viscous loss into
R || L, the bell's R || L), driven by a unit flow at the reed's node, solved in full (Thomas on the
tridiagonal system; its input impedance equals `oboe_design.input_impedance` to the last digit);
radiated as the references sum it (`monopole_sum`). Against the Python reference with a probe at
`od.X_UPPER` (75 mm), harmonics by least squares at the measured f0, G4 / F#4 / A4 / C5 at mf:

| | td - fd, h1-h9 | td - fd, h10-h15 |
|---|---|---|
| as played | 0 to -3 dB (one -10 at C5 h8, -60 dB down) | 0 to -3 dB |
| holes' jet loss off (`HOLE_LOSS` 0) | 0 to -2 | 0 to -3 |

The played f0 sits on the steep side of a deep dip of the transfer (at a resonance the internal
pressure peaks): "transfer re h1" moves by many dB with a few cents of where h1 lands, in the model
and in reality alike. That is why per-harmonic model-vs-real path numbers scatter by +-10-20 dB.

Corrected step-3 comparison (`r1_compare.json`), model minus real, means over harmonics:

| | internal vs Fig. 12, h2-4 / h5-9 / h10-15 | radiated vs Iowa | path |
|---|---|---|---|
| G4 mf | +1.3 / -5.3 / -12.0 | -10.8 / -10.9 / +5.0 | -12.1 / -5.7 / +17.0 |
| G4 ff | +0.7 / -5.1 / -11.9 | -4.6 / -5.1 / -0.6 | -5.3 / 0.0 / +11.2 |
| F#4 mf | -0.8 / -4.9 / -11.1 | -5.7 / 0.0 / +8.5 | -4.9 / +4.9 / +19.6 |
| F#4 ff | -1.2 / -4.8 / -11.8 | -2.4 / +8.2 / -2.2 | -1.2 / +13.0 / +9.6 |

## r2: energy audit and directivity (`r2`, `r2.json`, `r2_summary.json`, `r2.png`)

Unit flow at the reed, all re the pressure at X_UPPER, band means (300-700 / 0.7-1.5k / 1.5-3k / 3-6k
/ 6-12k Hz), G4 (F#4, A4, C5 alike):

| | | | | | |
|---|---|---|---|---|---|
| abeam, dB | -76.2 | -74.4 | -69.3 | -63.9 | -60.8 |
| monopoles' power average | -76.4 | -71.8 | -65.7 | -63.2 | -60.3 |
| ceiling (all power in radiated, uniformly) | -59.4 | -61.3 | -60.3 | -60.1 | -60.1 |
| share of the power in taken by the radiation loads | -20.1 | -10.9 | -4.6 | -3.0 | -3.1 |
| the far field's share (monopole formula) | -18.5 | -10.4 | -5.1 | -3.1 | **-0.1** |
| bell's share of the loads' power | -48 | -6.6 | -3.0 | -1.2 | -0.8 |

Above 6 kHz the monopoles' far field carries twice the power the loop's loads take: the bell's
monopole formula gives (ka)^2 / 4 x its load's power (a = 16.9 mm: +3 dB at 8 kHz, +6.5 at 12 kHz).
By angle (re the power average, 3-6 / 6-12 kHz): bell axis +4.2 / +5.2, 45 deg +0.9 / +1.8, abeam
-0.7 / -0.5, behind -1.7 / -1.6. Among point monopoles the listener's place moves bands by <= 5 dB.

## Reality (literature, step 2)

- Benade, *Fundamentals of Musical Acoustics* (2nd ed., Dover 1990) sec. 22.4, Fig. 22.5: the
  internal-to-external transformation rises 6 dB/octave up to the tone holes' cutoff f_c, flat above
  it (dips at the air column's resonances); above ~1.5 f_c the sound beams along the axis "as if
  from the bell". Fig. 22.7 (and KMA No. 29, 1980, Fig. 7, web:
  https://www.speech.kth.se/music/publications/kma/papers/kma29-ocr.pdf): a conservatory oboe's f_c
  ~1450-1500 Hz in the low register (read off the figure), 1900 Hz at C5.
- Patynen & Lokki 2010, Acta Acust. united Acust. 96, 138-167 (web:
  https://users.aalto.fi/~ktlokki/Publs/patynen_aaua_2010.pdf), the oboe (pp. 143-147, Figs. 8-10):
  omnidirectional at 250 Hz; from 1-2 kHz a beam toward the bell (downward); front-to-back > 12 dB
  above 1 kHz; dynamics barely change it. Fig. 10 read by eye (contour bands, +-1 step), re each
  band's maximum: 4 kHz front-down (+-36 / -53 deg) 0 to -3, front (0 / +11) -6 to -10, side
  (+-72 / +11) -10 to -15, back -15 to -20.
- Fletcher 1999, Rep. Prog. Phys. 62, 739-740 (web:
  https://newt.phys.unsw.edu.au/music/people/publications/Fletcher1999a.pdf): the oboe's radiated
  envelope falls ~12 dB/octave above its ~1500 Hz cutoff (the beating reed's source times the
  transformation).
- Iowa MIS oboe (web: https://theremin.music.uiowa.edu/MISoboe.html): Howarth S5, 1997, anechoic,
  a KM 84 cardioid at 5 ft; no angle stated ("in front of the performer" is stated only for the
  post-2011 setup, MIS.html).
- Not opened (fetch by hand if wanted): Meyer, *Acoustics and the Performance of Music* (2009) sec.
  4.3.2 p. 143, the oboe's directivity, https://link.springer.com/book/10.1007/978-0-387-09517-2 ;
  Benade & Kouzoupis 1988, JASA 83, 292, https://pubs.aip.org/asa/jasa/article-abstract/83/1/292/796252 ;
  the TU Berlin directivity database (Shabtai et al., JASA 141, 1246, 2017: a modern oboe on a 32-mic
  sphere, SOFA), the per-microphone data Patynen's paper lacks.

Against Benade the model's power-averaged path keeps rising above f_c (+2.5 dB from 1.5-3 to 3-6 kHz,
+5 to 6-12 kHz; ~3 of it the bell's monopole past ka 2): the size of what the radiation owns.

## r3: the source a real oboe needs (`r3`, `r3.json`)

Iowa's radiated harmonics minus the model's path (smooth power average; abeam alike within 4 dB),
as band shapes (share of the harmonics' power), mean over A#3-E5, against the model's internal
pressure at X_UPPER (bands 0-0.7 / 0.7-1.5 / 1.5-2.5 / 2.5-4 / 4-6 / 6-9 / 9-16 kHz):

| | | | | | | | |
|---|---|---|---|---|---|---|---|
| mf: model internal - needed | +1.9 | -4.0 | -1.4 | **+5.4** | **+10.7** | **+14.8** | **+11.9** |
| ff: model internal - needed | +0.2 | -2.6 | +4.4 | +4.4 | +4.6 | +7.7 | +3.5 |
| model internal, mf and ff | -0.4 | -14.4 | -17.8 | -27.8 | -40 | -53 | -62 to -66 |
| Vergez Fig. 12 (G4 / F#4) | -1.2 | -6.7 | -15.3 | -21.6 | -28.6 | | |

## r4, r5: the bell's directivity on the body, and the candidates (`r4-directivity`, `r5`)

`bell_mesh`: the oboe's outside as a body of revolution (`varimu/mics/bor.py`), the bell's mouth a
uniform piston, the bell's outside its bore + 4 mm, the joints 12 mm in radius (provisional: model
knowledge); D = the mouth's mean blocked pressure from a point source 1 m away over its free field
(reciprocity), cached in `cache/woodwind/oboe_radiation/`. dB re a monopole:

| Hz | 1k | 2k | 3k | 4k | 6k | 8k | 12k | 16k |
|---|---|---|---|---|---|---|---|---|
| 0 deg (bell axis) | +0.7 | +2.2 | +4.1 | +6.0 | +7.9 | +7.6 | +6.4 | +6.8 |
| 60 deg | +0.1 | +0.9 | +1.8 | +2.6 | +2.1 | -0.8 | -10.7 | -16.5 |
| 90 deg | -0.3 | -0.3 | 0.0 | -0.2 | -2.4 | -7.1 | -32.3 | -17.4 |
| 120 deg | -0.4 | -1.0 | -1.4 | -2.0 | -5.0 | -10.7 | -27.0 | -20.6 |
| power average | -0.1 | +0.2 | +0.8 | +1.3 | +1.0 | -1.1 | -5.5 | -8.0 |

(the abeam listener sees the mouth at 108 deg). The holes stay monopoles (their shadowing by the body
isn't axisymmetric: a few dB, not modelled). On the main oboe as played (the Rust loop's flows,
radiated afterwards), model - Iowa, mean over the 8 notes, bands 50-1.5k / 1.5-4k / 4-8k / 8-16k:

| | mf | ff |
|---|---|---|
| today: monopoles, 1 m abeam | +0.7 / +3.2 / +13.5 / +13.8 | -0.6 / +3.5 / +4.3 / +6.7 |
| bell's directivity, abeam | +0.8 / +2.9 / +11.2 / +2.6 | -0.5 / +3.2 / +2.1 / -4.7 |
| monopoles, "front" (5 ft, 45 deg off the bell's axis: an inference) | -0.9 / +5.4 / +11.5 / +12.5 | -2.1 / +5.7 / +2.2 / +5.6 |
| bell's directivity, front | -1.3 / +6.1 / +14.5 / +10.6 | -2.6 / +6.4 / +5.3 / +3.7 |

Faults can't change (the loop is untouched); the describer reads every listening file a note.

### Listening (`r5_listen/`, each file alone at -20 LUFS, dry, ~1 s)

`r5_<note>_mf_<variant>.wav` for C4, G4, E5: `abeam` (today), `abeam_bellD`, `front`,
`front_bellD`, and `iowa`. Listen for how little the radiation's choices change the tone against how
far all of them are from Iowa: the top's change (abeam_bellD, mostly above 8 kHz) is a softening of
the sizzle, not the "softer, subdued" mf.

## "Smoother": a first check (`scripts/oboe_smoothness.py r5_listen`)

The user hears the real oboe as darker *and smoother*. On the r5 files at mf (one take each, the middle 60 %,
46 ms frames; `abeam` today, `front_bellD` the frontal listener with the bell's directivity):

| note | file | envelope jaggedness (dB) | shimmer (dB) | jitter (c) | between harmonics, 0-8 kHz (dB) | h8-h12 re max (dB) |
|---|---|---|---|---|---|---|
| C4 | abeam | 5.2 | 0.01 | 0.00 | -27.2 | -9 to -14 |
| C4 | front_bellD | 4.7 | 0.01 | 0.00 | -28.8 | -6 to -12 |
| C4 | iowa | 9.2 | 0.19 | 1.02 | -41.6 | -27 to -34 |
| G4 | abeam | 28.2 | 0.01 | 0.00 | -47.5 | -4 to -39 (comb) |
| G4 | front_bellD | 9.2 | 0.01 | 0.00 | -46.2 | -10 to -16 |
| G4 | iowa | 7.7 | 0.11 | 1.00 | -42.4 | -10 to -34 |
| E5 | abeam | 12.3 | 0.04 | 0.00 | -46.0 | -25 to -37 |
| E5 | front_bellD | 11.7 | 0.04 | 0.00 | -48.1 | -29 to -45 |
| E5 | iowa | 14.4 | 0.13 | 0.65 | -52.2 | -52 to -65 |

(jaggedness: rms of the second difference of the median h1-h20 levels; shimmer: frame-to-frame level change of
h1-h10; jitter: f0's spread after a linear trend; between: energy outside +-f0/6 of every harmonic re theirs.)

So "smoother" is at least four things, none of them the radiation's except one:
- **the top's slope** (h8 up 10-25 dB too strong): the same thing as the darkness, the source's;
- **noise between the harmonics on the low notes** (C4 +14 dB over Iowa; G4 / E5 within ~5 dB): a rough, grainy
  low register, not yet traced (breath noise, a quasi-periodic regime, or the reed's beating);
- **a frozen sound**: the model's levels change 0.01-0.04 dB frame to frame and its pitch not at all, the real
  player's 0.1-0.2 dB and 0.7-1 cent: the player's, after the instrument (the rule);
- **the monopole comb abeam** (G4's h7 / h9 notches, jaggedness 28 vs 8): gone at a frontal listener with the
  bell's directivity (R-A + R-B), the one place radiation matters.
