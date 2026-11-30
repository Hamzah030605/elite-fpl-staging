"""Experiment C: a dedicated captaincy model, and an investigation of the naive points-per-game advantage.

Candidates (all scored on the same gameweeks, same candidate pool)
  naive_ppg, shrunk_ppg, structural, ensemble (control), calibrated ensemble (Experiment B finalist, if present),
  C1_blend    w * ensemble + (1 - w) * naive_ppg, w chosen on development data only,
  C2_ranker   ridge fitted on captain-pool rows only (target: realised points), walk-forward,
  C3_lambdarank  LightGBM LambdaRank grouped by gameweek, walk-forward, small trees, strong regularisation.
Candidate pools: the 20 most-owned players (Stage 1 definition, continuity) and the union of the 8 most-owned and the 8 best
by the control (a realistic shortlist).  Reported: realised points, regret against the pool oracle, top-1/top-3 hit rate,
within-pool rank correlation, effect sizes with block-bootstrap intervals and the minimum detectable effect.
"""
from __future__ import annotations

import sys
import time

import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from elitefpl.evaluation.bootstrap import paired_difference, summarise_power
from elitefpl.experiments import common as C
from elitefpl.experiments import metrics as M
from elitefpl.experiments import runner as R

FEATS = ["ensemble", "structural", "ridge", "naive_ppg", "shrunk_ppg", "f_last5_pts", "price", "selected", "m_lam_for", "m_opp_def", "m_home", "nfix", "c_p60", "c_xmins", "f_season_min"]


def pool_rows(df, pool="selected20"):
    d = df[df["lead"] == 0]
    keep = []
    for _, g in d.groupby(["season", "k"]):
        cand = g.nlargest(20, "selected") if pool == "selected20" else g.loc[g.nlargest(8, "selected").index.union(g.nlargest(8, "ensemble").index)]
        keep.append(cand.index)
    return df.loc[np.concatenate([i.to_numpy() for i in keep])]


def walk_forward_pool(df, pool_idx, fit_predict, block=5, min_train=300):
    """Train on pool rows of earlier gameweeks only; predict pool rows. Returns a Series aligned to df.index (NaN outside the pool)."""
    p = C.add_time(df.loc[pool_idx])
    out = pd.Series(np.nan, index=df.index)
    for _, test_idx, train_idx in C.outer_blocks(p, block):
        if len(train_idx) < min_train:
            continue
        out.loc[test_idx] = fit_predict(p.loc[train_idx], p.loc[test_idx])
    return out


def ridge_pool(tr, te):
    med = tr[FEATS].median()
    m = make_pipeline(StandardScaler(), Ridge(alpha=30.0)).fit(tr[FEATS].fillna(med).fillna(0), tr["actual"])
    return m.predict(te[FEATS].fillna(med).fillna(0))


def lambdarank_pool(tr, te):
    tr = tr.sort_values(["season_idx", "k"])
    med = tr[FEATS].median()
    grp = tr.groupby(["season_idx", "k"], sort=False).size().to_numpy()
    rel = tr.groupby(["season_idx", "k"], sort=False)["actual"].rank(pct=True, method="average").mul(4).round().astype(int).to_numpy()
    m = lgb.LGBMRanker(n_estimators=150, learning_rate=0.05, num_leaves=4, min_child_samples=30, subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
                       reg_lambda=10.0, verbose=-1, random_state=0)
    m.fit(tr[FEATS].fillna(med), rel, group=grp)
    return m.predict(te[FEATS].fillna(med))


def decompose_naive_advantage(tab: pd.DataFrame, df: pd.DataFrame) -> dict:
    d = (tab["naive_ppg"] - tab["ensemble"]).to_numpy()
    out = {"gameweeks": int(len(d)), "mean_diff": float(d.mean()), "sd_per_gw": float(d.std(ddof=1)), "effective_n": float(summarise_power(d)["effective_n"])}
    iv = paired_difference(tab["naive_ppg"], tab["ensemble"], block=4)
    out["ci95"] = [iv.lo, iv.hi]
    out["picks_identical_share"] = float((d == 0).mean())
    nz = d[d != 0]
    out["when_picks_differ"] = {"n": int(len(nz)), "mean_diff": float(nz.mean()) if len(nz) else None, "naive_better": int((nz > 0).sum()), "ensemble_better": int((nz < 0).sum()),
                                "sign_test_p": float(stats.binomtest(int((nz > 0).sum()), len(nz), 0.5).pvalue) if len(nz) else None}
    out["by_season"] = {s: {"n": int(len(g)), "mean_diff": float((g["naive_ppg"] - g["ensemble"]).mean())} for s, g in tab.groupby("season")}
    half = len(tab) // 2
    srt = tab.sort_values(["season", "k"])
    out["first_vs_second_half"] = [float((srt["naive_ppg"] - srt["ensemble"]).iloc[:half].mean()), float((srt["naive_ppg"] - srt["ensemble"]).iloc[half:].mean())]
    # what do the two models pick when they disagree? price / ownership / forecast gap
    d0 = df[df["lead"] == 0]
    rows = []
    for _, g in d0.groupby(["season", "k"]):
        cand = g.nlargest(20, "selected")
        a, b = cand["naive_ppg"].idxmax(), cand["ensemble"].idxmax()
        if a != b:
            rows.append({"naive_price": cand.at[a, "price"], "ens_price": cand.at[b, "price"], "naive_sel": cand.at[a, "selected"], "ens_sel": cand.at[b, "selected"],
                         "naive_pick_ens_rank": int(cand["ensemble"].rank(ascending=False)[a]), "ens_pick_naive_rank": int(cand["naive_ppg"].rank(ascending=False)[b]),
                         "naive_pick_fixture": cand.at[a, "m_lam_for"], "ens_pick_fixture": cand.at[b, "m_lam_for"], "naive_home": cand.at[a, "m_home"], "ens_home": cand.at[b, "m_home"]})
    r = pd.DataFrame(rows)
    out["disagreement_profile_mean"] = {c: float(r[c].mean()) for c in r.columns} if len(r) else {}
    return out


