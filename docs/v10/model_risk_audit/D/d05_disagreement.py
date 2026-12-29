"""(4) Does inter-model disagreement carry information about error size and about pairwise selection regret?
(a) disagreement D (sd across models) vs |a - control| within forecast-level strata (so scale effects are removed);
(b) the review's `model_agreement` rule transplanted to pairwise swap decisions: P(realised i>j | control prefers i) by agreement class and control gap."""
import numpy as np, pandas as pd
from d_lib import *
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
F = load(); rng = np.random.default_rng(9)
U4 = ["structural", "ridge", "ens_A1_global", "ens_D4_stacked"]
P6 = ["structural", "ridge", "ridge_plus", "hybrid", "ppmin", "fixture_ppg"]
F["D_units"] = F[U4].std(1, ddof=0); F["D_p6"] = F[P6].std(1, ddof=0); F["D_sr"] = (F["structural"] - F["ridge"]).abs()
F["ae"] = (F["actual"] - F["control"]).abs(); F["se"] = (F["actual"] - F["control"]) ** 2
F["fq"] = F.groupby(["element_type", "lead"])["control"].transform(lambda s: pd.qcut(s.rank(method="first"), 20, labels=False))
rows = []
for dname in ["D_units", "D_p6", "D_sr"]:
    # within (pos,lead,forecast-quantile) strata: demean D and ae; slope + cluster bootstrap
    g = F.groupby(["element_type", "lead", "fq"])
    d = F[dname] - g[dname].transform("mean"); y = F["ae"] - g["ae"].transform("mean"); y2 = F["se"] - g["se"].transform("mean")
    tmp = pd.DataFrame({"cl": F.cl, "dd": d * d, "dy": d * y, "dy2": d * y2})
    s = tmp.groupby("cl").sum(); c = s.to_numpy()
    sl = c[:, 1].sum() / c[:, 0].sum(); sl2 = c[:, 2].sum() / c[:, 0].sum()
    bs = []; bs2 = []
    for _ in range(1000):
        ii = rng.integers(0, len(c), len(c)); bs.append(c[ii, 1].sum() / c[ii, 0].sum()); bs2.append(c[ii, 2].sum() / c[ii, 0].sum())
    # partial (within-stratum) correlation
    pcorr = (d * y).sum() / np.sqrt((d ** 2).sum() * (y ** 2).sum())
    # bottom vs top quartile of D within strata: mean |e| and RMSE
    q = F.groupby(["element_type", "lead", "fq"])[dname].transform(lambda x: pd.qcut(x.rank(method="first"), 4, labels=False))
    top = F[q == 3]; bot = F[q == 0]
    dd = []
    for cl_, _ in tmp.groupby("cl"): pass
    tq = F.assign(q=q).groupby(["cl", "q"]).agg(se=("se", "sum"), ae=("ae", "sum"), n=("se", "size")).reset_index()
    pv = {m: tq.pivot(index="cl", columns="q", values=m).fillna(0) for m in ("se", "ae", "n")}
    def rmse_ratio(ii):
        a = pv["se"].iloc[ii]; n = pv["n"].iloc[ii]
        return np.sqrt(a[3].sum() / n[3].sum()) / np.sqrt(a[0].sum() / n[0].sum()), pv["ae"].iloc[ii][3].sum() / n[3].sum() - pv["ae"].iloc[ii][0].sum() / n[0].sum()
    pt = rmse_ratio(np.arange(len(pv["se"]))); bb = [rmse_ratio(rng.integers(0, len(pv["se"]), len(pv["se"]))) for _ in range(500)]
    rows.append(dict(measure=dname, n=len(F), clusters=len(c), within_stratum_corr_with_abs_err=pcorr, slope_abs_err_per_unit_D=sl, slope_lo=np.percentile(bs, 2.5), slope_hi=np.percentile(bs, 97.5),
                     slope_sqerr_per_unit_D=sl2, slope2_lo=np.percentile(bs2, 2.5), slope2_hi=np.percentile(bs2, 97.5),
                     rmse_ratio_topQ_over_botQ=pt[0], rr_lo=np.percentile([b[0] for b in bb], 2.5), rr_hi=np.percentile([b[0] for b in bb], 97.5),
                     mae_diff_topQ_minus_botQ=pt[1], md_lo=np.percentile([b[1] for b in bb], 2.5), md_hi=np.percentile([b[1] for b in bb], 97.5),
                     mean_D=F[dname].mean(), sd_D=F[dname].std(), raw_corr_D_abs_err=np.corrcoef(F[dname], F["ae"])[0, 1]))
A = pd.DataFrame(rows); A.to_csv(OUT / "d05_disagreement_vs_abs_error.csv", index=False); print(A.round(4).T.to_string())

