"""Shared helpers for workstream F (read-only on data; writes only into the F folder / scratch)."""
from __future__ import annotations
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path.home() / "elite-fpl-staging-2/data"
SEASONS = ["2023-24", "2024-25", "2025-26"]

def load_forecasts():
    F = pd.read_parquet(ROOT / "processed/backtest/forecasts_all.parquet",
        columns=["player_id","season","k","t","lead","ensemble","structural","ridge","actual","price","element_type","c_xmins","c_p_start_fx","selected"])
    return F

def load_outcomes():
    rows = []
    for s in SEASONS:
        g = pd.read_csv(ROOT / f"raw/vaastav/{s}/merged_gw.csv", encoding="utf-8", on_bad_lines="skip", low_memory=False)
        g["GW"] = g["GW"].astype(int)
        a = g.groupby(["element","GW"]).agg(minutes=("minutes","sum"), pts=("total_points","sum"), nfx=("fixture","nunique"), value=("value","last")).reset_index().rename(columns={"element":"player_id","GW":"t"})
        a["season"] = s
        rows.append(a)
    return pd.concat(rows)

def ols_boot(df, x, y, cl, B=400, seed=0):
    """slope of y on x with intercept; cluster bootstrap over `cl` using cluster sufficient statistics."""
    g = df.assign(_xy=df[x]*df[y], _xx=df[x]**2).groupby(cl).agg(n=(x,"size"), sx=(x,"sum"), sy=(y,"sum"), sxy=("_xy","sum"), sxx=("_xx","sum"))
    A = g.values.astype(float)
    def sl(v):
        n,sx,sy,sxy,sxx = v
        d = sxx - sx*sx/n
        return (sxy - sx*sy/n)/d if d>0 else np.nan
    est = sl(A.sum(0))
    rng = np.random.default_rng(seed)
    bs = [sl(A[rng.integers(0,len(A),len(A))].sum(0)) for _ in range(B)]
    return est, np.nanpercentile(bs,2.5), np.nanpercentile(bs,97.5), len(A)

def boot_mean(vals, clusters, B=1000, seed=0):
    """cluster bootstrap CI for mean of vals (array) by cluster labels (array)."""
    vals = np.asarray(vals, float); clusters = np.asarray(clusters)
    u, inv = np.unique(clusters, return_inverse=True)
    s = np.bincount(inv, vals); n = np.bincount(inv)
    rng = np.random.default_rng(seed)
    est = s.sum()/n.sum()
    bs = []
    for _ in range(B):
        i = rng.integers(0, len(u), len(u))
        bs.append(s[i].sum()/n[i].sum())
    return est, np.percentile(bs,2.5), np.percentile(bs,97.5), len(u)
