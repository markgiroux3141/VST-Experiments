# Handoff to Claude Fable 5.2: lips that play softly, steadily and in tune

Written 2026-12-03 by Claude Opus 5.5 at the user's request, for Claude Fable 5.2 working in this
repository's **trumpet worktree**, `D:\Claude Code Projects\VST-Experiments-trumpet` (branch
`trumpet`; Windows, Claude Code). **Discovery plus a prototype**: find what the trumpet's lips are
missing, so that the instrument has a stable soft regime, holds its pitch across dynamics and
plays steady notes; show it working in the fast engine; write it up. The session that wrote this
will build from your write-up.

**Work only in the worktree.** Another session uses the main checkout
(`D:\Claude Code Projects\VST Experiments`); don't touch it.

## The problem

The user heard the trumpet play URMP's lyrical Bach parts (the Air, Jesu, the Arioso) beside URMP's
own recordings: at mf "very brassy compared to the reference ... the note transitions sound very
loud and almost snappy". A softer rendition (each note's breath and lip tension chosen so it is in
tune and its lips don't collide) gave a tone they like ("the actual tone of the trumpet is good in
the soft examples") but "horribly inconsistent. A lot of the time, the notes don't even sound, and
when they do there's a breaking up fluttering sound." Measured: 40-50 % of the soft notes fail.

This session's conclusion (every number in `docs/TRUMPET_PLAN.md` TP5, "Soft playing"): **the lip
model has no stable dark soft regime.** Its soft tone exists only at the edge of speaking. Four
faults, probably one cause:
1. **The top end is set by collision.** When the lips start to collide each cycle (from ~1.1x the
   threshold breath), the radiated 4-8 kHz band jumps ~7 dB and h8-h10 15-20 dB. Real lips at
   quiet levels don't close (Bromage 2007). Without collision the model's top is URMP's / Iowa
   pp's.
2. **The pitch follows the breath 5-10x too strongly.** Iowa's trumpet (one player, pp / mf / ff,
   32 notes): pp - mf +2 c, ff - mf +10 c. The model: 40-60 c from 1.2 to 2.5x the threshold breath,
   100-150 c from its quiet non-colliding regime. So a soft note needs firmer lips (tension ~1.05-
   1.09 of the note, mf uses ~0.95) to be in tune...
3. **...and there the lips beat between two horn resonances.** Concert G4, breath 1.7x, tension
   1.05: 392 Hz and ~460 Hz together, a 65-70 Hz beat, 45-50 % amplitude modulation (not period
   doubling: f0/2 -30..-36 dB). The note 2 dB softer locks to 392 Hz. Even at mf, a third of the
   pieces' notes are modulated over 1.5 dB at 4-40 Hz (URMP 1-4 %); concert C4 modulates 2-3 dB in
   every cell tried, its mf cell included.
4. **Attacks flash.** Each attack's first cycles are 2-7 dB brighter (2-8 kHz re the whole) than the
   note that follows; URMP's players 0-2 dB, PHENICX's dry professionals ~0. In real brass the upper
   harmonics build up later than the low ones (Risset & Mathews, Physics Today 22, 1969).

Played as the player plays (`trumpet_tension.soft_check`: three tongued notes, the middle 2 dB
down), **no cell of tension 1.0-1.075 x breath 1.5-2.1x passes on any note of concert G3-F5** (on
pitch and periodic, envelope modulation <= 1 dB, in tune within 15 c, lips closed <= 2 % of the
cycle). Parameter changes tried, each failing: the lips' resonances laid out as measured on human
players (Newton, Campbell & Gilbert, JASA EL 123, 2008: an outward-striking resonance at ~0.55 of
the note, an inward one at ~1.27, Q 1.4-1.6) with `swing_ratio` / `q` / `q_swing`: all 24 layouts
silent to 2.5x; the lips' Q toward 1.5: silent; Q 2: no steady cell. The lip channel's air
(unsteady Bernoulli: the channel's inertance and Poiseuille friction, `Lip.chan_inert_m` /
`chan_viscous`, built this session, both engines): real but small (1-3 dB at 4-8 kHz), left off.

The question for you: **what physics are these lips missing, such that a real player's lips can
play pp in tune, steadily and without colliding, hold their pitch from pp to ff, and start a note
dark?**

## What to read first

