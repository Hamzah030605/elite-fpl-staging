import sys, itertools
sys.path.insert(0,".")
from audit_lib import *
RUN=Path("/Users/malikyousufadem/elite-fpl-ledger/engine/GW18/20261229T125235Z-77310")
w=World(RUN)
out=[]
def P(*s):
    t=" ".join(str(x) for x in s); print(t,flush=True); out.append(t)
# ---------- 3. booking probabilities: individual, formula, history
P("INDIVIDUAL BOOKING PROBABILITIES (S9 squad players on four cautions; model: p = (y + 12*0.13)/(appearances + 12), per appearance; applied per match)")
squad=[p.element for p in w.state.picks]
risk=[r for r in INV.suspension_exposure(squad,w.el,w.fx)]
mins=w.es.mins("control",w.G0)
rows=[]
for r in risk:
    e=w.el[r["id"]]; apps=max(1,int(e.get("starts") or 0)+(1 if (e.get("minutes") or 0)>0 and not e.get("starts") else 0))
    Pp=w.auto.p_play(float(mins.get(r["id"],0)), w.es.pos[r["id"]]==1)
    rows.append({"player":r["name"],"club":e["team"],"yellows":r["yellows"],"appearances(starts)":apps,"raw y/apps":round(r["yellows"]/apps,3),"shrunk p/appearance":r["p_booked_per_match"],"P(appears GW18)":round(Pp,3),"p x P(appears) (conditional version)":round(r["p_booked_per_match"]*Pp,3),"xMins":round(float(mins.get(r["id"],0)),0)})
df=pd.DataFrame(rows); P(df.to_string(index=False))
p=np.array([r["p_booked_per_match"] for r in risk]); pc=np.array([x["p x P(appears) (conditional version)"] for x in rows])
def pb_dist(p):
    d=np.array([1.0])
    for q in p: d=np.convolve(d,[1-q,q])
    return d
P("\nP(at least one booked in GW18) with the model p: %.3f ; with p x P(appears): %.3f"%(1-np.prod(1-p),1-np.prod(1-pc)))
# ---------- 4. distribution of the number of suspensions (S9 squad as it stands now: five players)
P("\nDISTRIBUTION OF THE NUMBER OF PLAYERS BANNED FOR GW19 (current squad, five on four cautions), independent bookings:")
for tag,q in (("model p (published)",p),("conditional on appearing (p x P(appears))",pc),("booking rate x0.5",p*0.5),("booking rate x1.5",np.minimum(1,p*1.5))):
    d=pb_dist(q); P(f"  {tag:46s} " + "  ".join(f"{k}: {v:.3f}" for k,v in enumerate(d)) + f"   P(>=1) {1-d[0]:.3f}  P(>=2) {1-d[0]-d[1]:.3f}  expected {sum(k*v for k,v in enumerate(d)):.2f}")
# correlated bookings: same-club players (BHA De Cuyper+Groß): gaussian copula rho
from itertools import product
rng=np.random.default_rng(5); n=400000
names=[r["name"] for r in risk]; clubs=[w.el[r["id"]]["team"] for r in risk]
P("\n  with positive correlation between teammates in the same match (Gaussian copula; BHA: De Cuyper and Groß are the only same-club pair in the squad):")
from statistics import NormalDist
for rho in (0.0,0.15,0.3,0.5):
    z=rng.standard_normal((n,len(risk))); 
    for a,b in itertools.combinations(range(len(risk)),2):
        if clubs[a]==clubs[b]: z[:,b]=rho*z[:,a]+np.sqrt(1-rho**2)*z[:,b]
    thr=np.array([NormalDist().inv_cdf(1-q) for q in p]); booked=z>thr
    k=booked.sum(1); dist=np.bincount(k,minlength=len(risk)+1)/n
    P(f"  rho={rho:.2f}: " + "  ".join(f"{i}: {v:.3f}" for i,v in enumerate(dist)) + f"   P(>=1) {1-dist[0]:.3f}")
# ---------- history: calibrate the per-appearance rate for players on 4 cautions (y%5==4)
P("\nHISTORICAL CHECK OF THE PER-APPEARANCE BOOKING RATE (vaastav merged_gw, all players, rows with minutes>0; cautions counted within the season)")
tot=[]
for season in ("2022-23","2023-24","2024-25","2025-26","2026-27"):
    f=Path.home()/f"elite-fpl-staging-2/data/raw/vaastav/{season}/merged_gw.csv"
    if not f.exists(): continue
    d=pd.read_csv(f,usecols=["element","GW","minutes","starts","yellow_cards","kickoff_time"] if "starts" in pd.read_csv(f,nrows=1).columns else ["element","GW","minutes","yellow_cards","kickoff_time"]).sort_values(["element","kickoff_time"])
    if "starts" not in d: d["starts"]=(d.minutes>=45).astype(int)
    d["y_before"]=d.groupby("element").yellow_cards.cumsum()-d.yellow_cards
    d["starts_before"]=d.groupby("element").starts.cumsum()-d.starts
    d["min_before"]=d.groupby("element").minutes.cumsum()-d.minutes
    d["apps"]=np.maximum(1,d.starts_before+((d.min_before>0)&(d.starts_before==0)).astype(int))
    d["p"]=(d.y_before+12*0.13)/(d.apps+12)
    pl=d[(d.minutes>0)&(d.y_before%5==4)&(d.y_before<9)].copy(); pl["booked"]=(pl.yellow_cards>0).astype(int); pl["season"]=season
    tot.append(pl)
    P(f"  {season}: n={len(pl):5d} appearances at 4 cautions; predicted {pl.p.mean():.3f}; actual booked {pl.booked.mean():.3f} (se {np.sqrt(pl.booked.mean()*(1-pl.booked.mean())/len(pl)):.3f})")
T=pd.concat(tot)
P(f"  ALL: n={len(T)} predicted {T.p.mean():.3f}; actual {T.booked.mean():.3f} (se {np.sqrt(T.booked.mean()*(1-T.booked.mean())/len(T)):.3f})")
c=np.polyfit(T.p,T.booked,1); P(f"  calibration slope of actual on predicted (OLS) {c[0]:.2f}, intercept {c[1]:+.3f}")
T3=T[T.season.isin(["2023-24","2024-25","2025-26"])]; P(f"  three seasons 2023-26: n={len(T3)} predicted {T3.p.mean():.3f} actual {T3.booked.mean():.3f}; ratio actual/predicted {T3.booked.mean()/T3.p.mean():.2f}; unconditional on appearing x ~0.91 -> {T3.booked.mean()*0.91:.3f} per match")
T["bin"]=pd.qcut(T.p,4,duplicates="drop"); P(T.groupby("bin",observed=True).agg(n=("booked","size"),pred=("p","mean"),actual=("booked","mean")).round(3).to_string())
# P(appear) for such players
P("  probability these players appear (minutes>0) in the NEXT match is part of the forecast (see availability); unconditional booking chance = per-appearance rate x P(appears).")
open(Path.home()/"elite-fpl-evidence/gw18/audit_20261229/04_bookings.txt","w").write("\n".join(out))
