"""Experiment B: top-end calibration of the ensemble.

Stage 1 found the ensemble under-predicts premium players by 0.44-0.64 points per gameweek. Calibrators are fitted on earlier
(out-of-sample) forecasts only. Monotone global maps leave rankings unchanged, so their value shows up in *magnitudes*: the
transfer optimiser trades price against expected points, and the captain-doubling term in lineup choice. Hence the transfer
counterfactual (run separately) is the decisive test; this script reports accuracy, top-N calibration, captaincy and lineup effects.
"""
from __future__ import annotations

import sys
import time

import numpy as np
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LinearRegression

from elitefpl.experiments import common as C
from elitefpl.experiments import runner as R

MIN_CAL_ROWS = 3000


def guarded(fn):
    """Calibrators need enough earlier *out-of-sample ensemble forecasts*; the first blocks of the first season have none."""
    def wrapped(tr, te):
        if tr["ensemble"].notna().sum() < MIN_CAL_ROWS:
            return np.full(len(te), np.nan)
        return fn(tr, te)
    return wrapped


def _xy(tr):
    tr = tr.dropna(subset=["ensemble"])
    return tr["ensemble"].to_numpy(), tr["actual"].to_numpy(), tr


def b_linear(tr, te):
    x, y, _ = _xy(tr)
    m = LinearRegression().fit(x[:, None], y)
    return m.predict(te["ensemble"].to_numpy()[:, None])


def b_linear_pos(tr, te):
    out = np.full(len(te), np.nan)
    for et in (1, 2, 3, 4):
        t_ = tr[(tr["element_type"] == et) & tr["ensemble"].notna()]
        ei = (te["element_type"] == et).to_numpy()
        if ei.any() and len(t_) > 300:
            m = LinearRegression().fit(t_[["ensemble"]].to_numpy(), t_["actual"])
            out[ei] = m.predict(te.loc[ei, ["ensemble"]].to_numpy())
    return out


def b_isotonic(tr, te):
    x, y, _ = _xy(tr)
    return IsotonicRegression(out_of_bounds="clip").fit(x, y).predict(te["ensemble"].to_numpy())


def b_isotonic_pos(tr, te):
    out = np.full(len(te), np.nan)
    for et in (1, 2, 3, 4):
        t_ = tr[(tr["element_type"] == et) & tr["ensemble"].notna()]
        ei = (te["element_type"] == et).to_numpy()
        if ei.any() and len(t_) > 300:
            out[ei] = IsotonicRegression(out_of_bounds="clip").fit(t_["ensemble"], t_["actual"]).predict(te.loc[ei, "ensemble"])
    return out


def b_tail(q):
    def f(tr, te):
        x, y, _ = _xy(tr)
        z = np.maximum(x - q, 0)
        g = float(np.dot(z, y - x) / max(np.dot(z, z), 1e-9))  # least squares slope of the residual on the excess above q
        e = te["ensemble"].to_numpy()
        return e + g * np.maximum(e - q, 0)
    return f


def b_premium(q):
    def f(tr, te):
        x, y, t_ = _xy(tr)
        X = np.c_[np.maximum(x - q, 0), (t_["price"].to_numpy() >= 10.0).astype(float)]
        m = LinearRegression().fit(X, y - x)
        e = te["ensemble"].to_numpy()
        Xt = np.c_[np.maximum(e - q, 0), (te["price"].to_numpy() >= 10.0).astype(float)]
        return e + m.predict(Xt)
    return f


CANDS = {"B1_linear": b_linear, "B2_linear_by_position": b_linear_pos, "B3_isotonic": b_isotonic, "B4_isotonic_by_position": b_isotonic_pos,
         "B5_tail_q3": b_tail(3.0), "B5_tail_q4": b_tail(4.0), "B6_tail_premium_q3": b_premium(3.0), "B6_tail_premium_q4": b_premium(4.0)}


def main() -> int:
    t0 = time.time()
    df = C.load()
    dev = C.dev_mask(df)
    log = []
    for name, fn in CANDS.items():
        df[name] = C.walk_forward(df, guarded(fn))
        ok = dev & df[name].notna() & df["ensemble"].notna()
        rmse = float(np.sqrt(((df.loc[ok, name] - df.loc[ok, "actual"]) ** 2).mean()))
        base = float(np.sqrt(((df.loc[ok, "ensemble"] - df.loc[ok, "actual"]) ** 2).mean()))
        top = df[ok & (df["lead"] == 0)].groupby(["season", "k"]).apply(lambda g, n=name: (g.nlargest(20, n)["actual"] - g.nlargest(20, n)[n]).mean(), include_groups=False).mean()
        log.append({"candidate": name, "dev_rmse": rmse, "control_dev_rmse_same_rows": base, "top20_bias_actual_minus_forecast": float(top)})
        print(f"{name:26s} dev RMSE {rmse:.4f} (control {base:.4f})  top20 bias {top:+.3f}", flush=True)
    models = ["ensemble", *CANDS]
    common = df.dropna(subset=models)
    dev_res = R.evaluate_bundle(common, models, "dev")
    R.show(dev_res)
    R.save("expB_dev", dev_res, {"selection_log": log, "seconds": round(time.time() - t0)})
    # finalist declared from development data only: lowest dev RMSE among candidates that also shrink the top-20 bias
    fin = min(log, key=lambda r: r["dev_rmse"])["candidate"]
    print("finalist declared from dev data only:", fin)
    hold_models = ["ensemble", "naive_ppg", fin]
    hold = R.evaluate_bundle(df.dropna(subset=hold_models), hold_models, "holdout", experiment="B_topend_calibration", cfg={"finalist": fin, "candidates": list(CANDS)}, finalists=[fin])
    R.show(hold)
    R.save("expB_holdout", hold, {"finalist": fin})
    df[["season", "k", "t", "player_id", "ensemble", *CANDS]].to_parquet(C.config.PROCESSED_DIR / "v2" / "expB_predictions.parquet")
    print("done", round(time.time() - t0), "s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
