# Violin: handoff for the next sessions

Written 2026-11-30 at the end of the fifth violin session; "The work" rewritten at the end of the
twenty-fourth (the user's slide picks, the slide's burst closed, stale takes re-rendered). Read this whole file, then
`docs/VIOLIN_PLAN.md` (VN1-VN4, "Repertoire", "Gaps", "Status"), then the repo's `CLAUDE.md`.

## Where things are

- **Worktree:** `d:\Claude Code Projects\VST-Experiments-violin`, branch `violin`. A separate
  session works on `main` in `d:\Claude Code Projects\VST Experiments`: don't touch it.
- **Nothing from sessions 2-5 is committed.** About 796 files in the worktree differ from git
  only by line endings (an earlier CRLF fix); never commit those. Commit only the violin files
  (`varimu/violin/`, `scripts/violin_*.py`, `tests/test_violin*.py`, `docs/VIOLIN_PLAN.md`,
  `docs/VIOLIN_HANDOFF.md`, `config/violin/`), and only after asking the user.
- **Code:** offline Python, `varimu/violin/` (outside the render cache key):
  - `fd.py`: Bilbao FD stiff strings (`DECAY_NEPERS` 3 ln 10 since the eighth session: the T60s
    were half their sources' before);
  - `engine.py`: per-sample loop with the bow, fingers, implicit bridge, optional torsion, and
    `BowModel` (ribbon points, compliant hair, thermal friction, per-point rosin noise);
  - `thermal.py`: Woodhouse 2003's thermal friction (disc kernel on two half-spaces, W03 Fig. 3
    law, `LAW` "w03");
  - `body.py` / `body_fit.py` / `cnsm.py`: the Stoppani body fitted to the CNSM admittance, and
    the radiation law fitted to its recordings through the bow's own corner rounding;
  - `player.py`: key events to bow and hand controls (positions, shifts, vibrato, the measured
    bow wander, intonation, bite, rosin noise, `strokes=` = slurs as bow strokes,
    `force_scale=` an option);
  - `violin.py`: sourced values; `BOW = "full"`; `perform` defaults natural + vibrato;
  - `reference.py`: the Iowa MIS violin;
  - `playback.py`: takes at a fixed level (0 dBFS = 2 Pa at 1 m), never normalized.
- **Data:** the CNSM zip (admittances, 236 scale recordings, bow motion capture) is at
  `real instrument samples/violin-zenodo/dataset.zip`. The Iowa MIS violin (arco only, no
  vibrato) is in `real instrument samples/Iowa MIS violin/`.
- **Scripts:**
  - `violin_listen.py` -> `reports/violin/listen/`;
  - `violin_meditation.py` -> `reports/violin/repertoire/`;
  - `violin_schelleng.py` (`--protocol s08 --bow full`);
  - `violin_attacks.py`;
  - `violin_radiation_fit.py` (`--bridge full`);
  - `violin_body_fit.py`;
  - `violin_soft.py` (`palette`, `attacks`, `compare`: soft playing against Schoonderwaldt's
    thesis and Iowa);
  - `violin_anchor.py` (`bowing`: the CNSM motion capture's bow speed / distance / v / beta per
    excerpt; `spectra`: CNSM scales vs Iowa per dynamic; `ladder`: held notes per string and
    dynamic vs Iowa's, spectra and levels).
- **Radiation fit:** `violin_radiation_fit.py` fits through each note's own bridge force (35
  notes from keys, cached in `cache/violin/bridge_notes_*.json`) at the CNSM scales' dynamic, f
  (`ANCHOR_VELOCITY` 0.7); `--rounding mean` is the old single rounding, `--out DIR` a study.
