"""Chord-aware string and fret assignment.

Notes that start together (a chord or double stop) must sit on different strings
and within a hand-sized span. Groups are then chained with dynamic programming so
the hand moves as little as possible between them.
"""

from itertools import product  # noqa: F401  (kept for readers experimenting with options)

GROUP_WINDOW_S = 0.05   # notes starting within 50 ms count as one chord
MAX_SPAN = 4            # widest comfortable stretch in frets (open strings excluded)
BEST_OPTIONS = 40       # options kept per group


def group_by_onset(notes: list, window: float = GROUP_WINDOW_S) -> list:
    groups, current = [], []
    for n in sorted(notes, key=lambda n: n["start_s"]):
        if current and n["start_s"] - current[0]["start_s"] > window:
            groups.append(current)
            current = []
        current.append(n)
    if current:
        groups.append(current)
    return groups


def _candidates(pitch: int, tuning: list, max_fret: int) -> list:
    return [(s, pitch - o) for s, o in enumerate(tuning) if 0 <= pitch - o <= max_fret]


def _fret_cost(fret: int) -> float:
    return 0.05 * fret


def _span_cost(option: list) -> float:
    frets = [f for _, f in option if f > 0]
    if len(frets) < 2:
        return 0.0
    span = max(frets) - min(frets)
    return 0.0 if span <= MAX_SPAN else 3.0 * (span - MAX_SPAN)


def _center(option: list) -> float:
    frets = [f for _, f in option if f > 0]
    return sum(frets) / len(frets) if frets else 0.0


def _options(cands_per_note: list) -> list:
    """All assignments with one distinct string per note, best 'inside' cost first."""
    out = []

    def walk(i, used, chosen):
        if i == len(cands_per_note):
            out.append(list(chosen))
            return
        for s, f in cands_per_note[i]:
            if s not in used:
                used.add(s)
                chosen.append((s, f))
                walk(i + 1, used, chosen)
                chosen.pop()
                used.discard(s)

    walk(0, set(), [])
    out.sort(key=lambda o: _span_cost(o) + sum(_fret_cost(f) for _, f in o))
    return out[:BEST_OPTIONS]


def _move_cost(prev: list, cur: list) -> float:
    pf, cf = _center(prev), _center(cur)
    hand = 0.5 if (pf == 0 or cf == 0) else abs(pf - cf)
    ps = sum(s for s, _ in prev) / len(prev)
    cs = sum(s for s, _ in cur) / len(cur)
    return hand + 0.3 * abs(ps - cs)


def assign_positions(notes: list, tuning: list, max_fret: int) -> int:
    """Sets note['string'] and note['fret'] on every playable note. Returns how many notes got none.

    If a chord cannot fit on distinct strings, its weakest notes are dropped until it can.
    """
    unplaced = 0
    groups = []
    for g in group_by_onset(notes):
        playable = []
        for n in g:
            if _candidates(n["pitch_midi"], tuning, max_fret):
                playable.append(n)
            else:
                n["string"] = n["fret"] = None
                unplaced += 1
        playable.sort(key=lambda n: n.get("confidence", 0), reverse=True)
        while playable:
            cands = [_candidates(n["pitch_midi"], tuning, max_fret) for n in playable]
            opts = _options(cands)
            if opts:
                break
            dropped = playable.pop()          # weakest note
            dropped["string"] = dropped["fret"] = None
            unplaced += 1
        if not playable:
            continue
        groups.append((playable, opts))

    if not groups:
        return unplaced

    cost = [[_span_cost(o) + sum(_fret_cost(f) for _, f in o) for o in groups[0][1]]]
    back = [[-1] * len(groups[0][1])]
    for gi in range(1, len(groups)):
        row, brow = [], []
        for o in groups[gi][1]:
            best, arg = None, 0
            for k, po in enumerate(groups[gi - 1][1]):
                t = cost[gi - 1][k] + _move_cost(po, o)
                if best is None or t < best:
                    best, arg = t, k
            row.append(best + _span_cost(o) + sum(_fret_cost(f) for _, f in o))
            brow.append(arg)
        cost.append(row)
        back.append(brow)

    j = min(range(len(cost[-1])), key=lambda x: cost[-1][x])
    for gi in range(len(groups) - 1, -1, -1):
        notes_g, opts = groups[gi]
        for n, (s, f) in zip(notes_g, opts[j]):
            n["string"], n["fret"] = s, f
        j = back[gi][j]
    return unplaced
