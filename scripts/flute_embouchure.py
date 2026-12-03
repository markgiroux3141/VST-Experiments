"""FL1, the flute's embouchure per note (docs/FLUTE_PLAN.md "FL1").

A held note per cell over the player's controls (pressure, jet length W, lip opening h, the
aim y0, the face's load) and the jet's free constants (its profile B_OVER_H, the spread psi,
the convection jitter), each cell measured exactly as the Iowa MIS flute is measured:

- speaks in its register: the strongest peak within +-50 c of the note and the excerpt
  periodic at it (harmonic energy share);
- the noise between the harmonics, per band (the hiss);
- the harmonics h1-h8 and the band shares against Iowa mf (``reference.tone``).

    uv run --extra listen python scripts/flute_embouchure.py --explore   # the levers on 5 notes

Writes reports/woodwind/flute/embouchure/. Cells run in parallel (12 processes); each worker
sets the jet module's constants itself (module globals).
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy import signal

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

from varimu.woodwind import flute as fl  # noqa: E402
from varimu.woodwind import jet  # noqa: E402
from varimu.woodwind import reference as ref  # noqa: E402
from varimu.woodwind.air import FS_SIM, hz  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "reports" / "woodwind" / "flute" / "embouchure"
SETTLE_S = 0.3
SECONDS = 0.65
# A cell's breath rises as a tongued note's does (the passage's 12 ms; Ernoult 2016: players
# 8-15 ms 10-90 %), so its speech is measured as played.
RISE_S = 0.012
WORKERS = 12
NOISE_BANDS_HZ = ((50, 1500), (1500, 4000), (4000, 8000), (8000, 16000))


def measure(x: np.ndarray, fs: float, midi: int) -> dict:
    """A held excerpt's register, pitch, harmonics, band shares and noise between harmonics."""
    x = np.asarray(x, float) - np.mean(x)
    f0n = hz(midi)
    rms = float(np.sqrt(np.mean(x * x)))
    # The same resolution for any rate (~5.9 Hz), so noise floors compare across sources.
    f, p = signal.welch(x, fs, nperseg=min(int(fs * 0.17), x.size), window="hann")
    df = f[1] - f[0]
    m = (f > 0.2 * f0n) & (f < 9000)
    k = int(np.argmax(np.where(m, p, 0)))
    fpk = float(f[k])
    # The fundamental near the note, refined on a long zero-padded spectrum.
    nfft = 1 << 18
    sp = np.abs(np.fft.rfft(x * np.hanning(x.size), nfft)) ** 2
    fr = np.fft.rfftfreq(nfft, 1 / fs)
    w = np.flatnonzero((fr > 0.94 * f0n) & (fr < 1.06 * f0n))
    j = int(w[np.argmax(sp[w])])
    la, lb, lc = np.log(sp[j - 1 : j + 2] + 1e-300)
    den = la - 2 * lb + lc
    f0 = float((j + (0.5 * (la - lc) / den if den else 0.0)) * fs / nfft)
    cents = 1200 * math.log2(f0 / f0n)
    peak_ratio = fpk / f0
    harm = np.zeros_like(f, bool)
    for h in range(1, int(16000 / f0) + 1):
        harm |= np.abs(f - h * f0) < min(max(2.5 * df, 0.006 * h * f0), 0.3 * f0)
    band_noise, band_harm = [], []
    total = p[(f >= 50) & (f < 16000)].sum()
    for lo, hi in NOISE_BANDS_HZ:
        b = (f >= lo) & (f < hi)
        band_noise.append(float(10 * np.log10(max(p[b & ~harm].sum() / total, 1e-12))))
        band_harm.append(float(10 * np.log10(max(p[b & harm].sum() / total, 1e-12))))
    harm_share = float(p[harm & (f >= 50) & (f < 16000)].sum() / total)
    t = ref.tone(x, fs, f0n)
    return {
        "rms_pa": rms,
        "peak_hz": fpk,
        "peak_ratio": peak_ratio,
        "cents": cents,
        "f0_hz": f0,
        "harm_share": harm_share,
        "noise_db": band_noise,
        "harm_db": band_harm,
        "h_db": np.round(t.harmonics_db[:8], 2).tolist(),
        "bands_db": np.round(t.bands_db, 2).tolist(),
    }


def speaks(r: dict) -> bool:
    """In its register: the fundamental within 50 c of the note and within 20 dB of the
    strongest harmonic, the strongest peak a harmonic of it, the tone periodic."""
    ratio = r["peak_ratio"]
    harmonic = abs(ratio - round(ratio)) < 0.03 * max(round(ratio), 1)
    return (
        r["rms_pa"] > 1e-3
        and abs(r["cents"]) < 50
        and r["h_db"][0] > -20
        and harmonic
        and r["harm_share"] > 0.5
    )


# --- cells ------------------------------------------------------------------------------

