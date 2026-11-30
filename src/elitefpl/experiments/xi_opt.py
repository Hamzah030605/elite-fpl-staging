"""Bench-aware lineup optimisation (Experiment F).

Given a 15-man squad and joint scenarios of (points, played), choose the XI, bench order, captain and vice-captain that maximise
the *expected realised* points under the exact automatic-substitution rules, instead of the sum of expected points of the XI.

Search (exact evaluation, staged enumeration):
  1. all 550 legal XIs, default bench order and captains, a small scenario set  -> shortlist of 30
  2. for each shortlisted XI all 6 outfield bench orders (the spare goalkeeper is always first), larger scenario set -> 8 best
  3. for each of those, captain/vice-captain among the three best by scenario mean (6 ordered pairs)
Compared with the deterministic rule (XI maximising summed expected points plus the captain's, bench by expected points).
"""

from __future__ import annotations

import itertools

import numpy as np

MIN_POS = {1: 1, 2: 3, 3: 2, 4: 1}
MAX_POS = {1: 1, 2: 5, 3: 5, 4: 3}
MIN_ARR = np.array([0, 1, 3, 2, 1])


def enumerate_xis(et: np.ndarray) -> list[tuple[int, ...]]:
    """All legal starting elevens of a 15-man squad (550 for a 2/5/5/3 squad)."""
    gk, df, md, fw = (np.where(et == p)[0] for p in (1, 2, 3, 4))
    out = []
    for d, m, f in ((3, 4, 3), (3, 5, 2), (4, 3, 3), (4, 4, 2), (4, 5, 1), (5, 2, 3), (5, 3, 2), (5, 4, 1)):
        for g in gk:
            for a in itertools.combinations(df, d):
                for b in itertools.combinations(md, m):
                    for c in itertools.combinations(fw, f):
                        out.append((int(g), *map(int, a), *map(int, b), *map(int, c)))
    return out


def realised(Y: np.ndarray, P: np.ndarray, et: np.ndarray, xi, bench, cap: int, vice: int, mult: int = 2) -> np.ndarray:
    """Realised points of one decision in every scenario (rows of Y/P), with FPL's automatic substitutions and captain fall-back."""
    n = Y.shape[0]
    rows = np.arange(n)
    cur = np.tile(np.asarray(xi), (n, 1))
    cnt = np.zeros((n, 5), dtype=int)
    for p in (1, 2, 3, 4):
        cnt[:, p] = (et[cur] == p).sum(axis=1)
    for b in bench:
        pb = P[:, b]
        done = np.zeros(n, dtype=bool)
        eb = int(et[b])
        for slot in range(11):
            s = cur[:, slot]
            es = et[s]
            need = pb & ~P[rows, s] & ~done
            if not need.any():
                continue
            if eb == 1:
                legal = es == 1
            else:
                same = es == eb
                legal = (es != 1) & (same | ((cnt[rows, es] - 1 >= MIN_ARR[es]) & (cnt[:, eb] + 1 <= MAX_POS[eb])))
            do = need & legal
            if do.any():
                cnt[rows[do], es[do]] -= 1
                cnt[rows[do], eb] += 1
                cur[do, slot] = b
                done |= do
    total = Y[rows[:, None], cur].sum(axis=1)
    extra = np.where(P[:, cap], Y[:, cap], np.where(P[:, vice], Y[:, vice], 0.0))
    return total + (mult - 1) * extra


def deterministic(xp: np.ndarray, et: np.ndarray, xis: list[tuple[int, ...]]) -> tuple:
    """The rule the production optimiser effectively applies: best XI by summed xP plus the captain's, bench by xP."""
    best, arg = -1e9, None
    for xi in xis:
        v = xp[list(xi)].sum() + xp[list(xi)].max()
        if v > best:
            best, arg = v, xi
    order = sorted(arg, key=lambda i: -xp[i])
    rest = [i for i in range(len(xp)) if i not in arg]
    gk = [i for i in rest if et[i] == 1]
    out = sorted((i for i in rest if et[i] != 1), key=lambda i: -xp[i])
    return arg, (*gk, *out), order[0], order[1]


def optimise(Y: np.ndarray, P: np.ndarray, et: np.ndarray, xp: np.ndarray, xis: list[tuple[int, ...]] | None = None, n1: int = 600,
             shortlist: int = 30, keep: int = 8) -> tuple:
    """Returns (xi, bench, captain, vice, expected_points)."""
    xis = xis or enumerate_xis(et)
    s1 = slice(0, min(n1, len(Y)))
    gk_all = [i for i in range(15) if et[i] == 1]

    def default_bench(xi):
        rest = [i for i in range(15) if i not in xi]
        gk = [i for i in rest if et[i] == 1]
        return (*gk, *sorted((i for i in rest if et[i] != 1), key=lambda i: -xp[i]))

    def default_caps(xi):
        o = sorted(xi, key=lambda i: -xp[i])
        return o[0], o[1]

    scored = []
    for xi in xis:
        cap, vice = default_caps(xi)
        scored.append((realised(Y[s1], P[s1], et, xi, default_bench(xi), cap, vice).mean(), xi))
    scored.sort(key=lambda t: -t[0])
    cands = []
    for _, xi in scored[:shortlist]:
        rest = [i for i in range(15) if i not in xi]
        gk = [i for i in rest if et[i] == 1]
        outf = [i for i in rest if et[i] != 1]
        cap, vice = default_caps(xi)
        for perm in itertools.permutations(outf):
            bench = (*gk, *perm)
            cands.append((realised(Y, P, et, xi, bench, cap, vice).mean(), xi, bench))
    cands.sort(key=lambda t: -t[0])
    best = None
    for _, xi, bench in cands[:keep]:
        means = {i: Y[:, i].mean() for i in xi}
        top = sorted(xi, key=lambda i: -means[i])[:3]
        for cap, vice in itertools.permutations(top, 2):
            v = realised(Y, P, et, xi, bench, cap, vice).mean()
            if best is None or v > best[0]:
                best = (v, xi, bench, cap, vice)
    del gk_all
    return best[1], best[2], best[3], best[4], best[0]
