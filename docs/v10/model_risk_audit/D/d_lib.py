import numpy as np, pandas as pd
from pathlib import Path
ROOT = Path.home() / "elite-fpl-staging-2"
SCR = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/audit2/D")
OUT = ROOT / "docs/v10/model_risk_audit/D"
POS = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}

def load(need_cols=("ridge", "ppmin")):
    F = pd.read_parquet(SCR / "frame.parquet")
    F = F.dropna(subset=list(need_cols)).reset_index(drop=True)
    F["lead"] = F["lead"].astype(int)
    F["cl"] = F["season"] + "|" + F["t"].astype(str).str.zfill(2)      # gameweek cluster (season, target GW)
    F["control"] = F["ensemble"]; F["struct"] = F["structural"]
    F["d4"] = F["ens_D4_stacked"]; F["a1"] = F["ens_A1_global"]
    F["d6"] = np.where(F["lead"] == 0, F["ensemble_mkt"], F["ensemble"])   # D6 = control except lead 0 (odds blend, w=0.75)
    F["avg"] = 0.5 * (F["control"] + F["d4"]); F["cons3"] = (F["control"] + F["d4"] + F["ridge"]) / 3
    F["band"] = pd.cut(F["price"], [0, 4.55, 5.55, 7.45, 99], labels=["<=4.5", "4.6-5.5", "5.6-7.4", ">=7.5"]).astype(str)
    return F

def cluster_stats(F, cols, mask_series=None):
    """per cluster: n, sum of errors, sum of error outer products (errors = actual - forecast)."""
    E = (F["actual"].to_numpy()[:, None] - F[cols].to_numpy())
    cl = F["cl"].to_numpy()
    out = {}
    for c in np.unique(cl):
        i = np.where(cl == c)[0]
        e = E[i]
        out[c] = (len(i), e.sum(0), e.T @ e)
    return out

def corr_from_stats(stats, clusters):
    n = sum(stats[c][0] for c in clusters if c in stats)
    s1 = sum(stats[c][1] for c in clusters if c in stats)
    S = sum(stats[c][2] for c in clusters if c in stats)
    mu = s1 / n
    cov = S / n - np.outer(mu, mu)
    sd = np.sqrt(np.diag(cov))
    return cov, cov / np.outer(sd, sd), n

def neff_measures(cov, corr):
    m = corr.shape[0]
    lam = np.clip(np.linalg.eigvalsh(corr)[::-1], 1e-12, None)
    pr = lam.sum() ** 2 / (lam ** 2).sum()
    p = lam / lam.sum(); ent = float(np.exp(-(p * np.log(p)).sum()))
    rbar = (corr.sum() - m) / (m * (m - 1))
    kish = m / (1 + (m - 1) * rbar)
    # exact variance-ratio n_eff: mean single-model error variance / variance of the equal-weight mean error
    w = np.ones(m) / m
    vr = np.diag(cov).mean() / (w @ cov @ w)
    return dict(m=m, rbar=rbar, PR=pr, entropy_n=ent, kish=kish, varratio=vr, lam1_share=lam[0] / lam.sum())

def boot_clusters(clusters, B, seed=0):
    rng = np.random.default_rng(seed)
    clusters = np.array(clusters)
    for _ in range(B):
        yield rng.choice(clusters, size=len(clusters), replace=True)

def ci(a, q=(2.5, 97.5)):
    a = np.asarray(a); return np.nanpercentile(a, q[0]), np.nanpercentile(a, q[1])
