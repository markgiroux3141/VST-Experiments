"""The oboe's design and its renders (docs/WOODWIND_PLAN.md, "The designed oboe"): the tube
fitted on its input impedance, played, the reed's pull measured, the tube refitted; the
embouchure per note, per dynamic and the lips per note; the chosen design frozen as the main
oboe (``oboe_design.main_oboe()``, config/woodwind/oboe.json).

    uv run --extra listen python scripts/oboe_design_study.py --render          # the main oboe
    uv run --extra listen python scripts/oboe_design_study.py --freeze CANDIDATE
    uv run --extra listen python scripts/oboe_design_study.py --ff      # the main oboe's ff
    uv run --extra listen python scripts/oboe_design_study.py --design [--volumes CM3 ...]

``--design`` / ``--converge`` / ``--lips`` / ``--pp`` write reports/woodwind/oboe/design/
rounds.json (every round of every candidate: targets, passive resonances, the played survey,
the acceptance test) and tone.json (each candidate against the Iowa oboe). ``--freeze``
writes a candidate, its third octave (design/high_notes.json, ``scripts/oboe_high_notes.py
--search``), OWN_LIPS and the ff embouchure (design/ff.json, ``--ff``, when it was searched on
that candidate) to config/woodwind/oboe.json. ``--render`` plays the main oboe into
reports/woodwind/oboe/: the chromatic scale, the transitions into D5, five takes of the
cross, a phrase, the A/B against Iowa, and plots of the tube against the Strasser's (the
measured oboe it was designed from) in design/.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from varimu.invented import common  # noqa: E402
from varimu.woodwind import double_reed as dr  # noqa: E402
from varimu.woodwind import oboe as ob  # noqa: E402
from varimu.woodwind import oboe_design as od  # noqa: E402
from varimu.woodwind import reference as ref  # noqa: E402
from varimu.woodwind import study  # noqa: E402

OUT = study.ROOT / "oboe" / "design"
TONE_NOTES = (58, 62, 65, 69, 72, 76, 79, 81, 84)  # nine notes across the range, vs Iowa
START_PULL_C = 25.0  # the reed's pull to aim the first fit at (the Strasser's median ~25 c)
STEP = 0.85  # each round moves a note's target by this share of its played error
MAX_STEP_C = 60.0


REED: dict = {}  # the reed's lips for new candidates (--damping, --smooth): Oboe fields
FIT: dict = {}  # the fit's options for new candidates (--sub): od.design's keywords
NAME: dict = {}  # --name: a candidate name in place of cand_name (a lips or pp variant)
RENDER = {"dir": "oboe"}  # --render-dir: where a render goes (under study.ROOT)
# Notes the main oboe plays on the reed's own lips, not its candidate's dark ones: D5's dark
# lips overblow a tongued staccato D5 an octave up (K. 314 bar 41: 2 of 4 seeds); on its
# own lips 4 of 4 in tune, -8 c (2026-11-30, the Mozart passages' crack study).
OWN_LIPS = ("D5",)
THIRD_OCTAVE_LIPS = (6000.0, 0.5)  # the dark lips the third octave's cells were found with


def cand_name(vol_m3: float, reed: dict | None = None) -> str:
    reed = REED if reed is None else reed
    tag = "".join(f"_{k[0]}{v:g}" for k, v in sorted(reed.items()) if v is not None)
    tag += "_sub" if FIT.get("sub") else ""
    return f"v{vol_m3 * 1e6:.4f}".replace(".", "p") + tag


def base_of(vol_m3: float, reed: dict | None = None) -> od.Oboe:
    reed = REED if reed is None else reed
    return replace(od.strasser(vol_m3), name=cand_name(vol_m3, reed), **reed)


def load(path: Path) -> dict:
    return json.loads(path.read_text()) if path.exists() else {}


def run_design(volumes: list[float], rounds: int, start_from: str | None = None) -> None:
    """``start_from``: a candidate whose last round's targets and tube start a new one (the
    reed's pull per note from a converged tube, not a flat START_PULL_C)."""
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "rounds.json"
    allr = load(path)
    for vol in volumes:
        name = cand_name(vol)
        base = base_of(vol)
        hist = allr.get(name, [])
        seed = allr[start_from][-1] if start_from and not hist else None
        if hist:
            targets = {int(k): v for k, v in hist[-1]["next_targets_c"].items()}
        elif seed:
            targets = {int(k): v for k, v in seed["targets_c"].items()}
        else:
            targets = {m: START_PULL_C for m in ob.NOTES}
        u0 = np.asarray(hist[-1]["u"]) if hist else (np.asarray(seed["u"]) if seed else None)
        for r in range(len(hist), rounds):
            t0 = time.perf_counter()
            print(f"{name} round {r + 1}: fitting the tube", flush=True)
            geo, u = od.design(base, targets, u0=u0, verbose=False, **FIT)
            print(f"  fitted in {time.perf_counter() - t0:.0f} s; finding the slots", flush=True)
            geo, slots = od.find_slots(geo)
            sv = od.survey(geo)
            ver = od.verdict(sv, slots)
            nxt = dict(targets)
            for m in ob.NOTES:
                c = sv["mf"][ob.name_of(m)]["cents"]
                if c is not None:
                    nxt[m] = targets[m] - STEP * float(np.clip(c, -MAX_STEP_C, MAX_STEP_C))
            rec = {
                "round": r + 1,
                "reed_volume_m3": vol,
                "reed": REED,
                "targets_c": {str(k): round(v, 2) for k, v in targets.items()},
                "next_targets_c": {str(k): round(v, 2) for k, v in nxt.items()},
                "u": [float(x) for x in u],
                "key": geo.key(),
                "passive": od.passive_table(geo, targets),
                "slots": {ob.name_of(m): [f, pm] for m, f, pm in geo.slots},
                "secure": slots.get("secure", {}),
                "survey": sv,
                "verdict": ver,
                "seconds": round(time.perf_counter() - t0),
            }
            hist.append(rec)
            allr[name] = hist
            path.write_text(json.dumps(allr, indent=1))
            fails = sum(len(v) for v in ver["fail"].values())
            print(
                f"  {name} round {r + 1}: mf {ver['speaks_mf']} rms {ver.get('rms_c_mf')} c; "
                f"{fails} failures {ver['fail']}",
                flush=True,
            )
            targets, u0 = nxt, u
    run_tone(volumes)


def geometry_of(rec: dict) -> od.Oboe:
    """A round's tube with the embouchure it was played with (its record's slots, and its
    per-note lips and pp cells when it has them)."""
    geo = od.from_vector(np.asarray(rec["u"]), base_of(rec["reed_volume_m3"], rec.get("reed", {})))
    slots = tuple((ob.midi_of(n), f, pm) for n, (f, pm) in rec["slots"].items())
    lips = tuple((ob.midi_of(n), d, s) for n, (d, s) in rec.get("lips", {}).items())
    pp = tuple((ob.midi_of(n), f, pm) for n, (f, pm) in rec.get("pp_slots", {}).items())
    return replace(geo, slots=slots, lips=lips, pp_slots=pp)


