# The Hammond B-3 and the Leslie 122 from physics

Drafted 2026-11-25 from a conversation with the user ("does a hammond b3 organ fit our method
of creating instruments? Why or why not?", then "let's draft it for later"). **Parked: nothing
built, no sources fetched yet.** This plan expands INSTRUMENT_PLAN.md's "Others worth noting"
(the Hammond with a Leslie) and takes over MODULATION_PLAN.md's MD4 (the scanner vibrato) and
its skipped Leslie row. Work the milestones in order, each ending with its "done when" met
and covered by tests (CLAUDE.md). The order is a recommendation; the open decisions are the
user's.

**Every figure about the instrument below is model knowledge, not yet checked against a
source** (tagged *(to verify)* where it matters). HM0 replaces them with the service manual's
figures or marks them `provisional:` in the files that use them (Hard rules).

## Why it fits our method, and where it doesn't

The organ is a machine of parts the project already models:

- **The tonewheels are magnetic pickups**: a steel wheel with a profiled edge turning past a
  magnet and coil, the Rhodes' pickup problem (a field map, the EMF by reciprocity:
  `varimu/rhodes/pickup.py`, `pickup3d.py`). Pitch comes from gear ratios, never a frequency
  parameter (DELAY_PLAN.md's rule for delay times, applied to pitch).
- **The motor is synchronous**: the whole generator is locked to the mains, so B5's mains
  wander (`varimu/devices/noise.py`) drifts the organ's pitch as a real one drifts.
- **Key click is contacts**: each key closes nine contacts onto the drawbar busbars at
  slightly different instants. The device kind `contact` (`varimu/devices/contact.py`,
  circuitsim `devices/contact.rs`) and the Novachord's keys medium (`novachord.rs` on
  `keyed.rs`, compiled by `varimu/novachord/compile.py`) are the precedents.
- **Leakage is coupling between parts**: neighbouring wheels bleed into each other's pickups
  and the generator's wiring. Part of the instrument's sound, and the kind of emergent
  coupling EMERGENCE_RESEARCH.md and the tape's crosstalk group (`TapeCrosstalk`) are about.
- **The electronics are tubes on drawings**: the AO-28 preamplifier with its percussion
  circuit and the vibrato line box; the Leslie 122's amplifier.

What doesn't fit as it stands:

1. **The Leslie.** The rotating horn and drum (Doppler, directivity sweeping the room, two
   rotors with different inertia) are time-varying acoustics. In this project that is the
   room loop (ROOM_LOOP_PLAN.md: static image sources, rendered offline), and STEREO_PLAN.md
   lists a moving source as out of its scope. A playable Leslie needs a reduced model checked
   against a moving-source reference, a new capability.
