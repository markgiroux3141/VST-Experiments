# A trumpet player's lips: findings and a prototype

Written 2026-12-02 by Claude Fable 5.2, answering `docs/fable/HANDOFF_TRUMPET_LIP.md`, in the
trumpet worktree (branch `trumpet`). Nothing is committed. Nothing in `brass.py`, `trumpet.py`,
`tuba.py` or `air.py` was edited.

## The short version

- **A lip that closes briefly once a cycle makes the cup far richer, and it is built.** A
  two-dimensional lip (Adachi & Sato's trumpet lip, with a stiff, lossy collision) is in
  `lips.py` and `brass.rs` as options, off by default. On written C4 its cup is 0 / -2 / -4 / -7 /
  -12 dB (h1-h5) where the one-mode lip gives 0 / -7 / -16 / -16 / -21, and its radiated h1 sits
  14 dB under the 1-1.5 kHz harmonics (the one-mode lip: 3 dB over).
- **It does not meet the handoff's "works" line.** Mean radiated h1-h8 against Iowa mf is 5.2 dB
  (one-mode on the same grid 6.9; target under 4); C4 is 5.3 (target under 5); the lips open
  2-3 mm at the loud cells (target 1.5); notes play 15-50 c flat of the horn's peak and the pitch
  moves with the breath.
- **Part of the gap is not the lips'.** The repository already holds a direct measurement of a
  trumpet's cup (Benade 1973, Figs. 13-14, in `cache/woodwind/sources/trumpet/`). Against it the
  handoff's "implied real cup" is 6-11 dB too rich, which means the model's cup -> 1 m transfer
  radiates h1 about 4-9 dB too strongly. With Benade's measured loud cup put through this horn,
  Iowa mf is matched to 3.9 dB at C4, 1.9 at C5 and 4.4 at G5: that is the floor any lip can
  reach here.
- I have not listened to the renders (I can't); they are for the user.

## 1. The diagnosis, and what in the handoff I found wrong

### 1.1 The cup the model makes is a rectangle

On the one-mode lip the opening (2-5 mm x 12 mm) is far larger than the opening at which the
lips' Bernoulli resistance equals the horn's impedance (about 0.1 mm at a 50-100 MOhm peak:
`w h sqrt(2 p / rho) = p / Z`). So the lips are a switch. Open, the cup is pinned at the mouth
pressure; shut, it is whatever the closed horn does. The mean flow sees no impedance, so the cup
has zero mean: open for a share D at +p_m, it averages -p_m D / (1 - D) while shut. For a
rectangle the second harmonic is cos(pi D) times the first. The baseline's D = 0.65 gives
-7 dB, which is what the first study measured (0 / -7). Pressing the lips together moved D to
0.55: h2 falls, h3 rises, as that study also saw. No setting of D between 0.5 and 0.7 makes a
flat spectrum.

A flat cup spectrum to h5-h6 needs a narrow feature: D near 0.9 (a brief closure) or near 0.1
(a brief opening). Three sources say it is the brief closure:

- Boutin et al. 2015 (trombone, high-speed video with the mouthpiece pressure): the lips are
  closed 10 % of the cycle at Bb2 and 6 % at F4, and the large negative mouthpiece pressure
  falls in the closed phase.
- Martin 1942 (cornet, as cited by Adachi and by Fletcher & Tarnopolsky): the opening is nearly
  sinusoidal and the lips close once a cycle, very briefly.
- Fletcher & Tarnopolsky's absolute levels (their Fig. 1: about 92 dB(A) at 1 m at 3.3 kPa,
  103 at 6.6 kPa on a low note). Brief openings pinned at p_m make harmonics of about
  0.3 p_m each and come out 10-12 dB quieter than that through this horn; brief closures with
  the cup dipping several p_m negative reach it.

### 1.2 Why the one-mode lip can't close briefly

Its only force is (p_mouth - p_cup) / mu. As the lips close the cup falls, so that force rises
and pushes them open: closing is opposed, and the lips get shut only by their own momentum.
That takes swings of several millimetres. Bound the motion and they never reach closure, which
is what the first study's stiffening and contact rows showed.

### 1.3 The real cup has been measured, and it is not the "implied" one

Benade, "Trumpet acoustics" (1973), Figs. 13a, 13b, 14a: the internal (mouthpiece) partials of a
Selmer Bb trumpet played by a professional, per dynamic. Read off the plots to about +-1 dB,
in dB re the fundamental:

| written | loud (fff / ff) | mp (C4, C5), p (G5) | soft |
|---|---|---|---|
| C4 | 0 / -1.5 / -2 / -4.5 / -7 / -8.5 / -9 / -11.5 | 0 / -1.5 / -3 / -6 / -8.5 / -13 / -17.5 | p: 0 / -4.5 / -11 / -15.5; pp: 0 / -11.5 |
| C5 | 0 / -5.5 / -11 / -18.5 / -26 | 0 / -5.5 / -12 / -18.5 / -28.5 | 0 / -11 / -17 |
| G5 | 0 / -12 / -22.5 / -26 | 0 / -13 / -24.5 | 0 / -10.5 / -25 |

Three things follow.

1. **The handoff's "implied real cup" is too rich.** It gives C4 0 / +10 / +5 and C5 0 / 0 / -3;
   the measured loud cup is 0 / -1.5 / -2 and 0 / -5.5 / -11. The second harmonic never exceeds
   the first in Benade's data at any dynamic. The implied cup came from Iowa's radiated
   spectrum minus the model's cup -> 1 m transfer, so that transfer is the suspect.
2. **The transfer radiates h1 too strongly.** Iowa mf minus Benade's loud cup puts the real
   h1 -> h2 step at about +14 dB on C4; the model's is +4.8 dB, and its h1 -> h5 is +19.9 where
   Iowa and Benade together need about +27. The transfer agrees with the exact transfer-matrix
   check because both are plane-wave models of the same bore; neither tests the flare's
   curved wavefronts or the monopole assumption at 233 Hz. Different player and trumpet, so
   treat the size (4-9 dB) as an estimate, not a measurement. The same excess shows on every
   note in the prototype's results below (radiated h1 4-8 dB over Iowa where the cup matches
   Benade).
