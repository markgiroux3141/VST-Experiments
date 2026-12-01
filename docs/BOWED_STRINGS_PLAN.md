# The viola, the cello and the double bass, from the violin

2026-12-01, a plan for later (the user's ask after the violin's ninth session). Nothing is built.
The instruments are the violin's engine and player with new strings, bodies, bows and left hands,
built the way the oboe and the clarinet finally were: replicate, then relax.

## Where things are

- **The violin** is in the worktree `../VST-Experiments-violin` (branch `violin`, **uncommitted**:
  `varimu/violin/`, `config/violin/`, `scripts/violin_*.py`, `tests/test_violin_*.py`,
  docs/VIOLIN_PLAN.md there). Its worktree differs from main in ~800 files by line endings
  only: commit only the violin's files. Everything here builds on it: merging it first is
  decision 1 below.
- **The sources** are in `cache/sources/bowed_strings/` (git-ignored; disk cleanup keeps
  `cache/sources/`): `viola/` 14 PDFs, `cello/` 29, `double_bass/` 20, `shared/` 22 plus
  Artifastring's constant files. Each folder's README has a table per topic with the numbers
  read from each document, its barriers and an assessment; the top README has the summary and
  the fetch list. The user fetched one barrier (Inácio's 2008 thesis, now in `cello/`); the
  rest were paywalled. **Build without them; if a milestone stalls on one, the user finds a
  way to get it.**
- **Tone references**, not downloaded yet: the Iowa MIS viola, cello and double bass sets (arco
  and pizz; every note's URL is in the instrument's README). Fetch them by curl, as the
  violin's pizz set was, into `real instrument samples/Iowa MIS <instrument>/` and
  `.../Iowa MIS <instrument> pizz/` (the folder the violin worktree reaches by a junction).

## The approach: replicate, then relax (the user's rule, 2026-12-01)

The oboe stalled on its documentation: the measured Strasser warbled, G#5 didn't speak, it played
42 cents rms out of tune. It came good when the constraint was relaxed (WOODWIND_PLAN.md "The
designed oboe"): **an instrument that sounds like an oboe**, starting from the replica, with
anything allowed to move. That gave the freedom to sweep, try values and fit, instead of being
anchored to figures nobody published. The clarinet then got the same freedom (four designed
register vents) and became the main clarinet. Here it is the plan from the start:

1. **The replica.** Each instrument first built from its sources as faithfully as they allow:
   every value with its `source` (a paper, `web: <url>`, or `provisional: model knowledge
   (...)`), the Hard rules as for every device. Where sources are thin (most bodies, the bass's
   bowing) the replica uses the violin's measured values scaled by physics, marked as such.
2. **The designed instrument.** Then the constraints relax: a declared list of free parameters
   with bounds (body mode frequencies, Qs and masses, radiating areas, string stiffness and
   damping, the friction curve, the finger's stop, the bow's hair), moved by sweeps and fits
   against the acceptance tests below and by ear. Every moved value is sourced `design:
   optimized` (a fit) or `design: by ear` (the user's choice), as `oboe_design.SOURCE`. The
   replica stays as the foundation and reference (as the Strasser and the Y250 do), and a
   designed version becomes the instrument only by the user's call.

What relaxing never means: no EQ, no filters on the output, nothing a real instrument couldn't
have. The free parameters are physical parts (a body mode, a string's loss, a rosin), only their
values are free. And a designed value is judged against a real recording (Iowa, Wofford's
cellist, ...), never against the model's own agreement with itself.

## What carries over from the violin

Unchanged, new parameters only:
- **The string** (`fd.py`): Bilbao's stiff lossy string, any length / tension / density /
  stiffness / two decay times; torsion as a second grid (`violin.torsion_grids`, off on the
  violin).
- **The bow** (`engine.py`, `thermal.py`): the hyperbolic friction curve, the 10 mm ribbon,
  compliant hair, thermal friction with the hair moving past the contact (`violin.BOW = "full"`).
- **The finger** (`engine.Finger`, a Kelvin-Voigt stop) and **the pluck** (`engine.Pluck`,
  Chadefaux's finger).
- **The body** (`body.py`, `body_fit.py`): a modal state space at the bridge, the vector fit to
  a measured admittance, statistical modes drawn per unit above the fit; the radiation fit
  (`scripts/violin_radiation_fit.py`) to recordings.
- **The player** (`player.py`): strokes from slurs, Guettler-style attacks, crossings, shifts,
  bow changes, vibrato, wander, intonation, pizzicato either hand, scores' notation
  (`perform(strokes=)`), takes at a fixed level (`playback.py`: 0 dBFS = 2 Pa at 1 m).

Violin-specific, to be made per instrument:
- `violin.py`'s four strings of one length (`(LENGTH_M,) * 4`, `OPEN_MIDI`, zips against
  `STRINGS`), its `FINGER` fitted to S08's violin D, `PLUCK_SLIP_S` fitted to Iowa's violin.
- `player.py`'s left hand: tuning in fifths, `TETRA` (a whole step a finger), `BOW_LENGTH_M`
  0.65, `DYNAMICS_POINTS` (Schoonderwaldt's violinists), `BETA_RANGE`, the vibrato's 6.05 Hz /
  15.7 cents, the pizz forces.
- The radiation's area law (x6.67 (300/f)^0.754): fitted on violin notes, never reused.

## BS0: one engine, four instruments

The refactor every instrument needs, done once:
- An `Instrument` spec: strings (each with its own length: the bass's can differ by the
  extension), open pitches, body, finger, pluck, bow (length, hair, ribbon, mass), the player's
  hand (a fingering model, below), dynamics map, vibrato. `violin.py` becomes its first instance.
- Code stays in `varimu/violin/` (renaming the package is churn) with `viola.py`, `cello.py`,
  `double_bass.py` beside `violin.py`; data in `config/viola/`, `config/cello/`,
  `config/double_bass/` mirroring `config/violin/` (`bodies/`, `radiation/`); scripts
  `scripts/<instrument>_*.py`, reports `reports/<instrument>/`, tests `tests/test_<instrument>*.py`.
- The fingering as a model the player calls (`place` / `choose` today): a string and finger
  per note from a hand's span in semitones per position, so the cello's and the bass's systems
  are data, not code paths.

Done when: the violin renders bit for bit as before the refactor (a golden take, e.g. the
Méditation's first bars at seed 2) and its 68 tests pass.

## The viola (VA1-VA5)

The smallest step, so it is BS0's first check. Same hand, longer strings, a body too small for
its tuning.

- **VA1 strings.** Percival 2013 measured two violas' strings (L 363-371 mm, diameters, f0,
  inharmonicity B, decays per mode: `shared/README.md` (b)), with tension / density / E
  estimated; Desvages' table repeats his viola I. Tensions from the makers (Thomastik Dominant
  medium A 6.0 / D 5.0 / G 4.8 / C 4.9 kg; Larsen: `viola/README.md`), all at 370 mm. No viola
  torsion data: the violin's provisional torsion, scaled.
- **VA2 body.** No open viola admittance anywhere. Replica: Maestre, Scavone & Smith 2013 (SMAC,
  `shared/`), a measured 2x2 bridge admittance as plots only (Figs. 4, 7: digitize), with the
  anchors Hutchins (A0 and B1 3-4 semitones above the open middle strings), Coffey (A0 208-244
  Hz over five violas; A0 224 / A1 390 Hz on a 16½-inch), Zopf & Brown (main resonances 320-500
  Hz over 378-420 mm bodies). No Qs or masses: the Stoppani's, scaled. Designed: the Stoppani's
  body with its frequencies scaled by one factor and its masses by size, swept against Iowa's
  viola.
- **VA3 radiation.** Refit to the Iowa viola 1996 set (arco pp / mf / ff; the 2012 set is ff
  only), as `violin_radiation_fit.py`. Directivity: TU Berlin's viola (`viola/data_tub_directivities/`,
  CC BY-SA, a Scheit 41.5 cm viola), for the listener in a room later.
- **VA4 the player.** The violin's fingering (stops scale with the string length by `stop_m`).
  Bowing: Schoonderwaldt 2009 (JASA; his KTH thesis, already the violin's) measured three
  violists: reread its viola columns for the dynamics map. Viola bow ~70 g. Vibrato ~5.5-6.1 Hz,
  ~34 cents low register, ~58 high (from papers citing MacLeod 2008, paywalled). `force_scale()`
  (Schelleng's limits by string impedance; viola ~0.2-0.6 kg/s) as the per-string force.
- **VA5 pizzicato.** No viola pizz measurements: the violin's pluck, its slip refitted to Iowa's
  viola pizz spectra (`violin_pizz.py`'s method).
- **Repertoire:** Telemann's Viola Concerto TWV 51:G9 (IMSLP; links in `viola/README.md`),
  Campagnoli's caprices.

## The cello (CE1-CE6)

The best documented of the three. A new hand, torsion data for once, and the wolf.

- **CE1 strings.** Mansour's 2016 McGill thesis, Table 2.1 (`cello/`): a full Kaplan set,
  tension, mass per length, bending stiffness, inharmonicity, impedance, Valette loss
  coefficients and torsion (D3 758 Hz, 1.8 kg/s; C2 300 Hz, 2.6 kg/s). Percival's three cellos
  (measured L, d, f0, B, decays), Desvages' table (L 69 cm: A3 1.66 g/m 153 N ... C2 21.2 g/m
  172.7 N) and his fitted cello D damping, Lampis 2024's four G strings. Torsion: Mores 2019
  (steel G, 543 Hz), Matusiak 2024 (Dominant G 849.5 m/s, Q 29). Turn torsion on here and
  measure what it does (the violin left it off).
- **CE2 body.** No open dataset, but measured curves to digitize: Inácio 2008's thesis (Fig.
  3.33: a cello's input admittance and a 53-mode synthesis; Fig. 3.44: the bridge mobility, main
  resonance ~196 Hz, zeta 0.7 %, 0.16 (m/s)/N, other peaks ~2 %), Mansour's 67 fitted modes
  90 Hz-2 kHz (Fig. 2.13), Zhang & Woodhouse 2014 (Fig. 6) / Zhang, Woodhouse & Stoppani 2016
  (the wolf-causing mode 171.7-176.5 Hz, Q 13-26 by support, 13.4 held by a player; A0 ~97 Hz;
  peaks 173, 200, 209, 281 Hz; the bridge resonance 1.2-1.5 kHz). Replica: one digitized curve
  through `body_fit.py`. The cello stands on its endpin (the floor's coupling: Guettler's bass
  stage-floor papers): left out at first.
- **CE3 the wolf: an acceptance test, not a feature.** It should emerge from the string's
  coupling to the main body mode, with nothing written for it. Reproduce Inácio's: the C string
  stopped near L/3 sounding ~196 Hz beats, a few mm toward the bridge (218 Hz) doesn't; his
  glissando (bow 40 mm, 1 N, 0.05 m/s) finds the wolf at 237-243 mm from the bridge, hysteretic
  with the glide's direction. Then the wolf's dependence on bow force and position (Mansour
  2017, Zhang & Woodhouse 2018, Gourc 2022). A wolf eliminator (a tuned mass on the afterlength)
  is a later option.
- **CE4 radiation.** Refit to Iowa's cello (the older set at pp / mf / ff, the 2012 set
  anechoic). Wofford 2018's thesis has two cellos' radiativity curves (check the refit against
  them); TU Berlin has a modern cello C2-G6. Below the air mode (~97 Hz) the low notes'
  fundamentals radiate weakly: the refit has to show it, not hide it.
- **CE5 the player.**
  - The hand: semitone per finger in the neck positions (1-2-3-4 spans a minor third), the
    extension (a whole step between 1 and 2), thumb position high on the A and D strings;
    shifts far more often than the violin's. Sources: Duport's fingering method (IMSLP), Hu et
    al. 2025 (vibrato depth by register), Llorens' 18 cellists' intonation (csv in `cello/`).
  - The bow: Wofford 2018 measured a professional cellist over 1297 notes: force 1.7 +- 0.7 N
    (to 9.6), speed 0.34 m/s (to 1.6), bow-bridge distance 70 +- 9 mm. No split by dynamic:
    scale the violin's map by string impedance (cello ~0.5-1.5 kg/s) and check it against
    Wofford's distribution. Hair: Mansour (290 hairs, 70 N, modes 1950 / 75 Hz), Matusiak
    (stiffness 4.83e6 N/m², 10 mm ribbon), Wofford (175-200 hairs, 610 x 10 mm).
  - Schelleng diagrams measured on a bowing machine: Galluzzo 2003, Lampis (Zenodo, 27-44 GB a
    part: don't download whole). The violin's S08 checks, redone against them.
- **CE6 pizzicato.** Mansour, Woodhouse & Scavone 2016 Part 1 (a cello pizz model checked
  against real notes) and Iowa's cello pizz.
- **Repertoire:** Saint-Saëns' "Le cygne", the Prelude of Bach's Suite No. 1 (BWV 1007), Fauré's
  Élégie (IMSLP links in `cello/README.md`).

## The double bass (DB1-DB6)

The thinnest literature and the most new physics: the slap, a stiffer and heavier string, no
measured bowing. The most "relax".

- **DB1 strings.** Lengths, densities, tensions: Guettler's table (orchestral, solo and five-
  string tunings; densities G 6.0-7.3, D 11.0-13.1, A 20.5-23.9, E 37.3-44.1 g/m, tensions
  258-337 N; 106 cm), Desvages' (from Guettler, a solid steel core assumed: E 200 GPa, so its
  stiffness is a guess), Thomastik (Spirocore medium G 30.5 / D 31.0 / A 32.0 / E 33.0 kg).
  Torsion: Wollman, Smith & Wolfe 2010 (E1 strings: first torsional mode 7-11.5 x f1, Q 15-27).
  In situ: Bavu 2005, the E's fundamental decays in 0.45 s (Q 57). Stiffness of rope and
  spiral cores is unpublished: fit it per string to the Iowa pizz notes' inharmonicity (the
  first designed value).
- **DB2 body.** Askenfelt 1982 (STL-QPSR, `double_bass/`): C1 and N ~40-60 Hz, A0 58-68 Hz (65
  typical), T1 100-115 Hz, plate modes 120-400 Hz, bridge humps ~500-600 and ~1500 Hz,
  clamped-bridge modes 600-1800 Hz; driven on the low-E side of the bridge, parallel to the top;
  the endpin a mass to ~85 Hz. Brown's dissertation (from the Wayback Machine) has curves to
  digitize. No Qs or masses: the cello's, scaled; then designed against Iowa.
- **DB3 radiation.** The test: E1's fundamental radiates ~20 dB under its second partial
  (`double_bass/README.md`). Iowa 2001 (arco and pizz, pp / mf / ff) and 2012 (anechoic, ff,
  the C extension too). TU Berlin's bass only above its 63 Hz cutoff.
- **DB4 pizzicato first?** For jazz it is the instrument. The violin's pluck plus the string
  against the fingerboard: Ducceschi, Bilbao & Desvages 2016 (ICA; the open D2 with all its
  parameters, the fingerboard as a barrier over 2/3 of the length; a slap needs the barrier and
  a geometrically nonlinear string, i.e. tension modulation, which the violin's string lacks).
  The Buzz Zither's implicit contact on an FD string (`varimu/invented/keys/zither.py`) is a
  working start for the barrier. No measured bass pluck forces: fit to Iowa's pizz.
- **DB5 bowing.** Nothing measured on a bass (no Schelleng diagram, no bowing gestures).
  Replica: Schelleng's limits scaled by impedance (bass ~1.2-5.3 kg/s, ~10x the violin's: ~10x
  the force for the same friction; the bow only 2-3x the violin's mass, so the hair's
  compliance matters more), Guettler's notes (beta 1/26-1/6; on the low string an attack of 2-4
  periods is acceptable), bass rosin softer and stickier at low force (Guettler 2011). Designed:
  the friction curve and the thermal law swept for the bass rosin, judged on Iowa's arco attacks.
  French vs German bow: decision 4.
