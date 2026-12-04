# The oboe recorded as the references were (`scripts/oboe_room.py`, 2026-12-04)

The user's question: the reference recordings were made in the real world, through a microphone in a room; how much of
the real players' darkness is the recording? Today's main oboe holds A#3, C4, D4 and E4 at mf (the Rust engine; "dry" is
the model's own listener), played as a room source and recorded through a Neumann KM 84 into a clean preamp, as the Iowa
MIS were: an anechoic chamber, one KM 84 at 5 ft (1.52 m) from the performer, a Mackie 1402-VLZ mixer
(theremin.music.uiowa.edu/MIS.html). Philharmonia's room isn't documented: a live-end / dead-end tracking room (the
preset `tracking_room`) stands in, at 1.5 m and 3 m.

The source is the model's radiated sound as the on-axis signal of the bell, a cap on a sphere (30 mm sphere, 19 mm cap:
an oboe bell's ~38 mm mouth), aimed 40 deg below the horizontal as an oboe is held, 0.45 m in front of and 0.4 m below a
seated player's mouth (all provisional, model knowledge); an omni copy is the control (the mic and the distance alone);
`bell_steep_bound` is a deliberately extreme bound (a 40 mm / 25 mm bell aimed 75 deg down: the mic far off its axis).

"top" is the 4-16 kHz share of the harmonics' power, read frame by frame (`oboe_source.framewise_top`: 64 ms frames, f0
per frame), on each note's body. The real players are read the same way (`reports/woodwind/oboe_lips/c_band.json`'s
`_fw` fields; the older fixed-f0 reading underread them, Philharmonia by 11-15 dB, because a player's pitch wanders and
harmonic k wanders k times as far).

| take | A#3 | C4 | D4 | E4 |
|---|---|---|---|---|
| dry (the model's listener) | -22.3 | -20.3 | -26.8 | -18.6 |
| anechoic, KM 84 at 1.52 m, omni source | -23.3 | -21.2 | -27.8 | -19.5 |
| **anechoic, KM 84 at 1.52 m, bell 40 deg down (Iowa's setup)** | **-26.1** | **-23.4** | **-30.5** | **-21.8** |
| anechoic, the extreme bound (bell 75 deg down, larger) | -31.7 | -28.0 | -35.9 | -26.9 |
| tracking room, 1.5 m, bell | -26.4 | -24.1 | -33.5 | -18.8 |
| tracking room, 3 m, bell | -25.2 | -22.3 | -26.6 | -22.7 |
| Iowa mf | -45.7 | -37.3 | -32.5 | -39.1 |
| Philharmonia mf | -55.7 | -44.7 | -46.7 | -45.9 |

- **The recording explains ~3-5 dB, at most ~10 dB.** The KM 84 itself takes ~1 dB, the bell's directivity at Iowa's
  placement another 2-3 dB, the room 0-3 dB more and not consistently (its comb moves notes either way). The extreme bound
  takes 8-10 dB. Against Iowa, recorded in the same setup, the gap stays 20 / 14 / 2 / 17 dB (A#3 / C4 / D4 / E4), 9-14 dB
  with the extreme bound. The radiation session's bell directivity (bor.py, 2-3 dB at 4-8 kHz) agrees.
- So the darkness is mostly in the sound the oboe makes, not in how it was recorded. D4 is the exception: within ~2 dB of
  Iowa recorded as Iowa was.

## Listening (`listen/`; ~1 s, dry or as recorded, -20 LUFS each)

Per note: `_dry` (the model), `_anechoic_km84_1.5m_omni`, `_anechoic_km84_1.5m_bell` (Iowa's setup),
`_anechoic_km84_1.5m_bell_steep_bound`, `_tracking_room_km84_1.5m_bell`, `_tracking_room_km84_3m_bell`, then
`_mf_z_iowa` and `_mf_z_philharmonia`. Listen for: how much the recorded takes move toward the players (Iowa's setup
against the dry model), and how much is left (the bell takes against `_z_iowa`).

**The user's ear (2026-12-04):** the room takes didn't sound any darker; the oboe's low notes "still sound like a kazoo".
