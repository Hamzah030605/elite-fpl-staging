"""Learned form model (ridge) and the production ensemble.

Back-test evidence (2023/24-2025/26 walk-forward, 38,556 player-GWs): a 50/50
blend of the structural engine and a ridge regression on rolling form features
beats either component alone in every season on RMSE, Spearman and the realised
points of the model's top-20 picks. The structural half carries fixtures,
availability and rule mechanics (e.g. defensive contributions); the ridge half
carries persistent outcome signal (finishing, bonus, set-piece roles).
"""

from __future__ import annotations

import logging
import pickle

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.features.team_form import player_fixture_form, team_form
from elitefpl.features.team_strength import match_table
from elitefpl.models.xp import SEASON_PREV, Projection

log = logging.getLogger(__name__)
MODEL_DIR = config.PROCESSED_DIR / "models"
RIDGE_PATH = MODEL_DIR / "ridge_form.pkl"
RIDGE_FEATURES = ["f_last5_pts", "f_last5_min", "f_last3_min", "f_last5_xgi", "f_last5_bonus", "f_season_ppm",
                  "f_season_min", "f_ppg_shrunk", "price", "nfix"]
# Team form (own club and opponent): last-5 xG for/against, goals for/against, points, league position.
FORM_FEATURES = [f"{p}_{c}" for p in ("tf", "of") for c in ("xgf5", "xga5", "gf5", "ga5", "pts5", "position")]
# Team-form features improved accuracy slightly but not decisions in the policy simulation (2/8 and 3/8 paths
# better) -> kept available for experiments, not deployed.
DEPLOYED_FEATURES = RIDGE_FEATURES
BLEND_WEIGHT_STRUCTURAL = 0.5


def form_features(player_gw: pd.DataFrame, past: pd.DataFrame, prev_season: str = SEASON_PREV) -> pd.DataFrame:
    """Identical definition to ``backtest.engine.rolling_features`` but from any snapshot."""
    g = player_gw.sort_values(["player_id", "kickoff_time"])
    grp = g.groupby("player_id")
    last5 = grp.tail(5).groupby("player_id")
    last3 = grp.tail(3).groupby("player_id")
    f = pd.DataFrame({
        "f_last5_pts": last5["total_points"].mean(),
        "f_last5_min": last5["minutes"].mean(),
        "f_last3_min": last3["minutes"].sum(),
        "f_last5_xgi": last5["expected_goals"].mean() + last5["expected_assists"].mean(),
        "f_last5_bonus": last5["bonus"].mean(),
        "f_season_ppm": grp["total_points"].mean(),
        "f_season_min": grp["minutes"].mean(),
        "f_n_matches": grp.size(),
    })
    prev = past[past["season_name"] == prev_season].set_index("player_id") if not past.empty else pd.DataFrame()
    prev_ppm = (prev["total_points"] / 38).reindex(f.index) if "total_points" in prev else pd.Series(np.nan, f.index)
    n = f["f_n_matches"]
    prior = prev_ppm.fillna(f["f_season_ppm"].median())
    f["f_ppg_shrunk"] = (f["f_season_ppm"] * n + prior * 4) / (n + 4)
    return f


def train_ridge(backtest_frame: pd.DataFrame, alpha: float = 10.0, features: list[str] | None = None):
    from sklearn.linear_model import Ridge
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    features = features or [f for f in DEPLOYED_FEATURES if f in backtest_frame.columns]
    medians = backtest_frame[features].median()
    X = backtest_frame[features].fillna(medians)
    model = make_pipeline(StandardScaler(), Ridge(alpha=alpha)).fit(X, backtest_frame["actual"])
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    meta = {"model": model, "features": features, "medians": medians.to_dict(), "n_rows": int(len(X)),
            "seasons": sorted(backtest_frame["season"].unique().tolist())}
    RIDGE_PATH.write_bytes(pickle.dumps(meta))
    log.info("ridge trained on %d rows (%s)", len(X), meta["seasons"])
    return meta


