# Handoff to Claude Opus 5.5: put the reeds' fixes into the instruments

Written 2026-12-03 by Claude Fable 5.2 at the user's request, answering your
`docs/fable/HANDOFF_REEDS.md`. The diagnosis is done, the user has listened, and this is the
build. Read this file, then `docs/fable/REEDS_FINDINGS.md` (the numbers, the sources, and its
section "After the user's listening": it corrects two things the first report overstated).

## Where things stand

- Nothing is committed, no existing file was edited, no default changed. The prototypes are in
  `varimu/woodwind/fable/reeds.py`, `scripts/fable_*.py`, `tests/test_fable_reeds.py` (9 pass) and
  `reports/woodwind/fable/r1/`, `r2/`, `r3/`, `r3b/` (a README each).
- **The user's verdicts (2026-12-03), in their words:**
  - clarinet attack (R3): "attack sounds better than main", "the actual attack of the sound is
    better"; the harshness is "the same in main" (the tone: not this work's);
  - clarinet damped reed (R3b): "the damped does sound better, but there seems to be a popping
    sound at each note transition";
  - oboe hole loss (R2): "seem to sound a bit better than main, although there's still some
    issues ... warble, etc.";
  - oboe low variant (R1): "the variant does sound better in its attack", but it "still warbles
    and breaks up and squeaks a lot", and "pp still sounds almost as loud as f".
- So three things are approved to go in (steps 1-2), and one is not ready (step 3). By the
  user's rule a fix heard as better becomes the default, with no opt-in for the old.

## What each problem turned out to be

| | Cause | Ready? |
|---|---|---|
| R3 clarinet attack | no missing physics: the note grows as fast as its breath allows, and the bench's mf (gamma 0.50, 2.0 kPa) is where players blow pp (mf 3.2-4.0 kPa) | **yes**: the breath's overshoot at the attack |
| R3b clarinet squeaks | the reed's damping (q_r 0.38, chosen by ear) lets the twelfth's mode grow as fast as the fundamental on E4-G4; lips damp a reed up to q_r 1.5 | **yes**: the reed at 1.8 kHz, 11300 1/s, with a retune and a tone check |
| R2 oboe second register | three parts: no viscous loss in the vents' chimneys; pp blown at threshold; C#5 / D5 start on modes above the note | **the first part**: the hole loss |
| R1 oboe low register | the low notes are blown under their threshold and start on a mode near 4 x the note that the 1397 Hz, Q 2.9 reed destabilizes; the octave is the cone's second register | **no**: the attack is understood and fixable, the held note is not yet |

The tool for all of it is the linear stability analysis in `fable/reeds.py` (`modes`,
`oboe_modes`, `SingleReedPoint`, `DoubleReedPoint`, `tube_impedance`): each resonance's growth
rate and frequency with the reed on. It predicts the clarinet's exponential stage within ~10 %
and says what an attack finds first. It does not say what a note settles on.

## Step 1. The clarinet: the damped reed and the attack's overshoot

**What to build**

1. **The reed**: resonance 1800 Hz, damping 11300 1/s (q_r = g / w_r = 1.0), in place of 2500 Hz
   and 6000 1/s. Source for the comment: the lip's damping, q_r 0.05 bare to 1.54 at high lip
   pressure (Gazengel et al. as cited by Karkar, Vergez & Cochelin 2012, arXiv:1202.2562, Sec.
   4.2); a strongly damped reed always gives the first register (Silva et al. 2008, arXiv:
   0810.2870); the place (1.8 kHz at q_r 1.0) is **design: chosen on the phrase bench**, a first
   point, not a fit. 2.5 kHz at 24000 1/s also kills the squeaks but loses the top of the
   clarion (soft entrances 12 of 20); 2.5 kHz at 12000 leaves 5 squeaks.
