"""Experiment A: fixture-aware ridge.

The production ridge is fixture-blind (its only fixture input is the number of fixtures). Variants add the structural model's
per-fixture quantities (home, expected goals for/against, clean-sheet probability, own/opponent strength), fitted globally,
per position, and per position with the structural forecast as a stacked input. Regularisation is chosen on development data
only; the holdout is read once for the declared finalist.
"""
from __future__ import annotations

import sys
import time

import numpy as np
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from elitefpl.experiments import common as C
from elitefpl.experiments import runner as R

F0 = C.RIDGE_FEATURES
FX = ["m_home", "m_lam_for", "m_lam_against", "m_p_cs", "m_own_att", "m_own_def", "m_opp_att", "m_opp_def", "x_lam_for", "x_lam_against", "x_p_cs"]
ALPHAS = [1.0, 10.0, 100.0]
VARIANTS = {"A1_global": (F0 + FX, False), "A2_by_position": (F0 + FX, True), "A3_by_position_stacked": (F0 + FX + ["structural"], True)}


def fit_predict(features, by_pos, alpha):
    def one(tr, te):
        med = tr[features].median()
        pipe = make_pipeline(StandardScaler(), Ridge(alpha=alpha)).fit(tr[features].fillna(med).fillna(0), tr["actual"])
        return pipe.predict(te[features].fillna(med).fillna(0))

    def fp(tr, te):
        if not by_pos:
            return one(tr, te)
        out = np.full(len(te), np.nan)
        for et in (1, 2, 3, 4):
            ti, ei = tr[tr["element_type"] == et], (te["element_type"] == et).to_numpy()
            if ei.any() and len(ti) > 300:
                out[ei] = one(ti, te[ei])
        return out
    return fp


def main() -> int:
    t0 = time.time()
    df = C.load()
    for c in ("lam_for", "lam_against", "p_cs"):
        df[f"x_{c}"] = df["nfix"] * df[f"m_{c}"]
    dev = C.dev_mask(df)
    sel_rows = dev & df["ridge"].notna() & df["ensemble"].notna()
    log, chosen = [], {}
    for name, (feats, by_pos) in VARIANTS.items():
        best = None
        for a in ALPHAS:
            col = f"{name}__a{a:g}"
            df[col] = C.walk_forward(df, fit_predict(feats, by_pos, a))
            ok = sel_rows & df[col].notna()
            rmse = float(np.sqrt(((df.loc[ok, col] - df.loc[ok, "actual"]) ** 2).mean()))
            ens = 0.5 * df.loc[ok, "structural"] + 0.5 * df.loc[ok, col]
            rmse_ens = float(np.sqrt(((ens - df.loc[ok, "actual"]) ** 2).mean()))
            log.append({"variant": name, "alpha": a, "dev_rmse_standalone": rmse, "dev_rmse_in_ensemble": rmse_ens, "rows": int(ok.sum())})
            if best is None or rmse_ens < best[1]:
                best = (a, rmse_ens)
        chosen[name] = best[0]
        df[name] = df[f"{name}__a{best[0]:g}"]
        df[f"ens_{name}"] = 0.5 * df["structural"] + 0.5 * df[name]
        print(name, "alpha", best[0], f"dev RMSE in ensemble {best[1]:.4f}", flush=True)
    base_rmse = float(np.sqrt(((df.loc[sel_rows, "ensemble"] - df.loc[sel_rows, "actual"]) ** 2).mean()))
    print("control ensemble dev RMSE on the same rows", round(base_rmse, 4))
    models = ["ensemble", "ridge", "structural", "naive_ppg", *VARIANTS, *[f"ens_{v}" for v in VARIANTS]]
    # evaluate on rows where every compared model exists
    common = df.dropna(subset=models)
    dev_res = R.evaluate_bundle(common, models, "dev")
    R.show(dev_res)
    R.save("expA_dev", dev_res, {"alpha_chosen_on_dev": chosen, "selection_log": log, "control_dev_rmse_on_selection_rows": base_rmse, "seconds": round(time.time() - t0)})
    # finalist declared from development only: the ensemble variant with the lowest development ensemble RMSE
    fin = min(VARIANTS, key=lambda v: min(r["dev_rmse_in_ensemble"] for r in log if r["variant"] == v))
    print("finalist (declared from dev data only):", f"ens_{fin}")
    hold_models = ["ensemble", "ridge", "structural", "naive_ppg", fin, f"ens_{fin}"]
    hold = R.evaluate_bundle(df.dropna(subset=hold_models), hold_models, "holdout", experiment="A_fixture_ridge", cfg={"alpha": chosen, "variants": list(VARIANTS), "finalist": fin}, finalists=[fin, f"ens_{fin}"])
    R.show(hold)
    R.save("expA_holdout", hold, {"finalist": fin, "alpha_chosen_on_dev": chosen})
    df[[*C.MODEL_COLS, *VARIANTS, *[f"ens_{v}" for v in VARIANTS]]].assign(season=df["season"], k=df["k"], t=df["t"], player_id=df["player_id"]).to_parquet(C.config.PROCESSED_DIR / "v2" / "expA_predictions.parquet")
    print("done", round(time.time() - t0), "s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
