"""B1 section 2a: error metrics, calibration, rank metrics, pairwise accuracy among realistic alternatives, top-k, by model/lead/position.
All intervals: gameweek-block bootstrap (blocks = season|target GW), B=2000, common resampling weights across models (paired)."""
from __future__ import annotations
import sys, time, collections, warnings
import numpy as np, pandas as pd
from scipy.stats import rankdata, kendalltau
sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from b1_common import *
warnings.filterwarnings("ignore")

d = load()
blks = sorted(d.blk.unique()); bidx = {b: i for i, b in enumerate(blks)}; nb = len(blks)
W = boot_W(nb)
lines = []
def P(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); lines.append(s)
P(f"sample: {len(d):,} player-GW-lead rows with fixture & walk-forward ridge; {nb} target-GW blocks (3 seasons); realistic set (c_xmins>=45): {d.real.sum():,} rows")
P("n by lead:", d.groupby("lead").size().to_dict())

# ---------------------------------------------------------------- A. error / calibration (sufficient statistics per block)
def sums(sub, m):
    a = sub.actual.values; x = sub[m].values; e = x - a
    t = pd.DataFrame({"blk": sub.blk.values, "n": 1.0, "e": e, "ae": np.abs(e), "e2": e * e, "f": x, "a": a, "ff": x * x, "fa": x * a})
    g = t.groupby("blk").sum().reindex(blks, fill_value=0.0)
    return g[["n", "e", "ae", "e2", "f", "a", "ff", "fa"]].values
def stats(T):   # T (...,8)
    n, e, ae, e2, f, a, ff, fa = [T[..., i] for i in range(8)]
    slope = (n * fa - f * a) / (n * ff - f * f)
    return {"MAE": ae / n, "RMSE": np.sqrt(e2 / n), "bias": e / n, "slope": slope, "icpt": a / n - slope * f / n, "mf": f / n, "ma": a / n}

rows = []
for samp, mask in (("pool", np.ones(len(d), bool)), ("realistic", d.real.values)):
    ds = d[mask]
    for lead in range(5):
        dl = ds[ds.lead == lead]
        for pos in (0, 1, 2, 3, 4):
            dp = dl if pos == 0 else dl[dl.pos == pos]
            base = None
            S = {m: sums(dp, m) for m in MODELS + [f"bw{w:02d}" for w in range(11)]}
            Tc = S[CONTROL].sum(0); Tcb = W @ S[CONTROL]
            for m, Sm in S.items():
                if lead > 0 and m in ("ensemble_mkt", "structural_mkt", "ensemble_mkt_plus"):
                    continue  # market blend exists for the next GW only (t==k)
                T = Sm.sum(0); Tb = W @ Sm
                st, sb = stats(T), stats(Tb)
                dr = sb["RMSE"] - stats(Tcb)["RMSE"]; dm = sb["MAE"] - stats(Tcb)["MAE"]
                r = {"sample": samp, "lead": lead, "pos": pos, "model": m, "n": int(T[0])}
                for k in ("MAE", "RMSE", "bias", "slope", "icpt"):
                    r[k] = st[k]; r[k + "_lo"], r[k + "_hi"] = pct(sb[k])
                r["dRMSE_vs_ctrl"] = st["RMSE"] - stats(Tc)["RMSE"]; r["dRMSE_lo"], r["dRMSE_hi"] = pct(dr)
                r["dMAE_vs_ctrl"] = st["MAE"] - stats(Tc)["MAE"]; r["dMAE_lo"], r["dMAE_hi"] = pct(dm)
                rows.append(r)
A = pd.DataFrame(rows); A.to_csv(OUT / "s1_error_calibration.csv", index=False)
P("\n== A. error metrics (all positions, lead 0 = next GW; units: points per player-GW; 95% gameweek-block bootstrap)")
for samp in ("pool", "realistic"):
    sub = A[(A["sample"] == samp) & (A.lead == 0) & (A.pos == 0) & A.model.isin(MODELS)]
    P(f"-- sample={samp} lead 0, n={int(sub.n.iloc[0]):,}")
    for _, r in sub.iterrows():
        P(f"   {r.model:18s} RMSE {r.RMSE:.4f} [{r.RMSE_lo:.4f},{r.RMSE_hi:.4f}]  dRMSE vs control {r.dRMSE_vs_ctrl:+.4f} [{r.dRMSE_lo:+.4f},{r.dRMSE_hi:+.4f}]  MAE {r.MAE:.4f}  bias(f-a) {r.bias:+.3f}  slope(a on f) {r.slope:.3f} [{r.slope_lo:.3f},{r.slope_hi:.3f}]  icpt {r.icpt:+.3f}")