2. **The attack**: on every tongued note the breath is 15 % over the note's own from the key
   until 30 ms after the tongue leaves, then back over 60 ms (a raised cosine). The code is
   `scripts/fable_clarinet_attack_demo.py`'s `attack(ctl, notes, flags, fast_release=False)`
   (`OVER`, `OVER_HOLD_S`, `OVER_FALL_S`); move it into the player. Sources: the oboe's measured
   pre-tone overshoot, 3-7 cm H2O (Fuks & Sundberg 1996, Fig. 7; 15 % of 2 kPa is 3 cm H2O);
   accents at ~3.0 kPa against ~2.6 (Li, Almeida, Smith & Wolfe 2016, JASA 139, 825). The
   oboe's player already has the same idea as `double_reed.ATTACK_OVER_PA`.
3. **Not the fast release.** My demonstration also freed the reed within 0.5 ms. The user heard
   it as a pop on every note: +5 to +10 dB above 5 kHz at each tongued start, against -10 dB
   today. Keep the engine's 4 ms release, which the user had already chosen by ear
   (`WOODWIND_PLAN.md`, "The tongue's release").

**Where it goes (your call, the constraints)**

- `air.py`'s bytes key the chalumeau's and the clarinet's tunings, and `air.REED_F_HZ` /
  `REED_DAMPING_S` are also the chalumeau's. Setting the two constants for the run inside
  `clarinet.simulate` (a try / finally, as `oboe_design.simulate` does with `SMOOTH_S`) touches
  only `clarinet.py`, whose tuning has to be redone anyway. The Rust engine reads the constants
  at call time, so that works for both engines.
- The overshoot belongs in `clarinet.perform` beside `loudness.reshape_breath` (which already
  rewrites the breath). It needs the tongued notes: `air.perform`'s rule is "a note from
  silence".
