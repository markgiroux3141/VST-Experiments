"""VN2: the bodies of the CNSM dataset's three violins fitted as modes at the bridge
(docs/VIOLIN_PLAN.md, "VN2"; varimu/violin/body_fit.py).

Needs ``real instrument samples/violin-zenodo/dataset.zip`` (the user's download).

    OPENBLAS_NUM_THREADS=4 uv run python scripts/violin_body_fit.py [--only Stoppani ...]

-> config/violin/bodies/<violin>_p1.json, reports/violin/body/ (admittance.png, summary.json)
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "violin" / "body"


def main() -> None:
    from varimu.violin import body as bd
    from varimu.violin import body_fit as bf
    from varimu.violin import cnsm
    from varimu.violin import violin as vn

    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", default=list(cnsm.VIOLINS))
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(len(args.only) + 1, 1, figsize=(10, 3.2 * (len(args.only) + 1)))
    summary = {}
    ff = np.geomspace(150, 16_000, 4000)
    for ax, v in zip(axes, args.only, strict=False):
        body = bf.fit(v, 1)
        path = bf.save(body)
        f, y, _ = cnsm.mean_admittance(v, 1)
        model = bf.modal_admittance(ff, bf.modes(body, vn.BODY, 1))
        sim = bd.admittance(bd.direct_state_space(bf.modes(body, vn.BODY, 1)), ff)
        band = (f > 150) & (f < 12_000)
        ax.semilogy(
            f[band], np.abs(y[band]), lw=0.6, label=f"{v}, measured (CNSM, mean of phase 1)"
        )
        ax.semilogy(ff, np.abs(model), lw=0.8, label=f"fit: {body['fit']['modes']} modes + tail")
        ax.semilogx()
        ax.set_ylabel("|Y| (m/s/N)")
        ax.legend(fontsize=7)
        summary[v] = {"file": str(path.relative_to(ROOT)), **body["fit"], "tail": body["tail"]}
        summary[v]["state_space_vs_modal_db"] = float(
            np.max(np.abs(20 * np.log10(np.abs(sim) / np.abs(model))))
        )
        lo = sorted((m for m in body["modes"] if m["f_hz"] < 800), key=lambda m: m["f_hz"])
        summary[v]["below_800_hz"] = [{k: round(x, 4) for k, x in m.items()} for m in lo]
        print(v, {k: (round(x, 3) if isinstance(x, float) else x) for k, x in body["fit"].items()})
    old = bd.admittance(vn.body(1), ff)
    ax = axes[-1]
    for v in args.only:
        f, y, _ = cnsm.mean_admittance(v, 1)
        band = (f > 150) & (f < 12_000)
        # third-octave bands of |Y|, so the violins and the old body compare
        edges = 150 * 2 ** (np.arange(0, 20) / 3)  # to 12 kHz, the data
        cen = np.sqrt(edges[:-1] * edges[1:])
        lv = [
            np.sqrt(np.mean(np.abs(y[(f >= a) & (f < b)]) ** 2))
            for a, b in zip(edges[:-1], edges[1:], strict=True)
        ]
        ax.loglog(cen, lv, marker=".", label=f"{v} measured, 1/3 octave")
    lv = [
        np.sqrt(np.mean(np.abs(old[(ff >= a) & (ff < b)]) ** 2))
        for a, b in zip(edges[:-1], edges[1:], strict=True)
    ]
    ax.loglog(
        cen,
        lv,
        "k--",
        marker=".",
        label="first session's provisional body (McLennan + statistical)",
    )
    ax.set_xlabel("frequency (Hz)")
    ax.set_ylabel("|Y| rms (m/s/N)")
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(OUT / "admittance.png", dpi=110)
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1) + "\n", newline="\n")
    _ = math


if __name__ == "__main__":
    main()
