"""How a wind player articulates, measured on a recording with its notes known (onset, pitch,
length: URMP's annotations, or a render's own score): instrument-neutral (docs/TRUMPET_PLAN.md,
"TP5. The player"). The same functions measure the recordings and the model's renders.

Per note (``measure``), from a 5 ms level envelope and ``align.pitch_track``'s pitch:
- **the transition into it** (``kind``): "detached" (a gap over ``GAP_S`` or a level dip over
  ``DIP_DETACHED_DB`` re the quieter neighbour's held level), "tongued" (a dip of ``DIP_TONGUED_DB``
  to ``DIP_DETACHED_DB``: legato tonguing, the air kept going), "slurred" (less, with a pitch
  change), "repeat" (less, the same pitch); the first note and notes after a rest: "start";
- **the attack** (starts and detached notes): from the level's dip before the onset (at least
  ``RISE_MIN_DEPTH_DB`` under the held level), the rise from -20 dB to -6 dB re the note's held
  level (``rise_ms``; the held level the median over its middle; -6 dB so a swell after the
  attack isn't counted as attack), and from -20 dB to -3 dB (``rise3_ms``);
- **the slur** (slurred notes): the pitch's move from 10 % to 90 % of the interval (``slur_ms``),
  and the level's dip through it (``slur_dip_db``);
- **the ending** (notes before a gap over ``END_GAP_S``): the fall from 70 % to 10 % of the held
  level after the note's annotated end (``release_ms``; a room's tail lengthens it);
- **vibrato** (notes of ``VIB_MIN_S`` and longer): over the steady middle the pitch high-passed
  at ``VIB_HP_HZ`` (the slow wander out), its spectrum's strongest peak in 3.5-9 Hz; vibrato when
  that peak stands ``VIB_PROMINENCE`` x over the 2.5-15 Hz median, spans two cycles and is at
  least ``VIB_MIN_CENTS`` deep (else a near-silent residue's noise passes the prominence): its
  rate, its depth (the band +-1 Hz, cents rms) and the level's modulation in the same band;
- **the wander** (the same notes): the pitch's movement below ``VIB_HP_HZ`` (cents rms about a
  line: drift, sag), and the level's the same way (``level_wander_db``);
- **the settling** (notes of 0.3 s and longer): the first 30 ms' pitch re the note's steady
  median (``settle_from_cents``) and the time until it stays within ``SETTLE_CENTS`` of it
  (``settle_ms``);
- **the swell** (notes of ``SWELL_MIN_S`` and longer): the level at 50 % minus the mean of 20 %
  and 80 % (a messa di voce > 0), and the slope 80 % minus 20 %;
- **intonation**: the median pitch re the nearest semitone of the piece's tuning (cents), and
  the scoop: the first 40 ms' median pitch re the note's (cents).

``room_decay_ms``: after the recording's last note, the fall from 70 % to 10 % of its level: the
room plus the player's release, an upper bound on what the room adds to ``release_ms``.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass

import numpy as np
from scipy import signal

from varimu.performance import align

GAP_S = 0.03
DIP_DETACHED_DB = 15.0
DIP_TONGUED_DB = 4.0
END_GAP_S = 0.08
VIB_MIN_S = 0.4
VIB_HP_HZ = 2.5
VIB_PROMINENCE = 4.0
VIB_MIN_CENTS = 3.0  # rms in the band (provisional: players' vibratos are 5-15 c rms)
SETTLE_CENTS = 10.0
RISE_MIN_DEPTH_DB = 12.0
SWELL_MIN_S = 0.6
HOP_S = 0.005


@dataclass
class NoteIn:
    onset_s: float
    midi: float  # its nominal pitch (fractional allowed: the annotation's Hz)
    dur_s: float


@dataclass
class NoteOut:
    onset_s: float
    midi: int
    dur_s: float
    kind: str
    level_db: float
    rise_ms: float = float("nan")
    rise3_ms: float = float("nan")
    slur_ms: float = float("nan")
    slur_dip_db: float = float("nan")
    release_ms: float = float("nan")
    vib_cents: float = float("nan")
    vib_hz: float = float("nan")
    vibrato: bool = False
    vib_level_db: float = float("nan")
    swell_db: float = float("nan")
    slope_db: float = float("nan")
    cents: float = float("nan")
    scoop_cents: float = float("nan")
    wander_cents: float = float("nan")
    level_wander_db: float = float("nan")
    settle_from_cents: float = float("nan")
    settle_ms: float = float("nan")


def envelope_db(x: np.ndarray, fs: float, hop_s: float = HOP_S) -> tuple[np.ndarray, np.ndarray]:
    """The level (dB) in 10 ms windows every hop_s."""
    x = np.asarray(x, float)
    if x.ndim > 1:
        x = x.mean(axis=1)
    w = int(0.01 * fs)
    p = np.convolve(x * x, np.ones(w) / w, "same")
    hop = int(hop_s * fs)
    lv = 10 * np.log10(np.maximum(p[::hop], 1e-20))
    return np.arange(lv.size) * hop / fs, lv


def _cross(y: np.ndarray, level: float, rising: bool) -> float | None:
    """The first crossing of ``level``, in frames, interpolated between the frames either side
    (the hop is 5 ms; attacks are 10-15 ms)."""
    k = np.flatnonzero(y >= level if rising else y <= level)
    if not k.size:
        return None
    i = int(k[0])
    if i == 0 or not np.isfinite(y[i - 1]) or y[i] == y[i - 1]:
        return float(i)
    return i - 1 + (level - y[i - 1]) / (y[i] - y[i - 1])


def measure(x: np.ndarray, fs: float, notes: list[NoteIn], fmin: float = 140.0) -> list[NoteOut]:
    tr = align.pitch_track(x, fs, fmin=fmin, fmax=1500.0, hop_s=HOP_S)
    t_env, env = envelope_db(x, fs)
    tune = align.tuning(tr)
    pm = tr.midi - tune
    nom = [int(round(n.midi - tune)) for n in notes]

    def fi(t: float) -> int:
        return int(np.clip(round(t / HOP_S), 0, env.size - 1))

    def held(k: int) -> float:
        n = notes[k]
        a, b = fi(n.onset_s + 0.3 * n.dur_s), fi(n.onset_s + 0.8 * n.dur_s)
        return float(np.median(env[a : max(b, a + 1)]))

    out: list[NoteOut] = []
    for k, n in enumerate(notes):
        lv = held(k)
        o = NoteOut(n.onset_s, nom[k], n.dur_s, "start", lv)
        if k > 0:
            p = notes[k - 1]
            gap = n.onset_s - (p.onset_s + p.dur_s)
            a, b = fi(n.onset_s - 0.06), fi(n.onset_s + 0.04)
            dip = min(lv, held(k - 1)) - float(np.min(env[a : max(b, a + 1)]))
            if gap > 0.25:
                o.kind = "start"
            elif gap > GAP_S or dip > DIP_DETACHED_DB:
                o.kind = "detached"
            elif dip > DIP_TONGUED_DB:
                o.kind = "tongued"
            elif nom[k] != nom[k - 1]:
                o.kind = "slurred"
                o.slur_dip_db = dip
            else:
                o.kind = "repeat"
        if o.kind in ("start", "detached"):
            a0, a1 = fi(n.onset_s - 0.06), fi(n.onset_s + 0.03)
            j = a0 + int(np.argmin(env[a0 : max(a1, a0 + 1)]))
            if lv - env[j] >= RISE_MIN_DEPTH_DB:
                seg = env[j : fi(n.onset_s + min(0.3, 0.7 * n.dur_s))] - lv
                i20 = _cross(seg, -20.0, True)
                if i20 is not None:
                    i6 = _cross(seg, -6.0, True)
                    i3 = _cross(seg, -3.0, True)
                    o.rise_ms = (i6 - i20) * HOP_S * 1e3 if i6 is not None else float("nan")
                    o.rise3_ms = (i3 - i20) * HOP_S * 1e3 if i3 is not None else float("nan")
        if o.kind == "slurred":
            a, b = fi(n.onset_s - 0.08), fi(n.onset_s + 0.08)
            seg = pm[a:b]
            lo, hi = nom[k - 1], nom[k]
            frac = (seg - lo) / (hi - lo)
            ok = np.isfinite(frac)
            if ok.sum() > 4:
                f = np.where(ok, frac, np.nan)
                i10 = _cross(np.nan_to_num(f, nan=-1.0), 0.1, True)
                i90 = _cross(np.nan_to_num(f, nan=-1.0), 0.9, True)
                if i10 is not None and i90 is not None and i90 >= i10:
                    o.slur_ms = (i90 - i10) * HOP_S * 1e3
        nxt = notes[k + 1].onset_s if k + 1 < len(notes) else float("inf")
        if nxt - (n.onset_s + n.dur_s) > END_GAP_S:
            a = fi(n.onset_s + n.dur_s - 0.1)
            b = fi(min(nxt, n.onset_s + n.dur_s + 0.5))
            seg = env[a:b] - lv
            i70 = _cross(seg, 20 * math.log10(0.7), False)
            if i70 is not None:
                j70 = int(math.ceil(i70))
                i10 = _cross(seg[j70:], 20 * math.log10(0.1), False)
                if i10 is not None:
                    o.release_ms = (j70 + i10 - i70) * HOP_S * 1e3
        a, b = fi(n.onset_s + 0.08), fi(n.onset_s + n.dur_s - 0.05)
        mid = pm[a:b]
        v = np.isfinite(mid)
        if v.sum() > 4:
            o.cents = float(np.median(mid[v] - nom[k]) * 100)
            s0, s1 = fi(n.onset_s), fi(n.onset_s + 0.04)
            sc = pm[s0:s1]
            if np.isfinite(sc).sum() >= 3:
                o.scoop_cents = float(np.nanmedian(sc - nom[k]) * 100 - o.cents)
        if n.dur_s >= 0.3 and np.isfinite(o.cents):
            s0 = fi(n.onset_s)
            pit = (pm[s0 : fi(n.onset_s + n.dur_s - 0.05)] - nom[k]) * 100 - o.cents
            first = pit[: int(0.03 / HOP_S)]
            if np.isfinite(first).sum() >= 3:
                o.settle_from_cents = float(np.nanmedian(first))
                off = np.flatnonzero(~(np.abs(np.nan_to_num(pit, nan=1e9)) < SETTLE_CENTS))
                # the last frame outside the band within the first half of the note
                off = off[off < pit.size // 2]
                o.settle_ms = float((off[-1] + 1) * HOP_S * 1e3) if off.size else 0.0
        if n.dur_s >= VIB_MIN_S and v.mean() > 0.9 and b - a > int(0.25 / HOP_S):
            idx = np.arange(mid.size)
            mm = np.interp(idx, idx[v], mid[v]) * 100
            lin = np.polyval(np.polyfit(idx, mm, 1), idx)
            bh, ah = signal.butter(2, VIB_HP_HZ / (0.5 / HOP_S), "high")
            hp = signal.filtfilt(bh, ah, mm - lin)
            o.wander_cents = float(np.sqrt(np.mean((mm - lin - hp) ** 2)))
            lw = env[a:b] - np.polyval(np.polyfit(np.arange(b - a), env[a:b], 1), np.arange(b - a))
            o.level_wander_db = float(np.sqrt(np.mean((lw - signal.filtfilt(bh, ah, lw)) ** 2)))
            nf = 4096
            sp = np.abs(np.fft.rfft(hp * np.hanning(hp.size), nf)) ** 2
            fr = np.fft.rfftfreq(nf, HOP_S)
            band = (fr >= 3.5) & (fr <= 9.0)
            floor = float(np.median(sp[(fr > 2.5) & (fr < 15.0)]))
            j = np.flatnonzero(band)[np.argmax(sp[band])]
            o.vib_hz = float(fr[j])
            cycles = (b - a) * HOP_S * o.vib_hz
            bb, ab = signal.butter(2, [max(o.vib_hz - 1.0, 0.5) / (0.5 / HOP_S),
                                       (o.vib_hz + 1.0) / (0.5 / HOP_S)], "band")  # fmt: skip
            o.vib_cents = float(np.sqrt(np.mean(signal.filtfilt(bb, ab, hp) ** 2)))
            o.vibrato = bool(
                sp[j] > VIB_PROMINENCE * floor and cycles >= 2.0 and o.vib_cents >= VIB_MIN_CENTS
            )
            ll = env[a:b] - np.polyval(np.polyfit(np.arange(b - a), env[a:b], 1), np.arange(b - a))
            o.vib_level_db = float(np.sqrt(np.mean(signal.filtfilt(bb, ab, ll) ** 2)))
        if n.dur_s >= SWELL_MIN_S:
            q = []
            for share in (0.2, 0.5, 0.8):
                c = n.onset_s + share * n.dur_s
                q.append(float(np.median(env[fi(c - 0.03) : fi(c + 0.03)])))
            o.swell_db = q[1] - 0.5 * (q[0] + q[2])
            o.slope_db = q[2] - q[0]
        out.append(o)
    return out


def room_decay_ms(x: np.ndarray, fs: float, notes: list[NoteIn]) -> float:
    """After the last note: the fall from 70 % to 10 % of its held level."""
    t_env, env = envelope_db(x, fs)
    n = notes[-1]
    a = int((n.onset_s + 0.3 * n.dur_s) / HOP_S)
    b = int((n.onset_s + 0.8 * n.dur_s) / HOP_S)
    lv = float(np.median(env[a : max(b, a + 1)]))
    seg = env[int((n.onset_s + n.dur_s - 0.1) / HOP_S) :] - lv
    i70 = _cross(seg, 20 * math.log10(0.7), False)
    if i70 is None:
        return float("nan")
    j70 = int(math.ceil(i70))
    i10 = _cross(seg[j70:], 20 * math.log10(0.1), False)
    return float("nan") if i10 is None else (j70 + i10 - i70) * HOP_S * 1e3


def _robust_sd(vals) -> float:
    v = np.array([x for x in vals if np.isfinite(x)])
    return round(float(1.4826 * np.median(np.abs(v - np.median(v)))), 1) if v.size else float("nan")


def summary(rows: list[NoteOut]) -> dict:
    """Medians and quartiles of each measure, and the transitions' shares."""

    def q(vals):
        v = np.array([x for x in vals if np.isfinite(x)])
        if not v.size:
            return None
        return {"n": int(v.size), "median": round(float(np.median(v)), 1),
                "q25": round(float(np.percentile(v, 25)), 1),
                "q75": round(float(np.percentile(v, 75)), 1)}  # fmt: skip

    kinds = [r.kind for r in rows[1:]]
    long = [r for r in rows if np.isfinite(r.vib_cents)]
    return {
        "notes": len(rows),
        "transitions": {
            k: round(kinds.count(k) / max(len(kinds), 1), 3)
            for k in ("start", "detached", "tongued", "slurred", "repeat")
        },  # fmt: skip
        "rise_ms": q([r.rise_ms for r in rows]),
        "rise3_ms": q([r.rise3_ms for r in rows]),
        "slur_ms": q([r.slur_ms for r in rows]),
        "slur_dip_db": q([r.slur_dip_db for r in rows]),
        "release_ms": q([r.release_ms for r in rows]),
        "vibrato_share": round(float(np.mean([r.vibrato for r in long])), 3) if long else None,
        "vib_cents": q([r.vib_cents for r in long if r.vibrato]),
        "vib_hz": q([r.vib_hz for r in long if r.vibrato]),
        "vib_level_db": q([r.vib_level_db for r in long if r.vibrato]),
        "wander_cents": q([r.wander_cents for r in long]),
        "level_wander_db": q([r.level_wander_db for r in long]),
        "settle_from_cents": q([r.settle_from_cents for r in rows]),
        "settle_ms": q([r.settle_ms for r in rows]),
        "swell_db": q([r.swell_db for r in rows]),
        "slope_db": q([r.slope_db for r in rows]),
        # robust: 1.4826 x the median absolute deviation, and the share within +-50 c
        "cents_sd": _robust_sd([r.cents for r in rows]),
        "cents_within_50": round(
            float(np.mean([abs(r.cents) < 50 for r in rows if np.isfinite(r.cents)])), 3
        ),  # fmt: skip
        "scoop_cents": q([r.scoop_cents for r in rows]),
        "level_sd_db": _robust_sd([r.level_db for r in rows]),
    }


def as_rows(rows: list[NoteOut]) -> list[dict]:
    return [{k: (round(v, 2) if isinstance(v, float) else v) for k, v in asdict(r).items()}
            for r in rows]  # fmt: skip
