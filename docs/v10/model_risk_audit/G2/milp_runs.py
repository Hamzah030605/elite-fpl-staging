#!/usr/bin/env python3
"""G2: season paths with the repo's real MILP (experiments.policy_sim.simulate_config), common initial squad per season.
Read-only on repo; writes only to the G2 scratch dir. Usage: milp_runs.py init | run <worker_idx> <n_workers>"""
import json, sys, time, warnings
from pathlib import Path
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
from elitefpl import config
from elitefpl.experiments.policy_sim import initial_squad, simulate_config

SCR = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/audit2/G2")
SEASONS = ["2023-24", "2024-25", "2025-26"]
NOFT = {"ft_value": 0.0, "ft_value_list": {"2": 0, "3": 0, "4": 0, "5": 0}, "ft_use_penalty": 0.0}
# name: (model column, horizon, overrides)
CONFIGS = {
    "ctrl_H3": ("ctrl", 3, {}),
    "ctrl_H5": ("ctrl", 5, {}),
    "ctrl_H1": ("ctrl", 1, {}),
    "ctrl_H3_noFT": ("ctrl", 3, NOFT),
    "struct_H3": ("structural", 3, {}),
    "ridge_H3": ("ridge", 3, {}),
    "ctrlmkt_H3": ("ensemble_mkt", 3, {}),
    "ppg_H3": ("ppg", 3, {}),
    "ctrl_H3_noxfer": ("ctrl", 3, {"num_transfers": 0}),
}
EXTRA = {  # (model, horizon, overrides, terminal_lambda, terminal_weeks)
    "ctrl_H3_tv1": ("ctrl", 3, {}, 1.0, 2),
    "ctrl_H3_tv05": ("ctrl", 3, {}, 0.5, 2),
    "ctrl_H3_pen0": ("ctrl", 3, {"ft_use_penalty": 0.0}, 0.0, 0),
    "ctrl_H3_ft3": ("ctrl", 3, {"ft_value": 3.0, "ft_value_list": {"2": 4, "3": 3.2, "4": 2.6, "5": 2.2}}, 0.0, 0),
}

def load_fc():
    fc = pd.read_parquet(config.PROCESSED_DIR / "backtest" / "forecasts_all.parquet")
    fc["ctrl"] = fc["ensemble"].fillna(fc["structural"])
    fc["ridge"] = fc["ridge"].fillna(fc["structural"])  # 2023-24 k=3..7 have no ridge: fall back to structural (documented)
    fc["ensemble_mkt"] = fc["ensemble_mkt"].fillna(fc["structural_mkt"]).fillna(fc["ctrl"])
    return fc

def main():
    mode = sys.argv[1]
    fc = load_fc()
    if mode == "init":
        out = {}
        for s in SEASONS:
            out[s] = [int(p) for p in initial_squad(s, fc[fc.season == s], "ctrl", 3, horizon=3, secs=60)]
        (SCR / "squad0.json").write_text(json.dumps(out)); print(out); return
    w, n = int(sys.argv[2]), int(sys.argv[3])
    squad0 = json.loads((SCR / "squad0.json").read_text())
    allc = {**{c: (*v, 0.0, 0) for c, v in CONFIGS.items()}, **EXTRA} if (len(sys.argv) > 4 and sys.argv[4] == "extra") else {c: (*v, 0.0, 0) for c, v in CONFIGS.items()}
    if len(sys.argv) > 4 and sys.argv[4] == "extra":
        allc = dict(EXTRA)
    tasks = [(c, s) for c in allc for s in SEASONS]
    # cheap first, balanced by index
    for i, (c, s) in enumerate(tasks):
        if i % n != w: continue
        f = SCR / f"milp_{c}_{s}.parquet"
        if f.exists(): continue
        model, h, ov, tl, tw = allc[c]
        t0 = time.time()
        r = simulate_config(s, fc, model, squad0[s], start_gw=3, horizon=h, overrides=ov, terminal_lambda=tl, terminal_weeks=tw, secs=10, gap=0.01, label=c)
        r["config"] = c; r["ins"] = r["ins"].map(list); r["outs"] = r["outs"].map(list)
        r.to_parquet(f); print(c, s, len(r), round(r.points.sum()), round(time.time() - t0), flush=True)

if __name__ == "__main__":
    main()
