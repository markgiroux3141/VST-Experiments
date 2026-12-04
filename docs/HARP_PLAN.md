# The harp: a concert pedal harp from physics, tuned by ear

2026-12-04, the user's ask: the next instrument, prepared while other sessions ran. **Nothing is
built.** The sources are found and read, the references downloaded, and this plan is ready to
start from: begin at "Start here".

**The user's decisions (2026-12-04):**
1. **The harp is the Camac Atlantide Prestige**, its gaps filled from the Salvi "Orchestra"
   (the recommendation below). A lever harp (the Musicmakers Voyageur) comes later.
2. **No paywalled papers.** The two $40 JASA papers with the soundboard's admittance maps
   (Waltham & Kotlicki 2008, Daltrop 2010) are skipped. The body is built from its construction
   and the measured low modes, then **tuned by ear**.
3. **By ear, with sweeps.** Claude renders listening files (single notes, ladders of one value,
   short phrases) beside real harps, and the user picks by ear. The way the woodwinds were
   finally tuned (WOODWIND_PLAN.md "Listening tools").

The method is the woodwinds' and violin's: **replicate, then relax** (BOWED_STRINGS_PLAN.md "The
approach"). First a replica of the Camac with every value sourced, then the free physical values
moved by ear. Relaxing moves values, never adds filters or EQ.

## Start here (the first session)

1. Read this file, then `cache/sources/harp/physics/README.md` sections 1-3 (body, strings,
   pluck) and `cache/sources/harp/instruments/README.md` "Summary" and "Next steps".
2. Check the defaults still stand: the package lives here (`varimu/pedal_harp/`, importing
   nothing from the circuit side, so it can move to the orchestra repo with the woodwinds); offline
   Python; renders at 48 kHz. These are suggestions the user hasn't overruled; ask if unsure.
3. HP0's leftovers (an hour): digitize Bell's tension plot (Fig. 2.10) and eyelet positions (Fig.
   2.9), and build `config/pedal_harp/atlantide.yaml` from the Camac CSV with a `source` on every
   value.
4. HP1: one string, then its first listening set. From there, one milestone at a time.

## Naming

Not `harp` alone: in this repo "harp" is the Rhodes' tine harp (`MK1_HARP@N`, circuitsim's
`harp.rs`, the IR element `Harp`, the part `harp: [out]`, `varimu/rhodes/harp.py`). Use
`varimu/pedal_harp/`, `config/pedal_harp/`, `scripts/pedal_harp_*.py`, `tests/test_pedal_harp*.py`,
`reports/pedal_harp/`, `cache/pedal_harp/`.

## Where things are

The sources and recordings are git-ignored and live **on this machine only**. Each README
lists its URLs to fetch them again. Disk cleanup keeps `cache/sources/` (docs/DISK_USAGE.md).

