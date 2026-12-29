#!/usr/bin/env python3
"""G2 analysis of season-path simulations (greedy_sim.py + milp_runs.py outputs). Writes CSV/TXT into the G2 folder.
Bootstrap: moving-block (length 4 gameweeks, wrap-around) within each season, seasons pooled by equal weight; B=4000."""
from __future__ import annotations

import glob
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
SCR = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/audit2/G2")
import os
BURN = int(os.environ.get("BURN", "0"))  # exclude the first BURN decision weeks of each path (start-state bias check)
OUT = Path(__file__).parent / (f"burn{BURN}" if BURN else "")
OUT.mkdir(exist_ok=True)
SEASONS = ["2023-24", "2024-25", "2025-26"]
rng = np.random.default_rng(20261229)
B, L = 4000, 4


def load():
    g = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(str(SCR / "greedy_20*.parquet")))])
    g["src"] = "greedy"
    m = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(str(SCR / "milp_*.parquet")))])
    m["policy"] = "MILP_" + m["config"]; m["src"] = "milp"
    return g, m


def wide(df, col="points"):
    return df.pivot_table(index=["season", "gw"], columns="policy", values=col)


def block_idx(n):
    nb = int(np.ceil(n / L))
    st = rng.integers(0, n, size=(B, nb))
    return ((st[:, :, None] + np.arange(L)[None, None, :]) % n).reshape(B, -1)[:, :n]


_BI = {}


def boot_mean(d: pd.Series, seasons=SEASONS):
    """d indexed by (season, gw). Return mean (pooled equal-weight over seasons), CI, two-sided p, bootstrap draws."""
    ms, draws = [], []
    for s in seasons:
        if s not in d.index.get_level_values(0):
            continue
        x = d.xs(s).dropna().values
        n = len(x)
        if n not in _BI:
            _BI[n] = block_idx(n)
        draws.append(x[_BI[n]].mean(axis=1)); ms.append(x.mean())
    draws = np.mean(draws, axis=0)
    m = float(np.mean(ms))
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p = 2 * min((draws <= 0).mean(), (draws >= 0).mean()); p = max(p, 1 / B)
    return m, lo, hi, p, draws


def holm(ps):
    ps = np.asarray(ps); o = np.argsort(ps); n = len(ps); adj = np.empty(n); run = 0
    for r, i in enumerate(o):
        run = max(run, (n - r) * ps[i]); adj[i] = min(run, 1)
    return adj


def risk(x: pd.Series, ref: pd.Series):
    ex = (x - ref).cumsum()
    dd = float((ex.cummax() - ex).max())
    return float(x.std()), float(np.percentile(x, 10)), dd


