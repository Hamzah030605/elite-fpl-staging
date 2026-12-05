import json, pandas as pd, os
pos={1:"GKP",2:"DEF",3:"MID",4:"FWD"}
def load(r):
    d=os.path.expanduser(f"~/{r}/data/processed/latest/")
    return json.load(open(d+"summary.json")), pd.read_parquet(d+"projections.parquet").set_index("player_id")
runs={"DEV":load("elite-fpl"),"STAGING":load("elite-fpl-staging-2")}
for k,(s,pr) in runs.items():
    g=s["plans"]["recommended"]["gw_plans"][0]
    print(f"\n===== {k}  (generated {s['generated_at'][11:16]} UTC, model: {s['model']})")
    print(" transfer :", g["transfers_out_names"], "->", g["transfers_in_names"], "| hits", g["hits"], "| bank after", round(g["itb_after"],1), "| chip", g["chip"])
    print(" captain  :", g["captain_name"], "| vice:", g["vice_captain_name"], "| xP lineup", round(g["xp_lineup"],2))
    print(" XI       :", ", ".join(f"{pos[int(pr.loc[i].element_type)]} {pr.loc[i].web_name} {pr.loc[i]['14_Pts']:.2f}" for i in g["lineup"]))
    print(" bench    :", ", ".join(f"{pr.loc[i].web_name} {pr.loc[i]['14_Pts']:.2f}" for i in g["bench"]))
    for n in ("h1","h3","h5","nochip11","chips_bbtc","chips_wc"):
        q=s["plans"][n]["gw_plans"][0]
        mv=(", ".join(f"{a}>{b}" for a,b in zip(q["transfers_out_names"],q["transfers_in_names"])) or "roll")
        print(f"   {n:10s} {mv:60s} C {q['captain_name']}  chip {q['chip']}")
    cs=s.get("chip_schedule") or {}
    print(" chip search n_failed:", cs.get("n_failed"))
c=runs["STAGING"][0]["challenger"]
print("\nCHALLENGER keys:", list(c))
print(json.dumps(c,default=str)[:2500])
