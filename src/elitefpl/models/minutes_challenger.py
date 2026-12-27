"""Minutes challenger M1 (shadow only): a calibrated probability that a player STARTS, from the structural model's own start probability plus as-of recent-minutes features.

Why it exists: the structural start probability is capped at 0.95 and over-confident for regulars (three seasons: predicted 0.945, started 0.829) and under-uses recent starts and absences. M1 is a
standardised logistic regression on the model's logit probability, the player's recent minutes (last 5 and last 3 matches, season, previous season), a recent-absence flag, a few-matches flag, position,
price and ownership. It is trained once on the 2023-24..2025-26 walk-forward backtest (every feature known before the deadline) and FROZEN: a retrain is a new version, never in place.
It never changes a forecast, a recommendation or a ledger; the live run only records its probabilities beside the model's and scores them after each gameweek.
"""
from __future__ import annotations

import hashlib
import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd

VERSION = "M1-minutes-v1"
FEATURES = ["logit_p", "last5_min", "last3_min", "season_min", "prev_min", "recent_absence", "few_matches", "is_gk", "is_def", "is_fwd", "price", "own"]


def design(d: pd.DataFrame) -> np.ndarray:
    """Feature matrix from columns: p_start (model start probability), f_last5_min, f_last3_min (sum of last three matches), f_season_min, f_prev_min, f_n_matches, element_type, price, selected (percent)."""
    p = d["p_start"].clip(1e-3, 1 - 1e-3)
    return np.column_stack([np.log(p / (1 - p)), d["f_last5_min"].fillna(60) / 90, d["f_last3_min"].fillna(180) / 270, d["f_season_min"].fillna(45) / 90, d["f_prev_min"].fillna(45) / 90,
                            (d["f_last3_min"].fillna(180) < 30) * 1.0, (d["f_n_matches"].fillna(10) < 6) * 1.0, (d["element_type"] == 1) * 1.0, (d["element_type"] == 2) * 1.0, (d["element_type"] == 4) * 1.0,
                            d["price"] / 10, d["selected"].fillna(0).clip(upper=60) / 60])


def fit(train: pd.DataFrame, y: np.ndarray):
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    return make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=500)).fit(design(train), y)


def predict(pipe, d: pd.DataFrame) -> np.ndarray:
    return pipe.predict_proba(design(d))[:, 1]


def freeze(pipe, meta: dict, directory: Path) -> Path:
    """Write the model and a read-only manifest with its hash. Refuses to overwrite: a changed model is a new version."""
    directory.mkdir(parents=True, exist_ok=True)
    f = directory / f"challenger_{VERSION}.pkl"
    if f.exists():
        raise FileExistsError(f"{f} exists: a retrain is a new version, never in place")
    f.write_bytes(pickle.dumps({"pipeline": pipe, "features": FEATURES, "version": VERSION}))
    manifest = {"version": VERSION, "sha256": hashlib.sha256(f.read_bytes()).hexdigest(), "features": FEATURES, **meta}
    m = directory / f"challenger_{VERSION}.pkl.frozen.json"
    m.write_text(json.dumps(manifest, indent=1, default=str))
    for p in (f, m):
        p.chmod(0o444)
    return f


def load(directory: Path):
    f = directory / f"challenger_{VERSION}.pkl"
    manifest = json.loads((directory / f"challenger_{VERSION}.pkl.frozen.json").read_text())
    if hashlib.sha256(f.read_bytes()).hexdigest() != manifest["sha256"]:
        raise ValueError(f"{f} does not match its frozen manifest: refusing to use it")
    return pickle.loads(f.read_bytes())["pipeline"], manifest
