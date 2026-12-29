"""(3b) stability of the 0.50 structural/ridge blend weight; paired RMSE differences by season/position; market/plus/hybrid out of sample;
decision-relevant pool (neutral EW8 >= 3); winner's-curse of each model in its own top-10 per position/GW."""
import numpy as np, pandas as pd
from d_lib import *
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
F = load(); E = pd.read_parquet(SCR / "E.parquet")
rng = np.random.default_rng(5)
def boot_ratio(df, num, den, groups, B=1000):
    out = []
    cl = df["cl"].to_numpy()
    for g, sub in df.groupby(groups):
        s = sub.groupby("cl")[[num, den]].sum()
        c = s.index.to_numpy(); v = s.to_numpy()
        pt = v[:, 0].sum() / v[:, 1].sum()
        bs = []
        for _ in range(B):
            ii = rng.integers(0, len(c), len(c)); bs.append(v[ii, 0].sum() / v[ii, 1].sum())
        out.append(dict(group=g, n=len(sub), clusters=len(c), w_hat=pt, lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5)))
    return pd.DataFrame(out)

# --- optimal blend weight w in  a ~ r + w (s - r)   (w=0.5 is the deployed rule)
rows = []
for sname, sc, rc in [("structural|ridge", "structural", "ridge"), ("structural|ridge_plus", "structural", "ridge_plus")]:
    G = F.assign(num=(F.actual - F[rc]) * (F[sc] - F[rc]), den=(F[sc] - F[rc]) ** 2)
    for gname, gv in [("all", None), ("season", "season"), ("pos", "element_type"), ("lead", "lead"), ("season_x_pos", ["season", "element_type"]), ("band", "band")]:
        if gv is None: G["_all"] = "all"; r = boot_ratio(G, "num", "den", "_all")
        else: r = boot_ratio(G, "num", "den", gv)
        r.insert(0, "blend", sname); r.insert(1, "by", gname); rows.append(r)
G = F[F.lead == 0].assign(num=lambda d: (d.actual - d.ridge) * (d.structural_mkt - d.ridge), den=lambda d: (d.structural_mkt - d.ridge) ** 2)
G["_all"] = "all"; r = boot_ratio(G, "num", "den", "_all"); r.insert(0, "blend", "structural_mkt|ridge (lead0)"); r.insert(1, "by", "all"); rows.append(r)
W = pd.concat(rows); W["group"] = W["group"].astype(str); W.to_csv(OUT / "d04_blend_weight_stability.csv", index=False)
print(W.round(3).to_string(index=False))

# --- RMSE(w) curve with CI relative to w=0.5 (structural|ridge), all rows
cur = []
for w in np.arange(0, 1.01, 0.1):
    e = F.actual - (w * F.structural + (1 - w) * F.ridge); e5 = F.actual - (0.5 * F.structural + 0.5 * F.ridge)
    d = (e ** 2 - e5 ** 2).groupby(F.cl).agg(["sum", "count"])
    pt = d["sum"].sum() / d["count"].sum(); bs = []
    for _ in range(500):
        ii = rng.integers(0, len(d), len(d)); bs.append(d["sum"].to_numpy()[ii].sum() / d["count"].to_numpy()[ii].sum())
    cur.append(dict(w=round(w, 1), rmse=np.sqrt((e ** 2).mean()), dMSE_vs_0_5=pt, lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5)))
pd.DataFrame(cur).to_csv(OUT / "d04_rmse_vs_blend_weight.csv", index=False); print(pd.DataFrame(cur).round(4).to_string(index=False))

# --- paired RMSE differences vs control by season / position (evaluation sample E, nested models)
cands = ["structural", "ridge", "ppmin", "fixture_ppg", "ridge_plus", "hybrid", "ens_D4_stacked", "ens_A1_global", "ensemble_plus", "d6", "avg", "cons3", "EWU4", "EW8", "MV8_lead", "rollw"]
rows = []
for gname, gv in [("all", None), ("season", "season"), ("pos", "element_type")]:
    keys = [None] if gv is None else sorted(E[gv].unique())
    for gk in keys:
        sub = E if gv is None else E[E[gv] == gk]
        for m in cands:
            d = ((sub.actual - sub[m]) ** 2 - (sub.actual - sub["control"]) ** 2).groupby(sub.cl).agg(["sum", "count"])
            pt = d["sum"].sum() / d["count"].sum(); bs = []
            for _ in range(500):
                ii = rng.integers(0, len(d), len(d)); bs.append(d["sum"].to_numpy()[ii].sum() / d["count"].to_numpy()[ii].sum())
            rows.append(dict(by=gname, group=str(gk), model=m, n=len(sub), dMSE=pt, lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5)))
