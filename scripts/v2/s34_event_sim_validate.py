"""S3.4 Validate the match-event-consistent simulator against the production simulator (and the calibrated copula model of Experiment E).

Same historical candidate pools as Experiment E (top 40 by the control ensemble plus the 20 most-owned, single-fixture players at lead 0). Variants:
  EV_S  event simulator with the structural minutes model       EV_D  event simulator with the minutes-class probabilities of Experiment D
Diagnostics: randomised-PIT uniformity and central-interval coverage, calibration of P(haul >= 10) and P(<= 2), P(best of the 20 most-owned) log score,
and team-mate / opponent dependence of standardised residuals against the dependence inside the simulations. Development evidence.
"""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from elitefpl import config
from elitefpl.backtest.history import SeasonData
from elitefpl.experiments import common as C
from elitefpl.models.simulate_events import simulate_players_events
from elitefpl.models.xp import project

N = 10000
CENTRAL = (0.5, 0.8, 0.9)


def VARIANTS(dp):  # noqa: N802
    return (("EV_S", None, 0.0), ("EV_D", dp, 0.0), ("EV_D_rate0.2", dp, 0.2), ("EV_D_rate0.35", dp, 0.35))


def job(args):
    season, ks, cands, dprobs = args
    sd = SeasonData(season)
    rng = np.random.default_rng(5)
    act = sd.actual_points().set_index(["player_id", "event"])["points"]
    rows, corr_rows = [], []
    for k in ks:
        snap = sd.snapshot(k)
        pr = project(snap, gws=[k], as_of_event=k)
        ids = cands[k]
        pool = cands[(k, "pool")]
        scoring = snap.bootstrap["game_config"]["scoring"]
        det = pr.detail[pr.detail["event"] == k].drop_duplicates("player_id").set_index("player_id")
        team_of, opp_of = det["team"].to_dict(), det["opp"].to_dict()
        for variant, cp, sd_rate in VARIANTS(dprobs.get(k)):
            sims = simulate_players_events(pr, ids, k, scoring, n=N, seed=7, class_probs=cp, rate_sd=sd_rate)
            best = sims[pool].to_numpy()
            tie = best == best.max(axis=1, keepdims=True)
            pbest = dict(zip(pool, (tie / tie.sum(axis=1, keepdims=True)).mean(axis=0), strict=True))
            mu, sg = sims.mean(), sims.std().replace(0, np.nan)
            same, opp = [], []
            cols = list(sims.columns)
            cm = np.corrcoef(sims.to_numpy().T)
            for a in range(len(cols)):
                for b in range(a + 1, len(cols)):
                    ta, tb = team_of.get(cols[a]), team_of.get(cols[b])
                    if ta is not None and ta == tb:
                        same.append(cm[a, b])
                    elif ta is not None and opp_of.get(cols[a]) == tb:
                        opp.append(cm[a, b])
            for pid in cols:
                s = sims[pid].to_numpy()
                y = float(act.get((pid, k), 0.0))
                lo, hi = float((s < y).mean()), float((s <= y).mean())
                rows.append({"variant": variant, "season": season, "k": k, "player_id": pid, "sim_mean": float(mu[pid]), "sim_sd": float(sg[pid]) if sg[pid] == sg[pid] else 0.0,
                             "pit_u": lo + rng.random() * (hi - lo), "p_haul": float((s >= 10).mean()), "p_blank": float((s <= 2).mean()), "p_best_pool": float(pbest.get(pid, np.nan)), "actual": y,
                             "team": team_of.get(pid), "opp": opp_of.get(pid)})
            corr_rows.append({"variant": variant, "season": season, "k": k, "sim_corr_teammates": float(np.nanmean(same)) if same else np.nan, "sim_corr_opponents": float(np.nanmean(opp)) if opp else np.nan})
    return pd.DataFrame(rows), pd.DataFrame(corr_rows)


def ece(p, y, bins=10):
    q = pd.qcut(p, bins, duplicates="drop")
    g = pd.DataFrame({"p": p, "y": y, "q": q}).groupby("q", observed=True).agg(p=("p", "mean"), y=("y", "mean"), n=("p", "size"))
    return float((g["n"] * (g["p"] - g["y"]).abs()).sum() / g["n"].sum())