| Folder | Holds |
|---|---|
| `cache/sources/harp/physics/` (197 MB) | 31 open documents with a README of the numbers read (page, table, figure): Le Carrou's thesis and papers (body modes, sympathetic strings, radiation), Chadefaux's thesis and papers (plucking), Bell's 1987 St Andrews thesis (the Salvi), Woodhouse 2019 / 2022 (string materials, damping, the nonlinear pluck), Fabre 2023-24 (modal Udwadia-Kalaba coupling), Lynch-Aird (strings), Waltham, Gunji (soundboard wood), Camac's manual |
| `cache/sources/harp/instruments/` (289 MB) | string charts as CSVs with provenance (the Camac's 47 strings, the Salvi's, Camac's gauges, the Voyageur's), body dimensions, the pedal mechanism, patents; `raw/` the downloads (Baldwin's 251 MB thesis is the one to delete if space is tight) |
| `cache/sources/harp/references/` (63 MB) | the recordings' catalogue (~30 sets) and TU Berlin's documentation, directivities and two probe notes |
| `real instrument samples/VCSL concert harp/`, `RWC harp/`, `Commons harp techniques/`, `VCSL folk harp/` | the recordings in hand ("Tone references") |

The Camac's string table was transcribed twice, by two sessions
(`physics/lecarrou_2006_camac_atlantide_strings.csv`,
`instruments/camac_atlantide_prestige_strings_lecarrou2006.csv`). Diffed 2026-12-04: every number of
all 47 strings agrees. They differ only in language (boyau / acier against gut / steel).

## The harp: the Camac Atlantide Prestige

- **Why this harp:** 47 strings, Cb1 to Gb7 in flat tuning (31-2960 Hz), 1.86-1.88 m tall.
  - It is the only concert harp with a complete per-string table: frequency, vibrating length,
    diameter, angle to the soundboard, attachment point and material (Le Carrou 2006, Annexe
    A). Nylon 00-6, gut 7-33, wound steel 34-45.
  - The Le Mans / Paris group measured this same instrument for a decade: its body modes (Le
    Carrou 2007), its sympathetic string modes (2009), its radiation (2010), and harpists'
    plucks on it (Chadefaux 2012, 2013).
- **Its gaps, filled from the Salvi "Orchestra"** (Bell 1987):
  - the wound strings' core and wrap;
  - measured tensions (a plot; 9350 N in all);
  - the soundboard: 131 cm long, 41 -> 10 cm wide, 10 -> 3 mm thick, a 1 mm veneer;
  - the bars;
  - the soundbox's modes up to 970 Hz.

  Each such value is tagged `provisional: Salvi construction applied to the Camac`.
- **Discrepancies to settle when building** (the instruments README): soundbox length 1180 vs
  1330 mm, string 7 gut or nylon, two hole tables. Take the thesis where it is the more detailed
  source, and record the choice.

## What is known, in one place

Headline numbers; the READMEs have the rest, with page references.

- **Strings.**
  - Tuning:
    - Flat tuning (all pedals up) is the open strings, C-flat major.
    - Strings are numbered 00 at the top to 45 at the bottom.
    - A4 = 440 Hz equal temperament, inferred from the values.
  - Gut: E 6.0 GPa, E'' 0.24 GPa, 1320 kg/m^3 (Woodhouse & Lynch-Aird 2019). Bell's gut
    densities and moduli per gauge are in his Table A2.1-2.
  - Nylon: E = 4.5 + 39 sigma GPa, 1070 kg/m^3 (Woodhouse & Lynch-Aird 2019).
  - Damping: air + viscoelastic bending + the body's share (Woodhouse 2019).
  - Tensions on the Salvi run ~55-90 N (nylon) to ~420-460 N (wires).
  - Not measured anywhere: inharmonicity and the wound strings' damping. Compute them from E, d,
    T and L (for a wire, the core's EI with the whole string's mass: an assumption to state).
- **The body** (the Camac).
  - Six low modes, Hz / damping:
    - 54.8 / 5.5 %;
    - 80.9 / 4.8 %;
    - 123.4 / 2.5 %;
    - 152.2 / 2.3 % (T1);
    - 161.9 / 0.9 % (a pitch mode the strings don't drive);
    - 168.5 / 1.4 % (A0, the holes' air: **above** T1, unlike the guitar and violin).
  - A fitted 2-DOF M / B / K for T1 / A0.
  - Air 0.029 m^3; five holes with their axes.
  - The soundboard as a 1 m clamped-clamped beam: E 5.9 GPa (fitted), 553 kg/m^3, A 38.3 cm^2,
    J 38.9 cm^4.
  - Higher up, only the Salvi:
    - its soundbox's modes, 186-970 Hz, Q 14-44;
    - its admittance at each string's own fundamental (Bell Fig. 7.22). The shape is usable; the
      absolute level is 5-100x Le Carrou's and unverified.
- **Sympathy and polarizations** (string 31, Cb3 123.5 Hz).
  - Its two polarizations are 0.2-0.4 Hz apart, their decay rates 2-4x apart.
  - The modes 31-38 and 31-42 (strings an octave and a twelfth below) carry more energy than
    string 31 itself once it is stopped.
  - Le Carrou's beam + 35 strings model reproduces them within 0.11 %.
  - Because the strings attach at an angle, their axial force drives the board. That gives
    phantom partials and a pitch glide even on nylon, best matched by a clamped end (Woodhouse
    2022).
- **The pluck** (10 harpists, string 30 Db2, gut middle register).
  - Sticking 56-431 ms, slipping 1.2-6.1 ms.
  - Force up to 15 N (~10 N typical; Fmax 1.3-8.2 N in musical context).
  - Released at up to 8 mm and 5 m/s (means 4 mm, 2 m/s), 15-37 % of the energy kinetic.
  - Polarization 7-44 deg.
  - Plucked at 1/3-2/5 of the length from the board; contact ~2 cm.
  - A Kelvin-Voigt pad, Coulomb slip mu 0.87-1.0.
  - **The units of Chadefaux 2013's Table I are inconsistent** (the violin's session found the
    same): fit the pad to the measured release, not to that table.
- **Radiation.** Omnidirectional below ~220 Hz; lobes 250-892 Hz; the equivalent source climbs
  the box with frequency (Le Carrou 2010). TU Berlin's per-note directivities (in hand) are a
  second check.
- **Pedals.**
  - Left foot D C B, right foot E F G A; three notches each.
  - Two discs per string (natural, sharp), each with two pins that rotate to grip the string near
    the neck.
  - A disc's grip adds tension as well as shortening the string, and regulation sets the grip
    until the note is in tune (Camac's manual). So the physics' 0.944 / 0.891 of the flat length
    is only a start.
  - No disc dimensions are public.
  - Camac's buzz list is the behaviour spec: a disc gripping too lightly, a string touching a
    neighbour's disc, a disc loose in its bearing.

**Unmeasured anywhere found** (so by ear):
- the soundboard's response along the rib above ~200 Hz;
- the in-plane admittance;
- modal masses per string;
- the wound strings' damping;
- every technique beyond the ordinary pluck;
- any bass-string pluck;
- the discs' physics.

## The model

One coupled system: 47 strings, each in two transverse polarizations plus its axial force,
attached at an angle to one soundboard and soundbox, plucked, stopped by discs, damped by
hands, radiating.

### Strings: modal, with a finite-difference reference

The violin's string (`varimu/violin/fd.py`, Bilbao's stiff lossy FD string) would work, but it is
expensive here.
- **FD cost:** 47 strings at the stability bound are ~16,000 nodes a polarization at 96 kHz, the
  bass dominating (the sum of fs / 2 f0 over the strings). That is ~1.6e9 node updates per second
  of audio.
- **The engine instead: modal strings.** A harp string is linear except at its contacts:
  - ~7,000 modes a polarization below 20 kHz for all 47 (the sum of 20 kHz / f0);
  - each mode a two-state oscillator, exact for the linear part;
  - damped mode by mode by Woodhouse's law (the body's share comes from the coupling).
- **The FD string is the reference** that checks one modal string (same PDE, same losses), as
  `air.simulate` checks the Rust reeds.

Per string:
- both transverse polarizations: the one in the strings' plane drives the board normally
  through the angle, the sideways one hardly at all;
- the axial force from the transverse motion (Kirchhoff-Carrier, Woodhouse 2022's add-on: the
  phantom partials and the glide);
- a clamped end at the board (Woodhouse's finding);
- its own modes per disc state (flat, natural, sharp): 3 sets per string, computed once.

### The body: built from its construction

Without the admittance maps, the body is a **soundboard FE from the construction**:
- a tapered orthotropic plate with its rib and bars: the Salvi's dimensions, Gunji's spruce
  constants (along the grain E' 14.3 GPa, across 0.94 GPa; the board's grain runs across the
  harp);
- the box's air: a volume with five holes, plus Bell's conical-horn air modes;
- both condensed to a modal state space seen at the 47 attachment points (the violin's `body.py`
  pattern, with many drive points instead of one bridge);
- statistical modes above the FE's reach, drawn per unit (the violin's way).

The repo has FE precedents: the Rhodes' beams, the Clavinet's strings, the Wurlitzer's reeds.

**Calibrated, then tuned:**
- first to what is measured: Le Carrou 2007's six modes and their dampings, the T1 / A0 pair,
  Bell's soundbox modes (as Salvi data: a shape, not a target), and Bell Fig. 7.22's admittance
  shape along the strings;
- then by ear on the free values (board thickness and taper, the rib's stiffness, the
  materials' loss, the holes' area): the body is where most of the ear's work will go.

### Coupling: Udwadia-Kalaba on complex modes

Fabre, Le Carrou & Chomette (JASA 2023, JSV 2024; `physics/fabre_2024_*.pdf`) join a
non-proportionally damped body's complex modes to strings by Udwadia-Kalaba constraints, on
Central African harps. That is exactly this structure:
- modal strings and the modal body, constrained at the 47 attachments each sample;
- the pluck and the discs as contact forces on string modes.

Sympathetic strings then come out of the physics, and Le Carrou 2009's string 31 is the test.

### The hands

- **The pluck:** the violin's `Pluck` (`varimu/violin/engine.py`, already Chadefaux's model: a
  Kelvin-Voigt pad, a grip limit, a slipping phase) with the harp's numbers:
  - contact width 2 cm;
  - slip 1.2-6 ms;
  - force 1-15 N;
  - position 1/3-2/5 from the board;
  - polarization 7-44 deg.

  Fitted to Chadefaux's measured release (Dtr, Vtr, the kinetic share), then by ear.
