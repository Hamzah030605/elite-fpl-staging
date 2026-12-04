"""Stage 5 information world: non-anticipative, common random numbers, calibrated to its forecast means."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from scipy.stats import poisson

from elitefpl.experiments import mc_calibration as MC
from elitefpl.experiments import sim_world as SW


class FakeMarginals:
    """Integer pmf on the project's support whose mean is the requested one (Poisson-shaped)."""

    def pmf_played(self, et, x):
        base = np.clip(np.asarray(x, float), 0.05, None)
        pmf = np.zeros((len(x), len(MC.SUPPORT)))
        for v in range(0, 30):
            pmf[:, v - MC.LO] = poisson.pmf(v, base)
        return pmf / pmf.sum(axis=1, keepdims=True)


def fc(n=60, k=10, T=4):
    rows = []
    for t in range(k, k + T + 3):
        for p in range(1, n + 1):
            rows.append({"player_id": p, "t": t, "ensemble": 2.0 + (p % 7) * 0.5, "c_xmins": 70.0, "element_type": 1 + p % 4})
    return pd.DataFrame(rows)


def world(seed=0, T=4):
    return SW.World(fc(T=T), 10, T, SW.WorldParams(), seed, FakeMarginals())


def test_policy_beliefs_use_only_announcements_up_to_now():
    w1, w2 = world(1), world(1)
    w2.ann[2:] = ~w2.ann[2:]  # change every announcement of weeks 2 and 3 (the future at i = 0 and 1)
    for u in range(0, 4):
        assert np.allclose(w1.p_fit(0, u), w2.p_fit(0, u))  # at the deadline of week 0 nothing about weeks >= 2 may enter
    assert not np.allclose(w1.p_fit(2, 2), w2.p_fit(2, 2))  # but week 2's own announcement does, once it is made


def test_common_random_numbers_identical_across_policies():
    a, b = world(5), world(5)
    assert np.array_equal(a.ann, b.ann) and np.array_equal(a.surp, b.surp) and np.array_equal(a.u, b.u)
    assert a.outcome(0)[0] == b.outcome(0)[0]
    assert not np.array_equal(world(6).u, a.u)


def test_belief_returns_to_stationary_and_announced_out_players_are_not_expected_to_play():
    w = world(2)
    out = np.where(w.ann[0])[0]
    fit = np.where(~w.ann[0])[0]
    if len(out):
        assert w.p_fit(0, 0)[out].max() == 0.0  # announced out now: expected 0
        assert w.p_fit(0, 1)[out].max() < w.p_fit(0, 1)[fit].min()  # still less likely to be fit next week
    far = w.p_fit(0, 30)
    assert abs(far.mean() - (1 - w.params.stationary) * (1 - w.params.surprise)) < 1e-9 or far.std() < 1e-6


def test_simulated_points_match_the_forecast_means():
    n = 400
    f = fc(n=n)
    tot = np.zeros(n)
    for s in range(300):
        w = SW.World(f, 10, 4, SW.WorldParams(), s, FakeMarginals())
        pts, _ = w.outcome(0)
        tot += np.array([pts[i] for i in w.ids])
    mean_sim = tot / 300
    target = f[f["t"] == 10].set_index("player_id")["ensemble"].reindex(np.arange(1, n + 1)).to_numpy()
    assert abs(mean_sim.mean() / target.mean() - 1) < 0.05  # unconditional mean of simulated points equals the forecast mean (availability included)


def test_announced_out_players_score_nothing_and_do_not_play():
    w = world(3)
    pts, mins = w.outcome(0)
    out = w.ids[w.ann[0] | w.surp[0]]
    assert all(pts[int(p)] == 0 and mins[int(p)] == 0 for p in out)


def test_world_parameters():
    p = SW.WorldParams()
    assert 0.02 < p.stationary < 0.03 and 0.04 < p.p_out < 0.055
    with pytest.raises(AttributeError):
        p.h = 0.5  # frozen


def test_new_draws_do_not_change_existing_scenarios():
    """u_rev is drawn after everything else: scenarios generated before Stage 5's value-of-waiting extension are unchanged."""
    import numpy as np

    w = world(7)
    rng = np.random.default_rng(7)
    P = len(w.ids)
    ann0 = rng.random(P) < w.params.stationary
    assert np.array_equal(w.ann[0], ann0)


def test_early_information_is_a_subset_of_late_information_and_nested_in_q():
    w = world(4)
    lo, hi = w.projection_early(0, 3, pd.Series(1.0, index=w.ids), 0.2), w.projection_early(0, 3, pd.Series(1.0, index=w.ids), 0.9)
    full = w.projection(0, 3, pd.Series(1.0, index=w.ids))
    g = lo.gws[0]
    # a player known to be out has zero expected points whenever his absence is public; with q = 0.9 at least as many announced absences are public as with q = 0.2
    assert (hi.players[f"{g}_Pts"] == 0).sum() >= (lo.players[f"{g}_Pts"] == 0).sum()
    assert (full.players[f"{g}_Pts"] == 0).sum() >= (hi.players[f"{g}_Pts"] == 0).sum()
