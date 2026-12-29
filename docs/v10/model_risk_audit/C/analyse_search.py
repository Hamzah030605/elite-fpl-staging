"""Analysis of search_experiment results: predicted vs realised gain as a function of pool size N, number of changes T, horizon, selection score; policy comparison.
Usage: analyse_search.py RESULTS.parquet OUTFILE. Blocks = (season, k); intervals are 95% block bootstraps (2000 draws). All gains are XI points over the horizon vs holding the start squad."""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np, pandas as pd
df = pd.read_parquet(sys.argv[1]); OUT = Path(sys.argv[2])
out = []
def P(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); out.append(s)
rng = np.random.default_rng(99)
df["blk"] = df.season + "|" + df.k.astype(str)
df["dec"] = df.season + "|" + df.k.astype(str) + "|" + df.typ + "|" + df.idx.astype(str)
df["gp"] = df.pred - df.base_pred
df["gr"] = df.real - df.base_real
df["hits"] = np.where(df["T"] == 15, 0, np.maximum(0, df.nin - 1))
df["gpn"] = df.gp - 4 * df.hits
df["grn"] = df.gr - 4 * df.hits

def bci(x, num, den=None, B=2000):
    """block bootstrap of mean(num) (den None) or ratio of sums sum(num)/sum(den); x has column blk."""
    g = x.groupby("blk")
    n = g[num].sum().values; m = g[num].count().values
    dd = g[den].sum().values if den else None
    keys = len(n); v = []
    for _ in range(B):
        ix = rng.integers(0, keys, keys)
        v.append(n[ix].sum() / (dd[ix].sum() if den else m[ix].sum()))
    pt = n.sum() / (dd.sum() if den else m.sum())
    lo, hi = np.percentile(v, [2.5, 97.5]); return pt, lo, hi
def f(t): return f"{t[0]:+.2f} [{t[1]:+.2f},{t[2]:+.2f}]"

P(f"decisions: {df.dec.nunique()} (types: {df.groupby('typ').dec.nunique().to_dict()}), blocks {df.blk.nunique()}; seasons {df.groupby('season').dec.nunique().to_dict()}")
base = df[(df.variant == "raw") & (df.H == 5)]
P("\n(A) PREDICTED vs REALISED 5-week gain (XI points) by candidate-pool size N and number of changes T (exact HiGHS MILP, raw forecasts); gross of hits")
P("    gain = XI points of the optimised squad minus the best XI of the unchanged squad; ratio = sum realised / sum predicted; types pooled")
P(f"{'pool':5s} {'T':>3s} {'n':>4s} {'nin':>5s} {'pred gain':>24s} {'real gain':>24s} {'ratio':>22s}")
for pool in ("N16", "N40", "N100", "Nall"):
    for T in (1, 2, 3, 4, 5, 15):
        x = base[(base.pool == pool) & (base["T"] == T)]
        if len(x) == 0: continue
        a = bci(x, "gp"); b = bci(x, "gr"); r = bci(x, "gr", "gp")
        P(f"{pool:5s} {T:3d} {len(x):4d} {x.nin.mean():5.1f} {f(a):>24s} {f(b):>24s} {r[0]:7.2f} [{r[1]:.2f},{r[2]:.2f}]")
P("\n(A2) the same, by start-squad type (L = lagged-optimal engine-like squad, R = random plausible squad), pool = all, H=5")
for typ in ("L", "R"):
    for T in (1, 2, 3, 5, 15):
        x = base[(base.pool == "Nall") & (base["T"] == T) & (base.typ == typ)]
        if len(x) == 0: continue
        a = bci(x, "gp"); b = bci(x, "gr"); r = bci(x, "gr", "gp")
        P(f"  {typ} T={T:2d} n={len(x):3d} nin {x.nin.mean():4.1f}: pred {f(a)} real {f(b)} ratio {r[0]:.2f} [{r[1]:.2f},{r[2]:.2f}]")
P("\n(A3) the same, by season (pool = all, H=5, types pooled): realisation ratio sum(real)/sum(pred)")
for T in (1, 2, 3, 5, 15):
    cells = []
    for s in ("2023-24", "2024-25", "2025-26"):
        x = base[(base.pool == "Nall") & (base["T"] == T) & (base.season == s)]
        r = bci(x, "gr", "gp", B=800); cells.append(f"{s}: {r[0]:.2f} [{r[1]:.2f},{r[2]:.2f}] (pred {x.gp.mean():.1f})")
    P(f"  T={T:2d}  " + " | ".join(cells))