def main() -> int:
    t0 = time.time()
    df = C.load()
    bp = C.config.PROCESSED_DIR / "v2" / "expB_predictions.parquet"
    cal_name = None
    if bp.exists():  # the rank-changing calibrator of Experiment B (a global monotone map cannot change a captain pick)
        b = pd.read_parquet(bp)
        df = df.merge(b[["season", "k", "t", "player_id", "B2_linear_by_position"]].rename(columns={"B2_linear_by_position": "ens_calibrated"}), on=["season", "k", "t", "player_id"], how="left")
        cal_name = "ens_calibrated"
    df = C.add_time(df)
    dev = C.dev_mask(df)
    # C1 blend weight chosen on development data only
    d0 = df[(df["lead"] == 0) & dev].dropna(subset=["ensemble", "naive_ppg"])
    grid = np.linspace(0, 1, 11)
    blend_log = []
    for w in grid:
        tmp = d0.assign(blend=w * d0["ensemble"] + (1 - w) * d0["naive_ppg"])
        tab = M.captain_table(tmp, ["blend"], "selected20")
        blend_log.append({"w_ensemble": float(w), "dev_mean_captain_pts": float(tab["blend"].mean())})
    w_star = max(blend_log, key=lambda r: r["dev_mean_captain_pts"])["w_ensemble"]
    df["C1_blend"] = w_star * df["ensemble"] + (1 - w_star) * df["naive_ppg"]
    print("blend weight on ensemble chosen on dev:", w_star, flush=True)
    for pool in ("selected20", "union"):
        idx = pool_rows(df, pool).index
        df[f"C2_ranker__{pool}"] = walk_forward_pool(df, idx, ridge_pool)
        df[f"C3_lambdarank__{pool}"] = walk_forward_pool(df, idx, lambdarank_pool)
    base = ["ensemble", "naive_ppg", "shrunk_ppg", "structural", "fixture_ppg", "C1_blend"] + ([cal_name] if cal_name else [])
    res = {}
    for split in ("dev", "holdout"):
        mask = C.dev_mask(df) if split == "dev" else C.holdout_mask(df)
        d = df[mask]
        out = {}
        for pool in ("selected20", "union"):
            models = base + [f"C2_ranker__{pool}", f"C3_lambdarank__{pool}"]
            sub = d.dropna(subset=models)
            if split == "holdout":
                for f in ("C1_blend", f"C2_ranker__{pool}", f"C3_lambdarank__{pool}", "naive_ppg", *([cal_name] if cal_name else [])):
                    C.register_holdout_use(f"C_captaincy_{pool}", f, {"w_star": w_star, "models": models})
            tab = M.captain_table(sub, models, pool)
            out[pool] = {"summary": M.captain_summary(tab, models, "ensemble", 0.3), "table_rows": int(len(tab))}
            if pool == "selected20":
                out["naive_advantage"] = decompose_naive_advantage(tab, sub)
            print(f"--- {split} / {pool}")
            print(out[pool]["summary"].round(3).drop(columns=["ci95"], errors="ignore").to_string(index=False), flush=True)
        res[split] = out
    R.save("expC", {"split": "both", "rows": int(len(df)), "models": base, "control": "ensemble", "dev": {k: ({"summary": v["summary"], "rows": v["table_rows"]} if k in ("selected20", "union") else v) for k, v in res["dev"].items()},
                    "holdout": {k: ({"summary": v["summary"], "rows": v["table_rows"]} if k in ("selected20", "union") else v) for k, v in res["holdout"].items()}},
           {"blend_selection_log": blend_log, "w_ensemble_chosen_on_dev": w_star, "calibrated_model": cal_name, "seconds": round(time.time() - t0)})
    print("done", round(time.time() - t0), "s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
