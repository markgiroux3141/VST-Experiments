# The flute in a phrase: Bach's Sarabande, bars 1-16 (2026-12-01)

Regenerate with `uv run --extra listen python scripts/flute_sarabande.py [--vibrato]` (~2 min
on 4 cores). The score is the Mutopia Project's public-domain edition of BWV 1013 (piece 1528),
played as written: no slurs in it, so every note softly tongued; the two `\prall` marks as quick
trills from the upper note. Tempo (quarter ~82), breaths (end of bar 4, after bar 8's C5,
inside bar 12's tied A4) and the closing broadening follow Scott Goff's recording.

- `goff_bars1-16.wav`: **the real one first**: Scott Goff, the same bars (Wikimedia Commons,
  CC BY-SA 2.0; a room, lossy Ogg), LUFS-matched.
- `bars1-16_plate.wav`: the model, no vibrato, through the EMT 140 plate (a room-like tail so
  it can be compared with Goff's hall). `bars1-16.wav`: the same, dry (anechoic, 1 m).
- `bars1-16_vibrato_plate.wav` / `bars1-16_vibrato.wav`: with a 5 Hz breath vibrato, +-10 %
  of the pressure (Fletcher 1975), on notes of 0.4 s or more. Goff plays with vibrato.

**Current takes (2026-12-01, evening):** `bars1-16*.wav` are played on `search_v3_mf`: the
embouchures chosen for speed and steadiness of speech as well as tone, against the median of
the five mf reference sets (not Iowa alone), heard 1 m at 45 deg toward the head (even levels).
In the passage C6 / D6 now speak in ~51 ms (were ~92) with 1.4 % wobble (were 16 %); 103 of 103
notes in tune. Still off: h3-h5 5-10 dB weak against the reference median (a hollow middle;
FLUTE_PLAN.md "Tone"). **`bars1-16_p_plate.wav` / `bars1-16_p_vibrato_plate.wav`: a soft take
in Goff's colour** (`search_pp`, the soft grid against the pianissimo sets' median), the fair
comparison with `goff_bars1-16.wav`: C5-F5 h2 / h3 -22.5 / -22.7 dB re h1 (Goff -22.2 / -22.9),
E4-B4 -16.5 / -13.5 (Goff -25.9 / -16.6); the 1 kHz octave +1.8 dB over Goff's (mf: +4.9). Its
top notes strain again (G5-B5 76 ms to speak, 9 % wobble; C6 / D6 101 ms, 26 %; D6 8 dB under
C6): the soft grid's top is the hardest place for the model to speak.

The first render's "keys" (the user: prominent, almost none in Goff's) were acoustic clicks at
every note change, removed in the main flute since (FLUTE_PLAN.md "A passage": the pads'
viscous gap, the jet's delay carried from its launch, the tongue closing over 4 ms): the note
changes' median burst over the note's 6-16 kHz +16.1 -> +4.5 dB, those over +15 dB 53 -> 0 of 99.

What to listen for:
- **The tone in a line**: does it sound like a flute playing, or like a sequence of tones?
- **The attacks and transitions**: the tongue is a fixed soft "d" (the breath to 15 % for
  10 ms, closing over 4 ms, back in 12 ms), the fingers move in 12 ms, the embouchure glides
  between notes' settings over 30 ms. Nothing here is a practised player yet (FL2).
- **Known faults**: D5, E5 and F5 come out 11-17 dB quieter than C5 (the model's second
  register is weak; Iowa's real flute has no such step), so D6 (bar 14) jumps out; the top
  notes strain (C6 / D6 take ~92 ms to reach 70 % of their level, half a 180 ms sixteenth, and
  wobble 16 %; C4-B4 30 ms, C5-F#5 57 ms, G5-B5 43 ms; real flutes ~20-40 ms). Both are the
  next search's (speech and steadiness in its cost).
- Every note of 0.1 s or more speaks at its pitch (checked: 103 of 103 within 40 c).
