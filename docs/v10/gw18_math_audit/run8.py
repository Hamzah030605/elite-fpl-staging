import sys, tempfile
sys.path.insert(0,".")
from audit_lib import *
RUN=Path(sys.argv[1]) if len(sys.argv)>1 else Path("/Users/malikyousufadem/elite-fpl-ledger/engine/GW18/20261229T125235Z-77310")
TAG=sys.argv[2] if len(sys.argv)>2 else "run8"
w=World(RUN)
out=[]
def P(*s):
    t=" ".join(str(x) for x in s); print(t,flush=True); out.append(t)
A,B="BB18, no transfers","Roll, BB19"
tn={t["id"]:t["short_name"] for t in w.boot["teams"]}; PRICE=w.price
# ---- corrected tree (affordability before the top-6 cut), legality verified independently
P("== CORRECTED GW19 RESPONSE TREES (actual selling prices, the plan's own bank, free transfers left after its planned moves)")
def tree(lab, top=9):
    p=[x for x in w.strat if x[0]==lab][0][2]; wk=p["weeks"]; w1=wk[1]
    ids19=w1["xi_ids"]+w1["bench_ids"]; chip="bb" if str(w1.get("chip") or "").lower()=="bb" else None
    bank=int(round(float(w1["itb_after"])*10)); free=max(0,int(w1["free_transfers"])-len(w1["in"]))
    sell={i:w.sell0.get(i,PRICE[i]) for i in ids19}; vec=w.es.vec("control",w.G0+1)
    risk=[r for r in w.risk_all if r["id"] in ids19]
    rows=[]; e_resp=e_none=0
    for mask in itertools.product((0,1),repeat=len(risk)):
        pr=1.0; banned=set()
        for m,r in zip(mask,risk):
            q=r["p_booked_within"][0]*1.0; pr*=q if m else 1-q
            if m: banned.add(r["id"])
        resp=best_response_fixed(ids19,banned,vec,w.es.pos,w.team,PRICE,sell,bank,free,w.pool,chip)
        e_resp+=pr*resp["net"]; e_none+=pr*resp["no_response"]; rows.append((pr,banned,resp))
    rows.sort(key=lambda x:-x[0])
    P(f"  {lab}: planned GW19 moves in {[w.name(i) for i in w1['in']]} out {[w.name(i) for i in w1['out']]}; bank £{bank/10:.1f}m; free transfers for the response {free}; expected GW19 value {e_resp:.2f} with the best response vs {e_none:.2f} without (gain {e_resp-e_none:+.2f}) [published-rate bookings]")
    for pr,banned,resp in rows[:top]:
        newsq=[i for i in ids19 if i not in {o for o,_ in resp["moves"]}]+[i for _,i in resp["moves"]]
        cnt={k:sum(1 for i in newsq if w.es.pos[i]==k) for k in (1,2,3,4)}; clubs={}
        for i in newsq: clubs[w.team[i]]=clubs.get(w.team[i],0)+1
        cost=sum(PRICE[i] for _,i in resp["moves"]); proceeds=sum(sell[o] for o,_ in resp["moves"]); ba=bank+proceeds-cost
        ok=len(set(newsq))==15 and cnt=={1:2,2:5,3:5,4:3} and max(clubs.values())<=3 and ba>=0 and all(w.el[i]["status"] in ("a","d") for _,i in resp["moves"])
        mv="; ".join(f"{w.name(o)} (sell £{sell[o]/10:.1f}m) -> {w.name(i)} (buy £{PRICE[i]/10:.1f}m, {tn[w.team[i]]}, xP {float(vec.get(i,0)):.2f})" for o,i in resp["moves"]) or "none"
        P(f"     banned {', '.join(w.name(i) for i in sorted(banned)) or 'nobody':26s} p={pr:.3f} | {mv} | bank £{bank/10:.1f}m -> £{ba/10:.1f}m | hits {resp['hits']} | LEGAL={ok} | gain {resp['gain']:+.2f}")
