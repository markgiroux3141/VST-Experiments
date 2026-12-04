# Handoff: the clarinet depth work (2026-12-03)

## Third session (same day): the squeak, written B4 and step 4 done, waiting for the user's ear

Read docs/CLARINET_DEPTH_PLAN.md "The squeak and written B4" and "Step 4 (D7)" first. Three candidates, each behind a
switch defaulting to today's clarinet (bit for bit; 77 targeted tests pass), each with its own tuning / level-table
cache tag, selected by name through `scripts/clarinet_depth.py`'s `CLARINETS` (`use_clarinet`):
- the squeak's cure on the instrument side, `clarinet.REED_SWEPT_DL_M` (`swept`): rejected by the audit (B5 / C6 break at
  mf); the remaining fix is the player (register key with the fingers on slurs down across the break), which needs
  `air.perform`'s finger timing (an `air.py` edit: re-keys the oboe's / trumpet's / tuba's caches): ask before;
- `clarinet.LOWER_VENT` "redesigned" (`lvre`, level table `config/woodwind/clarinet_loudness_lowerredesigned.json`);
- `clarinet.GESTURES` "measured" (`gestures`); with `lvre` the vent should be re-sized under it (b 1.25, chimney 5.0 mm
  on the grid, not benched; add it to `LOWER_VENTS` and measure its table before benching).
