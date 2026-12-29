"""F3d: does the engine's weekly decay (0.9^lead on all points, so a future-week chip value is discounted 10%/week) already neutralise 'waiting for a better week'?
Rolling certainty-equivalent policy with decay d: at week u play iff F[u,u] >= max_w d^(w-u) F[u,w] (d=1 is the undiscounted analogue).
Raw (squad ageing included) and age-neutral realised values; nested not needed (no fitted parameters; d is varied and ALL values reported; multiple d = 5 comparisons, see Bonferroni note)."""
import sys, pickle; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from common import *
SC = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/audit2/F")
recs = pickle.load(open(SC/"bb_blocks.pkl","rb"))
B = pd.DataFrame([{k:v for k,v in r.items() if k not in ("Fb","net","gross")} for r in recs])
B["Fb"]=[r["Fb"] for r in recs]; B["net"]=[r["net"] for r in recs]
B["cl"]=B.season+"_"+(B.s0//5).astype(str)
U=B[~B.irregular].reset_index(drop=True)
NET=np.stack(U.net.values); U["adj"]=list(NET-(NET.mean(0)-NET.mean(0)[0]))
def roll(F,y,n,d):
    for u in range(n):
        if u==n-1: return y[u],u
        if F[u,u]>=max((d**(w-u))*F[u,w] for w in range(u+1,n)): return y[u],u
rows=[]
for n in (2,3,5):
    for d in (1.0,0.95,0.9,0.85,0.8):
        for col in ("net","adj"):
            v=[];wk=[]
            for _,r in U.iterrows():
                a,b=roll(r.Fb,r[col][:n],n,d); v.append(a); wk.append(b)
            v=np.array(v); first=np.array([r[col][0] for _,r in U.iterrows()])
            e=boot_mean(v-first,U.cl.values,B=600)
            rows.append(dict(n=n,decay=d,values=("raw" if col=="net" else "age-neutral"),mean=v.mean(),first=first.mean(),d_vs_first=e[0],lo=e[1],hi=e[2],p_wait_at_s0=float((np.array(wk)>0).mean()),mean_play_week=float(np.mean(wk))))
T=pd.DataFrame(rows); T.to_csv(Path(__file__).parent/f"F3d_decay_policies{__import__('os').environ.get('SUFFIX','')}.csv",index=False)
print("All three seasons, primary sample (5,100 blocks, 15 clusters of 5 consecutive block starts); paired difference vs 'play first week'; no fitted parameters")
print(T.round(3).to_string(index=False))
# waiting when engine-analogue waits: realised gap, age-neutral & raw, with decay 0.9
print("\nRealised gap (week played - week 0) in blocks where the decayed rolling policy waits at s0, and the forecast gap it was chasing:")
for n in (2,5):
    for d in (1.0,0.9):
        g=[];rr=[];ra=[];cl=[]
        for _,r in U.iterrows():
            F=r.Fb[:n,:n]
            if F[0,0]>=max((d**w)*F[0,w] for w in range(1,n)): continue
            w=1+int(np.argmax([(d**w)*F[0,w] for w in range(1,n)]))
            g.append(F[0,w]-F[0,0]); rr.append(r.net[w]-r.net[0]); ra.append(r.adj[w]-r.adj[0]); cl.append(r.cl)
        er=boot_mean(rr,cl,B=500); ea=boot_mean(ra,cl,B=500)
        print(f" n={n} d={d}: waits in {len(g)}/{len(U)} blocks ({len(g)/len(U):.0%}); mean forecast gap chased {np.mean(g):+.2f}; realised gap raw {er[0]:+.2f} [{er[1]:+.2f},{er[2]:+.2f}], age-neutral {ea[0]:+.2f} [{ea[1]:+.2f},{ea[2]:+.2f}]")
# break-even forecast gap implied by shrinkage: wait iff beta_L*(f_fut-f_now) > alpha_L
print("\nBreak-even forecast gap (gross-bench-total units) = alpha_L / beta_L from the lead-aware regression y=net[u]-net[w] on x=Fb[u,u]-Fb[u,w] (y = alpha + beta x; waiting pays iff -x*beta > alpha, i.e. forecast advantage of waiting > alpha/beta):")
for L in range(1,5):
    X=[];Y=[];C=[]
    for _,r in U.iterrows():
        for u in range(0,5-L): X.append(r.Fb[u,u]-r.Fb[u,u+L]); Y.append(r.net[u]-r.net[u+L]); C.append(r.cl)
    d=pd.DataFrame(dict(x=X,y=Y,cl=C)); s=ols_boot(d,"x","y","cl",B=400); a=d.y.mean()-s[0]*d.x.mean()
    print(f"  L={L}: beta {s[0]:.2f} [{s[1]:.2f},{s[2]:.2f}], alpha(ageing) {a:+.2f} -> engine must see a forecast advantage of >= {a/s[0]:.2f} (undecayed units) to break even; the 0.9^L decay demands >= {9.4*(1-0.9**L):.2f} at the mean forecast 9.4")
