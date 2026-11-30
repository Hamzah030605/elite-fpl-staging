"""Reproducible season-simulation baselines through the SAME optimiser (identical MILP, no chips, 3-GW horizon).

Policies differ only in the projections fed to the optimiser: ensemble (control), structural, naive PPG, shrunk PPG,
recent PPG (last 5) and fixture-adjusted PPG. Paired differences are resampled in blocks of gameweeks (paths start in
different weeks but overlap, so we resample 4-gameweek windows within a season, never individual path-weeks).
"""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

from elitefpl import config
from elitefpl.backtest.policy import simulate
from elitefpl.evaluation.bootstrap import cluster_bootstrap, summarise_power

FC = config.PROCESSED_DIR / "v2" / "forecasts_v2.parquet"
POLICIES = {"ensemble": "ensemble", "structural": "structural", "naive_ppg": "naive_ppg", "shrunk_ppg": "ppg", "recent_ppg": "last5", "fixture_ppg": "fixture_ppg"}


def job(a):
    season, start, label, col, no_tr = a
    fc = pd.read_parquet(FC)
    f = fc[fc["season"] == season].copy()
    r = simulate(season, col, f, start_gw=start, horizon=3, no_transfers=no_tr)
    r["start"], r["policy"] = start, label + ("_no_transfers" if no_tr else "")
    return r


def main(starts=(3, 17), seasons=("2024-25", "2025-26")) -> int:
    t0 = time.time()
    jobs = [(s, st, lab, col, False) for s in seasons for st in starts for lab, col in POLICIES.items()]
    jobs += [(s, st, "ensemble", "ensemble", True) for s in seasons for st in starts]
    with ProcessPoolExecutor(max_workers=4) as ex:
        res = pd.concat(list(ex.map(job, jobs)), ignore_index=True)
    res.to_parquet(config.PROCESSED_DIR / "v2" / "policy_baselines.parquet")
    piv = res.pivot_table(index=["season", "start", "gw"], columns="policy", values="points")
    summary = []
    for pol in piv.columns:
        paths = res[res["policy"] == pol].groupby(["season", "start"])["points"].mean()
        row = {"policy": pol, "mean_points_per_gw": float(res[res["policy"] == pol]["points"].mean()), "hits_per_gw": float(res[res["policy"] == pol]["hits"].mean()),
               "per_path_mean": {f"{s}-GW{st}": round(float(v), 2) for (s, st), v in paths.items()}}
        if pol != "ensemble":
            d = (piv["ensemble"] - piv[pol]).dropna()
            blocks = (d.index.get_level_values("season").astype(str) + "-" + (d.index.get_level_values("gw") // 4).astype(str)).to_numpy()
            ci = cluster_bootstrap(d.to_numpy(), blocks, seed=11)
            row["ensemble_minus_policy"] = ci.as_dict()
            row["power"] = summarise_power(d.to_numpy(), se=ci.se, effect_of_interest=1.0)
        summary.append(row)
    out = {"seconds": round(time.time() - t0), "paths": int(res.groupby(["season", "start"]).ngroups), "gameweek_observations": int(len(piv)), "policies": summary}
    Path(config.PROJECT_ROOT, "docs", "v2", "policy_baselines.json").write_text(json.dumps(out, indent=2, default=float))
    for r in summary:
        d = r.get("ensemble_minus_policy")
        print(f"{r['policy']:24s} {r['mean_points_per_gw']:6.2f} pts/GW  hits/GW {r['hits_per_gw']:.3f}" + (f"  | ensemble minus it: {d['mean']:+.2f} [{d['ci95'][0]:+.2f}, {d['ci95'][1]:+.2f}] MDE {r['power']['mde_80pct_power']:.2f}" if d else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
