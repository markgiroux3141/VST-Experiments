# Measuring a real clarinet and a real player (2026-12-03, a plan; nothing measured yet)

The user has a clarinet, and a mouth. This plan turns both into data for the reed models: measurements
the user can make at home, mostly with a microphone, some tubing and a syringe, and later a cheap
pressure sensor. It feeds [CLARINET_DEPTH_PLAN.md](CLARINET_DEPTH_PLAN.md)'s ladder (D1-D7), where each
part of the model is tested alone against its own reference. Today most of those references are theory,
or another player on another instrument (Iowa MIS, URMP). The user's reed, mouthpiece, airway and
recordings would be **one matched set**, and every comparison would be with reality instead of with the
model itself.

Who does what: the user measures and records (the protocols below), Claude builds the analysis scripts
and the model's twin of each setup, and the results go into CLARINET_DEPTH_PLAN.md's milestones.

## The user's kit (to fill in at the first session)

| Item | Value | Why it matters |
|---|---|---|
| clarinet (maker, model, Bb / A) | ? | the model is a measured Yamaha YCL-250 (Moers & Kergomard 2011): if this is a Y250, the recordings match the modelled instrument almost exactly |
| mouthpiece (maker, model, tip opening if printed) | ? | the mouthpiece is the clarinet model's one tuned value (`clarinet.Geometry.mp_short_m`); D4 builds it as a geometry |
| ligature | ? | how the reed is clamped |
| reeds (maker, cut, strengths on hand) | ? | CM2 / CM3 / CM12 measure each reed |
| microphones | ? | CM0's protocol |
| audio interface | the UA Twin (presumably) | inputs, gain steps |

## Rules

- **Sources.** A value taken from these measurements carries `source: measured: the user's clarinet
  (CMn, YYYY-MM-DD, <setup>)`. It replaces a `provisional: model knowledge` value only through the
  depth plan's "options before model changes" (the numbers and files first, the user decides).
- **Where the files go.** `real instrument samples/User clarinet/` (untracked, as every reference set),
  one folder per session (`YYYY-MM-DD <name>/`), each with a `takes.csv` (below) and a short
  `README.md` (the setup, a photo or two, anything odd). Derived data (curves, fitted numbers) goes in
  `data/woodwind/user_clarinet/` with a provenance sidecar, as `data/datasheets/README.md` asks.
- **Safety and the instrument.** Every manometer line has a trap (an empty bottle) between the mouth and
  the water, so no water can be sucked back. Nothing is drilled, glued or modified on the user's own
  clarinet or mouthpiece: CM14 uses a spare mouthpiece. Tape comes off cleanly (masking or plumber's
  PTFE tape, not duct tape). Mouthpieces and tubing are cleaned as usual; tubing is not shared.
- **One change at a time.** Within a series, only the thing being tested changes (the vowel, the reed,
  the pressure); everything else (mic, gain, position, reed, ligature) is noted and held.

## CM0, the recording protocol (every session)

- **Room**: as dead as is easy (a closet of clothes, or blankets behind the player). The same room for
  a whole series.
- **Microphones**: one at 1 m in front of the player, bell height, the same position every session
  (mark the floor); a second close one when a measurement asks for it (CM3, CM6). Note the mics and
  their positions in the session README.
- **Format**: WAV at 96 kHz (the project's rate; 48 kHz is fine if the interface insists, the scripts
  resample), mono per mic, 24-bit or float. **The same input gain for a whole series**, written down,
  and no peak above about -6 dBFS on the loudest take (a few ff test notes first).
- **Sync**: a clap or a tap on the mouthpiece at the start of each take (and, from CM9 on, a tap the
  pressure sensor sees too).
- **The take sheet** `takes.csv`, one row per take: `file, cm, setup, note_written, dynamic, reed,
  vowel_or_variant, mouth_pressure_cmh2o, notes`. Pressure in cm of water as read on the manometer
  (1 cm H2O = 98.07 Pa; the scripts convert). Leave a cell empty rather than guessing.
