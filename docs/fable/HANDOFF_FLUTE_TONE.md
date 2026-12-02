# Handoff to Claude Fable 5.2: why the flute sounds like a reed

Written 2026-12-02 by Claude Opus 5.5 at the user's request, for Claude Fable 5.2 working in this
repository (`d:\Claude Code Projects\VST Experiments`, Windows, Claude Code). This is **discovery**:
find out why the physical flute model sounds nasal and reed-like, sometimes "almost synth", and
what would make it sound soft like a real flute. Write it up. The session that wrote this will
build from your write-up when the user comes back with it.

## The problem, in the user's words

The user listens to whole passages (Bach's Sarabande, BWV 1013, and its Bourrée) played by the
model. Over three listening rounds on 2026-12-02:
- "a high note that sounds louder and a bit harsher than the rest" (bar 14's D6; since fixed:
  the player's breath now follows a smooth line);
- "the tone of the flute on higher notes gets a little hard ... At times it sounds almost oboe
  like";
- the Bourrée around 25-26 s: "a note (it's actually not even a high note) that sounds weird,
  nasally and not very flute like" (D5 / C5 / D5 at 24.7-25.3 s);
- the Sarabande at 1:15: "two notes ... that sound like an oboe ... I'm not sure how a flute would
  even make this sound" (G#5 / A5 sounding an octave low; since fixed by register floors);
- after the "tone round" (below): "nasal reed like (sometimes almost synth sound)", "get our
  instrument sounding soft like a real flute", then **"the tone is still a huge issue and it
  actually got worse in a lot of places"**.

The playing itself is good: the user says the measured player "sounds amazing" and "quite good".
**Only the tone is the problem.** Every change this session made improved its numbers on held
notes, yet the user heard the passage get worse. So the metrics don't measure what the ear hears.
That gap is part of the problem.

## What to read first

1. `CLAUDE.md`: its **Hard rules** and **Conventions**, then the flute paragraph (search for "The
   flute"; it runs to "the tone round"). Skim the rest.
2. `docs/FLUTE_PLAN.md`, all of it, especially:
   - "The model" and "What it showed" (FL0);
   - "FL1: what the search showed" (items 1-14: jitter, edge averaging, the jet front, the
     sealing tongue, the click);
   - "The mouth, the lips and the aim";
   - "FL2: the measured player" and its status blocks;
   - "The tone round".
3. The code:
   - `varimu/woodwind/jet.py`: the engine. Every constant has a comment saying where it came from
     and when it changed. `simulate()` builds everything in Python; its time loop runs in Rust by
     default (`engine="rust"`) or in Python (`engine="python"`, the reference, about 27x slower).
   - `crates/circuitsim/src/flute.rs`: the Rust loop, the same step for step.
   - `varimu/woodwind/flute.py`: the measured Pearl PF-661 (Dickens 2007), its fingerings, and
     Fletcher's median player.
   - `varimu/woodwind/flute_player.py`: the controls from an interpretation (breath line, lips,
     fingers, tongue, vibrato, register floors).
   - `scripts/flute_embouchure.py`: per-note searches over the player's controls; `measure`,
     `consensus`, `distance`, `HARM_WEIGHTS`.
   - `scripts/flute_play.py`: score -> interpretation -> flute -> render -> measured like Goff.
     It has tone profiles, `--tone now|b`.
   - The studies: `scripts/flute_h2_study.py`, `flute_jet_shape.py`, `flute_breath_noise.py`,
     `flute_register_floor.py`, `flute_passage_check.py`.
4. The sources: `cache/woodwind/sources/flute/` (papers in `papers/<name>/`, among them de la
   Cuadra's 2005 thesis with a **measured jet transfer function** in ch. 4, Auvray 2014, Terrien,
   Ernoult 2016, Verge-derived equations, Fletcher 1975-80, Coltman, Dickens 2007).
5. The recordings: `real instrument samples/`:
   - `Iowa MIS flute`: anechoic, the tone reference;
   - `TinySOL flute`, `good-sounds flute`, `Philharmonia flute`, `UNSW flute`;
   - `Commons flute solo`: Goff's Bach in a room, and Syrinx.

## The model, briefly

A 1D finite-difference bore of the measured flute (checked against UNSW's measured input
impedance, minima within a few cents), holes and pads, and an embouchure window with riser,
radiation mass and separation loss. It's driven by a jet:
- Verge's flux dipole, `dp_src = JET_SIGN rho delta_d / W d/dt[g]`;
- the flux into the tube `g = b Uj tanh((eta - y0) / b)`, times the head's passage;
- the deflection at the edge `eta = (h / Uj) exp(ALPHA_I_H wa / h) v_ac(t - tau)`, with
  de la Cuadra / Auvray receptivity and spatial growth;
- the delay from launch convection at `GAMMA Uj`, averaged over the edge's interaction length
  (`EDGE_AVERAGE`);
- Fletcher's dead interval `DEAD_M`, and the lips' channel inertia for `Uj`.

The radiated sound is the monopoles of the window, the open holes and the foot, heard 1 m away at
45 degrees.

## The two tone states (both renderable)

- `--tone b` (**before the tone round**, what the user called "sounding really good" for realism
  with "a little hard" high notes): `B_OVER_H` 0.75, no flux noise, no deflection saturation, the
  cells `search_v5` (C5-D6) over `search_v4a`, every note at 1.15x Fletcher's breath times the
  dynamic.
- `--tone now` (**after the tone round**, the defaults; the user: worse "in a lot of places"):
  - `B_OVER_H` 1.3;
  - `JET_NOISE` 0.06 (flux noise x b Uj, two poles at 700 Hz), pulsed (`JET_NOISE_PULSED`, x
    sech^2 of the jet's place);
  - `ETA_SAT` 1.5 (the deflection saturates at 1.5 b);
  - the cells `search_v8` (aim up to 1.0 h, breath up to 2.2x, scored on h1-h5);
  - the breath line follows the cells' breaths smoothed over +-2 semitones.

Renders, LUFS-matched, through the EMT 140 plate (`_plate`) and dry:
- `reports/woodwind/flute/player/sarabande_b_plate.wav` (b);
- `reports/woodwind/flute/player/sarabande_plate.wav` (now);
- `bouree_plate.wav` (now);
- Goff's recording of the same bars: `reports/woodwind/flute/sarabande/goff_bars1-16.wav`.

Reproduce:

```sh
uv run --extra fast --extra listen python scripts/flute_play.py --piece sarabande --tone b --tag _b
uv run --extra fast --extra listen python scripts/flute_play.py --piece sarabande   # now
```

Each takes about a minute.

## What was measured (numbers are this session's; re-measure before relying on one)

- **Harmonics, second octave (D5-D6), held notes against the reference median at mf:** h2
  7-18 dB short (D5 -15.7 dB re h1 against +2.3 at its worst), h3 about right, h4-h6 3-5 dB
  over. A strong fundamental, a weak 2nd and a flat 4th-6th plateau: odd harmonics leading, a
  reed's balance.
- **The jet swings 2.2-3.5 b past the edge** (`eta / b` peak; the aim y0 is only 0.15-0.54 b).
  So the tanh flux clips for most of a period, nearly a square wave.
- **Noise between the harmonics** (before the tone round): 6-22 dB under the references,
  1.5-4 kHz the worst. JET_NOISE now matches held notes within ~2 dB. In passages it now reads
  +5..+10 dB over at low frequency, but that measure is biased by vibrato and transitions.
- **The levers tried for h2:**
  - the aim y0/h 0.7-1.0 adds 6-11 dB but slows speech to 100-380 ms, so the searches reject it;
  - a wider lip-jet profile (B_OVER_H 1.6-2.0) purifies the tone and loses h2;
  - the deflection saturation (ETA_SAT 1.5) fixed the low register (h2-h6 2.6 -> 1.4 dB rms)
    and did nothing for the second octave;
  - an asymmetric window loss (`ALPHA_VC_RATIO`, opt-in, off) at 2.5 brings h2 to ~-2 dB but
    lifts h4-h6 by 3-4 dB more.
- **The vibrato is a calibration:** the model's pitch follows the breath weakly, so the player
  swings the breath +-27-35 % (Fletcher measured +-10 %) to reach Goff's 7-8 cents. Big breath
  swings may also swing the timbre, and real flute vibrato is said to be mostly amplitude
  modulation of the upper partials. **This is a suspect for "synth"** that nobody has tested.
- **The search cost:** h1-h8 rms (or h1-h5 weighted) + 0.5 bands rms + security + level + speech
  + wobble. The targets are `flute_embouchure.consensus("mf")`, the median of five reference sets
  per note. Whether those targets are right (rooms, mics, players) is itself untested.

## Hypotheses (ideas, not results; rank them, test the cheap ones)

1. **The jet is a flat-gain delay.** `exp(ALPHA_I_H wa / h)` is the same at every frequency, so
   the jet amplifies the harmonics' feedback as much as the fundamental's. A real jet's spatial
   growth is dispersive and band-limited: it vanishes a few kHz up, as the jet wavelength nears
   a few jet widths. De la Cuadra's thesis ch. 4 has a measured jet transfer. A frequency-
   dependent growth would low-pass the jet's own drive and round the flux.
2. **Every nonlinearity is odd-symmetric** except the aim: the centred tanh and the symmetric
   separation loss. Real flutes break the symmetry at the edge: undercut inside vs lip plate and
   face outside, the jet angle, in- and outflow separating differently. What physical asymmetry
   gives h2 without the h4-h6 plateau?
3. **The vibrato** (above): timbre modulation from +-35 % breath swings, and the missing amplitude
   modulation of the upper partials.
4. **The measurement / target**, possibly:
   - the consensus median of mixed sources;
   - the listening point (45 degrees, 1 m), and the radiation model (monopoles only; the
     window's dipole-like near field);
   - the plate reverb on the renders;
   - which spectral measure predicts "nasal" / "synth" at all. Candidates: odd/even balance,
     h2/h3 re h1, the spectral centroid, the roughness or periodicity of the noise, and temporal
     fluctuation (a real tone's micro-variation; this model is very stable).
5. **The player's dynamics and breath line:** breath up to 2.2x and lips scaled by the dynamic
   may push notes to extremes. Several cells sit at the search grid's corners (p 1.5-2.2x,
   W/h 10), which suggests the physics is missing something and the search compensates.
6. **Smaller:**
   - JET_SPREAD 1 (no widening from the lips to the edge, de la Cuadra's psi);
   - the fixed 1.8 mm dead interval;
   - no edge geometry (its sharpness, the undercut);
   - the head joint as a straight cone;
   - the wall-loss fit flattening above 8 kHz.

## What to deliver

Write `docs/fable/FLUTE_TONE_FABLE.md`. Lead with the answer:
1. **The diagnosis:** what most likely makes it sound nasal / reed / synth, and why the tone round
   made it worse. Rank the mechanisms by evidence, each claim tagged: **[code]** (read in the
   code: path and function), **[docs]** (a project plan's figure, not re-measured), **[measured]**
   (you ran it: the script and its output), **[literature]** (a cited paper, page or figure),
   **[memory]** (your recollection, unchecked), **[estimate]** (derived here).
2. **A metric that tracks the ear:** which measured quantities separate the user's "bad" notes
   (the times above) from real flute notes (Iowa / TinySOL at the same pitches) and from b vs
   now. The searches and checks should target that next.
3. **Experiments you ran:** the code, the numbers, and short listening A/Bs. Audio goes in
   `reports/woodwind/fable/flute_tone/`, LUFS-matched, with a README of what to listen for.
   Single notes and short phrases next to the real flute's same notes are fine.
4. **A plan the next session can build from:** work packages in order, each with the physics,
   the source, the expected effect and how to check it. Name the parameters that need fitting
   and what they should be fitted against.
5. **What you'd ask the user** (decisions only they can make), if anything.

Keep it readable: the user will read the opening and the plan.

## Ground rules

- **Never commit, stash, reset or check out.** The working tree has uncommitted work.
- **Don't change the defaults** in `jet.py`, `flute.py`, `flute_player.py` or the searches' files,
  and don't overwrite the existing renders. The main session decides what becomes default after
  the user listens. Prototype in new files:
  - `varimu/woodwind/fable/` (a new subpackage);
  - `scripts/fable_flute_*.py`;
  - `tests/test_fable_flute_*.py` if you add tests;
  - outputs in `reports/woodwind/fable/flute_tone/`;
  - documents in `docs/fable/`.
  Setting jet constants for an experiment is fine inside a `try/finally` that restores them.
  The scripts already do it per worker process, which is module state.
- **New jet physics:** prototype it in Python. Copy `jet.simulate`'s loop into your module, or
  use `engine="python"` with your change applied. Held notes of 0.5-1 s run in a few seconds even
  in Python. If it should go into the Rust loop, say exactly what to add. The main session ports
  it and keeps the Python as the reference.
- **Every value carries a source** (CLAUDE.md's first hard rule): a paper with its table or
  figure, `web: <url>`, or `provisional: model knowledge (...)`. A tuned value says `design:` or
  `fitted:`.
- **Check against reality, not self-agreement:** a mechanism is better when it moves the model
  toward the real flute recordings on the measure that tracks the ear, not because the numbers
  agree with themselves.
- **Running code:**
  - Python is `uv run --extra fast --extra listen python`; set `OPENBLAS_NUM_THREADS=1`.
  - After a Rust edit use `uv run --extra fast ...` so circuitsim rebuilds; plain `uv run` keeps
    a stale build.
  - Multiprocessing needs an `if __name__ == "__main__":` guard (Windows spawns). Keep pools at
    6 workers or fewer.
  - Write patch scripts with your file-writing tool, not shell heredocs (they eat backslashes),
    and always open files with `encoding="utf-8"`.
  - Run targeted tests only (`tests/test_flute*.py`, `tests/test_performance.py`), never the
    full suite: it re-renders for hours.
- **Budget:** a working session. Stop with a written result at any point, a partial diagnosis
  with evidence over a long list of untested ideas.