1. `CLAUDE.md` (the worktree's): **Hard rules** and **Conventions**, then the trumpet's lines.
2. `docs/TRUMPET_PLAN.md`: TP1-TP2 (the lip so far), TP5 (the player; "Soft playing" is this
   session), TP6 (the bell).
3. `docs/fable/TRUMPET_LIP_FABLE.md`: your previous write-up, the two-dimensional lip (Adachi &
   Sato's swing and opening on a lever). Its section 6 already named the pitch drift and Newton's
   layout as open.
4. `varimu/woodwind/lips.py` (the reference loop; its docstring lists every option) and
   `crates/circuitsim/src/brass.rs` (the port); `varimu/woodwind/trumpet_lab.py` (`LIP`, `RAD`,
   `blow`); `varimu/woodwind/trumpet_player.py` (the player); `varimu/woodwind/trumpet_tension.py`
   (the tension tables, `soft_check`, `_note_health`).
5. Sources on disk, `cache/woodwind/sources/trumpet/`: Bromage 2007 (thesis: lip opening area vs
   height by dynamic, transients, brassy playing), Boutin et al. 2015 (trombone: pressures and flows
   at the lips, the channel), Newton 2008 / 2009 (the lips' mechanical response), Stevenson 2009,
   Richards 2003, Adachi & Sato 1994 / 1995, F&T 1999, Mattéoli 2021, Vergez & Rodet 2001.

## The tools (each reproduces a number above)

- `scripts/trumpet_lip_layout.py`: a breath sweep per lip layout (threshold, pitch, closure, top).
- `trumpet_tension.soft_check(notes)`: candidates played as the player plays them.
- `trumpet_tension._note_health(x, fs, notes)`: per note level, 4-40 Hz modulation, periodic share.
- `scripts/trumpet_attack_bench.py`: joins' dip / overshoot / flash on the Ode, mf and soft.
- `scripts/trumpet_pieces_tone.py [--tag _soft]`: held-note tone and transitions vs URMP and Iowa.
- `scripts/trumpet_pieces.py [--dynamic soft] [--articulation breath]`: the pieces (18 min each set).
- Iowa's pitch by dynamic: `reference.notes(dyn, octave, reference.TRUMPET)` + `brass.pitch_hz`.

## Directions (ideas, not results; rank them, test the cheap ones first)

- **Why two resonances at once.** The beating appears where the lips' own resonance sits between
  two horn resonances. A linear stability analysis on the measured horn (the previous handoff's
  method) per note and tension should show two unstable modes; which lip properties (mass, damping,
  the swing's coupling, collision) select one. Real lips' low Q (1.4-1.6) silenced ours: why does a
  real player's damped lip still speak? (Mass distribution? A second degree of freedom that feeds
  energy the way the swing lever doesn't?)
- **A lip that can take Newton's layout.** In the two-dimensional lip the opening is driven only
  through the swing's lever, so a swing far below the note starves it. Newton's pair (outward below,
  inward above) as two masses or two modes each driven by the pressures directly (Cullen, Gilbert &
  Campbell 2000's artificial-lip models; vocal-fold two-mass models).
- **Soft tissue and the opening's shape.** Bromage: the area grows like h^1.8 at p and h^0.95 at ff
  (an eye-shaped opening that widens from the middle, constrained by the rim at loud levels);
  contact that is soft and lossy. A regime where the lips nearly close without colliding.
- **The pitch's dependence on the breath** as the measurable target for all of the above.
- **The attack**: whether the new lips start dark (the upper harmonics late) on their own.

## What to deliver

`docs/fable/TRUMPET_SOFT_LIP_FABLE.md`:
- the diagnosis in your words, and anything above you find wrong;
- the model(s) chosen, equations, a parameter table with every value sourced (`web: <url>`, a paper
  with table / figure, or `provisional: model knowledge (...)`), one value fitted per figure;
- predictions before running, then measurements on concert C4 / G4 / C5 (more if it works) against:
  - **steady**: envelope modulation at 4-40 Hz <= ~1 dB in the player's context, mf and soft
    (URMP's notes 0.4-0.5 dB median, q90 1.0);
  - **a soft regime**: in tune within ~15 c, lips not colliding, radiated 4-8 kHz ~-45 dB re the
    whole or darker (Iowa pp -49, URMP -48 to -54; the model's mf -24 to -30), passing `soft_check`
    with margin (the middle note 2-3 dB down still speaking);
  - **pitch vs dynamic**: soft to mf within ~10 c, mf to ff ~+10 c (Iowa);
  - **thresholds**: F&T's K 4-8 Pa/Hz; and the mf tone not worse than now vs Iowa mf;
  - **attacks**: the 2-8 kHz flash 0-2 dB (URMP / PHENICX);
- the prototype as new `Lip` options in `lips.py` **and** `brass.rs` (defaults off, every existing
  call bit for bit, `tests/test_trumpet_lips.py` passing plus an agreement test of yours within
  1e-9), a study script;
- short renders (`reports/woodwind/trumpet/fable_soft/`): the Air excerpt (bars 1-6) at mf and soft
  with your lips beside URMP's excerpt (`reports/woodwind/trumpet_pieces/air_urmp_excerpt.wav`),
  loudness-matched (`varimu.invented.common.finish`), and what to listen for;
- what's left, papers you couldn't get (each URL alone in a code block), and **steps for the
  adopting session** (what to refit: the tension tables, the slots, the player's calibration).

## Ground rules

- Don't edit `brass.py`, `trumpet.py`, `tuba.py`, `air.py` (fits key on their source). New physics
  goes in `lips.py` / `brass.rs` as options, or in modules beside them.
- After editing Rust, run Python with `uv run --extra fast --extra listen ...` (it rebuilds
  circuitsim; plain `uv run` keeps a stale build and `varimu.sim.fast` refuses it).
- Throttle: `CARGO_BUILD_JOBS=4`, at most 6 worker processes. A 2.5 s three-note cell with the
  steepening and bell costs ~14 s; estimate a run's time before calling it quick.
- Don't install packages without asking. Open-access papers into `cache/woodwind/sources/trumpet/`.
- Don't commit. Label hypotheses as hypotheses; give the command that reproduces each number.
- Windows: `pathlib`, `encoding="utf-8"`; write patch scripts with a file tool, not shell heredocs
  (a heredoc turns an escaped `\n` into a real newline).
