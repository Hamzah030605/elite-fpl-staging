"""F3a: build lead-aware Bench Boost block data (fixed squads, information-cutoff discipline).
For each season and block start s0 (blocks of 5 weeks s0..s0+4) and 150 random plausible squads drawn at s0 from a pool defined by the forecast made BEFORE s0
(lead-1 forecast at origin s0-1, top 60% by position, price>=4, c_xmins>=30 at s0):
  Fb[u][w] (u<=w): forecast bench total (4 bench players = the non-XI of the best formation by the origin-u forecast of week w, lead w-u)
  net[w]  : realised net Bench Boost value of week w: all-15 points + captain - (XI with autosubs + captain), XI/captain/bench order chosen at the deadline of w (origin w, lead 0)
  gross[w]: realised bench points (not net of autosubs); min start prob etc. not needed.
The squad is STATIC inside the block (no transfers): the abstraction isolates timing under information degradation; preparing a bench by transfers is unsupported here."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from common import *
import pickle
F = load_forecasts(); O = load_outcomes()
SC = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/audit2/F")
FORMS = [(d,m,f) for d in (3,4,5) for m in (2,3,4,5) for f in (1,2,3) if d+m+f==10]
def xi_of(pos, fc):
    by = {k: sorted([i for i in range(15) if pos[i]==k], key=lambda i:-fc[i]) for k in (1,2,3,4)}
    best=None
    for d,m,f in FORMS:
        xi = by[1][:1]+by[2][:d]+by[3][:m]+by[4][:f]
        v = sum(fc[i] for i in xi)+max(fc[i] for i in xi)
        if best is None or v>best[0]: best=(v,xi)
    xi=best[1]; return xi,[i for i in range(15) if i not in xi]
def net_bb(pos, fc, pts, mins):
    xi,bench = xi_of(pos, fc)
    order_b = sorted(bench, key=lambda b:-fc[b]); gk=[b for b in order_b if pos[b]==1]; of=[b for b in order_b if pos[b]!=1]; order=gk+of
    cap = max(xi, key=lambda i: fc[i]); vice = sorted(xi, key=lambda i:-fc[i])[1]
    capp = cap if mins[cap]>0 else (vice if mins[vice]>0 else cap)
    cur, used = list(xi), []
    for s in list(xi):
        if mins[s]>0: continue
        for b in order:
            if b in used or mins[b]<=0 or (pos[s]==1)!=(pos[b]==1): continue
            cand=[x for x in cur if x!=s]+[b]
            c={kk:sum(pos[x]==kk for x in cand) for kk in (1,2,3,4)}
            if c[1]==1 and c[2]>=3 and c[3]>=2 and c[4]>=1: cur=cand; used.append(b); break
    normal = sum(pts[x] for x in cur) + pts[capp]
    bb = sum(pts) + pts[capp]
    return bb-normal, sum(pts[b] for b in bench), bench
rng = np.random.default_rng(23)
NSQ=100
# irregular weeks: DGW share / BGW share
irr={}
for s in SEASONS:
    o=O[O.season==s]
    for t,g in o.groupby("t"):
        irr[(s,t)] = (g.nfx>=2).mean()
    Fs=F[(F.season==s)&(F.lead==0)]
    for t,g in Fs.groupby("t"):
        have=set(o[o.t==t].player_id); irr[(s,t)] = irr.get((s,t),0) + 0  # BGW handled below
bgw={}
for s in SEASONS:
    Fs=F[(F.season==s)&(F.lead==0)]
    o=O[O.season==s]
    for t,g in Fs.groupby("t"):
        top=g[g.c_xmins>=60]; have=set(o[(o.t==t)].player_id)
        bgw[(s,t)] = 1-np.mean([p in have for p in top.player_id])
recs=[]; skipped=0
for s in SEASONS:
    Fs=F[F.season==s]; o=O[O.season==s]
    P = o.pivot_table(index="player_id", columns="t", values="pts", aggfunc="sum")
    M = o.pivot_table(index="player_id", columns="t", values="minutes", aggfunc="sum")
    byk={k:g for k,g in Fs.groupby("k")}
    prev = Fs[Fs.lead==1].pivot_table(index="player_id", columns="k", values="ensemble")
    ptab={}
    def tab(k):
        if k not in ptab:
            g=byk[k]; W=g.pivot_table(index="player_id", columns="lead", values="ensemble").reindex(columns=[0,1,2,3,4])
            meta=g[g.lead==0].set_index("player_id")[["price","element_type","c_xmins"]]
            ptab[k]=W.join(meta, how="inner")
        return ptab[k]
    for s0 in range(4, 34):
        if s0 not in byk or s0 not in prev.columns: continue
        wk=list(range(s0,s0+5))
        if any(k not in byk for k in wk) or any(t not in P.columns for t in wk): continue
        T0=tab(s0)
        if T0[[0,1,2,3,4]].dropna().shape[0]<50: continue
        cand=T0.dropna(subset=[0,1,2,3,4])
        cand=cand[(cand.price>=4.0)&(cand.c_xmins>=30)].join(prev[s0].dropna().rename("pre"), how="inner")
        pool={e: cand[cand.element_type==e].sort_values("pre",ascending=False).index[:int(len(cand[cand.element_type==e])*0.6)].values for e in (1,2,3,4)}
        if any(len(pool[e])<8 for e in pool): continue
        TT={u:tab(u) for u in wk}
        def fcv(pick, u, w):
            """forecast vector of the squad for target w as known at origin u; players missing from origin u's pool use the most recent earlier origin's forecast (stale carry-forward; chronology-valid)"""
            out=np.empty(len(pick)); nimp=0
            for i,p in enumerate(pick):
                uu=u
                while uu>=s0 and p not in TT[uu].index: uu-=1
                if uu<u: nimp+=1
                col=min(4, w-uu)
                v=TT[uu].at[p,col] if col in TT[uu].columns else np.nan
                out[i]=v
            return out, nimp
        for q in range(NSQ):
            for _ in range(200):
                pick=[*rng.choice(pool[1],2,replace=False),*rng.choice(pool[2],5,replace=False),*rng.choice(pool[3],5,replace=False),*rng.choice(pool[4],3,replace=False)]
                if T0.loc[pick,"price"].sum()<=100.0: break
            else: continue
            pos=[int(x) for x in T0.loc[pick,"element_type"].values]
            Fb=np.full((5,5),np.nan); net=np.full(5,np.nan); gross=np.full(5,np.nan); ok=True; nimp_tot=0
            for ui,u in enumerate(wk):
                for wi in range(ui,5):
                    fc,ni=fcv(pick,u,wk[wi]); nimp_tot+=ni
                    if np.isnan(fc).any(): ok=False; break
                    xi,bench=xi_of(pos,list(fc))
                    Fb[ui,wi]=sum(fc[b] for b in bench)
                if not ok: break
            if not ok: skipped+=1; continue
            for wi,w in enumerate(wk):
                fc0,_=fcv(pick,w,w)
                pts=[float(P.loc[p,w]) if p in P.index and not np.isnan(P.loc[p,w]) else 0.0 for p in pick]
                mins=[float(M.loc[p,w]) if p in M.index and not np.isnan(M.loc[p,w]) else 0.0 for p in pick]
                net[wi],gross[wi],_=net_bb(pos,list(fc0),pts,mins)
            recs.append(dict(season=s,s0=s0,q=q,Fb=Fb,net=net,gross=gross,complete=(nimp_tot==0),
                irregular=any((irr.get((s,t),0)>0.03) or (bgw.get((s,t),0)>0.03) for t in wk)))
print(f"blocks: {len(recs)}, skipped (missing forecasts for a squad player): {skipped}")
pickle.dump(recs, open(SC/"bb_blocks.pkl","wb"))
irr_weeks = {f"{k[0]} GW{k[1]}": round(irr[k],3) for k in irr if irr[k]>0.03}
bg_weeks = {f"{k[0]} GW{k[1]}": round(bgw[k],3) for k in bgw if bgw[k]>0.03}
print("weeks with >3% double-fixture rows:", irr_weeks)
print("weeks with >3% of regulars absent (blank):", bg_weeks)
