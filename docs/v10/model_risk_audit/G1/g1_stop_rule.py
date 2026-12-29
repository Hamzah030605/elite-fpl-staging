#!/usr/bin/env python3
"""G1 part 2: plan-set analogue of the engine's decision (top-6 of a large candidate search), the 'indistinguishable / lean / clear' verdicts, the STOP rule, model_agreement null behaviour,
and the multiple-comparison / false-flag simulation for the review checks. Read-only; imports the data prep and bootstrap helpers from g1_calibration.py.

Plan analogue: from each origin gameweek (season, k) draw M random plans = s in {1,2,3} same-position swaps of regular starters (in-price <= out-price + 0.5), horizon 5 gameweeks, hits =
max(0, s-1) at 4 points each (one free transfer). Plan value (forecast) = sum over the five weeks of ensemble points of players in minus players out, minus 4*hits. The engine's pick is the plan with the best
forecast value among the M plans (a search of size M) and its alternatives are the next five, exactly the situation of the engine (pick vs its closest alternatives, all products of an optimiser's search).
Statistic: P = Phi(delta/(1.07 sd)) with sd from the engine-form variance (V_eng) over the symmetric difference of the two plans' players (shared players cancel), as in sufficiency.plan_difference.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import g1_calibration as G  # noqa: E402  (module-level data prep, ~6 s)

OUT = G.OUT
rng = np.random.default_rng(777)
H = 5
KEEP = 6
SMAX = 3  # largest number of swaps per plan (1 = no hits anywhere)


def plans_block(T, M, rng):
    pos, x0, pr = T["pos"], T["x0"], T["price"]
    fc = np.nansum(T["ensemble"][:, :H], axis=1)
    st = np.nansum(T["structural"][:, :H], axis=1)
    rd = np.nansum(T["ridge"][:, :H], axis=1)
    ac = np.nansum(T["actual"][:, :H], axis=1)
    ve = np.nansum(T["veng"][:, :H], axis=1)
    full = ~np.isnan(T["ensemble"][:, :H]).any(axis=1) & ~np.isnan(T["actual"][:, :H]).any(axis=1)
    reg = (x0 >= G.XMIN) & full
    ridx = {q: np.where(reg & (pos == q))[0] for q in (1, 2, 3, 4)}
    if min(len(v) for v in ridx.values()) < 5:
        return None
    S = rng.integers(1, 4, M) if SMAX > 1 else np.ones(M, dtype=int)
    P = np.array([0.1, 0.35, 0.4, 0.15])
    plans = []
    for m in range(M):
        s = S[m]
        outs, ins, used = [], [], set()
        qs = rng.choice([1, 2, 3, 4], size=s, p=P)
        ok = True
        for q in qs:
            pool = ridx[int(q)]
            o = int(rng.choice(pool))
            cand = pool[(pr[pool] <= pr[o] + 0.5) & (pool != o)]
            cand = [c for c in cand if c not in used and c != o]
            if o in used or not cand:
                ok = False
                break
            i = int(rng.choice(cand))
            used.update([o, i])
            outs.append(o)
            ins.append(i)
        if ok:
            plans.append((tuple(sorted(ins)), tuple(sorted(outs)), s))
    plans = list({(a, b): (a, b, s) for a, b, s in plans}.values())
    val = np.array([sum(fc[list(a)]) - sum(fc[list(b)]) - 4 * max(0, s - 1) for a, b, s in plans])
    order = np.argsort(-val)[:KEEP]
    top = [plans[j] for j in order]
    return top, fc, st, rd, ac, ve


def weights(plan, n):
    w = np.zeros(n)
    for i in plan[0]:
        w[i] += 1
    for o in plan[1]:
        w[o] -= 1
    return w


def build(M, n_dec_per_block=40):
    rows = []
    for bi, b in enumerate(G.blocks_order):
        T = G.tens[b]
        n = len(T["ids"])
        for d in range(n_dec_per_block):
            r = plans_block(T, M, rng)
            if r is None:
                continue
            top, fc, st, rd, ac, ve = r
            hits = [max(0, p[2] - 1) for p in top]
            W = [weights(p, n) for p in top]
            for j in range(1, len(top)):
                dw = W[0] - W[j]
                delta = float(dw @ fc) - 4 * (hits[0] - hits[j])
                sd = G.INFL * np.sqrt(float((dw ** 2) @ ve))
                real = float(dw @ ac) - 4 * (hits[0] - hits[j])
                rows.append({"block": bi, "dec": d, "rank": j + 1, "delta": delta, "sd": sd, "real": real, "d_struct": float(dw @ st) - 4 * (hits[0] - hits[j]), "d_ridge": float(dw @ rd) - 4 * (hits[0] - hits[j]),
                             "n_swaps_pick": top[0][2], "n_swaps_alt": top[j][2]})
    D = pd.DataFrame(rows)
    D["P"] = G.phi(D.delta / D.sd.where(D.sd > 0, np.inf))
    D["cat"] = np.where(D.P < G.INFL * 0 + 0.55, "indistinguishable", np.where(D.P < 0.65, "lean", "clear"))
    D["win"] = np.where(D.real > 0, 1.0, np.where(D.real == 0, 0.5, 0.0))
    D["did"] = D.block * 1000 + D.dec
    return D


def decision_table(D):
    """per decision: top-3 by |delta| (as sufficiency.assess), stop flag, realised advantage of the pick over the top-3"""
    out = []
    for did, g in D.groupby("did"):
        g = g.reindex(g.delta.abs().sort_values(ascending=False).index)
        top = g.iloc[:3]
        out.append({"did": did, "block": g.block.iloc[0], "stop": bool((top.cat == "indistinguishable").all()), "n_top3_clear": int((top.cat == "clear").sum()), "any_lean_or_clear": bool((top.cat != "indistinguishable").any()),
                    "adv_top1": top.real.iloc[0], "adv_mean3": top.real.mean(), "fc_mean3": top.delta.mean(), "win_top1": top.win.iloc[0], "min_P_top3": top.P.min(), "max_P_top3": top.P.max()})
    return pd.DataFrame(out)


def agg(df, key, cols, bl=G.BL):
    """block bootstrap CI of ratio of sums / means for each value of `key` (bool/str) using per-block sufficient statistics"""
    levels = sorted(df[key].unique())
    nb = len(G.blocks_order)
    S = np.zeros((nb, len(levels), len(cols) + 1))
    for li, lv in enumerate(levels):
        sub = df[df[key] == lv]
        a = sub.groupby("block")[cols].sum()
        c = sub.groupby("block").size()
        for b in a.index:
            S[b, li, 0] = c[b]
            S[b, li, 1:] = a.loc[b].to_numpy()
    res = []
    for ci, c in enumerate(cols, start=1):
        est, lo, hi, _ = G.boot_ratio(S, ci, 0)
        for li, lv in enumerate(levels):
            res.append({key: lv, "stat": c, "n": int(S[:, li, 0].sum()), "mean": est[li], "lo": lo[li], "hi": hi[li]})
    return pd.DataFrame(res)


def model_agreement_null(tau, rho, gaps, n_units=4, thr=0.05, B=200000, seed=3):
    """review.model_agreement: ok if wins>=n-1 and no losses; warn if wins>=losses; else fail. Unit diffs = g + e_u, e equicorrelated normal sd tau."""
    r = np.random.default_rng(seed)
    cov = tau ** 2 * (rho * np.ones((n_units, n_units)) + (1 - rho) * np.eye(n_units))
    L = np.linalg.cholesky(cov)
    out = []
    for g in gaps:
        d = g + r.standard_normal((B, n_units)) @ L.T
        wins, losses = (d > thr).sum(1), (d < -thr).sum(1)
        ok = (wins >= n_units - 1) & (losses == 0)
        warn = ~ok & (wins >= losses)
        fail = ~ok & ~warn
        out.append({"true_gap": g, "tau": tau, "rho": rho, "P_ok": ok.mean(), "P_warn": warn.mean(), "P_fail": fail.mean()})
    return pd.DataFrame(out)


if __name__ == "__main__":
    res = {}
    for M in (6, 30, 300):
        D = build(M, n_dec_per_block=40 if M < 300 else 25)
        D.to_pickle(Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/audit2/G1") / f"planset_M{M}.pkl")
        T = decision_table(D)
        print(f"\n=== search size M={M}: {D.did.nunique()} decisions, {len(D)} pick-vs-alternative rows ===")
        # (a) row-level: category -> realised win rate of the pick vs that alternative
        a = agg(D, "cat", ["win", "delta", "real", "P"])
        print(a.pivot(index="cat", columns="stat", values="mean").round(3).join(a.groupby("cat").n.first()))
        a_ci = a[a.stat == "win"][["cat", "n", "mean", "lo", "hi"]].round(3)
        print(a_ci.to_string(index=False))
        a_ci.assign(M=M, level="pick_vs_alternative_row").to_csv(OUT / f"planset_category_M{M}.csv", index=False)
        ratio = a[a.stat == "real"].set_index("cat")["mean"] / a[a.stat == "delta"].set_index("cat")["mean"]
        print("realised/forecast gap by category:", ratio.round(2).to_dict())
        # (b) stop rule
        T["stop"] = T.stop.astype(int)
        b = agg(T, "stop", ["win_top1", "adv_top1", "adv_mean3", "fc_mean3"])
        print("STOP rule (1 = all top-3 alternatives 'indistinguishable'):")
        print(b.pivot(index="stop", columns="stat", values="mean").round(3).join(b.groupby("stop").n.first()))
        print(b[b.stat.isin(["adv_top1", "adv_mean3", "win_top1"])].round(3).to_string(index=False))
        b.assign(M=M).to_csv(OUT / f"planset_stop_rule_M{M}.csv", index=False)
        T["any_nonindist"] = T.any_lean_or_clear.astype(int)
        res[M] = (D, T)
    # (model_agreement behaviour is analysed in g1_agreement_and_flags.py with the empirical unit structure; an earlier equicorrelated-noise null was discarded because structural and ridge deviations from the control are exactly anti-correlated)
    print("\nspread of forecast gaps among top-5 alternatives (M=30):", res[30][0].groupby("rank").delta.agg(["mean", "median"]).round(2).to_dict())
