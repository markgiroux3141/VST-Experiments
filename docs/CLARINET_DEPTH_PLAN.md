# The clarinet, taken apart and put back together (2026-12-03, a plan; nothing built)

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
