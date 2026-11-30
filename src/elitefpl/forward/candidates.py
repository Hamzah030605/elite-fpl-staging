"""Prospective record of the Stage 2 candidate forecasts (forecasts only; no decision is derived from them).

``run_candidates`` builds the live feature rows for the next gameweek with exactly the code that built the historical frame,
fits the finalists on every earlier gameweek, and archives, immutably and before the deadline, for each player and target
gameweek: the production ensemble (control), the structural forecast, the fixture-aware ridge ensemble (Experiment A), and the
minutes-distribution stacked ensemble (Experiment D) together with its minutes probabilities. ``score_candidates`` compares
them with realised points once the gameweek is final. Nothing here changes any recommendation.
"""

from __future__ import annotations

import copy
import json
import logging
from datetime import UTC, datetime
from types import SimpleNamespace

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.backtest.engine import rolling_features
from elitefpl.experiments import common as C
from elitefpl.experiments import metrics as M
from elitefpl.experiments import minutes as MN
from elitefpl.experiments import models as MD
from elitefpl.experiments.frame import build_rows
from elitefpl.forward.ledger import _make_immutable, _sha, _stamp, ledger_dir, provenance
from elitefpl.models.learned import apply_ensemble
from elitefpl.models.xp import project

log = logging.getLogger(__name__)
SEASON_LABEL = "2026-27"
MODELS = ["control_ensemble", "structural", "ens_A1_global", "ens_D4_stacked", "naive_ppg", "shrunk_ppg"]  # the two baselines were added after the first GW13 archive


def candidates_root():
    d = ledger_dir() / "candidates"
    d.mkdir(parents=True, exist_ok=True)
    return d


def live_features(snap, k: int) -> pd.DataFrame:
    """``backtest.engine.rolling_features`` applied to a live snapshot (same code path, via a shim exposing .gw and .past)."""
    past = snap.player_past
    prev = past[past["season_name"] == snap.prev_season] if not past.empty and "season_name" in past else pd.DataFrame()
    shim = SimpleNamespace(gw=snap.player_gw, past=prev)
    return rolling_features(shim, k)


def build_live_rows(snap, proj, k: int, horizon: int = 5) -> pd.DataFrame:
    gws = [g for g in proj.gws if g < k + horizon]
    rows = build_rows(snap, proj, live_features(snap, k), SEASON_LABEL, k, gws, labels=None)
    rows["selected"] = pd.to_numeric(rows["selected"], errors="coerce")
    rows["lead"] = rows["t"] - rows["k"]
    return MD.add_interactions(rows)


def training_frame() -> tuple[pd.DataFrame, dict]:
    """Every historical row with controls, history features and the out-of-sample minutes probabilities used to train the stack."""
    df = C.load()
    dp = pd.read_parquet(config.PROCESSED_DIR / "v2" / "expD_predictions.parquet")[["season", "k", "t", "player_id", *MD.DSTACK]]
    df = df.merge(dp, on=["season", "k", "t", "player_id"], how="left")
    df = MN.add_history(df).reset_index(drop=True)
    sp = MN.structural_class_probs(df.assign(c_p60=df["c_p60"].fillna(0.5), c_pts_app=df["c_pts_app"].fillna(1.0)))
    for i, c in enumerate(("d_p0", "d_p1", "d_p2")):
        df[c] = df[c].fillna(pd.Series(sp[:, i], index=df.index))
    ok = df["d_emin"].notna() & (df["d_p1"] + df["d_p2"] > 0)
    coef, *_ = np.linalg.lstsq(df.loc[ok, ["d_p1", "d_p2"]].to_numpy(), df.loc[ok, "d_emin"].to_numpy(), rcond=None)
    df["d_emin"] = df["d_emin"].fillna(df["d_p1"] * coef[0] + df["d_p2"] * coef[1])
    df["y"] = MN.class_of(df["actual_minutes"])
    return MD.add_interactions(df), {"class1_minutes": float(coef[0]), "class2_minutes": float(coef[1])}


