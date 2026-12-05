import sys; sys.path.insert(0,"scripts/v5")
import numpy as np, pandas as pd
import g_world as G
from elitefpl.experiments import sim_world as SW
for k in (12,24):
    f,el,boot=G.ctx(k); cm=G._CTX["cm"]
    tot=None; n=300
    for s in range(n):
        w=SW.World(f,k,5,SW.WorldParams(),s,cm.marginals)
        pts,_=w.outcome(0); v=np.array([pts[i] for i in w.ids]); tot=v if tot is None else tot+v
    sim=tot/n
    ens=f[f.t==k].set_index("player_id")["ensemble"].reindex(w.ids).fillna(0).to_numpy()
    top=ens>2.5
    print(f"k={k}: players with forecast>2.5: {top.sum()} | mean forecast {ens[top].mean():.3f} vs mean simulated {sim[top].mean():.3f} (ratio {sim[top].mean()/ens[top].mean():.3f}); all players ratio {sim.sum()/ens.sum():.3f}; corr {np.corrcoef(sim[top],ens[top])[0,1]:.3f}")
