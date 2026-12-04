# Handoff: the oboe's settled embouchure (a candidate for the user's ear)

Written 2026-12-04 by Claude Fable 5.2 for a later session (Opus) in this repository. It builds the one candidate
from [OBOE_DARKNESS_FINDINGS.md](OBOE_DARKNESS_FINDINGS.md). **Build nothing until the user has listened to
`reports/woodwind/oboe_darkness/listen/settled/` and said go.** If the user hears no improvement there, stop and
say so.

## What it is

Today each note has one embouchure per dynamic (a "cell": the reed's resonance, its closing pressure, the lips'
damping, the closure's smoothing, the slit's opening), searched so that a note tongued from silence speaks. The
note then stays on it. That cell is where the model's tone comes from, and it measures as the players' ff.

The candidate: a note is tongued on today's cell and, once it sounds, the lips settle to a second cell with the
breath held. Measured on eight notes, the settled cell has the slit at about two thirds of today's (the area
stiffness x1.5), the lips' damping x2-4, and on some notes the closing pressure x0.8 or the reed's resonance x1.25.
On E4, A4, C5 and E5 it measures on Iowa's mf top at 3-5 dB under today's level. A#3, C4 and D4 improve but stay
short. Numbers: `reports/woodwind/oboe_darkness/README.md`, "The settled states".

Nothing in the engines changes. Both already take every embouchure value per sample (`ReedControls`), so this is
the player's layer in Python only, and `tests/test_reed_rust.py` is not involved.

## Tools that exist

`scripts/oboe_darkness.py` (read its docstring first):

- `held_ctl`, `ramp`: a held note's controls with every embouchure array filled, and a factor moving between two
  times.
- `_settled_run(geo, m, x, breath_x, seed)`: today's tongued note, then the move to `x = (ks, pm, damp, fr)`
  between 0.20 and 0.45 s. `_body` reads its held second.
- `frames`: a run read per 64 ms frame (pitch, level, top, the 2-3 kHz band, the share of the period the reed is
  shut, the swing).
- `frontier [--low]`: the grid search by continuation, with its steadiness and pitch filter.
- `SETTLED`: the states the listening files use. They came off a coarse grid; treat them as a starting point.

Cost: a 2 s note takes about 0.6 s; the 144-point frontier takes about 2 minutes per note on one core.

## Steps

1. **The switch.** In `oboe_design.Oboe`, a field `settle` (empty: today's oboe, bit for bit): per note and dynamic,
   the factors (ks, pm, damp, fr) on that note's cell, plus two times (when the move starts after the tongue lets
   go, how long it takes). `od.perform` applies it to the arrays `dr.perform` returns, as `tongue_opening` does for
   the tongue. A config's `settle` block feeds it (`main_oboe_from`). A candidate config goes in
   `reports/woodwind/oboe/settle/<name>_config.json` and plays through `$VARIMU_OBOE`, as `law6` did.
2. **Slurs and re-attacks first.** These decide whether the idea survives phrases, so test them before any search.
   - A slur into a note: does the note hold if the lips go straight to the settled cell (it is already sounding),
     or must they pass through the attack cell?
   - A re-attack 45 ms after a note (the case that broke A#3 before).
   - How short can the move be? Try 50, 100 and 250 ms. A fast passage has no 250 ms to spare.
   Run these as invented phrases (`scripts/reed_phrases.py --inst oboe` with `$VARIMU_OBOE`), read by the whole-note
   audit and the describer.
3. **The search, per note.** `frontier` on a finer grid around the recipe (ks 1.2-2.2, pm 0.7-1.3, damp 1-6, fr
   0.8-1.4), all chart notes. Choose by rule, in this order, and tag each chosen value "design: settled by
   continuation (scripts/oboe_darkness.py frontier)":
   - steady and periodic over 1.5 s, within 10 c of the note, on three seeds and with the breath +-5 %;
   - its neighbours in the grid pass too (a margin, so a small error doesn't drop the note);
   - its level is the players' step under today's cell: Iowa's mf - ff for that note, or the median 2.9 dB where
     Iowa's step is under 1 dB;
   - among those, the swing nearest 1.1 p_M.
   Tone is not in the rule. It is the check below.
4. **The dynamics.** Today's cell becomes ff (vel 1). The settled cell is mf (vel 2/3), blended between as
   `ff_share` blends today. Below mf the existing soft layer stays; check that its cells and the settled cell meet
   without a jump (`tests/test_woodwind_dynamics.py`'s cases).
5. **The checks against the players**, before the ear:
   - the top of each note's settled mf inside the Iowa-Philharmonia band (`reports/woodwind/oboe_lips/c_band.json`,
     the `_fw` fields), and how many notes pass;
   - the rise from mf to ff, median over the notes, against the players' (Iowa's median +12 dB);
   - the phrase bench and the whole-note audit no worse than the main oboe's 70 bad of 688;
   - Mozart's K. 314 bars re-rendered, the audit per take.
6. **Listening files**, each beside Iowa and Philharmonia: held notes at mf and ff, one tongued scale, one slurred
   phrase, the K. 314 bars. Then stop for the user.

## Known limits (say them when reporting)

- The low register stays bright: at Iowa's level step A#3, C4 and D4 measure 5-17 dB over Iowa's mf. This candidate
  doesn't fix the kazoo; it may reduce it (A#3's 2-3 kHz band falls 4-7 dB).
- A#3's settled states play 13-16 c sharp where today's cell is 30 c flat; the lips' tuning (`lips_tuned`) will
  need redoing for the settled cells.
- Whether real oboists move the embouchure after the attack has no source. Grothe (Sec. 4.3) is the source that a
  tight embouchure with a small slit is the soft one. Keep the tags honest.
- The settled cells came from continuation on the designed tube. The tube was fitted with the attack cells held, so
  some pitch drift is expected; don't re-fit the tube in this handoff.

## Rules (the user's)

Targeted tests only (`tests/test_oboe_design.py`, `test_oboe.py`, `test_woodwind_dynamics.py`,
`test_woodwind_audit.py`). No commits until the user says. New behaviour behind a switch defaulting to today's.
Every moved value tagged with what chose it. Listening files short, dry, -20 LUFS
(`clarinet_depth.write_wav`), beside Iowa and Philharmonia. Patch scripts with the Write tool and
`encoding="utf-8"`. Fold results into `docs/OBOE_DEPTH_PLAN.md`, `docs/WOODWIND_PLAN.md` and `CLAUDE.md`.
