"""Challenger D4: the 50/50 blend of the structural forecast and a minutes-distribution-stacked ridge (Experiment D).

Versioned and frozen. ``fit`` trains once on every earlier gameweek and stores a bundle next to the other model files; a run only
loads it. The bundle records the definition hash, so a changed definition can never be mistaken for the frozen one. The challenger
replaces the control forecast for the five gameweeks it was validated on (lead 0-4); later gameweeks keep the control values.
The production ensemble is untouched and remains the control.
"""

from __future__ import annotations

import copy
import hashlib
import json
import pickle
from dataclasses import dataclass, field
from datetime import UTC, datetime

import pandas as pd

from elitefpl import config
from elitefpl.experiments import minutes as MN
from elitefpl.experiments import models as MD

VERSION = "D4-ens-v1"
HORIZON = 5
BLEND_STRUCTURAL = 0.5
BUNDLE = config.PROCESSED_DIR / "models" / f"challenger_{VERSION}.pkl"


def definition() -> dict:
    return {"version": VERSION, "blend": {"structural": BLEND_STRUCTURAL, "stacked_ridge": 1 - BLEND_STRUCTURAL}, "horizon_weeks": HORIZON, "ridge_features": MD.F0, "fixture_features": MD.FX,
            "minutes_features": MD.BASE + MD.SUSP, "minutes_model": MD.LGB, "stack_features": MD.DSTACK, "ridge_alpha": MD.D4_ALPHA, "ridge_by_position": True,
            "ridge_inputs": "ridge_features + fixture_features + structural + stack_features", "classes": "0 / 1-59 / 60+ minutes, single-fixture rows"}


def definition_hash() -> str:
    return hashlib.sha256(json.dumps(definition(), sort_keys=True, default=str).encode()).hexdigest()[:16]


@dataclass
class FittedChallenger:
    version: str
    definition_hash: str
    trained_at: str
    training_rows: int
    minutes_rows: int
    trained_through_event: int | None
    consts: dict
    minutes: object
    d4: object
    a1: object
    extra: dict = field(default_factory=dict)


def fit() -> FittedChallenger:
    from elitefpl.forward.candidates import training_frame

    train, consts = training_frame()
    train = train[train["actual"].notna()]
    one = train[(train["nfix"] == 1) & train["actual_minutes"].notna()]
    live_season = train[train["season"] == "2026-27"]
    return FittedChallenger(VERSION, definition_hash(), datetime.now(UTC).isoformat(), int(len(train)), int(len(one)),
                            int(live_season["t"].max()) if len(live_season) else None, consts, MD.fit_minutes_model(one, MD.BASE + MD.SUSP),
                            MD.fit_ridge(train, MD.F0 + MD.FX + ["structural"] + MD.DSTACK, True, MD.D4_ALPHA), MD.fit_ridge(train, MD.F0 + MD.FX, False, MD.A1_ALPHA))


def _manifest_path(path):
    return path.with_name(path.name + ".frozen.json")


