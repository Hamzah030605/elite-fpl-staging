"""Experiment F: bench-aware lineup optimisation versus the deterministic rule.

Squads are *template squads* (the 15 most-owned legal players of each gameweek), because lineup choice can be evaluated for
any squad on every gameweek without simulating a whole season of transfers. Scenarios come from the calibrated, copula-linked
predictive model of Experiment E (zero mass from the minutes model of Experiment D). Gameweeks in which a squad player has a
double fixture are skipped (the marginals are one-fixture distributions). Decisions are scored on the realised points with the
official substitution rules; a second, independent scenario set gives the model-implied expectation of each decision.

F0 deterministic: XI maximising summed expected points + the captain's, bench ordered by expected points (the production rule)
F1 bench-aware, correlated scenarios      F2 bench-aware, independent scenarios (isolates the value of the correlations)
"""
from __future__ import annotations

import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from elitefpl.backtest.policy import realised_points
from elitefpl.evaluation.bootstrap import paired_difference, summarise_power
from elitefpl.experiments import common as C
from elitefpl.experiments import mc_calibration as MC
from elitefpl.experiments import metrics as M
from elitefpl.experiments import minutes as MN
from elitefpl.experiments import runner as R
from elitefpl.experiments import xi_opt as X

N_SCEN = 4000
COLS = ["season", "k", "t", "lead", "nfix", "player_id", "element_type", "team", "opp", "ensemble", "p_abs", "actual", "actual_minutes", "selected", "season_idx", "target_time"]


def block_job(args):
    train, blk = args
    marg = MC.Marginals(mode="ens").fit(train, "ensemble", "p_abs")
    rho = MC.fit_correlations(train, marg, "ensemble", "p_abs")
    rows = []
    for (s, k), g in blk.groupby(["season", "k"]):
        sq = M.template_squad(g)
        if len(sq) < 15:
            continue
        pool = g.loc[sq].reset_index(drop=True)
        if (pool["nfix"] >= 2).any():
            rows.append({"season": s, "k": k, "skipped": "double fixture in squad"})
            continue
        et = pool["element_type"].to_numpy().astype(int)
        mu = np.where(pool["nfix"] == 0, 0.0, pool["ensemble"].to_numpy())
        pa = np.where(pool["nfix"] == 0, 1.0, pool["p_abs"].to_numpy())
        pmf = marg.pmf(et, mu, pa)
        if np.isnan(pmf).any():
            continue
        xis = X.enumerate_xis(et)
        xp = (pmf @ MC.SUPPORT).astype(float)  # the forecast the decision is based on (equals the ensemble where it is not zero)
        act_pts = dict(enumerate(pool["actual"].to_numpy()))
        act_min = dict(enumerate(pool["actual_minutes"].to_numpy()))
        etd = dict(enumerate(et))
        out = {"season": s, "k": k, "skipped": None}
        evalY, evalP = MC.draw_joint(pool, pmf, pa, rho, N_SCEN, seed=99, return_played=True)  # held-out scenarios for the model-implied expectation
        decisions = {}
        t0 = time.time()
        decisions["F0_deterministic"] = X.deterministic(xp, et, xis)
        out["time_F0_deterministic"] = time.time() - t0
        for name, rr in (("F1_bench_aware", rho), ("F2_bench_aware_independent", None)):
            Y, P = MC.draw_joint(pool, pmf, pa, rr, N_SCEN, seed=5, return_played=True)
            t0 = time.time()
            xi, bench, cap, vice, _ = X.optimise(Y, P, et, xp, xis)
            out[f"time_{name}"] = time.time() - t0
            decisions[name] = (xi, bench, cap, vice)
        for name, (xi, bench, cap, vice) in decisions.items():
            out[name] = realised_points(list(xi), list(bench), int(cap), int(vice), etd, act_pts, act_min)
            out[f"{name}__model_ev"] = float(X.realised(evalY, evalP, et, xi, bench, cap, vice).mean())
            out[f"{name}__captain_xp"] = float(xp[cap])
        out["F1_differs_from_F0"] = decisions["F1_bench_aware"][:2] != decisions["F0_deterministic"][:2] or decisions["F1_bench_aware"][2] != decisions["F0_deterministic"][2]
        out["F1_bench_order_differs"] = tuple(decisions["F1_bench_aware"][1]) != tuple(decisions["F0_deterministic"][1])
        out["F1_xi_differs"] = set(decisions["F1_bench_aware"][0]) != set(decisions["F0_deterministic"][0])
        out["F1_captain_differs"] = decisions["F1_bench_aware"][2] != decisions["F0_deterministic"][2]
        rows.append(out)
    return rows


