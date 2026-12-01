# Conducting from the webcam

Drafted 2026-11-30 at the user's request, after a brainstorm: a piece plays and the user
conducts it in front of a webcam, and the music follows the beat. Timing first (the user's:
probably the most straightforward), expression later. It is meant for the modelled
instruments (the clarinet, the oboe, the violin, the brass: [WOODWIND_PLAN.md](WOODWIND_PLAN.md)),
whose scores are played as physics, so a conducted tempo moves only the notes' onsets: attacks,
slurs, breath and vibrato stay physical at any tempo, where every conducting system we know of
stretched audio or triggered samples. Work the milestones in order, each ending with its "done
when" met and covered by tests.

**Status (2026-11-30): drafted, nothing built.** No camera code, tracker or tempo follower exists.
The decisions below marked "proposed" are the user's to confirm.

## The idea in one picture

```
webcam frames (timestamped at capture)
  -> tracker: the baton's tip (or the hand) as a position per frame
  -> smoother: one-euro / short Kalman filter, low latency
  -> ictus detector: each beat's time, sub-frame, with a confidence
  -> beat-in-bar: which beat of the bar it was (the score's meter as the prior)
  -> tempo follower: phase and period, predicted ahead
  -> score clock: score position (in beats) -> seconds
  -> players: each instrument schedules its notes from the clock, early by its own attack
  -> instruments: a cheap proxy live; the physics rendered behind from the recorded clock
```

