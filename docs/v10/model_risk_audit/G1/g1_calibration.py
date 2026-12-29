#!/usr/bin/env python3
"""G1 (section 11): calibration of the engine's decision-confidence statistics on the 3-season walk-forward archive.

Read-only. Synthetic *decision analogues* are built from data/processed/backtest/forecasts_all.parquet (control = ensemble = 0.5 structural + 0.5 ridge; origin k, target t=k+lead, strictly the
information available at the origin deadline). A "plan" is a squad change (s same-position swaps of regular starters, affordability proxy: total price in <= total price out + 0.5). The
plan value over horizon H gameweeks is the sum of forecast (or realised) points of the players swapped in minus those swapped out (they are starters, so each counts once); this is exactly what
engine.sufficiency.plan_difference computes for two plans that differ only in those players.

Statistic under test: P(recommendation better) = Phi(delta / (INFLATION * sd)), sd = sqrt(sum of per-player-week variances) -- engine variance (V_eng, fitted to the model's own xp_var shape in
the archived GW18 engines.parquet 'sd' column) and an empirical predictive variance (V_emp = E[(actual - forecast)^2 | position, forecast], fitted on 2023-25, applied everywhere).

Win = the plan the forecast favours scores more realised points (ties 1/2). Uncertainty: moving-block bootstrap over consecutive origin gameweeks (block length 5, within season), 1000 draws.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path.home() / "elite-fpl-staging-2"
OUT = ROOT / "docs/v10/model_risk_audit/G1"
rng = np.random.default_rng(20261229)
INFL = 1.07
H_MAX = 5
BL = 5
B = 1000
XMIN = 60  # minimum expected minutes at the origin for a player to enter a synthetic plan (regular starters); sensitivity runs lower it


def phi(x):
    from scipy.special import ndtr
    return ndtr(x)


# ---------------------------------------------------------------- data
F = pd.read_parquet(ROOT / "data/processed/backtest/forecasts_all.parquet")
F = F[["player_id", "season", "k", "t", "lead", "ensemble", "structural", "ridge", "c_xmins", "price", "element_type", "actual", "nfix"]].copy()
F = F[F.ensemble.notna() & F.ridge.notna()]

# --- variances
# engine variance shape from the archived GW18 run (players with >= 60 expected minutes, single fixture)
run = Path.home() / "elite-fpl-ledger/engine/GW18/20261229T161704Z-86991"
e = pd.read_parquet(run / "engines.parquet")
p = pd.read_parquet(run / "players.parquet")[["id", "element_type"]]
m = e.merge(p, left_on="player_id", right_on="id")
m = m[(m.xmins >= 60) & (m.nfix == 1)]
VENG = {pos: np.polyfit(g.control, g.sd ** 2, 1) for pos, g in m.groupby("element_type")}


def v_eng(f, pos, nfix):
    out = np.empty(len(f))
    for q in (1, 2, 3, 4):
        s = pos == q
        a, b = VENG[q]
        out[s] = np.maximum(1.0, b + a * f[s])
    return out * np.maximum(nfix, 1)


# empirical predictive variance: E[(a - f)^2 | pos, f] by quadratic fit on 2023-25 starters (c_xmins >= 45)
dev = F[(F.c_xmins >= 45)]
VEMP = {}
for q, g in dev.groupby("element_type"):
    r2 = (g.actual - g.ensemble) ** 2
    VEMP[q] = np.polyfit(g.ensemble, r2, 2)


def v_emp(f, pos, nfix):
    out = np.empty(len(f))
    for q in (1, 2, 3, 4):
        s = pos == q
        out[s] = np.maximum(1.0, np.polyval(VEMP[q], f[s]))
    return out * np.maximum(nfix, 1)


F["veng"] = v_eng(F.ensemble.to_numpy(), F.element_type.to_numpy(), F.nfix.fillna(1).to_numpy())
F["vemp"] = v_emp(F.ensemble.to_numpy(), F.element_type.to_numpy(), F.nfix.fillna(1).to_numpy())

# variance audit table (starters): engine sd vs empirical sd by forecast bin
va = F[(F.c_xmins >= 60) & (F.lead == 0)].copy()
va["fb"] = pd.cut(va.ensemble, [0, 2, 3, 4, 5, 6, 20])
tab = va.groupby("fb", observed=True).apply(lambda g: pd.Series({"n": len(g), "mean_forecast": g.ensemble.mean(), "mean_actual": g.actual.mean(), "bias": (g.actual - g.ensemble).mean(),
                                                               "sd_actual_minus_forecast": (g.actual - g.ensemble).std(), "sd_engine_model": math.sqrt(g.veng.mean()), "sd_empirical_fit": math.sqrt(g.vemp.mean())}))
tab["engine_sd_over_empirical"] = tab.sd_engine_model / tab.sd_actual_minus_forecast
tab.round(3).to_csv(OUT / "variance_audit.csv")
print("VARIANCE AUDIT (regular starters, lead 0)\n", tab.round(3))

# ---------------------------------------------------------------- horizon tensors per (season, k)
need = ["ensemble", "structural", "ridge", "actual", "veng", "vemp", "c_xmins", "price", "element_type"]
tens = {}
for (s, k), g in F.groupby(["season", "k"]):
    if k > 38 - (H_MAX - 1):
        continue
    ids = g[g.lead == 0].player_id.unique()
    arr = {c: np.full((len(ids), H_MAX), np.nan) for c in ("ensemble", "structural", "ridge", "actual", "veng", "vemp")}
    ix = {pid: i for i, pid in enumerate(ids)}
    gg = g[g.lead < H_MAX]
    r = gg.player_id.map(ix)
    ok = r.notna()
    r = r[ok].astype(int).to_numpy()
    ld = gg.lead[ok].to_numpy()
    for c in arr:
        arr[c][r, ld] = gg[c][ok].to_numpy()
    base = g[g.lead == 0].set_index("player_id").loc[ids]
    tens[(s, k)] = {"ids": ids, "x0": base.c_xmins.to_numpy(), "price": base.price.to_numpy(), "pos": base.element_type.to_numpy(), **arr}
blocks_order = sorted(tens)  # (season, k)
bidx = {b: i for i, b in enumerate(blocks_order)}
print("blocks", len(blocks_order))


def sample_plans(T, n, s, H, N=None, sel=False, rng=rng):
    """Return rows (one per decision): forecast gap (ensemble), struct/ridge gap, realised gap, engine-var sum, emp-var sum for plan = swap s out-players for s in-players.
    sel=True: for each out player choose the best-forecast of N feasible same-position candidates (the optimiser's selection effect), s=1 only."""
    pos, x0, pr = T["pos"], T["x0"], T["price"]
    cols = slice(0, H)
    fc, st, rd, ac, ve, vm = (np.nansum(T[c][:, cols], axis=1) for c in ("ensemble", "structural", "ridge", "actual", "veng", "vemp"))
    full = ~np.isnan(T["ensemble"][:, cols]).any(axis=1) & ~np.isnan(T["actual"][:, cols]).any(axis=1)
    reg = (x0 >= XMIN) & full
    out = []
    ridx = {q: np.where(reg & (pos == q))[0] for q in (1, 2, 3, 4)}
    for _ in range(n):
        if sel:
            q = int(rng.choice([1, 2, 3, 4], p=[0.1, 0.35, 0.4, 0.15]))
            pool = ridx[q]
            if len(pool) < 3:
                continue
            o = int(rng.choice(pool))
            cand = pool[(pool != o) & (pr[pool] <= pr[o] + 0.5)]
            if len(cand) < 2:
                continue
            cand = rng.choice(cand, size=min(N, len(cand)), replace=False)
            i = int(cand[np.argmax(fc[cand])])
            outs, ins = [o], [i]
        else:
            outs, ins = [], []
            used = set()
            for _j in range(s):
                q = int(rng.choice([1, 2, 3, 4], p=[0.1, 0.35, 0.4, 0.15]))
                pool = ridx[q]
                if len(pool) < 3:
                    break
                o = int(rng.choice(pool))
                cand = pool[(pool != o) & (pr[pool] <= pr[o] + 0.5)]
                cand = np.array([c for c in cand if c not in used and c != o])
                if len(cand) < 1 or o in used:
                    break
                i = int(rng.choice(cand))
                used.update([o, i])
                outs.append(o)
                ins.append(i)
            if len(outs) < s:
                continue
        a, b = np.array(ins), np.array(outs)
        out.append((fc[a].sum() - fc[b].sum(), st[a].sum() - st[b].sum(), rd[a].sum() - rd[b].sum(), ac[a].sum() - ac[b].sum(), ve[a].sum() + ve[b].sum(), vm[a].sum() + vm[b].sum()))
    return np.array(out).reshape(-1, 6)


def build(label, s, H, N=None, sel=False, n_per=250):
    rows = []
    for b in blocks_order:
        r = sample_plans(tens[b], n_per, s, H, N, sel)
        if len(r) == 0:
            continue
        d = pd.DataFrame(r, columns=["gap", "gap_struct", "gap_ridge", "real", "veng", "vemp"])
        d["block"] = bidx[b]
        d["season"] = b[0]
        rows.append(d)
    D = pd.concat(rows, ignore_index=True)
    # orient: A = the plan the forecast favours
    sg = np.sign(D.gap).replace(0, 1)
    for c in ("gap", "gap_struct", "gap_ridge", "real"):
        D[c] = D[c] * sg
    D["win"] = np.where(D.real > 0, 1.0, np.where(D.real == 0, 0.5, 0.0))
    D["P_eng"] = phi(D.gap / (INFL * np.sqrt(D.veng)))
    D["P_emp"] = phi(D.gap / (INFL * np.sqrt(D.vemp)))
    D["P_emp1"] = phi(D.gap / np.sqrt(D.vemp))
    D["agree"] = (np.sign(D.gap_struct) == 1) & (np.sign(D.gap_ridge) == 1)
    D["scenario"] = label
    return D


# ---------------------------------------------------------------- moving block bootstrap on per-block sufficient statistics
def block_stats(D, binvar, edges, cols):
    D = D.copy()
    D["bin"] = np.digitize(D[binvar], edges) - 1
    nb = len(blocks_order)
    nbin = len(edges) - 1
    S = np.zeros((nb, nbin, len(cols) + 1))
    g = D.groupby(["block", "bin"])
    agg = g[cols].sum()
    cnt = g.size()
    for (b, k), row in agg.iterrows():
        if 0 <= k < nbin:
            S[b, k, 0] = cnt[(b, k)]
            S[b, k, 1:] = row.to_numpy()
    return S


def windows(S):
    """moving windows of BL consecutive blocks within a season"""
    seasons = np.array([b[0] for b in blocks_order])
    starts = [i for i in range(len(blocks_order) - BL + 1) if seasons[i] == seasons[i + BL - 1]]
    W = np.stack([S[i:i + BL].sum(0) for i in starts])
    return W


def boot_ratio(S, num_i, den_i, B=B, seed=1):
    W = windows(S)
    r = np.random.default_rng(seed)
    nb = len(blocks_order) // BL
    est = S[:, :, num_i].sum(0) / np.maximum(S[:, :, den_i].sum(0), 1e-12)
    draws = np.empty((B, S.shape[1]))
    for j in range(B):
        sel = r.integers(0, len(W), nb)
        t = W[sel].sum(0)
        draws[j] = t[:, num_i] / np.maximum(t[:, den_i], 1e-12)
    return est, np.percentile(draws, 2.5, 0), np.percentile(draws, 97.5, 0), draws


GAP_EDGES = np.array([0, 0.25, 0.5, 1.0, 1.5, 2.5, 4.0, 1e9])
P_EDGES = np.array([0.5, 0.52, 0.55, 0.60, 0.65, 0.70, 0.80, 1.01])


def tables(D, tag):
    res = []
    cols = ["win", "gap", "real", "P_eng", "P_emp", "P_emp1"]
    for var, edges in (("gap", GAP_EDGES), ("P_eng", P_EDGES), ("P_emp", P_EDGES)):
        S = block_stats(D, var, edges, cols)  # stat idx: 0 n, 1 win, 2 gap, 3 real, 4 P_eng, 5 P_emp, 6 P_emp1
        wr, wlo, whi, _ = boot_ratio(S, 1, 0)
        rr, rlo, rhi, _ = boot_ratio(S, 3, 2)
        pe = S[:, :, 4].sum(0) / np.maximum(S[:, :, 0].sum(0), 1)
        pm = S[:, :, 5].sum(0) / np.maximum(S[:, :, 0].sum(0), 1)
        for i in range(len(edges) - 1):
            n = int(S[:, i, 0].sum())
            if n == 0:
                continue
            res.append({"scenario": tag, "binned_by": var, "bin": f"{edges[i]:g}-{edges[i + 1]:g}", "n": n, "mean_gap": S[:, i, 2].sum() / n, "mean_P_engine": pe[i], "mean_P_empvar": pm[i], "win_rate": wr[i], "win_lo": wlo[i], "win_hi": whi[i],
                        "realised_per_forecast_pt": rr[i], "ratio_lo": rlo[i], "ratio_hi": rhi[i], "mean_realised_gap": S[:, i, 3].sum() / n})
    return pd.DataFrame(res)


def overall(D, tag):
    S = block_stats(D, "gap", np.array([0, 1e9]), ["win", "gap", "real", "P_eng", "P_emp"])
    wr = boot_ratio(S, 1, 0)
    rr = boot_ratio(S, 3, 2)
    return {"scenario": tag, "n": int(S[:, 0, 0].sum()), "win_rate": wr[0][0], "win_lo": wr[1][0], "win_hi": wr[2][0], "mean_P_engine": S[:, 0, 4].sum() / S[:, 0, 0].sum(), "mean_P_emp": S[:, 0, 5].sum() / S[:, 0, 0].sum(),
            "mean_gap": S[:, 0, 2].sum() / S[:, 0, 0].sum(), "mean_realised": S[:, 0, 3].sum() / S[:, 0, 0].sum(), "realisation_ratio": rr[0][0], "ratio_lo": rr[1][0], "ratio_hi": rr[2][0]}


if __name__ == "__main__":
    allt, ov = [], []
    scen = []
    for H in (1, 5):
        for s in (1, 2, 3):
            scen.append((f"random swaps s={s} H={H}", dict(s=s, H=H)))
        for N in (5, 20, 100):
            scen.append((f"best-of-{N} selected swap s=1 H={H}", dict(s=1, H=H, N=N, sel=True)))
    Ds = {}
    for label, kw in scen:
        D = build(label, **kw)
        Ds[label] = D
        allt.append(tables(D, label))
        ov.append(overall(D, label))
        print(label, len(D), flush=True)
    T = pd.concat(allt, ignore_index=True)
    T.round(4).to_csv(OUT / "reliability_tables.csv", index=False)
    O = pd.DataFrame(ov)
    O.round(4).to_csv(OUT / "overall_by_scenario.csv", index=False)
    pd.to_pickle(Ds, Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/audit2/G1/Ds.pkl"))
    print(O.round(3).to_string())
