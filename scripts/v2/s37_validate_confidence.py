"""S3.7 validation: is the stated confidence in the captain choice calibrated?

For every historical gameweek, among the five best players by the control ensemble (single fixture, a realistic shortlist), the pick is the best
forecast and the alternative the runner-up. The confidence model states P(pick scores more than the runner-up) and the expected advantage.
Checked against what happened: reliability of P, Brier score against a constant-variance baseline, whether 'material' calls win more often than
'statistical ties', and the calibration of the expected advantage. Models are fitted walk-forward (earlier gameweeks only).
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

from elitefpl.experiments import common as C
from elitefpl.experiments import mc_calibration as MC
from elitefpl.experiments import minutes as MN

N_SIM = 12000
TIE = 0.5


def main() -> int:
    t0 = time.time()
    df = C.load()
    dp = pd.read_parquet(C.config.PROCESSED_DIR / "v2" / "expD_predictions.parquet")[["season", "k", "t", "player_id", "d_p0"]]
    df = df.merge(dp, on=["season", "k", "t", "player_id"], how="left")
    sp0 = MN.structural_class_probs(df.assign(c_p60=df["c_p60"].fillna(0.5), c_pts_app=df["c_pts_app"].fillna(1.0)))[:, 0]
    df["p_abs"] = df["d_p0"].fillna(pd.Series(sp0, index=df.index)).clip(0.0, 0.97)
    df = C.add_time(df.reset_index(drop=True))
    base = df[(df["lead"] == 0) & (df["nfix"] == 1) & df["ensemble"].notna() & df["actual_minutes"].notna()]
    rows = []
    for (s_idx, _b), blk in base.groupby(["season_idx", (base["k"] - 3) // 5]):
        cutoff = s_idx * 100 + blk["k"].min()
        train = base[base["target_time"] < cutoff]
        if len(train) < 5000:
            continue
        marg = MC.Marginals(mode="ens").fit(train, "ensemble", "p_abs")
        rho = MC.fit_correlations(train, marg, "ensemble", "p_abs")
        for (s, k), g in blk.groupby(["season", "k"]):
            pool = g.nlargest(5, "ensemble").reset_index(drop=True)
            if len(pool) < 5:
                continue
            mu, pa = pool["ensemble"].to_numpy(), pool["p_abs"].to_numpy()
            pmf = marg.pmf(pool["element_type"].to_numpy().astype(int), mu, pa)
            if np.isnan(pmf).any():
                continue
            Y = MC.draw_joint(pool, pmf, pa, rho, N_SIM, seed=7)
            d = 2 * (Y[:, 0] - Y[:, 1])
            real = 2 * (pool.at[0, "actual"] - pool.at[1, "actual"])
            rows.append({"season": s, "k": int(k), "p_better": float((d > 0).mean() + 0.5 * (d == 0).mean()), "adv": float(d.mean()), "sd": float(d.std()), "real": float(real),
                         "win": 1.0 if real > 0 else (0.5 if real == 0 else 0.0), "forecast_gap": float(2 * (mu[0] - mu[1]))})
    t = pd.DataFrame(rows)
    t["split"] = np.where(C.holdout_mask(t), "former_holdout", "development")
    # baseline: constant outcome sd of 8 points for the doubled difference
    t["p_naive"] = norm.cdf(t["forecast_gap"] / 8.0)
    out = {"gameweeks": len(t)}
    for sp, g in list(t.groupby("split")) + [("all", t)]:
        bins = pd.cut(g["p_better"], [0, 0.5, 0.55, 0.6, 0.7, 1.0], include_lowest=True)
        rel = g.groupby(bins, observed=True).agg(pred=("p_better", "mean"), obs=("win", "mean"), n=("win", "size")).reset_index(drop=True)
        tie = (g["adv"].abs() < TIE)
        out[sp] = {"n": int(len(g)), "mean_p_better": float(g["p_better"].mean()), "win_rate": float(g["win"].mean()), "brier_model": float(((g["p_better"] - g["win"]) ** 2).mean()),
                   "brier_naive_constant_sd": float(((g["p_naive"] - g["win"]) ** 2).mean()), "brier_always_0.5": float(((0.5 - g["win"]) ** 2).mean()), "reliability": rel.round(3).to_dict(orient="records"),
                   "advantage_pred_mean": float(g["adv"].mean()), "advantage_realised_mean": float(g["real"].mean()), "tie_share": float(tie.mean()),
                   "win_rate_when_tie": float(g.loc[tie, "win"].mean()) if tie.any() else None, "win_rate_when_material": float(g.loc[~tie, "win"].mean()) if (~tie).any() else None,
                   "realised_advantage_when_material": float(g.loc[~tie, "real"].mean()) if (~tie).any() else None, "predicted_advantage_when_material": float(g.loc[~tie, "adv"].mean()) if (~tie).any() else None}
        print(sp, json.dumps({k: v for k, v in out[sp].items() if k != "reliability"}, default=float))
        print(rel.round(3).to_string(index=False), flush=True)
    p = Path(C.config.PROJECT_ROOT, "docs", "v2", "stage3")
    p.mkdir(exist_ok=True)
    (p / "s37_confidence_validation.json").write_text(json.dumps({**out, "seconds": round(time.time() - t0)}, indent=2, default=float))
    return 0


if __name__ == "__main__":
    sys.exit(main())
