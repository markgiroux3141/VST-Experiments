"""PA4 (docs/PSYCHOACOUSTIC_DEVICES.md): does a loud sound's ear signature read as loud?

A source heard at SRC_SPL (95 dB SPL) and the same recording played back at PLAY_SPL (65 dB SPL)
reach the brain differently: the loud ear's balance (the equal-loudness contours) and its
stapedius reflex. Each treatment is applied alone (and the two together, `ear`) to excerpts
of the clips, beside device controls (a fast compressor, saturation, a brighter top), then
every variant is matched to the dry excerpt's loudness at playback by ECMA-418-2's hearing
model. The models then say what changed besides loudness; the listening test
(`scripts/psycho_listen.py --test pa4`) asks whether any of it reads as the louder
performance.

    uv run --extra listen --extra psycho python scripts/pa4_loudness_signature.py [--clips NAME ...]

-> reports/psychoacoustic/pa4/ (summary.json, README.md, per-clip PNGs; audio in audio/, not
committed: 48 kHz float32 mono, the dry excerpt at -23 LUFS and every variant matched to it).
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

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.psycho import (  # noqa: E402
    FS,  # noqa: E402
    ear,
    measure,
    release,
)

OUT = ROOT / "reports" / "psychoacoustic" / "pa4"
CLIPS = {
    "drums": "drums_setmefree.wav",
    "mix": "mix_longwayhome.wav",
    "vocal": "vocal_longwayhome.wav",
    "bass": "bass_areasontoleave.wav",
}
EXCERPT_S = 6.0
SRC_SPL = 95.0
PLAY_SPL = 65.0
DIGITAL_LUFS = -23.0
VARIANTS = ["dry", "contour", "reflex", "ear", "compressor", "saturation", "bright"]


def excerpt(name: str, seconds: float = EXCERPT_S) -> np.ndarray:
    """The clip's loudest `seconds` window (sounding RMS, 0.5 s hop) at 48 kHz, faded 20 ms."""
    import soundfile as sf
    from scipy.signal import resample_poly

    x, fs = sf.read(ROOT / "data" / "clips" / CLIPS[name], dtype="float64")
    if x.ndim > 1:
        x = x.mean(axis=1)
    x = resample_poly(x, FS, fs) if fs != FS else x
    n = int(seconds * FS)
    hop = FS // 2
    starts = range(0, max(1, len(x) - n), hop)
    best = max(starts, key=lambda s: measure.sounding_rms(x[s : s + n]))
    y = x[best : best + n].copy()
    fade = int(0.02 * FS)
    ramp = np.sin(np.linspace(0, np.pi / 2, fade)) ** 2
    y[:fade] *= ramp
    y[-fade:] *= ramp[::-1]
    return y


def treat(variant: str, x: np.ndarray) -> tuple[np.ndarray, dict]:
    """x digital; returns the treated signal as pascals at the source level, and notes."""
    src = measure.to_pa(x, SRC_SPL)
    notes: dict = {}
    if variant == "dry":
        return src, notes
    if variant == "contour":
        return ear.contour(src, PLAY_SPL, SRC_SPL), notes
    if variant in ("reflex", "ear"):
        y, att = ear.reflex(src)
        notes["reflex_db"] = {
            "mean": float(att.mean()),
            "p95": float(np.percentile(att, 95)),
            "max": float(att.max()),
        }
        if variant == "ear":
            y = ear.contour(y, PLAY_SPL, SRC_SPL)
        return y, notes
    if variant == "compressor":
        thr = release.threshold_for(x, 6.0)
        y, gr = release.compress(
            x, release.Compressor(threshold_dbfs=thr, release=release.Exponential(0.1))
        )
        notes["gr_db"] = {"mean": float(gr.mean()), "p95": float(np.percentile(gr, 95))}
        return measure.to_pa(y, SRC_SPL), notes
    if variant == "saturation":
        return measure.to_pa(ear.saturation(x), SRC_SPL), notes
    if variant == "bright":
        return ear.bright(src), notes
    raise ValueError(variant)


def run_clip(name: str) -> dict:
    import soundfile as sf

    x = excerpt(name)
    audio = OUT / "audio" / name
    audio.mkdir(parents=True, exist_ok=True)
    rows = {}
    dry_play = None
    target = None
    cal = None
    for v in VARIANTS:
        y_src, notes = treat(v, x)
        # playback: the dry excerpt's sounding level at PLAY_SPL; the same gain for every
        # variant first (what a fixed volume knob does), then matched by the hearing model
        play = y_src * 10.0 ** ((PLAY_SPL - SRC_SPL) / 20.0)
        if v == "dry":
            dry_play = play
            target = measure.ecma_loudness(play)
            g = 0.0
            # the digital file: the dry excerpt at DIGITAL_LUFS, one factor for all
            cal = 10.0 ** ((DIGITAL_LUFS - measure.lufs(play)) / 20.0)
        else:
            g = measure.match_gain_db(play, target)
        play = play * 10.0 ** (g / 20.0)
        digital = play * cal
        sf.write(audio / f"{v}.wav", digital.astype(np.float32), FS, subtype="FLOAT")
        row = {
            "match_gain_db": g,
            "lufs_vs_dry_db": measure.lufs(digital) - DIGITAL_LUFS,
            "spl_db": measure.spl_of(play),
            "crest_db": measure.crest_db(play),
            "below_200_hz_db": measure.band_share_db(play, 20, 200),
            "above_4_khz_db": measure.band_share_db(play, 4000, 20000),
            "peak_dbfs": float(20 * np.log10(np.max(np.abs(digital)))),
            **notes,
            **measure.hearing_metrics(play),
        }
        rows[v] = row
        print(f"  {name} {v}: match {g:+.2f} dB, LUFS {row['lufs_vs_dry_db']:+.2f}", flush=True)
    plot(name, x, rows, dry_play)
    return rows


