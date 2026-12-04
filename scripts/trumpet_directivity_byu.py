"""The bell's BEM directivity (varimu/woodwind/bell.py; docs/TRUMPET_PLAN.md, TP6) against a played
trumpet's measured one: Bellows, Avila & Leishman's BYU dataset (`real instrument samples/BYU
trumpet directivity/trumpet_data.mat`, its README; a Bach 43 played mezzo-forte, 2521 points at
1.17 m, the first 100 partials of a chromatic scale, 233-2085 Hz).

The data's bell axis is found from the data (the |D|^2-weighted mean direction of the partials
above 1.5 kHz, where the beam is clear). Each grid point's angle from that axis, gamma; per
partial the level re the axis (the points within 7.5 deg of it) in 15 deg bins of gamma, the
spread over azimuth around the axis kept (the player, the valves and the leadpipe aren't
axisymmetric; the model is), and the directivity index. The BEM's far field at the same
frequency (its 25 Hz grid, nearest), axisymmetric, the same bins.

    uv run --extra fast python scripts/trumpet_directivity_byu.py

-> reports/woodwind/trumpet/bell/byu.json, byu.png.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import scipy.io as sio

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.woodwind import radiation  # noqa: E402
from varimu.woodwind import trumpet_lab as lab  # noqa: E402

DATA = ROOT / "real instrument samples" / "BYU trumpet directivity" / "trumpet_data.mat"
OUT = ROOT / "reports" / "woodwind" / "trumpet" / "bell"
BINS = np.arange(0, 181, 15)
BANDS = ((200, 500), (500, 1000), (1000, 1500), (1500, 2100))


def load() -> dict:
    d = sio.loadmat(DATA, squeeze_me=True)["data"]
    return {k: np.asarray(d[k].item()) for k in d.dtype.names}


def unit(t, p):
    return np.stack([np.sin(t) * np.cos(p), np.sin(t) * np.sin(p), np.cos(t)], axis=-1)


def main() -> None:
    d = load()
    t, p, f, D = d["T"], d["P"], d["f"].astype(float), d["D"]
    w = np.sin(t)  # the sphere's area per grid point (5 deg x 5 deg)
    w = np.where(t == 0, np.sin(np.radians(1.25)), w)  # the pole's row: its cap's share
    u = unit(t, p)
    hi = f > 1500
    e = np.abs(D[:, :, hi]) ** 2 * w[:, :, None]
    ax = np.einsum("ijk,ijc->c", e, u)
    ax /= np.linalg.norm(ax)
    t0, p0 = float(np.degrees(np.arccos(ax[2]))), float(np.degrees(np.arctan2(ax[1], ax[0])) % 360)
    gamma = np.degrees(np.arccos(np.clip(u @ ax, -1, 1)))
    rad = lab.RAD
    r = radiation.bem(rad)
    th = r["theta_deg"]
    rows = []
    for k in range(f.size):
        a2 = np.abs(D[:, :, k]) ** 2
        on = a2[gamma < 7.5].mean()
        tot = (a2 * w).sum() / w.sum()
        data_bins, data_lo, data_hi = [], [], []
        for lo, hi_ in zip(BINS[:-1], BINS[1:], strict=True):
            sel = (gamma >= lo) & (gamma < hi_)
            v = 10 * np.log10(a2[sel] / on)
            data_bins.append(float(10 * np.log10(np.sum(a2[sel] * w[sel]) / np.sum(w[sel]) / on)))
            data_lo.append(float(np.percentile(v, 10)))
            data_hi.append(float(np.percentile(v, 90)))
        i = int(np.argmin(np.abs(r["f_hz"] - f[k])))
        far2 = np.abs(r["far"][i]) ** 2
        sg = np.sin(np.radians(th))
        bem_bins = []
        for lo, hi_ in zip(BINS[:-1], BINS[1:], strict=True):
            sel = (th >= lo) & (th <= hi_)
            ws = np.maximum(sg[sel], 1e-3)
            bem_bins.append(float(10 * np.log10(np.sum(far2[sel] * ws) / np.sum(ws) / far2[0])))
        di_bem = 10 * np.log10(far2[0] / (np.trapezoid(far2 * sg, np.radians(th)) / 2))
        rows.append({
            "f_hz": float(f[k]),
            "di_data_db": round(float(10 * np.log10(on / tot)), 2),
            "di_bem_db": round(float(di_bem), 2),
            "data_db": np.round(data_bins, 1).tolist(),
            "data_p10_db": np.round(data_lo, 1).tolist(),
            "data_p90_db": np.round(data_hi, 1).tolist(),
            "bem_db": np.round(bem_bins, 1).tolist(),
        })  # fmt: skip
    centres = (BINS[:-1] + BINS[1:]) / 2
    front = centres < 90
    summary = []
    for lo, hi_ in BANDS:
        sel = [x for x in rows if lo <= x["f_hz"] < hi_]
        diff = np.array([np.array(x["bem_db"]) - np.array(x["data_db"]) for x in sel])
        summary.append({
            "band_hz": [lo, hi_],
            "partials": len(sel),
            "bem_minus_data_db_per_bin": np.round(diff.mean(axis=0), 1).tolist(),
            "front_rms_db": round(float(np.sqrt(np.mean(diff[:, front] ** 2))), 1),
            "rear_rms_db": round(float(np.sqrt(np.mean(diff[:, ~front] ** 2))), 1),
            "di_data_db": round(float(np.mean([x["di_data_db"] for x in sel])), 1),
            "di_bem_db": round(float(np.mean([x["di_bem_db"] for x in sel])), 1),
        })  # fmt: skip
        print(summary[-1])
    out = {
        "source": "Bellows, Avila & Leishman, BYU ScholarsArchive directivity/18 (2023)",
        "bell_axis_deg": {"polar": round(t0, 1), "azimuth": round(p0, 1)},
        "bins_deg": BINS.tolist(),
        "bands": summary,
        "partials": rows,
    }
    print("bell axis (polar, azimuth):", round(t0, 1), round(p0, 1))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "byu.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    plot(rows, centres)
    print(f"-> {OUT / 'byu.json'}")


def plot(rows, centres) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    picks = [233, 466, 699, 932, 1397, 1864]
    fig, axs = plt.subplots(2, 3, figsize=(14, 8), sharey=True)
    for a, fp in zip(axs.ravel(), picks, strict=True):
        x = min(rows, key=lambda q: abs(q["f_hz"] - fp))
        a.fill_between(
            centres,
            x["data_p10_db"],
            x["data_p90_db"],
            alpha=0.25,
            label="BYU, 10-90 % over azimuth",
        )
        a.plot(centres, x["data_db"], "o-", label="BYU (played, with the player)")
        a.plot(centres, x["bem_db"], "s--", label="BEM (the bare bell)")
        di = f"DI {x['di_data_db']:.1f} (BYU) / {x['di_bem_db']:.1f} (BEM) dB"
        a.set(title=f"{x['f_hz']:.0f} Hz: {di}", xlabel="deg from the bell's axis", ylim=(-30, 5))
        a.grid(True, alpha=0.3)
    axs[0, 0].set_ylabel("dB re on axis")
    axs[0, 0].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT / "byu.png", dpi=110)


if __name__ == "__main__":
    main()