- Before the first take of a series, 10 s of silence (the room's floor).

## Tools, by cost

**Tier 1 (a mic, the house, about $10):**
- a **water manometer**: about 2.5 m of clear aquarium or vinyl tubing (4-6 mm inside), taped to a door
  frame as a U about 1 m tall, half filled with water and a drop of food colouring; a ruler or tape
  measure beside it. The reading is the height difference between the two arms. 1 m arms read to about
  9 kPa, above the clarinet's blowing pressures (roughly 2-6 kPa, more in altissimo and ff). A T-piece
  and a trap bottle (a jar with two tubes through its lid) in the mouth line; a thin tube (about 2 mm
  outside) in the corner of the mouth;
- a **syringe** (50-60 ml, a pharmacy or farm store) and a cap or stopper for the barrel's bottom with
  a tube through it (CM2);
- **calipers** (digital, about $15) and, if available, a **feeler gauge** set; a phone camera for macro
  photos against a ruler;
- **coins** of known mass (CM12), a kitchen scale to check them;
- **lipstick or food colouring** (CM8);
- **two straight tubes** for CM5 (acrylic, PVC or brass, inside diameter near the clarinet's bore,
  about 14.5-15.5 mm; measured exactly), about 30 and 60 cm long, and tape to seal one into the
  barrel's lower socket.

**Tier 2 (about $10-30):** a pressure sensor board (an MPS20N0040D gauge sensor, 0-40 kPa, with an HX710B
ADC, sold together for a few dollars) on an Arduino, logging at 50-100 Hz over USB, calibrated against
the water manometer (CM9). A faster and steadier sensor (a Honeywell ABP-class board, ~$30-60) if the
cheap one is noisy.

**Tier 3 (later, real money or a build):** a fast pressure transducer in a spare mouthpiece (CM14), an
artificial mouth (CM15), the airway's resonances by a swept sine (CM16), a strain gauge on a reed (CM17).

## The measurements

Each has its setup, what to record, what it gives the model and the depth plan's milestone. "Claude
builds" is the analysis that turns the files into numbers, and the model's twin run.

### CM1, the mouthpiece and the reed, measured (Tier 1; D1, D4)

- **Tip opening** (the gap between the reed's tip and the mouthpiece's tip rail, reed fitted dry, no
  lip): a feeler gauge, or a backlit side photo against a ruler at macro distance. Then wet.
- **The lay's facing**: a glass plate (or a mirror) on the mouthpiece's table, feeler strips slid in
  from the tip until they stop: the facing length and its curve (the strip's thickness against how
  far it goes). The standard refacer's method.
- **The reed**: its thickness along its centre line every 2-3 mm from the tip (calipers, gently), its
  width at the tip, the vamp's length, its mass (kitchen scale if it reads 0.01 g, else skip).
- **The mouthpiece's inside**: the bore's diameter at the bottom, the chamber's length (a calibrated
  rod or a straightened paperclip with a mark), photos into the window and the throat. Coarse, but it
  is more than the model has.
- Gives: H0 without the lip (the model's `REED_OPENING_M` is 0.4 mm, a lipped value), the lay's curve
  (`air.CURL_START`), the reed's geometry for a beam model (D2), the mouthpiece's geometry (D4).

### CM2, the reed's closing pressure, by suction (Tier 1; D1)

- Setup: mouthpiece, reed and ligature as for playing; the barrel's bottom (or the mouthpiece's
  tenon) sealed by a stopper with one tube; a T to the water manometer and to the syringe. A light
  behind the tip, so the gap shows as a line of light.
- Pull the syringe **slowly** (seconds, not a yank) until the line of light at the tip just closes;
  read the manometer. Release slowly; read where it reopens. Five times; then wet the reed and repeat.
- Then the same with the lower lip resting on the reed as in playing (the user's normal embouchure,
  held without blowing), and with a firmer lip.
- Gives: the reed's static closing pressure p_M, bare and lipped. The model's `REED_CLOSING_PA` is
  4 kPa; Dalmont & Frappé 2007 measured 6.0-6.7 kPa (CLARINET_DEPTH_PLAN.md flags ours as 1.5x low).
  With CM1's H0, the stiffness per unit area K = p_M / H0.
