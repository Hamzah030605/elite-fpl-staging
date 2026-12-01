"""Stage 2 candidate models in a form that can be fitted once on all earlier data and applied to a live gameweek.

The research scripts (``scripts/v2/exp_a_fixture_ridge.py``, ``exp_d_minutes.py``) fit the same models walk-forward; the feature
lists and hyper-parameters here are the ones frozen on development data (a test asserts they match the scripts).
"""

from __future__ import annotations

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from elitefpl.experiments.common import RIDGE_FEATURES

F0 = list(RIDGE_FEATURES)
FX = ["m_home", "m_lam_for", "m_lam_against", "m_p_cs", "m_own_att", "m_own_def", "m_opp_att", "m_opp_def", "x_lam_for", "x_lam_against", "x_p_cs"]
BASE = ["f_last5_min", "f_last3_min", "f_season_min", "f_prev_min", "f_n_matches", "element_type", "price", "lead", "c_xmins", "c_p60", "c_p_start_fx",
        "c_pts_app", "m_home", "eb_p60", "eb_papp", "eb_pstart", "h_last_min", "h_zero_run"]
SUSP = ["susp_red", "susp_yellow", "yc_to_ban", "h_rc_last", "h_yc_last", "h_yc", "h_red_age"]
LGB = dict(n_estimators=250, learning_rate=0.05, num_leaves=15, min_child_samples=100, subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=5.0,
           verbose=-1, random_state=0)
DSTACK = ["d_p0", "d_p1", "d_p2", "d_emin"]
A1_ALPHA, D4_ALPHA = 100.0, 100.0


def add_interactions(df: pd.DataFrame) -> pd.DataFrame:
    for c in ("lam_for", "lam_against", "p_cs"):
        df[f"x_{c}"] = df["nfix"] * df[f"m_{c}"]
    return df


class RidgePredictor:
    """Ridge (global or per position) fitted once; picklable, unlike the closures used by the walk-forward scripts."""

    def __init__(self, models: dict, features: list[str]):
        self.models, self.features = models, features

    def __call__(self, test: pd.DataFrame) -> np.ndarray:
        out = np.full(len(test), np.nan)
        for key, (med, pipe) in self.models.items():
            sel = np.ones(len(test), bool) if key == 0 else (test["element_type"] == key).to_numpy()
            if sel.any():
                out[sel] = pipe.predict(test.loc[sel, self.features].fillna(med).fillna(0))
        return out


def fit_ridge(train: pd.DataFrame, features: list[str], by_pos: bool, alpha: float) -> RidgePredictor:
    """Mirrors ``exp_a_fixture_ridge.fit_predict`` fitted once instead of walk-forward."""
    def one(tr):
        med = tr[features].median()
        pipe = make_pipeline(StandardScaler(), Ridge(alpha=alpha)).fit(tr[features].fillna(med).fillna(0), tr["actual"])
        return med, pipe

    models = {0: one(train)} if not by_pos else {et: one(train[train["element_type"] == et]) for et in (1, 2, 3, 4) if (train["element_type"] == et).sum() > 300}
    return RidgePredictor(models, features)


class MinutesPredictor:
    def __init__(self, model, median: pd.Series, features: list[str]):
        self.model, self.median, self.features = model, median, features

    def __call__(self, test: pd.DataFrame) -> np.ndarray:
        p = self.model.predict_proba(test[self.features].fillna(self.median).fillna(0))
        full = np.zeros((len(test), 3))
        full[:, self.model.classes_.astype(int)] = p
        return full


def fit_minutes_model(train: pd.DataFrame, features: list[str]) -> MinutesPredictor:
    """Three-class (absent / 1-59 / 60+) boosted model on single-fixture rows; callable returning n x 3 probabilities."""
    med = train[features].median()
    m = lgb.LGBMClassifier(objective="multiclass", **LGB).fit(train[features].fillna(med).fillna(0), train["y"])
    return MinutesPredictor(m, med, features)
