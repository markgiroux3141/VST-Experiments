# The wider, freer door: an option, adopted 2026-12-04

**Adopted** (you: "I like wide door a lot, we can probably adopt this"): it is the trumpet's lip
now, and these renders are copied into `reports/woodwind/trumpet_pieces/` as the pieces'. The
comparison below was made while it was an option; the adopted door's renders it was compared
with were replaced. `$VARIMU_TRUMPET=wide` no longer exists (the trumpet is it).

Fable's later option (docs/fable/TRUMPET_SOFT_LIP_FABLE.md, sections 5.6 and 7): the door lip you
adopted with a wider eye (the opening's area 10 mm a^2 / (a + 0.75 mm), was 1.5 mm) and a swing
that opens the aperture more (swing_open 1.0, was 0.8). Fable measured it within 3 dB(A) of
Fletcher & Tarnopolsky's levels at every breath (the adopted door is 8-10 dB under), at the cost
of thresholds of 1.6-1.9 Pa/Hz (players need 4-8) and an eye 1.4-2.7 times Bromage's trombone
areas. It was given the same fits as the trumpet (`VARIMU_TRUMPET=wide scripts/trumpet_door_fit.py`;
its slide the adopted door's, -9.18 mm, the fit's best measured point;
`config/woodwind/trumpet_wide.json`) and plays the same pieces with the same player. Nothing in
the trumpet changed: `$VARIMU_TRUMPET` unset is the adopted door.

Compare each file with the same name in `reports/woodwind/trumpet_pieces/` (the adopted door) and
with `<piece>_urmp_excerpt.wav` (URMP's player). Start with `air_excerpt.wav` and
`air_soft_excerpt.wav`. All at -20 LUFS.

## What's different, measured

| | wider door | adopted door | URMP |
|---|---|---|---|
| tension table: in tune at mf (rms), notes steady at ff | 2.2 c, 31 of 31 | 4.2 c, 28 of 31 (G3 at -17 c to keep its ff) | |
| breath for mf / ff (x 7 Pa/Hz x f) | 1.0-1.65 / 2.7-4.2 | 1.35-2.4 / 3.2-5 | |
| h1 re h2, held notes (mf) | -0.8 to -1.1 dB | +0.2 | -3.5 to -6.3 |
| nearest Iowa dynamic, mf (h1-h10 rms) | mf 6.9-7.9 dB | mf 8.8-9.9 | pp 6.6-7.6 |
| 4-8 kHz re the whole, mf / soft | -36 / -41.5 dB | -42 / -45 | -48 to -54 |
| joins between the harmonics, mf | -24.1 to -25.5 dB | -25.4 to -29.8 | -30 to -32 |
| joins' 8-16 kHz bursts, mf | +4.5 to +7.7 dB | +3.1 to +6.4 | +1.4 to +2.1 |
| notes lost / intonation spread | 0 / 9-12 c | 0 / 7-10 c | 0 / 9-10 c |

**What to listen for**: a fuller, more trumpet-like mf (less fundamental, more of harmonics 3-6),
brighter on top than the adopted door and than URMP; slightly noisier joins; the top of the range
playing loud steadily (the adopted door's A#5 / B5 can't). If it's the trumpet you want, adopting it
is setting `trumpet_lab.LIP` to it and copying `trumpet_wide.json` over `trumpet.json` (the fits are
done); the thresholds' gap to F&T's is the physics cost (Fable 5.6).