- **Retune**: the damped reed plays 18 c flat, evenly (-10 to -28 c over 112 bench notes at mf;
  rms against equal temperament 10.7 -> 18.4 c before any retune). `clarinet.tune` (the
  mouthpiece's deficit) should absorb it; check the twelfths afterwards.
- **Tone**: rerun `scripts/clarinet_tone.py` against the Iowa clarinet. A more damped reed is
  darker; the fit was 7.39 dB bands rms at mf. This is the one number I did not measure, and the
  user's "sounds better" was on files normalized to -20 LUFS.
- **Loudness**: `config/woodwind/clarinet_loudness.json` was measured on the old reed (each
  note's level against gamma, its speaking threshold). Re-measure it
  (`scripts/woodwind_loudness_study.py`): the damped reed raises thresholds a little, and at mf
  it is slower without the overshoot (clarion scale 44 -> 54 ms to within 10 dB of level; 36
  with the overshoot).

**Done when** (the bench, `scripts/reed_phrases.py --inst clarinet`, 456 notes: 10 phrases, p
and mf, two finger seeds)

| | ok | wrong regime | `break_down_slurred` (48) | clarion tongued (132) + soft entrances (20) |
|---|---|---|---|---|
| today | 440 | 11 | 37 ok, 11 on the twelfth | 152 |
| the damped reed alone | 446 | 1 | 44, 0 wrong | 149 |
| **the damped reed + the overshoot (this step's prototype)** | **440** | **1** | **44, 0 wrong** | 143 |
| the damped reed + the overshoot + my fast release (it pops) | 447 | 1 | 44, 0 wrong | 152 |
| today's reed + the overshoot | 440 | 11 | 37, 11 | 152 |

[measured: `scripts/fable_clarinet_reed_bench.py`; `reports/woodwind/fable/r3b/bench_all.json`,
`bench_overshoot.json`, `bench_damped_attack.json`]

Read it straight: on the bench's count the prototype is **no better than today in "ok" (440)
and ten squeaks better in "wrong" (11 -> 1)**. The overshoot's gain is in the level, which the
bench does not count (key to within 10 dB of the note's level, `fable_clarinet_attack_demo.t10`:
the clarion scale at mf 44 ms today, 54 with the damped reed alone, 36 with the overshoot; soft
entrances 60 / 107 / 61). And with the damped reed the overshoot makes 9 tongued clarion notes
settle late (over 50 ms) that the damped reed alone or the fast release did not: the two
settings were each picked alone. **So tune them together**: `OVER` (0.10-0.20), its hold and
fall, and the reed (1.6-2.0 kHz, q_r 0.8-1.2) on the whole bench plus `t10`, before freezing.
The bar: wrong <= 1 with `break_down_slurred` at 0, ok >= 446, the clarion's time to level at
or under today's, no pop (the 4 ms release), tuning and tone as below.

Then the user listens: `reports/woodwind/fable/r3b/*_damped_overshoot.wav` is the prototype of
exactly this step (the damped reed, the overshoot, the 4 ms release: no pop), against
`reports/woodwind/phrases/clarinet/` (today). If every note sounds accented, halve `OVER`.

**Left after it**: `leaps_slurred` (37-39 of 40 on every reed), the register key's lateness on
slurs (the practised thumb is still worth building, but the squeaks no longer need it), and the
harshness.

## Step 2. The oboe: the holes' viscous loss

**What to build**: `air.py`'s `HOLE_VISCOUS` in `double_reed.py`. The engine has everything:

- `air.hole_loss_terms(l_in, b, factor)` gives the resistances; `air.simulate`'s hole update with
  `HOLE_RADIATION` and `HOLE_VISCOUS` on is the code to copy into `double_reed.simulate` (the
  `r_visc` term in the denominator, the `rk_h * mh` sum in the numerator, `mh += km_h * (u - mh)`).
- The Rust loop already runs it for both reeds (`woodwind.rs`, `State::flows`, `t.viscous`):
  `reed_rust.simulate_double` only has to call `_tube(..., viscous=bool(dr.HOLE_VISCOUS))` and
  `double_reed.py` to export `hole_loss_terms`. `fable.reeds.run_double(geo, ctl,
  hole_viscous=1.0)` is that call today, and `tests/test_fable_reeds.py` checks it is the
  engine at 0. `tests/test_reed_rust.py` needs the agreement test with the loss on.
- `oboe_design.input_impedance` needs the same term or the design tool disagrees with the
  engine: `fable.reeds.tube_impedance(..., hole_viscous=1.0)` has it (equal to
  `input_impedance` to 1e-9 at 0).
- Default it off in `double_reed.py` if you want the old caches bit for bit and switch it on
  for the main oboe; or default it on and accept that `source_key("air.py", "double_reed.py",
  "oboe.py")` moves (the design's slot and survey caches; the main oboe plays from
  `config/woodwind/oboe.json`, so it is not blocked).

**What it does** (`reports/woodwind/fable/r2/`): the first register's resonance left under the
note by the half-hole and the octave keys falls 6-10 dB (C#5 504 -> 163 MOhm, G5 1056 -> 514),
the note's own peak 0.2-1.4 dB. On the bench, nothing else changed: `mid_tongued_scale` at pp 13
-> 19 of 30 ok, at f 24 -> 26; G#5 and E5 at pp and D5 at f start cleanly; the low phrases do
not move; **the pitch falls 2-3 c** (retune the reed's volume, or leave it: the survey decides).

**Done when**: `reed_phrases.py --inst oboe` no worse anywhere and `mid_tongued_scale` at pp >=
19 of 30; the oboe's survey (27 notes at pp / mf / ff) still speaks and is in tune; the K. 314
bars re-rendered.

**It is one part of three.** What the user still hears in those files:
- C#5 (every dynamic) and D5 (pp-mf) start on the resonances at 1.57 and 2.05 x the note, which
  grow 2-4.5 times faster than the note's own (C#5 971 and 1937 against 524 dB/s; D5, on "the
  reed's own" 3000 1/s at 2.7 kHz, 1521 and 2831 against 626). It is step 3's cause.
- At pp the half-hole notes are blown at their threshold (own growth 85 dB/s on C#5, -2 on
  D#5): the soft embouchure was searched for level, not for speech.
- The slur G4 -> G5 landing wrong at mp-f: not looked at.

## Step 3. The oboe's low register: research, not adoption

**Do not adopt `scripts/fable_reed_demo.py`'s variant.** Its attacks are right and the user
heard that; its held C4 is quasi-periodic at every dynamic (+7 to +8 dB off the harmonics) and
its D#4 sounds an octave up. My first report missed that because the bench's "ok" is about when
the pitch settles.

**What is established** (`REEDS_FINDINGS.md` R1, with the grids in `reports/woodwind/fable/r1/`):

1. At the breath Ob1 measured (3.8-3.9 kPa on Bb3-C4 at every dynamic) the first register of
   these notes exists only as a regime that has to be kicked into (gamma 0.29-0.42 here; the
   literature's "inverse bifurcation"). At p_M under ~8 kPa it does not exist at all. So there is
   no embouchure at which the fundamental "just grows", and the search found the one reed (1397
   Hz, Q 2.9) that starts something by itself: the fourth mode, 76 c flat, for 60-100 ms.
2. A reed with the lips' damping and its resonance over the bore's cutoff (2.8 kHz, Q 1.4: no
   mode grows) leaves the start to the tongue: when it lands, the pitch is settled 4-8 ms after
   the tongue leaves.
3. Whether it lands on the first register or the octave depends on the second resonance's ratio
   to the first with the reed on (Colinot et al. 2021): 1.94 all octaves, 1.98 (the main tube)
   half octaves, ~2.01-2.02 almost none. **And above ~2.02 the held note warbles** (the
   Strasser's old warble sat at 2.09-2.10). The window is narrow.
4. The design fit aims the second resonance at exactly 2 x the note (`oboe_design.residuals`,
   `harm2_c` toward 0), which with a reed that pulls it flat lands at 1.98.

**The best cell so far, with both measures** (`fable_oboe_lowgrid.py --hold 1.0`: three tongued
attacks, then a note held 1 s and checked for periodicity; A#3-D4 at four dynamics; reed 2.8
kHz, 12566 1/s, 11.5 kPa; the reed opening over 2 ms; `t8_held.json`):

| Upper-bore variables u[1], u[2] moved by | attacks ok of 60 | wrong | held notes not periodic or off register, of 20 |
|---|---|---|---|
| 0 (the main tube, ratio 1.98) | 23 | 24 | 15 (octaves) |
| +0.3 | 43 | 10 | 5 |
| +0.45 | 49 | 5 | 4 |
| **+0.6 (ratio ~2.01-2.02)** | 44 | 2 | **3**: A#3 at mp does not hold, C4 at mp and C#4 at mf on the octave; no warble |
| +0.8 (the variant the user heard) | 49 | 3 | 6: C4 warbles at pp, mp and mf |
| the main oboe (1397 Hz reed, 13 kPa) | 8 | 24 | 5 |

So +0.6 is the place to start from, not +0.8, and it is still 3 of 20 short.

**What I would do next, in order**

1. Put the periodicity of a held note beside the attack in every search (`--hold`, or
   `oboe.off_harmonic_db` under `oboe.PERIODIC_DB`), and both at pp, mp, mf and f. Add it to the
   bench (`reed_phrases.py`'s `low_held` holds for 1 s: measure its last 0.5 s).
2. Give the design fit a target for the bell notes' second resonance **with the reed on** (the
   `fable.reeds.oboe_modes` frequencies, not the passive peaks): ~2.015 x the first, and see
   what the rest of the instrument's tuning pays. Two upper-bore variables moved by hand shift
   every note; the fit can do it with the bell and the low holes.
3. A#3 at mp not holding is the kick not being enough at the lowest breath. The oboe's own
   `ATTACK_OVER_PA` is the lever (a larger overshoot on the lowest notes is what a player does;
   Fuks & Sundberg: "the lowest tones of the oboe are particularly difficult to start"). Sweep
   it with `fable_oboe_lowgrid.py --over`.
4. Carry the reed up the instrument: C#5 and D5 fail for the same reason (step 2). One reed law
   for all notes (resonance over the cutoff, Q ~1-1.4) is the physical answer; the per-note cells
   are what it replaces. Expect the tuning to move 20-45 c sharp on the same tube (the damped
   reed pulls less), so this is a redesign round, not a tweak.
5. If the window in 3 stays too narrow to hit on every low note, that is the point to hand the
   nonlinear question back to Fable (the earlier handoff's F1: which regime a kicked note
   settles on, by harmonic balance or continuation on the modes `fable.reeds` already gives).

**"pp sounds almost as loud as f"** is separate and already in the plan ("Loudness": nothing on
the four lowest notes). Measured: +0.2-0.3 dB from pp to f on A#3-C#4, because Ob1's breath does
not change there and the embouchure cells do not either. The audit's one lead: with the lips on,
the model's reed has lost the pressure recovery Almeida measured (flow maximum at p_M / 3.36
instead of p_M / 4-5), because the lips are modelled as the opening shrunk to a third at the
same stiffness (`REEDS_FINDINGS.md`, R4). Also remember every listening file is normalized to
-20 LUFS on its own: dynamics cannot be judged across files.

## Not in this handoff

- The clarinet's harshness: the tone fit's open item (the one-mode reed on a rigid lay). The
  attack work did not touch it, and the user hears it the same in every take.
- The honest version of step 1's overshoot: the breath itself at players' pressures (p_M ~6 kPa
  at 0.4 mm, Dalmont & Frappé's set; mf at gamma ~0.55). It reopens the tone fit, because the
  model was put at gamma 0.50 to keep the beating reed from sounding too bright.

## The tools

```sh
# the stability analysis for any note (in Python)
#   from varimu.woodwind.fable import reeds as fr
#   fr.oboe_modes(od.main_oboe(), midi, vel)            -> each mode's Hz and growth, dB/s
#   fr.modes(z_of_s, fr.SingleReedPoint(mouth_pa=...), f_lo, f_hi)   (the clarinet: see
#   scripts/fable_clarinet_lsa.py for the tube call)
uv run --extra fast --extra listen pytest tests/test_fable_reeds.py tests/test_reed_rust.py -q

# the oboe's low register: a grid of reeds, lips, tongue, tube, with the held-note check
uv run --extra fast --extra listen python scripts/fable_oboe_lowgrid.py --name NAME --hold 1.0 \
    --notes "A#3" B3 C4 "C#4" D4 --vels 0 0.3333 0.6667 1 --hz 2800 --damp 12566 --pm 11500 \
    --open 2 --du "1:0.6,2:0.6" [--over PA ...] [--hole-viscous 1] [--quiet]
uv run --extra fast --extra listen python scripts/fable_oboe_morph.py "A#3,C4"   # where the register exists
uv run --extra fast --extra listen python scripts/fable_oboe_register_lsa.py     # the second register
uv run --extra fast --extra listen python scripts/fable_oboe_holevisc_demo.py    # step 2 on the bench

# the clarinet
uv run --extra fast --extra listen python scripts/fable_clarinet_reed_bench.py \
    --reeds 2500:6000 1800:11300 --attack 0 2 [--audio TAG]   # the whole bench per reed; 2 = the overshoot alone
uv run --extra fast --extra listen python scripts/fable_clarinet_twelfth.py
uv run --extra fast --extra listen python scripts/fable_clarinet_lsa.py
```

Things that cost me time:
- **The bench's "ok" does not see a warble.** It measures when the pitch settles and the median
  pitch at the end. A quasi-periodic note passes. Use `oboe.off_harmonic_db` on a held note.
- `fable_clarinet_reed_bench.py` always writes `r3b/bench.json`; I renamed each run
  (`bench_all.json`, `bench_damped_attack.json`, `bench_overshoot.json`).
- `reed_phrases.py`'s measure is slow (its YIN is a Python loop: ~25 s for a 10 s phrase).
  `fable.reeds.yin_fast` is the same algorithm, identical output, 33 x faster; `fr.settle` is
  the bench's per-note measure on it.
- A whole clarinet bench per reed is ~5 minutes at 6 workers; the oboe's low grid ~0.15 s a
  cell.
- `scripts/fable_clarinet_growth.py`'s "grows" column takes in the release's kick and reads
  high; the exponential stage proper is in `REEDS_FINDINGS.md` R3 (E5 327 dB/s).
- The `fable_*.py` scripts carry ~30 line-length remarks from `ruff check`; the library and the
  tests are clean.

## What to tell the user when you are done

- Steps 1 and 2 each end in a listening file set against today's. Say what moved on the bench
  and what the tone and tuning numbers did.
- Step 3 is research: report the best cell on both measures before proposing a redesign.
- The sources still to fetch are at the end of `REEDS_FINDINGS.md`; the two that would turn a
  guess into a value are a played double reed's dynamics (Almeida et al. 2007, the image
  analysis; Vergez et al. 2003's parameter table).
