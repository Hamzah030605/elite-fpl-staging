"""Experiment E: calibrate the Monte Carlo (means, variance/intervals, correlation, discrete diagnostics).

E0  production simulator (structural rates, independent players, 20,000 draws)   [cached by exp_e_old_mc.py]
E1  calibrated empirical marginals (zero mass from the minutes model of Experiment D), independent players
E2  E1 + Gaussian copula with team-mate and opponent correlations estimated on earlier gameweeks
Everything is fitted walk-forward on earlier gameweeks only. Diagnostics use randomised PIT values because points are discrete.
"""
from __future__ import annotations

import sys
import time

import numpy as np
import pandas as pd
from scipy import stats

from elitefpl.experiments import common as C
from elitefpl.experiments import mc_calibration as MC
from elitefpl.experiments import minutes as MN
from elitefpl.experiments import runner as R

N_SIM = 20000
CENTRAL = (0.5, 0.8, 0.9)


def ece(p, y, bins=10):
    q = pd.qcut(p, bins, duplicates="drop")
    g = pd.DataFrame({"p": p, "y": y, "q": q}).groupby("q", observed=True).agg(p=("p", "mean"), y=("y", "mean"), n=("p", "size"))
    return float((g["n"] * (g["p"] - g["y"]).abs()).sum() / g["n"].sum())


def cluster_ci(values_by_gw: list[np.ndarray], stat, n_boot=1500, seed=0):
    rng = np.random.default_rng(seed)
    n = len(values_by_gw)
    est = stat(np.concatenate(values_by_gw))
    boots = []
    for _ in range(n_boot):
        pick = rng.integers(0, n, n)
        boots.append(stat(np.concatenate([values_by_gw[i] for i in pick])))
    return float(est), [float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))]


def pit_report(u: np.ndarray, gw: np.ndarray) -> dict:
    out = {"n": int(len(u)), "ks_stat": float(stats.kstest(u, "uniform").statistic), "decile_counts": np.histogram(u, bins=10, range=(0, 1))[0].tolist()}
    groups = [u[gw == g] for g in np.unique(gw)]
    for c in CENTRAL:
        lo, hi = (1 - c) / 2, 1 - (1 - c) / 2
        est, ci = cluster_ci(groups, lambda a, lo=lo, hi=hi: float(((a >= lo) & (a <= hi)).mean()))
        out[f"coverage_{int(c * 100)}"] = {"observed": est, "ci95": ci, "nominal": c}
    return out


