# The oboe taken apart: O0, O1, O3 (2026-12-03)

The plan, the numbers and the options: [docs/OBOE_DEPTH_PLAN.md](../../../docs/OBOE_DEPTH_PLAN.md)
("Status (2026-12-03)"). Made by `scripts/oboe_depth.py o0 | o1 | o3 | harm | probe | tone | listen`.

- `o0/results.json`: the main oboe's A#3-G4 at pp-ff (audit, levels, breath, flow) and, per low note,
  the tube's peaks, the linear analysis per gamma and the staircase up and down.
- `o1/`: `almeida_2007_digitized.png` (Fig. 13 / 15 read from the PDF's paths), `characteristic.png`
  (left: the engine's law and the elementary model against the measured reed; right: the lip laws'
  shapes at C4 mf, normalized at their maximum, the breath dotted), `results.json`.
- `o3/`: `bifurcation.png` (the staircases on the plain and the harmonic cone, the LSA thresholds
  dotted, the oboe's low-note breath shaded), `harmonicity.png` / `.json` (the same for f2/f1 from
  2.017 to 1.992, today's reed and the measured opening), `results.json`, `probe.json` (the lip laws on the
  instrument), `tone.json` (their tone against Iowa).

## Listening (`listen/`, every file at -20 LUFS, dry, 48 kHz)

**The reed on a plain cone** (the oboe's own cone, 0.76 deg, its apex truncation, with the reed's
volume: no holes, no bell, no player). The reed is the main oboe's A#3 at mf. A swell of the breath
over 9 s, gamma 0.15 -> 0.45 -> 0.15 (the oboe's low notes are blown at 0.29-0.31, the middle third):
1. `cone_reed_swell_today.wav`: today's lips. It jumps in at full size near gamma 0.30 (the dynamic
   delay makes it later than the staircase's 0.28) and holds on the way down to 0.19, where it drops out
   at once: no soft start, no soft end (the subcritical cone).
2. `cone_reed_swell_kept.wav`: today's opening with the measured reed's recovery shape: starts lower
   (0.23) on a high regime, falls into the note.
3. `cone_reed_swell_free.wav`: the measured reed's opening (3.37 mm^2) at today's p_M: the note is
   above its threshold from 0.27, but this harmonic cone caps its first register near 0.31 (a weaker
   regime above it, then the octave): compare 5.
4. `cone_reed_swell_elementary.wav`: the theory's reed (no recovery, no smoothing): starts latest
   (0.34), the reference for the other three.

The same swell on the **plain** cone (no reed volume: f2/f1 2.017, a 0.85 % stretch instead of exactly
harmonic), to hear the harmonicity alone:
5. `cone_plain_swell_free.wav` against 3. (`cone_reed_swell_free.wav`): the same reed; on the stretched
   cone the first register should hold all the way up and grow with the breath (0.20 -> 0.88 p_M), on the
   harmonic one it stops near gamma 0.31 and a weaker regime takes over until ~0.45;
6. `cone_plain_swell_today.wav` against 1.: today's reed, where the stretch doesn't help (its 5x regime,
   ~1.15 kHz, holds from ~0.35 up and on the way down to 0.28).

Four tongued notes on the cone at gamma 0.29-0.305 (the low notes' breath), with the oboe's attack
(the overshoot behind the tongue): `cone_reed_attacks_g29_today.wav`, `..._kept.wav`, `..._free.wav`
(free's last note starts on another regime).

**The main oboe's A#3, C4, C#4** (1 s each, tongued), at mp and ff, by lip law (only the reed's
opening under the lips changed; the cells, tube and breath today's):
- `oboe_main_As3_C4_Cs4_mp_shrink.wav` (today: A#3 settles from flat, C4 breaks to its octave),
  `..._mp_open2.wav` (2 mm^2: all three clean by the audit, ~13-35 c flat, brighter),
  `..._mp_free.wav` (3.37 mm^2: clean, 30-68 c flat, brighter still);
- `oboe_main_As3_C4_Cs4_ff_shrink.wav` (A#3 breaks), `..._ff_open2.wav` (clean on this seed; C#4 breaks
  at f / ff on the probe's three seeds), `..._ff_free.wav` (A#3 breaks).

What to listen for: whether the low notes on the cone already sound like the oboe's (the reed and its
lips, not the holes and bell), whether the more open reeds' low notes are steadier and worth their
brightness and flatness (which a re-fit of the cells and the tube would take back), and whether any cone
take sounds more like a real oboe's low note than the instrument does.

## The user's labels, and the audio read in the same words (2026-12-03)

`listen/user_labels.json` holds the labels verbatim. `uv run python scripts/sound_describe.py --plots`
reads every file here into squeak / octave / warble / in-between / note / slow
(`varimu/woodwind/describe.py`) and sets the reading against the labels: `listen/describe/describe.json`,
and a spectrogram per file with the words drawn under it (`listen/describe/*.png`). It agrees on 28 of 36
stretches; what that means and its held-out check on real oboes are in the plan's "Reading the ear from
the audio".
