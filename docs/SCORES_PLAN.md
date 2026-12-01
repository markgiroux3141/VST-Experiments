# Scores from machine-readable files

Drafted 2026-12-01 at the user's request. The modelled instruments (the clarinet, the oboe, the
trumpet, the tuba, the violin: [WOODWIND_PLAN.md](WOODWIND_PLAN.md), the violin's worktree) are
tested on classical passages, and until now every passage was typed in by hand from an IMSLP PDF
(`scripts/oboe_mozart_k314.py`, `scripts/clarinet_mozart_k622.py`). Reading the page by eye or
by OCR made mistakes. This plan replaces that with scores that are already digital (MusicXML),
read by an importer into the per-bar format the players already use. Work the milestones in
order, each ending with its "done when" met and covered by tests.

**Status (2026-12-01): SC0 done, nothing else built.** The decisions marked "proposed" are the
user's to confirm.

## What exists (2026-12-01)

- **The corpus, `data/scores/`** (README there: sources, commits, licences, known faults): one
  `.mxl` per movement, every part in it.
  - Beethoven Symphonies No. 6, 7 and 9: OpenScore Orchestra via Mark Gotham's Hauptstimme
    repository, CC0, transcribed from IMSLP editions.
  - Tchaikovsky Symphony No. 6: the MCTL dataset's S3 set, MIT, from a MuseScore user's
    transcription; re-staffed for texture analysis (lower-case part ids, divisi split into parts,
    some wind pairs on one staff such as `oboe12`).
  - Checked by opening and counting each file. One known fault: Beethoven 7, movement 4 has no
    articulation marks at all.