CONSTS = (
    "GAMMA",
    "ALPHA_I_H",
    "B_OVER_H",
    "JET_SPREAD",
    "DEAD_M",
    "TAU_JITTER",
    "TAU_JITTER_HZ",
    "RECEPTIVITY",
    "DELTA_D_SCALE",
    "EDGE_AVERAGE",
    "TURB_HZ",
    "FRONT",
    "FRONT_SPEED",
    "FRONT_HEAD_H",
    "FRONT_MEAN",
    "CHANNEL_STOP",
    "JET_NOISE",
    "JET_NOISE_HZ",
    "JET_NOISE_POLES",
    "JET_NOISE_PULSED",
    "JET_NOISE_STROUHAL",
    "ETA_SAT",
    "ALPHA_VC_RATIO",
)


def emb_of(midi: int, c: dict) -> fl.Embouchure:
    """A cell's embouchure, relative to Fletcher's median player: ``p`` times the pressure,
    ``w`` times the jet length, ``wh`` W / h, ``yh`` y0 / h, ``face`` times the face's load."""
    med = fl.median_embouchure(midi)
    w = med.jet_w_m * c.get("w", 1.0)
    h = w / c.get("wh", fl.W_OVER_H)
    return fl.Embouchure(
        med.pressure_pa * c.get("p", 1.0),
        w,
        h,
        c.get("yh", fl.Y0_OVER_H) * h,
        c.get("window_r", med.window_r_m),
        med.face * c.get("face", 1.0),
    )


def run_cell(c: dict) -> dict:
    for k in CONSTS:
        if k in c:
            setattr(jet, k, c[k])
    midi = c["midi"]
    flute = fl.pearl_pf661()
    ctl = fl.held_note(midi, c.get("seconds", SECONDS), emb_of(midi, c), c.get("rise_s", RISE_S))
    if c.get("turb"):
        ctl.turbulence = np.full(ctl.mouth_pa.size, float(c["turb"]))
    x = jet.simulate(flute, ctl, seed=c.get("seed", 1))["radiated"]
    r = measure(x[int(SETTLE_S * FS_SIM) :], FS_SIM, midi)
    return {**c, **r, **speech(x, FS_SIM, midi), "speaks": speaks(r)}


def speech(x: np.ndarray, fs: float, midi: int) -> dict:
    """How the note speaks: the fundamental's envelope (a +-15 % band) reaching 70 % of its
    held level (the median over the analysis window), ms from the breath's start, and its
    wobble there (sd / mean)."""
    f0 = hz(midi)
    sos = signal.butter(2, (f0 * 0.85, f0 * 1.15), "bandpass", fs=fs, output="sos")
    env = np.abs(signal.hilbert(signal.sosfiltfilt(sos, x)))
    k = int(0.004 * fs)
    env = np.convolve(env, np.ones(k) / k, "same")
    held = env[int(SETTLE_S * fs) :]
    level = float(np.median(held))
    up = np.flatnonzero(env > 0.7 * level)
    return {
        "speak_ms": float(up[0] / fs * 1e3) if up.size else float("inf"),
        "wobble": float(np.std(held) / max(np.mean(held), 1e-30)),
    }


def run_cells(cells: list[dict]) -> list[dict]:
    with ProcessPoolExecutor(WORKERS) as ex:
        return list(ex.map(run_cell, cells, chunksize=1))


# --- Iowa -------------------------------------------------------------------------------


def iowa(dyn: str = "mf") -> dict[int, dict]:
    """Each Iowa note measured as the cells are (pitch-verified within 50 c)."""
    out = {}
    for octave in ref.FLUTE_OCTAVES:
        for m, seg in ref.notes(dyn, octave, ref.FLUTE).items():
            r = measure(seg, 44100.0, m)
            if abs(r["cents"]) < 50 or abs(1200 * math.log2(r["f0_hz"] / hz(m))) < 50:
                out[m] = r
    return out


SAMPLES = Path(__file__).resolve().parents[1] / "real instrument samples"
_NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
# The reference sets per dynamic (FLUTE_PLAN.md "Tone"): Iowa alone was the brightest of the
# five mf sets in the low register (h2 = h1), so the tone's target is their median per note.
CONSENSUS_SETS = {
    "pp": ("iowa", "tinysol", "philharmonia"),
    "mf": ("iowa", "tinysol", "philharmonia", "good-sounds"),
    "ff": ("iowa", "tinysol", "philharmonia"),
}
_PHIL_DYN = {"pp": "pianissimo", "mf": "mezzo-forte", "ff": "forte"}


def _midi(name: str, octave: int) -> int:
    return 12 * (octave + 1) + _NOTE_NAMES.index(name)


def _mono(path: Path) -> tuple[np.ndarray, float]:
    import soundfile as sf

    x, fs = sf.read(path)
    return (x.mean(axis=1) if x.ndim > 1 else x), float(fs)