def main() -> int:
    t0 = time.time()
    dev_only = "--no-holdout" in sys.argv
    df = C.load()
    dp = pd.read_parquet(C.config.PROCESSED_DIR / "v2" / "expD_predictions.parquet")[["season", "k", "t", "player_id", "d_p0"]]
    df = df.merge(dp, on=["season", "k", "t", "player_id"], how="left")
    sp0 = MN.structural_class_probs(df.assign(c_p60=df["c_p60"].fillna(0.5), c_pts_app=df["c_pts_app"].fillna(1.0)))[:, 0]
    df["p_abs"] = df["d_p0"].fillna(pd.Series(sp0, index=df.index)).clip(0.0, 0.97)
    df = C.add_time(df.reset_index(drop=True))
    lead0 = df[(df["lead"] == 0) & df["ensemble"].notna() & df["actual_minutes"].notna()][COLS]
    train_all = df[(df["lead"] == 0) & (df["nfix"] == 1) & df["ensemble"].notna() & df["actual_minutes"].notna()]
    jobs = []
    for (s_idx, _b), blk in lead0.groupby(["season_idx", (lead0["k"] - 3) // 5]):
        cutoff = s_idx * 100 + blk["k"].min()
        train = train_all[train_all["target_time"] < cutoff]
        if len(train) < 5000:
            continue
        if dev_only and C.holdout_mask(blk).any():
            blk = blk[C.dev_mask(blk)]
            if len(blk) == 0:
                continue
        jobs.append((train[COLS], blk))
    with ProcessPoolExecutor(max_workers=4) as ex:
        rows = [r for part in ex.map(block_job, jobs) for r in part]
    tab = pd.DataFrame(rows)
    skipped = int(tab["skipped"].notna().sum())
    tab = tab[tab["skipped"].isna()].drop(columns="skipped").copy()
    tab["split"] = np.where(C.holdout_mask(tab), "holdout", "dev")
    models = ["F0_deterministic", "F1_bench_aware", "F2_bench_aware_independent"]
    res = {"skipped_double_fixture_gameweeks": skipped}
    for split in ("dev",) if dev_only else ("dev", "holdout"):
        x = tab[tab["split"] == split].sort_values(["season", "k"])
        if split == "holdout":
            for f in models[1:]:
                C.register_holdout_use("F_bench_aware_xi", f, {"n_scen": N_SCEN, "shortlist": 30, "keep": 8, "marginal": "ens", "template_squads": True, "version": "v3_tilt_fixed"}, note="re-run after fixing a bug in the exponential tilt (negative shifts were clipped); correctness fix, no change of design")
        out = {"gameweeks": int(len(x)), "mean_realised": {m: float(x[m].mean()) for m in models}, "model_implied_ev": {m: float(x[f"{m}__model_ev"].mean()) for m in models}}
        for m in models[1:]:
            iv = paired_difference(x[m], x["F0_deterministic"], block=4)
            d = (x[m] - x["F0_deterministic"]).to_numpy()
            out[f"{m}_minus_F0"] = {**iv.as_dict(), "power": summarise_power(d, effect_of_interest=0.5), "gameweeks_better": int((d > 0).sum()), "gameweeks_worse": int((d < 0).sum()), "gameweeks_equal": int((d == 0).sum())}
            out[f"{m}_model_implied_gain"] = float((x[f"{m}__model_ev"] - x["F0_deterministic__model_ev"]).mean())
        out["decision_differs_share"] = {"any": float(x["F1_differs_from_F0"].mean()), "bench_order": float(x["F1_bench_order_differs"].mean()), "xi": float(x["F1_xi_differs"].mean()), "captain": float(x["F1_captain_differs"].mean())}
        out["seconds_per_squad"] = {m: float(x[f"time_{m}"].mean()) for m in models}
        res[split] = out
        print(f"--- {split}: {out['gameweeks']} gameweeks (skipped {skipped} with double fixtures)")
        print("  mean realised pts:", {m: round(v, 2) for m, v in out["mean_realised"].items()})
        print("  model-implied EV :", {m: round(v, 2) for m, v in out["model_implied_ev"].items()})
        for m in models[1:]:
            r = out[f"{m}_minus_F0"]
            print(f"  {m} - F0: {r['mean']:+.3f} [{r['ci95'][0]:+.3f}, {r['ci95'][1]:+.3f}]  better/worse/equal {r['gameweeks_better']}/{r['gameweeks_worse']}/{r['gameweeks_equal']}  model-implied gain {out[f'{m}_model_implied_gain']:+.3f}  MDE {r['power']['mde_80pct_power']:.2f}")
        print("  decisions differ:", out["decision_differs_share"], " seconds/squad:", {k: round(v, 2) for k, v in out["seconds_per_squad"].items()}, flush=True)
    R.save("expF_devonly" if dev_only else "expF", {"split": "dev" if dev_only else "both", **res}, {"seconds": round(time.time() - t0)})
    tab.to_parquet(C.config.PROCESSED_DIR / "v2" / "expF_decisions.parquet")
    print("done", round(time.time() - t0), "s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