def _sha256(path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def freeze(path=None, extra: dict | None = None) -> dict:
    """Stage 5: freeze the bundle. Writes ``<bundle>.frozen.json`` (version, definition hash, SHA-256 of the file, training provenance) and makes the file read-only.
    From then on ``save`` refuses to replace it and ``load`` refuses a file whose hash differs from the manifest. A changed model is a new version (D5), never a retrain in place."""
    path = path or BUNDLE
    b = pickle.loads(path.read_bytes())  # noqa: S301 - our own artefact
    man = {"version": b.version, "definition_hash": b.definition_hash, "sha256": _sha256(path), "trained_at": b.trained_at, "training_rows": b.training_rows,
           "trained_through_event": b.trained_through_event, "frozen_at": datetime.now(UTC).isoformat(), **(extra or {})}
    _manifest_path(path).write_text(json.dumps(man, indent=2, default=str))
    path.chmod(0o444)
    return man


def save(bundle: FittedChallenger, path=None) -> str:
    path = path or BUNDLE
    if _manifest_path(path).exists() and path.exists():
        raise PermissionError(f"{path.name} is frozen ({_manifest_path(path).name}); a model that differs from it is a new version, not a retrain in place")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(pickle.dumps(bundle))
    tmp.replace(path)
    return str(path)


def load(path=None) -> FittedChallenger:
    path = path or BUNDLE
    if _manifest_path(path).exists() and _sha256(path) != json.loads(_manifest_path(path).read_text())["sha256"]:
        raise RuntimeError(f"{path.name} does not match its frozen manifest: the file has been altered")
    b = pickle.loads(path.read_bytes())  # noqa: S301 - our own artefact, written by ``fit``
    if b.definition_hash != definition_hash():
        raise RuntimeError(f"challenger bundle was fitted under a different definition ({b.definition_hash} vs {definition_hash()}); retrain with `elitefpl challenger train`")
    return b


def live_forecasts(snap, proj, k: int, fitted: FittedChallenger) -> pd.DataFrame:
    """Per player and target gameweek: structural, A1 ensemble, D4 ensemble and the minutes probabilities, for the live gameweek k."""
    from elitefpl.forward.candidates import build_live_rows

    live = build_live_rows(snap, proj, k, horizon=HORIZON)
    hist = {"2026-27": MN.history_from_matches(snap.player_gw[["player_id", "event", "kickoff_time", "minutes", "starts", "yellow_cards", "red_cards"]])}
    live = MN.add_history(live, hist).reset_index(drop=True)
    sp = MN.structural_class_probs(live.assign(c_p60=live["c_p60"].fillna(0.5), c_pts_app=live["c_pts_app"].fillna(1.0)))
    probs = sp.copy()
    single = (live["nfix"] == 1).to_numpy()
    if single.any():
        probs[single] = fitted.minutes(live[single])
    for i, c in enumerate(("d_p0", "d_p1", "d_p2")):
        live[c] = probs[:, i]
    live["d_emin"] = live["d_p1"] * fitted.consts["class1_minutes"] + live["d_p2"] * fitted.consts["class2_minutes"]
    live["ens_A1_global"] = BLEND_STRUCTURAL * live["structural"] + (1 - BLEND_STRUCTURAL) * fitted.a1(live)
    live["ens_D4_stacked"] = BLEND_STRUCTURAL * live["structural"] + (1 - BLEND_STRUCTURAL) * fitted.d4(live)
    return live


def challenger_projection(proj_struct, proj_control, snap, bundle: FittedChallenger | None = None):
    """Copy of the control projection with the challenger's points for the first five gameweeks, plus an info dict for the record.
    ``proj_struct`` is the structural projection *before* the production blend (its points are an input of the stacked ridge)."""
    bundle = bundle or load()
    k = int(snap.next_event["id"])
    fc = live_forecasts(snap, proj_struct, k, bundle)
    projD = copy.deepcopy(proj_control)
    replaced = 0
    for t, g in fc.groupby("t"):
        col = f"{int(t)}_Pts"
        if col in projD.players.columns:
            vals = g.set_index("player_id")["ens_D4_stacked"].clip(lower=0)
            idx = projD.players.index.intersection(vals.index)
            projD.players.loc[idx, col] = vals.loc[idx].to_numpy()
            replaced += len(idx)
    if "model" in projD.players:
        projD.players["model"] = f"challenger {VERSION} (first {HORIZON} gameweeks) over {projD.players['model'].iloc[0]}"
    last_finished = int(snap.events.loc[snap.events["finished"], "id"].max()) if snap.events["finished"].any() else 0
    info = {"version": VERSION, "definition_hash": bundle.definition_hash, "trained_at": bundle.trained_at, "training_rows": bundle.training_rows,
            "trained_through_event": bundle.trained_through_event, "latest_finished_event": last_finished,
            "stale_by_gameweeks": (last_finished - bundle.trained_through_event) if bundle.trained_through_event is not None else None, "values_replaced": int(replaced),
            "players_with_forecast": int(fc["player_id"].nunique())}
    return projD, info, fc