3. **The one-mode lip's cup is a real trumpet's played piano.** Its 0 / -7 / -16 / -16 / -21 at
   6.5 kPa lies between Benade's p and mp curves, and it does not change with the breath
   (section 5.2). Benade's whole point is that it should.

### 1.4 The horn's impedance envelope is low in frequency

`scripts/trumpet_diag/horn_vs_iowa.py` (measured): the open horn's peaks are 232.5, 346.9, 469.0,
584.8, 692.1, 792.0, 907.8, 1033, 1153, 1277, 1397 Hz at 66 / 76 / 118 / 142 / 131 / 100 / 66 /
36 / 24 / 17 / 15 MOhm. The tallest is peak 5 near 585 Hz. Benade's measured trumpet (his Fig. 7,
read to about 10 %) is tallest at peaks 6-7 and he puts the envelope's maximum at "about 850 Hz":
peaks 8 / 10 / 12 stand at about 0.8 / 0.4 / 0.25 of his tallest, against 0.46 / 0.17 / 0.11 here.
Written C4's fourth harmonic (932 Hz) also falls 46 c above peak 8 (907.8 Hz), so it sees
38 MOhm, not 66. Together C4's harmonics 4-6 see 5-7 dB less impedance, relative to h1, than on
Benade's instrument. OpenWInD's file has a 1.59 cm^3 cup (my integration of `trumpet.PROFILE`);
a player's lips fill part of a real one. This is a hypothesis about the mouthpiece, not a
finding about it: I did not test a smaller cup.

### 1.5 What the horn allows (the floor)

`scripts/trumpet_lip_breath.py` (measured), radiated h1-h8 rms against Iowa mf through this
horn's impedance and transfer:

| written | a flow of equal harmonics | Benade's loud cup |
|---|---|---|
| C4 | 4.6 dB | 3.9 dB (h1-h8) |
| G4 | 5.3 dB | not measured by Benade |
| C5 | 11.3 dB | 1.9 dB (h1-h5) |
| G5 | 14.2 dB | 4.4 dB (h1-h4) |

So "C4 under 5 dB, mean under 4" asks the lips for nearly everything the horn can give. The
lips are better judged on the cup against Benade.

### 1.6 Nonlinear propagation (estimate only, not built)

