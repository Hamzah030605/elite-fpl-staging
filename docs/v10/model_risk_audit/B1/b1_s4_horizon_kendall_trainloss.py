"""B1 section 2d: (i) rank agreement between RMSE ordering and decision ordering AT EACH HORIZON (lead 0..4); (ii) Kendall tau by GW and position;
(iii) a single pre-specified decision-population training experiment (ridge trained only on the population the decisions are drawn from), walk-forward,
nothing tuned: does matching the training population to the decision population change decision metrics? Gameweek-block bootstrap, B=2000."""
from __future__ import annotations
import sys, warnings, pickle, time
import numpy as np, pandas as pd
from scipy.stats import rankdata, kendalltau
sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from b1_common import *
warnings.filterwarnings("ignore")
lines = []
def P(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); lines.append(s)
d = load()
acc = pickle.load(open(SCR / "s1_acc.pkl", "rb")); blks = acc["blks"]; bidx = {b: i for i, b in enumerate(blks)}; nb = len(blks)
W = boot_W(nb, seed=51)
def pct_(v): return pct(v)
# ---------------------------------------------------------------- (i) per-horizon rank agreement
def rmse_sums(df, m):
    e = df[m].values - df.actual.values
    t = pd.DataFrame({"blk": df.blk.values, "n": 1.0, "e2": e * e}).groupby("blk").sum().reindex(blks, fill_value=0.0)
    return t[["n", "e2"]].values
def spearman_rows(X, Y):
    rx = np.apply_along_axis(rankdata, 1, X); ry = np.apply_along_axis(rankdata, 1, Y)
    rx -= rx.mean(1, keepdims=True); ry -= ry.mean(1, keepdims=True)
    return (rx * ry).sum(1) / np.sqrt((rx ** 2).sum(1) * (ry ** 2).sum(1))
def vals(S):
    Tt = S.sum(0); Tb = W @ S; return np.concatenate([[Tt[0] / Tt[1]], Tb[:, 0] / Tb[:, 1]])
eng6 = ["ensemble", "structural", "ridge", "hybrid", "ridge_plus", "ensemble_plus"]; eng8 = eng6 + ["ppg", "last5"]
P("== (i) Rank agreement by horizon: Spearman across models between (low) RMSE on the realistic set at that lead and (high) decision-metric; 95% block CI")
rows = []
for lead in range(5):
    dl = d[(d.lead == lead) & d.real]
    for setname, ms in (("6 engines", eng6), ("8 incl. naive", eng8)):
        L = np.array([np.sqrt(vals(rmse_sums(dl, m).copy()[:, ::-1])) if False else None for m in ms]) if False else None
        Ls = []
        for m in ms:
            S = rmse_sums(dl, m); Tt = S.sum(0); Tb = W @ S
            Ls.append(np.concatenate([[np.sqrt(Tt[1] / Tt[0])], np.sqrt(Tb[:, 1] / Tb[:, 0])]))
        Ls = np.array(Ls).T
        for dn, key in (("pair acc", lambda m: (m, lead, 5, "pair", "acc")), ("top3 pts", lambda m: (m, lead, 0, "real", "top3_pts")), ("spearman", lambda m: (m, lead, 0, "real", "spearman")), ("top5 pts", lambda m: (m, lead, 0, "real", "top5_pts"))):
            Ds = np.array([vals(acc["acc"][key(m)]) for m in ms]).T
            rho = spearman_rows(-Ls, Ds)
            rows.append({"lead": lead, "models": setname, "decision": dn, "rho": rho[0], "lo": pct(rho[1:])[0], "hi": pct(rho[1:])[1]})
RA = pd.DataFrame(rows); RA.to_csv(OUT / "s4_rank_agreement_by_lead.csv", index=False)
for _, r in RA.iterrows():
    P(f"   lead {r.lead} {r.models:14s} RMSE-order vs {r.decision:9s}: rho {r.rho:+.2f} [{r.lo:+.2f},{r.hi:+.2f}]")

# ---------------------------------------------------------------- (ii) Kendall tau by GW, by position (lead 0)
P("\n== (ii) Kendall tau-b by gameweek (lead 0), averaged over gameweeks; realistic set, by position")
res = {}
t0 = time.time()
mods = ["ensemble", "structural", "ridge", "ensemble_mkt", "hybrid", "ppg", "last5"]
accK = {}
for (season, k), g in d[(d.lead == 0) & d.real].groupby(["season", "k"]):
    b = bidx[f"{season}|{k:02d}"]
    for pos in (0, 1, 2, 3, 4):
        gp = g if pos == 0 else g[g.pos == pos]
        if len(gp) < 12: continue
        for m in mods:
            tau = kendalltau(gp[m].values, gp.actual.values).statistic
            accK.setdefault((m, pos), np.zeros((nb, 2)))[b] += (tau, 1)
P(f"   kendall loop {time.time() - t0:.0f}s")
PN = {0: "all", 1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}
KR = []
for pos in (0, 1, 2, 3, 4):
    out = []
    Sc = accK[("ensemble", pos)]
    for m in mods:
        S = accK[(m, pos)]; v = vals(S); dS = vals(S) - vals(Sc)
        KR.append({"pos": PN[pos], "model": m, "tau": v[0], "lo": pct(v[1:])[0], "hi": pct(v[1:])[1], "d_vs_ctrl": dS[0], "dlo": pct(dS[1:])[0], "dhi": pct(dS[1:])[1]})
        out.append(f"{m}: {v[0]:.3f}" + ("" if m == "ensemble" else f" ({dS[0]:+.3f} [{pct(dS[1:])[0]:+.3f},{pct(dS[1:])[1]:+.3f}])"))
    P(f"   {PN[pos]:3s} (GW cells n={int(Sc[:,1].sum())}): " + " | ".join(out))
