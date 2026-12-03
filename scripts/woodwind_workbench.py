"""The woodwind workbench (2026-12-03, the user's idea): one note on the main oboe with every player
and reed value on a slider, rendered on demand to listen and build an intuition for what each one
does. A standalone local tool (not ``varimu listen``, which is being retired): a stdlib HTTP server
on 127.0.0.1 and one page (``scripts/woodwind_workbench.html``).

Each value is a function of the note's lifetime: a start and an end (linear between the note's key
and its release; equal = constant), so a value can drift through a note as a player's does. The
note's own embouchure (the main oboe's cell at that dynamic) is the default of every slider.

    uv run --extra fast --extra listen python scripts/woodwind_workbench.py [--port 8770]
        then http://127.0.0.1:8770
    -> reports/woodwind/workbench/ (every render's settings in renders.jsonl; kept ones, the
       user's picks with a comment, in kept.jsonl: Claude reads both)
"""

from __future__ import annotations

import argparse
import io
import json
import math
import sys
import threading
import time
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import numpy as np
import soundfile as sf
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from varimu.invented import common  # noqa: E402
from varimu.woodwind import air  # noqa: E402
from varimu.woodwind import double_reed as dr  # noqa: E402
from varimu.woodwind import oboe as ob  # noqa: E402
from varimu.woodwind import oboe_design as od  # noqa: E402

PAGE = Path(__file__).with_suffix(".html")
OUT = ROOT / "reports" / "woodwind" / "workbench"
FS_OUT = 48000
LOCK = threading.Lock()  # renders change module constants: one at a time
GEO = od.main_oboe()
NOTES = sorted(set(ob.NOTES) | {m for m, _ in GEO.extra})

# The sliders: key -> (label, unit, lo, hi, step, what it is). Keys ending in the ramped ones
# have _start / _end in a request.
RAMPED = {
    "breath": (
        "Breath",
        "x the note's",
        0.4,
        2.0,
        0.01,
        "the mouth pressure, x the main oboe's for this note and dynamic (Ob1's, Fuks & Sundberg)",
    ),
    "lips": (
        "Lip pressure",
        "kPa",
        4.0,
        24.0,
        0.1,
        "how hard the lips press: the reed's beating pressure p_M (its rest opening = p_M / k_s)",
    ),
    "reed": (
        "Reed resonance",
        "Hz",
        800.0,
        5000.0,
        10.0,
        "where the lips sit on the reed: more lip lowers the reed's resonance",
    ),
    "damping": (
        "Lip damping",
        "1/s",
        1000.0,
        30000.0,
        100.0,
        "how much the lips damp the reed (Q = 2 pi f / damping)",
    ),
    "smooth": (
        "Closure smoothing",
        "x S0",
        0.02,
        1.5,
        0.01,
        "how softly the blades close (lip covering the tip)",
    ),
}
SCALARS = {
    "dyn": (
        "Dynamic",
        "0 pp - 1 ff",
        0.0,
        1.0,
        0.01,
        "sets the defaults: the breath and the cells the main oboe uses there",
    ),
    "seconds": ("Length", "s", 0.5, 6.0, 0.1, "key down to key up"),
    "over": (
        "Attack overshoot",
        "Pa",
        0.0,
        1500.0,
        10.0,
        "the breath built behind the tongue, over the note's, falling after the release",
    ),
    "over_fall": (
        "Overshoot fall",
        "s",
        0.02,
        1.0,
        0.01,
        "how long the overshoot takes to fall back",
    ),
    "open_ms": (
        "Reed opening after the tongue",
        "ms",
        0.0,
        30.0,
        0.5,
        "0 = the engine's 4 ms tongue release",
    ),
    "vib_depth": ("Vibrato depth", "% of breath", 0.0, 20.0, 0.5, "breath modulation"),
    "vib_rate": ("Vibrato rate", "Hz", 3.0, 7.0, 0.1, ""),
    "noise": (
        "Breath turbulence",
        "x the default",
        0.0,
        10.0,
        0.1,
        "the mouth pressure's noise below 2 kHz",
    ),
    "hole_loss": (
        "Holes' viscous loss",
        "x theory",
        0.0,
        1.0,
        0.05,
        "1 = the main oboe since 2026-12-03",
    ),
    "reed_volume": (
        "Reed volume",
        "cm3",
        0.02,
        0.4,
        0.002,
        "the cane channel's volume: tunes the whole instrument",
    ),
}


