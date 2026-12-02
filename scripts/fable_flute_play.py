"""The measured player with its dynamics blown another way (docs/fable/FLUTE_TONE_FABLE.md
"Experiments": the lips' inverted colour).

    uv run --extra fast --extra listen python scripts/fable_flute_play.py --piece sarabande
        --tone b --rule lips1 [--bars 1 16] [--emb SEARCHES] [--tag _x]

``flute_play.py``'s pipeline (the same score, interpretation, seed and cells), but each note's
(breath, lip opening) follows ``--rule``:

- ``player``: ``flute_player.note_scales`` (the renders as they are: a dynamic of D dB scales
  the breath and the lip opening together);
- ``lips1``: the lip opening stays the cell's; the breath as the player's, raised to the note's
  register floor at that opening. The dynamics' half that the lips carried is dropped;
- ``breath``: the lip opening stays the cell's and the whole dynamic goes to the breath
  (10^(D / 20 / LEVEL_SLOPE), clipped to the searches' range and raised to the floor);
- ``width``: the breath and the lip opening stay the cell's, and the dynamic scales the jet's
  drive (its width across the hole: ``fable.jetfreq.simulate(drive=)``, the Python loop, about
  7 s per second of sound): x = WIDTH_BASE 10^(WIDTH_GAIN D / 20 / WIDTH_SLOPE), kept within
  WIDTH_RANGE, gliding between notes as the embouchure does. The lip coverage holds each note's
  pitch as the drive changes (``width_pitch.json`` from ``fable_flute_width.py --pitch-table``).

Nothing in the instrument changes. Writes reports/woodwind/fable/flute_tone/<name>.wav (dry),
<name>_plate.wav, <name>.png, LUFS-matched like the player's renders.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import flute_embouchure as fe  # noqa: E402
import flute_performance_measure as fpm  # noqa: E402
import flute_play as fplay  # noqa: E402

from varimu.performance import analysis, rules  # noqa: E402
from varimu.woodwind import flute as fl  # noqa: E402
from varimu.woodwind import flute_player as fp  # noqa: E402
from varimu.woodwind import jet  # noqa: E402
from varimu.woodwind.air import FS_SIM  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "reports" / "woodwind" / "fable" / "flute_tone"
RULES = ("player", "lips1", "breath", "width")
# The "width" rule (FLUTE_TONE_FABLE.md section 8). design: chosen for a first passage.
WIDTH_BASE = 1.4  # the drive at the piece's level, x the approved take's (1 = its soft colour)
WIDTH_GAIN = 1.5  # the interpretation's dB stretched (its notes vary 1.4 dB sd, Goff's 3.1)
WIDTH_SLOPE = 1.1  # dB of level per dB of drive (width.json: 0.9-1.3 between x 1 and 2.8)
WIDTH_RANGE = (0.9, 3.0)  # under ~0.8 second-octave notes stop speaking (width.json)


def scales_for(phrase: list[rules.Played], cells: fp.Cells, rule: str) -> list[tuple[float, float]]:
    out = []
    for p in phrase:
        base = cells.breath(p.midi)
        ps, hs = fp.note_scales(p.midi, p.dyn_db, base)
        if rule != "player":
            ps0, _ = fp.dynamic_scales(p.dyn_db, base)
            if rule == "width":
                ps0 = base
            if rule == "breath":
                ps0 = float(np.clip(base * 10 ** (p.dyn_db / 20 / fp.LEVEL_SLOPE), *fp.P_RANGE))
            hs = 1.0
            ps = ps0
            if p.midi in fp.FLOORS:
                h, pf = (np.asarray(v, float) for v in fp.FLOORS[p.midi])
                ok = np.isfinite(pf)
                if ok.any():
                    floor = fp.FLOOR_MARGIN * float(np.interp(1.0, h[ok], pf[ok]))
                    ps = float(min(max(ps, floor), fp.P_RANGE[1]))
        out.append((ps, hs))
    return out


def width_controls(phrase: list[rules.Played], ctl: jet.JetControls, opts: dict) -> np.ndarray:
    """The drive per sample for the "width" rule. Moves ``ctl``'s coverage to hold the pitch."""
    base = float(opts.get("width_base", WIDTH_BASE))
    gain = float(opts.get("width_gain", WIDTH_GAIN))
    table = json.loads((OUT / "width_pitch.json").read_text(encoding="utf-8"))
    xs, rel = [], []
    for p in phrase:
        x = base * 10 ** (gain * p.dyn_db / 20 / WIDTH_SLOPE)
        x = float(np.clip(x, *WIDTH_RANGE))
        t = table.get(str(p.midi))
        k = 0.0
        if t and len(t["x"]) >= 2:
            x = float(np.clip(x, t["x"][0], t["x"][-1]))  # only where the note held its register
            off = float(
                np.interp(np.log(x), np.log(t["x"]), t["cents"])
                - np.interp(0.0, np.log(t["x"]), t["cents"])
            )
            if t["cents_per_window"]:
                k = -off / t["cents_per_window"]  # the relative change of the window's radius
        xs.append(x)
        rel.append(k)
    n = ctl.mouth_pa.size
    t_s = np.arange(n) / FS_SIM
    starts = np.array([p.onset_s - phrase[0].onset_s for p in phrase])
    idx = np.clip(np.searchsorted(starts, t_s, side="right") - 1, 0, len(phrase) - 1)
    both = fp._glide(np.stack([np.array(xs)[idx], np.array(rel)[idx]], axis=1), fp.EMB_GLIDE_S,
                     fp.EMB_LEAD_S)  # fmt: skip
    lo, hi = 0.75 * fl.WINDOW_R_M, 1.15 * fl.WINDOW_R_M  # the searches' coverage limits
    ctl.window_r_m = np.clip(ctl.window_r_m * (1 + both[:, 1]), lo, hi)
    return both[:, 0]