def _steady(x: np.ndarray, fs: float) -> np.ndarray:
    """A single note's steady middle: the middle half of where it is within 6 dB of its loudest."""
    hop = int(0.01 * fs)
    env = np.sqrt(np.convolve(x * x, np.ones(hop) / hop, "same"))[::hop]
    on = np.flatnonzero(env > env.max() / 2)
    a, b = on[0] * hop, on[-1] * hop
    q = (b - a) // 4
    return x[a + q : b - q]


def reference_set(which: str, dyn: str) -> dict[int, dict]:
    """One reference set's notes at a dynamic, each measured as the cells are (``measure``),
    kept when within 50 c of the note. Sets (READMEs in ``real instrument samples/``): the
    Iowa MIS flute (anechoic), TinySOL (Ircam's Studio On Line, CC BY 4.0), Philharmonia's
    long "normal" notes, good-sounds' "good-sound" notes (no dynamic marked: counted as mf)."""
    import csv
    import re

    out: dict[int, dict] = {}

    def keep(m: int, seg: np.ndarray, fs: float) -> None:
        if seg.size < int(0.2 * fs) or m in out:
            return
        r = measure(seg, fs, m)
        if abs(r["cents"]) < 50:
            out[m] = r

    if which == "iowa":
        octs = ref.FLUTE_OCTAVES
        if dyn == "pp":  # the pp scales are cut at other notes
            octs = {"B3B4": range(59, 72), "B4Bb5": range(71, 83), "C6Bb6": range(84, 95)}
        kind = ref.Set(ref.IOWA_FLUTE, "Flute.nonvib", octs)
        for octave in octs:
            for m, seg in ref.notes(dyn, octave, kind).items():
                keep(m, seg, 44100.0)
    elif which == "tinysol":
        for f in sorted((SAMPLES / "TinySOL flute").glob(f"Fl-ord-*-{dyn}-*.wav")):
            mt = re.match(r"Fl-ord-([A-G]#?)(\d)-", f.name)
            if mt:
                x, fs = _mono(f)
                keep(_midi(mt.group(1), int(mt.group(2))), _steady(x, fs), fs)
    elif which == "philharmonia":
        for f in sorted((SAMPLES / "Philharmonia flute" / "flute").glob("flute_*_normal.mp3")):
            mt = re.match(r"flute_([A-G]s?)(\d)_(1|15)_(\w[\w-]*)_normal", f.name)
            if mt and mt.group(4) == _PHIL_DYN[dyn]:
                try:
                    x, fs = _mono(f)
                except Exception:  # noqa: BLE001  (an unreadable mp3 is skipped)
                    continue
                keep(_midi(mt.group(1).replace("s", "#"), int(mt.group(2))), _steady(x, fs), fs)
    elif which == "good-sounds":
        gs = SAMPLES / "good-sounds flute"
        for row in csv.DictReader(open(gs / "flute_index.csv", encoding="utf-8")):
            if row["klass"] == "good-sound" and row["note"]:
                try:
                    m = _midi(row["note"].upper().replace("S", "#"), int(row["octave"]))
                except ValueError:
                    continue
                x, fs = _mono(gs / row["path"])
                keep(m, _steady(x, fs), fs)
    return out


def consensus(dyn: str = "mf") -> dict[int, dict]:
    """Per note the median over CONSENSUS_SETS[dyn] (each set's h1-h8 floored at -50 dB, its
    band shares and noise between harmonics); cached in embouchure/consensus_<dyn>.json."""
    path = OUT / f"consensus_{dyn}.json"
    if path.exists():
        return {int(k): v for k, v in json.loads(path.read_text(encoding="utf-8")).items()}
    sets = [reference_set(w, dyn) for w in CONSENSUS_SETS[dyn]]
    out = {}
    for m in sorted(set().union(*sets)):
        rs = [st[m] for st in sets if m in st]
        out[m] = {
            "h_db": np.median([np.maximum(r["h_db"], -50) for r in rs], axis=0).tolist(),
            "bands_db": np.median([r["bands_db"] for r in rs], axis=0).tolist(),
            "noise_db": np.median([r["noise_db"] for r in rs], axis=0).tolist(),
            "n_sets": len(rs),
        }
    OUT.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=0), encoding="utf-8")
    return out


def target_tones(target: str) -> dict[int, dict]:
    """'iowa' (FL1's first searches: Iowa mf) or 'consensus-<dyn>'."""
    if target == "iowa":
        return iowa("mf")
    return consensus(target.split("-", 1)[1])


# The harmonics' weights in the tone distance (h1-h8). All 1 until 2026-12-02; then the resolved
# harmonics h1-h5 full and h6-h8 a quarter (``--harm-weights resolved``): the ear hears an
# instrument's colour in the harmonics it resolves (about the first five or six), and the equal
# weights let the second octave keep a weak h2 / h3 under a strong h4-h6 plateau (the user's
# "nasal", "almost synth").
HARM_WEIGHTS = {"equal": (1.0,) * 8, "resolved": (1.0, 1.0, 1.0, 1.0, 1.0, 0.25, 0.25, 0.25)}
HARM_WEIGHT = "equal"


