import time, sys, pickle
sys.path.insert(0,".")
from audit_lib import *
RUN=Path("/Users/malikyousufadem/elite-fpl-ledger/engine/GW18/20261229T125235Z-77310")
w=World(RUN); N=20000
A,B="BB18, no transfers","Roll, BB19"
out=[]
def P(*s):
    t=" ".join(str(x) for x in s); print(t,flush=True); out.append(t)
BASE=dict(autosub=True,book_cond=True,bank_fix=True)
def line(tag,r):
    d=r[B]["total"]-r[A]["total"]
    P(f"{tag:70s} BB18 0T {r[A]['total'].mean():8.3f}  Roll+BB19 {r[B]['total'].mean():8.3f}  diff(BB19-BB18) {d.mean():+7.3f}  P(BB18 better) {(d<0).mean():.3f}")
    return d.mean()
P("== V3 corrected: availability held at the forecast (no double count of bans/injuries)")
r=simulate(w,N,autosub=True,book_cond=True,no_double_count=True); line("V3 corrected (V2 + no double count)",r)
r=simulate(w,N,autosub=True,book_cond=True,bank_fix=True,no_double_count=True); line("V3b corrected + bank fix",r)
P("\n== BASE = autosubs+vice cover, booking only if appears, response uses the plan's bank")
rb=simulate(w,N,**BASE,ext=True); line("BASE two-week",rb)
grid={}
P("\n== sensitivity: booking probability scale")
for sc in (0.0,0.5,1.0,1.5): line(f"book_scale {sc}",simulate(w,N,**BASE,book_scale=sc))
P("\n== sensitivity: unflagged injury probability in GW19")
for pi in (0.0,0.025,0.05): line(f"p_inj_unflagged {pi}",simulate(w,N,**BASE,p_inj_unflagged=pi))
P("\n== sensitivity: availability (all appearance probabilities x factor)")
ids=list(w.U)
for f in (0.93,1.0,1.04): line(f"avail x{f}",simulate(w,N,**BASE,avail_mult={i:f for i in ids}))
P("\n== minutes challenger M1 (start-probability ratio applied to appearance probability and expected points, both weeks; GW19 uses the GW18 ratio: approximation)")
line("M1",simulate(w,N,**BASE,avail_mult=w.m1_ratio,mu_mult=w.m1_ratio))
P("\n== red cards")
line("reds 0.4%",simulate(w,N,**BASE,red=0.004))
P("\n== GW19 free transfers available to the response")
for fo in (1,2,3): line(f"response free transfers fixed at {fo}",simulate(w,N,**BASE,free_override=fo))
# extension through GW22
P("\n== EXTENDED to GW22 (plan squads in GW20-22, no further bans/injuries; autosubs; planned hits charged)")
for tag,cfg in (("BASE",BASE),("published-style (no autosub)",dict())):
    r=simulate(w,N,**cfg,ext=True)
    for lab in (A,B,"BB18, 1 transfer","1 transfer, BB19"): pass
    d=r[B]["total5"]-r[A]["total5"]
    P(f"{tag:30s} five-week means BB18 0T {r[A]['total5'].mean():.3f}  Roll+BB19 {r[B]['total5'].mean():.3f} diff(BB19-BB18) {d.mean():+.3f} sd {d.std():.2f} P(BB18 better) {(d<0).mean():.3f}; GW20-22 only: {r[A]['ext'].mean():.3f} vs {r[B]['ext'].mean():.3f}")
pickle.dump({"BASE":{k:{a:b for a,b in v.items() if a in ('total','total5','ext','g18','g19','nmoves','hits19','resp_gain')} for k,v in rb.items()}}, open("run3_base.pkl","wb"))
open(Path.home()/"elite-fpl-evidence/gw18/audit_20261229/03_sensitivity.txt","w").write("\n".join(out))