def _embouchure_fields(geo: od.Oboe) -> dict:
    """A record's per-note lips and pp cells (written only when set)."""
    out = {}
    if geo.lips:
        out["lips"] = {ob.name_of(m): [d, s] for m, d, s in geo.lips}
    if geo.pp_slots:
        out["pp_slots"] = {ob.name_of(m): [f, pm] for m, f, pm in geo.pp_slots}
    return out


def _mf_one(args):
    geo, m = args
    f, off = od.played(geo, m)
    return (None if not np.isfinite(f) else od.cents(f, dr.hz(m))), off


def run_converge(
    volumes: list[float], iters: int, from_round: int | None, start_from: str | None = None
) -> None:
    """The tube tuned with each note's embouchure held (the player's cell from a round's
    grid), as a maker tunes with one reed and one player: per iteration every note at mf
    (27 runs, not the grid's 1080), its error moves its target, the tube is refitted. Then
    the final tube's grid checks the held cells are still secure (a cell that no longer
    speaks falls back to the grid's most secure), and the survey at pp / mf / ff. Recorded
    in rounds.json as "<candidate>_held". ``start_from`` a "_held" candidate or "NAME:ROUND":
    its tube, targets and held embouchure start this one directly (no design round)."""
    path = OUT / "rounds.json"
    allr = load(path)
    for vol in volumes:
        name = NAME.get("name") or cand_name(vol)
        if name not in allr and start_from and (":" in start_from or start_from.endswith("_held")):
            src, _, rnd = start_from.partition(":")
            start = allr[src][int(rnd) - 1 if rnd else -1]
        else:
            if name not in allr:
                run_design([vol], 1, start_from)
                allr = load(path)
            hist = allr[name]
            start = hist[(from_round or min(len(hist), 2)) - 1]
        held = {ob.midi_of(n): (f, pm) for n, (f, pm) in start["slots"].items()}
        own = geometry_of(start)  # the start's per-note lips and pp cells, carried
        base = replace(base_of(vol), lips=own.lips, pp_slots=own.pp_slots)
        targets = {int(k): v for k, v in start["targets_c"].items()}
        u = np.asarray(start["u"])
        log = []
        t0 = time.perf_counter()
        geo = None
        best = None  # (score, iteration, geo, u, targets): the loop can wander
        for it in range(iters):
            geo, u = od.design(base, targets, u0=u, verbose=False, **FIT)
            geo = replace(geo, slots=tuple((m, f, pm) for m, (f, pm) in held.items()))
            res = ob.pmap(_mf_one, [(geo, m) for m in ob.NOTES], 14)
            cs = {m: c for m, (c, _) in zip(ob.NOTES, res, strict=True)}
            played = [abs(c) for c in cs.values() if c is not None]
            rms = float(np.sqrt(np.mean(np.square(played)))) if played else float("nan")
            log.append(
                {
                    "iter": it + 1,
                    "rms_c_mf": round(rms, 1),
                    "speaks_mf": len(played),
                    "cents": {ob.name_of(m): c for m, c in cs.items()},
                    "targets_c": {str(k): round(v, 2) for k, v in targets.items()},
                }
            )
            print(
                f"{name} held, iter {it + 1}: mf {len(played)} of 27 speak, rms {rms:.1f} c "
                f"({time.perf_counter() - t0:.0f} s)",
                flush=True,
            )
            # A silent note costs 5 c: the grid check afterwards moves its cell (it can't
            # fix a tube that is out of tune).
            score = (rms + 5.0 * (len(ob.NOTES) - len(played)),)
            if best is None or score < best[:1]:
                best = (*score, it + 1, geo, u.copy(), dict(targets))
            if rms < 4.0 and len(played) == len(ob.NOTES):
                break
            for m, c in cs.items():
                if c is not None:
                    targets[m] -= 0.8 * float(np.clip(c, -40.0, 40.0))
        best_iter, geo, u, targets = best[1:]
        print(f"{name} held: keeping iteration {best_iter}", flush=True)
        geo_ns, table = od.find_slots(replace(geo, slots=()))
        slots, secure, moved = [], {}, []
        for m in ob.NOTES:
            grid = np.array(
                [[np.nan if f is None else f for f in r] for r in table["played_hz"][str(m)]],
                dtype=float,
            )
            ok = np.isfinite(grid)
            f, pm = held.get(m, (None, None))
            if f is not None and ok[ob.SLOT_PM.index(pm), ob.SLOT_HZ.index(f)]:
                i, j = ob.SLOT_PM.index(pm), ob.SLOT_HZ.index(f)
            else:
                cell = ob.most_secure(ok)
                if cell is None:
                    continue
                i, j = cell
                moved.append(ob.name_of(m))
            pad = np.pad(ok.astype(int), 1)
            secure[str(m)] = int(pad[i : i + 3, j : j + 3].sum() - 1)
            slots.append((m, ob.SLOT_HZ[j], ob.SLOT_PM[i]))
        geo = replace(geo_ns, slots=tuple(slots))
        sv = od.survey(geo)
        ver = od.verdict(sv, {"centre": {str(m): (f, pm) for m, f, pm in slots}, "secure": secure})
        rec = {
            "round": len(log),
            "reed_volume_m3": vol,
            "reed": REED,
            "from_round": start["round"],
            "best_iteration": best_iter,
            "targets_c": {str(k): round(v, 2) for k, v in targets.items()},
            "u": [float(x) for x in u],
            "key": geo.key(),
            "passive": od.passive_table(geo, targets),
            "slots": {ob.name_of(m): [f, pm] for m, f, pm in slots},
            "slots_moved": moved,
            **_embouchure_fields(geo),
            "secure": secure,
            "survey": sv,
            "verdict": ver,
            "iterations": log,
            "seconds": round(time.perf_counter() - t0),
        }
        allr = load(path)
        allr[name + "_held"] = [rec]
        path.write_text(json.dumps(allr, indent=1))
        fails = sum(len(v) for v in ver["fail"].values())
        print(f"{name}_held: mf rms {ver.get('rms_c_mf')} c, {fails} failures {ver['fail']}")
    run_tone(volumes, suffix="_held")


def _tone_one(args):
    geo, m, vel = args
    o = od.blow(geo, m, seconds=0.7, vel=vel)
    y = o["radiated"][int(0.35 * dr.FS_SIM) :]
    if np.sqrt(np.mean(y**2)) < 1e-4:
        return None
    return ref.tone(y, dr.FS_SIM, dr.hz(m))