def distance(r: dict, target: dict) -> dict:
    """Tone distance to a reference note: h1-h8 rms (dB, floored at -50; weighted by
    ``HARM_WEIGHTS[HARM_WEIGHT]``) and bands rms."""
    a = np.maximum(r["h_db"], -50)
    b = np.maximum(target["h_db"], -50)
    w = np.asarray(HARM_WEIGHTS[HARM_WEIGHT][: len(a)])
    hd = float(np.sqrt(np.sum(w * (a - b) ** 2) / np.sum(w)))
    bd = float(np.sqrt(np.mean(np.subtract(r["bands_db"], target["bands_db"]) ** 2)))
    nd = float(np.mean(np.subtract(r["noise_db"][2:], target["noise_db"][2:])))
    return {"harm_rms_db": hd, "bands_rms_db": bd, "hiss_db": nd}


# --- the exploration ---------------------------------------------------------------------

EXPLORE_NOTES = (60, 67, 72, 79, 84)


GRIDS = {
    # The first look: the profile, the jitter, the aim, W / h and the pressure.
    "levers": {
        "B_OVER_H": (0.4, 0.75),
        "TAU_JITTER": (0.0, 0.05, 0.1, 0.2),
        "yh": (0.1, 0.4),
        "wh": (4.0, 5.5, 7.0, 9.0),
        "p": (0.7, 1.0, 1.4),
    },
    # The low notes without jitter: the receptivity (Fletcher's displacement vs de la Cuadra's
    # velocity), the jet's length, W / h, the aim and the pressure.
    "receptivity": {
        "TAU_JITTER": (0.0,),
        "RECEPTIVITY": ("cuadra", "fletcher"),
        "w": (1.0, 1.25),
        "wh": (4.0, 7.0, 10.0),
        "yh": (0.1, 0.4),
        "p": (0.6, 1.0, 1.4),
    },
    # The edge's interaction length (jet.EDGE_AVERAGE) in place of the jitter.
    "edge": {
        "TAU_JITTER": (0.0, 0.05),
        "EDGE_AVERAGE": (0.5, 1.0, 1.5, 2.0),
        "wh": (5.0, 7.0),
        "p": (0.8, 1.2),
    },
    # With the edge's averaging and no jitter: the tone's levers (aim, pressure toward the
    # octave, W / h, the profile).
    "edge_tone": {
        "TAU_JITTER": (0.0,),
        "EDGE_AVERAGE": (0.7, 1.0),
        "B_OVER_H": (0.4, 0.75),
        "yh": (0.1, 0.3, 0.6, 1.0),
        "wh": (4.0, 6.0, 8.0),
        "p": (1.0, 1.4, 1.8),
    },
    # The two global constants (the edge's averaging, the lips' profile) under a per-note
    # embouchure grid inside Fletcher's ranges (p +-50 %, W +-20 %).
    "constants": {
        "TAU_JITTER": (0.0,),
        "EDGE_AVERAGE": (0.5, 1.0),
        "B_OVER_H": (0.4, 0.75),
        "p": (0.9, 1.2, 1.5),
        "w": (0.85, 1.0, 1.15),
        "wh": (4.0, 6.0, 8.0),
        "yh": (0.0, 0.2, 0.4),
    },
    # The third octave (cross fingerings on resonances 3-5): silent at the medians.
    "third": {
        "TAU_JITTER": (0.0,),
        "B_OVER_H": (0.75,),
        "turb": (0.003,),
        "TURB_HZ": (2500.0,),
        "EDGE_AVERAGE": (0.0, 1.0),
        "p": (1.0, 1.5, 2.0, 2.5),
        "w": (0.8, 1.0, 1.2),
        "wh": (4.0, 7.0, 10.0),
        "yh": (0.1, 0.3),
    },
    # The jitter's band: a slow wander may still break the slow-building aeolian regimes while
    # leaving the harmonics sharp.
    "jitter_band": {
        "TAU_JITTER": (0.05, 0.1, 0.2),
        "TAU_JITTER_HZ": (20.0, 60.0, 150.0, 300.0),
        "w": (1.0, 1.25),
    },
    # The jet front's arrival on (FLUTE_PLAN.md "The jet front's arrival") over the mf search
    # grid, at the jet's spatial growth 0.3 (Auvray) and 0.4 (Terrien): does a cell speak fast?
    "front_alpha": {
        "TAU_JITTER": (0.0,),
        "EDGE_AVERAGE": (1.0,),
        "B_OVER_H": (0.75,),
        "turb": (0.003,),
        "TURB_HZ": (2500.0,),
        "FRONT": (True,),
        "ALPHA_I_H": (0.3, 0.4),
        "p": (0.8, 1.0, 1.2, 1.5),
        "w": (0.85, 1.0, 1.2),
        "wh": (4.0, 6.0, 8.0, 10.0),
        "yh": (0.1, 0.2, 0.4),
    },
    # Fletcher's receptivity without jitter: the even harmonics from the aim and the profile.
    "aim": {
        "TAU_JITTER": (0.0,),
        "RECEPTIVITY": ("fletcher",),
        "B_OVER_H": (0.4, 0.75),
        "yh": (0.3, 0.6, 1.0, 1.5),
        "wh": (4.0, 6.0),
        "w": (1.0, 1.25),
        "p": (0.6, 0.9),
    },
}