The output of the conducting half is one thing: **a tempo map**, the score position as a
function of time (equivalently, each beat's time). Everything after the score clock already
exists in some form; everything before it is new.

## What exists (2026-11-30)

- **The scores carry a tempo map already, per bar.** `scripts/clarinet_mozart_k622.py`'s
  `Passage.tempo` is quarter notes per minute per bar (Allegro 120, Adagio 50, easing into
  cadences, chosen as period practice), and its `perform()` turns the notes into `Played` notes
  at times from that map. `scripts/oboe_mozart_k314.py` reads its part the same way. A
  conductor's tempo map replaces that dict with beat times; nothing else in the score reading
  needs to change.
- **The instruments anticipate the beat already.** `air.perform` presses a tongued note's key
  `TONGUE_DELAY_S` early so its attack lands on the beat (the clarinet's attacks speak in
  19-45 ms). A conducted beat is a prediction of a time, and the players keep their own
  anticipation on top of it, as real players do.
- **The instruments are not real time.** The clarinet runs ~3x slower than real time, the oboe
  and the brass are offline Python (`varimu/woodwind/`), the violin lives in its own worktree.
  So live conducting needs a proxy, and the real sound is rendered from the conducted tempo map
  afterwards.
- **The pattern for that exists in the native app:** a MIDI take is its events plus the draft
  audio heard, monitored through a cheap proxy and rendered offline behind
  ([MIDI_TAKES_PLAN.md](MIDI_TAKES_PLAN.md)). A conducted take is the same: its events are the
  beats.
- **Latency measurement culture exists:** the recording track's loopback measurements
  (`varimu-app`'s `loopback`, `examples/click.rs`: clicks found to a fraction of a sample, the
  round trip vs cpal). The camera gets the same treatment before anything is trusted.
- **Nothing reads a camera.** No crate in the workspace captures video.

## Prior art (provisional: model knowledge, to verify before citing)

- **Max Mathews' Conductor program with the Radio Baton** (1980s-90s): the score has beat marks;
  each baton beat advances the score to the next mark, the tempo between interpolated. The
  beat-driven model (decision 2).
- **Personal Orchestra** (Jan Borchers et al., Haus der Musik, Vienna, 2000; the Vienna
  Philharmonic on video, time-stretched to the visitor's baton): found that novices and
  musicians want different mappings, and that musicians expect the orchestra to lag the beat.
- **Teresa Marrin Nakra's Conductor's Jacket** (MIT, late 1990s: EMG and motion of real
  conductors) and her Wii-remote **Virtual Maestro**; the Buchla Lightning (infrared wands).
- **Orchestras play behind the beat:** commonly quoted as 100-300 ms, more in some European
  orchestras (provisional: model knowledge; a reference is owed before a number is used as a
  default).
- **The one-euro filter** (Casiez, Roussel & Vogel, CHI 2012): adaptive low-pass for noisy
  pointing input, smooth when slow and responsive when fast.
- **MediaPipe Hands / Pose** (Google): 21 hand landmarks per frame on a CPU in real time.

To do before CN2: a short prior-art search (conducting gesture recognition, ictus detection,
beat tracking from motion), each source in this section with its URL.

## Decisions

1. **Timing only, first (the user's, 2026-11-30).** Dynamics, articulation and cues come later
   (the "Later" section), each a physical control the models already have.
2. **Tempo-following, with a fermata hold (proposed; the user's call).** Two philosophies:
   - *beat-driven* (Mathews): each beat advances the score one beat; stop and the music waits.
     Best for rubato and fermatas, but a missed detection stalls the music;
   - *tempo-following*: the music runs on its own clock (a phase-locked loop on phase and
     period) and each beat corrects it. Robust to missed beats, less "in my hands".
   Proposed: tempo-following, plus a hold when the hand freezes (the music eases into the next
   beat and holds the note) and a cutoff gesture. The coupling gain (how hard the clock follows
   a beat) is a knob, so "tight" can approach beat-driven.
3. **A lit baton tip first, the bare hand second (proposed; the user's call: is a prop OK?).**
   A coloured or bright tip (an LED, a phone's flashlight) is tracked by thresholding and a
   sub-pixel centroid: no model, almost immune to lighting and background. MediaPipe's hand
   landmarks are the convenience mode, measured against the marker in CN2.
4. **Scored music for our instruments only (proposed; the user's call).** Conducting a
   recording (time-stretching audio) is possible and cheap but stretches attacks, vibrato and
   reverb: it is a "Later" item, marked as non-physical where it appears.
5. **Offline Python first, the native app after** (the project's pattern, as the woodwinds and
   the voice). `varimu/conduct/`, outside the render cache key. The native app's version is
   CN6, native only (nothing goes into the web app).
6. **The gesture never touches the instruments' physics in this plan.** It sets onset times
   only. Each instrument keeps its own anticipation (the early key press), its attack and its
   transitions.
7. **Video stays private.** Recorded webcam video goes in the git-ignored `cache/conduct/`, never
   committed. Extracted traces (a position and a timestamp per frame) are small and anonymous;
   committing a few as test fixtures is the user's call.
8. **The camera (open, the user's):** which webcam and its frame rate. A 60 fps camera (or a
   phone as the camera) roughly halves the frame-time error; 30 fps is the baseline we plan for.

## Latency, and why it is not the problem

Estimated budget (provisional: model knowledge; CN1 measures it):

| Stage | Estimate |
|---|---|
| Exposure + sensor readout + USB + driver | 40-100 ms |
| Frame interval (30 fps: half a frame on average) | ~17 ms |
| Tracking (marker: < 2 ms; MediaPipe hands on CPU: 10-30 ms) | 2-30 ms |
| Audio output buffer | 10-50 ms |
| **Total, gesture to sound** | **~70-200 ms** |

A system that waits for a beat and then plays is always this late. A conductor's beat is not a
trigger: players watch the downswing and aim for where the ictus will be. So the follower
**predicts**: from the stroke's trajectory and the current tempo it extrapolates the next
ictus, and the score clock is scheduled against the prediction. The latency then becomes a
prediction horizon. Each new frame corrects the prediction, so a beat that arrives early or late
moves the clock by the coupling gain, never by a jump. The players already need a prediction
anyway: a tongued note must start before its beat to speak on it.

Timing precision is separate from latency. A 30 fps frame is 33 ms, but the ictus is fitted
through the frames around it (a parabola through the vertical minimum, or a fit of the
rebound's acceleration peak): estimated 5-10 ms, under a person's own beat-to-beat jitter
(estimated 20-40 ms; CN2 measures both).

## Robustness rules

- **Timestamps at capture**, not at arrival. Webcams drop and bunch frames; a frame that arrives
  late but carries its true time does no harm. Where the driver gives no capture time, CN1
  measures the offset and its spread.
- **The score only moves forward.** No note is skipped or played twice, whatever the detector
  does. A false beat can at most speed the clock by the coupling gain.
- **Lost tracking coasts.** With no confident ictus the clock keeps its tempo (the follower's
  prediction); after a set time (proposed: two beats) with nothing it holds at the next beat, as
  for a fermata.
- **Tempo moves are limited per beat** (proposed: +-15 %), except a gesture the detector is
  sure of (a large, clear stroke). A ritardando into a cadence is several small moves.
- **The downbeat resyncs the bar.** The bar's first beat is the largest vertical drop; the
  beat-in-bar tracker uses it to correct itself, so one miss can't shift the music a beat for
  good.
- **The meter is a prior, not a rule.** The beat-in-bar tracker is a small HMM over the beats of
  the bar, its observations the stroke's direction (4/4: 1 down, 2 in, 3 out, 4 up; 3/4: down,
  out, up; 2/4 and subdivided patterns per their textbook shapes) and size.
- **Start from a preparatory beat.** The upbeat before the first note sets the starting tempo,
  as for real players (and the winds' breath ramp starts on it). Nothing plays until a
  preparation is seen.
- **Calibration per session.** A few bars conducted to a click learn this conductor's ictus
  (some beat at the bottom of the stroke, some at a flick of the wrist) and the camera's offset.
- **Confidence everywhere.** Each ictus carries a confidence (the stroke's size and sharpness, the
  tracker's certainty); the follower weights its correction by it.

## Milestones

### CN0: a tempo map the scores share

- `varimu/conduct/tempo_map.py`: a `TempoMap`, score position in beats (a `Fraction`, the
  scores' own unit) to seconds and back, monotone, built from per-bar tempi (today's scores),
  from a list of beat times (a conducted take) or from both (a conducted take over a default).
- The K.622 and K.314 scripts read their times through it (their per-bar `tempo` dicts become
  `TempoMap.from_bars`).
- **Done when:** both scripts' `performance_<passage>.json` come out unchanged through the map
  (to the float), and a beat-times map built from a per-bar map gives the same notes; tests in
  `tests/test_conduct.py`.

### CN1: measure the camera

- `scripts/conduct_camera_check.py` (OpenCV capture, with `sounddevice` for the click):
  frame rate and its spread, dropped and bunched frames, the driver's timestamps against
  arrival times, and the latency from light to frame: a screen flash (or an LED wired to the
  audio output's click) in view, its frame found against the click's sample. Repeated at each
  resolution and frame rate the camera offers.
- -> `reports/conduct/camera/` (README with the numbers).
- **Done when:** the latency's mean and spread, and the frame times' jitter, are measured for
  the user's camera, and the latency table above is replaced by them.

### CN2: the beat from the gesture, offline

- The user conducts to a metronome (steady, then accelerando / ritardando passages, then a
  fermata and a cutoff), the webcam recording; ideally a phone's slow-motion video (240 fps)
  of the same takes as ground truth for the detector.
- `varimu/conduct/track.py` (the marker tracker; the MediaPipe hand as a second tracker on the
  same video), `smooth.py` (one-euro and Kalman), `ictus.py` (strokes, the ictus fitted
  sub-frame, confidence).
- `scripts/conduct_ictus_study.py` -> `reports/conduct/ictus/`: detected beats against the
  slow-motion ground truth (the detector's error: bias, jitter) and against the click (the
  conductor's own: how a person beats), misses and false beats, at 30 and 60 fps, marker against
  hand.
- **Done when:** the detector's error is measured and separated from the person's, and a go /
  no-go is written: proposed go if the detector's jitter is below the person's and misses are
  under 2 % on the marker. If the webcam alone fails, the plan stops there with the options
  (a faster camera, a phone's IMU as the baton).

### CN3: the follower, offline

- `varimu/conduct/follow.py`: the beat-in-bar HMM, the tempo follower (phase and period, a
  Kalman filter or a PLL with the coupling gain), the preparation, the hold, the cutoff, lost
  tracking, the limits above. It runs on recorded traces (CN2's takes), frame by frame as it
  would live, its output a `TempoMap` and the predictions it made at each frame.
- `scripts/conduct_follow_study.py` -> `reports/conduct/follow/`: on CN2's takes and on traces
  with frames dropped and beats deleted on purpose.
- **Done when:** on the recorded takes it follows deliberate tempo changes within a stated
  error, never skips or doubles a beat, coasts through simulated dropouts, finds the downbeat
  again within a bar, and its predictions at the latency measured in CN1 are within the
  detector's own error; tests for each rule.

### CN4: a conducted render

- A live loop in Python (`scripts/conduct_live.py`, `sounddevice` and the camera): the score
  plays through a plain proxy (a sine or a simple synth per note) on the follower's clock while
  the user conducts; the take saved as its beats and traces in `cache/conduct/takes/`.
- The take's `TempoMap` into the K.622 script (`--tempo-map TAKE`) -> the clarinet rendered with
  it; the same for the oboe's K.314.
- **Done when:** the user conducts a passage and hears the physical clarinet play it at their
  tempo; the render's onsets match the take's beats within the instrument's own attack offset
  (checked by `clarinet_mozart_k622.py`'s pitch tracker and an onset detector).

### CN5: a proxy that sounds like the instrument

- The cheap proxy re-timed from the instrument itself: the passage rendered once at its nominal
  tempo, cut at its note onsets (SE8's split at transients), each slice played at its conducted
  time with a short crossfade, a held note looped across its sustain, a shortened one faded.
  Attacks are never stretched. (Alternatives: per-pitch notes rendered from the model and
  concatenated; a simple synth. Measured against each other by ear: the user's.)
- **Done when:** the proxy follows a conducted take live with no audible slice seams at
  moderate tempo changes (+-20 % of the nominal tempo), and its CPU cost is measured.

### CN6: the native app

- Camera capture in Rust (a crate such as `nokhwa`; to choose in this milestone), the tracker,
  smoother, detector and follower ported with their Python versions as references (traces in,
  beats out, compared within float tolerance on CN2's takes), a CONDUCT mode in the Session
  view: a track's score (an event take) played on the conducted clock through its proxy, the
  take stored as its beats, the physics rendered behind (MIDI takes' pattern: draft, then
  production on demand).
- The hand tracker, if CN2 kept it, through ONNX Runtime (`ort`) with MediaPipe's model.
- **Done when:** the Rust and Python followers agree on the recorded takes, the user conducts a
  passage in the app, and the rendered take plays back in the session.

### CN7: an ensemble that follows

- Several players on one conductor, each with its own lag and anticipation (the oboe a little
  ahead, the tuba behind) and its own coupling to the beat, and to each other (players also
  listen to each other: a small coupling between their clocks). The most organic route: coupled
  players rather than one global clock.
- **Done when:** a duet (the clarinet and the oboe) conducted through a tempo change stays
  together within a measured spread, and the spread's sources (each player's lag, the coupling)
  are knobs.

### Later (unordered, nothing promised)

- **Dynamics** from the stroke's size: breath pressure on the winds, bow force and speed on the
  violin. Physical controls the models already take.
- **Articulation** from the ictus's character: a hard rebound gives staccato, a smooth curve gives
  legato (the tongue's timing, a slur).
- **The left hand:** crescendo and diminuendo, cues to a player, cutoffs per player.
- **Conducting a recording** (decision 4): time-stretching existing audio (WSOLA / phase vocoder)
  on the clock, marked non-physical.
- **Real-time instruments:** once an instrument has a live tier, it plays on the clock directly
  instead of the proxy.
- **Other inputs as references or fallbacks:** a phone's IMU as the baton (100-200 Hz, low
  latency), a MIDI foot tap.

## Open decisions (the user's)

1. Tempo-following with a hold, or beat-driven (decision 2)?
2. A lit baton tip, or bare hand only (decision 3)?
3. Scored music only, or recordings too (decision 4)?
4. Which camera, at what frame rate (decision 8)?
5. Commit extracted gesture traces as test fixtures, or keep everything in `cache/conduct/`
   (decision 7)?
