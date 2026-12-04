# Handoff 2: the player who prevents (the oboe), 2026-12-03

For the next session. Read this, then docs/WOODWIND_PLAN.md "A player who listens" and its subsection
"The second pass" (everything built and measured so far), then CLAUDE.md's woodwind paragraph.

## Where it stands

- **The audit** (`varimu/woodwind/audit.py`: `audit`, `faults`, `summary`) judges every note's body on
  the radiated sound; real oboes read clean (Iowa 6 / 77 notes faulted, mostly pp; URMP 11 / 604). Use it
  for every claim; never the phrase bench's settle time alone.
- **The failures** (the main oboe, `scripts/oboe_player_study.py open`): C4 starts on its octave ~120 ms
  after the key and stays (held, swells, decrescendos at pp / mp); C#4 slips to it 100-200 ms in; A#3
  settles slowly from ~40 c flat. The notes are bistable: no single lever is monotone for the attack (C4
  at mp breaks at its own setting, holds at 0.9 and 1.1 of its lip pressure), but a broken C4 comes back
  and stays when the reed is opened 10-30 % for ~300 ms.
- **The player** (`varimu/woodwind/feedback.py`: `Player`, `humanize`, `fluctuation`): feel 40 ms, ear
  120 ms; bite / cushion / breath as lags with rate limits; the muscles' slow wander and 6-10 Hz tremor.
  Over 612 notes: time off the note open loop 3.9 %, muscles' motion alone 8.7 %, **rescue 1.1 %**; every
  rescued break is a 90-160 ms crack and back. The pitch hold does nothing (the bite isn't a monotone
  pitch lever here; the reed's resonance is, ~+1 c per %).
- **The user's verdict (2026-12-03):** "the other ones will flip octave and stay there on the second note,
  but the rescue notices the flip and corrects the note. Very cool." Not a default yet.
- Python reference only for a listening player (~4 x slower than real time); open-loop runs, humanized
  or not, go on the Rust engine.

## The next steps, in order

1. **Calibrate the muscles' motion against real players.** `WANDER` / `TREMOR` are provisional. The
   humanized model's notes should fluctuate as the real ones do on the audit: Iowa's low notes at mf / ff
   read wobble 2.5-3.5 c, jitter 0.5-1 c, level pulsing 0.4-0.8 dB; URMP's wobble 1.7-2.6 c, jitter
   1.0-1.5 c. Measure the humanized open-loop notes (Rust, many seeds) and fit the sizes (and the
   wander's time constant) so the numbers match. This decides how often the instrument breaks by itself.
2. **Prevention: a player who rehearses.** A good oboist rarely cracks at all (the real recordings: 0
   breaks of 50 ms in 680 notes). Two layers, both the player's, compared on the audit with the rescue
   kept as the safety net:
   - *a rehearsed attack*: per low note and dynamic, the attack's embouchure offset (bite, breath,
     cushion over the first ~200 ms, then back to the note's own) found by rehearsal: the offset that
     breaks least over many humanized seeds (Rust, open loop: fast). This is also where A#3's slow flat
     settle should be fixed (the ear can't reach it in time);
   - *anticipation*: the ear already calls "octave" while the audit still has the note with its odd
     harmonics fading; act on that early warning (a smaller, earlier relax) before a full flip.
   Report cracks per note against reality, time off the note, and whether the attacks still sound like
   the note's own.
3. **Listening files for the user** (invented phrases that isolate the symptom, loudness-matched):
   open / rescue / rehearsed + rescue on the phrases where C4 / C#4 broke, plus a check that nothing
   sounds synthetic (no swept control, the muscles' motion felt, not heard as wobble).
4. **Only then, options for the model** (bring them with numbers; the user decides): (a) lips that move
   the reed together (bite: rest opening down, resonance and damping up; would give a monotone pitch
   lever of ~+-10-20 c and widen the window); (b) the reed slit's turbulence (a mouth-noise stand-in at
   3 % matches Iowa pp's floor but doubles C4's octave starts: needs the listening player); (c) an airway.
5. **Rust**: the player into `crates/circuitsim/src/woodwind.rs` only once the user wants it in renders.

**Step 0 done (2026-12-03, docs/OBOE_DEPTH_PLAN.md):** rerun; the counts stand (only the "near octave"
calls are gone; `law6`'s breaks 26 -> 69). And the oboe depth work (O0-O3) found the low notes blown under
their own threshold, which the player's rehearsal would be compensating for: read OBOE_DEPTH_PLAN.md first.

**Step 0, as it was asked:** the user labelled `low_held_f_reedlaw.wav` note by note and the
audit and the ear were recalibrated on it the same day (docs/WOODWIND_PLAN.md, "The user's verdict and
labels": the octave heard at -15 dB of odd harmonics up to A4, a `wrong_start` fault, the ear's margin
0.06). The player study's numbers (open / players / listen) predate that: rerun them and update the
plan's table before building on them. These recalibration edits were left uncommitted (another session
was running in the repo): commit them first if the user says so.

## The user's rules

Stop for the user's ear before making anything the default; don't commit until the user says; targeted
tests only (`tests/test_woodwind_audit.py`, `tests/test_woodwind_feedback.py`, `tests/test_reed_rust.py`);
physical levers only, no DSP on the output; judge whole notes, not attacks, against the real recordings
(Iowa: `varimu/woodwind/reference.py` `OBOE`, mind its pp C4-B4 file has no C#4; URMP:
`real instrument samples/URMP_woodwinds/`); fold results into docs/WOODWIND_PLAN.md and CLAUDE.md.

## Commands

```sh
uv run --extra fast --extra listen python scripts/oboe_audit_check.py [--only iowa urmp renders]
uv run --extra fast --extra listen python scripts/oboe_player_study.py (open | levers | rescue | players | listen) [--only P ...] [--dyn ...] [--seeds ...] [--strategies ...] [--tag T]
uv run --extra fast --extra listen pytest tests/test_woodwind_audit.py tests/test_woodwind_feedback.py tests/test_reed_rust.py -q
```