pd.DataFrame(KR).to_csv(OUT / "s4_kendall.csv", index=False)

# ---------------------------------------------------------------- (iii) decision-population training experiment
P("\n== (iii) PRE-SPECIFIED experiment: ridge trained only on the decision population (walk-forward, same blocks/alpha/features as the production recipe; nothing tuned)")
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
RF = ["f_last5_pts", "f_last5_min", "f_last3_min", "f_last5_xgi", "f_last5_bonus", "f_season_ppm", "f_season_min", "f_ppg_shrunk", "price", "nfix"]
full = pd.read_parquet(ROOT / "data/processed/backtest/forecasts_all.parquet")
full["season_idx"] = full.season.map({s: i for i, s in enumerate(sorted(full.season.unique()))})
full["target_time"] = full.season_idx * 100 + full.t
full["blkc"] = (full.k - 3) // 5
VARS = {"ridge_replica": lambda tr: np.ones(len(tr), bool),
        "ridge_realpop": lambda tr: ((tr.c_xmins >= 45) & (tr.nfix >= 1)).values,
        "ridge_owned2": lambda tr: ((tr.c_xmins >= 45) & (tr.nfix >= 1) & (tr.selected >= 2.0)).values}
for v in VARS: full[v] = np.nan
for (s_idx, b0), g in full.groupby(["season_idx", "blkc"]):
    cutoff = s_idx * 100 + g.k.min(); train = full[full.target_time < cutoff]
    if len(train) < 5000: continue
    for v, f in VARS.items():
        tr = train[f(train)]
        if len(tr) < 3000: continue
        mdl = make_pipeline(StandardScaler(), Ridge(alpha=10.0)).fit(tr[RF].fillna(0), tr.actual)
        full.loc[g.index, v] = mdl.predict(g[RF].fillna(0))
chk = full.loc[d.index, ["ridge", "ridge_replica"]].dropna()
P(f"   replica check: max |ridge - ridge_replica| = {np.abs(chk.ridge - chk.ridge_replica).max():.2e} over {len(chk):,} rows")
for v in VARS:
    d[v] = full.loc[d.index, v]; d["ens_" + v] = 0.5 * d.structural + 0.5 * d[v]
dd = d.dropna(subset=list(VARS)).copy()
newm = ["ridge_replica", "ridge_realpop", "ridge_owned2", "ens_ridge_replica", "ens_ridge_realpop", "ens_ridge_owned2"]
accx = {}
def addx(key, b, n, dn): accx.setdefault(key, np.zeros((nb, 2)))[b] += (n, dn)
for (season, k, lead), g in dd[dd.real].groupby(["season", "k", "lead"]):
    b = bidx[f"{season}|{k + lead:02d}"]
    for m in ["ensemble", "ridge", *newm]:
        e = g[m].values - g.actual.values
        addx((m, lead, "rmse2"), b, (e * e).sum(), len(e))
        o = np.argsort(-g[m].values, kind="stable"); a = g.actual.values
        for kk in (3, 5): addx((m, lead, f"top{kk}"), b, a[o[:kk]].mean(), 1)
    gr = g[g.sel2]
    for pos in (1, 2, 3, 4):
        gp = gr[gr.pos == pos]; n = len(gp)
        if n < 6: continue
        i, j = np.triu_indices(n, 1); pr = gp.price.values; mk = np.abs(pr[i] - pr[j]) <= 1.0; i, j = i[mk], j[mk]
        if not len(i): continue
        da = gp.actual.values[i] - gp.actual.values[j]
        for m in ["ensemble", "ridge", *newm]:
            x = gp[m].values; sg = np.sign(x[i] - x[j]); win = np.where((da == 0) | (sg == 0), 0.5, ((sg * da) > 0).astype(float))
            addx((m, lead, "pair"), b, win.sum(), len(win))
def v_(key):
    S = accx[key]; Tt = S.sum(0); Tb = W @ S
    return Tt[0] / Tt[1], Tb[:, 0] / Tb[:, 1]
P(f"   sample: realistic rows with all variants available (n={int(dd.real.sum()):,}); 'ensemble' = production control; ens_X = 0.5*structural+0.5*X")
for lead in (0, 2, 4):
    for met in ("rmse2", "pair", "top3", "top5"):
        base_v, base_b = v_(("ensemble", lead, met))
        out = []
        for m in ["ridge", "ridge_replica", "ridge_realpop", "ridge_owned2", "ens_ridge_realpop", "ens_ridge_owned2"]:
            vv, vb = v_((m, lead, met))
            if met == "rmse2": vv, vb = np.sqrt(vv), np.sqrt(vb); bv, bb = np.sqrt(base_v), np.sqrt(base_b)
            else: bv, bb = base_v, base_b
            out.append(f"{m}: {vv:.4f} ({vv - bv:+.4f} [{pct(vb - bb)[0]:+.4f},{pct(vb - bb)[1]:+.4f}])")
        P(f"   lead {lead} {'RMSE' if met=='rmse2' else met:5s} control={bv:.4f} | " + " | ".join(out))
(OUT / "s4_summary.txt").write_text("\n".join(lines))