def tone_score(geo: od.Oboe, dyn: str = "mf", vel: float = 2 / 3) -> dict:
    real = ref.reference_tones(dyn, ref.OBOE)
    model = ob.pmap(_tone_one, [(geo, m, vel) for m in TONE_NOTES], 9)
    dh, db, silent = [], [], []
    for m, a in zip(TONE_NOTES, model, strict=True):
        b = real[m]
        if a is None:
            silent.append(ob.name_of(m))
            continue
        dh.append(np.clip(a.harmonics_db[:12] - b.harmonics_db[:12], -30, 30))
        db.append(a.bands_db - b.bands_db)
    dh, db = np.array(dh), np.array(db)
    return {
        "silent": silent,
        "harmonics_rms_db": round(float(np.sqrt(np.mean(dh**2))), 2),
        "bands_rms_db": round(float(np.sqrt(np.mean(db**2))), 2),
        "bands_mean_diff_db": db.mean(axis=0).round(1).tolist(),
    }


def run_tone(volumes: list[float], suffix: str = "") -> None:
    allr = load(OUT / "rounds.json")
    path = OUT / "tone.json"
    tone = load(path)
    for vol in volumes:
        name = (NAME.get("name") or cand_name(vol)) + suffix
        if name not in allr:
            continue
        rec = allr[name][-1]
        geo = geometry_of(rec)
        tone[name] = {
            "round": rec["round"],
            "mf": tone_score(geo, "mf"),
            "ff": tone_score(geo, "ff", 1.0),
        }
        print(f"{name} tone: {tone[name]}", flush=True)
        path.write_text(json.dumps(tone, indent=1))


def best_candidate() -> str:
    allr = load(OUT / "rounds.json")
    tone = load(OUT / "tone.json")

    def score(name: str) -> tuple:
        rec = allr[name][-1]
        centre = {str(ob.midi_of(n)): v for n, v in rec["slots"].items()}
        ver = od.verdict(rec["survey"], {"centre": centre, "secure": rec["secure"]})
        fails = sum(len(v) for v in ver["fail"].values())
        bands = tone.get(name, {}).get("mf", {}).get("bands_rms_db", 99.0)
        return (fails + (bands > od.ACCEPT["tone_bands_rms_db"]), bands)

    return min(allr, key=score)


# --- the embouchure beyond one cell a note (second session) ----------------------------------

# The lips darker than the reed's own (damping 1/s, closure smoothing x S0): the exploration on
# the held tube (2026-11-30) put the bands at 9.2 dB with (6000, 0.5) and 8.1 with (6000, 1.0),
# against 12.3 with the reed's own, each note on its old cell. A player covers more of the
# blades with lip for a darker sound; per note, as the lips' place already is.
LIP_OPTIONS = ((6000.0, 0.5), (6000.0, 1.0))


def _lip_row(args):
    geo, m, lip = args
    return od._slot_row((replace(geo, lips=((m, *lip),) if lip else ()), m))


def _lip_check(args):
    """A note on its cell with its lips: (cents, off-harmonic dB, bands dB re Iowa mf)."""
    geo, m = args
    f, off = od.played(geo, m)
    if not np.isfinite(f):
        return None
    t = _tone_one((geo, m, 2 / 3))
    return od.cents(f, dr.hz(m)), off, None if t is None else t.bands_db.tolist()


def run_lips(cand: str) -> None:
    """Per note, the darkest lips that keep a secure cell: the embouchure grid under each of
    LIP_OPTIONS (the reed's own from the tube's cached grid), the held cell if it still speaks
    there, else the grid's most secure; then the note's tone on it. Each note takes the option
    nearest Iowa's bands among those with a secure (>= ACCEPT's neighbours), periodic cell
    within 40 c. Recorded as "<cand>_lips" (a start for --converge --name)."""
    allr = load(OUT / "rounds.json")
    rec = allr[cand][-1]
    geo = replace(geometry_of(rec), lips=(), pp_slots=())
    real = ref.reference_tones("mf", ref.OBOE)
    _, own = od.find_slots(replace(geo, slots=()))
    grids = {None: {m: own["played_hz"][str(m)] for m in ob.NOTES}}
    for lip in LIP_OPTIONS:
        print(f"lips {lip}: the embouchure grid", flush=True)
        rows = ob.pmap(_lip_row, [(geo, m, lip) for m in ob.NOTES], 14)
        grids[lip] = dict(zip(ob.NOTES, rows, strict=True))
    choice, jobs = {}, []
    for lip, gr in grids.items():
        for m in ob.NOTES:
            ok = np.isfinite(np.array([[np.nan if f is None else f for f in r] for r in gr[m]]))
            f0, pm0 = geo.embouchure(m), geo.lip_pressure(m)
            cell = (ob.SLOT_PM.index(pm0), ob.SLOT_HZ.index(f0))
            if not ok[cell]:
                cell = ob.most_secure(ok)
            if cell is None:
                continue
            pad = np.pad(ok.astype(int), 1)
            nb = int(pad[cell[0] : cell[0] + 3, cell[1] : cell[1] + 3].sum() - 1)
            slot = (m, ob.SLOT_HZ[cell[1]], ob.SLOT_PM[cell[0]])
            g = replace(
                geo,
                slots=tuple(s for s in geo.slots if s[0] != m) + (slot,),
                lips=((m, *lip),) if lip else (),
            )
            jobs.append((lip, m, slot, nb, g))
    res = ob.pmap(_lip_check, [(g, m) for _, m, _, _, g in jobs], 14)
    table: dict = {}
    for (lip, m, slot, nb, _), r in zip(jobs, res, strict=True):
        row = {"lips": lip, "cell": slot[1:], "neighbours": nb, "result": None}
        if r is not None and r[2] is not None:
            c, off, bands = r
            err = float(np.sqrt(np.mean((np.array(bands) - real[m].bands_db) ** 2)))
            row["result"] = {
                "cents": round(c, 1),
                "off_db": round(off, 1),
                "bands_db": round(err, 2),
            }
            good = (
                nb >= od.ACCEPT["secure_neighbours"]
                and abs(c) < 40
                and off <= od.ACCEPT["periodic_mf_db"]
            )
            if good and (m not in choice or err < choice[m][0]):
                choice[m] = (err, lip, slot, nb)
        table.setdefault(ob.name_of(m), []).append(row)
    slots = {m: geo.embouchure(m) for m in ob.NOTES}
    lips, cells, secure = {}, {}, dict(rec["secure"])
    for m in ob.NOTES:
        name = ob.name_of(m)
        if m in choice:
            _, lip, slot, nb = choice[m]
            cells[name] = [slot[1], slot[2]]
            secure[str(m)] = nb
            if lip:
                lips[name] = list(lip)
        else:
            cells[name] = [slots[m], geo.lip_pressure(m)]
    out = dict(rec) | {"slots": cells, "lips": lips, "secure": secure, "lip_table": table}
    out.pop("pp_slots", None)
    allr = load(OUT / "rounds.json")
    allr[cand + "_lips"] = [out]
    (OUT / "rounds.json").write_text(json.dumps(allr, indent=1))
    dark = sum(1 for v in lips.values() if v)
    print(f"{cand}_lips: {dark} of 27 notes with darker lips; {lips}", flush=True)


