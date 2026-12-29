#!/usr/bin/env python3
"""G2: MILP paths from start GWs 10/17/24 (GW3 paths exist from milp_runs.py) for the key configs. usage: milp_multistart.py <worker> <n_workers>"""
import json, sys, time, warnings
import pandas as pd
warnings.filterwarnings("ignore")
import milp_runs as M
from elitefpl.experiments.policy_sim import initial_squad, simulate_config
KEY = ["ctrl_H3", "ctrl_H3_noFT", "ctrl_H3_ft3", "ctrl_H1", "ctrlmkt_H3", "ppg_H3"]
fc = M.load_fc()
w, n = int(sys.argv[1]), int(sys.argv[2])
tasks = [(c, s, st) for c in KEY for s in M.SEASONS for st in (10, 17, 24)]
for i, (c, s, st) in enumerate(tasks):
    if i % n != w: continue
    f = M.SCR / f"milpms_{c}_{s}_{st}.parquet"
    if f.exists(): continue
    model, h, ov = M.CONFIGS[c] if c in M.CONFIGS else M.EXTRA[c][:3]
    sq = [int(p) for p in initial_squad(s, fc[fc.season == s], "ctrl", st, horizon=3, secs=30)]
    t0 = time.time()
    r = simulate_config(s, fc, model, sq, start_gw=st, horizon=h, overrides=ov, secs=10, gap=0.01, label=c)
    r["config"] = c; r["start"] = st; r["ins"] = r["ins"].map(list); r["outs"] = r["outs"].map(list)
    r.to_parquet(f); print(c, s, st, len(r), round(r.points.sum()), round(time.time() - t0), flush=True)
