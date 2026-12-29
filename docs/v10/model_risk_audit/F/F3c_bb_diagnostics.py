"""F3c: diagnostics of the static-squad design (squad ageing confound), age-neutral policy comparison, quantile thresholds (nested), complete-case sensitivity."""
import sys, pickle; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from common import *
SC = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/audit2/F")
recs = pickle.load(open(SC/"bb_blocks.pkl","rb"))
B = pd.DataFrame([{k:v for k,v in r.items() if k not in ("Fb","net","gross")} for r in recs])
B["Fb"]=[r["Fb"] for r in recs]; B["net"]=[r["net"] for r in recs]; B["gross"]=[r["gross"] for r in recs]
B["cl"]=B.season+"_"+(B.s0//5).astype(str)
U = B[~B.irregular].reset_index(drop=True)
print(f"primary sample {len(U)} blocks (complete-case {int(U.complete.sum())}, with stale-forecast imputation {int((~U.complete).sum())})")
# (1) ageing / design diagnostics
NET=np.stack(U.net.values); GR=np.stack(U.gross.values); FB=np.stack(U.Fb.values)
print("\n[1] by index j = weeks since the squad was drawn (j=0 is the draw week):")
print("  mean realised net BB value       :", NET.mean(0).round(2))
print("  mean realised gross bench points :", GR.mean(0).round(2))
print("  mean lead-0 forecast bench total Fb[j,j]:", np.array([FB[:,j,j].mean() for j in range(5)]).round(2))
print("  mean forecast made at the draw week for week j, Fb[0,j]:", FB[:,0,:].mean(0).round(2))
print("  => mean revision Fb[j,j]-Fb[0,j] (forecast of the same week's bench total as it ages):", np.array([(FB[:,j,j]-FB[:,0,j]).mean() for j in range(5)]).round(3))
# vintage test at absolute target week
print("\n[1b] vintage test: same absolute target week T, squads drawn j weeks earlier (j=0..4), mean realised net BB (primary sample):")
rows=[]
for _,r in U.iterrows():
    for j in range(5): rows.append(dict(season=r.season, T=r.s0+j, j=j, net=r.net[j], fb0=r.Fb[0,j], fbj=r.Fb[j,j]))
V=pd.DataFrame(rows)
Vp=V.groupby(["season","T","j"]).net.mean().unstack("j").dropna()
print("  mean over absolute weeks:", Vp.mean().round(2).to_dict(), " n target weeks:", len(Vp))
# within-week paired difference j=0 vs j: cluster bootstrap by season,T
for j in (1,2,4):
    d=(Vp[0]-Vp[j]); e=boot_mean(d.values, (d.index.get_level_values(0)+"_"+(d.index.get_level_values(1)//5).astype(str)).values, B=800)
    print(f"  fresh-draw (j=0) minus {j}-week-old squad, same target week: {e[0]:+.2f} [{e[1]:+.2f},{e[2]:+.2f}]")
# (2) age-neutral realised values
adj = NET - (NET.mean(0) - NET.mean(0)[0])
U["net_adj"]=list(adj)
# (3) policies
def fit_ab(train, n, col="net"):
    out={}
    for L in range(n):
        x=[];y=[]
        for Fb,net in zip(train.Fb, train[col]):
            for u in range(0,n-L): x.append(Fb[u,u+L]); y.append(net[u+L])
        x=np.array(x);y=np.array(y); b=np.cov(x,y)[0,1]/x.var(ddof=1); out[L]=(y.mean()-b*x.mean(), b)
    return out
def dp(x0,n):
    V={1:float(np.mean(x0))}
    for m in range(2,n+1): V[m]=float(np.mean(np.maximum(x0,V[m-1])))
    return V
def play(F,y,n,pol,par):
    if pol=="first": return y[0]
    if pol=="last": return y[n-1]
    if pol=="fixed": return y[int(np.argmax(F[0,:n]))]
    if pol=="roll":
        for u in range(n):
            if u==n-1 or F[u,u]>=F[u,u+1:n].max(): return y[u]
    if pol=="rollshrunk":
        ab=par
        for u in range(n):
            if u==n-1: return y[u]
            if ab[0][0]+ab[0][1]*F[u,u] >= max(ab[w-u][0]+ab[w-u][1]*F[u,w] for w in range(u+1,n)): return y[u]
    if pol=="dp":
        ab,V=par
        for u in range(n):
            if u==n-1: return y[u]
            if ab[0][0]+ab[0][1]*F[u,u] >= V[n-u-1]: return y[u]
    if pol.startswith("q"):
        tau=par
        for u in range(n):
            if u==n-1 or F[u,u]>=tau: return y[u]
    if pol=="oracle": return y.max()
names={"first":"play first week","last":"play last week","fixed":"fixed plan: best forecast week at s0 (open loop)","roll":"rolling certainty-equivalent (engine analogue)","rollshrunk":"rolling, future values shrunk by nested lead-specific a_L,b_L","dp":"stationary DP threshold on shrunk lead-0 value (nested)","q50":"threshold = training median of lead-0 forecast","q75":"threshold = training 75th percentile","q90":"threshold = training 90th percentile","oracle":"oracle (hindsight)"}
def evaluate(U, col, label, n_list=(2,3,5), only_complete=False):
    print(f"\n[3] policies on {label}; nested walk-forward test seasons 2024-25 and 2025-26 (training = earlier seasons only)")
    out=[]
    for n in n_list:
        rows=[]
        for season in ("2024-25","2025-26"):
            tr=U[U.season<season]; te=U[U.season==season]
            if only_complete: te=te[te.complete]
            ab=fit_ab(tr,n,col)
            x0=np.array([Fb[u,u] for Fb in tr.Fb for u in range(n)]); xs=ab[0][0]+ab[0][1]*x0; V=dp(xs,n)
            q={50:np.quantile(x0,0.5),75:np.quantile(x0,0.75),90:np.quantile(x0,0.9)}
            for _,r in te.iterrows():
                y=r[col][:n]; F=r.Fb
                rec=dict(cl=r.cl,season=season)
                for p,par in [("first",None),("last",None),("fixed",None),("roll",None),("rollshrunk",ab),("dp",(ab,V)),("q50",q[50]),("q75",q[75]),("q90",q[90]),("oracle",None)]:
                    rec[p]=play(F,y,n,p,par)
                rows.append(rec)
        R=pd.DataFrame(rows)
        print(f"  n={n} weeks, {len(R)} blocks, {R.cl.nunique()} clusters")
        for p in names:
            e1=boot_mean((R[p]-R["first"]).values,R.cl.values,B=800); e2=boot_mean((R[p]-R["roll"]).values,R.cl.values,B=800)
            print(f"     {names[p]:66s} mean {R[p].mean():6.2f} | vs first {e1[0]:+.2f} [{e1[1]:+.2f},{e1[2]:+.2f}] | vs engine-analogue {e2[0]:+.2f} [{e2[1]:+.2f},{e2[2]:+.2f}]")
            out.append(dict(n=n,sample=label,policy=names[p],mean=R[p].mean(),d_first=e1[0],lo_first=e1[1],hi_first=e1[2],d_roll=e2[0],lo_roll=e2[1],hi_roll=e2[2],blocks=len(R),clusters=R.cl.nunique()))
    return out
O1=evaluate(U,"net","RAW realised values (squad ageing included)")
O2=evaluate(U,"net_adj","AGE-NEUTRAL realised values (mean realised value equalised across block index; isolates the information content of the forecast)")
O3=evaluate(U,"net","RAW, complete-case blocks only (no stale-forecast imputation)",only_complete=True)
pd.DataFrame(O1+O2+O3).to_csv(Path(__file__).parent/f"F3c_policy_tables{__import__('os').environ.get('SUFFIX','')}.csv",index=False)
# (4) lead-aware slope under age-neutral y
print("\n[4] realised gap vs forecast gap by lead, AGE-NEUTRAL (slope; intercept removed by construction of equal means):")
for L in range(1,5):
    X=[];Y=[];C=[]
    for _,r in U.iterrows():
        for u in range(0,5-L):
            X.append(r.Fb[u,u]-r.Fb[u,u+L]); Y.append(r.net_adj[u]-r.net_adj[u+L]); C.append(r.cl)
    d=pd.DataFrame(dict(x=X,y=Y,cl=C)); s=ols_boot(d,"x","y","cl",B=500)
    print(f"  L={L}: slope {s[0]:.3f} [{s[1]:.3f},{s[2]:.3f}], n_pairs {len(d)}, mean fcast gap {d.x.mean():+.2f}, sd of forecast gap {d.x.std():.2f}")
