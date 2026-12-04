#!/usr/bin/env python3
"""Stage 6, Experiment N: market-implied football probabilities (match level and player level). Pre-registered in the registry.

    .venv/bin/python scripts/v6/n_market.py       # writes docs/v6/stage6/n_market.json

Pre-match market-average odds only (football-data.co.uk AvgH/AvgD/AvgA, Avg>2.5/Avg<2.5); closing odds are never used.
Splits (fixed): A = train 2023-24, test 2024-25; B = train 2023-24 + 2024-25, test 2025-26.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.special import gammaln

from elitefpl import config
from elitefpl.backtest.history import SeasonData
from elitefpl.data import odds as odds_mod
from elitefpl.evaluation.bootstrap import circular_block_bootstrap

OUT = Path(config.PROJECT_ROOT, "docs", "v6", "stage6")
SEASONS = ("2023-24", "2024-25", "2025-26")
SPLITS = {"A": (["2023-24"], "2024-25"), "B": (["2023-24", "2024-25"], "2025-26")}


# ---------------------------------------------------------------------------------------------------- de-margining
def prop(q: np.ndarray) -> np.ndarray:
    return q / q.sum()


def power(q: np.ndarray) -> np.ndarray:
    """Power method: p_i = q_i ** c with c chosen so that the probabilities sum to one (c > 1 shrinks the long shots)."""
    f = lambda c: float((q ** c).sum() - 1.0)  # noqa: E731
    c = brentq(f, 0.5, 5.0) if f(0.5) > 0 > f(5.0) else 1.0
    return q ** c


def shin(q: np.ndarray) -> np.ndarray:
    """Shin's method for insider trading: p_i = (sqrt(z^2 + 4 (1 - z) q_i^2 / S) - z) / (2 (1 - z)), z solving sum p = 1."""
    s = q.sum()
    p = lambda z: (np.sqrt(z * z + 4 * (1 - z) * q * q / s) - z) / (2 * (1 - z))  # noqa: E731
    f = lambda z: float(p(z).sum() - 1.0)  # noqa: E731
    return p(brentq(f, 1e-9, 0.4)) if f(1e-9) > 0 > f(0.4) else prop(q)


METHODS = {"proportional": prop, "power": power, "shin": shin}


def demargin(df: pd.DataFrame, fn) -> pd.DataFrame:
    q3 = 1 / df[["AvgH", "AvgD", "AvgA"]].astype(float).to_numpy()
    q2 = 1 / df[["Avg>2.5", "Avg<2.5"]].astype(float).to_numpy()
    p3 = np.array([fn(r) for r in q3])
    p2 = np.array([fn(r) for r in q2])
    return pd.DataFrame({"p_home": p3[:, 0], "p_draw": p3[:, 1], "p_away": p3[:, 2], "p_over": p2[:, 0]}, index=df.index)


# ---------------------------------------------------------------------------------------------------- data
def match_table(season: str) -> pd.DataFrame:
    sd = SeasonData(season)
    o = odds_mod.load_season(season)
    mapping = odds_mod.team_mapping(sorted(set(o["HomeTeam"]) | set(o["AwayTeam"])), sd.teams)
    o = o.assign(team_h=o["HomeTeam"].map(mapping), team_a=o["AwayTeam"].map(mapping))
    fx = sd.fixtures[["id", "event", "team_h", "team_a", "team_h_score", "team_a_score"]].rename(columns={"id": "fixture"})
    m = o.merge(fx, on=["team_h", "team_a"], how="inner").dropna(subset=["AvgH", "AvgD", "AvgA", "team_h_score", "team_a_score", "Avg>2.5", "Avg<2.5"])
    m["season"] = season
    return m


def model_lambdas() -> pd.DataFrame:
    f = pd.read_parquet(config.PROCESSED_DIR / "v2" / "stage2_frame.parquet", columns=["season", "k", "t", "team", "opp", "m_home", "m_lam_for", "m_lam_against"])
    f = f[(f["k"] == f["t"]) & f["m_lam_for"].notna()]
    g = f.groupby(["season", "t", "team", "opp", "m_home"]).agg(lf=("m_lam_for", "first"), la=("m_lam_against", "first")).reset_index()
    h = g[g["m_home"] == 1].rename(columns={"team": "team_h", "opp": "team_a", "t": "event", "lf": "lam_h_model", "la": "lam_a_model"})
    return h[["season", "event", "team_h", "team_a", "lam_h_model", "lam_a_model"]]