def _pp_row(args):
    geo, m = args
    return [
        list(od.played(replace(geo, reed_hz=f, p_m_pa=pm, slots=(), pp_slots=()), m, vel=0.0))
        for pm in ob.SLOT_PM
        for f in ob.SLOT_HZ
    ]


def run_pp(cand: str) -> None:
    """The notes that fail at pp get a pp embouchure (``Oboe.pp_slots``): the pp grid, the
    in-tune (ACCEPT's pp / ff pitch) periodic cell nearest the note's mf cell (the smallest
    move of the lips; ties to the most neighbours). Then the survey and the verdict, recorded
    as "<cand>_pp"."""
    allr = load(OUT / "rounds.json")
    rec = allr[cand][-1]
    geo = geometry_of(rec)
    fails = rec["verdict"]["fail"].get("pp", {})
    notes = [ob.midi_of(n) for n in fails]
    print(f"pp: {len(notes)} notes to place: {list(fails)}", flush=True)
    rows = ob.pmap(_pp_row, [(geo, m) for m in notes], 14)
    pp, cells = {}, {}
    for m, row in zip(notes, rows, strict=True):
        n_hz = len(ob.SLOT_HZ)
        grid = np.array(row, dtype=float).reshape(len(ob.SLOT_PM), n_hz, 2)
        c = 1200 * np.log2(grid[..., 0] / dr.hz(m))
        ok = (np.abs(c) <= od.ACCEPT["pitch_ppff_c"]) & (
            grid[..., 1] <= od.ACCEPT["periodic_ppff_db"]
        )
        ok &= np.isfinite(c)
        cells[ob.name_of(m)] = np.where(ok, np.round(c, 1), np.nan).tolist()
        if not ok.any():
            continue
        i0, j0 = ob.SLOT_PM.index(geo.lip_pressure(m)), ob.SLOT_HZ.index(geo.embouchure(m))
        pad = np.pad(ok.astype(int), 1)
        best = min(
            zip(*np.nonzero(ok), strict=True),
            key=lambda ij: (
                abs(ij[0] - i0) + abs(ij[1] - j0),
                -pad[ij[0] : ij[0] + 3, ij[1] : ij[1] + 3].sum(),
            ),
        )
        pp[ob.name_of(m)] = [ob.SLOT_HZ[best[1]], ob.SLOT_PM[best[0]]]
    geo = replace(geo, pp_slots=tuple((ob.midi_of(n), f, pm) for n, (f, pm) in pp.items()))
    sv = od.survey(geo)
    centre = {str(ob.midi_of(n)): v for n, v in rec["slots"].items()}
    ver = od.verdict(sv, {"centre": centre, "secure": rec["secure"]})
    out = dict(rec) | {"pp_slots": pp, "pp_grid_cents": cells, "survey": sv, "verdict": ver}
    allr = load(OUT / "rounds.json")
    allr[cand + "_pp"] = [out]
    (OUT / "rounds.json").write_text(json.dumps(allr, indent=1))
    print(f"{cand}_pp: pp cells {pp}; verdict {ver['fail']}", flush=True)
    tone = load(OUT / "tone.json")
    if cand in tone:  # the mf and ff tone don't change (pp cells play only at pp)
        tone[cand + "_pp"] = tone[cand]
        (OUT / "tone.json").write_text(json.dumps(tone, indent=1))


# --- the ff embouchure (2026-11-30, the main oboe's ff) ------------------------------------

# At ff the dark lips (6000/s) close the reed under the breath: 10 of 27 notes silent. A player
# opens the lips as they push. Per note failing at ff, the lips tried: the note's own at mf (the
# dark ones, with a new cell), these, and the reed's own (3000/s, 0.1). design: chosen, the
# damping between the reed's own and the dark lips', the smoothing (more lip on the blades:
# darker) up to the dark lips'; the first search (only 4500 / 0.5 and the reed's own) passed
# 26 of 27 but made F4, E5 and A5 brighter.
FF_LIP_OPTIONS = ((4500.0, 0.5), (4500.0, 1.0), (3000.0, 0.5), (3000.0, 1.0))
FF_PICKS = 3  # per lips, this many passing secure cells nearest the mf cell go to the tone check
FF_STEP_DB = 0.5  # in the choice, each grid step away from the mf cell costs this (bands dB)
FF_PATH = OUT / "ff.json"
FF_PATH_TRIES = 4  # per note, this many of the best picks are played along the blend
BETWEEN_VELS = (0.75, 0.8, 0.9)  # the blend's middle, checked after the choice


def _ff_pass(c, off) -> bool:
    return (
        c is not None
        and off is not None
        and abs(c) <= od.ACCEPT["pitch_ppff_c"]
        and off <= od.ACCEPT["periodic_ppff_db"]
    )


def _played_one(args):
    """(cents or None, off-harmonic dB or None) of note m on geo at vel."""
    geo, m, vel = args
    f, off = od.played(geo, m, vel)
    if not np.isfinite(f):
        return None, None
    return round(od.cents(f, dr.hz(m)), 2), None if not np.isfinite(off) else round(off, 2)


def _ff_cell(args):
    geo, m, lip, f, pm = args
    g = replace(
        geo, reed_hz=f, p_m_pa=pm, slots=(), pp_slots=(), ff_slots=(), ff_lips=(),
        lips=((m, *lip),),
    )  # fmt: skip
    return _played_one((g, m, 1.0))


def _ff_tone(args):
    geo, m = args
    t = _tone_one((geo, m, 1.0))
    return None if t is None else t.bands_db.tolist()


def _with_ff(geo: od.Oboe, slots: dict, lips: dict) -> od.Oboe:
    return replace(
        geo,
        ff_slots=tuple((ob.midi_of(n), f, pm) for n, (f, pm) in slots.items()),
        ff_lips=tuple((ob.midi_of(n), d, s) for n, (d, s) in lips.items()),
    )


def _all_notes(geo: od.Oboe) -> list[int]:
    return list(ob.NOTES) + [m for m, _ in geo.extra]


def ff_grid_path(base: od.Oboe) -> Path:
    return od.CACHE / f"oboe_ff_grid_{base.key()}.json"


