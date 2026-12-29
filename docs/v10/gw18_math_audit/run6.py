import sys, pickle, itertools
sys.path.insert(0,".")
from audit_lib import *
RUN=Path("/Users/malikyousufadem/elite-fpl-ledger/engine/GW18/20261229T125235Z-77310")
w=World(RUN); N=20000
A,B="BB18, no transfers","Roll, BB19"
out=[]
def P(*s):
    t=" ".join(str(x) for x in s); print(t,flush=True); out.append(t)
CAL=dict(autosub=True,book_cond=True,bank_fix=True,book_flat=0.158)
def mean(r,l,k="total"): return r[l][k].mean()
# ---- (1)/(2) factorial under the calibrated model + bridge
P("== BRIDGE from the published simulation to the calibrated one (difference BB19 - BB18, two weeks; positive = waiting better)")
steps=[("published",dict()),("+ automatic substitutions and vice cover",dict(autosub=True)),("+ booking only if the player appears in GW18",dict(autosub=True,book_cond=True)),("+ response uses the plan's own bank (bank fix)",dict(autosub=True,book_cond=True,bank_fix=True)),("+ booking rate recalibrated to history (0.158 per appearance)",dict(CAL))]
prev=None
for tag,cfg in steps:
    r=simulate(w,N,**cfg); d=mean(r,B)-mean(r,A)
    P(f"  {tag:62s} {d:+.3f}" + (f"   (step {d-prev:+.3f})" if prev is not None else "")); prev=d
P("\n== SHAPLEY attribution inside the calibrated model (factors: extra injuries, bans, best response); relative = BB19 minus BB18")
cfg={}
for inj,ban,resp in itertools.product((0,1),repeat=3):
    if resp and not (inj or ban): continue
    cfg[(inj,ban,resp)]=simulate(w,N,**dict(CAL,inj_on=bool(inj),ban_on=bool(ban),resp_on=bool(resp)))
cfg[(0,0,1)]=cfg[(0,0,0)]
D=lambda c: mean(cfg[c],B)-mean(cfg[c],A); DA=lambda c: mean(cfg[c],A); DB=lambda c: mean(cfg[c],B)
def shap(f,val):
    t=0
    for perm in itertools.permutations(range(3)):
        pre=[0,0,0]
        for x in perm:
            if x==f: wi=list(pre); wi[f]=1; t+=val(tuple(wi))-val(tuple(pre)); break
            pre[x]=1
    return t/6
for nm,f in zip(("extra injuries","bans","best response"),range(3)): P(f"  {nm:16s} BB18 {shap(f,DA):+.3f}  BB19 {shap(f,DB):+.3f}  relative {shap(f,D):+.3f}")
P(f"  forecast-gap (autosub-aware, no extras) {D((0,0,0)):+.3f}; total published-model relative to calibrated: {D((1,1,1)):+.3f}")
# ---- (12) single transfers
P("\n== SINGLE-TRANSFER ROBUSTNESS (calibrated model, two-week and five-week; difference = with the transfer minus without it)")
r=simulate(w,N,**CAL,ext=True)
for a_,b_,tag in (("BB18, no transfers","BB18, 1 transfer","BB18: Wirtz -> Gibbs-White"),("Roll, BB19","1 transfer, BB19","BB19: Wirtz -> Gibbs-White (GW18)"),("BB18, no transfers","BB18, 2 transfers","BB18: two transfers"),("Roll, BB19","2 transfers, BB19","BB19: two transfers")):
    d2=r[b_]["total"]-r[a_]["total"]; d5=r[b_]["total5"]-r[a_]["total5"]
    P(f"  {tag:36s} two-week {d2.mean():+.3f} (se {d2.std()/np.sqrt(N):.3f}, P(better) {(d2>0).mean():.3f}); five-week {d5.mean():+.3f} (se {d5.std()/np.sqrt(N):.3f}, P(better) {(d5>0).mean():.3f}); sd of difference {d2.std():.1f} / {d5.std():.1f}")
