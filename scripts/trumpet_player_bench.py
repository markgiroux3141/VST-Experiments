"""The trumpet player's habits set against real players' (docs/TRUMPET_PLAN.md, "TP5. The player";
varimu/woodwind/trumpet_player.py; the targets measured by scripts/trumpet_performance_measure.py).

Invented phrases, each isolating what it calibrates (the user's rule: phrases that isolate the
symptom), played on the trumpet (the lab's lip and bell, the phrases' lip tension per note) and
measured by ``varimu.performance.articulation`` exactly as the recordings were:
- ``tongued``: written C4 / G4 / C5 / E5 detached notes, 0.45 s apart, with rests: the attack,
  the onset's pitch and settling, the ending, the timing (measured onset re written);
- ``slurs``: lip slurs on the open horn and valve slurs, 0.4 s notes: the slur's time and dip;
- ``long``: written G4 / C5 / E5 held 2.4 s: the wander, the swell, the intonation spread.

One habit at a time is swept around the base (``--sweep NAME``), or all of them (no argument);
each row prints the measures its habit targets.

    uv run --extra fast --extra listen python scripts/trumpet_player_bench.py [--sweep NAME ...]

-> reports/woodwind/trumpet/player_bench/<sweep>.json
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.performance import articulation as art  # noqa: E402
from varimu.woodwind import lips, study  # noqa: E402
from varimu.woodwind import trumpet_lab as lab  # noqa: E402
from varimu.woodwind import trumpet_player as tp  # noqa: E402
from varimu.woodwind import trumpet_tension as tension  # noqa: E402

_spec = importlib.util.spec_from_file_location("ph", ROOT / "scripts" / "trumpet_phrases.py")
ph = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ph)
OUT = ROOT / "reports" / "woodwind" / "trumpet" / "player_bench"
W = ph.W

# The targets (reports/woodwind/trumpet/performance/summary.json; the plan's TP5 table)
TARGETS = {
    "rise_ms": "10-15 (PHENICX 10, URMP 15)",
    "rise3_ms": "15-25 (PHENICX 15, URMP 20-25)",
    "settle_from_cents": "-2 to -5",
    "scoop_cents": "-2 to -8",
    "settle_ms": "50-65",
    "release_ms": "40-45 (PHENICX, dry)",
    "slur_ms": "35-40",
    "slur_dip_db": "2.5-3.1",
    "wander_cents": "~4",
    "cents_sd": "10-12",
    "level_sd_db": "(URMP 4.4-4.9 with the pieces' dynamics: an upper bound)",
    "level_wander_db": "(URMP: measured by the same analyzer)",
    "swell_db": "+0.8 (lyrical)",
    "onset_error_ms": "~0 (the -20 dB point re the written onset)",
}

SWEEPS = {
    "tongue_release_s": (0.004, 0.008, 0.012, 0.018, 0.026),
    "breath_lead_s": (0.02, 0.0, -0.01, -0.02),
    "breath_on_s": (0.02, 0.04, 0.07),
    "onset_cents": (0.0, -15.0, -30.0, -50.0),
    "settle_s": (0.03, 0.06, 0.1),
    "breath_release_s": (0.004, 0.02, 0.04, 0.07),
    "slur_s": (0.02, 0.035, 0.05, 0.07),
    "breath_wander": (0.0, 0.03, 0.06, 0.1),
    "breath_scatter": (0.0, 0.05, 0.1, 0.15),
    "swell_db": (0.0, 1.0, 2.0),
    "lead_s": (0.0, 0.02, 0.04),
    "lip_scatter_cents": (0.0, 20.0, 40.0, 70.0),
    "lip_wander_cents": (0.0, 10.0, 20.0, 40.0),
}
WHICH = {  # the phrase and the measures each habit is read on
    "tongue_release_s": ("tongued", ("rise_ms", "onset_error_ms")),
    "breath_lead_s": ("tongued", ("rise_ms", "rise3_ms", "onset_error_ms")),
    "breath_on_s": ("tongued", ("rise_ms", "rise3_ms", "onset_error_ms")),
    "onset_cents": ("tongued", ("settle_from_cents", "scoop_cents", "settle_ms")),
    "settle_s": ("tongued", ("settle_from_cents", "scoop_cents", "settle_ms")),
    "breath_release_s": ("tongued", ("release_ms",)),
    "slur_s": ("slurs", ("slur_ms", "slur_dip_db")),
    "breath_wander": ("long", ("wander_cents", "level_wander_db")),
    "breath_scatter": ("tongued", ("cents_sd", "level_sd_db")),
    "swell_db": ("long", ("swell_db",)),
    "lead_s": ("tongued", ("onset_error_ms", "rise_ms")),
    "lip_scatter_cents": ("tongued", ("cents_sd", "level_sd_db")),
    "lip_wander_cents": ("long", ("wander_cents", "level_wander_db")),
}


def phrases() -> dict[str, list[tp.LineNote]]:
    tongued = study.Phrase(0.3)
    for group in (("C4", "G4", "C5", "G4"), ("C5", "E5", "C5", "G4"), ("G4", "C4", "G4", "C5")):
        tongued.detached([W(n) for n in group], 0.4, 0.05, 0.5).rest(0.5)
    slurs = study.Phrase(0.3)
    slurs.legato([W(n) for n in ("C4", "G4", "C5", "G4", "C4")], 0.4, 0.5).rest(0.5)
    slurs.legato([W(n) for n in ("C5", "B4", "A4", "G4", "A4", "B4", "C5")], 0.4, 0.5).rest(0.5)
    slurs.legato([W(n) for n in ("G4", "C5", "E5", "C5", "G4")], 0.4, 0.5)
    long = study.Phrase(0.3)
    for n in ("G4", "C5", "E5", "C5", "G4", "E4"):
        long.detached([W(n)], 2.4, 0.4, 0.5)
    return {k: tp.from_phrase(v.notes) for k, v in (("tongued", tongued), ("slurs", slurs),
                                                     ("long", long))}  # fmt: skip


def render(args) -> dict:
    name, habits, seed = args
    line = phrases()[name]
    table = tension.table(1, verbose=False)
    chart = tension.chart(table)
    seconds = tp.seconds_of(line)
    ctl = tp.controls(line, chart, seconds, habits, seed)
    horn, net = lab.net_for()
    y = lips.simulate(horn, ctl, lab.LIP, net, radiation=lab.RAD)["radiated"]
    y48 = study.to48(y)
    notes = [art.NoteIn(n.onset_s, n.midi, n.dur_s) for n in line]
    rows = art.measure(y48, 48_000, notes)
    s = art.summary(rows)
    # timing: the -20 dB point of each attack re its written onset
    t_env, env = art.envelope_db(y48, 48_000)
    errs = []
    for r, n in zip(rows, line, strict=True):
        if r.kind in ("start", "detached"):
            # from the level's dip before the note (the note before is still sounding at
            # onset - 0.1 s in a line)
            a0 = int((n.onset_s - 0.06) / art.HOP_S)
            a = a0 + int(np.argmin(env[a0 : int((n.onset_s + 0.03) / art.HOP_S)]))
            seg = env[a : int((n.onset_s + 0.2) / art.HOP_S)] - r.level_db
            k = np.flatnonzero(seg >= -20.0)
            if k.size:
                errs.append((a + k[0]) * art.HOP_S - n.onset_s)
    s["onset_error_ms"] = {"median": round(1e3 * float(np.median(errs)), 1)} if errs else None
    return s


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sweep", nargs="*", choices=list(SWEEPS))
    ap.add_argument("--base", nargs="*", default=[], help="NAME=VALUE overrides of the base habits")
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    base = tp.Habits()
    for kv in a.base:
        k, v = kv.split("=")
        base = replace(base, **{k: float(v)})
    tension.table(a.workers)  # the lip tensions once (cached), before the workers
    OUT.mkdir(parents=True, exist_ok=True)
    for name in a.sweep or list(SWEEPS):
        phrase, keys = WHICH[name]
        jobs = [(phrase, replace(base, **{name: v}), 1) for v in SWEEPS[name]]
        with ProcessPoolExecutor(a.workers) as ex:
            res = list(ex.map(render, jobs))
        rows = []
        for v, s in zip(SWEEPS[name], res, strict=True):
            got = {k: (s[k] if not isinstance(s[k], dict) else s[k].get("median")) for k in keys}
            rows.append({name: v, **got})
            print(f"{name} = {v}: {got}", flush=True)
        print(f"   targets: {[(k, TARGETS[k]) for k in keys]}")
        (OUT / f"{name}.json").write_text(
            json.dumps(
                {"base": asdict(base), "targets": {k: TARGETS[k] for k in keys}, "rows": rows},
                indent=1,
            ),  # fmt: skip
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()
