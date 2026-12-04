"""Stage 7, Experiment X: the prospective competitive leaderboard (scoring only; reads archives, changes nothing).

``score(df, models)`` takes one gameweek's lead-0 rows with realised ``actual`` points (and optional ``actual_minutes``) and returns per-model accuracy, ranking and decision metrics:
RMSE, bias, calibration slope, Spearman, top-20 realised points, captain top-1 and top-3 realised points, price-matched transfer top-5 realised points, RMSE by position, and minutes
accuracy for models that carry an expected-minutes column. Models are compared on the identical row set (rows where every model has a value). ``run(event)`` assembles the
rows from the immutable candidate archive (latest archive made before the deadline), FPL's own ``ep_next`` captured before the deadline (``ledger/external``), and the official
live outcomes, and writes ``ledger/leaderboard/GW<event>.json``. A gameweek is scored only once it is final; ten gameweeks give a descriptive comparison, never promotion by themselves.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

MINUTES_COLS = {"ens_D4_stacked": "d_emin", "ens_D5": "d5_emin"}


def _spearman(a: pd.Series, b: pd.Series) -> float:
    return float(a.rank().corr(b.rank())) if len(a) > 2 else float("nan")


def score(df: pd.DataFrame, models: list[str]) -> dict:
    d = df.dropna(subset=[m for m in models if m in df.columns]).copy()
    models = [m for m in models if m in d.columns]
    out: dict = {"n": int(len(d)), "models": {}}
    if d.empty:
        return out
    pts = d["actual"].astype(float)
    for m in models:
        e = d[m] - pts
        slope = float(np.cov(d[m], pts, ddof=0)[0, 1] / max(np.var(d[m]), 1e-9))
        top = d.nlargest(20, m)
        cap = d.nlargest(3, m)
        tr5 = []
        for _, g in d.groupby("element_type"):
            med = g.nlargest(20, m)["price"].median()
            pool = g[(g["price"] - med).abs() <= 1.0]
            tr5.append(float(pool.nlargest(5, m)["actual"].sum()))
        row = {"rmse": float(np.sqrt((e**2).mean())), "bias": float(e.mean()), "calibration_slope": slope, "spearman": _spearman(d[m], pts), "top20_actual": float(top["actual"].mean()),
               "captain_top1": float(cap["actual"].iloc[0]), "captain_top3_mean": float(cap["actual"].mean()), "transfer_top5_sum_mean_over_positions": float(np.mean(tr5)),
               "rmse_by_position": {int(p): float(np.sqrt(((g[m] - g["actual"]) ** 2).mean())) for p, g in d.groupby("element_type")}}
        mc = next((c for k, c in MINUTES_COLS.items() if k == m and c in d.columns and "actual_minutes" in d.columns), None)
        if mc:
            row["minutes_rmse"] = float(np.sqrt(((d[mc] - d["actual_minutes"]) ** 2).mean()))
        out["models"][m] = row
    return out


def run(event: int, client=None) -> dict:
    from elitefpl.data.fpl_client import FPLClient
    from elitefpl.forward.candidates import candidates_root
    from elitefpl.forward.ledger import ledger_dir

    client = client or FPLClient()
    boot = client.bootstrap(force=True)
    ev = next(e for e in boot["events"] if e["id"] == event)
    if not (ev.get("finished") and ev.get("data_checked")):
        return {"event": event, "status": "not final: not scored"}
    deadline = pd.Timestamp(ev["deadline_time"])
    runs = sorted((candidates_root() / f"GW{event}").glob("2*/forecasts.parquet"))
    if not runs:
        return {"event": event, "status": "no candidate archive"}
    df = pd.read_parquet(runs[-1])
    df = df[(df["t"] == event) & (df["lead"] == 0)].copy()
    live = {e["id"]: e["stats"] for e in client.event_live(event)["elements"]}
    df["actual"] = [live.get(int(p), {}).get("total_points", 0) for p in df["player_id"]]
    df["actual_minutes"] = [live.get(int(p), {}).get("minutes", 0) for p in df["player_id"]]
    models = [c for c in ("control_ensemble", "ens_D4_stacked", "ens_D5", "ens_D6", "structural") if c in df.columns]
    ext = sorted((ledger_dir() / "external" / "fpl_ep").glob("*.parquet"))
    ext = [p for p in ext if pd.to_datetime(p.stem, format="%Y%m%dT%H%M%SZ", utc=True) <= deadline]
    if ext:
        e = pd.read_parquet(ext[-1])[["id", "ep_next"]].rename(columns={"id": "player_id"})
        e["ep_next"] = e["ep_next"].astype(float)
        df = df.merge(e, on="player_id", how="left")
        models.append("fpl_ep_next")
        df = df.rename(columns={"ep_next": "fpl_ep_next"})
    res = score(df[df["nfix"] > 0], models)
    res.update({"event": event, "status": "scored", "archive": runs[-1].parent.name, "ep_next_capture": ext[-1].stem if ext else None, "scored_at": pd.Timestamp.now(tz="UTC").isoformat()})
    d = ledger_dir() / "leaderboard"
    d.mkdir(exist_ok=True)
    Path(d / f"GW{event}.json").write_text(json.dumps(res, indent=2, default=float))
    return res
