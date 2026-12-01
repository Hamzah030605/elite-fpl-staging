"""S3.1 / S3.2 / S3.3: season-long policy simulation grid (independent trajectories from one common initial squad per season).

Configs (net points of every gameweek, hits included; solver limit 15 s, gap 1%):
  H{1,3,5,8} x decay {0.8, 0.9, 1.0} ('regular' = undiscounted for 1.0)         [S3.2]  (H8 only decay 0.9 and 1.0)
  FT variants at H3, decay 0.9:  heuristic | no_ft_terms | est_ft (estimated marginals) | no_penalty | est_ft_no_penalty   [S3.1]
  terminal value at H3: lambda 0.5 and 1.0 over the next two weeks                                           [S3.3]
Seasons 2024-25 and 2025-26 (2023-24 has no walk-forward ridge for its first gameweeks).
"""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

from elitefpl import config
from elitefpl.experiments.policy_sim import churn, initial_squad, simulate_config

SEASONS = ("2024-25", "2025-26")
FC = config.PROCESSED_DIR / "v2" / "forecasts_h8.parquet"
OUT = config.PROCESSED_DIR / "v2" / "policy_grid"


def decay_ov(d: float) -> dict:
    return {"objective": "regular"} if d >= 1.0 else {"objective": "decay", "decay_base": d}


def configs(est_ft: dict | None) -> dict[str, dict]:
    c: dict[str, dict] = {"H1": {"horizon": 1, "overrides": {}}}
    for h, ds in ((3, (0.8, 0.9, 1.0)), (5, (0.8, 0.9, 1.0)), (8, (0.9, 1.0))):
        for d in ds:
            c[f"H{h}_d{d}"] = {"horizon": h, "overrides": decay_ov(d), **({"seasons": ("2024-25", "2025-26")} if h == 8 else {})}
    base = {"horizon": 3, "overrides": decay_ov(0.9)}
    c["FT_heuristic"] = base
    c["FT_none"] = {"horizon": 3, "overrides": {**decay_ov(0.9), "ft_value": 0.0, "ft_value_list": {}, "ft_use_penalty": 0.0}}
    c["FT_no_penalty"] = {"horizon": 3, "overrides": {**decay_ov(0.9), "ft_use_penalty": 0.0}}
    if est_ft:
        c["FT_estimated"] = {"horizon": 3, "overrides": {**decay_ov(0.9), "ft_value": 1.5, "ft_value_list": est_ft}}
        c["FT_estimated_no_penalty"] = {"horizon": 3, "overrides": {**decay_ov(0.9), "ft_value": 1.5, "ft_value_list": est_ft, "ft_use_penalty": 0.0}}
    for lam in (0.5, 1.0):
        c[f"TV_lambda{lam}"] = {"horizon": 3, "overrides": decay_ov(0.9), "terminal_lambda": lam, "terminal_weeks": 2}
    return c


def run_path(args):
    season, name, cfg, squad0 = args
    fc = pd.read_parquet(FC)
    t = time.time()
    r = simulate_config(season, fc, "ensemble", squad0, start_gw=3, end_gw=38, horizon=cfg["horizon"], overrides=cfg["overrides"], terminal_lambda=cfg.get("terminal_lambda", 0.0),
                        terminal_weeks=cfg.get("terminal_weeks", 0), label=name)
    r["config"] = name
    r["path_seconds"] = round(time.time() - t, 1)
    OUT.mkdir(parents=True, exist_ok=True)
    r.assign(ins=r["ins"].map(list), outs=r["outs"].map(list)).to_json(OUT / f"{season}__{name}.json", orient="records")
    return season, name, float(r["points"].sum()), int(r["hits"].sum()), int(r["transfers"].sum()), churn(r), round(time.time() - t), int((r["solve_failure"] != "").sum())


def main(only: str | None = None) -> int:
    t0 = time.time()
    est = None
    p = Path(config.PROJECT_ROOT, "docs", "v2", "stage3", "s31_ft_value.json")
    if p.exists():
        est = json.loads(p.read_text()).get("estimated_ft_value_list")
        if est:  # marginal values must not rise with the number of banked transfers (the noisy fifth estimate is capped by the fourth)
            prev = 1e9
            for key in ("2", "3", "4", "5"):
                est[key] = min(est[key], prev)
                prev = est[key]
    fc = pd.read_parquet(FC)
    squads = {s: initial_squad(s, fc[fc["season"] == s], "ensemble", 3) for s in SEASONS}
    print("initial squads built", round(time.time() - t0), "s", flush=True)
    cfgs = configs(est)
    jobs = [(s, n, c, squads[s]) for n, c in cfgs.items() for s in c.get("seasons", SEASONS) if only is None or n.startswith(only)]
    jobs.sort(key=lambda j: -j[2]["horizon"])  # longest paths first
    results = []
    with ProcessPoolExecutor(max_workers=4) as ex:
        for r in ex.map(run_path, jobs):
            results.append(r)
            print(r, flush=True)
    pd.DataFrame(results, columns=["season", "config", "net_points", "hits", "transfers", "churn3", "seconds", "solver_fallbacks"]).to_csv(OUT / f"summary_{only or 'all'}.csv", index=False)
    print("done", round(time.time() - t0), "s")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else None))
