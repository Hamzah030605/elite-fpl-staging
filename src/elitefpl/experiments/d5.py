"""D5: the expected-minutes challenger with layoff features (Stage 5, Experiment I). A separate, versioned model next to the frozen D4; nothing here changes D4.

Definition (frozen at creation, 2026-12-04, before any GW14 outcome): D4's three-class (absent / 1-59 / 60+) boosted minutes model with seven extra features that describe a return from a layoff
(``experiments.returner.LAYOFF``), stacked into the same per-position ridge as D4 (alpha 100) and blended 50/50 with the structural forecast. Selected by the pre-registered ablation (the
richer variants with team rotation / competition / rest added nothing for returners). Trained through the same gameweek as D4 (GW12) on the same training frame, so the comparison with D4 isolates the
minutes features. A different definition is a new version, never a retrain in place (``challenger.freeze`` guard applies to the bundle).
"""

from __future__ import annotations

import hashlib
import json
import pickle
from dataclasses import dataclass, field
from datetime import UTC, datetime

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.experiments import challenger as CH
from elitefpl.experiments import minutes as MN
from elitefpl.experiments import models as MD
from elitefpl.experiments import returner as RET

VERSION = "D5-layoff-v1"
FEATURES = MD.BASE + MD.SUSP + RET.LAYOFF
HORIZON = CH.HORIZON
BUNDLE = config.PROCESSED_DIR / "models" / f"challenger_{VERSION}.pkl"
CACHE = config.PROCESSED_DIR / "v5" / "d5_frame_probs.parquet"  # walk-forward out-of-sample probabilities (scripts/v5/i_d5.py fit): the stack is trained on out-of-sample inputs, as for D4
BLEND_STRUCTURAL = CH.BLEND_STRUCTURAL


def definition() -> dict:
    return {"version": VERSION, "base": "D4-ens-v1 structure", "minutes_features": FEATURES, "added_features": RET.LAYOFF, "lgb": {k: v for k, v in MD.LGB.items()},
            "stack_features": MD.F0 + MD.FX + ["structural"] + MD.DSTACK, "stack_alpha": MD.D4_ALPHA, "blend": {"structural": BLEND_STRUCTURAL, "stacked_ridge": 1 - BLEND_STRUCTURAL}, "horizon_weeks": HORIZON}


def definition_hash() -> str:
    return hashlib.sha256(json.dumps(definition(), sort_keys=True, default=str).encode()).hexdigest()[:16]


@dataclass
class FittedD5:
    version: str
    definition_hash: str
    trained_at: str
    training_rows: int
    minutes_rows: int
    trained_through_event: int | None
    consts: dict
    minutes: object
    stack: object
    extra: dict = field(default_factory=dict)


def training_frame_d5() -> tuple[pd.DataFrame, dict]:
    from elitefpl.backtest.history import SeasonData
    from elitefpl.forward.candidates import training_frame

    df, _ = training_frame()
    sd = {}
    for s in sorted(df["season"].unique()):
        d = SeasonData(s)
        sd[s] = (d.gw[["player_id", "event", "kickoff_time", "minutes", "starts", "team_id", "fixture"]], d.fixtures)
    df = RET.add_features(df, sd).reset_index(drop=True)
    oos = pd.read_parquet(CACHE)[["season", "k", "t", "player_id", "V1_layoff_p0", "V1_layoff_p1", "V1_layoff_p2", "cm1", "cm2"]]
    df = df.merge(oos, on=["season", "k", "t", "player_id"], how="left")
    consts = {"class1_minutes": float(np.nanmean(df["cm1"])), "class2_minutes": float(np.nanmean(df["cm2"]))}
    for i, c in enumerate(("d_p0", "d_p1", "d_p2")):
        df[c] = np.where(df[f"V1_layoff_p{i}"].isna(), df[c], df[f"V1_layoff_p{i}"])  # fall back to D4's own input where the walk-forward made no prediction
    df["d_emin"] = df["d_p1"] * consts["class1_minutes"] + df["d_p2"] * consts["class2_minutes"]
    return df, consts


def fit() -> FittedD5:
    train, consts = training_frame_d5()
    train = train[train["actual"].notna()]
    one = train[(train["nfix"] == 1) & train["actual_minutes"].notna()]
    live = train[train["season"] == "2026-27"]
    return FittedD5(VERSION, definition_hash(), datetime.now(UTC).isoformat(), int(len(train)), int(len(one)), int(live["t"].max()) if len(live) else None, consts,
                    MD.fit_minutes_model(one, FEATURES), MD.fit_ridge(train, MD.F0 + MD.FX + ["structural"] + MD.DSTACK, True, MD.D4_ALPHA))


def save(bundle: FittedD5, path=None) -> str:
    return CH.save(bundle, path or BUNDLE)


def freeze(path=None, extra: dict | None = None) -> dict:
    return CH.freeze(path or BUNDLE, extra)


def load(path=None) -> FittedD5:
    path = path or BUNDLE
    man = CH._manifest_path(path)
    if man.exists() and CH._sha256(path) != json.loads(man.read_text())["sha256"]:
        raise RuntimeError(f"{path.name} does not match its frozen manifest: the file has been altered")
    b = pickle.loads(path.read_bytes())  # noqa: S301 - our own artefact, written by ``fit``
    if b.definition_hash != definition_hash():
        raise RuntimeError(f"D5 bundle was fitted under a different definition ({b.definition_hash} vs {definition_hash()}); a new definition is a new version")
    return b


def live_forecasts(snap, proj, k: int, fitted: FittedD5) -> pd.DataFrame:
    """D5 forecasts for the live gameweek k: per player and target gameweek the minutes-class probabilities, the stacked forecast and the 50/50 ensemble."""
    from elitefpl.forward.candidates import SEASON_LABEL, build_live_rows

    live = build_live_rows(snap, proj, k, horizon=HORIZON)
    pg = snap.player_gw
    cols = ["player_id", "event", "kickoff_time", "minutes", "starts", "yellow_cards", "red_cards"]
    live = MN.add_history(live, {SEASON_LABEL: MN.history_from_matches(pg[cols])}).reset_index(drop=True)
    fx = snap.fixtures.set_index("id")
    team_id = np.where(pg["was_home"], pg["fixture"].map(fx["team_h"]), pg["fixture"].map(fx["team_a"]))
    matches = pg[["player_id", "event", "kickoff_time", "minutes", "starts", "fixture"]].assign(team_id=team_id)
    live["season"] = SEASON_LABEL
    live = RET.add_features(live, {SEASON_LABEL: (matches, snap.fixtures[["event", "kickoff_time", "team_h", "team_a"]])})
    sp = MN.structural_class_probs(live.assign(c_p60=live["c_p60"].fillna(0.5), c_pts_app=live["c_pts_app"].fillna(1.0)))
    probs = sp.copy()
    single = (live["nfix"] == 1).to_numpy()
    if single.any():
        probs[single] = fitted.minutes(live[single])
    for i, c in enumerate(("d_p0", "d_p1", "d_p2")):
        live[c] = probs[:, i]
    live["d_emin"] = live["d_p1"] * fitted.consts["class1_minutes"] + live["d_p2"] * fitted.consts["class2_minutes"]
    live["D5_stacked"] = fitted.stack(live)
    live["ens_D5"] = BLEND_STRUCTURAL * live["structural"] + (1 - BLEND_STRUCTURAL) * live["D5_stacked"]
    return live
