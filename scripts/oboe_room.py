# ruff: noqa: E501  (the tables' prints)
"""The oboe recorded as the references were: does the room, the microphone and its placement explain
part of the real players' darkness? (the user's idea, 2026-12-04; OBOE_DEPTH_PLAN.md "The lip's contact
swept", its follow-ups).

    uv run --extra fast --extra listen python scripts/oboe_room.py [--notes A#3 C4 D4 E4] [--quality production]
        -> reports/woodwind/oboe_room/ (README: the numbers, the listening guide)

Today's main oboe holds each note at mf (the Rust engine; its `radiated` is the model's own listener),
played as a scene source into the room engine (varimu/rooms/scene.py) and recorded through a Neumann KM 84
into a clean preamp, the Iowa MIS's setup: an anechoic chamber, one KM 84 at 5 ft (1.52 m) from the
performer, a Mackie 1402-VLZ mixer (web: theremin.music.uiowa.edu/MIS.html and the instrument pages).
The chain is `compose_chain.py --mic neumann_km84 --pre clean_pre`, kept in cache/woodwind/oboe_room/
(not config/circuits/: a probe, not a chain of the list); the scene finds it through a patched
``spec.circuit_path``.

The source: the model's radiated sound as the on-axis signal of the bell, a cap on a small sphere
(`directivity`: sphere 30 mm, cap 19 mm: provisional, model knowledge of an oboe bell's ~38 mm mouth;
low notes radiate mostly from the bell), aimed 40 deg below the horizontal (provisional: an oboe held
~40 deg down), the bell 0.45 m in front of a seated player's mouth and 0.4 m below it (provisional), beside
an omni copy (the control: the mic and distance alone). Conditions: anechoic at 1.52 m (Iowa), and a
live-end / dead-end tracking room (the preset `tracking_room`) at 1.5 m and 3 m (a plausible studio for
Philharmonia's samples, whose room isn't documented). Read: `oboe_source.framewise_top` on each note's
body (0.5-1.2 s into the note).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from oboe_source import framewise_top  # noqa: E402

from varimu.woodwind import air  # noqa: E402
from varimu.woodwind import oboe as ob  # noqa: E402
from varimu.woodwind import oboe_design as od  # noqa: E402

OUT = ROOT / "reports" / "woodwind" / "oboe_room"
CACHE = ROOT / "cache" / "woodwind" / "oboe_room"
FS = air.FS_SIM
NOTE_S, GAP_S = 1.5, 1.5
BODY = (0.5, 1.2)
BELL = {"sphere_radius_m": 0.030, "cap_radius_m": 0.019}
BELL_DOWN_DEG = -40.0
# a deliberately extreme bound: a larger bell pointing nearly at the floor (the mic far off its axis)
BELL_STEEP = {"sphere_radius_m": 0.040, "cap_radius_m": 0.025}
BELL_STEEP_DOWN_DEG = -75.0
SPL_DB = 85.0  # on-axis 1 m (provisional: an oboe at mf ~80-90 dB at 1 m)
CHAIN = "km84_clean"
CHAIN_SET = {"gain_db_clean": 40}


def notes_clip(notes) -> Path:
    """Each note held at mf on the main oboe, NOTE_S long, GAP_S of silence between: one clip."""
    import soundfile as sf

    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / ("notes_" + "_".join(n.replace("#", "s") for n in notes) + ".wav")
    if path.exists():
        return path
    geo = od.main_oboe()
    parts = []
    for n in notes:
        m = ob.midi_of(n)
        ev = [air.Event(0.05, m, True, 2 / 3), air.Event(NOTE_S - 0.2, m, False)]
        out = od.simulate(geo, od.perform(geo, ev, NOTE_S, seed=1))
        parts += [out["radiated"], np.zeros(int(GAP_S * FS))]
    x = np.concatenate(parts)
    sf.write(path, (x / np.max(np.abs(x)) * 0.5).astype(np.float32), FS, subtype="FLOAT")
    return path


def scene(clip: Path, room: str, mics: list[dict], player_xy, facing_deg: float = 90.0) -> dict:
    """Two copies of the oboe at the bell's place (omni, bell); each mic hears one."""
    px, py = player_xy
    fx, fy = np.cos(np.radians(facing_deg)), np.sin(np.radians(facing_deg))
    bell = [px + 0.45 * fx, py + 0.45 * fy, 0.75]
    src = lambda name, d, el=BELL_DOWN_DEG: {"name": name, "clip": str(clip), "spl_db": SPL_DB, "position_m": bell,  # noqa: E731
                                             "directivity": d, "aim": {"azimuth_deg": facing_deg, "elevation_deg": el}}  # fmt: skip
    return {"name": f"oboe_{room}", "room": {"preset": room},
            "sources": [src("omni", "omni"), src("bell", BELL), src("bell_steep", BELL_STEEP, BELL_STEEP_DOWN_DEG)], "mics": mics,
            "settings": {"quality": "production", "seed": 0}}  # fmt: skip


