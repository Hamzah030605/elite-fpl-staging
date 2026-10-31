"""Explicit short-term team form and league position, point-in-time.

For every club, using only matches before ``as_of_event``:
last-N averages of xG for/against, goals for/against and points, plus the
league position from the table at that moment (points, goal difference, goals).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

FORM_COLS = ["xgf5", "xga5", "gf5", "ga5", "pts5", "position"]


def team_form(matches: pd.DataFrame, as_of_event: int, n: int = 5) -> pd.DataFrame:
    if matches is None or matches.empty or "event" not in matches.columns:  # e.g. before GW1
        return pd.DataFrame(columns=FORM_COLS)
    m = matches[(matches["event"] < as_of_event) & matches["goals_for"].notna()].sort_values("kickoff_time").copy()
    if m.empty:
        return pd.DataFrame(columns=FORM_COLS)
    m["pts"] = np.select([m["goals_for"] > m["goals_against"], m["goals_for"] == m["goals_against"]], [3, 1], 0)
    m["xg_for"] = m["xg_for"].fillna(m["goals_for"])
    m["xg_against"] = m["xg_against"].fillna(m["goals_against"])
    last = m.groupby("team").tail(n).groupby("team")
    f = pd.DataFrame({
        "xgf5": last["xg_for"].mean(), "xga5": last["xg_against"].mean(),
        "gf5": last["goals_for"].mean(), "ga5": last["goals_against"].mean(), "pts5": last["pts"].mean(),
    })
    table = m.groupby("team").agg(pts=("pts", "sum"), gf=("goals_for", "sum"), ga=("goals_against", "sum"))
    table["gd"] = table["gf"] - table["ga"]
    table = table.sort_values(["pts", "gd", "gf"], ascending=False)
    table["position"] = np.arange(1, len(table) + 1)
    f["position"] = table["position"]
    return f[FORM_COLS]


def player_fixture_form(detail: pd.DataFrame, form: pd.DataFrame) -> pd.DataFrame:
    """Per (player, event): own-club form and the mean form of that GW's opponent(s)."""
    d = detail[["player_id", "event", "team", "opp"]].copy()
    own = form.add_prefix("tf_")
    opp = form.add_prefix("of_")
    d = d.join(own, on="team").join(opp, on="opp")
    cols = [c for c in d.columns if c.startswith(("tf_", "of_"))]
    return d.groupby(["player_id", "event"])[cols].mean()
