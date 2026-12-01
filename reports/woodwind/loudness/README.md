# Loudness: the reeds' dynamic range (2026-12-01)

How far the oboe's and the clarinet's level moves from pp to ff, against the Iowa MIS
recordings. Made by `scripts/woodwind_loudness_study.py`; the conclusions and what was built
are in docs/WOODWIND_PLAN.md "Loudness".

| File | What's in it |
|---|---|
| `iowa.json` | every recorded note's rms level at pp / mf / ff, the medians (mf - pp, ff - mf) |
| `clarinet_stock.png`, `oboe_stock.png` | the bifurcation diagrams: level against breath, rising (solid) and falling (dashed), the embouchure held |
| `oboe_breath_by_lips.png`, `oboe_par_*.png` | the same with the oboe's lips and reed varied (beating pressure, damping, resonance, smoothing, recovery, volume) |
| `oboe_lips_pinch.png` | the lips' beating pressure ramped at a fixed breath (pinching) |
| `clarinet_steady_grid.json` | tongued clarinet notes at fixed gamma and lip (H0 x 0.85 / 1 / 1.15): level, pitch, centroid |
| `oboe_steady_*.json` | tongued oboe notes: `stock` (breath x mf), `ks` (a stiffer reed), `ppsearch` and `pp_combo` (the soft embouchure searches), `mf_ref` (every note at mf) |
| `oboe_kick_*.json` | the oboe's soft attack tried as a breath kick (`kick`) |

The real target: mf - pp 10.9 dB, ff - mf 2.1 (clarinet); 10.8 / 2.5 (oboe).

What the instruments now do (tongued, every note): the clarinet mf - pp 10.8, ff - mf 2.8; the
oboe 6.4 / 1.5 (was ~2 at pp). The clarinet's per-note level curves are
`config/woodwind/clarinet_loudness.json`; the oboe's soft embouchure is
`config/woodwind/oboe.json`'s `soft` block.

To hear it: `reports/woodwind/swells/` (every note swelling pp -> ff -> pp) and
`reports/woodwind/mozart_k622/` (the clarinet's p passages, now quieter than its mf).
