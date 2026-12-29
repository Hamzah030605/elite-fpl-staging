"""(3) Compare current ensemble with structural-only, ridge-only, ppmin, fixture baselines, equal-weight ensembles and covariance-aware
(min-variance / Granger-Ramanathan) combinations. ALL weights are NESTED: re-estimated for every 5-GW test block from rows whose TARGET
gameweek precedes the block's first forecast gameweek (same rule as the production ridge). Evaluation sample = identical rows for every model."""
import numpy as np, pandas as pd, json, sys
from scipy.optimize import nnls
from scipy.stats import rankdata
from d_lib import *

F = load()
F["block"] = F["season_idx"] * 100 + (F["k"] - 3) // 5          # outer block id (same as nested.outer_blocks)
F["cutoff"] = F.groupby("block")["time"].transform("min")
PV8 = ["structural", "ridge", "ridge_plus", "hybrid", "ens_A1_global", "ens_D4_stacked", "ppmin", "fixture_ppg"]
PV4 = ["structural", "ridge", "ppmin", "fixture_ppg"]
MIN_TRAIN = 20000

def mv_w(E):
    M = E.T @ E / len(E)
    L = np.linalg.cholesky(M + 1e-9 * np.eye(len(M)))
    big = 1e3 * np.sqrt(np.trace(M))
    A = np.vstack([L.T, big * np.ones((1, M.shape[0]))]); b = np.r_[np.zeros(M.shape[0]), big]
    return nnls(A, b)[0]

def gr_w(X, y):
    return nnls(X, y)[0]

newcols = {n: np.full(len(F), np.nan) for n in ["MV8_lead", "MV4_lead", "MV8_poslead", "GR8_lead", "rollw", "EW8", "EW3"]}
F["EWU4"] = F[["structural", "ridge", "ens_A1_global", "ens_D4_stacked"]].mean(1); F["EW8"] = F[PV8].mean(1); F["EW3"] = F[["structural", "ridge", "ppmin"]].mean(1)
wlog = []
valid_blocks = []
for blk, cut in F.groupby("block")["cutoff"].first().items():
    te = F.index[F.block == blk]
    tr = F.index[F.target_time < cut]
    if len(tr) < MIN_TRAIN: continue
    valid_blocks.append(blk)
    Ftr, Fte = F.loc[tr], F.loc[te]
    for lead in range(5):
        a_tr = Ftr[Ftr.lead == lead]; a_te = Fte[Fte.lead == lead]
        if len(a_tr) < 3000 or len(a_te) == 0: continue
        for name, cols in [("MV8_lead", PV8), ("MV4_lead", PV4)]:
            w = mv_w(a_tr["actual"].to_numpy()[:, None] - a_tr[cols].to_numpy())
            newcols[name][a_te.index] = a_te[cols].to_numpy() @ w
            wlog.append(dict(block=blk, lead=lead, model=name, **dict(zip(cols, w))))
        w = gr_w(a_tr[PV8].to_numpy(), a_tr["actual"].to_numpy())
        newcols["GR8_lead"][a_te.index] = a_te[PV8].to_numpy() @ w
        wlog.append(dict(block=blk, lead=lead, model="GR8_lead", **dict(zip(PV8, w))))
        # structural-vs-ridge blend weight, nested
        s, r, a = a_tr["structural"].to_numpy(), a_tr["ridge"].to_numpy(), a_tr["actual"].to_numpy()
        wb = float(np.clip(((a - r) * (s - r)).sum() / ((s - r) ** 2).sum(), 0, 1))
        newcols["rollw"][a_te.index] = wb * a_te["structural"].to_numpy() + (1 - wb) * a_te["ridge"].to_numpy()
        wlog.append(dict(block=blk, lead=lead, model="rollw", structural=wb, ridge=1 - wb))
        for p in (1, 2, 3, 4):
            b_tr = a_tr[a_tr.element_type == p]; b_te = a_te[a_te.element_type == p]
            if len(b_tr) < 800 or len(b_te) == 0: continue
            w = mv_w(b_tr["actual"].to_numpy()[:, None] - b_tr[PV8].to_numpy())
            newcols["MV8_poslead"][b_te.index] = b_te[PV8].to_numpy() @ w
