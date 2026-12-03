"""The violinist (docs/VIOLIN_PLAN.md, "The player"): key events -> the bow's and the left
hand's motions (``engine.Controls``).

A key is a note; the player chooses where to play it and moves the hands there:
- **Where:** the hand keeps its position while it can (first position, the fingers a
  tetrachord from a semitone or a whole tone above the nut), so a note's string and finger
  depend on where the hand came from; above the E string's first position the hand shifts
  up, the shifting finger sliding along the string with its pressure eased off (the audible
  portamento), and comes back down when a note is reachable lower.
- **The left hand:** a finger falls onto the string (``FINGER_CLOSE_S``) and lifts
  (``FINGER_OPEN_S``); fingers behind the playing one stay down on its string, as players
  keep them, so a lower note on the same string is a lift (a pull-off) and a higher one a
  fall (a hammer-on). Each finger has its own lateness and each move a jitter, as the
  woodwinds' fingers (varimu.woodwind.air).
- **The bow:** a key pressed from silence sets the bow on the string (force and speed rising
  together, the attack), a key pressed while another is held is slurred (the same stroke),
  and a detached note changes the bow's direction. A change of string tilts the bow across
  (``CROSS_S``, passing the strings between). The bow's own length is tracked: it changes
  direction by itself when a stroke runs out. Releasing the last key stops the bow and lifts
  it; the finger lifts ``FINGER_HOLD_S`` later.
- **Dynamics:** velocity sets the bow's speed, force and distance from the bridge together
  (players play louder by all three: ``DYNAMICS``).
- **A human's variation** (``natural``): within a stroke the bow's speed, force and
  distance from the bridge wander slowly (measured on the CNSM dataset's motion capture,
  ``WANDER_*``), each stopped note lands a few cents off (``INTONATION_CENTS``), and the
  vibrato (``vibrato``) starts small and grows into each note (``VIBRATO_*``, measured on the
  CNSM recordings).
- **Pizzicato** (``pizz``: the score's "pizz." ... "arco" spans): the bow lifts off the string,
  the left hand stops the note as for the bow, and the right hand's finger lands on the string
  over the fingerboard's end ahead of the note, pulls it aside and lets go at the note's time
  (the engine's plucking finger: the string slips off the skin when the pad's force reaches the
  grip's limit, ``pizz_force``); a key's release damps the string (a second touch), as players
  stop a pizzicato note.
"""

from __future__ import annotations

import bisect
import math
from dataclasses import dataclass, field

import numpy as np
from scipy import signal

from varimu.woodwind.air import Event

from .engine import FS_SIM, Controls

OPEN_MIDI = (55, 62, 69, 76)  # G3 D4 A4 E5
N_FINGERS = 4

# -- the left hand: provisional, model knowledge (the woodwind fingers' order of magnitude,
# Almeida et al., JASA 126, 2009; see docs/VIOLIN_PLAN.md "Sources")
FINGER_CLOSE_S = 0.008
FINGER_OPEN_S = 0.010
FINGER_BIAS_S = 0.008
FINGER_JITTER_S = 0.003
# A finger leaving a string the bow has left (it still rings) eases off through a light touch
# that damps it, then lifts (docs/VIOLIN_PLAN.md "The careful left hand"): snapped off in
# FINGER_OPEN_S, a stopped string rang on as its open string, a pull-off by accident (the
# Méditation's opening: the open E 3 dB under the next note). The touch's press gives a damping
# near 2 Z0, the most a point damper absorbs (FINGER.r 30 kg/s x smooth(p / 0.5)); provisional.
LIFT_TOUCH_PRESS = 0.04
LIFT_TOUCH_S = 0.08
FINGER_SPEED_SPREAD = 0.15
FINGER_HOLD_S = 0.15  # after the bow leaves, the finger stays down this long
SHIFT_S = 0.09  # a shift's slide: provisional
SHIFT_PRESS = 0.35  # the sliding finger's press (eased: it still damps, it no longer clamps)
# An expressive slide (``perform(slides=)``, docs/VIOLIN_PLAN.md "Expressive slides"): the guiding
# finger slides the whole way as a raised cosine over SLIDE_S, its pressure eased, and arrives at
# the note: Elman's five slides read 69-90 ms from 25 % to 75 % of the interval (~0.2-0.27 s whole,
# "Elman's slides"), and a raised cosine's 25-75 % is a third of it. SLIDE_LEAD: the share of the
# slide before the note's onset (its middle at the onset, where the aligner's comb changes notes:
# provisional; at 0.7 the Air's bar-5 slide crossed G5 with the old stroke still at full speed and
# burst +8-10 dB just before the turn), at most SLIDE_MAX_PREV of the note it leaves
SLIDE_S = 0.24
SLIDE_LEAD = 0.5
SLIDE_MAX_PREV = 0.6
SLIDE_PRESS = SHIFT_PRESS  # the sliding finger's press through an expressive slide
# -- the bow: provisional, model knowledge
BOW_LENGTH_M = 0.65
# A string crossing's tilt: the CNSM motion capture's slurred crossings take 92 ms 20-80 % (a
# cosine ramp's 20-80 % is 0.41 of it: 0.22 s), and no faster in quick succession (83 ms for
# crossings under 0.2 s apart: reports/violin/multislip/mocap_crossings.json); centred on the
# note's onset (CROSS_LEAD_S half of it). The user's call, session 17 (was 0.04, no lead:
# docs/VIOLIN_PLAN.md "The measured crossing time").
CROSS_S = 0.22
# A slurred string crossing (docs/VIOLIN_PLAN.md "Multiple slipping at p"): the tilt may start
# ``CROSS_LEAD_S`` before the note, the force on landing be ``CROSS_FORCE`` times the note's
# (eased back over CROSS_EASE_S) and the bow's speed during the crossing ``CROSS_SPEED`` times
# the note's (back over CROSS_EASE_S). The lead centres the measured crossing (session 17);
# the force and speed: none.
CROSS_LEAD_S = 0.11
# A crossing between short notes takes at most the shorter of the two (centred as CROSS_LEAD_S
# over CROSS_S): the tilt reaches each note's string. The motion capture's crossings under 0.2 s
# apart still took 58-125 ms 20-80 % (quartiles); a three-string bariolage at 8 a second, fitted,
# 51 ms, near the lower quartile (session 17). False: CROSS_S whatever the notes.
CROSS_FIT = True
CROSS_FORCE = 1.0
CROSS_SPEED = 1.0
CROSS_EASE_S = 0.06
# An attack raises the force with the speed (Guettler's attack diagram: full force before
# the bow accelerates locks a double slip in, measured: docs/VIOLIN_PLAN.md "VN1")
ATTACK_S = 0.02  # was 0.05: from rest, 10-20 ms attacks reach Helmholtz most (VN3)
# How a note starts (docs/VIOLIN_PLAN.md "Soft playing"). "guettler" (since 2026-11-30):
# Guettler's attack, as players start a note from the string: the bow set on the string at the
# note's force (``SETTLE_S``), then accelerated uniformly to the note's speed at
# ``attack_accel(velocity)``. Schoonderwaldt's thesis Fig. 4.1 (three violinists' 162 attacks,
# stopped D string, the first 10 ms's means): soft attacks 0.2-1.2 m/s^2 at 0.05-0.4 N, neutral
# ~1-2.5 m/s^2 at 0.2-0.6 N, strong 3-10 m/s^2 at 0.5-2.8 N, the force / acceleration ratio
# ~0.2-0.3 s throughout; the model on the same note (scripts/violin_soft.py attacks) speaks in
# 23-36 ms (Guettler & Askenfelt's acceptance limit 50 ms) at pp's force and beta from 0.25 to 2
# m/s^2. "bite" (VN3-VN4, the old attack): force and speed rising together over ``ATTACK_S``
# to ``BITE`` times the note's force, eased back over BITE_EASE_S; at the old map's forces it
# was what reached Helmholtz motion (a strong accent).
ATTACK = "guettler"
SETTLE_S = 0.005  # the hair settling onto the string before the bow moves: provisional
# velocity -> the attack's acceleration (m/s^2), log-linear between: pp a soft attack, mf a
# neutral one, f a strong one (Fig. 4.1's clusters; which attack a dynamic takes is a choice:
# provisional, the score's p "doux" and pp soft)
ATTACK_ACCEL = ((0.2, 0.5), (0.5, 1.5), (0.7, 4.0))
ATTACK_MAX_S = 0.4  # the longest ramp to speed (provisional: a slow note still moves off)
# A bow change re-accelerates at least this fast: the CNSM Test Violinist's bow changes
# (scripts/violin_multislip.py bowchange: 2535 in six excerpts, the speed from 0 to half the new
# stroke's) median 7.6 m/s^2 (quartiles 4.3-12.2), the turn below half speed 42 ms (33-58); was
# 3 m/s^2 (provisional), whose turns lingered (docs/VIOLIN_PLAN.md "Legato, the dynamic and
# rubato")
CHANGE_ACCEL = 7.6
# The bite: the force past the note's at the attack (1: none). VN3 chose 3.2 on the listening
# phrase for the "bite" attack (8 of 10 notes Helmholtz at 3.2, 6 at 2.4, 5 at 1.6); with
# Guettler's attack at the measured forces none is needed (the Méditation's tables).
BITE = 1.0
BITE_EASE_S = 0.15
# A bow change between a score's slurs (``strokes``); the "bite" attack's was 1.6
LEGATO_BITE = 1.0
BOW_PLAN = 0.85  # the share of the bow a planned stroke may use (provisional)
CHANGE_S = 0.03  # a bow change: the speed through zero, then an attack in the new direction
CHANGE_FORCE = 0.5  # the force's dip at the turn, of the note's
STOP_S = 0.05
LIFT_S = 0.02
STRING_ANGLE = 1.0  # the bow's tilt between adjacent strings (units: strings)
STRING_HALF_WIDTH = 0.35  # a string takes the bow's force within this much tilt of it

# -- pizzicato (docs/VIOLIN_PLAN.md "Pizzicato"). The right hand plucks over the fingerboard's
# end (the fingerboard 270 mm from the nut ends 58 mm from the bridge on 328 mm): the point's
# distance from the bridge: provisional, the fingerboard's end (the Iowa pizzicato's early spectra
# can't place it: 0.05 and 0.075 m within 0.6 dB rms of each other, each notching harmonics Iowa
# doesn't, scripts/violin_pizz.py notes).
PIZZ_X_M = 0.06
# The sticking phase: the finger on the string this long before the note, pulling it aside
# (harpists ~250 ms, Chadefaux et al. 2012 Table II; a violinist's pizzicato quicker:
# provisional), its pad landing over PIZZ_TOUCH_S.
PIZZ_STICK_S = 0.06
PIZZ_TOUCH_S = 0.005
PIZZ_LIFT_S = 0.03  # the finger leaves after letting go
# velocity -> the grip's limit at release (N), log-linear between: the release force sets the
# string's displacement (A = F x (L - x) / (T L)). Provisional (model knowledge: a pizzicato
# pulls a violin string ~0.5-3 mm, a harpist's 0.5-7 mm, Chadefaux et al. 2012), scaled to the
# Iowa pizzicato's pp / mf / ff levels (scripts/violin_pizz.py); x 3 since session 17 (the
# user's call): the plucked peaks sat ~10 dB under the bowed against the Philharmonia
# violinist's pizz over his own arco (+8.6 dB median, the model -2) and 11-17 dB under Iowa's
# pizz under its arco calibration (docs/VIOLIN_PLAN.md "The takes' pizzicato").
PIZZ_FORCE = ((0.2, 1.05), (0.5, 3.0), (0.7, 5.4), (0.9, 8.4))
# A key's release damps a pizzicato note: a finger's touch at the plucking point (the pad
# gripping, never letting go) for PIZZ_DAMP_S, then lifted. Provisional.
PIZZ_DAMP_S = 0.15
PIZZ_DAMP_TOUCH_S = 0.01
# Left-hand pizzicato (``lh_pizz``, the score's "+"): an open string plucked by the left hand's
# fourth finger at its place in the hand's frame (near the nut end), pulling less hard than the
# right hand (provisional: a fingertip pulling sideways from the hand's frame, not the arm).
# A stopped note marked "+" is a pull-off (docs/VIOLIN_PLAN.md "The pull-off"): the stopping finger
# holds the note and the fourth finger, on the bridge side of it at its place in the hand's frame
# (at least LH_PULL_MIN_SEMITONES above the note: provisional, a finger needs room to pull), pulls
# the string aside and lets go, as on an open string; a note the fourth finger stops itself has no
# finger above it and is plucked by the right hand. ``LH_PULL_OFF`` False: every stopped "+" note by
# the right hand (sessions 8-11).
LH_PIZZ_FINGER = 4
LH_PIZZ_FORCE = 0.6
LH_PULL_OFF = True
LH_PULL_MIN_SEMITONES = 2

# -- double stops and chords (``chords``; docs/VIOLIN_PLAN.md "Double stops and chords"). A chord's
# notes on adjacent strings in one hand position (``chord_places``: an open string at any position;
# a fifth one finger flat across two strings, a second contact slot), the upper notes tuned pure to
# the lowest (a player tunes a double stop by ear to its beatless interval, 5-limit just ratios:
# model knowledge), the bow between the strings, its force raised so each string takes a single
# note's (CHORD_FORCE = 1 / the tilt's share midway between two strings, 0.606: provisional, the
# split of a real bow's force between two strings isn't measured); three and four notes rolled,
# the lower pair for ROLL_S, then the upper pair held (the common 2 + 2 division; provisional).
JUST_CENTS = {
    0: 0.0,
    1: 11.73,  # 16 / 15
    2: 3.91,  # 9 / 8
    3: 15.64,  # 6 / 5
    4: -13.69,  # 5 / 4
    5: -1.96,  # 4 / 3
    6: -9.78,  # 45 / 32
    7: 1.96,  # 3 / 2
    8: 13.69,  # 8 / 5
    9: -15.64,  # 5 / 3
    10: 17.6,  # 9 / 5
    11: -11.73,  # 15 / 8
}
CHORD_FORCE = 1.65
# The bow's one distance from the bridge for a chord, as beta times which voice's speaking length:
# "mean" (the geometric mean of the held strings' lengths: session 12), "low" (the lowest's),
# "high" (the highest's). "low" since session 17 (the user's call: both voices settle a little
# faster at bow changes, docs/VIOLIN_PLAN.md "Chords' bow distance"; provisional, no reference
# has chords' attacks).
CHORD_BETA_ON = "low"
# A chord's change of hand position slides the fingers already on its strings (``chord_hand``):
# players shift double stops so (thirds and sixths slide together; model knowledge); False: every
# finger lifted at the chord's time and landed ``SHIFT_S`` later (session 12-13), the bow playing
# the open strings meanwhile.
CHORD_GUIDED = True
ROLL_S = 0.06
ROLL_CROSS_S = 0.03

