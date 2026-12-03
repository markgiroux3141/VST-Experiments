"""A listening guide for slide auditions (docs/VIOLIN_PLAN.md "Slides from the score"): every take's
expressive slides from its JSON (``violin_meditation.play``'s ``slides``), numbered, with the note
each reaches as ``--slide`` takes it (BAR:N), when it starts and arrives in the take, and its
strongest burst above 3 kHz (``violin_ticks``' measure) within the slide.

    OPENBLAS_NUM_THREADS=1 uv run python scripts/violin_slide_guide.py DIR TAKE [TAKE ...]

-> DIR/slides.md (a table per take; the README quotes it)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def rows(stem: Path) -> list[dict]:
    import violin_ticks as vt

    d = json.loads(Path(str(stem) + ".json").read_bytes())
    burst = vt.bursts(stem, db=0.0)
    out = []
    for k, r in enumerate(d.get("slides", []), 1):
        a, b = r.get("start_s", r["onset_s"] - 0.12), r["onset_s"] + 0.12
        near = [x["excess_db"] for x in burst if a <= x["t_s"] <= b]
        out.append({**r, "k": k, "burst_db": max(near) if near else None})
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("dir")
    ap.add_argument("takes", nargs="+")
    args = ap.parse_args()
    lines = []
    for t in args.takes:
        stem = Path(args.dir) / t
        d = json.loads(Path(str(stem) + ".json").read_bytes())
        style = (d.get("fingering") or {}).get("style", "greedy")
        marks = ", ".join(d.get("slide_marks", {})) or "none"
        lines += [
            f"### {t}.wav",
            "",
            f"Helmholtz {d['helmholtz_share']:.0%}, settled within 90 ms "
            f"{d['settled_90ms_share']:.0%}; fingering {style}, marks {marks}",
            "",
            "| # | bar:n | from -> to | starts (s) | arrives (s) | burst above 3 kHz |",
            "|---|---|---|---|---|---|",
        ]
        for r in rows(stem):
            bd = "" if r["burst_db"] is None else f"+{r['burst_db']:.1f} dB"
            lines.append(
                f"| {r['k']} | {r['bar']}:{r['n']} | {r['from']} -> {r['to']} "
                f"({r['semitones']:+d}) | {r.get('start_s', '')} | {r['onset_s']} | {bd} |"
            )
        lines.append("")
    out = Path(args.dir) / "slides.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
