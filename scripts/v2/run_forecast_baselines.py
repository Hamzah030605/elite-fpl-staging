"""Forecast-level baselines, nested blend-weight selection and paired uncertainty (reads the walk-forward archive).

Primary comparison is against the production control (50/50 ensemble). Per-gameweek series are paired and resampled
with circular block bootstrap; squared-error differences are resampled by gameweek cluster.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.evaluation.baselines import add_baselines
from elitefpl.evaluation.bootstrap import circular_block_bootstrap, cluster_bootstrap, summarise_power
from elitefpl.evaluation.nested import nested_select

MODELS = ["ensemble", "structural", "ridge", "naive_ppg", "shrunk_ppg", "recent_ppg", "fixture_ppg"]


def per_gw_metrics(one: pd.DataFrame, models: list[str]) -> dict[str, pd.DataFrame]:
    out = {}
    for m in models:
        rows = []
        for (s, k), g in one.groupby(["season", "k"], sort=True):
            pool = g.nlargest(20, "selected")
            cap = pool.loc[pool[m].idxmax(), "actual"]
            sp = g[[m, "actual"]].rank().corr().iloc[0, 1]
            rows.append({"season": s, "k": k, "top20": g.nlargest(20, m)["actual"].mean(), "captain": cap, "spearman": sp,
                         "sq_err": float(((g[m] - g["actual"]) ** 2).mean())})
        out[m] = pd.DataFrame(rows)
    return out


def main() -> int:
    fc = pd.read_parquet(config.PROCESSED_DIR / "backtest" / "forecasts_all.parquet")
    df, beta_log = add_baselines(fc)
    ev = df.dropna(subset=MODELS)
    one = ev[ev["t"] == ev["k"]].copy()
    print("evaluable rows", len(one), "gameweeks", one.groupby(["season", "k"]).ngroups, "seasons", sorted(one.season.unique()))
    gw = per_gw_metrics(one, MODELS)
    ref = gw["ensemble"]
    table = []
    for m in MODELS:
        g = gw[m]
        e = one[m] - one["actual"]
        row = {"model": m, "rmse": float(np.sqrt((e**2).mean())), "mae": float(e.abs().mean()), "bias": float(e.mean()),
               "spearman": float(g["spearman"].mean()), "top20_pts": float(g["top20"].mean()), "captain_pts": float(g["captain"].mean())}
        if m != "ensemble":
            d_mse = cluster_bootstrap((one[m] - one["actual"]) ** 2 - (one["ensemble"] - one["actual"]) ** 2, (one["season"] + "-" + one["k"].astype(str)).to_numpy(), seed=1)
            d_cap = circular_block_bootstrap((g["captain"] - ref["captain"]).to_numpy(), block=4, seed=2)
            d_top = circular_block_bootstrap((g["top20"] - ref["top20"]).to_numpy(), block=4, seed=3)
            row.update({"mse_minus_ensemble": d_mse.as_dict(), "captain_minus_ensemble": d_cap.as_dict(), "top20_minus_ensemble": d_top.as_dict()})
        table.append(row)
    # nested blend-weight selection (global) versus the fixed 50/50 control
    grid = [round(w, 1) for w in np.linspace(0, 1, 11)]
    d2 = ev.copy()
    pred, log = nested_select(d2, grid, lambda d, w: (w * d["structural"] + (1 - w) * d["ridge"]).to_numpy())
    d2["nested_blend"] = pred
    o2 = d2.dropna(subset=["nested_blend"])
    o2 = o2[o2["t"] == o2["k"]]
    e_n, e_f = o2["nested_blend"] - o2["actual"], o2["ensemble"] - o2["actual"]
    clus = (o2["season"] + "-" + o2["k"].astype(str)).to_numpy()
    nb = {"rows": int(len(o2)), "rmse_nested_selected": float(np.sqrt((e_n**2).mean())), "rmse_fixed_50_50": float(np.sqrt((e_f**2).mean())),
          "mse_nested_minus_fixed": cluster_bootstrap(e_n**2 - e_f**2, clus, seed=4).as_dict(),
          "chosen_weight_counts": {str(k): int(v) for k, v in log["chosen"].value_counts().sort_index().items()}}
    # statistical power of the weekly captain comparison
    power = summarise_power((gw["shrunk_ppg"]["captain"] - gw["ensemble"]["captain"]).to_numpy(), effect_of_interest=0.5)
    out = {"gameweeks": int(len(ref)), "table": table, "nested_blend_weight": nb, "fixture_beta_choices": {str(k): int(v) for k, v in beta_log["chosen"].value_counts().sort_index().items()},
           "captain_power": power}
    Path(config.PROJECT_ROOT, "docs", "v2", "forecast_baselines.json").write_text(json.dumps(out, indent=2, default=float))
    (config.PROCESSED_DIR / "v2").mkdir(exist_ok=True)
    df.to_parquet(config.PROCESSED_DIR / "v2" / "forecasts_v2.parquet")
    print(pd.DataFrame(table)[["model", "rmse", "mae", "bias", "spearman", "top20_pts", "captain_pts"]].round(3).to_string(index=False))
    for r in table[1:]:
        print(f"{r['model']:12s} MSE-ens {r['mse_minus_ensemble']['mean']:+.4f} [{r['mse_minus_ensemble']['ci95'][0]:+.4f},{r['mse_minus_ensemble']['ci95'][1]:+.4f}] | "
              f"captain-ens {r['captain_minus_ensemble']['mean']:+.2f} [{r['captain_minus_ensemble']['ci95'][0]:+.2f},{r['captain_minus_ensemble']['ci95'][1]:+.2f}] | "
              f"top20-ens {r['top20_minus_ensemble']['mean']:+.3f} [{r['top20_minus_ensemble']['ci95'][0]:+.3f},{r['top20_minus_ensemble']['ci95'][1]:+.3f}]")
    print("nested blend:", json.dumps(nb, indent=1))
    print("fixture beta choices:", out["fixture_beta_choices"])
    print("captain power:", json.dumps(power, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
