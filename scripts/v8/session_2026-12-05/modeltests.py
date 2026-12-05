import numpy as np, pandas as pd
from elitefpl.evaluation.bootstrap import circular_block_bootstrap
d = pd.read_parquet("data/processed/v2/forecasts_s2.parquet")
d = d[(d.lead == 0) & d.ensemble.notna() & d.actual.notna() & (d.k >= 6)].copy()
d["res"] = d.actual - d.ensemble; d["gw"] = d.season + "-" + d.k.astype(int).astype(str).str.zfill(2)
d["perGW_min"] = d.f_season_min / (90 * (d.k - 1).clip(lower=1))
def mean_ci(g):
    v = g.groupby("gw").res.mean().sort_index().to_numpy()
    iv = circular_block_bootstrap(v, block=4, n_boot=1500)
    return pd.Series({"n": len(g), "mean_resid": g.res.mean(), "ci_lo": iv.lo, "ci_hi": iv.hi})
print("rows", len(d), "overall RMSE %.3f bias(actual-forecast) %+.3f" % (np.sqrt((d.res ** 2).mean()), d.res.mean()))
print("\nT0 accuracy by position (RMSE; mean error actual-forecast):"); print(d.groupby("element_type").apply(lambda g: pd.Series({"RMSE": np.sqrt((g.res ** 2).mean()), "bias": g.res.mean(), "n": len(g)})).round(3).to_string())
print("\nT2a residual (actual - forecast) by PRICE band:"); d["pb"] = pd.cut(d.price, [0, 4.5, 5.5, 7, 10, 20]); print(d.groupby("pb", observed=True).apply(mean_ci).round(3).to_string())
print("\nT2b residual by MINUTES SHARE this season (established = high):"); d["mb"] = pd.cut(d.perGW_min, [-1, 0.25, 0.5, 0.75, 1.01]); print(d.groupby("mb", observed=True).apply(mean_ci).round(3).to_string())
print("\nT4 residual by (forecast - own shrunk season points-per-game):"); d["gapb"] = pd.cut(d.ensemble - d.f_ppg_shrunk, [-9, -1, -0.5, 0, 0.5, 1, 9]); print(d[d.f_ppg_shrunk.notna()].groupby("gapb", observed=True).apply(mean_ci).round(3).to_string())
print("\nT3 'value picks' (cheap outfield, top-20 forecast per pound each GW): forecast minus actual")
rows = []
for gw, g in d[(d.price <= 5.5) & (d.element_type > 1) & (d.c_xmins >= 30)].groupby("gw"):
    t = g.assign(v=g.ensemble / g.price).nlargest(20, "v"); rows.append((t.ensemble.mean() - t.actual.mean(), t.ensemble.mean(), t.actual.mean()))
r = np.array(rows); iv = circular_block_bootstrap(r[:, 0], block=4, n_boot=1500); print(f"  mean forecast {r[:,1].mean():.2f}, mean actual {r[:,2].mean():.2f}, over-forecast {r[:,0].mean():+.2f} [{iv.lo:+.2f}, {iv.hi:+.2f}] over {len(r)} gameweeks")
print("\nT3b same for premium players (>= 9.0m, top-10 by forecast per GW):")
rows = []
for gw, g in d[d.price >= 9.0].groupby("gw"):
    t = g.nlargest(10, "ensemble"); rows.append((t.ensemble.mean() - t.actual.mean(), t.ensemble.mean(), t.actual.mean()))
r = np.array(rows); iv = circular_block_bootstrap(r[:, 0], block=4, n_boot=1500); print(f"  mean forecast {r[:,1].mean():.2f}, mean actual {r[:,2].mean():.2f}, over-forecast {r[:,0].mean():+.2f} [{iv.lo:+.2f}, {iv.hi:+.2f}]")
print("\nT1 fixture favourability: does the forecast overweight it? actual ~ ensemble + favourability (within position group), coefficient on favourability (negative = overweighted):")
for name, grp, fav in (("DEF/GK (clean-sheet probability, centred)", d[d.element_type <= 2], "c_p_cs"), ("MID/FWD (attacking multiplier, centred)", d[d.element_type >= 3], "c_att_mult")):
    g = grp[grp[fav].notna()].copy(); g["fav"] = g[fav] - g.groupby("season")[fav].transform("mean")
    X = np.column_stack([np.ones(len(g)), g.ensemble, g.fav]); beta = np.linalg.lstsq(X, g.actual.to_numpy(), rcond=None)[0]
    boots = []
    gws = g.gw.unique(); rng = np.random.default_rng(1); idx = {k: v.index for k, v in g.groupby("gw")}
    for _ in range(400):
        pick = rng.choice(gws, len(gws)); ii = np.concatenate([idx[p].to_numpy() for p in pick]); gg = g.loc[ii]
        boots.append(np.linalg.lstsq(np.column_stack([np.ones(len(gg)), gg.ensemble, gg.fav]), gg.actual.to_numpy(), rcond=None)[0][2])
    print(f"  {name}: slope on forecast {beta[1]:.3f}, coefficient on favourability {beta[2]:+.2f} [{np.quantile(boots,.025):+.2f}, {np.quantile(boots,.975):+.2f}] (favourability SD {g.fav.std():.2f})")
print("\nT5 minutes: expected minutes minus actual minutes by minutes-share band (stage-2 frame, lead 0)")
s = pd.read_parquet("data/processed/v2/stage2_frame.parquet", columns=["season", "k", "t", "player_id", "c_xmins", "actual_minutes", "f_season_min", "element_type"]); s = s[(s.k == s.t) & (s.k >= 6) & s.actual_minutes.notna()].copy()
s["share"] = s.f_season_min / (90 * (s.k - 1)); s["sb"] = pd.cut(s.share, [-1, 0.25, 0.5, 0.75, 1.01])
print(s.groupby("sb", observed=True).apply(lambda g: pd.Series({"n": len(g), "expected_minutes": g.c_xmins.mean(), "actual_minutes": g.actual_minutes.mean(), "over(+)/under(-)": g.c_xmins.mean() - g.actual_minutes.mean()})).round(1).to_string())