def explore(name: str, notes=EXPLORE_NOTES) -> None:
    grid = GRIDS[name]
    keys = list(grid)
    cells = [
        {"midi": m, **dict(zip(keys, vals, strict=True))}
        for m in notes
        for vals in itertools.product(*grid.values())
    ]
    print(f"{len(cells)} cells")
    rows = run_cells(cells)
    ref_mf = iowa("mf")
    for r in rows:
        if r["midi"] in ref_mf:
            r.update(distance(r, ref_mf[r["midi"]]))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"explore_{name}.json").write_text(
        json.dumps({"grid": grid, "rows": rows, "iowa_mf": ref_mf}, indent=0), encoding="utf-8"
    )
    summarize(rows, ref_mf, keys)


def summarize(rows: list[dict], ref_mf: dict, levers: list[str]) -> None:
    for m in sorted({r["midi"] for r in rows}):
        sub = [r for r in rows if r["midi"] == m]
        ok = [r for r in sub if r["speaks"]]
        noise = np.round(ref_mf[m]["noise_db"], 1).tolist() if m in ref_mf else None
        print(f"\n{fl.name_of(m)}: {len(ok)} of {len(sub)} speak; Iowa noise {noise}")
        ok.sort(key=lambda r: r.get("harm_rms_db", 99) + r.get("bands_rms_db", 99))
        for r in ok[:8]:
            head = " ".join(f"{k} {r[k]}" for k in levers)
            print(
                f"  {head}: {r['cents']:+5.0f} c "
                f"harm {r.get('harm_rms_db', 0):5.1f} bands {r.get('bands_rms_db', 0):5.1f} "
                f"hiss {r.get('hiss_db', 0):+5.1f} h {np.round(r['h_db'][:5], 0).tolist()}"
            )
    # Per lever: the share speaking and the median hiss among speaking cells.
    for lever in levers:
        vals = sorted({r[lever] for r in rows}, key=str)
        parts = []
        for v in vals:
            sub = [r for r in rows if r[lever] == v]
            ok = [r for r in sub if r["speaks"]]
            hiss = np.median([r["hiss_db"] for r in ok if "hiss_db" in r]) if ok else float("nan")
            parts.append(f"{v}: {len(ok)}/{len(sub)} hiss {hiss:+.1f}")
        print(f"{lever:10s} " + " | ".join(parts))


# --- the search per note ------------------------------------------------------------------

# The jet's global constants for the search (decided by the explorations above; FLUTE_PLAN.md
# "FL1"): no jitter, the edge's averaging over its interaction length, the wider lip-jet
# profile, and the breath's turbulence on (the chosen cells must stay in register with it).
# Since search v4 the jet's front arrives (jet.FRONT; FLUTE_PLAN.md "The jet front's arrival");
# ``--set K=V`` changes a constant for one search (its JSON's "global" keeps them, and the
# passage plays a search's notes with its own globals).
# Since 2026-12-02 (Fable's approved take, docs/fable/FLUTE_TONE_FABLE.md) the jet that is played:
# the measured growth (ALPHA_I_H 0.195, DELTA_D_SCALE 2.25), B_OVER_H 0.75, no saturation, the
# pulsed flux noise 0.008 at 1.5 kHz, and the position turbulence 0.0005 b (was 0.003 b: the flux
# noise now carries the breath's sound). The same values as jet.py's defaults and
# config/woodwind/flute.json's. Since the drive search (later the same day) the flux noise's
# corner follows the jet's Uj / h (JET_NOISE_STROUHAL 32,000).
GLOBAL = {
    "TAU_JITTER": 0.0,
    "EDGE_AVERAGE": 1.0,
    "B_OVER_H": 0.75,
    "turb": 0.0005,
    "TURB_HZ": 2500.0,
    "FRONT": True,
    "ALPHA_I_H": 0.195,
    "DELTA_D_SCALE": 2.25,
    "CHANNEL_STOP": True,
    "JET_NOISE": 0.008,
    "JET_NOISE_HZ": 1500.0,
    "JET_NOISE_PULSED": True,
    "JET_NOISE_STROUHAL": 32000.0,
    "ETA_SAT": 0.0,
}


