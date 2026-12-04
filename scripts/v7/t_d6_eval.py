#!/usr/bin/env python3
"""Stage 7, Experiment T: pre-registered historical checks for the odds-blend challenger D6. Run once.

T1 clean-sheet probability (team level): model p_cs, market-implied exp(-lambda_opp), and the pre-registered blend (w = 0.75 on the rates), log-loss and Brier.
T2 home advantage: predicted and realised mean goal difference, model against market.
T3 value of late market information: closing-odds-implied rates against pre-match-average rates (an upper bound; closing odds are never an input).
T4 D6 = 0.5 x structural_mkt + 0.5 x ridge against the control ensemble and frozen-D4's archived stack, lead 0, three seasons: RMSE (also by position), captain and transfer metrics.
Splits as in Experiment N. Output docs/v7/stage7/t_d6_eval.json
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.data import odds as odds_mod
from elitefpl.evaluation.bootstrap import circular_block_bootstrap

spec = importlib.util.spec_from_file_location("n_market", Path(__file__).resolve().parents[1] / "v6" / "n_market.py")
NM = importlib.util.module_from_spec(spec)
spec.loader.exec_module(NM)
OUT = Path(config.PROJECT_ROOT, "docs", "v7", "stage7")
W = 0.75
SPLITS = NM.SPLITS


def lam_from(df: pd.DataFrame, cols: list[str]) -> np.ndarray:
    q3 = 1 / df[cols[:3]].astype(float).to_numpy()
    q2 = 1 / df[cols[3:]].astype(float).to_numpy()
    p3 = q3 / q3.sum(axis=1, keepdims=True)
    p2 = q2 / q2.sum(axis=1, keepdims=True)
    return np.array([odds_mod.implied_lambdas(a, b, c, d) for (a, b, c), d in zip(p3, p2[:, 0], strict=True)])


def model_table() -> pd.DataFrame:
    f = pd.read_parquet(config.PROCESSED_DIR / "v2" / "stage2_frame.parquet", columns=["season", "k", "t", "team", "opp", "m_home", "m_lam_for", "m_lam_against", "m_p_cs"])
    f = f[(f["k"] == f["t"]) & f["m_lam_for"].notna()]
    g = f.groupby(["season", "t", "team", "opp", "m_home"]).agg(lf=("m_lam_for", "first"), la=("m_lam_against", "first"), pcs=("m_p_cs", "first")).reset_index()
    h = g[g["m_home"] == 1].rename(columns={"team": "team_h", "opp": "team_a", "t": "event", "lf": "lh", "la": "la_", "pcs": "pcs_h"})
    a = g[g["m_home"] == 0].rename(columns={"team": "team_a", "opp": "team_h", "t": "event", "pcs": "pcs_a"})[["season", "event", "team_h", "team_a", "pcs_a"]]
    return h[["season", "event", "team_h", "team_a", "lh", "la_", "pcs_h"]].merge(a, on=["season", "event", "team_h", "team_a"], how="inner")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    mt = pd.concat([NM.match_table(s) for s in NM.SEASONS], ignore_index=True)
    mt = mt.merge(model_table(), on=["season", "event", "team_h", "team_a"], how="inner").reset_index(drop=True)
    pre = lam_from(mt, ["AvgH", "AvgD", "AvgA", "Avg>2.5", "Avg<2.5"])
    clo = lam_from(mt, ["AvgCH", "AvgCD", "AvgCA", "AvgC>2.5", "AvgC<2.5"])
    h, a = mt["team_h_score"].to_numpy(float), mt["team_a_score"].to_numpy(float)
    ev, seas = mt["event"].to_numpy(), mt["season"].to_numpy()
    res: dict = {"matches": int(len(mt)), "w": W}
    # T1 clean sheets (team level, two rows per match)
    cs = np.concatenate([(a == 0), (h == 0)]).astype(float)
    p_model = np.concatenate([mt["pcs_h"], mt["pcs_a"]]).clip(1e-4, 1 - 1e-4)
    lam_opp_model = np.concatenate([mt["la_"], mt["lh"]])  # model's own rate against: for home team the away rate and vice versa
    lam_opp_mkt = np.concatenate([pre[:, 1], pre[:, 0]])
    lam_opp_blend = W * lam_opp_mkt + (1 - W) * lam_opp_model
    p_mkt = np.exp(-lam_opp_mkt).clip(1e-4, 1 - 1e-4)
    p_blend = np.exp(-lam_opp_blend).clip(1e-4, 1 - 1e-4)
    p_poisson_model = np.exp(-lam_opp_model).clip(1e-4, 1 - 1e-4)
    ll = lambda p: -(cs * np.log(p) + (1 - cs) * np.log(1 - p))  # noqa: E731
    br = lambda p: (p - cs) ** 2  # noqa: E731
    evx, sx = np.concatenate([ev, ev]), np.concatenate([seas, seas])
    t1 = {"team_matches": int(len(cs)), "clean_sheet_rate": float(cs.mean()), "mean_p": {"model_pcs": float(p_model.mean()), "poisson_of_model_rate": float(p_poisson_model.mean()), "market": float(p_mkt.mean()), "blend": float(p_blend.mean())}}
    # NOTE: the structural model's m_p_cs is a *player-level* probability, exp(-lambda x share of the match on the pitch): higher by construction, so it is not a full-match
    # team clean-sheet probability and is listed only for reference. The like-for-like comparison is exp(-lambda) with the model's rate, the market's rate and the blend.
    for name, p in (("model_pcs_player_level_not_comparable", p_model), ("poisson_of_model_rate", p_poisson_model), ("market", p_mkt), ("blend_w075", p_blend)):
        t1[name] = {"logloss": float(ll(p).mean()), "brier": float(br(p).mean())}
    for name, p in (("market", p_mkt), ("blend_w075", p_blend)):
        t1[f"{name}_minus_model_poisson_logloss"] = NM.block(ll(p) - ll(p_poisson_model), evx)
        t1[f"{name}_minus_model_poisson_logloss_by_season"] = {s: NM.block((ll(p) - ll(p_poisson_model))[sx == s], evx[sx == s]) for s in NM.SEASONS}
    res["T1_clean_sheet"] = t1
    # T2 home advantage
    gd = h - a
    res["T2_home_advantage"] = {"realised_mean_goal_difference": float(gd.mean()), "model_mean_pred": float((mt["lh"] - mt["la_"]).mean()), "market_mean_pred": float((pre[:, 0] - pre[:, 1]).mean()),
                                "realised_home_goals": float(h.mean()), "realised_away_goals": float(a.mean()), "model_home_goals": float(mt["lh"].mean()), "model_away_goals": float(mt["la_"].mean()),
                                "market_home_goals": float(pre[:, 0].mean()), "market_away_goals": float(pre[:, 1].mean()),
                                "by_season": {s: {"realised_gd": float(gd[seas == s].mean()), "model_gd": float((mt["lh"] - mt["la_"])[seas == s].mean()), "market_gd": float((pre[seas == s, 0] - pre[seas == s, 1]).mean())} for s in NM.SEASONS}}
    # T3 late information
    y = np.concatenate([h, a])
    lp, lc = np.concatenate([pre[:, 0], pre[:, 1]]), np.concatenate([clo[:, 0], clo[:, 1]])
    res["T3_closing_vs_prematch"] = {"loglik_prematch": float(NM.poisson_ll(y, lp).mean()), "loglik_closing": float(NM.poisson_ll(y, lc).mean()),
                                     "closing_minus_prematch": NM.block(NM.poisson_ll(y, lc) - NM.poisson_ll(y, lp), np.concatenate([ev, ev])),
                                     "note": "closing odds are set after the deadline for most matches; this is an upper bound on what late market movement could add, not an input"}
    # T4 D6 at lead 0
    d5 = pd.read_parquet(config.PROCESSED_DIR / "v5" / "d5_frame_probs.parquet", columns=["season", "k", "t", "lead", "player_id", "element_type", "structural", "ridge", "ensemble", "ens_D4_stacked", "actual"])
    fa = pd.read_parquet(config.PROCESSED_DIR / "backtest" / "forecasts_all.parquet", columns=["season", "k", "t", "player_id", "lead", "structural_mkt", "price"])
    d = d5[(d5["lead"] == 0)].merge(fa[fa["lead"] == 0][["season", "k", "t", "player_id", "structural_mkt", "price"]], on=["season", "k", "t", "player_id"], how="inner")
    d = d[d["ridge"].notna() & d["structural_mkt"].notna() & d["ens_D4_stacked"].notna()].copy()
    d["D6"] = 0.5 * d["structural_mkt"] + 0.5 * d["ridge"]
    d["gwkey"] = d["season"] + "-" + d["k"].astype(int).astype(str).str.zfill(2)
    t4: dict = {"rows": int(len(d))}
    for s in (*NM.SEASONS, "all"):
        g = d if s == "all" else d[d["season"] == s]
        row = {"n": int(len(g))}
        for m in ("ensemble", "ens_D4_stacked", "D6"):
            row[f"rmse_{m}"] = float(np.sqrt(((g[m] - g["actual"]) ** 2).mean()))
        for m in ("ens_D4_stacked", "D6"):
            diff = ((g[m] - g["actual"]) ** 2 - (g["ensemble"] - g["actual"]) ** 2).groupby(g["gwkey"]).mean().sort_index().to_numpy()
            iv = circular_block_bootstrap(diff, block=4, n_boot=4000)
            row[f"mse_{m}_minus_control"] = {"mean": iv.mean, "ci95": [iv.lo, iv.hi], "n_gw": iv.n}
            cap1, cap3, tr5 = [], [], []
            for _, gg in g.groupby("gwkey"):
                r, x = gg.nlargest(3, "ensemble"), gg.nlargest(3, m)
                cap1.append(x["actual"].iloc[0] - r["actual"].iloc[0])
                cap3.append(x["actual"].mean() - r["actual"].mean())
            for _, gg in g.groupby(["gwkey", "element_type"]):
                med = gg.nlargest(20, "ensemble")["price"].median()
                pool = gg[(gg["price"] - med).abs() <= 1.0]
                tr5.append(pool.nlargest(5, m)["actual"].sum() - pool.nlargest(5, "ensemble")["actual"].sum())
            row[f"{m}_captain_top1_minus_control"] = NM.block(np.array(cap1), np.arange(len(cap1)))
            row[f"{m}_captain_top3_minus_control"] = NM.block(np.array(cap3), np.arange(len(cap3)))
            row[f"{m}_transfer_top5_minus_control"] = NM.block(np.array(tr5), np.arange(len(tr5)))
        row["rmse_by_position_control_vs_D6"] = {int(p): [float(np.sqrt(((gp["ensemble"] - gp["actual"]) ** 2).mean())), float(np.sqrt(((gp["D6"] - gp["actual"]) ** 2).mean()))] for p, gp in g.groupby("element_type")}
        t4[s] = row
    res["T4_D6_lead0"] = t4
    (OUT / "t_d6_eval.json").write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps({k: res[k] for k in ("matches", "T1_clean_sheet", "T2_home_advantage", "T3_closing_vs_prematch")}, indent=1, default=float)[:5000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
