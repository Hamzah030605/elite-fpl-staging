import sys, json
sys.path.insert(0, "scripts/v4")
import pandas as pd, numpy as np
from elitefpl import config
from elitefpl.backtest.history import SeasonData
import s46_returners as S
from elitefpl.evaluation.bootstrap import cluster_bootstrap
fr = pd.read_parquet(config.PROCESSED_DIR/"v2"/"stage2_frame_controls.parquet", columns=["season","k","t","player_id","c_xmins","actual_minutes","nfix"])
dp = pd.read_parquet(config.PROCESSED_DIR/"v2"/"expD_predictions.parquet")
print("expD columns:", dp.columns.tolist())
keys=[c for c in ("season","k","t","player_id") if c in dp.columns]
df = fr.merge(dp[keys+["d_emin"]], on=keys, how="left")
df = df[(df.t==df.k)&(df.nfix==1)]
rows=[]
for season in S.SEASONS:
    gw = SeasonData(season).gw
    for k in range(6, S.LAST_K.get(season,38)+1):
        R,Sg = S.cohorts(gw,k)
        sub = df[(df.season==season)&(df.k==k)]
        for name,ids in (("returners",R),("regulars",Sg)):
            x = sub[sub.player_id.isin(ids)]
            for r in x.itertuples(): rows.append((name,season,k,r.c_xmins,r.d_emin,r.actual_minutes))
d=pd.DataFrame(rows,columns=["cohort","season","k","structural_xmin","D_xmin","actual"]); d["cl"]=d.season+"_"+d.k.astype(str)
out={}
for c,g in d.groupby("cohort"):
    g=g.dropna(subset=["D_xmin"])
    out[c]={"n":len(g),"mean_actual_min":g.actual.mean(),"mean_structural_xmin":g.structural_xmin.mean(),"mean_D_xmin":g.D_xmin.mean(),
            "structural_bias_min":cluster_bootstrap((g.actual-g.structural_xmin).to_numpy(),g.cl.to_numpy(),n_boot=3000).as_dict()["ci95"],
            "D_bias_min":cluster_bootstrap((g.actual-g.D_xmin).to_numpy(),g.cl.to_numpy(),n_boot=3000).as_dict()["ci95"],
            "structural_rmse":float(np.sqrt(((g.actual-g.structural_xmin)**2).mean())),"D_rmse":float(np.sqrt(((g.actual-g.D_xmin)**2).mean()))}
print(json.dumps(out,indent=1,default=float))
json.dump(out,open("docs/v4/stage4/s46_returners_D.json","w"),indent=2,default=float)