def fit_form_model(rows: pd.DataFrame, alpha: float = 10.0, features: list[str] | None = None) -> dict:
    """In-memory form model (nothing saved) - used for point-in-time season simulations."""
    from sklearn.linear_model import Ridge
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    features = features or DEPLOYED_FEATURES
    medians = rows[features].median()
    model = make_pipeline(StandardScaler(), Ridge(alpha=alpha)).fit(rows[features].fillna(medians), rows["actual"])
    return {"model": model, "features": features, "medians": medians.to_dict(), "n_rows": int(len(rows)),
            "seasons": sorted(rows["season"].unique().tolist())}


def load_ridge(build_if_missing: bool = True):
    """Load the trained form model; on a fresh machine/CI, rebuild it from the walk-forward backtest
    (downloads the MIT-licensed archive, ~1-2 minutes) rather than silently dropping to one model."""
    if RIDGE_PATH.exists():
        return pickle.loads(RIDGE_PATH.read_bytes())
    bt = config.PROCESSED_DIR / "backtest" / "forecasts_all.parquet"
    if not bt.exists() and build_if_missing:
        from elitefpl.backtest.engine import main as backtest_main

        log.warning("no trained form model found - running the backtest to build it (one-off, ~1-2 min)")
        backtest_main()
    if not bt.exists():
        return None
    return train_ridge(pd.read_parquet(bt))


def apply_ensemble(proj: Projection, snapshot, w_struct: float = BLEND_WEIGHT_STRUCTURAL, meta: dict | None = None) -> Projection:
    """Blend structural xP with ridge form xP for every GW. Ridge output is scaled by the structural
    model's availability for that GW (it has no injury knowledge) and set to 0 for blank GWs.
    ``meta`` lets backtests pass a form model trained only on earlier seasons."""
    meta = meta or load_ridge()
    if meta is None:
        log.warning("no ridge model available - using structural projections only")
        proj.players["model"] = "structural"
        return proj
    model = meta["model"]
    features = meta.get("features", RIDGE_FEATURES)
    medians = pd.Series(meta.get("medians", {}), dtype=float)
    w = proj.players
    feats = form_features(snapshot.player_gw, snapshot.player_past, getattr(snapshot, "prev_season", SEASON_PREV))
    feats = feats.reindex(w.index)
    avail = proj.detail.groupby(["player_id", "event"])["avail"].mean()
    uses_form = any(f.startswith(("tf_", "of_")) for f in features)
    tform = (player_fixture_form(proj.detail, team_form(match_table(snapshot.player_gw, snapshot.fixtures), proj.gws[0]))
             if uses_form else pd.DataFrame(index=pd.MultiIndex.from_arrays([[], []], names=["player_id", "event"])))
    for g in proj.gws:
        X = feats.copy()
        X["price"] = w["price"]
        X["nfix"] = w[f"{g}_nfix"]
        if g in tform.index.get_level_values(1):
            fg = tform.xs(g, level="event").reindex(w.index)
            for c in fg.columns:
                X[c] = fg[c]
        for c in features:
            if c not in X:
                X[c] = np.nan
        Xf = X[features].fillna(medians.reindex(features)).fillna(0)
        pred = np.clip(model.predict(Xf), 0, None)
        av = avail.xs(g, level="event").reindex(w.index).fillna(0.0) if g in avail.index.get_level_values(1) else 0.0
        ridge = pd.Series(pred, index=w.index) * av * (w[f"{g}_nfix"] > 0)
        # Players with no history this season: rely on the structural prior only.
        ridge = ridge.where(feats["f_n_matches"].notna(), w[f"{g}_Pts"])
        w[f"{g}_Pts_struct"] = w[f"{g}_Pts"]
        w[f"{g}_Pts_ridge"] = ridge
        w[f"{g}_Pts"] = w_struct * w[f"{g}_Pts"] + (1 - w_struct) * ridge
    w["total_Pts"] = w[[f"{g}_Pts" for g in proj.gws]].sum(axis=1)
    w["model"] = f"ensemble({w_struct:.2f} structural + {1 - w_struct:.2f} ridge)"
    proj.players = w
    return proj
