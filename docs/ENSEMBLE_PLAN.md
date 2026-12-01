# A section of players: 8 or 16 violins on one part

Drafted 2026-12-01 at the user's request, after a brainstorm: several modelled instruments playing
the same part (8 or 16 violins first), each a different instrument played by a different person,
with the slight timing drift of a real section. The brainstorm's rule: a section is **not** one
violin copied, detuned and delayed (the sample library's chorus trick). It is N instruments drawn
from a luthier's spread, N players drawn from a population of styles, coupled to each other by
what they hear and see, and placed in a room. The detuning, the smearing and the width come out of
that. Work the milestones in order, each ending with its "done when" met and covered by tests.

**Status (2026-12-01): drafted, nothing built.** The decisions below marked "proposed" are the
user's to confirm.

## The idea in one picture

```
score (one part, the section's bowings)
  -> seating: N seats, two per desk, positions on a stage
  -> per seat: an instrument drawn (body, strings, bow, rosin)   [seeded by (seed, seat)]
  -> per seat: a player drawn (vibrato, intonation, bowing, timing habits)
  -> control plane (cheap, solved jointly, no audio):
       coupled clocks: each player's beat, corrected toward the conductor,
       the leader (seen) and the neighbours (heard, a distance late)
       -> each player's own plan: onsets, pitch targets, bow strokes, dynamics
  -> audio (independent per player, in parallel): each violin rendered from its plan
  -> the room: each violin a directional source at its seat, heard by a head or mics
```

Two halves: **the control plane** (who plays what, when, how) is solved for the whole section at
once and is cheap; **the audio** is one independent physics render per player, so it parallelizes
over cores with nothing shared until the room.

## What exists (2026-12-01)

- **The violin** lives in its worktree `../VST-Experiments-violin` (one commit, `cd1b1cb`, then
  nine sessions uncommitted; [VIOLIN_PLAN.md](../../VST-Experiments-violin/docs/VIOLIN_PLAN.md)
  there). ~5x slower than real time per note in Python.
- **One violin per seed already:** `varimu/violin/body.py` draws the high (statistical) modes and
  their radiating areas per instrument, `default_rng([unit, crc32(b"violin body")])`; the
  signature modes are the measured violin's, fixed.
- **One player's variation already** (VN3, `player.perform(natural=True, vibrato=True)`): the
  bow's wander (`WANDER_*`, speed sd 8.6 % at ~1.4 Hz, bridge distance sd 1.7 mm, from the CNSM
  motion capture), vibrato (`VIBRATO_*`, 6.05 Hz, 15.7 c half-swing, growing over 0.3 s, from
  four CNSM players), intonation (`INTONATION_CENTS` 10.6, one player's repeats), the attack's
  bite. These are **module constants**: one person. A section needs them per player.
- **The chaotic attack:** the time a note takes to reach Helmholtz motion swings between seeds
  (VIOLIN_PLAN.md's multiple-slipping studies). In a section that is a physical onset spread on
  top of the played one, for free.
- **Scores:** the Mozart scripts' per-bar tempo dicts; [SCORES_PLAN.md](SCORES_PLAN.md)'s SC0
  (Beethoven 6, 7, 9 and Tchaikovsky 6 as MusicXML), SC1 (an importer) not built.
- **Coupled clocks proposed:** [CONDUCTING_PLAN.md](CONDUCTING_PLAN.md)'s CN0 (a shared tempo
  map) and CN7 (players on one conductor with their own lag and coupling, "coupled players rather
  than one global clock"). This plan's control plane is CN7 for a section, and should be the same
  code.
- **The room:** the Room view's engine (`varimu/rooms/`: image sources, rays, the wave solver,
  directional sources, presets incl. halls and chapels, the virtual head `pp4-pinna130`);
  responses cached by geometry, so 16 sources cost 16 responses once. VIOLIN_PLAN.md's "The
  listener" L1-L3 (the take in a room; a measured violin directivity; Weinreich's directional
  tone colour) are the single violin's version of this plan's EN5.
