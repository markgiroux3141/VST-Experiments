"""midi_render notes from meet_again.json: the bass up an octave (notes below C3), legato
sustain pedal (up at each new bass note, a chord change, down 80 ms later).

usage: python make_notes.py IN.json OUT.json [--excerpt S] [--no-pedal] [--no-transpose]
"""

import json
import sys

args = sys.argv[1:]
src, dst = args[0], args[1]
excerpt = float(args[args.index("--excerpt") + 1]) if "--excerpt" in args else None
d = json.load(open(src))
notes = [list(n) for n in d["notes"]]
BASS = 55  # the left hand: below G3 in the original
CHANGE_GAP_S = 0.08
bass_onsets = sorted({round(n[0], 4) for n in notes if n[2] < BASS})
if "--no-transpose" not in args:
    for n in notes:
        if n[2] < 48:
            n[2] += 12
if "--tie" in args:  # a key struck again as it is released holds on instead (pads)
    notes.sort(key=lambda n: (n[2], n[0]))
    tied = []
    for n in notes:
        if tied and tied[-1][2] == n[2] and n[0] - tied[-1][1] < 0.05:
            tied[-1][1] = max(tied[-1][1], n[1])
        else:
            tied.append(list(n))
    notes = sorted(tied, key=lambda n: (n[0], n[2]))
pedal = []
if "--no-pedal" not in args and bass_onsets:
    pedal.append([max(0.0, bass_onsets[0] + CHANGE_GAP_S), 1])
    last = bass_onsets[0]
    bars = float(args[args.index("--pedal-bars") + 1]) if "--pedal-bars" in args else 0.0
    period = bars * 4 * 60.0 / 110.0  # the MIDI's 110 bpm, 4 beats a bar
    for t in bass_onsets[1:]:
        if t - last < max(0.25, period - 0.3):  # within the pedal's span: held through
            continue
        pedal.append([t, 0])
        pedal.append([t + CHANGE_GAP_S, 1])
        last = t
    end_notes = max(n[1] for n in notes)
    pedal.append([end_notes + 2.5, 0])  # the last chord held, then lifted
end_s = d["end_s"] + 3.0
if excerpt is not None:
    notes = [[a, min(b, excerpt - 2), k, v] for a, b, k, v in notes if a < excerpt - 2]
    pedal = [p for p in pedal if p[0] < excerpt - 2] + [[excerpt - 1.0, 0]]
    end_s = excerpt
json.dump({"notes": notes, "pedal": pedal, "end_s": round(end_s, 3)}, open(dst, "w"))
print(
    f"{dst}: {len(notes)} notes, {len(pedal)} pedal events, lowest {min(n[2] for n in notes)}, end {end_s:.1f} s"  # noqa: E501
)