def main() -> int:
    t0 = time.time()
    df = C.load()
    dp = pd.read_parquet(config.PROCESSED_DIR / "v2" / "expD_predictions.parquet")
    old = pd.read_parquet(config.PROCESSED_DIR / "v2" / "expE_oldmc.parquet")
    tasks = []
    for season, g in old.groupby("season"):
        cands, ks, dprobs = {}, [], {}
        for k, gg in g.groupby("k"):
            ids = gg["player_id"].tolist()
            pool = df[(df["season"] == season) & (df["k"] == k) & (df["t"] == k)].nlargest(20, "selected")["player_id"].tolist()
            cands[int(k)] = ids
            cands[(int(k), "pool")] = [p for p in pool if p in ids]
            ks.append(int(k))
            d = dp[(dp["season"] == season) & (dp["k"] == k) & (dp["t"] == k) & dp["player_id"].isin(ids)]
            dprobs[int(k)] = {int(r.player_id): (r.d_p0, r.d_p1, r.d_p2) for r in d.itertuples() if not np.isnan(r.d_p0)}
        tasks.append((season, ks, cands, dprobs))
    with ProcessPoolExecutor(max_workers=4) as ex:
        parts = list(ex.map(job, tasks))
    res = pd.concat([p[0] for p in parts], ignore_index=True)
    cor = pd.concat([p[1] for p in parts], ignore_index=True)
    res.to_parquet(config.PROCESSED_DIR / "v2" / "s34_events.parquet")
    old = old.assign(variant="PROD_MC", pit_u=old["pit_u"], p_best_pool=old["p_best_pool"], sim_mean=old["sim_mean"], sim_sd=old["sim_sd"])
    meta = df[(df["lead"] == 0)][["season", "k", "player_id", "ensemble", "team", "opp", "nfix"]]
    out = {"seconds": None}
    allv = pd.concat([old[["variant", "season", "k", "player_id", "sim_mean", "sim_sd", "pit_u", "p_haul", "p_blank", "p_best_pool", "actual"]], res.drop(columns=["team", "opp"])], ignore_index=True)
    allv = allv.merge(meta, on=["season", "k", "player_id"], how="left")
    allv = allv[allv["nfix"] == 1]
    allv["split"] = np.where(C.holdout_mask(allv), "former_holdout", "development")
    for sp in ("development", "former_holdout"):
        out[sp] = {}
        for v, g in allv[allv["split"] == sp].groupby("variant"):
            gw = (g["season"] + "|" + g["k"].astype(str)).to_numpy()
            groups = [g["pit_u"].to_numpy()[gw == x] for x in np.unique(gw)]
            cov = {}
            for c in CENTRAL:
                lo, hi = (1 - c) / 2, 1 - (1 - c) / 2
                f = lambda a, lo=lo, hi=hi: float(((a >= lo) & (a <= hi)).mean())  # noqa: E731
                boots = [f(np.concatenate([groups[i] for i in np.random.default_rng(b).integers(0, len(groups), len(groups))])) for b in range(300)]
                cov[f"coverage_{int(c * 100)}"] = {"observed": f(g["pit_u"].to_numpy()), "ci95": [float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))]}
            yh, yb = (g["actual"] >= 10).astype(float).to_numpy(), (g["actual"] <= 2).astype(float).to_numpy()
            ll = []
            for _, gg in g[g["p_best_pool"].notna()].groupby(["season", "k"]):
                win = gg["actual"] == gg["actual"].max()
                ll.append(-np.log(max(gg.loc[win, "p_best_pool"].mean(), 1e-4)))
            gz = g.assign(z=(g["actual"] - g["sim_mean"]) / g["sim_sd"].replace(0, np.nan)).dropna(subset=["z", "team"])
            tm = []
            for _, t in gz.groupby(["season", "k", "team"]):
                a = t["z"].to_numpy()
                if len(a) > 2:
                    tm.append((a.sum() ** 2 - (a**2).sum()) / (len(a) * (len(a) - 1)))
            out[sp][v] = {"n": int(len(g)), "ks_stat": float(stats.kstest(g["pit_u"], "uniform").statistic), **cov, "haul_ece": ece(g["p_haul"].to_numpy(), yh), "blank_ece": ece(g["p_blank"].to_numpy(), yb),
                          "mean_haul_p": float(g["p_haul"].mean()), "haul_rate": float(yh.mean()), "mean_blank_p": float(g["p_blank"].mean()), "blank_rate": float(yb.mean()), "neg_log_p_best_winner": float(np.mean(ll)),
                          "sim_mean_minus_ensemble_rmse": float(np.sqrt(((g["sim_mean"] - g["ensemble"]) ** 2).mean())), "realised_teammate_resid_corr": float(np.mean(tm)) if tm else None}
    out["inside_simulation_dependence"] = {v: {"teammates": float(g["sim_corr_teammates"].mean()), "opponents": float(g["sim_corr_opponents"].mean())} for v, g in cor.groupby("variant")}
    out["seconds"] = round(time.time() - t0)
    p = Path(config.PROJECT_ROOT, "docs", "v2", "stage3")
    p.mkdir(exist_ok=True)
    (p / "s34_event_simulation.json").write_text(json.dumps(out, indent=2, default=float))
    for sp in ("development", "former_holdout"):
        print("---", sp)
        for v, d in out[sp].items():
            print(f"{v:8s} KS {d['ks_stat']:.3f} cov50/80/90 {d['coverage_50']['observed']:.3f}/{d['coverage_80']['observed']:.3f}/{d['coverage_90']['observed']:.3f} haulECE {d['haul_ece']:.4f} blankECE {d['blank_ece']:.4f} "
                  f"-logPbest {d['neg_log_p_best_winner']:.3f} meanDiff {d['sim_mean_minus_ensemble_rmse']:.3f} resid-corr {d['realised_teammate_resid_corr']}")
    print("inside-simulation dependence", out["inside_simulation_dependence"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