# -- bowed tremolo and trills (docs/VIOLIN_PLAN.md "Articulations from notation").
# An unmeasured tremolo's stroke rate (strokes a second) by velocity, linear between: the
# Philharmonia violinist's tremolo samples (varimu.violin.philharmonia.tremolo, the level's dip at
# each reversal): pp 13.1-14.4 (median 13.6), mp 12.8-13.8 (13.3), mf 13.0-14.1 (13.2), ff
# 10.6-12.5 (11.7, two phrases at 7.4-7.8 left out); Moelants 2004 (ICMPC8, 56 string players'
# tremolos and trills): 6.4 / 9.3 / 12.1 a second at slow / medium / fast, 3.5-15 in all.
TREMOLO_RATE = ((0.2, 13.6), (0.4, 13.3), (0.5, 13.2), (0.9, 11.7))
# The stroke: the bow's position a sine (the CNSM Test Violinist's fast strokes, motion capture at
# 120 Hz, 4-16 strokes a second: their peak speed is pi rate L / 2, a sine's), its mean speed the
# map's at the note's dynamic (``TREMOLO_LAW`` "speed": the players' force / speed ratio kept on
# average; times ``TREMOLO_SPEED``). Its peak acceleration then pi^2 rate v / 2: 12 m/s^2 at pp, 18
# at mf, 23 at ff, within the motion capture's (5.6-34 m/s^2, median 21, the peak acceleration
# roughly constant over stroke frequency as Rasamimanana et al., Gesture Workshop 2007, found).
# "accel": the peak acceleration ``TREMOLO_ACCEL`` at mf (scaled with the map's speed): the first
# try, whose mean speed 1.4x the map's at the map's force multiple-slipped in 98 % of strokes
# (docs/VIOLIN_PLAN.md "Bowed tremolo").
TREMOLO_LAW = "speed"
TREMOLO_SPEED = 1.0
TREMOLO_ACCEL = 21.0
TREMOLO_ACCEL_REF_VEL = 0.5
# The force through a tremolo, of the map's at the note's dynamic: fitted (one unknown, one
# figure) to the Philharmonia tremolos' floor between harmonics over the same player's ordinary
# notes (12 pairs of the model's notes against 39 of the violinist's;
# scripts/violin_articulations.py notes): real +19.9 dB (median), the model +8.7 at x 1, +16.8 at
# x 2, +20.7 at x 3, +24.3 at x 4. Held out: each stroke's level swing (real 12.6 dB; x 1 9.6,
# x 3 11.5), the fundamental's change (real +0.7 dB; x 3 +0.35), the harmonics' change (4.9 dB
# rms from the real's at x 3).
# A tremolo pressed harder for its speed, as Guettler's attack asks of a fast-reversing bow; the
# stroke near the tip isn't modelled (the bow's contact sits at the stick's middle).
TREMOLO_FORCE = 3.0
# The tremolo's beta over the map's (docs/VIOLIN_PLAN.md "The tremolo's darker tone")
TREMOLO_BETA = 1.0
# A trill's rate (notes a second, two per cycle): the Philharmonia violinist's major trills
# (varimu.violin.philharmonia.trill, the 15 with the two notes' bands >= 20 dB apart: 11.3-17.2,
# median 12.7; their changes 13-63 ms 20-80 %, median 26 ms); Moelants' fast 12.1.
TRILL_RATE = 12.7
# A trill starts on the main note and ends on it: the first auxiliary after one note's time, the
# last lifted before the note's last TRILL_END_S (provisional: the trill's end without a turn).
TRILL_END_S = 0.06

# -- staccato, martelé and accents (docs/VIOLIN_PLAN.md "Staccato, martelé and accents"). A
# staccato note's stroke stops on the string after ``STACCATO_SHARE`` of the note's time (the bow
# resting on the string damps it); fitted to the Philharmonia violinist's staccato phrases
# (varimu.violin.philharmonia.articulated, 28 phrases at f / mf, 0.27 s apart: a note's peak to 10
# dB under it median 78 ms, quartiles 71-87; the level left at the next note -25.5 dB, -28.5 to
# -21.2) on six notes each its own bow (scripts/violin_articulations.py notes): 0.35 -> 41 ms /
# -25.7 dB, 0.5 -> 47 / -23.1, 0.6 -> 63 / -21.1. The two figures pull apart (the model's note
# falls from its attack's peak while the bow still moves); 0.6 kept the level within the
# violinist's quartiles. Session 11 (docs/VIOLIN_PLAN.md "Staccato's shoulder"): the whole
# envelope (``philharmonia.stroke_envelope``, the notes' median level from the onset re the peak,
# 10 ms steps, both clipped at -30 dB) showed the violinist's shoulder rounded and starting ~20 ms
# earlier, the slopes alike: a stroke slowing to its stop, not stopped at once. Envelope error
# (share / stop): 0.6 / 25 ms 5.18 dB, 0.5 / 50 ms 3.15, 0.45 / 70 ms 3.49, **0.4 / 100 ms 3.48**
# (and its fall 75 ms, end -23.2 dB: the violinist's 78 / -25.5): adopted.
STACCATO_SHARE = 0.4
STACCATO_STOP_S = 0.1  # the bow's deceleration to rest
MARTELE_STOP_S = 0.025  # martelé's stop (fitted with MARTELE_SHARE at it): provisional
# A note after a stopped one within a slur (a portato's dot) may start from rest as an attack
# (Guettler's, the dynamic's ``attack_accel``) instead of the 30 ms legato ramp (~10 m/s^2 at the
# note's force, a force / acceleration ratio ~0.09 s under Schoonderwaldt's players' 0.2-0.3).
# Studied in session 14 (docs/VIOLIN_PLAN.md "Double stops' leftovers"): Winter's portato
# sixteenths at f 23 -> 42 % Helmholtz by the slip, but their sound's bow-change transients were
# within the Philharmonia violinist's détaché either way (scripts/violin_detache.py), and at p the
# soft attack (~0.9 m/s^2) takes ~0.2 s to reach speed, longer than a portato note sounds (Winter's
# trilled pairs 58 -> 0 of 64 notes settled per trill note). An option, off.
PORTATO_ATTACK = False
# A portato's dot as a louré (Galamian: the notes separated by a swell and ebb of the bow's speed
# and pressure, the bow not stopped; model knowledge, no recording): the dotted note slows to this
# share of its speed instead of stopping. 0: it stops (session 10's portato). 0.8 since session
# 17 (the user's call): its dip at each note change sits inside the Philharmonia violinist's
# legato / tenuto bracket (docs/VIOLIN_PLAN.md "Portato as a louré"; provisional).
PORTATO_MIN_SPEED = 0.8
# A study (session 18, off): the last dotted note of a louré's slur slows like the others and
# changes bow moving, instead of stopping as a staccato (its stopped bow left the bow's jump at the
# next onset unmasked: a tick at every slur, docs/VIOLIN_PLAN.md "The louré's ticks").
LOURE_LAST_SLOWS = False
# A study (session 18, off): a new stroke whose bow already stopped on the string starts as an
# attack from rest (``start``, the force kept), not through a legato bow change's force dip
# (CHANGE_FORCE over CHANGE_S / 2, which let the stuck string slip free: the tick).
REST_TURN_ATTACK = False
# The bow's place glides to a new stop's beta over this time while the bow is on the string
# (``_bow_length``; provisional: the player's beta change, ``beta.ramp``'s 0.05 s). 0: the bow's
# place stepped with the speaking length (sessions 1-17).
BOW_X_GLIDE_S = 0.05
# The score's dynamic held through a rest while the bow is still on the string
# (``_dynamic_ratios``).
# False: the ratios fell to pp's at a note's end (sessions 9-17).
DYN_HOLD = True
# An open-loop study (1: off): each spiccato note's string, its motion (the previous note's corner
# still ringing) scaled by this at the note's landing (``Controls.state_scale``; 0: it lands on a
# string at rest). docs/VIOLIN_PLAN.md "Spiccato's landing, the old corner".
SPICC_LAND_SCALE = 1.0
# Per string (G, D, A, E), the force relative to the dynamics' when a caller passes no
# ``force_scale``: "z0" each string's wave impedance over the A's (``violin.force_scale``
# renormalized: G x1.73, D x1.49, E x0.85; Schelleng's F_max ~ Z0 v / beta and F_min scale with
# it, so a player leans on a heavy string), since session 18 (the user's call: the bariolage's D
# bass multiple-slipped at the A's force, docs/VIOLIN_PLAN.md "The bariolage's D-string bass");
# None 1 on every string (sessions 1-17); or a tuple.
STRING_FORCE: tuple[float, ...] | str | None = "z0"
# Martelé: the bow pinched into the string before it moves (``MARTELE_BITE`` times the note's
# force, provisional: Guettler's attack, the "bite"), a fast start (``MARTELE_ACCEL``, the strong
# attacks of Schoonderwaldt's thesis Fig. 4.1, 3-10 m/s^2: provisional at its middle), the force
# eased to the note's over BITE_EASE_S, and the stroke stopped after ``MARTELE_SHARE`` of the note,
# fitted to the violinist's martelé phrases (17 at f / ff, 0.54 s apart: peak to -10 dB median 147
# ms; the model 104 ms at 0.35, 164 at 0.43, 145 at 0.5). The level at the next note (real -22 dB,
# the model -30) isn't comparable: the recording's room holds the tail, the model is anechoic.
MARTELE_BITE = 2.5
MARTELE_ACCEL = 6.0
MARTELE_SHARE = 0.5
# An accent (">"): the force's bite at the attack (the legato bite VN3 measured, provisional) and
# the score's velocity raised over the note's start (``score.ACCENT_VEL``).
ACCENT_BITE = 1.6
# Harmonics (docs/VIOLIN_PLAN.md "Harmonics"): a finger touching the string lightly at a node of
# the note's partial. Natural: an open string's partial n (2..HARMONIC_MAX_N, the lowest n that
# sounds the note within HARMONIC_TOL_CENTS: the player's easiest), touched at its node nearest
# the nut, (n - 1) / n of the length from the bridge. Artificial: the first finger stops the note
# two octaves under (the string where it is lowest on the neck) and the fourth touches a fourth
# above it, at 3 / 4 of the stopped length (the node found by ear). The touch's damping: the
# fingertip's measured shear damping above 150 Hz, 0.7-1 N s/m at 0.6 N of push (Wiertlewski &
# Hayward, Rev. Sci. Instrum. 83, 2012, Fig. 11), so a partial end of a few Z0, not a clamp. The
# bow plays the segment between the bridge and the first node: beta is taken on it (Schelleng's
# limits follow the vibrating segment), so a high harmonic is bowed near the bridge.
HARMONIC_TOUCH_R = 1.0
HARMONIC_MAX_N = 6  # higher partials (7, 8) don't speak in the model: see "Harmonics"
HARMONIC_TOL_CENTS = 30.0
ARTIFICIAL_MAX_OFFSET = 14  # the stopped note's highest place, semitones (provisional)
# the bow on a harmonic, over the map's (1: as an ordinary note; studied in "Harmonics")
HARMONIC_FORCE = 1.0
HARMONIC_SPEED = 1.0
HARMONIC_BETA = 1.0
# Where the bow plays (docs/VIOLIN_PLAN.md "Sul ponticello, sul tasto, flautando"): the score's
# "sul pont." puts the contact's middle PONT_X_M from the bridge with the force x PONT_FORCE
# (fitted to the Philharmonia violinist's sul ponticello against his ordinary notes); "sul tasto"
# over the fingerboard's end, TASTO_X_M from the bridge (the fingerboard 270 mm of the 328 mm
# string: 58 mm, and the ribbon's middle a few mm over it, provisional), at the map's force and
# speed; "flautando" there too, light and fast (FLAUT_*: provisional, model knowledge: no
# reference). On a stopped string shorter than twice the distance the bow stays at the speaking
# length's half (the note's middle: above it the bow would pass the finger's segment's middle).
PONT_X_M = 0.008
PONT_FORCE = 2.0
TASTO_X_M = 0.062
FLAUT_FORCE = 0.5
FLAUT_SPEED = 1.5
FINGER_FULL_R = 30.0  # violin.FINGER's damping (the press -> damping map's top)
FINGER_CLAMP_FROM = 0.5  # violin.FINGER.clamp_from

# velocity -> (speed m/s, force N, distance from the bridge as a fraction of the speaking
# length), log-linear between the points and beyond the end ones. Measured (since 2026-11-30,
# docs/VIOLIN_PLAN.md "Soft playing"): Schoonderwaldt, "The player and the bowed string" (JASA
# 126, 2009; his KTH thesis 2009, Fig. 2.14, read off the bars): three violinists' sustained
# detache half notes, the D / A / E strings' mean (the G takes more force at mf / f): pp 18
# cm/s, 0.11 N, beta 0.18; mf 28 cm/s, 0.35 N, 0.12; f 30 cm/s, 0.93 N, 0.075. No ff was
# measured: its point is provisional (his f sixteenth notes reach 1.25-1.7 N). Velocity 0.2 is
# pp, 0.5 mf, 0.7 f (the Méditation's script's scale). The palette (scripts/violin_soft.py)
# found the model's brightness following force as a real string's (his bowing machine, Fig.
# 2.5), so the map is what darkens a soft note. Was (provisional): 0.10 -> 0.45 m/s, 0.15 ->
# 1.2 N, beta 1/7 -> 1/13 over velocity 0 -> 1 (its p, 0.3: 0.28 N, an mf force).
DYNAMICS_POINTS = (
    (0.2, 0.18, 0.11, 0.18),
    (0.5, 0.28, 0.35, 0.12),
    (0.7, 0.30, 0.93, 0.075),
    (0.9, 0.40, 1.5, 0.06),  # provisional: ff
)
# The player's force over the measured map's (1: Schoonderwaldt's players' forces). A study
# value (docs/VIOLIN_PLAN.md "Soft playing"): with VN4's standing bow half-space the Méditation's
# bars 3-10 were Helmholtz in 47-53 % of notes at the measured forces (1.5: 72-82 %), the
# contact creeping to 40-50 K above ambient; with the hair moving past the contact
# (varimu.violin.thermal) the measured forces give 97 %, so no compensation.
FORCE_COMPENSATION = 1.0
BETA_RANGE = (0.04, 0.22)  # his players' 0.03-0.3; above 0.22 the bow nears the fingerboard
# When a stroke is planned slower to fit the bow (``BOW_PLAN``), his players kept the force
# and moved toward the bridge (Fig. 2.14, whole against half notes: speed 0.5x, force the same,
# beta 0.8x at mf / f): beta scales as the speed's factor ** BETA_PER_SPEED.
BETA_PER_SPEED = 0.3
# The bow's nearest place: the hair ribbon's half width (violin.RIBBON_WIDTH_M, S08's 10 mm) and
# a millimetre (provisional: the edge of the hair against the bridge's top)
BOW_MIN_X_M = 0.006


@dataclass(frozen=True)
class Place:
    string: int
    finger: int  # 0 open, 1..4
    offset: int  # semitones above the open string
    position: int  # the hand's position: semitones from the nut to the first finger, - 1


def finger_of(offset: int, base: int) -> int | None:
    """The finger for ``offset`` semitones with the hand at position ``base`` (its first finger at
    base + 1: a whole tone above the nut in first position, a fourth in third): 1 at base (the low
    first) / base + 1, 2 a minor or major second above the first (base + 2 / + 3), 3 a minor or
    major third above it (base + 4 / + 5), 4 a fourth above it (base + 6). Until session 22 a major
    third went to the 4th finger (base + 5): in third position F#5 and G5 on the A string were both
    the 4th (the Méditation's bar 5, a semitone's slide back and forth) and B4 on the D string the
    4th, where a violinist uses the 3rd (docs/VIOLIN_PLAN.md "The finger table")."""
    d = offset - base
    table = {0: 1, 1: 1, 2: 2, 3: 2, 4: 3, 5: 3, 6: 4}
    return table.get(d)


def place(midi: int, base: int, only: int | None = None) -> Place | None:
    """Where the hand at ``base`` plays ``midi`` (lowest string first; open strings in
    first position), or None. With the score's string (``only``) the open pitch is that open
    string at any position, the hand staying where it is (a bariolage's open E between stopped
    notes in fifth position: session 16's takes moved the hand to first position for each one)."""
    for s in range(4) if only is None else (only,):
        d = midi - OPEN_MIDI[s]
        if d == 0 and (base <= 2 or only is not None):
            return Place(s, 0, 0, base)
        if d > 0:
            f = finger_of(d, base)
            if f is not None and not (d == 7 and s < 3 and base <= 2):
                # first position: the unison with the next open string is played open
                return Place(s, f, d, base)
    return None


# A note held from one chord (or note) into the next keeps its string and finger where a position
# allows it (docs/VIOLIN_PLAN.md "Double stops' leftovers": Winter bar 54's C5 changed finger 2 ->
# 1 as the hand moved); False: the fewest stopped notes first, as session 12
CHORD_KEEP = True
# A held finger stays down while the hand moves around it if its place is within this many
# semitones of that finger's slot in the new position (an extension or a contraction: provisional,
# model knowledge: a player stretches rather than re-finger a sounding note)
CHORD_STRETCH = 2


