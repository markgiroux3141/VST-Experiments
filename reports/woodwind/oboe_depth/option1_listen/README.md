# The main oboe with per-note reed openings (2026-12-03)

The phrase bench's own phrases (`scripts/reed_phrases.py --inst oboe`), dry, -20 LUFS, seed 1, played on
the main oboe since the user adopted Option 1 (docs/OBOE_DEPTH_PLAN.md "Option 1, worked"): eleven notes
with the reed more open or narrower under the lips, seven of them pulled back in tune with the lips, and
A#3 opened again (2.45 mm^2) so its re-attacks no longer land a semitone flat ("the second note warbles").
The comparison renders of the old main oboe were deleted once the user chose this one.

What the audit and the describer still read (bad notes / notes):

| phrase | bad | what |
|---|---|---|
| `low_held_mf`, `low_held_pp` | 0 / 7 | |
| `low_held_f` | 1 / 7 | B3 scoops (its pitch moves > 30 c inside the note) |
| `low_tongued_mf` | 3 / 30 | B3 scoops on each attack; A#3's second attack is on pitch now |
| `low_tongued_pp` | 12 / 30 | B3, C4 scoops; D#4 / E4 near their twelfth (thin); a squeak on E4 and G4 |
| `low_slurred_chromatic_mf` | 0 / 19 | |
| `octave_slurs_mf` | 1 / 10 | G4 -> G5 lands on D5 (a tube fault) |
| `mid_tongued_scale_mf` | 1 / 15 | a squeak on D5 |

On the whole bench (688 notes, 2 seeds): 70 bad (the old main oboe 151). A#3 plays ~20 c flat at mf.
"Scoop" is the audit's `range` on a short note: tell us whether you hear it as a fault.
