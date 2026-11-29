"""A file cut to an electrical 78 (Western Electric recorder) and played on a Victor
Orthophonic, as scripts/gramophone_study.py's `played` variant, written where asked (no
reports touched).

usage: python cut78.py IN.wav OUT.wav [PLAYER] [--variant played|worn]
"""

import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import sys
import time

import numpy as np
import soundfile as sf

from varimu.phono import gramophone as gr

args = [a for a in sys.argv[1:] if not a.startswith("--")]
src, dst = args[0], args[1]
player = args[2] if len(args) > 2 else "victor_orthophonic"
variant = sys.argv[sys.argv.index("--variant") + 1] if "--variant" in sys.argv else "played"
VARIANTS = {
    "played": {"surface": 1, "motion": 1, "damage": None, "needle_sides": 0.0},
    "worn": {
        "surface": 1,
        "motion": 1,
        "damage": {"dust_per_m": 25.0, "scratches": 2.0},
        "needle_sides": 1.5,
    },
}
cfg = VARIANTS[variant]

x, fs = sf.read(src, dtype="float64", always_2d=True)
x = x.mean(axis=1).copy()
fade = int(0.02 * fs)
ramp = np.linspace(0, 1, fade)
x[:fade] *= ramp
x[-fade:] *= ramp[::-1]

rec_spec, play_spec = gr.load("victor_orthophonic"), gr.load(player)
t0 = time.time()
rec = gr.record(rec_spec, x, fs, motion_seed=cfg["motion"])
gr.surface(rec, rec_spec, cfg["surface"])
if cfg["damage"] is not None:
    gr.age(rec, dict(rec_spec["damage"], **cfg["damage"]), 1)
r = play_spec["record"]
w = 2 * np.pi * play_spec["player"]["rpm"] / 60.0
side = play_spec["soundbox"]["side_s"] * w * 0.5 * (r["outer_radius_m"] + r["inner_radius_m"])
pb = gr.play(play_spec, rec, motion_seed=cfg["motion"], needle_played_m=cfg["needle_sides"] * side)
p = pb.pressure_pa[rec.lead_in_samples :]
y = gr.to_output_rate(p, pb.fs_hz, 96000)
rms = np.sqrt(np.mean(y**2)) or 1.0
y = y * 10 ** (-20 / 20) / rms
peak = np.max(np.abs(y))
if peak > 0.99:
    y = y / peak * 0.99
sf.write(dst, y.astype(np.float32), 96000)
print(f"{dst}: {len(y) / 96000:.1f} s, {time.time() - t0:.0f} s wall ({variant}, {player})")
