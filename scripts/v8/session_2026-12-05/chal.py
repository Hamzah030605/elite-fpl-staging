import json, os, pandas as pd
d=os.path.expanduser("~/elite-fpl-staging-2/data/processed/latest/")
s=json.load(open(d+"summary.json")); pr=pd.read_parquet(d+"projections.parquet").set_index("player_id")
pos={1:"GKP",2:"DEF",3:"MID",4:"FWD"}
c=s["challenger"]; print("info:", {k:c["info"][k] for k in ("version","definition_hash","trained_through_event","latest_finished_event","stale_by_gameweeks","values_replaced","players_with_forecast")})
print("validation:", c["validation"], "| solve_failures:", c["solve_failures"], "| runtime_s:", round(c["runtime_seconds"]))
nm=lambda i: pr.loc[i].web_name
for n,p in c["plans"].items():
    g=p["gw_plans"][0]
    mv=", ".join(f"{a}>{b}" for a,b in zip(g["transfers_out_names"],g["transfers_in_names"])) or "roll"
    print(f"{n:12s} h={p['horizon']}  {mv:28s} C {g['captain_name']:10s} V {g['vice_captain_name']:14s} xP_XI {g['xp_lineup']:.2f}  hits {g['hits']}")
g=c["plans"]["recommended"]["gw_plans"][0]
print("\nCHALLENGER recommended XI :", ", ".join(f"{pos[int(pr.loc[i].element_type)]} {nm(i)}" for i in g["lineup"]))
print("CHALLENGER bench          :", ", ".join(nm(i) for i in g["bench"]))
dev=json.load(open(os.path.expanduser("~/elite-fpl/data/processed/latest/summary.json")))["plans"]["recommended"]["gw_plans"][0]
print("\nXI differences vs DEV  : only in DEV:", sorted(nm(i) for i in set(dev["lineup"])-set(g["lineup"])), "| only in challenger:", sorted(nm(i) for i in set(g["lineup"])-set(dev["lineup"])))
print("bench order DEV        :", [nm(i) for i in dev["bench"]])
print("robustness:", json.dumps(c["robustness"],default=str)[:500])
