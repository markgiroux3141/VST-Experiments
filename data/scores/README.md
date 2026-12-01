# Scores

Machine-readable scores (compressed MusicXML, `.mxl`) used as test repertoire for the scored
instruments, in place of transcribing PDFs by hand. One file per movement, all parts in each.
`.mxl` is a zip holding `META-INF/container.xml` and the `.musicxml`; music21, MuseScore and
any notation program open it.

## Beethoven: Symphonies No. 6, 7 and 9

`beethoven/symphony_{6,7,9}/Beethoven_Op.{68,92,125}_<movement>.mxl`

- Source: the OpenScore Orchestra corpus as published in Mark Gotham's Hauptstimme repository,
  web: https://github.com/MarkGotham/Hauptstimme (files `data/Beethoven,_Ludwig_van/<work>/<n>/`,
  commit 9309b15c44b8e1e8c5ebce5b88173a16f72dd243, 2026-10-22). The `.mxl` files are byte for
  byte the repository's; its `.mscz` originals and derived CSVs were not copied.
- Licence: scores CC0 1.0 (public domain), transcribed by OpenScore volunteers from public-domain
  editions on IMSLP (the repository's README). The Hauptstimme annotations inside the files are
  CC BY-SA.
- Notes from the repository's `scores.tsv`: No. 7, movement 4 has its repeats written out.
  Our check found no articulation marks at all in No. 7, movement 4 (its slurs and dynamics are
  there): check its staccatos against a PDF before relying on them.

## Tchaikovsky: Symphony No. 6 "Pathetique", Op. 74

`tchaikovsky/symphony_6/Tchaikovsky_Op.74_<movement>.mxl`

- Source: the Symbolic Symphony Set (S3) of the MCTL symphony dataset, web:
  https://github.com/iis-mctl/mctl-symphony-dataset (`symbolic_symphony_set/tc<n>/sheet.xml`,
  commit f845a46314fc603259bbe9bdf773a7bb2d235295, 2024-11-16). We packed each uncompressed
  `sheet.xml` into an `.mxl` (content unchanged; 44 MB -> 1.6 MB).
- Licence: the dataset is MIT ("Copyright (c) 2024 Chia"). The files name their origin as a
  MuseScore user's transcription, web: http://musescore.com/user/19710/scores/7569779 (exported
  by MuseScore 4.3.2, 2024-10-01); the edition it was taken from isn't stated.
- The dataset re-staffed the score for its texture annotations: part names are lower-case ids,
  divisi strings are split into parts of their own (`violoncello1`, `violoncello2`, ...), and
  some winds share a staff (`oboe12`, `horn34`). Read a player's line from the right staff and
  voice.

Every file was opened and counted after download (parts, bars, notes, slurs, articulations,
dynamics). These are crowd transcriptions: much cleaner than OCR, but spot-check a passage
against a PDF of the edition before treating it as ground truth.
