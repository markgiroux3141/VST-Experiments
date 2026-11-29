"""Line a real recording of a song up with its MIDI, by harmony (docs/NOVACHORD_PLAN.md "Less
perfect", fourth round): chroma from the recording's spectrum and from the MIDI's notes, then
dynamic time warping. Writes the path (MIDI seconds -> recording seconds) and a plot.

usage: python align.py REAL.wav|flac NOTES.json OUT.json [--plot OUT.png]

The path is monotone in both times (the arrangement played in the same order); a stretch the
two don't share shows as a run along one axis, and the plot shows where.
"""

import json
import sys

import numpy as np
import soundfile as sf
from scipy import signal

HOP_S = 0.05


def chroma_audio(x, fs):
    f, t, z = signal.stft(x, fs, nperseg=8192, noverlap=8192 - int(HOP_S * fs))
    p = np.abs(z) ** 2
    m = (f > 60) & (f < 2000)
    midi = 69 + 12 * np.log2(f[m] / 440)
    pc = np.round(midi).astype(int) % 12
    c = np.zeros((12, p.shape[1]))
    for k in range(12):
        c[k] = p[m][pc == k].sum(axis=0)
    c = np.log1p(1000 * c / (c.max() + 1e-30))
    return c / (np.linalg.norm(c, axis=0) + 1e-9), t


def chroma_notes(notes, end_s):
    n = int(end_s / HOP_S) + 1
    c = np.zeros((12, n))
    for on, off, key, _vel in notes:
        a, b = int(on / HOP_S), int(off / HOP_S) + 1
        w = 1.0 if key >= 55 else 0.6  # the left hand a little quieter, as it sounds
        c[int(key) % 12, a:b] += w
    c = np.log1p(3 * c)
    return c / (np.linalg.norm(c, axis=0) + 1e-9)


def dtw(cost):
    """Plain DTW with steps (1,1), (1,0), (0,1), the diagonal favoured; open at neither end."""
    n, m = cost.shape
    d = np.full((n + 1, m + 1), np.inf)
    d[0, 0] = 0.0
    step = np.zeros((n, m), dtype=np.int8)
    for i in range(1, n + 1):
        ci = cost[i - 1]
        for j in range(1, m + 1):
            a, b, c = d[i - 1, j - 1], d[i - 1, j] + 0.3, d[i, j - 1] + 0.3
            if a <= b and a <= c:
                d[i, j], step[i - 1, j - 1] = ci[j - 1] * 2 + a - ci[j - 1], 0
            elif b <= c:
                d[i, j], step[i - 1, j - 1] = ci[j - 1] + b, 1
            else:
                d[i, j], step[i - 1, j - 1] = ci[j - 1] + c, 2
    i, j, path = n - 1, m - 1, []
    while i >= 0 and j >= 0:
        path.append((i, j))
        s = step[i, j]
        if s == 0:
            i, j = i - 1, j - 1
        elif s == 1:
            i -= 1
        else:
            j -= 1
    return np.array(path[::-1])


def main():
    args = sys.argv[1:]
    real, notes_path, out = args[0], args[1], args[2]
    x, fs = sf.read(real, dtype="float64", always_2d=True)
    x = x.mean(axis=1)
    ca, ta = chroma_audio(x, fs)
    d = json.load(open(notes_path))
    cm = chroma_notes(d["notes"], d["end_s"])
    # best transposition (the recording may be in another key)
    shifts = [np.mean(np.max(np.roll(cm, s, axis=0).T @ ca[:, ::4], axis=0)) for s in range(12)]
    shift = int(np.argmax(shifts))
    cm = np.roll(cm, shift, axis=0)
    # decimate both to 0.1 s for the O(n m) loop
    k = 2
    ca2, cm2 = ca[:, ::k], cm[:, ::k]
    cost = 1.0 - cm2.T @ ca2
    path = dtw(cost)
    t_midi = path[:, 0] * HOP_S * k
    t_real = path[:, 1] * HOP_S * k
    sim = 1.0 - cost[path[:, 0], path[:, 1]]
    json.dump(
        {
            "shift_semitones": shift,
            "midi_s": t_midi.round(3).tolist(),
            "real_s": t_real.round(3).tolist(),
            "similarity": sim.round(3).tolist(),
        },
        open(out, "w"),
    )
    slope = np.diff(t_real) / np.maximum(np.diff(t_midi), 1e-9)
    print(
        f"{out}: transposed {shift} semitones; mean similarity {sim.mean():.2f};"
        f" diagonal {np.mean((np.diff(path[:, 0]) == 1) & (np.diff(path[:, 1]) == 1)):.0%}"
    )
    if "--plot" in args:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots(figsize=(8, 7))
        ax.imshow(
            1 - cost,
            origin="lower",
            aspect="auto",
            cmap="magma",
            extent=[0, ca2.shape[1] * HOP_S * k, 0, cm2.shape[1] * HOP_S * k],
        )
        ax.plot(t_real, t_midi, "c-", lw=1)
        ax.set_xlabel("recording (s)")
        ax.set_ylabel("MIDI (s)")
        fig.savefig(args[args.index("--plot") + 1], dpi=110)
    del slope


if __name__ == "__main__":
    main()
