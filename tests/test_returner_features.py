"""D5 feature construction (Stage 5): the layoff is visible after the return, nothing from gameweek k or later leaks in."""

from __future__ import annotations

import numpy as np
import pandas as pd

from elitefpl.experiments import returner as R


def matches(mins, starts, pid=1, team=7):
    n = len(mins)
    return pd.DataFrame({"player_id": pid, "event": np.arange(1, n + 1), "kickoff_time": pd.date_range("2026-08-15", periods=n, freq="7D", tz="UTC"), "minutes": mins,
                         "starts": starts, "team_id": team, "fixture": np.arange(1, n + 1)})


def feats(m, k):
    return R.layoff_features(m, [k]).iloc[0]


def test_just_returned_after_a_layoff_is_visible():
    # four starts, four missed matches, one appearance (as a substitute) in match 9
    m = matches([90, 90, 90, 90, 0, 0, 0, 0, 25], [1, 1, 1, 1, 0, 0, 0, 0, 0])
    f = feats(m, 10)
    assert f.r_block_len == 1 and f.r_gap_before == 4 and f.r_start_pre_gap == 1.0 and f.r_last_start == 0 and f.r_sub_streak == 1 and f.r_min_last2 == 12.5


def test_after_two_more_matches_block_grows_and_gap_is_remembered():
    m = matches([90, 90, 90, 90, 0, 0, 0, 0, 25, 70, 90], [1, 1, 1, 1, 0, 0, 0, 0, 0, 1, 1])
    f = feats(m, 12)
    assert f.r_block_len == 3 and f.r_gap_before == 4 and f.r_last_start == 1 and f.r_sub_streak == 0


def test_still_absent_has_no_block():
    m = matches([90, 90, 0, 0], [1, 1, 0, 0])
    f = feats(m, 5)
    assert f.r_block_len == 0 and f.r_gap_before == 0


def test_no_leakage_from_the_origin_gameweek():
    m = matches([90, 90, 90, 90, 90, 0], [1, 1, 1, 1, 1, 0])
    a = feats(m, 6)  # sees matches 1-5 only
    m2 = m.copy()
    m2.loc[m2["event"] >= 6, "minutes"] = 90
    b = feats(m2, 6)
    assert a.tolist() == b.tolist() or (np.isnan(a) == np.isnan(b)).all() and np.allclose(a.fillna(-1).to_numpy(), b.fillna(-1).to_numpy())


def test_team_rotation_counts_changes_in_the_eleven():
    rows = []
    teams = [set(range(1, 12)), set(range(1, 12)), set(range(1, 11)) | {12}, set(range(3, 14))]
    for i, s in enumerate(teams):
        for p in s:
            rows.append({"player_id": p, "event": i + 1, "kickoff_time": pd.Timestamp("2026-08-15", tz="UTC") + pd.Timedelta(days=7 * i), "starts": 1, "team_id": 7, "fixture": i + 1})
    t = R.team_rotation(pd.DataFrame(rows), [5]).iloc[0]
    assert t.r_team_rot3 == np.mean([0, 1, 2 + 0])  # changes: 0 (2 vs 1), 1 (3 vs 2: one player out), then 3 vs 4: {3..13} vs {1..10,12}: overlap {3..10,12} = 9 -> 2


def test_rest_days_capped_and_double_gameweek_uses_first_fixture():
    fx = pd.DataFrame({"event": [1, 2, 3], "kickoff_time": pd.to_datetime(["2026-08-15", "2026-08-18", "2026-09-10"], utc=True), "team_h": [1, 1, 1], "team_a": [2, 3, 4]})
    r = R.rest_days(fx).query("team == 1").set_index("t")["r_rest"]
    assert round(r[2], 1) == 3.0 and r[3] == 14.0
