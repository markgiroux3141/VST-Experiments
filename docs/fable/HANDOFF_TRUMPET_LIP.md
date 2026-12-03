# Handoff to Claude Fable 5.2: a trumpet player's lips

Written 2026-12-02 by Claude Opus 5.5 at the user's request, for Claude Fable 5.2 working in this
repository's **trumpet worktree**, `D:\Claude Code Projects\VST-Experiments-trumpet` (branch
`trumpet`; Windows, Claude Code). This is **discovery plus a prototype**: find a lip model that
makes a trumpet's tone, with physical lip motion, and show it working in the fast engine. Write it
up. The session that wrote this will build from your write-up when the user comes back with it.

**Work only in the worktree.** Another session is working in the main checkout
(`D:\Claude Code Projects\VST Experiments`) on the clarinet and oboe; don't touch it.

## The problem

The physical trumpet (offline Python, a 1D acoustic network of the measured bore with valves, a
one-mode lip) sounds wrong: its low notes' fundamental is the strongest radiated harmonic, where a
real trumpet's sits 10-22 dB under the harmonics near 1-1.5 kHz. This session established that the
fault is in the **lips**, not the horn, and that **no setting of the one-mode lip fixes it with
physical lip motion**. The question for you: what lip model does?

## What to read first

1. `CLAUDE.md` (the worktree's copy): its **Hard rules** and **Conventions**, then the trumpet's
   lines (search "The trumpet"). Skim the rest; it's long and mostly other instruments.
2. `docs/TRUMPET_PLAN.md`, all of it: the method, the diagnosis with every number, TP1-TP2.
3. `docs/WOODWIND_PLAN.md` "The trumpet" (the 2026-11-29 build) and `docs/BRASS_PLAN.md` (the
   longer list of what brass lacks: BR1 is your topic; its references are from model knowledge,
   check them).
4. `docs/fable/HANDOFF_WOODWINDS_STRINGS.md` section **F2** (an earlier, unrun version of this
   question, written before the diagnosis) and `docs/fable/FLUTE_TONE_FABLE.md` (how the flute's
   equivalent question was answered: a good model of what a deliverable looks like).
5. The code:
   - `varimu/woodwind/brass.py`: the network (`build`), the valves, the player (`perform`). The
     one-mode lip and its constants are documented at the top.
   - `varimu/woodwind/lips.py`: **the engine you work in.** `brass.simulate`'s loop with a `Lip`
     dataclass of options; `engine="rust"` (default) or `"python"` (the reference).
   - `crates/circuitsim/src/brass.rs`: the Rust loop, step for step the Python one
     (`brass_run`); `tests/test_trumpet_lips.py` checks bit-for-bit and 1e-9 agreement.
   - `varimu/woodwind/trumpet_lab.py`: held notes with any lip (`blow`, `threshold_pa`, `iowa`),
     measured at the cup and at 1 m.
   - `varimu/woodwind/trumpet.py`: the instrument (bore from OpenWInD, valve chart, the old fits).
   - `varimu/woodwind/impedance.py`: the network's input impedance (for stability analysis).
   - `varimu/woodwind/reference.py`: the Iowa recordings' tone measure (`tone`, `TRUMPET`).
   - `scripts/trumpet_lip_study.py` (the options study), `scripts/trumpet_diag/tmm_check.py`
     (the horn vs an exact transfer-matrix model), `scripts/trumpet_diag/waveforms.py`.
6. Sources: `cache/woodwind/sources/trumpet/fletcher_tarnopolsky_1999.pdf` (**read it**: their
   measured spectra vs blowing pressure, the lip flow's shape, the ~1 mm opening),
   `benade_trumpet_1973.pdf`, and `cache/woodwind/sources/matteoli_2022_ghost_notes_arxiv_2207.05395v3.pdf`.
7. Recordings: `real instrument samples/Iowa MIS Bb trumpet/` (a Bach 180S37, anechoic, a KM 84
   at 5 ft, non-vibrato, pp / mf / ff; mf and ff files are within 1 dB in level, so treat Iowa's
   dynamics as loud / loud / softer).

## The model, briefly

One coupled system per sample at 96 kHz: plane waves on a staggered grid (4 mm cells, Courant 0.9)
over the bore's integrated profile, sqrt(f) wall losses, three piston valves as two-path
junctions, the bell's L || R radiation load, the sound at 1 m as a monopole with an on-axis shelf.
The lip (Matteoli et al. 2022, Table 1, after Velut et al. 2017): one outward-striking mode,
h'' + (w_l / Q) h' + w_l^2 (h - H) = (p_mouth - p_cup) / mu, Q 7, width 12 mm, rest opening
H = k / f_l (k 0.074 m Hz, capped 1 mm), mu fitted to Fletcher & Tarnopolsky's thresholds (7.33
kg/m^2, K = 7 Pa/Hz), the flow U = w S(h) sqrt(2 |dp| / rho), S(h) = h^2 / (h + 0.3 mm) near
closure, solved implicitly with the cup's node; no contact force. The player sets the lips'
resonance per note as a ratio of the note (its "slot", 0.70-0.95) and the breath.

## What was measured (this session; re-measure before relying on one)

**The horn is right.** `scripts/trumpet_diag/tmm_check.py`: the network's input impedance against
an exact transfer-matrix model (0.5 mm cylinders, Zwikker-Kosten losses with Bessel functions):
peaks within ~1 % (the grid ~20 c sharp) and 0.7 dB; the cup -> 1 m transfer within 1-2 dB
(+15 dB from h1 to h5 at written C4, ~6 dB/octave below ~1 kHz as F&T and Elliott et al. 1982
state).

**The cup is too pure.** Iowa's radiated harmonics minus that transfer give the cup a real trumpet
must have (h1 / h2 / h3, dB re h1): written C4 0 / +10 / +5, G4 0 / +1 / +1, C5 0 / 0 / -3,
G5 0 / -3 / -16. The model's: C4 0 / -6 / -17, G4 0 / -8 / -20, C5 0 / -12 / -23, G5 0 / -23 / -31.
(The microphone's position on the bell's axis may account for a few dB of the gap at the top; not
the 10-20 dB at h2-h3. F&T's player, same setup: h1 ~10-15 dB under the peak at C4 at 3-7 kPa.)

**The one-mode lip can't** (`reports/woodwind/trumpet/lip_study/`, `TRUMPET_PLAN.md` TP2's table).
Over the lips' tension ratio and breaths up to 8 K f on written C4 / G4 / C5 / G5, every option
(rest closure, area law, contact, swept flow, stiffening) lands at 5.4-6.1 dB mean radiated
h1-h8 rms vs Iowa mf with C4 stuck at 8-9 dB, or far worse. The waveforms
(`reports/woodwind/trumpet/lip_study/waveforms_c4.png`): the lips swing +-3-5.5 mm (real trumpet
openings peak ~1 mm) and overlap by up to 2.6 mm when "shut"; while open the cup is pinned at the
mouth pressure (F&T's plateau), while shut it ramps smoothly to -2.3 p_mouth. Bounding the motion
to ~1 mm (cubic stiffening, a damped contact) leaves the lips open all cycle and the cup nearly
sinusoidal; C4 often stops speaking.

## Directions (ideas, not results; rank them, test the cheap ones first)

1. **Two degrees of freedom**: the "swinging door" outward mode plus the "sliding door" upward
   mode (Cullen, Gilbert & Campbell, Acustica 86, 2000; Yoshikawa, JASA 97, 1995; Newton, Campbell
   & Gilbert, JASA 123, 2008, measured lip responses with both kinds of resonance). The second
   mode may let the lips close each cycle at small amplitude, pulled shut by the cup's pressure.
2. **Two lips, a channel between them** (Adachi & Sato, JASA 99(2), 1996, "Trumpet sound
   simulation using a two-dimensional lip vibration model": they report realistic trumpet
   waveforms), the opening the gap between an upper and a lower lip, with the flow's separation
   point.
3. **Trumpet-scaled lips.** Matteoli's values are a bass trombone's. A trumpet player's lips are
   smaller, stiffer and lighter per note; with sourced trumpet values (Boutin, Fletcher, Smith &
   Wolfe, JASA 137, 2015, measured lip motion and impedances on players; Bromage, Campbell &
   Gilbert 2010, opening areas from high-speed video; Elliott & Bowsher, JSV 83, 1982), does even
   the one-mode lip close once per cycle at ~1 mm?
4. **The mouth upstream** (Fréour & Scavone, JASA 134, 2013): the mouth pressure is not an ideal
   source; `varimu/woodwind/tract.py` has the clarinet's vocal tract (Fritz & Wolfe 2005).
5. Anything else the physics suggests. The test is the measured fault, not the model's elegance.

**Out of scope:** nonlinear propagation in the bore (wave steepening, TRUMPET_PLAN.md TP3). The
Opus session builds that separately; F&T attribute the >2 kHz growth at loud levels to it. You may
estimate how much of the h2-h4 gap it could explain, but don't build it.

## What to deliver

`docs/fable/TRUMPET_LIP_FABLE.md`:
- the diagnosis in your words, and anything above you find wrong;
- the lip model(s) you chose, their equations, and a **parameter table for a trumpet player with
  every value sourced** (`web: <url>`, a cited paper with table / figure, or `provisional: model
  knowledge (...)`, the Hard rules), one value fitted per published figure;
- a **linear stability analysis** on the measured horn (`impedance.py`'s input impedance):
  threshold pressure and playing frequency against the lips' resonance per note, the one-mode lip
  beside yours, against F&T's thresholds (K 4-8 Pa/Hz, their Fig. 4);
- **predictions before running**, then measurements with `trumpet_lab` on written C4 / G4 / C5 /
  G5 (and a few more notes if it works): cup h1-h6, radiated h1-h8 and bands vs Iowa mf and pp,
  peak opening, open share, pitch, threshold, and how the tone changes with breath (F&T's Fig. 6);
- **the prototype** as new `Lip` options in `lips.py` **and** `brass.rs` (defaults off; every
  existing call bit for bit unchanged; `tests/test_trumpet_lips.py` passing plus a test of yours
  that the two engines agree with the new options on); a study script beside
  `scripts/trumpet_lip_study.py`;
- a few short renders for the user (`reports/woodwind/trumpet/fable/`, each beside the same Iowa
  note, loudness-matched: the Hard rules' "Loudness lies"), and what to listen for;
- what's left: the remaining gap, what you'd try next, papers you couldn't get;
- **steps for the adopting session** (the flute's `docs/fable/HANDOFF_FLUTE_ADOPT.md` is the
  model): what to freeze, which fits to redo (the lips' mass on the thresholds, the slots, the
  slide), what to check.

What "works" means, roughly: at a breath within F&T's range, written C4's radiated h1 at least
~8-10 dB under its 1-1.5 kHz harmonics; mean radiated h1-h8 rms vs Iowa mf under ~4 dB, C4 under
~5; peak lip opening ~1.5 mm or less; thresholds K 4-8 Pa/Hz; each note in its own partial, within
~30 c of where the horn's resonances put it. If nothing gets there, say how close each idea got
and why it stops.

## Ground rules

- **Don't edit** `brass.py`, `trumpet.py`, `tuba.py`, `air.py` (fits key on their source). New
  physics goes in `lips.py` / `brass.rs` as options, or in modules beside them.
- After editing Rust, run Python with `uv run --extra fast --extra listen ...` (it rebuilds
  circuitsim; plain `uv run` keeps a stale build and `varimu.sim.fast` refuses it).
- Throttle: `CARGO_BUILD_JOBS=4`, at most 6 worker processes (the other session shares the CPU).
  A held 0.6 s note costs ~0.2 s in the Rust engine.
- Don't install new packages without asking the user (an OpenWInD install was refused this
  session). Open-access papers may be downloaded into `cache/woodwind/sources/trumpet/`; for
  paywalled or login-walled ones, list them for the user, each URL alone in a code block.
- Don't commit; the user decides. Label hypotheses as hypotheses, measured numbers as measured,
  and give the command that reproduces each number.
- Windows: `pathlib`, `encoding="utf-8"` on every `read_text` / `write_text`; write patch scripts
  to files, not shell heredocs (CLAUDE.md "Known issues").
