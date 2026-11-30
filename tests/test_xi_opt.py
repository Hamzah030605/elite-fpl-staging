"""Bench-aware lineup optimisation: the vectorised substitution rules must equal the scalar reference exactly."""

from __future__ import annotations

import numpy as np

from elitefpl.backtest.policy import realised_points
from elitefpl.experiments import xi_opt as X

ET = np.array([1, 1, 2, 2, 2, 2, 2, 3, 3, 3, 3, 3, 4, 4, 4])


def test_enumeration_has_550_legal_elevens():
    xis = X.enumerate_xis(ET)
    assert len(xis) == 550 and len(set(xis)) == 550
    for xi in xis:
        c = np.bincount(ET[list(xi)], minlength=5)
        assert c[1] == 1 and 3 <= c[2] <= 5 and 2 <= c[3] <= 5 and 1 <= c[4] <= 3


def test_vectorised_realised_points_equal_the_scalar_reference_in_random_scenarios():
    rng = np.random.default_rng(0)
    xis = X.enumerate_xis(ET)
    n = 300
    Y = rng.integers(-2, 14, size=(n, 15)).astype(float)
    P = rng.random((n, 15)) > 0.3
    Y = np.where(P, Y, 0.0)
    et = {i: int(ET[i]) for i in range(15)}
    for trial in range(60):
        xi = xis[int(rng.integers(len(xis)))]
        rest = [i for i in range(15) if i not in xi]
        gk = [i for i in rest if ET[i] == 1]
        out = [i for i in rest if ET[i] != 1]
        rng.shuffle(out)
        bench = (*gk, *out)
        cap, vice = (int(v) for v in rng.choice(list(xi), 2, replace=False))
        mult = 3 if trial % 5 == 0 else 2
        got = X.realised(Y, P, ET, xi, bench, cap, vice, mult)
        for s in range(0, n, 37):
            pts = {i: Y[s, i] for i in range(15)}
            mins = {i: 90 if P[s, i] else 0 for i in range(15)}
            want = realised_points(list(xi), list(bench), cap, vice, et, pts, mins, captain_multiplier=mult)
            assert abs(got[s] - want) < 1e-9, (trial, s, got[s], want)


def test_optimiser_orders_the_bench_by_reliability_not_just_expected_points():
    n = 1500
    rng = np.random.default_rng(1)
    xp = np.array([4, 3, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5], dtype=float)
    P = np.ones((n, 15), dtype=bool)
    P[:, 7] = rng.random(n) > 0.5  # a starter who is injured half the time
    Y = np.tile(xp, (n, 1)) + rng.normal(0, 0.5, (n, 15))
    # two candidate benched midfielders: higher expected points but never plays vs lower expected but always plays
    xp[10], xp[11] = 6.0, 3.0
    Y[:, 10], Y[:, 11] = 6.0, 3.0
    P[:, 10] = False
    Y = np.where(P, Y, 0.0)
    xi, bench, cap, vice, ev = X.optimise(Y, P, ET, xp)
    det = X.deterministic(xp, ET, X.enumerate_xis(ET))
    ev_det = X.realised(Y, P, ET, det[0], det[1], det[2], det[3]).mean()
    assert ev >= ev_det - 1e-9
    if 10 not in xi and 11 not in xi:
        assert bench.index(11) < bench.index(10)  # the reliable cover is ahead of the one who never plays
