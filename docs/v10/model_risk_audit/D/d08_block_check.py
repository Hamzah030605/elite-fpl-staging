"""Check the GW-cluster bootstrap's independence assumption: lag-1 autocorrelation of per-GW paired MSE differences (E sample, all leads) and a 2-GW moving-block bootstrap CI for the headline differences."""
import numpy as np, pandas as pd
from d_lib import *
E = pd.read_parquet(SCR / "E.parquet"); rng = np.random.default_rng(77)
E["t_i"] = E.t.astype(int)
rows = []
for m in ["ens_D4_stacked", "EW8", "MV8_lead", "structural", "ridge", "ensemble_plus", "d6"]:
    d = ((E.actual - E[m]) ** 2 - (E.actual - E["control"]) ** 2).groupby([E.season, E.t_i]).agg(["sum", "count"]).reset_index()
    ac = []
    for s, g in d.groupby("season"):
        x = (g["sum"] / g["count"]).to_numpy(); ac.append(np.corrcoef(x[:-1], x[1:])[0, 1])
    # moving block (length 3) bootstrap over the ordered GW sequence per season
    seqs = [g.sort_values("t_i") for _, g in d.groupby("season")]
    def draw():
        S = N = 0.0
        for g in seqs:
            n = len(g); k = int(np.ceil(n / 3)); starts = rng.integers(0, n - 2, k)
            idx = np.concatenate([np.arange(s, s + 3) for s in starts])[:n]; S += g["sum"].to_numpy()[idx].sum(); N += g["count"].to_numpy()[idx].sum()
        return S / N
    bs = [draw() for _ in range(1000)]; pt = d["sum"].sum() / d["count"].sum()
    d2 = d.copy(); bs1 = [ (d2["sum"].to_numpy()[ii].sum() / d2["count"].to_numpy()[ii].sum()) for ii in (rng.integers(0, len(d2), len(d2)) for _ in range(1000))]
    rows.append(dict(model=m, dMSE=pt, iid_lo=np.percentile(bs1, 2.5), iid_hi=np.percentile(bs1, 97.5), mb3_lo=np.percentile(bs, 2.5), mb3_hi=np.percentile(bs, 97.5), lag1_autocorr_by_season=np.round(ac, 2).tolist()))
R = pd.DataFrame(rows); R.to_csv(OUT / "d08_block_bootstrap_check.csv", index=False); print(R.round(4).to_string(index=False))
