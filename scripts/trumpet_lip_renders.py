"""Short renders of the lips for the ear (docs/fable/TRUMPET_LIP_FABLE.md).

Written C4 / G4 / C5 / G5 held 1.5 s on the one-mode lip and on the two-dimensional prototype,
each at the cell its study chose against Iowa mf (``trumpet_lip2d_study.py``'s JSON), beside
the same Iowa mf note. Every file is set to -23 LUFS (the Hard rules' "Loudness lies"); per
note also one file with the three in a row: Iowa, the one-mode lip, the prototype.

    uv run --extra fast --extra listen python scripts/trumpet_lip_renders.py [--lip fable_w10]

-> reports/woodwind/trumpet/fable/<note>_{iowa_mf,one_mode,<lip>,abc}.wav (48 kHz, mono).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pyloudnorm
import soundfile as sf
from scipy import signal

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from trumpet_lip2d_study import K_PA_HZ, OPTIONS  # noqa: E402

from varimu.woodwind import reference as ref  # noqa: E402
from varimu.woodwind import trumpet_lab as lab  # noqa: E402
from varimu.woodwind.brass import FS_SIM, hz  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "reports" / "woodwind" / "trumpet" / "fable"
FS = 48000
LUFS = -23.0
NOTES = ("C4", "G4", "C5", "G5")


def level(x: np.ndarray) -> np.ndarray:
    """Faded at both ends and set to -23 LUFS."""
    n = int(0.03 * FS)
    x = x.copy()
    x[:n] *= np.linspace(0, 1, n)
    x[-n:] *= np.linspace(1, 0, n)
    loud = pyloudnorm.Meter(FS).integrated_loudness(x)
    return (x * 10 ** ((LUFS - loud) / 20)).astype(np.float32)


def model(name: str, note: str) -> np.ndarray:
    cell = json.loads((OUT / f"study_{name}.json").read_text(encoding="utf-8"))["notes"][note][
        "iowa_cell"
    ]
    m = lab.written(note)
    h = lab.blow(OPTIONS[name], m, cell["ratio"], cell["over"] * K_PA_HZ * hz(m), seconds=1.6,
                 keep=True)  # fmt: skip
    x = h.out["radiated"][int(0.1 * FS_SIM) :]
    return level(signal.resample_poly(x, FS, FS_SIM))


def iowa(note: str) -> np.ndarray:
    m = lab.written(note)
    octave = next(k for k, r in ref.TRUMPET.octaves.items() if m in r)
    seg = ref.notes("mf", octave, ref.TRUMPET)[m]
    return level(signal.resample_poly(seg, FS, 44100))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lip", default="fable_w10")
    args = ap.parse_args()
    gap = np.zeros(int(0.4 * FS), dtype=np.float32)
    for nt in NOTES:
        takes = {
            "iowa_mf": iowa(nt),
            "one_mode": model("one_mode", nt),
            args.lip: model(args.lip, nt),
        }
        for k, x in takes.items():
            sf.write(OUT / f"{nt}_{k}.wav", x, FS, subtype="FLOAT")
        row = np.concatenate([np.concatenate([x, gap]) for x in takes.values()])
        sf.write(OUT / f"{nt}_abc.wav", row, FS, subtype="FLOAT")
        print(nt, {k: round(len(x) / FS, 2) for k, x in takes.items()})


if __name__ == "__main__":
    main()