- **Philharmonia samples** are read by `varimu/violin/philharmonia.py` (solo notes; whether the
  set has section samples is unchecked).

## Prior art and sources (provisional: model knowledge, to verify before citing)

Fetch and verify in EN0; until then no number below is used as a default.

- **Violin populations:** George Bissinger's measurements of 17 violins (JASA 2008, "Structural
  acoustics of good and bad violins" and companions): signature mode frequencies, dampings and
  radiation across good and bad instruments. From memory B1 modes spread ~ +-5-8 %, A0 ~ 260-290
  Hz. Also Curtin & Rossing; Alonso Moral & Jansson (bridge hill); Woodhouse (the bridge hill's
  dependence on the bridge and the body). The source for EN2's distributions.
- **Ensemble timing:** Rudolf Rasch, "Synchronization in performed ensemble music" (Acustica
  1979) and later chapters: rms asynchrony of tens of ms in small ensembles, the melody leading.
  Wing, Endo, Bradbury & Vorberg 2014, "Optimal feedback correction in string quartet
  synchronization" (J. R. Soc. Interface): each player's phase-correction gains measured in two
  quartets. Vorberg & Wing's linear phase correction (the model); Repp's tapping reviews. Keller
  on ensemble anticipation and adaptation. EN3's targets.
- **Unison pitch spread:** Ternström's choir studies ("degree of unison", pitch scatter of a
  choir section in cents); a string-section equivalent to search for. EN4's targets.
- **The chorus effect of real sections:** Jürgen Meyer, *Acoustics and the Performance of Music*
  (sections' spectra, directivity, seating); Ternström on choir sound vs a soloist.
- **Directivity:** TU Berlin's 41-instrument database (Shabtai, Pollow, Weinzierl et al., JASA
  141 (2017) 1246); Pätynen & Lokki (Acta Acustica 96 (2010)), who also recorded orchestral
  instruments anechoically. EN5 (shared with the violin's L2).
- **Seating:** standard orchestral layouts (first violins two per desk, ~1 m apart, inside player
  turns pages): to be sourced to a stage plan with dimensions.

## Decisions

1. **One violin model, many draws** (proposed): no second, cheaper violin. Each seat runs the
   full physics. A cheaper tier only if EN4's cost forbids the experiment (it shouldn't, offline).
2. **The control plane first, without audio** (proposed): timing and intonation are measured as
   plans before anything is rendered. It is cheap and the literature's numbers are about plans
   (onsets, pitches), not audio.
3. **Coupled clocks, not iid jitter** (proposed; "most organic first"): asynchrony emerges from
   each player's tempo noise and correction gains, so desk partners stay together and the back
   trails the front, as in real sections.
4. **Seeds per seat** (Hard rules): every draw keyed by `default_rng([seed, crc32(seat), crc32(what)])`
   so adding the ninth player doesn't perturb the other eight, and changing one layer's draw
   doesn't perturb the others'.
5. **Every distribution sourced:** a spread's parameters carry a `source` like any value
   (`provisional: model knowledge (...)` until EN0 replaces it).