def chord_places(midis, base: int, keep: list[Place] | None = None) -> list[Place] | None:
    """Where a chord's notes (low to high) go: one per string on adjacent strings from the lowest,
    in one hand position, an open string at any position; one finger per string, but a fifth's two
    notes (the same offset on two strings) may share one finger flat across them. The fewest stopped
    notes first (a player takes the open strings a chord offers), then the position nearest
    ``base``; with ``keep`` (the places sounding before: ``CHORD_KEEP``) first the fewest held notes
    changing finger or string. None when no position has them."""
    held = {}
    for q in keep or ():
        held[OPEN_MIDI[q.string] + q.offset] = q
    midis = sorted(midis)
    k = len(midis)
    best = None
    for b in sorted(range(1, 25), key=lambda b: (abs(b - base), b)):
        for s0 in range(0, 5 - k):
            ps = []
            for j, m in enumerate(midis):
                s = s0 + j
                d = m - OPEN_MIDI[s]
                if d == 0:
                    ps.append(Place(s, 0, 0, b))
                    continue
                f = finger_of(d, b) if d > 0 else None
                q = held.get(m) if CHORD_KEEP else None
                if q is not None and q.string == s and q.finger and q.finger != f:
                    if abs(d - (b + TETRA[q.finger])) <= CHORD_STRETCH:
                        f = q.finger  # the held finger stays, the hand stretched around it
                if f is None:
                    break
                ps.append(Place(s, f, d, b))
            else:
                ok = True
                for f in {p.finger for p in ps if p.finger}:
                    same = [p for p in ps if p.finger == f]
                    if len(same) > 1 and len({p.offset for p in same}) > 1:
                        ok = False
                moved = 0
                if CHORD_KEEP:
                    for p, m in zip(ps, midis, strict=True):
                        q = held.get(m)
                        if q is not None and (q.string != p.string or q.finger != p.finger):
                            moved += 1
                rank = (moved, sum(1 for p in ps if p.finger), abs(b - base), b)
                if ok and (best is None or rank < best[0]):
                    best = (rank, ps)
    return None if best is None else best[1]


def choose(midi: int, base: int, only: int | None = None) -> Place | None:
    """Stay at ``base`` if the note is there; else the nearest position that has it (first
    position preferred), on the E string above its reach."""
    p = place(midi, base, only)
    if p is not None:
        return p
    for b in sorted(range(1, 25), key=lambda b: (abs(b - base), b)):
        p = place(midi, b, only)
        if p is not None:
            return p
    return None


def trill_finger(p: Place, aux: int) -> tuple[int, int] | None:
    """(finger, offset) of a trill's auxiliary above ``p`` on its string in the hand's frame
    (a finger above the stopping one), or None."""
    d = aux - OPEN_MIDI[p.string] - p.offset
    if d <= 0:
        return None
    off = p.offset + d
    fa = finger_of(off, p.position)
    if fa is None or fa <= p.finger:
        return None
    return fa, off


def choose_trill(midi: int, aux: int, base: int, only: int | None = None) -> Place | None:
    """Where to play a trilled note: as ``choose``, but in a place whose string and hand also
    have a finger for the auxiliary (the nearest position first, the lower string first)."""
    for b in sorted(range(1, 25), key=lambda b: (abs(b - base), b)):
        for s in range(4) if only is None else (only,):
            p = place(midi, b, s)
            if p is not None and trill_finger(p, aux) is not None:
                return p
    return choose(midi, base, only)


def touch_press(r_n_s_m: float) -> float:
    """The press (0..``FINGER_CLAMP_FROM``) at which the finger's damping is ``r_n_s_m`` (the
    engine's smoothstep from the first touch to the clamp)."""
    y = min(max(r_n_s_m / FINGER_FULL_R, 0.0), 1.0)
    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if mid * mid * (3 - 2 * mid) < y:
            lo = mid
        else:
            hi = mid
    return FINGER_CLAMP_FROM * 0.5 * (lo + hi)


def natural_harmonic(midi: int, only: int | None = None) -> tuple[int, int] | None:
    """(string, n): the open string whose partial n sounds ``midi`` with the lowest n, or None."""
    best = None
    for s in range(4) if only is None else (only,):
        for nn in range(2, HARMONIC_MAX_N + 1):
            c = 100.0 * (OPEN_MIDI[s] + 12.0 * math.log2(nn) - midi)
            if abs(c) <= HARMONIC_TOL_CENTS and (best is None or nn < best[1]):
                best = (s, nn)
    return best


def artificial_harmonic(midi: int, only: int | None = None) -> Place | None:
    """The first finger's place for an artificial harmonic sounding ``midi``: the note two octaves
    under, on the string where it is lowest on the neck (the hand's position there)."""
    best = None
    for s in range(4) if only is None else (only,):
        d = midi - 24 - OPEN_MIDI[s]
        if 1 <= d <= ARTIFICIAL_MAX_OFFSET and (best is None or d < best.offset):
            best = Place(s, 1, d, d)
    return best


def sounding_end(a: float, b: float, articulations, strokes=None) -> float:
    """Where a note starting at ``a`` (to ``b``) stops sounding under the bow: a staccato or
    martelé note at its stroke's stop, any other at ``b``. A dotted note slurred on (a stroke in
    ``strokes`` goes on past ``b``) played as a louré (``PORTATO_MIN_SPEED`` > 0: the bow slows,
    it doesn't stop) sounds to ``b``: its trill runs to its end and it is judged as legato
    (docs/VIOLIN_PLAN.md "The louré's Helmholtz share, explained")."""
    kinds = {k for a2, _b2, k in articulations or () if abs(a2 - a) < 1e-6}
    if "martele" in kinds:
        return a + MARTELE_SHARE * (b - a)
    if "staccato" in kinds:
        if (
            PORTATO_MIN_SPEED > 0
            and strokes
            and any(s0 - 1e-6 <= a and b < s1 - 1e-6 for s0, s1 in strokes)
        ):
            return b
        return a + STACCATO_SHARE * (b - a)
    return b


def _bow_length(speaking: np.ndarray, force: np.ndarray) -> np.ndarray:
    """The speaking length the bow's place is taken on (its distance from the bridge is beta
    times it): a step in the speaking length (a new stop) while the bow is on the string glides
    over ``BOW_X_GLIDE_S``, since a bow on the string can't jump along it; with the bow off the
    string (a landing, a note from rest) it takes the new length at once. Until session 18 the bow
    jumped up to 1 cm in one sample at every note change: the string, held by the stopped bow of a
    louré's last dot, was let go as a pluck (docs/VIOLIN_PLAN.md "The louré's ticks")."""
    if BOW_X_GLIDE_S <= 0:
        return speaking
    out = np.array(speaking, dtype=float)
    m = max(1, int(round(BOW_X_GLIDE_S * FS_SIM)))
    steps = np.flatnonzero(np.abs(np.diff(speaking)) > 1e-9) + 1
    for i in steps:
        if force[i - 1] <= 0 or force[i] <= 0:
            continue
        j = min(i + m, len(out))
        a, b = out[i - 1], speaking[i]
        w = (np.arange(i, j) - i + 1) / m
        out[i:j] = a + (b - a) * w
    return out


def stop_m(length_m: float, offset: float) -> float:
    """The stopping point's distance from the bridge, equal temperament on the open length."""
    return length_m * 2.0 ** (-offset / 12.0)


def attack_accel(vel: float) -> float:
    """The attack's acceleration for a velocity (``ATTACK_ACCEL``, log-linear, clamped)."""
    xs, ys = zip(*ATTACK_ACCEL, strict=True)
    return float(math.exp(np.interp(vel, xs, np.log(ys))))


def pizz_force(vel: float) -> float:
    """The pluck's release force for a velocity (``PIZZ_FORCE``, log-linear, clamped)."""
    xs, ys = zip(*PIZZ_FORCE, strict=True)
    return float(math.exp(np.interp(vel, xs, np.log(ys))))


def string_stiffness_n_m(tension_n: float, length_m: float, x_m: float) -> float:
    """A string's static stiffness to a point force at ``x_m`` from one end."""
    x = min(max(x_m, 1e-3), length_m - 1e-3)
    return tension_n * length_m / (x * (length_m - x))


def _dynamic_ratios(dyn: np.ndarray, note_vel: np.ndarray, step: int = 96):
    """Per sample, ``dynamics`` at ``dyn`` over ``dynamics`` at the note's velocity (speed,
    force, beta; 1 where no note sounds), on a 1 ms grid. Between notes (``dyn`` 0: a rest, the
    piece's end) the last note's dynamic holds while the bow is still on the string (its stop and
    lift, ``note_vel`` > 0): until session 18 the ratios fell to pp's within 1 ms there, the
    stopped bow's force x 0.15 and its place x 1.8 in one step, a tick at every note before a rest
    (docs/VIOLIN_PLAN.md "The louré's ticks")."""
    n = note_vel.size
    if DYN_HOLD:
        dyn = np.asarray(dyn, dtype=float)
        nz = dyn > 0
        last = np.maximum.accumulate(np.where(nz, np.arange(dyn.size), -1))
        dyn = np.where(nz | (last < 0), dyn, dyn[np.maximum(last, 0)])
    idx = np.arange(0, n, step)
    # the note's own velocity steps at its onset: its part of the ratio taken per sample (until
    # session 22 interpolated across the 1 ms grid with the rest, a step's half spread over it)
    vals, inv = np.unique(note_vel, return_inverse=True)
    out = []
    for j in range(3):
        a = np.interp(np.arange(n), idx, [dynamics(float(v))[j] for v in dyn[idx]])
        b = np.array([dynamics(float(v))[j] if v > 0 else 1.0 for v in vals])[inv]
        out.append(np.where(note_vel > 0, a / b, 1.0))
    return out


def dynamics(vel: float) -> tuple[float, float, float]:
    """(speed m/s, force N, beta) for a velocity 0..1 (``DYNAMICS_POINTS``)."""
    v = min(max(vel, 0.0), 1.0)
    pts = DYNAMICS_POINTS
    k = 0 if v <= pts[0][0] else len(pts) - 2
    for i in range(len(pts) - 1):
        if pts[i][0] <= v <= pts[i + 1][0]:
            k = i
            break
    a, b = pts[k], pts[k + 1]
    w = (v - a[0]) / (b[0] - a[0])
    speed, force, beta = (
        math.exp((1 - w) * math.log(a[j]) + w * math.log(b[j])) for j in (1, 2, 3)
    )
    return speed, force, min(max(beta, BETA_RANGE[0]), BETA_RANGE[1])


class _Track:
    def __init__(self, n: int, value: float) -> None:
        self.a = np.full(n, float(value))

    def ramp(self, t_s: float, dur_s: float, target: float, shape: str = "cos") -> None:
        i0 = min(max(int(round(t_s * FS_SIM)), 0), self.a.size - 1)
        start = self.a[i0]
        nd = max(int(round(dur_s * FS_SIM)), 1)
        s = np.arange(1, nd + 1) / nd
        if shape == "press":
            w = s * s
        elif shape == "linear":  # a constant rate (a uniformly accelerating bow)
            w = s
        else:
            w = 0.5 - 0.5 * np.cos(np.pi * s)
        end = min(i0 + nd, self.a.size)
        self.a[i0:end] = start + (target - start) * w[: end - i0]
        self.a[end:] = target

    def set_from(self, t_s: float, value: float) -> None:
        i0 = min(max(int(round(t_s * FS_SIM)), 0), self.a.size)
        self.a[i0:] = value


def rng(seed: int, name: str) -> np.random.Generator:
    import zlib

    return np.random.default_rng([seed, zlib.crc32(name.encode())])


@dataclass
class Plan:
    """What the player did, for the analysis: per note (t, midi, place, legato); per chord (t,
    its places low to high, as ``chord_places`` chose them with the held notes kept)."""

    notes: list
    chords: list = field(default_factory=list)
    bounces: list = field(default_factory=list)  # each ricochet throw's figures (``ricochet_bow``)
    slides: dict = field(default_factory=dict)  # onset -> an expressive slide's start (``slides``)