- **DB6 the player.** Tuning in fourths (E1 A1 D2 G2), Simandl's 1-2-4 (a semitone a finger
  over a whole tone per position), constant shifting; vibrato ~5.17 Hz, 19 cents (Mick 2025,
  abstract only). A walking-bass test needs what `double_bass/README.md` lists (pizz on every
  beat, ghost notes, slides, swing timing from the score).
- **Repertoire:** Bottesini's Concerto No. 2 and Elegies, Dragonetti, the Bach suites arranged,
  orchestral excerpts (Mahler 1, Beethoven 9's recitative); a written walking line.

## Acceptance (as the violin's, per instrument)

- Held notes: Helmholtz motion at pp / mf / ff over every string; attacks settled within 90 ms
  in the share professionals reach (Guettler & Askenfelt: 80-90 % within acceptance).
- Tone: energy-referenced third-octave bands of held notes against Iowa's at each dynamic
  (`thirds_re_energy`, not a mean of band dB), level at the fixed playback.
- Decays: open and stopped pizz against Iowa's (the violin: x1.12 open, x1.54 stopped).
- Per instrument: the viola's body notes where Hutchins puts them; the cello's wolf (CE3); the
  bass's weak E1 fundamental (DB3) and its slap (DB4).
- A piece from its score, notation kept, and the user's ear.

## Cost

An explicit string grid has about fs / (2 f0) nodes (the stiffness-free stability bound;
stiffness makes it fewer), so lower strings cost more: the four strings' nodes against the
violin's, ~1.5x the viola, ~3x the cello, ~5.4x the bass (an estimate; the bow's contact and the
body don't grow with it). Measure a held note's run time per instrument in BS0 before planning
long renders. Pin BLAS to 1-2 threads (`OPENBLAS_NUM_THREADS`) as the violin does.

## Lessons from the violin

- Check a source's constants against its own definition (Bilbao's 6 ln 10 halved every string's
  T60 for eight sessions: `fd.DECAY_NEPERS`).
- A bow change moves the corner rounding, so refit the radiation after any change to the bow.
- From rest, multiple slipping is a second stable regime and the attack's outcome is chaotic:
  judge shares over many notes and seeds, never one note.
- Pool workers keep module constants between jobs: reset studied constants per job.
- The user wants scores' notation (slurs as strokes, dynamics, articulations), not bare MIDI.
- Data from motion capture: the CNSM CSVs' names in row 3, kinds 4, axes 5, data from row 6.

## Open decisions (the user's)

1. Merge the violin into main first (only its files), or build these in its worktree.
2. The order: proposed viola (BS0's check), cello, bass; or the cello first (best documented).
3. How far relaxing goes: the oboe's "anything may change", or bounded (e.g. +-15 % around the
   replica) unless a test can't pass otherwise.
4. The bass: arco or jazz pizz first; gut or steel strings (the character); four strings or the
   C extension / five strings; French or German bow.
5. The test pieces per instrument.
6. Downloading TU Berlin's single notes (4.69 GB for the viola alone): only if the listener in
   a room (VIOLIN_PLAN.md "The listener") is built for these.
