import itertools, time, sys, pickle
sys.path.insert(0,".")
from audit_lib import *
RUN=Path("/Users/malikyousufadem/elite-fpl-ledger/engine/GW18/20261229T125235Z-77310")
w=World(RUN); N=20000
A,B="BB18, no transfers","Roll, BB19"
out=[]
def P(*s):
    t=" ".join(str(x) for x in s); print(t,flush=True); out.append(t)
# deterministic forecasts per week
fc={}
for lab,pid,p in w.strat:
    pv={r["gw"]:r["net"] for r in EV.plan_values(p["weeks"], w.es, "control")["weeks"]}
    fc[lab]=pv
P("FORECAST (control, plan values per week, hits charged):")
for lab in (A,B,"BB18, 1 transfer","1 transfer, BB19"): P(f"  {lab:24s} GW18 {fc[lab][18]:.3f} GW19 {fc[lab][19]:.3f} two-week {fc[lab][18]+fc[lab][19]:.3f}")
f2={lab:fc[lab][18]+fc[lab][19] for lab in fc}
P(f"  forecast two-week gap BB19 - BB18 = {f2[B]-f2[A]:+.3f}")
# 2^3 factorial: injuries, bans, response
base=dict(); cfgs={}
for inj,ban,resp in itertools.product((0,1),repeat=3):
    if resp and not (inj or ban): continue
    t=time.time(); r=simulate(w,N,inj_on=bool(inj),ban_on=bool(ban),resp_on=bool(resp)); cfgs[(inj,ban,resp)]=r
    P(f"  config inj={inj} ban={ban} resp={resp}: {A} {r[A]['total'].mean():.3f} (g18 {r[A]['g18'].mean():.3f}, g19 {r[A]['g19'].mean():.3f}) | {B} {r[B]['total'].mean():.3f} (g18 {r[B]['g18'].mean():.3f}, g19 {r[B]['g19'].mean():.3f}) | diff B-A {r[B]['total'].mean()-r[A]['total'].mean():+.3f}  [{time.time()-t:.0f}s]")
cfgs[(0,0,1)]=cfgs[(0,0,0)]
def D(c): r=cfgs[c]; return r[B]["total"].mean()-r[A]["total"].mean()
def DA(c): return cfgs[c][A]["total"].mean()
def DB(c): return cfgs[c][B]["total"].mean()
# Shapley over factors (inj, ban, resp)
fac=[0,1,2]
def shap(f,val):
    tot=0
    for perm in itertools.permutations(fac):
        pre=[0,0,0]
        for x in perm:
            if x==f:
                with_=list(pre); with_[f]=1
                tot+=val(tuple(with_))-val(tuple(pre)); break
            pre[x]=1
    return tot/6
names=["extra injuries (GW19, 2.5% unflagged + flagged)","yellow-card bans (booked in GW18 -> out in GW19)","best GW19 response (free transfers)"]
P("\nBASELINE sim with no extras (availability draws only) vs forecast: BB18 %.3f vs %.3f ; Roll %.3f vs %.3f"%(DA((0,0,0)),f2[A],DB((0,0,0)),f2[B]))
P("difference B-A: forecast %+.3f ; sim without extras %+.3f ; published %+.3f"%(f2[B]-f2[A],D((0,0,0)),D((1,1,1))))
P("\nSHAPLEY attribution of the published adjustment (mean points, two weeks):")
for nm,f in zip(names,fac):
    P(f"  {nm:55s} BB18 {shap(f,DA):+.3f}   BB19 {shap(f,DB):+.3f}   relative (BB19 - BB18) {shap(f,D):+.3f}")
P(f"  sampling/truncation/XI-selection (sim without extras minus forecast)       BB18 {DA((0,0,0))-f2[A]:+.3f}   BB19 {DB((0,0,0))-f2[B]:+.3f}   relative {D((0,0,0))-(f2[B]-f2[A]):+.3f}")
tot_rel=D((1,1,1))-(f2[B]-f2[A]); P(f"  TOTAL relative adjustment (published sim difference minus forecast difference): {tot_rel:+.3f}")
pickle.dump({k:{kk:{a:b for a,b in vv.items() if a in ('total','g18','g19','resp_gain','nmoves','hits19')} for kk,vv in v.items() if kk in (A,B)} for k,v in cfgs.items()}, open("cfgs.pkl","wb"))
# autosub / vice cover
r=simulate(w,N,autosub=True); cfgs["autosub"]=r
P(f"\nWITH automatic substitutions and vice-captain cover (normal weeks; published risks on): {A} {r[A]['total'].mean():.3f} ({r[A]['total'].mean()-DA((1,1,1)):+.3f})  {B} {r[B]['total'].mean():.3f} ({r[B]['total'].mean()-DB((1,1,1)):+.3f}); diff B-A {r[B]['total'].mean()-r[A]['total'].mean():+.3f}")
r0=simulate(w,N,autosub=True,inj_on=False,ban_on=False,resp_on=False)
P(f"  autosub with no extras: {A} {r0[A]['total'].mean():.3f} {B} {r0[B]['total'].mean():.3f} diff B-A {r0[B]['total'].mean()-r0[A]['total'].mean():+.3f}; forecast autosub-aware values (control): ")
# deterministic autosub-aware forecast per strategy: normal week via auto.full
for lab in (A,B):
    p=[x for x in w.strat if x[0]==lab][0][2]; wk=p["weeks"]
    vals=[]
    for wi in wk[:2]:
        ids=wi["xi_ids"]+wi["bench_ids"]; chip="bb" if str(wi.get("chip") or "").lower()=="bb" else None
        vals.append(w.auto.full(ids,"control",wi["gw"],1.0,chip)["autosub_xp"])
    P(f"    {lab}: autosub-aware forecast GW18 {vals[0]:.2f} GW19 {vals[1]:.2f} two-week {sum(vals):.2f} (hits {wk[0]['hits']+wk[1]['hits']})")
open(Path.home()/"elite-fpl-evidence/gw18/audit_20261229/01_decomposition.txt","w").write("\n".join(out))
