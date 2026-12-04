#!/usr/bin/env python3
"""Stage 6, Experiments P (decision-weighted forecasting, winner's curse) and Q (adaptive ensemble audit). Pre-registered in the registry.

    .venv/bin/python scripts/v6/pq_decision.py            # runs P and Q, writes docs/v6/stage6/pq_decision.json

Splits (fixed): A = train 2023-24, test 2024-25; B = train 2023-24 + 2024-25, test 2025-26. Nothing is tuned on a test season.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.evaluation.bootstrap import circular_block_bootstrap

FRAME = config.PROCESSED_DIR / "v2" / "forecasts_s2.parquet"
OUT = Path(config.PROJECT_ROOT, "docs", "v6", "stage6")
SPLITS = {"A": (["2023-24"], "2024-25"), "B": (["2023-24", "2024-25"], "2025-26")}
KAPPA = 2000.0


def load() -> pd.DataFrame:
    d = pd.read_parquet(FRAME)
    d = d[d["structural"].notna() & d["ridge"].notna() & d["actual"].notna()].copy()
    d["e"] = 0.5 * d["structural"] + 0.5 * d["ridge"]  # the incumbent's fixed 50/50 blend
    d["gwkey"] = d["season"] + "-" + d["k"].astype(int).astype(str).str.zfill(2)
    return d


# ----------------------------------------------------------------------------------------------------------------- sets
def sets(d: pd.DataFrame, f: str) -> dict[str, pd.Index]:
    """Decision sets at lead 0 (captain, transfer) and by summed lead 0-2 forecasts (Wildcard), ranked by column ``f``."""
    L0 = d[d["lead"] == 0]
    cap = L0.groupby("gwkey", group_keys=False)[f].apply(lambda s: s.nlargest(10)).index
    tr = []
    for _, g in L0.groupby(["gwkey", "element_type"]):
        top20 = g.nlargest(20, f)
        med = top20["price"].median()
        pool = g[(g["price"] - med).abs() <= 1.0]
        tr.extend(pool.nlargest(10, f).index.tolist())
    w3 = d[d["lead"] <= 2].groupby(["gwkey", "player_id"])[f].sum().rename("s3").reset_index()
    wc = w3.sort_values(["gwkey", "s3"], ascending=[True, False]).groupby("gwkey").head(30)
    return {"captain_top10": pd.Index(cap), "transfer_top10": pd.Index(tr), "wildcard_top30": wc}


def bias_slope(d: pd.DataFrame, idx: pd.Index, f: str) -> dict:
    s = d.loc[idx]
    x, y = s[f].to_numpy(), s["actual"].to_numpy()
    b = np.cov(x, y, ddof=0)[0, 1] / max(np.var(x), 1e-9)
    gw = s.groupby("gwkey").apply(lambda g: float((g[f] - g["actual"]).mean())).to_numpy()
    iv = circular_block_bootstrap(gw, block=4, n_boot=2000)
    return {"n": int(len(s)), "bias_forecast_minus_actual": float(np.mean(x - y)), "bias_ci95": [iv.lo, iv.hi], "calibration_slope": float(b)}


# ----------------------------------------------------------------------------------------------------------------- challengers
def feats(d: pd.DataFrame) -> pd.DataFrame:
    x = pd.DataFrame(index=d.index)
    x["u_p60"] = 1 - d["c_p60"].fillna(d["c_p60"].median())
    x["u_dis"] = (d["structural"] - d["ridge"]).abs()
    x["u_min"] = (1 - d["c_xmins"].clip(0, 90) / 90).fillna(0.5)
    x["u_new"] = 1 / (1 + d["f_n_matches"].fillna(0))
    x["u_nfix"] = d["nfix"].fillna(1)
    return x


def fit_ridge(X: np.ndarray, y: np.ndarray, w: np.ndarray, lam: float) -> np.ndarray:
    Xw = X * w[:, None]
    A = X.T @ Xw + lam * np.eye(X.shape[1])
    A[0, 0] -= lam  # no penalty on the intercept column
    return np.linalg.solve(A, Xw.T @ y)


def design(d: pd.DataFrame, e_col: str = "e") -> np.ndarray:
    u = feats(d)
    e = d[e_col].to_numpy()
    cols = [np.ones(len(d)), e] + [e * u[c].to_numpy() for c in u.columns]
    return np.column_stack(cols)


def challengers(tr: pd.DataFrame, te: pd.DataFrame) -> pd.DataFrame:
    te = te.copy()
    # C1: position-wise linear recalibration
    te["c1"] = np.nan
    for pos, g in tr.groupby("element_type"):
        b = np.polyfit(g["e"], g["actual"], 1)
        m = te["element_type"] == pos
        te.loc[m, "c1"] = np.polyval(b, te.loc[m, "e"])
    # C2 / C3: uncertainty-aware (ridge on forecast x uncertainty proxies), per position; C3 up-weights rows near the top of their gameweek ranking
    rank = tr.groupby(["gwkey", "lead"])["e"].rank(ascending=False)
    wtop = np.where(rank <= 30, 5.0, 1.0)
    te["c2"] = np.nan
    te["c3"] = np.nan
    for pos, g in tr.groupby("element_type"):
        X, y = design(g), g["actual"].to_numpy()
        lam = 50.0 * len(g) / 1e4
        b2 = fit_ridge(X, y, np.ones(len(g)), lam)
        b3 = fit_ridge(X, y, wtop[np.asarray(tr.index.get_indexer(g.index))], lam)
        m = te["element_type"] == pos
        Xt = design(te[m])
        te.loc[m, "c2"] = Xt @ b2
        te.loc[m, "c3"] = Xt @ b3
    return te


def decision_metrics(te: pd.DataFrame, f_alt: str) -> dict:
    """Realised points of the picks made by the alternative ranking against the raw one, paired by gameweek (higher is better)."""
    L0 = te[te["lead"] == 0]
    out = {}
    cap1, cap3, tr5 = [], [], []
    for _, g in L0.groupby("gwkey"):
        r, a = g.nlargest(3, "e"), g.nlargest(3, f_alt)
        cap1.append(a["actual"].iloc[0] - r["actual"].iloc[0])
        cap3.append(a["actual"].mean() - r["actual"].mean())
    for _, g in L0.groupby(["gwkey", "element_type"]):
        top20 = g.nlargest(20, "e")
        med = top20["price"].median()
        pool = g[(g["price"] - med).abs() <= 1.0]
        tr5.append(pool.nlargest(5, f_alt)["actual"].sum() - pool.nlargest(5, "e")["actual"].sum())
    for name, v in (("captain_top1_pts", cap1), ("captain_top3_mean_pts", cap3), ("transfer_top5_sum_pts", tr5)):
        iv = circular_block_bootstrap(np.asarray(v), block=4, n_boot=4000)
        out[name] = {"mean_diff": iv.mean, "ci95": [iv.lo, iv.hi], "n": iv.n}
    return out


# ----------------------------------------------------------------------------------------------------------------- Q
def contexts(d: pd.DataFrame) -> dict[str, pd.Series]:
    risk = pd.cut(d["c_xmins"].fillna(0), [-1, 45, 75, 200], labels=["rotation", "mixed", "starter"]).astype(str)
    new = np.where((d["f_n_matches"].fillna(0) < 5) | (d["f_prev_min"].fillna(0) <= 0), "new", "established")
    return {"position": d["element_type"].astype(str), "rotation": risk, "newcomer": pd.Series(new, index=d.index),
            "horizon": d["lead"].clip(upper=2).astype(str), "pos_x_rot": d["element_type"].astype(str) + "|" + risk}


def blend_w(g: pd.DataFrame) -> float:
    s, r = g["structural"].to_numpy(), g["ridge"].to_numpy()
    den = float(((s - r) ** 2).sum())
    return float(np.clip(((g["actual"].to_numpy() - r) * (s - r)).sum() / den, 0, 1)) if den > 0 else 0.5


def q_weights(tr: pd.DataFrame, te: pd.DataFrame, kappa: float = KAPPA) -> pd.DataFrame:
    te = te.copy()
    wg = blend_w(tr)
    te["w_fixed"] = 0.5
    te["w_global"] = wg
    ctr, cte = contexts(tr), contexts(te)
    for name in ("position", "rotation", "newcomer", "horizon", "pos_x_rot"):
        ws, ns = {}, {}
        for lv, g in tr.groupby(ctr[name]):
            ws[lv], ns[lv] = blend_w(g), len(g)
        raw = cte[name].map(ws).fillna(wg)
        n = cte[name].map(ns).fillna(0)
        te[f"w_{name}"] = wg + (n / (n + kappa)) * (raw - wg)  # hierarchical shrinkage toward the global weight
        te[f"w_{name}_raw"] = raw.where(n >= 500, wg)  # unshrunk, subgroups under 500 rows merged into the global weight
    return te


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    d = load()
    res: dict = {"rows": int(len(d)), "P": {}, "Q": {}}
    for sp, (trs, tes) in SPLITS.items():
        tr, te = d[d["season"].isin(trs)], d[d["season"] == tes]
        te = challengers(tr, te)
        P: dict = {"train": trs, "test": tes}
        # winner's curse on the raw incumbent forecast, test season
        raw_sets = sets(te, "e")
        P["raw_sets"] = {k: bias_slope(te, v if not isinstance(v, pd.DataFrame) else v.index, "e") if not isinstance(v, pd.DataFrame) else None for k, v in raw_sets.items() if k != "wildcard_top30"}
        wc = raw_sets["wildcard_top30"]
        s3 = te[te["lead"] <= 2].groupby(["gwkey", "player_id"]).agg(e=("e", "sum"), a=("actual", "sum")).reset_index()
        wcs = wc.merge(s3, on=["gwkey", "player_id"])
        P["raw_sets"]["wildcard_top30_3wk_sum"] = {"n": int(len(wcs)), "bias_forecast_minus_actual": float((wcs["e"] - wcs["a"]).mean()), "calibration_slope": float(np.cov(wcs["e"], wcs["a"], ddof=0)[0, 1] / np.var(wcs["e"]))}
        L0 = te[te["lead"] == 0]
        P["all_players_lead0"] = {"n": int(len(L0)), "bias_forecast_minus_actual": float((L0["e"] - L0["actual"]).mean()),
                                  "calibration_slope": float(np.cov(L0["e"], L0["actual"], ddof=0)[0, 1] / np.var(L0["e"]))}
        P["challengers"] = {}
        for c in ("c1", "c2", "c3"):
            sc = sets(te, c)
            P["challengers"][c] = {"rmse_all_lead0": float(np.sqrt(((L0[c] - L0["actual"]) ** 2).mean())), "rmse_raw_lead0": float(np.sqrt(((L0["e"] - L0["actual"]) ** 2).mean())),
                                   "captain_set_bias": bias_slope(te, sc["captain_top10"], c)["bias_forecast_minus_actual"],
                                   "transfer_set_bias": bias_slope(te, sc["transfer_top10"], c)["bias_forecast_minus_actual"], "decision": decision_metrics(te, c)}
        res["P"][sp] = P
        # ---- Q
        tq = q_weights(tr, te)
        Q: dict = {"train": trs, "test": tes, "global_weight_structural": blend_w(tr)}
        Q["weights_by_context"] = {nm: {str(lv): round(blend_w(g), 3) for lv, g in tr.groupby(contexts(tr)[nm])} for nm in ("position", "rotation", "newcomer", "horizon")}
        Q["variants"] = {}
        for v in ("w_fixed", "w_global", "w_position", "w_rotation", "w_newcomer", "w_horizon", "w_pos_x_rot", "w_position_raw", "w_rotation_raw", "w_pos_x_rot_raw"):
            tq[f"f_{v}"] = tq[v] * tq["structural"] + (1 - tq[v]) * tq["ridge"]
            e = tq[f"f_{v}"] - tq["actual"]
            L = tq[tq["lead"] == 0]
            sc = sets(tq, f"f_{v}")
            Q["variants"][v] = {"mse_all": float((e ** 2).mean()), "rmse_lead0": float(np.sqrt(((L[f"f_{v}"] - L["actual"]) ** 2).mean())),
                                "decision_vs_fixed": decision_metrics(tq.assign(e=tq["f_w_fixed"]), f"f_{v}") if v != "w_fixed" else None,
                                "captain_set_bias": bias_slope(tq, sc["captain_top10"], f"f_{v}")["bias_forecast_minus_actual"]}
        base = Q["variants"]["w_fixed"]["mse_all"]
        for r in Q["variants"].values():
            r["mse_gain_vs_fixed_pct"] = float(100 * (base - r["mse_all"]) / base)
        # shrinkage sensitivity
        Q["kappa_sensitivity_pos_x_rot_mse_gain_pct"] = {}
        for kap in (500, 2000, 8000):
            t2 = q_weights(tr, te, kap)
            f = t2["w_pos_x_rot"] * t2["structural"] + (1 - t2["w_pos_x_rot"]) * t2["ridge"]
            Q["kappa_sensitivity_pos_x_rot_mse_gain_pct"][str(kap)] = float(100 * (base - ((f - t2["actual"]) ** 2).mean()) / base)
        res["Q"][sp] = Q
    (OUT / "pq_decision.json").write_text(json.dumps(res, indent=1, default=float))
    for sp in SPLITS:
        P = res["P"][sp]
        print(f"=== split {sp}: train {P['train']} test {P['test']}")
        print(" all players lead0:", {k: round(v, 3) for k, v in P["all_players_lead0"].items() if k != 'n'})
        for k, v in P["raw_sets"].items():
            print(f" raw {k}: n={v['n']} bias(f-y)={v['bias_forecast_minus_actual']:+.3f} slope={v['calibration_slope']:.3f}")
        for c, v in P["challengers"].items():
            dm = v["decision"]
            print(f" {c}: rmse {v['rmse_all_lead0']:.4f} (raw {v['rmse_raw_lead0']:.4f}) cap-set bias {v['captain_set_bias']:+.3f} tr-set bias {v['transfer_set_bias']:+.3f} | " +
                  " ".join(f"{k}={m['mean_diff']:+.3f}[{m['ci95'][0]:+.2f},{m['ci95'][1]:+.2f}]" for k, m in dm.items()))
        Q = res["Q"][sp]
        print(f" Q global w={Q['global_weight_structural']:.3f}", Q["weights_by_context"])
        for v, r in Q["variants"].items():
            dm = r["decision_vs_fixed"]
            print(f"  {v:18s} mse gain {r['mse_gain_vs_fixed_pct']:+.3f}%  " + ("" if dm is None else " ".join(f"{k.split('_')[0]}{k.split('_')[1]}={m['mean_diff']:+.2f}[{m['ci95'][0]:+.2f},{m['ci95'][1]:+.2f}]" for k, m in dm.items())))
        print("  kappa sensitivity:", Q["kappa_sensitivity_pos_x_rot_mse_gain_pct"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
