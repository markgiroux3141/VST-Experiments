# Our breath against players' (2026-12-03)

Matched pairs: one phrase at one dynamic on one reed, **our breath law first, then the players' measured
pressures** (Pàmies-Vilà et al. 2018, Table 1), 0.6 s apart, each half at -20 LUFS. Only the breath
differs within a file. `main_*`: the clarinet's reed; `embouchure_*`: Dalmont 2003's middle embouchure.
Phrases: bar 1 at 60 bpm, bars 1-2 at 120 bpm (~4 s each half). Made by
`scripts/clarinet_depth.py breath_ab --folders pv_dalmont_mid pv --keys ...` from the `pv` runs.

Mean mouth pressure, kPa (ours -> players'):

| File | ours | players' | gap |
|---|---|---|---|
| `main_legato_60_p` | 1.7 | 2.7 | +55 % |
| `main_legato_60_f` | 2.1 | 3.8 | +75 % |
| `main_portato_120_p` | 1.8 | 2.7 | +55 % |
| `main_portato_120_f` | 2.3 | 4.1 | the second half is **silence**: no note sounds on the main reed there |
| `main_staccato_60_p` | 1.7 held | 2.7 held | +55 % |
| `embouchure_legato_60_p` | 2.5 | 2.7 | +5 %: **a near-control**, should sound alike |
| `embouchure_legato_60_f` | 3.2 | 3.8 | +15 % |
| `embouchure_portato_120_p` | 2.6 | 2.7 | +5 %: **a near-control** |
| `embouchure_portato_120_f` | 3.3 | 4.1 | +25 % |
| `embouchure_staccato_60_p` | 2.6 held | 2.7 held | +5 %: **a near-control** |

Our law is in units of the reed's closing pressure (gamma 0.47-0.60 x p_M; below mf a per-note table), so
on the embouchure (p_M 6 kPa against 4) it already blows near the players' piano. If the main pairs
differ and the embouchure's piano pairs don't, the pascals are what you hear; if the near-controls differ
too, something else in the "measured" takes is (they hold one pressure for the whole phrase, where our
law's piano is per note).

What to report per file: same / first better / second better, and in a word what differs.
