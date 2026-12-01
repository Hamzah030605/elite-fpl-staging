"""S3.6 Optimisation-induced selection bias: how much do forecasts of *selected* players overstate (or understate) realised points, and does
hierarchical shrinkage or bootstrap re-estimation help decisions? Development evidence only (the old holdout is development evidence now).

R0 control ensemble
R1 partially pooled linear calibration by position x exposure bin (empirical-Bayes shrinkage of each cell's slope towards its position's slope)
R2 bagged ridge: average of the production ridge refitted on 15 bootstrap resamples of the earlier data, blended 50/50 with the structural forecast
R3 universal haircut (NEGATIVE CONTROL, not a candidate): subtract the earlier-data mean optimism of the top-15 from the top-15 of each gameweek
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from elitefpl.experiments import common as C
from elitefpl.experiments import metrics as M

BINS = [-1, 3, 7, 15, 99]
KAPPA = 2000.0
B = 15


def r1(tr, te):
    tr = tr.dropna(subset=["ensemble"])
    out = np.full(len(te), np.nan)
    for et in (1, 2, 3, 4):
        t = tr[tr["element_type"] == et]
        if len(t) < 500:
            continue
        b_pos, a_pos = np.polyfit(t["ensemble"], t["actual"], 1)
        te_et = te["element_type"] == et
        tb = pd.cut(t["f_n_matches"].fillna(0), BINS, labels=False)
        for bi in range(len(BINS) - 1):
            g = t[tb == bi]
            sel = (te_et & (pd.cut(te["f_n_matches"].fillna(0), BINS, labels=False) == bi)).to_numpy()
            if not sel.any():
                continue
            if len(g) > 50:
                b_c, a_c = np.polyfit(g["ensemble"], g["actual"], 1)
                w = len(g) / (len(g) + KAPPA)
                b, a = w * b_c + (1 - w) * b_pos, w * a_c + (1 - w) * a_pos
            else:
                b, a = b_pos, a_pos
            out[sel] = a + b * te.loc[sel, "ensemble"].to_numpy()
    return out


def r2(tr, te):
    rng = np.random.default_rng(0)
    tr = tr.dropna(subset=["actual"])
    X, y = tr[C.RIDGE_FEATURES].fillna(0).to_numpy(), tr["actual"].to_numpy()
    Xt = te[C.RIDGE_FEATURES].fillna(0)
    preds = []
    for _ in range(B):
        ix = rng.integers(0, len(tr), len(tr))
        m = make_pipeline(StandardScaler(), Ridge(alpha=10.0)).fit(X[ix], y[ix])
        preds.append(m.predict(Xt))
    return 0.5 * te["structural"].to_numpy() + 0.5 * np.mean(preds, axis=0)


def r3(tr, te):
    tr = tr.dropna(subset=["ensemble"])
    t0 = tr[tr["lead"] == 0]
    if t0.groupby(["season", "k"]).ngroups < 5:
        return np.full(len(te), np.nan)
    top = t0.groupby(["season", "k"]).apply(lambda g: (g.nlargest(15, "ensemble")["actual"] - g.nlargest(15, "ensemble")["ensemble"]).mean(), include_groups=False)
    optimism = float(top.mean())  # realised minus forecast of the top-15 on earlier data (negative = forecasts were too high)
    out = te["ensemble"].to_numpy().copy()
    rank = te.groupby(["season", "k", "t"])["ensemble"].rank(ascending=False, method="first").to_numpy()
    out[rank <= 15] += optimism  # a universal haircut (or lift) applied to whatever is top-15
    return out


def main() -> int:
    t0 = time.time()
    df = C.load()
    for name, fn in (("R1_pooled_calibration", r1), ("R2_bagged_ridge", r2), ("R3_haircut_negative_control", r3)):
        df[name] = C.walk_forward(df, fn)
        print(name, "fitted", round(time.time() - t0), "s", flush=True)
    cols = ["ensemble", "R1_pooled_calibration", "R2_bagged_ridge", "R3_haircut_negative_control"]
    d = df.dropna(subset=cols)
    res = {}
    for label, mask in (("development_2023-24_to_2025-26_GW19", C.dev_mask(d)), ("former_holdout_2025-26_GW20+_and_2026-27", C.holdout_mask(d))):
        x = d[mask]
        acc = M.accuracy(x, cols, "ensemble")
        top = M.topn_calibration(x, cols, ns=(15,), premium_price=10.0)
        cap = M.captain_summary(M.captain_table(x, cols, "selected20"), cols, "ensemble")
        lin = M.lineup_summary(M.lineup_table(x, cols), cols, "ensemble")
        res[label] = {"accuracy": json.loads(acc.to_json(orient="records")), "top15_calibration": json.loads(top.to_json(orient="records")), "captaincy": json.loads(cap.to_json(orient="records")),
                      "lineup": json.loads(lin.to_json(orient="records"))}
        print("---", label)
        print(acc[["model", "rmse", "bias", "rmse_minus_control"]].round(4).to_string(index=False))
        print(top[top["group"] == "top15"][["model", "forecast", "actual", "bias_actual_minus_forecast", "ci95"]].round(3).to_string(index=False))
        print(cap[["model", "mean_pts", "minus_control", "ci95"]].round(3).to_string(index=False))
        print(lin[["model", "mean_pts", "minus_control", "ci95"]].round(3).to_string(index=False), flush=True)
    out = Path(C.config.PROJECT_ROOT, "docs", "v2", "stage3")
    out.mkdir(exist_ok=True)
    (out / "s36_selection_bias.json").write_text(json.dumps({"results": res, "seconds": round(time.time() - t0)}, indent=2, default=float))
    return 0


if __name__ == "__main__":
    sys.exit(main())
