"""A performance for the Novachord taken from a real recording of the same song (docs/
NOVACHORD_PLAN.md "Less perfect", fourth round): the recording's timeline, its bass where
the player played bass, and the sustain pedal at chord changes. Two ways:

- `hybrid`: the MIDI's notes (clean pitches) moved onto the recording's timeline through the
  chord alignment (align.py); a stretch the player skipped is dropped; the left hand only
  where the transcription hears a bass. (Not doubled down where the transcription hears a
  note below A2: those are mostly its octave errors, the recording having almost nothing
  under 100 Hz, and 17 such notes put the 63 Hz octave 30 dB over the recording's.)
- `transcribed`: the recording's own notes (transcribe.py), cleaned: fragments of a note
  joined, overtones of a louder note and weak notes outside the MIDI's harmony dropped,
  notes below A2 up an octave (octave errors, as above).

Both: the bass below C3 up an octave (the player's register: A2-F#3), chords rolled a few
milliseconds and every onset off the grid by a little (seeded), the sustain pedal re-caught
at each bass note.

usage: python perform_from_recording.py MIDI.json ALIGN.json TRANSCRIPTION.json OUT.json
           --mode hybrid|transcribed [--seed N] [--keep-low]

`--keep-low` (transcribed): the notes below A2 at the transcription's octave (the fifth round's
test: the player's low notes, their fundamentals lost in the console and the camera, heard by
their harmonics).
"""

import json
import sys

import numpy as np

BASS = 55
CHANGE_GAP_S = 0.08


def path_map(align):
    """MIDI seconds -> recording seconds, monotone and smoothed (a 2 s running slope), and the
    MIDI stretches the player skipped (the recording covering < 40 % of them)."""
    tm, tr = np.array(align["midi_s"]), np.array(align["real_s"])
    grid = np.arange(0.0, tm[-1], 0.1)
    r = np.interp(grid, tm, tr)
    k = 20
    sm = np.convolve(np.pad(r, k, mode="edge"), np.ones(2 * k + 1) / (2 * k + 1), mode="same")[k:-k]
    sm = np.maximum.accumulate(sm)
    slope = np.gradient(sm, 0.1)
    skipped = slope < 0.4
    return (lambda t: np.interp(t, grid, sm)), (lambda t: bool(np.interp(t, grid, skipped) > 0.5))


def bass_spans(trans, gap_s=2.5):
    """Where the recording has a bass (a transcribed note below G3), joined over gaps < gap_s;
    and where it has one below A2."""
    b = sorted((on, off) for on, off, k, _ in trans if k < BASS)
    spans = []
    for on, off in b:
        if spans and on - spans[-1][1] < gap_s:
            spans[-1][1] = max(spans[-1][1], off)
        else:
            spans.append([on, off])
    low = [(on - 0.3, off + 0.3) for on, off, k, _ in trans if k < 45]
    return spans, low


def inside(t, spans):
    return any(a <= t <= b for a, b in spans)


def clean_transcription(trans, midi, to_real):
    """Join fragments (same pitch, gap < 0.2 s), drop overtones (an octave, twelfth or two
    octaves over a louder note sounding then), weak notes outside the MIDI's harmony at the
    aligned time, and notes over C6; at least 0.15 s long."""
    by = {}
    for on, off, k, a in sorted(trans):
        lst = by.setdefault(k, [])
        if lst and on - lst[-1][1] < 0.2:
            lst[-1][1] = max(lst[-1][1], off)
            lst[-1][3] = max(lst[-1][3], a)
        else:
            lst.append([on, off, k, a])
    notes = [n for lst in by.values() for n in lst if n[1] - n[0] >= 0.15 and n[2] <= 84]
    # the MIDI's pitch classes sounding at each recording time
    real_midi = [(to_real(on), to_real(off), int(k) % 12) for on, off, k, _ in midi]

    def harmony(t):
        return {pc for a, b, pc in real_midi if a - 0.15 <= t <= b + 0.1}

    out = []
    for n in notes:
        on, off, k, a = n
        over = any(
            m[2] in (k - 12, k - 19, k - 24) and m[0] <= on + 0.1 and m[1] >= off - 0.1 and m[3] > a
            for m in notes
        )
        if over:
            continue
        if k % 12 not in harmony(on + 0.05) and a < 0.45:
            continue
        out.append(n)
    return sorted(out)


