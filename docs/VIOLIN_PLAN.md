# A violin played by its player's hands

2026-11-30, the user's ask after the woodwinds and brass ([WOODWIND_PLAN.md](WOODWIND_PLAN.md)):
"replicate a violin" the same way. Built in the worktree `../VST-Experiments-violin` (branch
`violin`) beside another session. Offline Python, `varimu/violin/` (outside the render cache
key), as the woodwinds were.

## The idea, carried over

On the woodwinds a keyboard key presses the instrument's own holes and valves, so a note
depends on the note it came from. On a violin a key is a note the **player** has to find:
- **the left hand** chooses a string and a finger, and the finger falls onto the string (or
  lifts off it, or slides along it in a shift);
- **the bow** keeps its stroke (a slur), changes direction (a detached note), or tilts across
  to another string.

So the same note arrives differently from different notes: a hammer-on, a pull-off (the
string between two fingers is suddenly speaking), a string crossing (the bow passes through a
double stop), a shift (the finger slides, a portamento), a bow change (the Helmholtz motion
rebuilt). None of these is an effect laid on top; each is the hands acting on the physics.

Things a violin has that no instrument here had:
- **stick-slip friction as the excitation of a string** (the Rosin Wheel Organ bowed bars);
- **four strings on one bridge:** the open strings ring in sympathy;
- **intonation is the player's:** the instrument has no fixed pitches but its open strings.
  Finger positions are equal temperament on the open length by default; the pitch that comes
  out (the finger's width, the bridge's give, the bow's flattening) is the prediction, and a
  table tuned by ear is a later step (the player's job, not the instrument's).

## The engine (`varimu/violin/fd.py`, `engine.py`)

One coupled system per sample at 96 kHz:
- **Each string** a stiff, lossy string on a finite-difference grid (Bilbao, *Numerical Sound
  Synthesis*, 2009, ch. 7: the explicit scheme with frequency-dependent loss, the grid at its
  stability bound). One transverse polarization, the bow's (parallel to the top plate); the
  second is an option.
- **The bow:** a contact at a distance from the bridge with the bow's speed and a normal force
  per string (the bow's tilt shares it out). The friction force follows a rosin curve with
  stick, solved implicitly inside the step, its root chosen with hysteresis (McIntyre,
  Schumacher & Woodhouse 1983).
- **A finger:** a spring and a damper from the string to the fingerboard over the finger's
  width. Both grow as the finger presses: a light touch only damps (a harmonic), a pressed
  finger clamps (a stop). Solved implicitly, the spring averaged over the step
  (energy-conserving).
- **The bridge and body** (`body.py`): the bridge's top a mass rocking on its feet over the
  body's modes (the "bridge hill"), all four strings pulling on it, stepped exactly as one
  diagonalized linear system.
- **The sound:** each body mode a monopole of an effective area, 1 m away.

Checked so far (`tests/test_violin_engine.py`, on a test string): the friction solve obeys its
law; a bowed string settles into Helmholtz motion (one slip a period, sticking 1 - beta of it);
a pressed finger stops the string within 25 c; a light touch at the middle sounds the octave.

## The player (`varimu/violin/player.py`)

Monophonic, last-note priority, as the woodwinds' `perform`:
- **Where:** the hand stays in its position while the note is there (first position: G3-B5),
  shifts on the E string above, and the string is the lowest that has the note.
- **Fingers** fall and lift with the woodwind fingers' timing; fingers behind the playing one
  stay down. A shift on one string is guided by the last note's finger, sliding with its
  pressure eased.
- **The bow:** from silence, the hair settles, then the stroke accelerates; legato keeps the
  stroke; a detached note changes direction; it changes by itself when the stroke runs out.
- **Velocity** moves speed, force and distance from the bridge together.
- **Vibrato:** optional (a rolling finger).

## Milestones

- **VN0 sources** (strings, rosin, body, fingers, the Iowa MIS violin as the reference).
- **VN1 one bowed string** against reality: Helmholtz motion, Schelleng's bow-force limits
  against Schoonderwaldt et al.'s measured ones, the flattening effect.
- **VN2 the body:** the bridge admittance against a measured one; four strings on the bridge,
  sympathy.
- **VN3 the hands:** the experiment of the woodwinds (one note reached from different notes,
  the same transition in several takes, a phrase against crossfaded samples).
- **VN4 tone** against the Iowa MIS violin.

## Sources (VN0, read 2026-11-30)

- **Strings:** Desvages' PhD thesis (Edinburgh 2018, "Table of physical parameters", pp.
  xxix-xxxi, from Pickering 1985 and Percival 2013): linear densities, radii, moduli, the
  core-only bending rule (`violin.STRINGS`). Its E radius implies ~4800 kg/m^3, so the E is
  Schoonderwaldt et al.'s measured plain steel E (0.26 mm, 0.41 g/m). Tensions follow from
  tuning on Guettler's 32.8 cm. Decays: Schoonderwaldt et al. 2008 Table VI (monochord D Q 480,
  E Q 945); Desvages' loss model is fitted to theory (Q ~2200 at A4's fundamental, 4-5x the
  measured), so only its high end is used (T60 1.4 s at 4 kHz).