def mic(name: str, hears: str, pos, aim_az: float, aim_el: float = -5.0) -> dict:
    return {"name": name, "chain": CHAIN, "set": CHAIN_SET, "position_m": [float(v) for v in pos],
            "aim": {"azimuth_deg": aim_az, "elevation_deg": aim_el}, "hears": [hears], "pan": 0.0}  # fmt: skip


def conditions(clip: Path) -> dict:
    # anechoic (10 x 8 x 5 m): the player at (5, 3) facing +y; the mic 1.52 m in front of the player
    an = scene(clip, "anechoic", [mic("km84_1.5m_omni", "omni", (5.0, 4.52, 1.0), -90.0),
                                   mic("km84_1.5m_bell", "bell", (5.0, 4.52, 1.0), -90.0),
                                   mic("km84_1.5m_bell_steep_bound", "bell_steep", (5.0, 4.52, 1.0), -90.0)], (5.0, 3.0))  # fmt: skip
    # tracking room (~8.2 x 6.2 m, live end / dead end): the player at (4, 2.2) facing +y
    tr = scene(clip, "tracking_room", [mic("km84_1.5m_bell", "bell", (4.0, 3.72, 1.0), -90.0),
                                        mic("km84_3m_bell", "bell", (4.0, 5.2, 1.5), -90.0, -10.0)], (4.0, 2.2))  # fmt: skip
    return {"anechoic": an, "tracking_room": tr}


def _patch_circuit_path() -> None:
    from varimu.circuit import spec

    orig = spec.circuit_path

    def circuit_path(name: str) -> Path:
        p = CACHE / f"{name}.yaml"
        return p if p.exists() else orig(name)

    spec.circuit_path = circuit_path


def read_notes(x: np.ndarray, notes, fs: float) -> dict:
    out = {}
    for i, n in enumerate(notes):
        a = int((i * (NOTE_S + GAP_S) + BODY[0]) * fs)
        b = int((i * (NOTE_S + GAP_S) + BODY[1]) * fs)
        out[n] = framewise_top(x[a:b], fs, air.hz(ob.midi_of(n)))
    return out


def main() -> None:
    import soundfile as sf
    from clarinet_depth import write_wav

    from varimu.rooms.scene import load_scene, render

    ap = argparse.ArgumentParser()
    ap.add_argument("--notes", nargs="+", default=["A#3", "C4", "D4", "E4"])
    ap.add_argument("--quality", default="production")
    ap.add_argument("--only", nargs="*", default=None)
    a = ap.parse_args()
    if not (CACHE / f"{CHAIN}.yaml").exists():
        sys.exit(f"compose the chain first: compose_chain.py --mic neumann_km84 --pre clean_pre, then move "
                 f"config/circuits/{CHAIN}.yaml to {CACHE}")  # fmt: skip
    _patch_circuit_path()
    clip = notes_clip(a.notes)
    x0, _ = sf.read(clip)
    res = {"dry": read_notes(x0, a.notes, FS)}
    takes = {"dry": x0}
    for cond, sc in conditions(clip).items():
        if a.only and cond not in a.only:
            continue
        s = load_scene(sc)
        s.quality = a.quality
        out_dir = OUT / cond
        render(s, out_dir)
        for m in sc["mics"]:
            y, fs = sf.read(out_dir / f"{m['name'].replace('.', '_')}.wav")
            y = y.mean(axis=1) if y.ndim > 1 else y
            key = f"{cond}/{m['name']}"
            res[key] = read_notes(y, a.notes, fs)
            takes[key] = y
    band = json.loads((ROOT / "reports/woodwind/oboe_lips/c_band.json").read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "oboe_room.json").write_text(json.dumps({"tops": res, "band": {n: band.get(n) for n in a.notes}}, indent=1),
                                        encoding="utf-8")  # fmt: skip
    print("top (framewise, dB), each note's body; the band: Iowa mf / Philharmonia mf (framewise)")
    print(f"{'take':34s}" + "".join(f"{n:>10s}" for n in a.notes))
    for k, v in res.items():
        print(f"{k:34s}" + "".join(f"{v[n]['top_db']:10.1f}" for n in a.notes))
    print(f"{'Iowa mf':34s}" + "".join(f"{band[n]['iowa_mf_fw']:10.1f}" for n in a.notes))
    print(f"{'Philharmonia mf':34s}" + "".join(f"{band[n]['phil_mf_fw']:10.1f}" for n in a.notes))
    lst = OUT / "listen"
    for k, y in takes.items():
        tag = k.replace("/", "_")
        for i, n in enumerate(a.notes):
            t0 = i * (NOTE_S + GAP_S)
            seg = y[int((t0 + 0.3) * FS) : int((t0 + 1.25) * FS)]
            write_wav(lst / f"{n.replace('#', 's')}_{tag}.wav", seg)
    from oboe_blade import write_references

    write_references(lst, a.notes)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
