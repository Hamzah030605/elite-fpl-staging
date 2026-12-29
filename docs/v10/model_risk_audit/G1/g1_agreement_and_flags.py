#!/usr/bin/env python3
"""G1 part 3: (1) curse / minutes-regime sensitivity of the calibration; (2) cross-sectional slope of realised on forecast; (3) does model agreement add information beyond the gap;
(4) behaviour of model_agreement ('ok' rate vs gap); (5) fixed-threshold warn rates (simpler_alternative / value_of_waiting <1.0, single_player_dependence <0.3);
(6) season-by-season win rate by forecast gap incl. the 2025-26 hold-out and the pair-level replication of the sufficiency table; (7) multiplicity: Holm and Benjamini-Hochberg across all
reliability-bin tests. Read-only."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import g1_calibration as G  # noqa: E402
import g1_stop_rule as SR  # noqa: E402

OUT = G.OUT
SCR = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/audit2/G1")
rng = np.random.default_rng(99)


def holm(p):
    p = np.asarray(p)
    o = np.argsort(p)
    m = len(p)
    adj = np.empty(m)
    run = 0
    for r, i in enumerate(o):
        run = max(run, (m - r) * p[i])
        adj[i] = min(1, run)
    return adj


def bh(p):
    p = np.asarray(p)
    m = len(p)
    o = np.argsort(p)[::-1]
    adj = np.empty(m)
    prev = 1
    for r, i in enumerate(o):
        k = m - r
        prev = min(prev, p[i] * m / k)
        adj[i] = prev
    return adj


if __name__ == "__main__":
    # (1) minutes-regime sensitivity -------------------------------------------------------
    rows = []
    for xmin in (60, 45, 25):
        G.XMIN = xmin
        for label, kw in ((f"random s=1 H=5 xmin>={xmin}", dict(s=1, H=5)), (f"best-of-20 s=1 H=5 xmin>={xmin}", dict(s=1, H=5, N=20, sel=True)), (f"best-of-100 s=1 H=5 xmin>={xmin}", dict(s=1, H=5, N=100, sel=True)),
                          (f"best-of-100 s=1 H=1 xmin>={xmin}", dict(s=1, H=1, N=100, sel=True))):
            D = G.build(label, **kw)
            rows.append(G.overall(D, label))
    G.XMIN = 60
    sens = pd.DataFrame(rows)
    sens.round(4).to_csv(OUT / "minutes_regime_sensitivity.csv", index=False)
    print("(1) minutes-regime sensitivity\n", sens[["scenario", "n", "win_rate", "win_lo", "win_hi", "mean_P_engine", "mean_gap", "mean_realised", "realisation_ratio", "ratio_lo", "ratio_hi"]].round(3).to_string(index=False))

    # (2) cross-sectional slope of actual on forecast (regular starters, lead 0 and 5-wk sums) -------------------
    F = G.F
    reg = F[(F.c_xmins >= 60) & (F.lead == 0)]
    b1 = np.polyfit(reg.ensemble, reg.actual, 1)
    print("\n(2) slope of actual on ensemble forecast, regular starters lead 0: ", b1.round(3), "n", len(reg))
    for q, g in reg.groupby("element_type"):
        print("  pos", q, np.polyfit(g.ensemble, g.actual, 1).round(3), len(g))
    for s, g in reg.groupby("season"):
        print("  season", s, np.polyfit(g.ensemble, g.actual, 1).round(3), len(g))

    # (3,4) agreement: plan-set analogue M=30 pairs; LPM with gap-bin fixed effects, block bootstrap -----------------
    D = pd.read_pickle(SCR / "planset_M30.pkl")
    D["agree"] = (D.d_struct > 0.05) & (D.d_ridge > 0.05)
    D["gbin"] = pd.cut(D.delta, [-1e9, 0.5, 1, 2, 3, 4.5, 7, 1e9], labels=False)
    # ok-rate by gap
    okrate = D.groupby("gbin").agg(n=("agree", "size"), mean_gap=("delta", "mean"), p_all_units_support=("agree", "mean"), win=("win", "mean")).round(3)
    print("\n(4) model_agreement analogue: P(structural AND ridge both favour the pick) by control gap (plan-set M=30)\n", okrate)
    okrate.to_csv(OUT / "model_agreement_ok_rate_by_gap.csv")
    # within-bin win difference agree - disagree, pooled across bins with bin weights, bootstrap over blocks
    nb = len(G.blocks_order)
    def pooled(Dsub):
        diffs, w = [], []
        for b, g in Dsub.groupby("gbin"):
            a, d = g[g.agree], g[~g.agree]
            if len(a) > 20 and len(d) > 20:
                diffs.append(a.win.mean() - d.win.mean())
                w.append(min(len(a), len(d)))
        return np.average(diffs, weights=w) if diffs else np.nan
    est = pooled(D)
    starts = [i for i in range(nb - G.BL + 1) if G.blocks_order[i][0] == G.blocks_order[i + G.BL - 1][0]]
    byb = {b: g for b, g in D.groupby("block")}
    bs = []
    for _ in range(300):
        sel = rng.integers(0, len(starts), nb // G.BL)
        parts = [pd.concat([byb[j] for j in range(starts[s_], starts[s_] + G.BL) if j in byb]) for s_ in sel]
        bs.append(pooled(pd.concat(parts)))
    print("  agreement effect on win rate within gap bins (agree - disagree), pooled: %.3f [%.3f, %.3f]" % (est, np.nanpercentile(bs, 2.5), np.nanpercentile(bs, 97.5)))
    pd.DataFrame([{"effect_agree_minus_disagree": est, "lo": np.nanpercentile(bs, 2.5), "hi": np.nanpercentile(bs, 97.5)}]).to_csv(OUT / "agreement_effect.csv", index=False)

    # (5) fixed-threshold warn rates in the plan-set analogue (M=30 and M=300): gap of pick over strongest alternative (rank-2 by forecast value)
    for M in (30, 300):
        DD = pd.read_pickle(SCR / f"planset_M{M}.pkl")
        top = DD[DD["rank"] == 2]
        print(f"\n(5) M={M}: strongest alternative (2nd best plan) within 1.0 / 0.3 forecast points of the pick: {np.mean(top.delta < 1.0):.1%} / {np.mean(top.delta < 0.3):.1%}; median sd of the difference {top.sd.median():.1f}; "
              f"P at delta=1.0 with that sd = {G.phi(1.0 / top.sd.median()):.3f}, at 0.3 = {G.phi(0.3 / top.sd.median()):.3f}")

    # (6) season-by-season win rate by forecast gap, single-player pairs and 5-week swaps -------------------------
    Ds = pd.read_pickle(SCR / "Ds.pkl")
    out = []
    for sc in ("random swaps s=1 H=1", "random swaps s=1 H=5", "random swaps s=2 H=5", "best-of-20 selected swap s=1 H=5"):
        D0 = Ds[sc]
        D0 = D0.assign(season=[G.blocks_order[b][0] for b in D0.block])
        for s, g in D0.groupby("season"):
            for lo, hi in ((0, 0.5), (0.5, 1.0), (1.0, 2.5), (2.5, 1e9)):
                x = g[(g.gap >= lo) & (g.gap < hi)]
                if len(x) > 30:
                    out.append({"scenario": sc, "season": s, "gap_bin": f"{lo:g}-{hi:g}", "n": len(x), "win": x.win.mean(), "mean_P_eng": x.P_eng.mean(), "ratio": x.real.sum() / x.gap.sum()})
    SS = pd.DataFrame(out)
    SS.round(3).to_csv(OUT / "season_by_season.csv", index=False)
    print("\n(6) season-by-season (win rate / engine P / realised per forecast point)")
    print(SS.pivot_table(index=["scenario", "gap_bin"], columns="season", values="win").round(3).to_string())

    # pair-level replication of the sufficiency table (single players, same position, same GW, both >=45 expected minutes, lead 0, single fixture)
    P = F[(F.lead == 0) & (F.nfix == 1) & (F.c_xmins >= 45)].copy()
    recs = []
    for (s, k, q), g in P.groupby(["season", "k", "element_type"]):
        if len(g) < 4:
            continue
        a = g.ensemble.to_numpy()
        act = g.actual.to_numpy()
        n = len(g)
        idx = rng.integers(0, n, (min(600, n * 5), 2))
        idx = idx[idx[:, 0] != idx[:, 1]]
        ga = a[idx[:, 0]] - a[idx[:, 1]]
        ra = act[idx[:, 0]] - act[idx[:, 1]]
        sg = np.sign(ga)
        keep = sg != 0
        recs.append(pd.DataFrame({"block": G.bidx.get((s, k), -1), "season": s, "gap": np.abs(ga[keep]), "real": (ra * sg)[keep]}))
    PR = pd.concat(recs)
    PR = PR[PR.block >= 0]
    PR["win"] = np.where(PR.real > 0, 1.0, np.where(PR.real == 0, 0.5, 0.0))
    edges = np.array([0, 0.25, 0.5, 1.0, 1.5, 2.5, 1e9])
    S = G.block_stats(PR, "gap", edges, ["win", "gap", "real"])
    wr, lo, hi, _ = G.boot_ratio(S, 1, 0)
    rr, rlo, rhi, _ = G.boot_ratio(S, 3, 2)
    tab = pd.DataFrame({"gap_bin": [f"{edges[i]:g}-{edges[i + 1]:g}" for i in range(len(edges) - 1)], "n": S[:, :, 0].sum(0).astype(int), "win_rate": wr, "lo": lo, "hi": hi, "realised_per_forecast_pt": rr, "ratio_lo": rlo, "ratio_hi": rhi})
    tab.round(3).to_csv(OUT / "pair_level_replication.csv", index=False)
    print("\npair-level replication (stated in sufficiency.py: 52.0 / 56.1 / 59.2 / 64.0 / -- / 74.5 for <0.25, .25-.5, .5-1, 1-1.5, , >2.5)\n", tab.round(3).to_string(index=False))
    for s, g in PR.groupby("season"):
        g = g.assign(b=pd.cut(g.gap, edges))
        print(s, g.groupby("b", observed=True).win.mean().round(3).tolist())

    # (7) multiplicity across all reliability-bin tests -------------------------------------------------------------
    T = pd.read_csv(OUT / "reliability_tables.csv")
    T = T[(T.binned_by == "P_eng") & (T.n >= 200)].copy()
    T["se"] = (T.win_hi - T.win_lo) / 3.92
    T["z"] = (T.win_rate - T.mean_P_engine) / T.se
    from scipy.stats import norm
    T["p"] = 2 * (1 - norm.cdf(np.abs(T.z)))
    T["p_holm"] = holm(T.p.to_numpy())
    T["p_bh"] = bh(T.p.to_numpy())
    T["diff_pts"] = 100 * (T.win_rate - T.mean_P_engine)
    T[["scenario", "bin", "n", "mean_P_engine", "win_rate", "win_lo", "win_hi", "diff_pts", "z", "p", "p_holm", "p_bh"]].round(4).to_csv(OUT / "calibration_tests_multiplicity.csv", index=False)
    print(f"\n(7) {len(T)} reliability-bin tests (stated P vs realised win rate): raw p<0.05: {(T.p < .05).sum()}, Holm<0.05: {(T.p_holm < .05).sum()}, BH(FDR 5%): {(T.p_bh < .05).sum()}")
    sig = T[T.p_holm < 0.05][["scenario", "bin", "n", "mean_P_engine", "win_rate", "diff_pts", "p_holm"]].round(3)
    print(sig.to_string(index=False))
    over = T[T.diff_pts < 0]
    print("overstated bins:", len(over), "understated:", (T.diff_pts > 0).sum(), "mean diff (pts) all bins weighted by n: %.2f" % np.average(T.diff_pts, weights=T.n))