def perform(
    events: list[Event],
    seconds: float,
    lengths_m: tuple[float, ...],
    seed: int = 1,
    ideal: bool = False,
    vibrato: bool = False,
    stops: dict | None = None,
    only_string: int | None = None,
    natural: bool = False,
    strokes: list[tuple[float, float]] | None = None,
    force_scale: tuple[float, ...] | None = None,
    position: int = 1,
    pizz: list[tuple[float, float]] | None = None,
    lh_pizz: list[tuple[float, float]] | None = None,
    tensions_n: tuple[float, ...] | None = None,
    pad_k_n_m: float = 1.5e3,
    dynamic: np.ndarray | None = None,
    tremolo: list[tuple[float, float, float | None]] | None = None,
    trills: list[tuple[float, float, int, float | None]] | None = None,
    articulations: list[tuple[float, float, str]] | None = None,
    chords: list[tuple[float, float, tuple[int, ...]]] | None = None,
    vibrato_notes: list[tuple[float, float, float, float]] | None = None,
    fingering: list[tuple[float, int, Place]] | None = None,
    slides: list[float] | None = None,
    bow_dirs: list[tuple[float, int]] | None = None,
) -> tuple[Controls, Plan]:
    """The controls for the key events (monophonic, last-note priority). ``ideal``: fingers
    move at once (0.3 ms) and the bow crosses in 1 ms (the control). ``stops``: (string,
    offset) -> the stopping point's distance from the bridge (a tuned table; default equal
    temperament on the open length). ``only_string``: every note on that string (sul G ...).
    ``natural``: the bow's wander and each note's intonation (the module's docstring).
    ``strokes``: the score's bowing, (start, end) of each stroke in seconds (a slur is one
    stroke): a legato note starting a stroke changes the bow's direction there without
    stopping, and each stroke's speed is cut where the stroke at the note's speed would run past
    the bow (``BOW_PLAN``: a player's bow distribution), the force kept and the bow moved toward
    the bridge, as Schoonderwaldt's players did in whole notes (``BETA_PER_SPEED``; until "Soft
    playing" the force was cut with the speed, which darkened and quietened long notes).
    ``force_scale``: per string, the
    force relative to the dynamics' (``violin.perform`` passes each string's wave impedance
    over the D's: Schelleng's limits scale with it, F_max ~ Z0 v / beta, so a player presses a
    thin E lighter than a G for the same dynamic). ``position``: the hand's position at the
    start (1 first position; 4 third, the first finger a fourth above the open string).
    ``pizz``: the score's pizzicato spans, (start, end) in seconds: a note starting in one is
    plucked (the module's docstring), by the left hand where ``lh_pizz`` spans it (an open
    string, or a stopped one as a pull-off; ``LH_PIZZ_*``, ``LH_PULL_*``); ``tensions_n`` (each
    string's) and ``pad_k_n_m`` (the fingertip pad's stiffness) time the pull so the string lets
    go at the note's time.
    ``dynamic``: a velocity per sample (the score's hairpins through each note, a swell): while
    a note sounds, its bow speed, force and beta follow it through ``dynamics`` relative to the
    velocity the note started with (a crescendo within a note; without it each note holds the
    dynamic it started with).
    ``tremolo``: bowed tremolo spans (t0, t1, strokes a second, None: unmeasured, at
    ``TREMOLO_RATE``): a note starting in one is played as fast up-and-down strokes on the string,
    the bow's position a sine at the map's mean speed (``TREMOLO_LAW``), a whole odd number of
    strokes over the span (so the next stroke turns as the player's bow plan expects).
    A trilled note is placed where its auxiliary has a finger above it on the same string
    (``choose_trill``: the hand shifts if it must).
    ``articulations``: (t0, t1, kind) per note: "staccato" (the stroke stopped on the string after
    ``STACCATO_SHARE`` of the note; slurred, a portato: the bow stops and goes on the same way),
    "martele" (pinched, a fast start, stopped after ``MARTELE_SHARE``), "accent" (a bite at the
    attack, ``ACCENT_BITE``); several kinds may share a note.
    ``trills``: (t0, t1, the auxiliary's MIDI note, notes a second or None: ``TRILL_RATE``[,
    "upper": the Baroque trill, from the auxiliary]): a
    note starting at t0 is trilled by the left hand, the auxiliary's finger hammered on and pulled
    off above the stopping one on the same string (a fingered tremolo when it is a third or more
    away), the vibrato off while it trills.
    ``fingering``: (onset, midi, place) per note, a planned fingering (``varimu.violin.fingering``:
    string, position and finger chosen over the phrase) used in place of ``choose`` where a note's
    onset and pitch match. ``slides``: the onsets of notes reached by an expressive slide (a shift
    on one string from the note before, ``SLIDE_*``: it arrives at the onset). ``bow_dirs``: (a
    stroke's start, +1 down / -1 up) from a bowing plan (``varimu.violin.bowing``): a stroke starts
    that way (a stroke the same way as the one before is hooked: the bow slows through the change
    and goes on); without it a take starts down and alternates."""
    planned = {(round(t, 6), m): q for t, m, q in fingering or ()}
    dir_at = {round(t, 6): float(d) for t, d in bow_dirs or ()}
    slide_at = {round(t, 6) for t in slides or ()}
    n = int(round(seconds * FS_SIM))
    g = rng(seed, "violin fingers")
    bias = g.uniform(0.0, FINGER_BIAS_S, N_FINGERS)
    # a chord's flat finger (a fifth across two strings) is a contact slot of its own
    n_slots = N_FINGERS + (1 if chords else 0)
    f_string = [_Track(n, -1) for _ in range(n_slots)]
    f_x = [_Track(n, 0.0) for _ in range(n_slots)]
    f_press = [_Track(n, 0.0) for _ in range(n_slots)]
    speed = _Track(n, 0.0)  # signed
    force = _Track(n, 0.0)
    tilt = _Track(n, 0.0)  # the bow's angle, in strings (0 G .. 3 E)
    note_ons = sorted({round(e.t_s, 9) for e in events if e.on})  # a chord's notes once
    beta = _Track(n, 1 / 9.0)
    x_place = _Track(n, 0.0)  # a fixed distance from the bridge (sul pont., sul tasto) ...
    x_share = _Track(n, 0.0)  # ... and how much it replaces beta's (0..1)
    vel_track = _Track(n, 0.0)  # the velocity each sounding note started with
    speaking = _Track(n, lengths_m[0])  # the bowed string's speaking length (for beta)
    plan = Plan([])
    spicc: list[tuple[float, float, float, int]] = []  # the spiccato notes (``bounced_bow``)
    ric: list[tuple[float, float, float, int]] = []  # the ricochet notes (``ricochet_bow``)
    # plucking fingers: 0 the right hand's plucking finger, 1 its damping touch, 2 the left
    # hand's plucking finger
    pk_string = [_Track(n, -1) for _ in range(3)]
    pk_x = [_Track(n, PIZZ_X_M) for _ in range(3)]
    pk_y = [_Track(n, 0.0) for _ in range(3)]
    pk_press = [_Track(n, 0.0) for _ in range(3)]
    pk_release = [_Track(n, math.inf) for _ in range(3)]
    pk_dir = {"sign": 1.0}

    def within(t: float, spans) -> bool:
        return bool(spans) and any(a - 1e-6 <= t < b - 1e-6 for a, b in spans)

    def is_pizz(t: float) -> bool:
        return within(t, pizz) or within(t, lh_pizz)

    def pluck(t: float, p: Place, vel: float) -> None:
        """A finger plucks ``p``'s string so it lets go at ``t``: the right hand's over the
        fingerboard's end, or in a left-hand span the left hand's fourth finger at its place in
        the hand's frame (an open string, or a stopped one as a pull-off)."""
        off = p.position + TETRA[LH_PIZZ_FINGER]
        if p.finger:  # a pull-off: the fourth finger above the stopping one
            off = max(off, p.offset + LH_PULL_MIN_SEMITONES)
        pull_off = LH_PULL_OFF and 0 < p.finger < LH_PIZZ_FINGER
        left = within(t, lh_pizz) and (p.finger == 0 or pull_off)
        slot = 2 if left else 0
        f_rel = pizz_force(vel) * (LH_PIZZ_FORCE if left else 1.0)
        length = x_of(p) if p.finger else lengths_m[p.string]
        if left:
            x = stop_m(lengths_m[p.string], off)
        else:
            x = min(PIZZ_X_M, 0.6 * length)
        # the string's tension times the pull so it lets go at t (without ``tensions_n``, the
        # violin's: until session 16 a fixed 4 mm, which let go 19-47 ms early at f to p)
        ten = tensions_n if tensions_n is not None else tuple(_vn.tensions_n())
        k_eff = 1.0 / (1.0 / pad_k_n_m + 1.0 / string_stiffness_n_m(ten[p.string], length, x))
        y_rel = f_rel / k_eff
        t0 = max(t - PIZZ_STICK_S, 0.0)
        pk_string[slot].set_from(t0, p.string)
        pk_x[slot].set_from(t0, x)
        pk_release[slot].set_from(t0, f_rel)
        pk_press[slot].a[int(round(t0 * FS_SIM)) :] = 0.0
        pk_press[slot].ramp(t0 + 1.0 / FS_SIM, PIZZ_TOUCH_S, 1.0)
        pk_y[slot].set_from(t0, 0.0)
        # a constant pull reaching the release displacement at t, carried on past it
        pull = max(t - t0 - PIZZ_TOUCH_S, 1e-3)
        pk_y[slot].ramp(t0 + PIZZ_TOUCH_S, 2 * pull, 2 * y_rel * pk_dir["sign"], "linear")
        pk_press[slot].ramp(t + PIZZ_LIFT_S, 0.5 * PIZZ_LIFT_S, 0.0)
        pk_string[slot].set_from(t + 1.6 * PIZZ_LIFT_S, -1)

    def damp(t: float, p: Place) -> None:
        """A touch at the plucking point stops a pizzicato note."""
        length = x_of(p) if p.finger else lengths_m[p.string]
        pk_string[1].set_from(t, p.string)
        pk_x[1].set_from(t, min(PIZZ_X_M, 0.6 * length))
        pk_y[1].set_from(t, 0.0)
        pk_release[1].set_from(t, math.inf)
        pk_press[1].a[int(round(t * FS_SIM)) :] = 0.0
        pk_press[1].ramp(t + 1.0 / FS_SIM, PIZZ_DAMP_TOUCH_S, 1.0)
        pk_press[1].ramp(t + PIZZ_DAMP_S, 0.01, 0.0)
        pk_string[1].set_from(t + PIZZ_DAMP_S + 0.011, -1)

    g_int = rng(seed, "violin intonation")
    note_cents = {"c": 0.0}  # the note being placed: its finger's error

    from . import violin as _vn  # (imported here: violin imports this module)

    stop_corr = _vn.stop_correction_m()

    def x_of(p: Place, playing: bool = False) -> float:
        if stops is not None and (p.string, p.offset) in stops:
            x = stops[(p.string, p.offset)]
        else:
            x = stop_m(lengths_m[p.string], p.offset)
            if p.offset:  # the stop's compliance: placed nearer the bridge by ear
                x -= stop_corr[p.string]
        return x * 2.0 ** (-note_cents["c"] / 1200) if playing else x

    finger_at: list[tuple[int, float, bool]] = [(-1, 0.0, False)] * n_slots  # string, x, down

    def timing(k: int, press: bool) -> tuple[float, float]:
        if ideal:
            return 0.0, 3e-4
        kb = state.get("flat_of", 0) if k >= N_FINGERS else k  # the flat slot: its finger's
        delay = max(0.0, bias[kb] + FINGER_JITTER_S * g.standard_normal())
        base = FINGER_CLOSE_S if press else FINGER_OPEN_S
        return delay, base * max(0.3, 1 + FINGER_SPEED_SPREAD * g.standard_normal())

    def lift(t: float, k: int, gentle: bool = False) -> float:
        """The finger off its string; ``gentle`` (a string the bow has left): through a light
        touch that damps it first. Returns when the finger is off."""
        s, x, down = finger_at[k]
        if not down:
            return t
        d, dur = timing(k, False)
        finger_at[k] = (s, x, False)
        touching.discard(k)
        if gentle and LIFT_TOUCH_S > 0 and not ideal:
            f_press[k].ramp(t + d, dur, LIFT_TOUCH_PRESS, "release")
            t_off = t + d + dur + LIFT_TOUCH_S
            f_press[k].ramp(t_off, dur, 0.0, "release")
            return t_off + dur
        f_press[k].ramp(t + d, dur, 0.0, "release")
        return t + d + dur

    touching: set[int] = set()  # fingers resting lightly (a harmonic's touch), not stopping

    def put(
        t: float,
        k: int,
        s: int,
        x: float,
        shift: bool,
        sounding: bool = True,
        press: float = 1.0,
        slide_s: float | None = None,
    ) -> None:
        s0, x0, down = finger_at[k]
        if press < 1.0:
            touching.add(k)
        else:
            touching.discard(k)
        d, dur = timing(k, True)
        if shift and down and s0 == s and slide_s is not None:
            # an expressive slide: eased, the whole way as a raised cosine, pressed at the end
            f_press[k].ramp(t, 0.15 * slide_s, SLIDE_PRESS)
            f_x[k].ramp(t, slide_s, x)
            f_press[k].ramp(t + 0.9 * slide_s, 0.1 * slide_s, 1.0, "press")
        elif shift and down and s0 == s:
            # slide: ease the pressure, slide, press again
            sd = 0.3 * SHIFT_S if ideal else SHIFT_S
            f_press[k].ramp(t, 0.25 * sd, SHIFT_PRESS)
            f_x[k].ramp(t + 0.15 * sd, 0.7 * sd, x)
            f_press[k].ramp(t + 0.85 * sd, 0.15 * sd, 1.0, "press")
        elif down and s0 == s and abs(x0 - x) < 1e-6:
            return
        elif down and s0 == s and abs(x0 - x) < 2e-3 and k not in touching:
            # the same note retuned (a held voice under a new lowest note): it rolls, not lifts
            f_x[k].ramp(t, 0.02, x)
            f_press[k].ramp(t, 0.01, press, "press")
            finger_at[k] = (s, x, True)
            return
        else:
            if down:
                # a finger behind the note leaving another string damps it on the way
                off = lift(t, k, gentle=s0 != s and not sounding)
                t = max(t + d + (3e-4 if ideal else FINGER_OPEN_S), off)
                d, dur = timing(k, True)
            f_string[k].set_from(t + d, s)
            f_x[k].set_from(t + d, x)
            f_press[k].ramp(t + d, dur, press, "press")
        finger_at[k] = (s, x, True)

    def slide_start(t: float) -> float | None:
        """When an expressive slide into the note at ``t`` starts (``slides``), or None."""
        if round(t, 6) not in slide_at or last_on["t"] is None or ideal:
            return None
        return t - min(SLIDE_LEAD * SLIDE_S, SLIDE_MAX_PREV * (t - last_on["t"]))

    def left_hand(t: float, p: Place, prev: Place | None) -> None:
        """Fingers 1..p.finger down on p's string (the ones behind at their places in the
        hand's frame), the rest lifted. A change of position on the same string is a shift
        guided by the last note's finger (it slides to its place in the new frame, then the
        new finger falls); on another string the hand moves with the fingers up. An expressive
        slide (``slides``) starts before the note and slides the whole way (``SLIDE_*``)."""
        if n_slots > N_FINGERS:  # a chord's flat finger off
            lift(t, N_FINGERS, gentle=finger_at[N_FINGERS][0] != p.string)
        moved = prev is not None and prev.position != p.position
        guide = moved and prev.finger > 0 and prev.string == p.string and p.finger > 0
        t_land = t
        if moved:
            t_land = t + (0.3 if ideal else 1.0) * SHIFT_S * (0.85 if guide else 1.0)
        sl = slide_start(t) if guide else None
        if sl is not None:
            t_land = sl + 0.85 * SLIDE_S
            slid[round(t, 6)] = sl
        if guide:
            k = prev.finger - 1
            # the other fingers leave the string as the hand moves (they land with it): left
            # pressed, a shift down the string slid its guide into them (session 22: two contacts
            # within 2 mm, the take diverged; the note-by-note fingering rarely shifted down)
            for j in range(N_FINGERS):
                if j != k:
                    lift(t if sl is None else sl, j)
            off = p.offset if prev.finger == p.finger else p.position + TETRA[prev.finger]
            xg = x_of(Place(p.string, prev.finger, off, p.position), prev.finger == p.finger)
            if sl is not None:
                put(sl, k, p.string, xg, True, slide_s=SLIDE_S)
            else:
                put(t, k, p.string, xg, True)
        for k in range(N_FINGERS):
            f = k + 1
            if guide and f == prev.finger:
                if f > p.finger:
                    lift(t_land, k)  # it guided the shift; the new finger is below it
                continue
            if p.finger > 0 and f <= p.finger:
                off = p.offset if f == p.finger else p.position + TETRA[f]
                xk = x_of(Place(p.string, f, off, p.position), f == p.finger)
                s0, x0, down = finger_at[k]
                if f < p.finger and down and s0 == p.string and not moved and k not in touching:
                    continue  # already down behind
                put(t_land if moved else t, k, p.string, xk, False, f == p.finger)
            else:
                lift(t, k, gentle=finger_at[k][0] != p.string)

    def chord_hand(t: float, places: list[Place], prev: Place | None) -> None:
        """A chord's fingers down, each on its string (``chord_places``), the upper notes tuned
        pure to the lowest (``JUST_CENTS``; the lowest carries the note's placement error, the
        others follow it by ear); a fifth's second note by the flat finger's slot; the other
        fingers lifted (gently off the strings the chord leaves). A change of hand position is
        a shift guided on each string that already has a finger down (``CHORD_GUIDED``): that
        finger slides to its place in the new frame with its pressure eased (as a single note's
        shift), and when it isn't the new note's finger the new one falls as the slide arrives;
        a string with no finger down gets its finger when the hand lands (``SHIFT_S``)."""
        moved = prev is not None and prev.position != places[0].position
        sd = (0.3 if ideal else 1.0) * SHIFT_S
        t_land = t + sd if moved else t
        lo = places[0]
        m_lo = OPEN_MIDI[lo.string] + lo.offset
        prev_flat = state.get("flat_of", 0)  # the finger the flat slot was (it may guide)
        used: dict[int, Place] = {}
        for p in places:
            if not p.finger:
                continue
            k = p.finger - 1
            if k in used:
                k = N_FINGERS
                state["flat_of"] = p.finger - 1
            used[k] = p
        # the fingers guiding a shift: a new note's finger -> the finger down on its string
        guides: dict[int, int] = {}
        if moved and CHORD_GUIDED:
            for k, p in used.items():
                s0, _x0, down = finger_at[k]
                if down and s0 == p.string and k not in touching:
                    guides[k] = k  # it slides itself
                    continue
                for j in range(n_slots):
                    sj, _xj, dj = finger_at[j]
                    if (
                        dj
                        and sj == p.string
                        and j not in used
                        and j not in touching
                        and j not in guides.values()
                    ):
                        guides[k] = j
                        break
        guiding = {j for k, j in guides.items() if j != k}
        strings = {p.string for p in places}
        for k in range(n_slots):
            if k not in used:
                if k not in guiding:
                    lift(t, k, gentle=finger_at[k][0] not in strings)
                continue
            p = used[k]
            # the lowest's placement error carried by the others (tuned to it); over an open
            # string there is none to follow
            x = x_of(p, lo.finger > 0)
            if p is not lo:
                iv = (OPEN_MIDI[p.string] + p.offset - m_lo) % 12
                x *= 2.0 ** (-JUST_CENTS[iv] / 1200)
            g = guides.get(k)
            if g == k:
                put(t, k, p.string, x, abs(finger_at[k][1] - x) >= 2e-3)
            elif g is not None:
                gf = prev_flat + 1 if g == N_FINGERS else g + 1  # the guiding finger
                xg = x_of(Place(p.string, gf, p.position + TETRA[gf], p.position))
                put(t, g, p.string, xg, True)
                put(t + 0.85 * sd, k, p.string, x, False)
                lift(t_land, g)
            else:
                put(t_land, k, p.string, x, False)

    def chord_at(t: float):
        for c in chords or ():
            if abs(c[0] - t) < 1e-6:
                return c
        return None

    def harmonic_hand(t: float, midi: int, kind: str) -> tuple[Place, float] | None:
        """The left hand for a harmonic at ``t`` (``HARMONIC_*``; a natural one with no place
        within HARMONIC_MAX_N is played as an artificial one): every finger off the string
        but the touch (and an artificial harmonic's stop). Returns (the note's place for the plan:
        an open string for a natural harmonic, the first finger's for an artificial one; the
        vibrating segment's length, the bow's beta is taken on), or None (no place: played
        ordinarily)."""
        press = touch_press(HARMONIC_TOUCH_R)
        stop_x = None
        nat = natural_harmonic(midi, only_string) if kind == "natural" else None
        p = artificial_harmonic(midi, only_string) if nat is None else None
        if p is not None:
            stop_x = x_of(p, True)
            x_touch, seg, touch_k = 0.75 * stop_x, 0.25 * stop_x, 3
        else:
            if nat is None:
                return None
            s, nn = nat
            p = Place(s, 0, 0, state["base"])
            ln = lengths_m[s]
            x_touch = ln * (nn - 1) / nn * 2.0 ** (-note_cents["c"] / 1200)
            seg, touch_k = ln / nn, 0
        for k in range(N_FINGERS):
            if stop_x is not None and k == 0:
                put(t, 0, p.string, stop_x, False)
            elif k == touch_k:
                put(t, k, p.string, x_touch, False, True, press)
            else:
                lift(t, k, gentle=finger_at[k][0] != p.string)
        return p, seg

    state = {
        "dir": 1.0,
        "used": 0.0,
        "t": 0.0,
        "speed": 0.0,
        "place": None,
        "base": position,
        "vel_speed": {},
    }
    held: list[int] = []
    vel_of: dict[int, float] = {}
    sounding = False
    vib_env = _Track(n, 0.0)  # the vibrato's depth, 0..1, growing into each stopped note
    # a vibrato per note (``vibrato_notes``: (onset_s, rate_hz, cents, rise_s[, end_s]) from
    # each note's start, e.g. a recording's: docs/VIOLIN_PLAN.md "Elman's vibrato"): its rate and
    # half swing from the note's start, shaped as the recording's hand (``_hand_vibrato``): none
    # while the hand shifts, grown in from its arrival, narrowed over the note's last
    # VIBRATO_END_S; each cycle's period and swing irregular (``_vibrato(hand=True)``)
    vib_rate = vib_cents = None
    vib_end: dict[float, float | None] = {}
    if vibrato_notes:
        vib_rate, vib_cents = _Track(n, VIBRATO_HZ), _Track(n, VIBRATO_CENTS)
        for t0, rate_hz, cents, _rise_s, *end in sorted(vibrato_notes):
            vib_rate.set_from(t0, rate_hz)
            vib_cents.set_from(t0, cents)
            vib_end[round(t0, 4)] = end[0] if end else None
    last_place: dict = {"p": None}
    last_on: dict = {"t": None}  # the last note's onset (an expressive slide takes from it)
    slid: dict[float, float] = {}  # onset -> the expressive slide's start (for the plan)

    def _hand_vibrato(t: float, t_end: float | None, p: Place) -> None:
        prev = last_place["p"]
        moved = prev is not None and prev.position != p.position
        guide = moved and prev.finger > 0 and prev.string == p.string
        t_arrive = t_still = t
        if moved:  # the hand lands as ``left_hand`` lands it
            t_arrive = t + (0.3 if ideal else 1.0) * SHIFT_S * (0.85 if guide else 1.0)
        sl = slide_start(t) if guide and p.finger else None
        if sl is not None:  # an expressive slide: no vibrato from its start to its arrival
            t_still, t_arrive = sl, sl + SLIDE_S
        a = vib_env.a
        i0 = min(max(int(round(t_still * FS_SIM)), 0), a.size)
        ia = min(max(int(round(t_arrive * FS_SIM)), 0), a.size)
        a[i0:ia] = 0.0
        tau = np.arange(a.size - ia) / FS_SIM
        a[ia:] = 1.0 - (1.0 - VIBRATO_ARRIVE) * np.exp(-tau / VIBRATO_GROW_S)
        if t_end is not None and t_end - t_arrive > 2 * VIBRATO_END_S:
            j0 = int(round((t_end - VIBRATO_END_S) * FS_SIM))
            j1 = min(int(round(t_end * FS_SIM)), a.size)
            if 0 <= j0 < j1:
                a[j0:j1] *= np.linspace(1.0, VIBRATO_END, j1 - j0)
                a[j1:] *= VIBRATO_END

    def new_note(t: float, p: Place) -> None:
        note_cents["c"] = INTONATION_CENTS * g_int.standard_normal() if natural else 0.0
        key = round(t, 4)
        if p.finger and key in vib_end:
            _hand_vibrato(t, vib_end[key], p)
        elif p.finger:
            vib_env.set_from(t, VIBRATO_START)
            vib_env.ramp(t, VIBRATO_ONSET_S, 1.0)
        else:
            vib_env.set_from(t, 0.0)
        last_place["p"] = p

    def trill(
        t0: float, t1: float, aux: int, rate: float | None, p: Place, upper: bool = False
    ) -> None:
        """The left hand trills ``p`` with ``aux`` over [t0, t1]: the auxiliary's finger (the next
        finger up, or the one its interval asks for in the hand's frame) falls on ``p``'s string
        each other note and lifts between (a hammer-on, a pull-off), starting on the main note (or
        on the auxiliary, ``upper``: the Baroque trill) and ending on it; one placement error for
        the auxiliary's finger, the vibrato off."""
        rate = TRILL_RATE if rate is None else rate
        d = aux - OPEN_MIDI[p.string] - p.offset  # the interval, semitones
        if d <= 0:
            return
        tf = trill_finger(p, aux)
        if tf is None:  # no place had one (``choose_trill``): the next finger stretched
            fa, off = min(p.finger + 1 + (d > 2), N_FINGERS), p.offset + d
            if fa <= p.finger:
                return  # no finger above the fourth: not trilled
        else:
            fa, off = tf
        k = fa - 1
        cents = INTONATION_CENTS * g_int.standard_normal() if natural else 0.0
        x = x_of(Place(p.string, fa, off, p.position)) * 2.0 ** (-cents / 1200)
        vib_env.set_from(t0, 0.0)
        if finger_at[k][2]:
            lift(t0, k)
        dt = 1.0 / rate
        j = 0 if upper else 1
        while t0 + (j + 1) * dt <= t1 - TRILL_END_S + 1e-9:
            tc = t0 + j * dt  # the auxiliary sounds from here ...
            # (an upper-note start lands with the note: the hand can't be there before it)
            put(max(tc - FINGER_CLOSE_S, t0), k, p.string, x, False)
            lift(tc + dt - 0.5 * FINGER_OPEN_S, k)  # ... and the main note again from here
            j += 2

    def bow_used_until(t: float) -> float:
        return state["used"] + abs(state["speed"]) * (t - state["t"])

    def stroke_at(t: float) -> tuple[bool, float]:
        """(does a stroke start at t, the speed factor of the stroke t is in)."""
        if not strokes:
            return False, 1.0
        for a, b in strokes:
            if a - 1e-6 <= t < b - 1e-6:
                sp0 = state["vel_speed"].get(round(a, 6))
                fit = BOW_PLAN * BOW_LENGTH_M / max(b - a, 1e-3)
                return abs(t - a) < 1e-6, 1.0 if sp0 is None else min(1.0, fit / sp0)
        return False, 1.0

    def bow_to(t: float, vel: float, string: int, legato: bool) -> None:
        i_on = min(max(int(round(t * FS_SIM)), 0), n - 1)
        v_prev = float(vel_track.a[i_on - 1]) if i_on > 0 else 0.0
        if dynamic is not None and v_prev > 0 and abs(v_prev - vel) > 1e-9:
            # the tracks are in each note's own frame (``dynamic`` scales them by its dynamics over
            # the note's start's): the last note's level carried into this note's frame, so a ramp
            # from it starts where the sound is (until session 22 a note starting softer than the
            # one before ramped from the louder note's raw level under the new note's ratio: a bow
            # change after bar 10's diminuendo pressed 8x for 10 ms, bar 11's first F#5 burst)
            for tr, a, b in zip((speed, force, beta), dynamics(v_prev), dynamics(vel), strict=True):
                tr.a[i_on] *= b / a
        vel_track.set_from(t, vel)
        sp, fo, be = dynamics(vel)
        fo *= FORCE_COMPENSATION * state.get("chord_force", 1.0)
        new_stroke, factor = stroke_at(t)
        if strokes and new_stroke:
            state["vel_speed"][round(t, 6)] = sp
            new_stroke, factor = stroke_at(t)
        if within(t, [(a, b) for a, b, _r in tremolo or ()]):
            factor = 1.0  # a tremolo travels a few cm whatever its length: no bow plan
        # a slower stroke: the force kept, the bow nearer the bridge (BETA_PER_SPEED)
        sp = sp * factor
        be = max(be * factor**BETA_PER_SPEED, BETA_RANGE[0])
        cross = 1e-3 if ideal else CROSS_S
        acc = attack_accel(vel)
        kinds, t_end = articulation_at(t)
        if kinds & {"harmonic", "artificial"}:
            fo, sp = fo * HARMONIC_FORCE, sp * HARMONIC_SPEED
            be = max(be * HARMONIC_BETA, BETA_RANGE[0] * HARMONIC_BETA)
        if kinds & {"spiccato", "ricochet"} and SPICC_BETA != 1.0:
            be = min(be * SPICC_BETA, BETA_RANGE[1])  # a study: the bow farther from the bridge
        place = None
        if "ponticello" in kinds:
            place, fo = PONT_X_M, fo * PONT_FORCE
        elif "flautando" in kinds:
            place, fo, sp = TASTO_X_M, fo * FLAUT_FORCE, sp * FLAUT_SPEED
        elif "tasto" in kinds:
            place = TASTO_X_M
        if place is not None:
            x_place.set_from(t, place)
            x_share.ramp(t, 0.05, 1.0)
        else:
            x_share.ramp(t, 0.05, 0.0)
        if "martele" in kinds:
            acc = max(acc, MARTELE_ACCEL)
        bite_now = MARTELE_BITE if "martele" in kinds else None
        if bite_now is None and "accent" in kinds:
            bite_now = ACCENT_BITE
        if legato:
            state["used"] = bow_used_until(t)
            at_rest = abs(speed.a[min(int(t * FS_SIM), n - 1)]) < 1e-3
            if REST_TURN_ATTACK and new_stroke and at_rest:
                # a study: the bow already stopped on the string (a portato's last dot) turns
                # as an attack from rest, the force kept (docs/VIOLIN_PLAN.md "The louré's ticks")
                state["dir"], state["used"] = -state["dir"], 0.0
                start(t, fo, sp, acc, bite_now or BITE)
            elif new_stroke or state["used"] > BOW_LENGTH_M - 0.05:  # a new stroke, or out of bow
                bow_change(t)
                force.ramp(t, CHANGE_S / 2, CHANGE_FORCE * fo)
                start(
                    t + CHANGE_S / 2,
                    fo,
                    sp,
                    max(acc, CHANGE_ACCEL),
                    bite_now or (LEGATO_BITE if new_stroke else BITE),
                )
            elif PORTATO_ATTACK and abs(speed.a[min(int(t * FS_SIM), n - 1)]) < 0.3 * sp:
                # the bow stopped on the string within the slur (a portato's dot): the note
                # starts from rest, as an attack (``start``: Guettler's, at the dynamic's
                # acceleration), the same way
                start(t, fo, sp, acc, bite_now or BITE)
            else:
                speed.ramp(t, 0.03, state["dir"] * sp)
                force.ramp(t, 0.03, fo)
                if bite_now:  # a slurred accent: the force's bite, the stroke going on
                    force.ramp(t, SETTLE_S, bite_now * fo)
                    force.ramp(t + SETTLE_S, BITE_EASE_S, fo)
            if abs(tilt.a[min(int(t * FS_SIM), n - 1)] - string) > 1e-6:
                crossing(t, cross, string, fo, sp, changed=new_stroke)
        else:
            if sounding:
                bow_change(t)
                force.ramp(t, CHANGE_S / 2, CHANGE_FORCE * force.a[min(int(t * FS_SIM), n - 1)])
                start(t + CHANGE_S / 2, fo, sp, max(acc, CHANGE_ACCEL), bite_now or BITE)
                tilt.ramp(t, min(cross, CHANGE_S), string)
            else:
                state["dir"], state["used"] = dir_at.get(round(t, 6), 1.0), 0.0
                tilt.set_from(t, string)
                start(t, fo, sp, acc, bite_now or BITE)
        share = MARTELE_SHARE if "martele" in kinds else STACCATO_SHARE
        stop_s = MARTELE_STOP_S if "martele" in kinds else STACCATO_STOP_S
        if t_end is not None and ("staccato" in kinds or "martele" in kinds):
            # the stroke stops on the string (the next note's stroke starts from rest); within a
            # slur (a portato) it slows to PORTATO_MIN_SPEED of its speed (0: it stops)
            slurred = strokes and not stroke_at(t_end)[0] and within(t_end, strokes)
            if LOURE_LAST_SLOWS and PORTATO_MIN_SPEED > 0 and strokes:
                # a study: the slur's last dotted note slows into its bow change as the others
                # do, instead of stopping (docs/VIOLIN_PLAN.md "The louré's ticks")
                slurred = slurred or any(s0 + 1e-6 < t < s1 - 1e-6 for s0, s1 in strokes)
            floor = (
                PORTATO_MIN_SPEED * state["dir"] * sp if slurred and "martele" not in kinds else 0.0
            )
            speed.ramp(t + share * (t_end - t), stop_s, floor)
        beta.ramp(t, 0.05, be)
        state["t"], state["speed"] = t, sp

    def articulation_at(t: float) -> tuple[set, float | None]:
        """The articulation kinds of a note starting at t, and its end."""
        arts = [(b, k) for a, b, k in articulations or () if abs(a - t) < 1e-6]
        return {k for _b, k in arts}, (arts[0][0] if arts else None)

    def crossing(t: float, cross: float, string: int, fo: float, sp: float, changed: bool) -> None:
        """The bow tilting to ``string`` within a stroke (``CROSS_*``). The tilt arrives within
        the shorter of the two notes it joins (``CROSS_FIT``), the lead in proportion: a
        three-string bariolage at 8 notes a second otherwise played its open E and bass as
        double stops (39 % of the force on their own string, docs/VIOLIN_PLAN.md "The
        three-string bariolage")."""
        lead = CROSS_LEAD_S
        if CROSS_FIT and cross > 1e-3:
            k = bisect.bisect_left(note_ons, t - 1e-9)
            gaps = [cross]
            if 0 < k < len(note_ons):
                gaps.append(t - note_ons[k - 1])
            if k + 1 < len(note_ons):
                gaps.append(note_ons[k + 1] - t)
            fit = max(min(gaps), 1e-3)
            lead, cross = lead * fit / cross, fit
        t0 = max(t - lead, 0.0)
        tilt.ramp(t0, cross, string)
        if CROSS_FORCE != 1.0:
            force.ramp(t0, cross, CROSS_FORCE * fo)
            force.ramp(t0 + cross, CROSS_EASE_S, fo)
        if CROSS_SPEED != 1.0 and not changed:
            speed.ramp(t0, 0.5 * cross, state["dir"] * sp * CROSS_SPEED)
            speed.ramp(t0 + cross, CROSS_EASE_S, state["dir"] * sp)

    def start(t: float, fo: float, sp: float, acc: float, bite: float) -> None:
        """The bow moving off at t in the stroke's direction to speed ``sp`` with force ``fo``
        (``ATTACK``)."""
        if ATTACK == "bite":
            attack_force(t, fo, bite)
            speed.ramp(t, ATTACK_S, state["dir"] * sp)
            return
        force.ramp(t, SETTLE_S, bite * fo)
        ramp = min(sp / acc, ATTACK_MAX_S)
        speed.ramp(t + SETTLE_S, ramp, state["dir"] * sp, "linear")
        if bite != 1.0:
            force.ramp(t + SETTLE_S + ramp, BITE_EASE_S, fo)

    def attack_force(t: float, fo: float, bite: float | None = None) -> None:
        """The force at an attack: up with the speed to ``bite`` (BITE) times the note's,
        then eased to it over BITE_EASE_S (1: straight to the note's)."""
        bite = BITE if bite is None else bite
        force.ramp(t, ATTACK_S, bite * fo)
        if bite != 1.0:
            force.ramp(t + ATTACK_S, BITE_EASE_S, fo)

    def bow_change(t: float) -> None:
        # the plan's direction (a hook when it's the same way), else the other way
        state["dir"] = dir_at.get(round(t, 6), -state["dir"])
        state["used"] = 0.0
        speed.ramp(t, CHANGE_S / 2, 0.0)

    presses: dict[int, int] = {}  # a key pressed again before its release: one release each
    for e in sorted(events, key=lambda e: (e.t_s, e.on)):
        if not e.on:
            presses[e.midi] = presses.get(e.midi, 0) - 1
            if presses[e.midi] > 0:
                continue  # the earlier press's release: the key is still down
        if e.on:
            presses[e.midi] = presses.get(e.midi, 0) + 1
            vel_of[e.midi] = e.vel
            held = [h for h in held if h != e.midi] + [e.midi]
            prev = state["place"]
            state["chord_force"] = 1.0
            ch = chord_at(e.t_s)
            if ch is not None:
                if state.get("chord_t") == ch[0]:
                    continue  # the chord's other notes: placed with its first
                state["chord_t"] = ch[0]
                places = chord_places(ch[2], state["base"], state.get("sounding_places"))
            if ch is not None and places is not None:
                top = places[-1]
                stopped = next((q for q in places if q.finger), top)
                state["base"] = top.position
                new_note(e.t_s, stopped)
                chord_hand(e.t_s, places, prev)
                state["chord_force"] = CHORD_FORCE
                s_lo = places[0].string
                bow_to(e.t_s, e.vel, s_lo + 0.5, legato=sounding)
                if len(places) > 2:  # rolled: the lower pair, then the upper pair held
                    tilt.ramp(e.t_s + ROLL_S, ROLL_CROSS_S, places[-1].string - 0.5)
                lengths = [x_of(q) if q.finger else lengths_m[q.string] for q in places]
                if CHORD_BETA_ON == "low":
                    lengths = lengths[:1] if len(places) <= 2 else lengths[-2:-1]
                elif CHORD_BETA_ON == "high":
                    lengths = lengths[-1:]
                speaking.set_from(e.t_s, float(np.exp(np.mean(np.log(lengths)))))
                plan.notes.append((e.t_s, OPEN_MIDI[top.string] + top.offset, top, sounding))
                plan.chords.append((e.t_s, list(places)))
                state["place"] = top
                state["sounding_places"] = places
                sounding = True
                continue
            aux = [tr[2] for tr in trills or () if abs(tr[0] - e.t_s) < 1e-6]
            only = only_string
            for k in articulation_at(e.t_s)[0]:  # the score's string indication (``sul_G``)
                if k.startswith("sul_"):
                    only = "GDAE".index(k[4])
            p = planned.get((round(e.t_s, 6), e.midi))
            if p is not None:
                pass  # the planned fingering's place (``fingering``)
            elif aux:
                p = choose_trill(e.midi, aux[0], state["base"], only)
            else:
                p = choose(e.midi, state["base"], only)
            if p is None:
                continue
            state["base"] = p.position
            new_note(e.t_s, p)
            if is_pizz(e.t_s):
                # the left hand lands ahead of the pluck; the bow (if on the string) lifts
                t_pre = max(e.t_s - PIZZ_STICK_S, 0.0)
                left_hand(t_pre, p, prev)
                i_pre = min(int(round(t_pre * FS_SIM)), n - 1)
                if sounding or np.any(force.a[i_pre:] > 0.0):  # still on (or lifting): off
                    speed.ramp(t_pre, STOP_S / 2, 0.0)
                    force.ramp(t_pre, LIFT_S, 0.0)
                sounding = False
                pluck(e.t_s, p, e.vel)
                state["pizz"] = True
                plan.notes.append((e.t_s, e.midi, p, False))
                state["place"] = p
                continue
            state["pizz"] = False
            hk = {"harmonic": "natural", "artificial": "artificial"}
            hkind = next((hk[k] for k in articulation_at(e.t_s)[0] if k in hk), None)
            hp = harmonic_hand(e.t_s, e.midi, hkind) if hkind else None
            if hp is not None:
                p, seg = hp
                state["base"] = p.position
                if not p.finger:
                    vib_env.set_from(e.t_s, 0.0)  # a natural harmonic has no vibrato
                bow_to(e.t_s, e.vel, p.string, legato=sounding)
                speaking.set_from(e.t_s, seg)
                plan.notes.append((e.t_s, e.midi, p, sounding))
                state["place"] = p
                sounding = True
                continue
            left_hand(e.t_s, p, prev)
            last_on["t"] = e.t_s
            bow_to(e.t_s, e.vel, p.string, legato=sounding)
            kinds_now, t_end_now = articulation_at(e.t_s)
            if "spiccato" in kinds_now and t_end_now is not None:
                spicc.append((e.t_s, t_end_now, e.vel, p.string))
            if "ricochet" in kinds_now and t_end_now is not None:
                ric.append((e.t_s, t_end_now, e.vel, p.string))
            for a, b, aux, rate, *how in trills or ():
                if abs(a - e.t_s) < 1e-6:
                    b = sounding_end(a, b, articulations, strokes)
                    trill(a, b, aux, rate, p, upper=bool(how) and how[0] == "upper")
            speaking.set_from(e.t_s, x_of(p) if p.finger else lengths_m[p.string])
            plan.notes.append((e.t_s, e.midi, p, sounding))
            state["place"] = p
            state["sounding_places"] = [p]
            sounding = True
        else:
            was = held[-1] if held else None
            held = [h for h in held if h != e.midi]
            if e.midi != was:
                continue
            if held and state.get("pizz"):
                continue  # the held note was plucked when pressed; it rings on
            if held:
                prev = state["place"]
                state["chord_force"] = 1.0
                p = choose(held[-1], state["base"], only_string)
                if p is None:
                    continue
                state["base"] = p.position
                new_note(e.t_s, p)
                left_hand(e.t_s, p, prev)
                bow_to(e.t_s, vel_of[held[-1]], p.string, legato=True)
                speaking.set_from(e.t_s, x_of(p) if p.finger else lengths_m[p.string])
                state["place"] = p
            elif state.get("pizz") and state["place"] is not None:
                damp(e.t_s, state["place"])
                for k in range(N_FINGERS):
                    lift(e.t_s + PIZZ_DAMP_S, k)
                state["place"] = None
            else:
                speed.ramp(e.t_s, STOP_S, 0.0)
                force.ramp(e.t_s + STOP_S, LIFT_S, 0.0)
                for k in range(N_FINGERS):
                    lift(e.t_s + STOP_S + FINGER_HOLD_S, k)
                sounding = False
                state["place"] = None
    for t0, t1, rate in tremolo or ():
        bowed_tremolo(speed.a, force.a, vel_track.a, t0, t1, rate)
        if TREMOLO_BETA != 1.0:  # the tremolo's place, farther from the bridge (or nearer)
            i0, i1 = int(round(t0 * FS_SIM)), min(int(round(t1 * FS_SIM)), n)
            r = min(int(0.02 * FS_SIM), max(i1 - i0, 1))
            w = np.ones(i1 - i0)
            w[:r] = np.linspace(0.0, 1.0, r)
            beta.a[i0:i1] *= 1 + (TREMOLO_BETA - 1) * w
    # the bow's force per string from its tilt
    strings = np.arange(4)
    share = np.clip(
        1 - np.abs(tilt.a[:, None] - strings[None, :]) / (STRING_ANGLE * 2 * STRING_HALF_WIDTH),
        0,
        None,
    )
    share = np.where(share > 0.5, 1.0, share / 0.5)  # full force near the string, then tapering
    share = share * share * (3 - 2 * share)
    bow_speed = speed.a
    bow_f = force.a
    x_bow = beta.a * _bow_length(speaking.a, force.a)
    if dynamic is not None:
        rs, rf, rb = _dynamic_ratios(np.asarray(dynamic, dtype=float)[:n], vel_track.a)
        bow_speed = bow_speed * rs
        bow_f = bow_f * rf
        x_bow = x_bow * rb
    # the bounce rides on the strings' stiffness: their tensions, the violin's when not given
    # (until session 14 a caller without ``tensions_n``, violin_meditation.play's takes, bounced
    # spiccato on a 1 N string, ~44 N/m in series with the hair; the studies passed them)
    ten_bow = tensions_n if tensions_n is not None else tuple(_vn.tensions_n())
    if spicc:  # off the string: one bounce per note (``bounced_bow``)
        bow_speed = np.array(bow_speed, dtype=float)
        bow_f = np.array(bow_f, dtype=float)
        ons = sorted(e.t_s for e in events if e.on)
        nxt = [next((u for u in ons if u > a + 1e-6), math.inf) for a, *_r in spicc]
        # a flying staccato: spiccato notes under one slur (one stroke) keep its direction
        spans = list(strokes or ())
        span_of = [
            next((k for k, (sa, sb) in enumerate(spans) if sa - 1e-6 <= a < sb - 1e-6), None)
            for a, *_r in spicc
        ]
        keep = [j > 0 and sp is not None and sp == span_of[j - 1] for j, sp in enumerate(span_of)]
        bounced_bow(bow_speed, bow_f, spicc, x_bow, ten_bow, speaking.a, nxt, keep)
    if ric:  # thrown and left to bounce: one group per stroke (``ricochet_bow``)
        bow_speed = np.array(bow_speed, dtype=float)
        bow_f = np.array(bow_f, dtype=float)
        groups: list[list] = []
        for note in sorted(ric):
            span = next(
                (sb for sb in strokes or () if sb[0] - 1e-6 <= note[0] < sb[1] - 1e-6), None
            )
            if groups and span is not None and groups[-1][0] == span:
                groups[-1][1].append(note)
            else:
                groups.append((span, [note]))
        plan.bounces = ricochet_bow(
            bow_speed, bow_f, [g for _sp, g in groups], x_bow, ten_bow, speaking.a
        )
    if spicc:
        if SPICC_ROLL > 0:  # the hairs landing one by one (``SPICC_ROLL``)
            contact = np.ones(n)
            for (a, *_r), b in zip(spicc, nxt, strict=True):
                i0 = int(round(a * FS_SIM))
                i1 = n if not math.isfinite(b) else min(int(round(b * FS_SIM)), n)
                pk = float(bow_f[i0:i1].max(initial=0.0))
                if pk > 0:
                    contact[i0:i1] = np.clip(bow_f[i0:i1] / (SPICC_ROLL * pk), 0.0, 1.0)
    if np.any(x_share.a > 0):
        x_fix = np.minimum(x_place.a, 0.5 * speaking.a)
        x_bow = (1 - x_share.a) * x_bow + x_share.a * x_fix
    if natural:
        bow_speed = bow_speed * (1 + WANDER_SPEED * _wander(n, seed, "violin bow speed"))
        bow_f = bow_f * (1 + WANDER_FORCE * _wander(n, seed, "violin bow force"))
        x_bow = x_bow + WANDER_X_M * _wander(n, seed, "violin bow place", WANDER_X_BAND_HZ)
        x_bow = np.maximum(x_bow, 0.02 * speaking.a)
    # the ribbon's nearest hair can't pass the bridge (a harmonic's short segment, a high note
    # at f): the contact's middle at least BOW_MIN_X_M from it
    x_bow = np.maximum(x_bow, BOW_MIN_X_M)
    bow_force = bow_f[:, None] * share
    if force_scale is None:
        force_scale = STRING_FORCE
        if force_scale == "z0":
            z = _vn.force_scale()
            force_scale = tuple(a / z[2] for a in z)
    if force_scale is not None:
        bow_force = bow_force * np.asarray(force_scale)[None, :]
    fx = np.stack([tr.a for tr in f_x], axis=1)
    if vibrato:
        rates = None if vib_rate is None else vib_rate.a
        cents = None if vib_cents is None else vib_cents.a
        hand = bool(vibrato_notes)
        fx = fx * (1 + _vibrato(n, seed, rates, cents, hand=hand) * vib_env.a)[:, None]
    noise = signal.sosfilt(
        signal.butter(2, 40 / (FS_SIM / 2), output="sos"),
        rng(seed, "violin bow").standard_normal(n),
    )
    noise *= BOW_NOISE / max(float(np.sqrt(np.mean(noise**2))), 1e-30)
    if STICK_NOISE > 0:
        noise = noise + stick_noise(n, seed)
    if HAIR_NOISE > 0:  # the hair's longitudinal modes in the bow's speed at the contact
        bow_speed = bow_speed * (1 + hair_noise(n, seed))
    rosin = rosin_noise(n, seed) if natural and ROSIN_NOISE > 0 else None
    ctl = Controls(
        bow_speed,
        bow_force,
        x_bow,
        np.stack([tr.a for tr in f_string], axis=1).astype(int),
        fx,
        np.stack([tr.a for tr in f_press], axis=1),
        noise,
        rosin,
    )
    if spicc and SPICC_ROLL > 0:
        ctl.bow_contact = contact
    if spicc and SPICC_LAND_SCALE != 1.0:
        ctl.state_scale = []
        for a, _b, _v, s_ in spicc:
            i0 = max(int(round(a * FS_SIM)) - int(0.05 * FS_SIM), 1)
            on = bow_force[i0:, s_] > 0
            up = np.flatnonzero(on[1:] & ~on[:-1])
            if up.size:
                ctl.state_scale.append((i0 + int(up[0]) + 1, s_, SPICC_LAND_SCALE))
    if pizz or lh_pizz:
        ctl.pluck_string = np.stack([tr.a for tr in pk_string], axis=1).astype(int)
        ctl.pluck_x_m = np.stack([tr.a for tr in pk_x], axis=1)
        ctl.pluck_y_m = np.stack([tr.a for tr in pk_y], axis=1)
        ctl.pluck_press = np.stack([tr.a for tr in pk_press], axis=1)
        ctl.pluck_release_n = np.stack([tr.a for tr in pk_release], axis=1)
    plan.slides = dict(slid)
    return ctl, plan


