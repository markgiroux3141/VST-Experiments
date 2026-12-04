# The oboe's darkness: the lip's contact, swept and checked against reality (handoff, 2026-12-04)

For the next session. The user's question since 2026-12-04: **why does a real oboe sound so much darker than ours?** The
lips session ([OBOE_LIPS_HANDOFF.md](OBOE_LIPS_HANDOFF.md); results in [OBOE_DEPTH_PLAN.md](OBOE_DEPTH_PLAN.md) "The reed
alone and the lips" and `reports/woodwind/oboe_lips/README.md`) narrowed it to one unmeasured piece of physics: **the
contact between the lip and the cane**. This session sweeps it, inside physical ranges, and keeps only what several
independent checks against real players allow. The user approved the sweep and amended the rule (2026-12-04): **real
sources where they exist; where there are gaps, whatever is necessary (sweeps, fits)**, each moved value tagged with what
chose it.

## What is established (don't redo)

- **The flow's top is made where the pressure across the reed sweeps through closure** (E0, `scripts/oboe_lips.py`): a
  massless reed fed the played staple pressure is as bright as the dynamic one; the reed's mass or damping under an
  imposed pulse darkens 0-3 dB. Darkening only appears **in the loop**, where the reed rounds the two-step pulse's corners
  every round trip (E1).
- **A real lipped double reed beats hard at every dynamic** (Grothe's bassoon thesis, artificial mouth with a glycerin lip
  after human lips: closes once per period, two-step waveform the same piano to forte, the swing ~1-2 p_M, gamma
  0.15-0.33 low). So the target is darker corners of a beating two-step, not a non-beating regime.
- **Every lip model on sourced values so far either captures the pitch or stops the reed**:
  - E1/E2's 2-DOF lip (tissue modulus 33.7-303 kPa, flesh Q 0.46-1.8, a 0.1 g lip mass): 11-14 dB darker on the A#3 cone
    at the same fundamental, but one heavy reed at ~270 Hz that captures D4-G4's pitch on the instrument;
  - L-D (`scripts/oboe_blade.py`): a tapered cane beam (fitted to Almeida's k_s by one factor, x20.8; free mode 4.4 kHz
    vs the played reed's ~3 kHz; tip modal mass 10 mg) with Gazengel et al. 2007's **measured human lip** (2-6.3 g,
    5.8-29 N s/m, 11-300 um/N) lumped at a node: it freezes the blade; on the cone it speaks only at gamma 0.45, 44-52 c
    flat, never darker.
- So what lets a real reed speak under a 2-6 g lip is **the contact's local compliance**: the soft tissue between the cane
  and the lip's bulk, decoupling the blade from the lip mass above some frequency. No source measures it on a reed.
  Gazengel's single reed pressed by an artificial lip keeps two damped modes near **1.2 kHz and 4 kHz**, the first fading
  at high lip pressure (his artificial lip less damped than a real one).
- Ruled out before (OBOE_DEPTH_PLAN.md): the radiation, the bore's losses and material (Yamamoto et al. 2025's printed
  classical oboe agrees), the vocal tract, the breath, the reed's resonance and damping alone, a one-sided cushion, the
  slit's viscosity, the closure's rounding as modelled.
- **The target is a band**: Iowa and Philharmonia differ 15-25 dB on top at mf (A#3 -47 / -70, C4 -40 / -56, D4 -32 / -52);
  the model's -20 to -27 sits outside both. Iowa brightens +10-14 dB on top from mf to ff (+2.5 dB of level); the model
  0.2-0.6 dB of top per dB of breath.
- The user's ear agrees with the top measure (`_nasal`'s `top_db`: the 4-16 kHz share of the harmonics' power) on every
  file heard.

## The model to sweep

Extend `scripts/oboe_blade.py` (nothing in `double_reed.py`, `oboe_design.py` or Rust; the hooks are in
`oboe_lips.lip_simulate_src`, the beam stepped by Newmark in `Blade.solve`, the static law kept per note by `sigma`):

- **The contact layer**: the lip becomes one extra DOF, its mass M_L tied to the teeth by Gazengel's spring K_L = 1 / c_L
  and damper R_L, and to the blade's contact node through a **contact spring k_c and damper r_c** (the new unknowns).
  `Beam.add_lip` grows the matrices by one row and column; `Blade` needs no other change. With k_c -> infinity it is L-D
  (a regression check: reproduce `d2_cone.json`'s lip rows); with k_c -> 0 the free beam.
- **Ranges** (physical, sourced where possible):
  - k_c: the tissue layer E A_c / h_c with E 33.7-303 kPa (Luboz 2014; arXiv:2404.05056), contact area 2-10 mm along x the
    blade's ~6-7 mm, layer thickness 0.5-8 mm (8 mm = the whole lip, Alkhalaf 2015): roughly 50-30,000 N/m, swept on a
    log grid;
  - r_c: flesh's loss, Q 0.46-1.8 (Velut et al. 2017's review) on the contact's own resonance, or the shear-wave
    resistance rho c_s A_c (~0.1-0.4 N s/m): a log grid over ~0.02-2 N s/m;
  - the contact's place: 2-10 mm from the tip (Grothe's bassoon lip at 10.75 mm; the oboe's unsourced);
  - Gazengel's three tensions for (M_L, K_L, R_L);
  - allowed if the pitch needs it: the scrape's thickness scale (with kappa refitted to k_s each time) and the reed's
    lumped volume (already the one value tuned on pitch).
- First a **mechanical screen, no loop**: the lipped blade's tip response (`Beam.tip_response`) should keep damped modes
  in the region Gazengel measured (~1-1.5 kHz and ~3-5 kHz) and no mode below ~600 Hz (the pitch-capture trap: the
  oboe plays to F6). This alone should cut the grid a lot.

## The checks (all of them, in this order; a setting passes only if it passes every one)

1. **Speaks and holds the pitch on the A#3 cone** (`oboe_lips.cone_held`, f2/f1 2.013), gamma 0.2-0.45, within 25 c of
   today's. Fast; a screen.
2. **On the instrument, A#3 C4 D4 E4 G4 A4 C5 E5 at mf** (`oboe_lips.lip_run(..., blade=True, lip_obj=...)`): every note a
   note by the describer, pitch within +-15 c of today's main oboe, no capture (check the spectrum's peak, not
   `measured_f0`, which searches near the nominal and can misread a capture).
3. **The mf top inside the band**: for each note between Iowa's and Philharmonia's mf top (± a few dB); report the
   distance to the band, not to one player.
4. **The dynamics**: the same setting at pp and ff (`vel` 0 and 1; the cells' breath) speaks, and the top rises from mf to
   ff by at least ~+6 dB (Iowa +10-14). This is the check a darkening knob can't fake.
5. **The describer** on every survivor's renders (`scripts/sound_describe.py`); its known limit: it calls real D4s
   "unpitched".
6. **Then the user's ear**: short (~1 s), dry, -20 LUFS files of the few survivors beside today's, Iowa mf, Philharmonia mf
   (`oboe_lips.listen`'s pattern; Philharmonia's files are under `real instrument samples/Philharmonia oboe/oboe/`).

Report how many settings survive each check (a funnel), and whether the survivors agree on the physics (k_c, r_c, the
place) or are scattered: scattered survivors mean the checks don't identify the contact, which is itself the answer.

## Cost

The Python reference with the hooks: ~10-20 s a note on the instrument, ~3-5 s on the cone (8 workers). A grid of
~4 x 4 x 3 x 3 = 144 contacts after the mechanical screen: the cone screen ~10 min, the instrument (8 notes x mf) ~1 h for
the cone's survivors, pp / ff only for the instrument's survivors. Estimate from measured rates before promising "quick"
(run one note first and time it). Rust ports of these probes are the user's call (not asked for).

## If it works, and if it doesn't

- If settings pass 1-5: bring the user the funnel, the survivors' values with what chose them, and the listening files;
  nothing becomes the default until the user hears it. Then, on the user's go, the contact into `double_reed.py` and
  `woodwind.rs` behind a switch defaulting to today's, Rust within 1e-9 of the Python reference
  (`tests/test_reed_rust.py`), the per-note cells re-searched on playability with tone as the check.
- If nothing passes: say which check kills it (pitch, dynamics, band) and what that says about the physics; the next
  candidates are the blade's own shape (a real reed isn't a beam: its tip is a curved shell whose closure runs from the
  centre outward, OBOE_DEPTH_PLAN.md "The reed physics, step 1"), and the measurement (L-C: a played oboe's staple
  pressure, or a lipped double reed's tip response).

## Rules (the user's) and gotchas

- Commit only when the user says. Targeted tests only. New physics behind switches defaulting to today's, Rust within
  1e-9 of the Python reference. Sources where they exist, sweeps where they don't, judged by the checks above, the ear
  last; every moved value tagged with what chose it.
- Fold results into OBOE_DEPTH_PLAN.md (a new section after "The reed alone and the lips"), WOODWIND_PLAN.md and
  CLAUDE.md as you go. Write patch scripts with the Write tool, `encoding="utf-8"` on every read / write.
- `oboe_lips.py`'s subcommands write their JSON whole: a run on a subset of notes overwrites the full file (rerun the
  full set after a smoke test).
- `oboe_blade.Beam` is clamped at the tie, 25 elements, DOFs (w, theta); `node_of(d)` finds a node by distance from the
  tip; `GAZENGEL_LIP` holds Table 1's three tensions. `Blade` keeps the note's static law by scaling the tip's motion
  (`sigma`), so a stiffer lip changes only the dynamics.
- Sources are in `cache/woodwind/sources/oboe/` (Grothe, Gazengel, the Arundo paper, Yamamoto, Almeida, Vergez); their
  text extracts with `uv run --no-project --with pymupdf python -I -c ...`.