# ---------------------------------------------------------------- B/C/D. per-cell rank metrics, pairwise, top-k
M2 = [m for m in MODELS if m in d.columns] + [f"bw{w:02d}" for w in range(11)]
acc = collections.defaultdict(lambda: np.zeros((nb, 2)))
def add(key, blk, num, den): acc[key][bidx[blk]] += (num, den)
t0 = time.time()
GAPB = [0, 0.25, 0.5, 1.0, 2.0, 99]
for (season, k, lead), g in d.groupby(["season", "k", "lead"]):
    blk = f"{season}|{k + lead:02d}"
    for sample in ("pool", "real"):
        gs = g if sample == "pool" else g[g.real]
        for pos in (0, 1, 2, 3, 4):
            gp = gs if pos == 0 else gs[gs.pos == pos]
            n = len(gp)
            if n < 12: continue
            a = gp.actual.values; ra = rankdata(a); ra = ra - ra.mean(); da = np.sqrt((ra ** 2).sum())
            for m in M2:
                if lead > 0 and m in ("ensemble_mkt", "structural_mkt", "ensemble_mkt_plus"): continue
                x = gp[m].values; rf = rankdata(x); rf = rf - rf.mean()
                add((m, lead, pos, sample, "spearman"), blk, (rf * ra).sum() / (np.sqrt((rf ** 2).sum()) * da + 1e-12), 1)
                if sample == "real":
                    o = np.argsort(-x, kind="stable")
                    oa = np.sort(a)[::-1]
                    for kk in (1, 3, 5, 10):
                        if n < kk + 3 or (pos == 1 and kk > 5): continue
                        top = o[:kk]
                        add((m, lead, pos, sample, f"top{kk}_pts"), blk, a[top].mean(), 1)
                        add((m, lead, pos, sample, f"top{kk}_oracle_gap"), blk, oa[:kk].mean() - a[top].mean(), 1)
                        add((m, lead, pos, sample, f"top{kk}_prec"), blk, (a[top] >= oa[kk - 1]).mean(), 1)
    # pairwise among realistic alternatives: same position, price within 1.0m, both owned >=2%, both expected >=45 min
    gr = g[g.real & g.sel2]
    for pos in (0, 1, 2, 3, 4):
        gp = gr if pos == 0 else gr[gr.pos == pos]
        if pos == 0: continue
        n = len(gp)
        if n < 6: continue
        i, j = np.triu_indices(n, 1)
        pr = gp.price.values; mk = np.abs(pr[i] - pr[j]) <= 1.0
        i, j = i[mk], j[mk]
        if len(i) == 0: continue
        da = gp.actual.values[i] - gp.actual.values[j]
        for m in M2:
            if lead > 0 and m in ("ensemble_mkt", "structural_mkt", "ensemble_mkt_plus"): continue
            x = gp[m].values; df = x[i] - x[j]; sg = np.sign(df)
            win = np.where((da == 0) | (sg == 0), 0.5, ((sg * da) > 0).astype(float))
            gain = sg * da
            for pp in (pos, 5):   # 5 = all positions pooled
                add((m, lead, pp, "pair", "acc"), blk, win.sum(), len(win))
                add((m, lead, pp, "pair", "gain"), blk, gain.sum(), len(win))
            if m in (CONTROL, "structural", "ridge") and lead == 0:
                ad = np.abs(df)
                for lo, hi in zip(GAPB[:-1], GAPB[1:]):
                    sel = (ad >= lo) & (ad < hi)
                    add((m, lead, 5, "pair", f"acc_gap{lo}-{hi}"), blk, win[sel].sum(), sel.sum())
                    add((m, lead, 5, "pair", f"gain_gap{lo}-{hi}"), blk, gain[sel].sum(), sel.sum())
P(f"per-cell loop done in {time.time() - t0:.0f}s")

def ratio_stat(S, Wb=W):
    T = S.sum(0); Tb = Wb @ S
    return T[0] / T[1], Tb[:, 0] / Tb[:, 1], int(T[1])
res = []
for key, S in acc.items():
    m, lead, pos, samp, met = key
    v, vb, n = ratio_stat(S)
    res.append({"model": m, "lead": lead, "pos": pos, "sample": samp, "metric": met, "value": v, "lo": pct(vb)[0], "hi": pct(vb)[1], "n_units": n})
R = pd.DataFrame(res)
# paired diffs vs control
ctr = {}
for key, S in acc.items():
    if key[0] == CONTROL: ctr[key[1:]] = S
dd = []
for key, S in acc.items():
    m, lead, pos, samp, met = key
    if m == CONTROL or key[1:] not in ctr: continue
    T = S.sum(0); Tc = ctr[key[1:]].sum(0)
    Tb = W @ S; Tcb = W @ ctr[key[1:]]
    v = T[0] / T[1] - Tc[0] / Tc[1]; vb = Tb[:, 0] / Tb[:, 1] - Tcb[:, 0] / Tcb[:, 1]
    dd.append({"model": m, "lead": lead, "pos": pos, "sample": samp, "metric": met, "d_vs_ctrl": v, "d_lo": pct(vb)[0], "d_hi": pct(vb)[1]})
