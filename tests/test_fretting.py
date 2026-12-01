from backend.fretting import assign_positions, group_by_onset

STD = [40, 45, 50, 55, 59, 64]


def n(t, midi, conf=0.9):
    return {"start_s": t, "pitch_midi": midi, "confidence": conf, "string": None, "fret": None}


def test_chord_uses_distinct_strings_and_correct_pitches():
    # open A minor chord: A2 E3 A3 C4 E4
    chord = [n(0, 45), n(0.01, 52), n(0.02, 57), n(0.0, 60), n(0.03, 64)]
    assert assign_positions(chord, STD, 22) == 0
    assert len({c["string"] for c in chord}) == 5
    assert all(STD[c["string"]] + c["fret"] == c["pitch_midi"] for c in chord)
    assert max(c["fret"] for c in chord) <= 2           # open position, not up the neck


def test_melody_stays_in_one_position():
    mel = [n(i * 0.3, m) for i, m in enumerate([57, 60, 62, 64, 62, 60, 57])]
    assign_positions(mel, STD, 22)
    assert max(m["fret"] for m in mel) <= 7


def test_impossible_chord_drops_weakest_note():
    # seven notes cannot fit on six strings
    chord = [n(0, 40 + 5 * i, conf=0.9 - 0.1 * i) for i in range(7) if 40 + 5 * i <= 84]
    chord = [n(0, p, c) for p, c in [(40, .9), (45, .8), (50, .7), (55, .6), (59, .5), (64, .4), (65, .1)]]
    left = assign_positions(chord, STD, 22)
    assert left >= 1
    assert chord[-1]["string"] is None                   # the weakest one was dropped


def test_out_of_range_note_is_unplaced():
    low = [n(0, 20)]
    assert assign_positions(low, STD, 22) == 1 and low[0]["string"] is None


def test_grouping_by_onset():
    g = group_by_onset([n(0, 40), n(0.03, 45), n(0.5, 50)])
    assert [len(x) for x in g] == [2, 1]
