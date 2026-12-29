"""Workstream D prep: assemble the walk-forward forecast frame (all historical analogues of the live engines)
and build the points-per-minute baseline with NESTED rolling selection of its two hyper-parameters.
Read-only on repo data. Output: scratch parquet."""
import numpy as np, pandas as pd, sys, json
from pathlib import Path
from elitefpl.evaluation.nested import add_time, nested_select

ROOT = Path.home() / "elite-fpl-staging-2"
SCR = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/audit2/D")
OUT = ROOT / "docs/v10/model_risk_audit/D"
key = ["season", "k", "t", "player_id"]

d = pd.read_parquet(ROOT / "data/processed/backtest/forecasts_all.parquet")
s2 = pd.read_parquet(ROOT / "data/processed/v2/forecasts_s2.parquet", columns=key + ["naive_ppg", "fixture_ppg", "ens_A1_global"])
ed = pd.read_parquet(ROOT / "data/processed/v2/expD_predictions.parquet", columns=key + ["ens_D4_stacked", "D4_stacked"])
ea = pd.read_parquet(ROOT / "data/processed/v2/expA_predictions.parquet", columns=key + ["A1_global"])
d = d.merge(s2, on=key, how="left").merge(ed, on=key, how="left").merge(ea, on=key, how="left")
d = add_time(d)

# ---- points-per-minute model (past data only: every input is a pre-deadline rolling feature) ----
pos_mu = {}
cur = (d["f_season_ppm"] / d["f_season_min"].where(d["f_season_min"] > 0)).clip(0, 0.3)
Mcur = d["f_season_min"] * d["f_n_matches"]
# cross-sectional, minutes-weighted position mean at the same forecast snapshot (season,k,pos): pre-deadline information only
tmp = pd.DataFrame({"season": d.season, "k": d.k, "pos": d.element_type, "pts": d["f_season_ppm"] * d["f_n_matches"], "min": Mcur})
g = tmp.drop_duplicates()  # not unique per player, so recompute with player-level uniqueness below
snap = d.drop_duplicates(["season", "k", "player_id"])
sn = pd.DataFrame({"season": snap.season, "k": snap.k, "pos": snap.element_type, "pts": snap["f_season_ppm"] * snap["f_n_matches"], "min": Mcur.loc[snap.index]})
mu = sn.groupby(["season", "k", "pos"]).apply(lambda x: x.pts.sum() / max(x["min"].sum(), 1.0)).rename("pos_ppmin").reset_index()
d = d.merge(mu, left_on=["season", "k", "element_type"], right_on=["season", "k", "pos"], how="left").drop(columns="pos")
d["pos_ppmin"] = d["pos_ppmin"].fillna(0.06)
prev_min = d["f_prev_min"] * 38
prev_pp = (d["f_prev_ppm"] / d["f_prev_min"].where(d["f_prev_min"] > 0)).clip(0, 0.3)
d["_cur"] = cur.fillna(d["pos_ppmin"]); d["_Mcur"] = Mcur.fillna(0)
d["_prior"] = np.where(prev_min >= 450, (prev_pp * prev_min + 450 * d["pos_ppmin"]) / (prev_min + 450), d["pos_ppmin"])
d["_prior"] = pd.Series(d["_prior"]).fillna(d["pos_ppmin"]).values

CANDS = [(K, w) for K in (300, 900, 2700) for w in (0.5, 1.0)]
def predict(df, c):
    K, w = c
    pp = (df["_cur"] * df["_Mcur"] + K * df["_prior"]) / (df["_Mcur"] + K)
    xm = w * df["f_last5_min"] + (1 - w) * df["f_season_min"]
    return (pp * xm * df["nfix"]).to_numpy()
d["_grp"] = d["element_type"].astype(str)
pred, log = nested_select(d, CANDS, predict, group="_grp")
d["ppmin"] = pred
log["chosen"] = log["chosen"].astype(str)
log.to_csv(OUT / "d01_ppmin_nested_choices.csv", index=False)
print(log.groupby(["group", "chosen"]).size().unstack(fill_value=0))
keep = key + ["element_type", "price", "nfix", "actual", "selected", "season_idx", "lead", "time", "target_time",
              "structural", "structural_mkt", "ridge", "ridge_plus", "hybrid", "ensemble", "ensemble_mkt", "ensemble_plus", "ensemble_mkt_plus",
              "ens_A1_global", "ens_D4_stacked", "D4_stacked", "A1_global", "fixture_ppg", "ppg", "last5", "naive_ppg", "ppmin",
              "c_att_mult", "c_def_mult", "c_xmins", "c_p_start_fx", "f_season_min", "f_last5_min"]
d[keep].to_parquet(SCR / "frame.parquet")
x = d.dropna(subset=["ridge", "ppmin"])
print(len(d), len(x), "RMSE ppmin", np.sqrt(((x.actual - x.ppmin) ** 2).mean()), "ppg", np.sqrt(((x.actual - x.ppg) ** 2).mean()), "ens", np.sqrt(((x.actual - x.ensemble) ** 2).mean()))
