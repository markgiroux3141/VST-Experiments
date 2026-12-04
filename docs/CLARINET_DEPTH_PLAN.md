# The clarinet, taken apart and put back together (2026-12-03, a plan; D0-D3 built the same day)

The user's idea, after the oboe's low notes broke and its sweeps sounded synthetic: go deeper into
the simulation by **separating the parts, testing each in isolation, and bringing them back
together**. The clarinet first (more published data on single reeds; mature theory for a reed on a
cylinder), the oboe after with the method proven. The aim is emergence: if each part's physics is
right, the instrument's behaviour (and its sound) should come out of their coupling without being
tuned in. Where data is missing (the lips, the airway, a particular reed) we use physics and
intuition, marked provisional, and ask the question isolation can always answer: **does the whole
care about this detail?**

## Why

The coupled instrument is hard to debug: when a note breaks, or a sweep sounds like a ring
modulator, we can't tell which part did it. What the oboe work found (docs/LISTENING_PLAYER_HANDOFF.md
finding 5, docs/WOODWIND_PLAN.md "Listening tools"): where a regime gives way the model goes
quasi-periodic and mathematically clean (A#3 at high lip pressure: a comb of partials a few Hz apart,
4-12 Hz pulsing), which sounds synthetic. Candidates in the model, all simplifications of a part:
- no turbulence at the reed's slit (only 0.3 % breath noise at the mouth);
- a one-mode reed with constant stiffness and damping (real cane's damping rises with amplitude;
  it closes along its length on a curved lay);
- the mouth an ideal pressure source (the clarinet has an opt-in airway, `tract.py`);
- the lips a pair of numbers (damping, and on the oboe the opening);
- the mouthpiece not a geometry but a length of bore taken off the top (`clarinet.Geometry.mp_short_m`);
- the player's controls smooth ramps along one axis at a time, without the fluctuation and
  coordination of a real player's.

The user has a real clarinet: measurements of its reed, mouthpiece, the user's airway and breath, and
recordings to compare each rung with, are planned in
[CLARINET_MEASUREMENTS_PLAN.md](CLARINET_MEASUREMENTS_PLAN.md) (CM0-CM17; its "What feeds what" maps
them onto D0-D8).

## The parts and their references

