"""Built-in demo analyses built through the real fretting, tab, and music-theory modules."""

from . import theory
from .fretting import assign_positions
from .tabdata import build_tab
from .tabs import get_tuning, midi_name


def _build_practice_demo() -> dict:
    raw = [
        ("A3", 57, 0.0, 0.45),
        ("C4", 60, 0.5, 0.95),
        ("D4", 62, 1.0, 1.40),
        ("E4", 64, 1.5, 1.95),
        ("G4", 67, 2.0, 2.40),
        ("E4", 64, 2.5, 2.85),
        ("D4", 62, 3.0, 3.35),
        ("C4", 60, 3.5, 3.85),
        ("A3", 57, 4.0, 4.40),
        ("E3", 52, 4.5, 4.95),
        ("G3", 55, 5.0, 5.45),
        ("A3", 57, 5.5, 6.20),
    ]
    notes = [
        {"id": i, "name": name, "pitch_midi": midi, "start_s": s, "end_s": e, "confidence": 0.93}
        for i, (name, midi, s, e) in enumerate(raw)
    ]
    duration_s = 6.5
    tid, open_midi, max_fret = get_tuning("guitar", "standard")
    assign_positions(notes, open_midi, max_fret)
    tuning = {"id": tid, "names": [midi_name(m) for m in open_midi], "midi": open_midi}
    bpm = 120
    tab = build_tab(notes, "guitar", tuning, bpm, 0.0, "Demo A Minor Riff")
    out = {
        "kind": "practice",
        "filename": "demo_a_minor_riff.wav",
        "instrument": "guitar",
        "duration_s": duration_s,
        "notes": notes,
        "warnings": [],
        "tuning": tuning,
        "tempo": {"bpm": bpm, "fit_bpm": bpm},
        "processing_s": 0.05,
        "tab": tab,
    }
    out.update(theory.analyse(notes, duration_s=duration_s))
    return out


def _build_song_demo() -> dict:
    raw = [
        ("A3", 57, 0.0, 0.48),
        ("E4", 64, 0.5, 0.95),
        ("C4", 60, 1.0, 1.48),
        ("A3", 57, 1.5, 1.95),
        ("F3", 53, 2.0, 2.48),
        ("C4", 60, 2.5, 2.95),
        ("A3", 57, 3.0, 3.48),
        ("F3", 53, 3.5, 3.95),
        ("C4", 60, 4.0, 4.48),
        ("G4", 67, 4.5, 4.95),
        ("E4", 64, 5.0, 5.48),
        ("C4", 60, 5.5, 5.95),
        ("G3", 55, 6.0, 6.48),
        ("D4", 62, 6.5, 6.95),
        ("B3", 59, 7.0, 7.48),
        ("G3", 55, 7.5, 7.95),
    ]
    notes = [
        {"id": i, "name": name, "pitch_midi": midi, "start_s": s, "end_s": e, "confidence": 0.9}
        for i, (name, midi, s, e) in enumerate(raw)
    ]
    duration_s = 8.0
    tid, open_midi, max_fret = get_tuning("guitar", "standard")
    assign_positions(notes, open_midi, max_fret)
    tuning = {"id": tid, "names": [midi_name(m) for m in open_midi], "midi": open_midi}
    bpm = 120
    tab = build_tab(notes, "guitar", tuning, bpm, 0.0, "Demo Indie Progression")
    out = {
        "kind": "song",
        "filename": "demo_indie_rock_progression.mp3",
        "instrument": "guitar",
        "duration_s": duration_s,
        "notes": notes,
        "warnings": [],
        "tuning": tuning,
        "tempo": {"bpm": bpm, "fit_bpm": bpm, "stability": 0.94, "beats": 16},
        "processing_s": 0.08,
        "tab": tab,
        "song": {
            "title": "Demo Indie Progression (Am-F-C-G)",
            "artist": "Versic Built-in Demo",
            "album": "Agentic AI Showcase",
            "release_date": "2026",
            "genres": ["Indie Rock", "Guitar"],
            "identified_by": "demo",
            "education": {
                "song_summary": (
                    "Built-in demonstration track built around the classic i-bVI-bIII-bVII "
                    "(Am-F-C-G) progression in A minor at 120 BPM."
                ),
                "artist_summary": "Synthetic reference example bundled so evaluators can test the Versic agent immediately.",
                "tags": ["indie", "guitar", "a-minor"],
            },
        },
        "chords": {
            "timeline": [
                {"chord": "Am", "start_s": 0.0, "end_s": 2.0, "confidence": 0.94},
                {"chord": "F", "start_s": 2.0, "end_s": 4.0, "confidence": 0.91},
                {"chord": "C", "start_s": 4.0, "end_s": 6.0, "confidence": 0.93},
                {"chord": "G", "start_s": 6.0, "end_s": 8.0, "confidence": 0.92},
            ],
            "top_chords": [
                {"chord": "Am", "share": 0.25},
                {"chord": "F", "share": 0.25},
                {"chord": "C", "share": 0.25},
                {"chord": "G", "share": 0.25},
            ],
            "progression": "Am -> F -> C -> G",
            "roman_progression": "i - bVI - bIII - bVII",
        },
        "analytics": {
            "harmonic_ratio": 0.78,
            "percussive_ratio": 0.22,
            "brightness_hz": 1880,
            "dynamic_range_db": 11.4,
            "note_density": 2.0,
            "pitch_range": "F3 to G4",
            "energy_curve": [
                {"t_s": round(i + 0.5, 1), "energy": round(0.65 + 0.25 * ((i % 4) == 0), 3)}
                for i in range(8)
            ],
        },
    }
    out.update(theory.analyse(notes, duration_s=duration_s))
    return out


def build_demo_analyses() -> list[dict]:
    """Return built-in practice and song demo analyses ready for persistence."""
    return [_build_practice_demo(), _build_song_demo()]
