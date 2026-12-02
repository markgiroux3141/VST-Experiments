# Violin: soft playing (a focused handoff)

Written 2026-11-30. This comes before everything in `docs/VIOLIN_HANDOFF.md`'s list; that list
waits until this is done. Read this file, then `docs/VIOLIN_HANDOFF.md`'s "Where things are" and
"Rules learned here" (they apply here too), then `docs/VIOLIN_PLAN.md` VN2-VN4 and
"Repertoire".

## The user's verdict

The Méditation excerpt (`reports/violin/repertoire/meditation.wav`, marked p, "doux avec
suavité", then pp) sounds **loud and scratchy, with a very sharp attack**; it doesn't sound
played gently. Their asks:
- **Let the instrument be quiet.** No loudness normalization: soft passages play back soft.
- **A slow attack that eases into a note,** but only if that's correct for pp playing.
  Check it against real players before adopting it.
- **Anything else that darkens and softens the sound.** It must stay physical: a soft sound
  comes from how the violin is played and how it radiates, not from an EQ.

## What is known (measured 2026-11-30)

Third octaves re 400-1300 Hz:

| | 5 kHz | 6.3 kHz | 8 kHz | 10 kHz |
|---|---|---|---|---|
| model, p section (bars 3-8) | -3.7 | -5.2 | -13.4 | -15.2 |
| Iowa pp (D, A strings) | -14.6 | -17.1 | -25.6 | -28.1 |
| Iowa ff (D, A strings) | -2.8 | -8.0 | -11.4 | -16.2 |

- **The model's p is as bright as a real ff, and its timbre doesn't follow dynamics.** The
  real violin is ~10-12 dB darker at the top at pp than at ff. In the model, the Helmholtz
  bridge force's rounding comes from the bow (`BOW = "full"`: thermal friction, ribbon,
  compliant hair: -13 / -22 / -30 dB re 1 / n at 2-4 / 4-8 / 8-12 kHz on a mid-force open D).
  How that rounding depends on bow force and speed hasn't been measured.
- **The player's dynamics map** (`player.DYNAMICS`, provisional): velocity 0 -> 1 is speed
  0.10 -> 0.45 m/s, force 0.15 -> 1.2 N, beta 1/7 -> 1/13. The Méditation's p is velocity
  0.3: about 0.16 m/s, 0.28 N, beta 0.129, mid-region in Schelleng's window. Real soft
  playing is a slower, lighter bow further from the bridge (toward sul tasto, a larger beta).
- **Loudness:** `varimu.invented.common.finish` normalizes every take to -20 LUFS (and so
  `violin_listen.py`'s Iowa references too).
- **Attacks:** a detached note starts with `BITE` 3.2x the note's force over `ATTACK_S` 20 ms,
  eased back over `BITE_EASE_S` 0.15 s. Each slur's bow change gets `LEGATO_BITE` 1.6x. Both
  are provisional, chosen only so notes reach Helmholtz motion (VN3 / VN4).
- **What a slow attack does:**
  - On the old point bow, 200 ms force-and-speed ramps from rest reached Helmholtz motion 0 %
    of the time (`reports/violin/attacks/`).
  - On the full bow (thermal friction) the outcome was nearly independent of the ramp from
    10 to 50 ms (65 %, every attack from 0.34 N up).
  - 100-300 ms on the full bow and at pp forces hasn't been tried.
  - Guettler's attack diagrams say the bow's acceleration and force must match: a slow
    acceleration needs a light force. That is the physics of a gentle attack. Look for
    Guettler / Askenfelt's measured attacks (bow acceleration and force over the first
    50-200 ms), and CNSM's motion capture (`real instrument samples/violin-zenodo/`, bow speed
    at note starts in "Long_note", "Scale", "Mozart").
- **Also brightening it:**
  - the rosin's hiss (`player.ROSIN_NOISE` 0.1, constant in level relative to the force);
  - the climax's multiple slipping (bars 13-15);
  - the dry, anechoic pickup 1 m away (`body.direct_state_space`: omnidirectional, no
    room). A listener at a distance in a room hears the top octave weaker.

## The work