def _phrase(args) -> tuple[int, np.ndarray]:
    k, phrase, emb, style, seed, vib, tone, rule, extra, emb_dir, floors, player = args
    if emb_dir:
        fe.OUT = Path(emb_dir)
    cells, glob = fplay.load_cells(emb)
    for c in fe.CONSTS:
        if c in glob:
            setattr(jet, c, glob[c])
    fplay.apply_tone(tone)
    for key, v in extra.items():
        setattr(jet, key, v)
    if "breath_from_cells" in player:
        fp.BREATH_FROM_CELLS = bool(player["breath_from_cells"])
    if "p_max" in player:
        fp.P_RANGE = (fp.P_RANGE[0], float(player["p_max"]))
    if "vib_scale" in player:  # the vibrato's breath swing x this (the calibration's share)
        fp.VIB_BREATH = fp.VIB_BREATH * float(player["vib_scale"])
        fp.VIB_MAX = max(fp.VIB_MAX, 0.6)
    if floors == "none":
        fp.FLOORS = {}
    elif floors:
        fp.use_floors(Path(floors))
    ctl = fp.controls(phrase, cells, style, seed + k, float(glob.get("turb", 0.003)), vib,
                      scales=scales_for(phrase, cells, rule))  # fmt: skip
    if rule == "width":
        from varimu.woodwind.fable import jetfreq

        jetfreq.MODE = "off"
        drive = width_controls(phrase, ctl, player)
        return k, jetfreq.simulate(fl.pearl_pf661(), ctl, seed=seed + k, drive=drive)["radiated"]
    return k, jet.simulate(fl.pearl_pf661(), ctl, seed=seed + k)["radiated"]


def play(
    notes, style, emb, seed, vib, tone, rule, extra, emb_dir=None, floors=None, player=None
) -> np.ndarray:
    played = rules.interpret(notes, style, seed)
    phrases: dict[int, list[rules.Played]] = {}
    for p in played:
        phrases.setdefault(p.phrase, []).append(p)
    keys = sorted(phrases)
    with ProcessPoolExecutor(min(len(keys), 6)) as ex:
        jobs = [
            (k, phrases[k], emb, style, seed, vib, tone, rule, extra, emb_dir, floors, player or {})
            for k in keys
        ]
        out = dict(ex.map(_phrase, jobs))
    end = played[-1].onset_s + played[-1].dur_s + fp.TAIL_S + 0.1
    x = np.zeros(int(end * FS_SIM) + 1)
    for k in keys:
        i0 = int(round(phrases[k][0].onset_s * FS_SIM))
        seg = out[k][: x.size - i0]
        x[i0 : i0 + seg.size] += seg
    return x


def main() -> None:
    from scipy import signal

    from varimu.invented import common

    ap = argparse.ArgumentParser()
    ap.add_argument("--piece", default="sarabande", choices=list(fpm.PIECES))
    ap.add_argument("--bars", type=int, nargs=2, default=None)
    ap.add_argument("--tone", default="b", choices=sorted(fplay.TONES))
    ap.add_argument("--rule", default="lips1", choices=RULES)
    ap.add_argument("--emb", default=None)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--tag", default="")
    ap.add_argument("--no-vibrato", action="store_true")
    ap.add_argument("--set", nargs="*", default=[], help="jet constants over the tone's, K=V")
    ap.add_argument(
        "--emb-dir", default=None, help="where --emb's searches are (default: the flute's)"
    )
    ap.add_argument("--floors", default=None, help="a register-floor file, or 'none'")
    ap.add_argument("--name", default=None, help="the output's name (default: from the options)")
    ap.add_argument(
        "--breath-from-cells",
        action="store_true",
        help="the line's breath from the cells' (the tone 'now' way), up to 2.2 x",
    )
    ap.add_argument("--vib-scale", type=float, default=None, help="the vibrato's breath swing x")
    ap.add_argument("--width-base", type=float, default=None, help="the width rule's base drive")
    ap.add_argument("--width-gain", type=float, default=None, help="its stretch of the dynamics")
    a = ap.parse_args()
    notes = fplay.score_notes(a.piece, tuple(a.bars) if a.bars else None)
    ref = json.loads((fpm.OUT / f"{a.piece}.json").read_text(encoding="utf-8"))
    bar_q = 4 * ref["time_sig"][0] / ref["time_sig"][1]
    style = rules.style_for(analysis.analyse(ref["notes"], bar_q)["s_per_quarter"])
    emb = a.emb or fplay.apply_tone(a.tone)
    fplay.apply_tone(a.tone)
    player = {}
    if a.breath_from_cells:
        player.update(breath_from_cells=True, p_max=2.2)
    if a.vib_scale is not None:
        player["vib_scale"] = a.vib_scale
    if a.width_base is not None:
        player["width_base"] = a.width_base
    if a.width_gain is not None:
        player["width_gain"] = a.width_gain
    x = play(
        notes,
        style,
        emb,
        a.seed,
        not a.no_vibrato,
        a.tone,
        a.rule,
        fe.parse_set(a.set),
        a.emb_dir,
        a.floors,
        player,
    )
    name = a.name or (a.piece + (f"_bars{a.bars[0]}-{a.bars[1]}" if a.bars else "")
                      + f"_{a.tone}_{a.rule}{a.tag}")  # fmt: skip
    y = signal.resample_poly(x, common.FS, int(FS_SIM))
    OUT.mkdir(parents=True, exist_ok=True)
    common.finish("flute_tone", name, y, root=OUT.parent)
    print(f"wrote {OUT / name}.wav")


if __name__ == "__main__":
    main()