P("\n(B) SEARCH-COMPLEXITY MARGINAL: paired difference when the pool is widened (same decision, same T): extra PREDICTED vs extra REALISED points")
for T in (2, 5, 15):
    for small, big in (("N16", "N40"), ("N40", "N100"), ("N100", "Nall"), ("N16", "Nall")):
        a = base[(base.pool == small) & (base["T"] == T)].set_index("dec"); b = base[(base.pool == big) & (base["T"] == T)].set_index("dec")
        j = a.join(b, lsuffix="_s", rsuffix="_b", how="inner")
        j["dp"] = j.gp_b - j.gp_s; j["dr"] = j.gr_b - j.gr_s; j["blk"] = j.blk_s
        P(f"  T={T:2d} {small}->{big}: n={len(j)}; extra predicted {f(bci(j,'dp'))}, extra realised {f(bci(j,'dr'))}")

P("\n(C) HORIZON: pool = all, raw forecasts, selection and evaluation on the same H-week horizon (gross of hits)")
for H in (1, 3, 5):
    for T in (1, 2, 3, 5, 15):
        x = df[(df.variant == "raw") & (df.H == H) & (df.pool == "Nall") & (df["T"] == T)]
        if len(x) == 0: continue
        a = bci(x, "gp"); b = bci(x, "gr"); r = bci(x, "gr", "gp")
        P(f"  H={H} T={T:2d} n={len(x):3d}: pred {f(a)} real {f(b)} ratio {r[0]:.2f} [{r[1]:.2f},{r[2]:.2f}]; net of hits real {f(bci(x,'grn'))}")

P("\n(D) REGULARISED / ROBUST SELECTION (pool = all, H=5): realised NET (after 4-pt hits) gain vs holding the squad, and paired difference to the raw-forecast optimiser. LOSO calibration, no tuning on the evaluated season. 3 variants x 6 T = 18 comparisons: Bonferroni threshold 0.05/18=0.0028 (use the 99.7% reading; intervals shown are 95%, treat as exploratory)")
for variant in ("raw", "shrink", "mv0.01", "mv0.03"):
    for T in (1, 2, 3, 5, 15):
        x = df[(df.variant == variant) & (df.H == 5) & (df.pool == "Nall") & (df["T"] == T)]
        r = df[(df.variant == "raw") & (df.H == 5) & (df.pool == "Nall") & (df["T"] == T)]
        j = x.set_index("dec").join(r.set_index("dec"), lsuffix="_v", rsuffix="_r", how="inner")
        j["d"] = j.grn_v - j.grn_r; j["blk"] = j.blk_v
        P(f"  {variant:6s} T={T:2d} n={len(j):3d}: nin {j.nin_v.mean():4.1f} pred(raw F) {j.gp_v.mean():+6.2f} real gross {j.gr_v.mean():+6.2f} real net {j.grn_v.mean():+6.2f}; vs raw: {f(bci(j,'d'))}")

P("\n(E) POLICIES (H=5, pool=all, raw forecasts; FT=1, hits 4 points; realised net XI points vs holding the squad). 'engine-like' = choose T in {0,1,2,3,4,5} to maximise PREDICTED net")
pol = {}
B = df[(df.variant == "raw") & (df.H == 5) & (df.pool == "Nall")]
rows = []
for dec, g in B.groupby("dec"):
    g = g.set_index("T")
    if not {1, 2, 3, 4, 5, 15}.issubset(g.index): continue
    r = {"dec": dec, "blk": g.blk.iloc[0], "season": g.season.iloc[0], "typ": g.typ.iloc[0]}
    for T in (0, 1, 2, 3, 4, 5):
        r[f"gpn{T}"] = 0.0 if T == 0 else g.loc[T, "gpn"]; r[f"grn{T}"] = 0.0 if T == 0 else g.loc[T, "grn"]; r[f"nin{T}"] = 0 if T == 0 else g.loc[T, "nin"]
    r["gp15"], r["gr15"], r["nin15"] = g.loc[15, "gp"], g.loc[15, "gr"], g.loc[15, "nin"]
    rows.append(r)
Q = pd.DataFrame(rows)
def choose(Q, col_pred, thr=0.0):
    ix = Q[[f"{col_pred}{T}" for T in range(6)]].values.argmax(axis=1); return ix
