"""Section 9: realised variance / downside of high-concentration vs diversified squads of EQUAL expected points.
For each (season,k) [k=8..34] draw 150 plausible 15-man squads (price-weighted and flat sampling, <=100m, <=3 per club, 2/5/5/3), take the forecast-best XI with
forecast captain doubled; expected E_F = sum F (+F_cap), realised R = sum A (+A_cap); error E = R - E_F. Concentration c = top player's share of E_F (captain counted twice).
Equal expected points: squads are binned into quintiles of E_F within decision; within bin 'high c' = above bin median. Intervals: bootstrap over (season,k) blocks.
Horizons: 1 week (GW k) and 5 weeks (XI held, captain fixed). Usage: concentration.py OUTFILE"""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
from clib import *
import pickle
SC = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/audit2/C")
D = pickle.load(open(SC / "D.pkl", "rb"))
rng = np.random.default_rng(23)
out = []
def P(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); out.append(s)

def draw(d, expo):
    pool = d[d.xm >= 30]
    for _ in range(400):
        ids = []
        for p in (1, 2, 3, 4):
            g = pool[pool.pos == p]
            w = (g.price / 5.0) ** expo; w = (w / w.sum()).values
            ids += list(rng.choice(g.index, QUOTA[p], replace=False, p=w))
        if d.loc[ids, "price"].sum() <= 100.0 and d.loc[ids].groupby("team").size().max() <= 3:
            return ids
    return None

def squad_stats(d, ids, cols_f, cols_a):
    F = d.loc[ids, cols_f].sum(axis=1); A = d.loc[ids, cols_a].sum(axis=1)
    pos = d.loc[ids, "pos"].values
    tot, bf = best_xi(ids, F.values, pos)
    take = {1: 1, 2: bf[0], 3: bf[1], 4: bf[2]}
    xi = []
    for p in (1, 2, 3, 4):
        g = [i for i in ids if d.pos[i] == p]; g.sort(key=lambda i: -F[i]); xi += g[: take[p]]
    cap = max(xi, key=lambda i: F[i])
    EF = F[xi].sum() + F[cap]
    R = A[xi].sum() + A[cap]
    share = np.array([F[i] * (2 if i == cap else 1) for i in xi]) / EF
    return EF, R, share.max(), (share ** 2).sum(), max(F[i] for i in xi if i != cap) / EF

recs = []
for (s, k), d in sorted(D.items()):
    if k > 34: continue
    for n in range(150):
        ids = draw(d, 2.0 if n % 2 == 0 else 0.0)
        if ids is None: continue
        for H, cf, ca in ((1, ["F0"], ["A0"]), (5, [f"F{h}" for h in range(5)], [f"A{h}" for h in range(5)])):
            EF, R, cmax, hhi, c2 = squad_stats(d, ids, cf, ca)
            recs.append((f"{s}|{k}", s, H, n, EF, R, cmax, hhi, c2, d.loc[ids, "price"].sum()))
R_ = pd.DataFrame(recs, columns=["blk", "season", "H", "n", "EF", "R", "cmax", "hhi", "c2", "cost"])
R_["E"] = R_.R - R_.EF
P(f"squads: {len(R_)//2:,} per horizon over {R_.blk.nunique()} decision blocks")
for H in (1, 5):
    x = R_[R_.H == H].copy()
    x["bin"] = x.groupby("blk").EF.transform(lambda v: pd.qcut(v.rank(method="first"), 5, labels=False))
    x["hi"] = x.groupby(["blk", "bin"]).hhi.transform(lambda v: (v > v.median()).astype(int))
    P(f"\nHORIZON {H} week(s): mean E_F {x.EF.mean():.1f}, realised {x.R.mean():.1f}, mean error {x.E.mean():+.2f}; concentration (top share) mean {x.cmax.mean():.3f}, p10 {x.cmax.quantile(.1):.3f}, p90 {x.cmax.quantile(.9):.3f}")
    # equal-EF comparison
    def stat(df):
        a = df[df.hi == 1]; b = df[df.hi == 0]
        ca = a.E - a.groupby(["blk", "bin"]).E.transform("mean"); cb = b.E - b.groupby(["blk", "bin"]).E.transform("mean")
        return (ca ** 2).mean(), (cb ** 2).mean(), a.E.mean(), b.E.mean(), a.R.quantile(0.05) - a.EF.mean(), b.R.quantile(0.05) - b.EF.mean(), a.cmax.mean(), b.cmax.mean()
    pt = stat(x)
    blocks = {k_: g for k_, g in x.groupby("blk")}; keys = list(blocks); v = []
    for _ in range(300):
        ix = rng.integers(0, len(keys), len(keys)); g = pd.concat([blocks[keys[i]] for i in ix]); st = stat(g); v.append((np.sqrt(st[0] / st[1]), st[2] - st[3]))
    v = np.array(v)
    P(f"  within equal-E_F bins: HHI-high squads (top share {pt[6]:.3f}) vs HHI-low (top share {pt[7]:.3f}): error variance {pt[0]:.1f} vs {pt[1]:.1f}; sd ratio {np.sqrt(pt[0]/pt[1]):.3f} [{np.percentile(v[:,0],2.5):.3f}, {np.percentile(v[:,0],97.5):.3f}] (blocks bootstrap)")
    P(f"  mean error (calibration) high {pt[2]:+.2f} vs low {pt[3]:+.2f}; difference {pt[2]-pt[3]:+.2f} [{np.percentile(v[:,1],2.5):+.2f}, {np.percentile(v[:,1],97.5):+.2f}]")
    P(f"  5th percentile of realised minus mean expected: high {pt[4]:+.1f}, low {pt[5]:+.1f}")
    # regression of squared error on top share, controlling EF
    X = np.column_stack([np.ones(len(x)), x.EF - x.groupby("blk").EF.transform("mean"), x.cmax - x.groupby("blk").cmax.transform("mean")])
    y = (x.E - x.groupby("blk").E.transform("mean")) ** 2
    bcoef = np.linalg.lstsq(X, y, rcond=None)[0]
    P(f"  OLS: squared error ~ 1 + (E_F centred) + (top share centred): coefficient on top share = {bcoef[2]:+.1f} per unit share (i.e. {bcoef[2]*0.1:+.2f} extra variance per +10pp top share; baseline variance {y.mean():.1f})")
    # GW17 position
x1 = R_[R_.H == 1]
P(f"\nGW17 Wildcard squad (recommendation.json, forecast xi): top share = Haaland captained {2*6.21/55.485:.3f}; second = B.Fernandes (vice) {5.71/55.485:.3f}; Fernandes+Haaland together {(5.71+2*6.21)/55.485:.3f}.")
P(f"  percentile of 0.224 among random squads' top-share (1-week): {(x1.cmax < 2*6.21/55.485).mean():.2%}; HHI of GW17 XI: {((np.array([3.5,4.49,3.89,3.82,5.71,4.48,4.3,4.34,4.03,6.21*2,4.49])/55.485)**2).sum():.4f} vs random median {x1.hhi.median():.4f} (p90 {x1.hhi.quantile(.9):.4f})")
Path(sys.argv[1]).write_text("\n".join(out))