| Part | The model today | Alone, measure | Reality to check against |
|---|---|---|---|
| bore (tube, holes, bell) | `air.py`'s 1D scheme, wall and hole losses | input impedance | UNSW's measured clarinet (`scripts/clarinet_impedance_check.py`: matched on the Y250) |
| reed, quasi-static | Bernoulli through a slit closing linearly with pressure, `REED_CLOSING_PA` 4 kPa, `REED_OPENING_M` 0.4 mm, a stiff lay contact | steady flow vs mouth pressure, no bore | Dalmont, Gilbert & Ollivier 2003 (measured nonlinear characteristic; to fetch: REEDS_FINDINGS.md's list); Dalmont & Frappé 2007's p_M / H0 (p_M 6.0-6.7 kPa at 0.41-0.68 mm: ours is 1.5x low) |
| reed, dynamic | one mass-spring mode, 1600 Hz, 9550 1/s (q_r 0.95) since 2026-12-03 | its response to a driving pressure: resonance, damping, amplitude dependence | Gazengel et al. (via Karkar et al. 2012: q_r 0.05 bare to 1.5 lipped); Chatziioannou & van Walstijn 2012 (inverse modelling; to fetch); Muñoz Arancón 2016 (a saxophone reed in playing) |
| mouthpiece + reed (+ barrel) | not a geometry | blow it: the pitch and sound of a mouthpiece alone and with the barrel | clarinet teachers' embouchure check: the mouthpiece alone sounds about concert C6, with the barrel about F#5 (model knowledge: verify against a source) |
| reed on a plain cylinder | the engine on any `Bore` | onset / offset thresholds against the blowing pressure, direct or inverse onset, hysteresis, which regime, the amplitude curve | analytic: Kergomard / Dalmont (threshold gamma 1/3 lossless, its loss correction; the direct / inverse bifurcation, Taillard, Kergomard & Laloe, web: https://arxiv.org/abs/1307.6325); numerics: Silva et al. 2008 (web: https://arxiv.org/abs/0810.2870), Karkar et al. 2012 |
| noise at the slit | none | the noise spectrum of a blown reed, the floor between harmonics | the Iowa clarinet's noise floor between harmonics (`varimu/woodwind/reference.py`); the flute's precedent (`jet.JET_NOISE`, fitted to its reference's floor: it had been 6-22 dB too clean) |
| airway | `tract.py` (Story 2018 area functions, after Fritz & Wolfe 2005), off by default | its input impedance seen by the reed | Fritz & Wolfe 2005 (clarinettists' measured airway impedance); Chen, Smith & Wolfe 2009 (|Z_mouth| ~9 MPa s/m^3 in normal playing) |
| lips | the reed's damping (and its resonance) as numbers | the reed with lips modelled several ways (damping only; added mass; a stiffness and working length that change with lip force) | thin; Gazengel; the sensitivity question above |
| the player's controls | rules and ramps (`air.perform`, `clarinet.perform`, `dynamics.py`) | the control signals alone | **measured**: Pamies-Vila, Hofmann & Chatziioannou 2018 (Frontiers in Psychology 9:617) and their ISMA 2019 paper (clarinettists' mouth pressure, lip force, tongue in real playing: to fetch); Li, Almeida, Smith & Wolfe 2016 (attacks on a playing machine) |

## Milestones (each ends with measures, listening files and the user's ear)

- **D0, the measures.** One set, used at every rung: thresholds (onset and offset against the
  breath, by a slow ramp up and down: `scripts/woodwind_loudness_study.py ramp --inst clarinet` already
  draws this), the onset's kind (direct or inverse) and the hysteresis, the regime that wins and where
  (the whole-note audit: breaks, wobble, level-gated; `LISTENING_PLAYER_HANDOFF.md`), periodicity and the
  noise floor between harmonics, the attack (`scripts/clarinet_reed_attack_tune.py`'s t10), and the
  tone (`scripts/clarinet_tone.py` against Iowa). The linear stability analysis
  (`varimu/woodwind/fable/reeds.py`: `modes`, `SingleReedPoint`, `tube_impedance`) says what starts first;
  a nonlinear map (harmonic balance or continuation on those modes, Fable's F1, never built) would say
  what a note settles on and is worth building here if the time-domain maps are too slow or too noisy.
- **D1, the reed alone, quasi-static**: the model's steady flow-pressure curve against the measured
  one and the theory, with and without the lay's contact; what the measured p_M / H0 would change.
- **D2, the reed alone, dynamic**: the reed driven by a pressure (no bore): resonance, damping, and
  whether the response stays linear with amplitude (it does in the model: a real reed's doesn't).
  Candidates to try there, each a part in isolation: amplitude-dependent damping; a second reed mode;
  the reed curling onto a curved lay (`air.CURL_START` exists: it was worse for the tone, revisit
  alone).
- **D3, the reed on a plain cylinder**: the bifurcation diagram against the analytic thresholds and
  onset type, the regimes against Silva / Karkar. The key experiment: is the model's onset and
  hysteresis right on a tube whose answer is known? If not, the reed is wrong; if so, the trouble is
  the instrument's tube or the coupling to it.
- **D4, a mouthpiece**: the mouthpiece as a geometry (chamber, baffle, tip rail, the reed's window)
  instead of `mp_short_m`, checked alone (its pitch with the reed, blown: the teacher's C6 check) and
  with the barrel (F#5), then on the clarinet (tuning must still come out: the mouthpiece was the one
  tuned value).
- **D5, the slit's turbulence**: a physical noise source at the reed's jet (scaled by its flow and
  Reynolds number), checked on the reed alone (its spectrum), then on the cylinder (does it blur the
  quasi-periodic regimes the way a real reed's are blurred?), then the noise floor against Iowa.
- **D6, the airway and the lips**: `tract.py` on, and the lip variants, each first on the reed alone
  and the cylinder (what changes in thresholds and regimes), then on the clarinet.
- **D7, the player's gestures**: drive the model with measured control shapes (Pamies-Vila's traces)
  and natural fluctuation, instead of smooth ramps; does a sweep still sound synthetic?
- **D8, assembled**: the main clarinet with what survived, against today's on all of D0's measures
  and by ear (`reports/woodwind/phrases/clarinet/`, the sweeps, the workbench once it plays the
  clarinet).
- Then the oboe, by the same ladder (its references: Almeida et al. 2007's measured double reed,
  Plitnik & Strong's Strasser impedance, the Iowa and URMP oboes).

A part is kept only if it moves a measure toward reality or the user's ear prefers it; a part that
changes nothing measurable isn't worth its cost and is dropped (with the finding written down).

## Status (2026-12-03): D0-D3 built, before the user's ear

Code `varimu/woodwind/depth/` (`theory`: the dimensionless model, the iterated map, the published
thresholds; `reed`: the reed alone, its steady flow and the engine's own reed lines driven by prescribed
pressures; `measures`: D0), `scripts/clarinet_depth.py d0|d1|d2|d3` -> `reports/woodwind/depth/`
(**README.md there: the numbers and the listening guide**), `tests/test_clarinet_depth.py` (10 pass).
Nothing in `air.py`, `clarinet.py` or `woodwind.rs` changed: experiments set `air`'s constants inside
context managers (`reed.engine_reed`, `measures.raman_walls`), so no new physics needed a switch yet and
no cached tuning moved. Checked: the reed cut out of a coupled run (driven by the engine's own
pressures) is the engine's reed to the bit; the Rust loop equals the reference on the cylinder with any
reed and idealized walls; the map equals Taillard & Kergomard's closed forms.

- **D0's measures**: the linear threshold from the growth rate at held pressures (kicked; a ramp alone
  starts late, the dynamic delay), the static bifurcation diagram by a staircase up and down (each step
  settled and read: amplitude, regime, beating, the noise between harmonics), the onset's kind judged
  against the linear threshold (a fold holds a settled oscillation below it). The attack (t10) and the
  tone against Iowa are the existing scripts' (`clarinet_reed_attack_tune.py`, `clarinet_tone.py`), not
  rerun: they move only when a part does.
- **D1**: the model's flow curve is the elementary one to 1e-4 (maximum at p_M / 3, shut at p_M; the
  lay's contact changes nothing statically; the channel's friction and the curl are the variants that
  would). Unchecked against measurement: Dalmont et al. 2003 is behind HAL's bot block. The one measured
  number in hand says p_M is 1.5 x low.
- **D2**: the reed is its 2nd-order oscillator within 0.2 dB and linear to the lay; the main reed hardly
  resonates (1.19 x). Real cane's amplitude-dependent damping is absent by construction: a D2 candidate,
  untried.
- **D3, the key experiment: the reed is right on a tube whose answer is known.** Threshold within
  0.001 of gamma of the theory (0.3832 vs 0.3829), onset direct as the theory predicts for zeta 0.24 and
  these losses, first register for damped reeds and the reed regime for a bare one (Silva et al.), the
  amplitude on the exact map within 1 % once the walls are idealized. **So the trouble is not the reed's
  coupling or the numerics**; what's left for the reed is whether its *parameters and law* are real's
  (D1's measured curve, p_M) and the parts the elementary model lacks (D2, D4-D6).
- Found on the way: the breath in pascals. The cylinder starts at 1.53 kPa with the model's p_M against
  real players' softest ~2.1-2.9 kPa (Li et al. 2016; Fuks & Sundberg 1996); a measured reed's p_M
  (6.03 kPa) puts it at 2.37. And the old reed (q_r 0.38) squeaks on the cylinder once the harmonics'
  resonances are sharper (Raman walls): the break's squeak isolated without holes, keys or a player.
- D0 on the clarinet: E3 / G3 start at gamma 0.384-0.385 (the cylinder's), C5 / G5 at 0.43-0.44 (the
  vented resonance's weaker peak), all direct.

**The user's ear (2026-12-03):** the samples sound good; `cylinder_swell_main_viscothermal` "very
natural"; the massless reed the worst, the most synthetic; even the squeaking and breaking takes sound
real ("a good sign"). Read: the reed's dynamics (the 1.6 kHz damped mode, absent from the quasi-static
reed) and the walls' frequency-dependent loss are heard; the cylinder alone, with no holes, mouthpiece
or player, is already natural, so the synthetic sound of the instrument's sweeps comes from what is
added on top (the controls, the tube's holes and bell, the missing noise), not from the reed on a tube.
Sources go in `cache/woodwind/sources/clarinet/` (git-ignored, the flute's precedent).

### The two sources fetched (2026-12-03), read

**Dalmont, Gilbert & Ollivier 2003** (JASA 114, 2253; `cache/woodwind/sources/clarinet/`): real reeds on
real mouthpieces (Selmer C80, Vandoren B40; Plasticover 3) in an artificial mouth with a lip, flow by a
diaphragm, the opening optically. Their conclusion (Sec. 5): the elementary model "is valid at least on
the major part of the characteristics"; the stiffness is constant per embouchure (Fig. 7b), the jet's
section proportional to the opening (Fig. 7c, vena contracta 0.85-1.30 with w the tip's 14 mm, Fig. 9:
0.95). So D1's law is confirmed. Where the model departs from their measurements:
- **The embouchure.** Table 1: H0 0.4-1.0 mm (0.4 "a rather tight embouchure"), p_M 40-100 mbar (~80
  loose, ~60 tight), k 80-130 mbar/mm, w 12-18 mm, U_max 200-600 cm^3/s. The model: k 100 mbar/mm (in
  range), but H0 0.4 mm and w 12 mm at the range's tightest / narrowest ends, so p_M 40 mbar at the
  bottom and U_max 151 cm^3/s **under** the measured range.
- **The closure.** "The closing is never total": past p_M a residual flow (Fig. 7a: ~15-20 % of the
  maximum, decaying over seconds; Fig. 8a: ~25-30 % at p_M), and for some embouchures the stiffness rises
  above ~40 mbar (only past p_M / 3, the threshold: Fig. 8b, the reed meeting the lay). The model shuts
  to zero at p_M with a constant stiffness.
- The viscoelastic hysteresis (rest opening 4 %, relaxation 8 s and 900 s) they call irrelevant to
  oscillation: not a candidate.

**Pàmies-Vilà, Hofmann & Chatziioannou 2018** (Front. Psychol. 9:617): eleven clarinettists, German Bb
clarinet, a soft synthetic reed, mouth and mouthpiece pressure and the reed's bending, a chalumeau melody
(Fig. 2) legato / portato / staccato at 60 / 120 bpm, p / f. Table 1: mean mouth pressure **2.7 kPa
piano, 3.8-4.2 forte** (constant through legato and portato phrases); the mouthpiece pressure's upper
envelope 1.7 kPa piano, 2.6 forte (Sec. 3.3: ~0.63-0.65 of the mouth pressure); portato tongue contact
37 (14) ms, invariant; attack 33-48 ms (portato, 5-95 % of the envelope), release 44 ms; staccato
release 82-152 ms, mouth-pressure dips 0.8-2.2 kPa between notes. **Against D0:** at those mouth pressures
the main clarinet (p_M 4 kPa: gamma 0.68 / 0.95) swings the mouthpiece by ~1.0 x the mouth pressure and
its reed is shut 42-49 % of each cycle (E3, G3): it beats hard where real players' mouthpiece swings
~0.65 x. With a measured p_M (6 kPa) the same pressures are gamma 0.45 / 0.65, Fable's "players' mf".

Next (the user's call after listening): D1's check against Dalmont 2003 once fetched, and the measured
p_M as an option (a model change: options with numbers first, it moves every note's breath); then D2's
amplitude-dependent damping and D4, the mouthpiece as a geometry.

### Next session's order (agreed with the user, 2026-12-03) and what the first session learned

1. **Measure only**: Pàmies-Vilà et al.'s melody (their Fig. 2: chalumeau, scales, thirds, repeats;
   legato / portato / staccato x 60 / 120 bpm x p / f) on the main clarinet, read with their definitions
   (mean mouth pressure, the mouthpiece's upper envelope over 2 T1 against the mouth pressure, attack /
   release 5-95 % of the envelope, staccato dips P_d), the breath set to their 2.7 / 3.8-4.2 kPa, and
   against our own dynamics law; a table model vs their Table 1. No model change.
2. **The embouchure as an option** (Dalmont 2003 Table 1's mid range: H0 0.6 mm, p_M ~6 kPa, k unchanged,
   w 13-14 mm): `depth.reed.ReedParams` on the cylinder first (D3's measures), then the clarinet against
   step 1; listening files; it moves every note's breath and tuning (`clarinet.tune` and the loudness
   table are per reed: see `clarinet.use_reed`, which today only carries f / g / attack): the user decides.
3. **The leak past closure** (Dalmont's residual 15-30 % of U_max at p_M, decaying; the stiffening past
   p_M / 3): new physics behind a constant defaulting to off in `air.py` *and* `woodwind.rs` (bit for bit
   off; `tests/test_reed_rust.py` extended), reed alone vs his Fig. 8, then cylinder, then tone vs Iowa.
   Caution: `air.py`'s bytes key the clarinet's and chalumeau's cached tunings (`clarinet.tune` keys on
   `source_key('air.py', 'clarinet.py')`): editing it re-tunes on next use.
4. **D7**: their gestures (portato tongue contact 37 ms, constant legato pressure, staccato dips) in place
   of the smooth ramps.

Learned (measurement pitfalls, already handled in `depth.measures`):
- A ramp alone starts late (growth from roundoff near a direct threshold: the dynamic delay), so the
  staircase's up branch reads a fake hysteresis; the onset kind is judged against the linear threshold
  from `growth` (held pressure + a deliberate 2 % / 2 ms kick after a gentle 150 ms ramp: a 20 ms ramp
  kicks to 2.5e-3 p_M, too big to fit growth; a gentle one alone kicks nothing).
- `sosfiltfilt`'s edge transient shows at -120 dB re p_M: fit envelopes clear of the last 0.12 s and
  30 dB over a decay's floor.
- On the clarion the tube's first peak is the vented resonance under the note: read growth and regimes
  against the peak nearest the note.
- `frequency_response` of a lightly damped reed must outlast its free ringing (time constant 2 / g).
- WAVs from tiny signals (flow derivatives) must be scaled before pyloudnorm, or its -70 LUFS gate
  returns -inf.
- The iterated map in pure Python is ~0.6 s per 3000 steps: cache it per (zeta, mu).
- Don't kill python.exe broadly (the user's processes): stop background tasks by id.

### Status (2026-12-03, second session): steps 1-2 done, waiting for the user's ear

Code `varimu/woodwind/depth/articulation.py` (step 1), `embouchure.py` (step 2), `scripts/clarinet_depth.py
pv [--reed dalmont_mid] | ab | tone`, `d3 --name`; tests in `tests/test_clarinet_depth.py` (13 pass). Nothing
in `air.py`, `clarinet.py` or `woodwind.rs` changed. **Numbers and the listening guide:
`reports/woodwind/depth/README.md`, "The order's steps 1-2".**

- **Step 1** (`pv/table.md`): Pàmies-Vilà's melody, 12 conditions x two breaths (ours; theirs in pascals),
  read with their definitions. At their fast forte (4.1-4.2 kPa, past our p_M) **the main clarinet doesn't
  sound**; our law blows 40-45 % under players; the mouthpiece swings 0.86-0.99 x the mouth pressure (their
  ~0.64), the reed shut 42-47 % of each cycle at their pressures; portato attacks 2-3 x too fast (14-18 ms vs
  33-48); after the tongue touches, the sound lasts 96-129 ms (their 53: our reed end is rigid, a tongue isn't);
  between notes our breath overshoots in portato and falls to zero in slow staccato. Releases and staccato
  attacks are in their range.
- **Step 2**, `DALMONT_MID` (H0 0.6 mm, p_M 6.0 kPa, w 13.3 mm; the reed's dynamics kept): on the cylinder the
  threshold is gamma 0.371 (theory 0.3708), 2.23 kPa, inside players' softest; on the clarinet every condition
  speaks at the players' pressures, 1 note of 336 faulted, the reed shut 11-25 % of each cycle at piano. The
  swing stays ~1 x: the elementary characteristic's (its square wave reaches the mouth pressure for gamma >=
  1/2 whatever p_M is), so the 0.64 needs step 3. Attacks unchanged. The mouthpiece's deficit retunes 23.84 ->
  26.76 mm; at the same velocity the tone is brighter (zeta 0.33 vs 0.24): 7.92 dB vs Iowa mf at vel 0.25
  (main 7.41), 6.39 vs ff.
- **The user's ear (2026-12-03):** the embouchure "not too much of a difference"; our breath against the
  players' measured pressures, as matched pairs (`reports/woodwind/depth/listen_breath/`: one phrase, one
  dynamic, one reed, only the breath differing), "barely a difference". (An earlier impression that the
  measured takes sounded better came from `listen_step2/`, whose files differed in dynamic too.) **The call:
  the easiest, the clarinet stays as it is** (the main reed, our breath law); `DALMONT_MID` stays an option in
  `depth/`. Then step 3.

### Status (2026-12-03, second session, later): step 3 built behind its switch, waiting for the user's ear

`air.REED_ROLL` (off by default; `ROLL_START` 0.415, `ROLL_GAIN` 3.52) in `air.py` and `woodwind.rs` (`SingleReed`'s
`h_roll` / `roll`, serde defaults 0), `depth.reed.ReedParams.roll`; off is HEAD's engine bit for bit (checked against
`git show HEAD:varimu/woodwind/air.py`), on Rust equals the reference within 1e-9 (`tests/test_reed_rust.py`, two new
cases); `tests/test_clarinet_depth.py` (14). The physics: below the opening h_c = 0.415 H0 the lay adds a pressure
p_M 3.52 ((h_c - h) / H0)^2 against closing, the reed rolling onto it (Dalmont et al. 2003, Sec. 4.3). Both numbers
fitted to their Fig. 8's opening (`scripts/digitize_dalmont_2003.py`: the PDF's vector paths ->
`data/datasheets/dalmont_2003_fig8.csv` + provenance; rms 0.9 mbar over 0-80 mbar); one embouchure measured, the
scaling with H0 and p_M an assumption. Numbers and listening: `reports/woodwind/depth/README.md`, "Step 3".
- **Reed alone vs Fig. 8** (`clarinet_depth.py r1`): the opening within 0.007 mm (off 0.050), 0.118 mm at p_M
  (measured 0.117); the flow through it, the independent check, 19 cm^3/s rms above 40 mbar (off 89), 48 % of its
  peak at p_M (measured 42 %; the earlier "~25 %" here was misread). Channel friction on top: no gain, left out.
- **Cylinder**: threshold unchanged (0.3832, 0.3711), direct; beating from gamma ~0.85 instead of 0.5-0.6.
- **Clarinet** (main reed): speaks at every players' pressure; portato attacks 24-25 ms at our law (players 33-48;
  off 14-18); swing 0.71-0.91 x the mouth pressure (off 0.86-0.99; players 0.64); tongue release unchanged.
- **Tone vs Iowa**: at the players' piano (2.8 kPa) 6.45 dB from Iowa mf (off 12.5), at their forte (4.0 kPa)
  4.28 from Iowa ff (off 8.9): their pressure range now spans Iowa's dynamics. At our law (2.0-2.3 kPa) 5.9 from mf
  (off 7.4) but darker than Iowa over 4 kHz and no ff: with the roll our law blows too low (step 1's 40-45 %).
- **The user's ear (2026-12-03):** the cylinder swells little different (off "a bit sharper sounding"); the
  clarinet's six phrases "the second half [roll on] much better although darker", off "kind of bright", and the
  roll's "f" a little soft (our law's breath, as measured). So the roll is kept. Before that, the options (numbers
  first, the user's call): the breath law raised to the players' pascals (then the loudness table re-measured and
  the tuning re-run under the roll), the clarion and throat notes checked by the audit, K. 622 and the phrase bench
  re-run. Then step 4 (D7).
- Side effects of editing `air.py`: its bytes key the clarinet's (copied over: off is unchanged), the chalumeau's,
  the trumpet's, the tuba's and the oboe design's caches; the chalumeau, trumpet and tuba entries were already stale,
  some of the oboe design's (2026-12-03) are now orphaned and re-fit on their next use. The woodwind workbench (port
  8770) was stopped for the circuitsim rebuild (the user's OK).

### Folding the roll in, and the breath in pascals (2026-12-03, same session)

The user's calls: the roll for the clarinet only (`clarinet.REED_ROLL` True: `clarinet.simulate` sets
`air.REED_ROLL`; the chalumeau and the rest of `air.py` keep it off; `reed_tag` "_noroll" keeps the old reed's tuning
and loudness table apart: `config/woodwind/clarinet_loudness_noroll.json`); and the breath law in players' pascals
(`loudness.PLAYERS_KPA`: pp 2.2 provisional, p 2.7 and f 4.0 Pàmies-Vilà, mf 3.3 interpolated, ff 4.6 / top 5.0
provisional; `clarinet_players_gamma`; `clarinet.perform`'s default law not switched yet). The clarinet re-tuned
under the roll (mouthpiece deficit 23.84 -> 21.93 mm); its level table re-measured under it (`config/woodwind/
clarinet_loudness.json`, grid to gamma 1.25). Then measured (`clarinet_depth.py levels`, `pa_levels` ->
`reports/woodwind/depth/levels/`, `pa_levels/`), against Iowa's per-note steps (mf - pp 10.9 dB, ff - mf 2.1):
- the main reed with the players' pascals: mf - pp 5.5 dB, ff - mf 0.9-1.5: its threshold is 1.6 kPa, so 2.2 kPa is
  already loud; Iowa's pp would be ~1.8 kPa, under any player's measured softest (2.1);
- the main reed with the roll **breaks written B4** at the players' pressures: 65 dB at 2.6 kPa falling to 57 at 3.4
  (its neighbours ~82);
- Dalmont's embouchure with the roll (`dalmont_mid_roll`): speaks from 2.2-2.4 kPa (real players' softest), B4
  normal; at 2.2 kPa the pp is at threshold (mf - pp 30 dB): its pp lands at ~2.4-2.6 kPa, on a steep rise (silence to
  ~6 dB under mf within 0.2 kPa).
**The user's choice: Dalmont's embouchure with the players' pascals. Built (the clarinet's defaults since 2026-12-03,
before the user's ear on the whole):**
- `clarinet.EMBOUCHURE` (6.0 kPa, 0.6 mm, 13.3 mm) with `REED_ROLL`; `clarinet.air_reed` sets the clarinet's reed
  (f, g, roll, embouchure) on `air` for its runs *and* its player (the breath law reads p_M at call time);
  `use_embouchure` for experiments; `reed_tag` names any other reed (`_noroll`, `_pm4000_h400_w1200`): the old
  reeds' tunings and tables stay apart (`config/woodwind/clarinet_loudness_noroll_pm4000_h400_w1200.json` is this
  morning's clarinet's, `..._pm4000_h400_w1200.json` the 4 kPa reed with the roll). The mouthpiece deficit re-tunes
  to 23.68 mm.
- `clarinet.perform`'s default law "players" (`loudness.clarinet_players_gamma`): `PLAYERS_KPA` from mf up (mf 3.3
  interpolated, f 4.0 Pàmies-Vilà, ff 4.6 provisional); below mf each note's level curve (Iowa's pp 10.9 dB under
  the note's mf); "level" (the old law) and "linear" by name.
- The level table re-measured on the new reed, its floor now where the note speaks *cleanly by the whole-note audit*
  (`woodwind_loudness_study.py table`; in tune alone passed notes barely holding on). Found on the way: the script's
  `steady` / `ramp` assumed the old default law and set `air`'s reed, which the clarinet now overrides: both pinned
  to `law="linear"` and the clarinet's reed (`cl.REED_*`); the first two tables on the new reed were wrong by 1.18 x
  in gamma and placed pp at threshold (32 of 165 notes faulted), replaced.
- Checks (`clarinet_depth.py notes_audit`, `levels`, `tone`, the phrase bench `--tag players`):
  - every note at pp / p / mf / f / ff, tongued 1 s: **1 of 165 faulted** (written B4 at pp, a break; this
    morning's 0); mouth pressures pp 2.37 / p 2.60 / mf 3.3 / f 4.0 / ff 4.6 kPa (median): pp inside players'
    softest 2.1-2.9 kPa and p near Pàmies-Vilà's 2.7, though neither was set to them; mf - pp 10.7 dB (Iowa 11.2
    on these notes), ff - mf 4.6 (Iowa 2.1: the provisional ff anchor);
  - the phrase bench: 446 ok / 9 late / 1 wrong (this morning 447 / 9 / 0), settle times within 1-3 ms; the wrong
    note a tongued written E4 in `break_down_slurred` mf (one seed) on its twelfth; tuning median -0.9 c, rms 10.7
    (was +6.6, 12.4);
  - tone vs Iowa: mf (3.3 kPa) 5.54 dB from Iowa mf (this morning 7.41), ff (4.6 kPa) 6.90 from Iowa ff (7.87),
    darker than Iowa's ff over 4 kHz (-10 dB);
  - the melody (`pv_now/`): every note speaks, none faulted; swing 0.76-0.93 x the mouth pressure (players
    0.64); portato attacks 19-23 ms to steady (players 33-48; this morning 14-18).
- **The user's ear (2026-12-03):** "the second take in each of the bench recordings is miles ahead of the first. It sounds really good", one squeak heard (the E4). Adopted; the bench re-rendered as its main takes, the old ones deleted.
- Listening: `reports/woodwind/depth/listen_players/` (before, then after). Next: the written
  B4 pp break and the E4 squeak, the ff anchor (a source: Fuks & Sundberg 1999), K. 622 and the woodwind workbench
  re-rendered, and step 4 (D7).

### The squeak and written B4 (2026-12-03, third session): isolated, options for the user's ear

Code: `clarinet.REED_SWEPT_DL_M` / `use_swept` / `swept_m2` (the reed's induced flow as Nederveen's length
correction; 0 = off, the clarinet's), `clarinet.LOWER_VENT` / `use_lower_vent` ("designed" the clarinet's, "y250",
"redesigned"), both kept apart in the tuning and level-table caches; `scripts/clarinet_lower_vent.py` (the vent
grid); `clarinet_depth.py`'s `CLARINETS` variants (swept, lv250, lvre, damp14, ...), `notes_audit --clarinets ...
--name`, `squeak` (listening files); `reed_phrases.py --clarinet NAME` and `woodwind_loudness_study.py table
--clarinet NAME` take the same variants. Nothing in `air.py` or the Rust loop changed; every default is today's.
Listening: `reports/woodwind/depth/squeak/` (README).

**The squeak** (`break_down_slurred` mf, seed 1: the E4 on its twelfth for the whole note). The E4 is *slurred*
from written B4, not tongued: B4 is E3's fingering + the key, so seven controls lift. Found, step by step:
- In isolation the pair fails often, on today's clarinet and on this morning's alike (mf: 13 of 24 seeds; p: 9 late;
  f: 15 wrong); the bench only met it on one seed. With every control moving at once (`ideal`) it never fails: the
  fingers' order makes it.
- The trap: when the right hand lifts before the thumb releases the key, the clarinet is briefly fingered written B5
  (E4 + the upper vent), B4's own octave; once B5 sounds, closing the vent doesn't stop it. Held at a fixed breath
  with the vent shut instantly, **every chalumeau fingering keeps its twelfth from 2.8 kPa up** (E3, G3, C4, E4, F4;
  this morning's reed from 1.9-2.2 kPa): the players' pascals (mf 3.3 kPa) sit inside that range, this morning's law
  (2.0 kPa) at its edge. (Szwarcberg et al. 2025, arXiv 2506.03875, Sec. 2: "it is possible to play the second
  register while the hole is closed"; no published range.)
- The tube is not the cause: on the closed E4 fingering the model's second resonance is 5.5 dB under its first, the
  measured clarinet's 4.4 (UNSW), the frequencies within a few cents (`clarinet_impedance_check`'s grid). The vocal
  tract (schwa), the reed's resonance (2500 Hz) and wall losses raised to UNSW's peak heights (x1.33) don't remove it.
- What removes it: **the reed's induced flow** at Nederveen's middle (Delta l 7.5 mm, "6 mm (strong reeds) to 9 mm
  (softer reeds)", Silva et al. 2008 Sec. III.B; S_r 0.95 cm^2 through Dalmont's stiffness): C4-F4 drop back at every
  pressure (E3 / G3 still hold at 3.3-4 kPa), the slur 72 of 72 seeds at p / mf / f. But it costs the top of the
  clarion: whole-note audit 14 of 165 faulted with its own level table (G5-C6 at pp / p, **B5 and C6 at mf**, which real
  clarinets play), the reed's resonance at 1600 Hz amplifying it (x1 / (1 - theta^2), 1.4 at B5). The lip's damping
  x1.4 (q_r 1.33) does the same with 22 of 165 faulted. Neither is a fix.
- So the fix is the player (WOODWIND_PLAN.md flagged this squeak as "the register key lagging the fingers" on
  2026-12-02; "a practised player" was agreed next): a player who releases the register key with or before the fingers
  on a slur down across the break. That lives in `air.perform`'s finger timing (an `air.py` edit: it re-keys the
  oboe's, trumpet's and tuba's caches), so it is **the user's call**; `fingers_together` in the listening file is its
  ideal limit.

**Written B4 at pp** (the audit's one fault): B4 had no level-table entry (never clean up to gamma 1.25: it *falls* above
4 kPa), so its pp fell back to 2.2 kPa, under its 2.6 kPa threshold; at mf it was 73 dB against its neighbours' 76-82.
The cause is the designed lower vent (hole 24, b 1.05 mm, chimney 2.5 mm), sized this morning under the 4 kPa reed: the
measured Y250's vent (b 1.5, chimney 12.5) gives a normal B4 (2.4 kPa, 81 dB, rising) but brings back the growl on tongued
E5 / F5 (bench 422 / 33 / 1). The chimney decides (`clarinet_lower_vent.py`, B4 at 2.3-4.6 kPa x tongued B4 C#5 E5 F5 at p /
mf, seeds 1-5): 2.5 mm leaves B4 weak at any radius, 12.5 mm growls, 5-7.5 mm does both. **"redesigned": b 1.05 mm, chimney
6.0 mm** (design: optimized), with its own level table (`clarinet_loudness_lowerredesigned.json`): whole-note audit **0 of
165** faulted, mf - pp 10.74 dB (Iowa 11.15); B4 pp 2.47 kPa 68 dB ... mf 79 ... ff 84; the bench 442 ok / 13 late / 1 wrong
(today 446 / 9 / 1): B4's tongued attacks 48-56 -> 23-24 ms at mf, F5's first 31-33 -> 50-53 ms (just over the 50 ms line;
chimney 5.0 mm: 0 of 70 late on the grid, B4 3 dB weaker). The E4 squeak is unchanged by it (its own cause, above).

### Step 4 (D7), the players' breath between tongued notes (2026-12-03, third session): built behind a switch

`clarinet.GESTURES` ("smooth" the clarinet's, bit for bit: `pv_smooth/` reproduces `pv_now/` row for row; "measured")
and `clarinet.gesture_breath`, `perform(..., gestures=)`, `articulation.performance(..., gestures=)`, `clarinet_depth.py
pv --gestures measured --name NAME`, the `gestures` / `lvre_gestures` variants. Python only (the controls, not the loop).
Pàmies-Vilà et al. 2018 read again for it: "for legato and portato ... the mouth pressure is maintained at a constant
playing level during note transitions, whereas in staccato ... a mouth pressure variation appears during note
transitions" (Sec. 3.2.1); nothing about a pressure peak at a staccato onset. "measured": between two notes whose gap is
a tongue's (a release, the next key within `GESTURE_MAX_GAP_S` 0.40 s, their slow T_c + 2 sd) the breath neither stops nor
bumps: constant in portato, a dip of P_d / p̂_m (Table 1: slow staccato 1.2 / 2.7 p, 2.2 / 3.8 f; fast 1.1 / 2.7, 0.8 / 4.2)
interpolated in the tongue's contact time between portato (0), fast and slow staccato, and in the breath between 2.7 and
4.0 kPa (the interpolation an assumption), down from the release to the gap's middle and back by the tongue's release;
the attack's overshoot only after a real silence. The tongue's contacts are the keys' timing, as before.

Against Table 1 (`pv_gestures/table.md` vs `pv_smooth/table.md`, our breath law; to the note's steady level):
- **portato attacks** 48 / 30 / 50 / 29 ms (60 p / 60 f / 120 p / 120 f; players 48 / 40 / 46 / 33; smooth 19 / 23 / 20 /
  22); its breath between notes P_d 0.03-0.12 kPa (smooth 0.51-0.78, the bump; players: constant);
- **staccato dips** 1.24 / 2.43 / 1.07 / 0.79 kPa (60 p / 60 f / 120 p / 120 f; players 1.2 / 2.2 / 1.1 / 0.8; smooth 3.1 /
  4.7 to zero, 0.52 / 0.69 the bump); p̂_m at the note's end 1.98 / 2.64 / 1.93 / 3.73 (players 2.3 / 3.4 / 2.3 / 3.4);
- **staccato attacks now too slow**: 55 / 41 / 53 / 43 ms (players 38 / 32 / 33 / 29; smooth 24 / 38 / 25 / 41), with T_ce
  unchanged at 79-95 ms (players 53): what is left there is the tongue on the reed, our rigid stop (step 1's "a tongue is a
  lossy end"), not the breath; the paper's technique I players (the tongue stopping the note, as our keys do) "show a
  shorter attack transient";
- every condition speaks, 1 of 336 notes faulted by the audit (portato 120 p), the mouthpiece swing unchanged (0.71-0.92).
- **The phrase bench** (`measures_gestures.json`): **452 ok / 3 late / 1 wrong** (smooth 446 / 9 / 1): the re-tongued B4s of
  `clarion_tongued_repeats` (48-56 ms) settle on time without the bump; the E4 squeak stays (its own cause).
- With the redesigned lower vent too (`lvre_gestures`): 432 / 23 / 1, F5's tongued attacks late at p: the vent was sized
  under the bump. Re-sized under the gestures (`clarinet_lower_vent.py ... measured`): b 1.25 mm, chimney 5.0 mm, 0 of 70
  attacks late on the grid, B4 61 / 75 / 80 dB at 2.5 / 3.3 / 4.6 kPa: the vent to bench if both are adopted.
- Listening: `reports/woodwind/depth/listen_gestures/` (README): smooth first, measured second, matched pairs.

**For the user's ear** (none is a default): (1) the squeak: the player's register key with the fingers (an `air.perform`
edit; `squeak/AB_slur_B4_E4_mf.wav`), or the reed's induced flow (costs the top clarion), or leave it; (2) written B4: the
redesigned lower vent (`squeak/AB_written_B4.wav`); (3) the measured gestures (`listen_gestures/`); if (2) and (3) both,
the vent re-sized as above. Next after that: the tongue on the reed as a lossy, compliant contact (staccato attacks, T_ce).

**The user's ear (2026-12-03):** in the matched pairs "I like the first one rather than the second. It sounds punchier":
today's breath (`GESTURES` "smooth") stays, the measured gestures stay an off switch (closer to the lab's numbers, less
punch: the overshoot reads as articulation). Then K. 622 re-rendered on today's clarinet to judge progress in music
(`reports/woodwind/mozart_k622/`, README): two new passages, the Adagio's theme (II, 1-8) and the Rondo's (III, 0-8, with
its portato: tongued with Pàmies-Vilà's 37 ms contact, the score's "p" mark), A/B files this morning's -> today's; every
note of every take in tune and **0 faulted by the whole-note audit**, both clarinets. Found on the way: the script's swells
(and `reed_phrases.py`'s `swell_entrances`) followed the old "level" law's slope: both on the clarinet's "players" law now
(the bench's swell takes on disk are the old ones until re-rendered). The squeak's and B4's options are still open.

### Ending a note (2026-12-03, third session): the breath release, built behind a switch

The user on K. 622: today's takes "much better" than this morning's, but "the notes cut off abruptly, noticeable in slow
passages". Real players end notes two ways (Pàmies-Vilà et al. 2018, Table 1, slow staccato): technique I, the tongue
stops the reed (ours, the only one we had), and technique II, the breath falls until the reed stops and the tongue touches
it only afterwards (T_ce -137 (64) ms, p̂_m at the sound's end 1.7 (0.3) kPa, T_sil 196 (91) ms, T_R 152 (47) ms against
technique I's 110 (21)); "the harmonics are damped progressively from higher to lower frequencies during the mouth pressure
decrease", where the tongue damps them all at once; at fast tempi every player used the tongue; phrase ends weren't measured.
Built: `clarinet.RELEASES` ("tongue" the clarinet's, bit for bit) / `perform(..., releases="breath" | key-off times)` /
`clarinet.breath_release`: the mouth pressure falls as a raised cosine over the note's last `BREATH_RELEASE_S` (at most half
the note) to nothing at the key's release, stays off, rebuilds behind the tongue at the next key. Which notes is the score's
(technique II's key gap is portato's, so timing can't tell). Fitted on the melody's slow staccato with technique II's timing
(`articulation` "staccato_ii", T_c 64 ms; `clarinet_depth.py release` -> `reports/woodwind/depth/release/`): 0.25 s gives
T_ce -123 / -89 ms, T_sil 180 / 149, p̂_m;e 1.46 / 1.31 kPa (p / f), inside their deviations; the release 72 / 101 ms to the
note's steady level, short of their 152 (and our tongue stop already rings 81 / 98 ms: the difference is the shape, a full
note to the stop against a fade, not the time).

K. 622 (`clarinet_mozart_k622.py --release breath [--swells]`): in a slow passage (quarter <= 60) a note ends by the breath
where a silence of at least 0.15 s follows it (technique II's T_sil less half a deviation): before rests, after slurs' lifted
last notes, at the end (10 of the Adagio theme's 26 notes; the legato-tongued detached notes keep the tongue); `--swells` adds
subtle hairpins (`EXTRA_SWELLS`, performance practice: messa di voce on the long notes, +0.03-0.05 velocity, ~1-2 dB, and
the phrase ends fading). Measured: today's notes hold their level to the stop (within 4 dB 30 ms before it); tapered they are
16-44 dB down 120 ms before the release and gone by it. Every take in tune, 0 faulted by the audit. Listening:
`reports/woodwind/mozart_k622/AB_II_b1-8_today_taper_swells.wav` (today -> taper -> taper + swells, seed 2),
`AB_II_b43-51_today_taper.wav`. For the user's ear; a longer, musical fade at phrase ends would be interpretation beyond the
measured data (the hairpins carry it).

### Sources to fetch (bot-blocked or paywalled; each URL alone)

Dalmont, Gilbert & Ollivier 2003 (D1's measured characteristic):

```
https://hal.science/hal-00474990
```

Dalmont & Frappé 2007, measured oscillation and extinction thresholds on a cylinder (D3's reality check; DOI from memory, unchecked):

```
https://doi.org/10.1121/1.2747197
```

Dalmont, Gilbert, Kergomard & Ollivier 2005, the analytic thresholds and the direct / inverse criterion (DOI from memory, unchecked):

```
https://doi.org/10.1121/1.2041207
```

Pamies-Vila, Hofmann & Chatziioannou 2018 (D7's measured gestures; open access, may need a browser):

```
https://www.frontiersin.org/articles/10.3389/fpsyg.2018.00617/full
```

The rest are in docs/fable/REEDS_FINDINGS.md "Sources the user must fetch" (Chatziioannou & van Walstijn
2012, Muñoz Arancón 2016, Taillard's reed measurements). Read here, on arXiv: Taillard & Kergomard 2015
(arXiv 1307.6325v2, HTML) and Silva et al. 2008 (arXiv 0810.2870v1, HTML), up to their Sec. 4.2 / 3.1.

## Rules (the user's)

- Emergence: physical parameters with sources (or `provisional: ...`), never tuned to make a sound;
  where data is missing, physics and intuition, marked, and a sensitivity check.
- `air.py` and `clarinet.py`'s bytes key the chalumeau's and the clarinet's cached tunings: put new
  physics behind constants or switches that default to today's behaviour (bit for bit), test the
  Rust loop's agreement (`tests/test_reed_rust.py`) whenever the Python reference changes, and port
  to `crates/circuitsim/src/woodwind.rs` only what is adopted.
- Options before model changes to the main clarinet: bring the numbers and the files, the user decides.
- Stop for the user's ear before making anything the default; don't commit until the user says.
- Targeted tests only. Listening files short and isolating (the reed alone may be a listening file
  too), loudness-matched. Judge whole notes, not attacks; check against reality, not the model itself.
- Fold results into this doc, docs/WOODWIND_PLAN.md and CLAUDE.md as you go.
