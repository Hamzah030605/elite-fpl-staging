"""Enriched point-in-time forecast frame for Stage 2 experiments.

Same construction and leakage rules as ``backtest.engine.forecast_season`` (everything strictly before the deadline of
gameweek k), plus the fixture/team fields the new experiments need: home share, own/opponent attack and defence strengths
from the team model fitted at k, mean expected goals for/against and clean-sheet probability per fixture, cumulative
yellow/red cards, and the realised minutes/starts of the target gameweek (labels only, never features).
One row per (player, forecast gameweek k, target gameweek t). Targets beyond the last finished gameweek are dropped.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from elitefpl.backtest.engine import rolling_features
from elitefpl.backtest.history import SeasonData
from elitefpl.features.team_form import player_fixture_form, team_form
from elitefpl.features.team_strength import match_table
from elitefpl.models.xp import project

COMP = ["pts_app", "pts_goals", "pts_assists", "pts_cs", "pts_gc", "pts_saves", "pts_bonus", "pts_dc", "pts_cards", "xmins", "p_start_fx",
        "p60", "xg", "xa", "p_cs", "lam_for", "lam_against", "att_mult", "def_mult"]


def forecast_season_v2(season: str, start_gw: int = 3, horizon: int = 5) -> pd.DataFrame:
    sd = SeasonData(season)
    g = sd.gw
    last = int(g["event"].max())
    act = sd.actual_points().set_index(["player_id", "event"])
    labels = {"pts": act["points"], "min": act["minutes"], "starts": g.groupby(["player_id", "event"])["starts"].sum() if "starts" in g else pd.Series(dtype=float),
              "yc": g.groupby(["player_id", "event"])[["yellow_cards", "red_cards"]].sum()}
    rows = []
    for k in range(start_gw, last + 1):
        snap = sd.snapshot(k)
        gws = [t for t in range(k, min(k + horizon, last + 1))]
        pr = project(snap, gws=gws, as_of_event=k)
        rows.append(build_rows(snap, pr, rolling_features(sd, k), season, k, gws, labels))
    return pd.concat(rows, ignore_index=True)


def build_rows(snap, pr, feats: pd.DataFrame, season: str, k: int, gws: list[int], labels: dict | None = None) -> pd.DataFrame:
    """Rows (player x target gameweek) for forecast gameweek k from a snapshot and its projection. ``labels`` supplies realised
    outcomes for historical frames; for a live gameweek it is None and the label columns are NaN."""
    det = pr.detail.copy()
    tm = pr.team_model
    det["own_att"] = det["team"].map(tm.attack)
    det["own_def"] = det["team"].map(tm.defence)
    det["opp_att"] = det["opp"].map(tm.attack)
    det["opp_def"] = det["opp"].map(tm.defence)
    det["home"] = det["is_home"].astype(float)
    form = player_fixture_form(pr.detail, team_form(match_table(snap.player_gw, snap.fixtures), k))
    pool = feats.index[feats["last3_min"] > 0]
    comp = det.groupby(["player_id", "event"])[COMP].sum()
    mean = det.groupby(["player_id", "event"])[["own_att", "own_def", "opp_att", "opp_def", "home", "lam_for", "lam_against", "p_cs"]].mean().add_prefix("m_")
    team = det.groupby(["player_id", "event"])[["team", "opp"]].first()
    nfix = det.groupby(["player_id", "event"]).size().rename("nfix")
    pgk = snap.player_gw
    cum = pgk.groupby("player_id")[["yellow_cards", "red_cards"]].sum().add_prefix("cum_")
    last_red = pgk.sort_values("kickoff_time").groupby("player_id").tail(1).set_index("player_id")["red_cards"].rename("red_last_match")
    players = snap.players.set_index("id")
    out = []
    for t in gws:
        w = pr.players
        sub = pd.DataFrame(index=pool.intersection(w.index))
        sub["structural"] = w.loc[sub.index, f"{t}_Pts"]
        if t in form.index.get_level_values(1):
            fm = form.xs(t, level="event").reindex(sub.index)
            for c in fm.columns:
                sub[c] = fm[c]
        for df_, pref in ((comp, "c_"), (mean, ""), (team, "")):
            if t in df_.index.get_level_values(1):
                x = df_.xs(t, level="event").reindex(sub.index)
                for c in x.columns:
                    sub[pref + c] = x[c]
        sub["nfix"] = nfix.xs(t, level="event").reindex(sub.index).fillna(0) if t in nfix.index.get_level_values(1) else 0
        sub["last5"] = feats.loc[sub.index, "last5_pts"] * sub["nfix"]
        sub["ppg"] = feats.loc[sub.index, "ppg_shrunk"] * sub["nfix"]
        for c in feats.columns:
            sub[f"f_{c}"] = feats.loc[sub.index, c]
        sub = sub.join(cum).join(last_red)
        sub["price"] = players.loc[sub.index, "price"]
        sub["element_type"] = players.loc[sub.index, "element_type"]
        sub["selected"] = players.loc[sub.index, "selected_by_percent"]
        if labels is not None:
            sub["actual"] = [labels["pts"].get((p, t), 0.0) for p in sub.index]
            sub["actual_minutes"] = [labels["min"].get((p, t), 0.0) for p in sub.index]
            sub["actual_starts"] = [labels["starts"].get((p, t), 0.0) for p in sub.index] if len(labels["starts"]) else np.nan
            sub["actual_yellow"] = [labels["yc"]["yellow_cards"].get((p, t), 0.0) for p in sub.index]
        else:
            for c in ("actual", "actual_minutes", "actual_starts", "actual_yellow"):
                sub[c] = np.nan
        sub["season"], sub["k"], sub["t"] = season, k, t
        out.append(sub.reset_index(names="player_id"))
    return pd.concat(out, ignore_index=True)
