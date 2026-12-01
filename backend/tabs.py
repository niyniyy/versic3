"""Instrument definitions and string/fret assignment for versic."""

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def midi_name(m: int) -> str:
    return f"{NOTE_NAMES[m % 12]}{m // 12 - 1}"


# MIDI numbers of the open strings, lowest string first.
TUNINGS = {
    "guitar": {
        "standard": [40, 45, 50, 55, 59, 64],  # E2 A2 D3 G3 B3 E4
        "dropd": [38, 45, 50, 55, 59, 64],     # D2 A2 D3 G3 B3 E4
        "halfdown": [39, 44, 49, 54, 58, 63],  # Eb tuning
    },
    "bass": {
        "standard": [28, 33, 38, 43],          # E1 A1 D2 G2
        "dropd": [26, 33, 38, 43],             # D1 A1 D2 G2
        "five": [23, 28, 33, 38, 43],          # B0 E1 A1 D2 G2
    },
}

MAX_FRET = {"guitar": 22, "bass": 20}

# Detection range per instrument (MIDI numbers).
NOTE_RANGE = {
    "keys": (36, 96),    # C2 .. C7
    "guitar": (40, 88),  # E2 .. E6
    "bass": (23, 67),    # B0 .. G4
}


def get_tuning(instrument: str, tuning_id: str):
    """Returns (resolved_id, midi list, max_fret) or None for instruments with no tab."""
    if instrument not in TUNINGS:
        return None
    options = TUNINGS[instrument]
    if tuning_id not in options:
        tuning_id = "standard"
    return tuning_id, options[tuning_id], MAX_FRET[instrument]


def _candidates(pitch: int, tuning: list, max_fret: int) -> list:
    out = []
    for s, open_midi in enumerate(tuning):
        fret = pitch - open_midi
        if 0 <= fret <= max_fret:
            out.append((s, fret))
    return out


def _position_cost(fret: int) -> float:
    # Gentle preference for low positions.
    return 0.05 * fret


def _move_cost(a: tuple, b: tuple) -> float:
    (sa, fa), (sb, fb) = a, b
    string_jump = 0.4 * abs(sa - sb)
    if fa == 0 or fb == 0:
        hand = 0.5  # an open string needs no hand shift, but is not free
    else:
        hand = float(abs(fa - fb))
    return hand + string_jump


def assign_frets(notes: list, tuning: list, max_fret: int):
    """Choose a string and fret for every note with a dynamic-programming search.

    Minimises hand movement and string jumping across the whole sequence.
    Notes that no string can play are given string=None, fret=None.
    Returns the number of unplayable notes.
    """
    playable = []
    unplayable = 0
    for n in notes:
        c = _candidates(n["pitch_midi"], tuning, max_fret)
        if c:
            playable.append((n, c))
        else:
            n["string"] = None
            n["fret"] = None
            unplayable += 1

    if not playable:
        return unplayable

    # cost[i][j] = best total cost ending with candidate j of playable note i
    cost = [[_position_cost(f) for (_, f) in playable[0][1]]]
    back = [[-1] * len(playable[0][1])]
    for i in range(1, len(playable)):
        row_cost, row_back = [], []
        for cand in playable[i][1]:
            best, arg = None, 0
            for k, prev in enumerate(playable[i - 1][1]):
                total = cost[i - 1][k] + _move_cost(prev, cand)
                if best is None or total < best:
                    best, arg = total, k
            row_cost.append(best + _position_cost(cand[1]))
            row_back.append(arg)
        cost.append(row_cost)
        back.append(row_back)

    j = min(range(len(cost[-1])), key=lambda x: cost[-1][x])
    for i in range(len(playable) - 1, -1, -1):
        s, f = playable[i][1][j]
        playable[i][0]["string"] = s
        playable[i][0]["fret"] = f
        j = back[i][j]
    return unplayable