def tremolo_rate(vel: float) -> float:
    """An unmeasured tremolo's strokes a second at a velocity (``TREMOLO_RATE``, linear)."""
    xs, ys = zip(*TREMOLO_RATE, strict=True)
    return float(np.interp(vel, xs, ys))


def bowed_tremolo(
    speed: np.ndarray,
    force: np.ndarray,
    vel: np.ndarray,
    t0: float,
    t1: float,
    rate: float | None,
) -> None:
    """The bow's speed over [t0, t1] (in place) as a bowed tremolo: a whole odd number of strokes,
    the position a sine whose mean speed is the map's at the note's velocity (``TREMOLO_LAW``),
    starting where the stroke before has turned (a bow change at t0 runs
    through zero first) in the direction the player's plan gave the note; after t1 the bow rests
    until the next stroke's own turn (or eases into a slurred note's speed)."""
    n = speed.size
    i0, i1 = int(round(t0 * FS_SIM)), min(int(round(t1 * FS_SIM)), n)
    if i1 - i0 < int(0.02 * FS_SIM):
        return
    look = int(0.05 * FS_SIM)
    z = np.flatnonzero(np.abs(speed[i0 : i0 + look]) <= 1e-12)
    j0 = i0 + (int(z[0]) if z.size else 0)
    after = speed[min(j0 + int(0.03 * FS_SIM), n - 1)]
    sign = 1.0 if after >= 0 else -1.0
    v = float(vel[min(j0 + 1, n - 1)])
    r = tremolo_rate(v) if rate is None else rate
    span = (i1 - j0) / FS_SIM
    n_strokes = max(1, 2 * int(round((span * r - 1) / 2)) + 1)
    r = n_strokes / span
    if TREMOLO_LAW == "accel":
        acc = TREMOLO_ACCEL * dynamics(v)[0] / dynamics(TREMOLO_ACCEL_REF_VEL)[0]
        peak = acc / (math.pi * r)
    else:  # a sine's mean |v| is 2 / pi of its peak
        peak = 0.5 * math.pi * TREMOLO_SPEED * dynamics(v)[0]
    tau = np.arange(i1 - j0) / FS_SIM
    speed[j0:i1] = sign * peak * np.sin(math.pi * r * tau)
    if TREMOLO_FORCE != 1.0:
        force[j0:i1] *= TREMOLO_FORCE
    rest = speed[i1 : i1 + int(0.1 * FS_SIM)]
    z = np.flatnonzero(np.abs(rest) <= 1e-12)
    if z.size:
        speed[i1 : i1 + int(z[0])] = 0.0
    elif rest.size:
        k = min(int(0.03 * FS_SIM), rest.size)
        speed[i1 : i1 + k] *= np.arange(k) / k


