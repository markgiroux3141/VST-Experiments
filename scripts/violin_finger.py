"""How a stopping finger terminates a string (docs/VIOLIN_HANDOFF.md item 1, docs/VIOLIN_PLAN.md
"The finger's termination").

``reflection``: the finger's reflection coefficient R(f) measured in the engine itself. A test
string 2 m long with the D string's tension, density and stiffness (losses negligible, the bridge
nearly rigid), the finger pressed at 1.0 m from the bridge; a pluck at 0.5 m lets go in 0.05 ms
and its velocity pulse runs toward the finger. A probe at 0.75 m sees the incident pulse, then
the reflected one (the bridge's reflection arrives later); another at 1.25 m sees what passes
the finger. Per frequency: the energy the stop absorbs per reflection, 1 - |R|^2 - |T|^2 (what
reaches the string beyond is counted apart: on a violin it comes back from the nut), and the end
correction (R's phase as a shift of a rigid end) -> ``reports/violin/finger/reflection.json``.

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_finger.py reflection [--variants NAME ...]

``q``: S08 Table VI on the model: the D string plucked open and stopped at 1.032 x its frequency
(S08's clamp, adjusted to a finger's damping by pizzicato decays), the fundamental's decay time
tau1 and Q1 = pi f1 tau1; S08: tau 0.448 s open, 0.296 s stopped (x 0.66) ->
``reports/violin/finger/q_s08.json``.

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_finger.py q [--variants NAME ...]
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "violin" / "finger"
sys.path.insert(0, str(ROOT / "scripts"))

# finger variants: fields of engine.Finger over violin.FINGER
VARIANTS: dict[str, dict] = {
    "now": {},
    "rigid": {"r_n_s_m": 0.0, "k_n_m": 1e7},
    "pulp1": {"pulp_r_n_s_m": 1.0},
    "pulp0.3": {"pulp_r_n_s_m": 0.3},
    "k1.3e5": {"k_n_m": 1.3e5},
    "k1e5": {"k_n_m": 1.0e5},
    "k1.1e5": {"k_n_m": 1.1e5},
    "k1.2e5": {"k_n_m": 1.2e5},
    "k7e4": {"k_n_m": 7.0e4},
    "k5e4": {"k_n_m": 5.0e4},
    "w4": {"width_m": 0.004},
    "rigid_w4": {"r_n_s_m": 0.0, "k_n_m": 1e7, "width_m": 0.004},
    "k1e5_r50": {"k_n_m": 1.0e5, "r_n_s_m": 50.0},
    # the pulp behind the stop, on the afterlength (toward the nut)
    "nutpulp1": {"pulp_r_n_s_m": 1.0, "pulp_offset_m": -0.006},
    "nutpulp0.3": {"pulp_r_n_s_m": 0.3, "pulp_offset_m": -0.006},
    # the E's soft stop (violin.FINGER_E_TRIED) and its afterlength damped by the pulp behind it
    "esoft": {"k_n_m": 1.3e4, "r_n_s_m": 0.35},
    "esoft_nut0.3": {"k_n_m": 1.3e4, "r_n_s_m": 0.35, "pulp_r_n_s_m": 0.3, "pulp_offset_m": -0.006},
    "esoft_nut1": {"k_n_m": 1.3e4, "r_n_s_m": 0.35, "pulp_r_n_s_m": 1.0, "pulp_offset_m": -0.006},
    "esoft_nut3": {"k_n_m": 1.3e4, "r_n_s_m": 0.35, "pulp_r_n_s_m": 3.0, "pulp_offset_m": -0.006},
}

L_M, X_FINGER, X_PLUCK, X_IN, X_OUT = 2.0, 1.0, 0.5, 0.75, 1.25
BANDS_HZ = (200, 300, 500, 800, 1000, 1500, 2000, 3000, 4000, 6000, 8000)


def finger_of(fields: dict):
    from varimu.violin import violin as vn

    return dataclasses.replace(vn.FINGER, **fields)


def reflection_run(name: str, fields: dict) -> dict:
    from varimu.violin import engine as en
    from varimu.violin import fd
    from varimu.violin import violin as vn

    fs = en.FS_SIM
    s = vn.STRINGS[1]
    t = vn.tensions_n()[1]
    c = math.sqrt(t / s.rho_l)
    g = fd.build(L_M, t, s.rho_l, s.ei, (300.0, 200.0, 4000.0, 100.0), fs)
    # a bridge 10 kg on a 20 Hz mode: rigid for the window
    m, w = 10.0, 2 * math.pi * 20.0
    body = en.Body(
        a=np.array([[0.0, 1.0], [-w * w, -w / 5]]),
        b=np.array([0.0, 1.0 / m]),
        cw=np.array([1.0, 0.0]),
        cp=np.array([0.0, 0.0]),
    )
    t_pull, t_after = 0.010, 0.012
    n = int((t_pull + t_after) * fs)
    one = np.ones((n, 1))
    tt = np.arange(n) / fs
    pull = np.minimum(tt / t_pull, 1.0)
    ctl = en.Controls(
        bow_v_m_s=np.zeros(n),
        bow_force_n=np.zeros((n, 1)),
        bow_x_m=np.full(n, 0.05),
        finger_string=np.zeros((n, 1), dtype=int),
        finger_x_m=X_FINGER * one,
        finger_press=one.copy(),
        pluck_string=np.zeros((n, 1), dtype=int),
        pluck_x_m=X_PLUCK * one,
        pluck_y_m=(2e-3 * pull)[:, None],
        pluck_press=one.copy(),
        pluck_release_n=np.full((n, 1), 0.05),
    )
    pluck = en.Pluck(vn.PLUCK.k_n_m, vn.PLUCK.r_n_s_m, 0.004, 0.05e-3)
    probes = tuple(int(round(x / g.h)) for x in (X_IN, X_OUT))
    out = en.simulate(
        [g], body, vn.FRICTION, finger_of(fields), vn.BOW_WIDTH_M, ctl, probes=probes, pluck=pluck
    )
    rel = out["pluck_release"]
    i_rel = int(rel[0, 0])
    v = np.diff(out["probe"], axis=0) * fs  # velocity at the probes

    def window(sig, t_arr, half_s):
        a, b = int((t_arr - half_s) * fs), int((t_arr + half_s) * fs)
        seg = np.zeros_like(sig)
        tw = np.arange(a, b)
        seg[a:b] = sig[a:b] * np.hanning(b - a)
        del tw
        return seg

    t_rel = i_rel / fs
    half = 0.9 * min(X_FINGER - X_IN, X_IN - X_PLUCK, X_PLUCK) / c
    inc = window(v[:, 0], t_rel + (X_IN - X_PLUCK) / c, half)
    ref = window(v[:, 0], t_rel + (2 * X_FINGER - X_PLUCK - X_IN) / c, half)
    tra = window(v[:, 1], t_rel + (X_OUT - X_PLUCK) / c, half)
    nfft = 1 << 16
    f = np.fft.rfftfreq(nfft, 1 / fs)
    vi, vr, vt = (np.fft.rfft(x, nfft) for x in (inc, ref, tra))
    # the reflected pulse's extra path 2 (X_FINGER - X_IN) and the transmitted's (X_OUT - X_IN)
    rr = vr / vi * np.exp(2j * math.pi * f * 2 * (X_FINGER - X_IN) / c)
    tr = vt / vi * np.exp(2j * math.pi * f * (X_OUT - X_IN) / c)
    rows = []
    for fb in BANDS_HZ:
        sel = (f > fb / 1.12) & (f < fb * 1.12)
        r2 = float(np.mean(np.abs(rr[sel]) ** 2))
        t2 = float(np.mean(np.abs(tr[sel]) ** 2))
        ph = float(np.angle(np.mean(-rr[sel])))  # a rigid end: R = -1
        # R = -exp(-2 i omega delta / c): delta the end's shift toward the nut (m)
        delta = -ph * c / (2 * 2 * math.pi * fb)
        rows.append(
            {
                "f_hz": fb,
                "absorbed": round(1 - r2 - t2, 5),
                "transmitted": round(t2, 6),
                "end_shift_mm": round(1e3 * delta, 3),
            }
        )
    return {"variant": name, "fields": fields, "z0_kg_s": math.sqrt(t * s.rho_l), "bands": rows}


def reflection(names: list[str]) -> list[dict]:
    with ProcessPoolExecutor(min(len(names), 7)) as ex:
        res = list(ex.map(reflection_run, names, [VARIANTS[k] for k in names]))
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "reflection.json"
    old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    old.update({r["variant"]: r for r in res})
    path.write_text(json.dumps(old, indent=1) + "\n", encoding="utf-8")
    for r in res:
        print(r["variant"], r["fields"])
        for b in r["bands"]:
            print(
                f"  {b['f_hz']:5d} Hz absorbed {b['absorbed']:+.4f} trans {b['transmitted']:.5f} "
                f"shift {b['end_shift_mm']:+.2f} mm"
            )
    return res


S08_STOP = 1.032  # S08 Table VI's stopped D: f1 = Q1 / (pi tau1) = 281 / (pi 0.296 s) ~ 303 Hz
S08_TAU_OPEN_S, S08_TAU_STOPPED_S = 0.448, 0.296  # S08 Table VI, violin D, the fundamental


def q_run(name: str, fields: dict, stop: float, seed: int = 0) -> dict:
    """S08 Table VI's measurement on the model: the D string plucked in the bowing direction at
    beta ~1/18 (a wire pulled until it broke: a release in ~0.05 ms), open or stopped at
    ``stop`` x the open frequency; the fundamental's decay time tau1 (amplitude, 1 / e) from its
    band's envelope 0.1-1.0 s after the release, on the instrument's body with the other three
    strings free."""
    from scipy import signal as sg

    from varimu.violin import engine as en
    from varimu.violin import violin as vn

    fs = en.FS_SIM
    length = vn.LENGTH_M / stop if stop > 1 else vn.LENGTH_M
    f1 = vn.OPEN_HZ[1] * (stop if stop > 1 else 1.0)
    t_pull, t_ring = 0.02, 1.3
    n = int((t_pull + t_ring) * fs)
    one = np.ones((n, 1))
    tt = np.arange(n) / fs
    rng = np.random.default_rng([seed, 7])
    ctl = en.Controls(
        bow_v_m_s=np.zeros(n),
        bow_force_n=np.zeros((n, 4)),
        bow_x_m=np.full(n, 0.05),
        finger_string=np.full((n, 1), 1 if stop > 1 else -1),
        finger_x_m=length * one,
        finger_press=one.copy(),
        pluck_string=np.ones((n, 1), dtype=int),
        pluck_x_m=(length / 18) * one,
        pluck_y_m=(1e-3 * np.minimum(tt / t_pull, 1.0))[:, None],
        pluck_press=one.copy(),
        pluck_release_n=np.full((n, 1), 0.3 * (1 + 0.01 * rng.standard_normal())),
    )
    pluck = en.Pluck(vn.PLUCK.k_n_m, vn.PLUCK.r_n_s_m, 0.004, 0.05e-3)
    out = en.simulate(
        vn.grids(), vn.body(), vn.FRICTION, finger_of(fields), vn.BOW_WIDTH_M, ctl, pluck=pluck
    )
    i_rel = int(out["pluck_release"][0, 0])
    x = out["bridge_n"][i_rel:]
    sos = sg.butter(2, (f1 / 1.06, f1 * 1.06), "bandpass", fs=fs, output="sos")
    y = sg.sosfiltfilt(sos, x)
    env = np.abs(sg.hilbert(y))
    t = np.arange(env.size) / fs
    sel = (t > 0.1) & (t < 1.0)
    slope = np.polyfit(t[sel], np.log(env[sel]), 1)[0]
    tau = -1.0 / slope
    return {
        "variant": name,
        "stop": stop,
        "f1_hz": round(f1, 1),
        "tau1_s": round(float(tau), 4),
        "q1": round(float(math.pi * f1 * tau), 1),
    }


def q_study(names: list[str]) -> dict:
    jobs = [("open", {}, 1.0)] + [(k, VARIANTS[k], S08_STOP) for k in names]
    with ProcessPoolExecutor(min(len(jobs), 7)) as ex:
        res = list(ex.map(q_run, *zip(*jobs, strict=True)))
    tau_open = res[0]["tau1_s"]
    for r in res:
        r["tau_ratio"] = round(r["tau1_s"] / tau_open, 3)
    out = {
        "s08": {
            "tau_open_s": S08_TAU_OPEN_S,
            "tau_stopped_s": S08_TAU_STOPPED_S,
            "tau_ratio": round(S08_TAU_STOPPED_S / S08_TAU_OPEN_S, 3),
        },
        "model": res,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "q_s08.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print("S08", out["s08"])
    for r in res:
        print(r)
    return out


STOP_MIDIS = (77, 78, 80, 82, 84)  # F5 F#5 G#5 A#5 C6 on the E (Iowa's stopped pizz notes)
# Iowa's stopped E pizz, every take (T60, s): each onset of its sulE files (pp E5B5; mf E5Ab5,
# Ab5F6; ff E5A5, Bb5G6) found by reference.onsets, named by its YIN pitch, measured by
# reference.pluck_measure (2026-12-01, session 15). One take per note scatters x 2-5: the fits use
# the medians (docs/VIOLIN_PLAN.md "The afterlength damped, and the E string's stop").
IOWA_E_T60_TAKES_S = {
    77: (0.66, 0.82, 0.51, 0.34, 0.30),
    78: (0.73, 0.41, 0.73, 0.49, 0.47),
    79: (0.68, 0.30, 0.32, 0.22),
    80: (1.37, 0.25, 0.30, 0.33, 0.42),
    81: (0.41, 0.26, 0.25, 0.29),
    82: (0.18, 0.25, 0.25),
    83: (0.29, 0.20, 0.22),
    84: (0.11, 0.19),
}
STOP_HARMONICS = 4


def stop_run(name: str, fields: dict, string: int, midi: int) -> dict:
    """The stop's loss with its afterlength (docs/VIOLIN_PLAN.md "The afterlength damped"): the
    string alone on a rigid bridge (10 kg on 20 Hz), stopped at ``midi``'s place, plucked at 1/18
    of the speaking length; each harmonic's amplitude decay rate from its band's envelope 0.05-0.6
    s after the release. ``loss_per_reflection`` (energy) follows from the excess decay over a
    rigid stop at the same place (``stop_study``): what the stop takes plus what the afterlength
    keeps and loses, which ``reflection`` counts apart as "transmitted"."""
    from scipy import signal as sg

    from varimu.violin import engine as en
    from varimu.violin import player
    from varimu.violin import violin as vn

    fs = en.FS_SIM
    g = vn.grids()[string]
    semis = midi - player.OPEN_MIDI[string]
    length = vn.LENGTH_M * 2 ** (-semis / 12)
    f1 = vn.OPEN_HZ[string] * 2 ** (semis / 12)
    m, w = 10.0, 2 * math.pi * 20.0
    body = en.Body(
        a=np.array([[0.0, 1.0], [-w * w, -w / 5]]),
        b=np.array([0.0, 1.0 / m]),
        cw=np.array([1.0, 0.0]),
        cp=np.array([0.0, 0.0]),
    )
    t_pull, t_ring = 0.02, 0.7
    n = int((t_pull + t_ring) * fs)
    one = np.ones((n, 1))
    tt = np.arange(n) / fs
    ctl = en.Controls(
        bow_v_m_s=np.zeros(n),
        bow_force_n=np.zeros((n, 1)),
        bow_x_m=np.full(n, 0.05),
        finger_string=np.zeros((n, 1), dtype=int),
        finger_x_m=length * one,
        finger_press=one.copy(),
        pluck_string=np.zeros((n, 1), dtype=int),
        pluck_x_m=(length / 18) * one,
        pluck_y_m=(1e-3 * np.minimum(tt / t_pull, 1.0))[:, None],
        pluck_press=one.copy(),
        pluck_release_n=np.full((n, 1), 0.3),
    )
    pluck = en.Pluck(vn.PLUCK.k_n_m, vn.PLUCK.r_n_s_m, 0.004, 0.05e-3)
    out = en.simulate([g], body, vn.FRICTION, finger_of(fields), vn.BOW_WIDTH_M, ctl, pluck=pluck)
    i_rel = int(out["pluck_release"][0, 0])
    x = out["bridge_n"][i_rel:]
    t = np.arange(x.size) / fs
    sel = (t > 0.05) & (t < 0.6)
    rates = []
    for h in range(1, STOP_HARMONICS + 1):
        fh = h * f1
        sos = sg.butter(2, (fh / 1.04, fh * 1.04), "bandpass", fs=fs, output="sos")
        env = np.abs(sg.hilbert(sg.sosfiltfilt(sos, x)))
        rates.append(float(-np.polyfit(t[sel], np.log(env[sel] + 1e-30), 1)[0]))
    return {
        "variant": name,
        "midi": midi,
        "f1_hz": round(f1, 1),
        "speaking_m": round(length, 5),
        "after_m": round(vn.LENGTH_M - length, 5),
        "decay_per_s": [round(r, 3) for r in rates],
    }


GRID_K = (1.3e4, 2e4, 3e4, 5e4, 1.1e5)
GRID_R = (0.35, 1.0, 3.0, 7.0, 15.0, 30.0)
GRID_PULP = (0.0, 1.0, 3.0)


def grid_variants() -> dict[str, dict]:
    """The stop's stiffness x damping x the afterlength's pulp damper (6 mm toward the nut)."""
    out = {}
    for k_ in GRID_K:
        for r_ in GRID_R:
            for p_ in GRID_PULP:
                f = {"k_n_m": k_, "r_n_s_m": r_}
                if p_:
                    f |= {"pulp_r_n_s_m": p_, "pulp_offset_m": -0.006}
                out[f"k{k_:g}_r{r_:g}_p{p_:g}"] = f
    return out


def stop_study(
    names: list[str], string: int, midis: tuple[int, ...], suffix: str, grid: bool = False
) -> dict:
    """Each variant's per-reflection energy loss at each note and harmonic: the decay rate's
    excess over the rigid stop's, sigma, over one round trip 1 / f1: 1 - exp(-2 sigma / f1)."""
    variants = dict(VARIANTS) | (grid_variants() if grid else {})
    if grid:
        names = list(grid_variants())
    names = ["rigid"] + [k for k in names if k != "rigid"]
    jobs = [(k, variants[k], string, m) for k in names for m in midis]
    with ProcessPoolExecutor(min(len(jobs), 7)) as ex:
        res = list(ex.map(stop_run, *zip(*jobs, strict=True)))
    rigid = {r["midi"]: r for r in res if r["variant"] == "rigid"}
    for r in res:
        base = rigid[r["midi"]]["decay_per_s"]
        r["loss_per_reflection"] = [
            round(1 - math.exp(-2 * (a - b) / r["f1_hz"]), 5)
            for a, b in zip(r["decay_per_s"], base, strict=True)
        ]
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"stop{suffix}.json"
    path.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    for r in res:
        print(
            f"{r['variant']:16s} {r['midi']} after {1e3 * r['after_m']:5.1f} mm "
            f"loss/refl {r['loss_per_reflection']}"
        )
    return {"rows": res}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["reflection", "q", "stop"])
    ap.add_argument("--variants", nargs="+", default=list(VARIANTS))
    ap.add_argument("--string", type=int, default=3, help="stop: the string (0 G ... 3 E)")
    ap.add_argument("--midis", nargs="+", type=int, default=list(STOP_MIDIS))
    ap.add_argument("--suffix", default="")
    ap.add_argument("--grid", action="store_true", help="stop: the stiffness x damping x pulp grid")
    args = ap.parse_args()
    if args.what == "reflection":
        reflection(args.variants)
    elif args.what == "q":
        q_study(args.variants)
    elif args.what == "stop":
        stop_study(args.variants, args.string, tuple(args.midis), args.suffix, args.grid)


if __name__ == "__main__":
    main()
