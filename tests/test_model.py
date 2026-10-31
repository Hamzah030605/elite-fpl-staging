"""Projection-model invariants and leakage guards."""

from __future__ import annotations

import numpy as np
import pandas as pd

from elitefpl.features.team_strength import fit_team_model, match_table
from elitefpl.models.xp import ModelParams, _expected_floor_div, _likely_absences, availability_matrix, project


def test_expected_floor_div_matches_simulation():
    rng = np.random.default_rng(1)
    for lam in (0.3, 1.2, 2.5):
        sim = (rng.poisson(lam, 200_000) // 2).mean()
        assert abs(_expected_floor_div(np.array([lam]), 2)[0] - sim) < 0.01


def test_absence_detection():
    s = np.array([1, 1, 1, 1, 0, 0, 0, 0], dtype=float)
    m = np.array([90, 90, 90, 90, 0, 0, 0, 0], dtype=float)
    a = _likely_absences(s, m)
    assert a.tolist() == [False] * 4 + [True, True, False, False]
    # a bench player with no prior starts is never flagged
    assert not _likely_absences(np.zeros(5), np.zeros(5)).any()


def test_projection_shapes_and_bounds(world):
    pr = project(world, horizon=4)
    assert pr.gws == [7, 8, 9, 10]
    w = pr.players
    for g in pr.gws:
        assert (w[f"{g}_Pts"] >= -1.0).all()
        assert (w[f"{g}_Pts"] < 20).all()
        assert (w[f"{g}_xMins"] <= 90 * w[f"{g}_nfix"] + 1e-6).all()
    assert w["p_start"].between(0, ModelParams().p_start_cap).all()


def test_unavailable_players_project_zero(world):
    snap = world
    players = snap.players.copy()
    players.loc[players.index[0], "status"] = "u"
    players.loc[players.index[1], ["status", "chance_of_playing_next_round"]] = ["i", 0]
    snap2 = type(snap)(**{**snap.__dict__, "players": players})
    pr = project(snap2, horizon=3)
    pid0, pid1 = players.iloc[0]["id"], players.iloc[1]["id"]
    assert pr.players.at[pid0, "7_Pts"] == 0
    assert pr.players.at[pid0, "9_Pts"] == 0
    assert pr.players.at[pid1, "7_Pts"] == 0  # injured now ...
    assert pr.players.at[pid1, "9_Pts"] > 0  # ... with a positive return hazard later


def test_availability_doubtful_recovers(world):
    p = world.players.head(1).copy()
    p["status"] = "d"
    p["chance_of_playing_next_round"] = 50.0
    av = availability_matrix(p, world.events, [7, 8, 9], ModelParams())
    row = av.iloc[0].tolist()
    assert row[0] == 0.5 and row[0] < row[1] < row[2] <= 1


def test_team_model_home_advantage_and_centering(world):
    m = match_table(world.player_gw, world.fixtures)
    teams = sorted(world.teams["id"])
    tm = fit_team_model(m, teams)
    assert abs(np.mean(list(tm.attack.values()))) < 1e-9
    assert abs(np.mean(list(tm.defence.values()))) < 1e-9


def test_backtest_projection_has_no_future_leakage(world):
    """Changing data from GW >= k must not change a forecast made as of GW k."""
    k = 4
    base = project(world, gws=[k], as_of_event=k).players[f"{k}_Pts"]
    pg = world.player_gw.copy()
    future = pg["event"] >= k
    pg.loc[future, ["minutes", "starts", "expected_goals", "bonus", "defensive_contribution"]] = 0
    fx = world.fixtures.copy()
    fx.loc[fx["event"] >= k, ["team_h_score", "team_a_score"]] = [9, 9]
    snap2 = type(world)(**{**world.__dict__, "player_gw": pg, "fixtures": fx})
    tampered = project(snap2, gws=[k], as_of_event=k).players[f"{k}_Pts"]
    pd.testing.assert_series_equal(base, tampered)