# Off-the-string strokes (docs/VIOLIN_PLAN.md "Off-the-string strokes"): the bow's vertical
# motion. Askenfelt & Guettler, "The bouncing bow: an experimental study", CASJ 3(6) II, 3-8,
# 1998 (web: https://knutsacoustics.com/files/the-bouncing-bow.pdf): the bow a rigid stick turning
# about the frog, its hair a tensioned string pressed at the contact; their f_BNC =
# sqrt(T r / (1 - r / L) / J) / 2 pi follows the measured bounce up to 2/3 of the bow (Fig. 2:
# 12.5 Hz at 310 mm, 16 at 390 mm at T 55 N). Guettler, "Some Physical Properties of the Modern
# Violin Bow" (CISM lecture, web: https://knutsacoustics.com/files/some-bow-properties-cism.pdf,
# pp. 6-9): a 60 g bow balancing at 190 mm, J 0.0053 kg m^2 about the frog, hair 60 N over 0.65
# m; the string's static stiffness T_s L_s / (x (L_s - x)) in series with the hair (14.7 Hz on a
# rigid string at 0.35 m, 13.7 on the E, 13.0 on the G). So the contact point is a mass J / r^2
# on the hair and the string in series, the bow's weight share M g r_cm / r pressing it.
BOW_J_KG_M2 = 0.0053
BOW_MASS_KG = 0.060
BOW_BALANCE_M = 0.19
HAIR_TENSION_N = 60.0
HAIR_LENGTH_M = 0.65
# The bounce mode's Q hand-held (A & G 1998: 15-20; 30-50 on a steel axis): the contact's damping
BOUNCE_Q = 17.0
# Where on the hair spiccato is played: "the typical spiccato point (the midpoint to 2-3 cm
# outside it)", ~10 cm inside the centre of percussion (A & G 1998); Guettler's example 0.35 m.
# None: by the note rate, where the bounce runs ``SPICC_ABOVE_RATE_HZ`` above it (A & G 1998: for
# an 11 Hz spiccato six players chose points bouncing at 13.7-14.5 Hz, and their machine imitated
# a player best driven 2-3 Hz below the bounce; extended here to slower notes, provisional),
# between ``SPICC_HAIR_RANGE_M``
SPICC_HAIR_M: float | None = None
SPICC_ABOVE_RATE_HZ = 2.5
SPICC_HAIR_RANGE_M = (0.10, 0.45)
# The contact's peak force over the sustained map's at the note's dynamic: Demoucron (Vienna
# Talk 2010, Fig. 4, web: https://viennatalk.mdw.ac.at/papers/Pap_01_50_Demoucron.pdf) measured
# sautillé's median peak force at 90 bpm p 0.22 / mf 0.65 / f 2.1 N, ~2x the map's 0.11 / 0.35 /
# 0.93 at each dynamic
SPICC_PEAK = 2.0
# The bow's own weight presses at most this share of the peak (the hand holds the rest up):
# Askenfelt & Guettler's mechanical spiccato, a static 0.5 N under a 2 N peak (provisional)
SPICC_STATIC_SHARE = 0.25
# The stroke's peak speed per velocity: Demoucron's 90 bpm medians, p 8 / mf 33 / f 76 cm/s
# (velocity 0.3 / 0.5 / 0.7); beyond, held
SPICC_SPEED = ((0.3, 0.08), (0.5, 0.33), (0.7, 0.76))
# The force's lag behind the bow's speed: Guettler & Askenfelt, "On the kinematics of spiccato
# and ricochet bowing", CASJ 3(6) II, 9-15, 1998: 53 degrees of the force's cycle (40 gave noisy
# attacks; more, many); the force's cycle here twice the contact's length. -153 since session 17
# (the user's call): the bow turning at the landing, Guettler's clean pattern (a) (his thesis,
# Paper III's introduction): the odd / even dip 4.4 -> 7.7 dB (the violinist 12.4), the colour x
# 1.10 -> 0.78 (his 0.85), the fall 95 -> 112 ms (his 62) (docs/VIOLIN_PLAN.md "Spiccato's
# landing"). 53 is the measured lag of a bow turning in the air.
SPICC_LAG_DEG = -153.0
# A study (session 17, off): spiccato's bow-bridge distance as this factor on the sustained map's
# beta (no source measures spiccato's distance: Demoucron's sautille figure names the panel but
# prints force and speed only). The minimum bow force grows as 1 / beta^2 toward the bridge, so a
# factor < 1 tests whether a landing whose rising force passes under it double-slips (the
# violinist's two-slip landings, docs/VIOLIN_PLAN.md "Spiccato's landing, the bow's distance").
SPICC_BETA = 1.0
# The hairs landing one by one (docs/VIOLIN_PLAN.md "Off-the-string strokes"): during a contact the
# share of the ribbon touching grows with the force, all of it at SPICC_ROLL times the contact's
# peak (``engine.Controls.bow_contact``: the tilted bow's fingerboard-side edge first). 0: the
# ribbon lands at once (session 13).
SPICC_ROLL = 0.0