def _ff_grids(base: od.Oboe, wanted: list[tuple[int, tuple]]) -> dict:
    """Each (note, lips)'s embouchure grid at ff: 40 cells of (cents, off-harmonic dB), cached
    by the tube's key (a cell's run replaces every embouchure field but the tube's)."""
    path = ff_grid_path(base)
    have = json.loads(path.read_text()) if path.exists() else {}

    def k(m, lip):
        return f"{m}|{lip[0]:g}|{lip[1]:g}"

    todo = [(m, lip) for m, lip in wanted if k(m, lip) not in have]
    jobs = [(base, m, lip, f, pm) for m, lip in todo for pm in ob.SLOT_PM for f in ob.SLOT_HZ]
    if jobs:
        t0 = time.time()
        print(f"  the ff grid: {len(jobs)} runs", flush=True)
        res = iter(ob.pmap(_ff_cell, jobs, 14))
        for m, lip in todo:
            have[k(m, lip)] = [list(next(res)) for _ in range(len(ob.SLOT_PM) * len(ob.SLOT_HZ))]
        od.CACHE.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(have))
        print(f"  ({time.time() - t0:.0f} s)", flush=True)
    return {(m, lip): have[k(m, lip)] for m, lip in wanted}


def run_ff() -> None:
    """The main oboe's ff embouchure: every note (the third octave too) that fails at ff (vel
    1) is searched over the lips (its mf lips, FF_LIP_OPTIONS, the reed's own) x the embouchure
    grid (oboe.SLOT_HZ x SLOT_PM). Per lips the FF_PICKS passing cells (ACCEPT's pp / ff pitch
    and periodicity) with >= ACCEPT's secure neighbours (cells that speak) nearest the note's
    mf cell; then each pick's tone against Iowa's ff, scored as the bands error + FF_STEP_DB per
    grid step, and the FF_PATH_TRIES best played along the blend (BETWEEN_VELS): the note takes
    the best that breaks it at none of them where its mf embouchure played. Notes that pass
    keep their mf embouchure at ff. Then the main oboe with the choice: the survey, every note
    (the third octave too) at BETWEEN_VELS and ff before and after, the tone at ff. Written to
    design/ff.json (``--freeze`` puts its choice in the config)."""
    cfg = json.loads(od.MAIN_CONFIG.read_text())
    base = replace(od.main_oboe(), ff_slots=(), ff_lips=())
    notes = _all_notes(base)
    print("the main oboe at ff:", flush=True)
    runs = ob.pmap(_played_one, [(base, m, 1.0) for m in notes], 14)
    before = dict(zip(notes, runs, strict=True))
    fails = [m for m in notes if not _ff_pass(*before[m])]
    print(f"  {len(fails)} fail: {[ob.name_of(m) for m in fails]}", flush=True)
    own = (dr.REED_DAMPING_S, dr.SMOOTH_S)
    options = {}
    for m in fails:
        mf = (base.damping_at(m, od.MF_VEL), base.smoothing_at(m, od.MF_VEL))
        options[m] = list(dict.fromkeys([mf, *FF_LIP_OPTIONS, own]))
    grids = _ff_grids(base, [(m, lip) for m in fails for lip in options[m]])
    real = ref.reference_tones("ff", ref.OBOE)
    table: dict = {}
    picks = []  # (m, lip, (f, pm), steps)
    shape = (len(ob.SLOT_PM), len(ob.SLOT_HZ))

    def around(a):
        pad = np.pad(a.astype(int), 1)
        return sum(
            pad[1 + di : 1 + di + shape[0], 1 + dj : 1 + dj + shape[1]]
            for di in (-1, 0, 1)
            for dj in (-1, 0, 1)
            if (di, dj) != (0, 0)
        )

    for m in fails:
        i0, j0 = ob.SLOT_PM.index(base.lip_pressure(m)), ob.SLOT_HZ.index(base.embouchure(m))
        rows = []
        for lip in options[m]:
            cells = grids[(m, lip)]
            c = np.array([np.nan if x[0] is None else x[0] for x in cells]).reshape(shape)
            off = np.array([np.nan if x[1] is None else x[1] for x in cells]).reshape(shape)
            ok = np.array([_ff_pass(*x) for x in cells]).reshape(shape)
            speaks, passing = around(np.isfinite(c)), around(ok)
            good = ok & (speaks >= od.ACCEPT["secure_neighbours"])
            near = sorted(
                zip(*np.nonzero(good), strict=True),
                key=lambda ij: (abs(ij[0] - i0) + abs(ij[1] - j0), -passing[ij], abs(c[ij])),
            )[:FF_PICKS]
            row = {
                "lips": list(lip),
                "cents": np.where(np.isfinite(c), c, None).tolist(),
                "off_db": np.where(np.isfinite(off), off, None).tolist(),
                "passing": int(ok.sum()),
                "picks": [],
            }
            for i, j in near:
                steps = abs(int(i) - i0) + abs(int(j) - j0)
                cell = (ob.SLOT_HZ[j], ob.SLOT_PM[i])
                row["picks"].append({
                    "cell": list(cell), "steps": steps, "speaking": int(speaks[i, j]),
                    "passing": int(passing[i, j]), "cents": float(c[i, j]),
                    "off_db": float(off[i, j]),
                })  # fmt: skip
                picks.append((m, lip, cell, steps))
            rows.append(row)
        table[ob.name_of(m)] = {"mf_cell": [ob.SLOT_HZ[j0], ob.SLOT_PM[i0]], "options": rows}
    print(f"  the tone of {len(picks)} picks", flush=True)

    def chosen(m, lip, cell):
        mf_lip = (base.damping_at(m, od.MF_VEL), base.smoothing_at(m, od.MF_VEL))
        mf_cell = (base.embouchure(m), base.lip_pressure(m))
        slots = {} if cell == mf_cell else {ob.name_of(m): list(cell)}
        lips = {} if lip == mf_lip else {ob.name_of(m): list(lip)}
        return slots, lips

    tones = ob.pmap(
        _ff_tone, [(_with_ff(base, *chosen(m, lip, cell)), m) for m, lip, cell, _ in picks], 14
    )
    ranked: dict = {}  # per note, its picks by score: (score, m, lip, cell, err)
    for (m, lip, cell, steps), bands in zip(picks, tones, strict=True):
        n = ob.name_of(m)
        err = None
        if bands is not None and m in real:
            err = float(np.sqrt(np.mean((np.array(bands) - real[m].bands_db) ** 2)))
        for row in table[n]["options"]:
            for p in row["picks"]:
                if row["lips"] == list(lip) and p["cell"] == list(cell):
                    p["bands_db"] = None if err is None else round(err, 2)
        if bands is None:
            continue
        score = (err if err is not None else 0.0) + FF_STEP_DB * steps
        ranked.setdefault(n, []).append((score, m, lip, cell, err))
    # The path: a note's best picks played at BETWEEN_VELS (the blend's middle); the note takes
    # the best that breaks it at none of them where its mf embouchure played (else the one that
    # breaks it at the fewest).
    tries = {n: sorted(r, key=lambda x: x[0])[:FF_PATH_TRIES] for n, r in ranked.items()}
    print(f"  the path of {sum(map(len, tries.values()))} picks", flush=True)
    jobs = [(base, ob.midi_of(n), v) for n in tries for v in BETWEEN_VELS]
    jobs += [
        (_with_ff(base, *chosen(m, lip, cell)), m, v)
        for r in tries.values()
        for _, m, lip, cell, _ in r
        for v in BETWEEN_VELS
    ]
    runs = iter(ob.pmap(_played_one, jobs, 14))
    was = {n: [_ff_pass(*next(runs)) for _ in BETWEEN_VELS] for n in tries}
    choice: dict = {}
    for n, r in tries.items():
        best = None
        for score, m, lip, cell, err in r:
            now = [_ff_pass(*next(runs)) for _ in BETWEEN_VELS]
            broken = [
                f"{v:g}" for v, w, x in zip(BETWEEN_VELS, was[n], now, strict=True) if w and not x
            ]
            for row in table[n]["options"]:
                for p in row["picks"]:
                    if row["lips"] == list(lip) and p["cell"] == list(cell):
                        p["breaks_at"] = broken
            if best is None or len(broken) < len(best[1]):
                best = ((score, m, lip, cell, err), broken)
        choice[n] = best[0]
        if best[1]:
            table[n]["breaks_at"] = best[1]
    slots, lips = {}, {}
    for n, (_, m, lip, cell, err) in choice.items():
        s, li = chosen(m, lip, cell)
        slots |= s
        lips |= li
        table[n]["choice"] = {
            "lips": list(lip), "cell": list(cell),
            "bands_db": None if err is None else round(err, 2),
        }  # fmt: skip
    unplaced = [ob.name_of(m) for m in fails if ob.name_of(m) not in choice]
    print(f"  placed {len(choice)}, none for {unplaced}", flush=True)
    geo = _with_ff(base, slots, lips)

    print("the result:", flush=True)
    sv = od.survey(geo)
    ver = od.verdict(sv, {"centre": {str(m): (f, pm) for m, f, pm in geo.slots}, "secure": {}})
    jobs = [(g, m, v) for v in (*BETWEEN_VELS, 1.0) for g in (base, geo) for m in notes]
    runs = iter(ob.pmap(_played_one, jobs, 14))
    between: dict = {}
    for v in (*BETWEEN_VELS, 1.0):
        for label in ("before", "after"):
            r = {ob.name_of(m): next(runs) for m in notes}
            fail = {n: x for n, x in r.items() if not _ff_pass(*x)}
            between[f"{v:g} {label}"] = {"passing": len(r) - len(fail), "fail": fail}
    tone_after = tone_score(geo, "ff", 1.0)
    tone_before = tone_score(base, "ff", 1.0)
    out = {
        "candidate": cfg["candidate"],
        "vel": 1.0,
        "slots": slots,
        "lips": lips,
        "source": "design: the ff search (scripts/oboe_design_study.py --ff, 2026-11-30): per"
        " note failing at ff, its mf lips, FF_LIP_OPTIONS and the reed's own x the embouchure"
        " grid; per lips the 3 passing secure cells nearest the mf cell, then the least bands"
        " error vs the Iowa oboe's ff + 0.5 dB a grid step that breaks the note at none of"
        " velocities 0.75 / 0.8 / 0.9 where it played before",
        "fails_before": [ob.name_of(m) for m in fails],
        "unplaced": unplaced,
        "survey": sv,
        "verdict": ver,
        "all_notes_at": between,
        "tone_ff": {"before": tone_before, "after": tone_after},
        "table": table,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    FF_PATH.write_text(json.dumps(out, indent=1))
    print(f"  slots {slots}\n  lips {lips}", flush=True)
    print(f"  verdict ff: {ver['speaks_ff']}, fails {ver['fail']['ff']}", flush=True)
    for k, v in between.items():
        print(f"  vel {k}: {v['passing']} of {len(notes)} pass; {sorted(v['fail'])}", flush=True)
    print(f"  tone ff: before {tone_before['bands_rms_db']} dB, after {tone_after['bands_rms_db']}")
    print(f"wrote {FF_PATH}", flush=True)


# --- the main oboe ------------------------------------------------------------------------


def run_freeze(cand: str) -> None:
    """Writes config/woodwind/oboe.json: candidate ``cand``'s tube, reed and embouchures (mf
    and pp), its lips per note but OWN_LIPS, and the third octave (oboe_design.THIRD_OCTAVE:
    each fingering's best cell with the dark lips from design/high_notes.json), and the ff
    embouchure from design/ff.json when ``--ff`` searched it on ``cand``."""
    rec = load(OUT / "rounds.json")[cand][-1]
    high = json.loads((OUT / "high_notes.json").read_text())["fingerings"]
    mf = dict(rec["slots"])
    lips = {n: v for n, v in rec.get("lips", {}).items() if n not in OWN_LIPS}
    controls, labels = {}, {}
    for note, (label, ctl) in od.THIRD_OCTAVE.items():
        f, pm, *_ = high[f"{note} {label}"]["dark"]["best"]
        mf[note] = [f, pm]
        lips[note] = list(THIRD_OCTAVE_LIPS)
        controls[note] = list(ctl)
        labels[note] = label
    reed = rec.get("reed", {}) or {}
    cfg = {
        "name": "oboe",
        "candidate": cand,
        "source": od.SOURCE,
        "frozen": "2026-11-30, the user's choice of the dark reed (docs/WOODWIND_PLAN.md)",
        "reed": {
            "volume_m3": rec["reed_volume_m3"],
            "damping_s": reed.get("damping_s"),
            "smooth_s": reed.get("smooth_s"),
            "source": "the Strasser study's tuned reed volume (design round 2); Almeida et al.'s"
            " reed (double_reed.py)",
        },
        "tube": {
            "u": rec["u"],
            "targets_c": rec["targets_c"],
            "source": "design: optimized (oboe_design.design; the 50 variables on the Strasser)",
        },
        "embouchure": {
            "mf": mf,
            "pp": dict(rec.get("pp_slots", {})),
            "source": "design: the player's embouchure grid (oboe.SLOT_HZ x SLOT_PM), held per"
            " note while tuning; pp cells by --pp; the third octave's by oboe_high_notes.py",
        },
        "lips": {
            "per_note": lips,
            "own_lips": list(OWN_LIPS),
            "source": "design: the darkest secure lips per note (--lips), D5 on the reed's own"
            " (OWN_LIPS), the third octave on the dark lips",
        },
        "third_octave": {
            "controls": controls,
            "fingerings": labels,
            "source": "web: http://www.wfg.woodwind.org/oboe/ob_bas_3.html"
            " (oboe_design.THIRD_OCTAVE)",
        },
    }
    ff = load(FF_PATH)
    if ff.get("candidate") == cand:  # the ff embouchure searched on this candidate (--ff)
        cfg["ff"] = {
            "slots": ff["slots"],
            "lips": ff["lips"],
            "blend": "oboe_design.ff_share: ((vel - 2/3) / (1/3))^2 of the way from the mf"
            " embouchure above mf",
            "source": ff["source"],
        }
    od.MAIN_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    od.MAIN_CONFIG.write_text(json.dumps(cfg, indent=1))
    print(f"wrote {od.MAIN_CONFIG}: {cand}, {len(mf)} notes", flush=True)


# --- renders ---------------------------------------------------------------------------------


def instrument(geo: od.Oboe) -> study.Instrument:
    return study.Instrument(
        name=RENDER["dir"],
        perform=lambda ev, s, **kw: od.perform(geo, ev, s, **kw),
        simulate=lambda ctl: od.simulate(geo, ctl),
        hole_b_m=np.full(len(ob.CONTROLS), 1 / np.sqrt(np.pi)),
        hole_names=list(ob.CONTROLS),
        openings=lambda ctl: ctl.hole_h_m,
    )


def plot_tube(geo: od.Oboe) -> None:
    plt = study._plt()
    s = od.strasser()
    fig, (a1, a2, a3) = plt.subplots(
        3, 1, figsize=(11, 9), gridspec_kw={"height_ratios": [2, 1, 1.2]}
    )
    for g, lab, st in ((s, "Strasser (measured)", "--"), (geo, "designed", "-")):
        x = np.asarray(g.profile_x_m) * 100
        r = np.asarray(g.profile_r_m) * 1000
        a1.plot(x, r, st, label=lab)
        a1.plot(x, -r, st, color=a1.lines[-1].get_color())
        hx = np.asarray(g.hole_x_m) * 100
        hb = np.asarray(g.hole_b_m) * 1000
        a1.scatter(hx, np.interp(hx, x, r) + 1.5, s=(hb * 6) ** 2, alpha=0.4)
    a1.set_ylabel("radius (mm); circles: holes")
    a1.set_xlabel("cm from the reed's tip")
    a1.legend(fontsize=8)
    a1.set_title("The designed oboe's tube against the Strasser it started from")
    x = np.linspace(od.X_UPPER, od.X_END, 600)
    rs = np.interp(x, s.profile_x_m, s.profile_r_m)
    rd = np.interp(x, geo.profile_x_m, geo.profile_r_m)
    a2.plot(x * 100, (rd - rs) * 1000)
    a2.axhline(0, color="k", lw=0.5)
    a2.set_ylabel("bore radius, designed\nminus Strasser (mm)")
    a2.set_xlabel("cm from the reed's tip")
    keys = [k for k in ob.HOLE_KEYS if k != "16p"]
    idx = [ob.HOLE_KEYS.index(k) for k in keys]
    dx = [(geo.hole_x_m[i] - s.hole_x_m[i]) * 1000 for i in idx]
    db = [100 * (geo.hole_b_m[i] / s.hole_b_m[i] - 1) for i in idx]
    xs = np.arange(len(keys))
    a3.bar(xs - 0.2, dx, 0.4, label="moved, mm (+ toward the bell)")
    a3.bar(xs + 0.2, db, 0.4, label="radius change, %")
    a3.axhline(0, color="k", lw=0.5)
    a3.set_xticks(xs, [f"hole {k}" for k in keys], rotation=90, fontsize=7)
    a3.set_title("Each tone hole (Plitnik & Strong's numbers, 1 at the bell)", fontsize=9)
    a3.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT / "tube.png", dpi=110)
    plt.close(fig)


