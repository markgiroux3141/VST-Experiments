# A player who listens: the listening set (2026-12-03)

Three short invented phrases on the main oboe where its C4 breaks to the octave (docs/WOODWIND_PLAN.md
"A player who listens", "The second pass"), each played three ways, loudness-matched (the dry `.wav`;
`_plate.wav` with the EMT 140 plate):

| take | what | open | fluct | rescue |
|---|---|---|---|---|
| `listen_C4_held_mp_s1_*` | B3 then C4 tongued and held, mp | C4 on its octave 1.04 s | the same | a 0.13 s crack, then C4 |
| `listen_C4_swell_mf_s1_*` | B3 then C4 swelled pp -> mf -> pp | clean | C4 on its octave 1.42 s | a 0.14 s crack, then C4 |
| `listen_C4_cresc_mf_s1_*` | A#3 then C4, each pp -> mf | clean | C4 on its octave 1.42 s | a 0.15 s crack, then C4 |

- `open`: the player as built (every control precomputed, perfectly smooth).
- `fluct`: the same with the muscles' own motion (a slow wander and a 6-10 Hz tremor on the bite, the
  lip cushion and the breath: `feedback.humanize`): what a real player's lips do without listening.
- `rescue`: the same muscles, and a player who feels the reed slip (40 ms) and relaxes the bite (the
  reed 20 % more open for 300 ms, then back: `feedback.Player`).

Listen for: does the crack and recovery sound like a player catching a note, or synthetic? Is the
muscles' motion audible on the held notes (it should only be felt as life, not heard as wobble)?

`listen_Cs4_held_mf_s1_*` are leftovers from a C#4 case that didn't break here (safe to delete).
Rendered by `uv run --extra fast --extra listen python scripts/oboe_player_study.py listen`.