def run_candidates(client=None, now: datetime | None = None) -> dict:
    from elitefpl.data.fpl_client import FPLClient
    from elitefpl.data.ingest import fetch_snapshot

    now = now or datetime.now(UTC)
    snap = fetch_snapshot(client or FPLClient(), with_summaries=True)
    nxt = snap.next_event
    k = int(nxt["id"])
    deadline = pd.Timestamp(nxt["deadline_time"]).to_pydatetime()
    proj = project(snap, horizon=5)
    structural = proj.players
    ctrl = apply_ensemble(copy.deepcopy(proj), snap)
    live = build_live_rows(snap, proj, k)
    hist = {SEASON_LABEL: MN.history_from_matches(snap.player_gw[["player_id", "event", "kickoff_time", "minutes", "starts", "yellow_cards", "red_cards"]])}
    live = MN.add_history(live, hist).reset_index(drop=True)
    train, consts = training_frame()
    train = train[train["actual"].notna()]
    one = train[(train["nfix"] == 1) & train["actual_minutes"].notna()]
    minutes_model = MD.fit_minutes_model(one, MD.BASE + MD.SUSP)
    sp = MN.structural_class_probs(live.assign(c_p60=live["c_p60"].fillna(0.5), c_pts_app=live["c_pts_app"].fillna(1.0)))
    single = (live["nfix"] == 1).to_numpy()
    probs = sp.copy()
    if single.any():
        probs[single] = minutes_model(live[single])
    for i, c in enumerate(("d_p0", "d_p1", "d_p2")):
        live[c] = probs[:, i]
    live["d_emin"] = live["d_p1"] * consts["class1_minutes"] + live["d_p2"] * consts["class2_minutes"]
    a1 = MD.fit_ridge(train, MD.F0 + MD.FX, False, MD.A1_ALPHA)
    d4 = MD.fit_ridge(train, MD.F0 + MD.FX + ["structural"] + MD.DSTACK, True, MD.D4_ALPHA)
    live["ens_A1_global"] = 0.5 * live["structural"] + 0.5 * a1(live)
    live["ens_D4_stacked"] = 0.5 * live["structural"] + 0.5 * d4(live)
    live["control_ensemble"] = [ctrl.players.at[p, f"{t}_Pts"] if p in ctrl.players.index else np.nan for p, t in zip(live["player_id"], live["t"], strict=True)]
    live["naive_ppg"] = live["f_season_ppm"] * live["nfix"]  # season-to-date points per club match x fixtures (Stage 1 baseline)
    live["shrunk_ppg"] = live["ppg"]
    keep = ["player_id", "t", "lead", "nfix", "element_type", "team", "opp", "price", "selected", "structural", "control_ensemble", "ens_A1_global", "ens_D4_stacked", "naive_ppg", "shrunk_ppg",
            "d_p0", "d_p1", "d_p2", "d_emin"]
    out_df = live[keep].copy()
    out_df["structural"] = [structural.at[p, f"{t}_Pts"] for p, t in zip(out_df["player_id"], out_df["t"], strict=True)]
    root = candidates_root() / f"GW{k}"
    root.mkdir(exist_ok=True)
    stamp = _stamp(now)
    out = root / stamp
    out.mkdir()
    out_df.to_parquet(out / "forecasts.parquet")
    man = {"event": k, "deadline": deadline.isoformat(), "captured_at": now.isoformat(), "seconds_to_deadline": (deadline - now).total_seconds(), "data_fetched_at": snap.fetched_at.isoformat(),
           "training_rows": int(len(train)), "minutes_model_rows": int(len(one)), "class_minutes": consts, "models": MODELS, "provenance": provenance(),
           "files": {"forecasts.parquet": _sha(out / "forecasts.parquet")}}
    (out / "manifest.json").write_text(json.dumps(man, indent=2, default=str))
    _make_immutable(out)
    return {"event": k, "stamp": stamp, "rows": int(len(out_df)), "players": int(out_df["player_id"].nunique()), "seconds_to_deadline": man["seconds_to_deadline"]}


def score_candidates(event: int, client=None) -> dict:
    """Realised comparison of the latest archive made before the deadline of ``event`` (lead-0 rows)."""
    from elitefpl.data.fpl_client import FPLClient

    client = client or FPLClient()
    runs = sorted((candidates_root() / f"GW{event}").glob("2*/forecasts.parquet"))
    if not runs:
        return {"event": event, "error": "no archived candidate forecasts"}
    boot = client.bootstrap(force=True)
    ev = next((e for e in boot["events"] if e["id"] == event), {})
    final = bool(ev.get("finished") and ev.get("data_checked"))
    live = {e["id"]: e["stats"] for e in client.event_live(event)["elements"]}
    df = pd.read_parquet(runs[-1])
    df = df[(df["t"] == event) & (df["lead"] == 0)].copy()
    df["season"], df["k"] = SEASON_LABEL, event
    df["actual"] = [live.get(int(p), {}).get("total_points", 0) for p in df["player_id"]]
    df["actual_minutes"] = [live.get(int(p), {}).get("minutes", 0) for p in df["player_id"]]
    models = [m for m in MODELS if m in df.columns]  # archives made before a baseline was added simply lack it
    d = df.dropna(subset=models)
    d = d[d["nfix"] > 0]
    rows = []
    for m in models:
        e = d[m] - d["actual"]
        top = d.nlargest(20, m)
        rows.append({"model": m, "n": int(len(d)), "rmse": float(np.sqrt((e**2).mean())), "mae": float(e.abs().mean()), "bias": float(-e.mean()), "top20_forecast": float(top[m].mean()),
                     "top20_actual": float(top["actual"].mean())})
    cap = M.captain_table(d.assign(lead=0), models, "selected20")
    lin = M.lineup_table(d.assign(lead=0), models)
    res = {"event": event, "final": final, "archive": runs[-1].parent.name, "accuracy": rows,
           "captain_points": {m: float(cap[m].iloc[0]) for m in models} if len(cap) else {}, "template_squad_points": {m: float(lin[m].iloc[0]) for m in models} if len(lin) else {}}
    sd = candidates_root() / "scores"
    sd.mkdir(exist_ok=True)
    (sd / f"GW{event}.json").write_text(json.dumps(res, indent=2))
    return res


def cumulative_candidates() -> dict:
    rows = []
    for p in sorted((candidates_root() / "scores").glob("GW*.json"), key=lambda q: int(q.stem[2:])):
        s = json.loads(p.read_text())
        if s.get("final"):
            rows.append({"event": s["event"], **{f"rmse_{a['model']}": a["rmse"] for a in s["accuracy"]}, **{f"captain_{m}": v for m, v in s["captain_points"].items()},
                         **{f"lineup_{m}": v for m, v in s["template_squad_points"].items()}})
    df = pd.DataFrame(rows)
    res = {"gameweeks": len(df), "means": {c: float(df[c].mean()) for c in df.columns if c != "event"} if len(df) else {}}
    (candidates_root() / "cumulative.json").write_text(json.dumps(res, indent=2))
    return res