P = pd.DataFrame(rows); P.to_csv(OUT / "d04_paired_mse_by_group.csv", index=False)
print(P[P.by != "pos"].pivot_table(index="model", columns=["by", "group"], values="dMSE").round(3).to_string())
print(P[P.by == "pos"].pivot_table(index="model", columns="group", values="dMSE").round(3).to_string())

# --- decision-relevant pool: neutral EW8 >= 3 ; and top-10 winner's curse per model
E["_ew"] = E["EW8"]
rel = E[E._ew >= 3.0]
print("relevant pool rows", len(rel), "share", len(rel) / len(E))
rows = []
for m in ["control", "structural", "ridge", "ppmin", "fixture_ppg", "ens_D4_stacked", "EW8", "MV8_lead", "d6"]:
    d = ((rel.actual - rel[m]) ** 2).groupby(rel.cl).agg(["sum", "count"]); dc = ((rel.actual - rel["control"]) ** 2).groupby(rel.cl).agg(["sum", "count"])
    bias = (rel[m] - rel.actual).groupby(rel.cl).agg(["sum", "count"])
    pt = np.sqrt(d["sum"].sum() / d["count"].sum()); bs = []; bsd = []; bsb = []
    for _ in range(500):
        ii = rng.integers(0, len(d), len(d)); bs.append(np.sqrt(d["sum"].to_numpy()[ii].sum() / d["count"].to_numpy()[ii].sum()))
        bsd.append((d["sum"].to_numpy()[ii].sum() - dc["sum"].to_numpy()[ii].sum()) / d["count"].to_numpy()[ii].sum()); bsb.append(bias["sum"].to_numpy()[ii].sum() / bias["count"].to_numpy()[ii].sum())
    # top-10 per (cl, lead, pos) by the model's own forecast
    tb = []
    for (c, l, p), g in E.groupby(["cl", "lead", "element_type"]):
        top = g.nlargest(10, m); tb.append((c, (top[m] - top.actual).sum(), len(top), (top.actual).sum()))
    tb = pd.DataFrame(tb, columns=["cl", "bias_sum", "n", "act_sum"]).groupby("cl").sum()
    bt = []
    for _ in range(500):
        ii = rng.integers(0, len(tb), len(tb)); bt.append(tb.bias_sum.to_numpy()[ii].sum() / tb.n.to_numpy()[ii].sum())
    rows.append(dict(model=m, pool_rmse=pt, pool_rmse_lo=np.percentile(bs, 2.5), pool_rmse_hi=np.percentile(bs, 97.5),
                     pool_dMSE_vs_control=np.mean(bsd), pool_dMSE_lo=np.percentile(bsd, 2.5), pool_dMSE_hi=np.percentile(bsd, 97.5),
                     pool_bias_f_minus_a=bias["sum"].sum() / bias["count"].sum(),
                     top10_bias_f_minus_a=tb.bias_sum.sum() / tb.n.sum(), top10_bias_lo=np.percentile(bt, 2.5), top10_bias_hi=np.percentile(bt, 97.5), top10_mean_actual=tb.act_sum.sum() / tb.n.sum()))
Rp = pd.DataFrame(rows); Rp.to_csv(OUT / "d04_relevant_pool_and_top10_bias.csv", index=False); print(Rp.round(3).to_string(index=False))

# --- staleness of the retrained models inside the 5-GW block (ridge vs structural paired error by weeks since last retrain)
F["since"] = (F["k"] - 3) % 5
rows = []
for s, g in F.groupby("since"):
    d = ((g.actual - g.ridge) ** 2 - (g.actual - g.structural) ** 2).groupby(g.cl).agg(["sum", "count"])
    d2 = ((g.actual - g.control) ** 2 - (g.actual - g.structural) ** 2).groupby(g.cl).agg(["sum", "count"])
    bs = []
    for _ in range(500):
        ii = rng.integers(0, len(d), len(d)); bs.append(d["sum"].to_numpy()[ii].sum() / d["count"].to_numpy()[ii].sum())
    rows.append(dict(weeks_since_retrain=s, n=len(g), dMSE_ridge_minus_structural=d["sum"].sum() / d["count"].sum(), lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5),
                     dMSE_control_minus_structural=d2["sum"].sum() / d2["count"].sum()))
pd.DataFrame(rows).to_csv(OUT / "d04_ridge_staleness.csv", index=False); print(pd.DataFrame(rows).round(4).to_string(index=False))
