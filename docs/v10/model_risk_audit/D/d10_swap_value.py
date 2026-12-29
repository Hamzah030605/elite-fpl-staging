"""Points per swap decision: for random same-position same-price-band pairs (i,j) in the same target GW, value of following the model's ranking =
mean over pairs of sign(f_i - f_j) * (a_i - a_j)  [points gained by taking the model's preferred player]. Paired differences vs control, GW-cluster bootstrap.
This is a pair-level proxy of a transfer/XI decision, not a full squad optimisation (that belongs to other workstreams)."""
import numpy as np, pandas as pd
from d_lib import *
E = pd.read_parquet(SCR / "E.parquet"); rng = np.random.default_rng(55)
models = ["control", "structural", "ridge", "ppmin", "fixture_ppg", "ppg", "ens_D4_stacked", "ens_A1_global", "d6", "avg", "cons3", "EW8", "MV8_lead"]
out = []
for pname, P in [("all_rows", E), ("pool_EW8>=3", E[E.EW8 >= 3.0])]:
    for lname, ls in [("lead0", [0]), ("lead1-4", [1, 2, 3, 4])]:
        S = P[P.lead.isin(ls)].reset_index(drop=True)
        cl = sorted(S.cl.unique()); ci = {c: i for i, c in enumerate(cl)}
        V = np.zeros((len(cl), len(models))); N = np.zeros(len(cl))
        for (c, l, p, b), g in S.groupby(["cl", "lead", "element_type", "band"]):
            if len(g) < 6: continue
            a = g.actual.to_numpy(); iu = np.triu_indices(len(g), 1); da = (a[:, None] - a[None, :])[iu]
            for mi, m in enumerate(models):
                f = g[m].to_numpy(); V[ci[c], mi] += (np.sign(f[:, None] - f[None, :])[iu] * da).sum()
            N[ci[c]] += len(da)
        pt = V.sum(0) / N.sum(); bs = [V[ii].sum(0) / N[ii].sum() for ii in (rng.integers(0, len(cl), len(cl)) for _ in range(1000))]
        for mi, m in enumerate(models):
            dd = [b[mi] - b[0] for b in bs]
            out.append(dict(pool=pname, horizon=lname, model=m, pairs=int(N.sum()), clusters=len(cl), value_pts_per_pair=pt[mi], d_vs_control=pt[mi] - pt[0], lo=np.percentile(dd, 2.5), hi=np.percentile(dd, 97.5)))
R = pd.DataFrame(out); R.to_csv(OUT / "d10_swap_value.csv", index=False)
pd.set_option("display.width", 250); print(R.round(4).to_string(index=False))
