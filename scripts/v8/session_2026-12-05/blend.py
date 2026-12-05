import numpy as np, pandas as pd
d = pd.read_parquet("data/processed/v2/forecasts_s2.parquet")
d = d[(d.lead == 0) & d.structural.notna() & d.ridge.notna() & d.actual.notna() & d.ensemble.notna() & (d.k >= 6)].copy()
d["gw"] = d.season + "-" + d.k.astype(int).astype(str).str.zfill(2)
def blend_w(g):
    x = (g.structural - g.ridge).to_numpy(); y = (g.actual - g.ridge).to_numpy(); return float((x * y).sum() / (x * x).sum())
def boot(g, B=400, seed=3):
    rng = np.random.default_rng(seed); gws = g.gw.unique(); idx = {k: v.index.to_numpy() for k, v in g.groupby("gw")}; out = []
    for _ in range(B):
        ii = np.concatenate([idx[p] for p in rng.choice(gws, len(gws))]); out.append(blend_w(g.loc[ii]))
    return np.quantile(out, [.025, .975])
print("Optimal weight on the STRUCTURAL model when combined with ridge (actual - ridge ~ w*(structural - ridge)); production uses 0.5; rows = all lead-0 player-gameweeks, GW>=6, 3 seasons")
for name, g in (("all players", d), ("price <= 5.5m outfield", d[(d.price <= 5.5) & (d.element_type > 1)]), ("DEF/GK", d[d.element_type <= 2]), ("MID", d[d.element_type == 3]), ("FWD", d[d.element_type == 4]),
                ("structural >> ridge (by >0.5)", d[(d.structural - d.ridge) > 0.5]), ("ridge >> structural (by >0.5)", d[(d.ridge - d.structural) > 0.5]), ("price >= 9m", d[d.price >= 9])):
    lo, hi = boot(g); print(f"  {name:32s} n={len(g):6d}  w_struct = {blend_w(g):.2f}  [{lo:.2f}, {hi:.2f}]")
r = lambda v: np.sqrt(np.mean((d.actual - v) ** 2))
print("\nRMSE structural %.3f | ridge %.3f | production ensemble %.3f | D4 stack %.3f (D4 rows n=%d)" % (r(d.structural), r(d.ridge), r(d.ensemble), r(d.ens_D4_stacked.fillna(d.ensemble)), d.ens_D4_stacked.notna().sum()))