- **Rosin:** Schoonderwaldt, Guettler & Askenfelt, Acta Acustica 94, 2008 (S08): mu_d 0.4, K
  8 cm/s, z0 20 cm/s (mu_s 0.8); the hair ribbon 10 mm; the measured Schelleng limits.
- **Body:** McLennan's PhD thesis (UNSW), Table 8.3: CBR 411 Hz / 0.15 kg / Q 29, B1- 470 /
  0.12 / 36, B1+ 581 / 0.04 / 58, 620 / 0.20 / 26 (a baroque set-up, near the bass foot); its A0
  row is inconsistent as printed. The statistical modes above 700 Hz and the bridge (1.5 g,
  3 kHz, Q 3) are provisional, to be fitted to a measured admittance: the **CNSM dataset**
  (Pauget Ballesteros et al., arXiv 2605.18305, Acta Acustica 2026; Zenodo
  10.5281/zenodo.18696785, CC BY 4.0: laser-vibrometer bridge admittances of three violins).
  Zenodo refuses automated downloads from here: the user fetches it.
- **Fingers:** Desvages' finger damping 30 kg/s ("conjectured"); fingerboard 270 mm (a maker's
  table). The clamp's stiffness (2e5 N/m) and width (8 mm) provisional.
- **Vibrato:** Fletcher & Sanders 1967: 5-6 Hz, ~30 c extent.
- **Reference:** the Iowa MIS violin (`real instrument samples/Iowa MIS violin/`, 35 arco files,
  pp / mf / ff per string; `varimu/violin/reference.py`). Played **without vibrato** (held notes
  wander 1-3 c rms).

## VN1: the bowed string against a real violin (2026-11-30)

`scripts/violin_schelleng.py` -> `reports/violin/schelleng/`: the open D (S08's Prim D) bowed at
10 cm/s over beta x force, against S08's measured violin D (F_max = 91 mN / beta, F_min = 0.69
mN / beta^2).

What it found:
- **The upper limit is right at small beta:** 107 mN / beta at beta 0.04-0.06 (S08: 91).
- **The Helmholtz region is far too narrow:** at beta >= 0.09 most forces settle in steady
  *multiple slipping* (2-6 main slips a period, perfectly periodic), where the real violin plays
  Helmholtz motion from 0.085 to 1 N. The lower limit, where it exists, is 3-13x S08's.
- **The attack matters** (Guettler's attack diagram, real physics): full force before the bow
  accelerates locks a double slip in; force and speed rising together reach Helmholtz motion
  where the double slip is the other stable regime. The player now raises them together, and a
  bow change dips the force to half.
- **As played** (the instrument's own strings, the player's attacks, pp / mf / ff on 8 notes),
  most notes still multiple-slip.
- **Ruled out:** the body (a one-mode body does the same), the friction curve's sharpness, the
  string's losses and stiffness (the engine test's values double-slip too on this string), a
  slower attack. A coarser grid (h 1.6x the bound) helps one case and not another: not the fix.
- **The 10 mm ribbon as one friction force chatters** (2-3 secondary slips): the bow is a point
  for now (spread over the grid's nearest two spacings).

What is missing, by the literature (Woodhouse & Galluzzo 2004's "the bowed string as we know it
today"): **torsion** (the bow drives the string's surface: v + r omega; Schoonderwaldt's model
puts the torsional impedance in parallel at the contact, Z0 ZR / (Z0 + ZR), lowering the
impedance the bow sees and so the minimum force; Bavu, Smith & Wolfe 2005, arXiv
physics/0505059, measured torsional Q 17 and r omega a third of the stick speed, on a bass
guitar string), **the ribbon's width with compliant hair** (Pitteroff & Woodhouse 1998), and
**thermal friction** (Woodhouse 2003). No violin string's torsional figures found open yet
(Gillan & Elliott 1989; Woodhouse & Loach 1999 measured them).

## Status

2026-11-30 (first session, worktree `violin`): the engine, player, body and Iowa reference
built; the mechanics tested (`tests/test_violin_engine.py`); VN1 run and failing on the
Helmholtz region (above). Speed 8.7x slower than real time in Python (four strings, 416 body
states). Next: the user's call on the bowed string's missing physics (torsion first is the
proposal), and the CNSM download for the body.
