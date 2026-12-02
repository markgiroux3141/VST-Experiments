# The flute's tone: listening files and measurements (2026-12-02, Claude Fable 5.2)

The write-up is `docs/fable/FLUTE_TONE_FABLE.md`. Every WAV is 48 kHz and matched to -20 LUFS.
`_plate` files go through the EMT 140, like the player's renders. The dry ones are what the
measurements read.

Nothing here changed the flute. The renders use the existing player, score, seed and timing.
Only the jet's constants, the cells and the breath noise differ, and the file names say which.

## New after your second listening

**`sarabande_ern_width_plate.wav`**: the approved take (`ern_level2`) with its dynamics blown a
new way. The breath and the lip opening stay put, and the dynamic widens or narrows the jet
across the hole, which is closer to what a flautist's lips do. Louder notes are richer and
speak faster, softer ones purer and slower. The dynamics are half again as wide (2.2 dB sd
against 1.4. Goff: 3.1), and the lips hold the pitch (4.8 cents sd).
- What to listen for: do the phrases breathe more, and does the tone change with them like a
  player's? Is the brighter middle of a phrase still a soft flute?
- Known faults: the top is louder against the bottom again (+7.7 dB per octave, was +5.9), and
  the vibrato colours the tone less than in `ern_level2`.
- It is a prototype on the slow Python loop. The write-up's section 8 has the numbers.

## After your first listening

You heard the level take's low notes as very breathy, the loud note of each three as breathier,
and the pitch rising with the dynamic. All three are in the measurements (the write-up's
section 7). What changed:

1. **`sarabande_ern_level2_plate.wav`** and **`bouree_ern_level2_plate.wav`**: the level take
   again, with two changes.
   - C4-F4 use thinner jets. The level line had picked wide lip openings there, and a wide,
     weakly driven jet is mostly air.
   - The breath noise is refitted to real flutes on this jet. The old hiss sat 18 to 21 dB
     over a real flute's above 4 kHz on D4 and 8 to 13 dB over on F4. Per register it is now
     within about 5 dB of real soft notes from 1 kHz up. D4 is still the breathiest note (8 to
     12 dB over), and the top (A5 up) is 6 to 8 dB too dry above 2 kHz.
   - What to listen for: are the low notes clear now, and is there still some air on the tone,
     or is it too dry? The low notes are 3 to 5 dB quieter than in the first level take.
   - Known faults, unchanged: C5-F#5 speak slowly, and 11 of 276 notes carry a faint octave
     below.
2. **`ab_dynamics_ern_tuned.wav`**: the nine notes again (G4, D5, A5, each soft / medium /
   loud) on that flute, with the lip coverage holding the pitch as a player does. The pitch
   now stays within 5 cents, except the soft G4, 12 cents flat with the coverage at its limit.
   The loud note is still the breathier one, about as a real flute's is.

About `ab_dynamics_b.wav`'s last three (A5): the third doesn't flip up. **The first two sound
an octave low** (A4), and the third is the real A5. On the old jet that note splits at its own
cell's breath.

## The earlier files

1. `ab_dynamics_b.wav`: G4, D5, A5, each played by today's player at -4, 0 and +4 dB on the
   flute before the tone round. The soft one is the harshest. You confirmed it.
2. `ab_dynamics_ern.wav`: the same notes with the jet's growth set to the measured value, on
   the old cells, with nothing holding the pitch.
3. `sarabande_b_lips1_plate.wav`: the old flute with the player's dynamics no longer narrowing
   the lips. It isolates the one fault. It is not a proposal.
4. `sarabande_ern_soft_plate.wav`, `bouree_ern_soft_plate.wav`: the measured growth with cells
   searched for a soft tone only. You heard the volume jump between notes: low notes are far
   too quiet against high ones (+14 dB per octave).
5. `sarabande_ern_level_plate.wav`, `bouree_ern_level_plate.wav`: cells chosen along a level
   line. You heard this as quite good with very breathy low notes.
6. `ab_real_vs_model.wav`: G4, D5, A5, D6, five notes each: Iowa pp, Iowa mf, the old model,
   the measured growth's soft cell, its mf cell.

## What "the measured jet growth" is

`jet.ALPHA_I_H` 0.195 and `jet.DELTA_D_SCALE` 2.25 in place of 0.4 and 1.0. Those are the
values Ernoult fitted to a recorder's measured oscillation amplitudes (thesis 2016, s. 7.2.2),
and 0.2 is what de la Cuadra measured for a jet at the flute's own Strouhal number. Everything
else is the "b" flute. The level2 takes also set the breath noise: position turbulence 0.0005 b
(was 0.003) and `jet.JET_NOISE` 0.008 at 1500 Hz, pulsed (`scripts/fable_flute_noise.py`).

## The measurements

