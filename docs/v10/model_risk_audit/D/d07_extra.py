"""(i) common-mode bias by expected-minutes bin (shared minutes model => non-diversifiable error); (ii) odds blend (lead 0) paired by season/position;
(iii) decision-relevant pool (neutral EW8>=3) pairwise accuracy/Spearman/top-5 for the key models, GW-cluster bootstrap."""
import numpy as np, pandas as pd
from scipy.stats import rankdata
from d_lib import *
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
F = load(); E = pd.read_parquet(SCR / "E.parquet"); rng = np.random.default_rng(21)
# (i) bias f - a by expected minutes (structural minutes model c_xmins; per-fixture sum) bins, all rows with ridge
F["xm"] = pd.cut(F.c_xmins / F.nfix.clip(lower=1), [-1, 15, 45, 70, 200], labels=["xmins<=15", "15-45", "45-70", ">70"]).astype(str)
rows = []
for m in ["structural", "ridge", "ens_A1_global", "ens_D4_stacked", "control", "ppmin", "fixture_ppg"]:
    for b, g in F.groupby("xm"):
        d = (g[m] - g.actual).groupby(g.cl).agg(["sum", "count"]); pt = d["sum"].sum() / d["count"].sum()
        bs = []
        for _ in range(300):
            ii = rng.integers(0, len(d), len(d)); bs.append(d["sum"].to_numpy()[ii].sum() / d["count"].to_numpy()[ii].sum())
        rows.append(dict(model=m, xmins_bin=b, n=len(g), mean_f_minus_a=pt, lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5), mean_actual=g.actual.mean()))
Bm = pd.DataFrame(rows); Bm.to_csv(OUT / "d07_bias_by_expected_minutes.csv", index=False)
print(Bm.pivot(index="model", columns="xmins_bin", values="mean_f_minus_a").round(3).to_string())
print(Bm[Bm.model.isin(["structural", "ridge", "control"])].pivot(index="model", columns="xmins_bin", values="lo").round(3).to_string())
# (ii) odds blend at lead 0, full F (not only E): mse(ensemble_mkt) - mse(ensemble)
L0 = F[F.lead == 0]
rows = []
for gname, gv in [("all", None), ("season", "season"), ("pos", "element_type")]:
    keys = [None] if gv is None else sorted(L0[gv].unique())
    for gk in keys:
        sub = L0 if gv is None else L0[L0[gv] == gk]
        for m in ["ensemble_mkt", "ensemble_plus", "ensemble_mkt_plus", "ridge_plus", "hybrid", "ens_D4_stacked", "ens_A1_global"]:
            base = "ridge" if m == "ridge_plus" else "ensemble"
            d = ((sub.actual - sub[m]) ** 2 - (sub.actual - sub[base]) ** 2).groupby(sub.cl).agg(["sum", "count"]); pt = d["sum"].sum() / d["count"].sum(); bs = []
            for _ in range(500):
                ii = rng.integers(0, len(d), len(d)); bs.append(d["sum"].to_numpy()[ii].sum() / d["count"].to_numpy()[ii].sum())
            rows.append(dict(by=gname, group=str(gk), model=m, baseline=base, n=len(sub), dMSE=pt, lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5)))
Mk = pd.DataFrame(rows); Mk.to_csv(OUT / "d07_lead0_paired_mse.csv", index=False)
print(Mk[Mk.model.isin(["ensemble_mkt", "ridge_plus", "hybrid"])].round(4).to_string(index=False))
# (iii) pool-restricted decision metrics on E where neutral EW8 >= 3
P = E[E.EW8 >= 3.0].reset_index(drop=True)
models = ["control", "structural", "ridge", "ppmin", "fixture_ppg", "ens_D4_stacked", "EW8", "MV8_lead", "d6"]
cl = sorted(P.cl.unique()); ci = {c: i for i, c in enumerate(cl)}
CC = np.zeros((len(cl), len(models))); CN = np.zeros((len(cl), len(models))); SP = np.zeros((len(cl), len(models))); SPn = np.zeros(len(cl))
T3 = np.zeros((len(cl), len(models))); T3n = np.zeros(len(cl))
for (c, l, p, bnd), g in P.groupby(["cl", "lead", "element_type", "band"]):
    if len(g) < 6: continue
    a = g.actual.to_numpy(); iu = np.triu_indices(len(g), 1); da = np.sign(a[:, None] - a[None, :])[iu]; mk = da != 0
    if mk.sum() == 0: continue
    for mi, m in enumerate(models):
        f = g[m].to_numpy(); df = np.sign(f[:, None] - f[None, :])[iu][mk]
        CC[ci[c], mi] += (df == da[mk]).sum() + 0.5 * (df == 0).sum(); CN[ci[c], mi] += mk.sum()
for (c, l, p), g in P.groupby(["cl", "lead", "element_type"]):
    if len(g) < 8: continue
    ra = rankdata(g.actual.to_numpy())
    for mi, m in enumerate(models):
        f = g[m].to_numpy(); SP[ci[c], mi] += np.corrcoef(rankdata(f), ra)[0, 1] * len(g)
        T3[ci[c], mi] += g.actual.to_numpy()[np.argsort(-f, kind="stable")[:3]].mean()
    SPn[ci[c]] += len(g); T3n[ci[c]] += 1
def agg(ii):
    return CC[ii].sum(0) / CN[ii].sum(0), SP[ii].sum(0) / SPn[ii].sum(), T3[ii].sum(0) / T3n[ii].sum()
base = np.arange(len(cl)); pt = agg(base); bs = [agg(rng.integers(0, len(cl), len(cl))) for _ in range(1000)]
rows = []
for mi, m in enumerate(models):
    r = dict(model=m, n_rows=len(P), clusters=len(cl))
    for k, name in enumerate(["pairacc", "spearman", "top3"]):
        r[name] = pt[k][mi]; r["d_" + name] = pt[k][mi] - pt[k][0]
        dd = [b[k][mi] - b[k][0] for b in bs]; r["d_" + name + "_lo"], r["d_" + name + "_hi"] = np.percentile(dd, [2.5, 97.5])
    rows.append(r)
Pp = pd.DataFrame(rows); Pp.to_csv(OUT / "d07_relevant_pool_decision_metrics.csv", index=False); print(Pp.round(4).to_string(index=False))