Q["T_eng"] = choose(Q, "gpn")
Q["real_eng"] = [Q.loc[i, f"grn{Q.loc[i,'T_eng']}"] for i in Q.index]; Q["nin_eng"] = [Q.loc[i, f"nin{Q.loc[i,'T_eng']}"] for i in Q.index]
# minimum-change near-optimal: smallest T whose predicted net >= 90% of the max predicted net (if max > 0)
def minchg(r):
    mx = max(r[f"gpn{T}"] for T in range(6))
    if mx <= 0: return 0
    for T in range(6):
        if r[f"gpn{T}"] >= 0.9 * mx: return T
Q["T_min"] = Q.apply(minchg, axis=1); Q["real_min"] = [Q.loc[i, f"grn{Q.loc[i,'T_min']}"] for i in Q.index]
P(f"  decisions {len(Q)}; engine-like chooses T: {Q.T_eng.value_counts().sort_index().to_dict()}; min-change chooses {Q.T_min.value_counts().sort_index().to_dict()}")
def row(name, col, nin=None):
    t = bci(Q, col); ntr = Q[nin].mean() if nin else float('nan')
    P(f"  {name:34s} mean realised net gain/decision {f(t)} | transfers/decision {ntr:.2f} | per transfer {Q[col].sum()/max(Q[nin].sum(),1e-9) if nin else float('nan'):+.2f}")
row("no transfers (hold)", "grn0")
row("one transfer (best single)", "grn1", "nin1")
row("two transfers (one -4 hit)", "grn2", "nin2")
row("three transfers", "grn3", "nin3")
row("five transfers", "grn5", "nin5")
row("engine-like full optimisation", "real_eng", "nin_eng")
Q["real_minnin"] = [Q.loc[i, f"nin{Q.loc[i,'T_min']}"] for i in Q.index]
row("min-change near-optimal (90%)", "real_min", "real_minnin")
for a_, b_, n_ in (("real_eng", "grn0", "engine-like minus hold"), ("real_eng", "grn1", "engine-like minus one transfer"), ("real_min", "real_eng", "min-change minus engine-like"), ("grn1", "grn0", "one transfer minus hold"), ("grn2", "grn1", "two minus one")):
    Q["d_"] = Q[a_] - Q[b_]; P(f"  paired {n_:36s} {f(bci(Q,'d_'))}")
P("  by start type:")
for typ in ("L", "R"):
    q = Q[Q.typ == typ]
    P(f"   {typ} (n={len(q)}): hold 0; one transfer {q.grn1.mean():+.2f}; two {q.grn2.mean():+.2f}; engine-like {q.real_eng.mean():+.2f} (T mean {q.nin_eng.mean():.2f}); min-change {q.real_min.mean():+.2f}")
P("  by season (engine-like - hold, types pooled): " + "; ".join(f"{s}: {Q[Q.season==s].real_eng.mean():+.2f} (n={ (Q.season==s).sum()})" for s in ("2023-24", "2024-25", "2025-26")))
P("\n  Predicted vs realised NET gain of the engine-like choice: predicted " + f"{Q.apply(lambda r: r[f'gpn{int(r.T_eng)}'], axis=1).mean():+.2f}, realised {Q.real_eng.mean():+.2f}")
P("\n(F) WILDCARD ONLY ABOVE A VALIDATED THRESHOLD: threshold theta (predicted 5-week gross gain of the free T=15 rebuild vs holding) chosen LEAVE-ONE-SEASON-OUT to maximise realised mean over the other two seasons; evaluated on the held-out season")
W = B[B["T"] == 15].set_index("dec")
thetas = [0, 5, 10, 15, 20, 25, 30, 40]
resw = []
for s in ("2023-24", "2024-25", "2025-26"):
    tr = W[W.season != s]; te = W[W.season == s]
    best = max(thetas, key=lambda th: (tr.gr * (tr.gp >= th)).sum() / len(tr))
    sel = te[te.gp >= best]
    resw.append((s, best, len(sel), len(te), sel.gr.mean() if len(sel) else float('nan'), sel.gp.mean() if len(sel) else float('nan')))
    P(f"  held-out {s}: theta*={best}; plays WC in {len(sel)}/{len(te)} decisions; predicted gain when played {resw[-1][5]:+.1f}, realised {resw[-1][4]:+.1f} (5-week gross; WC is free of hits but consumes the chip)")
P("  ... for every threshold, pooled over all seasons (not out-of-sample; shows whether the forecast advantage predicts the realised advantage):")
for th in thetas:
    sel = W[W.gp >= th]
    if len(sel) < 5: continue
    P(f"   theta>={th:2d}: n={len(sel):3d}, predicted {sel.gp.mean():+6.1f}, realised {f(bci(sel,'gr'))}, ratio {sel.gr.sum()/sel.gp.sum():.2f}")
OUT.write_text("\n".join(out))
