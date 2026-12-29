"""Section 9: (a) error momentum / 'sell the performing player' test, (b) incumbent effect: forecast error of owned (lagged-optimal squad L) vs unowned
players with the same forecast, (c) forecast-vs-realised gap of players BOUGHT vs SOLD in exact-optimiser transfers (T=1,2,3,5),
all on 5-week horizons, chronological, GW-block bootstrap. Usage: incumbent_pairs.py OUTFILE"""
from __future__ import annotations
import sys, pickle
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
from clib import *
sys.argv_ = sys.argv
import search_experiment as se  # re-uses D, start_R, start_L, Fh, Ah (module-level D load only)
D = se.D
OUTF = Path(sys.argv_[1]) if len(sys.argv_) > 1 else Path("incumbent_pairs.txt")
out = []
def P(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); out.append(s)
rng = np.random.default_rng(7)

def boot_mean(by_block, B=1500):
    keys = list(by_block); arrs = [np.asarray(by_block[k]) for k in keys]
    cnt = np.array([len(a) for a in arrs]); sm = np.array([a.sum() for a in arrs])
    pt = sm.sum() / cnt.sum(); v = []
    for _ in range(B):
        ix = rng.integers(0, len(keys), len(keys)); v.append(sm[ix].sum() / cnt[ix].sum())
    return pt, *np.percentile(v, [2.5, 97.5])

# ---------- (a) error momentum ----------
P("(a) ERROR MOMENTUM: does recent over-performance vs forecast predict the next-5-week error? (e5 = A5-F5 at k; r4 = sum over weeks k-4..k-1 of (A-F) of the SAME player, each forecast made at its own deadline)")
rows = []
for (s, k), d in D.items():
    if k < 12 or k + 4 > 38: continue
    prev = [D[(s, k - j)] for j in (1, 2, 3, 4) if (s, k - j) in D]
    if len(prev) < 4: continue
    r4 = sum((p.A0 - p.F0).reindex(d.index) for p in prev)
    a4 = sum(p.A0.reindex(d.index) for p in prev)
    F5 = d[[f"F{h}" for h in range(5)]].sum(axis=1); A5 = d[[f"A{h}" for h in range(5)]].sum(axis=1)
    rows.append(pd.DataFrame({"s": s, "k": k, "pid": d.index, "pos": d.pos, "xm": d.xm, "F5": F5, "A5": A5, "e5": A5 - F5, "r4": r4, "a4": a4}).dropna())
M = pd.concat(rows); M["blk"] = M.s + "|" + M.k.astype(str)
Mx = M[M.xm >= 60]
P(f"  n={len(Mx):,} player-decisions (expected starters), {Mx.blk.nunique()} blocks")
b = np.polyfit(Mx.r4, Mx.e5, 1)[0]
keys = Mx.blk.unique(); bl = {k_: g for k_, g in Mx.groupby("blk")}
v = []
for _ in range(400):
    ix = rng.integers(0, len(keys), len(keys)); g = pd.concat([bl[keys[i]] for i in ix]); v.append(np.polyfit(g.r4, g.e5, 1)[0])
P(f"  slope of next-5-week error on last-4-week error: {b:+.3f} [{np.percentile(v,2.5):+.3f}, {np.percentile(v,97.5):+.3f}]  (positive = hot players under-forecast, i.e. the engine 'sells performers' too eagerly)")
Mx = Mx.assign(q=pd.qcut(Mx.r4.rank(method="first"), 10, labels=False))
for q in (0, 1, 8, 9):
    g = Mx[Mx.q == q]; pt, lo, hi = boot_mean({k_: v_.e5.values for k_, v_ in g.groupby("blk")})
    P(f"  recent-residual decile {q}: mean r4 {g.r4.mean():+.2f}, next-5wk error A5-F5 {pt:+.2f} [{lo:+.2f},{hi:+.2f}] (n={len(g)})")

# ---------- (b) incumbent effect, (c) bought vs sold ----------
rows_inc, rows_tr = [], []
for (s, k), d in sorted(D.items()):
    if k < 12 or k > 34: continue
    F5, A5 = se.Fh(d, 5), se.Ah(d, 5)
    for typ in ("L", "R"):
        if typ == "L": start, B = se.start_L(s, k)
        else: start, B = se.start_R(d, np.random.default_rng(int(s[:4]) * 1000 + k * 10))
        if start is None: continue
        if typ == "L":
            own = pd.Series(0, index=d.index); own.loc[start] = 1
            rows_inc.append(pd.DataFrame({"blk": f"{s}|{k}", "pos": d.pos, "xm": d.xm, "F5": F5, "A5": A5, "own": own}))
        for T in (1, 2, 3, 5):
            r = solve_squad(d, F5, start=start, T=T, budget=B)
            if r is None: continue
            sq = set(r[0]); IN = sorted(sq - set(start)); OUT = sorted(set(start) - sq)
            for i in IN: rows_tr.append(dict(blk=f"{s}|{k}", season=s, typ=typ, T=T, side="in", F5=F5[i], A5=A5[i], pos=d.pos[i]))
            for i in OUT: rows_tr.append(dict(blk=f"{s}|{k}", season=s, typ=typ, T=T, side="out", F5=F5[i], A5=A5[i], pos=d.pos[i]))
