"""Bookmaker-odds conversion, team-name mapping and team-form features."""

from __future__ import annotations

import pandas as pd
import pytest

from elitefpl.data.odds import _score_probs, implied_lambdas, team_mapping
from elitefpl.features.team_form import FORM_COLS, player_fixture_form, team_form
from elitefpl.features.team_strength import match_table
from elitefpl.models.xp import ModelParams, project


def test_implied_lambdas_reproduce_market_probabilities():
    lh, la = implied_lambdas(0.58, 0.22, 0.20, 0.62)
    assert lh > la > 0
    h, d, a, o = _score_probs(lh, la)
    assert abs(h - 0.58) < 0.03 and abs(a - 0.20) < 0.03 and abs(o - 0.62) < 0.03


def test_team_mapping_aliases_and_fuzzy():
    teams = pd.DataFrame({"id": [1, 2, 3, 4], "name": ["Man Utd", "Spurs", "Hull City", "Arsenal"],
                          "short_name": ["MUN", "TOT", "HUL", "ARS"]})
    m = team_mapping(["Man United", "Tottenham", "Hull", "Arsenal"], teams)
    assert m == {"Man United": 1, "Tottenham": 2, "Hull": 3, "Arsenal": 4}
    with pytest.raises(ValueError):
        team_mapping(["Real Madrid"], teams)


def test_team_form_point_in_time(world):
    m = match_table(world.player_gw, world.fixtures)
    f = team_form(m, as_of_event=5)
    assert list(f.columns) == FORM_COLS
    assert sorted(f["position"].tolist()) == list(range(1, len(f) + 1))
    assert f["pts5"].between(0, 3).all()
    # only matches before GW5 are used
    later = team_form(m[m["event"] < 5], as_of_event=99)
    pd.testing.assert_frame_equal(f.sort_index(), later.sort_index())


def test_player_fixture_form_joins_own_and_opponent(world):
    pr = project(world, horizon=2)
    f = team_form(match_table(world.player_gw, world.fixtures), 7)
    pf = player_fixture_form(pr.detail, f)
    assert {"tf_xgf5", "of_position"} <= set(pf.columns)
    assert len(pf) == pr.detail.groupby(["player_id", "event"]).ngroups


def test_market_blend_moves_team_rates_only_where_odds_exist(world):
    fx = world.fixtures
    target = fx[fx["event"] == 7].iloc[0]
    market = pd.DataFrame({"fixture": [target["id"]], "lam_home": [3.0], "lam_away": [0.2]})
    base = project(world, horizon=2)
    mk = project(world, horizon=2, market=market, params=ModelParams(market_weight=1.0))
    d0 = base.detail.drop_duplicates(["fixture", "team"]).set_index(["fixture", "team"])
    d1 = mk.detail.drop_duplicates(["fixture", "team"]).set_index(["fixture", "team"])
    assert d1.loc[(target["id"], target["team_h"]), "lam_for"] == pytest.approx(3.0)
    other = d0.index[d0.index.get_level_values(0) != target["id"]]
    pd.testing.assert_series_equal(d0.loc[other, "lam_for"], d1.loc[other, "lam_for"])