def parse_set(items: list[str]) -> dict:
    """K=V pairs: true / false, else a float, else the string."""
    out = {}
    for it in items:
        k, v = it.split("=", 1)
        low = v.lower()
        out[k] = True if low == "true" else False if low == "false" else _num(v)
    return out


def _num(v: str):
    try:
        return float(v)
    except ValueError:
        return v


# The player's grid per note, relative to Fletcher's medians (his ranges: p +-50 %, W +-20 %;
# de la Cuadra's W / h 4-10).
SEARCH = {
    "p": (0.8, 1.0, 1.2, 1.5),
    "w": (0.85, 1.0, 1.2),
    "wh": (4.0, 6.0, 8.0, 10.0),
    "yh": (0.1, 0.2, 0.4),
}
LEVEL_SPAN_DB = 10.0  # cells this far under the note's loudest speaking cell cost nothing more
LEVEL_WEIGHT = 0.5  # dB of cost per dB below that
# Speech and steadiness (the user heard the top notes strain: C6 / D6 took ~92 ms to 70 % and
# wobbled 16 %; real flutes speak in ~20-40 ms, Grobben 1967's 20-25 cycles staccato):
SPEAK_FREE_CYCLES = 25.0  # no cost up to this many of the note's periods (Grobben's 20-25)
SPEAK_WEIGHT = 0.1  # per period beyond: 10 periods slower costs as much as 1 dB of tone
WOBBLE_FREE = 0.02
WOBBLE_WEIGHT = 50.0  # per unit of wobble beyond: 2 % more costs 1
# Soft playing (FL3's first grid): Fletcher 1975 s. I's players A and D halved the pressure
# for pp, B and C kept it and made the lips' opening smaller; both within this grid.
SEARCH_PP = {
    "p": (0.45, 0.6, 0.8, 1.0),
    "w": (0.85, 1.0, 1.2),
    "wh": (4.0, 6.0, 8.0, 10.0),
    "yh": (0.1, 0.2, 0.4),
}
# The aim past 0.4 h (2026-12-02, ``flute_h2_study.py``): y0 / h 0.7-1.0 gives the second octave its
# octave harmonic (D5 h2 -15.7 -> -2..-4 dB re h1, the reference +2.3) at the cost of speech; the
# search's speech term trades the two.
SEARCH_AIM = {**SEARCH, "yh": (0.1, 0.2, 0.4, 0.7, 1.0)}
# The whole tone lever (2026-12-02, after the Rust port): the aim to 1.0 h and the breath to 2.2 x
# (Fletcher's "just short of overblowing"), with the lip-jet profile B_OVER_H set per search.
SEARCH_FULL = {
    "p": (0.8, 1.0, 1.2, 1.5, 1.8, 2.2),
    "w": (0.85, 1.0, 1.2),
    "wh": (4.0, 6.0, 8.0, 10.0),
    "yh": (0.1, 0.2, 0.4, 0.7, 1.0),
}
SEARCH_GRIDS = {"mf": SEARCH, "pp": SEARCH_PP, "mf_aim": SEARCH_AIM, "mf_full": SEARCH_FULL}
TUNE_WINDOW = (0.8, 0.9, 1.0, 1.1)  # the uncovered window's radius, x Dickens's 3.9 mm
IN_TUNE_C = 30.0  # a cell counts as the note within this before the coverage tunes it


def nearest_ref(midi: int, ref_mf: dict) -> dict:
    return ref_mf[min(ref_mf, key=lambda m: abs(m - midi))]


def security(rows: list[dict], grid: dict) -> dict[tuple, float]:
    """Per cell: the share of its axial grid neighbours (one step along one lever) that speak
    in tune, as a player's margin (the oboe's ``most_secure``)."""
    keys = list(grid)
    idx = {k: {v: i for i, v in enumerate(grid[k])} for k in keys}
    ok = {tuple(idx[k][r[k]] for k in keys): r["speaks"] and abs(r["cents"]) < IN_TUNE_C
          for r in rows}  # fmt: skip
    out = {}
    for cell in ok:
        nb = []
        for d in range(len(keys)):
            for s in (-1, 1):
                c2 = list(cell)
                c2[d] += s
                if tuple(c2) in ok:
                    nb.append(ok[tuple(c2)])
        out[cell] = float(np.mean(nb)) if nb else 0.0
    return out


