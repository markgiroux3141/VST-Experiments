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
13. **The jet front's arrival** (third session; `jet.FRONT`, `scripts/flute_attack.py` ->
   `reports/woodwind/flute/attack/`). The sources: Fabre et al. 1992 (before the jet reaches the
   labium it is a volume source; once it does, a few ms of jet growth, then the pipe rises over
   ~T Q), Ernoult's thesis 2016 (ch. 3: recorder players' delay 4-7 periods, then ~12 periods
   10-90 %, a linear gain of x1.1-2.0 per period; ch. 4: in hard attacks the initial energy comes
   before the jet's arrival, Verge's volume source p_jet; s. 7.3.1, Fig. 7.9: in the jet-drive
   model the main initiator is the discontinuity when the jet reaches the edge, sharpest with
   "Uj = 0 before the impact"), Castellengo 2004 (mouth tones in fast transients). In FL1's model
   the jet's flux was at the edge from the first sample (Ernoult's eq. 7.10 p_Uj, "non-physical"
   before the arrival), so a note grew from the breath's noise: its fundamental sat 48-64 dB
   under its held level 1.5 periods in. **Built:** a starting jet's head advances at
   `FRONT_SPEED` 0.5 Uj (provisional; Ernoult's bounds eqs 4.2-4.3) while the fluid behind it,
   at Uj, piles into it, so nothing reaches the edge until the head does; then the flux into the
   tube is Verge's Q_in / H = b Uj (1 - tanh((eta - y0) / b)) (its mean included: eta is outward
   by de la Cuadra's receptivity, so the model's tanh term was the outward flux's part and
   JET_SIGN -1 its physical sign) times the head's passage over `FRONT_HEAD_H` 2 h (smoothstep;
   provisional). Off, `simulate` is FL1's bit for bit; `tests/test_flute.py`'s front test.
   **On the v3 cells (single notes from silence, 12 ms breath rise):** the seed rises 20-28 dB
   (-30 to -41 dB re held), speech 77 -> 51 periods median (C5 38 -> 24, C6 91 -> 71), tone,
   pitch and register unchanged, the attack's 6-16 kHz +1.6 dB over the held note's (median).
   The head's speed hardly matters (0.3-1.0 Uj: 44-48 periods); its width sets the chiff (0.5 h:
   +17 dB, a click; 2 h: +1.6; 6 h: +0.9). Without the mean only half the seed (front_nomean).
   **What is left is the growth, not the seed:** after the kick the fundamental climbs only
   0.4-1 dB per period (x1.05-1.12; Ernoult's recorders x1.1-2.0). In the linear regime the drive
   b Uj tanh(eta / b) -> Uj eta with eta ~ (h / Uj) exp(alpha_i W) v, so the jet's speed (the
   pressure) cancels: the margin is set by h, W and the jet's spatial growth alpha_i. One at a
   time (`front_*` variants): ALPHA_I_H 0.4 (Terrien's thesis eq. 1.4; the literature's
   0.2-0.6) brings C4-C5 to 15-18 periods; half of Dickens's embouchure resistance as much but
   +9 to +15 c (it was fitted to the measured impedance: not free); no edge averaging, a 1 mm
   dead interval or a vena contracta of 0.8 a little, and each costs pitch or C4's register.
   On the mf search grid with the front (`explore_front_alpha`, C4 / G4 / C5 / G5 / C6, the cells
   a search would choose): at 0.3, 24-30 periods at C4-C5 but G5 60, C6 75; at 0.4, 13.6-16 at
   C4-C5, G5 35, C6 43.5, and the top's tone much nearer the reference median (G5 h1-h8 / bands
   15.1 / 12.8 -> 4.7 / 6.3 dB rms, C6 11.1 / 13.7 -> 7.5 / 3.2). De la Cuadra measured alpha_i h
   on lip-like jets (thesis Fig. 2.14: 0.17-0.36 over fh / Uj 0.05-1.1; Fig. 2.17, three flue
   exits: rising from 0.2 at 0.05 to ~0.5 at 0.45-0.75; Fig. 2.18, at 108-228 Hz: 0.3-0.5 over
   the excitation's level), "in agreement with Nolle and Mattingly & Criminale": 0.4 is inside
   his measurements, 0.3 near their low end; the flute's fundamental (fh / Uj ~ 0.01-0.03) lies
   below his plotted range (read from the figures, rendered in the session). ALPHA_I_H is a
   global constant, so both are searched (v4: the front; v4a: the front and 0.4) for the user
   to choose by ear.
   **The searches** (`search_v4[_pp]`, `search_v4a[_pp]`, C4-D6, `flute_embouchure.py --set
   ALPHA_I_H=0.4`): all four speak 27 of 27 in tune (2.0-5.1 c rms); single notes' speech median
   v4 80 / 108 ms (mf / pp), v4a 54 / 71; tone v4a 5.3 / 5.7 dB (mf, h1-h8 / bands), v4 8.9 / 9.6.
   **In the passage** (`scripts/flute_passage_check.py`) the front alone did nothing: the tongue
   took the breath only to `TONGUE_FLOOR` 0.15, so the jet never stopped and the kick came at the
   four phrase starts only (v4's p take: G5-B5 73 ms, C6-D6 80 ms / 33 % wobble, as before).
   v4a sped every register up (p: G5-B5 52 ms, C6-D6 53 ms / 0.9 %) but **sounds the octave
   below** under 16 of the 69 notes from D5 (f / 2 at -5 to -8 dB re the note; the old takes
   ~-72 dB): all on tongued notes, where the tongue's dip lets the faster-growing first register
   take hold. A full stop (floor 0) didn't stop the jet either: it coasts on the lips' channel
   (Uj ~ 1 / t, 0.5 m/s after 10 ms) and its restart clicked (+33 to +42 dB at 6-16 kHz at every
   note change: the fast new air overtakes the slow, so the delayed deflection sweeps its
   history in a few samples). **`jet.CHANNEL_STOP`** (opt-in, off = as before; provisional: a
   "d" seals the airway): zero mouth pressure is zero flow, so the head leaves the lips again
   when the tongue opens and every tongued note gets the kick, without the click
   (`tests/test_flute.py`'s sealing-tongue test). `flute_sarabande.py --tongue-floor F --set
   K=V`. With floor 0 and the stop (`_stop` takes): v4a mf C4-D6 23 / 29 / 26 / 38 ms, wobble
   0.1 %, 101 of 103 in tune (2 with the octave below), bursts median +3.5 dB, none over +15;
   v4a p 28 / 46 / 37 / 36 ms but still 10 notes with the octave below; v4 103 of 103 clean, p's
   top 62 / 64 ms, C6-D6 wobble 26 %. Open: the searches play notes from silence, so they can't
   see the octave below (a note started while the tube still rings the one before); a search
   whose cost includes that start is the next step if the user prefers v4a's speed.
14. **The tongued notes' click** (2026-12-02, the user: "the clicking sound is back" in both
   `_stop` takes). The 30 ms burst measure had averaged it away; at 1 ms over 2 kHz the `_stop`
   takes had 38 (A, p) clicks over +15 dB where the old take and Goff have none. Found by a
   tongue stop on one note (radiated read at the source's time, 1 m earlier): the head's
   arrival stepped the flux b Uj into the tube over FRONT_HEAD_H 2 h, ~0.3 ms (+25-30 dB re the
   note's 2-16 kHz over 1 ms); the instant stop from a coasting jet added +13-20 dB. Fixed:
   **`FRONT_HEAD_H` 8** (the arrival +2-5 dB; speech after a tongue unchanged, G4 33 ms; 16 and
   more changed G5's held note, -12 to -37 dB of its highs), the closing tongue throttles Uj
   to sqrt(2 pm / rho), and a restarted jet's launch time never reaches back past its restart
   (a jump across the stop; it didn't click by itself, kept as the right physics). Re-rendered
   (`_h8` takes, the `_stop` ones deleted): clicks over +15 dB A p 1, B p 0, both mf 0; speech,
   tuning and wobble within a few ms of the `_stop` takes; B's octave below 8 p / 2 mf notes.
   From silence (`flute_attack.py` `stop_h8`): medians 56 -> 57 periods (v4 pp), 40 -> 42 (v4a
   pp), but v4a pp's G5 86 -> 291 periods (the searches ran at 2 h; a re-search at 8 is owed
   with the A / B choice).

**Where FL1 stands (end of the second session):** the base tone C4-C#6 is searched and in
tune, the hiss is gone by a physical change (the edge's averaging in place of jitter), not a
fitted filter (open decision 1 not needed yet). Open: the third octave (D6 up; the dead
interval), the D5 level step, the second octave's weak upper harmonics, the search's grid
edges, and freezing the embouchures into `config/woodwind/flute.json` with
`flute.main_embouchure()` (as the oboe's) once the user has heard v2. The user listens to
`reports/woodwind/flute/fl1_v2_vs_iowa_mf.wav`.

**The flute since 2026-12-02 (the user's choice, "B"):** `jet.FRONT`, `jet.CHANNEL_STOP` on and
`jet.ALPHA_I_H` 0.4 by default (`flute_embouchure.GLOBAL` the same), the Sarabande on
`search_v4a` (mf) / `search_v4a_pp` (`--emb search_v4a_pp --tag _p`) with a sealing tongue
(`TONGUE_FLOOR` 0); the defaults reproduce the chosen takes bit for bit; the other takes are
deleted. Heard (the user): one high note louder and harsher than the rest, bar 14's D6 (+8 dB
in mf, C6 +7: the search chose 1.5 x Fletcher's pressure for C6 / D6, 0.8 for B5 / A5; nothing
ties a note's breath to its neighbours'), and the whole "a bit artificial ... how uniform the
notes are" (no player yet). Both go to FL2.

## FL2: the measured player (started 2026-12-02)

The user: the flute sounds artificial beside the clarinet and oboe because every note is played
alike; build a player, measured or copied from Goff, "as long as what we learn can be applied
generally to any arbitrary piece we might compose". Chosen: **general rules, measured amounts**.
What the Sarabande's player varied (nothing): timing from the score at Goff's tempo (his breaths
and closing broadening only), each note at its searched cell's pressure, one tongue (10 ms seal,
12 ms rise), every finger in 12 ms, no vibrato. The clarinet / oboe players have a phrase arc per
bar, hairpins, beat accents, a tempo map, the score's articulation and the fingers' bias /
jitter / speed spread (`air.FINGER_*`).

Layers (the orchestration plan's split: score -> instrument-neutral interpretation -> the
instrument's player):
1. **The score** (`varimu/performance/score.py`): notes with bar, beat, duration, marks (slur,
   tie, trill, prall, fermata, breath), repeats; first reader a LilyPond subset (the Mutopia
   files), later SCORES_PLAN.md's MusicXML reader.
2. **The interpretation** (`varimu/performance/rules.py`, instrument-neutral): rules from
   performance research that read structure only, each with an amount k: the phrase arch in
   tempo and level over a hierarchy of phrases (Todd 1992; Friberg's KTH rule system,
   Friberg, Bresin & Sundberg 2006, "Overview of the KTH rule system for musical performance",
   Adv. Cogn. Psych. 2), high-loud, melodic charge, duration contrast, the metrical accent,
   punctuation (micropauses at melodic boundaries), the final ritard (Friberg & Sundberg 1999),
   and what is left over as variation (timing and level noise, 1/f-like: a motor-timing model,
   its amount measured). Output per note: onset, length (articulation), dynamic (velocity),
   vibrato amount.
3. **The flute's player** (`varimu/woodwind/flute_player.py`): velocity -> breath and
   embouchure (blending the pp / mf cells, the oboe's pattern; neighbours on one breath curve,
   so no note jumps out), vibrato (rate / depth / onset measured), the tongue's hold and rise
   and the fingers' timing per note with measured spreads.

Measurement (`scripts/flute_performance_measure.py`): Goff's whole BWV 1013 (four movements,
~9 min, Commons; the Mutopia score `cache/woodwind/sources/flute/scores/mutopia_1528/`) aligned
note by note to the score (repeats as played found by the alignment); per note the onset's
deviation from a smooth tempo, the level (dB re the phrase), the articulation gap, the vibrato.
The rules' amounts are fitted on three movements and checked on the fourth; Goff's Andersen
etude and Bassingthwaite's Syrinx (another player) check generality once their scores are in.
The fitted player is not Goff's take: it reads any score. Done when: the Sarabande and a piece
the model has never seen are rendered by the player, and the per-note deviation statistics
(tempo, level, articulation) sit within the measured performances' ranges.

**Status (2026-12-02, first version built; the user listens):**
- `varimu/performance/` (outside the render cache key):
  - `score.py`: the LilyPond subset reader. All four BWV 1013 movements equal Mutopia's own MIDI
    note for note and onset for onset (the Allemande's MIDI plays both endings).
  - `align.py`: YIN vectorized by FFT, then a minimum-length left-to-right path through the
    notes, the repeats as played picked by cost per frame, onsets refined at the tongue's dip
    and the pitch's crossing. Checked on the model's own Sarabande, whose onsets are known:
    7-9 ms rms dry, 7-26 ms through the plate, intervals 3.4-11.5 %. Ornaments are left out
    (a trill starts on the upper note).
  - `analysis.py`: breaths, tempo, phrase arches, note timing, level, vibrato.
  - `rules.py`: the interpretation; `STYLES` slow / fast and `style_for(tempo)`.
- `varimu/woodwind/flute_player.py`: the controls. A dynamic is blown as breath and lip opening
  together, because the model's level follows each as only ~0.45 of its change in dB. The
  fingers each get a lateness, jitter and a speed spread; the tongue varies ±25 %. The vibrato's
  breath swing is calibrated to Goff's depth, since Fletcher's ±10 % gives the model only 2.1 c.
- `scripts/flute_performance_measure.py` -> `reports/woodwind/flute/performance/` (per movement
  and `summary.json`), `scripts/flute_play.py` -> `reports/woodwind/flute/player/` (README the
  listening guide), `tests/test_performance.py`.

Goff, per movement:

| | Allemande | Corrente | Sarabande | Bourrée |
|---|---|---|---|---|
| repeats | one | the first half's | none | none |
| seconds per quarter | 0.61 | 0.53 | 0.82 | 0.54 |
| phrase ends slower than middles | 1 % | 9 % | 28 % | -5 % |
| note timing (robust) | 13 % | 14 % | 15 % | 16 % |
| breaths, playing between them (median) | 4.0 s | 5.9 s | 8.2 s | 5.7 s |
| breath taken | 0.18 s | 0.38 s | 0.64 s | 0.22 s |
| phrase middle louder than ends | 0.6 dB | 0.5 dB | 3.2 dB | 1.7 dB |
| vibrato | 6.1 Hz, 11 c | 7.1 Hz, 11 c | 5.7 Hz, 8 c | 7.0 Hz, 9 c |

The breath planner (Cambouropoulos-style boundaries plus dynamic programming on the phrase
length) finds 5 of Goff's 7 clear breaths in the Sarabande, about half in the Allemande and
Corrente, and 0-2 of 4 in the Bourrée (the weights PHRASE_WEIGHT / BREATH_COST /
STRENGTH_WEIGHT 4 / 1 / 0.5, provisional).

Renders measured the same way:
- **Sarabande, whole:** arch 15 % (Goff 28), final 28 % (22), timing 14.0 % (15.4), breaths 10
  (10), level arch 2.7 dB (3.2), vibrato 6.3 c / 5.5 Hz (8.0 / 5.7), 135 s (131).
- **Bars 1-16:** arch 25 % against Goff's 13.5: his first half is straighter than his second.
  Bar 14's D6 is +0.9 dB against its neighbours (the uniform take +3.6), 102 of 103 in tune, no
  octave below (the uniform mf take 2).
- **Bourrée (held out):** tempo and timing match. Goff presses forward into its phrase ends
  (-5 %) where the rules slow (+4 %), so the rules need the piece's character, not just its
  tempo. It breathes 15 times against his ~10.

Open:
- the level range, about half Goff's (the model's jet saturates; FL3);
- character (dance against song) as an input to the rules;
- the first half against the second (one rule per piece);
- the measurement's reverberant floor;
- Andersen's etude and Syrinx need their scores in to test a second player;
- the third octave (the Allemande and Corrente go above D6).

The Sarabande script `flute_sarabande.py` stays the uniform player's reference.

**After the user's listening (2026-12-02):** "sounding really good" with the variation, but the
higher notes "a little hard ... almost oboe like". Two causes:
1. **Octave-below notes made by the player** (the Sarabande's G#5 / A5 at 75.6 s): soft phrase ends
   drop the breath to 0.8 x with the lips at 0.7, under what holds a second-octave note over the note
   before. Fixed by register floors.
   - `scripts/flute_register_floor.py` -> `reports/woodwind/flute/player/register_floor.json`: each of
     D5-D6 after the same fingering an octave down, a step either side and a fourth below, with the
     player's tongue and vibrato, over 7 breaths x 4 lip openings.
   - `flute_player.note_scales`: 10 % over the floor (`FLOOR_MARGIN`); where no breath holds, the lips
     open (E5, F5, G5, C6, C#6 at 0.7; C#6 needs 1.0).
   - The Sarabande now plays 301 of 301 notes in tune, none an octave low.
   - The Bourree: 404 of 412, 7 still an octave low (short notes, 0.14-0.3 s, in fast lines, blown
     over their floors): floors measured on the style's short notes are owed.
   - The cells for C5-D6 are now `search_v5` (the aim to 1.0 h, the current jet constants; it chose
     aims 0.2-0.4, as v4a did); below them `search_v4a`.
2. **The second octave's octave harmonic is weak**: h2 7-18 dB under the reference median (D5 -16
   against +2.3, G5-B5 -24 against -17.5, C6 -30 against -18), with h3-h6 at the reference, so the
   odd harmonics lead (a reed's balance).
   - `scripts/flute_h2_study.py` (D5 / G5 / C6 over aim, breath, lip-jet profile and edge averaging):
     the aim is the lever (0.7-1.0 h adds 6-11 dB), best with `B_OVER_H` 1.0 and 1.7-2.2 x breath
     (D5 -2, G5 -12..-15, C6 -22 dB).
   - The aim alone costs speech (200-380 ms), so `search_v5` didn't take it. The wider jet is a
     constant for the whole flute: a full re-search (~2 h in Python).
   - Next: port `jet.simulate` to Rust (circuitsim, the phono / nickel pattern, the Python as the
     reference), then that search, then the Sarabande again.

**The jet's loop in Rust (2026-12-02, the user: heavy experiments to Rust):** `crates/circuitsim/src/flute.rs`
(`flute_run`) runs `jet.simulate`'s time loop; Python still builds the grid, the constants, the
noise and the radiation, and the lift-dependent hole constants as a table of the lift states that
occur plus an index per sample (identical values; less memory in both engines). `jet.simulate(...,
engine="rust")` is the default (`jet.ENGINE`), `"python"` the reference; `tests/test_flute_rust.py`:
every output within 1e-9 of the reference on a held note and a tongued phrase with finger moves and
restarted jets. A held second of sound: 0.24 s in all (the loop 0.15 s), Python 6.5 s, ~27x.

**The tone round (2026-12-02, on the Rust engine; the user: "nasal reed like ( sometimes almost synth
sound)", "get our instrument sounding soft like a real flute").** The searches now take ~4 min
(9720 cells; Python ~50 min for 3600):
- `search_v6` / `v6w` / `v6x`: the aim to 1.0 h and the breath to 2.2 x, lip-jet profile 0.75 / 1.0 /
  1.3. 27 of 27 speak, but D5-D6's h2-h6 stays ~6 dB rms off the reference: equal harmonic weights
  let a weak h2 ride under h6-h8. `flute_embouchure.HARM_WEIGHTS` "resolved" (h1-h5 full, h6-h8 a
  quarter: the harmonics the ear resolves set the colour); `--rescore` -> `search_v7x`, the low
  register 5.3 -> 3.8 dB, second-octave h3 on the reference, speech 37 ms.
- **The noise between the harmonics** was the bigger miss: 6-22 dB under the reference median (1.5-4
  kHz the worst), a too-clean tone. New `jet.JET_NOISE` (the turbulent jet's own flux noise at the
  edge, x b Uj, coloured by two poles at 700 Hz: one pole overshot 4-16 kHz by 14-19 dB; design:
  fitted, `scripts/flute_breath_noise.py`), pulsed with the jet's crossing (`JET_NOISE_PULSED`:
  sech^2 of its place, Chafe 1990: a stationary noise beside a periodic tone is a synthesizer's
  breath patch).
- **The jet clipped like a square wave:** the linear deflection swings 2.2-3.5 b past the edge
  (tanh(3) = 0.995). `jet.ETA_SAT` 1.5 (the deflection saturates at 1.5 b, as a real jet's lateral
  excursion does when it rolls up; `scripts/flute_jet_shape.py`): the low register's h2-h6 2.6 ->
  1.4 dB rms, the second octave unchanged.
- **Defaults now (folded in):** `B_OVER_H` 1.3, `JET_NOISE` 0.06 / 700 Hz / 2 poles / pulsed,
  `ETA_SAT` 1.5; the cells `search_v8` (all of that, resolved weights: 27 of 27, 1.96 c rms; noise
  low +1..+2 dB, high -2..-8 re the reference, was -5..-22); the player's breath follows the cells'
  breaths smoothed over +-2 semitones (`flute_player.Cells.breath`, the range to 2.2 x), the
  register floors re-measured (2 min). Renders: the Sarabande 300 / 301 in tune, none an octave
  low; the Bourree 2 octave-low notes (was 5-7).
- **Still open, the second octave's octave harmonic:** h2 ~9 dB under the reference with h4-h6 3-5
  dB over it. Tried: the aim (a cost in speech), a wider profile (1.6-2.0 purifies, loses h2), an
  asymmetric window loss (`jet.ALPHA_VC_RATIO`, opt-in: 2.5 brings h2 to ~-2 dB but lifts h4-h6 3-4
  dB more). The remaining candidate (a peer session's reading, 2026-12-02): the jet is a flat-gain
  delay, the same exp(alpha_i wa / h) at every frequency, where a real jet's growth falls to zero a
  few kHz up (dispersive and band-limited; de la Cuadra's measured jet transfer): a frequency-
  dependent growth would low-pass the jet's own drive of the harmonics.

**After the tone round (the user, 2026-12-02):** "the tone is still a huge issue and it actually got
worse in a lot of places" (the playing "quite good"). The held-note metrics improved while the ear
heard worse: the metrics don't track the ear. `flute_play.py --tone b` renders the flute as before the
tone round (its floors `register_floor_b.json`; `player/sarabande_b_plate.wav`), `--tone now` the
defaults. Handed to Claude Fable 5.2 for discovery (`docs/fable/HANDOFF_FLUTE_TONE.md`; its write-up
`docs/fable/FLUTE_TONE_FABLE.md`).

## Status (2026-12-02): the measured jet growth adopted

**Diagnosis** (Claude Fable 5.2, `docs/fable/FLUTE_TONE_FABLE.md`): the soft notes' reedy, nasal
tone was the jet driven hardest on the soft notes. Its growth rate (ALPHA_I_H 0.4) was twice the
measured one (~0.2), and the player made soft notes by narrowing the lips, which pushed the jet
further past the edge.

**Adopted** (`docs/fable/HANDOFF_FLUTE_ADOPT.md` step 1, the user's approval of
`sarabande_ern_level2`): `jet.py`'s defaults are ALPHA_I_H 0.195 and DELTA_D_SCALE 2.25 (Ernoult
2016; de la Cuadra 2005 measured 0.20-0.25), B_OVER_H 0.75, ETA_SAT off, flux noise 0.008 at
1.5 kHz, turbulence 0.0005 b. Its cells, register floors and constants are frozen in
`config/woodwind/flute.json` (`scripts/flute_freeze.py`, `flute.main_flute()`). `flute_play.py`
plays it bit for bit. The "now" / "b" profiles are gone (the user: the new one is "superior in
every way").

**Step 2:** the measures are the flute's own now: `varimu/woodwind/flute_tone.py`, `flute_lab.py`,
`scripts/flute_notes.py` (the summary below; `flute_passage_check.py` folded in), `flute_tone_survey.py`,
`flute_levers.py`, `flute_rise_times.py` -> `reports/woodwind/flute/tone/`. The main Sarabande:

| | above 3 kHz per register | level / octave | brightness / level | level sd | tuning sd | octave below |
|---|---|---|---|---|---|---|
| Goff | -54 / -48 / -46 / -36 | -0.7 | -0.01 | 3.2 | 9.8 | (room) |
| main | -46 / -48 / -50 / -43 | +5.9 | +0.60 | 1.2 | 6.3 | 14 of 301 |
| v9 blend (not adopted) | -44 / -43 / -43 / -31 | +12.4 | +0.62 | 2.0 | 8.7 | 27 |
| v9 pp (not adopted) | -46 / -46 / -45 / -31 | +10.7 | +0.66 | 1.3 | 10.9 | 51 |

The lever test (`tests/test_flute_tone.py`): G4 and D5's +4 dB are brighter than their -4 dB. A5's
is not (soft 6.7 dB brighter: at -4 dB the lips narrow to 0.7 x and the jet swings to 1.12 b),
an expected failure owed to the player.

**Step 3, built and not adopted:** `scripts/flute_search.py` scores every cell of a wider grid
(breath 0.6-2.2, W / h 3-10) as the second note of two-note phrases played by the player (after a
fourth below; D5 and up also after the octave below), on harmonics to 16 kHz, the five noise
bands, a level line (80 mPa at C5, +4 dB per octave, mf +6 dB), a hiss term, and speech by
dynamic (free to 50 periods at pp, 30 at mf). Rows: `embouchure/search_v9_rows.json`, choices
`search_v9_pp` / `_mf`. **The finding:** from F5 up, the quiet thin cells that hold their register
are 10-18 dB duller above 3 kHz than real pp flutes; only thick, loud cells reach the reference's
brightness, so the chooser takes them and the line rises 10-12 dB per octave. On the measured
growth this jet can't make a quiet, bright high note: that is step 6's lever (the jet's drive),
which waits on the user's ear (`sarabande_ern_width`). Its options then: choose the high register
on the drive axis, or give the level line more weight there and accept a duller top.

**Step 4, built:** `flute_player.Blend` (a dynamic blends two cell sets: breath, jet length, lip
opening in log, aim, coverage; each end tuned at its own breath), `flute_play.py --blend SOFT LOUD
[--base]`, a piece's base dynamic (`PIECE_BASE`: the Sarabande 0.35, the Bourrée 0.7). It waits for
a soft / loud pair better than the approved cells. The Python loop's `cosh` overflow is fixed.

**Step 6, adopted (2026-12-02; the user preferred `sarabande_ern_width` to the approved take):**
- the engine: `JetControls.drive`, a per-sample scale on the jet's source (`dp_src`) in both loops
  (Rust's 11th per-sample column); default ones, the old renders bit for bit; a constant x plays as
  DELTA_D_SCALE x x (`tests/test_flute_rust.py`);
- the player (`flute_player.Drive`, the main flute's lever in `flute_play.py`): the cells' breath
  and lips stay; each note's drive is solved from a level line (C5 at drive 1.2, +5 dB per octave,
  the interpretation's dynamic x 1.5) through its measured level against the drive (frozen in
  `config/woodwind/flute.json`'s `drive`, from `fable_flute_width.py --pitch-table`); the coverage
  holds the pitch (cents against the drive, cents per relative coverage). The prototype held one
  drive for all notes: +7.7 dB per octave. At 1.4 / +4 dB C4-E4 sat at the table's 2.8;
- the drive's excess over 1 follows the tongue's envelope through a 15 ms lag (`DRIVE_LAG_S`): at
  full drive from the release, the jet front's kick (linear in the drive) clicked at 8 tongued
  low notes 15-25 dB over their 6-16 kHz level.

| | above 3 kHz per register | level / octave | brightness / level | level sd | tuning sd | octave below | clicks > 15 dB |
|---|---|---|---|---|---|---|---|
| Sarabande, main (drive) | -45 / -47 / -48 / -40 | +4.9 | +0.99 | 1.9 | 4.2 | 8 of 301 | 0 |
| Sarabande, width prototype | -45 / -43 / -44 / -35 | +7.7 | +1.51 | 1.9 | 5.0 | 8 | 5 |
| Sarabande, approved take | -46 / -48 / -50 / -43 | +5.9 | +0.60 | 1.2 | 6.3 | 14 | 0 |
| Bourrée, main (drive) | -46 / -48 / -48 / -37 | +5.1 | +0.26 | 1.7 | 3.7 | 28 of 341 | 1 |
| Bourrée, approved take | -46 / -47 / -48 / -39 | +5.9 | -0.47 | 1.1 | 5.2 | 40 | 0 |

The loud-brighter guard (`tests/test_flute_tone.py`) now runs on the drive and passes on G4, D5
and A5 (A5 failed on the lips' scaling).

**The user (2026-12-02): the drive's `sarabande_plate.wav` is the best** (over the width prototype
and the approved take, whose passage renders were deleted).

**Open:** step 5 (the noise per dynamic, the vibrato's
per-harmonic swing); the search on the drive axis (step 3's dull quiet top, now that the dynamic
is the drive); the Bourrée's 28 faint octaves below; note endings (below). **The first three were
taken up the same evening: "The drive search" below; its candidate is the main flute since.**

**Note endings (the user, 2026-12-02, for later):** "the notes stop pretty abruptly". Flutists end
notes with the breath, not the tongue: at a breath or a phrase end the air tapers over ~50-200 ms
(a tongue stop is taught against, an effect only); inside a tongued line a note ends at the next
note's tongue, a soft "d" that barely stops the air. The model ends a phrase over 20 ms and seals
the tongue fully at every note: both are candidates (a taper before breaths and phrase ends, a
lighter tongue in legato lines), after the tone.

## The drive search, the noise's corner and the vibrato (2026-12-02, evening)

Step 6's open items, built in one session. **Adopted the same evening: the user preferred the
candidate to the main flute and to the noise alone.** `config/woodwind/flute.json` is the
candidate frozen (`scripts/flute_freeze.py --from reports/woodwind/flute/embouchure/flute_d1_cand.json`,
the default); `jet.JET_NOISE_STROUHAL` 32,000 and `flute_embouchure.GLOBAL`'s are defaults, and
`flute_player.VIB_BREATH` / `VIB_DRIVE` read the flute's split. `flute_play.py` renders it bit for
bit as the candidate takes; the old main takes and `_noise` were deleted. The previous main
flute's cells, floors and drive table are in git history (caf0a87).

**The Bourrée's faint octaves below are E5's** (21 of 28; 6 of the Sarabande's 8). Its cell speaks
in 162 ms at drive 1 (D5 185 ms), so a short E5 starts on the octave below. Goff's own Bourrée
flags 68 of 230 notes on the same measure (`sub_db` over -25 dB): a room's reverb of the note
before reads as an octave below, so the count over-reads. The audible case (held soft high notes,
"like an oboe") was fixed by the floors.

**The search on the drive axis** (`scripts/flute_drive_search.py`; rows ~2 h). The drive is a
grid axis (0.8 / 1.2 / 1.8 / 2.7). Each cell is played as the second note of two-note phrases (after
a fourth; D5 and up also after the octave below), with the octave below read over the note's first
0.2 s too. Each note's cell is chosen on the level line at three points: soft (line -4 dB, against
the pp reference), line, and loud (+4 dB, against mf), each at the drive that reaches its level.
The chosen cells' own rows give the drive table (`x_ref`: the drive the coverage was tuned at;
`flute_player.Drive` reads a line in dB SPL, `MainFlute.drive_line`).
- **C4-E5:** cells that reach all three levels, speak in 8-20 periods (D5-E5 28-66; real pp ~50,
  mf ~30), and keep E5's early octave below at -27 to -33 dB.
- **F5 and up: no cell leaps up an octave softly** without starting on the octave below. After a
  fourth, G5 holds down to 54 dB and A5 to 60; after the octave below, only from 76 and 72.5,
  2-13 dB over the line. The search's top cells then sit at one drive: no dynamic (level sd
  0.5 dB in the Sarabande, +8.7 dB per octave). A level weight of 3 per dB doesn't change it (the
  cells that reach the line are 25-28 off pp and ~40 off mf in tone). So the candidate keeps the
  main flute's cells from F5 up (`--keep-main-from 77`).
- Its low register can't reach the pp reference's spectrum at any drive. A soft low note in this
  jet has a hole at h4-h8 and noise standing above 3 kHz, so the soft point there is a ranking
  among cells, not a match.

**The noise's corner on the jet's Strouhal frequency** (`jet.JET_NOISE_STROUHAL`, 32,000 since its adoption, 0 before;
`scripts/flute_noise_strouhal.py`). The flux noise's corner is JET_NOISE_HZ x (Uj / h) / 32,000 / s,
with the variance kept. 32,000 is the median Uj / h of the notes JET_NOISE was fitted on, so
nothing new is fitted. Uj / h runs 21,000-104,000 / s from C4 to D6. The noise column is built
before the loop, so neither engine changed. On held main cells the error is 5.3 -> 3.4 dB rms (1-16
kHz, vs Iowa / TinySOL pp + mf). On the main Sarabande, G5-B5 above 2 kHz goes from 7-8 dB short of
pp to within 1.5-3.6; C6-D6 now 4-6 dB over above 4 kHz (13 notes).

**The vibrato on the drive too** (`flute_player.VIB_DRIVE`, default 0: the lips' aperture yielding
to the breath's swing, in phase). On the drive the partials move and the pitch hardly does. The
candidate plays VIB_BREATH 0.08 and VIB_DRIVE 0.12 (a flute config's `player.vibrato`).

| Sarabande | >3 kHz per register | level / oct | bright / level | tuning sd | octave below | vibrato: c; h1 / h2 / h3 dB |
|---|---|---|---|---|---|---|
| Goff | -54 / -48 / -46 / -36 | -0.7 | -0.01 | 9.8 | (room) 37 | 5.3; 0.90 / 1.68 / 1.78 |
| main | -45 / -47 / -48 / -40 | +4.9 | +0.99 | 4.2 | 8 | 5.9; 0.51 / 1.81 / 1.16 |
| main + noise | -45 / -46 / -46 / -39 | +4.9 | +0.76 | 4.2 | 8 | |
| candidate | -43 / -40 / -45 / -38 | +3.8 | +0.98 | 1.7 | 4 | 5.8; 0.82 / 1.90 / 2.05 |

The Bourrée: candidate +4.2 dB per octave (main +5.1), 27 notes with an octave below (28), the E5s'
at -18 to -25 dB (main -7 to -24), tuning 1.8 c (3.7), vibrato h3 1.81 dB (1.25).

**The candidate's cost:** C5-F#5 is 7 dB brighter above 3 kHz (-40 against the main's -47 and
Goff's -48): h2 -12 dB (main -18, Goff -16) and h6 and up ~6 dB stronger. That sits between the
anechoic pp (-44) and mf (-31) references, where a line between those dynamics should, but it's
brighter than Goff's room recording.

**Open:** the top's soft octave leaps (a slur from the octave below that starts on the new note: the player's
lips or a register-hole timing, not a cell); C6-D6's noise; the tuning, now steadier than Goff's
(1.7 c against 9.8); note endings.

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
