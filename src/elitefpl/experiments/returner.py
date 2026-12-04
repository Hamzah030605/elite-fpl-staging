"""Stage 5, Experiment I (D5): features that describe a player's *return from a layoff*, manager rotation, positional competition and rest.

D4's history features carry only the *current* zero-minute run (``h_zero_run``); once a player has played one match after a layoff, the layoff is invisible to it and he looks like a long-time
regular with a depressed season average. Measured in Stage 4 (S4.6): predicted start probability 0.50 against 0.68 realised for exactly those players. Here the layoff is made visible.

All features use matches strictly before gameweek k (``event < k``), exactly like every other feature in the frame.
Per player (sequence of team matches ordered by kickoff, prefix = matches before k):
  r_block_len     length of the trailing run of appearances (0 if the last match was a zero-minute one) = matches played since returning
  r_gap_before    length of the zero-minute run immediately before that block (the layoff just ended); 0 when there is no block or no gap
  r_start_pre_gap share of starts in the four matches before the layoff (was he a starter before it?)
  r_last_start    started the last match
  r_min_last2     mean minutes of the last two matches
  r_sub_streak    consecutive trailing substitute appearances (played, not started)
  r_recent5_start starts in the last five matches / matches available
Per team and origin: r_team_rot3 = mean number of changes to the starting eleven over the last three matches (manager selection tendency).
Per player: r_comp_ahead = number of same-club, same-position players with a clearly higher shrunk start rate (competition for the place).
Per team and target gameweek: r_rest = days since the club's previous league fixture (capped at 14) (fixture congestion).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

LAYOFF = ["r_block_len", "r_gap_before", "r_start_pre_gap", "r_last_start", "r_min_last2", "r_sub_streak", "r_recent5_start"]
TEAM = ["r_team_rot3", "r_rest"]
COMP = ["r_comp_ahead"]
ALL = LAYOFF + TEAM + COMP


def _prefix_features(m: np.ndarray, s: np.ndarray) -> list[float]:
    n = len(m)
    if n == 0:
        return [np.nan] * len(LAYOFF)
    i = n - 1
    while i >= 0 and m[i] > 0:
        i -= 1
    block = n - 1 - i
    gap, pre = 0, np.nan
    if block > 0:
        j = i
        while j >= 0 and m[j] == 0:
            gap += 1
            j -= 1
        if gap > 0 and j >= 0:
            pre = float(s[max(0, j - 3): j + 1].mean())
    sub = 0
    k = n - 1
    while k >= 0 and m[k] > 0 and s[k] == 0:
        sub += 1
        k -= 1
    return [float(block), float(gap), pre, float(s[n - 1]), float(m[max(0, n - 2):n].mean()), float(sub), float(s[max(0, n - 5):n].mean())]


def layoff_features(matches: pd.DataFrame, origins: list[int]) -> pd.DataFrame:
    """One row per (player, k) for every k in ``origins``. ``matches``: player_id, event, kickoff_time, minutes, starts."""
    g = matches.sort_values(["player_id", "kickoff_time"])
    rows = []
    for pid, d in g.groupby("player_id"):
        ev, m, s = d["event"].to_numpy(), d["minutes"].to_numpy(float), (d["starts"].to_numpy() > 0).astype(float)
        for k in origins:
            n = int(np.searchsorted(ev, k, side="left"))  # matches with event < k (events are non-decreasing in kickoff order)
            rows.append([pid, k, *_prefix_features(m[:n], s[:n])])
    return pd.DataFrame(rows, columns=["player_id", "k", *LAYOFF])


def team_rotation(matches: pd.DataFrame, origins: list[int]) -> pd.DataFrame:
    """Mean change of the starting eleven over the last three team matches before k. ``matches``: needs team_id, fixture, kickoff_time, event, player_id, starts."""
    st = matches[matches["starts"] > 0].groupby(["team_id", "fixture", "event", "kickoff_time"])["player_id"].apply(frozenset).reset_index().sort_values(["team_id", "kickoff_time"])
    out = []
    for tid, d in st.groupby("team_id"):
        sets, ev = d["player_id"].tolist(), d["event"].to_numpy()
        rot = [np.nan] + [11 - len(sets[i] & sets[i - 1]) for i in range(1, len(sets))]
        for k in origins:
            n = int(np.searchsorted(ev, k, side="left"))
            window = [r for r in rot[max(0, n - 3):n] if r == r]
            out.append((tid, k, float(np.mean(window)) if window else np.nan))
    return pd.DataFrame(out, columns=["team", "k", "r_team_rot3"])


def rest_days(fixtures: pd.DataFrame) -> pd.DataFrame:
    """Per (team, event): days since the club's previous league fixture before the first fixture of that gameweek (cap 14)."""
    f = fixtures.dropna(subset=["kickoff_time"])
    long = pd.concat([f.assign(team=f["team_h"])[["team", "event", "kickoff_time"]], f.assign(team=f["team_a"])[["team", "event", "kickoff_time"]]]).sort_values(["team", "kickoff_time"])
    long["prev"] = long.groupby("team")["kickoff_time"].shift()
    long["r_rest"] = ((long["kickoff_time"] - long["prev"]).dt.total_seconds() / 86400).clip(upper=14)
    return long.groupby(["team", "event"], as_index=False)["r_rest"].first().rename(columns={"event": "t"})


def add_competition(df: pd.DataFrame, margin: float = 0.05) -> pd.DataFrame:
    """Number of same-club, same-position players whose shrunk start rate (``eb_pstart``) exceeds the player's by more than ``margin``."""
    one = df.drop_duplicates(["season", "k", "player_id"])[["season", "k", "player_id", "team", "element_type", "eb_pstart"]]
    res = []
    for _, g in one.groupby(["season", "k", "team", "element_type"]):
        v = g["eb_pstart"].to_numpy()
        ahead = (v[None, :] > v[:, None] + margin).sum(axis=1)
        res.append(pd.DataFrame({"season": g["season"].to_numpy(), "k": g["k"].to_numpy(), "player_id": g["player_id"].to_numpy(), "r_comp_ahead": ahead.astype(float)}))
    return df.merge(pd.concat(res), on=["season", "k", "player_id"], how="left")


def add_features(df: pd.DataFrame, seasons_data: dict) -> pd.DataFrame:
    """Join every D5 feature onto the Stage 2 frame (which already carries ``team``, ``eb_pstart`` etc.). ``seasons_data``: season -> (matches, fixtures) with matches having team_id."""
    parts_l, parts_t, parts_r = [], [], []
    for season, (matches, fixtures) in seasons_data.items():
        origins = sorted(df.loc[df["season"] == season, "k"].unique().tolist())
        lf = layoff_features(matches, origins)
        lf["season"] = season
        parts_l.append(lf)
        tr = team_rotation(matches, origins)
        tr["season"] = season
        parts_t.append(tr)
        rd = rest_days(fixtures)
        rd["season"] = season
        parts_r.append(rd)
    out = df.merge(pd.concat(parts_l), on=["season", "k", "player_id"], how="left")
    out = out.merge(pd.concat(parts_t), on=["season", "k", "team"], how="left")
    out = out.merge(pd.concat(parts_r), on=["season", "t", "team"], how="left")
    return add_competition(out)