rM=simulate(w,N,**CAL,ext=True,avail_mult=w.m1_ratio,mu_mult=w.m1_ratio)
d=rM["BB18, 1 transfer"]["total5"]-rM["BB18, no transfers"]["total5"]; P(f"  under the minutes challenger: BB18 1T minus 0T five-week {d.mean():+.3f}; Wirtz start probability model {w.model_p[[i for i,e in w.el.items() if e['web_name']=='Wirtz'][0]]:.2f} vs M1 {w.m1_p[[i for i,e in w.el.items() if e['web_name']=='Wirtz'][0]]:.2f}")
# ---- engines spread (deterministic, plan values by engine, no autosub)
P("\n== FORECAST ENGINE SPREAD for the gap Roll+BB19 minus BB18 0T (plan values, pure points, hits charged)")
rows=[]
for eng in ("control","d4","struct","ridge","a1","d5","d6","avg","cons3"):
    try:
        v={}
        for lab in (A,B):
            wk=[x for x in w.strat if x[0]==lab][0][2]["weeks"]
            pv=EV.plan_values(wk,w.es,eng); per={r_["gw"]:r_["net"] for r_ in pv["weeks"]}
            v[lab]=(per[18]+per[19], sum(per.get(g,0) for g in range(18,23)))
        rows.append((eng, v[B][0]-v[A][0], v[B][1]-v[A][1]))
    except Exception as e: rows.append((eng,None,str(e)[:60]))
for e,a2,a5 in rows: P(f"  {e:8s} two-week gap {a2 if a2 is None else round(a2,3)}   five-week gap {a5 if isinstance(a5,str) or a5 is None else round(a5,3)}")
# ---- (5) tree verification with real prices, funds and legal replacements
P("\n== GW19 RESPONSE TREE VERIFICATION (actual selling prices; bank = the plan's own bank after its GW19 moves; legality checked independently)")
tn={t["id"]:t["short_name"] for t in w.boot["teams"]}
PRICE=w.price
def verify(lab, top=7):
    p=[x for x in w.strat if x[0]==lab][0][2]; wk=p["weeks"]; w1=wk[1]
    ids19=w1["xi_ids"]+w1["bench_ids"]; chip="bb" if str(w1.get("chip") or "").lower()=="bb" else None
    bank=int(round(float(w1["itb_after"])*10)); free=max(0,int(w1["free_transfers"])-len(w1["in"]))
    sell={i:w.sell0.get(i,PRICE[i]) for i in ids19}
    risk=[r for r in w.risk_all if r["id"] in ids19]
    tr=ST.tree(ids19,risk,w.es.vec("control",w.G0+1),w.es.pos,w.team,PRICE,sell,bank,free,w.pool,chip,{i:w.name(i) for i in ids19})
    P(f"  {lab}: GW19 squad after its planned moves {[w.name(i) for i in w1['in']]} in / {[w.name(i) for i in w1['out']]} out; bank £{bank/10:.1f}m; free transfers left for the response {free}; at-risk {[(r['name'],r['p_booked_within'][0]) for r in risk]}")
    for s in tr["scenarios"][:top]:
        newsq=[i for i in ids19 if i not in {o for o,_ in s["moves"]}]+[i for _,i in s["moves"]]
        cnt={k:sum(1 for i in newsq if w.es.pos[i]==k) for k in (1,2,3,4)}; clubs={}
        for i in newsq: clubs[w.team[i]]=clubs.get(w.team[i],0)+1
        cost_in=sum(PRICE[i] for _,i in s["moves"]); proceeds=sum(sell[o] for o,_ in s["moves"]); bank_after=bank+proceeds-cost_in
        ok=len(newsq)==15 and len(set(newsq))==15 and cnt=={1:2,2:5,3:5,4:3} and max(clubs.values())<=3 and bank_after>=0 and all(w.el[i]["status"] in ("a","d") for _,i in s["moves"])
        mv="; ".join(f"{w.name(o)} (sell £{sell[o]/10:.1f}m, {tn[w.team[o]]}) -> {w.name(i)} (buy £{PRICE[i]/10:.1f}m, {tn[w.team[i]]}, status {w.el[i]['status']}, xP {float(w.es.vec('control',w.G0+1).get(i,0)):.2f})" for o,i in s["moves"]) or "none"
        P(f"     banned {', '.join(s['banned_names']) or 'nobody':28s} p={s['probability']:.3f} | {mv} | bank {bank/10:.1f} -> {bank_after/10:.1f} | hits {s['hits']} | position counts {cnt} max per club {max(clubs.values())} | LEGAL={ok} | gain {s['value_with_response']-s['value_no_response']:+.2f}")
    return tr
verify(B); verify(A)
open(Path.home()/"elite-fpl-evidence/gw18/audit_20261229/06_bridge_transfers_tree.txt","w").write("\n".join(out))
