"""Wildcard solved on an equal-weight blend of the four independent forecast units (struct, ridge, D4/D5 cluster, A1); GW22+ uses control (= struct/ridge blend), as only those cover it."""
import sys, shutil, pickle, json
sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/tools")
from solvelib import *
import numpy as np, pandas as pd
def make(name):
    src = SP / "rebuild" / "forecasts"; dst = SP / "scen" / name / "forecasts"
    if dst.exists(): shutil.rmtree(dst.parent)
    shutil.copytree(src, dst)
    b = pickle.load(open(dst / "bundle.pkl", "rb")); E = pd.read_parquet(src / "engines.parquet"); pl = b["control"].players
    for t in range(17, 22):
        g = E[E.t == t].set_index("player_id"); c = g["control"]
        st, rd = g["struct"], g["ridge"]; d45 = (g["d4"].fillna(c) + g["d5"].fillna(c)) / 2; a1 = g["a1"].fillna(c)
        val = ((st + rd + d45 + a1) / 4).clip(lower=0)
        pl[f"{t}_Pts"] = val.reindex(pl.index).fillna(pl[f"{t}_Pts"]).to_numpy()
    pickle.dump(b, open(dst / "bundle.pkl", "wb"))
    return SP / "scen" / name
if __name__ == "__main__":
    d = make("units4")
    jobs = []
    for h, secs, gap in ((5, 240, 0.001), (10, 400, 0.0008)):
        jobs.append({"id": f"control|WC17-BB19|units4H{h}", "engine": "control", "forced": {"wc": 17, "bb": 19}, "horizon": h, "secs": secs, "gap": gap, "tier": "full", "tags": {"k": "u4"}})
    run_jobs(jobs, str(d / "res.json"), base=d, cache=SP / "scen" / "cache", workers=3)
    json.dump(json.load(open(d / "res.json")), open(SP / "res_batch11.json", "w"))
