"""Backtest mechanics: FPL auto-sub scoring and point-in-time snapshots."""

from __future__ import annotations

import pandas as pd
import pytest

from elitefpl.backtest.history import VAASTAV_DIR, SeasonData
from elitefpl.backtest.policy import realised_points

ET = {1: 1, 2: 2, 3: 2, 4: 2, 5: 2, 6: 3, 7: 3, 8: 3, 9: 3, 10: 4, 11: 4,  # XI: 1 GK, 4 DEF, 4 MID, 2 FWD
      12: 1, 13: 2, 14: 3, 15: 4}  # bench: GK, DEF, MID, FWD
XI = list(range(1, 12))
BENCH = [12, 13, 14, 15]


def test_captain_doubles_and_vice_takes_over():
    pts = {p: 2 for p in ET}
    mins = {p: 90 for p in ET}
    pts[10] = 10
    assert realised_points(XI, BENCH, 10, 6, ET, pts, mins) == 10 * 2 + 10 + 10  # ten on 2, captain 10 doubled
    mins[10] = 0  # captain did not play -> vice (6) doubled, FWD 10 auto-subbed by first eligible bench player
    pts[10] = 0
    total = realised_points(XI, BENCH, 10, 6, ET, pts, mins)
    assert total == 10 * 2 + 2 + 2  # 10 starters + sub (2) + vice bonus (2)


def test_goalkeeper_only_replaced_by_goalkeeper():
    pts = {p: 3 for p in ET}
    mins = {p: 90 for p in ET}
    mins[1] = 0
    pts[1] = 0
    pts[12] = 7
    assert realised_points(XI, BENCH, 10, 6, ET, pts, mins) == 7 + 10 * 3 + 3


def test_formation_respected_in_autosubs():
    # 3-5-2 with a DEF missing: the DEF bench player must come on, not the earlier MID.
    et = {1: 1, 2: 2, 3: 2, 4: 2, 5: 3, 6: 3, 7: 3, 8: 3, 9: 3, 10: 4, 11: 4, 12: 1, 13: 3, 14: 2, 15: 4}
    xi = list(range(1, 12))
    bench = [12, 13, 14, 15]
    pts = {p: 1 for p in et}
    mins = {p: 90 for p in et}
    mins[2] = 0
    pts[2] = 0
    pts[13], pts[14] = 50, 5
    # MID 13 would leave only 2 DEF -> illegal; DEF 14 comes on
    assert realised_points(xi, bench, 5, 6, et, pts, mins) == 10 * 1 + 5 + 1


@pytest.mark.skipif(not (VAASTAV_DIR / "2024-25" / "merged_gw.csv").exists(), reason="archive not downloaded")
def test_historical_snapshot_is_point_in_time():
    sd = SeasonData("2024-25")
    snap = sd.snapshot(10)
    assert snap.player_gw["event"].max() == 9
    assert not snap.fixtures.loc[snap.fixtures["event"] >= 10, "finished"].any()
    assert snap.prev_season == "2023/24"
    # prices are the GW-10 listing, not end-of-season values
    g10 = sd.gw[sd.gw["event"] == 10].drop_duplicates("player_id").set_index("player_id")["value"]
    p = snap.players.set_index("id")["now_cost"]
    common = g10.index.intersection(p.index)
    assert (p.loc[common] == g10.loc[common]).mean() > 0.99


@pytest.mark.skipif(not (VAASTAV_DIR / "2025-26" / "merged_gw.csv").exists(), reason="archive not downloaded")
def test_historical_scoring_reconstruction_2025_26():
    """The scoring constants used in backtests reproduce every archived player-match total."""
    from elitefpl.backtest.history import season_scoring

    g = SeasonData("2025-26").gw
    sc = season_scoring("2025-26")
    pos = g["element_type"].map({1: "GKP", 2: "DEF", 3: "MID", 4: "FWD"})
    pts = (
        (g["minutes"] >= 60) * sc["long_play"] + ((g["minutes"] > 0) & (g["minutes"] < 60)) * sc["short_play"]
        + g["goals_scored"] * pos.map(sc["goals_scored"]) + g["assists"] * sc["assists"]
        + (g["minutes"] >= 60) * g["clean_sheets"] * pos.map(sc["clean_sheets"])
        + pos.map(sc["goals_conceded"]) * (g["goals_conceded"] // 2) + (pos == "GKP") * (g["saves"] // 3)
        + 5 * g["penalties_saved"] - 2 * g["penalties_missed"] - g["yellow_cards"] - 3 * g["red_cards"]
        - 2 * g["own_goals"] + g["bonus"]
        + pos.map(sc["defensive_contribution"]) * (((pos == "DEF") & (g["defensive_contribution"] >= 10))
                                                  | (pos.isin(["MID", "FWD"]) & (g["defensive_contribution"] >= 12)))
    )
    assert (pd.Series(pts) == g["total_points"]).mean() == 1.0