def choose(rows: list[dict], grid: dict, target: dict) -> dict | None:
    """The cell a player settles on: speaking in tune, with the most secure neighbourhood, then
    the closest to Iowa (h1-h8 and bands)."""
    keys = list(grid)
    idx = {k: {v: i for i, v in enumerate(grid[k])} for k in keys}
    sec = security(rows, grid)
    ok = [r for r in rows if r["speaks"] and abs(r["cents"]) < IN_TUNE_C]
    if not ok:
        return None
    top_db = max(20 * math.log10(r["rms_pa"]) for r in ok)
    best, best_cost = None, math.inf
    for r in ok:
        d = distance(r, target)
        s = sec[tuple(idx[k][r[k]] for k in keys)]
        short_db = max(0.0, top_db - LEVEL_SPAN_DB - 20 * math.log10(r["rms_pa"]))
        cost = d["harm_rms_db"] + 0.5 * d["bands_rms_db"] + 10 * (1 - s) + LEVEL_WEIGHT * short_db
        cycles = min(r["speak_ms"], 400.0) * 1e-3 * hz(r["midi"])
        cost += SPEAK_WEIGHT * max(0.0, cycles - SPEAK_FREE_CYCLES)
        cost += WOBBLE_WEIGHT * max(0.0, r["wobble"] - WOBBLE_FREE)
        if cost < best_cost:
            best, best_cost = {**r, **d, "security": s, "cost": cost}, cost
    return best


def search(notes: list[int], name: str = "search", target: str = "iowa", grid: str = "mf") -> dict:
    g = SEARCH_GRIDS[grid]
    keys = list(g)
    cells = [
        {"midi": m, **GLOBAL, **dict(zip(keys, vals, strict=True))}
        for m in notes
        for vals in itertools.product(*g.values())
    ]
    print(f"{len(cells)} cells")
    rows = run_cells(cells)
    (OUT / f"{name}_rows.json").write_text(json.dumps(rows, indent=0), encoding="utf-8")
    return finish(rows, notes, name, target, grid)


def rescore(source: str, notes: list[int] | None, name: str, target: str, grid: str = "mf") -> dict:
    """A finished search's cells chosen again against another target (no grid re-run; the
    coverage tuning and the check re-run)."""
    rows = json.loads((OUT / f"{source}_rows.json").read_text(encoding="utf-8"))
    notes = notes or sorted({r["midi"] for r in rows})
    return finish([r for r in rows if r["midi"] in notes], notes, name, target, grid)


def finish(rows: list[dict], notes: list[int], name: str, target: str, grid: str = "mf") -> dict:
    ref_mf = target_tones(target)
    g = SEARCH_GRIDS[grid]
    keys = list(g)
    chosen = {}
    for m in notes:
        c = choose([r for r in rows if r["midi"] == m], g, nearest_ref(m, ref_mf))
        chosen[m] = c
    # Tune each chosen cell's pitch by the lip coverage (the uncovered window).
    tune_cells = [
        {**{k: c[k] for k in ("midi", *GLOBAL, *keys)}, "window_r": fl.WINDOW_R_M * t}
        for m, c in chosen.items()
        if c is not None
        for t in TUNE_WINDOW
    ]
    tuned = run_cells(tune_cells) if tune_cells else []
    for m, c in chosen.items():
        if c is None:
            continue
        tr = [r for r in tuned if r["midi"] == m and r["speaks"]]
        if len(tr) >= 2:
            # The coverage where the pitch crosses the note (linear in the window's radius).
            xs = np.array([r["window_r"] for r in tr])
            ys = np.array([r["cents"] for r in tr])
            slope, icpt = np.polyfit(xs, ys, 1)
            if slope != 0:
                lo, hi = fl.WINDOW_R_M * 0.75, fl.WINDOW_R_M * 1.15
                c["window_r"] = float(np.clip(-icpt / slope, lo, hi))
                c["cents_per_mm"] = float(slope * 1e-3)
    verify = [
        {
            **{k: c[k] for k in ("midi", *GLOBAL, *keys)},
            "window_r": c.get("window_r", fl.WINDOW_R_M),
        }  # fmt: skip
        for c in chosen.values()
        if c is not None
    ]
    final = {r["midi"]: r for r in run_cells(verify)} if verify else {}
    # A coverage that loses the note: the tuning cell nearest in tune that spoke, else the
    # untuned cell.
    for m, f in list(final.items()):
        if f["speaks"]:
            continue
        spoke = [r for r in tuned if r["midi"] == m and r["speaks"]]
        if spoke:
            final[m] = min(spoke, key=lambda r: abs(r["cents"]))
        else:
            final[m] = {**chosen[m]}
            final[m]["window_r"] = fl.WINDOW_R_M
    out = {"global": GLOBAL, "grid": g, "target": target, "notes": {}}
    for m in notes:
        c, f = chosen[m], final.get(m)
        if c is None or f is None:
            out["notes"][fl.name_of(m)] = None
            print(f"{fl.name_of(m):4s}  no cell speaks")
            continue
        f.update(distance(f, nearest_ref(m, ref_mf)))
        out["notes"][fl.name_of(m)] = {"cell": c, "final": f}
        print(
            f"{fl.name_of(m):4s} p {c['p']:.2f} w {c['w']:.2f} W/h {c['wh']:.0f} y/h {c['yh']:.1f} "
            f"win {f['window_r'] * 1e3:.2f} mm sec {c['security']:.2f}: {f['cents']:+5.1f} c "
            f"{'speaks' if f['speaks'] else 'LOST'} harm {f['harm_rms_db']:5.1f} "
            f"bands {f['bands_rms_db']:5.1f} {f['rms_pa'] * 1e3:6.1f} mPa "
            f"speaks in {f['speak_ms']:5.1f} ms wobble {f['wobble'] * 100:4.1f} %"
        )
    good = [v["final"] for v in out["notes"].values() if v and v["final"]["speaks"]]
    if good:
        out["summary"] = {
            "speaking": len(good),
            "of": len(notes),
            "cents_rms": float(np.sqrt(np.mean([g["cents"] ** 2 for g in good]))),
            "harm_rms_db_mean": float(np.mean([g["harm_rms_db"] for g in good])),
            "bands_rms_db_mean": float(np.mean([g["bands_rms_db"] for g in good])),
            "speak_ms_median": float(np.median([g["speak_ms"] for g in good])),
            "wobble_median": float(np.median([g["wobble"] for g in good])),
        }
        print(json.dumps(out["summary"]))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    return out