def poisson_ll(y: np.ndarray, lam: np.ndarray) -> np.ndarray:
    lam = np.clip(lam, 1e-3, None)
    return y * np.log(lam) - lam - gammaln(y + 1)


def rps(p: np.ndarray, outcome: np.ndarray) -> np.ndarray:
    cum_p = np.cumsum(p, axis=1)[:, :2]
    onehot = np.eye(3)[outcome]
    cum_o = np.cumsum(onehot, axis=1)[:, :2]
    return ((cum_p - cum_o) ** 2).sum(axis=1) / 2


def block(x: np.ndarray, ev: np.ndarray) -> dict:
    """Mean and block-bootstrap interval of a per-match paired difference, ordered by gameweek and averaged within a gameweek."""
    s = pd.Series(x).groupby(ev).mean().sort_index().to_numpy()
    iv = circular_block_bootstrap(s, block=4, n_boot=4000)
    return {"mean": float(np.mean(x)), "ci95": [iv.lo, iv.hi], "n_matches": int(len(x))}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    mt = pd.concat([match_table(s) for s in SEASONS], ignore_index=True)
    ml = model_lambdas()
    mt = mt.merge(ml, on=["season", "event", "team_h", "team_a"], how="left")
    res: dict = {"matches": int(len(mt)), "with_model_lambda": int(mt["lam_h_model"].notna().sum()), "by_season": mt.groupby("season").size().to_dict()}
    hg, ag = mt["team_h_score"].to_numpy(float), mt["team_a_score"].to_numpy(float)
    outcome = np.where(hg > ag, 0, np.where(hg == ag, 1, 2))
    over = ((hg + ag) >= 3).astype(float)
    # 1. de-margining
    dm: dict = {}
    P: dict = {}
    for name, fn in METHODS.items():
        p = demargin(mt, fn)
        P[name] = p
        p3 = p[["p_home", "p_draw", "p_away"]].to_numpy()
        ll3 = -np.log(np.clip(p3[np.arange(len(p3)), outcome], 1e-9, None))
        llo = -(over * np.log(p["p_over"]) + (1 - over) * np.log(1 - p["p_over"]))
        dm[name] = {"logloss_1x2": float(ll3.mean()), "rps_1x2": float(rps(p3, outcome).mean()), "logloss_over25": float(llo.mean()),
                    "_ll3": ll3, "_rps": rps(p3, outcome), "_llo": llo}
    base = dm["proportional"]
    res["demargin"] = {}
    for name, v in dm.items():
        res["demargin"][name] = {k: v[k] for k in ("logloss_1x2", "rps_1x2", "logloss_over25")}
        if name != "proportional":
            res["demargin"][name]["paired_vs_proportional"] = {m: block(v[f"_{m}"] - base[f"_{m}"], mt["event"].to_numpy()) for m in ("ll3", "rps", "llo")}
    # 2. Poisson lambdas implied by each method, compared with the team model on realised goals
    for name in METHODS:
        lam = np.array([odds_mod.implied_lambdas(a, b, c, d) for a, b, c, d in zip(P[name]["p_home"], P[name]["p_draw"], P[name]["p_away"], P[name]["p_over"], strict=True)])
        mt[f"lam_h_{name}"], mt[f"lam_a_{name}"] = lam[:, 0], lam[:, 1]
    ok = mt["lam_h_model"].notna()
    d = mt[ok].reset_index(drop=True)
    y = np.concatenate([d["team_h_score"], d["team_a_score"]]).astype(float)
    ev = np.concatenate([d["event"], d["event"]])
    seas = np.concatenate([d["season"], d["season"]])
    lam_model = np.concatenate([d["lam_h_model"], d["lam_a_model"]])
    res["team_goals"] = {"team_matches": int(len(y))}
    for name in METHODS:
        lam_mk = np.concatenate([d[f"lam_h_{name}"], d[f"lam_a_{name}"]])
        ll_m, ll_k = poisson_ll(y, lam_model), poisson_ll(y, lam_mk)
        res["team_goals"][name] = {"loglik_model": float(ll_m.mean()), "loglik_market": float(ll_k.mean()), "market_minus_model": block(ll_k - ll_m, ev)}
        # chronological blend weight (geometric blend of rates), expanding window, per split
        grid = np.linspace(0, 1, 21)
        for sp, (trs, tes) in SPLITS.items():
            tr, te = np.isin(seas, trs), seas == tes
            lls = [poisson_ll(y[tr], np.exp((1 - w) * np.log(lam_model[tr]) + w * np.log(lam_mk[tr]))).mean() for w in grid]
            w_hat = float(grid[int(np.argmax(lls))])
            lam_b = np.exp((1 - w_hat) * np.log(lam_model[te]) + w_hat * np.log(lam_mk[te]))
            res["team_goals"][name][f"split_{sp}"] = {"w_train": w_hat, "test_loglik_model": float(poisson_ll(y[te], lam_model[te]).mean()),
                                                      "test_loglik_market": float(poisson_ll(y[te], lam_mk[te]).mean()), "test_loglik_blend": float(poisson_ll(y[te], lam_b).mean()),
                                                      "blend_minus_model": block(poisson_ll(y[te], lam_b) - poisson_ll(y[te], lam_model[te]), ev[te]),
                                                      "market_minus_model": block(poisson_ll(y[te], lam_mk[te]) - poisson_ll(y[te], lam_model[te]), ev[te])}
    # 3. player level (lead 0): linear interpolation in the market weight between structural (w = 0) and structural_mkt (w = 0.75)
    fa = pd.read_parquet(config.PROCESSED_DIR / "backtest" / "forecasts_all.parquet", columns=["season", "k", "t", "player_id", "structural", "structural_mkt", "ridge", "actual", "lead", "element_type", "price"])
    fa = fa[(fa["lead"] == 0) & fa["ridge"].notna() & fa["structural_mkt"].notna()].copy()
    res["player_level"] = {"rows_lead0": int(len(fa))}
    grid = np.linspace(0, 1, 21)
    for sp, (trs, tes) in SPLITS.items():
        tr, te = fa[fa["season"].isin(trs)], fa[fa["season"] == tes]

        def ens(df, w):
            s = df["structural"] + (w / 0.75) * (df["structural_mkt"] - df["structural"])
            return 0.5 * s + 0.5 * df["ridge"]

        mse = [float(((ens(tr, w) - tr["actual"]) ** 2).mean()) for w in grid]
        w_hat = float(grid[int(np.argmin(mse))])
        e0, e1 = ens(te, 0.0), ens(te, w_hat)
        e75 = ens(te, 0.75)
        diff = ((e1 - te["actual"]) ** 2 - (e0 - te["actual"]) ** 2).groupby(te["k"]).mean().sort_index().to_numpy()
        iv = circular_block_bootstrap(diff, block=4, n_boot=4000)
        res["player_level"][f"split_{sp}"] = {"train": trs, "test": tes, "w_train": w_hat, "test_rmse_w0": float(np.sqrt(((e0 - te["actual"]) ** 2).mean())),
                                              "test_rmse_w_hat": float(np.sqrt(((e1 - te["actual"]) ** 2).mean())), "test_rmse_w075": float(np.sqrt(((e75 - te["actual"]) ** 2).mean())),
                                              "mse_diff_w_hat_minus_w0": {"mean": iv.mean, "ci95": [iv.lo, iv.hi], "n_gw": iv.n}}
        # decision metric: captain top-1 / top-3 and top-5 by price-matched transfer sets, w_hat vs w0 (lead 0)
        te = te.assign(f0=e0, f1=e1)
        c1, c3 = [], []
        for _, g in te.groupby("k"):
            a, r = g.nlargest(3, "f1"), g.nlargest(3, "f0")
            c1.append(a["actual"].iloc[0] - r["actual"].iloc[0])
            c3.append(a["actual"].mean() - r["actual"].mean())
        res["player_level"][f"split_{sp}"]["captain_top1_diff"] = block(np.asarray(c1), np.arange(len(c1)))
        res["player_level"][f"split_{sp}"]["captain_top3_diff"] = block(np.asarray(c3), np.arange(len(c3)))
    (OUT / "n_market.json").write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps({k: v for k, v in res.items() if k not in ("team_goals",)}, indent=1, default=float)[:3500])
    print(json.dumps(res["team_goals"], indent=1, default=float)[:3800])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
