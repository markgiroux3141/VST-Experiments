# The orchestra repo: the orchestral instruments in a repository of their own

2026-12-02, the user's idea after the woodwinds, the flute and the violin started sounding good;
drafted with the user. Nothing built yet.

The orchestral instruments, their players and the orchestration suite move into a repository
of their own, dedicated to orchestral arrangement: a score in, the instruments played by their
players in a room, recorded through period mic chains, a mix out. The instruments are ported
to Rust there. The mic / preamp chains and the room engine are **copied** into it, not shared.

## The user's decisions (2026-12-02)

1. **A separate repository** for orchestral arrangement.
2. **The instruments are ported to Rust** there (ORCHESTRATION_PLAN.md already says "Rust in the
   end").
3. **The mics, preamps and room are ported over as needed, and both repos are maintained
   separately.** There is no shared crate and no git dependency between them. The user doesn't
   expect to change the mic / preamp code much on the orchestra side.

## Why

- **A different product.** This repo is an analog lab: circuits, tape, devices designed from
  parts. The orchestra repo is a composer's tool: scores, interpretation, players, ensembles,
  offline renders. They have different users, release rhythms and UIs.
- **The instruments are already nearly independent** (checked 2026-12-02). `varimu/woodwind`,
  `varimu/performance` and the violin (`varimu/violin` on the `violin` worktree's branch)
  import nothing from the circuit side. Their only outside import is
  `varimu/invented/common.py` (`hz`, `note`, `rng`, `envelope`, `loudness_gain`, `finish`, and
  through `finish` an EMT 140 response cached by `scripts/drum_study.py`).
- **Every session pays for the mix.** This repo's CLAUDE.md now carries the history of every
  track. An orchestra session reads about the 670, tape and the Minimoog to work on a clarinet.
  A dedicated repo starts with a fraction of that.
- **The orchestral plans form a group of their own:** ORCHESTRATION_PLAN.md, SCORES_PLAN.md,
  CONDUCTING_PLAN.md, BOWED_STRINGS_PLAN.md, WOODWIND_PLAN.md, FLUTE_PLAN.md, BRASS_PLAN.md and
  the violin's VIOLIN_PLAN.md. None of them depends on the rest of this repo's plans.

## The principle: the gear's home stays here

Mics, preamps, capsule fits, room physics and the circuit engine are developed **here**, where
their builders, fitting scripts, datasheets and verification live. The orchestra repo takes a
**snapshot** of what it needs, at a commit of this repo, recorded in the snapshot's manifest.
After that the two copies are independent: a fix here reaches the orchestra repo only if
someone re-imports, and nothing obliges a re-import.

New orchestral gear, such as the Neumann M 50 (OS5), is built here as a chain work package
(CHAINS_PLAN.md's pattern) and then imported. That keeps one home for each piece of physics,
even though the code exists twice.

The instruments go the other way: their home moves to the orchestra repo (OS9). They must not
be maintained in both places.

## What moves, what is copied, what stays

### Moves (with its git history)

| What | Where it is now |
|---|---|
| The instruments' engines and models | `varimu/woodwind/` (air, jet, brass, double_reed, tract, impedance, vibrato, dynamics, loudness, reference, study; chalumeau, clarinet, oboe, oboe_design, trumpet, tuba, flute, flute_player) |
| The violin | `varimu/violin/` on the `violin` branch (worktree `../VST-Experiments-violin`) |
| The players | `varimu/performance/` (score, align, analysis, rules) |
| The voice (open decision 2) | `varimu/voice/` |
| Scores | `data/scores/` (Beethoven 6, 7, 9 and Tchaikovsky 6; licences in its README) |
| Configs | `config/woodwind/` (the frozen oboe, the clarinet's loudness curve, ...) |
| Scripts and tests | `scripts/{chalumeau,clarinet,oboe,trumpet,tuba,flute,woodwind}_*.py`, `scripts/digitize_be994_impedance.py`, the violin's; `tests/test_{woodwind,clarinet,oboe*,trumpet,tuba,flute,performance,woodwind_*}.py`, the violin's |
| Plans and mockups | the eight plans above, `docs/orchestration_mockups/`, `docs/fable/HANDOFF_WOODWINDS_STRINGS.md` |
| Reports (tracked files) | `reports/woodwind/`, `reports/voice/` |

Untracked, copied by hand (never committed in either repo):
- `real instrument samples/`: the Iowa MIS clarinet, oboe, flute, trumpet and tuba, TinySOL,
  Philharmonia, UNSW, good-sounds, Commons, the Hillenbrand vowels, the violin's references;
- `cache/woodwind/` (197 MB: the fits of the tuba's bore and the oboe, ~25-40 min each to
  redo, and `sources/`, the papers) and the violin's caches;
- `cache/voice/` if the voice moves.

### Copied once from this repo (the snapshot)

**Rust crates**, copied as source and then trimmed:
- `circuitsim` (36.8k lines). Remove the media no orchestra chain uses: harp, wurli, clavinet,
  nickel, novachord, reeds, invented, keyed, phono, barkhausen, the events, and tape unless open
  decision 4 keeps it. Remove the devices no chain uses (arc, carbon, contact, lamp, opto,
  photocell, thyratron, gyrator). Keep DK, the stream, partitions, noise, the cathodes, the
  triodes, pentodes, BJTs, JFETs, diodes and the cores.
- `varimu-circuit` (15k lines): it builds every circuit file's IR bit for bit with Python's
  builder (native app R1), so **the orchestra repo needs no Python circuit builder**. Keep
  spec, builder, parts, capsule, moving_coil (ribbons expand through it), versions, values,
  derived, devices and yaml. Remove the editor's drawing, connect, compile, importer, symbols,
  preflight, speaker, spring, plate and tape modules if nothing kept uses them.
- `roomsim` (2.5k lines, wgpu): ray tracing, image-source spectra, the FDTD wave solver, the
  head solver for the binaural ears. Copied whole.

**Data:**
- the circuit files of the orchestral chain subset (below), as composed chains
  (`config/circuits/<chain>.yaml`) plus their mic and preamp files;
- the component versions they pin, with their lines from `config/components/versions.lock`;
  the materials (`config/magnetics.yaml`), `config/cathodes.yaml`, `config/device_noise.yaml`;
- each chain mic's **capsule entry tables**, exported as data from `cache/diffraction/`. The
  body-of-revolution BEM (`varimu/mics/bor.py`, `bor_permeable.py`) stays here, where the mics
  are fitted. A new mic's tables come with its import.
- the room presets (`config/rooms/`), the tabulated surfaces and the treatments (`materials.py`);
- the binaural heads' HRTFs (`pp4-pinna130` and the sphere control), as data;
- the EMT 140 response `finish` uses, as a data file.

**Python, as the reference the Rust port is checked against:**
- `varimu/rooms/` (scene, polyroom, shoebox, wave, diffraction, directivity, materials,
  presets, entries, balance, binaural, gpu, progress; 4.3k lines);
- `varimu/binaural/` (render, heads, room, sphere, hrtf; the solver and mesh only if heads are
  re-simulated there: open decision 6);
- `varimu/mics/free_field.py` (picks body, sphere or path for a capsule's entries).

**Golden renders**, written by an export script here: each chain's response to a fixed test
signal at draft and production, and one scene through the room. The orchestra repo's first
test is that its trimmed crates reproduce them **bit for bit**. After that the goldens catch
drift, not divergence from this repo.

### Stays here

The Python circuit builder and device fitting, KiCad, the editors, the native app's Session /
Play / Room views, tape (unless open decision 4), the 670, the EQs, amps, synths, keyboards,
drums and the invented instruments. Every non-orchestral chain. The capsule BEM and the mic fit
scripts.

## The orchestral chain subset

From `config/chains.yaml`, the chains whose `use` names orchestral work or that make classical
mic techniques (a Decca tree, spaced omnis, Blumlein, spots):

| Chain | Use (chains.yaml) |
|---|---|
| `omni_clean` | Classical, ambience pairs: the neutral reference (spaced omnis, a modern tree) |
| `omni_v76` | Room mics with tube weight |
| `m49_v76` | Strings, choir, orchestra: the German radio studio |
| `u67_redd47` | Mid-1960s Abbey Road strings, piano |
| `u87_n1073`, `u87_tg` | Strings, 1970s strings |
| `c4038_v72`, `c4038_tg` | Brass, strings; a figure-8 pair for Blumlein |
| `c12_clean` | Strings, airy |
| `km84_n1073`, `km84_tg` | Spots: woodwinds, harp, percussion |
| `c414_clean` | Classical spots |
| `r44_v76` | Strings, horns: the darkest chain |
| `u47_v76`, `u47_v72` | Strings and 1960s sessions |

Circuits: mics `omni_4134`, `neumann_m49`, `neumann_u67`, `neumann_u87`, `coles_4038`,
`akg_c12`, `neumann_km84`, `akg_c414`, `rca_44bx`, `neumann_u47`; preamps `clean_pre`,
`telefunken_v76`, `telefunken_v72`, `emi_redd47`, `neve_1073`, `emi_tg12345`. Their supplies
(NH3) and hum / noise blocks (NH1-NH5) come along.

**Missing, and orchestral:** the **Neumann M 50**, the Decca tree's microphone (a small
pressure capsule flush in a ~40 mm sphere: omni at low frequencies, increasingly directional
above ~2 kHz). It is the one mic the orchestra repo really wants, and the sphere body already
exists in `free_field.py`. It is built here (OS5) and imported. A KM 53 / KM 56 is optional.

## The repo's shape

- **Rust is the product, Python is the reference and the research.** Each instrument runs in
  Python until its sound settles, then is ported with an agreement test (this repo's pattern:
  the Python reference against the Rust port, ~-120 dB). The chains run in Rust from day one,
  through the copied `varimu-circuit` + `circuitsim`. Python calls them through circuitsim's
  existing bindings plus a small binding (or CLI) for `varimu-circuit`'s IR build.
- **Offline first.** A score renders to stems (one per mic) and a mix. Real time comes later,
  for the conducting plan's follower (CONDUCTING_PLAN.md) and for auditions.
- **The hard rules carry over**, rewritten for the new repo: every value with a source, seeded
  reproducibility, the loudness rule for comparisons, check against reality before calling a
  mechanism done.
- **Its own CLAUDE.md**, starting short: the layout, the commands, the hard rules and pointers
  to the plans.

## Milestones

Each has a done-when. Work them in order, except that OS7's instrument ports may start once
OS2 is done.

### OS0. Get this repo ready (here)

- Commit the flute's open work (FL1 item 13 onwards, FL2: `varimu/performance/`,
  `flute_player.py`, their scripts and tests, uncommitted as of 2026-12-02).
- Bring the violin to a stopping point and merge the `violin` branch into main, so one
  extraction sees every instrument.
- Copy what the instruments use from `varimu/invented/common.py` into the woodwind package
  (`varimu/woodwind/common.py`), with the EMT 140 response's cache path made explicit. Point
  the imports at it, so nothing orchestral imports `varimu.invented`.

**Done when:** no file in the moving set imports `varimu` outside it (a script checks the
imports), and the instruments' tests pass on main.

### OS1. The new repository, with history

- `git filter-repo` on a fresh clone, keeping the moving paths (above) and renaming them into
  the new layout (`--path-rename`), so `git log` and `git blame` follow every file.
- The new layout: an `orchestra` Python package (`instruments/`, `performance/`, `voice/`),
  `data/scores/`, `config/`, `scripts/`, `tests/`, `docs/`; `pyproject.toml` (numpy, scipy,
  soundfile, pyloudnorm, matplotlib; uv); an empty Cargo workspace.
- The untracked samples and caches copied in. Cache paths that named this repo's `REPO`
  re-rooted.
- The new CLAUDE.md, and the moved plans updated for their new paths.

**Done when:** the instruments' tests pass in the new repo, and a clarinet K. 622 passage and the
flute Sarabande render bit for bit as they do here.

### OS2. The gear snapshot: chains

- Here: `scripts/export_orchestra_gear.py` writes a bundle: the subset's circuit files,
  component versions with their lock lines, materials, cathodes, device noise, the capsule
  entry tables, the goldens, and a manifest (this repo's commit, every file's sha256).
- There: the bundle imported into `gear/`. `circuitsim`, `varimu-circuit` and `roomsim` copied
  into `crates/` and trimmed, with a test that every snapshot circuit still builds and renders.
- A small render entry point: a chain's circuit with a mono pressure input -> audio at a
  quality, from Rust and from Python.

**Done when:** every chain in the subset reproduces its golden bit for bit at draft and
production, and the trimmed crates pass `cargo test` and clippy.

### OS3. The room

- `varimu/rooms/` and `varimu/binaural/` copied as `orchestra/rooms/` (Python reference),
  running on the snapshot's chains and the copied `roomsim`.
- Orchestral rooms as presets, with sources for their geometry: a shoebox concert hall (a
  published hall's dimensions, e.g. Beranek's tables), a scoring stage, a church (from
  `stone_chapel` / `vaulted_hall`).
- Measure what a large hall costs. The wave solver ran ~6.5 s per source at a 500 Hz crossover
  in 123 m^3 and grows ~x16 per doubling of the crossover; a 15,000 m^3 hall is ~120x the
  volume. Choose the crossover from that (250 Hz is ~1/16 of the 500 Hz cost) and keep
  responses cached by geometry as now.

**Done when:** a scene with two sources and a spaced omni pair renders equal to the same scene
in this repo (golden), and a hall preset renders within a measured time budget.

### OS4. Instruments as sources in the room

- Each instrument radiates from where it does: the bell, the open tone holes, the embouchure,
  the f-holes and the body. Today the flute already has observers at points (`jet.LISTEN_*`,
  `simulate(observers=)`); generalize that to a directivity per instrument and frequency,
  computed from its own radiating openings.
- Check against measured directivities: Meyer's *Acoustics and the Performance of Music*, and
  TU Berlin's database of 41 instruments measured with a spherical array (Weinzierl et al. /
  Shabtai et al., JASA 2017). Fetch and cite both before use.
- Seating: a player has a position, a height and an aim. Orchestral seatings (German, American)
  as presets. A section of players (the violin plan's 8 or 16 violins on one part) is that many
  sources, each with its own player's timing.

**Done when:** a woodwind quintet (or the instruments that exist) renders as placed sources
through a tree and spots, and each instrument's directivity is within a stated error of the
measured database at the bands it covers.

### OS5. Orchestral recording techniques (gear built here, imported there)

- Here, as a CHAINS_PLAN.md work package: the **Neumann M 50** (its capsule fitted to Neumann's
  published curves on the sphere body, its tube electronics from Neumann's drawing if found;
  sources in `data/schematics/neumann_m50/README.md`), and the chain `m50_v76` or `m50_clean`.
  Then a re-export.
- There: mic arrays as scene presets: a Decca tree (three M 50s on their published spacing,
  with outriggers), spaced omnis, ORTF, Blumlein (a 4038 pair), spots. Pans and delays per
  technique for the mix.

**Done when:** the M 50 meets its published response within the chain list's usual tolerance
here, and a Decca tree recording of the OS4 ensemble renders there.

### OS6. The room in Rust

The room pipeline (scene, polyroom's image sources and validation, the tail, diffraction,
directivity, balance) ported onto `roomsim`'s kernels, with the Python reference kept and an
agreement test per stage.

**Done when:** OS3's and OS5's scenes render in Rust equal to the Python reference within a
stated tolerance (the GPU's sums are bit-identical; its spectra are f32).

### OS7. The instruments in Rust, one at a time

The engines are 1D finite-difference schemes (`air.py`, `jet.py`, `brass.py`,
`double_reed.py`, the violin's bowed string), which port well. Order by how settled each
instrument is: the clarinet (the designed one, K. 622 508 of 508), the oboe (frozen in
`config/woodwind/oboe.json`), the flute (after FL2-FL3), the violin, then the trumpet and tuba
(after BRASS_PLAN.md's lips). The fits (bore, embouchures) stay Python and are saved as data the
Rust engines read. Each instrument's players port with it.

**Done when (per instrument):** the Rust engine agrees with the Python reference (an agreement
test, ~-120 dB), and a passage renders at least 10x faster than the Python.

### OS8. The orchestration suite continues there

ORCHESTRATION_PLAN.md's OR0-OR9, SCORES_PLAN.md (our own MusicXML reader, as ORCHESTRATION_PLAN
decided), CONDUCTING_PLAN.md and BOWED_STRINGS_PLAN.md are worked in the new repo from OS1 on.
This plan only moves them. A mixer for the stems (faders, pans with a pan law, master) is built
there as the orchestration suite needs it.

### OS9. Retire the instruments here

Once OS1 passes, delete the moved instrument code, scripts, tests and plans from this repo.
Leave a pointer in CLAUDE.md and a short `docs/ORCHESTRA_MOVED.md` naming the new repo and the
commit that moved them. The gear stays here, as the principle says.

**Done when:** this repo's tests pass without the instruments, and CLAUDE.md's orchestral
sections are reduced to the pointer.

## Sizes (2026-12-02)

| Part | Lines |
|---|---|
| `varimu/woodwind` + `varimu/performance` | 8.5k Python |
| `varimu/violin` (branch) | 6.8k Python |
| `varimu/rooms` + `varimu/mics` + `varimu/binaural` | 7.7k Python |
| `crates/circuitsim` | 36.8k Rust (before trimming) |
| `crates/varimu-circuit` | 14.9k Rust (before trimming) |
| `crates/roomsim` | 2.5k Rust + WGSL |
| `cache/woodwind` / `cache/diffraction` | 197 MB / 160 MB |

## Open decisions (the user's)

1. **The repo's name** and where it lives (GitHub, private?).
2. **The voice:** it moves too, parked (for choirs later), or stays here. Suggested: it moves.
3. **When to split:** OS1 right after OS0 (the focus and context gain now, with the instruments
   still Python), or after the first Rust instrument. Suggested: right after OS0. The
   instruments are already independent, and every orchestra session would gain from the
   smaller context at once.
4. **Tape:** import the 351 / 300-4 for a period orchestral sound (1950s-60s sessions went to
   tape), or not. Not importing keeps `circuitsim` much smaller (tape, tape_stream, the GPU
   kernel).
5. **An app:** offline renders and reports only at first (suggested), or an egui app from the
   start (a score view, OR7). The native app's Session view stays here either way.
6. **Binaural heads:** imported as fixed HRTF data (suggested), or with the head solver to
   simulate new heads there.
7. **OS9:** delete the moved code here (suggested, so the instruments aren't maintained twice),
   or keep a frozen copy.
