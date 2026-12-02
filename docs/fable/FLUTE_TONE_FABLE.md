# Why the flute sounds like a reed, and what to build

Claude Fable 5.2, 2026-12-02, in answer to `docs/fable/HANDOFF_FLUTE_TONE.md`. Discovery only:
nothing is committed and no default changed. New code is in `varimu/woodwind/fable/`,
`scripts/fable_flute_*.py` and `tests/test_fable_flute_tone.py`. Outputs and listening files are
in `reports/woodwind/fable/flute_tone/` (its README is the listening guide).

Each claim carries a tag: **[measured]** (run in this session, the script named), **[code]**,
**[docs]** (a project plan's figure, not re-measured), **[literature]**, **[estimate]**
(derived here), **[memory]** (my recollection, unchecked). I can't hear audio, so every
judgement of sound below is a measurement. The user's ear decides.

**The user has listened twice.** After the second take: "level is sounding really good", and
the work goes into the main project (`docs/fable/HANDOFF_FLUTE_ADOPT.md`). Section 8 has
the loud end: the frequency-dependent growth was tried and dropped, and the dynamic's proper
lever was found (a scale on the jet's drive).

**First listening (section 7).** The ear confirmed the main fault: on today's jet
the soft note "sounds awful" and the loud one "the best". The level take on the measured growth
"sounds quite good", with low notes "very breathy". Section 7 has what that changed: a second
level take, and two additions to the plan (a hiss term in the search, the breath noise refitted
with WP1).

## The answer

**The model plays its soft notes with its hardest-driven jet.** The player turns a quieter
dynamic into a narrower lip opening. In this jet model a narrower opening multiplies the jet's
gain several times over, so the jet slams from side to side like a square wave. The result:
a note the player means as 4 dB softer has **15 to 29 dB more energy above 3 kHz** than one it
means as 4 dB louder, while its level is typically only 3 to 7 dB lower. A real flute does the opposite:
soft is pure, loud is rich. Phrase ends, weak beats and every note the interpretation leans
away from come out hard and buzzy. That is the "nasal", "oboe-like" note that isn't even high.

The cause is the jet's growth rate. `jet.ALPHA_I_H` is 0.4. The measurements it came from
give about 0.2 at the flute's own operating point, and the one fit of this jet model to measured
oscillation amplitudes (Ernoult's) gives 0.195 with a larger source spacing. I set those two
values, searched the cells again and left the player and the score alone. The result:
- soft notes are the pure ones and loud notes the bright ones;
- the harmonics above 3 kHz sit 3 to 9 dB over Goff's recording, where they were 11 to 19 dB
  over;
- a note's level moves 12 to 26 dB across the player's settings (the old jet: 2.5 dB for 1.9
  times the breath);
- all 276 measured notes of the Sarabande are in tune, and the second octave holds its
  register at Fletcher's own breath.

Five smaller faults sit on top of that one. All are measurable:

| # | fault | size | evidence |
|---|---|---|---|
| 1 | soft notes are the harshest (the jet's gain) | soft notes 15 dB brighter above 3 kHz than loud ones | 1.1, 1.2 |
| 2 | the whole piece is played at close-microphone mf brightness | 11-19 dB over Goff above 3 kHz, every register | 1.3 |
| 3 | high notes are far louder than low ones | +7.8 dB per octave. Goff: -0.7 | 1.4 |
| 4 | the tone round's breath noise is low-pitched | +5 to +8 dB over real flutes at 1-2 kHz | 1.5 |
| 5 | vibrato barely moves the partials | h1 and h3 swing a half to a third of a real flute's | 1.6 |
| 6 | the second octave's weak octave harmonic | 5 dB short | 1.7 |

**Why the tone round made it worse.** It left fault 1 alone and deepened it. Its cells put 22
of 27 notes at the thinnest jet on the grid, so a soft note's jet gain went higher still (D5
played 2 dB soft: -14.6 dB above 3 kHz, against -25.4 before). Its breath noise landed under
2 kHz, where it reads as rasp, not air. Breath up to 2.2 times Fletcher's put notes at the edge
of overblowing and spread the tuning (13 cents against 8.5).

**Why the numbers improved while the ear heard worse.** The searches measure held notes at one
dynamic, on eight harmonics and four wide bands. Fault 1 only shows when the dynamic moves.
Faults 2 and 3 only show against a performance. Section 2 has measures that do see them.

**What to build:** section 4. In short: adopt the measured growth (WP1), give the search a
level line and per-dynamic targets (WP2), make the player's dynamics blend soft and loud cells
(WP3), then noise, vibrato, and a frequency-dependent jet for the loud end (WP4-WP6).

## What to listen to first

`reports/woodwind/fable/flute_tone/README.md` has the order. The two that matter most:

1. `ab_dynamics_b.wav`, then `ab_dynamics_ern.wav`: G4, D5 and A5, each played soft, medium
   and loud by today's player, loudness-matched. On today's jet the soft one is the harsh one.
   On the measured growth it is the pure one.
2. `sarabande_ern_soft_plate.wav` against `reports/woodwind/flute/player/sarabande_b_plate.wav`
   and Goff. The same performance on the measured growth. Its known fault is balance: low notes
   are too quiet against high ones. `sarabande_ern_level_plate.wav` trades that for slower
   speech in the middle.

## 1. The diagnosis

### 1.1 Soft notes are the harshest ones

**In the passages [measured: `scripts/fable_flute_notes.py`, `notes_sarabande.json`].** Each
note of 0.13 s and longer is read at its own pitch. Within each pitch, brightness (the
harmonics' power above 3 kHz re all harmonics) is regressed on the note's level:

| take | brightness against level, dB per dB | r |
|---|---|---|
| `sarabande_b` ("b", before the tone round) | **-4.0** | -0.92 |
| `sarabande` ("now") | **-4.8** | -0.84 |
| the same, lips held (`sarabande_b_lips1`) | +0.5 | +0.35 |
| measured growth (`sarabande_ern_soft`) | +0.9 | +0.79 |

In "b", the Sarabande's notes from C5 up that the player marks under -1.5 dB have a median of
-20.9 dB above 3 kHz. Those it marks over +1 dB have -36.3 dB. Soft notes are 15 dB brighter.
20 % of the Sarabande's notes are marked under -1 dB.

**On held notes [measured: `scripts/fable_flute_levers.py`, `levers.json`].** The player's own
rule (`flute_player.dynamic_scales`) at -4, 0 and +4 dB on the cells:

| note, jet | level, dB SPL | above 3 kHz, dB | the jet's swing, eta / b |
|---|---|---|---|
| G4 "b" | 67.3 / 70.9 / 72.9 | -23 / -36 / -42 | 6.1 / 2.6 / 1.1 |
| D5 "b" | 72.2 / 75.6 / 79.1 | -22 / -34 / -42 | 4.8 / 2.2 / 1.0 |
| A5 "b" | 70.7 / 74.4 / 82.9 | -18 / -30 / -48 | 7.2 / 2.7 / 1.0 |
| D5 "now" | 73.1 / 76.0 / 77.2 | -13 / -23 / -38 | (clipped at 1.5) |
| A5 "now" | 79.0 / 81.9 / 81.7 | -16 / -31 / -44 | (clipped at 1.5) |
| G4 measured growth | 68.2 / 71.0 / 74.2 | -46 / -40 / -34 | 1.3 / 0.8 / 0.6 |
| D5 measured growth | 74.1 / 76.8 / 81.2 | -50 / -46 / -41 | 1.0 / 0.7 / 0.6 |

At -4 dB on today's jet, the harmonics from the 5th up are as strong as the 2nd to 4th
together (A5 "now": -0.3 dB). That is a reed's spectrum.

**The user's flagged notes [measured: `fable_flute_notes.py --piece bouree --at 24.3 25.6`].**
The Bourrée's D5 / C5 / D5 at 24.7-25.3 s: the two D5s are marked -1.4 and -0.6 dB, and their
5th-and-up harmonics re their 2nd to 4th are -4.7 and -7.9 dB. Among the take's 177 notes in
C5-F#5 that puts them at the **99th and 89th percentile**. Goff's median there is -28 dB. On
the measured growth the same two notes measure -17.5 and -17.8 dB.

**The mechanism [code].** `jet.simulate` computes the deflection's gain as
`hj / uj * math.exp(ALPHA_I_H / hj * wa)`: growth is exponential in the jet's active length
over the lip opening. `flute_player.controls` scales `lip_h_m` by the dynamic, 0.7 to 1.6.
For D5's cell (W 7.1 mm, W / h 10) [estimate]:

| lip opening | growth exponent | jet gain | the rest of the loop (h^1.5) | loop gain re the cell |
|---|---|---|---|---|
| x 0.7 (soft) | 4.27 | x 71 | x 0.59 | **+6.5 dB** |
| x 1.0 | 2.99 | x 20 | 1 | 0 |
| x 1.6 (loud) | 1.87 | x 6.5 | x 2.0 | -3.7 dB |
| x 0.7, measured growth | 2.08 | x 8.0 | x 0.59 | +0.8 dB |
| x 1.6, measured growth | 0.91 | x 2.5 | x 2.0 | +1.4 dB |

A soft note runs at W / h 14. De la Cuadra measured flautists between 2 and 10 [literature:
thesis Table 3.1].

**What a real flute does [literature, measured].** Fletcher (JASA 57, 1975, s. IV): "amplitude
variations from piano to forte are largely confined to the upper partials". Iowa's flute,
C5-F#5, pp / mf / ff: h2 -22 / -6 / 0 dB re h1, h3 -22 / -12 / -4 [measured:
`fable_flute_survey.py`, `survey.json`]. Fletcher & Douglas (JASA 68, 1980, s. I): the jet's
swing at the lip is "generally comparable with the jet width", a / b near 2 on their organ
pipe. Their source function gives each harmonic n an amplitude growing as (a / b)^n while
a / b is small. That steep growth is what makes loud playing rich. It needs the jet to work
below hard switching. The model's jet sits at 2.2-2.8 on its cells and 5-7 when soft.

### 1.2 The cause: the growth constant is twice the measured one

- **[code]** `jet.ALPHA_I_H = 0.4`. Its comment and FLUTE_PLAN.md item 13 say 0.4 "is inside
  [de la Cuadra's] measurements" and note that the flute's fundamental "lies below his plotted
  range".
- **[literature]** De la Cuadra's thesis, Fig. 2.17b and Fig. 4.11 (read from rendered pages):
  alpha_i h is 0.20 at a Strouhal number of 0.05, 0.24 at 0.1, 0.33 at 0.22, and peaks near
  0.5 at 0.45-0.65. Fig. 4.11's caption gives the axis as omega h / Uj.
- **[estimate]** The cells' fundamentals sit at omega h / Uj = 0.09-0.12 (G4, D5, A5, D6 on the
  "b" cells, from the simulated Uj). On that axis the measured growth is **0.2 to 0.25**. If the
  axis is f h / Uj instead, as the thesis text says in one place, the fundamental is at 0.014-0.018,
  below the first data point, and the growth is under 0.2. Either reading gives half of 0.4 or
  less.
- **[literature]** Ernoult's thesis (2016) s. 7.2.2, Fig. 7.3: this same jet-drive model fitted
  to a recorder's measured amplitudes of the first two components against jet speed gives
  **alpha_i = 0.195 / h and delta_d = 2.25 x (4 / pi) sqrt(2 h W)**. `jet.DELTA_D_SCALE` exists
  for exactly this and is 1.0 [code].
- **[docs]** How 0.4 got in: FLUTE_PLAN.md item 13. The search's speech cost wanted notes to
  speak within 25 periods, 0.4 did that, and the user chose its take for "faster speech".
  Section 1.3 shows the speech target was a loud note's.

The two sets raise the loop gain in different ways. 0.4 does it through the exponential, which
explodes for a thin jet. Ernoult's does it through the source spacing, which doesn't depend on
the lips. That is why the measured set fixes the direction of the dynamics.

**The test [measured: `fable_flute_search.py`, `fable_flute_floor.py`, `fable_flute_play.py`,
`fable_flute_notes.py`].** The "b" jet with `ALPHA_I_H` 0.195 and `DELTA_D_SCALE` 2.25, searched
on a grid wide enough for soft and loud cells (11340 cells, 7 minutes), register floors
measured, and both pieces played by the unchanged player:

- 27 of 27 notes C4-D6 speak in tune for both targets (1.8 and 2.5 cents rms).
- Against the soft target (the pp consensus): h1-h8 6.0 dB rms, bands 6.4. Against the mf
  target: 10.7 and 8.6. **This jet reaches a soft flute well and a loud one not yet** (WP6).
- The level a note can reach across the grid: G4 63-75 dB SPL, D5 68-82, A5 69-89, C6 65-91.
  The old jet gave +2.5 dB for 1.9 times the pressure [docs].
- Register floors: every one of D5-D6 holds at every lip opening, at 0.6 to 1.2 times Fletcher's
  median breath. On "b", five notes had no floor at all at narrow lips.
- The Sarabande, medians per register (C4-B4 / C5-F#5 / G5-B5 / C6-E6), harmonics re h1:

| | h2 | h3 | h4 | h5 | above 3 kHz |
|---|---|---|---|---|---|
| Goff | -24 / -16 / -18 / -25 | -17 / -19 / -27 / -37 | -29 / -37 / -48 / -52 | -34 / -44 / -52 / -53 | -54 / -48 / -46 / -36 |
| "b" | -8 / -15 / -23 / -28 | -6 / -20 / -22 / -27 | -18 / -27 / -36 / -37 | -26 / -30 / -30 / -37 | -35 / -30 / -27 / -26 |
| measured growth, soft cells | -15 / -21 / -24 / -31 | -20 / -27 / -30 / -33 | -34 / -45 / -53 / -55 | -37 / -37 / -47 / -49 | -45 / -43 / -43 / -33 |

- 276 of 276 longer notes within 35 cents (9.8 cents sd. Goff 9.9). Two notes with a faint
  octave below ("b" 11, "now" 22).
- The single notes speak as fast as real mf notes (table in 1.3).

What it doesn't fix: the balance between registers gets worse with these cells (1.4), and h2
and h3 in the second octave are 3-8 dB under Goff's.

### 1.3 The piece is played at close-microphone mf brightness

**[measured: `notes_sarabande.json`, `survey.json`]** Harmonics above 3 kHz, dB re all
harmonics, medians per register:

| source | C4-B4 | C5-F#5 | G5-B5 | C6-E6 |
|---|---|---|---|---|
| Goff's Sarabande | -54 | -48 | -46 | -36 |
| Iowa pp (anechoic) | -42 | -48 | -45 | -27 |
| TinySOL pp | -46 | -44 | -40 | -30 |
| Iowa mf | -32 | -30 | -27 | -23 |
| TinySOL mf | -35 | -35 | -32 | -26 |
| Syrinx (Bassingthwaite) | -32 | -29 | -31 | -24 |
| **model "b", Sarabande** | **-35** | **-30** | **-27** | **-26** |
| **model "now", Sarabande** | **-32** | **-29** | **-28** | **-26** |

The model plays Bach's Sarabande with the brightness of the brightest mf sample set. Goff plays
it with a pp sample's colour. FLUTE_PLAN.md item 12 found this on E4-B4 and built soft cells
for it. The measured player then went back to mf cells only [code: `flute_play.TONES`].

Two things pushed the cells there:
- **The target** is the mf consensus of sample libraries, recorded close [code:
  `flute_embouchure.consensus`].
- **The speech cost** is free up to 25 periods. Real flutes, measured the same way (the
  fundamental from 5 % to 70 % of its held level) [measured: `scripts/fable_flute_attacks.py`,
  `attacks.json`], ms and periods:

| source | C4-B4 | C5-F#5 | G5-B5 | C6-E6 |
|---|---|---|---|---|
| TinySOL pp | 57 (20) | 66 (41) | 56 (49) | 59 (62) |
| TinySOL mf | 46 (17) | 39 (28) | 29 (29) | 29 (31) |
| TinySOL ff | 36 (14) | 30 (22) | 19 (17) | 18 (20) |
| Philharmonia pp | 55 (20) | 45 (30) | 52 (41) | 29 (34) |
| model "b" cells | 42 (14) | 36 (23) | 26 (24) | 23 (24) |
| model "now" cells | 36 (14) | 28 (19) | 22 (21) | 22 (23) |
| measured growth, soft cells | 59 (22) | 35 (21) | 30 (29) | 23 (27) |

The model's cells speak like a real flute's ff. A real soft note takes two to three times as
long. Asking every note to speak like a loud one is what bought the over-driven jet.

### 1.4 High notes are far louder than low ones

**[measured: `notes_sarabande.json`]** Note level against pitch over the Sarabande's notes of
0.2 s and longer: Goff **-0.7 dB per octave** (r -0.07), "b" **+7.8** (r +0.90), "now" +7.4.
From C4 to C6 the model rises 15 dB and the player's dynamics move it by about 1 dB. The top of
every line is its loudest part, and the loudness match is set by it, so the low notes come out
thin. This is the user's first complaint in another form ("a high note that sounds louder and a
bit harsher than the rest").

Single anechoic notes at one marked dynamic do rise: Iowa's mf notes by 6.0 dB per octave over
C4-D6 [measured], about 14 dB from C4 to C6 [docs: FLUTE_PLAN.md item 10]. A player doesn't
play a line that way. The searches choose each note alone, with no level in common [code:
`flute_embouchure.choose`: the level term only penalizes cells 10 dB under the note's own
loudest].

On the measured growth this is the open fault. The soft search picked thick jets for the second
octave, and the line rises 14.4 dB per octave. With a level line in the cost
(`fable_flute_search.py --level 80 4 1.5 100`) it is 5.4, at the price of slow speech in
C5-F#5 (122 ms) and 12 notes with a faint octave below. WP2 is the proper version.

### 1.5 Why the tone round made it worse

**[measured, "now" against "b"]**
- **Soft notes got harsher.** `search_v8` has 22 of 27 notes at W / h 10. v5 / v4a had C5-F#5 at
  8 [`reports/woodwind/flute/embouchure/*.json`]. D5 at -2 dB: -14.6 dB above 3 kHz, "b" -25.4.
  G4 at -4 dB: -15.0, "b" -23.2. C4 at -4 dB: -11.3 [`levers.json`].
- **The breath noise is low-pitched.** The noise between the harmonics per band, dB re the
  harmonics, C5-F#5 [`survey.json`]:

| | 0.2-1 kHz | 1-2 kHz | 2-4 kHz | 4-8 kHz | 8-16 kHz |
|---|---|---|---|---|---|
| Iowa mf | -44 | -37 | -37 | -43 | -43 |
| TinySOL mf | -48 | -40 | -40 | -46 | -49 |
| "b" | -44 | -45 | -45 | -53 | -51 |
| "now" | **-41** | **-32** | -35 | -42 | -46 |

  "b" is 8-10 dB too clean above 2 kHz. "now" fixed that and overshot lower down: by 5 to 8 dB
  at 1-2 kHz and 3 to 7 dB below 1 kHz. Noise around the first harmonics is heard as
  roughness. Real breath noise is nearly level per octave from 1 to 16 kHz. The fit behind
  `JET_NOISE` used four bands whose lowest is 50-1500 Hz, so it couldn't see this [code:
  `flute_embouchure.NOISE_BANDS_HZ`].
- **Blowing at the edge of overblowing.** D5's cell has 2.2 times Fletcher's breath: f W / Uj =
  0.099 [estimate from the simulated Uj]. De la Cuadra measured the octave jump at 0.1 and
  flautists between 0.14 (loudest) and 0.23 (softest) [literature: thesis s. 3.5.1]. Pitch
  scatter over the Sarabande: 13.4 cents sd and 5 notes off by more than 35, against 8.5 and 0
  for "b". 22 notes carry a half-harmonic above -25 dB, against 11.
- **Brighter on top where it was already bright**: above 5 kHz +7 dB in C4-F#5.

What the tone round got right: the wider jet and the saturation both lower the jet's swing
(eta / b 1.2-1.5 on the cells). That is the right direction, reached by clipping the
deflection, which keeps the steep crossings. Lower growth gets there without clipping.

### 1.6 The vibrato moves the pitch, not the tone

**[measured: `survey.json`, `tone.flutter`]** Notes with vibrato in the Sarabande, medians:

| source | pitch, cents rms | h1, dB rms | h2 | h3 |
|---|---|---|---|---|
| Goff | 5.3 | 0.90 | 1.68 | 1.78 |
| Iowa, vibrato, mf | 6.9 | 0.78 | 1.89 | 2.30 |
| "b" | 5.2 | 0.53 | 1.71 | 0.87 |
| "now" | 6.0 | 0.37 | 1.48 | 0.82 |
| measured growth, soft cells | 7.6 | 0.52 | 1.16 | 1.48 |
| measured growth, level cells | 5.1 | 0.66 | 1.71 | 2.02 |

In C5-B5 the gap is wider: "b" and "now" move h3 by 0.4-0.8 dB where the real sets' medians
are 1.1-2.7. And the model needs a breath swing of +-27 to 35 % for this [code:
`flute_player.VIB_BREATH`]. Fletcher measured +-10 % moving the partials by 10 / 20 / 40 / 70 %
(C4, n = 1-4) and 20 / 50 / 50 / 50 % (C5) [literature: JASA 57, 1975, Table I]. Per percent of
breath the model's partials answer several times too weakly. On the cells, d ln a_n / d ln p
lies between -0.5 and +0.6 for h1-h4 of D5, A5 and D6 in "now" [measured: `levers.json`].
Fletcher's table implies 1 to 7. A hard-switched jet is a wave shaper: its output hardly
depends on how hard it is driven.

The measured growth brings h3 up to the real flute's. h1 stays low. This is fault 5, behind
1-4.

### 1.7 The second octave's octave harmonic

G5-B5 h2: "b" -23 dB, "now" -22, Goff -18, Iowa mf -16, TinySOL mf -19 [measured]. Five dB
short. On the measured growth it is -24 with soft cells. It is real and it is small beside
faults 1-3. Chasing it with breath and aim is what led to cells at 2.2 times the breath. WP6 is
where I expect it to come from.

### 1.8 Checked, and not the cause

- **Tuning**: "b" 8.5 cents sd over the Sarabande, Goff 9.9 (his includes the room) [measured].
- **Micro-variation**: on 85 ms frames the model's pitch jitter above 12 Hz is 0.5-0.9 cents
  and its h1 shimmer 0.04-0.06 dB. Anechoic real notes: 0.2-0.7 cents, 0.03-0.13 dB [measured:
  `survey.json`]. The model isn't too steady on this scale. Faster fluctuation wasn't measured.
- **The listening point and the plate**: not tested. Every comparison here is on the dry renders.
  The plate adds to faults 2 and 4 if it is brighter than Goff's room, which I didn't measure.
- **The consensus target's mix of sources**: the sets differ by 5-10 dB in the upper harmonics
  (table in 1.3). The bigger problem is that one dynamic is the target at all.

## 2. A metric that tracks the ear

All in `varimu/woodwind/fable/tone.py` (tested on synthetic tones:
`tests/test_fable_flute_tone.py`). The same code reads a passage in a room, an anechoic note
and a render: the pitch per 10 ms frame, every harmonic to 16 kHz, the noise between them in
five bands, the half-harmonics. `tone.by_note` pools a passage by pitch with no score.
`tone.note` reads a note at known times.

| measure | what it catches | bad | real |
|---|---|---|---|
| **`upper_re_body_db`**: h5 and up re h2-h4 | the reed's plateau on one note | the flagged D5s -4.7, -7.9 | Goff -28, Iowa mf -21 (C5-F#5) |
| **brightness against level**, dB per dB within a pitch | fault 1 over a passage | -4.0, -4.8 | Iowa pp to mf: +0.9 (C4-B4), +1.7 (C5-F#5), +3.8 (G5-B5) |
| **`above_3k_db`** per register, against the reference at the piece's dynamic | fault 2 | -27 to -35 | Goff -36 to -54 |
| **level against pitch**, dB per octave | fault 3 | +7.8 | Goff -0.7. Iowa's single mf notes +6.0 |
| **noise per band** (0.2-1, 1-2, 2-4, 4-8, 8-16 kHz) | fault 4 | 1-2 kHz -32 | -37 to -40 |
| **`vib_h_db`**: each of h1-h5 at 4-8 Hz | fault 5 | h3 0.4-0.9 dB | 1.1-3.1 dB |
| **rise**, 5 % to 70 % of the fundamental, by dynamic | the speech target | every note 14-24 periods | pp 20-60, mf 17-31, ff 14-25 |
| `sub_db`: the half-harmonics | the octave below under a note | above -25 dB | (not readable in a room) |

How they did on what the user heard:
- The Bourrée's nasal D5s rank at the 99th and 89th percentile of their register on
  `upper_re_body_db`. On h2 re h1, the measure the tone round chased, they are ordinary
  (32nd and 64th percentile).
- "b" against "now": brightness against level -4.0 to -4.8, noise at 1-2 kHz -45 to -32 dB,
  above 5 kHz +7 dB, half-harmonic notes 11 to 22, tuning 8.5 to 13.4 cents. All five
  move the way the user heard. The searches' own h1-h8 distance improved.

Limits. Goff's recording is a room and a lossy file: its noise and half-harmonic figures mean
nothing, and its brightness-against-level slope is blurred by reverberation (+0.1). Its harmonic
levels per note and its level against pitch are usable. Iowa's pp against mf is the cleaner
reference for how colour follows the dynamic. The noise measure has a floor of -54 dB re the
harmonics (window side lobes).

## 3. The experiments

| experiment | script | result |
|---|---|---|
| every source's tone per note | `fable_flute_survey.py` -> `survey.json` | 1.3, 1.5, 1.6 |
| passages note by note against Goff | `fable_flute_notes.py` -> `notes_*.json` | 1.1, 1.4 |
| the levers on held notes | `fable_flute_levers.py` -> `levers.json` | 1.1, 1.6 |
| the same on Ernoult's constants | `fable_flute_levers.py --variant "ern_g4=b:ALPHA_I_H=0.195:DELTA_D_SCALE=2.25"` -> `levers_ernoult.json` | the direction flips (1.1's table) |
| real flutes' speech | `fable_flute_attacks.py` -> `attacks.json` | 1.3 |
| the player with the lips held | `fable_flute_play.py --rule lips1` -> `sarabande_b_lips1` | slope -4.0 -> +0.5, brightness unchanged, level sd 1.2 -> 0.6 dB |
| a search on the measured growth | `fable_flute_search.py --name ern --set ALPHA_I_H=0.195 DELTA_D_SCALE=2.25` | 1.2 |
| the same cells chosen along a level line | `... --reuse --level 80 4 1.5 100 --tag _level` | 1.4 |
| register floors for those cells | `fable_flute_floor.py --emb search_ern_pp` | 1.2 |
| both pieces on the measured growth | `fable_flute_play.py --emb search_ern_pp --emb-dir ... --floors ... --breath-from-cells` | 1.2 and below |
| short A/Bs | `fable_flute_ab.py` | the listening files |

The takes against Goff [measured: `notes_sarabande.json`, `notes_bouree.json`]:

| take | above 3 kHz per register | level against pitch | brightness against level | tuning sd | faint octave below |
|---|---|---|---|---|---|
| Goff, Sarabande | -54 / -48 / -46 / -36 | -0.7 | (room) | 9.9 | (room) |
| "b" | -35 / -30 / -27 / -26 | +7.8 | -4.0 | 8.5 | 11 of 276 |
| "now" | -32 / -29 / -28 / -26 | +7.4 | -4.8 | 13.4 | 22 |
| lips held | -34 / -29 / -27 / -23 | +7.8 | +0.5 | 8.6 | 10 |
| measured growth, soft | -45 / -43 / -43 / -33 | +14.4 | +0.9 | 9.8 | 2 |
| measured growth, level | -44 / -44 / -47 / -43 | +5.4 | +0.4 | 6.4 | 12 |
| Goff, Bourrée | -53 / -49 / -45 / -35 | +1.8 | (room) | 12.0 | (room) |
| "now", Bourrée | -31 / -27 / -29 / -25 | +7.8 | -1.4 | 11.1 | 19 of 120 |
| measured growth, soft, Bourrée | -44 / -42 / -43 / -31 | +14.9 | +0.8 | 7.9 | 1 |
| measured growth, level, Bourrée | -44 / -44 / -45 / -39 | +4.7 | -0.2 | 4.8 | 15 |

What the prototypes are and aren't. They use the unchanged player, including its vibrato swing
calibrated on the old jet (on the measured growth it gives 7.6 and 5.1 cents, Goff 5.3) and its
dynamic rule. Their cells come from one search with the old cost. No breath noise was refitted:
the measured-growth takes have the "b" flute's too-clean top. They show that the direction and
the colour come right with two constants. They aren't a finished flute.

## 4. The plan

In order. WP1-WP3 are the tone. Each says what to check, with the measures of section 2.

### WP1. The measured growth becomes the flute's jet

- **Change**: `jet.ALPHA_I_H` 0.195 and `jet.DELTA_D_SCALE` 2.25. Source: Ernoult's thesis 2016
  s. 7.2.2 (a recorder: provisional for a flute's lips). De la Cuadra's Fig. 2.17b supports the
  growth at the flute's Strouhal number. No Rust change: `flute.rs` already takes both.
- **Fit two more constants while re-searching**, each against the per-note descriptors of Iowa
  and TinySOL at pp, mf and ff (`survey.json`) and Goff's passages:
  - `GAMMA`: 0.4 now. De la Cuadra measured cp / Uj 0.5 for a short channel and 0.3 for a long
    one (thesis p. 30, Fig. 2.14). Lips are a short channel. Ernoult fitted 0.498. Try 0.5.
  - `B_OVER_H`: 0.75 in "b". De la Cuadra measured b / h 0.45-0.5 at the exit (s. 2.3.1). On a
    weakly driven jet this sets how fast the harmonics grow with the dynamic.
- **Keep off**: `ETA_SAT` and the 2.2 x breath. Neither is needed once the swing is near 1.
- **Check**: the lever table (`fable_flute_levers.py`) must show louder = brighter on every
  note. The passage slope must be >= 0. Brightness per register within 5 dB of the reference
  at the piece's dynamic. C4-E4 must stay off the aeolian regimes (they did: 27 of 27).
- **Expected**: what `sarabande_ern_soft` measures, before WP2 balances it.

### WP2. The search: a level line, targets per dynamic, real speech

The cost in `flute_embouchure.choose` picked the over-driven cells. Change it:
- **Level is part of the target.** Per dynamic, a level line across the notes: the cell's level
  at 1 m against a line through C5. Fit the line's height per dynamic to Iowa's steps (mf - pp
  10.6 dB, ff - mf 1.7 dB: its non-vibrato files, medians over C4-D6 [measured]) and its slope
  to a choice between Goff's 0 and single notes' +6 dB per octave (question 2).
  `fable_flute_search.level_chooser` is a first version.
- **Three cell sets**, pp, mf, ff, each against its own consensus and its own level line. One
  grid run serves all three (`--reuse` chooses again from saved rows).
- **Tone distance on the measures of section 2**: add `above_3k_db` and `upper_re_body_db`
  (harmonics to 16 kHz) to h1-h8. The four wide bands can go.
- **Speech by dynamic**: free up to the real flute's rise at that dynamic (1.3's table: about
  50 periods pp, 30 mf, 20 ff, measured 5 % to 70 %), not 25 periods from the breath's start
  for all.
- **Start over the note before.** FLUTE_PLAN.md already owes this. The level-line cells show
  why: 12 notes with a faint octave below. Score a cell on a two-note phrase, as
  `flute_register_floor.py` plays it, not from silence.
- **Check**: level against pitch in a rendered passage near the chosen slope. Rise times inside
  the real ranges. No note above -25 dB on `sub_db`.

### WP3. The player: a dynamic is a colour and a level

- **Blend cells by the dynamic** (the oboe's pattern, already FL2's stated design): the
  interpretation's dB picks a point between the pp, mf and ff cells, and the breath, lips, aim
  and jet length all come from the blend. Drop `dynamic_scales`' equal scaling of breath and lip
  opening.
- **A piece has a base dynamic.** The Sarabande sits at p to mp (Goff's colour is the pp sets').
  The style or the score should say so. A dance at mf is brighter.
- **What a flautist does in a diminuendo** [literature: de la Cuadra s. 3.5.1, Fig. 3.5]: the
  pressure falls a lot, the jet shortens to hold the pitch, the flow falls, and f W / Uj goes
  from 0.14 (loud) to 0.23 (soft). Use that as the check on the blended controls. A cell
  outside 0.12-0.25 is suspect.
- **Hold the pitch with the coverage.** On the measured growth the pitch follows the breath
  more (G4 +28 cents at +4 dB on fixed cells). Each cell has its `cents_per_mm` of coverage.
  Blending tuned cells covers most of it. Check the tuning sd stays under 10 cents.
- **Check**: brightness against level >= 0 and near Iowa's pp-to-mf rate (+1 to +2 dB per dB
  below G5). Level sd over a passage toward Goff's 3 dB (the model has 1.2-1.6).

### WP4. The breath noise, refitted where the ear hears it

- Fit `JET_NOISE`'s level and colour on the five bands of `tone.NOISE_BANDS`, harmonics masked
  +-70 Hz, against Iowa and TinySOL at each dynamic: about -37 to -45 dB re the harmonics in
  every band from 1 to 16 kHz, a few dB lower at pp.
- The present colour (two poles at 700 Hz) is 5-8 dB heavy at 1-2 kHz. Move the corner up or
  add a high-pass on the flux noise.
- Refit after WP1: a weakly driven jet passes noise differently. The measured-growth takes
  already read -45 / -45 / -47 / -44 / -40 dB with only the position turbulence.
- Keep the pulsing. It wasn't tested here.

### WP5. Vibrato

- Recalibrate on the new jet: set the breath swing from Fletcher's +-10 % upward until the pitch
  depth meets the style's, and read `vib_h_db` against Goff and Iowa's vibrato set (1.6's
  table).
- If h1 stays short (0.5-0.66 dB against 0.8-0.9), add the lips to the vibrato. The oboe's
  vibrato already moves breath and lips together (`varimu/woodwind/vibrato.py`).
- **Check**: h1 / h2 / h3 within 30 % of Goff's 0.9 / 1.7 / 1.8 dB at his pitch depth.

### WP6. A jet whose growth follows frequency (for the loud end and the octave harmonic)

**Tried and closed: section 8.1.** It brings the aeolian regimes back and raises the upper
harmonics, not the body. The loud end comes from the drive's scale instead (section 8.2).
What follows is the idea as first written.

- **The physics [literature: de la Cuadra Figs 2.17b, 4.11, 4.12].** The jet doesn't low-pass
  through the harmonics. Its growth rises from the fundamental to a peak and cuts off above:
  alpha_i h = 0.20, 0.24, 0.27, 0.33, 0.40, 0.45, 0.50, 0.50, 0.45, 0.33 at omega h / Uj =
  0.05, 0.10, 0.15, 0.22, 0.30, 0.40, 0.50, 0.65, 1.0, 1.1, and zero near 2 (read by eye, +-0.03).
  His Fig. 4.12 shows the resulting filter for Uj 20 m/s, h 1 mm: +15 dB at 150 Hz, +27 dB at
  2 kHz, falling steeply above 3 kHz.
- **For a flute cell** (omega h / Uj about 0.1 at the fundamental, wa / h 7.5) [estimate]: the
  jet's gain is +5 / +10 / +14 dB over the fundamental's at h2 / h3 / h4 and +17 dB at the peak
  (h5-h6). Nothing grows past about the 20th harmonic. The edge's averaging takes back about
  2 / 6 / 13 dB at h2 / h3 / h4 and has its first null at the peak. Net, h2-h4 would sit a few
  dB over the fundamental's gain. Today they sit 2 to 13 dB under it.
- **Why it matters.** With a flat gain the harmonics are only what the tanh makes of the
  fundamental. With their own gain, the harmonics below the tube's cutoff become loops close to
  oscillating on their own. Their phase turns n times as fast with the breath as the
  fundamental's does. That would give the body harmonics (h2-h4, the weak octave harmonic), and
  a sensitivity to breath that grows with n, as in Fletcher's Table I.
- **The risk** is the one FL0 met: the upper resonances taking over (aeolian regimes). The
  edge's averaging stays for that reason.
- **How to build it.** In `jet.simulate`, the deflection is `gain * v_del`, with `v_del` a
  boxcar over the window's velocity history around the delay. Replace the boxcar by a symmetric
  kernel around the same delay whose response is
  `exp((F(omega h / Uj) - ALPHA_I_H) * wa / h)` times the boxcar's sinc, F the table above. The
  kernel is about +-0.2 ms wide and the delay is 0.2-0.9 ms, so it stays causal: check the
  shortest delays (D6). Prototype in Python on held notes with a fixed kernel per note. For
  Rust: a kernel table over `Uj / h` and `wa / h`, interpolated per sample.
- **Fit**: none first. Then one scale on F if the fundamental's growth needs to stay at
  WP1's 0.195.
- **Check**: C4-E4 stay in register. The mf consensus within 7 dB (WP1 reaches 10.7). h2 in
  G5-B5 toward -17. d ln a_n / d ln p rising with n.

### WP7. Only if WP1-WP6 leave thin jets wrong: a jet that spreads

Fletcher & Douglas (s. II): "As the jet spreads downstream from the flue V0 decreases and b
increases". With b(x) = b0 + s x, the growth integrates to (A / s) ln(b_edge / b0) and a thin
jet's gain grows as a power of W / h, not exponentially. `jet.JET_SPREAD` is a start. The
spreading rate is unmeasured for lips (0.1 for a turbulent plane jet [memory]). WP1 removes most
of the need.

### What I would stop doing

- Fitting held notes at one dynamic on h1-h8.
- Raising the breath or the aim for h2. The 2.2 x cells sit on the octave jump.
- `ETA_SAT`: it clips a symptom.

## 5. Questions for the user

1. **Is Goff's Sarabande the colour you mean by "soft like a real flute"?** If so, the base
   dynamic of a slow movement is p and the mf colour is for where the music asks. The measured
   growth gives that soft colour now. The loud end needs WP6.
2. **How level should a line be?** Goff plays low and high notes at the same level. Single
   notes rise 6 dB per octave. `sarabande_ern_soft` (rising) against `sarabande_ern_level`
   (nearly level) is that choice, with the caveats in the README.
3. **Speech.** A real soft note takes 45-65 ms to speak, about twice a loud one. Is that
   acceptable for soft notes? "Faster speech" is what bought the hard jet.
4. **`ab_dynamics_b.wav`**: do you hear the first of each three as the harsh one? If not, the
   measure and the ear disagree and the diagnosis needs another look before anything is built.

## 6. The handoff's hypotheses, one by one

1. **The jet is a flat-gain delay**: true, and it should stay one. The measured (laminar)
   growth rises through the harmonics, and putting it in makes the flute unstable and
   reedier (section 8.1). The error was the gain's size (1.2).
2. **Every nonlinearity is odd-symmetric**: true and minor. With the jet's swing near 1 the aim
   alone gives h2 (Fletcher & Douglas). The 5 dB gap in the second octave is left for WP6.
3. **The vibrato**: confirmed as a fault (1.6), behind the first four.
4. **The measurement and the target**: confirmed, and the largest part of why the numbers and
   the ear disagreed (section 2, 1.3). The listening point and the plate weren't tested.
5. **The player's dynamics and the grid's corners**: confirmed as the main fault (1.1). The
   corners were the search compensating for a speech target no soft note meets.
6. **Smaller items** (jet spread, the dead interval, the edge's geometry, the head's cone, the
   wall losses above 8 kHz): not tested. WP7 covers the spread.

## 7. After the user's listening (2026-12-02)

What the user heard, and what the measurements say about each.

| the user | measured | meaning |
|---|---|---|
| `ab_dynamics_b`: "the first one sounds awful, and the third the best" | above 3 kHz, soft / medium / loud: G4 -23 / -36 / -42 dB, D5 -22 / -34 / -42 | fault 1 confirmed by ear |
| the same file's last three (A5): "the third flips up an octave" | the first two carry a tone an octave below, 7 to 9 dB under the note, and are read as A4. The third is read as A5 | the first two sound an octave low. The old A5 cell splits at its own breath |
| `ab_dynamics_ern`: "each one progressively more pitched up" | G4 388 / 393 / 398 Hz, D5 585 / 587 / 594, A5 880.5 / 880.8 / 887.7 | the pitch follows the breath on fixed cells. A player corrects with the coverage |
| "the last one sounds breathier" | noise at 8-16 kHz re the harmonics, G4: -41 / -35 / -30 dB | the turbulence was set for the old jet |
| `sarabande_ern_level`: "quite good, but the low notes are very breathy" | D4's noise above 4 kHz is 18-21 dB over real flutes', F4's 8-13 dB | the level line picked wide lip openings for C4-F4, and the turbulence is too bright |
| `sarabande_ern_soft`: "the notes switch volumes pretty dramatically" | +14.4 dB per octave | fault 3, as section 1.4 said |

[measured: the A/B files read back per note with `tone.by_note`; `levers.json`;
`scripts/fable_flute_noise.py` -> `noise_fit_turb.json`]

**What I changed in the prototype** (new files only):

- **The noise [measured: `fable_flute_noise.py`].** The measured-growth takes had one noise
  source, the jet's position turbulence at 0.003 b. On this jet no level or corner of it fits
  real flutes: the best of 20 settings is 8 dB rms off, 5 dB too bright at 8-16 kHz and 5 to
  8 dB short under 4 kHz. The flux noise (`jet.JET_NOISE`, pulsed) over a low position
  turbulence does fit: **turbulence 0.0005 b, `JET_NOISE` 0.008, `JET_NOISE_HZ` 1500** gives
  4.4 dB rms over six notes and the bands from 1 kHz up, with mean errors of -2.6 / +1.9 /
  -2.8 / +0.5 / -0.7 dB per band (design: fitted to the median of Iowa and TinySOL at pp and
  mf). The tone round's 0.06 at 700 Hz was fitted on the old jet and is about 15 dB too much
  here.
- **The low cells [measured: `fable_flute_search.py --level 80 4 1.5 100 1.0`].** A hiss term
  in the chooser (cost per dB of noise above 4 kHz over the target's) moves C4-F4 from W / h
  4-6 to 10. A wide, weakly driven jet carries a lot of air and makes little tone. Used for
  every note it also slows D#5-F5 to 160-220 ms, so the second take uses it for C4-F4 only
  (`search_ern_pp_level3.json`).
- **The take: `sarabande_ern_level2`, `bouree_ern_level2`.** Noise per band in the Sarabande,
  dB re the harmonics, medians (0.2-1 / 1-2 / 2-4 / 4-8 / 8-16 kHz):

| | C4-B4 | C5-F#5 |
|---|---|---|
| first level take | -56 / -51 / -47 / -45 / -41 | -49 / -53 / -49 / -47 / -43 |
| second level take | -52 / -42 / -43 / -47 / -48 | -45 / -45 / -44 / -49 / -51 |
| Iowa pp | -42 / -41 / -39 / -47 / -45 | -44 / -42 / -44 / -49 / -50 |
| Iowa mf | -46 / -40 / -36 / -41 / -42 | -44 / -37 / -37 / -43 / -43 |

  Its other figures hold: harmonics above 3 kHz -46 / -48 / -50 / -43 dB per register, level
  against pitch +5.9 dB per octave, brightness against level +0.6, tuning 6.3 cents sd, 11
  notes with a faint octave below. Still off: D4 is 8 to 12 dB breathier than a real one, A5
  and up are 6 to 8 dB too dry above 2 kHz, and C4-F4 are 3 to 5 dB quieter than in the first
  level take. In the Bourrée the brightness-against-level slope is slightly negative (-0.4,
  r -0.51) on these cells: check it again after WP2.
- **The pitch [measured: `fable_flute_ab.py --only tuned`].** `ab_dynamics_ern_tuned.wav`
  plays the nine notes on the second take's flute with the coverage chosen per note from three
  trial coverages. Eight of nine land within 5 cents. The soft G4 stays 12 cents flat with the
  window at the widest the searches allow (1.15 x 3.9 mm). The loud note is still the
  breathier: noise at 8-16 kHz rises 10 to 14 dB over the 8 dB of dynamic. Iowa's rises 8 to
  13 dB from pp to ff, over about 12 dB of level.

**What it changes in the plan.**

- **WP1 takes the noise with it.** Setting the measured growth without refitting the noise
  gives breathy low notes. Start from turbulence 0.0005 b and `JET_NOISE` 0.008 at 1500 Hz,
  and refit per dynamic in WP4.
- **WP2's cost needs a hiss term**, on the five bands of `tone.NOISE_BANDS`, and its grid
  should offer more than one way to a level: on the measured growth the wide lip opening is
  the loud, fast-speaking, breathy cell and the narrow one the clear, quiet, slow one. The
  low register needs the clear one.
- **WP3's coverage rule works** on eight of nine notes. Soft low notes need another lever
  too (a little more breath, or the jet's length).
- **The A5 split on the old jet** is one more reason not to tune the old cells further.

## 8. The loud end: one idea tried and dropped, one found (2026-12-02)

The user approved the second level take and asked for it in the main project
(`docs/fable/HANDOFF_FLUTE_ADOPT.md` is the build's handoff to Claude Opus 5.5). That take is
a soft flute. This section is about the rest of the dynamic range.

### 8.1 WP6 tried: the measured growth curve doesn't work on this jet

[measured: `scripts/fable_flute_growth.py` -> `growth.json`; `varimu/woodwind/fable/jetfreq.py`]

`jetfreq.simulate` is `jet.simulate`'s Python loop with the deflection filtered by a kernel
around the jet's delay, as WP6 specified. With the flat growth through the same kernel path it
equals the Rust engine on every figure, so the path is sound. With de la Cuadra's curve:

- **At the curve as measured** (scale 1.0): C4, E4 and G4 leave their notes for an upper
  resonance and A5 jumps to another regime. D5 and D6 hold. This is FL0's aeolian takeover.
- **At 0.8** (the fundamental kept at Ernoult's growth): C4 still leaves. The others hold, but
  the wrong things move. The fundamental's loop is a little weaker (E4's swing 1.0 -> 0.7 b),
  so h2-h4 fall (E4 h3 -24 -> -30 dB, h4 -26 -> -38; G4 h3 -23 -> -40) while the harmonics
  from the 5th up rise against them (E4 -26 -> -20 dB, A5 -26 -> -18, D6 -21 -> -13). That is
  the reed's plateau again, not the body.

So a growth that rises through the harmonics makes this flute less stable and more reed-like.
The curve was measured on laminar jets at 3 m/s (Reynolds 200). A flautist's jet runs at
2000-3000 and is partly turbulent, and short waves on it lose their coherence [estimate: the
reason FL1's jitter suppressed the same regimes]. Its growth at high frequency must be well
under the laminar curve. **Keep the flat growth with the edge's averaging. WP6 is closed.**

### 8.2 Found: the dynamic belongs on the drive's scale

[measured: `scripts/fable_flute_width.py` -> `width.json`, `width_pitch.json`,
`width_mf_rows.json`]

The model's jet is two-dimensional. Its lip opening h is the jet's thickness, and the player
used it for loudness. Thickness sets the growth along the jet, which is what went wrong. A
flautist's lip opening is a slit, and what changes with the dynamic is mostly its area and
the flow (Fletcher 1975 s. III: "a universal adjustment of the lips to increase the cross
section of the jet when a forte level is required"; de la Cuadra s. 3.5.1: the flow follows the
dynamic) [literature]. In Verge's source the pressure across the window is the jet's flux over
the window's area. A jet covering more of the window's width drives it proportionally harder
and grows the same. That is a scale on the source, the same factor as `jet.DELTA_D_SCALE`.

Each note held on its cell with that scale times x (x = 1 is the approved take):

| | x 0.7 | x 1.0 | x 1.4 | x 2.0 | x 2.8 | Iowa pp / mf / ff |
|---|---|---|---|---|---|---|
| G4 level, dB SPL | 66.3 | 70.0 | 72.8 | 75.4 | 77.9 | (steps 10.6, 1.7 dB) |
| G4 h3 re h1, dB | -37 | -23 | -14 | -9 | -5 | -9 / -3 / +4 |
| G4 h4 | -41 | -31 | -25 | -21 | -19 | -18 / -10 / -7 |
| G4 speech, ms | 113 | 69 | 47 | 34 | 26 | real pp 57, mf 46, ff 36 |
| A5 level | 69.7 | 78.3 | 83.2 | 86.8 | 89.4 | |
| A5 h2 | -35 | -26 | -22 | -19 | -18 | -20 / -21 / -5 |
| A5 h3 | -45 | -35 | -30 | -25 | -21 | -30 / -31 / -17 |
| A5 speech, ms | 166 | 78 | 47 | 31 | 24 | real pp 56, mf 29, ff 19 |

- **Louder is richer and speaks faster. Softer is purer and speaks slower.** Both directions
  are a real flute's, and the level moves 19 to 29 dB per note.
- **The breath noise keeps its share** (G4: -43 to -46 dB at 4-8 kHz from x 0.7 to 4), because
  it scales with the same flux.
- **The mf target is reached.** The best in-tune cell per note against the mf consensus, on
  14 notes C4-D6: h1-h8 9.1 dB rms at x 1.0, 7.0 at 1.4, 4.3 at 2.0, **3.6 at 2.8** (bands 9.5
  / 7.6 / 6.1 / 4.7; the resolved weights). For scale, the old jet's `search_v4a` measured
  5.3 with equal weights. Speech at x 2.8 is 34 ms (median), a real mf note's.
- **Every note C4-D6 stays in its register** from x 0.8 to 2.8, except C#4's cell (to 1.0).
- **The pitch moves** with the drive: under 12 cents at x 2 below F5, up to +16 to +33 cents
  at x 2.8 in G#5-C#6. The coverage corrects it: 0.7 to 2.2 cents per 1 % of the window.

What x is, physically, is only half settled. A jet narrower than the window gives x below 1.
Reaching mf needs 2 to 2.8 times Ernoult's recorder value, so a flute's absolute loop gain is
that much higher than the recorder fit says. Two things in the model would account for about
2.3 between them [estimate]: Fletcher's dead interval, which takes 1.8 mm off the growing
length (x 1.65 at W / h 10), and the growth at the flute's own Strouhal number, 0.24 against
the fitted 0.195 (x 1.4). I didn't separate them. What is established is the lever: **the
dynamic scales the source and leaves the growth exponent alone.**

### 8.3 The passage: `sarabande_ern_width`

`fable_flute_play.py --rule width`: the approved take's cells, breath and lips fixed, and the
interpretation's dynamic on the drive (x = 1.4 at the piece's level, the dynamics stretched
1.5 times, x kept within 0.9-3), with the coverage holding each note's pitch from
`width_pitch.json`. It runs on the Python loop (4.7 minutes for the Sarabande).

[measured: `fable_flute_notes.py`, `notes_sarabande.json`]

| | approved take (`ern_level2`) | `ern_width` | Goff |
|---|---|---|---|
| brightness against level, dB per dB | +0.6 (r +0.38) | **+1.5 (r +0.88)** | (room). Iowa +0.9 to +3.8 |
| level within a pitch, sd | 1.4 dB | **2.2 dB** | 3.1 dB |
| tuning sd | 6.3 cents | **4.8 cents** | 9.9 |
| notes with a faint octave below | 11 | 8 | (room) |
| level against pitch, dB per octave | +5.9 | +7.7 | -0.7 |
| above 3 kHz per register | -46 / -48 / -50 / -43 | -45 / -43 / -44 / -35 | -54 / -48 / -46 / -36 |
| h2 / h3 / h4 re h1, C5-F#5 | -21 / -33 / -45 | -18 / -25 / -37 | -16 / -19 / -37 |
| h2 / h3 / h4, G5-B5 | -27 / -37 / -57 | -22 / -31 / -48 | -18 / -27 / -48 |
| vibrato: pitch; h1 / h3 | 5.1 c; 0.63 / 1.89 dB | 6.6 c; 0.45 / 0.99 dB | 5.3 c; 0.90 / 1.78 dB |

The second octave's harmonics are the closest to Goff's of any take, the dynamics are half
again as wide with the colour following them the right way, and the tuning is the best yet.
Two things got worse. The balance tilts back toward the top (+7.7 dB per octave): the drive
raises the second octave's level faster than the low register's, so the level line has to be
part of how x is chosen per note. And the vibrato moves the partials less on a harder-driven
jet (h3 0.99 dB against 1.89): recalibrate it, or put part of it on x.

### 8.4 What to build

- **The engine: one per-sample control.** `JetControls.drive` (default ones), multiplying the
  source: in `jet.simulate`, `dp_src = JET_SIGN * rho_j * delta_d / wj * (g_now - g_prev) / dt
  * drive[i]`, and the same line in `flute.rs` with one more column in the per-sample array.
  Test: a constant drive x equals `DELTA_D_SCALE` times x (the prototype against the Rust
  engine: 1.5e-14).
- **The search:** x is a grid axis (0.7 to 2.8). pp cells sit near x 1, mf near 2 to 2.8. Each
  dynamic's cells are chosen at their own x, along their own level line.
- **The player:** the dynamic moves x between the cells' values, with the coverage holding the
  pitch. This replaces the lip-opening rule and most of the breath's part in the dynamic.
- **The noise** needs no rule of its own: it follows the flux.
- **Also found:** `jet.simulate`'s Python loop raises `OverflowError` at `math.cosh(arg)` with
  the pulsed flux noise when a tongue throttles the jet while the window still moves. The Rust
  loop gets 1 / inf = 0 there. Clamp the argument in the Python loop (`jetfreq.COSH`).

## Appendix

**Code** (all new):
- `varimu/woodwind/fable/tone.py`: the measures. `jetx.py`: held notes under temporary jet
  constants (`consts` restores them), and a look inside the jet.
- `scripts/fable_flute_survey.py`, `fable_flute_notes.py`, `fable_flute_levers.py`,
  `fable_flute_attacks.py`: measurements.
- `scripts/fable_flute_search.py`, `fable_flute_floor.py`, `fable_flute_play.py`,
  `fable_flute_ab.py`: the search, floors and renders on other constants, written beside the
  flute's own files. They call `flute_embouchure`, `flute_register_floor` and `flute_play`
  with their output folder pointed at `reports/woodwind/fable/flute_tone/`.
- `tests/test_fable_flute_tone.py`: 4 tests, passing. `tests/test_flute.py`,
  `test_flute_rust.py` and `test_performance.py` pass unchanged (31 in all).

**Things to know before building on this.**
- `sarabande_b_player`, my re-render of "b" through `fable_flute_play.py --rule player`,
  measured identical to `player/sarabande_b.wav` on every figure, so the play script reproduces
  the player. I deleted the duplicate.
- `fable_flute_floor.py` defines a floor as the bottom of the longest run of breaths that hold.
  The flute's own script asks that every higher breath hold too. On the wider grid E5 and F5
  leave their register at 2.2 x after a fourth below, which is a ceiling, and the stricter rule
  gave them no floor.
- A `--reuse` run of the search must restore the saved run's jet constants, or the coverage
  tuning silently runs on the defaults. The script does this now. An early run of mine didn't,
  and wrote wrong figures that the next run overwrote. The saved `search_ern_*.json` files are
  from correct runs: their `global` blocks carry `ALPHA_I_H` 0.195 and `DELTA_D_SCALE` 2.25.
- The measured-growth search kept `GAMMA` 0.4 and `B_OVER_H` 0.75. Its grid's widest lip opening
  is W / h 4, and the second octave's soft cells sit on it: widen the grid in WP2.
- De la Cuadra's growth figures were read from pages rendered in this session
  (`cache/woodwind/sources/flute/papers/delacuadra2005_thesis/`, pdf pages 53 and 110-111).
  His jets were laminar, at 3 m/s. A flautist's is faster and partly turbulent.
- Ernoult's constants are a recorder's. They are the only fit of this model to measured
  amplitudes that I found in the project's sources.