6. **The section's knobs are physical or human**, never a "chorus depth": SIZE (seats), BLEND
   (how alike the players' styles are: one school vs strangers), TIGHTNESS (the correction gains),
   the seating plan, the quality spread by desk. Bends (amateur orchestra, all old strings) come
   after the realistic section ("realistic first, then bend").

## The layers

### The instruments (EN2)

Drawn per seat from a luthier's spread:
- **Body:** the signature modes (A0, CBR, B1-, B1+): frequency, damping, effective mass and area,
  from Bissinger's population; the soundpost's position (it moves the B1 pair); the bridge hill's
  frequency and height (the bridge's mass and cut). The statistical modes keep `body.py`'s per-unit
  draw.
- **Strings:** a set per instrument (gut / synthetic cores, steel or gut E): tension, linear
  density, inharmonicity, losses; age (worn strings lose their top: the losses' high-frequency
  terms); an occasional false string (a slight non-uniformity: split partials that beat).
- **Bow:** hair tension, stick stiffness, balance (where along the bow the force sits), torsional
  Q; **rosin** as the friction law and the thermal model's parameters (`thermal.py`).
- **Wolf:** its strength follows from the body draw; check it lands where real wolves do.
- **Quality by desk** (optional): front desks drawn from the "good" half of the population.

### The players (EN1)

The violin's module constants that a person varies become a `Style` (one per player, defaults bit
for bit today's player), drawn from a population, with the existing per-take noise on top:
- **Vibrato:** rate, depth, onset delay and growth (the four CNSM players give between-player
  spread beside within-player).
- **Intonation:** a fixed bias per player (sharp / flat), the per-note spread (10.6 c), expressive
  tendencies (high leading tones); **tuning**: the A to the oboe within a few cents, the other
  strings by pure fifths with each player's own error, so open strings already disagree.
- **Bowing:** preferred speed, force and contact point (beta), the bite, the bow distribution
  (where in the bow a stroke sits, so bow changes land at slightly different moments), the
  change's shape.
- **Left hand:** shift timing and audible slide (`SHIFT_S`, `SHIFT_PRESS`), finger timing
  (`FINGER_BIAS_S`, `FINGER_JITTER_S`), occasionally a different string for a passage (back desks).
- **Dynamics:** a loudness bias, how a hairpin is shaped.
- **Timing habits** (used by the control plane): mean lag or anticipation, tempo noise, correction
  gains.
- **Skill by desk** (optional): wider spreads and slower corrections toward the back.

BLEND scales the spread of the style draws around a section mean (0 = clones of one player,
1 = strangers from the population).

### Timing: the control plane (EN3)

- **Each player is a clock:** a period with slow noise (a random walk or 1/f drift) plus motor
  noise per onset (the two-level timing model of Wing & Kristofferson).
- **Linear phase correction** each beat toward a weighted mix of: the conductor's beat (CN7's
  tempo map), the leader's bow (seen: no acoustic delay, with anticipation), the neighbours'
  onsets (heard: delayed by distance / 343 m/s, from the seating plan). Gains per player from
  Wing et al. 2014's ranges.
- **Output:** per player a tempo map (score beats -> seconds) and the onsets of their notes; the
  player then schedules attacks early by its own anticipation, as the woodwinds already do.
- **Pitch adaptation** (EN6, optional): a slow loop pulling each player's pitch target toward the
  section's (heard) pitch within a note's first 100-200 ms, run on the planned pitches, so the
  audio stays independent per player.
- **Measures:** onset spread per note (ms rms, and its structure: desk partners vs across the
  section), the spread's recovery after a tempo change, drift over a passage.

### The audio (EN4)

- Each seat rendered from its plan with its instrument, one process per player, cores in parallel;
  outputs dry per seat (the pressure 1 m from the body, as today).
- **Cost** (from the violin's ~5x real time per note): 16 players ~80x real time on one core, so a
  1-minute passage ~10-15 min on the 8-core desktop. Measure in EN4 before promising more.

### The room (EN5)

- A seating plan as a Room-view scene: each seat a directional source (the measured violin
  directivity, VIOLIN_PLAN.md's L2), aimed as a violin is held; the conductor's position, a head
  (`pp4-pinna130`) in the hall, or a Decca tree / spot mics.
- The same seating feeds the control plane's acoustic delays: one geometry for both.
- Arrival-time spread to the listener comes from the geometry (16 seats over ~6 m: up to ~15 ms,
  different per listener seat).

## Milestones

### EN0: sources, a reference, a passage

- Fetch and read the sources above (Bissinger, Rasch, Wing et al. 2014, Ternström, the TU Berlin
  directivity, a stage plan); record each in `data/ensemble/README.md` with URLs.
- **A reference recording of a real violin section** in unison (the Philharmonia set if it has
  section samples; else one the user owns or picks). Without it the section's sound is judged by
  self-agreement only ("check against reality before live").
- **A passage:** a unison first-violin passage from SC0's scores (needs SCORES_PLAN.md SC1), or as
  a first trial the Méditation's bars played by N players in unison.
- The violin merged to main, or this plan built in its worktree (decision 1 below).
- **Done when:** the sources' numbers are in the README with page references, and the reference
  and passage are chosen.

### EN1: the player's style as data

- A `Style` dataclass holding the person-dependent constants of `varimu/violin/player.py`;
  `perform(..., style=)` uses it, the default `Style()` reproducing today's takes bit for bit.
- `draw_style(population, seed, seat, blend)`: a population's means and spreads (sourced or
  provisional), BLEND scaling the spread.
- **Done when:** the default style's takes are bit for bit unchanged (test), and N drawn styles
  differ as their spreads say (test on the drawn values).

### EN2: the instrument population

- `draw_instrument(population, seed, seat)`: body signature modes, bridge hill, strings, bow,
  rosin; the default instrument today's violin bit for bit.
- Measure each drawn instrument's admittance at the bridge and its open strings' spectra.
- **Done when:** the default is unchanged (test), drawn instruments' signature modes and bridge
  hills fall in Bissinger's (or the sourced) ranges, and every draw plays held notes in Helmholtz
  motion as reliably as the default (the same listening-set criteria).

### EN3: the control plane

- Coupled clocks (`varimu/ensemble/clocks.py`) on CN0's tempo map, the seating plan's delays,
  per-player gains and noise; out: per player a tempo map and onsets.
- **Done when:** with all noise off every player's plan equals the score's; with the sourced noise
  and gains the onset spread and its structure land in Rasch's / Wing et al.'s measured ranges
  (tests); a tempo change's recovery is measured and reported. No audio.

### EN4: the section, dry

- `scripts/ensemble_render.py`: N seats rendered in parallel, summed mono (each seat's level by
  its distance in EN5; equal here), per seat and sum WAVs.
- **Measures:** pitch spread per note over time, onset spread heard (the attacks' physics
  included), beating / roughness, the spectrum's smoothing; 1 vs 2 vs 4 vs 8 vs 16 players.
- **Ablations:** instruments only / players only / timing only / all, to find which layer makes
  it sound like a section. Stop where variants are too close to call ("subtle differences count
  as verified").
- **Done when:** 16 players render a passage, the measures are reported against EN0's reference
  and literature, and the ablations' renders are written with a listening guide.

### EN5: the section in the room

- The seating as a scene (`config/scenes/`), each seat a directional source (the violin's L2
  directivity: a prerequisite shared with VIOLIN_PLAN.md), rendered through `room_print.py` to
  the head and to a Decca tree.
- **Done when:** the section renders in at least two rooms; the head's interaural coherence and
  the arrival spread are measured; the user listens.

### EN6: listening to each other (optional)

- Pitch adaptation toward the section; possibly dynamics adaptation (players balance to what they
  hear).
- **Done when:** the pitch spread's evolution over a note is measured against EN0's reference with
  and without adaptation; adopted only if it moves toward the reference.

### EN7: other sections

- The framework generic over instruments: violas, cellos, basses
  ([BOWED_STRINGS_PLAN.md](BOWED_STRINGS_PLAN.md)), winds a2 (the oboe and clarinet with drawn
  reeds and players); several sections on one conductor (CN7).
- **Done when:** a second section type plays a passage through the same code.

### Later (unordered, nothing promised)

- **Bends:** an amateur orchestra (wide spreads, low BLEND, loose gains), a section of Strads, all
  worn strings, a sloppy back desk, first rehearsal vs concert night.
- **Page turns:** the inside player drops out for a bar.
- **Divisi:** the section split by desk.
- **Weinreich's directional tone colour** per seat (VIOLIN_PLAN.md L3): each violin's vibrato
  becomes a different amplitude modulation in each direction.
- **A Rust port** of the violin if sections become a daily tool.

## Open decisions (the user's)

1. Build in the violin's worktree now, or merge the violin to main first?
2. The first passage: a unison passage from SC0's scores (after SC1's importer) or the Méditation
   in unison as a trial?
3. The reference recording of a real section (EN0): which one?
4. Generic from the start (EN7's other sections in mind), or violins only until EN5?
5. Quality and skill by desk: on by default, or a uniform section?
