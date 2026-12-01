"""Basic Pitch wrapper. Model loads once; raw note events are cleaned before use."""

MIN_NOTE_S = 0.06
MIN_CONF = 0.25
GUITAR_MIN_MIDI, GUITAR_MAX_MIDI = 40, 88     # E2 .. E6


def clean_events(note_events, min_len=MIN_NOTE_S, min_conf=MIN_CONF, lo=GUITAR_MIN_MIDI, hi=GUITAR_MAX_MIDI) -> list:
    """note_events: (start, end, pitch_midi, amplitude, pitch_bends) tuples -> sorted note dicts."""
    notes = []
    for ev in note_events:
        start, end, pitch, amp = float(ev[0]), float(ev[1]), int(ev[2]), float(ev[3])
        if end - start < min_len or amp < min_conf or not (lo <= pitch <= hi):
            continue
        notes.append({"start_s": round(start, 3), "end_s": round(end, 3),
                      "pitch_midi": pitch, "confidence": round(amp, 3)})
    notes.sort(key=lambda n: (n["start_s"], n["pitch_midi"]))
    from .tabs import midi_name
    for i, n in enumerate(notes):
        n["id"] = i
        n["name"] = midi_name(n["pitch_midi"])
    return notes


def transcribe(path: str, onset_threshold: float = 0.5, frame_threshold: float = 0.3) -> list:
    """Run Basic Pitch on an audio file. Needs Python 3.11 and `pip install basic-pitch`."""
    from basic_pitch.inference import predict   # imported lazily so the rest of the app starts without it

    _, _, note_events = predict(
        path,
        onset_threshold=onset_threshold,
        frame_threshold=frame_threshold,
        minimum_frequency=75,      # a little under E2 (82 Hz)
        maximum_frequency=1400,    # a little over E6 (1319 Hz)
    )
    return clean_events(note_events)
