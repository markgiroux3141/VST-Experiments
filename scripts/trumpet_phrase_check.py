"""Note by note through trumpet_phrases.py's renders: does each note speak at its pitch, and how
fast (the time from the key to 70 % of the note's own held level)? And the take's top (the
sizzle, docs/TRUMPET_PLAN.md): the 4-8, 8-16 and 16-24 kHz bands in dB re the whole take's energy
(Welch; on the -20 LUFS files, so takes compare at matched loudness). And the player's habits
measured as the recordings were (varimu.performance.articulation: attack, slur, ending, wander,
swell, onset pitch; the targets in docs/TRUMPET_PLAN.md, TP5).

    uv run --extra listen python scripts/trumpet_phrase_check.py
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scipy import signal  # noqa: E402

from varimu.performance import articulation as art  # noqa: E402
from varimu.woodwind.brass import hz, pitch_hz  # noqa: E402

HABITS = ("rise_ms", "slur_ms", "slur_dip_db", "release_ms", "wander_cents", "level_wander_db",
          "swell_db", "settle_from_cents", "scoop_cents")  # fmt: skip

BANDS_HZ = ((4000, 8000), (8000, 16000), (16000, 24000))


def bands_db(y: np.ndarray, fs: int) -> list[float]:
    f, pw = signal.welch(y, fs, nperseg=8192)
    tot = pw.sum()
    return [
        round(float(10 * np.log10(pw[(f >= lo) & (f < min(hi, fs / 2))].sum() / tot)), 1)
        for lo, hi in BANDS_HZ
    ]


_spec = importlib.util.spec_from_file_location("ph", ROOT / "scripts" / "trumpet_phrases.py")
ph = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ph)
OUT = ROOT / "reports" / "woodwind" / "trumpet_phrases"


def check(y: np.ndarray, fs: int, phrase) -> dict:
    hop = int(0.002 * fs)
    env = np.sqrt(np.convolve(y * y, np.ones(hop) / hop, "same"))
    rows = []
    for s, d, m, _v, legato in phrase.notes:
        a, b = int(s * fs), int((s + d) * fs)
        mid = y[a + (b - a) // 3 : b - (b - a) // 6]
        f = pitch_hz(mid, fs, hz(m)) if mid.size > fs // 50 else float("nan")
        c = 1200 * math.log2(f / hz(m)) if np.isfinite(f) and f > 0 else float("nan")
        held = float(np.median(env[a + (b - a) // 2 : b])) if b > a else 0.0
        seg = env[a:b]
        k = np.flatnonzero(seg >= 0.7 * held)
        rise = float(k[0] / fs * 1e3) if held > 0 and k.size else float("nan")
        rows.append(
            {
                "t": round(s, 2),
                "midi": m,
                "legato": bool(legato),
                "cents": round(c, 1),
                "rise_ms": round(rise, 1),
            }
        )
    ok = [r for r in rows if np.isfinite(r["cents"]) and abs(r["cents"]) < 50]
    rms = float(np.sqrt(np.mean([r["cents"] ** 2 for r in ok]))) if ok else float("nan")
    tongued = [r["rise_ms"] for r in rows if not r["legato"]]
    slurred = [r["rise_ms"] for r in rows if r["legato"]]
    return {
        "notes": len(rows),
        "in_tune_50c": len(ok),
        "cents_rms": round(rms, 1) if ok else None,
        "rise_tongued_ms_median": round(float(np.nanmedian(tongued)), 1) if tongued else None,
        "rise_slurred_ms_median": round(float(np.nanmedian(slurred)), 1) if slurred else None,
        "off": [r for r in rows if r not in ok],
    }


def main() -> None:
    res = {}
    for pname, phrase in ph.passages().items():
        for lip in (
            "one_mode", "two_d", "two_d_nl", "two_d_f", "two_d_nl_f",
            "two_d_player", "two_d_nl_player", "two_d_nl_f_player", "iowa_samples",
        ):  # fmt: skip
            path = OUT / f"{pname}_{lip}.wav"
            if not path.exists():
                continue
            y, fs = sf.read(path)
            r = check(y, fs, phrase)
            mono = y if y.ndim == 1 else y.mean(axis=1)
            r["bands_db_4k_8k_16k"] = bands_db(mono, fs)
            notes = [art.NoteIn(s, m, d) for s, d, m, _v, _lg in phrase.notes]
            sm = art.summary(art.measure(mono, fs, notes))
            r["habits"] = {k: (sm[k] or {}).get("median") for k in HABITS}
            res[f"{pname}_{lip}"] = r
            print(
                f"{pname:6s} {lip:16s} {r['in_tune_50c']}/{r['notes']} in tune, rms "
                f"{r['cents_rms']} c, rise tongued {r['rise_tongued_ms_median']} ms, "
                f"slurred {r['rise_slurred_ms_median']} ms, bands {r['bands_db_4k_8k_16k']}"
            )
            print("      habits:", r["habits"])
            for o in r["off"][:6]:
                print("      off:", o)
    (OUT / "check.json").write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
