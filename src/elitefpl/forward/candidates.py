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
MODELS = ["control_ensemble", "structural", "ens_A1_global", "ens_D4_stacked", "ens_D5", "ens_D6", "naive_ppg", "shrunk_ppg"]  # baselines added after the first GW13 archive; D5 (Stage 5) from the GW14 archives; D6 (Stage 7) from GW15
D5_COLUMNS = ["ens_D5", "d5_p0", "d5_p1", "d5_p2", "d5_emin"]
D6_COLUMNS = ["ens_D6"]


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
    from elitefpl.experiments import challenger as CH

    now = now or datetime.now(UTC)
    snap = fetch_snapshot(client or FPLClient(), with_summaries=True)
    nxt = snap.next_event
    k = int(nxt["id"])
    deadline = pd.Timestamp(nxt["deadline_time"]).to_pydatetime()
    proj = project(snap, horizon=5)
    structural = proj.players
    ctrl = apply_ensemble(copy.deepcopy(proj), snap)
    try:
        bundle = CH.load()
    except (FileNotFoundError, RuntimeError):  # missing or fitted under another definition: fit now (about 2 minutes) and keep it
        bundle = CH.fit()
        CH.save(bundle)
    live = CH.live_forecasts(snap, proj, k, bundle)
    live["control_ensemble"] = [ctrl.players.at[p, f"{t}_Pts"] if p in ctrl.players.index else np.nan for p, t in zip(live["player_id"], live["t"], strict=True)]
    live["naive_ppg"] = live["f_season_ppm"] * live["nfix"]  # season-to-date points per club match x fixtures (Stage 1 baseline)
    live["shrunk_ppg"] = live["ppg"]
    d5_meta = None
    try:  # Stage 5: D5 is a separate, frozen challenger; its failure must never cost the control / D4 archive (and never reaches the deadline path)
        from elitefpl.experiments import d5 as D5

        b5 = D5.load()
        l5 = D5.live_forecasts(snap, proj, k, b5)[["player_id", "t", "ens_D5", "d_p0", "d_p1", "d_p2", "d_emin"]].rename(columns={"d_p0": "d5_p0", "d_p1": "d5_p1", "d_p2": "d5_p2", "d_emin": "d5_emin"})
        n0 = len(live)
        live = live.merge(l5.drop_duplicates(["player_id", "t"]), on=["player_id", "t"], how="left")
        assert len(live) == n0
        d5_meta = {"version": b5.version, "definition_hash": b5.definition_hash, "trained_at": b5.trained_at, "trained_through_event": b5.trained_through_event, "training_rows": b5.training_rows}
    except Exception as err:  # noqa: BLE001
        log.warning("D5 forecasts not archived (%s: %s); the control and D4 archive is unaffected", type(err).__name__, err)
    d6_meta = None
    try:  # Stage 7: D6 is a separate, frozen odds-blend challenger from GW15; its failure must never cost the control / D4 / D5 archive
        from elitefpl.experiments import d6 as D6

        if k >= D6.FIRST_EVENT:
            from elitefpl.pipeline import live_market

            market, odds_status = live_market(snap)
            l6, d6_meta = D6.live_forecasts(snap, k, market)
            d6_meta["odds_status"] = odds_status
            if l6 is not None:
                n0 = len(live)
                live = live.merge(l6.drop_duplicates(["player_id", "t"]), on=["player_id", "t"], how="left")
                assert len(live) == n0
    except Exception as err:  # noqa: BLE001
        log.warning("D6 forecasts not archived (%s: %s); the control, D4 and D5 archive is unaffected", type(err).__name__, err)
    keep = ["player_id", "t", "lead", "nfix", "element_type", "team", "opp", "price", "selected", "structural", "control_ensemble", "ens_A1_global", "ens_D4_stacked", "naive_ppg", "shrunk_ppg",
            "d_p0", "d_p1", "d_p2", "d_emin", *[c for c in D5_COLUMNS if c in live.columns], *[c for c in D6_COLUMNS if c in live.columns]]
    out_df = live[keep].copy()
    out_df["structural"] = [structural.at[p, f"{t}_Pts"] for p, t in zip(out_df["player_id"], out_df["t"], strict=True)]
    root = candidates_root() / f"GW{k}"
    root.mkdir(exist_ok=True)
    stamp = _stamp(now)
    out = root / stamp
    out.mkdir()
    out_df.to_parquet(out / "forecasts.parquet")
    man = {"event": k, "deadline": deadline.isoformat(), "captured_at": now.isoformat(), "seconds_to_deadline": (deadline - now).total_seconds(), "data_fetched_at": snap.fetched_at.isoformat(),
           "training_rows": bundle.training_rows, "minutes_model_rows": bundle.minutes_rows, "class_minutes": bundle.consts, "models": MODELS, "challenger": {"version": bundle.version, "definition_hash": bundle.definition_hash,
           "trained_at": bundle.trained_at, "trained_through_event": bundle.trained_through_event}, "challenger_d5": d5_meta, "challenger_d6": d6_meta, "provenance": provenance(), "files": {"forecasts.parquet": _sha(out / "forecasts.parquet")}}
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
