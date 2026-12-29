#!/usr/bin/env python3
"""Tabulate the scratch re-solves (resolve_results/*.json) against the stored production plans (recon_all_solves.csv + solves.json)."""
import glob, json
from pathlib import Path
import pandas as pd
E = Path(__file__).resolve().parent
LIVE = Path.home() / "elite-fpl-ledger/engine"
rc = pd.read_csv(E / "recon_all_solves.csv")
rows = []
for f in sorted(glob.glob(str(E / "resolve_results/*.json"))):
    gw, run, theta = Path(f).stem.split("_")[0], Path(f).stem.split("_")[1], Path(f).stem.split("_")[2]
    sols = {s["id"]: s for s in json.load(open(LIVE / gw / run / "solves.json")) if s.get("tier") == "full" or True}
    for r in json.load(open(f)):
        if "weeks" not in r:
            rows.append({"gw": gw, "run": run, "theta": theta, "id": r["id"], "error": r.get("error")}); continue
        st = rc[(rc.run == run) & (rc.id == r["id"]) & (rc.tier == "full")]
        st = st.iloc[0] if len(st) else rc[(rc.run == run) & (rc.id == r["id"])].iloc[0]
        s = sols[r["id"]]
        w0n, w0s = r["weeks"][0], s["weeks"][0]
        rows.append({"gw": gw, "run": run[:15], "theta": theta, "id": r["id"].split("|")[1], "obj_theta_reopt": round(r["objective"], 3), "stored_obj": round(st.objective, 3), "pure_reopt": round(r["pure"], 3), "pure_stored_plan": round(st.pure, 3),
                     "pure_gain_from_reopt": round(r["pure"] - st.pure, 3), "gap_pts": round(r.get("bound_gap_points") or 0, 2), "in_wk1_new": sorted(w0n["in"]), "in_wk1_stored": sorted(w0s["in"]), "same_wk1_moves": sorted(w0n["in"]) == sorted(w0s["in"]),
                     "hits_new": sum(w["hits"] for w in r["weeks"]), "hits_stored": int(st.hits), "f_last_new": r["weeks"][-1]["free_transfers"], "f_last_stored": int(st.f_last), "n_transfers_new": sum(len(w["in"]) for w in r["weeks"]),
                     "n_transfers_stored": sum(len(w["in"]) for w in s["weeks"]), "opt": r.get("optimality")})
df = pd.DataFrame(rows)
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 40); pd.set_option("display.max_colwidth", 60)
print(df.to_string(index=False))
df.to_csv(E / "table_resolves.csv", index=False)
