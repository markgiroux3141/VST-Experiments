# The flute

2026-12-01, the user's ask: a flute as the next woodwind, on the clarinet's and oboe's process.
"Do as much research as we can, get audio references, and get it sounding like a flute. If we
have trouble with certain aspects, relax constraints and sweep values to get the acoustic
effects we need. Once we have a good base instrument, add all the articulations and ways of
playing it." So: a faithful replica first (one measured flute), then free physical parameters
where the replica falls short ("Replicate, then relax"), then the playing techniques.

Offline Python like the other woodwinds: `varimu/woodwind/jet.py` (the engine, beside `air.py`
as `double_reed.py` is, so the reeds' caches stay valid) and `varimu/woodwind/flute.py` (the
instrument); `scripts/flute_impedance_check.py`, `scripts/flute_study.py` ->
`reports/woodwind/flute/`; `tests/test_flute.py`.

## Sources (downloaded 2026-12-01)

Everything under `cache/woodwind/sources/flute/` (git-ignored; `PROVENANCE_geometry.txt`
there lists every URL; `transcribed/` holds the tables as CSV, each citing table and page).

**The instrument: one flute throughout.** A production **Pearl PF-661**, open hole:
- Dickens, "Flute acoustics: measurement, modelling and design", PhD thesis, UNSW 2007, doi
  10.26190/unsworks/17469 (CC BY-NC-ND): Appendix B's `ModernFlute.xml` (also github
  buha/flute-thesis) has the head's bore, the embouchure hole (an area-equivalent cone, 6.4 ->
  5.7 mm radius, 4.4 mm), every hole's place, diameter, chimney, pad, perforation and lift, C
  and B foot; Appendix A.1 every standard fingering's holes (X / O strings). His C code (the
  transfer-matrix model he validated on these measurements) is in `dickens_flute_thesis_code/`.
- UNSW's measured input impedance of that model per fingering (Wolfe, Smith, Tann & Fletcher,
  JSV 243, 2001): `unsw_impedance/` (`Cfoot.xlsx` 47 fingerings, `Bfoot.xlsx` 51, multiphonics,
  a classical flute; exported to `csv/`), 229-4000 Hz.
- Cross-checks: Wolfe & Smith 2003 (JASA 114) Table I, the same flute; Coltman 1994 ("Designing
  the scale of the Boehm flute", Woodwind Quarterly 4) Table VI, an independent design within
  ~1 mm; Boehm / Miller 1908. Not found: a measured head profile (only a straight cone is
  published), the lip plate's shape.

**The jet** (papers in `papers/<name>/`): Auvray, Ernoult, Fabre & Lagree, JASA 136 (2014);
Terrien's thesis (2014) and papers; Ernoult's thesis (2016; his fit of this model to a
recorder, s. 7.2.2); de la Cuadra's Stanford thesis (2005: measurements on flautists, ch. 3;
a real-time flute model with a measured jet filter, ch. 4); Ernoult & Fabre 2017 (window),
Ernoult et al. 2018 (the face as an inclined plane); Fletcher 1975, 1976, Fletcher & Douglas
1980; Coltman 1968. Not obtained: Verge 1997 I/II, Fabre et al. 2012, Auvray 2012, Coltman's
JASA papers (their equations come through the later papers).