- Claude builds: the table and the comparison; the model's static characteristic with the measured
  p_M, H0 (D1).

### CM3, the reed's resonance and damping, by tapping (Tier 1; D2, D6)

- Setup: mouthpiece and reed as for playing, the mouthpiece held lightly (or resting on a towel); the
  close mic 2-5 cm from the tip; a quiet room.
- Pluck the reed's tip with a fingernail (a light flick sideways off the tip), 10 times; dry, then wet.
- Then with the lower lip resting on the reed (the player's position, not blowing), lip light and firm,
  flicking the tip from outside the mouth if possible, or tapping the mouthpiece's side.
- Gives: the reed's first resonance and decay, bare and lipped (the model: 1600 Hz, 9550 1/s, q_r 0.95,
  a lipped value tuned on the bench), and whether a second mode shows.
- Claude builds: a fit of each ring's frequencies and decays (a damped-sinusoid fit, as the plate's and
  the harp's Q fits), the spread over taps, bare vs lipped.

### CM4, the mouthpiece alone and with the barrel (Tier 1; D4, D6)

- Play the mouthpiece alone (the "crow"), then the mouthpiece on the barrel, at a steady comfortable
  pressure, read on the manometer; 5 s each, three takes. Then a slow crescendo from silence to loud and
  back (10-15 s), calling out or noting the pressure where it starts and stops.
- Gives: the pitch, the tone and the thresholds of the reed on the smallest load. Teachers' rule of
  thumb (model knowledge, to verify here): the mouthpiece alone about concert C6, with the barrel about
  F#5. D4's mouthpiece geometry must reproduce both.

### CM5, the reed on a plain tube (Tier 1; D3, the key experiment)

- Setup: the mouthpiece and barrel on a straight tube (CM0's tools), sealed into the barrel's lower
  socket with tape; the tube's inside diameter, length and wall measured (the model builds the same
  tube). Two lengths; the far end open, no bell.
- For each tube: a long note at a comfortable pressure (5 s, three takes); **slow ramps**: from silence
  up until it speaks, on to loud, back down until it stops (15-20 s each way), the manometer read (or,
  with CM9, logged) throughout; three ramps. Then deliberately overblown (more lip, more air): which
  register it jumps to, and back.
- Gives: a real reed's onset and offset pressures on a tube whose answer is known, its hysteresis, the
  onset's kind (does the sound grow in smoothly or jump in), the registers. If the model matches the
  cylinder and not the clarinet, the trouble is the clarinet's tube; if it misses the cylinder, it is
  the reed (CLARINET_DEPTH_PLAN.md D3).