Listening: `reports/woodwind/depth/squeak/`, `listen_gestures/` (READMEs). If the user adopts one: make it the default,
re-measure what its tag keeps apart (the default level table), re-run the bench's main takes, delete the worse renders.
Pitfalls added: `loudness_table_name()` must know every switch that changes the levels (it once didn't know the vent and
would have overwritten the clarinet's table); `clarinet.air_reed` now also sets `air.REED_SWEPT_M2`, so setting that on
`air` for the clarinet is silently ignored (use `use_swept`); `pitch_hz` with too high a guess reads a chalumeau note's
third harmonic (use `yin_track`).

Later the same session: the user kept today's breath (`GESTURES` "smooth": "punchier"), heard K. 622 on today's clarinet
as "much better" (two new passages: II 1-8, III 0-8), and asked for tapered note ends: `clarinet.RELEASES` / `releases=`
(the breath release, technique II, off by default) and K. 622's `--release breath --swells`; waiting for the user's ear
(the plan's "Ending a note").

## Before the third session: next the squeak and step 4

For a new session. Read this, then docs/CLARINET_DEPTH_PLAN.md (from "Status (2026-12-03, second session)" to
the end), reports/woodwind/depth/README.md ("The order's steps 1-2" onward) and CLAUDE.md's clarinet-depth bullet.
**Nothing is committed** (the user: don't commit until told; the tree also holds earlier uncommitted work:
audit.py, feedback.py and their tests, docs/LISTENING_PLAYER_HANDOFF_2.md: leave those alone).

## Where it stands

The clarinet since 2026-12-03 (the user, by ear: "miles ahead ... sounds really good"):
- **The reed rolls onto the lay** instead of shutting at p_M: `air.REED_ROLL` (off by default in air.py; on for the
  clarinet only), below 0.415 H0 an extra pressure p_M 3.52 ((h_c - h) / H0)^2, fitted to Dalmont, Gilbert &
  Ollivier 2003's Fig. 8 (`scripts/digitize_dalmont_2003.py` -> `data/datasheets/dalmont_2003_fig8.csv`). Ported to
  `crates/circuitsim/src/woodwind.rs` (`SingleReed.h_roll` / `roll`), Rust within 1e-9 of the Python reference
  (`tests/test_reed_rust.py`).
- **Dalmont's embouchure**: `clarinet.EMBOUCHURE` = (p_M 6000 Pa, H0 0.6 mm, w 13.3 mm), set on `air` for the
  clarinet's runs *and* its player by `clarinet.air_reed()`; `clarinet.use_embouchure(...)` for experiments; the
  chalumeau keeps air.py's own reed (4 kPa, 0.4 mm, 12 mm).
- **The breath in players' pascals**: `clarinet.perform`'s default law `"players"` (`loudness.clarinet_players_gamma`,
  `loudness.PLAYERS_KPA`: mf 3.3 kPa interpolated, f 4.0 Pàmies-Vilà 2018, ff 4.6 provisional); below mf each note's
  level curve from `config/woodwind/clarinet_loudness.json` (Iowa's pp 10.9 dB under the note's mf, the floor where the
  note is clean by the whole-note audit). `law="level"` is the old law, `"linear"` air.perform's own.
- Other reeds' tunings and tables are kept apart by `clarinet.reed_tag()` (`_noroll`, `_pm4000_h400_w1200`).

Measured now: every note pp-ff tongued 1 s, 1 of 165 faulted (written B4 at pp, a break); pp at 2.37 kPa, p 2.60
(players 2.1-2.9 / 2.7); mf - pp 10.7 dB (Iowa 11.2), ff - mf 4.6 (Iowa 2.1, the provisional ff); the phrase bench
(`scripts/reed_phrases.py --inst clarinet`, main takes re-rendered) 446 ok / 9 late / 1 wrong; tone 5.54 dB from
Iowa mf (was 7.41). Still off from the players: portato attacks 19-23 ms to steady (theirs 33-48), the mouthpiece
swing 0.76-0.93 x the mouth pressure (theirs ~0.64), the sound outlasting the tongue's touch ~2 x theirs.

## Next 1: the squeak (and the B4 pp break)

- **The squeak** the user heard: `break_down_slurred` at mf, seed 1, the tongued written E4 (concert MIDI 62) at
  t = 7.6 s plays its twelfth (+1881 c) for the whole note (`reports/woodwind/phrases/clarinet/measures.json`, take
  `break_down_slurred_mf`; seed 2 is fine). Isolate it: the phrase's notes before it, the fingers' timing
  (`air.FINGER_*`, the seed's draws), the breath at that moment (the "players" law: E4 at mf 3.3 kPa plus the attack's
  20 % overshoot), the register key's release. Compare the same note tongued from silence (`clarinet_depth.py
  notes_audit` passed it at every dynamic). Fixes must be physical with sources, not tuned to the sound; the
  instrument and player before the player model (memory: design fixes first).
- **Written B4 at pp breaks** (`reports/woodwind/depth/notes_audit/results.json`): the clarion's lowest note, its
  pp from the level table near its floor. Check its floor in the table and the audit's events.

## Next 2: step 4 (D7), the players' gestures

Pàmies-Vilà, Hofmann & Chatziioannou 2018 (`cache/woodwind/sources/clarinet/fpsyg-09-00617.pdf`), Table 1 and Secs.
3.1-3.3, in place of our smooth ramps (`air.perform`: `BREATH_ON_S`, `LEGATO_BREATH_S`, `TONGUE_DELAY_S`,
`TONGUE_MOVE_S`, `BREATH_HOLD_S`; `clarinet.attack_overshoot`):
- portato: the mouth pressure constant through the phrase (ours bumps 0.3-0.5 kPa per note: the attack overshoot on
  every tongued note), tongue contact 37 (14) ms;
- staccato: the breath dips between notes by P_d 1.2 (piano) / 2.2 (forte) kPa slow, 0.8-1.1 fast (ours falls to
  zero when the gap exceeds `BREATH_HOLD_S` 0.25 s, or doesn't dip at all); tongue contact 347 / 115 ms (technique I),
  T_ce 53 ms, p_m at the note's end 2.3 / 3.4 kPa;
- attack 33-48 ms (5-95 % of the mouthpiece envelope), release 44 ms portato, 82-152 staccato.
Measure with `scripts/clarinet_depth.py pv` (their melody, 12 conditions, their definitions;
`varimu/woodwind/depth/articulation.py`, which sets articulation by key timing) against Table 1, and listen with
`clarinet_depth.py ab` (A/B files at -20 LUFS). New player behaviour behind switches defaulting to today's, sources
on every value; then the user's ear before it becomes the default.

## Tools (scripts/clarinet_depth.py; reports/woodwind/depth/)

`pv [--reed NAME] [--breaths ours level players measured]` the melody; `ab --folders A B --keys ...` and
`breath_ab`, `wav_ab --keys a.wav b.wav --name out.wav` listening files; `notes_audit` every note x pp-ff, "now" vs
"before" (this morning's clarinet); `levels`, `pa_levels` level steps vs Iowa; `tone --reeds clarinet [main ...]
[--gammas ...]` vs Iowa ("clarinet" = its own reed; in `depth.reed.REEDS` "main" is the *old* 4 kPa reed without the
roll, "main_roll", "dalmont_mid", "dalmont_mid_roll"); `r1` the reed alone vs Fig. 8; `d0`-`d3` the ladder
(`--engine python` runs the reference). `depth.embouchure.clarinet_reed(r)` puts any `ReedParams` on the clarinet.

## Pitfalls found this session

- `clarinet.air_reed` overrides `air`'s reed constants inside the clarinet's perform and simulate: code that sets
  `air.REED_*` to experiment on the clarinet is silently ignored; set `clarinet.REED_*` (or `use_embouchure`).
- Code that rescales a performance assuming a breath law must name the law (`scripts/woodwind_loudness_study.py`'s
  `steady` / `ramp` assumed the old default and mislabelled gamma by 1.18 x until pinned to `law="linear"`).
- Editing `air.py` or `clarinet.py` changes the clarinet's tuning cache key (re-tunes in ~10 s) and the oboe design's
  / trumpet's / tuba's (re-fit on next use). Don't edit them while pool workers run (they re-tune concurrently).
- A level table's "speaks" needs the whole-note audit, not pitch alone (a note barely holding on is in tune).
- `uv sync` fails on a loaded `circuitsim.pyd` and half-removes it (`scripts/woodwind_workbench.py` on port 8770
  holds it; it was stopped this session with the user's OK). Stop processes by id, never python.exe broadly.
- Clippy's one error (`noise.rs`, a lint in code this work didn't touch) is older.

## The user's rules (in force)

Don't commit until told; targeted tests only (`tests/test_clarinet_depth.py`, `test_reed_rust.py`,
`test_woodwind_loudness.py`, `test_clarinet.py`, `test_woodwind_dynamics.py`: 71 pass now); new physics behind
switches defaulting to today's, the Rust loop checked against the Python reference; physical values with sources,
never tuned to a sound; judge whole notes and check against reality, not the model; short, isolating,
loudness-matched listening files; walled sources as URLs each alone in a code block; fold results into
docs/CLARINET_DEPTH_PLAN.md, docs/WOODWIND_PLAN.md and CLAUDE.md as you go; a fix the user hears as better becomes
the default and the worse renders go.
