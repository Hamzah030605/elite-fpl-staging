"""Independent verification of the starting XI: exhaustive enumeration of every legal XI of the fifteen, written separately from the engine's formation search (itertools subsets and position counts,
no formation table), so a shared bug cannot hide in both. The engine's team sheet is chosen to be the best SUBSTITUTION-AWARE setup, so it may sit a little below the pure-points optimum; the check
therefore reports the gap in pure expected points and fails only when the gap is larger than ``TOLERANCE`` or the XI is illegal.
"""
from __future__ import annotations

import itertools

TOLERANCE = 1.0  # pure expected points the substitution-aware team sheet may give up for better automatic-substitution cover; larger gaps are reported as a failure


def _legal(counts: dict[int, int]) -> bool:
    return counts.get(1, 0) == 1 and 3 <= counts.get(2, 0) <= 5 and 2 <= counts.get(3, 0) <= 5 and 1 <= counts.get(4, 0) <= 3


def exhaustive_best(ids: list[int], vec, pos: dict, gk_captain: bool = False) -> tuple[float, tuple[int, ...], int, int]:
    """(value, xi, captain, subsets examined) for the best of all C(15, 11) subsets that form a legal XI; the captain's value counts twice.
    The engine never captains a goalkeeper (a simplification: the rules allow it, but a keeper almost never has the squad's highest expected points); ``gk_captain=True`` lifts that for the comparison."""
    best, n = (-1.0, (), -1), 0
    for comb in itertools.combinations(ids, 11):
        c = {}
        for i in comb:
            c[pos[i]] = c.get(pos[i], 0) + 1
        if not _legal(c):
            continue
        n += 1
        vals = [float(vec.get(i, 0.0)) for i in comb]
        eligible = [k for k in range(11) if gk_captain or pos[comb[k]] != 1]
        k_cap = max(eligible, key=lambda k: vals[k])
        cap = comb[k_cap]
        v = sum(vals) + vals[k_cap]
        if v > best[0] + 1e-12:
            best = (v, comb, cap)
    return best[0], best[1], best[2], n


def verify_xi(ids: list[int], xi: list[int], captain: int, vecs: dict, pos: dict, chip: str | None = None) -> dict:
    """Compare the published XI and captain with the exhaustive optimum under each engine in ``vecs``."""
    c = {}
    for i in xi:
        c[pos[i]] = c.get(pos[i], 0) + 1
    legal = _legal(c) and len(set(xi)) == 11 and set(xi) <= set(ids)
    out = {"legal": bool(legal), "engines": {}, "chip": chip}
    for eng, vec in vecs.items():
        if chip == "bb":  # every player scores: only the captain choice matters
            top = max((i for i in ids if pos[i] != 1), key=lambda i: float(vec.get(i, 0.0)))
            gap = float(vec.get(top, 0.0)) - float(vec.get(captain, 0.0))  # the captain's points count a second time
            out["engines"][eng] = {"best_captain": int(top), "captain_gap": round(gap, 4), "gap": round(gap, 4), "same_xi": True, "subsets": 0}
            continue
        v, best_xi, best_cap, n = exhaustive_best(ids, vec, pos)
        chosen = sum(float(vec.get(i, 0.0)) for i in xi) + float(vec.get(captain, 0.0))
        out["engines"][eng] = {"chosen": round(chosen, 4), "best": round(v, 4), "gap": round(v - chosen, 4), "same_xi": set(best_xi) == set(xi), "best_captain": int(best_cap), "subsets": n}
    gaps = [e["gap"] for e in out["engines"].values()]
    out["max_gap"] = max(gaps) if gaps else 0.0
    out["ok"] = bool(legal and out["max_gap"] <= TOLERANCE)
    return out
