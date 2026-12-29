"""(1) correlations of forecast ERRORS (actual - forecast) between engine analogues/variants; eigen-spectrum; effective number of models.
GW-cluster bootstrap (cluster = season x target GW). Also the correlation of model DEVIATIONS from control (the part not shared)."""
import numpy as np, pandas as pd, json, itertools
from d_lib import *

F = load()
L8 = ["control", "d4", "d6", "struct", "ridge", "a1", "avg", "cons3"]
P10 = ["structural", "ridge", "ridge_plus", "hybrid", "ens_A1_global", "ens_D4_stacked", "ppmin", "fixture_ppg", "ppg", "last5"]
UNITS = ["structural", "ridge", "ens_A1_global", "ens_D4_stacked"]       # the four 'independent information units' the live review counts
B = 500
res = []
def run(setname, cols, label, sub):
    st = cluster_stats(sub, cols)
    cl = sorted(st)
    cov, corr, n = corr_from_stats(st, cl)
    pt = neff_measures(cov, corr)
    bs = {k: [] for k in pt}
    for cs in boot_clusters(cl, B, seed=hash(label) % 1000):
        c2, r2, _ = corr_from_stats(st, cs)
        for k, v in neff_measures(c2, r2).items(): bs[k].append(v)
    row = dict(set=setname, group=label, n=n, clusters=len(cl))
    for k, v in pt.items():
        lo, hi = ci(bs[k]); row[k] = v; row[k + "_lo"] = lo; row[k + "_hi"] = hi
    res.append(row)
    return cov, corr, st, cl

mats = {}
for setname, cols in [("L8_live_analogues", L8), ("P10_primitives", P10), ("UNITS4", UNITS)]:
    groups = [("all", F)] + [(f"pos_{POS[p]}", F[F.element_type == p]) for p in (1, 2, 3, 4)] + [(f"lead_{l}", F[F.lead == l]) for l in range(5)] + [(f"season_{s}", F[F.season == s]) for s in sorted(F.season.unique())]
    for label, sub in groups:
        cov, corr, st, cl = run(setname, cols, label, sub)
        if label == "all":
            mats[setname] = (cols, corr)
            # pairwise CI for pooled corr matrix
            pb = np.zeros((B, len(cols), len(cols)))
            for b, cs in enumerate(boot_clusters(cl, B, seed=7)):
                pb[b] = corr_from_stats(st, cs)[1]
            lo, hi = np.percentile(pb, 2.5, 0), np.percentile(pb, 97.5, 0)
            rows = []
            for i, j in itertools.combinations(range(len(cols)), 2):
                rows.append(dict(a=cols[i], b=cols[j], err_corr=corr[i, j], lo=lo[i, j], hi=hi[i, j]))
            pd.DataFrame(rows).to_csv(OUT / f"d02_pairwise_error_corr_{setname}.csv", index=False)
            # eigen spectrum
            lam = np.linalg.eigvalsh(corr)[::-1]
            pd.DataFrame({"eig": lam, "share": lam / lam.sum(), "cum": np.cumsum(lam) / lam.sum()}).to_csv(OUT / f"d02_eigs_{setname}.csv", index=False)
pd.DataFrame(res).to_csv(OUT / "d02_neff_summary.csv", index=False)

# ---- deviations: error of model i minus error of control == -(f_i - f_control). corr of the part NOT shared with control ----
dev_res = []
for setname, cols in [("L8_dev", [c for c in L8 if c != "control"]), ("P10_dev_vs_ensemble", [c for c in P10 if c != "ensemble"])]:
    ref = "control" if setname == "L8_dev" else "structural"
    base = F["control"] if setname == "L8_dev" else F["ensemble"]
    D = pd.DataFrame({c: F[c] - base for c in cols}); D["cl"] = F["cl"].values; D["lead"] = F["lead"].values; D["element_type"] = F["element_type"].values
    def dstats(sub):
        Z = sub[cols].to_numpy(); out = {}
        for c, g in sub.groupby("cl"):
            z = Z[sub["cl"].to_numpy() == c] if False else g[cols].to_numpy()
            out[c] = (len(z), z.sum(0), z.T @ z)
        return out
    for label, sub in [("all", D)] + [(f"lead_{l}", D[D.lead == l]) for l in (0, 1, 4)] + [(f"pos_{POS[p]}", D[D.element_type == p]) for p in (1, 2, 3, 4)]:
        st = dstats(sub); cl = sorted(st)
        cov, corr, n = corr_from_stats(st, cl)
        corr = np.nan_to_num(corr, nan=0.0)
        np.fill_diagonal(corr, 1.0)
        pt = neff_measures(cov, corr)
        bs = {k: [] for k in pt}
        for cs in boot_clusters(cl, 300, seed=3):
            c2, r2, _ = corr_from_stats(st, cs); r2 = np.nan_to_num(r2); np.fill_diagonal(r2, 1.0)
            for k, v in neff_measures(c2, r2).items(): bs[k].append(v)
        row = dict(set=setname, group=label, n=n)
        for k, v in pt.items():
            lo, hi = ci(bs[k]); row[k] = v; row[k + "_lo"] = lo; row[k + "_hi"] = hi
        dev_res.append(row)
        if label == "all":
            pd.DataFrame(corr, index=cols, columns=cols).round(3).to_csv(OUT / f"d02_deviation_corr_{setname}.csv")
            lam = np.linalg.eigvalsh(corr)[::-1]
            pd.DataFrame({"eig": lam, "share": lam / lam.sum()}).to_csv(OUT / f"d02_deviation_eigs_{setname}.csv", index=False)
pd.DataFrame(dev_res).to_csv(OUT / "d02_deviation_neff_summary.csv", index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
r = pd.DataFrame(res)
print(r[["set", "group", "n", "rbar", "PR", "PR_lo", "PR_hi", "kish", "varratio", "varratio_lo", "varratio_hi", "lam1_share"]].round(3).to_string())
print(pd.DataFrame(dev_res)[["set", "group", "n", "rbar", "PR", "PR_lo", "PR_hi", "kish", "varratio", "lam1_share"]].round(3).to_string())
for k, (cols, corr) in mats.items():
    print(k); print(pd.DataFrame(corr, index=cols, columns=cols).round(3).to_string())