tree(B); tree(A)
# ---- 10. availability of the squad
P("\n== AVAILABILITY OF ALL 15 (official data in the run, fetched %s UTC)"%w.rec["data_fetched_at"][11:16])
mins18=w.es.mins("control",w.G0); vec18=w.es.vec("control",w.G0)
ids=[p.element for p in w.state.picks]
rows=[]
for i in ids:
    e=w.el[i]; fx_=[f for f in w.fx if f.get("event")==w.G0 and (f["team_h"]==e["team"] or f["team_a"]==e["team"])]
    opp="; ".join((tn[f["team_a"]]+" (H)") if f["team_h"]==e["team"] else (tn[f["team_h"]]+" (A)") for f in fx_) or "BLANK"
    rows.append({"player":e["web_name"],"pos":["","GK","DEF","MID","FWD"][e["element_type"]],"club":tn[e["team"]],"GW18 fixture":opp,"status":e["status"],"chance next round":e.get("chance_of_playing_next_round"),"news":(e.get("news") or "")[:40],"xMins":round(float(mins18.get(i,0)),1),
                 "P(start) model":round(w.model_p.get(i,float("nan")),2),"P(start) M1":round(w.m1_p.get(i,float("nan")),2),"P(any appearance)":round(w.auto.p_play(float(mins18.get(i,0)),w.es.pos[i]==1),3),"xP GW18":round(float(vec18.get(i,0)),2),"yellows":e["yellow_cards"],"reds":e["red_cards"]})
d=pd.DataFrame(rows); P(d.to_string(index=False))
P(f"  P(all 15 appear in GW18) = {float(np.prod(d['P(any appearance)'])):.3f}; expected non-appearances {float((1-d['P(any appearance)']).sum()):.2f}; nobody suspended (status 's'): {not any(w.el[i]['status']=='s' for i in ids)}; any injured/doubtful: {[w.name(i) for i in ids if w.el[i]['status']!='a']}")
# ---- 11. captaincy
P("\n== CAPTAINCY: Haaland vs B.Fernandes (control forecast, appearance probability from expected minutes, same distributional model as the simulation; independent matches)")
hid=[i for i in ids if w.el[i]["web_name"]=="Haaland"][0]; fid=[i for i in ids if w.el[i]["web_name"]=="B.Fernandes"][0]
sd=w.es.sd(w.G0); rng=np.random.default_rng(11); n=400000
def dr(i,Pm=1.0,mm=1.0):
    Pp=min(0.99,max(w.auto.p_play(float(mins18.get(i,0)),False),0.02)*Pm); mu=float(vec18.get(i,0))*mm; cond=mu/Pp
    sdc=np.sqrt(max(0.5,(float(sd.get(i,2.0))**2+mu**2)/Pp-cond**2)); return np.where(rng.random(n)<Pp,np.maximum(-2,rng.normal(cond,sdc,n)),0.0)
def cap_value(Cv,Vv): return np.where(Cv!=0.0,2*Cv,2*Vv)  # captain doubles; if captain does not appear the vice doubles
for tag,(Ph,Pf,mh,mf) in {"model":(1,1,1,1),"M1 ratios":(w.m1_ratio[hid],w.m1_ratio[fid],w.m1_ratio[hid],w.m1_ratio[fid]),"Haaland appearance 0.80":(0.80/0.91,1,1,1),"Haaland xP -10%":(1,1,0.9,1),"Haaland xP -20% and appearance 0.85":(0.85/0.91,1,0.8,1)}.items():
    H=dr(hid,Ph,mh); F=dr(fid,Pf,mf)
    cH=cap_value(H,F); cF=cap_value(F,H); dlt=cH-cF
    P(f"  {tag:38s} E[H] {H.mean():.2f} (appear {(H!=0).mean():.3f}) E[F] {F.mean():.2f} (appear {(F!=0).mean():.3f}) | captain H/vice F {cH.mean():.2f} vs captain F/vice H {cF.mean():.2f}: difference {dlt.mean():+.3f} (se {dlt.std()/np.sqrt(n):.3f}), P(H as captain better) {(dlt>0).mean():.3f}, sd of difference {dlt.std():.1f}")
f18=[f for f in w.fx if f.get("event")==w.G0 and (f["team_h"] in (w.el[hid]["team"],w.el[fid]["team"]) or f["team_a"] in (w.el[hid]["team"],w.el[fid]["team"]))]
for f in f18: P(f"  fixture: {tn[f['team_h']]} v {tn[f['team_a']]} kickoff {f['kickoff_time']}")
open(Path.home()/f"elite-fpl-evidence/gw18/audit_20261229/08_{TAG}.txt","w").write("\n".join(out))
