"""The expression (swell) pedal from a real recording (docs/NOVACHORD_PLAN.md "Less perfect",
fourth round): a performance on the recording's timeline (perform_from_recording.py) is
rendered once with the pedal held (pass 1); the pedal then makes up the difference between the
recording's loudness and that render's, smoothed as a foot moves (pass 2).

The pedal is a condenser in the preamplifier (EXPRESSION, `expression_c_f`): our model's law
is 20 log10(C / 150 pF) dB quieter, flat in frequency (measured on a held chord, 25-500 pF:
+15.5 to -10.4 dB). A move is written when the pedal has moved 0.5 dB, at most every 0.1 s.

Loudness is measured above `--highpass-hz` (200 Hz): a foot moves every note alike, and the
bass's fundamentals (where the recording's console and camera lose most) don't steer it.

A foot has a reach and a speed (the fifth round: the user heard the fourth's swell as chaotic,
-10 to +14 dB at up to 50 dB/s, mostly where the transcription missed notes and the pedal made
them up): the swell is held within +-`--max-db` (6 dB) of mid-pedal and moves at most
`--slew-db-s` (8 dB/s).

usage: python swell_from_recording.py REAL PASS1.wav NOTES.json OUT.json [--smooth-s 0.6]
           [--depth 1.0] [--highpass-hz 200] [--max-db 6] [--slew-db-s 8]
"""

import json
import sys

import numpy as np
import soundfile as sf
from scipy import signal

C_MID_F, C_MIN_F, C_MAX_F = 150e-12, 25e-12, 500e-12
HOP_S = 0.05


def contour(path, smooth_s, highpass_hz):
    x, fs = sf.read(path, dtype="float64", always_2d=True)
    x = x.mean(axis=1)
    if highpass_hz > 0:
        x = signal.sosfilt(signal.butter(4, highpass_hz, "high", fs=fs, output="sos"), x)
    n = int(HOP_S * fs)
    k = len(x) // n
    p = np.mean(x[: k * n].reshape(k, n) ** 2, axis=1)
    w = max(1, int(smooth_s / HOP_S))
    ps = np.convolve(p, np.ones(w) / w, mode="same")
    return 10 * np.log10(ps + 1e-20)


def main():
    args = sys.argv[1:]
    real, pass1, notes_path, out = args[:4]
    smooth = float(args[args.index("--smooth-s") + 1]) if "--smooth-s" in args else 0.6
    depth = float(args[args.index("--depth") + 1]) if "--depth" in args else 1.0
    hp = float(args[args.index("--highpass-hz") + 1]) if "--highpass-hz" in args else 200.0
    max_db = float(args[args.index("--max-db") + 1]) if "--max-db" in args else 6.0
    slew = float(args[args.index("--slew-db-s") + 1]) if "--slew-db-s" in args else 8.0
    lr, lo = contour(real, smooth, hp), contour(pass1, smooth, hp)
    n = min(len(lr), len(lo))
    lr, lo = lr[:n], lo[:n]
    # only where both sound (above 40 dB under their loud level); else hold
    on = (lr > np.percentile(lr, 95) - 40) & (lo > np.percentile(lo, 95) - 40)
    g = np.where(on, lr - lo, np.nan)
    g -= np.nanmedian(g)
    for i in range(n):  # hold through silences
        if np.isnan(g[i]):
            g[i] = g[i - 1] if i else 0.0
    w = max(1, int(smooth / HOP_S))
    g = np.convolve(np.pad(g, w, mode="edge"), np.ones(w) / w, mode="same")[w:-w] * depth
    g = np.clip(g, -max_db, max_db)
    for i in range(1, n):  # the foot's speed
        g[i] = g[i - 1] + np.clip(g[i] - g[i - 1], -slew * HOP_S, slew * HOP_S)
    c = np.clip(C_MID_F * 10 ** (-g / 20), C_MIN_F, C_MAX_F)
    gain = -20 * np.log10(c / C_MID_F)
    knobs, last_db, last_t = [], None, -1.0
    for i in range(n):
        t = i * HOP_S
        if last_db is None or (abs(gain[i] - last_db) >= 0.5 and t - last_t >= 0.1):
            knobs.append([round(t, 3), {"expression_c_f": float(f"{c[i]:.4g}")}])
            last_db, last_t = gain[i], t
    d = json.load(open(notes_path))
    d["knobs"] = knobs
    json.dump(d, open(out, "w"))
    print(
        f"{out}: {len(knobs)} pedal moves; swell {np.percentile(gain, 5):+.1f} to"
        f" {np.percentile(gain, 95):+.1f} dB (5-95 %),"
        f" {np.mean(c <= C_MIN_F * 1.001):.0%} at the floor"
    )


if __name__ == "__main__":
    main()
