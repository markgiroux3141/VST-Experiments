"""Inspect a MIDI file per track / channel, and write midi_render's notes JSON.

usage: python midi_inspect.py FILE [--out notes.json --channels 0,1 --tracks 1,2 --lo 41 --hi 112]
"""

import json
import struct
import sys
from collections import defaultdict


def varlen(d, i):
    v = 0
    while True:
        b = d[i]
        i += 1
        v = (v << 7) | (b & 0x7F)
        if not b & 0x80:
            return v, i


def parse(path):
    d = open(path, "rb").read()
    assert d[:4] == b"MThd"
    fmt, ntr, div = struct.unpack(">HHH", d[8:14])
    i = 14
    tracks = []
    tempos = []
    for _ in range(ntr):
        assert d[i : i + 4] == b"MTrk", i
        ln = struct.unpack(">I", d[i + 4 : i + 8])[0]
        j, end = i + 8, i + 8 + ln
        tick, status, evs, name = 0, 0, [], ""
        while j < end:
            dt, j = varlen(d, j)
            tick += dt
            b = d[j]
            if b == 0xFF:
                typ = d[j + 1]
                ln2, k = varlen(d, j + 2)
                data = d[k : k + ln2]
                if typ == 0x51:
                    tempos.append((tick, int.from_bytes(data, "big")))
                if typ == 0x03:
                    name = data.decode("latin1")
                j = k + ln2
                continue
            if b in (0xF0, 0xF7):
                ln2, k = varlen(d, j + 1)
                j = k + ln2
                continue
            if b & 0x80:
                status = b
                j += 1
            hi, ch = status & 0xF0, status & 0x0F
            n = 1 if hi in (0xC0, 0xD0) else 2
            a = d[j]
            c = d[j + 1] if n == 2 else 0
            j += n
            evs.append((tick, hi, ch, a, c))
        tracks.append((name, evs))
        i = end
    tempos.sort()
    if not tempos or tempos[0][0] != 0:
        tempos.insert(0, (0, 500000))

    def sec(t):
        s, pt, pu = 0.0, 0, 500000
        for tt, u in tempos:
            if tt > t:
                break
            s += (tt - pt) * pu / 1e6 / div
            pt, pu = tt, u
        return s + (t - pt) * pu / 1e6 / div

    return tracks, sec, tempos, div


def main():
    a = sys.argv[1:]
    path = a[0]
    opt = dict(zip(a[1::2], a[2::2], strict=True))
    tracks, sec, tempos, div = parse(path)
    print("tempos:", [(t, round(60e6 / u, 1)) for t, u in tempos][:8], "division", div)
    chans = set(int(x) for x in opt["--channels"].split(",")) if "--channels" in opt else None
    trks = set(int(x) for x in opt["--tracks"].split(",")) if "--tracks" in opt else None
    notes = []
    pedal = []
    for tn, (name, evs) in enumerate(tracks):
        per = defaultdict(list)
        for tick, hi, ch, x, y in evs:
            per[ch].append((tick, hi, x, y))
        for ch, es in per.items():
            ons = [e for e in es if e[1] == 0x90 and e[3] > 0]
            progs = [e[2] for e in es if e[1] == 0xC0]
            cc64 = sum(1 for e in es if e[1] == 0xB0 and e[2] == 64)
            if ons:
                ks = [e[2] for e in ons]
                print(
                    f"track {tn} '{name}' ch {ch}: {len(ons)} notes, keys {min(ks)}-{max(ks)},"
                    f" program {progs[:3]}, cc64 {cc64}, {sec(ons[0][0]):.1f}-{sec(es[-1][0]):.1f} s"  # noqa: E501
                )
            if (chans is None or ch in chans) and (trks is None or tn in trks):
                held = {}
                for tick, hi, x, y in es:
                    if hi == 0x90 and y > 0:
                        if x in held:
                            notes.append([sec(held[x][0]), sec(tick), x, held[x][1]])
                        held[x] = (tick, y)
                    elif hi == 0x80 or (hi == 0x90 and y == 0):
                        if x in held:
                            t0, v = held.pop(x)
                            notes.append([sec(t0), sec(tick), x, v])
                    elif hi == 0xB0 and x == 64:
                        pedal.append([sec(tick), int(y >= 64)])
    if "--out" in opt:
        lo, hi = int(opt.get("--lo", 0)), int(opt.get("--hi", 127))
        kept = []
        for on, off, n, v in notes:
            while n < lo:
                n += 12
            while n > hi:
                n -= 12
            kept.append([round(on, 6), round(max(off, on + 0.02), 6), n, v])
        kept.sort()
        end = max(n[1] for n in kept) + float(opt.get("--tail", 3.0))
        json.dump({"notes": kept, "end_s": round(end, 3)}, open(opt["--out"], "w"))
        print(f"wrote {len(kept)} notes, end {end:.1f} s, pedal events {len(pedal)}")


main()
