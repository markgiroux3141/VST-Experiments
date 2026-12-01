# Brass: what the trumpet and the tuba still lack

2026-11-30, written at the user's ask for when the brass is picked back up. Nothing here is built.
It starts from where `docs/WOODWIND_PLAN.md` left the trumpet and the tuba ("The trumpet", "The tuba":
"What it showed", "Options") and lists what a more complete brass model would add, as work packages
in a suggested order. **The references below are from model knowledge unless marked otherwise:
check each one before using any of its numbers** (the Hard rules' `source` tags still apply).

## Where the brass stands

Built: `varimu/woodwind/brass.py` (the engine: `air.py`'s staggered plane-wave scheme generalized to a
network of tubes, piston valves whose ports are two circles' overlap so half-valving exists, a
one-mode outward-striking lip after Matteoli et al. 2022 / Velut et al. 2017, a tongue, the bell as a
monopole with an on-axis shelf), `trumpet.py` (OpenWInD's Bach-like Bb bore, loops tuned on the
input impedance, the lips' mass fitted to Fletcher & Tarnopolsky's thresholds) and `tuba.py` (a BBb
bore fitted to the measured Besson BE994 impedance, four plain valves, Mattéoli's lips unfitted).

What works, without being put in: the valve-combination sharpness on the trumpet's 3rd partial (C#4
+53 c), the tuba's non-compensating flaw at Eb1 / E1, piston changes that glide through half-valve in
32-52 ms, thresholds proportional to f (6.6-7.3 Pa/Hz).

What doesn't (the measured faults, both instruments):

| Fault | Trumpet | Tuba |
|---|---|---|
| Slurs and attacks regrow slowly (~13 dB / 100 ms) | slurs 180-310 ms, tongued 350 ms | slurs 257-334 ms, tongued 596 ms |
| The low notes' fundamental too strong vs h2-h6 | +15-20 dB | +9 dB mf, +15 ff |
| The top notes too pure | yes | yes |
| pp too rich (a large oscillation at threshold) | yes | (pp hardly in Iowa's set) |
| Low register sharp although the horn is in tune | loud low notes 25-45 c *flat* | bottom octave ~+60 c |
| Pedal tone | - | Bb0 plays 230-510 c above |
| Cost (Python) | 3.1x real time | 6.2x real time |

Tried without effect on h1: the bell's spherical wavefront, the lips' Q / width / rest opening, the
breath's level, the bell's on-axis gain. Lip Q 15 (outside the published 3-7) halves the regrowth
times and improves the bands but leaves h1 where it is.

**The shortcoming in one line:** the passive horns now match measurements (the trumpet's bore is
measured, the tuba's impedance fitted to 12.3 c rms), so what is left is almost entirely **the lips
and the player**, plus a listener model too simple to compare tone with Iowa honestly.

## Rules for whoever picks this up

- **Don't edit `brass.py`, `trumpet.py` or `tuba.py`.** Their fits are cached on their source (the
  tuba's on its syntax tree); an edit refits for ~25-65 min. Put new physics in a module beside
  them (`double_reed.py` beside `air.py` is the precedent), with old calls bit for bit unchanged.
- **Predict before refitting.** For each package, write down which fault it should move, in which
  direction and roughly by how much, then measure (WOODWIND_PLAN.md's habit; the "Check against
  reality" rule: a mechanism that only agrees with itself is not validated).
- **One value fitted per published figure**, the rest sourced or flagged provisional.
- If `docs/fable/F2_TWO_MODE_LIP.md` exists by then (the Fable handoff's F2, not yet run as of
  this writing), BR1 starts from it.

## Work packages

### BR0. Baselines before any physics (cheap)

1. **Real attack and slur times.** The fault table says "real: tens of ms" from model knowledge.
   Measure the Iowa trumpet and tuba notes' onsets (tongued, every dynamic) with the same envelope
   measure `trumpet_study.py` uses on the model, so both rows of the table come from one
   measurement. Slurs aren't in Iowa: find a published measurement of lip-slur transition times
   (candidates: the Edinburgh theses, Campbell, Gilbert & Myers 2021) or record nothing and say so.
2. **A linear stability analysis** of the one-mode lip on both measured impedances: threshold
   pressure and playing frequency against the lip's resonance, per note. It shows how much of the
   low-register pitch error and the pedal's failure the one-mode lip predicts *before* anything
   new is built, and is the yardstick BR1 is judged by. (F2 asks for the same; do it once.)
3. **The listener.** Iowa's tuba was recorded at 5 ft with the bell pointing up; the trumpet's
   placement isn't in `reference.py`. Before blaming the lips for h1, bound how much a monopole at
   1 m vs an on-axis or off-axis microphone moves h1 against h4-h6 (BR4 builds the real thing).

### BR1. The lips: two modes and a contact (the main lever)

The faults in the table are the one-mode lip's known faults. Three additions, in this order:

1. **A second mode** (the "swinging door" outward mode plus the "sliding door" upward mode).
   Sources: Cullen, Gilbert & Campbell, *Acustica* 86 (2000); Newton, Campbell & Gilbert, *JASA*
   123 (2008), mechanical response of real and artificial lips (the parameter source); the Forum
   Acusticum 2023 work cited in WOODWIND_PLAN.md on the one-mode lip's sharp intonation. Expected:
   faster regrowth (an inward-striking component lowers the threshold near the horn's resonance),
   a richer cup pressure (h2-h6 up, so h1 relatively down), the pitch pulled less toward the lip's
   own resonance (the tuba's bottom octave and the pedal). It needs a sourced second mode for a
   trumpet player and a tuba player; the tuba's lip frequencies (25-100 Hz) sit below every
   measured range, so expect extrapolation and flag it.
2. **The lips' open area as measured**, not `w h^2 / (h + h0)`: Bromage, Campbell & Gilbert, *Acta
   Acustica united with Acustica* 96 (2010), measured trombone lip openings from high-speed video.
   The closure's shape set the trumpet's top octave by 10 dB, so this is a tone lever.
3. **Lip contact.** Today the lips shut with no force; an impulse made the clarinet buzz. A
   regularized contact (a stiff spring past closure, energy-stable in the scheme: Bilbao's
   *Numerical Sound Synthesis*, Wiley 2009; the NESS brass, Harrison, Bilbao, Perry & Wishart,
   *Computer Music Journal* 39(4), 2015) is what loud playing does and may change ff's tone and
   the pp onset.

Later option: a distributed lip (Adachi & Sato, *JASA* 99(2), 1996, a 2D lip vibration model of
the trumpet), if two modes still miss.

Deliverable: `varimu/woodwind/lips2.py` (or `brass2.py`), a trumpet and a tuba on it next to
today's, the fault table re-measured, A/B renders in `reports/woodwind/brass_lips/`.

### BR2. The player's airway (upstream)

The clarinet already has a vocal tract (`varimu/woodwind/tract.py`, after Fritz & Wolfe 2005; off by
default). For brass, Fréour & Scavone, *JASA* 134(5) (2013), measured the upstream airway's
influence on the lips in trumpet playing: small in the low register, real in the high register and
in attacks. Reuse `tract.py` in front of the lips (the mouth pressure becomes the tract's last node,
not an ideal source). Expected: the top notes less pure, attacks shaped by the mouth cavity's
response; check that the low register doesn't move. Cheap once BR1 exists, since the lips' coupling
is the same.

### BR3. The player: attacks, slurs, dynamics

The engine's player is minimal (breath ramp, a 20 ms lip retune, a tongue seal). Real playing that
changes the sound:
- **The tongue's release** with the overpressure built behind it (a bigger seed), as
  WOODWIND_PLAN.md's trumpet option 4 says; checked against BR0's measured attack times.
- **Lip slurs** where the lips retune ahead of the valves and overshoot a little, and the breath
  surges across a partial change (players "blow through" a slur).
- **An embouchure per dynamic**, as the oboe got (`Oboe.pp_slots` / `ff_slots`): pp on a lower
  lip tension and smaller opening, ff tighter; this is the player's answer to "pp too rich" if
  BR1 alone doesn't fix it.
- **Lip vibrato** (the jaw moving the lip tension) on the oboe's `vibrato.py` pattern.
- Idioms that come for free once the lips are right and are worth a demo: pedal tones, false
  tones, falls and doits (a lip glide across partials), lip trills, half-valve effects.

### BR4. Radiation and the listener

- **The bell's directivity** instead of a monopole with a shelf: a flared bell beams the top
  harmonics on axis. Either a tabulated directivity from the literature or the project's own BEM
  (`varimu/mics/bor.py` solves bodies of revolution: a bell is one), giving the pressure at any
  angle and distance.
- **The radiation impedance of the bell's mouth** from the same BEM, replacing the plane-wave load
  (the spherical-wavefront cap made 1-2 dB; the BEM is the exact version).
- **The microphone where Iowa's was** (the tuba's 5 ft, bell up), so tone is compared like for like.
- **Into the Room view:** a brass player as a directional source (`varimu/rooms/directivity.py`
  already has presets; add a trumpet and a tuba from the BEM).
- Low priority, mostly controversial in size: the bell's wall vibration (Kausel, Zietlow & Moore,
  *JASA* 128 (2010); a few dB in some bands).

### BR5. Valves and slides as built

- **The tuba's compensating system** (the BE994's real one: the 4th valve routing the air back
  through extra loops on valves 1-3): the fix for Eb1 / E1. Loop lengths unpublished: tuned on the
  impedance like the others.
- **The trumpet's 1st- and 3rd-slide triggers**, played: the player kicks the 3rd slide out for
  C#4 / D4. The model already predicts the sharpness the triggers exist for; the player then fixes
  it as real players do.
- **Rotary valves** (the Iowa CC tuba, a future horn): a rotor's port geometry instead of a
  piston's, the same two-path junction.
- The loops' real geometry (bends, the valve's internal passages) is a small effect below the
  cut-off; only if the impedance fit asks for it.

### BR6. Mutes

The most audible "completeness" item for the trumpet: straight, cup and harmon mutes. Each is an
acoustic element in the bell: a blocking body with a small annular leak (straight), plus a cup
cavity (cup), or a sealed chamber with its own stem tube (harmon, the iconic one). They fit the
network as tubes and cavities; their input impedance effect is measurable and published (sources to
find: Backus' mute measurements in *JASA* in the 1970s are the classic candidate). Each mute is one
geometry and no new physics, so a good first win after BR1.

### BR7. Nonlinear propagation (brassiness)

At ff the wave steepens toward a shock in the long cylinder (Hirschberg, Gilbert, Msallam &
Wijnands, *JASA* 99(3), 1996, "Shock waves in trombones"; Myers, Pyle, Gilbert, Campbell, Chick &
Logie, *JASA* 131(1), 2012, the brassiness parameter, which ranks instruments by their bore). It is
the "brassy" ff. Iowa's ff trumpet barely needs it and the tuba's brassiness parameter is low, so
it is last among the tone items; it matters for the trombone (BR8). In the scheme it is a
nonlinear advection term in the cylinder's cells (NESS has it); it costs a stable step at large
amplitude.

### BR8. More brass on the same engine

- **The trombone first:** OpenWInD has a measured trombone bore, Matteoli's lip values are a bass
  trombone's, and the slide is a continuous length (a moving junction: the glissando and the
  slide's own timing between positions). No valves needed, and BR7 matters most here.
- Then the flugelhorn and euphonium (Mattéoli et al.'s ghost-note paper measures euphoniums and
  saxhorns too), the French horn (the hand in the bell as a variable obstruction, stopped horn).

### BR9. Speed

3-6x slower than real time in Python. The woodwinds' path to live play would be the Rhodes /
Wurlitzer pattern: a Rust port as a keyed medium on `keyed.rs` (monophonic, one bore network per
instrument), Python the reference within a stated dB. Only worth it once BR1-BR3 settle the
physics, or the port is redone.

## Suggested order

BR0 (a day, no new physics) -> **BR1** (the main lever; F2's study first if it exists) -> BR2 (cheap
on BR1) -> BR3 -> BR6 (a quick, very audible win) -> BR4 -> BR5 -> BR8 with BR7 -> BR9.

## Open decisions (the user's)

1. Whether BR1 waits for the Fable handoff's F2 study or starts directly.
2. Lip Q 15 meanwhile (twice as fast, outside the published range) or keep Q 7 until BR1.
3. Which tuba: keep the BBb fitted to the BE994, or source a measured bore (Myers' Michaelstein
   paper, Campbell, Gilbert & Myers 2021: the user would fetch the pages) and/or build the Iowa CC.
4. Mutes before or after the radiation work.
5. The trombone as the next brass instrument, or deepen the trumpet first.
6. Whether brass should ever play live (BR9), or stay offline renders like the other winds.
