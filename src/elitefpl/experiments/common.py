"""Shared infrastructure for the Stage 2 experiments: data, controls, splits, walk-forward fitting, holdout discipline.

Controls
  ensemble     0.5 * structural + 0.5 * ridge  -- the production forecast, rebuilt here from the same walk-forward recipe as
               ``backtest.engine.add_learned_models`` (verified identical to the Stage 1 archive on the three seasons it covers)
  naive_ppg, shrunk_ppg, recent_ppg, fixture_ppg  -- the Stage 1 baselines (no model, no look-ahead)

Splits (by the *forecast* gameweek k)
  development  2023-24 (all), 2024-25 (all), 2025-26 k <= 19    -- model selection and hyper-parameters are chosen here only
  holdout      2025-26 k >= 20 and 2026-27 k >= 3               -- touched once per finalist; every touch is written to a registry
Models are always *fitted* walk-forward on rows whose target gameweek precedes the first forecast gameweek of the block being
predicted, in the holdout as much as in development (that is what a live model can do); hyper-parameters are frozen before
the holdout is read.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from elitefpl import config
from elitefpl.evaluation.baselines import add_baselines
from elitefpl.evaluation.nested import add_time, outer_blocks

RIDGE_FEATURES = ["f_last5_pts", "f_last5_min", "f_last3_min", "f_last5_xgi", "f_last5_bonus", "f_season_ppm", "f_season_min", "f_ppg_shrunk",
                  "price", "nfix"]
FRAME = config.PROCESSED_DIR / "v2" / "stage2_frame.parquet"
CTRL = config.PROCESSED_DIR / "v2" / "stage2_frame_controls.parquet"
REGISTRY = Path(config.PROJECT_ROOT, "docs", "v2", "holdout_registry.json")
MODEL_COLS = ["structural", "ridge", "ensemble", "naive_ppg", "shrunk_ppg", "recent_ppg", "fixture_ppg"]


def holdout_mask(df: pd.DataFrame) -> pd.Series:
    return ((df["season"] == "2025-26") & (df["k"] >= 20)) | (df["season"] == "2026-27")


def dev_mask(df: pd.DataFrame) -> pd.Series:
    return ~holdout_mask(df)


def walk_forward(df: pd.DataFrame, fit_predict: Callable[[pd.DataFrame, pd.DataFrame], np.ndarray], block: int = 5, min_train: int = 5000,
                 rows: pd.Series | None = None) -> pd.Series:
    """Predictions for every row whose block has >= ``min_train`` earlier-target training rows (NaN elsewhere).
    ``rows`` optionally restricts which rows are predicted (training always uses every earlier-target row)."""
    df = add_time(df)
    out = pd.Series(np.nan, index=df.index)
    for _, test_idx, train_idx in outer_blocks(df, block):
        if len(train_idx) < min_train:
            continue
        te = df.loc[test_idx] if rows is None else df.loc[test_idx][rows.loc[test_idx]]
        if len(te) == 0:
            continue
        out.loc[te.index] = fit_predict(df.loc[train_idx], te)
    return out


def ridge_fit_predict(features: list[str], alpha: float = 10.0, target: str = "actual") -> Callable:
    def fp(train: pd.DataFrame, test: pd.DataFrame) -> np.ndarray:
        med = train[features].median()
        pipe = make_pipeline(StandardScaler(), Ridge(alpha=alpha)).fit(train[features].fillna(med).fillna(0), train[target])
        return pipe.predict(test[features].fillna(med).fillna(0))
    return fp


def build_controls(frame: pd.DataFrame) -> pd.DataFrame:
    df = add_time(frame.reset_index(drop=True))
    df["lead"] = df["t"] - df["k"]
    # the control ridge fills missing features with 0 (as in the engine), unlike the median fill used by the experiments
    df["ridge"] = walk_forward(df, lambda tr, te: make_pipeline(StandardScaler(), Ridge(alpha=10.0)).fit(
        tr[RIDGE_FEATURES].fillna(0), tr["actual"]).predict(te[RIDGE_FEATURES].fillna(0)))
    df["ensemble"] = 0.5 * df["structural"] + 0.5 * df["ridge"]
    df, _ = add_baselines(df)
    return df


def load(refresh: bool = False) -> pd.DataFrame:
    """The Stage 2 frame with controls (cached; the cache is rebuilt if the frame is newer)."""
    if CTRL.exists() and not refresh and CTRL.stat().st_mtime >= FRAME.stat().st_mtime:
        return pd.read_parquet(CTRL)
    df = build_controls(pd.read_parquet(FRAME))
    df.to_parquet(CTRL)
    return df


# ------------------------------------------------------------------------------------------------ holdout registry
def config_hash(cfg: dict) -> str:
    return hashlib.sha256(json.dumps(cfg, sort_keys=True, default=str).encode()).hexdigest()[:16]


def register_holdout_use(experiment: str, finalist: str, cfg: dict, allow_repeat: bool = False, note: str | None = None) -> dict:
    """Record that the holdout is about to be read for ``finalist`` under ``cfg``; a second read of the same configuration is refused."""
    reg = json.loads(REGISTRY.read_text()) if REGISTRY.exists() else []
    h = config_hash(cfg)
    prior = [r for r in reg if r["experiment"] == experiment and r["finalist"] == finalist and r["config_hash"] == h]
    if prior and not allow_repeat:
        raise PermissionError(f"holdout already evaluated for {experiment}/{finalist} with this configuration ({prior[0]['at']}); "
                              "freeze a new configuration on development data first")
    entry = {"experiment": experiment, "finalist": finalist, "config_hash": h, "config": cfg, "at": datetime.now(UTC).isoformat(), "repeat": bool(prior), **({"note": note} if note else {})}
    reg.append(entry)
    REGISTRY.write_text(json.dumps(reg, indent=2, default=str))
    return entry