- **Tests:** `tests/test_violin_{engine,body,variation,contact,soft,anchor,pizz,finger,phrasing,articulations,timbre,sympathy,chords,spiccato,stick,hair,expression,vibrato_rules,timing_rules,fingering}.py`,
  143 pass (~4-12 min while another session's jobs share the CPU).
- **Session 24 (the user's slide picks, the slide's burst):** `violin_meditation.PORTS` (Elman's eight places, the user's pick,
  the score's default; `piece(ports=False)` the bare score for the fingering studies; the take's JSON `score_ports`);
  `scripts/violin_glide_flare.py portamento [--takes STEM ...]` (`changes`: at each leap between connected notes the
  harmonic-sum glide, a slide >= 60 ms 25-75 %, the HF excess over it; the CNSM soloist's Glazunov / Sibelius by default) ->
  `reports/violin/glide_flare/portamento_{reference,takes}.json`. The double stops', spiccato and pizz takes re-rendered (old in
  each folder's `before_s24/`). Tests 2 more in `tests/test_violin_fingering.py`. After the commit: `scripts/violin_bow_place.py
  cnsm` (the soloist's level / brightness against his place on the hair, his bow changes at frog and tip) ->
  `reports/violin/bow_place/cnsm.json`; `violin.RIBBON_POINTS` / `VERTICAL_C` (study options, off); `violin_meditation.py` /
  `violin_air.py` defaults: `--timing-rules elman_1919`, `--bowing plan` (`TIMING_RULES`, `TIMING_NOISE`, `BOWING_PLAN`;
  the Méditation's bars 3-21); Schoonderwaldt's thesis cached in `cache/violin/sources/schoonderwaldt/`.
- **Session 23 (slides from the score, the G5 flare, bar 20, the divided slur):** the score's `port` / `noport` marks and
  `Piece.slides` passages (`score.with_marks`, `Schedule.slides`); `fingering.wants_slide` / `can_slide` (the hand moving
  the interval's way) / `repair` / `greedy` (the note-by-note fingering read from a first pass of `perform` and repaired
  around each `port` note; `FORCE_SLIDE`, `PORT_TRAVEL`, `REPAIR_MAX_BASE`) / `slide_table`; `violin_meditation.py` /
  `violin_air.py --slides style|all|none --slide BAR:N|elman --no-slide BAR:N` (`SLIDE_SETS`, each take's JSON `slides`, the
  log's `slide bar B:N` lines); `scripts/violin_glide_flare.py reference | take STEM | probe [--set K=V,...] [--widths]` ->
  `reports/violin/glide_flare/`; `timing_rules.predict` takes the larger of the rall. and the final ritardando;
  `bowing.divide_slurs` (`DIVIDE_NEED`) and `INNER_DOWNBEAT` (`Stroke.inner_downbeat`), the take's JSON `divided_slurs`.
  Takes `reports/violin/slides/` (README the listening guide).
- **Session 22 (VN5c fingering and slides, VN5d bowing):** `player.finger_of`'s table a violinist's (a major third above the
  first finger is the 3rd: bar 5's quintuplet 3 4 3 2 3) and `TETRA` (the resting fingers) on its frame, the radiation refit for
  it (x 6.374 ^0.731, held-out Iowa 4.87 dB); `varimu/violin/fingering.py` (a Viterbi over string, position and finger per
  phrase, `Style` weights, `plan`, `for_schedule`, `is_slide`; styles in `config/violin/fingering.json`: `cnsm_soloist` fitted on
  the soloist's strings, `elman_1919` the same with Elman's slides), `player.perform(fingering=, slides=, bow_dirs=)`
  (`SLIDE_S` 0.24, `SLIDE_LEAD`, `SLIDE_MAX_PREV`; `Plan.slides`), `varimu/violin/bowing.py` (the direction plan),
  `scripts/violin_fingering.py cnsm | fit | plan | elman | slides --take` (the soloist's strings from the motion capture's bow
  inclination, the audio 0.18 s behind the markers: `audio_lag_frames`) and `scripts/violin_bowing.py cnsm` (his bow's direction
  and place per note) -> `reports/violin/fingering/`, `reports/violin/bowing/`; `violin_meditation.py` / `violin_air.py
  --fingering STYLE --bowing plan` (options; the default takes unchanged but for the fixes). Two fixes every take has: a shift
  down a string no longer slides into the fingers behind (they lift with the hand), and a note starting softer than the last
  no longer ramps from the louder note's raw level (bar 11's first F#5 burst: `_dynamic_ratios`, `bow_to`). Tests
  `tests/test_violin_fingering.py` (6).
- **Session 21 (VN5b, timing rules):** `varimu/violin/timing_rules.py` (features in their sources' shapes: the KTH rules of
  Friberg 1991, F&S 1999's final ritardando, the phrase arch on phrase and sub-phrase level, a slurred run's body / end,
  rall., louder-is-faster; `fit`, `timing` -> `score.Piece.timing`, `variation` / `onset_variation`), `scripts/violin_rubato.py
  decompose | fit | check TAKE.wav | air TAKE.wav` (Elman's bars 3-14 fitted, 15-21 held out; a take aligned and compared with
  him), `scripts/violin_rubato_cnsm.py align [--method durations|plain] | analyse` (the CNSM soloist's Bach BWV 1004 Allemanda
  and Tchaikovsky Op. 35 bars 23-29, 9 takes each, scores from Mutopia in the ignored `cache/violin/sources/cnsm_scores/`) ->
  `reports/violin/rubato/`; `align.align_durations` (a semi-Markov Viterbi with a soft note-length prior; `align.align`
  unchanged); the styles `config/violin/timing_rules.json` (`elman_1919`, `cnsm_soloist`, `kth_defaults`, each with the
  soloist's measured random part); `violin_meditation.py` / `violin_air.py --timing-rules STYLE [--rubato-amount A]
  [--timing-noise style|white|none]` (an option: the default takes keep the arch); KTH sources in the ignored
  `cache/violin/sources/kth/`. Tests `tests/test_violin_timing_rules.py` (7).
- **Session 20 (VN5a, vibrato rules):** `varimu/violin/vibrato_rules.py` (`note_swing`: a sine per 0.3 s window, unbiased
  from a 0.2 s span; `pitch_curve`: the harmonic sum on a 2 c grid, chosen over the strongest harmonic and YIN; `track_notes`
  / `denoise` / `note_features` for a recording without a score; the forward model `hand_envelope` / `reading_gain`; the rules
  `VibratoStyle` / `target_swing` / `plan` / `stopped_open_notes` / `style`), `scripts/violin_vibrato_rules.py measure [--only
  elman] | survey | fit | check --take WAV ...` -> `reports/violin/vibrato_rules/`, the styles in `config/violin/
  vibrato_rules.json` (`elman_1919` at depth 0.69 the default, `cnsm_soloist`); the second player is the CNSM dataset's
  motion-capture soloist (phase 1, five excerpts, ~26 min). Every repertoire take's vibrato is now the rules'
  (`violin_meditation.VIBRATO_RULES`, `--vibrato rules | sine | elman_1919`, `--style`, `--vibrato-depth`). The Méditation's
  score now runs to bar 21 (bars 15-21 from the scan's page 3, checked on Elman; the default `--bars 3 15` ends with bar 15's
  whole bar), Elman aligned over bars 3-21. `scripts/violin_air.py` (Bach's Air, BWV 1068, violin I, Mutopia 242, CC BY-SA
  3.0; `uv run --with mido`) -> `reports/violin/air/`. Tests `tests/test_violin_vibrato_rules.py` (6).
- **Session 19:** Elman's 1919 Méditation (`real instrument samples/Elman 1919 Meditation/`, Victor 6100, public domain) aligned
  to the score: `varimu/violin/align.py` (harmonic-comb cosine similarity, a left-to-right Viterbi with entry / exit states, the
  tuning's semitone from the score; `pitch_track` / `vibrato`; `glide_track` / `glide_time`), `scripts/violin_elman.py align
  [--plot] | tempo | vibrato | slides [--take WAV]` -> `config/violin/timing/elman_1919.json`, `config/violin/vibrato/elman_1919.json`,
  `reports/violin/elman/`; `score.Piece.timing` / `Piece.vibrato`, `player.perform(vibrato_notes=)` (`VIBRATO_NOTE_*`),
  `violin_meditation.py --timing elman_1919 [--vibrato elman_1919]`; `play` judges a note only while its string holds the bow.
  **Its second round** (the user's listening: "the 8th note is missing or very short"; the vibrato "too intense and constant,
  purely sinusoidal, not a hand rocking", "not during transitions"): bar 4's D6 was the aligner's (the piano's D5 under it filled
  D5's comb; `align.ODD_GAP` / `ODD_W` / `ODD_MAX_HZ`, the octave test: a candidate whose 3rd harmonic is missing loses), now
  0.74 s; the per-note vibrato is Elman's hand, measured cycle by cycle (`violin_elman.py cycles [--take WAV ...]`): nothing
  while the hand shifts, grown in from its arrival, narrowed over the note's last 0.2 s, each cycle's period and swing its own
  (`player.VIBRATO_ARRIVE` / `GROW_S` / `END` / `END_S` / `PERIOD_SD` / `SWING_SD` / `SWING_RHO`, `_vibrato(hand=True)`; the
  default vibrato unchanged bit for bit), its intensity `violin_meditation.py --vibrato-depth F`. Session 19's takes are in
  `reports/violin/repertoire/s19/`.
- **Session 18:** the bow's place glides to a new stop (`player.BOW_X_GLIDE_S` 0.05, `_bow_length`: it jumped up to 1 cm in one
  sample at every note change, the louré's ticks) and the dynamic holds through a rest (`player.DYN_HOLD`); each string pressed by
  its impedance re the A (`player.STRING_FORCE` "z0", the user's call; the radiation refit with it, `config/violin/radiation/
  stoppani.json`); study options, off: `LOURE_LAST_SLOWS`, `REST_TURN_ATTACK`, `SPICC_LAND_SCALE` (`Controls.state_scale`: the
  string's motion scaled at each spiccato landing), `violin.FLIGHT_COOL` (`BowModel.flight_cool`: the contact's heat in flight);
  `--set` takes `violin.BOW=ribbon` (`violin_articulations._apply`) and comma tuples (`violin_meditation.py`, `violin_bach.py`:
  `STRING_FORCE=1,1.5,1,1`).
- **Session 17:** the user's calls adopted in `player.py` (`CROSS_S` 0.22 / `CROSS_LEAD_S` 0.11, `CHORD_BETA_ON` "low",
  `PIZZ_FORCE` x 3, `PORTATO_MIN_SPEED` 0.8, `SPICC_LAG_DEG` -153); `player.CROSS_FIT` (a crossing within the shorter of the two
  notes it joins); `player.place`'s open string under a string mark at any position; `player.sounding_end(..., strokes)` (a
  louré's dotted note sounds, trills and is judged to its end); `player.SPICC_BETA` (a probe, 1 = off);
  `violin_bach.py bariolage3` (bars 17-28, `string_mark` A-E-A-D); `scripts/violin_take_dips.py TAKE.json [...] [--by-string]`
  (any take's odd / even dips).
- **Session 16:** `scripts/violin_bach.py` (Bach's Preludio BWV 1006 from Mutopia's MIDI + slurs; `opening` / `bariolage`,
  `--stroke spicc|detache`, `--set`, `--out`; needs `uv run --with mido`), the score's `sul:G|D|A|E` string mark, flying staccato
  (`bounced_bow`'s `keep_dir`), `violin_spiccato.py take --only fly_4 ric_arp_4`; `violin_pitch.py sweep --variant NAME:SET+SET`
  and `--set thermal.NAME=` (`apply_settings`, also in `violin_schelleng.py --set`), `violin.THERMAL_SPEED_SCALE`; the hair's modes
  (`player.HAIR_NOISE` open loop, `engine.HairWaves` / `violin.HAIR_WAVES` closed loop, both off); `scripts/violin_pizz_level.py`
  (pizz vs arco levels), `scripts/violin_portato.py` (`reference | model --speeds`: the dip at note changes); the pluck takes the
  violin's tensions when none are given (it let go early).
- **Session 15:** `violin_finger.py stop [--grid]` (a stop's loss per reflection with its afterlength, on a rigid bridge) and
  `IOWA_E_T60_TAKES_S` (every Iowa take of the stopped E pizz notes); `violin.FINGER_E_FIT` (the E stop fitted to their medians,
  an option: `FINGER_E` None); `violin_pizz.py notes --set E_K= E_R= E_W= E_PULP_R= E_PULP_OFFSET=`; `violin_spiccato.py`'s
  odd / even dip per note (`dips_db`, `dip_db_self` / `dip_db_staccato`); `player.STICK_NOISE` / `stick_noise` (open loop) and
  `engine.Stick` / `violin.STICK_*` (the closed loop), both off; `scripts/violin_stick.py probe`; `violin_articulations.py` notes
  report `stick_rms`; `violin_pitch.py model --open --kinds --set --name` (the bow's parts per run).
- **Session 14:** `player.Plan.chords` / `Plan.bounces`; `CHORD_GUIDED` (chord shifts slide), `CHORD_BETA_ON`,
  `PORTATO_ATTACK`, `PORTATO_MIN_SPEED`, `SPICC_ROLL` (study options, off); ricochet (`score`'s `ric`, `ricochet_train`,
  `ricochet_throw`, `ricochet_bow`, `RICOCHET_*`); the engine's optional `Controls.bow_contact`; `violin_multislip.voice_onset`
  and `settle_time`'s 5.2-period span; `violin_meditation.play` judges chords per voice from arrival and short staccato notes;
  `violin_doublestops.py held --vel | changes`; `violin_vivaldi.py portato[_detache|_staccato]`; `scripts/violin_detache.py
  reference | model` (`odd_even_profile`: the odd harmonics over the even per 20 ms frame from each onset, a note's dip).
- **Spiccato** (thirteenth session): the score's `spicc`; the player's bouncing bow (`bounce_contact`, `bounce_pulse`,
  `landing_speed`, `spiccato_hair_m`, `bounced_bow`; `BOW_J_KG_M2`, `HAIR_*`, `BOUNCE_*`, `SPICC_*`: one caught bounce per
  note, the force into the engine's `bow_force_n`); `scripts/violin_spiccato.py reference | model [--set ...] | take`
  (`noise_profile`: noise between harmonics per 10 ms from each onset). The sources' PDFs (Askenfelt & Guettler 1998 x 2,
  Guettler's CISM lecture, Ablitzer 2012, Gough 2012, Demoucron 2010) are on knutsacoustics.com/files/ and
  viennatalk.mdw.ac.at.
- **Pitch, stops, chords** (thirteenth session): `scripts/violin_pitch.py iowa | philharmonia | model` (bowed vs plucked
  within one violin); one stop per string (`engine.simulate(finger=)` a tuple, `violin.fingers()`, `FINGER_E` None, the
  tried `FINGER_E_TRIED`, `stop_correction_m`); `player.CHORD_KEEP`, `CHORD_STRETCH` (held notes keep their finger).
- **Chords** (twelfth session): the score's `"Bb5/Db6"` (`Schedule.chords`), `player.perform(chords=)`,
  `player.chord_places`, `JUST_CENTS`, `CHORD_FORCE`, `ROLL_S`, the player's `chord_hand` and a fifth contact slot (only
  with chords); `scripts/violin_doublestops.py` (`held`; `take winter|cadence`), `violin_vivaldi.py tremolo_double`; the
  Winter edition's MIDI and LilyPond in the ignored `cache/violin/sources/winter/`.
- **Sympathy, pizz, noise** (twelfth session): `scripts/violin_afterring.py coupling [--lifted] [--vibrato] [--cents ...]`
  (probes on the bridge and both strings; F&S's measure); the pull-off (`player.LH_PULL_OFF`, `LH_PULL_MIN_SEMITONES`),
  `violin_pizz.py pulloff` and `notes --midis ...`; `philharmonia.interharmonic` (noise per octave between harmonics,
  the recording's background), `scripts/violin_bownoise.py measure | dirs --dirs ...`; the engine's off-by-default
  `BowModel.rosin_slip_*` (`violin.ROSIN_SLIP_V_M_S`).
- **Timbre** (eleventh session): the score's `harm`, `aharm`, `pont`, `tasto`, `flaut` (`score.MARK_KINDS`, through
  `player.perform(articulations=)`); the player's harmonics (`natural_harmonic`, `artificial_harmonic`, `HARMONIC_*`), the
  bow's fixed place (`PONT_*`, `TASTO_X_M`, `FLAUT_*`), `BOW_MIN_X_M`; the mute `body.with_mute` and
  `violin.simulate(mute_kg=violin.MUTE_KG)`; measures `philharmonia.thirds`, `harmonicity`, `stroke_envelope`;
  `violin_articulations.py colour` (the violinist's techniques against his ordinary notes) and `notes --kinds natural
  artificial ponticello tasto mute [--notes ...] [--set violin.NAME=V]`; `scripts/violin_afterring.py [--lifted]`
  (Fletcher & Sanders' after-ring); `scripts/violin_timbre.py` (the takes).
- **Articulations** (tenth session): `varimu/violin/score.py` (the score format: `Piece`, `schedule`, marks `t z + trem
  trem:N tr tr:PITCH[:N] ftrem:PITCH . mart >`, `Piece.trill_start`), `player.perform(tremolo=, trills=,
  articulations=)`, `varimu/violin/philharmonia.py` (the Philharmonia violinist's samples in the untracked `real
  instrument samples/Philharmonia strings/violin/`, and the measures `tremolo`, `trill`, `spectrum`, `articulated`),
  `scripts/violin_articulations.py` (`mocap`, `reference`, `notes [--kinds ...] [--set ...]`),
  `scripts/violin_vivaldi.py` (Winter I takes, the Mutopia edition), `violin_meditation.play(piece, bars, name, dir)`
  (any piece as a take with its analysis).
- **Phrasing** (ninth session): `player.perform(dynamic=)` (a velocity per sample: notes swell and follow hairpins),
  `violin_meditation.dynamic_curve` / `tempo_arch` (`--rubato`, `--swell`, `--flat`, `--set NAME=VALUE`),
  `bow_change_dip_db` in its JSON; `violin_multislip.py bowchange` (players' vs the model's bow changes); the careful
  left hand (`player.LIFT_TOUCH_*`).
- **The finger** (ninth session): `scripts/violin_finger.py` (`reflection`: the stop's reflection measured in the
  engine; `q`: S08 Table VI's open / stopped D, plucked); `violin.FINGER.k_n_m` 1.1e5 fitted to it;
  `violin_schelleng.py --stop 1.032 [--finger-k]` runs S08's protocol on a stopped D; `violin_meditation.py`
  writes each note's pre-Helmholtz transient (`settle_s`) and the shares settled within 90 / 10 ms (real players:
  80-90 % / 20-50 %), and its SCORE takes "z" (pizz.) and "+" (left-hand pizz) flags.
- **Pizzicato** (eighth session): `engine.Pluck` / `Controls.pluck_*`, `player.perform(pizz=,
  lh_pizz=)`, `reference.pizz_notes` / `pluck_measure` (the Iowa pizz set in `real instrument
  samples/Iowa MIS violin pizz/`), `scripts/violin_pizz.py` (`iowa`, `notes`, `listen`);
  `scripts/violin_multislip.py` (`trace`, `crossing`, `mocap`) for item 1.

## Rules learned here (follow them)

- **Values:** every value is sourced (datasheet, paper, `web:`, or `provisional: model
  knowledge (...)`). Before adopting a mechanism, check it against a real reference (S08's
  Schelleng limits, the Iowa notes, the CNSM recordings); self-agreement isn't validation.
- **The user's preferences:**
  - Play from a score's notation (slurs, dynamics, articulations), not a bare MIDI.
  - Copyrighted MIDI or arrangements aren't used: public-domain scores only (Cantorion, IMSLP,
    Mutopia's LilyPond sources with their licence noted).
  - Targeted tests per feature; no full pytest.
- **Running:**
  - Run with `OPENBLAS_NUM_THREADS=1` (or 2-4 for fits) and `uv run python ...`.
  - A 1 s note takes ~5 s to simulate; parallelize with `ProcessPoolExecutor` under an
    `if __name__ == "__main__"` guard (Windows spawns).
  - Workers read settings from the environment (`VIOLIN_BOW`, `VIOLIN_ROSIN` in
    `violin_schelleng._play`).
  - Before calling something "quick", estimate its runtime from these rates.
- **File handling on Windows:**
  - Write files as UTF-8 bytes. `Path.write_text` without an encoding wrote cp1252 and broke a
    module that contained "é".
  - Patch files with the Write tool or a Python script, not shell heredocs.
  - Put scratch files in the session's scratchpad.
  - Git Bash's `tail -N a b` with two files errors (exit 1) even when the job succeeded.
- **PDFs:** WebFetch returns a PDF's raw bytes; extract the text locally with
  `uv run --no-project --with pymupdf python -I`.
- **Reading pitches from a scanned score:** crop at 500 dpi, find the five staff lines from row
  darkness, and map notehead centres to pitch. Hollow heads need a pixel-column view. Page 2 of
  the Méditation scan is rotated, so find the lines locally around each note. Above the staff, check
  whether a ledger line runs through a head's centre (on the line) or touches its edge (the space beside it):
  bar 4's B5 was read as A5 that way (the user heard it).
- **A change to the bow's contact changes the corner:** refit the radiation
  (`violin_radiation_fit.py --bridge full`) and recheck S08's limits after it. So does a change
  to the player's map at f (the anchor's velocity): the fit plays every scale note at it.
- **Compare held notes by energy:** a single note's line spectrum leaves third-octave bands empty;
  reference band levels to the summed power of 400-1250 Hz (`violin_anchor.thirds_re_energy`), not
  a mean of band dB (`violin_soft.thirds_db`, fine for passages).
- **The CNSM motion capture** (`cnsm.bowing`): marker offsets bias the bow-bridge distance per
  session; compare excerpts within a session; beta needs the vibrating length (Phase 1's audio
  gives the pitch).
- **Schoonderwaldt's KTH thesis** (2009, kth.diva-portal.org diva2:133385) is open and has the
  players' bowing per dynamic, the centroid maps and measured attacks; read its figures by
  rendering the pages (pymupdf).
- **The motion classifier** is S08's (`violin_listen.classify`): a slip is dv < -2 v_b, and
  Helmholtz motion is one slip a period. Report the Helmholtz share per note and per take.

- **Pool workers keep module state:** a study that sets module constants per job must reset
  every studied constant from its default in each job (`violin_multislip.crossing_run`), or the
  next job inherits them (an eighth-session run was void for this).
- **A lumped damper on a string reflects:** R = -r / (r + 2 Z0); a few Z0 near a termination is a
  second partial end, not an absorber (the pulp damper, the damping touch). Absorbing needs r ~ Z0
  or a gradual contact.
- **Heredocs collapse doubled backslashes** (CLAUDE.md): a patch that inserts a `"\n"` string
  literal from a shell heredoc arrives as a real newline; write patch scripts with the Write tool.

- **The Méditation's transients have a real reference:** Guettler & Askenfelt's 80-90 % of a professional's
  attacks within the acceptance limits (`settled_90ms_share`). Hand-picked failing cases (the crossing study) can't
  be compared with it; judge changes on the whole piece's share.
- **A stopped string's loss is the stop's compliance:** one Kelvin-Voigt end absorbs 4 Z0 r / (r^2 + (k / omega)^2);
  measure any new contact with `violin_finger.py reflection` before playing it (the pulp's damper ate 50-75 % of the
  corner).
- **Reference recordings have rooms:** the Philharmonia samples' tails (after a staccato or martelé stop, a
  pizzicato's decay) hold the room's level; the model is anechoic. Compare rates, shapes and spectra, not tails.
- **Judge an ornamented note on its own terms:** the whole-note classifier counts slips against the main note's
  period, which a trill alternates away from and a staccato stops; `violin_meditation._motion` judges tremolo notes per
  stroke, trilled notes per trill note, staccato / martelé up to the stroke's stop.
- **Mutopia's MIDI has the absolute pitches:** read relative LilyPond (chained octaves, voices) from the edition's own
  MIDI rather than by hand (`mido`; tremolo comes out as held notes, trills unexpanded).
- **A harmonic can't be judged by the averaged slip:** on a short segment the ribbon's points stick at different
  phases and the average never reaches zero, while the sound is periodic; judge such notes by their sound
  (`philharmonia.harmonicity`), as the reference's are.
- **One figure can hide a shape:** staccato's fall10 disagreed by 15 ms while the envelopes had the same slope and a
  shifted shoulder; compare whole envelopes (`philharmonia.stroke_envelope`) before fitting one number.
- **Background jobs:** a `cmd &` inside a Bash call dies with the call; use the tool's background mode.
- **Octave coincidences ring on:** a stopped note whose partials meet an open string's keeps an after-ring
  (Fletcher & Sanders 1967); leave such notes out of decay and damping comparisons, or count them apart.
- **Read a reference's figure, not a paraphrase of it:** sessions 9-11 compared the after-ring at 0.5 s after the stop
  with F&S's "17 dB at 1/2 s", which is 1/2 s after their chart's fiducial time (~0.25 s after the stop). Render the
  figure's page (pymupdf, 400 dpi crop) and read its axes before fitting to a number quoted from its text.
- **Sympathy follows intonation:** an open string's sympathetic response is ~4 c wide (Q 480); the player's
  `INTONATION_CENTS` 10.6 moves an after-ring by +-15 dB. Measure sympathy with the stop placed in tune
  (`violin_afterring.py coupling`) and sweep the cents, never on one seed's random placement.
- **A reference's floor may be its room:** check a recording's background (the quietest 0.1 s,
  `philharmonia.interharmonic`'s `background_db`) before fitting noise to it: Iowa's between-harmonic floor is its
  background (VN4's hiss was fitted to it); the Philharmonia files are gated, their floor an upper bound.
- **A new option must move something:** a slip-law run came out identical to the no-hiss run because the thermal branch
  never stored the slip it read; compare a new option's output with the old before reading its results.
- **`a && b && cmd &` backgrounds the whole list** (and dies with the call): use the tool's background mode, alone.
  Two jobs as `a & b; wait` in one background call ran only the first: one job per call.
- **Measure noise where it happens:** a whole-phrase noise figure mixed spiccato's landing with staccato's resting-bow tail;
  a per-frame profile from each onset (`violin_spiccato.noise_profile`) showed the real difference is the first 30 ms, and
  compare such frames at equal level, not equal time (the violinist's rises are 20-30 ms slower).
- **A soft stop transmits, it doesn't absorb:** the reflection formula assumes nothing behind the stop; the afterlength
  (undamped) sends a soft stop's transmitted wave back. Damp the afterlength before softening a stop.
- **One seed's ornament measure can miss a cycle:** `philharmonia.trill` over 0.5 s reads 2.5 a second low for one missed
  crossing pair; judge rates on several seeds.

- **Judge a stroke's start by its sound when the slip disagrees:** the slip classifier calls two slips a period "multiple",
  the ear hears an even-harmonic, octave-up moment; `violin_detache.odd_even_profile`'s dip measures it on recordings and
  takes alike (the violinist's staccato 4.8 dB, spiccato 12.8, détaché 4.0). The noise between harmonics misses it.
- **A window over few periods counts by phase:** a 20 ms span of G3 holds 3.92 periods, so a regular slip train reads 3 or 4;
  give windows at least ~5 periods.
- **A crashed run leaves old files behind:** read a script's log before trusting the outputs beside it (session 13's spiccato
  takes were an earlier run's: its last run died in the analysis).
- **One take per note isn't a reference:** Iowa's stopped E pizz decays scatter x 2-5 between its takes of the same note
  (session 13 fitted a step between F#5 and G#5 that was one take's); fit the medians over every take, leave coincidence notes out.
- **The radiation law is global:** a change on one string (the E's stop) refits every string's radiation; compare the held-out
  Iowa before and after, and refit today's code without the change too (session 14 changed code without a refit), so the
  difference is the change's alone.
- **An open-loop bound first:** before building a coupling, drive its mechanism open-loop at any depth (the stick's modes as
  noise): if no depth reaches the reference, don't build; if one does, the closed loop must show it gets there (it didn't).
- **Don't edit a module while queued runs will import it:** each `uv run` spawns fresh workers that read the file then; switch
  a constant for a study only between runs (sed it back in the same background call).
- **A fallback can cost timing, not level:** the takes' fixed 4 mm pull left every plucked level as it was (the string lets go
  at a force) and moved every pluck 19-47 ms early; measure what a fallback changes before calling it harmless.
- **No reference? Bracket it:** a louré has no recording, but the same violinist's legato and tenuto bound its separation, and the
  model's legato / tenuto landing on his validated the measure first.
- **Check a measured figure against the conditions it will be used in:** the motion capture's crossing time was the same at any
  tempo (83 ms 20-80 % even for crossings < 0.2 s apart), so it holds for a bariolage too.
- **An empty measure reads as a failure:** Winter's trills read 0 % because the judge's window held less than one trill note and
  returned an empty list; when a share collapses, print what the judge was given before changing the instrument.
- **Check a premise's sign before a probe:** Schelleng's minimum force grows toward the bridge (1 / beta^2); session 17's first
  distance probe went the wrong way on a reversed premise.
- **One seed isn't a verdict:** the measured crossing gained 4 points on the Méditation's seed 2 and lost 10 on seed 1; judge
  a change on two seeds.
- **A measured time doesn't outlast its notes:** a crossing measured on scales (0.22 s) can't hold between sixteenths at 8 a
  second; check that a measured gesture fits the notes it is applied to (the force on each note's own string).
- **Check what a caller leaves out:** `violin_meditation.play` passes no string tensions; a mechanism that needs them must not
  fall back to a placeholder silently (the bounce rode on a 1 N string). It passed no `force_scale` either: every take pressed
  the G as the E until session 18.
- **A control that steps while the bow is stuck plucks the string:** the bow's place (beta times a speaking length that steps at
  each onset) and a dynamic falling to 0 between notes both did; legato masks it, a stopped bow (a louré's dot, a rest) doesn't.
  When a tick is heard, read the controls sample by sample at it (`player.perform` alone takes seconds) before changing physics.
- **A detector of ticks** (`scripts/violin_ticks.py TAKE [...] [--db 6]`): the 3 kHz high-passed sound's 2 ms energy over its ±50 ms median (+6 dB and up), with each burst's
  time from the nearest onset and the bow's speed there; spiccato and tremolo takes burst at every stroke by nature.
- **Per-string forces:** a string's Schelleng limits scale with its wave impedance; compare a string's notes' Helmholtz share
  against another's at the same force, speed and beta before blaming the passage.

- **A 78's transfer is off speed:** its pitch offset (Elman's +51 c) is its speed error, so its times need the same correction;
  a tuning from a circular mean is known only modulo a semitone (it read -49 c for +51): pick the semitone with the score.
- **Octaves fool a salience:** an acoustic recording keeps little above ~4 kHz, so a high note is nearly its fundamental and a
  harmonic sum hands it to the octave below; contrasting with neighbours either confuses A4 with A5 or lets a D5 hold up a D6.
  Match each note's harmonic comb by cosine similarity (`align.similarity`): wrong octaves lose both ways.
- **A recording's onset is a slide's arrival:** the player's shift starts at its onset; compare slides with one measure on both
  (`violin_elman.py slides --take`), and track a slide by the harmonic sum (its fundamental alone jumps note to note).
- **A judged window must end where the bow leaves the string:** a short note's crossing away read "raucous" (session 19's A5);
  read the slips per 20 ms before believing a class.
- **An aligned note far shorter than its beats is suspect:** session 19 called bar 4's D6 a "touch" (84 ms of a beat) and the
  user heard it missing; the spectrum said a full beat (D5's odd harmonics absent until the real D5). Before reading a short
  note as the player's choice, read its partials frame by frame (an upper octave over the accompaniment's fundamental fills the
  lower octave's comb).
- **A measure's floor:** run it on the model's own constant version first. The cycle measure reads a constant sine's swing CV
  0.10 and period sd 0.045; Elman's 0.21 / 0.094 are his hand plus that floor. Subtract in quadrature before fitting.
  A bin at a note's start reads the note change on a take (its onset is the shift's start) and not on Elman (his is the
  slide's arrival): compare from 0.1 s in to 0.2 s before the end.
- **A synthetic test that passes either way proves nothing:** the octave test's synthetic line held D6 with the test off too, so
  its test runs on the recording (skipped without it).

- **A measure built on extremes reads noise as swing:** half the median peak-to-trough (`align.vibrato`) read a 30 c vibrato
  with 6 c of track noise as 39 c (Elman's "+-34 c" was ~27); fit a sine (`vibrato_rules.note_swing`) and compare takes and
  recordings by that, one measure on both. Before trusting one note's reading, check that independent estimators agree on it:
  on the CNSM soloist three pitch estimators correlated 0.3-0.4 note by note (his narrow vibrato is at the scale of the room
  and the sympathetic strings), so his notes count only in aggregate.
- **Fit a rule through what the measure reads:** a short note reads less vibrato because the hand grows in from its arrival;
  fitted on raw readings that looks like "less vibrato in passagework", fitted through the hand's forward model
  (`reading_gain`) the passagework factor goes to zero for both players.
- **Check a recording's channels:** the CNSM motion-capture WAVs carry the sound on one channel (the other is silent) and the
  cameras' 120 Hz harmonic series under it.
- **A score check needs the performance:** bar 17's first note read C5 by its natural sign; Elman plays D5 (a cautionary
  natural): read an ambiguous note against a recording before playing it.
- **An edit to a module that running renders already imported leaves them stale:** stop and relaunch them (session 20 changed
  the open-string rule while three takes rendered).

- **A tuning from a circular mean can be a semitone off near +-50 c** (the CNSM Tchaikovsky: +145 c on five takes): take the
  note tracker's median pitch, and check two estimators agree before trusting one.
- **A Viterbi without a length prior squeezes weak notes:** six of nine Bach takes had bar 2's low sixteenths at 35 ms beside a
  note held x 15, and the take-to-take "random part" read 0.40 (0.09 once fixed). Check an alignment against an independent
  estimator (the tracker's onsets) before measuring variation on it.
- **A rule must be the one its source writes:** Faster Uphill first marked every note before a rise and looked strong (held out
  0.34); as written it holds out nothing. Read a rule's conditions off its page.
- **A rule fitted on one piece may not fire on another:** Elman's runs are all slurred; the Air's sixteenths aren't, so his
  landing moves 6 of its 141 notes. Check what a fitted rule does to the new piece before rendering it.

- **Two clocks in one recording folder may not share a start:** the CNSM motion capture's audio is ~0.18 s behind its markers
  (the level follows the bow's speed best there in all 18 takes); check a lag two ways (here the bow's string crossings
  against the onsets of the notes that change string) before reading one stream's events on the other's times.
- **Fifty notes can't hold many weights:** nine fingering weights fitted to one excerpt held out 0.54 on the other; four did
  0.67-0.73 with a sharp optimum. Bound a fit with what the data imply (the fewest shifts the player's strings force) before
  trusting its best corner, and look at what the fitted weights do to a third piece (B5 on the D string in 15th position).
- **A cost per second extrapolates:** a weight fitted on 0.3-1.4 s notes put the Méditation's 2-3 s notes in absurd places;
  check a fitted term's range against the new piece's.
- **A new path through old code finds old bugs:** the planned fingering's shifts down a string slid the guide into fingers left
  pressed behind it (the engine diverged); the note-by-note player had never asked for that shift.
- **Each note's tracks are in its own frame under ``dynamic``:** a change of starting velocity must carry the last note's level
  into the new frame, or a ramp starts from the wrong level (bar 11's burst: an 8x force spike for 10 ms). When a control
  is scaled after it is planned, check both factors at a step.

- **A repair can undo the one before:** forcing a note's place moves its predecessor too; two marked notes in a row lost the
  first slide until a `port` arrival's place was kept. After any constraint pass, recount what every constraint asked for.
- **A rule keeping the mean tempo moves every onset:** shortening one note (bar 20's double ending) shifted the whole take; a
  take's times are stale after any timing change, re-render before quoting them.
- **A coincidence can be a co-occurrence:** session 22 tied the slide flare to G5 because both bursts sat there; held G5s
  never burst and a slide above G5 burst as much. Vary one thing at a time in a probe before naming a cause.
- **IMSLP's downloads sit behind a disclaimer page:** don't script around it; ask the user (each URL alone in a code block).

## The work, in order (each item: measure, then build, then check against a reference)

Done: gentle playing (sessions 6-7); the strings' losses (session 8); pizzicato by either hand (session 8); the
finger's termination, the damping touch, the score's pizz. / arco, the careful left hand, the players' bow-change
re-acceleration, a dynamic within each note, the phrase-arch rubato (session 9); articulations (sessions 10-11); the
after-ring, the pull-off, the bow's noise measured, double stops and chords (session 12); spiccato, the bowed pitch measured,
the E stop tried, held notes keeping their finger, the hiss at 0.03 (session 13); double stops' leftovers, off-the-string
strokes' rest, ricochet (session 14); the afterlength and the E stop, spiccato's landing, the stick's modes, the bowed pitch's
offset (session 15); the thermal law's hysteresis, the hair's modes, the Preludio in spiccato, flying staccato, a ricochet
arpeggio (session 16); the user's session-16 calls, the louré judged as legato, the crossing on two seeds, the three-string
bariolage (session 17); session 18: the louré's ticks, spiccato's landing parked, the bariolage's D-string bass; session 19:
Elman's timing and vibrato per note, his slides measured, bar 4's D6, the vibrato as his hand; **session 20: VN5a, vibrato
rules** (docs/VIOLIN_PLAN.md "Vibrato rules": one level per style shaped by the hand, Elman's dynamic, open-pitch notes
stopped, the rules every take's default), the Méditation's bars 15-21, the Bach Air.

The user's verdict on session 20 (2026-12-02): the vibrato rules "sound really good. It definitely works"; the Air "too robotic
because of the timing". **Session 21: VN5b, timing rules** (docs/VIOLIN_PLAN.md "Timing rules"): Elman decomposed and fitted
(a slurred run's landing, rall., louder-is-faster hold out; the arch and the KTH micro-rules don't), the CNSM soloist's repeated
takes (intention r 0.97 between halves, ~8 % random per note, 1/f in the onsets, his slurred runs land, unslurred groups don't),
the Air in four versions for the user's A/B (`reports/violin/air/air_{arch,rules,rules_var,rules_white}.wav`) and the
Méditation on the rules (`reports/violin/rubato/takes/meditation_trules.wav`). **The user's verdict:** the Méditation on the rules
"sounded quite good"; the Air with white jitter "definitely sounded more natural"; the random parts are hard to tell apart until
more examples are heard, so the options stay (docs/VIOLIN_PLAN.md "The user's verdict on session 21"). Whether the rules become
the default is the user's call (ask). Open items: the Air has
few slurred runs, so beyond the final ritardando only the random part moves it (a beat- or phrase-level rule a second piece's
recording could fit: the soloist's three other excerpts need scores typed from public-domain scans, Mozart K. 219 bars
40-45 the shortest); bar 20's double ending (rall. + final ritardando); the phrase level beyond the rall.

**Session 22: VN5c fingering and slides, VN5d bowing** (docs/VIOLIN_PLAN.md "The finger table", "Fingering", "Expressive
slides", "Bowing", "Bar 11's first F#5"): the finger table fixed (and the radiation refit for it, adopted); the CNSM soloist's
strings and bow directions read note by note from his motion capture (9 takes agree on 91-98 % of notes); a phrase planner
fitted on his Tchaikovsky holds out 0.81 of his Bach's strings (the note-by-note player 0.67); Elman's slide shape at the
plan's same-string shifts (the takes read 69 / 83 ms median, his 69-93), though where Elman slides isn't predicted; the
bowing plan takes 0.92 of the soloist's Bach directions (start-down-and-alternate 0.06) but isn't audible yet; two old bugs
fixed in every take (a shift down a string sliding into the fingers behind; bar 11's first F#5 burst, a dynamic-frame jump).

**Session 23** (docs/VIOLIN_PLAN.md "Slides from the score", "The G5 slide flare", "Bar 20's double ending", "The
divided slur", "Mozart K. 219 bars 40-45", "Winter's tremolo burst"): score marks for slides built and auditioned; the G5
flare is the slide's speed, not G5; bar 20's double count fixed; the bowing plan divides a slur longer than the bow.

**Session 24** (docs/VIOLIN_PLAN.md "The user's slide picks", "The slide's burst against a real violinist", "The bow's
place along the stick", "The weak-tone noise, probed again", "The command line's defaults", "Mozart K. 219 and Kreisler's
Méditation"): the user kept Elman's eight slides (the Méditation's default, the Air none); a real violinist's slides burst
above 3 kHz as much as the model's (closed); the stale takes re-rendered ("all sound better", the user); committed
`e0e8abb`; then the bow's place measured (a good player's sound doesn't change with it: nothing to build), the weak-tone
noise probed with torsion, the second polarization and a finer ribbon (none closes its 10-20 dB), the scripts' defaults set
to the user's (Elman's timing rules, the bowing plan). **The user's verdict: the violin is complete enough; the rest is a
last pass once more instruments are done.**

1. **Merge into main: waits for the user's word** (docs/ORCHESTRA_REPO_PLAN.md OS0: "merge the violin"); with the session on
   main paused, the ~796 line-ending files left out.
2. **The last pass** (after more instruments; nothing here is essential):
   - Mozart K. 219 bars 40-45 (IMSLP #00873 into `cache/violin/sources/cnsm_scores/`, the user fetches it): type the solo,
     check it on the soloist's tracked notes, align his 9 takes, a timing rule for pieces without slurred runs (held out on
     the Bach or the Tchaikovsky), the fingering planner and the bowing plan tested on it;
   - Kreisler's 1916 Méditation (FAU album/5383; the user saves the audio into `real instrument samples/Kreisler 1916
     Meditation/`): align as Elman's, compare the two players' slides before any rule;
   - the weak-tone noise (ponticello, harmonics 10-20 dB too clean: a finer string grid with the hairs slipping apart is
     what's left), the tremolo's darkness, spiccato's landing (parked);
   - the stroke's taper over its time (~0.5-1.5 dB, the soloist's), the last note's lift (for the ear), the bowing plan's
     two Tchaikovsky leftovers;
   - repertoire (the Preludio's rest, the Méditation from bar 22, Winter, Paganini 24 var. 9; a new piece's slides:
     `--slides all` candidates, the user picks, `PORTS`);
   - the listener in a room (docs/VIOLIN_PLAN.md "The listener"), with the other instruments, in the shared room engine.
3. **Live play: parked** (the user, 2026-12-02). No Rust port until the user chooses.

Options still open (not blocking; ask when they matter): the timing rules, the bowing plan and `--fingering` as defaults
(the README takes used `--timing-rules elman_1919 --bowing plan`; the script's defaults are still the arch and alternation), the vibrato style's default depth (0.69 of Elman), Elman's widening
with the dynamic in the default, the soloist's phrase-end bloom, his Bach factor 0.76 for Baroque pieces, the passagework cut
(provisional); `FINGER_E_FIT` (kept off) and pure tuning (deferred) as decided in session 19.

Parked (the user's, session 18): spiccato's landing two-slip phase. Reopen only with a new lead.

## At the end of every session

- Update `docs/VIOLIN_PLAN.md`: a section per item, with numbers, what was ruled out, and the
  Status.
- Update the memory note `violin-build`.
- Render listening files and tell the user their paths and what to listen for.
- Rewrite this file's "The work" list to what remains.
- Finish by giving the user a paste-ready prompt for the next session in the same form as the
  one that started this one.