1. **Absolute level.**
   - The model's output is pascals at 1 m. Render repertoire and listening takes with one
     fixed gain for every take (a stated playback level, e.g. a calibration that maps a
     reference SPL to a dBFS), never per-take normalization.
   - Play the Iowa references at a matching level, if their calibration allows; if not, say
     so.
   - Keep the plate send fixed too.
   - Tell the user the SPLs the excerpt reaches at 1 m (Iowa's notes and published violin SPLs
     at pp / ff, ~60-90 dB at 1 m, are the sanity check).
2. **Timbre against dynamics.**
   - On the full bow, measure the bridge force's harmonics re 1 / n and the radiated third
     octaves over a grid of force x speed x beta (S08's protocol for established Helmholtz
     motion, `violin_schelleng.py`'s `_play`).
   - Compare the brightness change from soft to loud with Iowa's pp / mf / ff (per string, the
     same notes).
   - If the physics does change brightness with force, fix the player's dynamics map so p and
     pp land there (lighter, slower, further from the bridge), checked against real players'
     bowing:
     - Schoonderwaldt's measured bow force / speed / beta per dynamic, if found;
     - CNSM's motion capture for speed and beta.
   - If the physics doesn't, find which part should (the corner's rounding with force: the
     thermal contact, the hair's compliance, the string's losses) and test the candidate
     against a real reference before adopting it.
3. **Gentle attacks.**
   - Measure real pp attacks first: Iowa pp notes' onset envelopes (rise time to -3 dB of the
     note's level, the onset's spectral centroid), and the literature (Guettler).
   - Then give the player a dynamic-dependent attack (a soft note: a slower ramp, a light
     force, no bite) only as far as Helmholtz motion still establishes. Report the share of pp
     attacks that speak (a `violin_attacks.py`-style grid at pp forces and slow ramps).
   - Do the same for legato bow changes (`LEGATO_BITE`) and the slurs' bow speed.
4. **Everything else that softens, physically:** the rosin hiss's level at soft dynamics (does
   a lighter bow hiss less?), the vibrato's depth at p, and a distant listener in a room
   (propose; the repo's Room view / virtual head can place a violin).
5. **Listen:**
   - Re-render `scripts/violin_meditation.py` (two seeds) and the listening set at absolute
     level.
   - Keep the previous takes in a subfolder for A / B.
   - Tell the user what to listen for: the p opening's softness, the attacks, the pp
     restatement at bar 11, the climax.

**Done when:**
- the Méditation's p / pp sections sit near Iowa's pp / mf spectra at the top (within ~4 dB at
  5-10 kHz);
- the take plays at a level that is quiet where marked quiet;
- the attacks at pp ease in the way the measured references do, with Helmholtz motion still
  established;
- the user hears it as played gently.

## Rules

- Measure, then build, then check against a real reference.
- Every value is sourced or `provisional: ...`.
- Targeted tests per feature (`tests/test_violin_*.py`, 42 pass now); add tests for the new
  mapping and attacks.
- Run with `OPENBLAS_NUM_THREADS=1`. A 57 s Méditation take takes ~5 min, and two seeds run in
  parallel.
- Write files as UTF-8 bytes.
- Ask the user before committing. Never commit the ~796 files that differ only by line
  endings.
- At the end: update `docs/VIOLIN_PLAN.md` (a "Soft playing" section), the `violin-build`
  memory and this file. Then give the user a paste-ready prompt for the next session (this
  work, if unfinished, or `docs/VIOLIN_HANDOFF.md`'s list).

## Status after the sixth session (2026-11-30)

Done (docs/VIOLIN_PLAN.md "Soft playing" has every number; `scripts/violin_soft.py`,
`tests/test_violin_soft.py`):
- **Absolute level:** `varimu/violin/playback.py` (0 dBFS = 2 Pa at 1 m, the plate's send fixed);
  the Méditation and `violin_listen.py` use it; Iowa anchored by one constant at mf.
- **Timbre against dynamics:** the model's corner follows force as Schoonderwaldt's bowing machine
  (his KTH thesis 2009, Figs. 2.4-2.5): the cause was the player's map. The map is now his players'
  (Fig. 2.14), slow strokes keep their force and move toward the bridge.
- **Gentle attacks:** Guettler's attack (force set, the bow accelerating at 0.5 / 1.5 / 4 m/s^2 for
  pp / mf / f, Fig. 4.1's soft / neutral / strong), no bite; soft attacks speak in 23-36 ms on a
  stopped G4 at pp's force (Guettler & Askenfelt's limit 50 ms). Iowa's pp onsets rise over
  0.8-1.4 s; the model's soft notes reach speed in ~0.3-0.4 s.
- **Found on the way:** the thermal kernel's bow side stood still; it moves now (Jaeger's moving
  heat source). The contact runs 21-24 K (it crept to 40-50 K), Helmholtz motion holds at mf and at
  soft forces, the Méditation is 93-96 % Helmholtz with its climax speaking. The radiation was
  refitted through the cooler (sharper) corner.

Not done (the next session's work, in order):
1. **pp is still 4-9 dB brighter than Iowa's pp at 5-10 kHz** (p within 0-4 dB of Iowa's mf). The
   radiation is anchored so the model's mf bridge force reproduces the CNSM scales, whose dynamic
   isn't stated. Measure the CNSM scales' level against Iowa's pp / mf / ff (and the model's) to
   estimate their dynamic; refit the law with the bridge rounding at that dynamic; check pp against
   Iowa pp per string.
