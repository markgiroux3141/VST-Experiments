"""Transcribe a recording into notes with Spotify's basic-pitch (an open model; web:
https://github.com/spotify/basic-pitch), in its own environment:

    uv run --no-project --python 3.11 --with basic-pitch --with "numpy<2" python -I
        scripts/novachord_vintage/transcribe.py REAL.flac OUT.json [--onset 0.5] [--frame 0.3]

OUT.json: {"notes": [[on_s, off_s, midi, amplitude 0-1], ...], "end_s": S}, the raw
transcription (cleaned against the MIDI by perform_from_recording.py).
"""

import json
import sys


def main():
    args = sys.argv[1:]
    src, out = args[0], args[1]
    onset = float(args[args.index("--onset") + 1]) if "--onset" in args else 0.5
    frame = float(args[args.index("--frame") + 1]) if "--frame" in args else 0.3
    from basic_pitch import ICASSP_2022_MODEL_PATH
    from basic_pitch.inference import predict

    _, midi, events = predict(
        src,
        ICASSP_2022_MODEL_PATH,
        onset_threshold=onset,
        frame_threshold=frame,
        minimum_note_length=80.0,
        minimum_frequency=40.0,
        maximum_frequency=2100.0,
        multiple_pitch_bends=False,
        melodia_trick=True,
    )
    notes = sorted(
        [
            [round(float(a), 4), round(float(b), 4), int(p), round(float(v), 3)]
            for a, b, p, v, _ in events
        ]
    )
    json.dump({"notes": notes, "end_s": round(midi.get_end_time() + 1.0, 3)}, open(out, "w"))
    print(f"{out}: {len(notes)} notes, MIDI {min(n[2] for n in notes)}-{max(n[2] for n in notes)}")


if __name__ == "__main__":
    main()