- **The per-bar format the players read.** Each script holds its passages as `list[list[tuple]]`
  of `(pitch or "r", length in 16ths as a Fraction, marks)`, marks: `(` / `)` slur start / end,
  `.` staccato, `~` tie, `g` / `ga` grace / appoggiatura, `tr` / `tr0` trill with / without a
  Nachschlag, `fp`. Each script's `perform()` turns that into played notes using a tempo dict per
  bar and performance-practice constants (lengths of slurred, staccato and unmarked notes, the
  phrase's velocity arc). The two `perform()`s are near copies.
- **The standing rules for test pieces** (the user's): the piece serves the instrument; pick,
  transcribe and play as written; an A-clarinet part is played as written on the Bb clarinet (a
  semitone high), never forced into another instrument's range.
- **No importer.** music21 isn't a dependency; nothing in the repo reads MusicXML.

## Where else scores can come from (surveyed 2026-12-01)

Ready MusicXML: OpenScore Orchestra (the other Beethoven symphonies, Brahms 1-4 (No. 2 has a
tuba), Bruckner 5, Bach's Mass in B minor and Brandenburgs 3-4), the MCTL set (Mozart 41,
Dvořák 9), the OpenScore String Quartets (100+ quartets, CC0), the music21 corpus (Weber's
Clarinet Concertino; Mozart, Haydn and Beethoven quartets; Bach chorales). Humdrum kern (music21
reads it): KernScores / humdrum-data (quartets, Haydn symphonies, the Brandenburgs). LilyPond
only: Mutopia (Mozart's Clarinet Quintet K. 581 and Kegelstatt Trio K. 498, Brandenburgs 1-2,
Bach's violin concertos, cello suites and flute works). Not found clean anywhere: Mozart's K. 622,
K. 314 and horn concertos, Holst's The Planets.

## Milestones

### SC0. The corpus (done 2026-12-01)

The four symphonies in `data/scores/`, committed, with provenance.

### SC1. The importer

`varimu/scores/` (outside the render cache key), on music21 as an optional extra `scores`
(proposed). `read_part(path, part, bars, voice=None) -> Passage`: one player's line between two
bar numbers, in the per-bar format above, plus what the format lacks today:

- **pitch:** sounding pitch (music21's transposition), and the written pitch kept beside it, so a
  player can follow the "play as written" rule for transposing parts (A / C clarinets, horns in
  every key, D / Eb trumpets);
- **marks the hand-typed scores never needed:** accent `>`, tenuto `-`, staccatissimo `!`,
  fermata `U`, breath mark `,`, sforzando `sf` (dynamics) and the printed dynamics and hairpins
  as a separate per-note level track;
- **tempo:** the metronome marks and tempo words, as the per-bar tempo dict (words mapped to a
  number by a small provisional table, sourced as performance practice);
- **shared staves and divisi:** pick a voice, or the upper / lower note of a chord, or follow
  "a2" (both play); multi-bar rests and cue notes skipped;
- **repeats:** expanded or not (proposed: not, a passage is a bar range).

Done when: a hand-written MusicXML fixture with every mark imports to the expected tuples; the
K. 314 and K. 622 passages typed by hand, written out as MusicXML through music21 and read back,
come out tuple for tuple; a part read from each of the four symphonies.

### SC2. One performer for every score

The two `perform()`s merged into one shared module (proposed `varimu/woodwind/score.py`, used by
the brass and later the violin): the per-bar format plus the new marks and dynamics in, played
notes out, the performance-practice constants per instrument. Printed dynamics set the level;
the hand-made phrase arcs stay only where a passage prints none (proposed).

Done when: `oboe_mozart_k314.py` and `clarinet_mozart_k622.py` read through it and render bit
for bit as before; accents, tenuto and dynamics change the played notes as specified (tests).

### SC3. The excerpt catalogue

`config/scores/excerpts.yaml`: named passages, each a file, part, voice, bar range, the
instrument that plays it, and a reason (what it tests). A script renders any of them through
its instrument (`scripts/score_excerpt.py NAME`), checking the range against the instrument's
chart first and refusing what it can't play.

First candidates (bar numbers to find in the files, not from memory):

- clarinet: Beethoven 6/ii's cuckoo and 6/v's opening, Beethoven 7/i (A clarinet, played as
  written), Tchaikovsky 6/i's solo at the end of the second theme;
- oboe: Beethoven 6/iii's peasant oboe and 6/ii's quail, Beethoven 7/i's introduction, Beethoven
  9/ii's trio;
- trumpet: Beethoven 7 (D trumpet: as written or at sounding pitch, an open decision),
  Tchaikovsky 6/iii's march;
- tuba: Tchaikovsky 6/i's brass chorale and 6/iv's close;
- violin (when merged): Beethoven 9/iii's theme, Tchaikovsky 6/iv's opening;
- for instruments not built yet (flute, bassoon, horn, cello, voice), listed and marked so: the
  nightingale (flute), Tchaikovsky 6's bassoon opening, Beethoven 9/iii's fourth horn, 9/iv's
  recitatives and the Ode's first entrance (cellos and basses).

Done when: every catalogued passage with a built instrument renders, each with a report README
as the K. 314 and K. 622 passages have.

### SC4. Checking a transcription

`scripts/score_lint.py` over the corpus: bars whose durations don't add up, parts with different
bar counts, parts or movements with no articulation or no dynamics (Beethoven 7/iv's case),
notes outside an instrument's written range, and a list of passages to check against a PDF.
The procedure: a catalogued passage is compared once against an IMSLP scan of the edition the
transcription names before its first render, the result noted in the catalogue (`checked:`).

Done when: the lint runs over `data/scores/` into `reports/scores/lint.md`, catches the known
Beethoven 7/iv fault, and every SC3 passage carries `checked:`.

### SC5. More repertoire

Pulled as passages need them, each with its README entry: Brahms 2 (tuba), Mozart 41 and Dvořák
9 (MCTL), Weber's Concertino (music21's corpus), the String Quartets (violin). LilyPond sources
(Mutopia: K. 581, Brandenburg 2's trumpet, Bach's violin concertos) need a converter, so they
come last: python-ly's MusicXML export or a hand check against the PDF, an open decision.

### Later

Several instruments from one score on one tempo map (an ensemble: CONDUCTING_PLAN.md's CN7);
the conductor's tempo map replaces the score's (CN4-CN5).

## Open decisions

1. music21 as an optional extra `scores` (proposed) or a core dependency.
2. Transposing parts: the standing rule (play as written) for clarinets, or sounding pitch where
   the written part leaves the instrument's range (trumpets in D, horns).
3. Printed dynamics replacing the hand-made phrase arcs (proposed), or both.
4. Repeats: passages as bar ranges, repeats not expanded (proposed).
5. LilyPond sources: a converter or skip them.
