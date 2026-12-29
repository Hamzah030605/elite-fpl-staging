#!/usr/bin/env python3
"""Summaries of the re-scoring grid for the workstream-E report (reads CSVs written by grid.py)."""
import json
import pandas as pd
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500)
E = "docs/v10/model_risk_audit/E/"
FIN = {"GW16": "20261219T101205Z-77509", "GW17": "20261226T054706Z-3465", "GW18": "20261229T161704Z-86991"}
sc = pd.read_csv(E + "chip_rule_scans.csv")
sc["final"] = sc.apply(lambda r: FIN[r.gw] == r.run, axis=1)
oat = sc[sc.param != "ALL_HEURISTICS_OFF(pure points)"].copy()
DEFV = {"ftscale": 1.0, "shape": "solver", "term": "5", "itb": 0.08, "bench": 1.0, "vice": 0.1, "pen": 0.2}
oat["is_default"] = oat.apply(lambda r: str(r.value) == str(DEFV[r.param]) or (r.param in ("ftscale", "bench") and float(r.value) == DEFV[r.param]) or (r.param in ("itb", "vice", "pen") and abs(float(r.value) - DEFV[r.param]) < 1e-9), axis=1)
nd = oat[~oat.is_default]
rows = []
for p, g in nd.groupby("param"):
    gf = g[g.final]
    rows.append({"weight": p, "tested_values": ",".join(sorted(set(map(str, g.value)))), "final_weeks_n": gf.gw.nunique(),
                 "final: share of (week,value) flipping chip action": round(gf.flip.mean(), 3), "final: weeks with >=1 flip": f"{gf.groupby('gw').flip.any().sum()}/3",
                 "all10 runs: share of (run,value) flipping": round(g.flip.mean(), 3), "all10: runs with >=1 flip": f"{g.groupby('run').flip.any().sum()}/10",
                 "final: plan (chip schedule) changes": round(gf.plan_flip.mean(), 3)})
tab = pd.DataFrame(rows).sort_values("final: share of (week,value) flipping chip action", ascending=False)
print(tab.to_string(index=False)); tab.to_csv(E + "table_which_weights_matter_chip_rule.csv", index=False)
off = sc[sc.param == "ALL_HEURISTICS_OFF(pure points)"][["gw", "run", "final", "base_action", "action", "argmax", "plan_flip", "LB"]]
print(off.to_string(index=False)); off.to_csv(E + "table_pure_points_action.csv", index=False)
f = pd.read_csv(E + "chip_rule_factorial.csv.gz")
f["final"] = f.apply(lambda r: FIN[r.gw] == r.run, axis=1)
print("factorial flip share (1944 combos) final weeks:\n", f[f.final].groupby("gw")[["flip", "plan_flip"]].mean().round(3))
print("factorial all runs:\n", f.groupby("gw")[["flip", "plan_flip"]].mean().round(3))
# which factorial cells flip in the finals
fl = f[f.final & f.flip]
for gw, g in fl.groupby("gw"):
    print(gw, len(g), "flipping combos; most common settings:")
    for p in ["ftscale", "shape", "term", "itb", "bench", "vice", "pen"]:
        print("  ", p, g[p].value_counts(normalize=True).round(2).to_dict())
sq = pd.read_csv(E + "squad_rule_grid.csv.gz")
sq["final"] = sq.apply(lambda r: FIN[r.gw] == r.run, axis=1)
s2 = sq[sq.final]
print("squad rule (fixed chip family) flip share by param, final weeks")
for p in ["ft", "itb", "kappa", "tie"]:
    print(s2[s2.act_mode == "fixed"].groupby(["gw", p]).flip_pick.mean().unstack(p).round(2))
print("squad picks (tie=0.5, kappa=1, defaults):")
print(s2[(s2.ft == 1.0) & (s2.itb == 0.08) & (s2.kappa == 1.0) & (s2.act_mode == "fixed")][["gw", "tie", "pick", "pick_in", "n_tied"]].to_string(index=False))
