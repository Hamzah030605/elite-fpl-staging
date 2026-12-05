import json, numpy as np, pandas as pd
from elitefpl import config
from elitefpl.evaluation.bootstrap import cluster_bootstrap
df = pd.read_parquet(config.PROCESSED_DIR/"v2"/"stage2_frame_controls.parquet", columns=["season","k","t","lead","player_id","nfix","actual","actual_minutes","c_xmins","structural","ridge","ensemble"])
df = df[df.lead==0]
df["cl"]=df.season+"_"+df.k.astype(str)
out={}
for n,g in df.groupby("nfix"):
    if n==0 or len(g)<200: continue
    r={"n":int(len(g)),"gameweeks":int(g.cl.nunique())}
    for m in ("structural","ridge","ensemble"):
        r[m]={"mean_forecast":float(g[m].mean()),"mean_actual":float(g.actual.mean()),"bias_actual_minus_forecast":cluster_bootstrap((g.actual-g[m]).to_numpy(),g.cl.to_numpy(),n_boot=3000).as_dict()["ci95"]+[float((g.actual-g[m]).mean())]}
    r["minutes"]={"mean_xmins":float(g.c_xmins.mean()),"mean_actual_minutes":float(g.actual_minutes.mean()),"bias_ci95":cluster_bootstrap((g.actual_minutes-g.c_xmins).to_numpy(),g.cl.to_numpy(),n_boot=3000).as_dict()["ci95"]}
    # same restricted to likely starters (expected minutes >= 120 across the two fixtures or >= 60 for single)
    s=g[g.c_xmins>=(70*n)]
    r["starters"]={"n":int(len(s)),"ensemble_bias":float((s.actual-s.ensemble).mean()),"ensemble_bias_ci95":cluster_bootstrap((s.actual-s.ensemble).to_numpy(),s.cl.to_numpy(),n_boot=3000).as_dict()["ci95"],"mean_xmins":float(s.c_xmins.mean()),"mean_actual_minutes":float(s.actual_minutes.mean())}
    out[int(n)]=r
print(json.dumps(out,indent=1,default=float)[:3500])
json.dump(out,open("docs/v4/stage4/dgw_check.json","w"),indent=2,default=float)