INC = pd.concat(rows_inc); TR = pd.DataFrame(rows_tr)
P("\n(b) INCUMBENT EFFECT: owned players = the 15-man exact optimum chosen 4 weeks earlier (held); error A5-F5 at k of owned vs unowned players with similar F5 (OLS with position FE and F5 control)")
x = INC[INC.xm >= 40].copy()
x["Fd"] = x.F5 - x.groupby(["blk", "pos"]).F5.transform("mean")
import numpy.linalg as la
X = np.column_stack([np.ones(len(x)), x.Fd, x.own] + [(x.pos == p).astype(float) for p in (2, 3, 4)])
y = (x.A5 - x.F5).values
coef = la.lstsq(X, y, rcond=None)[0]
keys = x.blk.unique(); bl = {k_: g.index for k_, g in x.reset_index().groupby("blk")}
xr = x.reset_index(drop=True); v = []
for _ in range(400):
    ix = rng.integers(0, len(keys), len(keys)); rr = np.concatenate([bl[keys[i]] for i in ix])
    v.append(la.lstsq(X[rr], y[rr], rcond=None)[0][2])
P(f"  owned-vs-unowned error difference (A5-F5), controlling F5 and position: {coef[2]:+.2f} points per player per 5 weeks [{np.percentile(v,2.5):+.2f}, {np.percentile(v,97.5):+.2f}]  (n owned={int(x.own.sum())}, unowned={int((1-x.own).sum()):,}); negative = incumbents over-forecast relative to others, positive = under-forecast")
P(f"  mean error of owned: {(x.A5-x.F5)[x.own==1].mean():+.2f}, of all expected starters {(x.A5-x.F5).mean():+.2f}")

P("\n(c) BOUGHT vs SOLD players in exact-optimiser transfers (5-week horizon; per player; gap = F5 - A5, positive = forecast overstated)")
P("  typ T  side   n     meanF5  meanA5   gap [95% GW-block CI]")
for typ in ("L", "R"):
    for T in (1, 2, 3, 5):
        for side in ("in", "out"):
            g = TR[(TR.typ == typ) & (TR["T"] == T) & (TR.side == side)]
            if len(g) == 0: continue
            pt, lo, hi = boot_mean({k_: (v_.F5 - v_.A5).values for k_, v_ in g.groupby("blk")})
            P(f"  {typ}   {T}  {side:4s} {len(g):5d}  {g.F5.mean():6.2f}  {g.A5.mean():6.2f}   {pt:+.2f} [{lo:+.2f}, {hi:+.2f}]")
P("  Replacement value per exact-optimiser change (bought minus sold): forecast advantage vs realised advantage")
for typ in ("L", "R"):
    for T in (1, 2, 3, 5):
        g = TR[(TR.typ == typ) & (TR["T"] == T)]
        if len(g) == 0: continue
        fi = g[g.side == "in"].groupby("blk").F5.sum() - g[g.side == "out"].groupby("blk").F5.sum()
        ai = g[g.side == "in"].groupby("blk").A5.sum() - g[g.side == "out"].groupby("blk").A5.sum()
        n_ch = g[g.side == "in"].groupby("blk").size()
        d_ = pd.DataFrame({"f": fi, "a": ai, "n": n_ch}).dropna()
        keys = list(d_.index); v = []
        for _ in range(800):
            ix = rng.integers(0, len(keys), len(keys)); sel = d_.iloc[ix]; v.append(sel.a.sum() / sel.f.sum())
        P(f"  {typ} T={T}: per decision forecast advantage {d_.f.mean():+.2f}, realised {d_.a.mean():+.2f}; per change {d_.f.sum()/d_.n.sum():+.2f} -> {d_.a.sum()/d_.n.sum():+.2f}; realisation ratio {d_.a.sum()/d_.f.sum():.2f} [{np.percentile(v,2.5):.2f},{np.percentile(v,97.5):.2f}]  (n decisions {len(d_)})")
OUTF.write_text("\n".join(out))
TR.to_csv(OUTF.with_suffix(".trades.csv"), index=False)