def bounce_contact(hair_m: float, x_bow_m: float, tension_n: float, length_m: float):
    """(mass at the contact kg, contact stiffness N/m, the bow's weight there N): the rigid
    bow turning about the frog on the hair in series with the string (``BOW_*``, ``HAIR_*``)."""
    r = min(max(hair_m, 0.05), HAIR_LENGTH_M - 0.05)
    k_hair = HAIR_TENSION_N * HAIR_LENGTH_M / (r * (HAIR_LENGTH_M - r))
    k_str = string_stiffness_n_m(tension_n, length_m, x_bow_m)
    k = 1.0 / (1.0 / k_hair + 1.0 / k_str)
    return BOW_J_KG_M2 / r**2, k, BOW_MASS_KG * 9.81 * BOW_BALANCE_M / r


# The hair's own mass (docs/VIOLIN_PLAN.md "Off-the-string strokes"): A & G 1998 Fig. 5 measured
# a landing's force rising at 0.12-0.23 N/ms with a 150 Hz ripple, where the rigid bow gives
# ~0.078 N/ms (their 12 Hz drive, 0.25 m/s landing); the ribbon (Guettler's 4.2-6 g at 60 N)
# pinned by the string has its segments' first mode near 136 Hz. So a second mass between the
# string and the rigid bow: the contact stiffness BOUNCE_SLOPE x the rigid one (the middle of
# 1.5-3), the link to the bow the rest of the hair's compliance (the static stiffness, so the
# bounce, unchanged), its mass setting the ripple's BOUNCE_RIPPLE_HZ in contact, Q
# BOUNCE_RIPPLE_Q (their pivoted bow's 157 / 169 Hz modes, Q ~30, Fig. 6). 0: the rigid bow.
BOUNCE_SLOPE = 2.2
BOUNCE_RIPPLE_HZ = 150.0
BOUNCE_RIPPLE_Q = 30.0


def bounce_pulse(m: float, k: float, f0: float, v_land: float, q: float = BOUNCE_Q):
    """The contact force of one landing (N per sample at FS_SIM) until the bow leaves: the mass
    ``m`` arriving at ``v_land`` (m/s, downward) on the spring ``k`` with the bounce's damping
    (Q ``q``), pressed by ``f0``; the contact pushes only (released when its force reaches 0)."""
    dt = 1.0 / FS_SIM
    c = math.sqrt(k * m) / q
    if BOUNCE_SLOPE > 1.0:
        return _bounce_pulse_hair(m, k, f0, v_land, c, dt)
    y, v = 0.0, -v_land
    out = []
    for _ in range(int(0.5 * FS_SIM)):
        fc = -k * y - c * v if y < 0.0 else 0.0
        if out and fc <= 0.0:
            break
        fc = max(fc, 0.0)
        v += (fc - f0) / m * dt
        y += v * dt
        out.append(fc)
    return np.array(out)


def _bounce_pulse_hair(m, k, f0, v_land, c, dt):
    """``bounce_pulse`` with the hair's mass (``BOUNCE_SLOPE``): the contact kc = BOUNCE_SLOPE k
    from the string to the hair's mass m2, the link ks (1 / k = 1 / kc + 1 / ks) to the bow."""
    kc = BOUNCE_SLOPE * k
    ks = 1.0 / (1.0 / k - 1.0 / kc)
    w2 = 2 * math.pi * BOUNCE_RIPPLE_HZ
    m2 = (kc + ks) / (w2 * w2)
    cs = math.sqrt((kc + ks) * m2) / BOUNCE_RIPPLE_Q
    y1, v1, y2, v2 = 0.0, -v_land, 0.0, -v_land
    out = []
    for _ in range(int(0.5 * FS_SIM)):
        fc = -kc * y2 - c * v2 if y2 < 0.0 else 0.0
        if out and fc <= 0.0:
            break
        fc = max(fc, 0.0)
        fl = ks * (y1 - y2) + cs * (v1 - v2)  # the link's pull on the hair (down when y1 < y2)
        v2 += (fc + fl) / m2 * dt
        v1 += (-fl - f0) / m * dt
        y2 += v2 * dt
        y1 += v1 * dt
        out.append(fc)
    return np.array(out)


def landing_speed(m: float, k: float, f0: float, peak: float) -> float:
    """The landing speed whose undamped peak is ``peak``: f0 + sqrt(f0^2 + v^2 k m)."""
    return math.sqrt(max((peak - f0) ** 2 - f0 * f0, 0.0) / (k * m))


def spiccato_hair_m(rate_hz: float, x_bow_m: float, tension_n: float, length_m: float) -> float:
    """The place on the hair (from the frog) for notes at ``rate_hz`` (``SPICC_HAIR_M`` or the
    rule ``SPICC_ABOVE_RATE_HZ``): the bounce rises toward the tip, so a bisection."""
    if SPICC_HAIR_M is not None:
        return SPICC_HAIR_M
    target = rate_hz + SPICC_ABOVE_RATE_HZ
    lo, hi = SPICC_HAIR_RANGE_M

    def f(r: float) -> float:
        m, k, _w = bounce_contact(r, x_bow_m, tension_n, length_m)
        return math.sqrt(k / m) / (2 * math.pi)

    if f(lo) >= target:
        return lo
    if f(hi) <= target:
        return hi
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if f(mid) < target else (lo, mid)
    return 0.5 * (lo + hi)


def spiccato_speed(vel: float) -> float:
    xs, ys = zip(*SPICC_SPEED, strict=True)
    return float(np.interp(vel, xs, ys))


def bounced_bow(
    speed: np.ndarray,
    force: np.ndarray,
    notes: list[tuple[float, float, float, int]],
    x_bow: np.ndarray,
    tensions_n,
    lengths: np.ndarray,
    next_on: list[float] | None = None,
    keep_dir: list[bool] | None = None,
) -> list[dict]:
    """Spiccato notes (t0, t1, velocity, string), in place: each note's stroke a half sine of
    speed alternating in direction (``keep_dir[j]``: note j goes on in the previous note's
    direction, a flying staccato's notes under one slur), the bow off the string but for one
    contact per note: it lands
    at t0 (``bounce_pulse``: ``bounce_contact`` at ``spiccato_hair_m``, the peak ``SPICC_PEAK``
    x the map's force at the velocity, the weight's share at most ``SPICC_STATIC_SHARE`` of it)
    and is caught as it leaves (off the string until the next note, ``next_on``); the stroke's
    speed peaks ``SPICC_LAG_DEG`` of the force's cycle before the force does (``SPICC_SPEED``).
    Returns each contact's figures."""
    n = speed.size
    info = []
    sign = 1.0
    for j, (t0, t1, vel, s) in enumerate(notes):
        i0 = int(round(t0 * FS_SIM))
        if i0 >= n:
            break
        if j > 0 and not (keep_dir is not None and keep_dir[j]):
            sign = -sign
        ten = 1.0 if tensions_n is None else tensions_n[s]
        r_h = spiccato_hair_m(1.0 / max(t1 - t0, 1e-3), float(x_bow[i0]), ten, float(lengths[i0]))
        m, k, w = bounce_contact(r_h, float(x_bow[i0]), ten, float(lengths[i0]))
        peak = SPICC_PEAK * dynamics(vel)[1]
        f0 = min(w, SPICC_STATIC_SHARE * peak)
        pulse = bounce_pulse(m, k, f0, landing_speed(m, k, f0, peak))
        kp = int(np.argmax(pulse)) if pulse.size else 0
        lag = SPICC_LAG_DEG / 360.0 * 2 * pulse.size / FS_SIM
        tc = t0 + kp / FS_SIM - lag  # the stroke's speed peak
        dur = t1 - t0
        a = max(int(round((tc - dur / 2) * FS_SIM)), 0)
        b = min(int(round((tc + dur / 2) * FS_SIM)), n)
        tau = (np.arange(a, b) / FS_SIM - (tc - dur / 2)) / dur
        speed[a:b] = sign * spiccato_speed(vel) * np.sin(np.pi * tau)
        j1 = min(i0 + pulse.size, n)
        t_off = max(t1, next_on[j]) if next_on is not None else t1
        e = min(int(round(t_off * FS_SIM)), n) if math.isfinite(t_off) else n
        force[i0:e] = 0.0
        force[i0:j1] = pulse[: j1 - i0]
        info.append(
            {
                "t": t0,
                "hair_m": r_h,
                "mass_kg": m,
                "k_n_m": k,
                "bounce_hz": math.sqrt(k / m) / (2 * math.pi),
                "contact_s": pulse.size / FS_SIM,
                "peak_n": float(pulse.max()) if pulse.size else 0.0,
            }
        )
    return info


# Ricochet (docs/VIOLIN_PLAN.md "Off-the-string strokes"): the bow thrown once onto the string and
# left to bounce under its own weight, not caught (Guettler & Askenfelt, "On the kinematics of
# spiccato and ricochet bowing", CASJ 3(6) II, 1998: a ricochet's onsets ~95 ms apart, peaks
# 1.4-1.5 N; the rate set by where on the bow it is played). The bounce is ``bounce_contact``'s
# mass on the hair and string (with the hair's mass, ``BOUNCE_SLOPE``) integrated through its
# flights: each contact pushes the bow up, the bow's weight share (``RICOCHET_PRESS`` x it: the
# hand adds nothing, provisional) brings it back, the contact's damping (``BOUNCE_Q``) takes
# energy at each landing, so the bounces shrink and quicken as a dropped bow's do. Played in the
# bow's upper half (``RICOCHET_HAIR_M`` from the frog: provisional, model knowledge); the throw is
# what sets the rate (a harder one flies longer): its first contact's peak solved so the group's
# bounces come at its notes' mean rate (``ricochet_throw``; session 14's first try threw at the
# spiccato's peak, 1.9 N at f, and its bounces flew 240-300 ms, slower than any place could
# make them); the stroke one direction at ``RICOCHET_SPEED`` x the spiccato's peak speed
# (provisional: a ricochet's bow travels on).
RICOCHET_PRESS = 1.0
RICOCHET_HAIR_M = 0.45
RICOCHET_PEAK_RANGE_N = (0.15, 3.0)
RICOCHET_SPEED = 0.64  # 2 / pi: a half sine's mean


def ricochet_train(m: float, k: float, f0: float, v_land: float, seconds: float) -> np.ndarray:
    """The contact force (N per sample at FS_SIM) of a bow landing at ``v_land`` and bouncing
    freely for ``seconds``: ``_bounce_pulse_hair``'s two masses (or the rigid one), not caught."""
    dt = 1.0 / FS_SIM
    c = math.sqrt(k * m) / BOUNCE_Q
    n = int(seconds * FS_SIM)
    out = np.zeros(n)
    if BOUNCE_SLOPE > 1.0:
        kc = BOUNCE_SLOPE * k
        ks = 1.0 / (1.0 / k - 1.0 / kc)
        w2 = 2 * math.pi * BOUNCE_RIPPLE_HZ
        m2 = (kc + ks) / (w2 * w2)
        cs = math.sqrt((kc + ks) * m2) / BOUNCE_RIPPLE_Q
        y1, v1, y2, v2 = 0.0, -v_land, 0.0, -v_land
        for i in range(n):
            fc = max(-kc * y2 - c * v2, 0.0) if y2 < 0.0 else 0.0
            fl = ks * (y1 - y2) + cs * (v1 - v2)
            v2 += (fc + fl) / m2 * dt
            v1 += (-fl - f0) / m * dt
            y2 += v2 * dt
            y1 += v1 * dt
            out[i] = fc
        return out
    y, v = 0.0, -v_land
    for i in range(n):
        fc = max(-k * y - c * v, 0.0) if y < 0.0 else 0.0
        v += (fc - f0) / m * dt
        y += v * dt
        out[i] = fc
    return out


def landings(force: np.ndarray) -> np.ndarray:
    """The samples where a contact starts (the force rising from zero)."""
    on = force > 0.0
    return np.flatnonzero(on & ~np.concatenate([[False], on[:-1]]))