| file | what | script |
|---|---|---|
| `survey.json` | every source's tone per note: the model's passages, Goff, Syrinx, Iowa, TinySOL, Philharmonia | `scripts/fable_flute_survey.py` |
| `notes_sarabande.json`, `notes_bouree.json` | each take note by note beside Goff's same notes | `scripts/fable_flute_notes.py` |
| `levers.json`, `levers_ernoult.json` | what breath, lips and the player's dynamic do to a held note | `scripts/fable_flute_levers.py` |
| `attacks.json` | how fast real flutes speak at pp / mf / ff, and the model's cells | `scripts/fable_flute_attacks.py` |
| `search_ern_rows.json`, `search_ern_pp.json`, `search_ern_mf.json` | the search on the measured growth: all cells, and those chosen for the soft and mf targets | `scripts/fable_flute_search.py` |
| `search_ern_pp_level.json`, `_level2.json`, `_level3.json` | the soft target along a level line; the same with a hiss term; the first with C4-F4 from the second (the level2 takes' cells) | `scripts/fable_flute_search.py` |
| `floors_search_ern_pp*.json` | register floors for those cells (`_level3` is a copy of `_level`: the same D5-D6 cells) | `scripts/fable_flute_floor.py` |
| `noise_fit_turb.json`, `noise_fit_flux.json`, `noise_fit_flux_fine.json` | the breath noise on the measured growth against real flutes, per setting | `scripts/fable_flute_noise.py` |
| `growth.json` | the measured growth curve in the jet, on held notes (tried, dropped) | `scripts/fable_flute_growth.py` |
| `width.json`, `width_pitch.json`, `width_mf_rows.json` | the drive's scale as the dynamic's lever: held notes, each note's pitch against it, the mf target | `scripts/fable_flute_width.py` |
| `consensus_*.json` | copies of the searches' targets | |

The Sarabande, each take against Goff (medians over the notes of C4-B4 / C5-F#5 / G5-B5 / C6-E6):

| take | harmonics above 3 kHz, dB re all harmonics | level against pitch | brighter when louder? (dB per dB, r) |
|---|---|---|---|
| Goff | -54 / -48 / -46 / -36 | -0.7 dB per octave | (a room: not readable) |
| `sarabande_b` | -35 / -30 / -27 / -26 | +7.8 | **-4.0 (r -0.92): no, the reverse** |
| `sarabande` (tone round) | -32 / -29 / -28 / -26 | +7.4 | **-4.8 (r -0.84)** |
| `sarabande_b_lips1` | -34 / -29 / -27 / -23 | +7.8 | +0.5 (r +0.35) |
| `sarabande_ern_soft` | -45 / -43 / -43 / -33 | +14.4 | +0.9 (r +0.79) |
| `sarabande_ern_level` | -44 / -44 / -47 / -43 | +5.4 | +0.4 (r +0.37) |
| `sarabande_ern_level2` | -46 / -48 / -50 / -43 | +5.9 | +0.6 (r +0.38) |
| `sarabande_ern_width` | -45 / -43 / -44 / -35 | +7.7 | +1.5 (r +0.88) |

## Reproduce

```sh
uv run --extra fast --extra listen python scripts/fable_flute_survey.py
uv run --extra fast --extra listen python scripts/fable_flute_levers.py
uv run --extra fast --extra listen python scripts/fable_flute_search.py --name ern --set ALPHA_I_H=0.195 DELTA_D_SCALE=2.25
uv run --extra fast --extra listen python scripts/fable_flute_search.py --name ern --reuse --targets consensus-pp --level 80 4 1.5 100 --tag _level
uv run --extra fast --extra listen python scripts/fable_flute_search.py --name ern --reuse --targets consensus-pp --level 80 4 1.5 100 1.0 --tag _level2
uv run --extra fast --extra listen python scripts/fable_flute_floor.py --emb search_ern_pp_level
uv run --extra fast --extra listen python scripts/fable_flute_noise.py --grid flux_fine --emb search_ern_pp_level3
uv run --extra fast --extra listen python scripts/fable_flute_play.py --piece sarabande --tone b --rule player --emb search_ern_pp_level3 --emb-dir reports/woodwind/fable/flute_tone --floors reports/woodwind/fable/flute_tone/floors_search_ern_pp_level3.json --breath-from-cells --set JET_NOISE=0.008 JET_NOISE_HZ=1500 JET_NOISE_PULSED=true --name sarabande_ern_level2
uv run --extra fast --extra listen python scripts/fable_flute_notes.py --piece sarabande --take b=reports/woodwind/flute/player/sarabande_b.wav ern_level2=reports/woodwind/fable/flute_tone/sarabande_ern_level2.wav
uv run --extra fast --extra listen python scripts/fable_flute_ab.py --only dynamics tuned real
uv run --extra fast --extra listen python scripts/fable_flute_growth.py
uv run --extra fast --extra listen python scripts/fable_flute_width.py
uv run --extra fast --extra listen python scripts/fable_flute_width.py --pitch-table
uv run --extra fast --extra listen python scripts/fable_flute_play.py --piece sarabande --tone b --rule width --emb search_ern_pp_level3 --emb-dir reports/woodwind/fable/flute_tone --floors reports/woodwind/fable/flute_tone/floors_search_ern_pp_level3.json --breath-from-cells --set JET_NOISE=0.008 JET_NOISE_HZ=1500 JET_NOISE_PULSED=true --name sarabande_ern_width
uv run --extra fast --extra listen pytest tests/test_fable_flute_tone.py
```

`search_ern_pp_level3.json` is `_level` with C4-F4 taken from `_level2` and `turb` 0.0005 in its
`global` block. I merged the two by hand in a few lines of Python; the next session's search
(WP2) replaces it. The search takes about 7 minutes on 6 workers, the floors 2, a render under
a minute.
