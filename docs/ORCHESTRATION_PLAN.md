# The orchestration suite: scores that say how an instrument is played

Drafted 2026-12-01 after a brainstorm with the user and a first round of UI mockups
([orchestration_mockups/](orchestration_mockups/index.html), seven screens, the app's studio look).
The goal: a composer writes once, in classic notation or in our extended form, and every way an
instrument can be played is captured in a form our physical instruments read and play. Examples:
a clarinet line played as a single breath, a violin's unmeasured tremolo sul ponticello, a trill
with its auxiliary note and ending, a section of eight violins changing bow at different places.
Work the milestones in order, each ending with its "done when" met and covered by tests.

**Status (2026-12-01): brainstormed, mockups made, nothing built.** The decisions marked
"proposed" are the user's to confirm.

## The user's decisions (2026-12-01)

1. **Our own system, no dependencies.** The score format, its parser, the notation renderer and the
   editor are ours. No music21, no LilyPond, no MuseScore engine, no notation fonts we can't ship.
   External formats (MusicXML) are an import / export path at most, read by our own code.
2. **Classic notation is an option; our extended version sits beside it.** The same score shows as
   a classic page (only what is printed) or with the extended layer (how it is played).
3. **It ends up in Rust**, in the native app (NATIVE_APP_PLAN.md). Python prototypes are fine where
   the instruments still live in Python, as long as the format and its rules are defined
   language-independently and tested in both, as the circuit IR is.
4. **UI first as mockups** for the user to choose from (done: the seven screens below).

## Why notation alone isn't enough

Notation says *what* to play. Our instruments need *how*: breath pressure over time, tongue
strokes, which keys move and in what order, bow position, speed, force and contact point, the
string and finger, lip tension. A human player bridges that gap from training and style. This
suite makes the bridge explicit, editable and checkable.

Today there are three unconnected dialects of it:

- **Woodwinds** (`scripts/oboe_mozart_k314.py`, `scripts/clarinet_mozart_k622.py`): per-bar tuples
  `(pitch, 16ths, marks)`, each script with its own `perform()` (slur and staccato lengths, trills
  written out, grace notes) into `Played` notes, then key events and the breath / embouchure curves
  of `varimu/woodwind/dynamics.py`.
- **Violin** (the violin worktree's `varimu/violin/score.py`): `(pitch, beats, stroke, flags)` with
  a flag language (`trem`, `trem:N`, `tr:PITCH:N`, `ftrem`, `spicc`, `pont`, `tasto`, `harm`,
  `aharm`, `mart`, `z` pizz), into `player.perform(strokes=, tremolo=, trills=, articulations=,
  chords=, ...)`.
- **Keyboards and synths** (MIDI takes, MIDI_TAKES_PLAN.md): notes, velocity, pedal, knob changes.

## The design: three layers

```
1. SCORE         what is written          classic notation, the composer's marks
      |  (the importer / the editor)
2. INTERPRETATION how it is meant          notes and spans, instrument-neutral,
      |                                    every field a style default or an override
      |  (the instrument's player: plan, feasibility, report)
3. GESTURES      what the engine reads    per instrument: breath, tongue, keys;
                                           bow position / speed / force / contact, fingers
```

### 1. Score

What a printed part carries: notes, rests, ties, slurs, articulations, ornaments, dynamics and
hairpins, tempo marks, technique words ("sul pont.", "con sord.", "flz."), bowings, fingerings,
string indications, breath marks, fermatas, divisi. Read from our text form (below), drawn in the
app's editor, or imported (MusicXML, by our own reader: see "Relation to other plans").

### 2. Interpretation (the core)

Everything is a **note** or a **span** over notes.

- **Grouping spans:** a breath group (winds), a bow stroke (strings), a phrase. A slur inside a
  breath group means no tongue; a breath group across eight notes is one continuous breath.
- **Onset:** tongued hard *t* / soft *d*, breath attack, slurred in, accent, sfz, fp, marcato,
  double / triple tongue, slap; on strings détaché, martelé, collé, spiccato, sautillé, ricochet,
  jeté, pizzicato, snap pizz, col legno.
- **Sustain spans:** dynamic curves, vibrato (depth, rate, onset delay), colour (sul pont, tasto,
  flautando, sub-tone, mutes, bells up), flutter tongue, growl, tremolo (measured or not), trills
  (auxiliary, start note, rate, ending), timbral trills, glissando / portamento, bends,
  multiphonics, harmonics.
- **Connection to the next note:** separated, portato, legato, and *how* the transition is made:
  the woodwind's fingering path (which fingers move, in what order: the woodwinds' founding idea),
  a string shift (which finger, how fast, audible or not), a string crossing, a bow change.
- **Release:** tapered, cut, lifted, let ring, damped.
- **Timing:** the tempo map (the conductor's, CONDUCTING_PLAN.md) plus per-note offset and rubato.

Every field has a **source**: the player's style (a default), the score (a mark), or the composer
(an override). The UI shows which (mockup 3), and an override can be reset to the default.

**Style sheets** hold the defaults: today's hand-set constants (`SLUR_LAST`, `STACCATO`,
`TRILL_NOTE_S`, vibrato habits, phrase arcs) become named, sourced styles per instrument and
period ("classical.viennese", "romantic.franco_belgian"), plus **rules** that apply to many notes
at once ("every staccato under p is soft-tongued").

### 3. Gestures

Each instrument ships a **player**: interpretation in, its engine's control tracks out. The pieces
exist (the woodwinds' `perform()` and `dynamics.apply`, the violin's `player.perform`); the player
generalizes them. Each instrument also has a **capability manifest**: the techniques it can play,
its ranges and limits (lung capacity, comfort time, tonguing rate, bow length, its trill table,
which notes speak at which dynamic). A mark the instrument can't play yet is kept in the score and
reported (the render says which notes fell back to what).

## The player checks what the score asks

Because the players have lungs, bows and fingers, the suite tells the composer what a sample
library can't (mockup 4):

- **Breath budget:** air left and, for the oboe, stale air (the oboist must exhale before
  inhaling); unmarked breaths are planned at rests first, then where they cost least.
- **Bow budget:** stroke length against speed and dynamic; where the bow must change.
- **Feasibility:** register breaks at tempo, trills the keywork can't make, tonguing past single
  tongue, notes that don't speak at the asked dynamic, impossible double stops.
- Each finding comes with the player's fix and the composer's choice (accept, keep, mark it
  myself). When the score doesn't say, the player either plans and tells, plans silently, or asks
  first: a setting per score (open decision 3).

## The text form

The score's canonical file is text (proposed): diff-friendly, readable in the repo, edited by hand
or by the app (the two are the same edit, mockup 5). A first draft of the syntax:

```
score "Test phrase"   time 4/4   tempo q=96
part cl  clarinet.bb   player classical.viennese
part vn  violin        player romantic.franco_belgian

cl:
  mf <  breath {
  |  (c5/8 d5 e5 f5)  (g5:d a5 g5 e5)
  |  f  (f5/4 d5)  e5/8.@len=38% c5.  d5/4 (
  |  >  c5/1 fermata)  p
     }  release taper 0.4s

vn:
  |  p  [sul_pont  g4/2 trem   d5/2 trem:16]
  |  <  [ord  e5/1 tr:f#5 bow:down]
  |  mf [spicc  a4/8 b4 c5 d5  e5@string=E d5 c5 b4]

rule cl  .  where dyn < p  =>  onset:d
plan breaths: tell   bows: tell
```

`c5/8` a pitch and value (the value carries on), `( )` a slur, `breath { }` a breath group (a bow
stroke for strings), `[name ...]` a technique span, `. > - trem tr:` marks, `:d` a tongue
syllable, `@key=value` an override, `rule ... => ...` a style rule, `plan` what the player decides.
The grammar, its error messages and a formatter are OR1's.

## The UI (the mockups, 2026-12-01)

[docs/orchestration_mockups/](orchestration_mockups/index.html), standalone HTML (an inline
renderer; mock data, nothing measured). Each tests one choice:

1. **Score, layered:** the staff with time-aligned lanes under it (breath pressure and lungs,
   tongue, fingers); a Classic / Layered / Performance switch (works in the mockup).
2. **Violin:** lanes for bow position, bow force (zero off the string), contact point, left hand
   (finger, position, shifts, string, why no vibrato).
3. **Note inspector:** every property with its source (style / score / you) and reset; techniques
   not built shown dashed; the alternative to lanes: extended marks drawn small on the staff.
4. **The player's plan:** breath budget, planned breaths, findings with one-click fixes, the
   "when the score doesn't say" setting.
5. **The text form** beside the score.
6. **Ensemble:** parts as tracks with technique ribbons, a conducted tempo map, section controls
   (ENSEMBLE_PLAN.md), unbuilt instruments as proxies.
7. **The technique chart:** each instrument's manual, generated by rendering every technique on
   every note (dynamic range per note; works / rough / doesn't speak / not built). It doubles as
   the instrument's regression test, and the player's checks read the same table.

## Milestones

### OR0. The model and the vocabulary

The interpretation layer's data model (notes, spans, fields with sources, style sheets, rules) and
the technique vocabulary (every term above, with what it means physically), written as a spec and
implemented in Python first (proposed `varimu/score/`, outside the render cache key) with the
same schema planned for Rust. The capability manifest's format, filled for the clarinet, oboe and
violin.

Done when: the K. 314 and K. 622 passages and the violin's repertoire scores can be written in the
model by hand, and a test checks each manifest names only vocabulary terms.

### OR1. The text form

The grammar, a parser with line / column errors, a formatter that round-trips, and the score
model's serialization. No dependencies.

Done when: the OR0 passages parse, format and parse again to the same model; every error case
in a fixture gives its message at its position.

### OR2. One woodwind and brass player

The two woodwind `perform()`s merged into a player reading the model (SCORES_PLAN.md's SC2 lands
here), styles from today's constants, the fingering path as a field.

Done when: `oboe_mozart_k314.py` and `clarinet_mozart_k622.py` render from text scores bit for bit
as before; overrides and rules change the played notes as specified (tests).

### OR3. The violin player

The violin's `score.py` flags mapped onto the model (after the violin worktree merges).

Done when: the violin's repertoire renders from text scores as from its flags, bit for bit.

### OR4. The player's checks

Breath budget (air and stale air), bow budget, feasibility against the manifest; findings with
fixes; the three planning modes.

Done when: fixtures with known problems (an over-long phrase, a too-fast staccato, an unplayable
trill, a note that doesn't speak at pp) each give their finding and fix.

### OR5. The technique chart

Render every manifest technique on every note (three takes a cell), classify each cell, and keep
the table per instrument version; the manifest's limits come from it.

Done when: the clarinet's chart renders and a change to the instrument that breaks a cell shows it.

### OR6. The notation renderer (Rust)

Our own engraving in the native app: staves, clefs, notes, beams, slurs, ties, articulations,
dynamics, hairpins, technique text, the extended marks; glyphs drawn as paths (no font
dependency, proposed). Classic and extended views.

Done when: the OR0 passages render legibly in both views, checked against reference images.

### OR7. The score view in the app

Mockups 1-5 built in egui on the Rust model: lanes per instrument, the inspector, the plan and
findings, the text pane in sync; audition through a proxy, render behind (MIDI takes' pattern).

Done when: a passage can be written, adjusted and rendered from the app alone.

### OR8. Ensemble

Several parts on one tempo map, sections from ENSEMBLE_PLAN.md, seating linked to the Room view,
unbuilt instruments as proxies (mockup 6).

Done when: a full-score excerpt renders all its built parts through the room.

### OR9. Import and export

Our own MusicXML reader (SCORES_PLAN.md's corpus) into the model, and an export of the classic
layer; no external libraries (decision 1).

Done when: SCORES_PLAN.md's catalogue passages import and render.

## Relation to other plans

- **SCORES_PLAN.md:** its SC1 proposed music21; under decision 1 that becomes OR9's own reader. Its
  corpus (`data/scores/`), catalogue (SC3) and lint (SC4) stay and feed OR2-OR5.
- **CONDUCTING_PLAN.md:** its tempo map is this plan's timing input.
- **ENSEMBLE_PLAN.md:** sections are OR8's.
- **WOODWIND_PLAN.md, the violin worktree, BRASS_PLAN.md, BOWED_STRINGS_PLAN.md:** each
  instrument's player and manifest.
- **MIDI_TAKES_PLAN.md:** the keyboard instruments' gestures; the same score can drive them.
- **NATIVE_APP_PLAN.md:** OR6-OR7 are its views.

## Open decisions

1. Lanes under the staff (mockups 1-2), marks on the staff (mockup 3), or both as views.
2. The text form as the canonical file (proposed), or a structured file (JSON) the app owns with
   the text as a view.
3. When the score doesn't say: plan and tell (proposed default), plan silently, or ask first.
4. Where the model lives first: Python (`varimu/score/`, proposed, beside the instruments) or Rust
   from the start.
5. Glyphs drawn as our own paths (proposed) or a shipped open notation font (SMuFL Bravura, OFL:
   a file, not a code dependency).
6. MusicXML at all (OR9), or our text form only.
7. The first instruments: clarinet and violin (the richest vocabularies, proposed), or every built
   instrument at once.
8. Styles: one neutral player first (proposed), or period styles from the start.