def plot_passive(geo: od.Oboe, targets: dict) -> None:
    plt = study._plt()
    names = [ob.name_of(m) for m in ob.NOTES]
    s = od.passive_table(od.strasser())
    d = od.passive_table(geo, targets)
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(11, 6), sharex=True)
    x = np.arange(len(names))
    for tab, lab, dx in ((s, "Strasser", -0.2), (d, "designed", 0.2)):
        a1.bar(x + dx, [tab[n]["played_c"] or np.nan for n in names], 0.4, label=lab)
        a2.bar(x + dx, [tab[n]["harm2_c"] or np.nan for n in names], 0.4, label=lab)
    a1.set_ylabel("played resonance, c re the note")
    a2.set_ylabel("resonance at 2 f, c re 2 f")
    for a in (a1, a2):
        a.axhline(0, color="k", lw=0.5)
        a.legend(fontsize=8)
    a2.set_xticks(x, names, rotation=90, fontsize=8)
    a1.set_title("The tube alone (input impedance, the reed's volume on): before and after")
    fig.tight_layout()
    fig.savefig(OUT / "passive.png", dpi=110)
    plt.close(fig)


def plot_survey(sv: dict) -> None:
    plt = study._plt()
    names = list(sv["mf"])
    fig, ax = plt.subplots(figsize=(11, 4))
    x = np.arange(len(names))
    for (k, dd), dx in zip(sv.items(), (-0.27, 0.0, 0.27), strict=True):
        ax.bar(
            x + dx,
            [dd[n]["cents"] if dd[n]["cents"] is not None else np.nan for n in names],
            0.27,
            label=k,
        )
    ax.axhline(0, color="k", lw=0.5)
    for lim in (-10, 10):
        ax.axhline(lim, color="k", lw=0.5, ls=":")
    ax.set_xticks(x, names, rotation=90, fontsize=8)
    ax.set_ylim(-60, 60)
    ax.set_ylabel("cents from equal temperament")
    ax.set_title("The designed oboe, every note played (Ob1's pressures)")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT / "survey.png", dpi=110)
    plt.close(fig)


