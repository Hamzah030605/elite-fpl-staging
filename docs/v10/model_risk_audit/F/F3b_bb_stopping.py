"""F3b: Bench Boost timing as finite-horizon optimal stopping, lead-aware, nested walk-forward, cluster-bootstrapped.
Input: blocks from F3_bb_build.py (static plausible squads, forecasts at every origin u for every later week w, realised net Bench Boost value).
Engine analogue = 'rolling certainty-equivalent' (each week play iff the current forecast value >= the best forecast value of any remaining week, re-planned weekly)."""
import sys, pickle; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from common import *
SC = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/audit2/F")
recs = pickle.load(open(SC/"bb_blocks.pkl","rb"))
B = pd.DataFrame([{k:v for k,v in r.items() if k not in ("Fb","net","gross")} for r in recs])
B["Fb"]=[r["Fb"] for r in recs]; B["net"]=[r["net"] for r in recs]
B["cl"]=B.season+"_"+(B.s0//5).astype(str)
print(f"blocks total {len(B)}; complete-case {B.complete.sum()}; irregular(DGW/BGW inside) {B.irregular.sum()}; seasons {B.season.value_counts().to_dict()}")
USE = B[~B.irregular].copy()
print(f"primary sample (no DGW/BGW week inside block): {len(USE)} blocks, {USE.cl.nunique()} clusters; DGW/BGW blocks EXCLUDED (history cannot support the chip's double-gameweek value)")

def fit_ab(train, n):
    """a_L,b_L by lead from pooled (u,w) pairs of training blocks: net[w] ~ a + b*Fb[u,w]"""
    out={}
    for L in range(0,n):
        x=[];y=[]
        for Fb,net in zip(train.Fb, train.net):
            for u in range(0,n-L):
                x.append(Fb[u,u+L]); y.append(net[u+L])
        x=np.array(x); y=np.array(y)
        b=np.cov(x,y)[0,1]/x.var(ddof=1); a=y.mean()-b*x.mean(); out[L]=(a,b)
    return out
def dp_thresholds(x0, n):
    V={1:float(np.mean(x0))}
    for m in range(2,n+1): V[m]=float(np.mean(np.maximum(x0, V[m-1])))
    return V
def run(Fb, net, n, pol, par=None):
    F=Fb[:n,:n]; y=net[:n]
    if pol=="play first week": return y[0], 0
    if pol=="play last week": return y[n-1], n-1
    if pol=="fixed plan: best forecast week at s0 (open loop)": j=int(np.argmax(F[0])); return y[j], j
    if pol=="rolling certainty-equivalent (engine analogue)":
        for u in range(n):
            if u==n-1 or F[u,u]>=F[u,u+1:].max(): return y[u], u
    if pol.startswith("threshold"):
        tau=par
        for u in range(n):
            if u==n-1 or F[u,u]>=tau: return y[u], u
    if pol=="rolling with shrunk future (nested a_L,b_L)":
        ab=par
        for u in range(n):
            if u==n-1: return y[u],u
            x0=ab[0][0]+ab[0][1]*F[u,u]; xf=max(ab[w-u][0]+ab[w-u][1]*F[u,w] for w in range(u+1,n))
            if x0>=xf: return y[u],u
    if pol=="stationary DP threshold on shrunk lead-0 value (nested)":
        ab,V=par
        for u in range(n):
            rem=n-u
            if rem==1: return y[u],u
            x0=ab[0][0]+ab[0][1]*F[u,u]
            if x0>=V[rem-1]: return y[u],u
    if pol=="oracle (hindsight best week)": j=int(np.argmax(y)); return y[j], j
    raise KeyError(pol)
POL=["play first week","play last week","fixed plan: best forecast week at s0 (open loop)","rolling certainty-equivalent (engine analogue)","threshold 6","threshold 8","threshold 10","rolling with shrunk future (nested a_L,b_L)","stationary DP threshold on shrunk lead-0 value (nested)","oracle (hindsight best week)"]
results=[]
for n in (2,3,5):
    d=USE.copy()
    rows=[]
    for season in SEASONS:
        S=d[d.season==season]
        train=d[d.season<season] if season!="2023-24" else None
        ab=None; V=None
        if train is not None and len(train)>0:
            ab=fit_ab(train,n)
            x0=np.array([Fb[u,u] for Fb in train.Fb for u in range(n)]); x0=ab[0][0]+ab[0][1]*x0
            V=dp_thresholds(x0,n)
        for _,r in S.iterrows():
            rec=dict(n=n,season=season,cl=r.cl,s0=r.s0)
            for p in POL:
                par=None
                if p.startswith("threshold"): par=float(p.split()[1])
                if p.startswith("rolling with shrunk"):
                    if ab is None: rec[p]=np.nan; continue
                    par=ab
                if p.startswith("stationary DP"):
                    if ab is None: rec[p]=np.nan; continue
                    par=(ab,V)
                v,j=run(r.Fb,r.net,n,p,par); rec[p]=v; rec[p+"|wk"]=j
            rows.append(rec)
    R=pd.DataFrame(rows); R.to_pickle(SC/f"bb_policy_n{n}.pkl")
    print(f"\n================ window of n={n} weeks (decision weeks s0..s0+{n-1}); realised net Bench Boost points; n_blocks={len(R)} ================")
    nest=R[R.season!="2023-24"]
    print("Nested walk-forward test seasons only (2024-25, 2025-26; a_L,b_L and DP thresholds estimated on earlier seasons) -- all policies on identical blocks:")
    print(f"{'policy':62s} {'mean':>6s} {'regret vs oracle':>16s} {'diff vs play-first [95% CI, season-block clusters]':>52s} {'diff vs engine-analogue':>34s}")
    orc=nest["oracle (hindsight best week)"]
    for p in POL:
        m=nest[p].mean()
        e1=boot_mean((nest[p]-nest[POL[0]]).values, nest.cl.values, B=800)
        e2=boot_mean((nest[p]-nest[POL[3]]).values, nest.cl.values, B=800)
        print(f"{p:62s} {m:6.2f} {orc.mean()-m:16.2f} {e1[0]:+8.2f} [{e1[1]:+.2f},{e1[2]:+.2f}]{'':>18s}{e2[0]:+8.2f} [{e2[1]:+.2f},{e2[2]:+.2f}]")
        results.append(dict(n=n,sample="nested test seasons",policy=p,mean=m,regret=orc.mean()-m,d_first=e1[0],d_first_lo=e1[1],d_first_hi=e1[2],d_eng=e2[0],d_eng_lo=e2[1],d_eng_hi=e2[2],n_blocks=len(nest),n_clusters=nest.cl.nunique()))
    print("All three seasons (untrained policies only):")
    for p in POL[:5]+POL[-1:]:
        m=R[p].mean(); e1=boot_mean((R[p]-R[POL[0]]).values,R.cl.values,B=800)
        print(f"  {p:60s} {m:6.2f}  vs first {e1[0]:+.2f} [{e1[1]:+.2f},{e1[2]:+.2f}]")
    print("By season (mean realised): ", {s: {p[:22]:round(R[R.season==s][p].mean(),2) for p in (POL[0],POL[1],POL[3],POL[-1])} for s in SEASONS})
    print("share of blocks where engine analogue plays in week 0 / waits:", (R[POL[3]+"|wk"]==0).mean().round(3), (R[POL[3]+"|wk"]>0).mean().round(3))
pd.DataFrame(results).to_csv(Path(__file__).parent/"F3_policy_table.csv",index=False)

# ---- Lead-aware forecast gap -> realised gap (the slope the earlier study estimated with lead-0 forecasts for every week)
print("\n================ realised gap vs forecast gap by lead (current week u vs later week w=u+L; forecast of w made at origin u) ================")
print("y = net[u]-net[w] (positive = playing now was better), x = Fb[u,u]-Fb[u,w]; OLS with intercept, clusters (season,s0//5)")
rows=[]
for L in range(1,5):
    X=[];Y=[];C=[];X0=[];Y0=[]
    for _,r in USE.iterrows():
        for u in range(0,5-L):
            w=u+L
            X.append(r.Fb[u,u]-r.Fb[u,w]); Y.append(r.net[u]-r.net[w]); C.append(r.cl)
            X0.append(r.Fb[u,u]-r.Fb[w,w])  # lead-0 forecast of w (known only at w; flatters waiting)
    X=np.array(X);Y=np.array(Y);C=np.array(C);X0=np.array(X0)
    d=pd.DataFrame(dict(x=X,y=Y,cl=C,x0=X0))
    s=ols_boot(d,"x","y","cl",B=500); s0=ols_boot(d,"x0","y","cl",B=500)
    a=d.y.mean()-s[0]*d.x.mean()
    print(f"lead gap L={L}: n_pairs={len(d)}; slope on lead-L forecast gap {s[0]:.3f} [{s[1]:.3f},{s[2]:.3f}]; intercept {a:+.2f}; (slope if the future week's LEAD-0 forecast were used, not available at decision time: {s0[0]:.3f} [{s0[1]:.3f},{s0[2]:.3f}]); mean fcast gap {d.x.mean():+.2f}, mean realised gap {d.y.mean():+.2f}")
    rows.append(dict(L=L,n=len(d),slope=s[0],lo=s[1],hi=s[2],intercept=a,slope_lead0=s0[0],lo0=s0[1],hi0=s0[2]))
pd.DataFrame(rows).to_csv(Path(__file__).parent/"F3_gap_slopes_by_lead.csv",index=False)

# ---- Winner's curse of choosing the best-looking future week; do waiting signals pay?
print("\n================ when the engine analogue WAITS at s0 (best future forecast week w* beats the current week) ================")
rows=[]
for n in (2,5):
    gf=[];gr=[];cl=[]; sel_f=[]; sel_r=[]
    for _,r in USE.iterrows():
        F=r.Fb[:n,:n]; y=r.net[:n]
        w=1+int(np.argmax(F[0,1:])); g=F[0,w]-F[0,0]
        gf.append(g); gr.append(y[w]-y[0]); cl.append(r.cl); sel_f.append(F[0,w]); sel_r.append(y[w])
    d=pd.DataFrame(dict(gf=gf,gr=gr,cl=cl,sf=sel_f,sr=sel_r))
    print(f"n={n}: forecast gap (best future - current, forecast) mean {d.gf.mean():+.2f}; realised gap {d.gr.mean():+.2f}; forecast of selected week {d.sf.mean():.2f} vs realised there {d.sr.mean():.2f} (winner's-curse gap {d.sf.mean()-d.sr.mean():+.2f})")
    d["bin"]=pd.qcut(d.gf, 5, duplicates="drop")
    for b,g in d.groupby("bin", observed=True):
        e=boot_mean(g.gr.values,g.cl.values,B=400)
        print(f"   forecast gap bin {str(b):>16s}: mean fcast gap {g.gf.mean():+5.2f} -> realised gap {e[0]:+5.2f} [{e[1]:+.2f},{e[2]:+.2f}]  n={len(g)}")
        rows.append(dict(n=n,bin=str(b),fgap=g.gf.mean(),rgap=e[0],lo=e[1],hi=e[2],cnt=len(g)))
pd.DataFrame(rows).to_csv(Path(__file__).parent/"F3_wait_bins.csv",index=False)

# ---- calibration lines by lead and DP thresholds for the report
print("\n================ pooled calibration by lead of forecast bench total -> realised net BB value (all blocks, primary sample) ================")
for n in (5,):
    ab=fit_ab(USE,n); print({L:(round(a,2),round(b,3)) for L,(a,b) in ab.items()})
    x0=np.array([Fb[u,u] for Fb in USE.Fb for u in range(n)]); xs=ab[0][0]+ab[0][1]*x0
    V=dp_thresholds(xs,5); print("stationary DP continuation values V_m (net points) for m remaining weeks (play now iff shrunk value >= V_{m-1}):", {m:round(v,2) for m,v in V.items()})
    sh=(x0.mean(), x0.std()); print(f"lead-0 forecast bench total: mean {sh[0]:.2f}, sd {sh[1]:.2f}; shrunk-value sd {xs.std():.2f}")
    for m in range(2,6):
        thr_unshr=np.mean(np.maximum(x0, np.mean(x0))) if m==2 else None
    # thresholds in forecast units with slope b0 vs with slope forced to 1 (no shrinkage, intercept = mean)
    Vu=dp_thresholds(x0,5)
    print("same recursion on UNSHRUNK forecast units:", {m:round(v,2) for m,v in Vu.items()})
    print("forecast-unit equivalents of the shrunk thresholds ((V-a0)/b0):", {m:round((v-ab[0][0])/ab[0][1],2) for m,v in V.items()})
