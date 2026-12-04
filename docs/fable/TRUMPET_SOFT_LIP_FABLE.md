# Lips that play softly, steadily and in tune: findings and a prototype

Written 2026-12-03 by Claude Fable 5.2, answering `docs/fable/HANDOFF_TRUMPET_SOFT_LIP.md`, in the
trumpet worktree (branch `trumpet`). Nothing is committed. `brass.py`, `trumpet.py`, `tuba.py` and
`air.py` are untouched. I have not listened to anything (I can't); the renders are for the user.

**Status (2026-12-03, after the user listened): the door lip is to be adopted in full, as it is.**
The user on the Air excerpts: today's lip at soft "doesn't even make a sound for a lot of the
take", the door "has fairly consistent notes"; "we can go ahead and adopt door fully". For the
adopting session this changes section 7: step 1 is done, step 2 (the wider, freer door) is no
longer a gate but a later option to bring to the user with renders, and step 3 onward is the
work. Nothing in the code is adopted yet: `lip_soft.DOOR` is still a prototype beside
`trumpet_lab.LIP`, and nothing is committed. The user was told what the door costs at mf (more
fundamental, 1-3 dB further from Iowa mf, 8-10 dB(A) quiet per breath: sections 5.5, 5.6) and
chose it knowing that; the breath's mapping (step 3) is where the loudness is made up.

**Adopted 2026-12-03/04** (docs/TRUMPET_PLAN.md TP5 "The door lip adopted"): `trumpet_lab.LIP` is
`DOOR`, with its own slide, table, breath map and player; this write-up's numbers are the
prototype's, as run then. One finding there revises section 5.6's reading: matched in level to
F&T's player at Iowa's mf - pp step, the door's mf breath is 1.35-1.9x, under the 2.5x used here.
**Then the wider, freer door (section 5.6) was adopted, 2026-12-04** (the user: "I like wide door a
lot"), after the same fits and renders: `trumpet_lab.LIP`; `DOOR` is the record `LIP_DOOR`.

## The short version

- **One cause, two parts.** In the trumpet's lip the cup's pressure reaches the opening through
  two terms of opposite character that share one resonance, and the balance between them moves
  with the breath. So the lips' phase at the note moves with the breath, and the pitch follows.
  At firm tensions the two terms each support a regime of their own (the horn's peak, and one
  between two peaks): those are the "two resonances at once". The opening is also 3-8 times too
  large at the heights where soft notes live, which loads the horn (its Q divided by 2-6) so it
  cannot hold the pitch against the lips.
- **What players' lips have** (two measurements already on disk): the *opening's* strongest
  resonance is outward striking and well under the note, with a weaker inward one above it
  (Newton, Campbell & Gilbert 2008), and the opening is eye-shaped, its area going as the height
  squared at small openings (Bromage 2007). Between the two resonances both act in phase with the
  cup's pressure, so the note sits on the horn's peak whatever the breath.
- **The prototype, the "door lip"** (`lip_soft.DOOR`; two new `Lip` options, `swing_open` and
  `lever`, in `lips.py` and `brass.rs`, off by default, Rust within 1e-9 of Python in the tests):
  the swing opens the aperture, the resonances laid out as measured, the eye-shaped
  area, a soft contact. With **one lip tension per note for every dynamic** (31 of 31 notes have
  one):
  - soft to mf the pitch moves -10 to +13 c on ten notes, median -3 c (today's lip +20 to +73,
    median +44; Iowa -2); mf to f median -2 c (today's +9; Iowa +10);
  - played as the player plays (three tongued notes, the middle 2 or 3 dB down in breath): 84 of
    100 cells sound, are steady and in tune within 15 c, at soft breaths 9-10 of 10 notes
    (today's lip: 1 of 48, as the handoff found);
  - soft held notes' 4-8 kHz share is -41 to -46 dB on concert G3-G4 (Iowa pp -49); from Bb4 up
    -37 to -43 at the softest and the bore's steepening above that;
  - attacks flash 1.4 dB at soft and 2.6 at mf (today's 7.3 and 5.3; URMP 0-2);
  - the Air's bars 1-6: no silent or off-pitch note at soft, mp or mf.
- **Where it falls short.** It is one dynamic too gentle per breath: 8-10 dB(A) under Fletcher &
  Tarnopolsky's level at 2-3.3 kPa (the slope right: 25 dB from 2 to 6.6 kPa, theirs 21, today's
  lip 13), its mf cup is a real trumpet's piano, and its mf tone against Iowa mf is 1-3 dB worse
  than today's. A wider, freer door closes most of that gap (section 5.6): the first thing for
  the adopting session to try. Thresholds are 3.1-3.8 Pa/Hz (F&T 4-8). Lips still open 2.4 mm at
  mf. The lowest five and highest three notes go 15-25 c flat when soft.
- **Two things in the handoff I found wrong** (section 1): the 4-40 Hz envelope measure misreads
  steadiness both ways, and "real lips don't close at quiet levels" is not what Bromage says.

## 1. What I found wrong in the handoff

### 1.1 The steadiness measure

`trumpet_tension._note_health` takes the level in 2 ms frames and band-passes it at 4-40 Hz. A
2 ms frame holds less than one period of these notes, so each frame's level carries the
waveform's own ripple, which the 500 Hz frame rate folds into the band. Measured
(`trumpet_soft_lip.py measure`):

| signal | the 4-40 Hz measure | cycle by cycle (sd, peak to peak) |
|---|---|---|
| exactly periodic tones, 24 harmonics, three slopes, four pitches | 0.43-0.70 dB | 0 by construction |
| today's lip, concert C4, tension 0.95, 2.5x (mf, held) | **1.68 dB** | 0.11 dB, 0.65 dB; other lines -57 dB |
| today's lip, G4, tension 1.05, 1.7x (the handoff's beating case) | **0.71 dB** | 2.55 dB, 8.2 dB; a line at 461 Hz, -7.5 dB |
| door lip, G4, 1.5x | 0.17 dB | 0.05 dB, 0.29 dB |

So the measure reads a steady bright note as modulated (1.7 dB, over its own 1 dB pass line) and
the beating note as steady (the beat is at 67 Hz, above the band). URMP's "0.4-0.5 dB median" is
the measure's floor. I would not trust "a third of the mf notes are modulated over 1.5 dB" or
"C4 modulates 2-3 dB in every cell" until they are re-measured; the beat at firm tensions is real.

In its place: `lip_soft.steadiness`, the level of each cycle (cut at the cup's upward zero
crossings), what changes faster than 4 Hz (a player's breath wander is not flutter), and the
difference between alternate cycles (a subharmonic). A steady note is under 0.25 dB sd; the
door's held notes are 0.02-0.14 dB. On a recording the cycles would be cut on the sound itself;
I did not measure URMP this way.

### 1.2 "Real lips at quiet levels don't close"

Bromage (thesis, 2007): "The lips close, or almost close, once during each cycle in all but a few
cases (some very quiet notes)". Closing is the rule, also in soft playing. What the model lacked
was a closure that makes no top: its lips met along their whole width at once (the area w h), and
a stiff bounce (100 times the lip's spring, my provisional value of 2026-12-02) kicked the swing,
whose swept flow goes straight into the cup. Measured on an early door layout, G4 at 1.2x: stiff
contact -38.7 dB at 4-8 kHz; the same without the swing's swept flow -48.5; with a soft contact
-46 to -48. The door's lips close 5-9 % of every cycle at every level and its soft top is within
3-8 dB of Iowa pp's on concert G3-G4.
My earlier argument that the collision must be stiff because tissue is incompressible was wrong:
incompressible is not stiff in shear.

### 1.3 Smaller points

- **Newton's layout is not one pair of numbers.** 0.55 and 1.27 are the pedal note's. Newton's
  thesis (2009, sec. 4.4) has, re the played note: pedal Bb1 0.55-0.66 and 1.28; Bb2 0.47-0.50
  and 1.21-1.49; F3 0.59 and 1.18; Q 1.5-2.4 (mean 1.8) for the outward resonance and 2-5 for
  the inward. And what was measured is the **opening** against the pressure: the outward
  resonance is a resonance of the aperture itself.
- **Iowa's pitch by dynamic is a player's**, who retunes by ear. It is the right target for the
  player plus lips, not a measurement of lips left alone. (The door meets it with the lips left
  alone, which is more than the target asks.)
- **"The lips' Q toward 1.5 silenced ours"**: because the opening was driven only through the
  lever, as the handoff suspected. With the swing in the aperture the outward resonance plays at
  Q 1.7.

## 2. The diagnosis

`varimu/woodwind/lip_soft.py`: the lip linearized about its blown-open equilibrium on the horn
as the loop plays it (the bell's fitted load included), every zero-phase crossing of the loop
gain listed (`modes`). `trumpet_soft_lip.py linear` -> `linear.json`.

### 2.1 Today's lip: two terms, one resonance

With p the cup's pressure, the opening's force per mass is 2 [(p_m - p) x + d p] / (L mu). About
the equilibrium that is 2 [(d - x_eq) dp + p_m dx] / (L mu):

- (d - x_eq) dp: the channel's pressure on the lips' faces, an **inward-striking** term (the cup
  opens the lips). It shrinks as the breath swings the tip downstream (x_eq grows).
- p_m dx: the lever, an **outward-striking** term (through the swing). It grows with the breath.

Both act through the same resonance (the swing's ratio is 1). An inward term plays under its
resonance, an outward one above. So as the breath grows the lips' phase at the note turns, and
the note climbs. Measured in the linear analysis, concert G4, tension 0.95: the mode sits at
-103 c with the lips' phase -36 deg at 1.2x, -78 c / -28 deg at 1.7x, -61 c / -20 deg at 2.5x;
it is born at -141 c. That is the pitch following the breath, before any nonlinearity.

At firm tensions (1.05-1.09, what a soft in-tune note needed) each term has its own growing
mode. G4, tension 1.0875, 2.5x: one at +47 c (gain 2.41, the horn's peak, phase +26 deg) and one
at +218 c (gain 2.30, between the 390 and 492 Hz peaks, phase -44 deg). The time domain
(tension 1.05, 1.7x) has 392 Hz with 461 Hz at -7.5 dB. The handoff's "two resonances at once"
is two regimes of the lip, one of them not a horn resonance.

### 2.2 The opening is too large when it is small

The equilibrium opening at 1.2-2.5x is 0.39-0.83 mm high and, at 10 mm wide, 3.4-7.4 mm^2.
Bromage's trombone F4 at those heights is 0.4-2.3 mm^2 (Fig. 4.28(b), section 3.2). The open
channel is a conductance c_p = S / (rho v) across the horn; |Z| c_p is 0.9-5.4 at the note, so
the horn's Q of 36-38 is divided by 2-6 and a lip phase of 20-36 deg moves the note 50-100 c
where an unloaded horn would give 10-20.

### 2.3 What the two measurements say together

If the aperture has an outward resonance well under the note and an inward one above it, then
at the note the outward part is mass controlled and the inward part stiffness controlled: both
move the aperture **in phase** with the cup's pressure. The flow is then in phase with the
pressure, which is the condition for the note to sit exactly on the horn's impedance peak, and
neither part's phase depends on the breath. The player picks the partial by where the window
between the two resonances lies, and bends the note by moving it. Today's lip cannot do this:
its swing reaches the aperture only through the lever, so a swing far under the note starves
the opening (the handoff's 24 silent layouts).

## 3. The door lip

### 3.1 Equations

x the swing (downstream from the joint), y the opening coordinate, a the aperture; w = 2 pi f_l
the opening's resonance (the lip tension, per note), w_x = r_s w the swing's:

    x'' + (w_x / Q_x) x' + w_x^2 x  =  (p_m - p) / mu  +  g F_c
    y'' + (w / Q) y' + w^2 (y - H)  =  2 [ lam (p_m - p) x + d p_ch ] / (L mu)  +  F_c
    a   =  y + g x                              (the swing opens the aperture: the door)
    F_c =  - k_c w^2 a   for a < 0              (damping w sqrt(k_c) / Q_c on y', g^2 x it on x')
    S   =  W a^2 / (a + h_s)   for a > 0        (the eye: a^2 when small, W (a - h_s) when large)
    U   =  S sqrt(2 |p_m - p| / rho) sgn(p_m - p)  +  W L_s x'

p_ch is the cup's pressure while a > 0 and nothing while the lips touch. New in the code:
`swing_open` (g) and `lever` (lam). With g > 0 the area law, the contact and the channel's force
go by a, the contact acts on the swing too (times g: the same geometry), and the output 'h' is
a. The eye is the existing `area_exp` 2 with `smooth_m` h_s. g = 0 and lam = 1 are today's lip
bit for bit (`tests/test_trumpet_lips.py`, 18 pass).

### 3.2 Parameters (`lip_soft.DOOR`)

| value | field | used | source |
|---|---|---|---|
| lip length, thickness, mass, swept length | `swing_len_m`, `thick_m`, `mu_hz`, `swing_sweep_m` | 4 mm, 2 mm, 678 / f_l kg/m^2, 4 mm | Adachi & Sato, ATR TR-H-177 Table I and Eq. 6 (unchanged from `trumpet_lab.LIP`) |
| rest opening | `h_offset_m` H | 0 | design: lips that just touch at rest and are blown open through the door, about 0.45 mm per 7 Pa/Hz of breath at every note (`trumpet_lab.LIP`: 0.2 mm). +-0.2 mm tried on an early layout: +0.2 widened the soft edge's period doubling, -0.2 raised the threshold to about 7 Pa/Hz |
| channel width | `width_m` | 10 mm | provisional, unchanged (between Adachi & Sato's 7 and Boutin 2015's 11-15 mm on trombone) |
| the swing opens the aperture | `swing_open` g | 0.8 | provisional: model knowledge (a door hinged at the lip's joint opens 2 tan(theta) per unit swing: 0.5-1.2 for 15-30 deg). Not fitted: 0.5 puts the thresholds at 4.0-4.7 Pa/Hz, inside F&T's range, 3.5-5 dB(A) quieter (section 5.6) |
| the swing's rest | `x_rest_m` | 0 | design: the door is measured from its rest, the lever acts on its swing only |
| the lever's share | `lever` lam | 0.5 | **fitted: Iowa's pitch by dynamic** (pp - mf +2 c, ff - mf +10 c, `reference.notes`). On an early layout: 0, the pitch falls 14-19 c from 1.5x to 2.5x at C5 / F5 (the contact lengthens the cycle); 1, it holds, but soft notes are unsteady (cycles spread 0.4-0.9 dB); 0.5, -6 / -9 c |
| the outward (swing's) resonance | `swing_ratio` r_s | 0.682 of the opening's (0.70-0.84 of the note at the table's tensions) | provisional. Newton 2008 / 2009: 0.47-0.66 on trombone Bb1-F3. Those notes' neighbours are a fifth or an octave away; a trumpet's partials 3-8 lie a fourth to a tone apart and the window has to fit between them (0.55 let the partial below grow: section 4) |
| its Q | `q_swing` | 1.7 | Newton 2008: 1.2-1.8; thesis sec. 4.4: fits 1.5-2.4, mean 1.8 |
| the inward (opening's) resonance | the tension, per note | 1.025-1.225 of the note (`lip_soft.table`) | the player's control. Newton: 1.18-1.49 |
| its Q | `q` | 4 | Newton's thesis sec. 4.4: 2-5 |
| the eye | `area_exp`, `smooth_m` | 2, 1.5 mm: S = 10 mm a^2 / (a + 1.5 mm) | Bromage 2007 Fig. 4.28(b), trombone F4 mf against the largest height, read to about 30 %: 0.75 mm^2 at 0.5 mm, 3.5 at 1.0, 5.5 at 1.25; exponent 1.9 (1.5-2.5), Table 4.2: 1.7-2.4 at p, 0.95-1.8 at ff. This law: 1.25, 4.0, 5.7. h_s 2.9 mm fits the small openings better (0.74, 2.6, 3.8) but doubles the period at the soft edge (section 4) |
| contact spring and loss | `contact_k`, `contact_q` | 10, 1 | provisional: between Adachi & Sato's 3 x / Q 0.5 and the old 100 x / Q 3. The lips stay shut 5-9 % of the cycle (Boutin 2015: 6 % at F4, 10 % at Bb2, trombone) |
| channel force while touching | `chan_closed` | 0 | design, unchanged |
| the horn's slide | `lip_soft.GEO` | 3.9 mm further in (+9 c) | fitted: the played pitch (the table's mf mean to zero), as `trumpet.tune_slide` fits it. The door plays 9-14 c under the horn's peak at a tension of 1.1 (C4, G4, C5, linear); today's slide was set on the old lips |

One value fitted to one figure (the lever, and the slide to the played pitch). Thresholds, levels
and tone are unfitted.

## 4. Predictions made before running, and what happened

In the order I made them.

| prediction | basis | outcome |
|---|---|---|
| an opening 10 times smaller at small heights cuts the horn's loading and the pitch's drift about 5 times, on today's lip | loaded Q = Q / (1 + Z c_p) | **half wrong**. The load fell under 1, but the thresholds doubled (G4: 13.9-18.6 Pa/Hz) and the mode still moved with the breath: the lever was the other half |
| the between-peaks regime loses 5 times against the horn's with the eye | gain off the peak goes as S', on it as S' / S | **wrong in size**: the ratio went from 0.95 to 0.66 |
| an outward resonance of the aperture under the note plus an inward one above: the note born on the horn's peak, thresholds near 5 Pa/Hz with g about 1 | section 2.3 | linear, 72 layouts on G4: born -14 to +27 c from the note, thresholds 2.2-12 Pa/Hz; time domain: the first layouts held C4, G4, C5 within 15 c from 1.0x to 3.2x where today's lip runs -135 to +8 |
| the partial below competes unless the inward part is 1.6 times the outward at the note | the gains at 0.75 f and f | seen: with the swing at 0.55 of the note the partial below has gain 1.6-2.3 beside the note's 2.2-3.3; at 0.75 it is gone at the table's tensions (on C5 it returns one grid step under) |
| drift about tan(phase) (1 + Z c_p) / 2 Q: 5-15 c | the lips' phase -7 to -15 deg | soft to mf -10 to +13 c on ten notes, median -3 |
| the lips will close at every level unless the rest opening is positive | static opening against the swing at a saturated cup | they close 5-9 % of the cycle at every level |
| the top at soft levels comes from the swept flow of a stiffly bounced swing | the bounce's half period, 0.11 ms | -38.7 dB stiff, -48.5 without the swept flow, -46 to -48 soft contact (G4, 1.2x, an early layout) |
| the attack starts dark on its own | the aperture opens before the oscillation grows into contact | the flash 1.4 dB soft, 2.6 mf (today's 7.3, 5.3) |

Not predicted:

- **Period doubling at the soft edge.** With the narrower eye (h_s 2.9 mm) alternate cycles
  differed by 0.5-3 dB over 0.1-0.5x of breath just above the first contact, on six notes: a
  note with horn resonances at f / 2 and 3 f / 2 (any even partial). With h_s 1.5 mm it is left
  on concert C4 under 1.0x and on single cells under 1.0x elsewhere.
- **A firm tension that holds through a swell can start on the regime above the note.** G4 at
  tension 1.15 is steady from soft to f in one breath but lands at +276 c when tongued at mf.
  The table is built from tongued cells at three breaths for that reason.
- **The loudness per pascal** (section 5.6).

## 5. Measurements

Linear bore unless "steepening" is said; with the steepening the bore is `nl` 1 and the bell is
`trumpet_lab.RAD` (Iowa's point, 5 ft). Breath in multiples of 7 Pa/Hz x f, written "1.5x". One
seed. Commands at the end. Everything below is `lip_soft.DOOR` on `lip_soft.GEO` with
`lip_soft.table`'s tension, against `trumpet_lab.LIP` ("today's") at its mf table's.

### 5.1 One tension per note (`lip_soft.table`)

Per note the tension at which a tongued note is steady and on its partial at 1.4x, 2.5x and
3.2x, its two neighbours on the grid too, nearest to pitch at mf: **31 of 31 notes**, mf pitch
8.7 c rms (mean -3.8). Soft minus mf: median -2.2 c, within 10 c on 23 notes; written F#3-A#3
-15 to -22 c and A#5-C6 -18 to -24 c.

### 5.2 Held notes over the breath (steepening; `breath`)

Ten notes (concert G3-F5), tongued from silence at 1.0, 1.2, 1.4, 1.7, 2.0, 2.5, 3.2x.

| | today's lip | door lip |
|---|---|---|
| cells that sound | 68 of 70 | 70 of 70, all steady (cycle sd at most 0.14 dB) |
| pitch, mf (2.5x) minus soft (1.4x) | +20 to +73 c, median +44 | -10 to +13 c, median -3; 8 of 10 within 6 c (Iowa mf - pp: -2) |
| pitch, f (3.2x) minus mf | +2 to +29 c, median +9 | -3 to +6 c, median -2 (Iowa ff - mf: +10) |
| level at 1.0x and at 3.2x (5 ft) | 55-79 dB (130-190 c flat) and 84-106 | 64-86 and 82-106: about 20 dB, 4.3 dB per 1.25 of breath |
| lips shut | 0 at the softest, then 2.5-5.5 % | 5.4-8.8 % at every level |
| largest aperture, soft / mf / f | 1.0 / 1.7 / 2.3 mm | 1.2 / 2.4 / 3.2 mm |
| the swing, mf / f | 3.6-4.3 / 4.4-5.3 mm | 2.4-2.7 / 3.3-3.6 mm |
| 4-8 kHz re the whole, soft (1.2-1.4x) | -29 to -54 dB (the darkest 60-125 c flat) | G3-G4 -41 to -46; Bb4-F5 -33 to -43 |

C4 / G4 / C5 at the door's tension: pitch over the seven breaths -10 to -3 c, -18 to -11 c,
-16 to -8 c.

The bore's share of the top (`level`): at 1.4x the steepening changes the 4-8 kHz band by under
1.2 dB on C4, G4, C5 (the lips' own), by 7 dB on F5. At 2.0x it adds 6 dB on G4, 9 on C5, 12 on
F5. From about 90 dB at 5 ft the upper notes' top is TP3's, with either lip.

### 5.3 Played as the player plays (steepening; `context`)

The handoff's check: three tongued notes from `trumpet_player.controls` (`LYRICAL`), the middle
one's breath 2 or 3 dB down. Ten notes, breaths 1.3, 1.5, 1.7, 2.0, 2.5x. "Steady" is by cycles
(1.1); "dark" is the last note's 4-8 kHz band within 4 dB of Iowa pp's for that note.

| | sounds on pitch | steady | in tune (15 c) | all three | and dark |
|---|---|---|---|---|---|
| door, 100 cells | 99 | 98 | 85 | **84** | 26 |
| door, soft only (1.3-1.7x, 60 cells) | 59 | 58 | 56 | 55 | 24 |
| today's lip, the handoff's grid on C4 G4 C5 (48 cells) | 12 | 11 | 12 | **1** | 0 |

- The middle note is 6.1 dB down in level for 2 dB of breath, 8.3 dB for 3 dB, and still speaks;
  the failures are G3 and C4 at 1.3x with the 3 dB dip (the middle note's breath then 0.92x: G3's
  is lost, C4's doubles its period).
- Not in tune: G3 at 1.3x and 1.5x (-19, -16 c), and F4 / G4 / C5 at -15 to -17 c from 2.0x
  (their table tensions sit 10-14 c under pitch at mf: the slide and the table are a first fit).
- Not dark at soft breaths: concert Bb4-F5 (-22 to -39 dB against targets of -42 to -48; at
  1.3x that is the lips' own top, from 1.5x the steepening's, 5.2), G3 (-41 against -45), G4
  from 1.5x (-44 against -45.5) and C4 at 1.3x by 0.7 dB. At mf nothing is, nor is meant to be.
- On the handoff's own measure the door's soft cells read 0.56-0.72 dB median, worst 1.24.

### 5.4 Attacks (steepening; `attack`)

The Ode, every note tongued (sealed) or in one breath; medians over its joins.

| | dip | overshoot | flash | 4-8 kHz | pitch sd |
|---|---|---|---|---|---|
| today's, mf, sealed | -13.9 dB | +2.5 | +5.3 | -31.7 | 12.7 c |
| today's, soft, sealed | -10.6 | -2.1 | +7.3 | -42.6 | 5.9 |
| door, mf, sealed | -7.1 | +1.4 | **+2.6** | -30.2 | 4.9 |
| door, mf, one breath | -5.3 | +1.0 | -0.2 | -30.3 | 4.9 |
| door, soft, sealed | -5.8 | +0.8 | **+1.4** | -45.5 | 5.0 |
| door, soft, one breath | -3.4 | +0.5 | 0.0 | -45.7 | 5.0 |
| URMP's lyrical players | -10 to -14 | about 0 | 0 to 2 | | 9-10 |

The flash meets the target at soft and nearly at mf. The dips are half the players': the door
speaks again at once after the tongue, so tongued notes sound more joined (the player's
calibration: the tongue's seal and the breath behind it were set on today's lip).

### 5.5 Tone against Iowa (steepening; `tone`)

Radiated h1-h8 rms against Iowa's note, dB.

| | today's lip | door lip |
|---|---|---|
| mf against Iowa mf, C4 / G4 / C5 at 2.5x | 5.7 / 2.5 / 2.4 | 9.0 / 3.7 / 3.3 (C4 at 3.2x: 7.4) |
| soft against Iowa pp | C4 4.8, G4 6.1, C5 13.3 at 1.2x, all 59-88 c flat | C4 16.8, G4 6.0, C5 11.5 at 1.4x, 5-12 c flat |

The door's fundamental is too strong: G4 at 2.5x radiates h1-h5 -5 / 0 / -1 / -6 / -8 where
Iowa mf has -10 / -4 / 0 / -3 / -7; C4 at 1.4x 0 / -4 / -8 / -21 / -18 where Iowa's pp is
-19 / -7 / -6 / -1 / 0 (Iowa's pp C4 is a rich tone). Its cup says why: at 2.5x the door's C4 cup
is 0 / -5 / -12 / -25 / -30, which is Benade's measured *piano* (0 / -4.5 / -11 / -15.5, a tone
lower, on another trumpet), not his mp (0 / -1.5 / -3 / -6 / -8.5); today's lip gives
0 / -3 / -7 / -12 / -18.

### 5.6 Level against the breath (steepening; `level`)

Written C4, dB(A) at Fletcher & Tarnopolsky's point (1 m on axis). Their Fig. 1 for a low note
reads about 82 / 92 / 103 dB(A) at 2.0 / 3.3 / 6.6 kPa.

| | 2.0 kPa | 3.3 | 4.9 | 6.6 | thresholds (linear) |
|---|---|---|---|---|---|
| Fletcher & Tarnopolsky | 82 | 92 | | 103 | 4-8 Pa/Hz |
| today's lip | 85.1 | 91.1 | 95.4 | 97.8 | 6.0-8.6 |
| door | 72.5 | 83.8 | 91.6 | 97.6 | 3.1-3.8 |
| door, wider and freer (h_s 0.75 mm, g 1.0) | 79.6 | 88.9 | 95.9 | 102.4 | 1.6-1.9 |
| door, g 0.5 | 67.4 | 80.0 | 88.2 | 94.1 | 4.0-4.7 |

- Today's lip has the right level at soft breaths and stops growing (13 dB over the range where
  players gain 21). The door grows as players do (25 dB) but sits 8-10 dB(A) low up to 3.3 kPa.
  That and 5.5 are one finding: at a given breath the door plays about a dynamic softer than a
  real trumpet.
- **The wider, freer door** is within 3.1 dB(A) of F&T at every pressure. On six notes with the
  linear bore it is steady from 0.85x and its pitch moves 3-9 c from 1.2x to 3.2x on five of
  them (G3: 22 c). I did not build its table, run it in the player or render it. Its eye is
  1.4-2.7 times Bromage's F4 areas (plausible for a trumpet's low register, unsourced) and its
  thresholds are 1.6-1.9 Pa/Hz.
- Levels and thresholds pull against each other in this model: every change that makes the
  door louder per pascal lowers its threshold. F&T's players need 4-8 Pa/Hz to start and are
  at 82 dB(A) by 1.2 times that. Pressing the lips shut at rest (a negative rest opening with a
  larger g) raised the threshold but made the low pressures quieter still (59-68 dB(A) at
  2 kPa). A hard onset is something these lips don't have. Open.

### 5.7 The Air, bars 1-6 (steepening; `render`)

Eighteen notes, `trumpet_pieces.py`'s interpretation and player with the door's chart;
`Habits.level_slope` 2 (the door's level goes as the breath squared).

| | silent | off pitch | 4-8 kHz | pitch sd | dip | overshoot | flash |
|---|---|---|---|---|---|---|---|
| door, soft (1.5x) | 0 | 0 | -45.4 dB | 6.4 c | -6.0 | +1.3 | +1.6 |
| door, mp (1.9x) | 0 | 0 | -37.8 | 6.4 | -8.2 | +1.5 | +2.3 |
| door, mf (2.5x) | 0 | 0 | -23.0 | 6.5 | -9.9 | +1.5 | +2.8 |
| URMP (the whole Air, about 150 notes; TRUMPET_PLAN.md) | 0 | 3 | -54 | 9.7 | -14 | 0.0 | +0.5 |
| today's lip, the whole Air: mf / soft (the same tables) | 0 / 58 | 9 / 77 | -28 / -40 | 18.5 / 23.4 | -16 / -20 | +1.8 / -0.6 | +3.6 / +2.0 |

At mf the door is brighter than today's lip on this piece: its notes sit at concert F4-D5,
where the steepening sets the top (5.2).

## 6. What is left

- **A dynamic too soft per breath, and too much fundamental** (5.5, 5.6). First the wider, freer
  door; then the breath's mapping. Benade's cup spectra by dynamic and F&T's Fig. 1 are the two
  figures to hold it to, in that order.
- **Thresholds** 3.1-3.8 Pa/Hz against 4-8, and no hard onset.
- **The aperture's height at mf and f**, 2.4 and 3.2 mm (the swing 2.5 and 3.4 mm, under today's
  4 and 5). Bromage's trombone F4 at 109 dB opens 1.25 mm. Tissue stiffening is untried on
  the door.
- **The extremes**: written F#3-A#3 and A#5-C6 go 15-25 c flat when soft. Their tensions are at
  the grid's edge; a swing ratio per register (the window fitted between each partial's
  neighbours, as a player's embouchure is) is the natural next step.
- **Tensions near the top of their range start on the regime above** when tongued hard (the
  table avoids them; a slur into such a tension is not tested).
- **The soft edge**: under about 1.0x single notes double their period.
- **Not run on the door**: lip slurs across partials, valve changes through half-valve, the
  legato tongue, breaths above 3.2x, three seeds, the phrases' check, the brassiness figure.
- **The upper notes' top** above 90 dB is the bore's (5.2): TP3, not the lips.
- **No trumpet lip has been measured in the open literature I could reach**: every figure here
  is trombone. The eye's width and the window's place are the two values that most need one.

Papers I wanted and could not get (a browser may open them):

```
https://hal.science/hal-00474644/document
```
```
https://hal.archives-ouvertes.fr/hal-00474993
```
```
https://hal.science/hal-03094997
```

(Bromage, Campbell & Gilbert 2010, "Open areas of vibrating lips in trombone playing": the
area-height data as published; Cullen, Gilbert & Campbell 2000, the two-mode artificial lip and
its fitted masses; Fréour et al. 2020, trumpet lip parameters.) Nothing new was downloaded this
session; Bromage, Newton 2008 and Newton's thesis I read myself (text and the figures' pages),
Boutin 2015 and Adachi & Sato's values I took from my 2026-12-02 write-up.

## 7. Steps for the adopting session

1. **Listen first** (`reports/woodwind/trumpet/fable_soft/README.md`): soft door against the
   soft take that broke up, then against URMP; mp; mf.
2. **Try the wider, freer door before freezing anything**: `replace(lip_soft.DOOR, smooth_m=
   0.75e-3, swing_open=1.0)`. It needs its own slide and table: change `lip_soft.DOOR`, set
   `lip_soft.GEO`'s slide so the table's mf pitches average zero, rebuild `table` (3 minutes),
   then `trumpet_soft_lip.py breath tone level context`. Judge it on Benade's cup and F&T's
   levels, then by ear.
3. **Freeze the lip** as `trumpet_lab.LIP` (the test `test_the_trumpets_lip_is_fables_prototype`
   pins the old one). Then, in this order:
   - **the slide**: `trumpet_lab.GEO.slide_m`. I moved it 3.9 mm by the table's mean; the proper
     fit is `trumpet.tune_slide`'s (the open notes' played pitch) on the new lip;
   - **the tension table**: `lip_soft.table` replaces `trumpet_tension.table` and
     `soft_table` (one tension for every dynamic; its ratio is the opening's resonance over the
     note, so 1.03-1.23 where the old table has 0.9-1.0). `trumpet_tension.chart` takes it as
     it is. Make its grid finer near pitch (0.025 steps leave nine notes 10-22 c off at mf);
   - **the breath's mapping**: `brass.BREATH_OVER` (1.25-3.0x) was fitted for the old lip. On
     the door 1.0x already speaks and today's mf level is reached near 3.2x on the low notes;
     refit velocity to level on F&T's Fig. 1;
   - **the player** (`trumpet_player.Habits`, `scripts/trumpet_player_bench.py`):
     `level_slope` 2; the joins' dip (the door re-speaks at once: the tongue's seal, the gap,
     `breath_lead_s`); `lead_s` and the rise time; `onset_cents`. `SOFT_*` and `soft_check` can
     go: the handoff's check is `trumpet_soft_lip.py context`.
4. **Replace `_note_health`'s modulation measure** with `lip_soft.steadiness` wherever a pass
   line depends on it (`trumpet_pieces_tone.py`, the pieces' tables), and re-measure URMP with
   it.
5. **Check before trusting it in a piece**: the items "not run" in section 6; the tuba's and
   the old trumpet's tests (untouched: `tests/test_trumpet.py` 9 pass).
6. Editing `lips.py` re-keyed `trumpet_tension`'s caches. Both tables are already recomputed
   under the new key (the soft one took 30 minutes).

## 8. What was built, and how to reproduce

- `varimu/woodwind/lips.py`, `crates/circuitsim/src/brass.rs`: `Lip.swing_open`, `Lip.lever`.
  Defaults leave every existing call bit for bit (`test_python_loop_is_brass_simulate` and the
  eleven other old tests pass). `cargo clippy -p circuitsim --all-features -- -D warnings` and
  `cargo fmt --check -p circuitsim` pass. `lips.py` line 25 is over ruff's line length; it was
  before this session.
- `varimu/woodwind/lip_soft.py`: `DOOR`, `GEO`, `impedance`, `small_signal`, `modes`,
  `threshold`, `steadiness`, `held`, `swell`, `table`, `chart`.
- `tests/test_trumpet_lips.py`: six new tests (the engines agree within 1e-9 on four lips with
  the new options, the lips colliding; the door holds its pitch from soft to mf where today's
  lip beats; the loop gain finds today's two regimes and the door's one). 18 pass.
- `scripts/trumpet_soft_lip.py`, results and renders in `reports/woodwind/trumpet/fable_soft/`
  (`<step>.json`, `log.txt`, `README.md`); `scripts/trumpet_diag/soft_lip_*.py`, the scratch
  grids. ruff clean.

```sh
uv run --extra fast --extra listen python scripts/trumpet_soft_lip.py linear measure   # sections 1.1, 2; 30 s
uv run --extra fast --extra listen python scripts/trumpet_soft_lip.py breath tone      # 5.2, 5.5; 6 min
uv run --extra fast --extra listen python scripts/trumpet_soft_lip.py level            # 5.2 (the bore), 5.6; 2 min
uv run --extra fast --extra listen python scripts/trumpet_soft_lip.py context          # 5.3; 6 min
uv run --extra fast --extra listen python scripts/trumpet_soft_lip.py attack           # 5.4; 5 min
uv run --extra fast --extra listen python scripts/trumpet_soft_lip.py render           # 5.7 and the wav files; 6 min
uv run --extra fast --extra listen python -c "from varimu.woodwind import lip_soft as ls; ls.table()"   # 5.1; 3 min (any step builds it on first use)
uv run --extra fast --extra listen pytest tests/test_trumpet_lips.py tests/test_trumpet.py -q
```

The selection runs behind section 4's "outcome" column and section 3.2's alternatives are kept
as they were run, in `scripts/trumpet_diag/soft_lip_*.py` (their early layouts are defined in
the files; they now play on the re-tuned slide, so their pitches read about 9 c above the
numbers quoted here):

```sh
uv run --no-sync python scripts/trumpet_diag/soft_lip_linear_grid.py 67               # 72 layouts, linear (section 4, rows 3-4)
uv run --no-sync python scripts/trumpet_diag/soft_lip_layout_grid.py now now.json      # today's lip over the breath, then `grid1 grid1.json`
uv run --no-sync python scripts/trumpet_diag/soft_lip_contact.py contact 60,67 1.2,1.5,2.0,2.5 1.0   # the contact, the swept flow (1.2)
uv run --no-sync python scripts/trumpet_diag/soft_lip_selection.py sel1 60,67,72,77 sel1.json        # the contact and the lever; `sel3`: the swing's place
uv run --no-sync python scripts/trumpet_diag/soft_lip_edge.py all 58,60,65,67,72,77 1.1              # the soft edge: the eye's width, the rest opening, Q
uv run --no-sync python scripts/trumpet_diag/soft_lip_variant.py "swing_open=1.0, smooth_m=0.75e-3" 55,60,65,67,72,77 1.1   # any variant of DOOR
uv run --no-sync python scripts/trumpet_diag/soft_lip_level.py "swing_open=1.6, h_offset_m=-7.3e-4"   # pressed lips against F&T's levels
```
