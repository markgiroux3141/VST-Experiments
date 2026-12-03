"""The clarinet taken apart and put back together (docs/CLARINET_DEPTH_PLAN.md, 2026-12-03).

Each part of the single-reed instrument tested alone against its own reference, then on a
plain cylinder whose answer is known, then reassembled. Nothing here is imported by the
instruments; nothing here changes ``air.py`` or ``clarinet.py`` (whose bytes key cached tunings):
experiments set ``air``'s module constants inside context managers and restore them.

- ``theory``: the elementary model in dimensionless form, its iterated map on a cylinder with
  frequency-independent losses and an ideal open end (exact for that idealization), and the
  published thresholds (Taillard & Kergomard 2015; Silva, Kergomard, Vergez & Gilbert 2008);
- ``reed``: the reed alone (D1, D2): its steady flow against the pressure difference, and the
  engine's own reed equations driven by prescribed mouth and mouthpiece pressures (checked to
  reproduce the coupled engine's reed exactly when given its pressures);
- ``measures`` (D0): what every rung is measured by (growth rate and linear threshold, the
  bifurcation diagram by a staircase up and down, onset kind and hysteresis, the regime, beating,
  the noise between harmonics).
"""
