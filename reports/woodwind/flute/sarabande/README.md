# The flute in a phrase: Bach's Sarabande, bars 1-16

Regenerate with `uv run --extra listen python scripts/flute_sarabande.py` (mf) and `... --emb
search_v4a_pp --tag _p` (the soft take), ~1 min each on 4 cores. The score is the Mutopia
Project's public-domain edition of BWV 1013 (piece 1528), played as written: no slurs in it, so
every note tongued; the two `\prall` marks as quick trills from the upper note. Tempo (quarter
~82), breaths (end of bar 4, after bar 8's C5, inside bar 12's tied A4) and the closing
broadening follow Scott Goff's recording.

- `goff_bars1-16.wav`: **the real one first**: Scott Goff, the same bars (Wikimedia Commons,
  CC BY-SA 2.0; a room, lossy Ogg), LUFS-matched.
- `bars1-16_p_plate.wav`: the model's soft take (Goff's colour), through the EMT 140 plate (a
  room-like tail for the comparison with Goff's hall); `bars1-16_p.wav` the same dry (anechoic,
  1 m at 45 deg toward the head).
- `bars1-16_plate.wav` / `bars1-16.wav`: mf.

The flute (since 2026-12-02, the user's choice "B"; FLUTE_PLAN.md FL1 items 13-14): each tongued
note seals the air (`jet.CHANNEL_STOP`) and the new jet's head kicks the tube when it reaches the
edge (`jet.FRONT`, its passage over 8 lip openings: at 2 every tongued note clicked), with a
faster-growing jet (alpha_i h 0.4); embouchures from `search_v4a` / `search_v4a_pp`.

| take | speaks (ms, C4-B4 / C5-F#5 / G5-B5 / C6-D6) | wobble C6-D6 | in tune | octave below (notes D5+) | clicks > +15 dB |
|---|---|---|---|---|---|
| `bars1-16_p` | 29 / 46 / 35 / 35 | 2.8 % | 95 / 103 | 8 | 0 |
| `bars1-16` (mf) | 22 / 28 / 26 / 39 | 0.1 % | 101 / 103 | 2 | 0 |
| Goff | | | | | 0 |

Known faults:
- **The octave below**: in the soft take a low octave sounds under some G5 / A5 / C6 notes, 5-8
  dB under the note (e.g. 27.0-30.5 s, bars 13-14). The searches play notes from silence and
  can't see it; a search starting each note over the one before is owed.
- **One loud, harsh high note** (the user, 2026-12-02): bar 14's D6 (29.7 s), +8 dB over the
  notes around it in mf (C6 +7): the search picks each note's breath alone (0.8 / 1.0 / 1.5 x
  Fletcher's median), 1.5 for C6 / D6 against 0.8 for B5 / A5; in the soft take D6 is +1 dB but
  aimed differently (y0 0.1 h, the others 0.2-0.4). The player (FL2) sets the breath from the
  phrase's dynamic instead.
- **Not yet a player** (FL2, the next step): no phrase arc or accents, metronomic timing, one
  fixed tongue, every finger in exactly 12 ms, no vibrato.
