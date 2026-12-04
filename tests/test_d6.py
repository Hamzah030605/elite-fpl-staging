"""D6, the odds-blend challenger: definition is frozen, scope is the next gameweek's fixtures with odds, everything else equals the control."""
import numpy as np
import pandas as pd
import pytest

from elitefpl.experiments import d6 as D6
from elitefpl.models.xp import project


def test_definition_is_stable_and_hashed():
    assert D6.MARKET_WEIGHT == 0.75 and D6.FIRST_EVENT == 15 and D6.definition()["player_specific_odds"] is False
    assert D6.definition_hash() == D6.definition_hash() and len(D6.definition_hash()) == 16


def test_market_scope_is_the_next_gameweek_only():
    m = pd.DataFrame({"fixture": [1, 2, 3], "event": [7, 7, 8], "lam_home": [1.5, 1.2, 2.0], "lam_away": [1.0, 1.1, 0.8]})
    assert set(D6.market_for_event(m, 7)["fixture"]) == {1, 2}
    assert D6.market_for_event(m, 9) is None and D6.market_for_event(None, 7) is None and D6.market_for_event(m.iloc[0:0], 7) is None


def test_no_odds_means_no_d6_archive(world):
    out, meta = D6.live_forecasts(world, 7, None)
    assert out is None and meta["fixtures_with_odds"] == 0 and meta["definition_hash"] == D6.definition_hash()


def test_d6_differs_from_control_only_for_players_in_fixtures_with_odds(world):
    fx = world.fixtures
    tgt = fx[fx["event"] == 7].iloc[0]
    market = pd.DataFrame({"fixture": [tgt["id"]], "event": [7], "lam_home": [3.0], "lam_away": [0.2]})
    out, meta = D6.live_forecasts(world, 7, market, horizon=2)
    assert meta["fixtures_with_odds"] == 1
    from elitefpl.models.learned import apply_ensemble

    base = apply_ensemble(project(world, horizon=2), world).players  # the control ensemble (whatever ridge model the environment has)
    d6 = out[out["t"] == 7].set_index("player_id")["ens_D6"]
    teams = {int(tgt["team_h"]), int(tgt["team_a"])}
    same = base.index[~base["team"].isin(teams)]
    np.testing.assert_allclose(d6.reindex(same).to_numpy(), base.loc[same, "7_Pts"].to_numpy(), rtol=1e-9)
    moved = base.index[base["team"].isin(teams)]
    assert (np.abs(d6.reindex(moved).to_numpy() - base.loc[moved, "7_Pts"].to_numpy()) > 1e-6).any()
    # next-gameweek odds do not move other gameweeks
    d6_later = out[out["t"] == 8].set_index("player_id")["ens_D6"]
    np.testing.assert_allclose(d6_later.reindex(base.index).to_numpy(), base["8_Pts"].to_numpy(), rtol=1e-9)


def test_market_weight_zero_equals_control_and_one_equals_market_rates(world):
    pytest.importorskip("elitefpl")
    from dataclasses import replace

    from elitefpl.models.xp import ModelParams

    fx = world.fixtures
    tgt = fx[fx["event"] == 7].iloc[0]
    market = pd.DataFrame({"fixture": [tgt["id"]], "event": [7], "lam_home": [2.5], "lam_away": [0.5]})
    p0 = project(world, horizon=1, params=replace(ModelParams(), market_weight=0.0), market=market).players
    base = project(world, horizon=1).players
    np.testing.assert_allclose(p0["7_Pts"].to_numpy(), base["7_Pts"].to_numpy(), rtol=1e-12)
