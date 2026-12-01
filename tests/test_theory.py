from backend.theory import analyse, chroma_from_notes, estimate_key, identify_scale, pitch_class_weights


def seq(pitches, dur=0.4, conf=0.9):
    return [{"pitch_midi": p, "start_s": i * 0.5, "end_s": i * 0.5 + dur, "confidence": conf}
            for i, p in enumerate(pitches)]


A_MINOR_PENT = seq([57, 60, 62, 64, 62, 60, 57, 55, 57, 60, 64, 67, 64, 60, 57, 52])
C_MAJOR = seq([60, 62, 64, 65, 67, 69, 71, 72, 67, 64, 60, 60, 64, 67])


def test_a_minor_riff():
    w = pitch_class_weights(A_MINOR_PENT)
    key = estimate_key(w)
    assert (key["tonic"], key["mode"]) == ("A", "minor")
    scale = identify_scale(w, key)
    assert scale["name"] == "A minor pentatonic"
    assert set(scale["pitch_classes"]) == {"A", "C", "D", "E", "G"}
    assert scale["coverage"] > 0.99 and scale["unused"] == []


def test_c_major_melody():
    w = pitch_class_weights(C_MAJOR)
    key = estimate_key(w)
    assert (key["tonic"], key["mode"]) == ("C", "major")
    assert identify_scale(w, key)["name"] == "C major"


def test_weights_sum_to_one_and_empty_is_safe():
    assert abs(pitch_class_weights(A_MINOR_PENT).sum() - 1) < 1e-9
    assert estimate_key(pitch_class_weights([])) is None
    assert identify_scale(pitch_class_weights([]), None) is None


def test_scale_tonic_always_equals_key_tonic():
    w = pitch_class_weights(A_MINOR_PENT)
    key = estimate_key(w)
    assert identify_scale(w, key)["tonic"] == key["tonic"]


def test_chroma_shape_and_range():
    c = chroma_from_notes(A_MINOR_PENT, 8.0, frames=40)
    assert c["frames"] == 40 and len(c["data"]) == 40 and all(len(r) == 12 for r in c["data"])
    assert max(max(r) for r in c["data"]) == 1.0


def test_analyse_without_audio_uses_notes_chroma():
    out = analyse(A_MINOR_PENT, duration_s=8.0)
    assert out["key"]["tonic"] == "A" and len(out["pitch_classes"]) == 12
    assert out["pitch_classes"][9]["in_scale"] is True      # A
    assert out["pitch_classes"][1]["in_scale"] is False     # C#