# --- listening --------------------------------------------------------------------------

AB_SECONDS = 1.6


def _render(c: dict) -> tuple[int, np.ndarray]:
    for k in CONSTS:
        if k in c:
            setattr(jet, k, c[k])
    midi = c["midi"]
    ctl = fl.held_note(midi, AB_SECONDS, emb_of(midi, c))
    if c.get("turb"):
        ctl.turbulence = np.full(ctl.mouth_pa.size, float(c["turb"]))
    return midi, jet.simulate(fl.pearl_pf661(), ctl, seed=c.get("seed", 1))["radiated"]


def ab(name: str, notes: list[int], out_name: str) -> None:
    """Each chosen note after Iowa's (mf, non-vibrato), LUFS-matched, 1.1 s each."""
    import soundfile as sf

    from varimu.invented import common

    res = json.loads((OUT / f"{name}.json").read_text(encoding="utf-8"))
    cells = []
    for m in notes:
        v = res["notes"].get(fl.name_of(m))
        if v:
            cells.append({k: v["final"][k] for k in v["final"] if k in (*CONSTS, "midi", "turb",
                          "p", "w", "wh", "yh", "window_r", "face")})  # fmt: skip
    with ProcessPoolExecutor(WORKERS) as ex:
        model = dict(ex.map(_render, cells))
    real = {}
    for octave in ref.FLUTE_OCTAVES:
        real.update(ref.notes("mf", octave, ref.FLUTE))
    fs = common.FS
    gap = np.zeros(int(0.25 * fs))
    parts = []
    for m in notes:
        if m not in model:
            continue
        y = signal.resample_poly(model[m], fs, FS_SIM)[int(SETTLE_S * fs) : int(1.4 * fs)]
        pair = [y]
        if m in real:
            pair.insert(0, signal.resample_poly(real[m], fs, 44100)[: y.size])
        for z in pair:
            z = z * common.loudness_gain(z)
            fade = int(0.01 * fs)
            z[:fade] *= np.linspace(0, 1, fade)
            z[-fade:] *= np.linspace(1, 0, fade)
            parts += [z, gap]
        parts.append(gap)
    out = np.concatenate(parts)
    out *= min(1.0, 0.99 / np.max(np.abs(out)))
    path = OUT.parent / f"{out_name}.wav"
    sf.write(path, out.astype(np.float32), fs, subtype="FLOAT")
    print(f"wrote {path}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--explore", choices=sorted(GRIDS))
    ap.add_argument("--search", action="store_true")
    ap.add_argument("--name", default="search")
    ap.add_argument("--notes", type=int, nargs="*", default=None)
    ap.add_argument("--target", default="iowa", help="iowa | consensus-pp | consensus-mf | ...")
    ap.add_argument("--rescore", metavar="SOURCE", help="choose again from SOURCE's cells")
    ap.add_argument("--grid", default="mf", choices=sorted(SEARCH_GRIDS))
    ap.add_argument("--ab", metavar="OUT", help="render the search NAME's notes vs Iowa -> OUT.wav")
    ap.add_argument("--set", nargs="*", default=[], help="global jet constants, K=V")
    ap.add_argument("--harm-weights", default="equal", choices=sorted(HARM_WEIGHTS))
    a = ap.parse_args()
    GLOBAL.update(parse_set(a.set))
    global HARM_WEIGHT
    HARM_WEIGHT = a.harm_weights
    if a.explore:
        explore(a.explore, a.notes or list(EXPLORE_NOTES))
    if a.search:
        search(a.notes or list(range(60, 86)), a.name, a.target, a.grid)
    if a.rescore:
        rescore(a.rescore, a.notes, a.name, a.target, a.grid)
    if a.ab:
        ab(a.name, a.notes or [60, 64, 67, 69, 72, 76, 79, 81, 84], a.ab)


if __name__ == "__main__":
    main()