def ricochet_throw(
    rate_hz: float, n_notes: int, m: float, k: float, f0: float
) -> tuple[float, np.ndarray]:
    """The throw (its first contact's undamped peak, N) whose free bounces come at ``rate_hz``
    over ``n_notes`` (their mean interval), by bisection over ``RICOCHET_PEAK_RANGE_N``: a harder
    throw flies longer. Returns (the peak, the train over the notes)."""
    seconds = (n_notes + 1) / rate_hz

    def train(peak: float) -> np.ndarray:
        return ricochet_train(m, k, f0, landing_speed(m, k, f0, peak), seconds)

    def interval(tr: np.ndarray) -> float:
        ls = landings(tr)[:n_notes]
        return float(np.mean(np.diff(ls))) / FS_SIM if ls.size > 1 else math.inf

    # a throw too light stays on the string (no flight): scan, then refine around the nearest
    target = 1.0 / rate_hz
    grid = np.geomspace(*RICOCHET_PEAK_RANGE_N, 14)
    gaps = [interval(train(float(pk))) for pk in grid]
    j = int(np.argmin([abs(g - target) if math.isfinite(g) else math.inf for g in gaps]))
    if not math.isfinite(gaps[j]):
        return float(grid[-1]), train(float(grid[-1]))
    lo = float(grid[max(j - 1, 0)])
    hi = float(grid[min(j + 1, grid.size - 1)])
    for _ in range(8):
        mid = 0.5 * (lo + hi)
        g = interval(train(mid))
        if math.isfinite(g) and g < target:
            lo = mid
        else:
            hi = mid
    pk = 0.5 * (lo + hi)
    return pk, train(pk)


def ricochet_bow(
    speed: np.ndarray,
    force: np.ndarray,
    groups: list[list[tuple[float, float, float, int]]],
    x_bow: np.ndarray,
    tensions_n,
    lengths: np.ndarray,
) -> list[dict]:
    """Ricochet groups (each the notes (t0, t1, velocity, string) of one stroke), in place: the
    bow thrown at the group's first note and left to bounce (``ricochet_train`` at
    ``ricochet_hair_m``) to the group's end, then lifted; the stroke one direction (alternating
    between groups). Returns each group's figures (its landings, peaks)."""
    n = speed.size
    info = []
    sign = 1.0
    for grp in groups:
        t0, t_end = grp[0][0], grp[-1][1]
        vel, s = grp[0][2], grp[0][3]
        i0 = int(round(t0 * FS_SIM))
        if i0 >= n:
            break
        ten = 1.0 if tensions_n is None else tensions_n[s]
        rate = len(grp) / max(t_end - t0, 1e-3)
        r_h = RICOCHET_HAIR_M
        m, k, w = bounce_contact(r_h, float(x_bow[i0]), ten, float(lengths[i0]))
        f0 = RICOCHET_PRESS * w
        peak, _tr = ricochet_throw(rate, len(grp), m, k, f0)
        e = min(int(round(t_end * FS_SIM)), n)
        tr = ricochet_train(m, k, f0, landing_speed(m, k, f0, peak), (e - i0) / FS_SIM)
        # the last contact let finish, then the bow lifted (no landing after the group's end)
        ls = landings(tr)
        cut = tr.size
        if ls.size and ls[-1] > 0:
            last = ls[-1]
            off = np.flatnonzero(tr[last:] <= 0.0)
            cut = last + (int(off[0]) if off.size else tr.size - last)
        force[i0:e] = 0.0
        force[i0 : i0 + cut] = tr[:cut]
        a, b = max(i0 - int(0.02 * FS_SIM), 0), e
        speed[a:b] = sign * RICOCHET_SPEED * spiccato_speed(vel)
        sign = -sign
        info.append(
            {
                "t": t0,
                "hair_m": r_h,
                "bounce_hz": math.sqrt(k / m) / (2 * math.pi),
                "throw_peak_n": round(peak, 3),
                "landings_s": [round(float(x) / FS_SIM, 4) for x in ls],
                "peaks_n": [
                    round(float(tr[x : (ls[j + 1] if j + 1 < ls.size else cut)].max()), 3)
                    for j, x in enumerate(ls)
                ],
            }
        )
    return info


BOW_NOISE = 0.02  # the arm's force tremor below 40 Hz, relative rms: provisional
# The stick's modes in the bow force (docs/VIOLIN_PLAN.md "The stick's modes", a study option): the
# pivoted bow's modes above the bounce, Askenfelt & Guettler, "The bouncing bow", CASJ 3(6) II,
# 1998, Fig. 6 (59, 157, 169 Hz; "Q-values ... of the order of 30"), each driven by white noise
# (as if the friction's irregular part drove them: an open-loop upper bound, not the coupling),
# their sum the bow force's relative rms ``STICK_NOISE``. 0: none.
STICK_MODES_HZ = (59.0, 157.0, 169.0)
STICK_Q = 30.0
STICK_NOISE = 0.0


def stick_noise(n: int, seed: int) -> np.ndarray:
    """``STICK_NOISE`` as a relative force fluctuation through the stick's modes."""
    g = rng(seed, "violin stick")
    out = np.zeros(n)
    for f in STICK_MODES_HZ:
        b, a = signal.iirpeak(f, STICK_Q, fs=FS_SIM)
        out += signal.lfilter(b, a, g.standard_normal(n))
    return out * STICK_NOISE / max(float(np.sqrt(np.mean(out**2))), 1e-30)


# The hair's own longitudinal modes (docs/VIOLIN_PLAN.md "The hair's longitudinal modes", a
# study option): the ribbon is a massless spring in the engine (``violin.HAIR_K_N_M``); with its
# mass, each half of the hair, clamped at the frog or the tip and driven at the contact, has
# quarter-wave modes c / (4 L) (2 k + 1), c = sqrt(E / rho). Provisional, model knowledge: horse
# hair (keratin) E ~5 GPa (``violin.HAIR_K_N_M``'s), rho ~1300 kg/m^3: c ~1960 m/s; at the bow's
# middle (L = 0.325 m) 1.5, 4.5, 7.5 kHz; Q ~20 (a keratin fibre's loss factor ~0.05). Each mode
# driven by white noise (an open-loop upper bound, as ``STICK_NOISE``), their sum the bow speed's
# relative rms ``HAIR_NOISE``.
HAIR_E_PA = 5.0e9
HAIR_RHO_KG_M3 = 1300.0
HAIR_PLACE_M = 0.325  # the contact's distance from the frog (the bow's middle)
HAIR_MODE_Q = 20.0
HAIR_MODES = 3  # odd quarter-wave modes per half
HAIR_NOISE = 0.0


def hair_modes_hz(place_m: float = HAIR_PLACE_M) -> list[float]:
    """The hair's quarter-wave modes seen at the contact: each half, frog side and tip side."""
    c = math.sqrt(HAIR_E_PA / HAIR_RHO_KG_M3)
    out = []
    for half in (place_m, HAIR_LENGTH_M - place_m):
        out += [c / (4 * half) * (2 * k + 1) for k in range(HAIR_MODES)]
    return [f for f in out if f < 0.45 * FS_SIM]


def hair_noise(n: int, seed: int) -> np.ndarray:
    """``HAIR_NOISE`` as a relative bow-speed fluctuation through the hair's modes."""
    g = rng(seed, "violin hair")
    out = np.zeros(n)
    for f in hair_modes_hz():
        b, a = signal.iirpeak(f, HAIR_MODE_Q, fs=FS_SIM)
        out += signal.lfilter(b, a, g.standard_normal(n))
    return out * HAIR_NOISE / max(float(np.sqrt(np.mean(out**2))), 1e-30)


# The vibrato, measured on the CNSM recordings of the Stoppani (session 1, 37 scales: the 25
# of 242 held notes with vibrato; docs/VIOLIN_PLAN.md "VN3: variation"): rate 6.05 Hz, half
# the swing 15.7 c; 4.7 c over a note's first 0.2 s, 17 c after, so the depth starts at 0.3
# and grows over 0.3 s.
VIBRATO_HZ = 6.05
VIBRATO_CENTS = 15.7
VIBRATO_START = 0.3
VIBRATO_ONSET_S = 0.3
# A per-note vibrato (``perform(vibrato_notes=)``) is shaped as Elman's hand, measured cycle by
# cycle on his 1919 Meditation (24 notes of 0.6 s or more, 386 half cycles; docs/VIOLIN_PLAN.md
# "Elman's vibrato, as a hand"): nothing while the hand shifts; from its arrival the depth grows
# as 1 - (1 - VIBRATO_ARRIVE) exp(-t / VIBRATO_GROW_S) (his swing 22 c in the first 0.1 s, 29 by
# 0.2, 31 by 0.3, 34 after: 0.64, 0.84, 0.92 of full); it narrows linearly to VIBRATO_END over
# the note's last VIBRATO_END_S (27 c in the last 0.2 s, 22 in the last 0.1). Each cycle's period
# varies independently (his successive periods uncorrelated, sd 9-14 % with the measure's own
# noise in it: VIBRATO_PERIOD_SD below that) and its swing as an AR(1) per cycle (sd 15-21 %,
# lag-1 correlation 0.33). The per-cycle sd's are upper bounds (the recording's noise is in
# them): provisional.
VIBRATO_ARRIVE = 0.55
VIBRATO_GROW_S = 0.12
VIBRATO_END = 0.65
VIBRATO_END_S = 0.2
VIBRATO_PERIOD_SD = 0.08
VIBRATO_SWING_SD = 0.17
VIBRATO_SWING_RHO = 0.33
# The bow's wander within a stroke, measured on the CNSM motion capture (the Stoppani's
# player, phase 2, "Open_strings" takes 1-2: 17 strokes of 2.4-3.1 s at 18-29 cm/s, each less
# its first and last 0.25 s and a quadratic trend): the speed's sd 8.6 % (median; 5.2-13.7),
# its power's median frequency 1.4 Hz (0.5-2.9); the distance from the bridge's sd 1.7 mm
# (0.9-3.6), slower (a median ~0.5 Hz, Welch's resolution). The force isn't measured:
# provisional, as the speed's, independent.
WANDER_SPEED = 0.086
WANDER_FORCE = 0.086
WANDER_X_M = 1.7e-3
WANDER_BAND_HZ = (0.3, 2.5)
WANDER_X_BAND_HZ = (0.1, 1.0)
# Each stopped note's placement error: the sd of the same player's repeats of one stopped
# note in the CNSM Stoppani scales (session 1: 171 notes in 63 player-note groups, each held
# note's mean pitch; it includes the pitch tracker's ~1 c; docs/VIOLIN_PLAN.md "VN3")
INTONATION_CENTS = 10.6


# The friction's fluctuation at each of the bow's contact points (the rosin's grain under the
# hair), relative rms; it acts only with a ribbon bow (``engine.BowModel``). VN3: on the point
# bow with the friction curve a tenth of a real violin's hiss knocks Helmholtz motion into
# multiple slipping. VN4, on the ribbon with thermal friction (docs/VIOLIN_PLAN.md): fitted on
# the open D from a key against Iowa's open D (its floor between harmonics -40 / -23 / -5 dB re
# them at 1-2 / 2-4 / 4-8 kHz, and its spectrum above 2.5 kHz): a fluctuation below 1 kHz
# jitters each slip and the stick-slip spreads it over the whole band (-30 / -25 / -16 at 0.1,
# -24 / -20 / -13 at 0.2, the top within 4-5 dB rms), where one flat to 12 kHz brightened the
# top 4-9 dB past the recordings; 0.1 keeps Helmholtz motion as often as no hiss (0.15 lost
# some held notes). Provisional: the rosin's grain isn't measured. Since 2026-12-01 (the user's
# call, docs/VIOLIN_PLAN.md "The bow's noise"): Iowa's floor between harmonics is its recording's
# background (its quietest 0.1 s at the in-note floor), so 0.1 fitted a room; 0.03 puts the
# ordinary note's floor on the Philharmonia violinist's at 1-4 kHz (-38 to -41 dB vs his -39 / -40;
# his gated files an upper bound on the violin's own).
ROSIN_NOISE = 0.03
ROSIN_BAND_HZ = (50.0, 1000.0)
ROSIN_POINTS = 4  # engine.BowModel.max_points


def rosin_noise(n: int, seed: int, level: float | None = None, band_hz=None) -> np.ndarray:
    """Each contact point's own fluctuation of its friction, (n, ROSIN_POINTS), rms
    ``level`` (default ROSIN_NOISE), band-limited to ``band_hz`` (ROSIN_BAND_HZ)."""
    level = ROSIN_NOISE if level is None else level
    band_hz = ROSIN_BAND_HZ if band_hz is None else band_hz
    sos = signal.butter(2, band_hz, "bandpass", fs=FS_SIM, output="sos")
    out = np.zeros((n, ROSIN_POINTS))
    for m in range(ROSIN_POINTS):
        y = signal.sosfilt(sos, rng(seed, f"violin rosin {m}").standard_normal(n))
        out[:, m] = level * y / max(float(np.std(y)), 1e-30)
    return out


def _wander(n: int, seed: int, name: str, band_hz=WANDER_BAND_HZ) -> np.ndarray:
    """A slow fluctuation, unit rms, band-limited to ``band_hz`` (second-order Butterworth),
    from its own seeded stream."""
    fs_lo = 200.0
    m = int(n / FS_SIM * fs_lo) + 4
    x = rng(seed, name).standard_normal(m + 2000)
    y = signal.sosfilt(signal.butter(2, band_hz, "bandpass", fs=fs_lo, output="sos"), x)[2000:]
    y /= max(float(np.std(y)), 1e-30)
    t = np.arange(n) / FS_SIM
    return np.interp(t, np.arange(m) / fs_lo, y)


def _vibrato(
    n: int,
    seed: int,
    rate_hz: np.ndarray | None = None,
    cents: np.ndarray | None = None,
    hand: bool = False,
) -> np.ndarray:
    """The rolling finger's relative position (all fingers alike): a sine of VIBRATO_HZ (or the
    per-sample ``rate_hz``), its rate drifting a few %, half its swing VIBRATO_CENTS (or the
    per-sample ``cents``). ``hand``: each cycle's period and swing irregular as a hand's
    (``VIBRATO_PERIOD_SD``, ``VIBRATO_SWING_*``), in place of the drift."""
    if hand:
        g = rng(seed, "violin vibrato cycles")
        rate = np.broadcast_to(VIBRATO_HZ if rate_hz is None else rate_hz, (n,))
        nominal = np.cumsum(rate) / FS_SIM  # cycles at the nominal rate
        k_max = int(nominal[-1]) + 2
        period = np.clip(1.0 + VIBRATO_PERIOD_SD * g.standard_normal(k_max), 0.7, 1.3)
        cyc = np.cumsum(rate / period[np.floor(nominal).astype(int)]) / FS_SIM
        e = g.standard_normal(k_max)
        ar = np.empty(k_max)
        ar[0] = e[0]
        rho = VIBRATO_SWING_RHO
        for i in range(1, k_max):
            ar[i] = rho * ar[i - 1] + math.sqrt(1 - rho * rho) * e[i]
        swing_k = np.clip(1.0 + VIBRATO_SWING_SD * ar, 0.4, 1.6)
        swing = (VIBRATO_CENTS if cents is None else cents) * np.interp(
            cyc, np.arange(k_max), swing_k
        )
        return (2.0 ** (swing / 1200 * np.sin(2 * math.pi * cyc)) - 1.0) * -1.0
    g = rng(seed, "violin vibrato")
    drift = signal.sosfilt(signal.butter(1, 2 / (FS_SIM / 2), output="sos"), g.standard_normal(n))
    drift *= 0.04 / max(float(np.std(drift)), 1e-30)
    rate = VIBRATO_HZ if rate_hz is None else rate_hz
    phase = 2 * math.pi * np.cumsum(rate * (1 + drift)) / FS_SIM
    swing = VIBRATO_CENTS if cents is None else cents
    return (2.0 ** (swing / 1200 * np.sin(phase)) - 1.0) * -1.0


# a finger's resting place in the hand's frame, semitones above the position ``base`` (the first
# finger at base + 1 as ``finger_of``; then a whole tone, a semitone, a whole tone: first
# position's pattern on the A string, B C# D E; provisional, model knowledge). Until session 22
# each finger sat a semitone under ``finger_of``'s ({1: 0, 2: 2, 3: 4, 4: 5}), so a shift's guiding
# finger landed a semitone short
TETRA = {1: 1, 2: 3, 3: 4, 4: 6}