# signed error of high-disagreement top picks (optimiser's-curse flavour): top-10 per (cl,lead,pos) by control; split by D_units tercile (within the selected set)
res = []
for (c, l, p), g in F.groupby(["cl", "lead", "element_type"]):
    top = g.nlargest(10, "control").copy()
    top["t3"] = pd.qcut(top["D_units"].rank(method="first"), 3, labels=False) if len(top) >= 6 else 0
    for t3, gg in top.groupby("t3"):
        res.append((c, l, t3, (gg.control - gg.actual).sum(), len(gg), gg.actual.sum(), gg.control.sum()))
R = pd.DataFrame(res, columns=["cl", "lead", "t3", "bias", "n", "act", "fc"])
out = []
for lname, ls in [("lead0", [0]), ("lead1-4", [1, 2, 3, 4]), ("all", [0, 1, 2, 3, 4])]:
    Rs = R[R.lead.isin(ls)]
    for t3 in (0, 1, 2):
        s = Rs[Rs.t3 == t3].groupby("cl")[["bias", "n", "act", "fc"]].sum(); c = s.to_numpy()
        bs = [c[ii, 0].sum() / c[ii, 1].sum() for ii in (rng.integers(0, len(c), len(c)) for _ in range(500))]
        out.append(dict(horizon=lname, disagreement_tercile=["low", "mid", "high"][t3], n=int(c[:, 1].sum()), mean_forecast=c[:, 3].sum() / c[:, 1].sum(), mean_actual=c[:, 2].sum() / c[:, 1].sum(),
                        bias_forecast_minus_actual=c[:, 0].sum() / c[:, 1].sum(), lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5)))
O = pd.DataFrame(out); O.to_csv(OUT / "d05_top10_bias_by_disagreement.csv", index=False); print(O.round(3).to_string(index=False))

# --- (b) pairwise swap decisions: agreement class vs hit rate, stratified by control gap
recs = []
for (c, l, p, bnd), g in F.groupby(["cl", "lead", "element_type", "band"]):
    if len(g) < 6: continue
    f = g["control"].to_numpy(); a = g["actual"].to_numpy(); U = g[U4].to_numpy()
    iu, ju = np.triu_indices(len(g), 1)
    sw = f[iu] < f[ju]; i = np.where(sw, ju, iu); j = np.where(sw, iu, ju)       # i = control's preferred
    gap = f[i] - f[j]; m = (gap >= 0.3) & (a[i] != a[j])
    if m.sum() == 0: continue
    i, j, gap = i[m], j[m], gap[m]
    dU = U[i] - U[j]; wins = (dU > 0.05).sum(1); losses = (dU < -0.05).sum(1)
    hit = (a[i] > a[j]).astype(float)
    recs.append(pd.DataFrame(dict(cl=c, lead=l, gap=gap, wins=wins, losses=losses, hit=hit, pos=p)))
Pr = pd.concat(recs, ignore_index=True)
Pr["cls"] = np.where((Pr.wins >= 3) & (Pr.losses == 0), "ok", np.where(Pr.wins >= Pr.losses, "warn", "fail"))
Pr["gbin"] = pd.cut(Pr.gap, [0.3, 0.6, 1.0, 1.6, 2.5, 99])
print(len(Pr), Pr.cls.value_counts().to_dict())
Pr.groupby(["cls"]).agg(n=("hit", "size"), hit=("hit", "mean"), gap=("gap", "mean")).to_csv(OUT / "d05_pairs_by_agreement_class.csv")
tab = Pr.groupby(["gbin", "cls"], observed=True).agg(n=("hit", "size"), hit=("hit", "mean")).unstack("cls"); tab.to_csv(OUT / "d05_pairs_by_gap_and_class.csv"); print(tab.round(3).to_string())
# stratified (by gap bin x pos x lead) difference ok - notok, cluster bootstrap
Pr["okf"] = (Pr.cls == "ok")
def strat(df):
    g = df.groupby(["gbin", "pos", "lead", "okf"], observed=True).hit.agg(["sum", "count"]).unstack("okf")
    g = g.dropna()
    w = np.minimum(g[("count", True)], g[("count", False)])
    d = g[("sum", True)] / g[("count", True)] - g[("sum", False)] / g[("count", False)]
    return (d * w).sum() / w.sum()
pt = strat(Pr)
cls_ = Pr.cl.unique(); byc = {c: d for c, d in Pr.groupby("cl")}
bs = []
for _ in range(300):
    ch = rng.choice(cls_, len(cls_)); bs.append(strat(pd.concat([byc[c] for c in ch])))
# also unanimous-disagreement (any loss) vs none, and hit rate for gap-matched
print("stratified hit-rate difference (ok minus not-ok), gap x pos x lead strata:", round(pt, 4), np.round(np.percentile(bs, [2.5, 97.5]), 4))
pd.DataFrame([dict(stat="stratified_hit_diff_ok_minus_notok", est=pt, lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5), n_pairs=len(Pr), n_ok=int(Pr.okf.sum()))]).to_csv(OUT / "d05_agreement_effect.csv", index=False)
# the same with the continuous count of unit wins
pw = Pr.groupby(["wins"]).agg(n=("hit", "size"), hit=("hit", "mean"), gap=("gap", "mean")); print(pw.round(3).to_string())
