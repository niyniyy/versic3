from experiments.metrics import note_to_midi, pair_notes, score_clip


def test_note_names():
    assert note_to_midi("E2") == 40 and note_to_midi("40") == 40
    assert note_to_midi("F#3") == 54 and note_to_midi("Bb2") == 46 and note_to_midi("C4") == 60


def pred(t, m, s=None, f=None):
    return {"start_s": t, "pitch_midi": m, "string": s, "fret": f}


def ref(t, m, s=None, f=None):
    return {"start": t, "pitch": m, "string": s, "fret": f}


def test_perfect_and_one_wrong():
    r = [ref(0.0, 40, 0, 0), ref(1.0, 45, 1, 0), ref(2.0, 50, 2, 0)]
    p = [pred(0.01, 40, 0, 0), pred(1.0, 45, 0, 5), pred(2.0, 51, 2, 1)]
    s = score_clip(r, p)
    assert s["tp"] == 2 and s["recall"] == 2 / 3
    assert s["tab_judged"] == 2 and s["tab_right"] == 1   # right pitch, wrong position on one
    assert 0 < s["onset_err_ms"] < 10


def test_late_note_fails_strict_but_passes_pitch_check():
    s = score_clip([ref(0.0, 40)], [pred(0.08, 40)])
    assert s["tp"] == 0 and s["pitch_acc"] == 1.0


def test_each_prediction_used_once():
    assert pair_notes([ref(0.0, 40), ref(0.01, 40)], [pred(0.0, 40)]) == [(0, 0)]