def write_ab(geo: od.Oboe, dyn: str = "mf", vel: float = 2 / 3) -> None:
    import soundfile as sf
    from scipy import signal

    fs = common.FS
    gap = np.zeros(int(0.25 * fs))
    parts, real = [], {}
    for octave in ref.OBOE.octaves:
        real.update(ref.notes(dyn, octave, ref.OBOE))
    for m in TONE_NOTES:
        r = signal.resample_poly(real[m], fs, 44100)[: int(1.2 * fs)]
        ev = [dr.Event(0.02, m, True, vel), dr.Event(1.22, m, False)]
        ys = [od.simulate(geo, od.perform(geo, ev, 1.35))["radiated"]]
        for z in [r] + [
            signal.resample_poly(y, fs, dr.FS_SIM)[int(0.4 * fs) :][: r.size] for y in ys
        ]:
            z = z * common.loudness_gain(z)
            fade = int(0.01 * fs)
            z[:fade] *= np.linspace(0, 1, fade)
            z[-fade:] *= np.linspace(1, 0, fade)
            parts += [z, gap]
        parts.append(gap)
    out = np.concatenate(parts)
    out *= min(1.0, 0.99 / np.max(np.abs(out)))
    sf.write(
        study.ROOT / RENDER["dir"] / f"vs_iowa_{dyn}.wav",
        out.astype(np.float32),
        fs,
        subtype="FLOAT",
    )


def run_plots(name: str) -> None:
    rec = load(OUT / "rounds.json")[name][-1]
    geo = geometry_of(rec)
    plot_tube(geo)
    plot_passive(geo, {int(k): v for k, v in rec["targets_c"].items()})
    plot_survey(rec["survey"])


