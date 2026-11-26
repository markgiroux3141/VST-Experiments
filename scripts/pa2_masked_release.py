"""PA2 (docs/PSYCHOACOUSTIC_DEVICES.md): does a release shaped like forward masking pump less?

A feed-forward 4:1 compressor (varimu/psycho/release.py) with two releases, at the same mean
gain reduction and the same LUFS (CLAUDE.md, "Loudness lies"):
- `ladder`: three branches at 30 ms / 300 ms / 3 s, weights 0.5 / 0.3 / 0.2, so two thirds
  of a recovery happens inside forward masking's ~200 ms and the rest drifts below the
  fluctuation range (a three-capacitor release network);
- `exp`: one pole, its time constant found by bisection so the mean gain reduction while the
  signal sounds equals the ladder's; plus fixed 50 / 150 / 500 ms for context.

Measured on the gain trace: its movement in 2-10 Hz (`pump_db`, the rms of the trace band-passed
there: where fluctuation strength lives, peaking near 4 Hz [memory: Zwicker & Fastl]), and the
share of its movement that happens while the output is under a forward-masking threshold
(`masked_share`: a masker's level minus 10 dB at 10 ms, falling linearly in log time to 40 dB
down at 200 ms, nothing after; a rough shape after Jesteadt et al. 1982 [memory]). Plus
ECMA-418-2 roughness and loudness after the LUFS match.

    uv run --extra listen --extra psycho python scripts/pa2_masked_release.py [--clips NAME ...]

-> reports/psychoacoustic/pa2/ (summary.json, README.md, PNGs; audio in audio/).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import numpy as np  # noqa: E402
from scipy import signal  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from pa4_loudness_signature import excerpt  # noqa: E402

from varimu.psycho import FS, measure  # noqa: E402
from varimu.psycho import release as rel  # noqa: E402

OUT = ROOT / "reports" / "psychoacoustic" / "pa2"
CLIPS = ["kick_pad", "drums", "mix", "vocal", "bass"]
EXCERPT_S = 10.0
STATIC_GR_DB = 8.0
LUFS_TARGET = -23.0
PLAY_SPL = 65.0
CTL_HZ = 1000


def kick_pad(seconds: float = EXCERPT_S, seed: int = 1) -> np.ndarray:
    """The textbook pumping case: a 120 bpm kick (a 55 Hz sine with a pitch drop, 250 ms decay)
    over a held pad (an A minor chord of saw-ish partials with a little noise), seeded."""
    rng = np.random.default_rng([seed, 0x50A2])
    t = np.arange(int(seconds * FS)) / FS
    pad = np.zeros_like(t)
    for f0 in (220.0, 261.63, 329.63, 440.0):
        for k in range(1, 9):
            pad += np.sin(2 * np.pi * f0 * k * t + rng.uniform(0, 2 * np.pi)) / k
    pad = pad / np.max(np.abs(pad)) * 0.12 + 0.004 * rng.standard_normal(len(t))
    kick = np.zeros_like(t)
    for start in np.arange(0.0, seconds, 0.5):
        tt = t[t >= start] - start
        env = np.exp(-tt / 0.25)
        f = 55.0 + 90.0 * np.exp(-tt / 0.03)
        phase = 2 * np.pi * np.cumsum(f) / FS
        kick[t >= start] += 0.9 * env * np.sin(phase)
    x = pad + kick
    fade = int(0.02 * FS)
    x[:fade] *= np.linspace(0, 1, fade)
    return x / np.max(np.abs(x)) * 0.9


def frames_db(x: np.ndarray) -> np.ndarray:
    hop = FS // CTL_HZ
    n = len(x) // hop
    p = np.mean(x[: n * hop].reshape(n, hop) ** 2, axis=1)
    a = np.exp(-1.0 / (0.010 * CTL_HZ))
    p = signal.lfilter([1 - a], [1, -a], p)
    return 10.0 * np.log10(np.maximum(p, 1e-14))


def forward_masked(level_db: np.ndarray) -> np.ndarray:
    """True where a frame is under the forward-masking threshold of the 200 ms before it."""
    lags = np.arange(1, 201)  # ms
    drop = np.where(lags < 10, 10.0, 10.0 + 30.0 * np.log10(lags / 10.0) / np.log10(20.0))
    thr = np.full_like(level_db, -np.inf)
    for k, d in zip(lags, drop, strict=True):
        thr[k:] = np.maximum(thr[k:], level_db[:-k] - d)
    return level_db < thr


def gr_frames(gr: np.ndarray) -> np.ndarray:
    hop = FS // CTL_HZ
    n = len(gr) // hop
    return gr[: n * hop].reshape(n, hop).mean(axis=1)


def gain_metrics(x: np.ndarray, y: np.ndarray, gr: np.ndarray, sounding: np.ndarray) -> dict:
    g = gr_frames(gr)
    bp = signal.butter(2, [2.0, 10.0], "band", fs=CTL_HZ, output="sos")
    pump = signal.sosfiltfilt(bp, g)
    move = np.abs(np.diff(g, prepend=g[0]))
    masked = forward_masked(frames_db(y))
    s = gr_frames(sounding.astype(float)) > 0.5
    return {
        "gr_mean_db": float(g[s].mean()),
        "gr_p95_db": float(np.percentile(g[s], 95)),
        "pump_db": float(np.sqrt(np.mean(pump[s] ** 2))),
        "movement_db_per_s": float(move[s].sum() / (s.sum() / CTL_HZ)),
        "masked_share": float(move[s & masked].sum() / max(move[s].sum(), 1e-12)),
        "frames_masked": float(masked[s].mean()),
    }


def run_clip(name: str) -> dict:
    import soundfile as sf

    x = kick_pad() if name == "kick_pad" else excerpt(name, EXCERPT_S)
    thr = rel.threshold_for(x, STATIC_GR_DB)
    probe = rel.Compressor(threshold_dbfs=thr)
    det = rel.detector_db(x, probe)
    sounding = det > det.max() - 40.0

    def run(release):
        c = rel.Compressor(threshold_dbfs=thr, release=release)
        return rel.compress(x, c)

    y_l, gr_l = run(rel.Ladder())
    target = gr_frames(gr_l)[gr_frames(sounding.astype(float)) > 0.5].mean()
    lo, hi = np.log(0.01), np.log(3.0)
    for _ in range(18):
        mid = 0.5 * (lo + hi)
        _, gr = run(rel.Exponential(float(np.exp(mid))))
        m = gr_frames(gr)[gr_frames(sounding.astype(float)) > 0.5].mean()
        # a longer release holds more gain reduction
        lo, hi = (mid, hi) if m < target else (lo, mid)
    tau = float(np.exp(0.5 * (lo + hi)))
    variants = {
        "dry": (x, np.zeros_like(x)),
        "ladder": (y_l, gr_l),
        "exp_matched": run(rel.Exponential(tau)),
    }
    for t in (0.05, 0.15, 0.5):
        variants[f"exp_{int(t * 1000)}ms"] = run(rel.Exponential(t))
    audio = OUT / "audio" / name
    audio.mkdir(parents=True, exist_ok=True)
    from mosqito.sq_metrics import roughness_ecma

    rows = {}
    pa_per_unit = None  # one volume knob for every file: the dry one's sounding level at PLAY_SPL
    for v, (y, gr) in variants.items():
        yd = y * 10.0 ** ((LUFS_TARGET - measure.lufs(y)) / 20.0)
        sf.write(audio / f"{v}.wav", yd.astype(np.float32), FS, subtype="FLOAT")
        if pa_per_unit is None:
            pa_per_unit = measure.P_REF_PA * 10.0 ** (PLAY_SPL / 20.0) / measure.sounding_rms(yd)
        play = yd * pa_per_unit
        row = gain_metrics(x, yd, gr, sounding) if v != "dry" else {}
        row.update(
            {
                "ecma_sone": measure.ecma_loudness(play),
                "roughness_asper": float(roughness_ecma(play, FS)[0]),
                "crest_db": measure.crest_db(yd),
            }
        )
        rows[v] = row
        print(f"  {name} {v}: {', '.join(f'{k} {val:.3g}' for k, val in row.items())}", flush=True)
    rows["exp_matched"]["tau_s"] = tau
    plot(name, x, variants, tau)
    return rows


def plot(name: str, x: np.ndarray, variants: dict, tau: float) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(2, 1, figsize=(12, 6.5), sharex=True)
    t = np.arange(len(gr_frames(variants["ladder"][1]))) / CTL_HZ
    for v, c in (("ladder", "C0"), ("exp_matched", "C1")):
        y, gr = variants[v]
        g = gr_frames(gr)
        ax[0].plot(
            t, -g, c, lw=1, label=f"{v}" + (f" ({tau * 1000:.0f} ms)" if v == "exp_matched" else "")
        )
        masked = forward_masked(frames_db(y))
        ax[1].plot(
            t,
            np.where(masked, 1.0, 0.0) * (1 if v == "ladder" else 0.5),
            c,
            lw=0.6,
            label=f"{v}: under forward masking",
        )
    ax[0].set(ylabel="gain (dB)", title=f"{name}: gain reduction at the same mean")
    ax[0].legend(fontsize=8)
    ax[0].grid(alpha=0.3)
    ax[1].set(xlabel="s", yticks=[], title="frames under the forward-masking threshold")
    ax[1].legend(fontsize=8)
    ax[0].set_xlim(0, min(4.0, t[-1]))
    fig.tight_layout()
    fig.savefig(OUT / f"{name}.png", dpi=110)
    plt.close(fig)


def step_plot() -> None:
    """The releases' recovery after a held gain reduction, against forward masking's window."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    t = np.linspace(0.001, 3.0, 3000)
    lad = rel.Ladder()
    rec_l = sum(w * np.exp(-t / tt) for tt, w in zip(lad.taus_s, lad.weights, strict=True))
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.semilogx(t * 1000, rec_l, label="ladder (30 ms / 300 ms / 3 s)")
    for tau in (0.05, 0.15, 0.5):
        ax.semilogx(t * 1000, np.exp(-t / tau), "--", lw=1, label=f"exp {tau * 1000:.0f} ms")
    ax.axvspan(1, 200, color="0.85", label="forward masking (~200 ms)")
    ax.set(
        xlabel="ms after the release starts",
        ylabel="share of the gain reduction left",
        title="Release shapes",
    )
    ax.grid(alpha=0.3, which="both")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT / "release_shapes.png", dpi=110)
    plt.close(fig)