def plot(name: str, x: np.ndarray, rows: dict, dry_play: np.ndarray) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import soundfile as sf
    from scipy.signal import welch

    fig, ax = plt.subplots(1, 2, figsize=(12, 4.2))
    f, p0 = welch(dry_play, FS, nperseg=8192)
    for v in VARIANTS[1:]:
        y, _ = sf.read(OUT / "audio" / name / f"{v}.wav")
        _, p = welch(y, FS, nperseg=8192)
        d, _ = sf.read(OUT / "audio" / name / "dry.wav")
        _, pd = welch(d, FS, nperseg=8192)
        ax[0].semilogx(f[1:], 10 * np.log10(p[1:] / pd[1:]), label=v, lw=1)
    ax[0].set(
        xlim=(20, 20000),
        ylim=(-20, 20),
        xlabel="Hz",
        ylabel="dB re dry (loudness matched)",
        title=f"{name}: spectra",
    )
    ax[0].grid(alpha=0.3)
    ax[0].legend(fontsize=8)
    _, att = ear.reflex(measure.to_pa(x, SRC_SPL))
    t = np.arange(len(att)) / ear.Reflex().control_hz
    ax[1].plot(t, -att, lw=1)
    ax[1].set(
        xlabel="s", ylabel="dB below 1 kHz", title=f"{name}: the reflex at {SRC_SPL:.0f} dB SPL"
    )
    ax[1].grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT / f"{name}.png", dpi=110)
    plt.close(fig)


def readme(summary: dict) -> str:
    lines = [
        "# PA4: does a loud sound's ear signature read as loud?",
        "",
        "Generated by `scripts/pa4_loudness_signature.py` (docs/PSYCHOACOUSTIC_DEVICES.md, PA4).",
        f"Each clip's loudest {EXCERPT_S:.0f} s, heard at {SRC_SPL:.0f} dB SPL at the source and",
        f"played back at {PLAY_SPL:.0f} dB SPL. Every variant is matched to the dry excerpt by",
        "ECMA-418-2 loudness;",
        "`LUFS` is how far LUFS would put it from the dry one after that match (positive: LUFS",
        "calls it louder). Zwicker N5 / mean are ISO 532-1's (sones); sharpness DIN 45692 (acum);",
        "roughness ECMA-418-2 (asper); the band shares are of the playback signal.",
        "",
    ]
    for clip, rows in summary["clips"].items():
        lines += [
            f"## {clip}",
            "",
            "| variant | match dB | LUFS | N5 | N mean | sharp | rough | <200 Hz | >4 kHz | crest "
            "| notes |",
            "|---|---|---|---|---|---|---|---|---|---|---|",
        ]
        for v, r in rows.items():
            note = ""
            if "reflex_db" in r:
                note = (
                    f"reflex mean {r['reflex_db']['mean']:.1f} / p95 {r['reflex_db']['p95']:.1f} dB"
                )
            if "gr_db" in r:
                note = f"GR mean {r['gr_db']['mean']:.1f} / p95 {r['gr_db']['p95']:.1f} dB"
            lines.append(
                f"| {v} | {r['match_gain_db']:+.2f} | {r['lufs_vs_dry_db']:+.2f} "
                f"| {r['zwicker_n5_sone']:.1f} | {r['zwicker_mean_sone']:.1f} "
                f"| {r['sharpness_acum']:.2f} | {r['roughness_asper']:.3f} "
                f"| {r['below_200_hz_db']:.1f} | {r['above_4_khz_db']:.1f} | {r['crest_db']:.1f} "
                f"| {note} |"
            )
        lines += ["", f"![{clip}]({clip}.png)", ""]
    return "\n".join(lines) + "\n"


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--clips", nargs="*", default=list(CLIPS))
    ap.add_argument("--workers", type=int, default=2, help="ECMA roughness takes ~2 GB per process")
    args = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        results = dict(zip(args.clips, pool.map(run_clip, args.clips), strict=True))
    summary = {
        "settings": {
            "excerpt_s": EXCERPT_S,
            "src_spl_db": SRC_SPL,
            "play_spl_db": PLAY_SPL,
            "fs": FS,
            "reflex": ear.Reflex().__dict__,
            "digital_lufs": DIGITAL_LUFS,
        },
        "clips": results,
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1))
    (OUT / "README.md").write_text(readme(summary), encoding="utf-8")
    print(f"-> {OUT}")


if __name__ == "__main__":
    main()
