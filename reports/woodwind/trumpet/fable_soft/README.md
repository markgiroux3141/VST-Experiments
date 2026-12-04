# The door lip beside URMP's Air (listening guide)

From `scripts/trumpet_soft_lip.py` (docs/fable/TRUMPET_SOFT_LIP_FABLE.md has the physics and every
number). All files 48 kHz, each at -20 LUFS, so loudness is matched and only tone, steadiness and
joins differ. `_plate` files are the same takes through the EMT 140 plate.

## The Air on the G String, bars 1-6

| file | what |
|---|---|
| `air_urmp_excerpt.wav` | URMP's player (the reference) |
| `air_soft_door_excerpt.wav` | the door lip, soft (breath 1.5 x 7 Pa/Hz x f) |
| `air_mp_door_excerpt.wav` | the door lip, between (1.9 x) |
| `air_mf_door_excerpt.wav` | the door lip, mf (2.5 x) |
| `air_soft_now_excerpt.wav` | the trumpet's lip today, soft (the take that broke up) |
| `air_mf_now_excerpt.wav` | the trumpet's lip today, mf (the "brassy" take) |

Measured on the excerpts' 18 notes (`render.json`): no silent note and none off its pitch in
any door take; held notes' 4-8 kHz share -45.4 dB soft, -37.8 mp, -23.0 mf (URMP's Air -54, the
old mf -28, the old soft -40); pitch spread 6.4-6.5 c (URMP 9.7).

What to listen for, in this order:

1. **Soft: door against today's lip.** Every note should sound, hold its pitch and not flutter.
   This is the fault the handoff was about.
2. **Soft door against URMP.** The door's low and middle harmonics are close to URMP's but its
   fundamental is a few dB strong and there is less between 1.5 and 4 kHz: expect it rounder and
   a little duller than the player. Its joins dip 6 dB where URMP's dip 14: the notes run into
   each other more than the player's tongued ones.
3. **mp door.** Probably the nearest to URMP's dynamic: say whether soft or mp is the better
   match.
4. **mf: door against today's lip.** The attacks should be less snappy (the flash 2.8 dB
   against 3.6, URMP 0.5). The held notes are *not* less brassy: from concert Bb4 up the top is
   the bore's steepening, the same in both.
5. **Intonation.** One lip tension per note for all three door takes, no table per dynamic.

## The Ode to Joy, every note tongued (the attack bench)

`ode_<lip>_<dynamic>_<sealed|breath>.wav`: `now` / `door`, `mf` / `soft`, the tongue sealing each
gap or one breath with every note slurred. Medians (`attack.json`): the flash (2-8 kHz in an
attack's first cycles re the note) door 1.4 dB soft and 2.6 mf, today's lip 7.3 and 5.3; the
door's pitch spread 5 c at both dynamics (today's 12.7 c at mf).

## Not in these files

One seed. No lip slurs across partials, no half-valve, nothing louder than 3.2 x. The softest
edge (under about 1.0 x) can growl an octave below on single notes (alternate cycles differ):
not met in the excerpt.