def defaults(midi: int, dyn: float) -> dict:
    g = GEO
    return {
        "breath_start": 1.0, "breath_end": 1.0,
        "lips_start": round(g.lip_pressure_at(midi, dyn) / 1e3, 2), "lips_end": round(g.lip_pressure_at(midi, dyn) / 1e3, 2),
        "reed_start": round(g.embouchure_at(midi, dyn), 1), "reed_end": round(g.embouchure_at(midi, dyn), 1),
        "damping_start": round(g.damping_at(midi, dyn), 1), "damping_end": round(g.damping_at(midi, dyn), 1),
        "smooth_start": round(g.smoothing_at(midi, dyn), 3), "smooth_end": round(g.smoothing_at(midi, dyn), 3),
        "dyn": dyn, "seconds": 2.0, "over": dr.ATTACK_OVER_PA, "over_fall": dr.ATTACK_FALL_S,
        "open_ms": 0.0, "vib_depth": 0.0, "vib_rate": 5.4, "noise": 1.0,
        "hole_loss": dr.HOLE_VISCOUS, "reed_volume": round(g.reed_volume_m3 * 1e6, 4),
    }  # fmt: skip


def render(p: dict) -> tuple[bytes, dict]:
    midi = int(p["midi"])
    dyn = float(p["dyn"])
    seconds = float(p["seconds"])
    t_on, t_off = 0.05, 0.05 + seconds
    total = t_off + 0.45
    geo = replace(
        GEO,
        hole_viscous=float(p["hole_loss"]),
        reed_volume_m3=float(p["reed_volume"]) * 1e-6,
        tongue_open_s=(float(p["open_ms"]) * 1e-3) or None,
    )
    ev = [dr.Event(t_on, midi, True, dyn), dr.Event(t_off, midi, False)]
    with LOCK:
        keep = dr.ATTACK_OVER_PA, dr.ATTACK_FALL_S, dr.BREATH_NOISE
        dr.ATTACK_OVER_PA, dr.ATTACK_FALL_S = float(p["over"]), float(p["over_fall"])
        dr.BREATH_NOISE = keep[2] * float(p["noise"])
        try:
            ctl = od.perform(geo, ev, total, seed=int(p.get("seed", 1)))
        finally:
            dr.ATTACK_OVER_PA, dr.ATTACK_FALL_S, dr.BREATH_NOISE = keep
        n = ctl.mouth_pa.size
        t = np.arange(n) / air.FS_SIM
        x = np.clip((t - t_on) / (t_off - t_on), 0.0, 1.0)

        def ramp(key: str, scale: float = 1.0) -> np.ndarray:
            return scale * (
                float(p[key + "_start"]) + (float(p[key + "_end"]) - float(p[key + "_start"])) * x
            )

        mouth = ctl.mouth_pa * ramp("breath")
        depth = float(p["vib_depth"]) / 100.0
        if depth > 0:
            onset = np.clip((t - t_on - 0.25) / 0.3, 0.0, 1.0)
            mouth = mouth * (1 + depth * onset * np.sin(2 * math.pi * float(p["vib_rate"]) * t))
        ctl = replace(
            ctl,
            mouth_pa=mouth,
            p_m_pa=ramp("lips", 1e3),
            reed_hz=ramp("reed"),
            damping_s=ramp("damping"),
            smooth_s=ramp("smooth"),
        )
        t0 = time.perf_counter()
        out = od.simulate(geo, ctl)
        sim_s = time.perf_counter() - t0
    y = signal.resample_poly(out["radiated"], FS_OUT, air.FS_SIM)
    peak = float(np.max(np.abs(y)))
    rms_db = 20 * math.log10(
        max(float(np.sqrt(np.mean(y[int(0.3 * FS_OUT) : int(t_off * FS_OUT)] ** 2))), 1e-12) / 2e-5
    )
    y = y * common.loudness_gain(y) if p.get("normalize", True) else y / max(peak, 1e-12) * 0.5
    y *= min(1.0, 0.98 / max(float(np.max(np.abs(y))), 1e-12))
    buf = io.BytesIO()
    sf.write(buf, y.astype(np.float32), FS_OUT, format="WAV", subtype="PCM_16")
    return buf.getvalue(), measure(out, midi, t_on, t_off) | {
        "spl_db": round(rms_db, 1),
        "sim_s": round(sim_s, 2),
    }


