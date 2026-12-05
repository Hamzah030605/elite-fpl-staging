import json, numpy as np, pandas as pd, sys
sys.path.insert(0,"scripts/v5")
import k_dgw as K
from elitefpl import config
from elitefpl.backtest.history import SeasonData
from elitefpl.evaluation.bootstrap import cluster_bootstrap
fr=pd.read_parquet(config.PROCESSED_DIR/"v2"/"stage2_frame_controls.parquet")
fr=fr[(fr.lead==0)&fr.nfix.isin([1,2])].dropna(subset=["structural","ensemble"]).copy()
act=pd.concat([K.actual_components(s) for s in sorted(fr.season.unique())])
d=fr.merge(act,on=["season","t","player_id"]); d["cl"]=d.season+"_"+d.k.astype(str)
d["att_fc"]=d.c_pts_goals+d.c_pts_assists; d["att_act"]=d.a_goals+d.a_assists
dgw_teams=d[d.nfix==2].groupby("season").team.apply(lambda s:set(s)).to_dict()
d["dgw_team"]=[t in dgw_teams.get(s,set()) for s,t in zip(d.season,d.team)]
st=d[(d.c_xmins>=70)&(d.nfix==1)]
def b(m,col_a,col_f):
    x=(m[col_a]-m[col_f]).to_numpy(); r=cluster_bootstrap(x,m.cl.to_numpy(),n_boot=3000).as_dict(); return f"{r['mean']:+.3f} [{r['ci95'][0]:+.3f}, {r['ci95'][1]:+.3f}] n={len(m)}"
print("ATTACKING points (goals+assists) bias, likely starters:")
print("  single-fixture weeks, teams that have a DGW this season :", b(st[st.dgw_team],"att_act","att_fc"))
print("  single-fixture weeks, teams that never have a DGW       :", b(st[~st.dgw_team],"att_act","att_fc"))
print("  double-gameweek weeks (starters)                         :", b(d[(d.nfix==2)&(d.c_xmins>=140)],"att_act","att_fc"))
# team-level goals vs lambda
sd={s:SeasonData(s) for s in sorted(d.season.unique())}
rows=[]
for s,sdt in sd.items():
    fx=sdt.fixtures[sdt.fixtures.finished]
    goals={}
    for r in fx.itertuples():
        goals[(r.event,r.team_h)]=goals.get((r.event,r.team_h),0)+r.team_h_score; goals[(r.event,r.team_a)]=goals.get((r.event,r.team_a),0)+r.team_a_score
    tl=d[d.season==s].drop_duplicates(["t","team"])[["season","t","team","nfix","c_lam_for","k","cl"]]
    tl["goals"]=[goals.get((t,tm),np.nan) for t,tm in zip(tl.t,tl.team)]
    rows.append(tl.dropna(subset=["goals"]))
tl=pd.concat(rows); tl["dgw_team"]=[t in dgw_teams.get(s,set()) for s,t in zip(tl.season,tl.team)]
for lab,m in (("team goals vs lambda: single weeks, DGW-teams",tl[(tl.nfix==1)&tl.dgw_team]),("... single weeks, non-DGW teams",tl[(tl.nfix==1)&~tl.dgw_team]),("... double gameweeks",tl[tl.nfix==2])):
    x=(m.goals-m.c_lam_for).to_numpy(); r=cluster_bootstrap(x,m.cl.to_numpy(),n_boot=3000).as_dict()
    print(f"  {lab:48s} mean goals {m.goals.mean():.3f} vs lambda {m.c_lam_for.mean():.3f}  bias {r['mean']:+.3f} [{r['ci95'][0]:+.3f}, {r['ci95'][1]:+.3f}] n={len(m)}")
print("\nWALK-FORWARD CHECK of a DGW team-goal multiplier (ratio of actual goals to lambda in double-gameweek team-weeks):")
dg=tl[tl.nfix==2]
per=dg.groupby("season").apply(lambda x: pd.Series({"team_dgws":len(x),"goals":x.goals.sum(),"lambda":x.c_lam_for.sum(),"ratio":x.goals.sum()/x.c_lam_for.sum()}),include_groups=False)
print(per.round(3).to_string())
seasons=sorted(dg.season.unique())
for i in range(1,len(seasons)):
    prev=dg[dg.season.isin(seasons[:i])]; cur=dg[dg.season==seasons[i]]
    m=prev.goals.sum()/prev.c_lam_for.sum()
    mse0=((cur.goals-cur.c_lam_for)**2).mean(); mse1=((cur.goals-m*cur.c_lam_for)**2).mean()
    print(f"  fit on {seasons[:i]} multiplier {m:.3f} -> test {seasons[i]} (n={len(cur)}): bias before {np.mean(cur.goals-cur.c_lam_for):+.3f}, after {np.mean(cur.goals-m*cur.c_lam_for):+.3f}; MSE {mse0:.3f} -> {mse1:.3f}")