for n, v in newcols.items():
    if n not in ("EW8", "EW3"): F[n] = v
pd.DataFrame(wlog).to_csv(OUT / "d03_nested_weights_log.csv", index=False)
MODELS = ["control", "structural", "ridge", "ppmin", "fixture_ppg", "ppg", "ridge_plus", "hybrid", "ens_A1_global", "ens_D4_stacked", "ensemble_plus",
          "d6", "avg", "cons3", "EWU4", "EW3", "EW8", "rollw", "MV8_lead", "MV4_lead", "MV8_poslead", "GR8_lead"]
E = F.dropna(subset=["MV8_lead", "MV4_lead", "MV8_poslead", "GR8_lead", "rollw"]).reset_index(drop=True)
print("evaluation rows", len(E), "of", len(F), "test blocks", sorted(set(E.block)), "clusters", E.cl.nunique())
E.to_parquet(SCR / "E.parquet")
json.dump({"n_rows": int(len(E)), "n_clusters": int(E.cl.nunique()), "blocks": [int(b) for b in sorted(set(E.block))], "min_train_rows": MIN_TRAIN,
           "models": MODELS}, open(OUT / "d03_eval_sample.json", "w"), indent=1)

# ---- per-cluster sufficient statistics -------------------------------------------------------
clusters = sorted(E.cl.unique()); cidx = {c: i for i, c in enumerate(clusters)}
nC, nM = len(clusters), len(MODELS)
A = E["actual"].to_numpy(); Fm = E[MODELS].to_numpy(); err = A[:, None] - Fm
ci_arr = E.cl.map(cidx).to_numpy(); lead = E.lead.to_numpy()
# arrays [cluster, lead, model]
SE = np.zeros((nC, 5, nM)); AE = np.zeros((nC, 5, nM)); N = np.zeros((nC, 5))
SF = np.zeros((nC, 5, nM)); SFF = np.zeros((nC, 5, nM)); SFA = np.zeros((nC, 5, nM)); SA = np.zeros((nC, 5)); SAA = np.zeros((nC, 5))
for l in range(5):
    m = lead == l
    for c in range(nC):
        i = np.where(m & (ci_arr == c))[0]
        if len(i) == 0: continue
        e = err[i]; f = Fm[i]; a = A[i]
        N[c, l] = len(i); SE[c, l] = (e ** 2).sum(0); AE[c, l] = np.abs(e).sum(0)
        SF[c, l] = f.sum(0); SFF[c, l] = (f ** 2).sum(0); SFA[c, l] = (f * a[:, None]).sum(0); SA[c, l] = a.sum(); SAA[c, l] = (a ** 2).sum()
# rank metrics: group = (cluster, lead, pos[, band])
grp = E.groupby(["cl", "lead", "element_type"]).indices
SP = np.zeros((nC, 5, nM)); SPn = np.zeros((nC, 5)); T5 = np.zeros((nC, 5, nM)); T5n = np.zeros((nC, 5))
for (c, l, p), idx in grp.items():
    if len(idx) < 12: continue
    a = A[idx]; ra = rankdata(a)
    ci_ = cidx[c]
    for m in range(nM):
        f = Fm[idx, m]
        rf = rankdata(f)
        SP[ci_, l, m] += np.corrcoef(rf, ra)[0, 1] * len(idx)
        T5[ci_, l, m] += a[np.argsort(-f, kind="stable")[:5]].mean()
    SPn[ci_, l] += len(idx); T5n[ci_, l] += 1
