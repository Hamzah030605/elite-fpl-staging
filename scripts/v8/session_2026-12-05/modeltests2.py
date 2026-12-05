import numpy as np, pandas as pd
from elitefpl.evaluation.bootstrap import circular_block_bootstrap
d = pd.read_parquet("data/processed/v2/forecasts_s2.parquet")
d = d[(d.lead == 0) & d.ensemble.notna() & d.actual.notna() & (d.k >= 6)].copy()
d["res"] = d.actual - d.ensemble; d["gw"] = d.season + "-" + d.k.astype(int).astype(str).str.zfill(2)
d["share"] = d.f_season_min / 90
d["mb"] = pd.cut(d.share, [-0.01, 0.25, 0.5, 0.75, 1.01])
def mean_ci(g):
    v = g.groupby("gw").res.mean().sort_index().to_numpy(); iv = circular_block_bootstrap(v, block=4, n_boot=1500)
    return pd.Series({"n": len(g), "forecast": g.ensemble.mean(), "actual": g.actual.mean(), "resid": g.res.mean(), "ci_lo": iv.lo, "ci_hi": iv.hi})
print("T2b residual (actual-forecast) by average-minutes share this season:"); print(d.groupby("mb", observed=True).apply(mean_ci).round(3).to_string())
print("\nT2c same, outfield players priced <=5.5m only:"); print(d[(d.price<=5.5)&(d.element_type>1)].groupby("mb", observed=True).apply(mean_ci).round(3).to_string())
s = pd.read_parquet("data/processed/v2/stage2_frame.parquet", columns=["season","k","t","player_id","c_xmins","actual_minutes","f_season_min"]); s = s[(s.k==s.t)&(s.k>=6)&s.actual_minutes.notna()&s.c_xmins.notna()].copy()
s["sb"] = pd.cut(s.f_season_min/90, [-0.01, 0.25, 0.5, 0.75, 1.01])
print("\nT5 expected minus actual minutes by share band:"); print(s.groupby("sb", observed=True).apply(lambda g: pd.Series({"n": len(g), "expected": g.c_xmins.mean(), "actual": g.actual_minutes.mean(), "over(+)": g.c_xmins.mean()-g.actual_minutes.mean()})).round(1).to_string())
