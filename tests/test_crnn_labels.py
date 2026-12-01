import numpy as np

from crnn.labels import (FPS, LOW, N_PITCH, decode_notes, estimate_lag, kept_notes, match_onsets,
                         notes_to_grids, shift_grid)

NOTES = [(0.5, 1.5, 40), (2.0, 2.6, 52), (2.0, 2.6, 57), (3.0, 3.3, 64)]


def test_grids_shape_and_values():
    n = int(4 * FPS)
    f, o = notes_to_grids(NOTES, n)
    assert f.shape == o.shape == (N_PITCH, n)
    a = int(round(0.5 * FPS))
    assert f[0, a] == 1 and f[0, a - 2] == 0 and o[0, a] == 1 and o[0, a + 1] == 1 and o[0, a + 5] == 0
    assert f[52 - LOW, int(round(2.3 * FPS))] == 1 and f[57 - LOW, int(round(2.3 * FPS))] == 1


def test_out_of_range_and_short_dropped():
    f, _ = notes_to_grids([(0, 1, 30), (0, 1, 95), (0, 0.01, 50)], 100)
    assert f.sum() == 0
    assert kept_notes([(0, 1, 30), (0, 1, 50), (0, 0.01, 50)]) == [(0.0, 1.0, 50)]


def test_decode_round_trip():
    n = int(4 * FPS)
    f, o = notes_to_grids(NOTES, n)
    got = decode_notes(f.astype(float), o.astype(float))
    pitches = sorted(g[2] for g in got)
    assert pitches == [40, 52, 57, 64]
    for s, e, p, c in got:
        ref = [x for x in NOTES if x[2] == p][0]
        assert abs(s - ref[0]) < 2 / FPS and abs(e - ref[1]) < 3 / FPS


def test_lag_estimate_and_shift():
    n = int(6 * FPS)
    f, o = notes_to_grids(NOTES, n)
    env = np.zeros(n)
    for s, _, _ in NOTES:
        env[int(round(s * FPS)) + 3] = 1.0          # audio is 3 frames later than the labels
    lag = estimate_lag(env, o)
    assert lag == 3
    sh = shift_grid(o, lag)
    assert sh[0, int(round(0.5 * FPS)) + 3] == 1
    assert shift_grid(o, -2).shape == o.shape


def test_match_onsets():
    ref = [(1.0, 2.0, 40), (2.0, 3.0, 45)]
    pred = [(1.02, 2.0, 40, 0.9), (2.2, 3.0, 45, 0.9), (5.0, 6.0, 50, 0.9)]
    m = match_onsets(ref, pred)
    assert m["tp"] == 1 and abs(m["precision"] - 1 / 3) < 1e-9 and m["recall"] == 0.5