CC = np.zeros((nC, 5, nM)); CN = np.zeros((nC, 5, nM)); CNt = np.zeros((nC, 5))   # pairwise concordant, comparable
grp2 = E.groupby(["cl", "lead", "element_type", "band"]).indices
for (c, l, p, bnd), idx in grp2.items():
    if len(idx) < 8: continue
    a = A[idx]; da = np.sign(a[:, None] - a[None, :]); iu = np.triu_indices(len(idx), 1)
    da = da[iu]; msk = da != 0
    if msk.sum() == 0: continue
    ci_ = cidx[c]
    for m in range(nM):
        f = Fm[idx, m]; df = np.sign(f[:, None] - f[None, :])[iu][msk]
        CC[ci_, l, m] += ((df == da[msk]).sum() + 0.5 * (df == 0).sum()); CN[ci_, l, m] += msk.sum()
np.savez_compressed(SCR / "suff.npz", SE=SE, AE=AE, N=N, SF=SF, SFF=SFF, SFA=SFA, SA=SA, SAA=SAA, SP=SP, SPn=SPn, T5=T5, T5n=T5n, CC=CC, CN=CN)

def metric(sel, leads, boot_idx=None):
    c = np.arange(nC) if boot_idx is None else boot_idx
    L = list(leads)
    n = N[np.ix_(c, L)].sum((0, 1))
    rmse = np.sqrt(SE[np.ix_(c, L)].sum((0, 1)) / n); mae = AE[np.ix_(c, L)].sum((0, 1)) / n
    sf = SF[np.ix_(c, L)].sum((0, 1)); sff = SFF[np.ix_(c, L)].sum((0, 1)); sfa = SFA[np.ix_(c, L)].sum((0, 1)); sa = SA[np.ix_(c, L)].sum()
    slope = (sfa - sf * sa / n) / (sff - sf ** 2 / n)
    sp = SP[np.ix_(c, L)].sum((0, 1)) / SPn[np.ix_(c, L)].sum()
    t5 = T5[np.ix_(c, L)].sum((0, 1)) / T5n[np.ix_(c, L)].sum()
    pw = CC[np.ix_(c, L)].sum((0, 1)) / CN[np.ix_(c, L)].sum((0, 1))
    return dict(RMSE=rmse, MAE=mae, slope=slope, spearman=sp, top5=t5, pairacc=pw)

rng = np.random.default_rng(11); B = 1000
boots = [rng.integers(0, nC, nC) for _ in range(B)]
ref = MODELS.index("control")
rows = []
for lname, leads in [("lead0", [0]), ("lead1-4", [1, 2, 3, 4]), ("all", [0, 1, 2, 3, 4])]:
    pt = metric(None, leads)
    bs = [metric(None, leads, b) for b in boots]
    for mi, m in enumerate(MODELS):
        row = dict(horizon=lname, model=m, n=int(N[:, leads].sum()))
        for k in pt:
            v = pt[k][mi]; arr = np.array([b[k][mi] for b in bs]); darr = np.array([b[k][mi] - b[k][ref] for b in bs])
            row[k] = v; row[k + "_lo"], row[k + "_hi"] = ci(arr)
            row["d_" + k] = v - pt[k][ref]; row["d_" + k + "_lo"], row["d_" + k + "_hi"] = ci(darr)
        rows.append(row)
R = pd.DataFrame(rows); R.to_csv(OUT / "d03_model_comparison.csv", index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
for h in ("lead0", "lead1-4", "all"):
    r = R[R.horizon == h]
    print(h)
    print(r[["model", "RMSE", "d_RMSE", "d_RMSE_lo", "d_RMSE_hi", "MAE", "slope", "spearman", "d_spearman", "d_spearman_lo", "d_spearman_hi", "pairacc", "d_pairacc", "d_pairacc_lo", "d_pairacc_hi", "top5", "d_top5", "d_top5_lo", "d_top5_hi"]].round(4).to_string(index=False))