def measure(out: dict, midi: int, t_on: float, t_off: float) -> dict:
    """The note as the whole-note audit reads it: the pitch track (cents re the note, every 10 ms),
    the share of the body (after 60 ms) more than 150 c off, the breaks, the wobble, and the
    off-harmonic energy of the last half (periodic under -10 dB)."""
    fs2 = air.FS_SIM // 2
    mp = signal.resample_poly(out["mouthpiece"], 1, 2)
    f_et = air.hz(midi)
    t, f, _ = air.yin_track(mp, fs2, fmin=0.4 * f_et, fmax=3.2 * f_et, frame_s=0.02, hop_s=0.01)
    c = 1200 * np.log2(f / f_et)
    body = (t > t_on + 0.06) & (t < t_off)
    cb = c[body]
    fin = np.isfinite(cb)
    off = np.zeros(cb.size, bool)
    off[fin] = np.abs(cb[fin]) > 150
    off |= ~fin
    on = ~off
    seg = out["mouthpiece"][
        int((t_on + 0.5 * (t_off - t_on)) * air.FS_SIM) : int(t_off * air.FS_SIM)
    ]
    fh = air.pitch_hz(seg, air.FS_SIM, f_et)
    return {
        "t": [round(float(v), 3) for v in t],
        "cents": [None if not np.isfinite(v) else round(float(v), 1) for v in c],
        "off_pct": round(100 * float(off.mean()), 1) if off.size else None,
        "breaks": int(np.sum(np.diff(off.astype(int)) != 0)),
        "wobble_c": round(float(np.std(cb[on])), 1) if on.sum() > 5 else None,
        "cents_median": round(float(np.median(cb[on])), 1) if on.sum() > 5 else None,
        "off_harmonic_db": round(float(ob.off_harmonic_db(seg, fh)), 1) if math.isfinite(fh) else None,
        "t_on": t_on, "t_off": t_off,
    }  # fmt: skip


def log(name: str, rec: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / name).open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec) + "\n")


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):  # quiet
        pass

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/":
            self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        elif u.path == "/api/setup":
            notes = [{"midi": m, "name": ob.name_of(m)} for m in NOTES]
            body = {"notes": notes, "ramped": RAMPED, "scalars": SCALARS, "instrument": GEO.name}
            self._send(200, json.dumps(body).encode(), "application/json")
        elif u.path == "/api/defaults":
            q = parse_qs(u.query)
            d = defaults(int(q["midi"][0]), float(q.get("dyn", ["0.6667"])[0]))
            self._send(200, json.dumps(d).encode(), "application/json")
        else:
            self._send(404, b"not found", "text/plain")

    def do_POST(self):
        u = urlparse(self.path)
        p = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        if u.path == "/api/render":
            try:
                wav, meas = render(p)
            except Exception as e:  # report to the page
                self._send(
                    500,
                    json.dumps({"error": f"{type(e).__name__}: {e}"}).encode(),
                    "application/json",
                )
                return
            rid = f"r{int(time.time() * 1000)}"
            log("renders.jsonl", {"id": rid, "at": time.strftime("%Y-%m-%dT%H:%M:%S"), "params": p,
                                  "measures": {k: v for k, v in meas.items() if k not in ("t", "cents")}})  # fmt: skip
            import base64

            body = {"id": rid, "wav": base64.b64encode(wav).decode(), "measures": meas}
            self._send(200, json.dumps(body).encode(), "application/json")
        elif u.path == "/api/keep":
            log("kept.jsonl", p | {"at": time.strftime("%Y-%m-%dT%H:%M:%S")})
            self._send(200, b'{"ok": true}', "application/json")
        else:
            self._send(404, b"not found", "text/plain")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--port", type=int, default=8770)
    a = ap.parse_args()
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    print(f"the woodwind workbench: http://127.0.0.1:{a.port}  (Ctrl+C stops it)", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
