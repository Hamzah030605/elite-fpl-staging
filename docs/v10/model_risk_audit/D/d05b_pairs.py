"""(4) Does inter-model disagreement carry information about error size and about pairwise selection regret?
(a) disagreement D (sd across models) vs |a - control| within forecast-level strata (so scale effects are removed);
(b) the review's `model_agreement` rule transplanted to pairwise swap decisions: P(realised i>j | control prefers i) by agreement class and control gap."""
import numpy as np, pandas as pd
from d_lib import *
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
F = load(); rng = np.random.default_rng(9)
U4 = ['structural','ridge','ens_A1_global','ens_D4_stacked']
# (b) refined: 0.05-wide control-gap strata, gap in [0.3,1.0)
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
Pr = Pr[Pr.gap < 1.0].copy(); Pr["gbin"] = pd.cut(Pr.gap, np.arange(0.3, 1.0001, 0.05))
print(len(Pr), Pr.cls.value_counts().to_dict())
Pr.groupby(["cls"]).agg(n=("hit", "size"), hit=("hit", "mean"), gap=("gap", "mean")).to_csv(OUT / "d05b_pairs_by_agreement_class.csv")
tab = Pr.groupby(["gbin", "cls"], observed=True).agg(n=("hit", "size"), hit=("hit", "mean")).unstack("cls"); tab.to_csv(OUT / "d05b_pairs_by_gap_and_class.csv"); print(tab.round(3).to_string())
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
pd.DataFrame([dict(stat="stratified_hit_diff_ok_minus_notok", est=pt, lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5), n_pairs=len(Pr), n_ok=int(Pr.okf.sum()))]).to_csv(OUT / "d05b_agreement_effect.csv", index=False)
# the same with the continuous count of unit wins
pw = Pr.groupby(["wins"]).agg(n=("hit", "size"), hit=("hit", "mean"), gap=("gap", "mean")); print(pw.round(3).to_string())