- **Placing:** a harpist puts the finger on the string before plucking (the sticking phase lasts
  56-431 ms). A finger placed on a ringing string damps it, which is part of how repeated notes
  sound.
- **Damping** (étouffé, and stopping the bass at a chord change): the violin's damping touch,
  with a palm as a wide pad across several strings.
- **Harmonics:** a light touch at half the length plus a pluck (the violin's harmonics).
- **Près de la table:** the pluck near the board. **Nails:** a harder, shorter contact.
  **Glissando:** a finger sliding across the strings, each one plucked by a moving contact.
  **Bisbigliando:** fast alternation, a player rule.

### Discs, pedals and buzz

- **A disc** is two stiff points gripping the string near the neck: the violin's stopping
  `Finger` (a Kelvin-Voigt stop) at two points, plus the tension the grip adds.
- **Regulation is a procedure**, as the 351's alignment is: a trim script sets each disc's grip
  until its note is in tune, and saves the result with its source.
- **A pedal slide** (a pedal moved under a ringing string) is a disc engaging a vibrating string:
  a contact, not a pitch bend.
- **Buzz** (a disc gripping too lightly, a string on a neighbour's disc) is a one-sided contact,
  on the Buzz Zither's jawari (`varimu/invented/jawari.py`). It is off by default, a condition to
  dial in (realistic first, then bend).

### Radiation

The violin's radiation: each mode a monopole of an effective area, the holes as volume flow.
Checked against Le Carrou 2010's omnidirectional limit and its equivalent sources, and against
TU Berlin's directivities. Later, for the Room view, a harp directivity preset (the room
engine's `directivity.py` caps are spheres; a harp is a tall box).

### The player

`varimu/performance/` (score reader, rules, styles), plus the harpist's gestures:
- **a pedal plan** from the score: which pedal is where at every bar, each change timed between
  notes of that letter, impossible changes reported (a harpist's pedal diagram);
- **fingering:** four fingers a hand (no little finger), the thumb on top, the left hand in the
  bass, the hands' spans, placing ahead;
- **damping** at harmony changes; open strings otherwise ring;
- variation measured from recordings, as general rules rather than copies (the performance
  package's rule).

## Tone references

Catalogue: `cache/sources/harp/references/README.md` (~30 sets, licences, what each holds).
**None of the project's usual sets has a harp** (Iowa MIS, Philharmonia, TinySOL, good-sounds,
URMP, Aalto / PHENICX). In `real instrument samples/`, each folder with a README:

| Set | Licence | Holds | Use |
|---|---|---|---|
| `VCSL concert harp/` (77 MB; includes VSCO 2 CE's harp) | CC0 | 45 notes E1-F7, f and mf, decays to the noise floor (bass up to 25 s) | **decay times**, the main single-note A/B |
| `RWC harp/` (430 MB, the harp files only, from the 2026 Zenodo re-release) | CC BY-NC 4.0 | three pedal harps (Aoyama Delphi, Horngacher, Lyon & Healy), f / mf / p, every string (pedals flat, B0-F#7), short, long, staccato; glissandi; harmonics in each hand. Mono 44.1 kHz, room unstated; decays cut at -24 to -56 dB | **attacks, dynamics, unit-to-unit spread**, glissando, harmonics |
| `Commons harp techniques/` | public domain | 13 clips, one each: étouffé, près de la table, pedal slide, xylophonic, pincé, nails, knocking, harmonics, three glissandi | HP6's technique examples |
| `VCSL folk harp/` (83 MB) | CC0 | a lever harp, whole tones C2-G#6, two layers. **File names are an octave below the sounding pitch; the `D2` files are mislabelled** | the lever harp, later |

- **The best tone reference is not in hand: TU Berlin's anechoic harp** (Weinzierl et al. 2017).
  - It is a Horngacher at A = 443 Hz: B0-F#7 at ff and pp, 32 mics at 2.1 m, calibrated in
    pascals, notes ~5 s long.
  - Its documentation, per-note directivities and two probe notes are in
    `references/tu_berlin_2017/`.
  - The audio is 3.46 GB (WAV) or 2.64 GB (SOFA). It is free, and the server allows partial
    downloads, so a subset can be pulled when HP4 needs it.
  - Licence: CC BY-NC-SA 4.0 per its documentation, "In Copyright" on the repository page. Check
    before anything is published.
- **The technique set: OrchideaSOL's harp** (507 files: pp / mf / ff, harmonics, bisbigliando,
  damped, Bartók pizzicato, clusters). It needs a free Ircam Forum registration; only its
  metadata is here. Ask the user to fetch it when HP6 starts.
- **None of these is the Camac.** Judging the replica against a Horngacher, an Aoyama or a Lyon &
  Healy is the violin's situation (another instrument's body on every note): compare decays,
  balance and dynamics per register, not spectra note for note. The tuned harp, not the replica,
  is what should meet them.
- **No openly licensed annotated harp performance exists.** MedleyDB's harp stems need an access
  request. Chadefaux's plucking data are published as papers only.

## Working by ear

What the user listens to, and how the picks come back to Claude. A harp note decays, so the
woodwinds' held-note sweeps become **ladders**: the same pluck repeated while one value steps.

- **Every listening file:**
  - 48 kHz WAV, loudness-matched to its reference at -20 LUFS (Hard rule: loudness lies);
  - a spectrogram PNG beside it;
  - a `manifest.json`: what is played, the value at every step, and the measured numbers (T60
    per partial, the harmonic balance, the spectral centroid).
  - Written to `reports/pedal_harp/<milestone>/listen/` with a README as the listening guide:
    what to listen for, which file against which reference.
- **Ladders** (`scripts/pedal_harp_ladder.py --value NAME --from A --to B --steps N --note S`):
  - one note (or a two-note figure) plucked N times, the value stepping each time;
  - a short click-free gap between steps, the step's index and value in the manifest;
  - optionally the reference note between steps (`--with-ref`).

  The user marks the best step. Either:
  - in the **Sweep Ear Test** page (https://claude.ai/artifact/TQxHBHdZAXPsrqQ2Atzn2V: spans
    marked best / good / bad, saved to its database collection `marks`, read with `ArtifactData`;
    a ladder is a file of spans);
  - or in a harp page of the same kind if the ladders need their own controls;
  - or in plain words in chat.
- **A workbench** once the coupled harp exists (HP3): `scripts/pedal_harp_workbench.py` on the
  woodwinds' pattern (`scripts/woodwind_workbench.py`: a stdlib HTTP server on 127.0.0.1, one
  page, every value a slider, a note or a short figure rendered on demand, "Keep this one" with a
  comment -> `kept.jsonl`).
- **The ear decides; the measures screen.** Before the user listens, Claude checks each render's
  numbers against the references (decays per register within a factor, no runaway partials, no
  clicks at the steps), so the user only hears candidates that pass. A pick is folded in as the
  default (the user's rule: a fix heard as better becomes the default; the worse renders are
  deleted).

### The free values (the sweep axes)

Each is physical; its start is sourced, its range is where the ladders go. A moved value is
sourced `design: by ear` (the user's pick) or `design: optimized` (a fit), as
`oboe_design.SOURCE`.

| Value | Starts at | Ladder range | Where heard |
|---|---|---|---|
| soundboard thickness (scale on the taper) | Bell's 10 -> 3 mm | 0.6-1.5 x | body, every note's colour and level |
| the taper's shape (bass / treble ratio) | 10 / 3 | 2-5 | the balance across registers |
| the board's cross-grain stiffness | Gunji's 0.94 GPa | 0.5-2 x | the mid modes' spacing |
| the rib's stiffness | from Le Carrou's equivalent beam | 0.5-2 x | the low-mid, the "boom" |
| the board's loss factor | Gunji's Q^-1 (0.0068 / 0.0206) + veneer | 0.5-3 x | ring and sustain |
| the holes' total area | Le Carrou's table | 0.5-1.5 x | A0, the bass's warmth |
| body mode dampings | Le Carrou's | 0.5-2 x | the low strings' sustain |
| string loss (eta_E) | Woodhouse's 0.04 gut, 0.02-0.04 nylon | 0.5-2 x | the decay's top end |
| wire strings' bending loss | provisional (none measured) | wide | the bass's brightness |
| pluck force | ~5 N mf (Chadefaux) | 1-15 N | dynamics |
| pluck position | 0.35 L from the board | 0.15-0.5 L | colour (near the board: thinner) |
| pad stiffness and slip time | Chadefaux's release, 3 ms | slip 1-6 ms | the attack's edge |
| contact width | 2 cm | 1-3 cm | the top of the attack |
| polarization angle | 25 deg | 7-44 deg | the beating, the after-ring |
| axial coupling (on / off, end clamped / pinned) | on, clamped | | the glide, phantoms |
| mic distance (and the room, later) | 1 m | | the presence |

The order is the milestones': strings and pluck first, on a rigid end. Then the body, which
carries most of the sound and most of the ladders. Then the coupling, then the hands.

## Milestones

Each one has a done-when and a listening set; work one at a time. Offline Python first.
- If the per-sample loop is too slow for ladders (more than ~2 minutes for a ladder), the
  remedy is a Rust loop in circuitsim, as the reeds' and the flute's were. **Ask the user
  first:** ports of orchestral instruments are the user's call.
- Live play from a keyboard, and the orchestra repo, are later calls.

- **HP0, sources (done 2026-12-04, except below).** The three READMEs, the CSVs, the recordings.
  - Owed: digitize Bell's Fig. 2.10 (tensions) and Fig. 2.9 (eyelets).
  - Owed: settle the Atlantide's discrepancies.
  - Owed: `config/pedal_harp/atlantide.yaml`.
- **HP1, one string.**
  - Build: a modal gut string on a rigid end, checked against the FD reference (same PDE),
    against Woodhouse 2019's damping law and against its computed inharmonicity; plucked by
    `Pluck` with the harp's numbers.
  - Done when: modal = FD to round-off on a pluck, and Chadefaux's release ranges (Dtr, Vtr, the
    kinetic share) come out of forces in his range.
  - Listen: string 30 (Db2) at three forces, and string 16 (Db4), beside VCSL's and RWC's same
    notes.
  - Ladders: slip time, pluck position, string loss.
- **HP2, the body.**
  - Build: the soundboard FE and the air, condensed to 47 points.
  - Done when: Le Carrou 2007's six modes within ~5 % and their dampings within ~2x; the mobility
    at point 23 (Fig. 3) within ~6 dB; the admittance's shape along the strings like Bell Fig.
    7.22.
  - Listen: the body knocked at strings 10 / 20 / 30 / 40 (the "knocking" technique is real:
    `Commons harp techniques/`), and string 30 on the body against on a rigid end.
  - Ladders: board thickness, the taper, the holes' area.
- **HP3, the coupled harp.**
  - Build: all strings on the body by Udwadia-Kalaba.
  - Done when: Le Carrou 2009 Table II's string-31 modes (both polarizations, 31-38, 31-42) come
    out within ~0.1 %, their decay rates within a factor of 2, and Woodhouse 2022's phantom
    pattern (sums like 4+5) appears on a plucked string.
  - Listen: Le Carrou's experiment by ear (string 31 plucked, then stopped: what rings on is
    strings 38 and 42), an open-string chord, and the axial coupling on and off.
  - Then the workbench.
- **HP4, the sound.**
  - Build: the radiation.
  - Done when the user accepts the replica's single notes per register at p / mf / f against
    VCSL and RWC (then TU Berlin's subset, fetched now). Decays per register within ~30 % of
    VCSL's.
  - Then the ladders on the body and the strings until the user picks; the picks fold in as the
    designed harp's values.
- **HP5, discs and pedals.**
  - Build: regulation as a trim procedure, the 3 x 47 tuned states, pedal changes under a ringing
    string, and buzz as an off-by-default condition.
  - Listen: a scale in each pedal setting, a pedal slide against `Commons harp techniques/`'s,
    and buzz dialled from 0 up.
- **HP6, techniques.**
  - Build: placing, damping, étouffé, harmonics, près de la table, nails, glissando,
    bisbigliando. There are no published numbers, so each is built from physics and checked
    against its recording (Commons, RWC, OrchideaSOL once fetched) and by ear.
  - Listen: one invented phrase per technique, each isolating it (the user's rule: phrases that
    isolate the symptom, not repertoire).
- **HP7, the player.**
  - Build: scores to pedal plans, fingering, placing, damping; rules from recordings.
  - Listen: invented phrases (repeated notes: placing; a bass chord change: damping; a pedal
    change against a ringing string; a glissando into a chord), then a piece.
- **Later:** the lever harp (the Voyageur: nylon, levers in place of discs, the same engine);
  live play from a keyboard (a keyed medium, with the Rhodes' SYMPATHY pattern for strings ringing
  through one board); a Rust port; the harp in the Room view.

## Speed (estimates, not measured)

~14,000 string modes (two polarizations) plus a few hundred body modes are cheap as a vectorized
modal update. The cost is the per-sample loop (47 constraints, the contacts) in Python. A guess:
a few times slower than real time in numpy, far faster than an FD harp. Measure at HP1 and HP3
before promising ladder times. A ladder of 9 plucks x 4 s is 36 s of audio.

## Open (the user's, when the work starts)

1. **Where it lives:** here as its own package (the default above), or the orchestra repo
   (ORCHESTRA_REPO_PLAN.md, whose chain list already names harp spot mics).
2. **A Rust loop** if ladders are too slow (see Milestones).
3. **TU Berlin's anechoic harp:** the subset to fetch at HP4 (e.g. one note a register at ff and
   pp, the front mics), or all 3.46 GB.
4. **OrchideaSOL** (free login) and **MedleyDB** (by request) for HP6-HP7.