def main():
    args = sys.argv[1:]
    midi_d = json.load(open(args[0]))
    align = json.load(open(args[1]))
    trans = json.load(open(args[2]))["notes"]
    out_path = args[3]
    mode = args[args.index("--mode") + 1]
    seed = int(args[args.index("--seed") + 1]) if "--seed" in args else 0
    rng = np.random.default_rng([seed, 1939])
    to_real, skipped = path_map(align)
    spans, _ = bass_spans(trans)
    end_real = max(align["real_s"]) + 4.0

    if mode == "hybrid":
        notes = []
        for on, off, k, v in midi_d["notes"]:
            if skipped(on):
                continue
            a, b = float(to_real(on)), float(to_real(off))
            if b - a < 0.05:
                continue
            if k < BASS:
                if not inside(a + 0.05, spans):
                    continue  # the player's left hand was resting here
                if k < 48:
                    k += 12
            notes.append([a, b, int(k), v])
    elif mode == "transcribed":
        notes = []
        for on, off, k, a in clean_transcription(trans, midi_d["notes"], to_real):
            k = k + 12 if k < 45 and "--keep-low" not in args else k
            notes.append([on, off, int(k), int(np.clip(40 + 87 * a, 1, 127))])
    else:
        raise SystemExit(f"--mode hybrid|transcribed, not {mode}")

    # a key struck again as it is released holds on (pads)
    notes.sort(key=lambda n: (n[2], n[0]))
    tied = []
    for n in notes:
        if tied and tied[-1][2] == n[2] and n[0] - tied[-1][1] < 0.05:
            tied[-1][1] = max(tied[-1][1], n[1])
        else:
            tied.append(list(n))
    notes = sorted(tied, key=lambda n: (n[0], n[2]))

    # chords rolled low to high (up to ~25 ms) and every onset a few ms off the grid
    i = 0
    while i < len(notes):
        j = i
        while j + 1 < len(notes) and notes[j + 1][0] - notes[i][0] < 0.03:
            j += 1
        roll = rng.uniform(0.0, 0.008)
        for r, n in enumerate(sorted(notes[i : j + 1], key=lambda n: n[2])):
            d = r * roll + rng.normal(0.0, 0.006)
            n[0] = max(0.0, n[0] + d)
            n[1] = max(n[0] + 0.05, n[1] + rng.normal(0.0, 0.01))
        i = j + 1
    notes.sort(key=lambda n: (n[0], n[2]))

    # the pedal re-caught at each bass note (a chord change), lifted at the end
    bass_on = sorted({round(n[0], 3) for n in notes if n[2] < BASS + 12 and n[2] < 60})
    pedal = []
    # (a transcription's notes already last as long as they rang: no pedal on top)
    if bass_on and mode == "hybrid":
        pedal.append([bass_on[0] + CHANGE_GAP_S, 1])
        last = bass_on[0]
        for t in bass_on[1:]:
            if t - last < 0.25:
                continue
            pedal += [[t, 0], [t + CHANGE_GAP_S, 1]]
            last = t
        pedal.append([max(n[1] for n in notes) + 1.5, 0])
    json.dump(
        {
            "notes": [[round(a, 4), round(b, 4), int(k), int(v)] for a, b, k, v in notes],
            "pedal": pedal,
            "end_s": round(end_real, 3),
        },
        open(out_path, "w"),
    )
    lo = min(n[2] for n in notes)
    print(
        f"{out_path}: {mode}, {len(notes)} notes (lowest {lo}),"
        f" {len(pedal)} pedal events, {end_real:.1f} s"
    )


if __name__ == "__main__":
    main()
