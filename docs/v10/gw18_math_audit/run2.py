import time, sys, pickle
sys.path.insert(0,".")
from audit_lib import *
RUN=Path("/Users/malikyousufadem/elite-fpl-ledger/engine/GW18/20261229T125235Z-77310")
w=World(RUN); N=20000
A,B="BB18, no transfers","Roll, BB19"
out=[]
def P(*s):
    t=" ".join(str(x) for x in s); print(t,flush=True); out.append(t)
V={
 "V0 published (no autosub, independent bookings, 2.5% extra injury)": dict(),
 "V1 + autosubs and vice-captain cover in every week": dict(autosub=True),
 "V2 = V1 + booking only if the player appears in GW18": dict(autosub=True,book_cond=True),
 "V3 = V2 + availability held at forecast (no double count of bans/injuries)": dict(autosub=True,book_cond=True,no_double_count=True),
 "V4 = V2 + response uses the plan's own GW19 bank (bank fix)": dict(autosub=True,book_cond=True,bank_fix=True),
 "V5 = V2 + straight reds 0.4% per appearance": dict(autosub=True,book_cond=True,red=0.004),
 "V6 = V2 without extra injuries (flagged only) ": dict(autosub=True,book_cond=True,p_inj_unflagged=0.0),
 "V7 = V2 without bookings (no bans at all)": dict(autosub=True,book_cond=True,ban_on=False),
 "V8 = V2 without any extras (availability draws only)": dict(autosub=True,book_cond=True,ban_on=False,inj_on=False,resp_on=False),
}
res={}
P("variant | BB18 0T mean | Roll+BB19 mean | diff (BB19 - BB18) | P(BB18 0T > Roll+BB19)")
for k,cfg in V.items():
    t=time.time(); r=simulate(w,N,**cfg); res[k]=r
    d=r[B]["total"]-r[A]["total"]
    P(f"{k:78s} {r[A]['total'].mean():8.3f} {r[B]['total'].mean():8.3f} {d.mean():+7.3f}  P(BB18 better)={(d<0).mean():.3f}  [{time.time()-t:.0f}s]")
pickle.dump({k:{kk:{a:b for a,b in vv.items() if a in ('total','g18','g19','resp_gain','nmoves','hits19')} for kk,vv in v.items() if kk in (A,B)} for k,v in res.items()}, open("run2.pkl","wb"))
open(Path.home()/"elite-fpl-evidence/gw18/audit_20261229/02_fidelity_variants.txt","w").write("\n".join(out))