2. **The dynamic range at 1 m:** pp -> f ~8 dB in the Méditation (Iowa pp -> ff 17-23 dB on the
   same notes). Check the map's v / beta (amplitude ~ v / beta), BOW_PLAN's cuts, and Fig. 2.16
   (sound level against v / beta, 20 dB per decade).
3. **The listener:** a distance in a room (the Room view / the virtual head), proposed, not built.
4. The kernel's single speed per run (bow changes); the upper limit at 10 cm/s 20-45 % under S08's;
   the hiss at pp (the recordings can't separate it from their floor).

## Status after the seventh session (2026-11-30)

The user, on the sixth session's takes: take 2 (seed 2) was preferable and sounded "sweeter" (it
had the fewer multiple-slipping notes). Done (docs/VIOLIN_PLAN.md "Soft playing": "The anchor",
"The dynamic range", "The listener"; `scripts/violin_anchor.py`, `tests/test_violin_anchor.py`, 54
violin tests pass):
1. **The anchor.** The CNSM motion capture puts the scales the radiation is fitted to at f (v /
   beta median 3.8 m/s, Schoonderwaldt's f 4.0; the spectral route can't place it: the CNSM
   recordings differ from Iowa's by more than Iowa's whole dynamic range). On the way: the fit used
   one corner rounding for every note, too dark for the E string's notes, which put their
   brightness into the radiation. Now it fits through each note's own bridge force at f: the
   statistical areas x 6.66 (300 / f)^0.74 (was x 2.87, flat), 3.40 dB rms vs CNSM (was 4.74). Held
   notes vs Iowa at 5-10 kHz: pp +6 / -1 / +1 / +1 dB (was +8-9), mf within 4, ff within 6; levels
   within 1.2 dB at pp / mf / ff. The Méditation's p and pp within ~3 dB of Iowa's pp at 6.3-10
   kHz, the 5 kHz band +4-6. Iowa's constant 2.01 -> 1.51 (the model plays ~2.5 dB quieter).
2. **The dynamic range.** The map is right (held notes pp -> ff 15.9 dB, Iowa 16.6; levels follow
   20 log v / beta). The Méditation's pp -> climax 9.5 dB is the score's: its loudest is f, no
   ff; the bow plan costs 1.2-1.6 dB. Nothing changed.
3. **The listener:** proposed (L1 the take in a Room-view room heard by the virtual head; L2 a
   measured directivity; L3 Weinreich's per-mode directivity), not built.

Done-when: the p / pp within ~4 dB of Iowa's pp at 5-10 kHz is met but at 5 kHz (+4-6); the take is
quiet where marked quiet (pp 54.5 dB SPL at 1 m, the climax 64); the attacks were done in the sixth
session; whether it's heard as played gently is the user's.

Not done (left open, none blocking): the 5 kHz band at pp; the model's string-to-string brightness
contrast smaller than Iowa's (E darker, A / D brighter); the absolute level (no calibrated
reference); A4 / B4 on the D string multiple-slipping at p; the four items of the sixth session's
list 4. Soft playing is otherwise finished: the next work is `docs/VIOLIN_HANDOFF.md`'s list.
