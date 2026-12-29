#!/usr/bin/env python3
"""G2: robustness of the greedy-family comparisons to the START state. Same simulator, start GW in {3,10,17,24} per season, each with its own
common valid squad (control-forecast MILP initial squad at that GW, identical for all strategies). Paths overlap in outcomes (same GWs);
analysis averages over the available starts within each (season,gw) cell and block-bootstraps GW blocks (so this reduces STATE/path noise,
not outcome noise)."""
import json, sys, warnings
from pathlib import Path
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
import greedy_sim as g
from elitefpl.experiments.policy_sim import initial_squad
SCR = g.SCR
fc = g.load_fc()
from elitefpl.evaluation.baselines import add_baselines
sub, _ = add_baselines(fc.copy())
fc = fc.merge(sub[["season", "k", "t", "player_id", "fixture_ppg"]], on=["season", "k", "t", "player_id"], how="left")
fc["fixture_ppg"] = fc["fixture_ppg"].fillna(fc["ppg"]); fc["last5"] = fc["last5"].fillna(0.0)
models = ["ctrl", "structural", "ridge", "ensemble_mkt", "ppg", "last5", "fixture_ppg"]
keep = {"S3_fixed_squad_bestXI", "S2_roll_forced_only_fcCap", "S4b_form_fixture_H3", "S4c_ppg_only_H3", "G_pipe_H5", "G_pipe_H3", "G_pipe_H1", "G_pipe_H5_noFT",
        "G_pipe_H5_curse083", "G_pipe_H5_struct", "G_pipe_H5_ridge", "G_pipe_H5_mkt", "G_pipe_H5_noflags", "G_pipe_H5_decay1", "S5_lowT_thr0.0", "S5_lowT_thr1.0"}
pols = [p for p in g.policies() if p.name in keep]
out = []
for s in g.SEASONS:
    ctx = g.Ctx(s, fc, models)
    for start in (3, 10, 17, 24):
        sq = [int(p) for p in initial_squad(s, fc[fc.season == s], "ctrl", start, horizon=3, secs=30)]
        for pol in pols:
            r = g.run_season(ctx, pol, sq, k0=start); r["start"] = start
            out.append(r[["season", "policy", "gw", "points", "hits", "transfers", "start"]])
        print(s, start, flush=True)
D = pd.concat(out); D.to_parquet(SCR / "greedy_multistart.parquet")