def main():
    g, m = load()
    both = pd.concat([g, m], ignore_index=True)
    both = both[both.gw >= 3 + BURN]
    g = g[g.gw >= 3 + BURN]
    W = wide(both)
    ref_week = W.mean(axis=1)  # cross-policy mean week path (for relative drawdown)
    lines = []
    P = lambda *a: lines.append(" ".join(str(x) for x in a))  # noqa: E731

    # ---------- 1. headline table ----------
    rows = []
    PIPE = "MILP_ctrl_H5"
    for pol in W.columns:
        x = W[pol].dropna()
        if len(x) < 80:
            continue
        sub = both[both.policy == pol]
        tot = x.groupby(level=0).sum()
        sd, p10, dd = risk(x, ref_week.loc[x.index])
        d = (x - W[PIPE]).dropna() if pol != PIPE else None
        r = {"policy": pol, "n_gw": len(x), "pts_per_gw": x.mean(), "tot_23-24": tot.get("2023-24", np.nan), "tot_24-25": tot.get("2024-25", np.nan),
             "tot_25-26": tot.get("2025-26", np.nan), "hits": sub.hits.sum(), "transfers": sub.transfers.sum(), "weekly_sd": sd, "p10": p10, "maxdd_vs_field": dd}
        if d is not None:
            mm, lo, hi, p, _ = boot_mean(d)
            r.update({"diff_vs_MILP_H5": mm, "ci_lo": lo, "ci_hi": hi, "p": p, "seasons_better": int(sum(d.xs(s).mean() > 0 for s in SEASONS))})
        rows.append(r)
    T = pd.DataFrame(rows).sort_values("pts_per_gw", ascending=False)
    T.round(3).to_csv(OUT / "headline_table.csv", index=False)
    P("=== HEADLINE (GW3-38, 3 seasons, no chips; points net of hits; diff = policy minus MILP_ctrl_H5, per GW) ===")
    P(T.round(2).to_string(index=False))

    # ---------- 2. pipeline vs simple strategies ----------
    def cmp(a, b, label=""):
        d = (W[a] - W[b]).dropna(); mm, lo, hi, p, _ = boot_mean(d)
        per = {s: round(float(d.xs(s).mean()), 2) for s in SEASONS if s in d.index.get_level_values(0)}
        rho = float(pd.Series(d.values).autocorr(1)); sdd = float(d.std())
        return {"a": a, "b": b, "diff_per_gw": mm, "lo": lo, "hi": hi, "p": p, "sd_weekly_diff": sdd, "lag1": rho, "per_season": per, "n": len(d)}

    simple = ["S3_fixed_squad_bestXI", "S3b_fixed_squad_ownCap", "S2_roll_forced_only_fcCap", "S1_roll_forced_ownCap", "S4_form_fixture_H1", "S4b_form_fixture_H3", "S4c_ppg_only_H3",
              "S4d_last5_only_H3", "MILP_ppg_H3", "G_pipe_H5_noflags"]
    C = []
    for a in ["MILP_ctrl_H5", "G_pipe_H5"]:
        for b in simple:
            if b in W.columns and a != b:
                C.append(cmp(a, b))
    CD = pd.DataFrame(C); CD["p_holm"] = holm(CD.p.values)
    CD.round(3).to_csv(OUT / "pipeline_vs_simple.csv", index=False)
    P("\n=== PIPELINE vs SIMPLE (a minus b, points/GW; Holm over this family) ===")
    P(CD.drop(columns=["a"]).assign(a=CD.a).round(2).to_string(index=False))

    # ---------- 3. S5 low-transfer with threshold chosen on earlier seasons only ----------
    ths = [0.0, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0]
    tot = {th: W[f"S5_lowT_thr{th}"].groupby(level=0).sum() for th in ths}
    chosen = {}
    for i, s in enumerate(SEASONS):
        if i == 0:
            continue
        prev = SEASONS[:i]
        best = max(ths, key=lambda th: sum(tot[th][q] for q in prev)); chosen[s] = best
    P("\n=== S5 low-transfer (<=1 transfer/week, no hits, threshold chosen on EARLIER seasons only) ===")
    P("chosen thresholds:", chosen)
    s5 = pd.concat([W.xs(s)[f"S5_lowT_thr{chosen[s]}"].to_frame("S5").assign(season=s).set_index("season", append=True).swaplevel() for s in chosen])
    s5 = s5["S5"]
    for ref in ["MILP_ctrl_H5", "G_pipe_H5", "S2_roll_forced_only_fcCap"]:
        d = (s5 - W[ref].reindex(s5.index)).dropna(); mm, lo, hi, p, _ = boot_mean(d, seasons=list(chosen))
        P(f"S5(chosen) minus {ref}: {mm:+.2f} [{lo:+.2f},{hi:+.2f}] p={p:.3f} over {len(d)} GW, seasons {list(chosen)}")
    P("S5 per-threshold pooled pts/GW:", {th: round(float(np.mean([tot[th][s] / 36 for s in SEASONS])), 2) for th in ths}, "(thresholds are NOT chosen on these; shown for flatness)")

    # ---------- 4. decision regret decomposition (within-squad hindsight) ----------
    R = []
    for pol in ["S3_fixed_squad_bestXI", "S2_roll_forced_only_fcCap", "S1_roll_forced_ownCap", "S4c_ppg_only_H3", "G_pipe_H5", "S5_lowT_thr1.0", "G_pipe_H5_noFT"]:
        d = g[g.policy == pol]
        cap_reg = (d.cap_best - d.captain_pts).mean()
        within = (d.oracle_xi - d.gross).mean()
        R.append({"policy": pol, "mean_gross_pts_per_gw": d.gross.mean(), "hindsight_best_XI_in_own_squad": d.oracle_xi.mean(), "within_squad_regret": within, "of_which_captain_regret": cap_reg,
                  "xi_regret(excl captain)": within - cap_reg, "xp_xi_forecast": d.xp_xi.mean(), "forecast_minus_realised_gross": (d.xp_xi - d.gross).mean()})
    RD = pd.DataFrame(R); RD.round(2).to_csv(OUT / "regret_decomposition.csv", index=False)
    P("\n=== WITHIN-SQUAD HINDSIGHT REGRET (per GW; hindsight-optimal, NOT regret against genuine alternatives) ===")
    P(RD.round(2).to_string(index=False))

    # ---------- 5. ablations ----------
    abl_pairs = [  # (component, ablated, baseline)
        ("single engine: structural only (greedy)", "G_pipe_H5_struct", "G_pipe_H5"),
        ("single engine: ridge only (greedy)", "G_pipe_H5_ridge", "G_pipe_H5"),
        ("single engine: structural only (MILP H3)", "MILP_struct_H3", "MILP_ctrl_H3"),
        ("single engine: ridge only (MILP H3)", "MILP_ridge_H3", "MILP_ctrl_H3"),
        ("odds blending ADDED to blend (greedy)", "G_pipe_H5_mkt", "G_pipe_H5"),
        ("odds blending ADDED to blend (MILP H3)", "MILP_ctrlmkt_H3", "MILP_ctrl_H3"),
        ("curse shrink 0.83 ADDED (greedy)", "G_pipe_H5_curse083", "G_pipe_H5"),
        ("curse shrink 0.70 ADDED (greedy)", "G_pipe_H5_curse070", "G_pipe_H5"),
        ("FT-value terms REMOVED (greedy H5)", "G_pipe_H5_noFT", "G_pipe_H5"),
        ("FT-value terms REMOVED (MILP H3)", "MILP_ctrl_H3_noFT", "MILP_ctrl_H3"),
        ("FT ft_use_penalty 0.2 removed (MILP H3)", "MILP_ctrl_H3_pen0", "MILP_ctrl_H3"),
        ("FT values doubled (MILP H3)", "MILP_ctrl_H3_ft3", "MILP_ctrl_H3"),
        ("terminal value lambda=1 ADDED (MILP H3)", "MILP_ctrl_H3_tv1", "MILP_ctrl_H3"),
        ("terminal value lambda=0.5 ADDED (MILP H3)", "MILP_ctrl_H3_tv05", "MILP_ctrl_H3"),
        ("horizon 5 -> 3 (MILP)", "MILP_ctrl_H3", "MILP_ctrl_H5"),
        ("horizon 5 -> 1 (MILP)", "MILP_ctrl_H1", "MILP_ctrl_H5"),
        ("horizon 5 -> 3 (greedy)", "G_pipe_H3", "G_pipe_H5"),
        ("horizon 5 -> 1 (greedy)", "G_pipe_H1", "G_pipe_H5"),
        ("discount 0.9 -> 1.0 (greedy)", "G_pipe_H5_decay1", "G_pipe_H5"),
        ("availability flags REMOVED (greedy)", "G_pipe_H5_noflags", "G_pipe_H5"),
        ("whole forecast replaced by shrunk ppg (MILP H3)", "MILP_ppg_H3", "MILP_ctrl_H3"),
        ("no transfers at all (MILP H3)", "MILP_ctrl_H3_noxfer", "MILP_ctrl_H3"),
    ]
    A = []
    for name, a, b in abl_pairs:
        if a in W.columns and b in W.columns:
            r = cmp(a, b); r["component"] = name; r["solve_s_a"] = both[both.policy == a].get("solve_s", pd.Series(dtype=float)).sum(); r["solve_s_b"] = both[both.policy == b].get("solve_s", pd.Series(dtype=float)).sum()
            A.append(r)
    AD = pd.DataFrame(A); AD["p_holm"] = holm(AD.p.values)
    AD = AD[["component", "a", "b", "diff_per_gw", "lo", "hi", "p", "p_holm", "sd_weekly_diff", "per_season", "solve_s_a", "solve_s_b"]]
    AD.round(3).to_csv(OUT / "ablation_table.csv", index=False)
    P("\n=== ABLATION (ablated/variant MINUS baseline, points/GW, 108 GW, block bootstrap; Holm over family of", len(AD), ") ===")
    P(AD.drop(columns=["a", "b"]).round(2).to_string(index=False))

    # ---------- 5b. per-season rank among the main strategy families, approximation fidelity, path noise ----------
    main_fam = ["MILP_ctrl_H5", "MILP_ctrl_H3", "G_pipe_H5", "S2_roll_forced_only_fcCap", "S1_roll_forced_ownCap", "S3_fixed_squad_bestXI", "S4_form_fixture_H1", "S4b_form_fixture_H3", "S4c_ppg_only_H3", "S5_lowT_thr1.0"]
    tot = W[main_fam].groupby(level=0).sum()
    P("\n=== season totals (GW3-38) of the main strategy families and rank (1 = best of", len(main_fam), ") ===")
    P(tot.T.assign(**{f"rank_{s}": tot.T[s].rank(ascending=False).astype(int) for s in SEASONS}).round(0).to_string())
    fid = (W["G_pipe_H5"] - W["MILP_ctrl_H5"]).groupby(level=0).sum()
    fid3 = (W["G_pipe_H5"] - W["MILP_ctrl_H3"]).groupby(level=0).sum()
    P("greedy-approximation minus real MILP season totals: vs H5", fid.round(0).to_dict(), " vs H3", fid3.round(0).to_dict(), " (same objective family, near-identical decisions => pure path noise + approximation error)")
    P("MILP H5 minus H3 season totals:", (W["MILP_ctrl_H5"] - W["MILP_ctrl_H3"]).groupby(level=0).sum().round(0).to_dict())

    # ---------- 6. power ----------
    P("\n=== POWER (80%, two-sided 5%; N = (2.8 * sigma_eff / delta)^2, sigma_eff = bootstrap SE * sqrt(n) of paired weekly differences, which includes autocorrelation) ===")
    pw = []
    for name, a, b in abl_pairs + [("pipeline vs S2", "MILP_ctrl_H5", "S2_roll_forced_only_fcCap"), ("pipeline vs ppg-only greedy", "G_pipe_H5", "S4c_ppg_only_H3")]:
        if a in W.columns and b in W.columns:
            d = (W[a] - W[b]).dropna(); _, lo, hi, _, dr = boot_mean(d); se = dr.std(); n = len(d); seff = se * np.sqrt(n)
            pw.append({"comparison": name, "n_gw": n, "SE_pts_per_gw": se, "sigma_eff": seff, "N_gw_for_1.0": (2.8 * seff / 1.0) ** 2, "N_gw_for_0.3": (2.8 * seff / 0.3) ** 2, "MDE_now": 2.8 * se})
    PW = pd.DataFrame(pw); PW.round(2).to_csv(OUT / "power.csv", index=False)
    P(PW.round(2).to_string(index=False))

    # ---------- 7. chips (layer on greedy pipeline trajectory, no-chip squads) ----------
    wins = [(3, 19), (20, 38)]
    def chip_table(pol):
        d = g[g.policy == pol]; res = []
        for chip in ("bb", "tc"):
            fcc, rc = f"{chip}_fc", f"{chip}_real"
            gridt = np.arange(0.0, 14.0, 0.5) if chip == "bb" else np.arange(3.0, 12.0, 0.5)
            def window_gain(sub, th):  # first week with forecast >= th, else last week of window
                for _, r in sub.iterrows():
                    if r[fcc] >= th:
                        return r[rc]
                return sub.iloc[-1][rc]
            for si, s in enumerate(SEASONS):
                for (a, b) in wins:
                    sub = d[(d.season == s) & (d.gw >= a) & (d.gw <= b)].sort_values("gw")
                    row = {"policy": pol, "chip": chip, "season": s, "window": f"{a}-{b}", "avg": sub[rc].mean(), "first": sub.iloc[0][rc], "oracle": sub[rc].max(),
                           "argmax_forecast_hindsight_info": sub.loc[sub[fcc].idxmax(), rc]}
                    if si > 0:
                        prev = d[d.season.isin(SEASONS[:si])]
                        def mean_gain(th):
                            v = []
                            for ps in SEASONS[:si]:
                                for (a2, b2) in wins:
                                    v.append(window_gain(prev[(prev.season == ps) & (prev.gw >= a2) & (prev.gw <= b2)].sort_values("gw"), th))
                            return np.mean(v)
                        th = max(gridt, key=mean_gain); row["thr_chosen"] = th; row["thr_policy"] = window_gain(sub, th)
                    res.append(row)
        return pd.DataFrame(res)
    CT = chip_table("G_pipe_H5"); CT.round(2).to_csv(OUT / "chip_layer.csv", index=False)
    P("\n=== CHIP LAYER on the G_pipe_H5 no-chip trajectory (gain in points per chip window; BB = bench points, TC = extra captain copy; windows GW3-19, GW20-38; simplified rules) ===")
    summ = CT.groupby("chip")[["avg", "first", "oracle", "argmax_forecast_hindsight_info"]].agg(["mean", "std", "count"]).round(2)
    P("all 6 windows:"); P(summ.to_string())
    m4 = CT.dropna(subset=["thr_policy"])
    P("matched 4 windows (2024-25, 2025-26) where a threshold from EARLIER seasons exists:"); P(m4.groupby("chip")[["avg", "first", "thr_policy", "oracle"]].agg(["mean", "std", "count"]).round(2).to_string())
    P("thr_policy minus window-average, per window:", (m4.thr_policy - m4.avg).round(2).tolist(), "chosen thresholds:", m4.thr_chosen.tolist())
    # slope of realised on forecast chip value, within season-window, GW-block bootstrap
    for chip in ("bb", "tc"):
        d = g[g.policy == "G_pipe_H5"].copy(); d["win"] = d.season + np.where(d.gw <= 19, "a", "b")
        x = d[f"{chip}_fc"] - d.groupby("win")[f"{chip}_fc"].transform("mean"); y = d[f"{chip}_real"] - d.groupby("win")[f"{chip}_real"].transform("mean")
        sl = float((x * y).sum() / (x * x).sum())
        # bootstrap by 4-GW blocks within season
        sls = []
        dd = pd.DataFrame({"s": d.season.values, "x": x.values, "y": y.values})
        for _ in range(1500):
            xs, ys = [], []
            for s in SEASONS:
                z = dd[dd.s == s]; n = len(z); idx = block_idx_small(n)
                xs.append(z.x.values[idx]); ys.append(z.y.values[idx])
            xs = np.concatenate(xs); ys = np.concatenate(ys); sls.append((xs * ys).sum() / (xs * xs).sum())
        P(f"{chip.upper()}: slope of realised on forecast chip value (within window) = {sl:.2f} [{np.percentile(sls,2.5):.2f},{np.percentile(sls,97.5):.2f}] (n={len(d)} GW); mean realised {d[f'{chip}_real'].mean():.2f}, mean forecast {d[f'{chip}_fc'].mean():.2f}")

    # ---------- 8. existing evidence (policy.parquet from repo) ----------
    pp = pd.read_parquet(Path.home() / "elite-fpl-staging-2/data/processed/backtest/policy.parquet")
    q = pp.pivot_table(index=["season", "start", "gw"], columns="policy", values="points")
    P("\n=== EXISTING repo path results (backtest/policy.parquet; own start squads, start GW 3/10/17/24 overlapping, H3, MILP, no chips) mean pts/GW ===")
    P(q.groupby(level=0).mean().round(2).to_string())
    (OUT / "analysis_output.txt").write_text("\n".join(lines))
    print("\n".join(lines))


def block_idx_small(n):
    nb = int(np.ceil(n / L)); st = rng.integers(0, n, size=nb)
    return ((st[:, None] + np.arange(L)[None, :]) % n).reshape(-1)[:n]


if __name__ == "__main__":
    main()
