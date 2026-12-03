"""Freezes the main flute into config/woodwind/flute.json (docs/FLUTE_PLAN.md; the pattern of
config/woodwind/oboe.json): the jet's constants, the position turbulence, each note's embouchure
cell, its level and pitch against the jet's drive, and the player's breath and vibrato.

    uv run python scripts/flute_freeze.py [--from reports/woodwind/flute/embouchure/FLUTE.json]
        [--check]

The default is the flute the user chose on 2026-12-02 (evening): the drive search's candidate
``flute_d1_cand.json`` (``scripts/flute_drive_search.py --choose --name d1 --keep-main-from 77
--strouhal 32000 --vibrato 0.08 0.12 --tag _cand``; docs/FLUTE_PLAN.md "The drive search, the
noise's corner and the vibrato"). Before it the main flute was Claude Fable 5.2's approved take
``sarabande_ern_level2`` with the dynamic on the drive (its cells, floors and drive table are in
git history, commit caf0a87). The jet's constants are read from ``jet.py`` (its defaults, which
must be the played jet's) and must equal the candidate's, so the file and the defaults can't drift
apart unseen: ``tests/test_flute.py`` checks them equal. ``--check`` exits 1 when the file would
change.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import flute_embouchure as fe  # noqa: E402

from varimu.woodwind import flute as fl  # noqa: E402
from varimu.woodwind import jet  # noqa: E402

CANDIDATE = ROOT / "reports" / "woodwind" / "flute" / "embouchure" / "flute_d1_cand.json"


def build(src: Path) -> dict:
    d = json.loads(src.read_text(encoding="utf-8"))
    consts = {k: getattr(jet, k) for k in fe.CONSTS}
    theirs = d["jet"]["constants"]
    off = {k: (consts[k], theirs.get(k)) for k in consts if theirs.get(k) != consts[k]}
    if off:
        raise SystemExit(f"jet.py's defaults differ from {src.name}'s (default, theirs): {off}")
    d["jet"]["constants"] = consts
    d["name"] = "flute"
    d["frozen"] = (
        "2026-12-02 (evening), the user's choice of the drive search's candidate over the main "
        "flute and the noise alone (docs/FLUTE_PLAN.md \"The drive search, the noise's corner and "
        f'the vibrato"); frozen from {src.relative_to(ROOT).as_posix()}'
    )
    return d


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="src", type=Path, default=CANDIDATE)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    text = json.dumps(build(a.src.resolve()), indent=1) + "\n"
    path = fl.MAIN_CONFIG
    if a.check:
        old = path.read_text(encoding="utf-8") if path.exists() else ""
        sys.exit(0 if old == text else 1)
    path.write_text(text, encoding="utf-8")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