2. **Scale.** About 91 working generators turn all the time, and about 1,100 key contacts feed
   two manuals' nine busbars each plus the pedals *(to verify)*. As one literal DK netlist it
   is hopeless (DK's cost grows with the square of the states). Nearly all of it is linear,
   though (wheel, filter, resistance wire, contact, busbar, drawbar transformer), so it
   compiles into a medium (the Novachord's and the harp's tier), with the preamp, percussion,
   vibrato and Leslie amp left as circuit. Unlike our other keyed media, the generators never
   sleep: what a key changes is which wheels reach which busbar, not which voices wake.
3. **Thin data.** The gear ratios and the schematics are published; the wheels' tooth
   profiles, the pickups' geometry, the generator's filter parts, the resistance wires'
   values and the leakage levels will start provisional and be fitted to recordings of a real
   B-3, which the project doesn't have yet (`real instrument samples/` has none).

## The instrument, as a later session needs it *(all to verify in HM0)*

- **B-3** (1955-1974; the C-3 is the same organ in a church cabinet). Two 61-key manuals, a
  25-note pedalboard.
- **Generator:** one shaft turned at a fixed speed by a synchronous run motor (a separate
  start motor spins it up by hand switch), 12 driving gear pairs, one per semitone, whose
  ratios approximate equal temperament to about a cent; each octave's wheels on the same gear
  have 2, 4, 8, ... teeth. The highest wheels have small filter capacitors and transformers
  on the generator. 50 Hz export organs have other gears.
- **Manuals:** nine drawbars per preset (16', 5-1/3', 8', 4', 2-2/3', 2', 1-3/5', 1-1/3',
  1'), each with eight steps that select taps on a matching transformer. Each key's nine
  contacts reach the wheels through resistance wires. The lowest octave of each manual is
  preset keys (C cancel, presets wired on a terminal panel, A# / B the two drawbar sets).
  **Foldback:** the generator's range is too narrow for the 16' on the lowest keys and the
  upper footages on the highest, so those contacts are wired an octave over.
- **Pedals:** two drawbars (16', 8'), their own busbars.
- **Percussion** (upper manual, B preset only): a decaying second or third harmonic (SECOND /
  THIRD, SOFT / NORMAL, FAST / SLOW); it takes the 1' drawbar's busbar as its keying signal and
  is single-triggered (no new strike until every key is up): a behaviour of the circuit, not
  a rule we write.
- **Scanner vibrato / chorus:** an LC low-pass ladder (the line box) tapped by a rotating
  capacitive scanner driven from the generator's shaft (so its rate is locked to the mains
  too, about 7 Hz); V1-V3 the scanned signal alone, C1-C3 mixed with the dry.
- **AO-28** preamplifier: the busbars into a matching transformer, the vibrato amplifier,
  percussion, the swell (expression) pedal, output to the Leslie's balanced input.
- **Leslie 122:** a tube amplifier (push-pull output tubes, about 40 W), a passive crossover
  near 800 Hz, a horn driver into a rotating horn (one side a dummy) and a 15" woofer under a
  rotating drum with a baffle. Two speeds (chorale / tremolo) switched from the organ; the
  horn and the drum reach their speeds at different rates (belts, motors, the rotors'
  inertia).

## Prior art (to check, not yet read)

- Pekonen, Pihlajamäki and Välimäki, "Computationally efficient Hammond organ synthesis",
  DAFx 2011: tonewheel spectra, leakage, key click (as DSP).
- Smith, Serafin, Abel and Berners, "Doppler simulation and the Leslie", DAFx 2002.
- Hammond's own B-3 / C-3 service manual and the AO-28 schematic; Leslie's 122 schematic and
  service notes. Organ technicians' sites usually host scans (the user fetches walled ones).

## Milestones (proposed)

**HM0. Sources.** `data/schematics/hammond_b3/README.md` and `.../leslie_122/README.md`: the
service manual (gear ratios, generator wiring and foldback charts, filters, contact and busbar
wiring, the presets), the AO-28 and line-box schematics, the 122's schematic; a real B-3's
reference recordings (ideally the organ's output before the Leslie, single drawbars on single
keys, percussion, the vibrato settings; then a 122 miked at both speeds and through the
speed-ups). Every figure in this plan's instrument section replaced or tagged. Done when the
READMEs list a source for each part of the organ and say what is missing.

**HM1. One tonewheel offline** (Python, `varimu/hammond/`, outside the render cache key; the
RH1 / WZ1 pattern). A wheel's edge profile turning past the pickup's pole piece, the field and
EMF from a 2D (then 3D if needed) magnetostatic map as the Rhodes' pickup, the coil and its
filter, the wheel's eccentricity. Leakage: the neighbouring wheels' flux at the pickup.
Done when the EMF's harmonics and level per register match the reference (or the published
spectra) within stated bounds, and a neighbour's leakage comes out at a measured level.

**HM2. The generator.** All wheels from the gear ratios on one shaft, the run motor locked to
the mains (B5's wander; the motor's hunting if the sources give it), foldback and the filters
as wired, the leakage matrix. Done when every wheel's pitch equals its gear ratio's, and the
generator's output spectrum per wheel matches HM1's.

**HM3. The manuals and pedals.** Resistance wires, contacts (the `contact` kind, with the
nine contacts' make instants spread per key: provisional, fitted to the click), busbars, the
drawbar transformers, the presets. Linear, so this tier checks the compiled one later.
Done when a key with any drawbar setting gives the drawbar's harmonic mix (the manual's
footages and steps), the click's spectrum and length match the reference, and pressing more
keys loads the busbars as a real one does (the drawbars' level sag with chords).

**HM4. The AO-28 and the line box** (a circuit file, `config/circuits/hammond_ao28.yaml`, its
input the busbars' matching transformer; MODULATION_PLAN.md MD4's time-varying capacitor
element, the scanner, built here and listed there as done when it is). Percussion with its
single trigger, the vibrato and chorus, the swell pedal as a control input. A profile
(`varimu unit --circuit hammond_ao28`) against the service manual's figures. Done when it
idles at the drawing's voltages, the vibrato's depth per setting and its rate match the
sources, and percussion's decay times match.

**HM5. Live.** The generator, contacts and busbars compiled into a medium (circuitsim, on
`keyed.rs` or beside it: generators always running as compiled phases, as the Novachord's
oscillators; the contacts' state switching their weights; the busbars driving the AO-28's
input nodes); a component of its own (`B3_GENERATOR@1`, compiled by a
`scripts/compile_hammond.py [--check]`), checked against HM2-HM3's reference. The app's
`hammond_b3` (the organ's output, no Leslie; drawbars as panel controls, both manuals and the
pedals from MIDI channels or a split: decision 4). Done when the live tier is within a stated
error of the reference, and every key held with all drawbars out plays without dropouts at a
50 ms buffer.

**HM6. The Leslie 122 offline.** Its amplifier as a circuit file (coupled to the AO-28 in one
netlist when printed: Hard rules), the crossover and both drivers as speaker components; the
rotors as **moving directional sources** in the room engine (new: images and the direct path
re-evaluated as the horn and drum turn, Doppler from the path length's rate;
`varimu/rooms/directivity.py`'s caps rotating), the speed switch's spin-up and spin-down from
the motors, belts and inertia. A reference, not live. Done when the horn's and drum's speeds
and spin-up times match the sources, and a mic's (or the virtual head's) recording at both
speeds compares with the reference recording on stated measures (the AM's depth, the Doppler
spread, the spectrum per speed).

**HM7. The Leslie live.** A reduced rotor: per mic or listening position, time-varying
filters and delays derived from HM6's reference (the direct path and a few early reflections
moving, the room's tail static), driven by the rotor's angle from the motor model; a stereo
chain end (`panel::CHAIN_ENDS`, `out_r`), the speed switch as a control. Done when it is
within a stated distance of HM6 at both speeds and through a speed change, and the organ
through it plays live.

**HM8. Condition dials** (realistic first, then bend): leakage that grows with age, dirty
contacts (crackle, missing footages), dry generator oil (wheel wow), drifted filter
capacitors, a 50 / 60 Hz organ on the wrong mains, a preamp and Leslie amp driven hard, a
slipping Leslie belt.

## Open decisions (the user's)

1. **Which instrument exactly:** the B-3 (or C-3), 60 Hz US build, and which era's AO-28
   (the sources may show revisions).
2. **The Leslie:** the 122 (the B-3's) or the 147 (unbalanced, used with other organs); and
   whether HM6's moving-source room engine is built general (any moving source) or for the
   Leslie only.
3. **MD4:** build the scanner here (proposed) or in MODULATION_PLAN.md as a standalone effect
   first.
4. **Playing it:** both manuals and the pedals from one keyboard (a split) or from separate
   MIDI channels; drawbars as knobs or a MIDI controller's faders.
5. **Reference recordings:** the user's to find or record (HM0); without them HM1-HM3 fit to
   published spectra only.