- Claude builds: the tube in `air.py` (a `Bore` of the measured cylinder with the mouthpiece and
  barrel); the threshold extraction from audio + pressure (level and pitch against pressure, the
  depth plan's D0 measures); the comparison with the analytic thresholds and with the model's ramp.

### CM6, the slit's noise (Tier 1; D5)

- On the mouthpiece alone, then on the full clarinet (a fingered low E and a throat G), blow **just
  below** the pressure where the note speaks: hiss only, 5 s, at two or three pressures, each read.
  The close mic and the 1 m mic.
- Then long notes (CM10's) give the noise between the harmonics while playing.
- Gives: the turbulence at the reed's slit alone (the model has none: 0.3 % breath noise at the mouth),
  its spectrum and how it scales with pressure; the floor that D5's noise source is fitted to.

### CM7, the mouth's shapes and the throat (Tier 1; D6)

The user's idea. The bore barely loads the reed on the mouthpiece alone, so the airway matters most
there; on the full clarinet it matters most in the altissimo and in pitch bends.
- At one steady pressure (manometer), each vowel shape held for 4 s: "ee" (/i/), "eh", "ah" (/a/),
  "oo" (/u/), plus the user's normal playing shape; on: the mouthpiece alone, the mouthpiece and
  barrel, the full clarinet on throat Bb (written) and on one altissimo note (written C6 or D6).
- **Pitch bends by the throat alone** (jaw and lip held still): on the mouthpiece alone (it bends a
  lot), on throat Bb and on the altissimo note: the furthest down and up, slowly.
- A photo of the embouchure from the side for each setup (how much mouthpiece is in the mouth).
- Gives: what the airway does to pitch and tone, per vowel. The model's twin is direct: `tract.py`
  with the voice model's own Story area functions for /i/, /a/, /u/ (`varimu.voice.tract`). If the
  model doesn't bend and shift the way the user's mouth does, the coupling is wrong.
- Claude builds: pitch and spectral-centroid tracks per vowel; the same vowels through `tract.py` on the
  mouthpiece-alone and full-clarinet models.

### CM8, where the lip touches (Tier 1; D6)

- Lipstick or food colouring on the lower lip; play a few comfortable notes (low, throat, clarion) for
  a few seconds; take the reed off and photograph it flat against a ruler. Repeat with a firm and a
  loose embouchure, and for a loud note.
- Gives: the lip's contact position and area on the reed, so the working length (the part of the reed
  that vibrates) and the lip's footprint come from the user, not from two numbers.

### CM9, the breath as a signal (Tier 2; D7)

- Setup: the pressure sensor board on an Arduino, its tube in the corner of the mouth (through the
  trap), logging over USB; calibrated first against the water manometer (five steady pressures blown
  into both through one T). Sync: a tap on the mouthpiece at the start, which the audio and (as a
  pressure spike, if the tube is near) the sensor both see; else a short sharp puff.
- Record with pressure logged: CM5's ramps (replacing the manometer readings), CM10's long notes, and
  CM11's phrases: attacks, crescendos, breaths, vibrato if the user uses one.
- Gives: the player's control signal itself, as Pamies-Vila, Hofmann & Chatziioannou 2018 measured it,
  for D7 (drive the model with measured gestures instead of smooth ramps). Also each note's mouth
  pressure at pp / mf / ff for the loudness work (`config/woodwind/clarinet_loudness.json` today comes
  from the model's own level curve).
- Claude builds: the logger (a small Arduino sketch and a Python reader that writes a CSV beside the
  WAV), the calibration fit, the sync, and the traces as `perform` controls.

### CM10, the user's own Iowa set (Tier 1, better with Tier 2; D0, D8)

- Every chromatic note from written E3 to C6 (the range the Iowa set and the model cover), 3 s each at
  pp, mf and ff, a breath between, the pressure read or logged. About 40 notes x 3; one session, with
  rests. Then one slow crescendo and decrescendo per note for every fourth note (the level against the
  pressure).
- Gives: a reference set from this player on this instrument, analysed exactly as Iowa's is
  (`varimu/woodwind/reference.py`, `scripts/clarinet_tone.py`): tone, tuning, the noise floor between
  harmonics, the dynamic range, and with CM9 the pressure behind each.

### CM11, the bench's phrases, played (Tier 1; D0, D8)

- The invented phrases the model already plays (`scripts/reed_phrases.py --inst clarinet`, listening
  files in `reports/woodwind/phrases/clarinet/`): `chalumeau_control`, `break_up_slurred`,
  `break_down_slurred`, `fast_slurred_break`, `leaps_slurred`, `clarion_tongued_scale`,
  `clarion_tongued_repeats`, `staccato_break`, `soft_entrances`, `swell_entrances`; at p and mf, as
  written (Claude prints them as notation and tempo first). Two takes each.
- Gives: the same symptom-isolating phrases from a real player, so the bench's measures (settle times,
  the whole-note audit's breaks and wobble) have a human row beside the model's.

### CM12, the reed's stiffness by coins (Tier 2 in effort, Tier 1 in cost; D1, D2)

- Setup: the mouthpiece on its side or table up, held still; coins of known mass stacked on the reed's
  tip (a small piece of tape to keep them on); the tip opening measured (feeler gauge or backlit photo)
  for 0, 1, 2, 4, ... coins until the tip touches.
- Gives: the reed's tip stiffness in N/m and its static curve (does it stiffen as it curls onto the
  lay?), cross-checking CM2's suction.

### CM13, several reeds (Tier 1; D1, D2)

- Three strengths (for example 2, 2.5, 3) or three reeds of one box: each through CM1 (thickness), CM2,
  CM3, CM12, and played through CM4 and five CM10 notes.
- Gives: how measured stiffness, damping and geometry map to what the player hears; the physical basis
  for a reed choice in the model (a reed as a component with measured values, not a slider).

### CM14, the pressure inside the mouthpiece (Tier 3; D2, D3, D8)

The measurement reed research is built on (the mouthpiece pressure shows how long the reed stays shut
each cycle, before radiation and the room). It needs a **pressure transducer**, not a microphone: a few
kPa is about 160-170 dB SPL and would clip any mic, and the cheap barometric boards are far too slow.
A piezoresistive transducer with a few kHz of bandwidth and +-10 kPa range, mounted in a hole drilled
in a **spare** mouthpiece's side wall near the baffle; roughly $100-300 in parts. Later, if CM1-CM13
leave the reed's dynamics the open question.

### CM15, an artificial mouth (Tier 3; D1, D3)

A sealed box (a food container) with the mouthpiece through its wall, a rubber pad clamped onto the
reed as the lip (its force set by a weight or a screw), pressurised by a pump or the user's lungs, the
manometer on the box. Repeatable notes without a player; with a cheap flow sensor, the reed's measured
flow against pressure (Dalmont, Gilbert & Ollivier 2003's measurement).

### CM16, the airway's resonances (Tier 3; D6)

Fritz & Wolfe's measurement, roughly: a swept sine from an earbud through a thin tube at the corner of
the mouth, recorded through a second tube beside it, while the user holds a playing position without
blowing (and each CM7 vowel); referenced to the same with the mouth wide open. Approximate, but the
user's own airway's resonances against `tract.py`'s Story-based ones (Fritz & Wolfe: typically 0.3, 1.3,
2.3 kHz).

### CM17, a strain gauge on a reed (Tier 3; D7)

As Pamies-Vila et al.: a small foil strain gauge on a reed's vamp, read by the Arduino, gives the reed's
bending (lip force and the tongue's contact at each attack). Only if CM9's breath traces leave the
tongue and the lip the missing gesture.

## Sessions, in order

- **Session A (an evening, Tier 1):** CM0's setup, CM1, CM2, CM3, CM4, CM8. Mostly the reed and the
  mouthpiece alone; little playing. Answers the reed's static and dynamic numbers.
- **Session B (an evening, Tier 1 + two tubes):** CM5 and CM6. The key experiment.
- **Session C (an hour):** CM7, the mouth.
- **Session D (after the sensor arrives):** CM9's calibration, then CM10 and CM11 with pressure logged.
- **Later:** CM12, CM13; Tier 3 only if the results point there.

Claude's part between sessions: the analysis for each session's files, the model's twin of each setup,
the comparison folded into CLARINET_DEPTH_PLAN.md's milestone and WOODWIND_PLAN.md.

## What feeds what

| Depth plan milestone | Measurements |
|---|---|
| D0, the measures | CM10, CM11 (a human row for every measure) |
| D1, the reed quasi-static | CM1, CM2, CM12, CM13 (CM15 later) |
| D2, the reed dynamic | CM3, CM13 (CM14 later) |
| D3, the reed on a cylinder | CM5 (CM14 later) |
| D4, the mouthpiece | CM1, CM4 |
| D5, the slit's turbulence | CM6, CM10's noise floor |
| D6, the airway and the lips | CM3 (lipped), CM7, CM8 (CM16 later) |
| D7, the player's gestures | CM9, CM11 (CM17 later) |
| D8, assembled | CM10, CM11 |
| the oboe, after | the method; CM7 / CM9's airway and breath carry over in part (an oboist's pressures run higher) |

## Open decisions (the user's)

1. The kit table above (the clarinet, mouthpiece, reeds, mics).
2. If the clarinet isn't a Y250: keep the model on the Y250 and treat the user's recordings as "a real
   clarinet" (differences noted), or measure the user's instrument's holes (calipers) and build its
   twin too.
3. Tier 2 (the sensor, ~$10-30) now or after Sessions A-C.
4. Tier 3, only if the results call for it.