DD = pd.DataFrame(dd)
R = R.merge(DD, on=["model", "lead", "pos", "sample", "metric"], how="left")
R.to_csv(OUT / "s1_rank_pair_topk.csv", index=False)
np.save(SCR / "acc_keys.npy", np.array([str(k) for k in acc.keys()]))
import pickle; pickle.dump({"acc": dict(acc), "blks": blks}, open(SCR / "s1_acc.pkl", "wb"))

PN = {0: "all", 1: "GK", 2: "DEF", 3: "MID", 4: "FWD", 5: "all"}
def show(title, filt, models=("ensemble", "structural", "ridge", "ensemble_mkt", "hybrid", "ensemble_plus", "ppg", "last5"), nd=3, lead=0, pos=0):
    P(f"\n== {title} (lead {lead}, positions: {PN[pos]})")
    for met in filt:
        sub = R[(R.lead == lead) & (R.pos == pos) & (R.metric == met[0]) & (R["sample"] == met[1]) & R.model.isin(models)]
        P(f"  {met[0]} [{met[1]}], units n={int(sub.n_units.iloc[0]) if len(sub) else 0}")
        for m in models:
            r = sub[sub.model == m]
            if len(r) == 0: continue
            r = r.iloc[0]
            dtxt = "" if m == CONTROL or pd.isna(r.d_vs_ctrl) else f"  vs control {r.d_vs_ctrl:+.{nd}f} [{r.d_lo:+.{nd}f},{r.d_hi:+.{nd}f}]"
            P(f"    {m:16s} {r.value:.{nd}f} [{r.lo:.{nd}f},{r.hi:.{nd}f}]{dtxt}")
show("B. Spearman by GW (averaged over gameweeks)", [("spearman", "pool"), ("spearman", "real")])
show("C. Pairwise accuracy among realistic alternatives (same pos, price<=1.0m apart, both >=2% owned, both >=45 expected min)", [("acc", "pair"), ("gain", "pair")], pos=5, nd=4)
for kk in (1, 3, 5, 10):
    show(f"D. top-{kk} mean actual points (realistic set, per GW)", [(f"top{kk}_pts", "real"), (f"top{kk}_prec", "real")], pos=0, nd=3)
for pos in (1, 2, 3, 4):
    show(f"D2. by position: Spearman and top-3 points", [("spearman", "real"), ("top3_pts", "real")], pos=pos, models=("ensemble", "structural", "ridge", "ppg"))
    show(f"C2. by position: pairwise accuracy", [("acc", "pair")], pos=pos, models=("ensemble", "structural", "ridge", "ppg"), nd=4)
P("\n== C3. pairwise win rate of the control by forecast gap (lead 0), accuracy / mean points gained per pair")
for lo, hi in zip(GAPB[:-1], GAPB[1:]):
    a_ = R[(R.model == CONTROL) & (R.metric == f"acc_gap{lo}-{hi}") & (R.lead == 0) & (R.pos == 5)].iloc[0]
    g_ = R[(R.model == CONTROL) & (R.metric == f"gain_gap{lo}-{hi}") & (R.lead == 0) & (R.pos == 5)].iloc[0]
    P(f"   gap {lo}-{hi}: win {a_.value:.3f} [{a_.lo:.3f},{a_.hi:.3f}], gain/pair {g_.value:+.3f} [{g_.lo:+.3f},{g_.hi:+.3f}], pairs {int(a_.n_units):,}")
P("\n== horizon dependence of the control (realistic sample): Spearman / pairwise acc / top-3 pts by lead")
for lead in range(5):
    sp = R[(R.model == CONTROL) & (R.metric == "spearman") & (R.lead == lead) & (R.pos == 0) & (R["sample"] == "real")].iloc[0]
    pa = R[(R.model == CONTROL) & (R.metric == "acc") & (R.lead == lead) & (R.pos == 5)].iloc[0]
    t3 = R[(R.model == CONTROL) & (R.metric == "top3_pts") & (R.lead == lead) & (R.pos == 0)].iloc[0]
    rm = A[(A.model == CONTROL) & (A.lead == lead) & (A.pos == 0) & (A["sample"] == "pool")].iloc[0]
    P(f"   lead {lead}: RMSE {rm.RMSE:.3f}, Spearman {sp.value:.3f} [{sp.lo:.3f},{sp.hi:.3f}], pair-acc {pa.value:.4f} [{pa.lo:.4f},{pa.hi:.4f}], top3 pts {t3.value:.2f} [{t3.lo:.2f},{t3.hi:.2f}]")
(OUT / "s1_summary.txt").write_text("\n".join(lines))