The shock distance is x_s = 2 gamma P0 c / ((gamma + 1) max dp/dt). For a 2 kPa, 233 Hz wave in
the bore it is about 14 m against a 1.4 m tube, so steepening adds a second harmonic of about
-26 dB re the fundamental: it cannot supply h2-h4. For the opening edge of the cup's waveform
(kilopascals in 0.2 ms) x_s is about 1 m, so it does work above about 2 kHz at loud levels, as
Fletcher & Tarnopolsky say. G4's h6-h8 (2.1-2.8 kHz) are 3-11 dB under Iowa mf in the
prototype; that band is TP3's.

## 2. The model

### 2.1 Equations

Each lip is a mass on a spring whose tip moves in two directions (Adachi & Sato 1996, read from
the ATR preprint TR-H-177): x along the flow (the swing, measured from the lip's joint) and the
opening h between the two lips. With w = 2 pi f_lip, mu the lip's mass per face area and
L, d the lip's length and thickness:

    x'' + (w_x / Q_x) x' + w_x^2 (x - x_rest) = (p_m - p) / mu
    h'' + (w / Q) h' + w^2 (h - H)           = 2 [ (p_m - p) x + d p_ch ] / (L mu) + contact
    contact (h < 0): - k_c w^2 h, damping w sqrt(k_c) / Q_c
    U = width h sqrt(2 |p_m - p| / rho) sgn(p_m - p) + width L_s dx/dt

- (p_m - p) acts on the lip's face and swings it downstream. As the tip passes the joint the
  same pressure gains a lever x on the opening.
- p_ch is the channel's pressure on the lips' facing sides: the cup's pressure while the lips
  are apart (Adachi & Sato's Eq. 8 makes it the cup's to within about 0.2 kPa here).
- The last term of U is the flow the swinging lips sweep into the cup (their Eq. 6, the
  swing's part).
- mu = mu_hz / f_lip: the lips' mass falls as their tension rises (Elliott & Bowsher, as Adachi
  & Sato and Fletcher & Tarnopolsky use it).

In the code (`lips.Lip`): `swing_len_m` (L, > 0 turns the model on), `thick_m` (d), `x_rest_m`,
`mu_hz`, `swing_ratio` (w_x / w), `q_swing`, `q_closed`, `chan_closed` (the share of the
channel force kept while the lips touch), `swing_sweep_m` (L_s); `h_offset_m` is H when
`k_m_hz` is 0; `contact_k`, `contact_q` are k_c, Q_c. The scheme is the old one: the lips step
explicitly from the pressures at step i, the Bernoulli flow is solved implicitly with the
cup's node. Rust and Python agree to the last bit on the test's controls.

### 2.2 Two changes to Adachi & Sato, and why

1. **The collision.** Their closed lips get three times the lip's stiffness more and Q 0.5. On
   this horn that holds the lips shut about 25 % of the cycle (the collision's own half period is
   0.19 T), which puts a null near h4 and a weak h3: measured, `adachi` C4 0 / -5 / -12 / -14.
   I predicted that a 10 % closure needs a contact spring of about 25 times the opening's.
   Measured with 100 times and Q_c 3: open share 0.94-0.95, C4 0 / -3 / -7 / -11 at half the
   opening. Soft tissue is close to incompressible, so a stiff collision is physical; its
   stiffness and loss are not sourced (section 2.3).
2. **No channel force while the lips touch.** There is no channel then. Kept, the cup's large
   negative pressure during closure holds the lips shut. I had predicted the channel term
   would snap the lips shut and shorten the closure; it lengthened it instead. That prediction
   was wrong.

### 2.3 Parameters for a trumpet player (the prototype `fable_w10`)

| value | symbol / field | used | source |
|---|---|---|---|
| lip length, joint to tip | L, `swing_len_m` | 4 mm | Adachi & Sato, TR-H-177 Table I (the joint at (0, 4) mm) |
| lip thickness | d, `thick_m` | 2 mm | same, Table I |
| tip at rest, downstream of the joint | `x_rest_m` | 1 mm | same, Table I |
| mass per face area | `mu_hz` | 678 / f_lip kg/m^2 | same: m = 1.5 / ((2 pi)^2 f_lip) kg for the pair, per lip over b L = 7 x 4 mm |
| Q, lips apart | `q` | 3 | same, Table I. Newton et al. 2008 measured 1.2-2.4 (outward) and 2-5 (inward) on trombone players |
| rest opening | H, `h_offset_m` | 0.2 mm | same: theirs is tuned per note, -0.2 to 4 mm as an opening; one value kept here |
| swept flow's length | `swing_sweep_m` | 4 mm | same, Eq. 6 (the swing's term; one lip, as they write it) |
| channel width | `width_m` | 10 mm | provisional: between Adachi & Sato's 7 mm and Boutin 2015's measured 11-15 mm on a trombone, scaled by the cup's diameter (16.8 / 25.5 gives 7-10 mm). `fable` keeps 7 mm |
| area law | `area_exp`, `smooth_m` | w h | Adachi & Sato Eq. 5. Bromage's measured exponents are 1.2-1.9 (trombone): not adopted, see section 6 |
| collision spring | `contact_k` | 100 x the opening's | provisional: model knowledge (sized for the ~10 % closure Boutin 2015 measured; 30, 100 and 300 gave 7.8, 9.1 and 6.8 dB on C4 at Q_c 3, without the swept flow) |
| collision loss | `contact_q` | 3 | provisional: model knowledge (0.5-1 gave purer tones on C4) |
| channel force while touching | `chan_closed` | 0 | design: no channel when the lips touch |
| swing's resonance and Q | `swing_ratio`, `q_swing` | 1, Q | Adachi & Sato (one spring for both directions). Newton's measurements put the outward resonance at 0.5-0.6 of the played note: untested here |
| lips' resonance per note | ratio x f | 0.85-0.95 | the study's choice per note against Iowa mf (the player's control) |

Nothing was fitted to a published figure. The thresholds (section 3) fall in Fletcher &
Tarnopolsky's range without a fit; fitting `mu_hz` to K = 7 Pa/Hz is the adopting session's.

## 3. Linear stability on the horn

`varimu/woodwind/lip_analysis.py`: the lip linearized about its open equilibrium (`lip_linear`),
the Bernoulli flow's two terms and the swept flow into the horn's input impedance
(`horn_response`, the same matrices `impedance.py` solves), the threshold where the loop gain
passes 1. `scripts/trumpet_lip_stability.py [--time]` -> `reports/woodwind/trumpet/fable/
stability.json` (`stability_time.json` holds the run with the time-domain checks).

Threshold as K = p / f in Pa/Hz, and the frequency born there in cents from the horn's peak
(measured; F&T's players: K 4-8, 7 for the professional):

| lip | written | ratio 0.90 | 0.95 | 1.00 | 1.10 |
|---|---|---|---|---|---|
| one-mode | C4 | 7.9, +79 c | 7.5, +101 c | none | none |
| one-mode | C5 | 8.1, +52 c | 7.8, +70 c | other partial | other partial |
| Adachi & Sato | C4 | 5.2, -180 c | 4.9, -126 c | 5.0, -81 c | 6.9, -5 c |
| Adachi & Sato | C5 | 5.6, -180 c | 5.0, -131 c | 4.9, -88 c | 6.3, -17 c |
| `fable` (7 mm) | C4 | 6.3, -184 c | 6.2, -127 c | 6.5, -78 c | 9.0, +10 c |
| `fable_w10` | C4 | 5.7, -218 c | 5.8, -156 c | 6.2, -100 c | 8.5, +3 c |
| `fable_w10` | G4 | 6.2, -195 c | 6.2, -137 c | 6.6, -85 c | 9.2, +14 c |
| `fable_w10` | C5 | 6.6, -212 c | 6.5, -158 c | 6.8, -105 c | 8.8, -3 c |
| `fable_w10` | G5 | 7.1, other | 8.6, -97 c | 7.9, -65 c | 9.9, +18 c |

- The one-mode lip starts 50-100 c **above** the peak and only for ratios below 1. The
  two-dimensional lip starts **below** the peak for ratios up to about 1.1 and crosses it
  there. Real players sit near the peak, on either side.
- Time-domain thresholds on C4 agree with the linear ones to 10-40 %: one-mode at 0.90 7.2
  (linear 7.9); Adachi at 1.00 5.4 (5.0); `fable` at 1.00 6.9 (6.5), at 0.90 7.3 (6.3).
  Entries of 60 in `stability_time.json` are the bisection in `trumpet_lab.threshold_pa`
  landing in another regime, not silence.
- At the ratios the tone study chose (0.85-0.95) the oscillation born at threshold is far
  below the peak (the lips' own). The played note then rises toward the peak as the breath
  grows (section 5.2). This is the prototype's weakest point.

## 4. Predictions made before running, and what happened

| prediction | basis | outcome |
|---|---|---|
| the baseline's cup h2 is cos(pi D) of h1: -7 dB at D 0.65 | the rectangle of 1.1 | -7 dB (the first study's number) |
| no symmetric clipped opening reaches Benade's loud cup on this horn; brief openings are 10 dB too quiet | 1.1, F&T's Fig. 1 | measured with `lip_analysis.forced` (`scripts/trumpet_diag/forced_lip.py`): open 15 %, 6.6 kPa: 0 / +3 / 0 / -12 / -25, 91 dB; open 90 %, 2 mm: 0 / -3 / -7 / -13 / -21, 98 dB |
| a lip that closes briefly dips the cup to several p_m negative and reaches F&T's levels | zero mean, 1.1 | `fable_w10` C4: -3.8 p_m and 94 dB at 3.3 kPa, -4.9 p_m and 104 dB at 6.5 kPa (F&T about 92 and 103). The dips may be too deep, section 6 |
| Adachi & Sato's channel force snaps the lips shut and shortens the closure | positive feedback as the cup falls | **wrong**: closed 25 % of the cycle; the force holds them shut |
| a 10 % closure needs a contact spring about 25 x the opening's | half a period of the collision | open share 0.94-0.95 at 100 x |
| heavier lips open less (tried as the way to a ~1 mm opening) | the static deflection | half right: `mu_hz` x 1.5 and x 2 open 1.1-2.0 mm at the chosen cells, but the cup goes purer and the mean rises to 8.4 and 10.7 dB (6.2 before) |

## 5. Measurements

Held notes of 0.6 s, measured over the second half, one seed, the fast engine. Commands at the
end. Grid: lip ratio 0.85-1.20, breath 1-4 times 7 Pa/Hz x f.

### 5.1 The cell closest to Iowa mf per note (`trumpet_lip2d_study.py`)

Radiated h1-h8 rms vs Iowa mf, dB; in brackets the cell's pitch re equal temperament, the peak
opening, and the radiated h1 re the strongest of h4-h6.

| lip | mean | C4 | G4 | C5 | G5 |
|---|---|---|---|---|---|
| one-mode | 6.9 | 8.5 (+6 c, 2.3 mm, +3 dB) | 5.3 (+29 c, 2.0 mm) | 4.9 (+16 c, 1.3 mm) | 8.8 (-6 c, 0.8 mm) |
| Adachi & Sato | 5.8 | 9.0 (+22 c, 3.9 mm, +2 dB) | 6.3 | 4.5 | 3.3 |
| `bounce` (stiff collision) | 6.2 | 9.1 (-40 c, 1.4 mm, -8 dB) | 6.6 | 5.0 | 4.0 |
| `fable` (+ swept flow) | 5.8 | 6.5 (-41 c, 2.8 mm, -11 dB) | 6.6 | 5.9 | 4.1 |
| `fable_w10` (+ 10 mm) | 5.2 | 5.3 (-49 c, 2.7 mm, -14 dB) | 6.2 (-24 c, 2.7 mm) | 5.5 (-16 c, 2.7 mm) | 3.9 (+21 c, 2.1 mm) |

The first study's 5.4 for the one-mode lip used breaths up to 8 times threshold; on this grid
(up to 4 times) it is 6.9. Iowa's C4 h1 is -22 dB; `fable_w10`'s is -14 dB.

The cup at those cells against Benade's loud curve (h1-h8 for C4, h1-h5 for C5, h1-h4 for G5):

| lip | C4 cup | rms | C5 cup | rms | G5 cup | rms |
|---|---|---|---|---|---|---|
| Benade, loud | 0 / -1.5 / -2 / -4.5 / -7 / -8.5 | | 0 / -5.5 / -11 / -18.5 | | 0 / -12 / -22.5 / -26 | |
| one-mode | 0 / -7 / -16 / -16 / -21 / -24 | 10.2 | 0 / -12 / -18 / -25 | 5.6 | 0 / -20 / -26 / -41 | 7.4 |
| Adachi & Sato | 0 / -5 / -12 / -14 / -18 / -22 | 11.8 | 0 / -7 / -16 / -20 | 2.6 | 0 / -10 / -21 / -27 | 1.1 |
| `fable_w10` | 0 / -2 / -4 / -7 / -12 / -16 | 7.9 | 0 / -5 / -12 / -22 | 5.3 | 0 / -9 / -27 / -30 | 3.4 |

C4's rms is carried by h6-h8, where the horn's impedance is 13-19 dB under h1 (section 1.4);
through h5 `fable_w10` is within 5 dB of Benade. On C5 and G5 Adachi & Sato's own lip is the
closest to Benade.

### 5.2 The tone against the breath (`trumpet_lip_breath.py`)

Written C4, lip ratio 0.85. Level in dB SPL at 1 m (unweighted); F&T's Fig. 1 for a low note
reads about 82 / 92 / 103 dB(A) at 2.0 / 3.3 / 6.6 kPa.

| breath | one-mode: level, opening, cup h1-h5 | `fable_w10`: level, opening, closed share, pitch, cup h1-h5 |
|---|---|---|
| 2.0 kPa | 77 dB, 1.2 mm, 0 / -14 / -26 / -40 | 86 dB, 1.0 mm, 5 %, -96 c, 0 / -3 / -7 / -15 / -19 |
| 3.3 kPa | 89 dB, 1.7 mm, 0 / -6 / -16 / -16 / -20 | 94 dB, 1.45 mm, 5 %, -62 c, 0 / -2 / -5 / -10 / -14 |
| 4.9 kPa | 93 dB, 2.3 mm, 0 / -7 / -16 / -16 / -21 | 100 dB, 2.1 mm, 6 %, -51 c, 0 / -1 / -4 / -9 / -12 |
| 6.5 kPa | 96 dB, 3.0 mm, 0 / -7 / -15 / -15 / -21 | 104 dB, 2.7 mm, 6 %, -49 c, 0 / -2 / -4 / -7 / -12 |
| 9.8 kPa | 101 dB, 4.3 mm, 0 / -7 / -15 / -15 / -21 | 109 dB, 4.1 mm, 7 %, -53 c, 0 / -1 / -3 / -6 / -10 |

- The prototype's cup develops with the breath as Benade's does (his p: 0 / -4.5 / -11; mp:
  0 / -1.5 / -3 / -6 / -8.5; loud: 0 / -1.5 / -2 / -4.5 / -7). The one-mode lip's is frozen
  from 2.4 kPa up.
- Its level follows F&T's curve within about 4 dB over 2-10 kPa. The one-mode lip is 6-8 dB
  quiet at the top.
- **The opening is 1.0-1.45 mm up to twice the threshold and grows linearly after.** It passes
  1.5 mm at about 3.5 kPa on C4.
- Against Iowa pp the prototype's C4 is 3.8-6.4 dB at every breath from 2 kPa; Iowa's pp C4 is
  itself rich (h1 at -18 dB), so pp and mf are not far apart there.
- On C5 (ratio 0.90) the pitch runs from -82 c at 4.1 kPa to -11 c at 19.6 kPa.

## 6. What is left

- **The opening at loud levels (2-4 mm) and the swing (-1.5 to +6 mm at the loud cells).** A
  trumpet's cup is about 10 mm deep; a 6 mm swing is not credible. Next: a bound on the swing
  (the cup's wall, tissue stiffening on x), which should also bound the opening through the
  lever. `stiff_m` on the opening alone made the tone purer (`bounce_stiff2`: 7.2 dB mean).
- **Pitch.** 15-50 c flat of the horn's peak at the chosen cells and rising 40-70 c over a
  crescendo. Players sit within about 20 c of the peak (Boutin 2015: 85 % of trombone notes
  above it, by 19 c on average). Higher lip ratios (1.0-1.1) play at the peak but with a purer
  cup. Untested and the most promising: Newton's measured layout, the outward (swing)
  resonance at 0.5-0.6 of the note and the opening's above it (`swing_ratio`, `q_swing` exist).
- **The cup's dips, -4 to -5 p_m.** Adachi & Sato's own mode II dips to -1.6 p_m; Stevenson's
  trombone mouthpiece swings are about 2 kPa in normal playing. Ours are probably too deep by a
  factor of two or more, which would also explain the large swing. The horn's peaks
  (66-142 MOhm) set them; I did not check those magnitudes against a measured trumpet in
  absolute units.
- **The area law.** w h closes along the whole width at once. Measured openings narrow as they
  close (Bromage: area ~ h^1.2-1.9), which softens the cut-off. Not tried on the prototype.
- **G4** has no Benade curve; its 6.2 dB is mostly h6-h8 (TP3's band) and h1.
- **Only held notes, one seed.** Attacks, slurs, valve changes and the tongue were not run on
  the new lip. The handoff's slow regrowth fault is unmeasured here.
- **The horn** (sections 1.3-1.5): the transfer's low end and the mouthpiece's envelope. Both
  are outside this handoff and both limit the Iowa measure.
- **No trumpet-specific lip measurement is open.** Every measured figure used is trombone or
  horn.

Sources I could not read (open access but refused automated fetches; a browser should open
them):

```
https://hal.science/hal-03094997
```
```
https://hal.archives-ouvertes.fr/hal-01245846v4/file/VelutEtColl_LSABrassInstrumentPedalNote_AAA2017.pdf
```
```
https://hal.science/hal-01106940v1/file/b_s20.pdf
```
```
https://hal.archives-ouvertes.fr/hal-00474993
```
```
https://hal.science/hal-00474644/document
```
```
https://catalog.lib.kyushu-u.ac.jp/opac_download_md/25703/1925_765.pdf
```

(Fréour et al. 2020, trumpet lip parameters; Velut et al. 2017; Eveno et al. 2014, played
pitch against the peak; Cullen, Gilbert & Campbell 2000; Bromage et al. 2010; Kaburagi et al.
2011.) Paywalled: Adachi & Sato's JASA final,

```
https://doi.org/10.1121/1.414601
```

and Elliott & Bowsher 1982 (measured trumpet mouthpiece pressures against mouth pressure: the
check the dips need), Backus & Hundley 1971, Copley & Strong 1996, Fréour & Scavone 2013.

Read and saved in `cache/woodwind/sources/trumpet/` (by a research subagent, which reported
the numbers quoted above with their tables and pages): `adachi_sato_1995_2d_lip_atr_tr-h-0177.pdf`,
`adachi_sato_1994_atr_tr-h-0081.pdf`, `boutin_2015_trombone_pressure_flow_lip.pdf`,
`boutin_2020_lipping.pdf`, `bromage_2007_thesis_lip_motion.pdf`,
`stevenson_2009_thesis_lip_motion.pdf`, `newton_2009_thesis_lip_reed.pdf`,
`newton_2008_lip_mechanical_response_jasa_el.pdf`, `richards_2003_thesis_lip_reed.pdf`,
`freour_2023_fa_trumpet_comparison.pdf`, `matteoli_2021_arxiv_2112.08751.pdf`,
`vergez_rodet_2001_icmc_trumpet_player.pdf`. I read Fletcher & Tarnopolsky and Benade myself;
the others I know only through that report.

## 7. Renders

`reports/woodwind/trumpet/fable/<note>_abc.wav` for written C4, G4, C5, G5: the Iowa mf note,
the one-mode lip, the prototype, in that order with 0.4 s between, each at -23 LUFS, 48 kHz.
The single takes are beside them (`_iowa_mf`, `_one_mode`, `_fable_w10`). The model's takes are
steady notes with a 30 ms fade; Iowa's have a player's attack and decay.

What to listen for:
- C4: whether the prototype loses the one-mode lip's hollow, fundamental-heavy tone and gains
  the buzz around 1-1.5 kHz. It will still be duller than Iowa above 2 kHz.
- G4 and C5: the prototype should be brighter in the 1-2 kHz range; above that both models are
  short of Iowa.
- G5: the one-mode lip is nearly a sine; the prototype has a second harmonic.
- The prototype's notes are 16-49 c flat (G5 21 c sharp). That is audible against Iowa and is
  the pitch fault of section 6, not the tone.

## 8. Steps for the adopting session

1. **Decide the target first.** Add Benade's internal spectra (the table in 1.3, `BENADE` in
   `scripts/trumpet_lip2d_study.py`) as the cup's reference in `reference.py` or the lab, and
   score lips on the cup against it per dynamic. Keep Iowa for the radiated check, with the
   floors of 1.5 beside each number.
2. **Before freezing any lip, try Newton's layout** on the prototype: `swing_ratio` 0.5-0.7,
   `q_swing` 1.5-2.5, lip ratio 1.1-1.4, and a bound on the swing. Check pitch against the
   horn's peak over a breath series (`trumpet_lip_breath.py`) and the cup's dips against
   Elliott & Bowsher if the user can fetch it.
3. **If the prototype is adopted as it is**, freeze `trumpet_lip2d_study.OPTIONS["fable_w10"]`
   as the trumpet's `Lip` (a constant beside `trumpet.py`, not in `brass.py`), then redo, in
   this order:
   - the slide (`trumpet.tune_slide`): the lip now plays below the peak, so the horn must be
     shortened further than -12.8 mm, and the fit should be made at one stated breath;
   - the lips' mass (`mu_hz`) on Fletcher & Tarnopolsky's thresholds, with `lip_analysis.threshold`
     for the search and `trumpet_lab.threshold_pa` for the check (it sits at K 5.7-8.6 unfitted);
   - the slots (`trumpet.find_slots`): the usable ratios are 0.85-1.10, not 0.70-0.95;
   - TP4's embouchure search, with the breath-dependent pitch in the cost.
4. **Check before trusting it in a phrase:** a tongued attack and a lip slur on the new lip
   (rise times against the old 180-350 ms), a valve change through half-valve, three seeds,
   and that `brass.simulate`, the tuba and the old trumpet's tests are untouched
   (`tests/test_trumpet.py`, `tests/test_tuba.py`).
5. **The horn, separately:** the cup -> 1 m transfer's h1 (a far-field check against a
   spherical-wave bell model or a measured transfer function, Elliott, Bowsher & Watkinson
   1982), and the mouthpiece's cup volume against a Bach 7C with lips in it. Both move every
   Iowa number.
6. `lips.py`'s outputs gained `swing`; `brass_run` now returns six arrays. Nothing else calls it.

## 9. What was built, and how to reproduce

- `varimu/woodwind/lips.py`, `crates/circuitsim/src/brass.rs`: the two-dimensional lip as
  options (section 2.1). Every option at its default leaves the old path bit for bit
  (`test_python_loop_is_brass_simulate` passes).
- `varimu/woodwind/lip_analysis.py`: `horn_response`, `forced`, `lip_linear`, `loop_gain`,
  `threshold`.
- `tests/test_trumpet_lips.py`: three new tests (the engines agree on two two-dimensional lips
  with every new option moved; the linear threshold brackets the engine's). 7 pass; with
  `tests/test_trumpet.py` 16 pass. `ruff check` and `ruff format --check` are clean on the new
  files; `cargo clippy -p circuitsim --all-features -- -D warnings` passes.
- Scripts: `scripts/trumpet_lip2d_study.py`, `trumpet_lip_stability.py`, `trumpet_lip_breath.py`,
  `trumpet_lip_renders.py`, `scripts/trumpet_diag/horn_vs_iowa.py`, `forced_lip.py`.
- Results: `reports/woodwind/trumpet/fable/` (`study_<lip>.json`, `stability.json`,
  `stability_time.json`, `breath.json`, the WAVs). The `study_c*_q*_ch*.json` files are the
  collision sweep on C4 only.

```sh
uv run --extra fast --extra listen python scripts/trumpet_lip2d_study.py --only one_mode adachi bounce fable fable_w10   # 5.1
uv run --extra fast --extra listen python scripts/trumpet_lip2d_study.py --notes C4 --only adachi_free c30_q3.0_ch0 c100_q3.0_ch0 c300_q3.0_ch0   # 2.2's collision sweep
uv run --extra fast --extra listen python scripts/trumpet_lip2d_study.py --only bounce_mu1.5 bounce_mu2 bounce_stiff2   # section 4, last row; section 6
uv run --extra fast --extra listen python scripts/trumpet_lip_breath.py        # 1.5, 5.2
uv run --extra fast --extra listen python scripts/trumpet_lip_stability.py --lips one_mode adachi fable fable_w10 [--time]   # section 3
uv run --extra fast --extra listen python scripts/trumpet_lip_renders.py       # section 7
uv run --extra fast --extra listen python scripts/trumpet_diag/horn_vs_iowa.py # 1.4
uv run --extra fast --extra listen python scripts/trumpet_diag/forced_lip.py C4   # section 4, second row
uv run --extra fast --extra listen pytest tests/test_trumpet_lips.py tests/test_trumpet.py -q
```
