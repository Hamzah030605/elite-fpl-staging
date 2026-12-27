"""Wildcard candidates from alternative objectives: private bundles whose 'control' forecasts are replaced by (a) the mean of the 6 native models, (b) the worst of them (pessimistic), (c) mean - 0.5 sd (risk-adjusted). Solved as WC17-BB19 / WC17-BB18 / WC18-BB17."""
import sys, shutil, pickle, json
sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/tools")
from solvelib import *
import numpy as np, pandas as pd
def make(name, fn):
    src = SP / "rebuild" / "forecasts"; dst = SP / "scen" / name / "forecasts"
    if dst.exists(): shutil.rmtree(dst.parent)
    shutil.copytree(src, dst)
    b = pickle.load(open(dst / "bundle.pkl", "rb")); E = pd.read_parquet(src / "engines.parquet"); M6 = ["control", "struct", "ridge", "d4", "a1", "d5"]
    pl = b["control"].players
    for t in range(17, 22):
        g = E[E.t == t].set_index("player_id")
        arr = np.vstack([g[m].fillna(g["control"]).to_numpy(float) for m in M6])   # a challenger without a forecast for a player takes the control value
        val = pd.Series(fn(arr), index=g.index).clip(lower=0)
        pl[f"{t}_Pts"] = val.reindex(pl.index).fillna(pl[f"{t}_Pts"]).to_numpy()
    pickle.dump(b, open(dst / "bundle.pkl", "wb"))
    return SP / "scen" / name
if __name__ == "__main__":
    OBJ = {"cons6": lambda a: a.mean(axis=0), "pessimistic": lambda a: a.min(axis=0), "riskadj": lambda a: a.mean(axis=0) - 0.5 * a.std(axis=0)}
    out = []
    for name, fn in OBJ.items():
        d = make("obj_" + name, fn)
        jobs = [{"id": f"control|{sid(f)}|{name}", "engine": "control", "forced": f, "horizon": 5, "secs": 240, "gap": 0.001, "tier": "full", "tags": {"obj": name}} for f in ({"wc": 17, "bb": 19}, {"wc": 17, "bb": 18}, {"wc": 18, "bb": 17}, {"wc": 18, "bb": 19})]
        out += run_jobs(jobs, str(d / "res.json"), base=d, cache=SP / "scen" / "cache", workers=6)
    json.dump(out, open(SP / "res_batch8.json", "w"))