def main() -> int:
    t0 = time.time()
    mode = next((a.split("=")[1] for a in sys.argv if a.startswith("--mode=")), "cal")
    dev_only = "--no-holdout" in sys.argv
    df = C.load()
    dp = pd.read_parquet(C.config.PROCESSED_DIR / "v2" / "expD_predictions.parquet")[["season", "k", "t", "player_id", "d_p0"]]
    df = df.merge(dp, on=["season", "k", "t", "player_id"], how="left")
    sp0 = MN.structural_class_probs(df.assign(c_p60=df["c_p60"].fillna(0.5), c_pts_app=df["c_pts_app"].fillna(1.0)))[:, 0]
    df["p_abs"] = df["d_p0"].fillna(pd.Series(sp0, index=df.index)).clip(0.0, 0.97)
    df = C.add_time(df.reset_index(drop=True))
    old = pd.read_parquet(C.config.PROCESSED_DIR / "v2" / "expE_oldmc.parquet")
    test_keys = old[["season", "k", "player_id"]].drop_duplicates()
    base = df[(df["lead"] == 0) & (df["nfix"] == 1) & df["ensemble"].notna() & df["actual_minutes"].notna()]
    tst = base.merge(test_keys, on=["season", "k", "player_id"]).merge(old, on=["season", "k", "player_id"], suffixes=("", "_old"))
    rng = np.random.default_rng(3)
    recs, pool_recs = [], []
    # walk-forward by block: fit on rows whose target precedes the block's first forecast gameweek
    for (s_idx, _b), blk in tst.groupby(["season_idx", (tst["k"] - 3) // 5]):
        cutoff = s_idx * 100 + blk["k"].min()
        train = df[(df["target_time"] < cutoff) & (df["lead"] == 0) & (df["nfix"] == 1) & df["ensemble"].notna() & df["actual_minutes"].notna()]
        if len(train) < 5000:
            continue
        marg = MC.Marginals(mode=mode).fit(train, "ensemble", "p_abs")
        rho = MC.fit_correlations(train, marg, "ensemble", "p_abs")
        pmf = marg.pmf(blk["element_type"].to_numpy(), blk["ensemble"].to_numpy(), blk["p_abs"].to_numpy())
        ok = ~np.isnan(pmf).any(axis=1)
        blk, pmf = blk[ok].copy(), pmf[ok]
        u, _, _ = MC.randomised_pit(pmf, blk["actual"].to_numpy(), rng)
        blk["pit_new"] = u
        blk["new_mean"] = pmf @ MC.SUPPORT
        blk["new_sd"] = np.sqrt(pmf @ MC.SUPPORT**2 - blk["new_mean"] ** 2)
        blk["new_p_haul"] = pmf[:, 10 - MC.LO:].sum(axis=1)
        blk["new_p_blank"] = pmf[:, : 2 - MC.LO + 1].sum(axis=1)
        blk["rho_same_DD"], blk["rho_same_MM"], blk["rho_same_FF"] = rho[("same", ("D", "D"))], rho[("same", ("M", "M"))], rho[("same", ("F", "F"))]
        recs.append(blk)
        for (s, k), g in blk.groupby(["season", "k"]):
            pool = g.nlargest(20, "selected")
            if len(pool) < 10:
                continue
            ix = [blk.index.get_loc(i) for i in pool.index]
            pm, pa = pmf[ix], pool["p_abs"].to_numpy()
            for name, rr in (("E1_independent", None), ("E2_copula", rho)):
                sims = MC.draw_joint(pool, pm, pa, rr, N_SIM, seed=7)
                mx = sims.max(axis=1, keepdims=True)
                tie = sims == mx
                pbest = (tie / tie.sum(axis=1, keepdims=True)).mean(axis=0)
                for pid, p_, m_ in zip(pool["player_id"], pbest, sims.mean(axis=0), strict=True):
                    pool_recs.append({"season": s, "k": k, "player_id": pid, "model": name, "p_best": p_, "sim_mean": m_})
    d = pd.concat(recs)
    d["split"] = np.where(C.holdout_mask(d), "holdout", "dev")
    pr = pd.DataFrame(pool_recs)
    res = {}
    for split in ("dev",) if dev_only else ("dev", "holdout"):
        x = d[d["split"] == split]
        if split == "holdout":
            for f in ("E1_independent", "E2_copula"):
                C.register_holdout_use("E_monte_carlo", f, {"bins": 12, "kappa": 25.0, "n_sim": N_SIM, "pool": 20, "marginal": "tilted_to_" + mode, "version": "v3_tilt_fixed", "informed_by_v1_holdout": True}, note="re-run after fixing a bug in the exponential tilt (negative shifts were clipped); correctness fix, no change of design")
        gw = (x["season"] + "|" + x["k"].astype(str)).to_numpy()
        out = {"rows": int(len(x)), "gameweeks": int(len(np.unique(gw)))}
        out["mean_alignment"] = {pos: {"actual": float(g["actual"].mean()), "ensemble": float(g["ensemble"].mean()), "E0_sim_mean": float(g["sim_mean"].mean()), "E1_E2_marginal_mean": float(g["new_mean"].mean())}
                                 for pos, g in x.assign(pos=x["element_type"].map({1: "GK", 2: "DEF", 3: "MID", 4: "FWD"})).groupby("pos")}
        out["sim_mean_minus_ensemble_E0_rmse"] = float(np.sqrt(((x["sim_mean"] - x["ensemble"]) ** 2).mean()))
        out["sim_mean_minus_ensemble_E1_rmse"] = float(np.sqrt(((x["new_mean"] - x["ensemble"]) ** 2).mean()))
        out["pit_E0"] = pit_report(x["pit_u"].to_numpy(), gw)
        out["pit_E1_E2_marginals"] = pit_report(x["pit_new"].to_numpy(), gw)
        yh, yb = (x["actual"] >= 10).astype(float).to_numpy(), (x["actual"] <= 2).astype(float).to_numpy()
        out["events"] = {"haul_ge10": {"base_rate": float(yh.mean()), "E0_mean_p": float(x["p_haul"].mean()), "E1_mean_p": float(x["new_p_haul"].mean()), "E0_ece": ece(x["p_haul"].to_numpy(), yh),
                                      "E1_ece": ece(x["new_p_haul"].to_numpy(), yh), "E0_brier": float(((x["p_haul"] - yh) ** 2).mean()), "E1_brier": float(((x["new_p_haul"] - yh) ** 2).mean())},
                         "blank_le2": {"base_rate": float(yb.mean()), "E0_mean_p": float(x["p_blank"].mean()), "E1_mean_p": float(x["new_p_blank"].mean()), "E0_ece": ece(x["p_blank"].to_numpy(), yb),
                                       "E1_ece": ece(x["new_p_blank"].to_numpy(), yb), "E0_brier": float(((x["p_blank"] - yb) ** 2).mean()), "E1_brier": float(((x["new_p_blank"] - yb) ** 2).mean())}}
        # captaincy: probability that each candidate is the pool's top scorer
        po = x[x["p_best_pool"].notna()][["season", "k", "player_id", "actual", "p_best_pool", "sim_mean", "ensemble", "selected"]].rename(columns={"p_best_pool": "E0_p_best", "sim_mean": "E0_mean"})
        pj = pr.pivot_table(index=["season", "k", "player_id"], columns="model", values=["p_best", "sim_mean"]).reset_index()
        pj.columns = ["season", "k", "player_id"] + [f"{a}_{b}" for a, b in pj.columns[3:]]
        po = po.merge(pj, on=["season", "k", "player_id"], how="inner")
        po = po[po.set_index(["season", "k"]).index.isin(x.set_index(["season", "k"]).index)]
        cap = {}
        for name, col in (("E0", "E0_p_best"), ("E1", "p_best_E1_independent"), ("E2", "p_best_E2_copula")):
            ll, picks_m, picks_p = [], [], []
            rel_p, rel_y = [], []
            for _, g in po.dropna(subset=[col]).groupby(["season", "k"]):
                win = g["actual"] == g["actual"].max()
                ll.append(-np.log(max(g.loc[win, col].mean(), 1e-4)))
                picks_p.append(g.loc[g[col].idxmax(), "actual"])
                picks_m.append(g.loc[g["ensemble"].idxmax(), "actual"])
                rel_p.extend(g[col].tolist())
                rel_y.extend((win / win.sum()).tolist())
            rel_p, rel_y = np.array(rel_p), np.array(rel_y)
            bins = pd.cut(rel_p, [0, 0.02, 0.05, 0.1, 0.2, 0.4, 1.0], include_lowest=True)
            rel = pd.DataFrame({"p": rel_p, "y": rel_y, "b": bins}).groupby("b", observed=True).agg(pred=("p", "mean"), obs=("y", "mean"), n=("p", "size")).reset_index(drop=True)
            cap[name] = {"gameweeks": len(ll), "mean_neg_log_p_best_of_winner": float(np.mean(ll)), "captain_pts_pick_max_p_best": float(np.mean(picks_p)), "captain_pts_pick_max_ensemble": float(np.mean(picks_m)),
                         "reliability": rel.round(4).to_dict(orient="records")}
        out["p_best_pool20"] = cap
        # correlation: realised vs simulated team-mate dependence (normal scores of the new marginals)
        z = stats.norm.ppf(np.clip(x["pit_new"].to_numpy(), 1e-4, 1 - 1e-4))
        xx = x.assign(z=z)
        cors = []
        for _, g in xx.groupby(["season", "k", "team"]):
            if len(g) > 2:
                zz = g["z"].to_numpy()
                m = (zz.sum() ** 2 - (zz**2).sum()) / (len(zz) * (len(zz) - 1))  # mean pairwise product
                cors.append(m)
        out["team_mate_mean_pairwise_normal_score_corr"] = {"observed": float(np.mean(cors)), "E0_E1_independent": 0.0, "E2_estimated_on_earlier_data": float(x[["rho_same_DD", "rho_same_MM", "rho_same_FF"]].mean().mean())}
        res[split] = out
        print(f"--- {split}: {out['rows']} player-gameweeks, {out['gameweeks']} gameweeks")
        for nm, key in (("E0 production MC", "pit_E0"), ("E1/E2 calibrated marginals", "pit_E1_E2_marginals")):
            p = out[key]
            print(f"  {nm:28s} KS {p['ks_stat']:.3f}  coverage 50/80/90: " + "  ".join(f"{p[f'coverage_{int(c * 100)}']['observed']:.3f}" for c in CENTRAL))
        print("  haul ECE E0/E1", round(out["events"]["haul_ge10"]["E0_ece"], 4), round(out["events"]["haul_ge10"]["E1_ece"], 4), "| blank ECE", round(out["events"]["blank_le2"]["E0_ece"], 4), round(out["events"]["blank_le2"]["E1_ece"], 4))
        for nm, v in cap.items():
            print(f"  {nm}: -log P(best of winner) {v['mean_neg_log_p_best_of_winner']:.3f}  captain by max P(best) {v['captain_pts_pick_max_p_best']:.2f} vs by ensemble {v['captain_pts_pick_max_ensemble']:.2f}")
        print("  team-mate correlation:", out["team_mate_mean_pairwise_normal_score_corr"])
    R.save(f"expE_{mode}{'_devonly' if dev_only else ''}", {"split": "dev" if dev_only else "both", "dev": res["dev"], **({} if dev_only else {"holdout": res["holdout"]}), "models": ["E0", "E1_independent", "E2_copula"], "control": "E0"}, {"seconds": round(time.time() - t0)})
    print("done", round(time.time() - t0), "s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
