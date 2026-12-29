"""F2: value of information of waiting before a permanent single-transfer, on a tractable abstraction validated against walk-forward data.
Decision at origin k (deadline of GW k) for a random plausible 15-man squad (pool fixed from information BEFORE k):
  NOW(H)  : choose the one-for-one swap (A in, B out; B in the forecast XI, same position, price(A) <= price(B)+0.5, A not in squad) maximising the sum of the
            origin-k forecasts of weeks k..k+H-1 (what the open-loop engine would do with horizon H); hold it for weeks k..k+4.
  WAIT(H) : do nothing at k, choose the best swap at origin k+1 by forecasts (origin k+1) of weeks k+1..k+H, hold for k+1..k+4.
Evaluated on realised points (merged_gw, DGW summed, blank = 0), paired by squad, clusters = (season, k). No transfer cost difference (one free transfer either way).
Not modelled: club limits (max 3/club), bank beyond 0.5, price changes (reported separately), injuries news beyond what the forecast uses, multi-swap plans."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from common import *
F = load_forecasts(); O = load_outcomes()
pts = {}  # (season) -> DataFrame player x t
val = {}
for s in SEASONS:
    o = O[O.season==s]
    pts[s] = o.pivot_table(index="player_id", columns="t", values="pts", aggfunc="sum")
    val[s] = o.pivot_table(index="player_id", columns="t", values="value", aggfunc="last")
FORMS = [(d,m,f) for d in (3,4,5) for m in (2,3,4,5) for f in (1,2,3) if d+m+f==10]
def xi_idx(pos, fc):
    by = {k: sorted([i for i in range(15) if pos[i]==k], key=lambda i:-fc[i]) for k in (1,2,3,4)}
    best=None
    for d,m,f in FORMS:
        xi = by[1][:1]+by[2][:d]+by[3][:m]+by[4][:f]
        v = sum(fc[i] for i in xi)
        if best is None or v>best[0]: best=(v,xi)
    return best[1]
rng = np.random.default_rng(11)
recs=[]; wk=[]
NSQ=120
for s in SEASONS:
    Fs = F[F.season==s]
    byk = {k:g for k,g in Fs.groupby("k")}
    prev = Fs[Fs.lead==1].pivot_table(index="player_id", columns="k", values="ensemble")  # forecast made at k-1 for target k -> info before k
    for k in range(4, 34):
        if k not in byk or (k+1) not in byk: continue
        def pool_at(kk):
            g = byk[kk]
            W = g.pivot_table(index="player_id", columns="lead", values="ensemble").reindex(columns=[0,1,2,3,4])
            W = W.dropna(subset=[0,1,2,3]) if kk>k else W.dropna()
            meta = g[g.lead==0].set_index("player_id")[["price","element_type","c_xmins"]]
            return W.join(meta, how="inner")
        P0 = pool_at(k); P1 = pool_at(k+1)
        if len(P0)<50 or len(P1)<50: continue
        # pool of plausible squad members: regulars-ish, top 60% by position by the forecast made at k-1 for target k (pre-k information)
        if k not in prev.columns: continue
        pf = prev[k].dropna()
        cand = P0[(P0.price>=4.0)&(P0.c_xmins>=30)].join(pf.rename("pre"), how="inner")
        pool={}
        for e in (1,2,3,4):
            c = cand[cand.element_type==e].sort_values("pre", ascending=False)
            pool[e] = c.index[:int(len(c)*0.6)].values
        if any(len(pool[e])<8 for e in pool): continue
        tgt = list(range(k, k+5))
        if any(t not in pts[s].columns for t in tgt): continue
        A_pts = pts[s].reindex(P0.index.union(P1.index))[tgt].fillna(0.0)
        for q in range(NSQ):
            for _ in range(200):
                pick = [*rng.choice(pool[1],2,replace=False),*rng.choice(pool[2],5,replace=False),*rng.choice(pool[3],5,replace=False),*rng.choice(pool[4],3,replace=False)]
                if P0.loc[pick,"price"].sum()<=100.0: break
            else: continue
            pos = P0.loc[pick,"element_type"].values.astype(int); pr = P0.loc[pick,"price"].values
            fc5 = P0.loc[pick,[0,1,2,3,4]].values  # origin-k forecasts weeks k..k+4
            xi = xi_idx(list(pos), list(fc5[:,0]+fc5[:,1]+fc5[:,2]))
            act = A_pts.reindex(pick).values  # 15x5 realised
            rec = dict(season=s,k=k,q=q)
            def best_swap(Pn, cols, weeks_idx_h, squad_ids, squad_pos, squad_pr, squad_fc, h):
                """best (A,B) by summed forecast over first h columns; returns A id, B pos-index, planned gain"""
                best=(-1e9,None,None)
                for bi in xi_sel:
                    e = squad_pos[bi]; lim = squad_pr[bi]+0.5
                    m = (Pn.element_type.values==e)&(Pn.price.values<=lim)&(~Pn.index.isin(squad_ids))&(Pn.price.values>=4.0)
                    if not m.any(): continue
                    g = Pn.loc[m, cols[:h]].sum(1).values - squad_fc[bi,:h].sum()
                    j = int(np.argmax(g))
                    if g[j]>best[0]: best=(float(g[j]), Pn.index[m][j], bi)
                return best
            # NOW(H): origin k
            xi_sel = xi
            for H in (1,2,3,5):
                g,a,bi = best_swap(P0,[0,1,2,3,4],None,pick,pos,pr,fc5,H)
                if a is None: rec[f"now{H}"]=np.nan; continue
                a_act = A_pts.reindex([a]).values[0]
                d = a_act - act[bi]
                rec[f"now{H}"] = d.sum(); rec[f"now{H}_plan"]=g
                rec[f"now{H}_w"] = d  # weekly realised gain (array)
                if H==5:
                    for wi in range(5): rec[f"now5_w{wi}"] = d[wi]
                # planned weekly gain by plan week
                rec[f"now{H}_planw"] = P0.loc[a,[0,1,2,3,4]].values - fc5[bi]
                rec[f"now{H}_dprice"] = (val[s].reindex([a])[k+1].values[0]-val[s].reindex([a])[k].values[0]) if (k+1 in val[s].columns and k in val[s].columns) else np.nan
            # WAIT(H): origin k+1, same squad, forecast at k+1 (leads 0..3 used for weeks k+1..k+4)
            fc1 = P1.reindex(pick)[[0,1,2,3,4]].values
            if np.isnan(fc1[:,:4]).any(): continue
            xi_sel = xi_idx(list(pos), list(fc1[:,0]+fc1[:,1]+fc1[:,2]))
            for H in (1,2,3,4):
                g,a,bi = best_swap(P1,[0,1,2,3,4],None,pick,pos,pr,fc1,H)
                if a is None: rec[f"wait{H}"]=np.nan; continue
                a_act = A_pts.reindex([a]).values[0]
                d = (a_act - act[bi])[1:]
                rec[f"wait{H}"] = d.sum(); rec[f"wait{H}_plan"]=g
            recs.append(rec)
R = pd.DataFrame(recs)
R["cl"] = R.season+"_"+R.k.astype(str)
print(f"squad-decisions: {len(R)} ({R.cl.nunique()} clusters season x origin; {NSQ} squads/origin)")
def rep(name, d):
    d=d.dropna(); e=boot_mean(d.values, R.loc[d.index,"cl"].values)
    print(f"{name:62s} {e[0]:+7.3f} [{e[1]:+.3f},{e[2]:+.3f}]  n={len(d)}")
    return e
print("\nmean realised swap gain over weeks k..k+4 (points; NOW holds 5 weeks, WAIT holds 4):")
for H in (1,2,3,5): rep(f"NOW(H={H}) realised gain", R[f"now{H}"])
for H in (1,2,3,4): rep(f"WAIT(H={H}) realised gain (from k+1)", R[f"wait{H}"])
print("\nplanned (forecast) gain the engine would state:")
for H in (1,2,3,5): rep(f"NOW(H={H}) planned gain over H weeks", R[f"now{H}_plan"])
print("\npaired NOW minus WAIT (positive = acting now better):")
for Hn,Hw in ((5,4),(3,3),(2,2),(1,1)): rep(f"NOW({Hn}) - WAIT({Hw})", R[f"now{Hn}"]-R[f"wait{Hw}"])
print("\nweek-1 only: realised gain in week k of the NOW swap (what waiting forgoes):")
w0 = R["now5_w"].apply(lambda a: a[0] if isinstance(a,np.ndarray) else np.nan); rep("NOW(5) realised gain in week k", w0)
print("\nrealised vs planned gain by plan week for NOW(5) swap (selected population):")
rows=[]
for w in range(5):
    pl = R["now5_planw"].apply(lambda a: a[w] if isinstance(a,np.ndarray) else np.nan)
    ac = R["now5_w"].apply(lambda a: a[w] if isinstance(a,np.ndarray) else np.nan)
    e1=boot_mean(pl.dropna().values,R.loc[pl.dropna().index,"cl"].values,B=400); e2=boot_mean(ac.dropna().values,R.loc[ac.dropna().index,"cl"].values,B=400)
    ratio = e2[0]/e1[0] if e1[0]!=0 else np.nan
    print(f"  plan week +{w}: planned {e1[0]:+.3f} [{e1[1]:+.3f},{e1[2]:+.3f}]  realised {e2[0]:+.3f} [{e2[1]:+.3f},{e2[2]:+.3f}]  realised/planned {ratio:.2f}")
    rows.append(dict(week=w, planned=e1[0], planned_lo=e1[1], planned_hi=e1[2], realised=e2[0], real_lo=e2[1], real_hi=e2[2]))
pd.DataFrame(rows).to_csv(Path(__file__).parent/"F2_swap_planned_vs_realised_by_week.csv", index=False)
print("\nVALUE OF INFORMATION of waiting one week (realised gain in weeks k+1..k+4: wait-and-reselect minus the NOW(5) swap's gain over the same weeks):")
R["now5_k1_4"] = R["now5_w1"]+R["now5_w2"]+R["now5_w3"]+R["now5_w4"]
rep("VOI = WAIT(4) - NOW(5)[weeks k+1..k+4]", R["wait4"]-R["now5_k1_4"])
rep("cost = NOW(5) realised gain in week k alone", R["now5_w0"])
rep("net = NOW(5) - WAIT(4)  (= cost - VOI)", R["now5"]-R["wait4"])
print("  by season (net NOW-WAIT):", {s_: round(float((R[R.season==s_]['now5']-R[R.season==s_]['wait4']).mean()),3) for s_ in SEASONS})
print("\nprice drift of the swapped-in player over the wait week (value is in 0.1m units; positive = buying now saves money vs waiting):")
rep("mean value change of A, k -> k+1 (0.1m)", R["now5_dprice"])
print("  (price effects are NOT converted into points; unsupported to value them here)")
print("\nplan-horizon selection: realised gain over k..k+4 by horizon used to choose the swap (paired vs H=5):")
for H in (1,2,3): rep(f"NOW(H={H}) - NOW(H=5)", R[f"now{H}"]-R["now5"])
R.drop(columns=[c for c in R.columns if c.endswith("_w") or c.endswith("_planw")]).to_csv(Path(__file__).parent/"F2_swap_decisions.csv.gz", index=False)
