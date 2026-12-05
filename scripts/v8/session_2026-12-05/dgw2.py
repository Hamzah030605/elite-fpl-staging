import json, numpy as np, pandas as pd
from elitefpl import config
from elitefpl.evaluation.bootstrap import cluster_bootstrap
df = pd.read_parquet(config.PROCESSED_DIR/"v2"/"stage2_frame_controls.parquet", columns=["season","k","t","lead","player_id","nfix","actual","actual_minutes","c_xmins","structural","ridge","ensemble","element_type"])
df = df[(df.lead==0)].dropna(subset=["ensemble","structural","ridge"]).copy()
df["cl"]=df.season+"_"+df.k.astype(str)
out={}
def ci(x,cl): 
    b=cluster_bootstrap(x.to_numpy(),cl.to_numpy(),n_boot=4000).as_dict(); return [round(b["mean"],3),round(b["ci95"][0],3),round(b["ci95"][1],3)]
for label,mask in (("single fixture",df.nfix==1),("double gameweek (2 fixtures)",df.nfix==2),("DGW likely starters (xmins>=140)",(df.nfix==2)&(df.c_xmins>=140)),("single, likely starters (xmins>=70)",(df.nfix==1)&(df.c_xmins>=70))):
    g=df[mask]
    out[label]={"n":int(len(g)),"clusters":int(g.cl.nunique()),"mean_forecast":round(float(g.ensemble.mean()),3),"mean_actual":round(float(g.actual.mean()),3),
                "ensemble_bias [mean, lo, hi]":ci(g.actual-g.ensemble,g.cl),"structural_bias":ci(g.actual-g.structural,g.cl),"ridge_bias":ci(g.actual-g.ridge,g.cl),
                "relative_bias_pct":round(100*float((g.actual-g.ensemble).mean()/g.ensemble.mean()),1)}
g=df[df.nfix==2]
out["DGW by season"]={s:{"n":int(len(x)),"bias":round(float((x.actual-x.ensemble).mean()),3)} for s,x in g.groupby("season")}
out["DGW by position"]={int(p):{"n":int(len(x)),"bias":round(float((x.actual-x.ensemble).mean()),3)} for p,x in g.groupby("element_type")}
print(json.dumps(out,indent=1))
json.dump(out,open("docs/v4/stage4/dgw_check.json","w"),indent=2)
