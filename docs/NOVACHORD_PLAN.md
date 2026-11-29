# A divide-down tube polysynth for strings and pads: the Hammond Novachord

Drafted 2026-11-05 from a conversation with the user ("in keeping with our physics first
philosophy, how would we create a retro poly synth that was good at strings and other pad
like sounds?"). The user's decisions the same day:

1. **Divide-down** at least to start, because it costs less CPU than a voice per note.
2. **The Novachord as built** first, deviating where needed.
3. **A separate instrument**, not a section of tube_synth.
4. **Polyphony:** as much as we can get away with live; 8 voices is acceptable.
5. **The ensemble effect:** delegated to Claude. The decision is below, under
   "The ensemble".

Milestones NV0-NV7, worked in order with the usual "done when" discipline.

## Less perfect (2026-11-27)

The user, after a 1939 demo: ours "still sounds like a digital synth". Baseline: *We'll Meet
Again* (`midi/`, track 0) at draft-2x, AMP on, MELLOW, NORMAL vibrato, the console's pressure
1 m out (`midi_render --pressure`, new: a live quality keeping the speakers' readouts):
`reports/novachord/renders/well_meet_again_console_draft2x.wav`, 9-17x real time.

- **Noise and hum measured, left out.** B5's noise (Johnson, the circuit's tubes' shot and
  flicker) floored the console at -99 dBFS against a -24 dBFS program; AC heaters (the 6J5-G,
  the 56s) and a 1 uT field at the output transformer hummed at -93 dBFS. Inaudible: neither
  block is in the file (`make_novachord.py` says why). The instrument's hum would be its power
  pack's (Fig. 23: the 270 V line filtered by tubes, SM2 p.10; aged 5V4-G / filter tubes), which
  the live tier's ideal rails leave out: the next option.
- **Wear built** (`NovaKeys::wear`, both builders' `nova_keys` part `wear_seed`,
  `wear_tuning_cents`, `wear_parts`, `wear_emission`, `wear_grid_v`; the live file's controls
  `wear_unit` ... `wear_grid_v`, on Play's panel; every spread 0 by default = the compiled keys,
  no wear in the IR): per oscillator a tuning offset (every octave of its note with it), per key
  log-normal factors on its 14 resistors and condensers, per control tube an emission factor and
  a contact potential, Philox draws keyed by (unit, kind, item), applied at load (no cost per
  sample). Spreads provisional (the file's sources). Tests: `crates/circuitsim/tests/novachord.rs`
  (no spread is bit for bit the compiled keys; units reproducible and distinct; tuning moves only
  the pitch; emission only the level).
- **Renders** (loudness-matched at -23 LUFS in `reports/novachord/renders/well_meet_again_matched/`):
  `1_new`, `2_played` (unit 1: 3 c, parts 0.1, emission 0.15, 0.3 V), `3_neglected` (8 c, 0.2,
  0.3, 0.6 V). Worn, the excerpt's residual against new is +3 dB re the signal (the detune
  decorrelates every note) and passages move 0.5-2 dB with the keys played.
- **Second round (same day; the user: "still sounds artificial and digital", add everything
  that could replicate the vintage sound):**
  - **The power amplifier's supply from Fig. 22** (both circuits, in the power amplifier's
    section so its part owns its nodes): the 1050 V CT winding on the mains (a `mains` block,
    controls `mains_v_rms` on Play's panel and `mains_hz`), a 5U4-G (`5U4G@1`, a Child-law
    diode through RCA's 44 V at 225 mA), a choke-input filter (choke, 6 MFD, choke, 6 MFD;
    chokes provisional 10 H / 150 ohm) returning to the centre tap, 10,000 and 4 MFD to the
    56s. Read off Fig. 22: the 250 ohm speaker field runs from the centre tap to ground and
    carries the whole current, its drop the 2A3s' bias through 50,000 and .25 (-56.7 V
    measured; RCA's -62 V); the 5,000 ohm field across B+ (290 V measured; RCA's 300 V).
  - **Field-coil speakers** `FIELD12_250@1`, `FIELD12_5000@1` (the P12R's moving system with an
    electromagnet: the speaker `field` block; BL linear in the field current, an upper bound).
    The 250 ohm one is heard (its field current is negative: the polarity inverted, inaudible),
    the other a load.
  - Measured: idle hum -112 dB re 1 Pa (push-pull cancels it), the bands within 0.25 dB of the
    P12R on ideal rails. At this instrument's level (~57-67 dB SPL at 1 m, gap 4: the
    preamplifier transformer's ratio) the amplifier hardly draws more current with a chord, so
    the fields and the bias barely move.
  - `NOVACHORD_KEYS@2`: version 1 recompiled against the changed reference (the keys
    identical, the dividers' tables within 1e-7 V; the freshness test hashes the whole file).
  - **The recording of the period** (offline, on the render): `config/scenes/novachord_1939.yaml`
    (the console as an `amp_2x12` source in the wood live room, an RCA 44-BX at 2 m into the
    V76, the chain's noise and the 44-BX's calibrated hum on: ~42 dB from the music to its
    floor), then cut to an electrical 78 (the Western Electric recorder) and played on a Victor
    Orthophonic, `played` (the phono library called directly: the scratch script's steps are
    gramophone_study.py's `played` variant).
  - Renders, loudness-matched at -23 LUFS: `reports/novachord/renders/vintage_steps/`
    `1_original`, `2_worn`, `3_worn_field_speakers`, `4_room_44bx`, `5_electrical_78`.
- **Third round (same day): against a real restored Novachord.** The user's reference: BertsBytes'
  video of *We'll Meet Again* on a 1939 Novachord (web: https://www.youtube.com/watch?v=dMEuibX4c04;
  ripped into the untracked `real instrument samples/`, 128 kbps, mono). A modern recording by a
  camera, not a period chain (the first image read as a chassis out of its console; the fourth
  round's show it in its console, the lid up). Measured by `scripts/novachord_vintage/analyze.py` and `compare.py`:
  - **The vibrato's depth was right** (15 c p-p both); its rate a little high and narrow (ours
    7.0-7.45 Hz, the real 6.3-7.2, median 6.95): `REED_HZ` refitted to 6.0-7.05 (driven, a reed
    runs ~0.25 Hz over its tuning), now 6.97-7.04 Hz. AM with the vibrato 2.2 dB real against
    0.6-1.6 ours (a room adds it; the live tier's oscillators don't change amplitude with it).
  - **The decay:** after each drop the real falls ~10 dB/s; ours fell 70-130 dB/s, the MIDI having
    no pedal. The model's own sustain (SM2 p.16: with the pedal, CN7 discharges only through the
    control tube) measured 12.3 dB/s on a released chord: the physics was right, the playing
    wasn't. `midi_render`'s notes take a `pedal` list now.
  - **The tonal balance:** ours peaked at 79 Hz (+45 dB against the real; 19% of the MIDI's notes
    below C3, the real player's lowest ~G2-D3) and was brighter at 1.5-4 kHz. No hum, no white
    hiss in the real one: noise isn't its vintage cue.
  - **Fitted:** ATTACK 6 (the real 40 ms rise), MELLOW, FULL 2, FIRST RESONATOR 3 (the closest of
    six tab sets), tuning spread 5 c; the performance `scripts/novachord_vintage/play_as_novachord.py
    --pedal-bars 2 --tie` (the bass below C3 up an octave, the pedal caught again every two bars
    at a bass note, re-struck keys tied: a re-strike under the pedal changes ~-50 dB anyway).
    Full song: the shape's rms 7.1 -> 4.3 dB re the real, the decay 18.7 dB/s at the console, 10.8
    in the video's room (`config/scenes/novachord_video.yaml`: an omni at 1.5 m, the shoebox).
    What still differs is the arrangement: the real player phrases with rests (dips of 25-30 dB),
    the MIDI's chords never stop. Remaining shape: +7 dB at 400-500 Hz, -7 at 1 kHz, +8 at 3.2 kHz
    (the stand-in speaker's modes, or the tabs).
  - `NOVACHORD_KEYS@3` (the reeds moved the reference; the dividers' tables within 9 mV, -66 dB).
  - **A bug found in the room engine, open (the user's call: it changes every room render with a
    directional source):** `varimu/rooms/directivity.py`'s cap on a sphere is normalized at the
    exact axis, and the `amp_2x12` cap (22 cm on 35 cm, 8 cm deep) has an on-axis null near
    4.3 kHz, so directions 12-20 degrees off axis come out up to +18 dB there (the first 1939 and
    video renders' 4-5 kHz peak, +25 dB in bands). Proposed: normalize to the on-axis response
    smoothed over frequency. Both Novachord scenes use an omni source meanwhile.
  - Renders, loudness-matched at -23 LUFS with the real one beside them:
    `reports/novachord/renders/fitted_steps/` (`0_real_youtube`, `1_fitted_console`,
    `2_fitted_video_room`, `3_fitted_1939_ribbon`, `4_fitted_electrical_78`). The 78 is
    `scripts/novachord_vintage/cut78.py` (gramophone_study.py's `played` variant written where
    asked: that script rewrites tracked reports).
- **Fourth round (2026-11-28): the player, from the recording.** The user, after the third: closer,
  but the sustain is too much and the real one is fuller and carries emotion; the player turns the
  panel's controls while playing (the user's screenshots of the same performance, Bert Van den
  Brink's upload, web: https://www.youtube.com/watch?v=SeS56M59Sek: the instrument in its console,
  the lid up over the tone generator, the console's back open, two shelves of tubes behind: the
  ten-tube power supply unit, Fig. 23's A-J in a row, over the amplifier's 2A3s). Measured first
  (scratch scripts, numbers here): the real one's loudness range over 3 s windows 7.3 dB against
  ours 3.8; a held chord fades (> 2 dB/s, no new notes) 49 % of the time against ours 14 %; its
  tone over time swings 2-3 times ours (2-5 kHz -35 to -7 dB re the mids, ours -15 to -9), and its
  bass comes and goes by phrase (the left hand rests: -35 to +7 dB, ours -17 to -3). Built:
  - **The player's performance from the recording:** `scripts/novachord_vintage/align.py` lines the
    recording up with the MIDI by chroma and DTW (similarity 0.54 on the path against 0.42 shifted
    +-1.5 s: real; the player keeps the MIDI's tempo but skips ~7 s near its middle);
    `transcribe.py` transcribes it with Spotify's basic-pitch (its own environment: 880 notes, 61 %
    in the MIDI's harmony at the aligned time against ~30 % by chance; sustained notes broken by
    the vibrato, inner voices missed); `perform_from_recording.py --mode hybrid` (the MIDI's notes
    on the recording's timeline, the left hand only where the recording has a bass) or
    `--mode transcribed` (its notes cleaned: fragments joined, overtones and weak out-of-harmony
    notes dropped); both roll chords and move onsets a few ms (seeded), the hybrid's pedal at each
    chord change (the third round's every two bars was the "too much sustain").
  - **The swell pedal from the recording:** `swell_from_recording.py` renders the performance once
    with the pedal held, then moves EXPRESSION to make up the difference in loudness above 200 Hz
    (0.6 s smoothing, a move per 0.5 dB, ~700 moves). Our pedal's law, measured: 20 log10(C / 150
    pF), flat in frequency (25-500 pF: +15.5 to -10.4 dB), so the player's tone changes are his
    tabs and notes, not the pedal. `midi_render`'s notes take `"knobs": [[t_s, {KEY: VALUE}], ...]`
    (each on top of the last; ~0.4 s of render per move).
  - **Imperfect where it was fixed:** each oscillator drifts as it runs (`wear_drift_cents`,
    `wear_drift_tau_s`: an Ornstein-Uhlenbeck wander per oscillator from its own seeded stream,
    `NovaWear`'s two new fields in both builders, circuitsim's `novachord::Drift`; renders 3 c rms,
    20 s); each vibrato reed's line parts and Q are this unit's draws (RN39 / RN40 sigma 0.07,
    CN16 0.12, Q 0.2, `make_novachord.REED_SPREAD`, seed [1939, reed]): each reed its own depth and
    shape. `NOVACHORD_KEYS@4` (the reeds moved the reference; tables within 0.5 %).
  - **Not built, with why:** the power pack (Fig. 23): its 270 V line is filtered by tubes (two
    6J7 -> 6J5 -> 6K6 stages fed through .0937 uF into 1.5 M: ripple and load changes above ~1 Hz
    cancelled), so the ideal rail is close to it for anything heard. BALANCER (not in the model;
    the manual: it "slightly reduces the volume of the lower half"): a few dB, not the bass's gap.
  - **The bass:** doubling the hybrid's bass an octave down where the transcription heard a note
    below A2 put the 63 Hz octave 30 dB over the recording's (17 notes). At the speaker terminals
    our bass notes are 17 dB louder from A4 to A1, nearly all fundamental; the recording has
    almost nothing under 100 Hz (45-70 Hz 30 dB under the mids): the console's speakers, the
    camera's low cut, or both (open). So no doubling; the transcription's notes below A2 are its
    octave errors, up an octave.
  - **Results** (`reports/novachord/renders/round4/listen/`, -26 LUFS: `0_real_youtube`,
    `1_before_video_room`, `2_hybrid_video_room`, `3_transcribed_video_room`, `4_hybrid_console`,
    `5_transcribed_console`; real / before / hybrid / transcribed in the video room): loudness
    range 7.3 / 3.8 / 9.4 / 9.3 dB; held chords fading 49 / 14 / 31 / 40 %; rise 40 / 90 / 80 / 40
    ms; fall 10.2 / 10.8 / 4.5 / 14.0 dB/s; vibrato AM 2.2 / 1.4 / 1.7 / 2.1 dB; 63 Hz octave -26 /
    -42 / -32 / -27 dB re the mids; shape rms 5.2 / 5.3 / 4.8 dB. The transcribed performance is
    the closest on nearly every measure; the hybrid's pedal plus swell holds its decays too long.
    The tone's remaining shape is the same in every render (+8 dB at 400-500 Hz, -4 to -8 at
    1-1.3 kHz, +10 at 3.2 kHz): the instrument, not the playing; the speaker (a P12R stand-in) is
    the first suspect, the player's tabs (unknown, changed during the song) the second.
- **Fifth round (2026-11-28): the speaker, the registration, a calmer foot, BALANCER.** The user,
  after the fourth: better each time; the volume chaotic (swelling much louder); no data on the
  real speaker, so sweep best guesses; are the real panel's dials ours? Scratch scripts in the
  session's scratchpad (`r5/`), numbers here:
  - **The panel:** every control of SM2 pp.2-3 was already live except BALANCER and the
    COMBINATION lever. **BALANCER built** (`balancer` 1-3, 3 STRONG BASS open, the default:
    shunts across the lower half's RN23, groups 0-8, keys 1-36; `r_balancer_1_ohm` 100k,
    `r_balancer_2_ohm` 250k provisional, the manual's 'fixed resistors' unprinted): the lower half
    -4.5 / -2.1 dB, the upper -0.13 / -0.07 (the shunted groups load the shared bus); on Play's
    panel; `test_the_balancer_lowers_the_lower_half_only`. `NOVACHORD_KEYS@5` (the file changed;
    tables identical to @4). COMBINATION isn't built: a mechanical lever that sets the other
    controls to 'Percussion' or 'Singing', whose settings the manual doesn't give (only the
    formula notation, p.4: e.g. S 303300 3 5 3 NV).
  - **The swell was the chaos:** the fourth round's pedal ran -10 to +14 dB at up to 50 dB/s,
    mostly making up for notes the transcription missed. `swell_from_recording.py` now holds it
    within +-6 dB (`--max-db`) at 8 dB/s (`--slew-db-s`), a foot's reach and speed. The loudness
    range stays 9.7 dB against the real 7.3: the transcription's note density varies more than
    the player's (pass 1 alone, the pedal still: 14.1 dB).
  - **Speakers swept, linearly** (the drivers at ~60 dB SPL: the change of a speaker is its
    response through the amplifier's ~1.5 ohm source, two in parallel; the room's omni source
    corrected for a cone's power response where asked): the P12R, G12M, Celestion Blue, P8R, the
    parchment cone, and 1930s-style cones on the P12R's moving system (no breakup modes; only the
    modes under 1.1 kHz, 'paper'; heavier voice coils; 10 / 15 in; Fs 50 / 120 Hz). Alone, no
    speaker closes the gap (4.58 -> 4.40 dB rms over third octaves, 100 Hz-8 kHz): the gap
    alternates by third octave, not a speaker's shape.
  - **The registration fitted** (`tab_fit.py`: the control box is linear, so every tab setting's
    response against the rendered one, 4,096 settings x four coil values for the unprinted
    LN2-LN5): DEEP 2, SECOND RESONATOR 3, BRILLIANT 2, FULL 0 (the fourth round's FIRST RESONATOR
    3 left the hole at 1 kHz); the coil barely matters (0.5-1.5 H within 0.25 dB: 1 H stays).
    Rendered (with the calmer swell; `reports/novachord/renders/round5/`): 4.57 -> 3.91 dB.
  - **With a period cone on top** ('paper', the P12R's presence modes gone, a 1.5 mH coil, as a
    filter on the room print): 3.35 dB; with a camera's low cut too (150 Hz, second order): 2.77
    dB. What is left: +4 at 400 Hz, -5 at 630 Hz, +4 at 3.2 kHz, ours -3 at 8 kHz.
  - Listening set (`reports/novachord/renders/round5/listen/`, -26 LUFS): `0_real_youtube`,
    `1_round4_transcribed`, `2_round5_swell_and_tabs` (rendered), `3_round5_period_cone`,
    `4_round5_period_cone_camera_lowcut`, `5_round5_period_cone_radiating` (3-5 filters on 2's
    room print). A speaker the user prefers becomes a component (a FIELD12 version) and a render.
  - **Live** (the user's question): the live tier plays every panel control, the swell (the mod
    wheel) and the wear; the amplifier and speakers would be a fixed filter (the Suitcase's "Hear
    the speakers" pattern: at this level the 2A3s barely work) and the room a convolution, both
    generated from the offline reference and tested against a take rendered both ways. After the
    offline sound is settled.
- **Sixth round (2026-11-28/29): the tone matched first, then explained.** The user: round 4 still
  the best (its mid-range resonance), wanted darker and a fuller low end; the speaker and
  registration of the fifth round flattened the resonance. Previews as filters on round 4's
  prints (scratchpad `r5/`; `reports/novachord/renders/round6/listen/`), the user's picks:
  - **Measured on the song's first note** (E5 alone, then over F#3 + D4; the user's suggestion):
    the real E5 is strong through h3 then falls 17 dB from 2.0 to 2.6 kHz; its F#3 and D4 are
    almost pure (h2-h5 10-33 dB down); ours richer, and the video room's scene added +8-12 dB
    lumps (F#3's h2 at 370 Hz +11.6). Across the song the real's long-term spectrum has a
    resonance centred near 1 kHz, 10-12 dB over its 400-600 Hz and 10-18 dB over 1.5-4 kHz.
  - **A matched EQ** (`match_eq.py`: the real's long-term spectrum over ours) on the console
    render, no room, had the right mid-range ("6"); with the video room's reflections 6 dB down
    under its direct sound ("8": the camera nearer, a drier room) the user's best.
  - **The EQ explained by the tone stack** (`formant_fit.py`: the control box is linear; tabs and
    each resonator's coil fitted to the 1/12-octave EQ): DEEP 3, FIRST RESONATOR 3, SECOND
    RESONATOR 3, FULL 2 (MELLOW), the coils LN5 0.78 H (~708 Hz) and LN4 1.45 H (~871 Hz): 5.1 ->
    3.9 dB rms; with a third-octave residual EQ ("13") the user's pick. Two resonators near each
    other are the instrument's formants: each note's harmonics land on them differently (the
    user heard 'ah' and 'ay' vowels from note to note in the real).
  - **The shimmer:** each harmonic's level swings 6-15 dB p-p with the vibrato in the real (3 dB
    at our console, 4-10 with a room; `shimmer.py`). Not the live tier: on E5 the reference and
    the live tier swing alike (0.7 / 1.4 / 2.8 ... 7.5 dB, h1-h12). The real's vibrato is deeper
    (17.3 c p-p against our console's 13.5, `analyze.vibrato`) and its room rougher.
  - **The onset sizzle:** the real's first 60 ms carry 1.5 dB more 4-12 kHz than the sustain;
    ours none (key contacts closing, tarnished, are the likely source; not built).
  - **Built:** each resonator's own coil (`ln_r1_h` 0.78, `ln_r2_h` 1.45 fitted, `ln_r3_h` 1.0;
    `ln_h` BRILLIANT's), the oscillators' cathode winding 0.15 -> 0.095 of the upper winding's
    turns (A6 21 -> 27 c p-p on the reference; the mean pitch +0.5 c, the trims kept),
    `NOVACHORD_KEYS@6`. Rendered (`reports/novachord/renders/round7/`: round 4's performance and
    swell, the fitted registration, the room as "8", the residual EQ as "13"): the console's
    vibrato 17.8 c (the real 17.3), AM 1.7 dB (the real 2.5); E5's top within a few dB; D4's h3
    (881 Hz) on the 871 Hz resonance 16 dB over the real's.
- **Open:** the user listens. Then, if still too clean: the power pack (Fig. 23) as a circuit
  (ripple on the keying buses modulating every held key), aged parts' excess noise, the
  dividers' jitter (their tables are locked), the vibrato's depth (gap 3), the instrument's
  level (gap 4: louder, the amplifier and its fields would work), the playing (a swell pedal
  ridden as players did; the MIDI has none).

## Status: NV4 and NV5 (2026-11-07, second session)

The user's call for this session: leave the gaps open (Fig. 18's CN3, the vibrato's depth,
the unprinted coils and transformers), infer and mark provisional, move on to real time and
the app. Later the same session: **AMP off live; the amplifier and speakers as a post render**
(they don't fit in real time).

**NV4, the live tier: built, its done-when met (AMP off).**
- **The architecture as built** (it deviates from the plan's below in one place: the
  oscillators are compiled too, measured reasons follow):
  - circuitsim's **keys medium** (`crates/circuitsim/src/novachord.rs`, IR element
    `nova_keys`, part `nova_keys` in both builders, the component `NOVACHORD_KEYS@1` of kind
    `nova_keys`, compiled by `varimu/novachord/compile.py` via
    `scripts/compile_novachord_keys.py [--check]`) holds the 12 oscillators, 60 dividers and
    72 keys:
    - **keys, literally:** per key the grid network, the 6W7-G (the circuit's own Koren model
      with its grid current and capacitances; its E1^Ex tabulated, `ControlTube`, within 1e-7
      of the exact law), the cathode and the playing key's springs and charge stores, read off
      the reference's IR; trapezoidal per sample (backward Euler after a spring moves), Newton
      on grid and cathode. Sleeping keys (up, cut off, settled within 50 mV) cost nothing; a
      key wakes from its grid network's periodic steady state at its oscillator's phase
      (`Steady`, computed per key and MELLOW at load). ~0.25 us a sounding key a sample.
    - **dividers as locked waveforms:** each divider's cathode over 32 cycles of its
      oscillator, recorded from the reference (every key up, vibrato off, draft); a frame
      strays at most 0.1 V rms from its table (waveforms 18-26 V p-p): all 60 lock.
    - **oscillators as compiled phases:** each a phase advanced at the frequency its vibrato
      triode's grid gives: the reference oscillator (with its first divider and top key's grid
      on it) swept with its reed line held at DC, per vibrato switch state (NORMAL spans
      19-34 cents over the line's swing, F6 to E7; SMALL 5-10). Its tap (the top octave's
      grid drive) a table over a cycle. The reeds, the vibrato's bias network and each
      oscillator's grid network (RN14, RN16, CN10 to ground) stay in the circuit; the medium
      senses the grids.
  - the medium drives each plate lead's current through a `G` part; it senses the buses, the
    + rail, the cut-off taps and the plate leads (the chord sag) a sample late.
  - `config/circuits/novachord_live.yaml`, GENERATED by `make_novachord.py` (`build_live`):
    the keys medium, the control box, preamplifier and amplifier, the keying network, the
    rails, the reeds; partition `make_novachord.live_partition()` (three parts).
  - **Why the oscillators went into the medium too:** each tube LC oscillator costs 0.13x
    real time alone (0.29x a pair, trapezoidal; 0.27x with TR-BDF2), and six pairs on their
    own threads synchronised every sample ran 0.56x clean, 0.94x with the rest of the
    instrument: over budget before a key sounds. Without them the whole runs 0.74x
    (`load_profile`, AMP off).
- **Reference change:** the attack switch's bus source `r_bus_ohm` 10k -> 100 ohm
  (provisional either way): SM2 p.16's table reads the buses on the working instrument, the
  keys' load (~32k between A and C) included; 10k moved them ~20%.
- **Agreement with the reference** (`scripts/novachord_live_check.py` ->
  `reports/novachord/live_check.json`; draft, AMP off, the live tier as the app plays it):


  | scenario | envelope max / rms | bands max / rms | level | B+ |
  |---|---|---|---|---|
  | chord, ATTACK 4 (5 notes) | 1.03 / 0.45 dB | 2.81 / 0.81 dB | -0.28 dB | 253.78 = 253.78 V |
  | percussive, ATTACK 1 | 1.27 / 0.67 dB | 5.18 / 1.61 dB | +0.49 dB | 257.07 vs 257.08 V |
  | strings, ATTACK 7 | 1.65 / 0.87 dB | 2.58 / 0.90 dB | -0.07 dB | equal |
  | vibrato, A6, NORMAL | 0.65 / 0.51 dB | 2.80 / 1.47 dB | +0.51 dB | equal |

  The vibrato on A6: mean +6.6 cents live against +7.4 in the reference, depth 20.6 against
  20.3 cents peak to peak, rate 7.07 Hz both. **The stated bound:** envelopes within 1.7 dB
  (0.9 dB rms), levels within 0.5 dB, B+ within 0.01 V, the vibrato's mean within 0.8 cents
  and its depth within 0.3; third-octave bands within 2.8 dB except where two notes'
  partials nearly coincide (E4 x 2 against A3 x 3, 659 / 660 Hz: up to 5.2 dB, a beat whose
  phase is the dividers' power-up, which no two runs share). The reference ran 61-83x slower
  than real time, the live tier 0.48-0.61x (one-shot, start-up included).
- **MIDI takes:** a take recorded through the real player replays offline bit for bit
  (`examples/take_replay.rs --device novachord`: 0 of 240,480 samples differ). Rendered at
  production with AMP on (the post render): 144x slower than real time, settling included.
- **Live load** (`examples/play.rs --mute`, AMP off, draft-2x, the trapezoidal rule:
  `panel::Device::method`, new): N keys held and N more struck every 2 s (`--hold-bass N
  --restrike 2`): 8 + 8 load 74-81% (worst block 129%), 0 dropouts; 10 + 10 79-81%, 0
  dropouts; 12 + 12 85-89%, 0 dropouts (the edge); 16 + 16 106-118%, dropouts; every key with
  the pedal down 4.8x. **The most that sound live: ~24 keys** (20 with margin). The stream
  starts in 0.8 s.
- **AMP on live** runs 1.2-1.5x (the box with the amplifier 0.62x alone, half of it the two
  speakers' 40 states): off by default in `novachord_live.yaml`; a take renders with it on.
- **Engine fix on the way:** circuitsim's triode tables are skipped for a tube whose table
  would pass 200,000 points (`TriodeTable::fits`): the provisional `56@1` has Kp 1.08e7 (a
  degenerate fit), ~1e8 points, 20 s and gigabytes at every stream start. The 56 itself is
  unchanged (a refit is the user's call: option below).

**NV5, in the app: built; open: the user plays it.**
- The device `novachord` (Play's Instruments; `--device novachord`): ATTACK, DEEP, the three
  resonators, BRILLIANT, FULL, BRIGHT-MELLOW, NORMAL / SMALL vibrato, VOLUME, the expression
  condenser (now a control, 25-500 pF, both circuits) on the mod wheel reversed
  (`panel::WHEEL_REVERSED`: less capacitance is louder), AMP; keys as note events, the
  sustain pedal (CC 64) lifting every key's spring 1. MELLOW and the vibrato switches change
  in place (no restart).
- MIDI takes: recorded, played through the device and rendered behind as the Rhodes' are (the
  keys medium takes the takes' note events); no proxy (none was built: the device plays live).

**Open after this session:**
1. The user listens and plays it.
2. The 56's degenerate fit (Kp 1.1e7): refit with Kp bounded (the 2A3's is 20, the 6J5-G's
   112), which moves the reference's amplifier: the user's call.
3. AMP on live: the two speakers as one part (a `parallel: 2` option for the speaker macro,
   as `series` was added for the Suitcase) would halve their states; or play the line and
   render the amplifier.
4. More keys: the keys medium runs on the first part's thread; split it over a worker
   thread (or two media) for chords past ~24 keys.
5. A proxy for MIDI takes (the plan's NV5 "proxy or device").
6. The vibrato is checked on A6 only; the oscillators' amplitude doesn't move with the
   vibrato in the live tier.

## Status: NV0-NV3 (2026-11-07, first session)

Built in one session with the user away ("build as much of this as you can ... build things
provisionally, and give me a list ... of all the gaps"). **NV0-NV3 are built, offline**. The
gaps are at the end of this section and in `data/schematics/hammond_novachord/README.md`.

**NV0, sources: done.** Hammond's *The Novachord: a manual for the service technician* (2nd
ed.) is on archive.org with every schematic (Figs. 13-24): the oscillator, the divider and
control circuits, the playing key with the attack switch's voltage table, the control box,
the preamplifier, the power amplifier and the supply. The README lists each block's source or
provisional status. Corrections to the plan's text above: the dividers are not monostables
but tripped non-oscillating pentodes; the preamplifier is a 6J7-G and a 6J5-G (not 2 x 6J7);
the power amplifier's input pair is two 56s; US 2,254,284 is the Solovox.

**NV1, one note: done.**
- Tubes fitted to RCA's sheets: `6C8G@1` (plate curves digitized), `6W7G@1` (class-A1
  figures, cutoff, the 6J7's triode connection), `6J5G@1`, `56@1` (provisional figures),
  `2A3@1`.
- A new device kind, **`contact`** (`varimu/devices/contact.py`, circuitsim
  `devices/contact.rs`, SPICE subcircuit, both builders): a switch contact worked by a control
  voltage, pins (a, b, c, ref). Make and break versions: `KEY_CONTACT@1`, `KEY_BREAK@1`.
- `config/circuits/novachord_note.yaml` (note A: the oscillator, five dividers, six keys on
  control inputs) is generated by `scripts/make_novachord.py`.
- Measured (`tests/test_novachord.py`): each divider idles at the manual's 0.2 mA; the
  dividers divide 1760 / 880 / 440 / 220 / 110 / 55 Hz; their plates draw the manual's
  sawtooth. The ATTACK positions shape as described: 1 percussive (13 mV then dying away), 4
  held, 7 swelling over a second; a released key dies in ~0.1 s.
- The control tube's output is "a series of steep peaks" (US 2,126,682): harmonics within
  1 dB to the 5th; the sub-octave is -50 dB.
- Cost: 7x slower than real time at draft (the one-note circuit), ~25x at production.

**NV2, the bank: done (provisional reeds).**
- All twelve chains. `scripts/novachord_trim.py` runs the manual's adjustments:
  - each oscillator tuned by its coil (the movable core), to 0.0 cents;
  - CN31 set so NORMAL vibrato keeps the mean pitch (p.21);
  - each divider's RN13 swept over the table and set at the middle of its range of correct
    division (pp.20-21). All 60 dividers divide over a clear range; the trims are in
    `config/novachord_trims.yaml`.
- The six reeds are mechanical analogues: the mass a capacitor, the spring an inductor, the
  coil's pull a `G` (a new part, a VCCS, in both builders). Their contacts are
  `REED_CONTACT@1` / `REED_DRIVE@1`. Each is driven by its middle contact through the coil's
  L / R lag and started by the STARTER lever (a force held at the DC point, released). The
  rates are 6.5-7.5 Hz (provisional).
- The vibrato (note A, `study.json`): the reed runs at 7.02 Hz with a 0.42 mm swing. Peak
  to peak: NORMAL 21.2 c, SMALL 1.7 c, both 2.1 c. Mean pitch: NORMAL +8.8 c (+8 to +15 c
  over the octave), SMALL -6.3 c, both +0.4 c. CN31 sits at its printed minimum, CN17 at its
  maximum, and NORMAL still plays sharp (gap 3).
- The tuning spread between notes is 0 (nominal parts: tuned exactly).

**NV3, the whole instrument: built.** `config/circuits/novachord.yaml` (generated):
- 72 keys as 0 / 1 switch controls working rheostat contacts, updated in place at each key
  event: no control inputs, no device ports; the same output as the contact devices;
- the control box (per-group high-passes, the tone stack, VOLUME);
- the preamplifier with the expression condenser, with the control tubes' B+ through its 100k;
- the power amplifier: two 56s, four 2A3s, a provisional output transformer `NOVACHORD_OT@1`
  into two P12R stand-ins in the console's cabinet; `out` is the pressure 1 m in front. AMP 0
  leaves the amplifier out and gives the 500 ohm line.

Rendered by `scripts/novachord_render.py (--midi F | --demo)`: a stream updated at each key
event, partitioned (the oscillators and dividers in three parts of four notes, the keys and
amplifiers in the main part, the rails last). The pre-flight checks pass, and the Rust builder
agrees bit for bit. Measured (`scripts/novachord_study.py`, `reports/novachord/study.json`, draft):
- **chord sag:** the control tubes' B+ falls from 260 V to 257.8 / 249.1 / 238.2 / 216.9 V
  with 1 / 5 / 10 / 20 keys held (~2.2 V a key through the preamplifier's 100k). The level
  grows as the square root of the number of notes (0.026 / 0.060 / 0.085 / 0.143 V rms at the
  line), so the sag barely moves the loudness: pentode control tubes hardly feel their B+.
- **speed** (draft, the machine otherwise idle): the whole instrument runs 51-100x slower
  than real time with AMP off, ~170x with the amplifier and speakers in (the speakers' states
  in the main part). Offline only: the live tier is NV4.
- **demo** (`novachord_render.py --demo --set attack=7 normal_vibrato=1 amp=0|1`): a 14 s
  string pad (four chords, a melody on top) at `reports/novachord/renders/demo_strings_line.wav`
  (the 500 ohm line, peak -6 dBFS of 1 V; 51x slower than real time at draft) and
  `demo_strings_console.wav` (the console's pressure at 1 m, peak 0.19 Pa; 170x). Each chord
  swells over ~1 s and releases cleanly.
- **open:** the user listens.

**Gaps for the user** (all provisional now; details in the sources README):
1. Fig. 18's CN3 is printed ".009 TO .018". The lowest divider divides only near ten times
   that (.09-.18), where Fig. 16's trend lands: a misprint, or my 6W7-G at +70 V plate?
2. The dividers' RN13s centre at 0.7-1.7 MEG (the manual: 1.7-2.5). The model's dividers
   idle at the manual's 0.2 mA but at ~3.3 V of bias (the manual: "about 6 volts"). The
   6W7-G's cutoff comes from RCA's sheet; a measured tube or the 6J7's curves would refine it.
3. The vibrato. No source gives its depth. It follows the tank's swing, which is set by the
   cathode winding's unprinted turns: 0.15 of the upper winding, after the manual's "little
   feedback voltage" (0.375, as drawn, gave 2.8 c).
   - SMALL's first pole is ambiguous on Fig. 15. Read as shorting RN35 at OFF, NORMAL varies
     more than SMALL (p.3), but NORMAL and SMALL together don't "increase the effect".
     Read the other way they do, but NORMAL falls to 2 c, under SMALL.
   - NORMAL's mean pitch can't be compensated within CN31's printed range: +8 to +15 c sharp.
   - A restorer's measured depth, or Fig. 14's earlier capacitor vibrato, would settle it.
4. The tuning coils, LN2-LN5 (the resonators: 1 H each assumed, ~620 / 1050 / 1780 Hz), the
   tone controls' resistors, the attack switch's strings, the expression condenser's range,
   the preamplifier's transformer (its ratio sets the level into the power amplifier: the
   whole instrument is quiet, ~66 dB SPL at 1 m for a chord), the power amplifier's supply,
   transformer and speakers.
5. A restorer's measurements (Phil Cirocco's pages, discretesynthesizers.com; not read) could
   settle 1-4.

## Why divide-down, and why the Novachord

A pad needs many notes held at once. The project's per-voice tube designs can't do that
live: one tube_synth voice is ~62% load, and tube_synth_poly's four voices are rendered
offline (MIDI_TAKES_PLAN.md).

A divide-down instrument works differently:

- **Shared sources:** twelve top-octave oscillators run all the time, and divider chains
  make every lower octave.
- **Per-key gating:** each key only gates its own already-running pitch through its own
  envelope.

So the cost sits in shared parts. A key that isn't sounding costs nothing once its gate is
cut off. Every string machine since (Solina, ARP String Ensemble, Polymoog) is built this
way.

The **Hammond Novachord** (1938-42, 1,069 built) is the tube original:

- 72 keys, fully polyphonic.
- About 163 tubes and over 1,000 capacitors.
- Its slow attack setting is the one the restorers single out for strings.
- It is on Vera Lynn's "We'll Meet Again" (1939), the *Gone with the Wind* entr'acte,
  *Rebecca*, *High Noon* and *The Twilight Zone*.

TUBE_SYNTH_PLAN.md already lists it as history to learn from, and tube_synth's envelope
already borrows its keying. SYNTH_IDEAS #10 (dividers), #21 (formant banks) and #22
(paraphony on one supply) are this instrument's ideas in tube_synth form.

## What is known about it (2026-11-05, web sources; values are the gap)

**Signal path,** from the service manual's "Scheme of Operation" excerpt (Hammond, *The
Novachord: a manual for the service technician*, 2nd ed.; web:
https://oldtech.com/synth/HammondNovaC1.html):

- **Oscillators:** 12 oscillators, **6C8-G**, at the top octave (F to E).
  - Wikipedia: L-C tuned, with the inductors' cores mounted on flat springs.
  - Cirocco: each top-octave compartment holds a transformer with an adjustable core
    (fine tuning), a tube and a coarse-tuning capacitor.
- **Dividers:** 60 frequency dividers, **6W7-G**, cascaded so that each stage is an
  octave below the one before.
  - The manual calls them "non-linear amplifiers".
  - Wikipedia: vacuum-tube monostables, one tetrode per lower note.
  - The circuit itself is still to be found.
- **Control tubes:** 72, **6W7-G**, one per key. Each is a valve that passes its
  oscillator's or divider's signal only while the key is down.
- **Envelope:**
  - A seven-position ATTACK switch varies the operating voltage applied to all the key
    circuits.
  - Times are fixed and only levels change (Cirocco).
  - Setting 1 is percussive, 3 is like an ADSR, 4 is organ-like, 7 is for strings.
  - SUSTAIN pedals remove the control tubes' cut-off bias: one pedal for the lower 36
    keys, two duplicate pedals for the whole keyboard.
  - A modern recreation (Look Mum No Computer forum, after "the original Novachord
    circuit"; web: https://lookmumnocomputer.discourse.group/t/diy-hammond-novachord/5353)
    keys a 6J6 through two capacitors (C4, C5) between references at 0 and -100 V. At
    fast attack C4 jumps to about half of C5's voltage, then decays. At slow attack the
    two join and rise slowly. This is a guide, not the original's values.
- **Per-note filters:** 60 passive band-passes, one per divider compartment. A BRIGHT /
  MELLOW switch adds capacitors into the control tube circuits of every key except the
  lowest 18.
- **Tone controls** (in the control box, all keys, in parallel):
  - DEEP TONE (low-pass), FIRST / SECOND / THIRD RESONATOR (tuned circuits), BRILLIANT
    TONE (high-pass) and FULL TONE (flat).
  - Each has three loudness positions plus off; with all six off it is silent.
  - Cirocco counts 5 passive resonators and an 18-channel passive mixer.
- **Keyboard balance:** BALANCER shunts resistors across the lower half's outputs.
- **Vibrato:** six reeds, about 7 Hz each and each slightly different. Each works on a
  pair of adjacent oscillators, through three 12-pole switches.
  - NORMAL and SMALL can be combined.
  - A STARTER lever sets the reeds going; they are then kept going electrically.
  - Wikipedia's spring-mounted inductor cores suggest the reeds move the oscillators'
    cores. Unconfirmed: reading the circuit settles it.
- **Output stage:**
  - Preamp: 2 x 6J7. The expression pedal is a variable capacitor in this stage.
  - Power amp: 7 tubes, four **2A3** in parallel push-pull, into two 12-inch speakers.
  - Supply: 10 tubes.
- **Character** (Hollow Sun's sampled unit; web:
  https://hollowsun.com/hs2/products/novachord/index.htm): "grain and wheeziness",
  hum, low-end rumble, background noise, "subtle tuning differences and timbral and
  envelope variations" between notes. The polyphonic vibrato is heard as "a rich
  ensemble effect".

**Sources to find (NV0):**

- **The service manual** (print, 2nd edition; a GroupDIY request went unanswered:
  https://groupdiy.com/threads/looking-for-hammond-novachord-service-manual.40260).
- **The schematics.**
- **The patents:** the Smithsonian's record lists Laurens Hammond's US 2,126,464 and
  US 2,126,682 (1938; web: https://si.edu/object/novachord:nmah_606057). Hanert's
  US 2,254,284 and the Hammond / Hanert application Ser. No. 387,113 (1941) may cover the
  divider and keying.
- **Phil Cirocco's restoration** (web: https://discretesynthesizers.com/nova/intro.htm,
  `generator.htm`).
- **Tube data:** RCA's sheets for the 6C8-G, 6W7-G, 6J7 and 2A3.

Walled sources go to the user, each URL alone in a code block (memory: "user fetches
walled sources"). Until the circuit values are found, they are provisional with sources,
as Hard rules require.

## The ensemble (the user delegated the choice)

**Decision: the Novachord's own six-reed vibrato is the ensemble.**

Strings need slow, decorrelated pitch motion between notes; that is what a section of
players sounds like. The Novachord gets it from six reeds at slightly different rates on
different oscillator pairs. Notes a semitone apart move independently, and a chord shimmers.
That is the Solina's ensemble without a delay line. It is "as built" and cheap, because it
modulates only the 12 masters and the dividers follow.

**If it isn't lush enough (NV6),** the deviations in order:

1. **The Hammond scanner chorus** (same maker, late 1940s): a lumped LC delay line (9-25
   sections by model) read by a motor-driven 16-way capacitive scanner. Chorus mixes the
   scanned output with the dry signal.
   - Sources: web: https://www.b3world.com/hammond-technical-information-02.html,
     https://stefanv.com/electronics/hammond_vibrato_mod.html.
   - It runs as a medium beside the netlist, like the plate. As DK states its LC sections
     would cost with their square (the 5E3 speaker lesson).
2. **A saturable-reactor delay line** (invented): the same ladder with reactor inductors.
   DC on the control windings sets the delay: a tube-era BBD driven Solina-style by two
   lamp LFOs (~0.6 and ~6 Hz) in three phases.
3. **A multi-head tape loop** on the delay track's transport.

## The architecture: two tiers from one circuit

**Production (the reference)** is the literal instrument as one netlist, rendered offline:

- 12 masters with their reeds, 60 dividers, 72 control tubes and their envelopes.
- Band-passes, tone controls, preamp, 2A3 amp, speakers, and the 10-tube supply.

It is partitioned per octave column or per key group (circuitsim's N-part partitions), and
shares one supply. It is what the live tier is checked against. Its speed is unknown:
measure it in NV3.

**Live** follows the Rhodes precedent (RH3: 73 keys ringing at 80-84% load).

- **The masters, the reeds, the shared output stage and the supply** run in circuitsim.
- **The 72 keys run as a compiled medium:**
  - Each key's divider output, band-pass, control tube and envelope are generated from
    the reference circuit.
  - The control tube's gain law and its distortion are tabulated.
  - The linear filters become small per-key IIRs.
  - The envelope capacitors are the state.
- **Media cost:** a key sleeps when cut off, so the medium's cost goes with the keys
  sounding, on worker threads.
- **Coupling:** the medium senses the supply node a sample late (the tape's precedent for
  sensing across a cut), so a big chord's load still sags the rails.
- **The dividers:** each locks to the octave above. Two candidates for live:
  - event kernels triggered by the master's crossings (the thyratron K technique);
  - a locked waveform per divider, compiled from the reference with its shape following
    the supply.

  Measure both against the literal dividers.

**The organic coupling** (memory: "most organic first"): one supply for the bank, the
keyers and the amp. A held chord loads B+ and pulls the bank's pitch and level a little.
Measure it in NV3; nothing hides it.

## Milestones

### NV0: sources

- **Work:** find the manual, the schematics and the patents. Digitize RCA's sheets for
  the 6C8-G, 6W7-G, 6J7 and 2A3. Record what is printed and what stays provisional, in
  `data/schematics/hammond_novachord/README.md`.
- **Done when** that README lists every block's source or provisional status.

### NV1: one note, offline, literal

- **Work:**
  - New device files `6C8G@1` (twin triode) and `6W7G@1` (Koren pentode), each fitted to
    its sheet.
  - One master oscillator, one divider stage, a band-pass, a control tube and the envelope
    with the ATTACK switch.
- **Done when:**
  - it idles at the drawing's voltages;
  - the divider locks over the master's range and supply tolerance;
  - the attack settings match the manual's descriptions (1 percussive ... 7 strings);
  - its cost per step is measured.

### NV2: the bank

- **Work:**
  - Twelve masters and five divider octaves.
  - The reeds: a cantilever reed driven and sustained electromagnetically, moving an
    inductor core. Its L(x) could come from the component editor's FEM (C2).
  - The STARTER lever.
- **Done when:**
  - all 72 pitches lock;
  - the reeds' rates and depths are measured against the sources;
  - the pitch spread between notes is measured.

### NV3: the whole instrument, rendered

- **Work:**
  - The tone controls and resonators, the BALANCER, BRIGHT / MELLOW and the sustain
    pedals.
  - The preamp with the expression capacitor, the 2A3 amp and the two 12-inch speakers
    (the speaker kind, C3).
  - The supply.
  - `config/circuits/novachord.yaml`; `scripts/novachord_render.py --midi F`.
- **Done when:**
  - it idles at the drawing's voltages;
  - production speed is measured;
  - chord sag is measured (1 to 20 keys);
  - the user hears a string pad and a percussive setting.

### NV4: the live tier

- **Work:** the per-key medium compiled from NV3's circuit (a component, like
  `MK1_HARP@1`) and the divider candidates.
- **Done when:**
  - the live tier is within a stated bound of production on chords and envelopes;
  - its load is measured with `examples/play.rs` (all keys held, the pedal down, chords
    re-struck);
  - at least 8 keys sound live without dropouts, and the most that do is reported.

### NV5: in the app

- **Work:** the device `novachord` with its panel (ATTACK, the six tone tabs, VIBRATO,
  BALANCER, BRIGHT / MELLOW, VOLUME), the expression and sustain pedals on MIDI, and MIDI
  takes (MIDI_TAKES_PLAN.md: proxy or device, renders behind).
- **Done when** the user plays it.

### NV6: deviations, after listening

- **Work:** the ensemble options above; the plate or EMT 240 as a chain end; three
  speakers in a Room-view room for width.

### NV7: bending

Memory: "realistic first, then bend". Out-of-range values as panel controls:

- a reed's depth and rate spread;
- the supply's stiffness (more chord sag);
- heater drift on the masters (B6);
- the dividers' lock margin, so a stage slips an octave.

## Open (the user's, when picked up)

- If no schematic is found, a provisional instrument from the manual's description plus
  period practice (as the Victorian synth plans), or wait?
- The live tier's divider technique (NV4's measurement decides; options to the user).
- How far into NV6 to go: the scanner chorus is the first candidate.