**The player:** Fletcher, "Acoustical correlates of flute performance technique", JASA 57
(1975): mouth pressure (Fig. 1) and jet length (Fig. 2) for four players at C4-C7, pp / mf / ff,
transcribed in the research notes below; de la Cuadra 2005 ch. 3 (W, h, lip area, flow,
Reynolds and Strouhal numbers on a scale and a diminuendo); Vauthrin's thesis (2015); Fabre,
de la Cuadra & Ernoult 2019 (W and the lips' coverage over a scale); Almeida, Chow, Smith &
Wolfe, JASA 126 (2009: key motions, Table I); vibrato (Fletcher 1975; Gärtner; Frade); attacks
(Ernoult 2016 ch. 3: recorder players' pressure rise 8-15 ms; Grobben 1967: 20-25 cycles
staccato on the flute; Castellengo 1999, 2004: mouth tones before the pipe tone).

**Recordings** (`real instrument samples/`, untracked, a README in each):
- `Iowa MIS flute/`: anechoic, KM 84, Sonja Feig 2000, B3-C7, pp / mf / ff, vibrato and not
  (`reference.FLUTE` reads the non-vibrato set): the tone reference.
- `TinySOL flute/` (CC BY 4.0, Ircam): 121 ordinario notes, pp / mf / ff.
- `Philharmonia flute/`: 878 notes, articulations (normal, staccato, tenuto, phrase, flutter,
  harmonics...), not anechoic; free to use, not to redistribute as samples.
- `UNSW flute/`: per-note clips of the measured flute's model.
- `good-sounds flute/` (MTG), `Commons flute solo/` (Bach's Partita, Syrinx, an Andersen etude).

## The model

`jet.py`, one coupled system per sample at 96 kHz (`air.py`'s staggered grid):
- **The air is the played flute's**: 30.3 C at the embouchure falling 7.7 C/m, saturated, 2.5 %
  CO2 (Coltman 1968a via Dickens), each node's sound speed (Cramer) and density (Giacomo)
  ported from Dickens's code; the bench's air for the impedance check (25 C, 58 % RH).
- **The cork** closes the bore 17.5 mm above the embouchure.
- **Tone holes** with the large-hole formulas Dickens's model uses (Dalmont / Nederveen
  matching and inner lengths; Dalmont 2001's pad over an open hole, including perforated
  pads), not `air.py`'s clarinet constants; a pad's outer mass follows its lift (it closes
  acoustically as lift^-0.8).
- **The embouchure**: the riser a mass from the bore to the uncovered window (Dickens's
  corrections); at its outer end, in series: Dickens's empirical embouchure resistance
  (Z0 6.9e-6 f, as high-passed resistances), the window's radiation (flanged, its mass times
  the face's load per note), the jet's drive and the flow's separation loss.
- **The jet** (Auvray et al. 2014 eqs 1-5, Terrien, de la Cuadra): Uj from the mouth pressure
  through the lips' channel inertia; de la Cuadra's receptivity eta0 = (h / Uj) v_ac;
  convection at 0.4 Uj and growth exp(0.3 W / h); Verge's dipole source with a Bickley profile
  (b = 2h / 5), d/dt centred on the window's half step from a 4-point Lagrange read of the
  history; the separation loss with alpha_vc 0.6. Optional, off: Fletcher's receptivity (the
  jet carried by the air's displacement), de la Cuadra's spread psi, Ernoult's delta_d scale.

`flute.py`: the PF-661 (C foot) from the cork; 16 holes; 14 controls (thumb B / Bb lever,
L1-L4, R1-R3, the D# key and both foot rollers, two trill keys) with the Boehm linkages
inferred (the clutch on G, R1's Bb, the split E) and checked: each note's fewest controls
make exactly Dickens's holes (`tests/test_flute.py`). The chart C4-F#7 with each note's
resonance (1 / 2 / 3 ...). The **median player** (`median_embouchure`): Fletcher's medians
p = 0.8 f Pa and W = 1.8 + 100 / sqrt(f) mm, h = W / 7, the aim y0 = 0.1 h, the window 3.9 mm
(Dickens's played entry), the face's load per note from Dickens's played impedance.

## What it showed (2026-12-01, first session)

**1. The tube is the measured flute** (`scripts/flute_impedance_check.py` ->
`reports/woodwind/flute/impedance/`). The shapes agree from the first try (peaks, the cutoff
above ~2 kHz, the third octave's structure). Two corrections, both from the measurements:
- the bench's head: at 4 kHz the measured |Z| is 2.6x the model's, a pure mass, ~6 mm of the
  head's 3.9 mm pipe: the bench's lip stub (WSTF 2001 s. 3: 5-6 mm). The one bench unknown,
  fitted on the minima: **3.5 mm**. Then the minima, over 31 fingerings: first +2.2 c mean
  (sd 8.4), second +0.8 (5.8), third -4.4 (12.6), fourth -10.2 (8.5): the upper minima a
  little flat (a slight stretch);
- the minima were 1.3-1.8x too deep at every resonance: Dickens's empirical embouchure losses
  (fitted by him to these measurements) bring the depths within ~20 %.
The time-domain tube admits as the frequency-domain one (peaks within 5-13 %, a few cents
flat at the first resonance).

**2. The jet: the low notes went aeolian.** At Fletcher's medians G4 started on its first
resonance, then its 4th (1.6 kHz) took over: an *aeolian* regime, the jet's delay 1.25
periods instead of a quarter. The linear loop (`jet.input_impedance` with the jet's gain)
shows why: the normal regime has the larger gain (4.6 vs 3.55) but the upper resonance's
wider bandwidth makes it grow ~6x faster, and the drive's d/dt makes the gain nearly flat with
frequency on a full flute bore (|Y| falls as fast as omega rises). Every published parameter
set left C4 / D4 on aeolian regimes (GAMMA 0.3-0.5, alpha_i h 0.2-0.6, the offset, de la
Cuadra's spread, Fletcher's receptivity, Ernoult's fitted recorder set), and so would de la
Cuadra's measured jet filter (it rises to ~2 kHz). Real aeolian regimes (whistle tones) are
faint and need very low pressure, so the model's jet over-drives them. What fixed it:
- **Fletcher's dead interval** (JASA 57, 1975, eq. 5: the jet's first 1.8 mm by the lips is
  shielded from the field; `jet.DEAD_M`): G4, C5, A5 then speak in their registers;
- **the convection's jitter** (`jet.TAU_JITTER`: a transitional jet's velocity fluctuates,
  Verge JASA 95, 1994; Re ~ 2000-3000 on flautists): jitter decorrelates a regime by the jet
  cycles it spans (aeolian ~1.25, normal ~0.25), so 20 % (300 Hz band) puts C4 / D4 on their
  first resonance and leaves G4's regime as it was. The size is **provisional** (the least
  that worked; no measured lip-jet value found).
- The drive's sign was settled by the loop's phase: only JET_SIGN -1 meets it at tau ~ T / 4.

**3. The survey** (`scripts/flute_study.py --survey`, `survey.json`): **25 of 43 notes speak
in their register (C4-C6), pitch +2.5 c mean, 10.6 c rms, with nothing tuned on played
pitch** (the face's load per note is Dickens's empirical one). C#6 up are silent at the
medians: the third octave needs its own embouchure (below). The second octave sounds ~4x
quieter than the first (real flutes: louder).

**4. Tone vs Iowa mf** (`--ab` -> `vs_iowa_mf.wav`, each note real then model, LUFS-matched;
`tone_mf.json`): bands rms 14.3 dB, the model +12.7 / +23.6 dB over 4-8 / 8-16 kHz. That
excess is noise (12 dB more energy between the harmonics than on them): the jet saturates
hard (eta swings ~3 b), so the drive switches like a square wave and the jitter turns into
broadband hiss. Without jitter it is far too dark (-65 dB above 4 kHz vs Iowa's -37). The low
register's h2 is weak (G4 -20 dB re h1; Iowa 0 dB): the aim and the jet's gain set it (a larger
offset purifies the tone rather than adding even harmonics), so it needs the joint search.

**Cost:** ~5.7x slower than real time in Python (166 cells, 16 holes, the jet's history).

## FL1: what the search showed (2026-12-01, second session)

`scripts/flute_embouchure.py` (`--explore NAME`, `--search`, `--ab OUT`) ->
`reports/woodwind/flute/embouchure/`: each cell a held note measured exactly as the Iowa flute
is (register: the fundamental within 50 c and 20 dB of the strongest harmonic, the strongest
peak a harmonic, >50 % of the energy on harmonics; the noise between the harmonics per band;
h1-h8 and the band shares at one resolution, ~5.9 Hz, for both). Iowa's noise between the
harmonics is -30 to -45 dB re the total; FL0's model's was ~-20 above 4 kHz.

1. **The hiss was the jitter, all of it** (`explore_levers`, 960 cells on C4 / G4 / C5 / G5 / C6):
   at TAU_JITTER 0 the noise between harmonics is ~49 dB under Iowa's, 0.05 +10 dB over, 0.2
   +23; the profile, aim, W / h and pressure move it < 2 dB. G4-C6 speak as well at 0 as at
   0.2; **only the low notes needed it** (C4 without it: resonances 5 / 7, or ~18-25 f).
2. **Jitter can't be both the regime selector and quiet**: resonance k at a delay of 1.25
   periods carries the same phase noise as harmonic k of the normal regime (both span ~1.25
   cycles of k f), so the noise that breaks an aeolian regime decorrelates the tone's upper
   harmonics alike. A slow wander (20-150 Hz) doesn't help: C4 still needs 0.2 (`jitter_band`).
3. **Fletcher's receptivity** (the jet following the air's displacement, gain ~ 1 / f) keeps
   C4-F4 off the aeolian regimes without jitter (`receptivity`, `aim`), but plays them **+33
   to +50 c sharp** (de la Cuadra's: +2 c, Dickens's face load being fitted on played
   impedance) and its 90 degrees put the normal regime at a jet delay ~T / 2, where odd
   harmonics are reinforced: h3 >= h1, h2 / h4 25-50 dB down (clarinet-like). Not adopted.
4. **The edge's interaction length (`jet.EDGE_AVERAGE`, new, opt-in; default 0 = FL0's point
   interaction)**: Verge's source acts over delta_d = (4 / pi) sqrt(2 h W) around the edge, so
   the deflection it sees is the jet's averaged over that stretch, a boxcar in the jet's delay
   and a sinc in the jet wave's wavelength: ~nothing at the note (C4: lambda ~29 mm vs ~4 mm),
   ~-10 dB where an aeolian regime lives (resonance 5: lambda ~6 mm). With EDGE_AVERAGE 1 and
   no jitter **C4-C5 all speak in register** (`edge`, 256 cells). The averaging's span (x1
   delta_d) is provisional (model knowledge); 0.5 and 1 were tried, 1 holds C4 with breath
   noise on, 0.5 doesn't.
5. **The tone's levers** (`edge_tone`, `constants`): pressure toward the octave boundary gives
   the low notes their h2 (Fletcher 1975 s. IV: players blow "just short of that giving
   overblowing to the octave" for a rich tone; E4 4.5 dB rms from Iowa's h1-h8); the wider
   lip-jet profile B / h 0.75 beat Bickley's 0.4; an aim of exactly 0 never sounds without noise
   (nothing breaks the symmetry: a real breath's turbulence does).
6. **The breath's turbulence** (noise on the jet's position, ``JetControls.turbulence``; its
   low-pass now `jet.TURB_HZ`, default 5 kHz as before): 0.01 b already throws the low notes
   off (the noise seeds their barely stable upper resonances), and cells chosen just short of
   overblowing tip to the octave at 0.002. The second octave takes 0.005 and its noise floor
   lands on Iowa's. So the search runs **with** turbulence (0.003 b, 2.5 kHz), and its security
   (the share of a cell's grid neighbours that speak) includes surviving it.
7. **The per-note search** (`--search`; the oboe's slots): Fletcher's medians times p 0.8-1.5,
   W 0.85-1.2, W / h 4-10, y0 / h 0.1-0.4; a player settles on the cell that speaks within
   30 c, whose neighbours speak, closest to Iowa (h1-h8 rms + half the bands rms + 10 x (1 -
   security) + a level term), then the lip coverage (the uncovered window's radius, 0.8-1.1 x
   3.9 mm) tunes it. First run (`search_v1`, C4-C#6): **24 of 26 speak, 1.3 c rms, harmonics
   11.0 dB rms, bands 8.1 dB rms** (FL0: 25 of 43 at 10.6 c, bands 14.3); C4 and F4 lost by the
   coverage step (fixed: a fallback), levels uneven 1-93 mPa (fixed: the level term).
   Second run (`search_v2`: p to 1.5, W to 1.2, W / h to 10, the level term, the fallback):
   **26 of 26 speak (C4-C#6), 1.3 c rms, harmonics 7.6 dB rms, bands 7.1 dB rms** (E4 4.7 /
   3.2, F5 3.5 / 5.3; worst C4 12.8, D4 12.0); breath noise between the harmonics -34 to -57 dB
   re the total (Iowa -30 to -46). Levels at 1 m: 51-58 dB SPL at C4-D4 rising to 73 at C5,
   then **a 16 dB step down at D5** (56) where the second octave's vented fingerings start,
   back to 71 by B5. Most notes chose the grid's edges (p 1.5, W 1.2, W / h 10), the edges
   of Fletcher's measured ranges: the model wants a slightly faster, longer jet than his
   medians. `fl1_v2_vs_iowa_mf.wav` is the A/B to hear.
8. **The third octave** (`explore_third`: D6, E6, G6, A6, C7 at p 1-2.5, W 0.8-1.2, W / h
   4-10, EDGE_AVERAGE 0 / 1, breath noise on): D6 speaks (61 of 144 cells, best without the
   averaging), E6 partly (33), G6 3 cells 13-23 c sharp, A6 and C7 none. Above F6 the jet
   settles on a lower resonance of the cross fingering (0.6-0.8 f): a jet too slow for its
   note, while the shortest jets (W x 0.8) never sound. At W ~3.4 mm Fletcher's fixed 1.8 mm
   dead interval is half the jet: its scaling (with h, or with W) is the first thing to test.

9. **A passage** (the user: single notes are hard to judge): `scripts/flute_sarabande.py
   [--vibrato]` -> `reports/woodwind/flute/sarabande/` (README the listening guide): Bach's
   Sarabande (BWV 1013) bars 1-16 from the Mutopia edition (piece 1528, public domain;
   `cache/woodwind/sources/flute/scores/mutopia_1528/`), played as written on the searched
   embouchures (D6 from `search_d6`: +0.8 c) with a first sketch of FL2's player (a soft
   tongue, fingers in 12 ms, the embouchure gliding over 30 ms, Goff's tempo and breaths; a
   5 Hz +-10 % breath vibrato as an option), beside Scott Goff's recording of the same bars.
   103 of 103 notes speak within 40 c. **The level fault is the loudest thing in it**: D5 17 dB
   under C5, E5 15, F5 11 (Iowa: a smooth rise, C5 -27 / D5 -29 / E5 -26 dB, its files at one
   gain), and D6 jumps out (+20 over D5); the edge's averaging is not the cause (0 / 0.5 / 1:
   < 1 dB). The second register's weakness is the jet model's (FL0 saw it too): next to fix.
   **The user's verdict on v1:** "it definitely sounds like a flute"; the keys prominent (almost
   none in Goff's) and the high notes straining. The keys were acoustic clicks at every note
   change (1-3 ms, +21 to +55 dB over the note's 6-16 kHz), three causes found by elimination
   (fingers slower / tongue off / glide / coverage fixed / no turbulence, `clicks.py`-style
   probes): the pad's seat (the curtain's Bernoulli loss alone stops the hole's air within a
   sample), the jet's delay read at today's speed (a tongue's drop jumps the read through the
   history) and the tongue's step. Fixed by two opt-in options in `jet.py`, defaults FL0's:
   **`PAD_GAP_VISCOUS`** (the gap's plane-Poiseuille resistance 12 mu l / (2 pi b lift^3), l the
   chimney rim's 1 mm) and **`CONVECTION = "launch"`** (each perturbation carried at the speed
   it met: int GAMMA Uj dt = W_active; identical at a steady breath), plus the tongue closing
   over 4 ms in the player: the passage's note changes median +16.1 -> +4.5 dB, 53 -> 0 over
   +15 dB (`bars1-16_v2*.wav`). One left: a slurred trill note (+25 dB, a pad opening in 75 ms).
   The straining is measured: C6 / D6 reach 70 % of their level in ~92 ms and wobble 16 %
   (C4-B4 30 ms, C5-F#5 57, G5-B5 43; real flutes ~20-40 ms): the search scores held notes
   only. Next: the search with each cell's speed of speech and steadiness in its cost (the
   oboe's attack-settling search), with the two options on.
   **The user: "much much better", fold the fixes into the main flute** (the clicky render
   deleted). `jet.py`'s defaults are FL1's since: TAU_JITTER 0, EDGE_AVERAGE 1, B_OVER_H 0.75,
   TURB_HZ 2.5 kHz, CONVECTION "launch", PAD_GAP_VISCOUS on (FL0's values in their comments).
10. **The D5 level step was the listening point, not the flute.** Inside, D5 oscillates as
   strongly as C#5 (the window's flow within 0.4 dB, the bore's pressure 1 dB; the tube's
   minima match UNSW's measured flute within 0.3-2.3 dB, the second register's only 3-5 dB
   shallower in both). 'radiated' summed the window's, holes' and foot's monopoles 1 m abeam
   the flute's middle, where a nearly closed flute's balanced sources cancel for some modes.
   The level curve C4-D6 from other points (shape vs Iowa mf, each mean removed): abeam the
   middle 5.0 dB rms (C#5 -> D5 -16.4 dB), abeam the embouchure 2.8, 45 deg toward the head
   2.3 (C#5 -> D5 +0.1, C4 -> C6 +14.0), 45 deg toward the foot 2.4, the power average over all
   directions 2.0 (Iowa: -0.7, +14.1). **'radiated' is now heard 1 m from the middle at 45 deg
   toward the head** (`jet.LISTEN_R_M`, `LISTEN_DEG`; Iowa's mic position is not stated);
   `simulate(..., observers=[(x, y), ...])` gives any other points, `jet.radiate` the sum.
11. **Search v3** (`search_v3`, C4-D6, on the new defaults and listening point): each cell's
   breath rises in 12 ms (the passage's tongue), its speech measured (the fundamental to 70 % of
   its held level) and its wobble (sd / mean there); cost + 0.1 per period beyond 25 periods
   (Grobben's 20-25 for a staccato) + 50 x wobble beyond 2 %. From silence v2's cells spoke in
   130-210 ms (G4 51 periods, D5 123): ~3x Grobben's; C4's v2 cell lost its register with the
   12 ms rise.
12. **Tone: "er" against Goff's open "O"** (the user, on the even-level passage: "a bit
   synthetic", "a slight english horn nasally tone"; and: don't chase an anomaly). The passage
   against Goff's same bars: ours h2 +1.7 dB re h1 in E4-B4 (Goff -26), +5 dB more energy in the
   1 kHz octave and +6-8 above 4 kHz. The direction-averaged model is no darker (E4-B4 h2 +0.3).
   **A survey of every reference held** (`flute_embouchure.reference_set`), E4-B4 h2 / h3 / h4
   re h1: Iowa mf 0 / -3 / -15, Philharmonia mf -2 / -3 / -12, Syrinx (Bassingthwaite) -5 / -12 /
   -14, TinySOL mf -10 / -8 / -18, good-sounds -13 / -15 / -16; **Goff's Sarabande -26 / -19 / -30
   = the pianissimo sets' colour** (Philharmonia pp -26 / -24 / -27, TinySOL pp -23 / -19 / -28,
   Iowa pp -10 / -17 / -29): a soft, dark Sarabande, not an anomaly. Iowa, FL1's only target,
   was the brightest of the five mf sets, and the model's low register came out brighter still.
   So the tone's target is now **the median of the sets per note** (`consensus("mf" | "pp" |
   "ff")`, cached `embouchure/consensus_<dyn>.json`; mf E4-B4 h2 -3.7, h3 -7.3, h4 -13.3; pp -20 /
   -18 / -27, Goff's): `--rescore search_v3 --target consensus-mf` (v3's cells chosen again) and
   a soft grid (`--grid pp`: p 0.45-1.0 x the medians, Fletcher's two soft-playing strategies)
   against `consensus-pp` for a p Sarabande in Goff's colour; the passage takes
   `bars1-16[_p][_vibrato]` (`flute_sarabande.py --emb NAME --tag _p`).
   **Search v3 and its mf re-score** (`search_v3`, `search_v3_mf`): 27 of 27 C4-D6 in register,
   3.0 c rms, h1-h8 8.9 / bands 9.7 dB rms against the mf consensus; from silence the notes
   speak in 74-265 ms (median 120: 40-95 periods against Grobben's 20-25) and nearly every note
   chose the grid's corner (p 1.5, W 1.2, W / h 10 or 4: the edges of Fletcher's ranges), so the
   player's settings can't make the model speak faster: a missing mechanism (the candidate: the
   jet front's arrival at the edge, a sharp kick that rings the tube at once; in the model the
   jet's flux is at the edge from the first sample). In the passage (where notes inherit the
   last one's oscillation) C6 / D6 speak in ~51 ms (v2's cells 92) with 1.4 % wobble (16 %).
   The tone still has the wrong shape: h3-h5 5-10 dB weak against the consensus (E4-B4 ours h2
   -0.7 / h3 -12.9 / h4 -18.1 / h5 -27.9 against -3.7 / -7.3 / -13.3 / -18.1; C5-F5 h2 -15 against
   -7), a hollow middle beyond the grid's reach.
   **The soft search** (`search_pp`, `--grid pp --target consensus-pp`, C4-D6): 27 of 27 in
   register, 4.8 c rms, h1-h8 6.1 / bands 6.6 dB rms against the pp consensus (the best tone
   match so far); nearly all at p 1.0 (the soft grid's top) and W 1.2. Its passage
   (`bars1-16_p*`): C5-F5 h2 / h3 -22.5 / -22.7 (Goff -22.2 / -22.9), E4-B4 -16.5 / -13.5 (Goff
   -25.9 / -16.6), the 1 kHz octave +1.8 dB over Goff (mf +4.9); 103 of 103 in tune; but the top
   strains again (G5-B5 76 ms, 9 % wobble; C6 / D6 101 ms, 26 %; D6 8 dB under C6).

**Where FL1 stands (end of the second session):** the base tone C4-C#6 is searched and in
tune, the hiss is gone by a physical change (the edge's averaging in place of jitter), not a
fitted filter (open decision 1 not needed yet). Open: the third octave (D6 up; the dead
interval), the D5 level step, the second octave's weak upper harmonics, the search's grid
edges, and freezing the embouchures into `config/woodwind/flute.json` with
`flute.main_embouchure()` (as the oboe's) once the user has heard v2. The user listens to
`reports/woodwind/flute/fl1_v2_vs_iowa_mf.wav`.

## The mouth, the lips and the aim (the user's question, 2026-12-01)

What the model has and doesn't:
- **The aim** (where the jet meets the edge, y0) is in, fixed at 0.1 h: it sets the even
  harmonics and the jet's effective gain. To become a per-note control fitted to Iowa (FL1).
- **The jet's angle**: its geometric effects are y0 and the jet length W (both controls). An
  explicit angle (the jet striking at 60-75 deg: Hurtado et al.'s robot, Onogi et al. 2021) and
  how much of the hole the lips cover (Fabre et al. 2019: beta / pi 0.22-0.34; the window's
  radius and the face's load here) would join them in FL1 / FL4.
- **The lips' shape** sets the jet's profile: Bickley (b = 2h / 5) now; de la Cuadra saw a
  sharper lip-jet profile (top-hat: b = 3h / 4 by the same momentum argument, unverified) and
  his spread psi widens it toward the edge. The profile sets how hard the drive switches: the
  physical lever on the hiss and the brightness (FL1).
- **The mouth cavity / vocal tract** is not in: Auvray et al. 2016 (arXiv:1601.05545) couple
  the mouth's pressure fluctuations to the jet as a varicose term; the clarinet's `tract.py`
  (Fritz & Wolfe 2005) could provide the airway (FL4).

## Milestones

- **FL0, done:** sources, the measured instrument, the tube checked against its impedance, the
  jet running, the median player, the survey and the first A/B.
- **FL1, the base tone and the embouchure per note** (next): a search per note and dynamic over
  the player's controls (pressure, W, h, the aim y0, the lips' profile psi, the coverage) for
  the regime that speaks securely, in tune and closest to Iowa's harmonics and bands (the
  oboe's slots, `oboe.most_secure`); the jitter and the profile traded against the hiss (where
  the replica can't match, relax: a jet filter or the turbulence's spectrum fitted on Iowa,
  labelled `design: fitted`); the second octave's level; the third octave (its cross
  fingerings, W ~ 4 mm, Fletcher's ff pressures); the breath noise's level against Iowa's.
- **FL2, the player:** `perform` on the keywork (`flute.keywork()`, `air.hole_heights`), the
  fingers' timing from Almeida et al.'s Table I (presses ~10 ms, releases ~16 ms, the thumb and
  D# stiffer), the tongue as the breath's rise (Ernoult: 8-15 ms 10-90 %; the jet's start
  transient, de la Cuadra's rho L dUj / dt), slurs moving W and p with the fingers, the
  release; transitions measured against the Philharmonia "phrase" files and Almeida's
  intermediate fingerings (F6 / F#6's safe path).
- **FL3, dynamics and vibrato:** Fletcher's two players' strategies (pressure ~x2 pp->ff, or
  constant pressure with the lips' area), Iowa / TinySOL pp-ff tone and level; vibrato ~5 Hz,
  ~10 % of the pressure (Fletcher), mostly amplitude modulation of the upper partials.
- **FL4, the mouth:** the vocal tract (Auvray 2016), the lips' profile and the jet's angle as
  controls.
- **FL5, articulations and techniques:** staccato / double and triple tonguing, flutter
  tonguing (a 25-30 Hz trill on the jet), harmonics (higher resonances on low fingerings),
  whistle tones (the aeolian regimes, now at their real low pressure), multiphonics (UNSW's
  measured fingerings), the jet whistle, pizzicato / tongue ram (the hole sealed: a closed
  pipe), key clicks, glissandi by rolling and by half-holing the open holes' rings, timbral
  trills, singing while playing.
- **FL6:** the B foot and gizmo; pieces (Syrinx, the Bach Partita: references in Commons);
  live in Rust once the sound is settled.

## Open decisions (the user's)

1. **How far to relax for the tone:** the hiss / regime trade-off may need a fitted jet filter
   or turbulence spectrum (non-replica values, labelled) if the physical levers (aim, profile,
   lip area) can't reach Iowa's bands.
2. **The order of FL2-FL5** after the base tone (the user asked for "all the articulations").
3. **The reference player:** Iowa (one anechoic flautist) for the tone; Philharmonia for
   articulations (rooms, not anechoic).
