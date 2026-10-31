"""Walk-forward backtest of forecasts, captaincy and (optionally) a full transfer policy.

For every evaluated gameweek k of every season:
  1. build the point-in-time snapshot (only matches with event < k);
  2. produce forecasts for GW k .. k+4 from each model;
  3. compare with realised points on an identical player pool
     (players who appeared in at least one of their club's last 3 matches).

Baselines are built from the same point-in-time data:
  * ``last5``  - mean points over the player's last 5 club matches (zeros included)
  * ``ppg``    - season-to-date points per club match, shrunk to last season's PPG
  * ``ridge``  - ridge regression on rolling form features, trained walk-forward
  * ``structural`` - the elite-fpl baseline engine (models/xp.py)
  * ``hybrid`` - structural + LightGBM residual correction, trained walk-forward
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import replace

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from elitefpl import config
from elitefpl.backtest.history import SeasonData, ensure_season, prev_season
from elitefpl.features.team_form import player_fixture_form, team_form
from elitefpl.features.team_strength import match_table
from elitefpl.models.xp import ModelParams, project

log = logging.getLogger(__name__)
BT_DIR = config.PROCESSED_DIR / "backtest"
HORIZONS = (1, 3, 5)
SEASONS = ("2023-24", "2024-25", "2025-26")


def rolling_features(sd: SeasonData, k: int) -> pd.DataFrame:
    """Point-in-time form features per player (data strictly before GW k)."""
    g = sd.gw[sd.gw["event"] < k].sort_values(["player_id", "kickoff_time"])
    if g.empty:
        return pd.DataFrame()
    grp = g.groupby("player_id")
    last5 = grp.tail(5).groupby("player_id")
    last3 = grp.tail(3).groupby("player_id")
    f = pd.DataFrame({
        "last5_pts": last5["total_points"].mean(),
        "last5_min": last5["minutes"].mean(),
        "last3_min": last3["minutes"].sum(),
        "last5_xgi": last5["expected_goals"].mean() + last5["expected_assists"].mean(),
        "last5_bonus": last5["bonus"].mean(),
        "season_ppm": grp["total_points"].mean(),  # per club match
        "season_min": grp["minutes"].mean(),
        "n_matches": grp.size(),
    })
    past = sd.past.set_index("player_id") if not sd.past.empty else pd.DataFrame()
    if not past.empty:
        f["prev_ppm"] = (past["total_points"] / 38).reindex(f.index)
        f["prev_min"] = (past["minutes"] / 38).reindex(f.index)
    else:
        f["prev_ppm"] = np.nan
        f["prev_min"] = np.nan
    n = f["n_matches"]
    prior = f["prev_ppm"].fillna(f["season_ppm"].median())
    f["ppg_shrunk"] = (f["season_ppm"] * n + prior * 4) / (n + 4)
    return f


def season_market(season: str) -> pd.DataFrame | None:
    """Market-implied goals per fixture (pre-match average odds), or None if unavailable."""
    try:
        from elitefpl.data import odds as odds_mod

        sd = SeasonData(season)
        return odds_mod.fixture_odds(odds_mod.load_season(season), sd.teams, sd.fixtures)
    except Exception as err:  # noqa: BLE001 - backtest still runs without odds
        log.warning("no odds for %s: %s", season, err)
        return None


def forecast_season(season: str, start_gw: int = 3, end_gw: int = 38, params: ModelParams | None = None,
                    market_weight: float = 0.75) -> pd.DataFrame:  # candidate weight evaluated as structural_mkt
    """One row per (player, forecast GW k, target GW t) with predictions from every model + realised points.

    ``structural_mkt`` blends bookmaker-implied goals into the team model for the *next* GW only (t == k):
    pre-match odds for later gameweeks do not exist at the deadline.
    """
    sd = SeasonData(season)
    act = sd.actual_points()
    act_pts = act.set_index(["player_id", "event"])["points"]
    market = season_market(season)
    mparams = replace(params or ModelParams(), market_weight=market_weight)
    rows = []
    for k in range(start_gw, end_gw + 1):
        snap = sd.snapshot(k)
        gws = [g for g in range(k, min(k + max(HORIZONS), 39))]
        pr = project(snap, gws=gws, as_of_event=k, params=params)
        mk = market[market["event"] == k] if market is not None else None
        pr_mkt = project(snap, gws=gws, as_of_event=k, params=mparams, market=mk) if mk is not None and len(mk) else pr
        form = player_fixture_form(pr.detail, team_form(match_table(snap.player_gw, snap.fixtures), k))
        feats = rolling_features(sd, k)
        pool = feats.index[feats["last3_min"] > 0]
        det = pr.detail
        comp = det.groupby(["player_id", "event"])[
            ["pts_app", "pts_goals", "pts_assists", "pts_cs", "pts_gc", "pts_saves", "pts_bonus", "pts_dc", "xmins",
             "p_start_fx", "p60", "xg", "xa", "p_cs", "lam_for", "lam_against", "att_mult", "def_mult"]].sum()
        nfix = det.groupby(["player_id", "event"]).size().rename("nfix")
        for t in gws:
            w = pr.players
            sub = pd.DataFrame(index=pool.intersection(w.index))
            sub["structural"] = w.loc[sub.index, f"{t}_Pts"]
            sub["structural_mkt"] = pr_mkt.players.loc[sub.index, f"{t}_Pts"]
            if t in form.index.get_level_values(1):
                fm = form.xs(t, level="event").reindex(sub.index)
                for c in fm.columns:
                    sub[c] = fm[c]
            nf = nfix.xs(t, level="event").reindex(sub.index).fillna(0) if t in nfix.index.get_level_values(1) else 0
            sub["nfix"] = nf
            sub["last5"] = feats.loc[sub.index, "last5_pts"] * sub["nfix"]
            sub["ppg"] = feats.loc[sub.index, "ppg_shrunk"] * sub["nfix"]
            for c in feats.columns:
                sub[f"f_{c}"] = feats.loc[sub.index, c]
            if t in comp.index.get_level_values(1):
                cm = comp.xs(t, level="event").reindex(sub.index)
                for c in cm.columns:
                    sub[f"c_{c}"] = cm[c]
            sub["price"] = snap.players.set_index("id").loc[sub.index, "price"]
            sub["element_type"] = snap.players.set_index("id").loc[sub.index, "element_type"]
            sub["selected"] = snap.players.set_index("id").loc[sub.index, "selected_by_percent"]
            sub["actual"] = [act_pts.get((p, t), 0.0) for p in sub.index]
            sub["season"], sub["k"], sub["t"] = season, k, t
            rows.append(sub.reset_index(names="player_id"))
        log.info("%s GW%d done", season, k)
    return pd.concat(rows, ignore_index=True)


# ----------------------------------------------------------------------------- learned models
ML_FEATURES = ["structural", "nfix", "price", "element_type", "f_last5_pts", "f_last5_min", "f_last3_min", "f_last5_xgi",
               "f_last5_bonus", "f_season_ppm", "f_season_min", "f_n_matches", "f_prev_ppm", "f_prev_min", "f_ppg_shrunk",
               "c_pts_app", "c_pts_goals", "c_pts_assists", "c_pts_cs", "c_pts_gc", "c_pts_saves", "c_pts_bonus",
               "c_pts_dc", "c_xmins", "c_p_start_fx", "c_p60", "c_xg", "c_xa", "c_p_cs", "c_lam_for", "c_lam_against",
               "lead"]
RIDGE_FEATURES = ["f_last5_pts", "f_last5_min", "f_last3_min", "f_last5_xgi", "f_last5_bonus", "f_season_ppm",
                  "f_season_min", "f_ppg_shrunk", "price", "nfix"]
FORM_FEATURES = [f"{p}_{c}" for p in ("tf", "of") for c in ("xgf5", "xga5", "gf5", "ga5", "pts5", "position")]


def add_learned_models(df: pd.DataFrame, block: int = 5) -> pd.DataFrame:
    """Walk-forward ridge baseline and LightGBM residual model.

    Training rows must have their *target* GW strictly before the forecast GW
    (t < k), i.e. outcomes that were already known at the deadline.
    """
    import lightgbm as lgb
    from sklearn.linear_model import Ridge
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    df = df.copy()
    df["lead"] = df["t"] - df["k"]
    df["season_idx"] = df["season"].map({s: i for i, s in enumerate(sorted(df["season"].unique()))})
    df["ridge"] = np.nan
    df["ridge_plus"] = np.nan
    df["hybrid"] = np.nan
    df["time"] = df["season_idx"] * 100 + df["k"]
    df["target_time"] = df["season_idx"] * 100 + df["t"]
    for (s_idx, k0), _ in df.groupby(["season_idx", (df["k"] - 3) // block]):
        ks = df[(df["season_idx"] == s_idx) & ((df["k"] - 3) // block == k0)]["k"]
        k_first = ks.min()
        cutoff = s_idx * 100 + k_first
        train = df[df["target_time"] < cutoff]
        if len(train) < 5000:
            continue
        test_idx = df.index[(df["season_idx"] == s_idx) & (df["k"].isin(ks.unique()))]
        Xtr = train[RIDGE_FEATURES].fillna(0)
        rid = make_pipeline(StandardScaler(), Ridge(alpha=10.0)).fit(Xtr, train["actual"])
        df.loc[test_idx, "ridge"] = rid.predict(df.loc[test_idx, RIDGE_FEATURES].fillna(0))
        if set(FORM_FEATURES) <= set(df.columns):
            plus = RIDGE_FEATURES + FORM_FEATURES
            rp = make_pipeline(StandardScaler(), Ridge(alpha=10.0)).fit(train[plus].fillna(train[plus].median()), train["actual"])
            df.loc[test_idx, "ridge_plus"] = rp.predict(df.loc[test_idx, plus].fillna(train[plus].median()))
        resid = train["actual"] - train["structural"]
        gbm = lgb.LGBMRegressor(n_estimators=300, learning_rate=0.03, num_leaves=15, min_child_samples=200,
                                subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=5.0, verbose=-1)
        gbm.fit(train[ML_FEATURES], resid)
        df.loc[test_idx, "hybrid"] = df.loc[test_idx, "structural"] + gbm.predict(df.loc[test_idx, ML_FEATURES])
    return df


# ----------------------------------------------------------------------------- metrics
def metrics(df: pd.DataFrame, models: list[str]) -> pd.DataFrame:
    out = []
    for h in HORIZONS:
        sub = df[(df["t"] - df["k"]) < h]
        agg = sub.groupby(["season", "k", "player_id"]).agg(**{m: (m, "sum") for m in models}, actual=("actual", "sum"))
        agg = agg.dropna()
        for m in models:
            e = agg[m] - agg["actual"]
            sp = agg.groupby(level=["season", "k"]).apply(lambda g: spearmanr(g[m], g["actual"]).statistic).mean()  # noqa: B023
            top = agg.groupby(level=["season", "k"]).apply(lambda g: g.nlargest(20, m)["actual"].mean()).mean()  # noqa: B023
            out.append({"horizon": h, "model": m, "n": len(agg), "MAE": e.abs().mean(), "RMSE": np.sqrt((e**2).mean()),
                        "bias": e.mean(), "spearman": sp, "top20_actual_pts": top})
    return pd.DataFrame(out)


def calibration(df: pd.DataFrame, model: str = "structural") -> pd.DataFrame:
    sub = df[df["t"] == df["k"]].dropna(subset=[model])
    bins = [-1, 0.5, 1, 1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 20]
    sub = sub.assign(bin=pd.cut(sub[model], bins))
    return sub.groupby("bin", observed=True).agg(pred=(model, "mean"), act=("actual", "mean"), n=("actual", "size")).reset_index(drop=True)


def captaincy(df: pd.DataFrame, models: list[str], pool_size: int = 20) -> pd.DataFrame:
    """Captain = the model's top projected player among the ``pool_size`` most-selected players (a realistic
    candidate set); realised points of that pick (single, before doubling)."""
    sub = df[df["t"] == df["k"]].dropna(subset=models)
    res = []
    for (season, k), g in sub.groupby(["season", "k"]):
        pool = g.nlargest(pool_size, "selected")
        row = {"season": season, "k": k, "oracle": pool["actual"].max(), "most_selected": pool.iloc[0]["actual"]}
        for m in models:
            row[m] = pool.loc[pool[m].idxmax(), "actual"]
        res.append(row)
    r = pd.DataFrame(res)
    summary = []
    for c in ["oracle", "most_selected", *models]:
        summary.append({"strategy": c, "gameweeks": len(r), "mean_captain_pts": r[c].mean(), "total_captain_pts": r[c].sum(),
                        "hauls(>=10)": int((r[c] >= 10).sum()), "blanks(<=2)": int((r[c] <= 2).sum())})
    return pd.DataFrame(summary)


def _forecast_job(args):
    season, end_gw = args
    return forecast_season(season, end_gw=end_gw)


def main(seasons=None, quick: bool = False) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    seasons = seasons or list(SEASONS)
    BT_DIR.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    frames, todo = [], []
    for s in seasons:
        ensure_season(s)
        ensure_season(prev_season(s))  # previous season provides the priors
        cache = BT_DIR / f"forecasts_{s}.parquet"
        if cache.exists() and not quick and "structural_mkt" in pd.read_parquet(cache, columns=None).columns:
            frames.append(pd.read_parquet(cache))
        else:
            todo.append(s)
    if todo:
        from concurrent.futures import ProcessPoolExecutor

        with ProcessPoolExecutor(max_workers=len(todo)) as ex:
            for s, f in zip(todo, ex.map(_forecast_job, [(s, 12 if quick else 38) for s in todo]), strict=True):
                f.to_parquet(BT_DIR / f"forecasts_{s}.parquet")
                frames.append(f)
    df = pd.concat(frames, ignore_index=True)
    df = add_learned_models(df)
    # Deployed production model: 50/50 structural + ridge (see models/learned.py for the evidence).
    df["ensemble"] = 0.5 * df["structural"] + 0.5 * df["ridge"]
    # Candidate upgrades (deployed only if they beat "ensemble" out of sample):
    df["ensemble_mkt"] = 0.5 * df["structural_mkt"] + 0.5 * df["ridge"]
    df["ensemble_plus"] = 0.5 * df["structural"] + 0.5 * df["ridge_plus"]
    df["ensemble_mkt_plus"] = 0.5 * df["structural_mkt"] + 0.5 * df["ridge_plus"]
    df.to_parquet(BT_DIR / "forecasts_all.parquet")
    models = ["ensemble", "ensemble_mkt", "ensemble_plus", "ensemble_mkt_plus", "structural", "structural_mkt",
              "hybrid", "ridge", "ridge_plus", "ppg", "last5"]
    evaluable = df.dropna(subset=models)
    m_all = metrics(evaluable, models)
    m_struct_full = metrics(df, ["structural", "ppg", "last5"])
    per_season = []
    for s, g in evaluable.groupby("season"):
        mm = metrics(g, models)
        mm.insert(0, "season", s)
        per_season.append(mm[mm["horizon"] == 1])
    cal = calibration(evaluable, "ensemble")
    cal.to_parquet(BT_DIR / "calibration.parquet")
    calibration(df, "structural").to_parquet(BT_DIR / "calibration_structural.parquet")
    by_gw = []
    one = evaluable[evaluable["t"] == evaluable["k"]]
    for m in models:
        e = (one[m] - one["actual"]).abs().groupby([one["season"], one["k"]]).mean().reset_index(name="mae")
        e["model"] = m
        e["key"] = e["season"] + " GW" + e["k"].astype(str).str.zfill(2)
        by_gw.append(e)
    pd.concat(by_gw).to_parquet(BT_DIR / "by_gw.parquet")
    cap = captaincy(evaluable, models)
    out = {
        "description": (f"Walk-forward over seasons {', '.join(seasons)} (GW3-38). Each forecast uses only data before the "
                        "deadline. Learned models (ridge, hybrid) are retrained every 5 GWs on outcomes already known, so "
                        "they are evaluated only where >= 5,000 training rows exist (from the second season)."),
        "overall": m_all.round(4).to_dict(orient="records"),
        "structural_all_seasons": m_struct_full.round(4).to_dict(orient="records"),
        "per_season_h1": pd.concat(per_season).round(4).to_dict(orient="records"),
        "captaincy": cap.round(3).to_dict(orient="records"),
        "runtime_seconds": round(time.time() - t0, 1),
        "notes": [
            "Historical injury news is not archived, so all models run with availability = 1 (applies equally to all).",
            "The archive's own 'xP' column is excluded as a baseline: its correlation with realised points (0.69 in "
            "2023/24, maxima above 23) is implausible for a pre-deadline forecast, indicating post-kick-off capture.",
            "Pool: players with minutes in at least one of their club's last 3 matches; identical for all models.",
        ],
    }
    mpath = BT_DIR / "metrics.json"
    if mpath.exists():  # keep results of the (slower) policy simulation across re-runs
        prev = json.loads(mpath.read_text())
        for key in ("policy", "policy_paired"):
            if key in prev:
                out[key] = prev[key]
        out["notes"] += [n for n in prev.get("notes", []) if n.startswith("Policy simulation")]
    mpath.write_text(json.dumps(out, indent=2, default=float))
    from elitefpl.models.learned import train_ridge

    train_ridge(df)  # keep the deployed form model in sync with the validated backtest
    print(m_all.round(3).to_string())
    print(cap.round(2).to_string())
    print(f"backtest finished in {time.time() - t0:.0f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