def run_render(name: str | None) -> None:
    """The main oboe (``name`` None) or a design candidate, played into RENDER["dir"]."""
    OUT.mkdir(parents=True, exist_ok=True)
    (study.ROOT / RENDER["dir"]).mkdir(parents=True, exist_ok=True)
    if name is None:
        cfg = json.loads(od.MAIN_CONFIG.read_text())
        geo = od.main_oboe()
        targets = {int(k): v for k, v in cfg["tube"]["targets_c"].items()}
        name = f"main oboe ({cfg['candidate']})"
        tone_of = cfg["candidate"]
    else:
        rec = load(OUT / "rounds.json")[name][-1]
        geo = geometry_of(rec)
        targets = {int(k): v for k, v in rec["targets_c"].items()}
        tone_of = name
    print(f"rendering {name}", flush=True)
    inst = instrument(geo)
    N = ob.midi_of  # noqa: N806
    takes: list[dict] = []
    sv = od.survey(geo)
    ver = od.verdict(
        sv,
        {"centre": {str(m): (f, pm) for m, f, pm in geo.slots}, "secure": {}},
    )
    summary: dict = {
        "instrument": name,
        "reed_volume_cm3": round(geo.reed_volume_m3 * 1e6, 4),
        "survey": sv,
        "verdict": ver,
        "tone": load(OUT / "tone.json").get(tone_of),
        "source": od.SOURCE,
    }
    ff = load(FF_PATH)
    if geo.ff_slots or geo.ff_lips:  # the main oboe's ff embouchure: its ff tone (mf unchanged)
        summary["tone"] = dict(summary["tone"] or {}) | {"ff": ff["tone_ff"]["after"]}
        summary["tone_ff_before_ff_embouchure"] = ff["tone_ff"]["before"]
    plot_tube(geo)
    plot_passive(geo, targets)
    plot_survey(sv)
    write_ab(geo)
    write_ab(geo, "ff", 1.0)
    ev, t = [], 0.1
    for m in ob.NOTES:
        ev += [dr.Event(t, m, True, 2 / 3), dr.Event(t + 0.45, m, False)]
        t += 0.6
    y = inst.simulate(inst.perform(ev, t + 0.3))["radiated"]
    takes.append(common.finish(inst.name, "chromatic_tongued", study.to48(y), root=study.ROOT))
    print("into D5:", flush=True)
    summary["transitions_to_D5"] = study.run_transitions(
        inst, N("D5"),
        [
            ("from D4: the half-hole alone (an octave)", N("D4"), False),
            ("from C#5: one pinky key", N("C#5"), False),
            ("from C5: the cross (plate rolls, 5 fingers fall)", N("C5"), False),
            ("from E5: the thumb's octave key off", N("E5"), False),
            ("from A4: half-hole and 4 fingers", N("A4"), False),
            ("tongued from silence", None, False),
            ("from D4, ideal fingers", N("D4"), True),
            ("from C5, ideal fingers", N("C5"), True),
        ],
        takes, "transitions_to_D5", vel=2 / 3,
    )  # fmt: skip
    print("the cross, five takes:", flush=True)
    summary["cross_takes"] = study.run_takes(inst, N("C5"), N("D5"), takes, "cross_five_takes")
    print("the phrase:", flush=True)
    up = [N(n) for n in ("D4", "E4", "F#4", "G4", "A4", "B4", "C#5", "D5")]
    arp = [N(n) for n in ("C4", "E4", "G4", "C5", "E5", "G5", "C6")]
    phrase = (
        study.Phrase()
        .legato(up + up[-2::-1], 0.2, 2 / 3)
        .rest(0.25)
        .legato([N("D4"), N("D5"), N("E4"), N("E5"), N("G4"), N("G5")], 0.35, 2 / 3)
        .rest(0.25)
        .legato([N("C5"), N("D5")] * 6, 0.08, 2 / 3)
        .rest(0.25)
        .legato(arp, 0.18, 2 / 3)
        .rest(0.2)
        .detached([N("A4"), N("A4"), N("B4"), N("C5")], 0.18, 0.08, 2 / 3)
        .rest(0.2)
        .legato([N("G#5"), N("A5"), N("A#3")], 0.4, 2 / 3)
        .hold_last(1.0)
    )
    summary["phrase"] = study.run_phrase(inst, phrase, takes)
    study.write_summary(inst, summary, takes, merge=False)
    print(f"done -> {study.ROOT / RENDER['dir']}", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--design", action="store_true")
    ap.add_argument("--tone", action="store_true")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--volumes", type=float, nargs="*", default=[0.0756, 0.15, 0.264])
    ap.add_argument("--rounds", type=int, default=3)
    ap.add_argument("--converge", action="store_true", help="tune with the embouchure held")
    ap.add_argument("--iters", type=int, default=6)
    ap.add_argument("--from-round", type=int)
    ap.add_argument("--start-from", help="a candidate whose targets and tube start a new one")
    ap.add_argument("--damping", type=float, help="the reed's lips' damping, 1/s")
    ap.add_argument("--smooth", type=float, help="the reed's closure smoothing, x S0")
    ap.add_argument(
        "--sub", action="store_true", help="keep the octave-below support under od.SUB_MAX"
    )
    ap.add_argument("--candidate", help="--render: a design candidate (default: the main oboe)")
    ap.add_argument("--freeze", metavar="CAND", help="write CAND as the main oboe's config")
    ap.add_argument("--render-dir", help="the render's folder under reports/woodwind/")
    ap.add_argument("--name", help="--converge: the new candidate's name (a lips variant)")
    ap.add_argument("--lips", metavar="CAND", help="the darkest secure lips per note on CAND")
    ap.add_argument("--pp", metavar="CAND", help="pp embouchures for CAND's pp failures")
    ap.add_argument("--ff", action="store_true", help="the main oboe's ff embouchure (ff.json)")
    args = ap.parse_args()
    vols = [v * 1e-6 for v in args.volumes]
    REED.update({k: v for k, v in (("damping_s", args.damping), ("smooth_s", args.smooth)) if v})
    if args.sub:
        FIT["sub"] = True
    if args.render_dir:
        RENDER["dir"] = args.render_dir
        (study.ROOT / args.render_dir).mkdir(parents=True, exist_ok=True)
    if args.name:
        NAME["name"] = args.name
    if args.freeze:
        run_freeze(args.freeze)
    if args.lips:
        run_lips(args.lips)
    if args.pp:
        run_pp(args.pp)
    if args.ff:
        run_ff()
    if args.converge:
        run_converge(vols, args.iters, args.from_round, args.start_from)
    elif args.design:
        run_design(vols, args.rounds)
    elif args.tone:
        run_tone(vols)
    if args.render:
        run_render(args.candidate)


if __name__ == "__main__":
    main()