def readme(summary: dict) -> str:
    lines = [
        "# PA2: does a release shaped like forward masking pump less?",
        "",
        "Generated by `scripts/pa2_masked_release.py` (docs/PSYCHOACOUSTIC_DEVICES.md, PA2):",
        f"its docstring has the measures. 4:1, {STATIC_GR_DB:.0f} dB of static gain reduction at",
        f"the detector's 90th percentile, 5 ms attack; every file at {LUFS_TARGET:.0f} LUFS;",
        "`exp_matched`",
        "holds the ladder's mean gain reduction. `pump` is the gain trace's rms in 2-10 Hz (dB);",
        "`masked` the share of its movement under forward masking (0: no frame of the output fell",
        "under the threshold: music doesn't drop 20-40 dB within 10-200 ms of a peak; the function",
        "does mark a burst's tail 50 dB down). Loudness and roughness ECMA-418-2 at 65 dB SPL.",
        "",
        "![release shapes](release_shapes.png)",
        "",
    ]
    for clip, rows in summary["clips"].items():
        lines += [
            f"## {clip}",
            "",
            "| variant | GR mean | GR p95 | pump | movement dB/s | masked | loudness | rough "
            "| crest |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for v, r in rows.items():
            if v == "dry":
                lines.append(
                    f"| dry | | | | | | {r['ecma_sone']:.2f} | {r['roughness_asper']:.3f} "
                    f"| {r['crest_db']:.1f} |"
                )
                continue
            name = v + (f" ({r['tau_s'] * 1000:.0f} ms)" if "tau_s" in r else "")
            lines.append(
                f"| {name} | {r['gr_mean_db']:.2f} | {r['gr_p95_db']:.2f} | {r['pump_db']:.2f} | "
                f"{r['movement_db_per_s']:.1f} | {r['masked_share']:.2f} | {r['ecma_sone']:.2f} | "
                f"{r['roughness_asper']:.3f} | {r['crest_db']:.1f} |"
            )
        lines += ["", f"![{clip}]({clip}.png)", ""]
    return "\n".join(lines) + "\n"


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--clips", nargs="*", default=CLIPS)
    ap.add_argument("--workers", type=int, default=2, help="ECMA roughness takes ~2 GB per process")
    args = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    step_plot()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        results = dict(zip(args.clips, pool.map(run_clip, args.clips), strict=True))
    summary = {
        "settings": {
            "excerpt_s": EXCERPT_S,
            "static_gr_db": STATIC_GR_DB,
            "lufs": LUFS_TARGET,
            "ladder": rel.Ladder().__dict__,
            "fs": FS,
        },
        "clips": results,
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1))
    (OUT / "README.md").write_text(readme(summary), encoding="utf-8")
    print(f"-> {OUT}")


if __name__ == "__main__":
    main()
