# Slides to pick by ear (session 23, 2026-12-02)

Every take is at the fixed playback level (0 dBFS = 2 Pa at 1 m, never normalized), on Elman's timing rules
(`--timing-rules elman_1919`; the Méditation without a random part, the Air with white jitter as the `air_rules_white` you
preferred), the bowing plan on, and **the note-by-note fingering (`--fingering greedy`, the default you liked)**. A slide is
asked for by a `port` mark on the note it reaches (`--slide BAR:N`, N the note's place in its bar from 1); where the
note-by-note fingering doesn't already shift on one string there, it is repaired around the mark (the same finger slides
the whole way, as Elman's do). `_plate.wav` beside each is the same take through the EMT 140.

- `meditation_noslides.wav`: the reference, no slides (also the new bar 20: its C#4 5.6 s, was 11.0 s; "Bar 20's double
  ending");
- `meditation_slides_elman.wav`: a slide at each of the **eight places Elman slides** in his 1919 record (`--slide elman`);
- `meditation_slides_others.wav`: the **seven other candidates**: the planned fingering's slides not in Elman's set
  (5:8, 7:4, 16:3, 19:4), the note-by-note fingering's own (17:4) and Elman's two quicker shifts (16:4, 17:1);
- `air_slides_candidates.wav`: the Air's **six candidates** (the planned fingering's five, the note-by-note one).

**How to pick:** say which numbers to keep (e.g. "Méditation elman 1, 3, 6 and others 2; Air 3, 4"), or which to drop. They
become `port` marks in the scores and the takes are rendered with only those. A passage can also be set at once (all slides
on or off over bars A-B: `Piece.slides`).

Listen for: whether each glide sounds like a player's expressive slide or a smear; its speed (all are Elman's measured
0.24 s, arriving at the note); whether a slide fits the phrase (Elman's places vs the others). Two things to listen at
especially: the Méditation others take at **42.26 s** (bar 12's B5 after the crossing, +9.3 dB above 3 kHz at -46 dB: the
hand moved by bar 7's slide changed the fingering there; not a slide) and any slide that sounds gritty (the "burst" column:
the sound above 3 kHz over its surroundings; session 22's flare in the Air was +10.3 dB, every slide here is +7.3 or
under; "The G5 slide flare" in docs/VIOLIN_PLAN.md).

For A/B: `before_fix/` (this session's first renders: bar 20's old timing, and bar 16:3 missing in `others`),
`../fingering/takes/` (session 22: `meditation_vn5_greedy.wav`, `meditation_vn5_slides.wav` the planned fingering's five
slides, `air_vn5_slides.wav`).

### meditation_slides_elman.wav

Helmholtz 96%, settled within 90 ms 87%; fingering greedy, marks 3:3, 7:3, 11:3, 13:1, 14:1, 15:2, 17:5, 19:3

| # | bar:n | from -> to | starts (s) | arrives (s) | burst above 3 kHz |
|---|---|---|---|---|---|
| 1 | 3:3 | D5 -> A4 (-5) | 3.61 | 3.73 | +4.1 dB |
| 2 | 7:3 | E5 -> G5 (+3) | 19.429 | 19.549 | +6.2 dB |
| 3 | 11:3 | D5 -> A4 (-5) | 40.685 | 40.805 | +3.8 dB |
| 4 | 13:1 | D6 -> F#5 (-8) | 46.758 | 46.878 | +6.3 dB |
| 5 | 14:1 | A5 -> C6 (+3) | 51.148 | 51.268 | +2.0 dB |
| 6 | 15:2 | F#6 -> D#6 (-3) | 56.557 | 56.677 | +7.3 dB |
| 7 | 17:5 | D4 -> A3 (-5) | 63.027 | 63.147 | +4.4 dB |
| 8 | 19:3 | F#4 -> B3 (-7) | 70.261 | 70.381 | +7.0 dB |

### meditation_slides_others.wav

Helmholtz 96%, settled within 90 ms 91%; fingering greedy, marks 5:8, 7:4, 16:3, 16:4, 17:1, 17:4, 19:4

| # | bar:n | from -> to | starts (s) | arrives (s) | burst above 3 kHz |
|---|---|---|---|---|---|
| 1 | 5:8 | F#5 -> A5 (+3) | 12.775 | 12.895 | +2.8 dB |
| 2 | 7:4 | G5 -> D#5 (-4) | 21.606 | 21.726 | +5.4 dB |
| 3 | 16:3 | G5 -> E5 (-3) | 58.678 | 58.798 | +3.4 dB |
| 4 | 16:4 | E5 -> B4 (-5) | 58.922 | 59.042 | +3.8 dB |
| 5 | 17:1 | E4 -> D5 (+10) | 61.343 | 61.463 | +5.3 dB |
| 6 | 17:4 | F#4 -> D4 (-4) | 62.72 | 62.84 | +3.2 dB |
| 7 | 19:4 | B3 -> E4 (+5) | 71.073 | 71.193 | +4.2 dB |

### air_slides_candidates.wav

Helmholtz 94%, settled within 90 ms 91%; fingering greedy, marks 5:4, 8:8, 12:2, 12:5, 17:1, 17:4

| # | bar:n | from -> to | starts (s) | arrives (s) | burst above 3 kHz |
|---|---|---|---|---|---|
| 1 | 5:4 | A5 -> D5 (-7) | 26.987 | 27.107 | +6.8 dB |
| 2 | 8:8 | A5 -> C5 (-9) | 40.831 | 40.951 | +5.7 dB |
| 3 | 12:2 | D5 -> F#5 (+4) | 61.375 | 61.495 | +5.7 dB |
| 4 | 12:5 | D5 -> B5 (+9) | 62.425 | 62.545 | +5.4 dB |
| 5 | 17:1 | A5 -> D5 (-7) | 89.343 | 89.463 | +7.0 dB |
| 6 | 17:4 | A5 -> C6 (+3) | 92.285 | 92.405 | +5.7 dB |

