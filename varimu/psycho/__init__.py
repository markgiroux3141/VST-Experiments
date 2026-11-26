"""Psychoacoustic experiments (docs/PSYCHOACOUSTIC_DEVICES.md): PA4, the loudness signature, and
PA2, the masked release, as plain-DSP prototypes and measurements.

Nothing here is a device or goes in a circuit: the genome stays physical (CLAUDE.md, Hard
rules). These prototypes say whether a behaviour is worth building from parts (INVENTED_DEVICES.md,
"How to design one", step 5). Outside the render cache key. The hearing models come from MOSQITO
(the `psycho` extra): ISO 532-1 (Zwicker, time-varying) and ECMA-418-2 (Sottek's hearing model).
Everything runs at 48 kHz, ECMA-418-2's rate.
"""

FS = 48_000
