"""Reproducible naive baselines, built only from point-in-time columns of the walk-forward forecast archive.

naive_ppg      season-to-date points per club match x fixtures this week (no shrinkage, no fixtures awareness)
shrunk_ppg     the same, shrunk towards last season's rate (pseudo-count 4)            [column 'ppg' in the archive]
recent_ppg     mean of the last five club matches x fixtures this week                 [column 'last5']
fixture_ppg    shrunk_ppg x (fixture strength)^beta; attackers use the team-model attack multiplier, goalkeepers and
               defenders the inverse of the defence multiplier; beta is chosen per group by *nested* walk-forward
Every baseline uses information available before the deadline; none uses the structural or ridge forecasts.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from elitefpl.evaluation.nested import add_time, nested_select

BETAS = (0.0, 0.25, 0.5, 0.75, 1.0)


def fixture_multiplier(df: pd.DataFrame) -> pd.Series:
    n = df["nfix"].clip(lower=1)
    att = (df["c_att_mult"] / n).fillna(1.0).clip(0.3, 2.2)
    dfn = (df["c_def_mult"] / n).fillna(1.0).clip(0.3, 2.2)
    return pd.Series(np.where(df["element_type"] >= 3, att, 1.0 / dfn), index=df.index)


def add_baselines(fc: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    df = add_time(fc)
    df["naive_ppg"] = df["f_season_ppm"] * df["nfix"]
    df["shrunk_ppg"] = df["ppg"]
    df["recent_ppg"] = df["last5"]
    df["_m"] = fixture_multiplier(df)
    df["_grp"] = np.where(df["element_type"] >= 3, "attackers", "keepers_defenders")
    pred, log = nested_select(df, list(BETAS), lambda d, b: (d["shrunk_ppg"] * d["_m"] ** b).to_numpy(), group="_grp")
    df["fixture_ppg"] = pred
    return df.drop(columns=["_m", "_grp"]), log
