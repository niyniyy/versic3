from backend.transcribe import clean_events

RAW = [(0.0, 0.5, 57, 0.8, None), (0.5, 0.52, 60, 0.9, None), (1.0, 1.4, 62, 0.1, None),
       (1.5, 2.0, 30, 0.9, None), (0.0, 0.5, 52, 0.7, None)]


def test_filters_short_weak_and_out_of_range():
    assert [n["pitch_midi"] for n in clean_events(RAW)] == [52, 57]


def test_sorted_ids_and_fields():
    n = clean_events(RAW)
    assert [x["id"] for x in n] == [0, 1] and n[0]["confidence"] == 0.7
    assert set(n[0]) == {"start_s", "end_s", "pitch_midi", "confidence", "id", "name"}
